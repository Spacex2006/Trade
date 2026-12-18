"""Central configuration for the NVDA sandbox.

Every other module imports settings from here instead of hard-coding them,
so changing the universe, a path or a risk limit happens in one place.

Secrets (API keys) are read from a `.env` file (see `.env.example`) and are
never written in code. Run `python config.py` to check your setup.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv missing: fall back to real env vars only
    load_dotenv = None

ROOT_DIR: Path = Path(__file__).resolve().parent
if load_dotenv is not None:
    load_dotenv(ROOT_DIR / ".env")

# --------------------------------------------------------------------------
# Paths (pathlib keeps them cross-platform: "/" on Linux, "\" on Windows)
# --------------------------------------------------------------------------
CACHE_DIR: Path = ROOT_DIR / "cache"
PRICE_CACHE_DIR: Path = CACHE_DIR / "prices"
NEWS_CACHE_DIR: Path = CACHE_DIR / "news"
OPTIONS_CACHE_DIR: Path = CACHE_DIR / "options"
LOG_DIR: Path = ROOT_DIR / "logs"
JOURNAL_DIR: Path = ROOT_DIR / "journal"

# --------------------------------------------------------------------------
# Universe: NVDA plus the companies whose fortunes are tied to it.
# Grouped so the correlation phase can ask "does the supply chain lead NVDA?"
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
DEFAULT_HISTORY_PERIOD: str = "5y"  # yfinance period string for Phase 1
DEFAULT_INTERVAL: str = "1d"


def _env_float(name: str, default: float) -> float:
    """Read a float from the environment, failing loudly on bad input."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ValueError(f"{name}={raw!r} in .env is not a number") from exc


# Annualized risk-free rate: the return you get for taking no risk (T-bills).
# Sharpe ratio and Black-Scholes both measure things *relative to* this.
RISK_FREE_RATE: float = _env_float("RISK_FREE_RATE", 0.04)
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
# Your own time zone as an IANA name (e.g. "Europe/Berlin"). Kept in .env,
# not in code, so the public repo says nothing about where we are.
# Empty = use this computer's time zone.
LOCAL_TIMEZONE: str = os.getenv("LOCAL_TIMEZONE", "").strip()

# --------------------------------------------------------------------------
# API keys (optional until the phase that needs them)
# --------------------------------------------------------------------------
FINNHUB_API_KEY: str = os.getenv("FINNHUB_API_KEY", "").strip()
FINNHUB_CALLS_PER_MINUTE: int = 55  # stay below the free tier's ~60/min


@dataclass(frozen=True)
class AlpacaSettings:
    """Alpaca credentials. The URL is checked so we can only hit PAPER."""

    api_key: str
    secret_key: str
    base_url: str

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.secret_key)


ALPACA_PAPER_URL = "https://paper-api.alpaca.markets"
ALPACA = AlpacaSettings(
    api_key=os.getenv("ALPACA_API_KEY", "").strip(),
    secret_key=os.getenv("ALPACA_SECRET_KEY", "").strip(),
    base_url=os.getenv("ALPACA_PAPER_URL", ALPACA_PAPER_URL).strip().rstrip("/"),
)
if ALPACA.base_url != ALPACA_PAPER_URL:
    # Hard safety rule of this project: no path to real money, ever.
    raise RuntimeError(
        f"ALPACA_PAPER_URL must be {ALPACA_PAPER_URL} (got {ALPACA.base_url}). "
        "This project is paper-trading only."
    )

# --------------------------------------------------------------------------
# Paper-trading risk limits (enforced in Phase 6 by sim/paper_broker.py)
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class RiskLimits:
    max_position_usd: float  # largest allowed position in any one ticker
    max_daily_loss_usd: float  # stop trading for the day past this loss
    kill_switch: bool  # True = refuse every new order


RISK = RiskLimits(
    max_position_usd=_env_float("MAX_POSITION_USD", 5000.0),
    max_daily_loss_usd=_env_float("MAX_DAILY_LOSS_USD", 500.0),
    kill_switch=os.getenv("KILL_SWITCH", "false").strip().lower() == "true",
)

# Backtest cost assumptions (Phase 6). Paper fills are optimistic; these
# deliberately charge a cost so a strategy has to earn it back.
SLIPPAGE_BPS: float = 5.0  # 5 basis points = 0.05% per side
COMMISSION_PER_TRADE_USD: float = 0.0


def ensure_dirs() -> None:
    """Create cache/log/journal folders if they are missing."""
    for path in (PRICE_CACHE_DIR, NEWS_CACHE_DIR, OPTIONS_CACHE_DIR,
                 LOG_DIR, JOURNAL_DIR):
        path.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    ensure_dirs()
    print(f"Project root    : {ROOT_DIR}")
    print(f"Universe ({len(UNIVERSE)})   : {', '.join(UNIVERSE)}")
    print(f"Tradable        : {', '.join(TRADABLE)}")
    print(f"Risk-free rate  : {RISK_FREE_RATE:.2%}")
    print(f"Local time zone : {LOCAL_TIMEZONE or '(computer default)'}")
    print(f"Finnhub key     : {'set' if FINNHUB_API_KEY else 'missing (optional until Phase 4)'}")
    print(f"Alpaca keys     : {'set' if ALPACA.configured else 'missing (needed in Phase 6)'}")
    print(f"Alpaca endpoint : {ALPACA.base_url}")
    print(f"Risk limits     : {RISK}")
    print(f"python-dotenv   : {'loaded' if load_dotenv else 'NOT installed'}")
