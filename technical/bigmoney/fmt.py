"""Indian-style number formatting for the Big Money Tracker.

Indian markets quote money in lakhs and crores (1 crore = 1,00,00,000 rupees
= 10 million) and group digits as 12,34,567, so a marketer reads "₹1,779 Cr"
at a glance where "17.8 billion" would need converting.
"""

from __future__ import annotations

import math


def _indian_commas(num_int: int) -> str:
    """Format a non-negative integer using Indian grouping (e.g. 12,34,567)."""
    s = str(abs(num_int))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.append(head[-2:])
        head = head[:-2]
    if head:
        groups.append(head)
    return ",".join(reversed(groups)) + "," + tail


def fmt_cr(x: float | None) -> str:
    """Format rupees crore in Indian style: ``₹1,234 Cr`` or ``₹12.3 Cr``."""
    if x is None or not math.isfinite(float(x)):
        return "—"
    val = float(x)
    sign = "-" if val < 0 else ""
    av = abs(val)
    if av >= 100:
        return f"{sign}₹{_indian_commas(round(av))} Cr"
    return f"{sign}₹{av:.1f} Cr"


def fmt_ratio(x: float | None) -> str:
    """Format a volume/turnover multiple as ``3.4×``."""
    if x is None or not math.isfinite(float(x)):
        return "—"
    return f"{float(x):.1f}×"


if __name__ == "__main__":
    print(fmt_cr(1779.3), fmt_cr(12.34), fmt_ratio(3.42), _indian_commas(1234567))
