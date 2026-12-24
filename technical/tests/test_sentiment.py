"""Finance-aware headline tone: cases plain VADER gets wrong."""

from __future__ import annotations

import pytest

from news.sentiment import score_sentiment


@pytest.mark.parametrize("headline, expected", [
    ("FDA Accepts Merck, Moderna's Filing for Personalized Cancer Therapy", "positive"),  # 'cancer' is the topic
    ("Cipla gets USFDA approval for generic inhaler", "positive"),
    ("Nvidia crushes earnings expectations", "positive"),
    ("Nvidia beats estimates and raises guidance", "positive"),
    ("USFDA issues warning letter to Lupin plant, shares tumble", "negative"),
    ("Sun Pharma Q3 profit misses estimates", "negative"),
    ("Analyst downgrades Lupin after FDA warning letter", "negative"),
    ("Cipla to hold board meeting on Friday", "neutral"),
])
def test_finance_headlines(headline: str, expected: str) -> None:
    assert score_sentiment(headline)[1] == expected


def test_empty_headline_is_neutral() -> None:
    assert score_sentiment("") == (0.0, "neutral")


def test_tariff_words_take_their_tone_from_context() -> None:
    assert score_sentiment("Trump: You Do Business in India, There's No More Tariffs.")[1] != "negative"
    assert score_sentiment("Pharma stocks slump as US slaps new tariffs on generics")[1] == "negative"
