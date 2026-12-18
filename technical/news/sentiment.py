"""Headline sentiment scoring using VADER (rule-based lexicon).

Important limits to teach students:
  - VADER was trained on social-media text, NOT financial filings or earnings
    calls. Domain words like "liability", "headwind", or "cut" can be misread.
  - Sarcasm, double negatives, and mixed headlines ("beats estimates, guides
    lower") often fool bag-of-words rules — a stock can fall sharply on a
    headline VADER labels positive.
  - Always treat sentiment scores as rough exploratory features alongside
    price reaction, never as standalone trading signals.
"""

from __future__ import annotations

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

_ANALYZER = SentimentIntensityAnalyzer()

POSITIVE_THRESHOLD = 0.05
NEGATIVE_THRESHOLD = -0.05


def sentiment_label(compound: float) -> str:
    """Bucket a VADER compound score in [-1, 1] into positive/neutral/negative."""
    if compound >= POSITIVE_THRESHOLD:
        return "positive"
    if compound <= NEGATIVE_THRESHOLD:
        return "negative"
    return "neutral"


def score_sentiment(text: str | None) -> tuple[float, str]:
    """Return ``(compound_score, label)`` for a headline using VADER."""
    if not text or not text.strip():
        return 0.0, "neutral"
    compound = float(_ANALYZER.polarity_scores(text)["compound"])
    return compound, sentiment_label(compound)
