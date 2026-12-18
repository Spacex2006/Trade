"""Unit tests for analytics.correlation using small hand-computed series."""

from __future__ import annotations

import pandas as pd
import pytest

from analytics.correlation import beta, correlation_matrix, rolling_correlation


def _series(values: list[float], name: str = "x") -> pd.Series:
    idx = pd.date_range("2025-01-01", periods=len(values), freq="B", tz="UTC", name="timestamp")
    return pd.Series(values, index=idx, dtype="float64", name=name)


def test_correlation_matrix_pearson_and_spearman() -> None:
    a = _series([0.01, -0.02, 0.03, -0.01, 0.04], "A")
    df = pd.DataFrame({"A": a, "B": 2.0 * a, "C": -a})

    pearson = correlation_matrix(df, method="pearson")
    assert pearson.loc["A", "A"] == pytest.approx(1.0)
    assert pearson.loc["A", "B"] == pytest.approx(1.0)
    assert pearson.loc["A", "C"] == pytest.approx(-1.0)

    spearman = correlation_matrix(df, method="spearman")
    assert spearman.loc["A", "B"] == pytest.approx(1.0)
    assert spearman.loc["A", "C"] == pytest.approx(-1.0)

    with pytest.raises(ValueError):
        correlation_matrix(df, method="kendall")  # type: ignore[arg-type]


def test_rolling_correlation_regime_flip() -> None:
    a = _series([1.0, 2.0, 3.0, 4.0, 3.0, 2.0, 1.0], "A")
    b = _series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0], "B")
    rc = rolling_correlation(a, b, window=3)
    assert pd.isna(rc.iloc[1])
    assert rc.iloc[2] == pytest.approx(1.0)
    assert rc.iloc[6] == pytest.approx(-1.0)


def test_beta_identities() -> None:
    bench = _series([0.01, -0.03, 0.02, -0.01, 0.015], "QQQ")
    assert beta(bench, bench) == pytest.approx(1.0)
    assert beta(2.0 * bench, bench) == pytest.approx(2.0)
    assert beta(-0.5 * bench, bench) == pytest.approx(-0.5)


def test_beta_zero_variance_returns_nan() -> None:
    asset = _series([0.01, 0.02, -0.01, 0.03], "A")
    flat_bench = _series([0.0, 0.0, 0.0, 0.0], "FLAT")
    assert pd.isna(beta(asset, flat_bench))


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
