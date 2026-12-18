"""Central configuration for the NVDA sandbox.

Every other module imports settings from here instead of hard-coding them,
so changing the universe, a path or a risk limit happens in one place.

Secrets (API keys) are read from `api_keys.txt` in the repository root
(copy `api_keys.example.txt`). That file is gitignored and never uploaded.
Run `python config.py` from the `technical/` folder to check your setup.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

TECH_DIR: Path = Path(__file__).resolve().parent
REPO_ROOT: Path = TECH_DIR.parent
KEYS_FILE: Path = REPO_ROOT / "api_keys.txt"


def _read_keys_file(path: Path) -> dict[str, str]:
    """Parse simple KEY=value lines. Blank lines and # comments are skipped.

    Written by hand (no library) so it is forgiving for non-coders: it
    strips stray spaces and quotes around values.
    """
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


_KEYS = _read_keys_file(KEYS_FILE)


def _setting(name: str, default: str = "") -> str:
    """Value from api_keys.txt, else an environment variable, else default."""
    return (_KEYS.get(name) or os.getenv(name, "") or default).strip()


# --------------------------------------------------------------------------
# Paths (pathlib keeps them cross-platform)
# --------------------------------------------------------------------------
CACHE_DIR: Path = TECH_DIR / "cache"
PRICE_CACHE_DIR: Path = CACHE_DIR / "prices"
NEWS_CACHE_DIR: Path = CACHE_DIR / "news"
OPTIONS_CACHE_DIR: Path = CACHE_DIR / "options"
LOG_DIR: Path = TECH_DIR / "logs"
JOURNAL_DIR: Path = TECH_DIR / "journal"
OUTPUT_DIR: Path = TECH_DIR / "output"

# --------------------------------------------------------------------------
# Universe: NVDA plus the companies whose fortunes are tied to it.
# --------------------------------------------------------------------------
CORE: list[str] = ["NVDA"]
SUPPLY_CHAIN: list[str] = ["TSM", "ASML", "AVGO", "AMD", "MU"]
HYPERSCALERS: list[str] = ["MSFT", "AMZN", "GOOGL", "META"]
# ^VIX is an index (expected 30-day S&P 500 volatility), not tradable itself.
BENCHMARKS: list[str] = ["QQQ", "SPY", "^VIX"]

UNIVERSE: list[str] = CORE + SUPPLY_CHAIN + HYPERSCALERS + BENCHMARKS
TRADABLE: list[str] = [t for t in UNIVERSE if not t.startswith("^")]

# --------------------------------------------------------------------------
# Market conventions
# --------------------------------------------------------------------------
# ~252 trading days a year. Daily volatility scales to annual by sqrt(252)
# because variance of independent daily returns adds up across days.
TRADING_DAYS_PER_YEAR: int = 252
DEFAULT_HISTORY_PERIOD: str = "5y"
DEFAULT_INTERVAL: str = "1d"

# Annualized risk-free rate (T-bill yield): Sharpe and Black-Scholes measure
# returns *relative to* what you'd earn taking no risk.
RISK_FREE_RATE: float = 0.04
LOG_LEVEL: str = _setting("LOG_LEVEL", "INFO").upper()
# Your IANA time zone name, e.g. "Europe/Berlin". Empty = computer default.
LOCAL_TIMEZONE: str = _setting("LOCAL_TIMEZONE")

# --------------------------------------------------------------------------
# API keys (all optional)
# --------------------------------------------------------------------------
FINNHUB_API_KEY: str = _setting("FINNHUB_API_KEY")
FINNHUB_CALLS_PER_MINUTE: int = 55  # stay below the free tier's ~60/min

# REAL-MONEY SAFETY: the paper URL is a constant, not a setting, so no file
# or variable can point this project at a live brokerage account.
ALPACA_PAPER_URL: str = "https://paper-api.alpaca.markets"


@dataclass(frozen=True)
class AlpacaSettings:
    """Alpaca PAPER credentials. Live-account keys are rejected."""

    api_key: str
    secret_key: str

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.secret_key)


ALPACA = AlpacaSettings(
    api_key=_setting("ALPACA_API_KEY"),
    secret_key=_setting("ALPACA_SECRET_KEY"),
)
if ALPACA.api_key and not ALPACA.api_key.startswith("PK"):
    # Alpaca paper keys start with "PK"; live (real-money) keys with "AK".
    raise RuntimeError(
        "ALPACA_API_KEY in api_keys.txt is not a PAPER key (paper keys start "
        "with 'PK'). This project never uses real money: generate keys from "
        "the Paper account dashboard instead."
    )

# --------------------------------------------------------------------------
# Paper-trading risk limits (fake money, but real discipline)
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class RiskLimits:
    starting_cash_usd: float  # fake money the local paper account starts with
    max_position_usd: float  # largest allowed position in any one ticker
    max_daily_loss_usd: float  # stop trading for the day past this loss


RISK = RiskLimits(
    starting_cash_usd=100_000.0,
    max_position_usd=10_000.0,
    max_daily_loss_usd=1_000.0,
)

# Paper fills are optimistic; charge a cost so a strategy must earn it back.
SLIPPAGE_BPS: float = 5.0  # 5 basis points = 0.05% per side
COMMISSION_PER_TRADE_USD: float = 0.0


def ensure_dirs() -> None:
    """Create cache/log/journal/output folders if they are missing."""
    for path in (PRICE_CACHE_DIR, NEWS_CACHE_DIR, OPTIONS_CACHE_DIR,
                 LOG_DIR, JOURNAL_DIR, OUTPUT_DIR):
        path.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    ensure_dirs()
    status = "found" if KEYS_FILE.exists() else "not found (all keys optional)"
    print(f"Keys file       : {KEYS_FILE.name} {status}")
    print(f"Universe ({len(UNIVERSE)})   : {', '.join(UNIVERSE)}")
    print(f"Local time zone : {LOCAL_TIMEZONE or '(computer default)'}")
    print(f"Finnhub key     : {'set' if FINNHUB_API_KEY else 'missing'}")
    print(f"Alpaca paper    : {'set' if ALPACA.configured else 'missing'}")
    print(f"Risk limits     : {RISK}")
