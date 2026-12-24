"""Pharma headlines for the Cipla desk: Yahoo news, catalyst tags, sentiment.

Tags are plain keyword matches from `cipla.settings.CATALYST_KEYWORDS`, kept
simple on purpose so we can count how often they are wrong before trusting them.
"""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from cipla import settings as S
from dashboard.cache import ttl_cache
from news.sentiment import score_sentiment
from news.yahoo_news import fetch_yahoo_news

STOCK_TICKERS: list[str] = [S.CORE] + S.PEERS
_CLEAN_RE = re.compile(r"[^a-z0-9\s]")


def tag_pharma(text: str) -> list[str]:
    """Tag a headline with matching pharma catalyst categories (substring match)."""
    low = (text or "").lower()
    return [cat for cat, words in S.CATALYST_KEYWORDS.items() if any(w in low for w in words)]


def _related(title: str, origin: str) -> list[str]:
    """Universe tickers whose symbol or company name appears in ``title``, plus origin."""
    low, found = title.lower(), ({origin} if origin else set())
    for sym in S.UNIVERSE:
        names = [sym.replace(".NS", "").lstrip("^").lower()] + S.NEWS_ALIASES.get(sym, [])
        if any(re.search(rf"\b{re.escape(n)}\b", low) for n in names):
            found.add(sym)
    return sorted(found)


@ttl_cache(300)
def get_news(limit: int = 60) -> pd.DataFrame:
    """Fetch, de-duplicate, tag, and sentiment-score Yahoo headlines for pharma stocks."""
    cols = ["title", "publisher", "url", "published_utc", "ticker", "source", "tags", "sentiment", "sentiment_label", "related"]
    rows: list[dict[str, Any]] = []
    for ticker in STOCK_TICKERS:
        for item in fetch_yahoo_news(ticker):
            title = str(item.get("title") or "").strip()
            if not title or item.get("published_utc") is None:
                continue
            score, label = score_sentiment(title)
            rows.append({**item, "title": title, "tags": tag_pharma(title), "sentiment": score,
                         "sentiment_label": label, "related": _related(title, item["ticker"]),
                         "_norm": " ".join(_CLEAN_RE.sub("", title.lower()).split())})
    if not rows:
        return pd.DataFrame(columns=cols)
    return pd.DataFrame(rows).sort_values("published_utc", ascending=False).drop_duplicates("_norm").head(limit)[cols].reset_index(drop=True)


if __name__ == "__main__":
    print("tag_pharma demo:", tag_pharma("USFDA issues warning letter to Cipla plant"))
