"""Cipla's end-of-day delivery % and volume vs normal, from NSE's daily file.

Live price feeds (Yahoo, Angel One) don't report delivery: NSE only publishes
it after the close, in the same "bhavcopy" file the Big Money Tracker reads.
Delivery % is the share of traded shares that buyers kept overnight rather
than selling the same day, so it separates investor buying from day-trading.
This reuses the tracker's cached downloads and maths; nothing is recomputed.
"""

from __future__ import annotations

from typing import Any

from bigmoney.nse_files import recent_bhavcopies
from bigmoney.signals import volume_table
from dashboard.cache import ttl_cache
from utils.logging_setup import get_logger

log = get_logger(__name__)
NSE_SYMBOL = "CIPLA"


def summarise(days: list, symbol: str = NSE_SYMBOL) -> dict[str, Any] | None:
    """Latest day's delivery and volume figures for ``symbol`` (pure, testable)."""
    frames = [d[d["symbol"] == symbol] for d in days if d is not None and not d.empty]
    frames = [f for f in frames if not f.empty]
    if not frames:
        return None
    row = volume_table(frames).iloc[0]
    return {"date": row["date"], "deliv_pct": float(row["deliv_pct"]),
            "avg_deliv_pct_20d": float(row["avg_deliv_pct_20d"]), "vol_ratio": float(row["vol_ratio"]),
            "reading": str(row["reading"])}


@ttl_cache(3600)
def cipla_delivery() -> dict[str, Any] | None:
    """Cached for an hour; None (never an exception) if NSE files are unavailable."""
    try:
        return summarise(recent_bhavcopies(n_days=21))
    except Exception as exc:  # the live desk must keep working without NSE files
        log.warning("NSE delivery data unavailable: %s", exc)
        return None


if __name__ == "__main__":
    import pandas as pd

    day = lambda d, vol, dp: pd.DataFrame({  # noqa: E731
        "symbol": ["CIPLA"], "date": [pd.Timestamp(2026, 12, d)], "prev_close": [100.0], "open": [100.0],
        "close": [101.0], "volume": [vol], "turnover_cr": [10.0], "deliv_pct": [dp]})
    print(summarise([day(23, 300.0, 40.0)] + [day(22 - i, 100.0, 60.0) for i in range(12)]))
