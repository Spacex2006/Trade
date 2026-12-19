"""Unit tests for news and earnings alignment helpers (no network calls)."""

from __future__ import annotations

import pandas as pd
import pytest

from dashboard import events
from dashboard.events import EARNINGS_COLUMNS, get_earnings_dates, news_in_window, snap_to_bars


def _sample_news() -> pd.DataFrame:
    return pd.DataFrame([
        {
            "title": "NVDA launches next-gen GPU",
            "publisher": "Wire",
            "url": "https://example.com/1",
            "published_utc": pd.Timestamp("2026-05-01 13:32", tz="UTC"),
            "related": ["NVDA", "AMD"],
            "tags": ["rival_launches"],
            "sentiment_label": "positive",
        },
        {
            "title": "Before window NVDA headline",
            "publisher": "Wire",
            "url": "https://example.com/2",
            "published_utc": pd.Timestamp("2026-05-01 12:00", tz="UTC"),
            "related": ["NVDA"],
            "tags": [],
            "sentiment_label": "neutral",
        },
        {
            "title": "TSM foundry update",
            "publisher": "Wire",
            "url": "https://example.com/3",
            "published_utc": pd.Timestamp("2026-05-01 13:45", tz="UTC"),
            "related": ["TSM"],
            "tags": ["supply_bottlenecks"],
            "sentiment_label": "negative",
        },
        {
            "title": "NVDA after window",
            "publisher": "Wire",
            "url": "https://example.com/4",
            "published_utc": pd.Timestamp("2026-05-01 16:00", tz="UTC"),
            "related": ["NVDA"],
            "tags": [],
            "sentiment_label": "neutral",
        },
    ])


def test_news_in_window_filters_ticker_and_bounds() -> None:
    news = _sample_news()
    start = pd.Timestamp("2026-05-01 13:30", tz="UTC")
    end = pd.Timestamp("2026-05-01 14:00", tz="UTC")
    out = news_in_window(news, "NVDA", start, end)
    assert list(out["url"]) == ["https://example.com/1"]

    # Boundary timestamps are inclusive.
    out_edge = news_in_window(
        news,
        "NVDA",
        pd.Timestamp("2026-05-01 12:00", tz="UTC"),
        pd.Timestamp("2026-05-01 16:00", tz="UTC"),
    )
    assert len(out_edge) == 3


def test_news_in_window_handles_empty_and_missing_columns() -> None:
    start = pd.Timestamp("2026-05-01 13:30", tz="UTC")
    end = pd.Timestamp("2026-05-01 14:00", tz="UTC")
    assert news_in_window(pd.DataFrame(), "NVDA", start, end).empty
    assert news_in_window(pd.DataFrame({"title": ["x"]}), "NVDA", start, end).empty


def test_snap_to_bars_alignment_and_before_first_bar() -> None:
    bars = pd.date_range("2026-05-01 13:30", periods=4, freq="5min", tz="UTC")
    times = [
        pd.Timestamp("2026-05-01 13:29:59", tz="UTC"),  # before first bar
        pd.Timestamp("2026-05-01 13:30:00", tz="UTC"),  # exact start of bar 0
        pd.Timestamp("2026-05-01 13:34:59", tz="UTC"),  # inside bar 0
        pd.Timestamp("2026-05-01 13:40:00", tz="UTC"),  # exact start of bar 2
        pd.Timestamp("2026-05-01 15:00:00", tz="UTC"),  # after last bar -> bar 3
    ]
    assert snap_to_bars(times, bars) == [-1, 0, 0, 2, 3]
    assert snap_to_bars(times, pd.DatetimeIndex([], tz="UTC")) == [-1] * len(times)


@pytest.mark.parametrize("ticker", ["^VIX", "^GSPC", "QQQ", "SPY"])
def test_earnings_dates_skip_indices_and_etfs_without_network(
    monkeypatch: pytest.MonkeyPatch, ticker: str
) -> None:
    def _boom(*_args, **_kwargs):
        raise AssertionError("yfinance should not be called for indices/ETFs")

    monkeypatch.setattr(events.yf, "Ticker", _boom)
    get_earnings_dates.clear()
    df = get_earnings_dates(ticker)
    assert df.empty
    assert tuple(df.columns) == EARNINGS_COLUMNS
