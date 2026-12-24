"""NSE's list of listed companies: real company names, and a way to drop ETFs.

The bhavcopy mixes company shares with exchange-traded funds (index funds
such as NIFTYBEES trade in the same "EQ" series). An ETF with 90% delivery
just means long-term investors bought an index fund, which says nothing
about "big money" in a company, so the tracker keeps only symbols that
appear in NSE's equity list (EQUITY_L.csv, which excludes ETFs).
"""

from __future__ import annotations

import io

import pandas as pd

from bigmoney.nse_files import CACHE_DIR, TTL_NIFTY500_SEC, _fetch_text

EQUITY_URL = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
EQUITY_COLS = ["symbol", "company"]


def parse_equity_list(text: str) -> pd.DataFrame:
    """Parse EQUITY_L.csv into (symbol, company). Headers carry stray spaces."""
    if not text or not text.strip():
        return pd.DataFrame(columns=EQUITY_COLS)
    df = pd.read_csv(io.StringIO(text), dtype=str, skipinitialspace=True)
    df.columns = [c.strip().upper() for c in df.columns]
    return pd.DataFrame({
        "symbol": df["SYMBOL"].astype(str).str.strip(),
        "company": df["NAME OF COMPANY"].astype(str).str.strip(),
    })


def load_equity_list() -> pd.DataFrame:
    """All NSE-listed companies (cached 7 days, like the Nifty 500 list)."""
    text = _fetch_text(EQUITY_URL, CACHE_DIR / "equity_list.csv", TTL_NIFTY500_SEC)
    return pd.DataFrame(columns=EQUITY_COLS) if text is None else parse_equity_list(text)


def companies_only(table: pd.DataFrame, equity: pd.DataFrame) -> pd.DataFrame:
    """Keep company shares only (drop ETFs) and add a readable ``company`` column."""
    if equity.empty:
        out = table.copy()
        out["company"] = out["symbol"]
        return out
    names = equity.set_index("symbol")["company"]
    out = table[table["symbol"].isin(names.index)].copy()
    out["company"] = out["symbol"].map(names)
    return out.reset_index(drop=True)


if __name__ == "__main__":
    sample = "SYMBOL,NAME OF COMPANY, SERIES\nCIPLA,Cipla Limited,EQ\n"
    eq = parse_equity_list(sample)
    tbl = pd.DataFrame({"symbol": ["CIPLA", "NIFTYBEES"], "vol_ratio": [1.2, 3.0]})
    print(companies_only(tbl, eq))  # NIFTYBEES (an ETF) is dropped
