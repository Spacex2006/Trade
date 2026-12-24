"""Settings for the Cipla tracker: a separate universe next to the NVDA one.

Cipla is a large Indian pharmaceutical company listed on the National Stock
Exchange (NSE). Its business is mostly generic medicines: roughly a third of
revenue comes from India, a large slice from US generics (where US FDA
inspections and approvals matter a lot) and the rest from emerging markets.
That gives a very different "dependency graph" from NVDA: instead of
suppliers and hyperscaler customers, Cipla's price is driven by its pharma
peers, the Indian market as a whole, and regulators.

Nothing here touches the NVDA settings in `config.py`; shared things such as
cache folders and the trading-days constant are reused from there.
"""

from __future__ import annotations

from datetime import time
from zoneinfo import ZoneInfo

# --------------------------------------------------------------------------
# Universe (Yahoo Finance symbols: ".NS" = NSE listing, "^" = index)
# --------------------------------------------------------------------------
CORE: str = "CIPLA.NS"
# Large listed Indian pharma companies that compete with Cipla in the same
# markets (India branded generics, US generics). If Cipla falls while these
# rise, the news is about Cipla; if they all fall, it is the sector.
PEERS: list[str] = [
    "SUNPHARMA.NS", "DRREDDY.NS", "LUPIN.NS", "ZYDUSLIFE.NS", "AUROPHARMA.NS",
]
# ^NSEI = Nifty 50 (broad market), ^CNXPHARMA = Nifty Pharma (sector index,
# Cipla is a member), ^INDIAVIX = expected 30-day Nifty volatility (not
# tradable, the Indian equivalent of ^VIX).
BENCHMARK: str = "^NSEI"
SECTOR_INDEX: str = "^CNXPHARMA"
VOL_INDEX: str = "^INDIAVIX"
BENCHMARKS: list[str] = [BENCHMARK, SECTOR_INDEX, VOL_INDEX]

UNIVERSE: list[str] = [CORE] + PEERS + BENCHMARKS

TICKER_ROLES: dict[str, str] = {
    "CIPLA.NS": "core target: generics, respiratory (inhalers), India + US + Africa",
    "SUNPHARMA.NS": "peer: largest Indian pharma, specialty drugs in the US",
    "DRREDDY.NS": "peer: US generics heavy, also listed in New York (RDY)",
    "LUPIN.NS": "peer: US generics and respiratory, Cipla's closest overlap",
    "ZYDUSLIFE.NS": "peer: India branded generics, US generics",
    "AUROPHARMA.NS": "peer: mostly US generics, sensitive to FDA inspections",
    "^NSEI": "benchmark: Nifty 50, broad Indian market",
    "^CNXPHARMA": "benchmark: Nifty Pharma sector index (Cipla is a member)",
    "^INDIAVIX": "risk gauge: implied 30-day Nifty volatility",
}

# Short display names for charts and tables.
DISPLAY: dict[str, str] = {
    "CIPLA.NS": "Cipla", "SUNPHARMA.NS": "Sun Pharma", "DRREDDY.NS": "Dr Reddy's",
    "LUPIN.NS": "Lupin", "ZYDUSLIFE.NS": "Zydus", "AUROPHARMA.NS": "Aurobindo",
    "^NSEI": "Nifty 50", "^CNXPHARMA": "Nifty Pharma", "^INDIAVIX": "India VIX",
}

# Names Indian headlines actually use (used to tag news with tickers).
NEWS_ALIASES: dict[str, list[str]] = {
    "CIPLA.NS": ["cipla"], "SUNPHARMA.NS": ["sun pharma", "sun pharmaceutical"],
    "DRREDDY.NS": ["dr reddy", "dr. reddy", "dr reddy's", "dr. reddy's"], "LUPIN.NS": ["lupin"],
    "ZYDUSLIFE.NS": ["zydus"], "AUROPHARMA.NS": ["aurobindo"],
    "^NSEI": ["nifty 50", "nifty"], "^CNXPHARMA": ["nifty pharma"], "^INDIAVIX": ["india vix"],
}

# --------------------------------------------------------------------------
# Market conventions (NSE)
# --------------------------------------------------------------------------
# India does not use daylight saving, so the NSE session is a fixed
# 03:45-10:00 UTC all year (unlike the US session, which shifts).
NSE_TZ = ZoneInfo("Asia/Kolkata")
NSE_OPEN: time = time(9, 15)
NSE_CLOSE: time = time(15, 30)
CURRENCY: str = "INR"
CURRENCY_SYMBOL: str = "\u20b9"  # rupee sign

# --------------------------------------------------------------------------
# Catalyst keywords for pharma headlines (lower-case phrases)
# --------------------------------------------------------------------------
CATALYST_KEYWORDS: dict[str, list[str]] = {
    "results_guidance": [
        "quarterly results", "q1", "q2", "q3", "q4", "net profit", "revenue",
        "ebitda", "margin", "guidance", "outlook",
    ],
    "us_fda": [
        "usfda", "us fda", "fda", "warning letter", "form 483", "observations",
        "import alert", "anda", "approval", "inspection", "oai", "vai",
    ],
    "product_launch": [
        "launch", "generic version", "first generic", "exclusivity",
        "biosimilar", "inhaler", "advair", "abraxane", "lanreotide",
    ],
    "pricing_regulation": [
        "price control", "nppa", "dpco", "price cap", "tariff", "trade deal",
    ],
    "deals_capital": [
        "acquisition", "stake", "promoter", "block deal", "buyback", "dividend",
    ],
}

# Output file for the Cipla report (kept apart from the NVDA report).
REPORT_FILENAME: str = "cipla_report.html"


if __name__ == "__main__":
    print(f"Universe ({len(UNIVERSE)}): {', '.join(UNIVERSE)}")
    for t in UNIVERSE:
        print(f"  {DISPLAY[t]:<12} {t:<14} {TICKER_ROLES[t]}")
    print(f"NSE session: {NSE_OPEN:%H:%M}-{NSE_CLOSE:%H:%M} {NSE_TZ.key}, {CURRENCY}")
