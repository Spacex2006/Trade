"""Merged, de-duplicated, session-tagged live news feed.

Why tag every headline with ``session`` and ``trade_date``?
  In 23/5 US equity markets, a headline published at Sunday 22:00 ET belongs
  to Monday's trading session and trade date, NOT Sunday's. Proper alignment
  prevents look-ahead bias when studying how prices react to news.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import Any

import pandas as pd

import config
from news.finnhub_news import fetch_finnhub_news
from news.sentiment import score_sentiment
from news.tagger import tag_catalysts
from news.yahoo_news import fetch_yahoo_news
from utils.sessions import classify_us_session, trade_date

FEED_COLUMNS: tuple[str, ...] = (
    "title",
    "publisher",
    "url",
    "published_utc",
    "ticker",
    "source",
    "tags",
    "sentiment",
    "sentiment_label",
    "trade_date",
    "session",
    "related",
)

_PUNCT_RE = re.compile(r"[^a-z0-9\s]")
_SPACE_RE = re.compile(r"\s+")
_TICKER_PATTERNS: dict[str, re.Pattern[str]] = {
    t: re.compile(
        r"\b(?:" + "|".join(re.escape(n) for n in [t.lstrip("^")] + config.NEWS_ALIASES.get(t, [])) + r")\b",
        re.IGNORECASE,
    )
    for t in config.UNIVERSE
}


def _normalise_title(title: str) -> str:
    """Lowercase and strip punctuation for robust duplicate detection."""
    cleaned = _PUNCT_RE.sub("", title.lower())
    return _SPACE_RE.sub(" ", cleaned).strip()


def _related_tickers(title: str, origin_ticker: str) -> list[str]:
    """Universe tickers whose symbol or company name appears in ``title``, plus origin."""
    found = {origin_ticker} if origin_ticker else set()
    for sym, pattern in _TICKER_PATTERNS.items():
        if pattern.search(title):
            found.add(sym)
    return sorted(found)


def build_news_frame(items: Iterable[dict[str, Any]], limit: int = 60) -> pd.DataFrame:
    """De-duplicate, sort newest first, and enrich normalised news items."""
    rows: list[dict[str, Any]] = []
    for raw in items:
        title = str(raw.get("title") or "").strip()
        ts = raw.get("published_utc")
        if not title or ts is None:
            continue
        score, label = score_sentiment(title)
        origin = str(raw.get("ticker") or "")
        rows.append(
            {
                "title": title,
                "publisher": str(raw.get("publisher") or ""),
                "url": str(raw.get("url") or ""),
                "published_utc": ts,
                "ticker": origin,
                "source": str(raw.get("source") or ""),
                "tags": tag_catalysts(title),
                "sentiment": score,
                "sentiment_label": label,
                "trade_date": trade_date(ts, venue="exchange"),
                "session": classify_us_session(ts, venue="exchange"),
                "related": _related_tickers(title, origin),
                "_norm_title": _normalise_title(title),
            }
        )

    if not rows:
        return pd.DataFrame(columns=list(FEED_COLUMNS))

    df = pd.DataFrame(rows)
    df = df.sort_values("published_utc", ascending=False)
    df = df.drop_duplicates(subset=["_norm_title"], keep="first")
    df = df.drop(columns=["_norm_title"]).head(limit).reset_index(drop=True)
    return df.loc[:, list(FEED_COLUMNS)]


def get_news_feed(tickers: Sequence[str], limit: int = 60) -> pd.DataFrame:
    """Fetch, merge, de-duplicate, and enrich headlines for ``tickers``."""
    collected: list[dict[str, Any]] = []
    for ticker in tickers:
        collected.extend(fetch_yahoo_news(ticker))
        collected.extend(fetch_finnhub_news(ticker, days=3))
    return build_news_frame(collected, limit=limit)
