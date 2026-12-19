"""Cached historical bar provider for the Replay & Prediction Quiz tab.

Why separate from the live 1D/5D refresh?
  Replay uses deeper regular-session histories (60 days of 5-minute bars or
  2 years of daily bars) that change slowly. Caching one batch call per mode
  for an hour keeps switching tickers instant and respects Yahoo rate limits.
"""

from __future__ import annotations

import pandas as pd

import config
from dashboard.cache import ttl_cache
from data.yahoo_batch import get_daily_batch, get_intraday_batch

REPLAY_TTL_SECONDS = 3600


@ttl_cache(REPLAY_TTL_SECONDS)
def _intraday_replay_batch() -> dict[str, pd.DataFrame]:
    """Fetch 60 days of regular-session 5-minute bars for the universe."""
    return get_intraday_batch(
        config.UNIVERSE,
        prepost=False,
        period="60d",
        interval="5m",
    )


@ttl_cache(REPLAY_TTL_SECONDS)
def _daily_replay_batch() -> dict[str, pd.DataFrame]:
    """Fetch 2 years of daily adjusted bars for the universe."""
    return get_daily_batch(config.UNIVERSE, period="2y", interval="1d")


def get_replay_bars(ticker: str, mode: str) -> pd.DataFrame:
    """Return replay OHLCV bars for ``ticker`` in ``mode`` ('intraday'|'daily')."""
    if mode == "intraday":
        batch = _intraday_replay_batch()
    elif mode == "daily":
        batch = _daily_replay_batch()
    else:
        raise ValueError(f"Unknown replay mode: {mode!r}")
    frame = batch.get(ticker)
    if frame is None or frame.empty:
        return pd.DataFrame()
    return frame.copy()


if __name__ == "__main__":
    for m in ("intraday", "daily"):
        bars = get_replay_bars("NVDA", m)
        print(m, len(bars), "bars")
