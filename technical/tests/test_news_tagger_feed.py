"""Unit tests for news tagging, Yahoo format normalisation, and feed rules."""

from __future__ import annotations

from datetime import date, datetime

from news.feed import build_news_frame
from news.tagger import tag_catalysts
from news.yahoo_news import normalise_yahoo_item
from utils.timeutils import ET, UTC


def test_word_boundary_tagging() -> None:
    # "this" must NOT trigger "bis" in export_rules_tariffs.
    assert tag_catalysts("This week looks calm for markets") == []
    tags = tag_catalysts("BIS announces new China tariff rules on chips")
    assert "export_rules_tariffs" in tags
    multi = tag_catalysts("Earnings guidance raised amid HBM shortage")
    assert multi == ["earnings_guidance", "supply_bottlenecks"]


def test_yahoo_old_and_new_formats_normalise() -> None:
    legacy = {
        "title": "NVDA beats quarterly results",
        "publisher": "Wire A",
        "link": "https://example.com/1",
        "providerPublishTime": 1766000000,
    }
    nested = {
        "id": "abc",
        "content": {
            "title": "TSM expands CoWoS capacity",
            "pubDate": "2026-12-18T15:30:00Z",
            "provider": {"displayName": "Wire B"},
            "canonicalUrl": {"url": "https://example.com/2"},
        },
    }
    n_old = normalise_yahoo_item(legacy, "NVDA")
    n_new = normalise_yahoo_item(nested, "TSM")
    assert n_old is not None and n_old["source"] == "yahoo" and n_old["published_utc"].tzinfo == UTC
    assert n_new is not None and n_new["publisher"] == "Wire B" and n_new["url"] == "https://example.com/2"
    assert normalise_yahoo_item({"broken": True}, "NVDA") is None


def test_feed_dedup_and_sunday_night_trade_date() -> None:
    # Sunday 22:00 ET belongs to Monday's trade date.
    sunday_22_et = datetime(2026, 12, 20, 22, 0, tzinfo=ET).astimezone(UTC)
    monday_09_et = datetime(2026, 12, 21, 9, 0, tzinfo=ET).astimezone(UTC)

    items = [
        {
            "title": "NVDA raises revenue outlook!",
            "publisher": "Older Source",
            "url": "https://example.com/a",
            "published_utc": sunday_22_et,
            "ticker": "NVDA",
            "source": "yahoo",
        },
        {
            "title": "nvda raises revenue outlook",
            "publisher": "Newer Source",
            "url": "https://example.com/b",
            "published_utc": monday_09_et,
            "ticker": "AMD",
            "source": "finnhub",
        },
        {
            "title": "Sunday night China export ban update on NVDA",
            "publisher": "Wire",
            "url": "https://example.com/c",
            "published_utc": sunday_22_et,
            "ticker": "NVDA",
            "source": "yahoo",
        },
    ]
    df = build_news_frame(items, limit=10)
    assert len(df) == 2  # duplicate title collapsed
    assert df.loc[0, "publisher"] == "Newer Source"  # newest kept
    assert df.loc[1, "trade_date"] == date(2026, 12, 21)  # Sun 22:00 ET -> Mon
    assert df.loc[1, "session"] == "overnight"
    assert "export_rules_tariffs" in df.loc[1, "tags"]
    assert "NVDA" in df.loc[1, "related"]
