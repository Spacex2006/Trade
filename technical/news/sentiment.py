"""Headline tone scoring: VADER plus a small finance word list.

VADER is a rule-based word list built for social media. Out of the box it
misreads market headlines: "FDA accepts filing for cancer therapy" scores
negative because of "cancer", and "beats" or "upgrade" barely register. We
fix the worst cases by overriding word scores with a short, readable finance
lexicon (in the spirit of the Loughran-McDonald finance dictionary):

  - market-positive words (beats, upgrade, approval, surges, record...)
  - market-negative words (misses, downgrade, plunges, recall, probe...)
  - medical and topic words set to neutral (cancer, disease, war...), because
    in pharma and tech news they name the subject, not the tone.

Limits to teach: this is still a bag of words. It cannot read "beats
estimates, guides lower", sarcasm or clickbait ("What doubters missed").
The dot shows the *tone of the words*, not whether the news is good for the
stock; price reaction is the real test. Weak scores (|score| < 0.2) are shown
as neutral because they are mostly noise.
"""

from __future__ import annotations

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

# VADER word scores run roughly from -4 (very negative) to +4.
FINANCE_LEXICON: dict[str, float] = {
    # market-positive
    "beat": 2.0, "beats": 2.0, "tops": 1.5, "upgrade": 2.0, "upgrades": 2.0, "upgraded": 2.0,
    "outperform": 2.0, "outperforms": 2.0, "bullish": 2.0, "rally": 1.5, "rallies": 1.5,
    "surge": 2.0, "surges": 2.0, "soar": 2.2, "soars": 2.2, "jumps": 1.8, "climbs": 1.5, "beating": 1.5, "crushes": 2.0,
    "gains": 1.5, "record": 1.2, "upside": 1.5, "approval": 2.0, "approves": 2.0,
    "approved": 2.0, "accepts": 1.5, "clears": 1.5, "launches": 1.0, "wins": 2.0,
    "raises": 1.0, "expands": 1.0, "breakout": 1.5, "buyback": 1.5, "dividend": 1.0,
    # market-negative
    "miss": -2.0, "misses": -2.0, "downgrade": -2.0, "downgrades": -2.0, "downgraded": -2.0,
    "underperform": -2.0, "bearish": -2.0, "plunge": -2.5, "plunges": -2.5, "slump": -2.0,
    "slumps": -2.0, "tumble": -2.2, "tumbles": -2.2, "warning": -1.5, "sinks": -2.0, "slides": -1.5, "selloff": -2.0,
    "cut": -1.2, "cuts": -1.2, "recall": -2.0, "recalls": -2.0, "probe": -1.5,
    "lawsuit": -1.5, "penalty": -1.5,
    "ban": -1.8, "downside": -1.5, "headwind": -1.5, "headwinds": -1.5, "layoffs": -1.8,
    "bankruptcy": -3.0, "default": -2.0,
    # topic words that name the subject, not the tone
    "cancer": 0.0, "tumor": 0.0, "disease": 0.0, "diseases": 0.0, "infection": 0.0,
    "tariff": 0.0, "tariffs": 0.0,  # good or bad depends on who pays: let other words decide
    "no": 0.0,  # VADER scores a bare "no" as negative (social-media style); its negation rule still applies
    "obesity": 0.0, "pain": 0.0, "profit": 0.5, "profits": 0.5, "war": -0.5, "doubters": 0.0, "crush": 0.0,
}

_ANALYZER = SentimentIntensityAnalyzer()
_ANALYZER.lexicon.update(FINANCE_LEXICON)

POSITIVE_THRESHOLD = 0.2
NEGATIVE_THRESHOLD = -0.2


def sentiment_label(compound: float) -> str:
    """Bucket a compound score in [-1, 1]; |score| < 0.2 counts as neutral."""
    if compound >= POSITIVE_THRESHOLD:
        return "positive"
    if compound <= NEGATIVE_THRESHOLD:
        return "negative"
    return "neutral"


def score_sentiment(text: str | None) -> tuple[float, str]:
    """Return ``(compound_score, label)`` for a headline."""
    if not text or not text.strip():
        return 0.0, "neutral"
    compound = float(_ANALYZER.polarity_scores(text)["compound"])
    return compound, sentiment_label(compound)


if __name__ == "__main__":
    for h in ("FDA Accepts Merck, Moderna's Filing for Personalized Cancer Therapy",
              "Nvidia beats estimates and raises guidance", "Analyst downgrades Lupin after FDA warning letter",
              "Missed Aurobindo Pharma's Rally? What Early Buyers Saw"):
        print(f"{score_sentiment(h)[0]:+.2f} {score_sentiment(h)[1]:<8} {h}")
