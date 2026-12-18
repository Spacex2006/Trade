"""LiveFeed must mark today's backlog as warm-up and only trade on new bars."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd

from bot.feed import LiveFeed

START = datetime(2026, 3, 2, 15, 0, tzinfo=timezone.utc)  # a Monday, market open


def _bars(n: int) -> pd.DataFrame:
    idx = pd.DatetimeIndex([START + timedelta(minutes=i) for i in range(n)])
    return pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0,
                         "close": 100.0, "volume": 1000.0}, index=idx)


class FakeProvider:
    """Returns 3 bars on the first poll, then 5 (two new minutes)."""

    def __init__(self) -> None:
        self.calls = 0

    def get_intraday(self, ticker: str, interval: str = "1m",
                     period: str = "1d") -> pd.DataFrame:
        self.calls += 1
        return _bars(3 if self.calls == 1 else 5)


def test_backlog_is_warmup_and_new_bars_are_tradable() -> None:
    times = iter([START + timedelta(minutes=10)] * 2)
    feed = LiveFeed(FakeProvider(), "NVDA", poll_seconds=1,
                    clock=lambda: next(times), sleep_fn=lambda s: None,
                    max_polls=2)
    bars = list(feed)
    assert [b.warmup for b in bars] == [True, True, True, False, False]
    # No duplicates: each minute is delivered exactly once.
    assert len({b.timestamp for b in bars}) == 5
