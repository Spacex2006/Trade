"""Angel One instrument master lookup (symbol -> numeric token).

Angel One's historical and quote endpoints identify stocks by numeric
``symboltoken`` rather than ticker symbol. The public scrip master JSON is
tens of megabytes and covers every exchange/derivative contract, so we filter
it down to NSE rows only and cache the small ``{symbol: token}`` map locally
for 7 days.
"""

from __future__ import annotations

import json
import time
from typing import Any

import requests

import config
from utils.logging_setup import get_logger

log = get_logger(__name__)

SCRIP_MASTER_URL = (
    "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json"
)
CACHE_PATH = config.CACHE_DIR / "angel" / "nse_tokens.json"
_CACHE_MAX_AGE_SECONDS = 7 * 24 * 60 * 60
_REQUEST_TIMEOUT_SECONDS = 60


def filter_nse(rows: list[dict[str, Any]]) -> dict[str, str]:
    """Keep only ``exch_seg == 'NSE'`` rows and map ``symbol -> str(token)``.

    Storing only NSE equity/cash symbols shrinks the master file from tens of
    megabytes to a lightweight dictionary that loads instantaneously.
    """
    tokens: dict[str, str] = {}
    for row in rows:
        if row.get("exch_seg") != "NSE":
            continue
        symbol = row.get("symbol")
        token = row.get("token")
        if symbol and token is not None:
            tokens[str(symbol)] = str(token)
    return tokens


def _cache_is_fresh() -> bool:
    if not CACHE_PATH.exists():
        return False
    age = time.time() - CACHE_PATH.stat().st_mtime
    return age < _CACHE_MAX_AGE_SECONDS


def _load_nse_tokens(refresh: bool = False) -> dict[str, str]:
    """Return the cached NSE token map, refreshing from the public URL if stale."""
    if not refresh and _cache_is_fresh():
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))

    log.info("Downloading Angel One scrip master from %s", SCRIP_MASTER_URL)
    resp = requests.get(SCRIP_MASTER_URL, timeout=_REQUEST_TIMEOUT_SECONDS)
    resp.raise_for_status()
    tokens = filter_nse(resp.json())

    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(tokens, indent=2, sort_keys=True), encoding="utf-8")
    log.info("Cached %d NSE tokens to %s", len(tokens), CACHE_PATH)
    return tokens


def token_for(symbol: str, refresh: bool = False) -> str:
    """Look up the numeric Angel One token for an NSE symbol like ``CIPLA-EQ``."""
    tokens = _load_nse_tokens(refresh=refresh)
    if symbol not in tokens:
        raise KeyError(
            f"NSE symbol {symbol!r} not found in Angel scrip master cache "
            f"({CACHE_PATH}). Verify the symbol suffix (e.g. 'CIPLA-EQ') or call with refresh=True."
        )
    return tokens[symbol]


def yahoo_to_angel(ticker: str) -> str:
    """Convert a Yahoo Finance NSE equity ticker (``CIPLA.NS``) to ``CIPLA-EQ``.

    Raises ``ValueError`` for non-``.NS`` tickers (indices such as ``^NSEI``
    and non-NSE equities are not supported by this helper).
    """
    cleaned = ticker.strip()
    if not cleaned.upper().endswith(".NS") or len(cleaned) <= 3 or cleaned.startswith("^"):
        raise ValueError(
            f"Unsupported ticker {ticker!r}: expected an NSE equity ending in '.NS' (e.g. 'CIPLA.NS')."
        )
    stem = cleaned[:-3].upper()
    return f"{stem}-EQ"


if __name__ == "__main__":
    sample = [
        {"exch_seg": "NSE", "symbol": "CIPLA-EQ", "token": 694},
        {"exch_seg": "BSE", "symbol": "CIPLA", "token": "500087"},
        {"exch_seg": "NFO", "symbol": "CIPLA29JAN26FUT", "token": "99999"},
    ]
    print("Filtered NSE map:", filter_nse(sample))
    print("Yahoo -> Angel  :", yahoo_to_angel("CIPLA.NS"))
