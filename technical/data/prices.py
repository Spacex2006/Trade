"""Cached price loader and cross-asset close-price alignment.

Caching historical bars to Parquet avoids hammering free data endpoints on
every chart rerun and keeps research reproducible during a session. Each
ticker/period/interval combination is stored in its own file under
``config.PRICE_CACHE_DIR`` and refreshed automatically once older than 12 hours.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

import config
from data.base_provider import PriceProvider
from data.yahoo_provider import YahooProvider
from utils.logging_setup import get_logger
from utils.timeutils import UTC, now_utc

log = get_logger(__name__)

CACHE_MAX_AGE_HOURS = 12.0


def _safe_filename_part(text: str) -> str:
    """Convert tickers like ``^VIX`` or ``BRK.B`` into safe filename tokens.

    Prefixing ``^`` with ``IDX_`` prevents a filename collision between an
    index symbol (``^VIX``) and a similarly named tradable fund or stock.
    """
    cleaned = text.strip().upper().replace("^", "IDX_")
    return re.sub(r"[^A-Za-z0-9_-]", "_", cleaned)


def _cache_path(ticker: str, period: str, interval: str) -> Path:
    """Build the Parquet cache file path for one ticker/period/interval."""
    name = (
        f"{_safe_filename_part(ticker)}"
        f"_{_safe_filename_part(period)}"
        f"_{_safe_filename_part(interval)}.parquet"
    )
    return config.PRICE_CACHE_DIR / name


def _is_cache_fresh(path: Path, max_age_hours: float) -> bool:
    """Return True if ``path`` exists and is newer than ``max_age_hours``."""
    if not path.exists():
        return False
    mtime_utc = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
    age = now_utc() - mtime_utc
    return age < timedelta(hours=max_age_hours)


def _read_cache(path: Path, ticker: str) -> pd.DataFrame | None:
    """Read a cached Parquet frame and guarantee a UTC DatetimeIndex."""
    try:
        df = pd.read_parquet(path)
        if df.empty:
            return None
        idx = pd.DatetimeIndex(df.index)
        idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
        idx.name = "timestamp"
        df.index = idx
        return df.sort_index()
    except Exception as exc:
        log.warning("%s: failed to read cache %s (%s)", ticker, path.name, exc)
        return None


def _write_cache(path: Path, df: pd.DataFrame, ticker: str) -> None:
    """Persist a non-empty OHLCV frame to Parquet."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(path, index=True)
    except Exception as exc:
        log.warning("%s: failed to write cache %s (%s)", ticker, path.name, exc)


def load_prices(
    tickers: Sequence[str],
    period: str = config.DEFAULT_HISTORY_PERIOD,
    interval: str = config.DEFAULT_INTERVAL,
    refresh: bool = False,
    provider: PriceProvider | None = None,
    max_age_hours: float = CACHE_MAX_AGE_HOURS,
) -> dict[str, pd.DataFrame]:
    """Load adjusted OHLCV data for ``tickers`` with a 12-hour Parquet cache.

    Missing or empty downloads are logged as warnings and omitted from the
    returned dictionary so downstream code never receives fabricated data.
    """
    config.ensure_dirs()
    data_provider = provider if provider is not None else YahooProvider()
    results: dict[str, pd.DataFrame] = {}

    for ticker in tickers:
        path = _cache_path(ticker, period, interval)
        if not refresh and _is_cache_fresh(path, max_age_hours):
            cached = _read_cache(path, ticker)
            if cached is not None:
                log.debug("%s: loaded %d rows from cache", ticker, len(cached))
                results[ticker] = cached
                continue

        log.info("%s: downloading period=%s interval=%s", ticker, period, interval)
        df = data_provider.get_history(ticker, period=period, interval=interval)
        if df.empty:
            log.warning("%s: no data returned; skipping", ticker)
            continue
        _write_cache(path, df, ticker)
        results[ticker] = df

    return results


def close_matrix(prices: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Align each ticker's close series into one date-indexed table.

    Aligning on a shared UTC index is essential before computing spreads,
    relative performance or correlations: subtracting misaligned dates mixes
    yesterday's price for one asset with today's price for another.
    """
    closes: dict[str, pd.Series] = {}
    for ticker, df in prices.items():
        if df.empty or "close" not in df.columns:
            continue
        closes[ticker] = df["close"].dropna()

    if not closes:
        empty_index = pd.DatetimeIndex([], tz="UTC", name="timestamp")
        return pd.DataFrame(index=empty_index)

    matrix = pd.concat(closes, axis=1).sort_index()
    matrix.index.name = "timestamp"
    return matrix


if __name__ == "__main__":
    sample = load_prices(["NVDA", "QQQ", "^VIX"], period="1mo", interval="1d")
    panel = close_matrix(sample)
    print(f"Loaded tickers: {list(sample.keys())}")
    print(f"Cache files   : {[p.name for p in sorted(config.PRICE_CACHE_DIR.glob('*_1mo_1d.parquet'))]}")
    print("\nClose matrix (tail):")
    print(panel.tail(5))
