"""Technical indicators implemented directly with pandas and NumPy.

Writing each formula by hand keeps the math transparent—no black-box library
calls hiding how smoothing, warm-up periods or edge cases are handled.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def sma(series: pd.Series, window: int) -> pd.Series:
    """Simple moving average giving equal weight to the last ``window`` bars.

    Equal weighting filters short-term noise to reveal trend direction, at the
    cost of lag: a large move takes ``window`` bars to fully roll through.
    """
    if window < 1:
        raise ValueError("window must be at least 1")
    return series.astype("float64").rolling(window=window, min_periods=window).mean()


def ema(series: pd.Series, span: int) -> pd.Series:
    """Exponential moving average giving higher weight to recent bars.

    Because older prices decay geometrically with ``alpha = 2 / (span + 1)``,
    an EMA reacts faster to trend shifts than an SMA of the same length.
    """
    if span < 1:
        raise ValueError("span must be at least 1")
    return series.astype("float64").ewm(span=span, adjust=False, min_periods=span).mean()


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Relative Strength Index (0 to 100) using Wilder's smoothing.

    Measures the balance between recent up-moves and down-moves:
    ``RSI = 100 - 100 / (1 + avg_gain / avg_loss)``, where averages use
    Wilder's exponential smoothing (``alpha = 1 / period``). Readings above 70
    indicate stretched upside momentum ("overbought"), while readings below 30
    indicate stretched downside momentum ("oversold")—though strong trends can
    stay in either zone for weeks.
    """
    if period < 1:
        raise ValueError("period must be at least 1")
    delta = close.astype("float64").diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)

    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()

    valid = avg_gain.notna() & avg_loss.notna()
    values = np.full(len(close), np.nan, dtype="float64")
    ag = avg_gain.to_numpy(dtype="float64")
    al = avg_loss.to_numpy(dtype="float64")

    # Guard edge cases cleanly: no losses -> 100, flat -> 50, no gains -> 0.
    zero_loss = valid.to_numpy() & (al == 0.0)
    both_zero = zero_loss & (ag == 0.0)
    normal = valid.to_numpy() & (al > 0.0)

    values[normal] = 100.0 - (100.0 / (1.0 + ag[normal] / al[normal]))
    values[zero_loss] = 100.0
    values[both_zero] = 50.0
    return pd.Series(values, index=close.index, name=f"rsi_{period}")


def macd(
    close: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """Moving Average Convergence Divergence (line, signal, histogram).

    The MACD line is ``EMA(fast) - EMA(slow)``, measuring trend momentum by
    comparing a nimble average to a sluggish one. The signal line is an EMA
    of MACD itself, and the histogram (``macd - signal``) highlights when
    momentum is accelerating or fading.
    """
    if fast >= slow:
        raise ValueError("fast span must be smaller than slow span")
    macd_line = ema(close, fast) - ema(close, slow)
    signal_line = macd_line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    histogram = macd_line - signal_line
    return pd.DataFrame(
        {"macd": macd_line, "signal": signal_line, "histogram": histogram},
        index=close.index,
    )


def rate_of_change(close: pd.Series, period: int = 10) -> pd.Series:
    """Fractional momentum over ``period`` bars: ``(P_t / P_{t-period}) - 1``."""
    if period < 1:
        raise ValueError("period must be at least 1")
    prices = close.astype("float64")
    return (prices / prices.shift(period)) - 1.0


def rolling_zscore(series: pd.Series, window: int = 20) -> pd.Series:
    """Standardise each value relative to its recent mean and volatility.

    A z-score of +2 means the reading sits two standard deviations above its
    recent average—useful for comparing stretches across assets with very
    different price levels or volatilities.
    """
    if window < 2:
        raise ValueError("window must be at least 2")
    vals = series.astype("float64")
    mean = vals.rolling(window=window, min_periods=window).mean()
    std = vals.rolling(window=window, min_periods=window).std(ddof=1)
    return (vals - mean) / std.replace(0.0, np.nan)


def bollinger_bands(
    close: pd.Series,
    window: int = 20,
    num_std: float = 2.0,
) -> pd.DataFrame:
    """Volatility envelope placed ``num_std`` standard deviations around SMA.

    The bands widen during turbulent markets and contract ("squeeze") during
    quiet consolidations, helping distinguish routine noise from genuine
    price extremes. Uses sample standard deviation (``ddof=1``).
    """
    if window < 2:
        raise ValueError("window must be at least 2")
    middle = sma(close, window)
    std = close.astype("float64").rolling(window=window, min_periods=window).std(ddof=1)
    return pd.DataFrame(
        {
            "middle": middle,
            "upper": middle + num_std * std,
            "lower": middle - num_std * std,
        },
        index=close.index,
    )


if __name__ == "__main__":
    dates = pd.date_range("2025-01-01", periods=40, freq="B", tz="UTC", name="timestamp")
    rising = pd.Series(np.linspace(100.0, 140.0, 40) + np.sin(np.arange(40)), index=dates)
    print("SMA(5) tail:\n", sma(rising, 5).tail(3).round(2))
    print("\nRSI(14) tail:\n", rsi(rising, 14).tail(3).round(2))
    print("\nMACD tail:\n", macd(rising).tail(3).round(3))
    print("\nBollinger tail:\n", bollinger_bands(rising, window=10).tail(3).round(2))
