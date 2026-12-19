"""Price history per chart timeframe (1D to 1Y) for any universe ticker.

Each timeframe maps to a Yahoo (period, bar size) pair. Shorter bars mean more
detail but Yahoo only keeps 1-minute bars for ~7 days and 30-minute bars for
~60 days, so longer views switch to coarser bars. One batch call per
timeframe fetches the whole universe, so switching ticker is instant.
"""

from __future__ import annotations

import math

import pandas as pd

import config
from dashboard.cache import ttl_cache
from dashboard.market_data import (
    _latest_et_day,
    _regular_vwap,
    get_daily_data,
    get_intraday_data,
    get_prev_regular_close,
)
from data.yahoo_batch import get_intraday_batch
from utils.sessions import tag_sessions

# label -> (Yahoo period, bar interval, include pre/post-market)
TIMEFRAMES: dict[str, tuple[str, str, bool]] = {
    "1D": ("2d", "1m", True),
    "5D": ("5d", "5m", True),
    "1M": ("1mo", "30m", True),
    "6M": ("6mo", "1d", False),
    "1Y": ("1y", "1d", False),
}
INTRADAY_FRAMES = ("1D", "5D", "1M")
DAILY_BARS = {"6M": 126, "1Y": 252}


@ttl_cache(config.REFRESH_PRICES_SECONDS * 4)
def _intraday_batch(period: str, interval: str) -> dict[str, pd.DataFrame]:
    """Universe-wide intraday bars for 5D/1M views (refreshed every ~2 min)."""
    return get_intraday_batch(config.UNIVERSE, prepost=True, period=period, interval=interval)


def get_history(ticker: str, timeframe: str) -> pd.DataFrame:
    """OHLCV bars for ``ticker`` over ``timeframe`` with a ``session`` column.

    1D also carries a regular-session VWAP (the average price paid today,
    weighted by volume: a common intraday fair-value reference).
    """
    if timeframe == "1D":
        raw = get_intraday_data().get(ticker, pd.DataFrame())
        df = _latest_et_day(raw) if not raw.empty else raw
    elif timeframe in INTRADAY_FRAMES:
        period, interval, _ = TIMEFRAMES[timeframe]
        df = _intraday_batch(period, interval).get(ticker, pd.DataFrame()).copy()
    else:
        daily = get_daily_data().get(ticker, pd.DataFrame())
        df = daily.tail(DAILY_BARS.get(timeframe, 252)).copy()
    if df.empty:
        return df
    if timeframe in INTRADAY_FRAMES:
        df["session"] = tag_sessions(pd.DatetimeIndex(df.index), venue="exchange").to_numpy()
        if timeframe == "1D":
            df["vwap"] = _regular_vwap(df)
    else:
        df["session"] = "regular"
    return df


def get_rebased(tickers: list[str], timeframe: str) -> pd.DataFrame:
    """Percent change of each ticker from a common start, one column per ticker.

    1D rebases to the previous regular close (the number quoted as "today's
    change"); longer views rebase to the first bar so every line starts at 0%.
    Comparing % paths, not raw prices, puts a $100 and a $900 stock on one axis.
    """
    series: dict[str, pd.Series] = {}
    for t in tickers:
        df = get_history(t, timeframe)
        if df.empty or df["close"].dropna().empty:
            continue
        close = df["close"].dropna()
        base = get_prev_regular_close(t) if timeframe == "1D" else float("nan")
        if not math.isfinite(base) or base <= 0:
            base = float(close.iloc[0])
        series[t] = (close / base - 1.0) * 100.0
    if not series:
        return pd.DataFrame()
    return pd.DataFrame(series).sort_index().ffill()


if __name__ == "__main__":
    for tf in TIMEFRAMES:
        h = get_history("NVDA", tf)
        print(tf, len(h), "bars", h.index.min() if not h.empty else "-", "→", h.index.max() if not h.empty else "-")
