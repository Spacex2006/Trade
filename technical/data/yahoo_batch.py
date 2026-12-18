"""Batch Yahoo Finance downloader for multi-ticker intraday and daily bars.

Fetching the entire universe in one ``yfinance.download`` call is dramatically
faster and gentler on Yahoo's rate limits than issuing 13 separate HTTP calls.
Every ticker frame is normalised through ``_normalise_ohlcv`` so downstream
analytics see the exact same UTC OHLCV schema as ``YahooProvider``.
"""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd
import yfinance as yf

from data.base_provider import empty_price_frame
from data.yahoo_provider import _normalise_ohlcv
from utils.logging_setup import get_logger

log = get_logger(__name__)


def _extract_ticker_frames(
    raw: pd.DataFrame | None,
    tickers: Sequence[str],
) -> dict[str, pd.DataFrame]:
    """Split a ``yfinance.download(..., group_by='ticker')`` result per ticker."""
    out: dict[str, pd.DataFrame] = {}
    if raw is None or raw.empty:
        log.warning("batch download returned empty frame for %s", list(tickers))
        return {t: empty_price_frame() for t in tickers}

    if not isinstance(raw.columns, pd.MultiIndex):
        # yfinance omits the MultiIndex when downloading a single ticker.
        only = tickers[0] if tickers else ""
        out[only] = _normalise_ohlcv(raw, only)
        return out

    level0 = set(raw.columns.get_level_values(0))
    level1 = set(raw.columns.get_level_values(1))
    for ticker in tickers:
        if ticker in level0:
            sub = raw[ticker]
        elif ticker in level1:
            sub = raw.xs(ticker, axis=1, level=1)
        else:
            log.warning("%s: missing from batch download response", ticker)
            out[ticker] = empty_price_frame()
            continue
        frame = _normalise_ohlcv(sub, ticker)
        if frame.empty:
            log.warning("%s: empty bars after normalisation", ticker)
        out[ticker] = frame
    return out


def _download_batch(
    tickers: Sequence[str],
    period: str,
    interval: str,
    prepost: bool,
) -> dict[str, pd.DataFrame]:
    """Run one threaded ``yfinance.download`` call and normalise per ticker."""
    syms = list(dict.fromkeys(tickers))
    if not syms:
        return {}
    try:
        raw = yf.download(
            tickers=syms,
            period=period,
            interval=interval,
            prepost=prepost,
            auto_adjust=True,
            actions=False,
            group_by="ticker",
            threads=True,
            progress=False,
        )
    except Exception as exc:
        log.warning("batch download failed (%s, %s): %s", period, interval, exc)
        return {t: empty_price_frame() for t in syms}
    return _extract_ticker_frames(raw, syms)


def get_intraday_batch(
    tickers: Sequence[str],
    prepost: bool = True,
    period: str = "2d",
    interval: str = "1m",
) -> dict[str, pd.DataFrame]:
    """Fetch recent intraday bars for all ``tickers`` in one Yahoo request."""
    return _download_batch(tickers, period=period, interval=interval, prepost=prepost)


def get_daily_batch(
    tickers: Sequence[str],
    period: str = "3mo",
    interval: str = "1d",
) -> dict[str, pd.DataFrame]:
    """Fetch daily split/dividend-adjusted bars for all ``tickers`` in one call."""
    return _download_batch(tickers, period=period, interval=interval, prepost=False)
