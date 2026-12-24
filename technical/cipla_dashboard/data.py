"""Cached market data, Angel One live LTP, snapshot math, and pharma news.

Finance notes: all timestamps are UTC internally. Yahoo Finance stamps NSE daily
bars at midnight IST (18:30 UTC the previous day), so trading-date comparisons
convert to ``Asia/Kolkata``. Volatility is annualised by ``sqrt(252)``; beta and
correlation use log returns rather than price levels.
"""

from __future__ import annotations

import math
import threading
import time
from datetime import datetime
from typing import Any

import pandas as pd

from analytics import beta, log_returns, rolling_correlation, rolling_volatility, rsi, sma
from cipla import settings as S
from cipla.angel_client import AngelCredentials, AngelDataClient
from cipla.angel_instruments import token_for, yahoo_to_angel
from dashboard.cache import ttl_cache
from data.yahoo_batch import get_daily_batch, get_intraday_batch
from utils.logging_setup import get_logger

log = get_logger(__name__)
STOCK_TICKERS: list[str] = [S.CORE] + S.PEERS
TIMEFRAMES: dict[str, tuple[str, str]] = {
    "1D": ("1d", "1m"), "5D": ("5d", "5m"), "1M": ("1mo", "30m"), "6M": ("daily", "126"), "1Y": ("daily", "all"),
}
_angel_lock, _angel_client = threading.Lock(), None  # type: ignore[var-annotated]
_missing_creds_logged, _last_live_ok = False, False
_angel_paused_until = 0.0
_ANGEL_BACKOFF_SECONDS = 300


@ttl_cache(3600)
def get_daily() -> dict[str, pd.DataFrame]:
    """Fetch 1 year of split/dividend-adjusted daily bars for the NSE universe."""
    return get_daily_batch(S.UNIVERSE, period="1y")


@ttl_cache(300)
def get_recent_daily() -> dict[str, pd.DataFrame]:
    """Last 5 daily bars, refreshed every 5 minutes, for today's official close.

    The hourly 1-year download can hold a half-finished bar for today; this
    small download picks up the official close soon after 15:30 IST.
    """
    return get_daily_batch(S.UNIVERSE, period="5d")


def merged_daily() -> dict[str, pd.DataFrame]:
    """1-year history with its last days replaced by the fresher 5-day bars."""
    long, recent = get_daily(), get_recent_daily()
    out: dict[str, pd.DataFrame] = {}
    for t in set(long) | set(recent):
        parts = [df for df in (long.get(t), recent.get(t)) if df is not None and not df.empty]
        if parts:
            df = pd.concat(parts).sort_index()
            out[t] = df[~df.index.duplicated(keep="last")]
    return out


@ttl_cache(30)
def get_intraday(period: str = "1d", interval: str = "1m") -> dict[str, pd.DataFrame]:
    """Fetch regular-session intraday bars (prepost=False) for the NSE universe."""
    return get_intraday_batch(S.UNIVERSE, prepost=False, period=period, interval=interval)


def _latest_ist_day(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    ist_dates = df.index.tz_convert(S.NSE_TZ).date
    return df.loc[ist_dates == max(ist_dates)].copy()


def get_history(ticker: str, timeframe: str) -> pd.DataFrame:
    """Return UTC OHLCV bars for ``ticker`` and ``timeframe`` (1D/5D/1M/6M/1Y)."""
    kind, spec = TIMEFRAMES.get(timeframe, TIMEFRAMES["1D"])
    if kind == "daily":
        df = get_daily().get(ticker, pd.DataFrame())
        return df.tail(int(spec)).copy() if spec.isdigit() else df.copy()
    df = get_intraday(kind, spec).get(ticker, pd.DataFrame())
    return _latest_ist_day(df) if timeframe == "1D" else df.copy()


def _stock_tokens() -> dict[str, str]:
    mapping: dict[str, str] = {}
    for ticker in STOCK_TICKERS:
        try:
            mapping[token_for(yahoo_to_angel(ticker))] = ticker
        except (KeyError, ValueError) as exc:
            log.warning("Skipping Angel token for %s: %s", ticker, exc)
    return mapping


@ttl_cache(10)
def live_quotes() -> dict[str, float]:
    """Fetch live Angel One LTP quotes in one call; reuse a single logged-in session."""
    global _angel_client, _missing_creds_logged, _last_live_ok
    creds = AngelCredentials.from_keys_file()
    if creds.missing:
        if not _missing_creds_logged:
            log.info("Angel One credentials missing (%s); using Yahoo Finance.", ", ".join(creds.missing))
            _missing_creds_logged = True
        _last_live_ok = False
        return {}
    token_map = _stock_tokens()
    if not token_map:
        _last_live_ok = False
        return {}
    global _angel_paused_until
    with _angel_lock:
        if time.monotonic() < _angel_paused_until:
            _last_live_ok = False
            return {}
        if _angel_client is None:
            _angel_client = AngelDataClient(creds)
        try:
            rows = _angel_client.quote(list(token_map), mode="LTP")
        except Exception as exc:  # expired session shows up as AngelError or HTTP 401
            log.warning("Angel One quote failed (%s); logging in again once.", exc)
            try:
                _angel_client.login()
                rows = _angel_client.quote(list(token_map), mode="LTP")
            except Exception as retry_exc:
                # Repeated wrong-PIN logins can lock a brokerage account, so
                # back off for a while instead of retrying every refresh.
                if not _angel_client.logged_in:  # login itself refused: wrong keys
                    _angel_paused_until = float("inf")
                    log.error("Angel One login refused (%s). Check the ANGEL_* values in "
                              "api_keys.txt, then restart. Using Yahoo until then.", retry_exc)
                else:
                    _angel_paused_until = time.monotonic() + _ANGEL_BACKOFF_SECONDS
                    log.warning("Angel One unavailable (%s); using Yahoo for %d min.",
                                retry_exc, _ANGEL_BACKOFF_SECONDS // 60)
                _last_live_ok = False
                return {}
    out = {token_map[str(r["symbolToken"])]: float(r["ltp"]) for r in rows
           if str(r.get("symbolToken")) in token_map and r.get("ltp") is not None}
    _last_live_ok = bool(out)
    return out


def live_source() -> str:
    """Active price feed label shown in the header and footer."""
    return "Angel One (live)" if _last_live_ok else "Yahoo Finance (delayed)"


def _prev_close_ist(daily: pd.DataFrame, latest_date) -> float:
    if daily is None or daily.empty or "close" not in daily.columns or latest_date is None:
        return float("nan")
    closes = daily["close"].dropna()
    prior = closes.loc[closes.index.tz_convert(S.NSE_TZ).date < latest_date] if not closes.empty else closes
    return float(prior.iloc[-1]) if not prior.empty else float("nan")


def _bar_on(daily: pd.DataFrame, day) -> pd.Series | None:
    """The daily bar dated ``day`` (IST calendar date), or None."""
    if daily is None or daily.empty or day is None:
        return None
    hit = daily.loc[daily.index.tz_convert(S.NSE_TZ).date == day]
    return hit.iloc[-1] if not hit.empty else None


def _rets(daily_map: dict[str, pd.DataFrame], ticker: str) -> pd.Series:
    df = daily_map.get(ticker, pd.DataFrame())
    return log_returns(df["close"].dropna()).dropna() if (df is not None and not df.empty and "close" in df.columns) else pd.Series(dtype="float64")


def _last_val(s: pd.Series) -> float:
    clean = s.dropna()
    return float(clean.iloc[-1]) if not clean.empty else float("nan")


def snapshot_from(
    daily_map: dict[str, pd.DataFrame], intraday_map: dict[str, pd.DataFrame], live: dict[str, float],
    now: datetime | None = None,
) -> pd.DataFrame:
    """Pure snapshot builder from supplied frames (testable with zero network).

    Last price: while NSE is trading, the Angel One live price if we have it,
    else the latest Yahoo 1-minute close. Once the session is over, the
    OFFICIAL close from the daily bar instead: NSE sets the closing price as
    the volume-weighted average of trades from 15:00 to 15:30, so it usually
    differs from the last trade.
    """
    now_ist = pd.Timestamp(now or pd.Timestamp.now(tz="UTC")).tz_convert(S.NSE_TZ)
    nifty_rets, cipla_rets = _rets(daily_map, S.BENCHMARK), _rets(daily_map, S.CORE)
    rows: list[dict[str, Any]] = []
    for t in S.UNIVERSE:
        daily, intra = daily_map.get(t, pd.DataFrame()), _latest_ist_day(intraday_map.get(t, pd.DataFrame()))
        last, hi, lo, vol = (float("nan"),) * 4
        src, latest_date = "Yahoo", None
        if not intra.empty:
            latest_date, last = intra.index[-1].tz_convert(S.NSE_TZ).date(), float(intra["close"].dropna().iloc[-1])
            hi, lo, vol = float(intra["high"].max()), float(intra["low"].min()), float(intra["volume"].fillna(0.0).sum())
        elif daily is not None and not daily.empty:
            latest_date, last = daily.index[-1].tz_convert(S.NSE_TZ).date(), float(daily["close"].dropna().iloc[-1])
            hi, lo, vol = float(daily["high"].iloc[-1]), float(daily["low"].iloc[-1]), float(daily["volume"].iloc[-1])
        session_over = latest_date is not None and (
            now_ist.date() > latest_date or now_ist.time() >= S.NSE_CLOSE)
        official = _bar_on(daily, latest_date) if session_over else None
        if official is not None:
            last, hi, lo = float(official["close"]), float(official["high"]), float(official["low"])
            vol, src = float(official["volume"]), "Yahoo close"
        elif t in STOCK_TICKERS and t in live and math.isfinite(float(live[t])):
            last, src = float(live[t]), "Angel"
        prev = _prev_close_ist(daily, latest_date)
        chg = (last / prev - 1.0) * 100.0 if (math.isfinite(last) and math.isfinite(prev) and prev > 0) else float("nan")
        rv, rsi_v, sma_p, beta_n, corr_c, w52_l, w52_h = (float("nan"),) * 7
        if daily is not None and not daily.empty and "close" in daily.columns:
            close = daily["close"].dropna()
            w52_l, w52_h, rets = float(daily["low"].min()), float(daily["high"].max()), log_returns(close).dropna()
            rv, rsi_v = _last_val(rolling_volatility(rets, 21, True)), _last_val(rsi(close, 14))
            sma50 = _last_val(sma(close, 50))
            if math.isfinite(sma50) and sma50 > 0 and math.isfinite(last):
                sma_p = (last / sma50 - 1.0) * 100.0
            if not nifty_rets.empty:
                al = pd.concat([rets.rename("a"), nifty_rets.rename("b")], axis=1).dropna().tail(60)
                beta_n = beta(al["a"], al["b"]) if len(al) >= 2 else float("nan")
            if not cipla_rets.empty and len(rets) >= 60:
                corr_c = _last_val(rolling_correlation(rets, cipla_rets, 60))
        rows.append({
            "ticker": t, "name": S.DISPLAY[t], "role": S.TICKER_ROLES[t], "last_price": last, "prev_close": prev,
            "change_pct": chg, "day_high": hi, "day_low": lo, "volume": vol, "realised_vol_21d": rv,
            "rsi_14": rsi_v, "pct_from_sma50": sma_p, "beta_nifty_60d": beta_n, "corr_cipla_60d": corr_c,
            "wk52_low": w52_l, "wk52_high": w52_h, "source": src,
        })
    return pd.DataFrame(rows)


def build_snapshot() -> pd.DataFrame:
    """Build the live snapshot from cached daily, 1m intraday, and Angel quotes."""
    return snapshot_from(merged_daily(), get_intraday("1d", "1m"), live_quotes())


if __name__ == "__main__":
    print("live_source:", live_source())
