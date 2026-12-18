"""Fetch and normalise headlines from Yahoo Finance via ``yfinance``.

``yfinance`` has returned two distinct payload shapes across versions:
  1. Legacy flat dicts: ``{title, publisher, link, providerPublishTime}``
  2. Newer nested dicts: ``{id, content: {title, pubDate, provider: {displayName},
     canonicalUrl: {url}, ...}}``

Both formats are normalised into one schema with timezone-aware UTC timestamps.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import yfinance as yf

from utils.logging_setup import get_logger
from utils.timeutils import UTC

log = get_logger(__name__)


def _parse_iso_utc(raw: str) -> datetime | None:
    """Parse an ISO-8601 timestamp string into an aware UTC datetime."""
    text = raw.strip()
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def normalise_yahoo_item(item: Any, ticker: str) -> dict[str, Any] | None:
    """Normalise one Yahoo news entry (legacy or nested). None if malformed."""
    if not isinstance(item, dict):
        log.debug("%s: skipping non-dict yahoo news item: %r", ticker, item)
        return None

    try:
        if isinstance(item.get("content"), dict):
            content = item["content"]
            title = str(content.get("title") or "").strip()
            provider = content.get("provider") or {}
            publisher = str(provider.get("displayName") or "Yahoo Finance").strip()
            url_obj = content.get("canonicalUrl") or content.get("clickThroughUrl") or {}
            url = str(url_obj.get("url") or "").strip()
            pub_raw = content.get("pubDate") or content.get("displayTime")
            if not pub_raw:
                raise ValueError("missing pubDate")
            published_utc = _parse_iso_utc(str(pub_raw))
        else:
            title = str(item.get("title") or "").strip()
            publisher = str(item.get("publisher") or "Yahoo Finance").strip()
            url = str(item.get("link") or "").strip()
            epoch = item.get("providerPublishTime")
            if epoch is None:
                raise ValueError("missing providerPublishTime")
            published_utc = datetime.fromtimestamp(float(epoch), tz=UTC)

        if not title or published_utc is None:
            raise ValueError("empty title or timestamp")

        return {
            "title": title,
            "publisher": publisher,
            "url": url,
            "published_utc": published_utc,
            "ticker": ticker,
            "source": "yahoo",
        }
    except Exception as exc:
        log.debug("%s: skipping malformed yahoo news item (%s)", ticker, exc)
        return None


def fetch_yahoo_news(ticker: str) -> list[dict[str, Any]]:
    """Fetch and normalise recent Yahoo Finance headlines for ``ticker``."""
    try:
        raw_items = yf.Ticker(ticker).news or []
    except Exception as exc:
        log.warning("%s: yahoo news fetch failed (%s)", ticker, exc)
        return []

    out: list[dict[str, Any]] = []
    for item in raw_items:
        norm = normalise_yahoo_item(item, ticker)
        if norm is not None:
            out.append(norm)
    return out
