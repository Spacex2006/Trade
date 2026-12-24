"""Pure analytics that turn NSE bhavcopies and deals into plain-English cues.

No network calls live here. All rules describe historical *patterns, not
predictions*: unusual volume or high delivery flags where large players may be
active, never a guarantee of future price direction.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import numpy as np
import pandas as pd

from bigmoney.fmt import fmt_cr, fmt_ratio  # noqa: F401  (re-exported for callers)

MIN_HISTORY_DAYS = 10
HISTORY_WINDOW = 20

READING_HEAVY_BUY = "Heavy buying, mostly delivery (investors taking shares home)"
READING_HEAVY_SELL = "Heavy selling with high delivery (investors exiting)"
READING_INTRADAY = "Mostly intraday trading (traders in and out the same day)"
READING_UNCLEAR = "Unusual activity, direction unclear"
READING_NORMAL = "Normal"
READING_CORP = "Split / bonus / corporate action today: numbers not comparable"

# NSE daily price bands are at most 20%, so an overnight gap bigger than this
# almost always means a split, bonus or demerger changed the share count.
CORP_ACTION_GAP = 0.25


def corp_action(open_: pd.Series, prev_close: pd.Series) -> pd.Series:
    """True where the open is >25% away from the previous close (share count changed).

    Example: a 1:10 split turns a ₹5,000 close into a ₹500 open. Without this
    check the day looks like a 90% crash on 10× normal volume.
    """
    gap = (open_ / prev_close.where(prev_close > 0) - 1.0).abs()
    return gap > CORP_ACTION_GAP


def _after_last_corp_action(hist: pd.DataFrame) -> pd.DataFrame:
    """Drop each symbol's history from before its latest split/bonus.

    Pre-split share volumes are on a different basis (a 1:10 split makes
    every later day trade ~10× the shares), so they would distort "normal".
    """
    if hist.empty or "open" not in hist.columns:
        return hist
    flagged = hist[corp_action(hist["open"], hist["prev_close"])]
    if flagged.empty:
        return hist
    cutoff = hist["symbol"].map(flagged.groupby("symbol")["date"].max())
    return hist[cutoff.isna() | (hist["date"] >= cutoff)]


def _finite(val: Any) -> float:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return float("nan")
    return f if math.isfinite(f) else float("nan")


def reading(row: Mapping[str, Any] | pd.Series) -> str:
    """Plain-English label for one stock's day (patterns, not predictions).

    Rules (checked top to bottom):
    - ``vol_ratio >= 2`` and ``change_pct >= +1`` and ``deliv_pct >= 50``
      -> "Heavy buying, mostly delivery (investors taking shares home)"
    - ``vol_ratio >= 2`` and ``change_pct <= -1`` and ``deliv_pct >= 50``
      -> "Heavy selling with high delivery (investors exiting)"
    - ``vol_ratio >= 2`` and ``deliv_pct < 30``
      -> "Mostly intraday trading (traders in and out the same day)"
    - ``vol_ratio >= 2`` -> "Unusual activity, direction unclear"
    - otherwise -> "Normal"
    """
    vr = _finite(row.get("vol_ratio"))
    chg = _finite(row.get("change_pct"))
    dp = _finite(row.get("deliv_pct"))
    if math.isfinite(vr) and vr >= 2.0:
        if math.isfinite(dp) and dp >= 50.0 and math.isfinite(chg):
            if chg >= 1.0:
                return READING_HEAVY_BUY
            if chg <= -1.0:
                return READING_HEAVY_SELL
        if math.isfinite(dp) and dp < 30.0:
            return READING_INTRADAY
        return READING_UNCLEAR
    return READING_NORMAL


def _prior_mean(df: pd.DataFrame, col: str, min_days: int = MIN_HISTORY_DAYS) -> pd.Series:
    grp = df.groupby("symbol")[col]
    counts = grp.count()
    means = grp.mean()
    return means.where(counts >= min_days, np.nan)


def volume_table(days: list[pd.DataFrame]) -> pd.DataFrame:
    """Compare newest day's volume, delivery and turnover vs prior 20 days.

    ``days`` must be newest first. The 20-day baseline strictly excludes today
    so a huge spike never inflates its own average. Stocks with fewer than 10
    prior trading days get ``NaN`` averages instead of noisy ratios.
    """
    if not days or days[0].empty:
        return pd.DataFrame()
    today = days[0].copy()
    history_frames = [d for d in days[1 : 1 + HISTORY_WINDOW] if d is not None and not d.empty]
    out = pd.DataFrame({
        "symbol": today["symbol"],
        "date": today["date"],
        "close": today["close"],
        "prev_close": today["prev_close"],
        "volume": today["volume"],
        "turnover_cr": today["turnover_cr"],
        "deliv_pct": today["deliv_pct"],
    }).reset_index(drop=True)
    if history_frames:
        hist = _after_last_corp_action(pd.concat(history_frames, ignore_index=True))
        out["avg_volume_20d"] = out["symbol"].map(_prior_mean(hist, "volume"))
        out["avg_deliv_pct_20d"] = out["symbol"].map(_prior_mean(hist, "deliv_pct"))
        out["avg_turnover_20d"] = out["symbol"].map(_prior_mean(hist, "turnover_cr"))
    else:
        out["avg_volume_20d"] = np.nan
        out["avg_deliv_pct_20d"] = np.nan
        out["avg_turnover_20d"] = np.nan

    avg_v = out["avg_volume_20d"].where(out["avg_volume_20d"] > 0, np.nan)
    prev_c = out["prev_close"].where(out["prev_close"] > 0, np.nan)
    out["vol_ratio"] = out["volume"] / avg_v
    out["change_pct"] = (out["close"] / prev_c - 1.0) * 100.0
    out["corp_action"] = corp_action(today["open"].reset_index(drop=True), out["prev_close"])
    # Blank the misleading numbers so every list built on top skips these rows.
    out.loc[out["corp_action"], ["vol_ratio", "change_pct"]] = np.nan
    out["reading"] = [READING_CORP if r["corp_action"] else reading(r) for r in out.to_dict("records")]
    return out


def volume_shockers(
    table: pd.DataFrame,
    min_ratio: float = 2.0,
    min_turnover_cr: float = 5.0,
    universe: set[str] | None = None,
    top: int = 50,
) -> pd.DataFrame:
    """Return stocks trading at least ``min_ratio`` × normal, sorted desc."""
    if table.empty:
        return table.copy()
    mask = (table["vol_ratio"] >= min_ratio) & (table["turnover_cr"] >= min_turnover_cr)
    if universe is not None:
        mask &= table["symbol"].isin(universe)
    return table[mask].sort_values("vol_ratio", ascending=False).head(top).reset_index(drop=True)


def delivery_leaders(
    table: pd.DataFrame, min_turnover_cr: float = 10.0, top: int = 25
) -> pd.DataFrame:
    """Stocks with unusually high delivery % and elevated volume."""
    if table.empty:
        return table.copy()
    mask = (
        (table["turnover_cr"] >= min_turnover_cr)
        & (table["vol_ratio"] >= 1.5)
        & (table["deliv_pct"] > table["avg_deliv_pct_20d"] + 15.0)
    )
    return table[mask].sort_values("deliv_pct", ascending=False).head(top).reset_index(drop=True)


def sector_flows(table: pd.DataFrame, nifty500: pd.DataFrame) -> pd.DataFrame:
    """Aggregate Nifty 500 turnover today vs 20-day normal by industry."""
    cols = ["industry", "stocks", "turnover_cr", "avg_turnover_20d", "turnover_ratio", "pct_up"]
    if table.empty or nifty500.empty:
        return pd.DataFrame(columns=cols)
    merged = table.merge(nifty500[["symbol", "industry"]], on="symbol", how="inner")
    if merged.empty:
        return pd.DataFrame(columns=cols)
    rows = []
    for industry, grp in merged.groupby("industry"):
        valid = grp.dropna(subset=["avg_turnover_20d", "turnover_cr"])
        avg_sum = float(valid["avg_turnover_20d"].sum()) if not valid.empty else float("nan")
        today_sum = float(valid["turnover_cr"].sum()) if not valid.empty else float("nan")
        ratio = today_sum / avg_sum if math.isfinite(avg_sum) and avg_sum > 0 else float("nan")
        chg = grp["change_pct"].dropna()
        pct_up = float((chg > 0).mean() * 100.0) if not chg.empty else float("nan")
        rows.append({
            "industry": industry, "stocks": int(len(grp)),
            "turnover_cr": float(grp["turnover_cr"].sum()),
            "avg_turnover_20d": avg_sum, "turnover_ratio": ratio, "pct_up": pct_up,
        })
    return pd.DataFrame(rows, columns=cols).sort_values("turnover_ratio", ascending=False, na_position="last").reset_index(drop=True)


def deals_summary(deals: pd.DataFrame) -> pd.DataFrame:
    """Combine repeat trades by (client, symbol, side), sorted by value_cr desc."""
    cols = ["client", "symbol", "side", "qty", "avg_price", "value_cr"]
    if deals is None or deals.empty:
        return pd.DataFrame(columns=cols)
    d = deals.copy()
    d["_value_rs"] = d["qty"] * d["price"]
    grp = d.groupby(["client", "symbol", "side"], as_index=False).agg(
        qty=("qty", "sum"), _value_rs=("_value_rs", "sum"), value_cr=("value_cr", "sum")
    )
    grp["avg_price"] = np.where(grp["qty"] > 0, grp["_value_rs"] / grp["qty"], np.nan)
    return grp[cols].sort_values("value_cr", ascending=False).reset_index(drop=True)


def headline_facts(table: pd.DataFrame, bulk: pd.DataFrame, block: pd.DataFrame) -> dict[str, Any]:
    """Compute the four top-row KPI cards in one pass."""
    deal_parts = []
    for kind, df in (("Block", block), ("Bulk", bulk)):
        s = deals_summary(df)
        if not s.empty:
            s["kind"] = kind
            deal_parts.append(s)
    biggest = None
    if deal_parts:
        top = pd.concat(deal_parts, ignore_index=True).sort_values("value_cr", ascending=False).iloc[0]
        biggest = {
            "client": str(top["client"]), "side": str(top["side"]), "symbol": str(top["symbol"]),
            "value_cr": float(top["value_cr"]), "kind": str(top["kind"]),
        }

    unusual = None
    if not table.empty and table["vol_ratio"].notna().any():
        liquid = table[(table["turnover_cr"] >= 5.0) & table["vol_ratio"].notna()]
        pool = liquid if not liquid.empty else table[table["vol_ratio"].notna()]
        row = pool.sort_values("vol_ratio", ascending=False).iloc[0]
        unusual = {"symbol": str(row["symbol"]), "vol_ratio": float(row["vol_ratio"]),
                   "change_pct": _finite(row["change_pct"]), "turnover_cr": _finite(row["turnover_cr"])}

    deliv_top = None
    shk = volume_shockers(table, min_ratio=2.0, min_turnover_cr=5.0, top=200)
    if not shk.empty and shk["deliv_pct"].notna().any():
        row = shk.sort_values("deliv_pct", ascending=False).iloc[0]
        deliv_top = {"symbol": str(row["symbol"]), "deliv_pct": float(row["deliv_pct"]),
                     "vol_ratio": float(row["vol_ratio"]), "change_pct": _finite(row["change_pct"])}

    liq = table[table["turnover_cr"] >= 1.0] if not table.empty else pd.DataFrame()
    chg = liq["change_pct"].dropna() if not liq.empty else pd.Series(dtype="float64")
    breadth = {"advancers": int((chg > 0).sum()), "decliners": int((chg < 0).sum()),
               "unchanged": int((chg == 0).sum()), "total": int(len(chg))}
    return {"biggest_deal": biggest, "most_unusual_volume": unusual,
            "most_delivery_shocker": deliv_top, "breadth": breadth}


if __name__ == "__main__":
    print(fmt_cr(1234.4), fmt_cr(12.34), fmt_ratio(3.42))
    print(reading({"vol_ratio": 3.0, "change_pct": 2.5, "deliv_pct": 62.0}))
    print(reading({"vol_ratio": 2.5, "change_pct": -1.5, "deliv_pct": 55.0}))
    print(reading({"vol_ratio": 2.2, "change_pct": 0.3, "deliv_pct": 18.0}))
