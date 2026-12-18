"""Correlation and market-sensitivity (beta) analytics.

IMPORTANT: Always correlate **returns**, never raw price levels.
Two completely unrelated stocks that both drift upward over time will show a
misleadingly high price correlation (spurious correlation) simply because they
share a time trend. Returns remove the trend and measure whether the two assets
actually move *together* on the same days.
"""

from __future__ import annotations

from typing import Literal

import pandas as pd

CorrMethod = Literal["pearson", "spearman"]


def correlation_matrix(
    returns: pd.DataFrame,
    method: CorrMethod = "pearson",
) -> pd.DataFrame:
    """Compute the pairwise return correlation matrix.

    - ``"pearson"`` measures *linear* co-movement (sensitive to crash outliers).
    - ``"spearman"`` measures *rank* co-movement (more robust to single huge
      earnings-day jumps or extreme tail events).
    """
    if method not in ("pearson", "spearman"):
        raise ValueError(f"Unsupported correlation method {method!r}; use 'pearson' or 'spearman'")
    # We correlate returns (stationary changes), never raw price levels.
    return returns.corr(method=method)


def rolling_correlation(
    a: pd.Series,
    b: pd.Series,
    window: int = 63,
) -> pd.Series:
    """Compute rolling Pearson correlation between two return series.

    Correlations are not constant: during calm markets stocks trade on their
    own fundamentals, whereas during macro sell-offs correlations tend to spike
    toward 1.0—reducing diversification exactly when investors want it most.
    """
    if window < 2:
        raise ValueError("window must be at least 2")
    aligned = pd.concat([a.rename("a"), b.rename("b")], axis=1).sort_index()
    return aligned["a"].rolling(window=window, min_periods=window).corr(aligned["b"])


def beta(
    asset_returns: pd.Series,
    benchmark_returns: pd.Series,
) -> float:
    """Compute CAPM beta: ``Cov(asset, benchmark) / Var(benchmark)``.

    Beta measures how strongly an asset tends to move for a 1% move in the
    benchmark. A beta of 1.5 implies the asset historically moves about 1.5%
    when the benchmark moves 1% (in either direction). High-beta stocks
    amplify both bull-market gains and sell-off losses.
    """
    aligned = pd.concat(
        [asset_returns.rename("asset"), benchmark_returns.rename("bench")],
        axis=1,
    ).dropna()
    if len(aligned) < 2:
        return float("nan")
    bench_var = float(aligned["bench"].var(ddof=1))
    if bench_var == 0.0:
        return float("nan")
    cov = float(aligned["asset"].cov(aligned["bench"], ddof=1))
    return cov / bench_var


if __name__ == "__main__":
    dates = pd.date_range("2025-01-01", periods=5, freq="B", tz="UTC", name="timestamp")
    bench = pd.Series([0.01, -0.02, 0.015, -0.005, 0.02], index=dates, name="QQQ")
    asset = 1.5 * bench
    panel = pd.DataFrame({"QQQ": bench, "LEVERED": asset, "INVERSE": -bench})
    print("Correlation matrix (returns):")
    print(correlation_matrix(panel).round(3))
    print(f"\nBeta(LEVERED vs QQQ) = {beta(asset, bench):.3f}")
    print(f"Beta(INVERSE vs QQQ) = {beta(-bench, bench):.3f}")
