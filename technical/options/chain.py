"""Fetch and normalise option chains from Yahoo Finance.

Data limits to remember:
  - Yahoo Finance option chains are roughly 15 minutes delayed.
  - Yahoo does NOT supply Greeks (delta, gamma, theta, vega, rho), so we
    compute our own from Black-Scholes in ``options.black_scholes``.
  - On weekends or outside market hours, bid/ask quotes are often zero or stale;
    in that case we fall back to ``last`` and flag the row via ``mid_from_last``.
"""

from __future__ import annotations

from datetime import date, datetime, time

import numpy as np
import pandas as pd
import yfinance as yf

from utils.logging_setup import get_logger
from utils.timeutils import ET, UTC, now_utc

log = get_logger(__name__)

CHAIN_COLUMNS: tuple[str, ...] = (
    "kind",
    "strike",
    "bid",
    "ask",
    "last",
    "mid",
    "mid_from_last",
    "volume",
    "open_interest",
    "yahoo_iv",
    "expiry",
    "T",
)

MIN_TIME_TO_EXPIRY_YEARS = 1.0 / (365.0 * 24.0)  # floor at 1 hour
EXPIRY_CLOSE_ET = time(16, 0)


def empty_chain() -> pd.DataFrame:
    """Return an empty option-chain DataFrame with the normalised schema."""
    return pd.DataFrame(columns=list(CHAIN_COLUMNS))


def _fetch_yahoo_expiries(ticker: str) -> list[str]:
    """Isolated Yahoo access for expiry list (easy to monkeypatch in tests)."""
    return list(yf.Ticker(ticker).options or [])


def _fetch_yahoo_chain(ticker: str, expiry: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Isolated Yahoo access for one expiry chain (calls, puts)."""
    chain = yf.Ticker(ticker).option_chain(expiry)
    return chain.calls, chain.puts


def time_to_expiry_years(expiry: str, now: datetime | None = None) -> float:
    """Years from ``now`` (UTC) until 16:00 ET on ``expiry`` (floor 1 hour)."""
    ref_utc = now if now is not None else now_utc()
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=UTC)
    exp_date = date.fromisoformat(expiry)
    exp_close_utc = datetime.combine(exp_date, EXPIRY_CLOSE_ET, tzinfo=ET).astimezone(UTC)
    seconds = (exp_close_utc - ref_utc).total_seconds()
    years = seconds / (365.0 * 24.0 * 3600.0)
    return max(years, MIN_TIME_TO_EXPIRY_YEARS)


def get_expiries(ticker: str) -> list[str]:
    """Return sorted ISO expiry dates available for ``ticker``."""
    try:
        expiries = sorted(_fetch_yahoo_expiries(ticker))
        if not expiries:
            log.warning("%s: no option expiries returned (weekend or unavailable)", ticker)
        return expiries
    except Exception as exc:
        log.warning("%s: failed to fetch option expiries (%s)", ticker, exc)
        return []


def default_expiry(
    expiries: list[str],
    min_days: int = 2,
    now: datetime | None = None,
) -> str | None:
    """Pick the nearest expiry at least ``min_days`` calendar days away."""
    if not expiries:
        return None
    ref_date = (now if now is not None else now_utc()).astimezone(ET).date()
    for exp in sorted(expiries):
        try:
            if (date.fromisoformat(exp) - ref_date).days >= min_days:
                return exp
        except ValueError:
            continue
    return sorted(expiries)[-1]


def _normalise_side(raw: pd.DataFrame | None, kind: str, expiry: str, t_years: float) -> pd.DataFrame:
    """Normalise one side ('call' or 'put') of a Yahoo option chain."""
    if raw is None or raw.empty:
        return empty_chain()

    def _num(col: str) -> pd.Series:
        if col not in raw.columns:
            return pd.Series(np.nan, index=raw.index, dtype="float64")
        return pd.to_numeric(raw[col], errors="coerce").astype("float64")

    bid = _num("bid")
    ask = _num("ask")
    last = _num("lastPrice")
    both_valid = (bid > 0.0) & (ask > 0.0) & (ask >= bid)
    mid = np.where(both_valid, 0.5 * (bid + ask), last)

    out = pd.DataFrame(
        {
            "kind": kind,
            "strike": _num("strike"),
            "bid": bid,
            "ask": ask,
            "last": last,
            "mid": mid.astype("float64"),
            "mid_from_last": ~both_valid.fillna(False),
            "volume": _num("volume").fillna(0.0),
            "open_interest": _num("openInterest").fillna(0.0),
            "yahoo_iv": _num("impliedVolatility"),
            "expiry": expiry,
            "T": float(t_years),
        }
    )
    out = out.dropna(subset=["strike"]).reset_index(drop=True)
    return out.loc[:, list(CHAIN_COLUMNS)]


def normalise_chain_frame(
    calls: pd.DataFrame | None,
    puts: pd.DataFrame | None,
    expiry: str,
    now: datetime | None = None,
) -> pd.DataFrame:
    """Combine and normalise raw Yahoo call/put frames into one table."""
    t_years = time_to_expiry_years(expiry, now=now)
    c_df = _normalise_side(calls, "call", expiry, t_years)
    p_df = _normalise_side(puts, "put", expiry, t_years)
    frames = [f for f in (c_df, p_df) if not f.empty]
    if not frames:
        return empty_chain()
    combined = pd.concat(frames, ignore_index=True)
    return combined.sort_values(["kind", "strike"]).reset_index(drop=True)


def get_option_chain(
    ticker: str,
    expiry: str,
    now: datetime | None = None,
) -> pd.DataFrame:
    """Fetch and normalise the option chain for ``ticker`` and ``expiry``."""
    try:
        calls, puts = _fetch_yahoo_chain(ticker, expiry)
    except Exception as exc:
        log.warning("%s %s: failed to fetch option chain (%s)", ticker, expiry, exc)
        return empty_chain()

    chain = normalise_chain_frame(calls, puts, expiry, now=now)
    if chain.empty:
        log.warning("%s %s: empty option chain (weekend or stale feed?)", ticker, expiry)
    return chain
