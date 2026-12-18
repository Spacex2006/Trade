"""Optional Finnhub company news fetcher (free-tier rate-limit aware).

Finnhub enriches Yahoo's feed with broader press releases and wire stories,
but requires an API key in ``api_keys.txt``. If no key is configured, this
module quietly returns an empty list so the dashboard works out of the box.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta
from typing import Any

import config
from utils.logging_setup import get_logger
from utils.timeutils import UTC, now_utc

log = get_logger(__name__)

_RATE_LOCK = threading.Lock()
_LAST_CALL_MONOTONIC = 0.0
_MIN_INTERVAL = 60.0 / max(config.FINNHUB_CALLS_PER_MINUTE, 1)


def _respect_rate_limit() -> None:
    """Space out requests so we stay below ``FINNHUB_CALLS_PER_MINUTE``."""
    global _LAST_CALL_MONOTONIC
    with _RATE_LOCK:
        elapsed = time.monotonic() - _LAST_CALL_MONOTONIC
        wait = _MIN_INTERVAL - elapsed
        if wait > 0:
            time.sleep(wait)
        _LAST_CALL_MONOTONIC = time.monotonic()


def fetch_finnhub_news(ticker: str, days: int = 3) -> list[dict[str, Any]]:
    """Fetch company news for the last ``days`` days from Finnhub."""
    if not config.FINNHUB_API_KEY:
        log.debug("%s: FINNHUB_API_KEY not set; skipping Finnhub news", ticker)
        return []
    if ticker.startswith("^"):
        # Finnhub company_news expects equities/ETFs, not index symbols like ^VIX.
        return []

    try:
        import finnhub

        client = finnhub.Client(api_key=config.FINNHUB_API_KEY)
        end = now_utc().date()
        start = end - timedelta(days=days)
        _respect_rate_limit()
        raw_items = client.company_news(
            ticker,
            _from=start.isoformat(),
            to=end.isoformat(),
        ) or []
    except Exception as exc:
        log.warning("%s: finnhub news fetch failed (%s)", ticker, exc)
        return []

    out: list[dict[str, Any]] = []
    for item in raw_items:
        try:
            title = str(item.get("headline") or "").strip()
            epoch = item.get("datetime")
            if not title or epoch is None:
                continue
            out.append(
                {
                    "title": title,
                    "publisher": str(item.get("source") or "Finnhub").strip(),
                    "url": str(item.get("url") or "").strip(),
                    "published_utc": datetime.fromtimestamp(float(epoch), tz=UTC),
                    "ticker": ticker,
                    "source": "finnhub",
                }
            )
        except Exception as exc:
            log.debug("%s: skipping malformed finnhub item (%s)", ticker, exc)
    return out
