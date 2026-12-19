"""News and earnings event alignment helpers for the main price chart.

Why alignment matters (look-ahead bias):
  A headline or earnings print must be snapped to the bar that was actually
  open when the information became public (the last bar whose start <= event
  time), never to an earlier bar. Likewise, US companies typically release
  earnings *after* the 16:00 ET regular-session close, so the regular-session
  price reaction shows up on the NEXT trading session even though the timestamp
  falls on the announcement date.

All timestamps inside this module are timezone-aware UTC.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf

import config
from dashboard.cache import ttl_cache
from news.feed import get_news_feed
from utils.logging_setup import get_logger

log = get_logger(__name__)

EARNINGS_COLUMNS: tuple[str, ...] = ("date_utc", "eps_estimate", "eps_reported", "surprise_pct")
NON_EARNINGS_ETFS: frozenset[str] = frozenset({"QQQ", "SPY"})


def _empty_earnings() -> pd.DataFrame:
    """Return an empty earnings DataFrame with the canonical schema."""
    return pd.DataFrame({
        "date_utc": pd.Series(dtype="datetime64[ns, UTC]"),
        "eps_estimate": pd.Series(dtype="float64"),
        "eps_reported": pd.Series(dtype="float64"),
        "surprise_pct": pd.Series(dtype="float64"),
    })


def _to_utc_timestamp(value: Any) -> pd.Timestamp | None:
    """Convert a datetime-like value to a tz-aware UTC ``pd.Timestamp``."""
    if value is None or pd.isna(value):
        return None
    ts = pd.Timestamp(value)
    if ts.tzinfo is None:
        return ts.tz_localize("UTC")
    return ts.tz_convert("UTC")


@ttl_cache(12 * 3600)
def get_earnings_dates(ticker: str) -> pd.DataFrame:
    """Fetch upcoming and recent earnings dates (cached 12 hours).

    Indices (starting with ``^``) and broad ETFs (QQQ, SPY) do not report
    corporate earnings, so we return an empty frame immediately without
    calling Yahoo Finance.
    """
    if not ticker or ticker.startswith("^") or ticker in NON_EARNINGS_ETFS:
        return _empty_earnings()
    try:
        raw = yf.Ticker(ticker).get_earnings_dates(limit=12)
    except Exception as exc:
        log.warning("%s: earnings dates unavailable: %s", ticker, exc)
        return _empty_earnings()
    if raw is None or raw.empty:
        return _empty_earnings()

    try:
        idx = pd.DatetimeIndex(raw.index)
        dates = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
        df = pd.DataFrame({
            "date_utc": dates,
            "eps_estimate": pd.to_numeric(raw.get("EPS Estimate"), errors="coerce").to_numpy(dtype="float64"),
            "eps_reported": pd.to_numeric(raw.get("Reported EPS"), errors="coerce").to_numpy(dtype="float64"),
            "surprise_pct": pd.to_numeric(raw.get("Surprise(%)"), errors="coerce").to_numpy(dtype="float64"),
        })
        return df.dropna(subset=["date_utc"]).sort_values("date_utc").reset_index(drop=True)
    except Exception as exc:
        log.warning("%s: failed parsing earnings dates: %s", ticker, exc)
        return _empty_earnings()


@ttl_cache(config.REFRESH_NEWS_SECONDS)
def get_ticker_news(ticker: str, limit: int = 200) -> pd.DataFrame:
    """Headlines fetched for one ticker, for chart markers (cached like the feed).

    The side-rail feed keeps only the newest 60 headlines across all 11
    stocks (often under a day of news), so the chart asks for this ticker's
    own history instead. Index tickers like ``^VIX`` have no company news.
    """
    if not ticker or ticker.startswith("^"):
        return pd.DataFrame()
    return get_news_feed([ticker], limit=limit)


def news_in_window(
    news: pd.DataFrame,
    ticker: str,
    start_utc: Any,
    end_utc: Any,
) -> pd.DataFrame:
    """Filter news rows tagged with ``ticker`` published in ``[start_utc, end_utc]``.

    Pure helper: tolerates empty frames or missing columns by returning an
    empty frame rather than raising.
    """
    if news is None or news.empty or not ticker:
        return pd.DataFrame()
    if "published_utc" not in news.columns or "related" not in news.columns:
        return pd.DataFrame()

    start_ts = _to_utc_timestamp(start_utc)
    end_ts = _to_utc_timestamp(end_utc)
    if start_ts is None or end_ts is None or start_ts > end_ts:
        return news.iloc[0:0].copy()

    def _has_ticker(rel: Any) -> bool:
        return isinstance(rel, (list, tuple, set)) and ticker in rel

    pub_utc = news["published_utc"].apply(_to_utc_timestamp)
    in_range = pub_utc.apply(lambda ts: ts is not None and start_ts <= ts <= end_ts)
    mentions = news["related"].apply(_has_ticker)
    return news.loc[mentions & in_range].copy()


def snap_to_bars(times_utc: Iterable[Any], bar_index: pd.DatetimeIndex) -> list[int]:
    """Return the bar position each UTC event time falls into.

    Maps each event to the last bar whose start timestamp is ``<= event_time``.
    Events occurring strictly before the first bar return ``-1`` so the caller
    can drop them instead of pinning past news onto the opening bar.
    """
    times = list(times_utc)
    if not times or bar_index is None or len(bar_index) == 0:
        return [-1 for _ in times]

    idx = bar_index.tz_localize("UTC") if bar_index.tz is None else bar_index.tz_convert("UTC")
    bar_ns = idx.as_unit("ns").asi8
    order = np.argsort(bar_ns)
    sorted_ns = bar_ns[order]

    positions: list[int] = []
    for raw_t in times:
        ts = _to_utc_timestamp(raw_t)
        if ts is None:
            positions.append(-1)
            continue
        ev_ns = ts.tz_convert("UTC").as_unit("ns").value
        pos = int(np.searchsorted(sorted_ns, ev_ns, side="right")) - 1
        positions.append(int(order[pos]) if pos >= 0 else -1)
    return positions


if __name__ == "__main__":
    sample_bars = pd.date_range("2026-05-01 13:30", periods=4, freq="5min", tz="UTC")
    sample_events = [
        pd.Timestamp("2026-05-01 13:25", tz="UTC"),  # before first bar -> -1
        pd.Timestamp("2026-05-01 13:32", tz="UTC"),  # inside bar 0
        pd.Timestamp("2026-05-01 13:40", tz="UTC"),  # exact start of bar 2
        pd.Timestamp("2026-05-01 14:15", tz="UTC"),  # after last bar -> 3
    ]
    print("Bar index:", [t.strftime("%H:%M") for t in sample_bars])
    print("Snapped  :", snap_to_bars(sample_events, sample_bars))
    print("VIX earn :", len(get_earnings_dates("^VIX")), "rows (expected 0)")
    print("QQQ earn :", len(get_earnings_dates("QQQ")), "rows (expected 0)")
