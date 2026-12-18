"""Unit tests for analytics.indicators using small hand-computed series."""

from __future__ import annotations

import pandas as pd
import pytest

from analytics.indicators import (
    bollinger_bands,
    ema,
    macd,
    rate_of_change,
    rolling_zscore,
    rsi,
    sma,
)


def _series(values: list[float]) -> pd.Series:
    idx = pd.date_range("2025-01-01", periods=len(values), freq="B", tz="UTC", name="timestamp")
    return pd.Series(values, index=idx, dtype="float64", name="close")


def test_sma_known_values() -> None:
    s = _series([1.0, 2.0, 3.0, 4.0, 5.0])
    result = sma(s, window=3)
    assert pd.isna(result.iloc[0])
    assert pd.isna(result.iloc[1])
    assert result.iloc[2:].tolist() == pytest.approx([2.0, 3.0, 4.0])


def test_ema_matches_recursive_formula() -> None:
    s = _series([10.0, 12.0, 14.0, 13.0, 15.0])
    result = ema(s, span=3)
    alpha = 2.0 / (3.0 + 1.0)
    expected = [s.iloc[0]]
    for val in s.iloc[1:]:
        expected.append(alpha * val + (1.0 - alpha) * expected[-1])
    assert pd.isna(result.iloc[1])
    assert result.iloc[2:].tolist() == pytest.approx(expected[2:])


def test_rsi_edge_cases() -> None:
    rising = _series([float(100 + i) for i in range(25)])
    falling = _series([float(200 - i) for i in range(25)])
    flat = _series([50.0] * 25)

    r_up = rsi(rising, period=14).dropna()
    r_dn = rsi(falling, period=14).dropna()
    r_flat = rsi(flat, period=14).dropna()

    assert len(r_up) > 0 and r_up.tolist() == pytest.approx([100.0] * len(r_up))
    assert len(r_dn) > 0 and r_dn.tolist() == pytest.approx([0.0] * len(r_dn))
    assert len(r_flat) > 0 and r_flat.tolist() == pytest.approx([50.0] * len(r_flat))


def test_macd_identities() -> None:
    close = _series([100.0 + i * 0.5 + (i % 3) for i in range(50)])
    out = macd(close, fast=12, slow=26, signal=9)
    assert list(out.columns) == ["macd", "signal", "histogram"]
    expected_macd = ema(close, 12) - ema(close, 26)
    valid = out["macd"].dropna().index
    assert out.loc[valid, "macd"].tolist() == pytest.approx(expected_macd.loc[valid].tolist())
    hvalid = out["histogram"].dropna().index
    diff = out.loc[hvalid, "macd"] - out.loc[hvalid, "signal"]
    assert out.loc[hvalid, "histogram"].tolist() == pytest.approx(diff.tolist())


def test_rate_of_change_known_values() -> None:
    close = _series([100.0, 110.0, 120.0, 150.0])
    roc = rate_of_change(close, period=2)
    assert pd.isna(roc.iloc[1])
    assert roc.iloc[2] == pytest.approx(0.20)
    assert roc.iloc[3] == pytest.approx(150.0 / 110.0 - 1.0)


def test_rolling_zscore_and_constant_series() -> None:
    s = _series([1.0, 2.0, 3.0, 4.0])
    z = rolling_zscore(s, window=3)
    # Window [1, 2, 3] has mean=2, sample std=1 -> z(3)=+1.0
    assert z.iloc[2] == pytest.approx(1.0)
    flat_z = rolling_zscore(_series([5.0, 5.0, 5.0, 5.0]), window=3)
    assert flat_z.isna().all()


def test_bollinger_bands_symmetry() -> None:
    close = _series([10.0, 12.0, 11.0, 13.0, 15.0, 14.0])
    bands = bollinger_bands(close, window=4, num_std=2.0)
    assert list(bands.columns) == ["middle", "upper", "lower"]
    valid = bands.dropna()
    assert valid["middle"].tolist() == pytest.approx(sma(close, 4).dropna().tolist())
    upper_gap = valid["upper"] - valid["middle"]
    lower_gap = valid["middle"] - valid["lower"]
    assert upper_gap.tolist() == pytest.approx(lower_gap.tolist())


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
