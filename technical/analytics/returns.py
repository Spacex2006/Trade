"""Return series, volatility estimators, drawdowns and summary statistics.

Every risk and performance metric starts from returns rather than raw prices,
because a $10 move means something very different on a $20 stock than on a
$1,000 stock. Returns put every asset on the same dimensionless scale.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

import config


def simple_returns(close: pd.Series) -> pd.Series:
    """Compute discrete percentage returns: ``(P_t / P_{t-1}) - 1``.

    Simple returns aggregate *across assets*: a 50/50 portfolio's daily return
    is simply the weighted average of the two assets' simple returns.
    """
    return close.astype("float64").pct_change()


def log_returns(close: pd.Series) -> pd.Series:
    """Compute continuously compounded returns: ``ln(P_t / P_{t-1})``.

    Log returns aggregate *across time*: the sum of daily log returns over a
    year equals the total log return from start to finish. They are also more
    symmetric than simple returns (+50% and -50% cancel in log space, whereas
    a -50% simple drop needs +100% just to break even).
    """
    prices = close.astype("float64")
    valid = prices.where(prices > 0)
    return np.log(valid / valid.shift(1))


def rolling_volatility(
    returns: pd.Series,
    window: int = 21,
    annualise: bool = True,
    periods_per_year: int = config.TRADING_DAYS_PER_YEAR,
) -> pd.Series:
    """Compute rolling close-to-close volatility (sample std dev of returns).

    Volatility is scaled by ``sqrt(252)`` because, if daily returns are
    independent, their *variances* add across trading days, so standard
    deviation grows with the square root of time.
    """
    if window < 2:
        raise ValueError("window must be at least 2 for sample std dev")
    vol = returns.astype("float64").rolling(window=window, min_periods=window).std(ddof=1)
    return vol * math.sqrt(periods_per_year) if annualise else vol


def parkinson_volatility(
    high: pd.Series,
    low: pd.Series,
    window: int = 21,
    annualise: bool = True,
    periods_per_year: int = config.TRADING_DAYS_PER_YEAR,
) -> pd.Series:
    """Estimate volatility from the daily high-low price range (Parkinson).

    Formula: ``sqrt((1 / (4 * ln(2))) * mean(ln(H / L)^2))``.
    Using intraday extremes captures swings that close-to-close prices miss
    (a wild day that ends flat looks calm to closing returns), making this
    estimator roughly five times more statistically efficient. Trade-off: it
    ignores overnight gaps between yesterday's close and today's open.
    """
    if window < 1:
        raise ValueError("window must be at least 1")
    hi = high.astype("float64")
    lo = low.astype("float64")
    valid = (hi > 0) & (lo > 0) & (hi >= lo)
    log_hl_sq = np.where(valid, np.log(hi.where(valid) / lo.where(valid)) ** 2, np.nan)
    factor = 1.0 / (4.0 * math.log(2.0))
    mean_sq = pd.Series(log_hl_sq, index=high.index).rolling(window, min_periods=window).mean()
    vol = np.sqrt(factor * mean_sq)
    return vol * math.sqrt(periods_per_year) if annualise else vol


def drawdown(close: pd.Series) -> pd.Series:
    """Compute percentage decline from the highest close seen so far.

    Drawdown measures the *pain* of holding an asset: ``0.0`` means a new
    all-time high in the window, and ``-0.30`` means sitting 30% below peak.
    """
    prices = close.astype("float64")
    running_peak = prices.cummax()
    return (prices / running_peak) - 1.0


def max_drawdown(close: pd.Series) -> float:
    """Return the worst peak-to-trough percentage drop in ``close``."""
    clean = close.dropna()
    if clean.empty:
        return float("nan")
    return float(drawdown(clean).min())


def summary_stats(
    close: pd.Series,
    periods_per_year: int = config.TRADING_DAYS_PER_YEAR,
) -> dict[str, float]:
    """Compute core return, risk and distribution-shape statistics.

    Skewness detects asymmetry (negative skew means big crashes happen more
    often than big rallies). Excess kurtosis measures *fat tails* relative to
    a normal distribution (0 = normal; >0 = more extreme days than a bell
    curve predicts).
    """
    clean = close.dropna().astype("float64")
    keys = (
        "total_return", "annualised_return", "annualised_volatility",
        "skew", "excess_kurtosis", "max_drawdown", "best_day", "worst_day",
    )
    if len(clean) < 2:
        return {k: float("nan") for k in keys}

    rets = simple_returns(clean).dropna()
    n_periods = len(rets)
    total_ret = float((clean.iloc[-1] / clean.iloc[0]) - 1.0)
    ann_ret = float((clean.iloc[-1] / clean.iloc[0]) ** (periods_per_year / n_periods) - 1.0)
    ann_vol = float(rets.std(ddof=1) * math.sqrt(periods_per_year)) if n_periods >= 2 else float("nan")
    # pandas .kurt() reports Fisher excess kurtosis (normal distribution = 0).
    skew = float(rets.skew()) if n_periods >= 3 else float("nan")
    excess_kurt = float(rets.kurt()) if n_periods >= 4 else float("nan")

    return {
        "total_return": total_ret,
        "annualised_return": ann_ret,
        "annualised_volatility": ann_vol,
        "skew": skew,
        "excess_kurtosis": excess_kurt,
        "max_drawdown": max_drawdown(clean),
        "best_day": float(rets.max()),
        "worst_day": float(rets.min()),
    }


if __name__ == "__main__":
    dates = pd.date_range("2025-01-01", periods=6, freq="B", tz="UTC", name="timestamp")
    sample = pd.Series([100.0, 102.0, 99.0, 105.0, 103.0, 108.0], index=dates, name="close")
    print("Simple returns:\n", simple_returns(sample).round(4).dropna())
    print("\nLog returns sum vs total log return:",
          round(float(log_returns(sample).sum()), 6),
          "vs", round(float(np.log(sample.iloc[-1] / sample.iloc[0])), 6))
    print("\nSummary stats:")
    for key, val in summary_stats(sample).items():
        print(f"  {key:<22}: {val:.4f}")
