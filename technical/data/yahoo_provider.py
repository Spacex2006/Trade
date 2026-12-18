"""Yahoo Finance implementation of :class:`PriceProvider`.

Uses ``yfinance`` with automatic split/dividend adjustment, strict UTC
timestamp normalisation, NaN cleanup and retry backoff for transient network
or rate-limit errors.

Note on volatility indices: tickers such as ``^VIX`` are calculated from
index-option quotes rather than traded shares, so they report no real volume
(zero or NaN). That is expected and should not be treated as a bad download.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable

import numpy as np
import pandas as pd
import yfinance as yf

from data.base_provider import PRICE_COLUMNS, PriceProvider, empty_price_frame
from utils.logging_setup import get_logger

log = get_logger(__name__)

MAX_RETRIES = 3
BASE_BACKOFF_SECONDS = 1.0


def _normalise_ohlcv(raw: pd.DataFrame | None, ticker: str) -> pd.DataFrame:
    """Normalise a raw yfinance DataFrame into the standard UTC OHLCV schema."""
    if raw is None or raw.empty:
        return empty_price_frame()

    df = raw.copy()
    if isinstance(df.columns, pd.MultiIndex):
        # Flatten MultiIndex columns if a provider wrapper returns them.
        df.columns = [str(col[0]) for col in df.columns]
    df.columns = [str(col).strip().lower() for col in df.columns]

    required_ohlc = ("open", "high", "low", "close")
    missing_ohlc = [col for col in required_ohlc if col not in df.columns]
    if missing_ohlc:
        log.warning("%s: missing OHLC columns %s", ticker, missing_ohlc)
        return empty_price_frame()

    if "volume" not in df.columns:
        # Volatility indices like ^VIX do not carry traded share volume.
        log.debug("%s: no volume column; filling with NaN", ticker)
        df["volume"] = np.nan

    df = df.loc[:, list(PRICE_COLUMNS)]
    for col in PRICE_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("float64")

    idx = pd.DatetimeIndex(df.index)
    if idx.tz is None:
        idx = idx.tz_localize("UTC")
    else:
        idx = idx.tz_convert("UTC")
    idx.name = "timestamp"
    df.index = idx

    # Drop completely empty rows and rows missing all four OHLC prices.
    df = df.dropna(how="all").dropna(subset=list(required_ohlc), how="all")
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df if not df.empty else empty_price_frame()


def _is_rate_limit(exc: Exception) -> bool:
    """Best-effort check for HTTP 429 / rate-limit messages."""
    msg = str(exc).lower()
    return "rate limit" in msg or "too many requests" in msg or "429" in msg


class YahooProvider(PriceProvider):
    """Market-data provider backed by ``yfinance``."""

    def __init__(
        self,
        max_retries: int = MAX_RETRIES,
        backoff_seconds: float = BASE_BACKOFF_SECONDS,
    ) -> None:
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds

    def _run_with_retry(
        self,
        label: str,
        fn: Callable[[], pd.DataFrame],
    ) -> pd.DataFrame:
        """Execute ``fn`` with exponential backoff on transient failures."""
        for attempt in range(1, self.max_retries + 1):
            try:
                result = fn()
                if result is not None and not result.empty:
                    return result
                if attempt < self.max_retries:
                    delay = self.backoff_seconds * (2 ** (attempt - 1))
                    log.warning(
                        "%s: empty response (attempt %d/%d); retrying in %.1fs",
                        label, attempt, self.max_retries, delay,
                    )
                    time.sleep(delay)
            except Exception as exc:
                kind = "rate-limit error" if _is_rate_limit(exc) else "error"
                if attempt < self.max_retries:
                    delay = self.backoff_seconds * (2 ** (attempt - 1))
                    if _is_rate_limit(exc):
                        delay *= 2
                    log.warning(
                        "%s: %s (%s) on attempt %d/%d; retrying in %.1fs",
                        label, kind, exc, attempt, self.max_retries, delay,
                    )
                    time.sleep(delay)
                else:
                    log.warning(
                        "%s: %s after %d attempts (%s); returning empty frame",
                        label, kind, self.max_retries, exc,
                    )
                    return empty_price_frame()
        log.warning("%s: empty data after %d attempts", label, self.max_retries)
        return empty_price_frame()

    def get_history(
        self,
        ticker: str,
        period: str = "5y",
        interval: str = "1d",
    ) -> pd.DataFrame:
        """Fetch split- and dividend-adjusted historical bars from Yahoo."""
        label = f"{ticker} history({period},{interval})"
        raw = self._run_with_retry(
            label,
            lambda: yf.Ticker(ticker).history(
                period=period,
                interval=interval,
                auto_adjust=True,
                actions=False,
            ),
        )
        return _normalise_ohlcv(raw, ticker)

    def get_intraday(
        self,
        ticker: str,
        interval: str = "1m",
        period: str = "1d",
        prepost: bool = False,
    ) -> pd.DataFrame:
        """Fetch recent intraday bars including the latest available bars.

        When ``prepost=True``, Yahoo includes pre-market (04:00-09:30 ET) and
        after-hours (16:00-20:00 ET) bars alongside regular trading hours.
        """
        label = f"{ticker} intraday({period},{interval},prepost={prepost})"
        raw = self._run_with_retry(
            label,
            lambda: yf.Ticker(ticker).history(
                period=period,
                interval=interval,
                auto_adjust=True,
                prepost=prepost,
                actions=False,
            ),
        )
        return _normalise_ohlcv(raw, ticker)

    def get_latest_price(self, ticker: str) -> float | None:
        """Return the latest price via fast_info, falling back to bar close."""
        for attempt in range(1, self.max_retries + 1):
            try:
                fast_info = yf.Ticker(ticker).fast_info
                price = float(fast_info["last_price"])
                if math.isfinite(price) and price > 0:
                    return price
                break
            except Exception as exc:
                log.warning(
                    "%s: fast_info failed (attempt %d/%d): %s",
                    ticker, attempt, self.max_retries, exc,
                )
                if attempt < self.max_retries:
                    time.sleep(self.backoff_seconds * (2 ** (attempt - 1)))

        bars = self.get_history(ticker, period="5d", interval="1d")
        if not bars.empty and not bars["close"].dropna().empty:
            return float(bars["close"].dropna().iloc[-1])
        log.warning("%s: could not determine latest price", ticker)
        return None


if __name__ == "__main__":
    provider = YahooProvider()
    for symbol in ("NVDA", "^VIX"):
        frame = provider.get_history(symbol, period="5d", interval="1d")
        print(f"\n=== {symbol} (5d, 1d) rows={len(frame)} tz={frame.index.tz} ===")
        print(frame.tail(3))
    print("\nNVDA latest price:", provider.get_latest_price("NVDA"))
