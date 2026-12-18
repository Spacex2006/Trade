"""Unit tests for analytics.returns using small hand-computed series."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

import config
from analytics.returns import (
    drawdown,
    log_returns,
    max_drawdown,
    parkinson_volatility,
    rolling_volatility,
    simple_returns,
    summary_stats,
)


def _series(values: list[float]) -> pd.Series:
    idx = pd.date_range("2025-01-01", periods=len(values), freq="B", tz="UTC", name="timestamp")
    return pd.Series(values, index=idx, dtype="float64", name="close")


def test_simple_returns_hand_computed() -> None:
    close = _series([100.0, 110.0, 99.0])
    rets = simple_returns(close)
    assert pd.isna(rets.iloc[0])
    assert rets.iloc[1] == pytest.approx(0.10)
    assert rets.iloc[2] == pytest.approx(-0.10)


def test_log_returns_sum_to_total_log_return() -> None:
    close = _series([100.0, 105.0, 98.0, 112.0, 120.0])
    lrets = log_returns(close)
    assert pd.isna(lrets.iloc[0])
    expected_total = math.log(120.0 / 100.0)
    assert float(lrets.sum()) == pytest.approx(expected_total, rel=1e-12)


def test_rolling_volatility_annualises_with_sqrt_252() -> None:
    rets = pd.Series([0.01, -0.02, 0.03, -0.01, 0.02], dtype="float64")
    vol_daily = rolling_volatility(rets, window=4, annualise=False)
    vol_ann = rolling_volatility(rets, window=4, annualise=True)
    expected_daily = float(rets.iloc[1:5].std(ddof=1))
    assert pd.isna(vol_daily.iloc[2])
    assert vol_daily.iloc[4] == pytest.approx(expected_daily)
    assert vol_ann.iloc[4] == pytest.approx(expected_daily * math.sqrt(config.TRADING_DAYS_PER_YEAR))


def test_parkinson_volatility_exact_constant_range() -> None:
    idx = pd.date_range("2025-01-01", periods=5, freq="B", tz="UTC")
    high = pd.Series([110.0] * 5, index=idx)
    low = pd.Series([100.0] * 5, index=idx)
    pvol = parkinson_volatility(high, low, window=3, annualise=True)
    expected = math.sqrt((math.log(1.1) ** 2) / (4.0 * math.log(2.0))) * math.sqrt(252)
    assert pd.isna(pvol.iloc[1])
    assert pvol.iloc[2] == pytest.approx(expected)


def test_parkinson_volatility_masks_invalid_range() -> None:
    idx = pd.date_range("2025-01-01", periods=3, freq="B", tz="UTC")
    high = pd.Series([100.0, 95.0, 110.0], index=idx)
    low = pd.Series([90.0, 100.0, 100.0], index=idx)
    pvol = parkinson_volatility(high, low, window=2, annualise=False)
    assert pd.isna(pvol.iloc[1])
    assert pd.isna(pvol.iloc[2])


def test_drawdown_and_max_drawdown_known_path() -> None:
    close = _series([100.0, 120.0, 90.0, 110.0, 130.0])
    dd = drawdown(close)
    assert dd.tolist() == pytest.approx([0.0, 0.0, -0.25, -10.0 / 120.0, 0.0])
    assert max_drawdown(close) == pytest.approx(-0.25)


def test_summary_stats_keys_and_values() -> None:
    close = _series([100.0, 120.0, 90.0, 108.0, 118.8])
    stats = summary_stats(close)
    assert stats["total_return"] == pytest.approx(0.188)
    assert stats["max_drawdown"] == pytest.approx(-0.25)
    assert stats["best_day"] == pytest.approx(0.20)
    assert stats["worst_day"] == pytest.approx(-0.25)
    assert np.isfinite(stats["annualised_return"])
    assert np.isfinite(stats["annualised_volatility"])
    assert np.isfinite(stats["skew"])
    assert np.isfinite(stats["excess_kurtosis"])


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
