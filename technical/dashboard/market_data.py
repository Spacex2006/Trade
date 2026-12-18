"""Cached market-data aggregation for the live dashboard.

Combines batch intraday 1-minute bars (extended hours included), daily history
(for realised volatility, correlation, beta, RSI, and SMA50), live news, and
delayed option-chain metrics into clean DataFrames for figures and tables.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

import config
from analytics.correlation import beta, rolling_correlation
from analytics.indicators import rsi, sma
from analytics.returns import log_returns, rolling_volatility
from dashboard.cache import ttl_cache
from data.yahoo_batch import get_daily_batch, get_intraday_batch
from news.feed import get_news_feed
from options.chain import get_expiries, get_option_chain
from options.metrics import compute_chain_metrics
from utils.sessions import tag_sessions
from utils.timeutils import to_et

DAILY_TTL_SECONDS = 3600


def _ticker_group(ticker: str) -> str:
    if ticker in config.CORE:
        return "Core"
    if ticker in config.SUPPLY_CHAIN:
        return "Supply Chain"
    if ticker in config.HYPERSCALERS:
        return "Hyperscalers"
    return "Benchmarks"


@ttl_cache(DAILY_TTL_SECONDS)
def get_daily_data() -> dict[str, pd.DataFrame]:
    """Fetch 6 months of daily adjusted bars once per hour."""
    return get_daily_batch(config.UNIVERSE, period="6mo", interval="1d")


@ttl_cache(config.REFRESH_PRICES_SECONDS)
def get_intraday_data() -> dict[str, pd.DataFrame]:
    """Fetch 2 days of 1-minute bars (including pre/post) per refresh cycle."""
    return get_intraday_batch(config.UNIVERSE, prepost=True, period="2d", interval="1m")


@ttl_cache(config.REFRESH_NEWS_SECONDS)
def get_cached_news(limit: int = 60) -> pd.DataFrame:
    """Fetch, merge, and score live headlines for tradable universe tickers."""
    return get_news_feed(config.TRADABLE, limit=limit)


@ttl_cache(config.REFRESH_OPTIONS_SECONDS)
def get_cached_expiries(ticker: str = "NVDA") -> list[str]:
    """Fetch available option expiry dates for ``ticker``."""
    return get_expiries(ticker)


@ttl_cache(config.REFRESH_OPTIONS_SECONDS)
def get_cached_options_metrics(ticker: str, expiry: str, spot: float) -> dict[str, Any]:
    """Fetch an option chain and compute IV, expected move, smile and Greeks."""
    if not expiry or not math.isfinite(spot) or spot <= 0.0:
        return {}
    chain = get_option_chain(ticker, expiry)
    if chain.empty:
        return {}
    return compute_chain_metrics(chain, spot=spot, r=config.RISK_FREE_RATE)


def _latest_et_day(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only bars falling on the latest ET calendar date in ``df``."""
    if df.empty:
        return df
    et_dates = [to_et(ts.to_pydatetime()).date() for ts in df.index]
    latest = max(et_dates)
    mask = [d == latest for d in et_dates]
    return df.loc[mask].copy()


def _regular_vwap(df: pd.DataFrame) -> pd.Series:
    """Compute session-anchored VWAP (resets at each session transition).

    VWAP = cumulative(typical_price * volume) / cumulative(volume). Resetting
    per session keeps extended-hours thin prints from distorting the regular
    session's institutional average fill benchmark.
    """
    typical = (df["high"] + df["low"] + df["close"]) / 3.0
    vol = df["volume"].fillna(0.0).clip(lower=0.0)
    vwap = pd.Series(np.nan, index=df.index, dtype="float64")
    reg_mask = df["session"] == "regular"
    if not reg_mask.any():
        return vwap
    reg_vol = vol.loc[reg_mask]
    cum_vol = reg_vol.cumsum().replace(0.0, np.nan)
    vwap.loc[reg_mask] = (typical.loc[reg_mask] * reg_vol).cumsum() / cum_vol
    return vwap


def get_nvda_intraday_tagged() -> pd.DataFrame:
    """Return NVDA's most recent day of 1m bars with session and VWAP columns."""
    nvda = get_intraday_data().get("NVDA")
    if nvda is None or nvda.empty:
        return pd.DataFrame()
    day_df = _latest_et_day(nvda)
    if day_df.empty:
        return day_df
    day_df["session"] = tag_sessions(pd.DatetimeIndex(day_df.index), venue="exchange")
    day_df["vwap"] = _regular_vwap(day_df)
    return day_df


def get_prev_regular_close(ticker: str) -> float:
    """Return the most recent completed regular-session close for ``ticker``."""
    daily = get_daily_data().get(ticker)
    intraday = get_intraday_data().get(ticker)
    if daily is None or daily.empty:
        return float("nan")
    closes = daily["close"].dropna()
    if closes.empty:
        return float("nan")
    if len(closes) >= 2 and intraday is not None and not intraday.empty:
        last_bar_date = to_et(intraday.index[-1].to_pydatetime()).date()
        # Yahoo daily bars are stamped at 00:00 UTC of the trading date itself,
        # so converting to ET would shift them back one day (e.g. 19:00 EST).
        last_daily_date = closes.index[-1].date()
        if last_daily_date == last_bar_date:
            return float(closes.iloc[-2])
    return float(closes.iloc[-1])


def get_normalised_intraday() -> pd.DataFrame:
    """Intraday % change vs previous close for tradable tickers on latest day."""
    intra_map = get_intraday_data()
    series_map: dict[str, pd.Series] = {}
    for ticker in config.TRADABLE:
        df = intra_map.get(ticker)
        if df is None or df.empty:
            continue
        day_df = _latest_et_day(df)
        if day_df.empty:
            continue
        base = get_prev_regular_close(ticker)
        if not math.isfinite(base) or base <= 0.0:
            base = float(day_df["close"].dropna().iloc[0])
        if base > 0.0:
            series_map[ticker] = (day_df["close"] / base - 1.0) * 100.0
    if not series_map:
        return pd.DataFrame()
    return pd.DataFrame(series_map).sort_index().ffill()


def build_snapshot() -> pd.DataFrame:
    """Build the universe snapshot table combining live and daily analytics."""
    daily_map = get_daily_data()
    intra_map = get_intraday_data()

    nvda_rets = log_returns(daily_map["NVDA"]["close"]) if "NVDA" in daily_map and not daily_map["NVDA"].empty else pd.Series(dtype="float64")
    qqq_rets = log_returns(daily_map["QQQ"]["close"]) if "QQQ" in daily_map and not daily_map["QQQ"].empty else pd.Series(dtype="float64")

    rows: list[dict[str, Any]] = []
    for ticker in config.UNIVERSE:
        daily = daily_map.get(ticker, pd.DataFrame())
        intra = intra_map.get(ticker, pd.DataFrame())
        day_intra = _latest_et_day(intra) if not intra.empty else pd.DataFrame()

        last_price = float("nan")
        day_low, day_high, volume = float("nan"), float("nan"), float("nan")
        ext_change_pct = float("nan")
        if not day_intra.empty:
            last_price = float(day_intra["close"].dropna().iloc[-1])
            day_low = float(day_intra["low"].min())
            day_high = float(day_intra["high"].max())
            volume = float(day_intra["volume"].fillna(0.0).sum())
            sessions = tag_sessions(pd.DatetimeIndex(day_intra.index))
            reg_bars = day_intra.loc[sessions == "regular", "close"].dropna()
            last_sess = str(sessions.iloc[-1])
            if last_sess == "after_hours" and not reg_bars.empty:
                reg_close = float(reg_bars.iloc[-1])
                ext_change_pct = (last_price / reg_close - 1.0) * 100.0 if reg_close > 0 else float("nan")
        elif not daily.empty:
            last_price = float(daily["close"].dropna().iloc[-1])
            day_low = float(daily["low"].iloc[-1])
            day_high = float(daily["high"].iloc[-1])
            volume = float(daily["volume"].iloc[-1])

        prev_close = get_prev_regular_close(ticker)
        change_pct = (last_price / prev_close - 1.0) * 100.0 if (math.isfinite(last_price) and math.isfinite(prev_close) and prev_close > 0) else float("nan")
        if math.isnan(ext_change_pct) and not day_intra.empty:
            last_sess = str(tag_sessions(pd.DatetimeIndex(day_intra.index)).iloc[-1])
            if last_sess == "pre_market":
                ext_change_pct = change_pct

        rv_21, move_sigma, corr_nvda, beta_qqq, rsi_14, pct_sma50 = (float("nan"),) * 6
        if not daily.empty and "close" in daily.columns:
            close = daily["close"].dropna()
            rets = log_returns(close).dropna()
            rv_s = rolling_volatility(rets, window=21, annualise=True).dropna()
            if not rv_s.empty:
                rv_21 = float(rv_s.iloc[-1])
                daily_vol = rv_21 / math.sqrt(config.TRADING_DAYS_PER_YEAR)
                if daily_vol > 0 and math.isfinite(change_pct):
                    move_sigma = (change_pct / 100.0) / daily_vol
            if not nvda_rets.empty and len(rets) >= 60:
                corr_s = rolling_correlation(rets, nvda_rets, window=60).dropna()
                if not corr_s.empty:
                    corr_nvda = float(corr_s.iloc[-1])
            if not qqq_rets.empty and len(rets) >= 20:
                beta_qqq = beta(rets.tail(60), qqq_rets)
            rsi_s = rsi(close, period=14).dropna()
            if not rsi_s.empty:
                rsi_14 = float(rsi_s.iloc[-1])
            sma_s = sma(close, window=50).dropna()
            if not sma_s.empty and math.isfinite(last_price) and sma_s.iloc[-1] > 0:
                pct_sma50 = (last_price / float(sma_s.iloc[-1]) - 1.0) * 100.0

        rows.append({
            "ticker": ticker, "group": _ticker_group(ticker),
            "role": config.TICKER_ROLES.get(ticker, ""),
            "last_price": last_price, "prev_close": prev_close,
            "change_pct": change_pct, "ext_change_pct": ext_change_pct,
            "day_low": day_low, "day_high": day_high, "volume": volume,
            "realised_vol_21d": rv_21, "move_sigma": move_sigma,
            "corr_nvda_60d": corr_nvda, "beta_qqq": beta_qqq,
            "rsi_14": rsi_14, "pct_from_sma50": pct_sma50,
        })
    return pd.DataFrame(rows)
