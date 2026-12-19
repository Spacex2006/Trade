"""Unit tests for pure replay quiz math and anti-peeking figure slicing."""

from __future__ import annotations

import math
import random

import pandas as pd
import pytest

from dashboard.figures_replay import make_replay_figure
from dashboard.replay_logic import base_rate_up, brier, outcome, pick_cutoff, score_summary


def test_pick_cutoff_bounds_across_many_seeds() -> None:
    n_bars, context, horizon = 200, 78, 12
    for seed in range(200):
        c = pick_cutoff(n_bars, context, horizon, random.Random(seed))
        assert context <= c <= n_bars - 1 - horizon
    with pytest.raises(ValueError):
        pick_cutoff(50, context, horizon, random.Random(0))


def test_outcome_hand_computed() -> None:
    close = pd.Series([100.0, 105.0, 110.0, 99.0])
    assert outcome(close, cutoff=0, horizon=2) == pytest.approx(10.0)
    assert outcome(close, cutoff=2, horizon=1) == pytest.approx(-10.0)
    with pytest.raises(ValueError):
        outcome(close, cutoff=2, horizon=2)


def test_base_rate_up_known_series() -> None:
    # Prices: 10, 12, 11, 14, 15 -> 1-bar diffs: +2, -1, +3, +1 => 3/4 = 0.75
    close = pd.Series([10.0, 12.0, 11.0, 14.0, 15.0])
    assert base_rate_up(close, horizon=1) == pytest.approx(0.75)
    # 2-bar diffs: 11-10 (+), 14-12 (+), 15-11 (+) => 3/3 = 1.0
    assert base_rate_up(close, horizon=2) == pytest.approx(1.0)
    assert math.isnan(base_rate_up(close, horizon=5))


def test_brier_scores() -> None:
    assert brier(0.5, True) == pytest.approx(0.25)
    assert brier(0.5, False) == pytest.approx(0.25)
    assert brier(0.8, True) == pytest.approx(0.04)
    assert brier(0.8, False) == pytest.approx(0.64)


def test_score_summary_numbers_and_small_sample_verdict() -> None:
    history = [
        {"ticker": "NVDA", "mode": "daily", "cutoff_ts": "1", "guess": "up", "confidence": 0.8, "went_up": True, "ret_pct": 1.5, "base_rate": 0.6},
        {"ticker": "NVDA", "mode": "daily", "cutoff_ts": "2", "guess": "up", "confidence": 0.6, "went_up": False, "ret_pct": -1.0, "base_rate": 0.6},
        {"ticker": "NVDA", "mode": "daily", "cutoff_ts": "3", "guess": "down", "confidence": 0.7, "went_up": False, "ret_pct": -2.0, "base_rate": 0.5},
        {"ticker": "NVDA", "mode": "daily", "cutoff_ts": "4", "guess": "down", "confidence": 0.7, "went_up": True, "ret_pct": 0.5, "base_rate": 0.5},
    ]
    s = score_summary(history)
    assert s["n"] == 4
    assert s["hits"] == 2
    assert s["hit_rate"] == pytest.approx(0.5)
    assert s["std_err"] == pytest.approx(math.sqrt(0.5 * 0.5 / 4))
    assert s["always_up_hits"] == 2
    assert s["base_rate_avg"] == pytest.approx(0.55)
    # Briers: (0.8-1)^2=0.04, (0.6-0)^2=0.36, (0.3-0)^2=0.09, (0.3-1)^2=0.49 => mean 0.245
    assert s["mean_brier"] == pytest.approx(0.245)
    assert s["coin_flip_brier"] == pytest.approx(0.25)
    assert "too small" in s["verdict"].lower()


def test_score_summary_large_sample_benchmark_comparison() -> None:
    strong = [
        {"ticker": "NVDA", "mode": "daily", "cutoff_ts": str(i), "guess": "up", "confidence": 0.8, "went_up": True, "ret_pct": 1.0, "base_rate": 0.5}
        for i in range(40)
    ]
    s = score_summary(strong)
    assert s["n"] == 40
    assert "beating" in s["verdict"].lower()


def test_replay_figure_never_leaks_future_bars_before_reveal() -> None:
    idx = pd.date_range("2026-01-02", periods=150, freq="B", tz="UTC")
    close = pd.Series([100.0 + i for i in range(150)], index=idx)
    df = pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000}, index=idx)
    # Even if someone mistakenly passes cursor > cutoff while revealed=False, future bars are stripped.
    fig = make_replay_figure(df, "NVDA", cursor=140, cutoff=120, horizon=5, revealed=False, mode="daily")
    assert len(fig.data[0]["x"]) == 121
    assert float(fig.data[0]["close"][-1]) == pytest.approx(220.0)


def test_same_day_windows_never_span_overnight() -> None:
    from dashboard.replay_logic import same_day_windows

    day1 = pd.date_range("2026-12-17 14:30", periods=78, freq="5min", tz="UTC")  # 09:30 ET
    day2 = pd.date_range("2026-12-18 14:30", periods=78, freq="5min", tz="UTC")
    idx = day1.append(day2)
    mask = same_day_windows(idx, 12)
    assert mask[0] and mask[65] and not mask[66] and not mask[77] and mask[78]
    assert not mask[-12:].any()
    for seed in range(100):
        c = pick_cutoff(len(idx), 78, 12, random.Random(seed), mask)
        assert idx[c].date() == idx[c + 12].date()
    close = pd.Series(range(len(idx)), dtype="float64")
    assert base_rate_up(close, 12, mask) == pytest.approx(1.0)
