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
# Universe (LOCKED): NVDA and its dependency graph.
# NVDA is the core target: high volatility, deep options liquidity, constant
# catalysts, and the cleanest supplier -> NVDA -> customer chain in big caps.
# --------------------------------------------------------------------------
CORE: list[str] = ["NVDA"]
SUPPLY_CHAIN: list[str] = ["TSM", "ASML", "AVGO", "AMD", "MU"]
HYPERSCALERS: list[str] = ["MSFT", "AMZN", "GOOGL", "META"]
# ^VIX is an index (expected 30-day S&P 500 volatility), not tradable itself.
BENCHMARKS: list[str] = ["QQQ", "SPY", "^VIX"]

UNIVERSE: list[str] = CORE + SUPPLY_CHAIN + HYPERSCALERS + BENCHMARKS
TRADABLE: list[str] = [t for t in UNIVERSE if not t.startswith("^")]

# Each ticker's role relative to NVDA: the edges of our dependency graph.
# Phase 3 tests whether these economic links show up in return data.
TICKER_ROLES: dict[str, str] = {
    "NVDA": "core target: AI GPUs and data-center systems",
    "TSM": "supplier: foundry / wafer manufacturing bottleneck",
    "ASML": "supplier (2nd tier): EUV lithography machines for TSM",
    "AVGO": "rival + partner: custom AI ASICs, data-center networking",
    "AMD": "rival: competing data-center GPUs",
    "MU": "supplier: HBM memory stacked next to the GPU",
    "MSFT": "customer: hyperscaler, AI capex driver",
    "AMZN": "customer: hyperscaler, AI capex driver",
    "GOOGL": "customer: hyperscaler, AI capex driver (also builds own TPUs)",
    "META": "customer: hyperscaler, AI capex driver",
    "QQQ": "benchmark: Nasdaq-100 (NVDA is a large weight)",
    "SPY": "benchmark: S&P 500, broad market",
    "^VIX": "risk gauge: implied 30-day S&P 500 volatility",
}

# Names headlines use instead of tickers ("Nvidia", not "NVDA"). The news
# feed tags a headline with every ticker whose symbol OR alias it mentions,
# which is what the dashboard's "<symbol> only" news filter relies on.
NEWS_ALIASES: dict[str, list[str]] = {
    "NVDA": ["nvidia"], "TSM": ["tsmc", "taiwan semiconductor"], "ASML": ["asml"],
    "AVGO": ["broadcom"], "AMD": ["amd", "advanced micro devices"], "MU": ["micron"],
    "MSFT": ["microsoft", "azure"], "AMZN": ["amazon", "aws"],
    "GOOGL": ["alphabet", "google", "waymo"], "META": ["meta platforms", "facebook", "zuckerberg"],
    "QQQ": ["nasdaq-100", "nasdaq 100"], "SPY": ["s&p 500"], "^VIX": ["vix"],
}

# News / catalyst categories tagged in Phase 4. Lower-case keyword phrases;
# a headline can match several categories. Simple and transparent on purpose:
# we will measure how often these tags are wrong before trusting them.
CATALYST_KEYWORDS: dict[str, list[str]] = {
    "earnings_guidance": [
        "earnings", "quarterly results", "revenue", "guidance", "outlook",
        "forecast", "eps", "beats estimates", "misses estimates", "margin",
    ],
    "export_rules_tariffs": [
        "export control", "export restriction", "export ban", "export license",
        "entity list", "commerce department", "bis", "tariff", "china",
        "h20", "chip ban", "sanction",
    ],
    "hyperscaler_capex": [
        "capex", "capital expenditure", "data center spending",
        "ai spending", "ai infrastructure", "data center build",
    ],
    "rival_launches": [
        "mi300", "mi350", "mi400", "instinct", "tpu", "trainium",
        "inferentia", "custom asic", "custom chip", "new gpu", "launches chip",
    ],
    "supply_bottlenecks": [
        "cowos", "advanced packaging", "hbm", "wafer", "capacity",
        "shortage", "supply constraint", "lead time", "yield",
    ],
}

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

# Finnhub free tier limits. Free tier has NO historical price candles:
# prices come from yfinance (history) or Alpaca (live / overnight bars).
FINNHUB_CALLS_PER_SECOND: int = 25  # hard cap is 30/sec
FINNHUB_NEWS_LOOKBACK_DAYS: int = 365
FINNHUB_MAX_WS_SYMBOLS: int = 50

# REAL-MONEY SAFETY: the paper URL is a constant, not a setting, so no file
# or variable can point this project at a live brokerage account.
ALPACA_PAPER_URL: str = "https://paper-api.alpaca.markets"
# Alpaca market-data feeds. Keep exchange vs ATS overnight data labelled:
#   iex       free real-time feed during regular/extended hours (one venue)
#   overnight indicative real-time overnight quotes; NOT for historical calls
#   boats     Blue Ocean ATS: historical overnight bars (needs a PAID
#             Alpaca data plan; free accounts cannot fetch it)
# Overnight eligibility is checked per symbol at runtime, never hard-coded:
# the Assets API lists "overnight_tradable" / "has_options_extended_hours"
# inside each asset's `attributes` list (refresh near 19:55 ET).
ALPACA_FEED_DEFAULT: str = "iex"
ALPACA_FEED_OVERNIGHT_LIVE: str = "overnight"
ALPACA_FEED_OVERNIGHT_HISTORY: str = "boats"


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

# --------------------------------------------------------------------------
# 23/5 US trading sessions (logic lives in utils/sessions.py)
# --------------------------------------------------------------------------
# Core statistics (returns, volatility, indicators, correlations, first
# backtests) use ONLY regular-session bars. Overnight and extended-hours bars
# are thin, wide-spread and noisy; they form a separate research layer.
CORE_STATS_SESSIONS: tuple[str, ...] = ("regular",)
# Overnight orders: limit only, within a static band: 20% below the lower
# and 20% above the higher of (official close, 19:30 ET last sale).
OVERNIGHT_PRICE_BAND_PCT: float = 0.20

# --------------------------------------------------------------------------
# Live dashboard
# --------------------------------------------------------------------------
DASHBOARD_HOST: str = "127.0.0.1"  # local only: not reachable from outside
DASHBOARD_PORT: int = 8050
REFRESH_PRICES_SECONDS: int = 30
REFRESH_NEWS_SECONDS: int = 300
REFRESH_OPTIONS_SECONDS: int = 300
# Each dashboard panel links its concept note here (the "i" buttons).
LEARNING_BASE_URL: str = "https://github.com/Spacex2006/Trade/blob/main/learning"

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
