"""Download, parse, and cache public end-of-day NSE archive CSV files.

Data comes from NSE's public archives (no login or API key):
- Full bhavcopy with delivery: one row per stock per day, including how many
  shares actually moved into buyers' demat accounts ("delivery").
- Bulk deals: trades >= 0.5% of a company's shares in a day.
- Block deals: single large institutional trades in NSE's block window.
- Nifty 500 list: index membership plus NSE industry labels.

Disk cache lives under ``config.CACHE_DIR / "nse"``: past bhavcopies never
change (cached forever), today's bhavcopy and deals cache 30 minutes, and the
Nifty 500 list caches 7 days. Timestamps inside returned frames are UTC.
"""

from __future__ import annotations

import io
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

import pandas as pd
import requests

import config

IST = ZoneInfo("Asia/Kolkata")
CACHE_DIR: Path = config.CACHE_DIR / "nse"

BHAV_URL = "https://archives.nseindia.com/products/content/sec_bhavdata_full_{ddmmyyyy}.csv"
BULK_URL = "https://archives.nseindia.com/content/equities/bulk.csv"
BLOCK_URL = "https://archives.nseindia.com/content/equities/block.csv"
NIFTY500_URL = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120 Safari/537.36"
    ),
    "Accept": "text/csv,*/*",
}
REQUEST_TIMEOUT = 20
PAUSE_SECONDS = 0.5
TTL_INTRADAY_SEC = 30 * 60
TTL_NIFTY500_SEC = 7 * 86400

BHAV_COLS = [
    "symbol", "date", "prev_close", "open", "high", "low", "close",
    "volume", "turnover_cr", "trades", "deliv_qty", "deliv_pct",
]
DEAL_COLS = ["date", "symbol", "name", "client", "side", "qty", "price", "value_cr"]
NIFTY_COLS = ["symbol", "company", "industry"]

_SESSION = requests.Session()
_SESSION.headers.update(HEADERS)
_last_request_ts = 0.0


def today_ist() -> date:
    """Current calendar date in India (derived from UTC)."""
    return datetime.now(timezone.utc).astimezone(IST).date()


def _to_num(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.strip().str.replace(",", "", regex=False)
    cleaned = cleaned.replace({"": pd.NA, "-": pd.NA, "NA": pd.NA, "nan": pd.NA})
    return pd.to_numeric(cleaned, errors="coerce")


def _parse_nse_date(series: pd.Series) -> pd.Series:
    s = series.astype(str).str.strip()
    dt = pd.to_datetime(s, format="%d-%b-%Y", errors="coerce", utc=True)
    missing = dt.isna()
    if missing.any():
        dt = dt.where(~missing, pd.to_datetime(s, format="mixed", dayfirst=True, errors="coerce", utc=True))
    return dt


def parse_bhavcopy(text: str) -> pd.DataFrame:
    """Parse NSE ``sec_bhavdata_full`` CSV text into clean EQ-only rows.

    NSE pads headers and values with leading spaces and puts ``"-"`` when
    delivery numbers are unavailable. ``turnover_cr`` converts lakhs to crores
    (1 crore = 100 lakh).
    """
    if not text or not text.strip():
        return pd.DataFrame(columns=BHAV_COLS)
    df = pd.read_csv(io.StringIO(text), dtype=str, skipinitialspace=True)
    df.columns = [c.strip() for c in df.columns]
    if "SERIES" not in df.columns or "SYMBOL" not in df.columns:
        raise ValueError("unexpected bhavcopy format (missing SYMBOL/SERIES columns)")
    df["SERIES"] = df["SERIES"].astype(str).str.strip()
    df = df[df["SERIES"] == "EQ"].copy()
    if df.empty:
        return pd.DataFrame(columns=BHAV_COLS)
    out = pd.DataFrame({
        "symbol": df["SYMBOL"].astype(str).str.strip(),
        "date": _parse_nse_date(df["DATE1"]),
        "prev_close": _to_num(df["PREV_CLOSE"]),
        "open": _to_num(df["OPEN_PRICE"]),
        "high": _to_num(df["HIGH_PRICE"]),
        "low": _to_num(df["LOW_PRICE"]),
        "close": _to_num(df["CLOSE_PRICE"]),
        "volume": _to_num(df["TTL_TRD_QNTY"]),
        "turnover_cr": _to_num(df["TURNOVER_LACS"]) / 100.0,
        "trades": _to_num(df["NO_OF_TRADES"]),
        "deliv_qty": _to_num(df["DELIV_QTY"]),
        "deliv_pct": _to_num(df["DELIV_PER"]),
    })
    return out.reset_index(drop=True)


def parse_deals(text: str) -> pd.DataFrame:
    """Parse NSE bulk or block deals CSV text.

    ``value_cr`` is total trade value in rupees crore (qty * price / 1e7).
    """
    if not text or not text.strip():
        return pd.DataFrame(columns=DEAL_COLS)
    df = pd.read_csv(io.StringIO(text), dtype=str, skipinitialspace=True)
    df.columns = [c.strip() for c in df.columns]
    if df.empty or "Symbol" not in df.columns:
        return pd.DataFrame(columns=DEAL_COLS)
    qty = _to_num(df["Quantity Traded"])
    price = _to_num(df["Trade Price / Wght. Avg. Price"])
    out = pd.DataFrame({
        "date": _parse_nse_date(df["Date"]),
        "symbol": df["Symbol"].astype(str).str.strip(),
        "name": df["Security Name"].astype(str).str.strip(),
        "client": df["Client Name"].astype(str).str.strip(),
        "side": df["Buy/Sell"].astype(str).str.strip().str.upper(),
        "qty": qty,
        "price": price,
        "value_cr": (qty * price) / 1e7,
    })
    out = out[out["symbol"].ne("") & out["symbol"].ne("nan") & out["qty"].notna()]
    return out.reset_index(drop=True)


def parse_nifty500(text: str) -> pd.DataFrame:
    """Parse NSE Nifty 500 constituents CSV into (symbol, company, industry)."""
    if not text or not text.strip():
        return pd.DataFrame(columns=NIFTY_COLS)
    df = pd.read_csv(io.StringIO(text), dtype=str, skipinitialspace=True)
    df.columns = [c.strip() for c in df.columns]
    return pd.DataFrame({
        "symbol": df["Symbol"].astype(str).str.strip(),
        "company": df["Company Name"].astype(str).str.strip(),
        "industry": df["Industry"].astype(str).str.strip(),
    })


def _fetch_text(url: str, cache_path: Path, ttl_sec: float | None) -> str | None:
    """Read fresh cached text or download politely from NSE. Returns None on 404."""
    global _last_request_ts
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if cache_path.exists():
        if ttl_sec is None or (time.time() - cache_path.stat().st_mtime) < ttl_sec:
            return cache_path.read_text(encoding="utf-8-sig")
    wait = PAUSE_SECONDS - (time.monotonic() - _last_request_ts)
    if wait > 0:
        time.sleep(wait)
    try:
        resp = _SESSION.get(url, timeout=REQUEST_TIMEOUT)
    except requests.RequestException as exc:
        raise RuntimeError(f"data unavailable: {exc}") from exc
    finally:
        _last_request_ts = time.monotonic()
    if resp.status_code == 404:
        return None
    if resp.status_code != 200:
        raise RuntimeError(f"data unavailable: HTTP {resp.status_code} from NSE")
    if "<html" in resp.text[:300].lower():
        raise RuntimeError("data unavailable: NSE returned HTML instead of CSV")
    cache_path.write_text(resp.text, encoding="utf-8")
    return resp.text


def load_bhavcopy(day: date) -> pd.DataFrame | None:
    """Load and parse one trading day's EQ bhavcopy, or None on holiday/404."""
    stamp = day.strftime("%d%m%Y")
    holiday_marker = CACHE_DIR / f"bhav_{stamp}.holiday"
    if holiday_marker.exists():
        return None
    ttl = None if day < today_ist() else TTL_INTRADAY_SEC
    text = _fetch_text(BHAV_URL.format(ddmmyyyy=stamp), CACHE_DIR / f"bhav_{stamp}.csv", ttl)
    if text is None and day < today_ist() - timedelta(days=1):
        # A weekday with no file two or more days later is an exchange holiday:
        # remember it so we don't ask NSE again. (Today's and yesterday's
        # files may simply not be published yet.)
        holiday_marker.touch()
    return None if text is None else parse_bhavcopy(text)


def recent_bhavcopies(n_days: int = 21, max_lookback: int = 45) -> list[pd.DataFrame]:
    """Return up to ``n_days`` recent trading-day bhavcopies, newest first.

    Skips weekends without making HTTP requests and skips 404 holidays.
    """
    frames: list[pd.DataFrame] = []
    start = today_ist()
    for offset in range(max_lookback):
        day = start - timedelta(days=offset)
        if day.weekday() >= 5:
            continue
        df = load_bhavcopy(day)
        if df is not None and not df.empty:
            frames.append(df)
            if len(frames) >= n_days:
                break
    return frames


def load_deals(kind: Literal["bulk", "block"]) -> pd.DataFrame:
    """Load today's NSE bulk or block deals (cached 30 minutes)."""
    if kind == "bulk":
        url, name = BULK_URL, "bulk.csv"
    elif kind == "block":
        url, name = BLOCK_URL, "block.csv"
    else:
        raise ValueError(f"unknown deal kind: {kind!r}")
    text = _fetch_text(url, CACHE_DIR / name, TTL_INTRADAY_SEC)
    return pd.DataFrame(columns=DEAL_COLS) if text is None else parse_deals(text)


def load_nifty500() -> pd.DataFrame:
    """Load Nifty 500 stock list with sector/industry labels (cached 7 days)."""
    text = _fetch_text(NIFTY500_URL, CACHE_DIR / "nifty500.csv", TTL_NIFTY500_SEC)
    return pd.DataFrame(columns=NIFTY_COLS) if text is None else parse_nifty500(text)


if __name__ == "__main__":
    sample_bhav = (
        "SYMBOL, SERIES, DATE1, PREV_CLOSE, OPEN_PRICE, HIGH_PRICE, LOW_PRICE, "
        "LAST_PRICE, CLOSE_PRICE, AVG_PRICE, TTL_TRD_QNTY, TURNOVER_LACS, "
        "NO_OF_TRADES, DELIV_QTY, DELIV_PER\n"
        " RELIANCE, EQ, 23-Dec-2026, 2500.00, 2510, 2550, 2495, 2540, 2540, "
        "2525, 100000, 2525.00, 4000, 55000, 55.00\n"
        " DEMO, BE, 23-Dec-2026, 10, 10, 11, 9, 10, 10, 10, 1000, 0.10, 5, -, -\n"
    )
    print(parse_bhavcopy(sample_bhav)[["symbol", "close", "turnover_cr", "deliv_pct"]])
    sample_deals = (
        "Date,Symbol,Security Name,Client Name,Buy/Sell,Quantity Traded,"
        "Trade Price / Wght. Avg. Price\n"
        "23-DEC-2026,INFY,Infosys Ltd,Big Fund,BUY,10000000,50.00\n"
    )
    print(parse_deals(sample_deals)[["symbol", "client", "side", "value_cr"]])
