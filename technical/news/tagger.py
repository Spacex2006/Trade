"""Keyword-based catalyst tagger using word-boundary regular expressions.

Why word boundaries matter: naive substring matching causes short keywords
like ``"bis"`` (Bureau of Industry and Security) to match inside everyday
words like ``"this"`` or ``"bison"``, flooding the feed with false tags.
This simple rule-based tagger is intentionally transparent so students can
inspect and audit every match before trusting automated labels.
"""

from __future__ import annotations

import re

import config

_COMPILED_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    category: [
        re.compile(rf"\b{re.escape(keyword.strip().lower())}\b", re.IGNORECASE)
        for keyword in keywords
        if keyword.strip()
    ]
    for category, keywords in config.CATALYST_KEYWORDS.items()
}


def tag_catalysts(text: str | None) -> list[str]:
    """Return sorted unique catalyst categories matched inside ``text``."""
    if not text:
        return []
    matched = [
        category
        for category, patterns in _COMPILED_PATTERNS.items()
        if any(pattern.search(text) for pattern in patterns)
    ]
    return sorted(matched)
