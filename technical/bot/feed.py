"""Market-data feeds yielding completed 1-minute :class:`Bar` objects.

Two feeds share the exact same interface (an iterator of ``Bar``):
- :class:`LiveFeed` polls a :class:`PriceProvider` every N seconds and yields
  only newly COMPLETED 1-minute bars.
- :class:`ReplayFeed` replays the most recent full session of 1-minute bars at
  a chosen speed, ideal for demos and practice when the market is closed.

Why ignore the still-forming current minute?
A 1-minute candle labeled 14:30 covers 14:30:00 through 14:30:59. Until that
minute ends, its high, low, close and volume are still changing. Acting on a
bar mid-minute causes signals that flicker on and off and makes live trading
diverge from replays and backtests.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import datetime, timedelta

import pandas as pd

from bot.models import Bar
from data.base_provider import PriceProvider
from utils.logging_setup import get_logger
from utils.timeutils import now_utc, to_et, to_utc

log = get_logger(__name__)

FULL_SESSION_MIN_BARS = 300  # regular session is ~390 one-minute bars


def _completed_bars(df: pd.DataFrame, now: datetime) -> pd.DataFrame:
    """Keep only 1-minute bars whose minute has finished forming."""
    if df.empty:
        return df
    cutoff = to_utc(now) - timedelta(minutes=1)
    idx_utc = pd.DatetimeIndex(df.index).tz_convert("UTC")
    return df.loc[idx_utc <= cutoff]


def _row_to_bar(ts: pd.Timestamp, row: pd.Series) -> Bar | None:
    """Convert one OHLCV row into a :class:`Bar`, or None if invalid."""
    values = [float(row[col]) for col in ("open", "high", "low", "close")]
    if not all(math.isfinite(v) and v > 0 for v in values):
        log.warning("Skipping invalid bar at %s: OHLC=%s", ts, values)
        return None
    raw_vol = float(row.get("volume", 0.0))
    volume = raw_vol if math.isfinite(raw_vol) and raw_vol >= 0 else 0.0
    return Bar(
        timestamp=to_utc(ts.to_pydatetime()),
        open=values[0],
        high=values[1],
        low=values[2],
        close=values[3],
        volume=volume,
    )


def _select_latest_full_session(df: pd.DataFrame) -> pd.DataFrame:
    """Pick the most recent full trading session (by market calendar date)."""
    if df.empty:
        return df
    idx_utc = pd.DatetimeIndex(df.index).tz_convert("UTC")
    session_dates = [to_et(ts.to_pydatetime()).date() for ts in idx_utc]
    counts = pd.Series(session_dates).value_counts()

    full_dates = sorted(
        (d for d, count in counts.items() if count >= FULL_SESSION_MIN_BARS),
        reverse=True,
    )
    if full_dates:
        chosen = full_dates[0]
    else:
        # Fallback if history is short: pick the fullest (then latest) date.
        chosen = max(counts.items(), key=lambda item: (item[1], item[0]))[0]

    mask = [d == chosen for d in session_dates]
    return df.loc[mask].sort_index()


class LiveFeed:
    """Poll a PriceProvider and yield only newly completed 1-minute bars."""

    def __init__(
        self,
        provider: PriceProvider,
        ticker: str,
        poll_seconds: float = 30.0,
        clock: Callable[[], datetime] = now_utc,
        sleep_fn: Callable[[float], None] = time.sleep,
        max_polls: int | None = None,
    ) -> None:
        if poll_seconds <= 0:
            raise ValueError("poll_seconds must be positive")
        self.provider = provider
        self.ticker = ticker.upper()
        self.poll_seconds = poll_seconds
        self.clock = clock
        self.sleep_fn = sleep_fn
        self.max_polls = max_polls
        self._last_ts: datetime | None = None

    def __iter__(self) -> Iterator[Bar]:
        polls = 0
        while self.max_polls is None or polls < self.max_polls:
            polls += 1
            try:
                raw = self.provider.get_intraday(self.ticker, interval="1m", period="1d")
            except Exception as exc:
                log.warning("%s: feed fetch failed (%s); retrying in %.1fs",
                            self.ticker, exc, self.poll_seconds)
                raw = pd.DataFrame()

            if raw is None or raw.empty:
                log.warning("%s: feed returned no bars; waiting %.1fs to retry",
                            self.ticker, self.poll_seconds)
            else:
                done = _completed_bars(raw.sort_index(), self.clock())
                # First download = everything that already happened today.
                backlog = self._last_ts is None
                for ts, row in done.iterrows():
                    ts_utc = to_utc(ts.to_pydatetime())
                    if self._last_ts is not None and ts_utc <= self._last_ts:
                        continue
                    bar = _row_to_bar(ts, row)
                    if bar is not None:
                        self._last_ts = ts_utc
                        yield replace(bar, warmup=True) if backlog else bar

            if self.max_polls is None or polls < self.max_polls:
                self.sleep_fn(self.poll_seconds)


class ReplayFeed:
    """Replay the most recent full session of 1-minute bars."""

    def __init__(
        self,
        provider: PriceProvider | None,
        ticker: str,
        speed: float = 0.05,
        period: str = "5d",
        bars: pd.DataFrame | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        if speed < 0:
            raise ValueError("speed must be non-negative")
        self.provider = provider
        self.ticker = ticker.upper()
        self.speed = speed
        self.period = period
        self._bars = bars
        self.sleep_fn = sleep_fn

    def _load_session(self) -> pd.DataFrame:
        if self._bars is not None:
            return _select_latest_full_session(self._bars)
        if self.provider is None:
            log.warning("%s: replay feed has neither bars nor provider", self.ticker)
            return pd.DataFrame()
        try:
            raw = self.provider.get_intraday(self.ticker, interval="1m", period=self.period)
        except Exception as exc:
            log.warning("%s: replay fetch failed (%s)", self.ticker, exc)
            return pd.DataFrame()
        if raw is None or raw.empty:
            log.warning("%s: replay feed received no bars", self.ticker)
            return pd.DataFrame()
        return _select_latest_full_session(raw)

    def __iter__(self) -> Iterator[Bar]:
        session = self._load_session()
        if session.empty:
            log.warning("%s: no replay bars available", self.ticker)
            return
        for ts, row in session.iterrows():
            bar = _row_to_bar(ts, row)
            if bar is not None:
                yield bar
                if self.speed > 0:
                    self.sleep_fn(self.speed)


if __name__ == "__main__":
    idx = pd.date_range("2025-01-02 14:30", periods=5, freq="1min", tz="UTC", name="timestamp")
    sample = pd.DataFrame(
        {"open": 100.0, "high": 101.0, "low": 99.5, "close": [100, 100.5, 101, 100.8, 101.2],
         "volume": 5_000.0},
        index=idx,
    )
    for b in ReplayFeed(None, "NVDA", speed=0.0, bars=sample):
        print(b)
