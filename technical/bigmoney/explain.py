"""Detailed plain-English commentary for one stock's day, built only from data.

The short "reading" in the tables is one line. This module writes the long
version a market person would want when they click "more": what happened,
how unusual the volume was, whether buyers took shares home (delivery),
how it compares with its sector and its own last month, and any big deals.

Every sentence is filled from numbers in the NSE files; nothing is guessed.
The rules are patterns that experienced traders watch, not predictions, and
the last section always says what the numbers cannot tell you.
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

from bigmoney.fmt import fmt_cr

Section = tuple[str, str]  # (heading, paragraph)


def _ok(x: Any) -> bool:
    try:
        return x is not None and math.isfinite(float(x))
    except (TypeError, ValueError):
        return False


def volume_band(ratio: float) -> str:
    """Name for how busy the stock was versus its own 20-day normal."""
    if not _ok(ratio):
        return "unknown (not enough history)"
    if ratio < 0.7:
        return "quieter than usual"
    if ratio < 1.5:
        return "about normal"
    if ratio < 2.0:
        return "busier than usual"
    if ratio < 5.0:
        return "unusually heavy"
    return "extreme"


def _today(r: dict) -> str:
    chg, close = r.get("change_pct"), r.get("close")
    if not _ok(chg):
        return "Price change is not comparable today (see the note on corporate actions)."
    move = "rose" if chg > 0 else "fell" if chg < 0 else "closed flat"
    size = ("a big move for one day" if abs(chg) >= 3 else "a moderate move" if abs(chg) >= 1
            else "a small move")
    return (f"{r.get('company', r['symbol'])} {move} {abs(chg):.2f}% to ₹{close:,.2f}, {size}. "
            f"About {fmt_cr(r.get('turnover_cr'))} worth of shares changed hands"
            + (f", against a usual {fmt_cr(r.get('avg_turnover_20d'))} a day." if _ok(r.get("avg_turnover_20d")) else "."))


def _volume(r: dict) -> str:
    ratio, vol, avg = r.get("vol_ratio"), r.get("volume"), r.get("avg_volume_20d")
    if not _ok(ratio):
        return "There is not enough recent history to say what 'normal' volume is for this stock."
    text = (f"{vol:,.0f} shares traded versus a 20-day average of {avg:,.0f}, "
            f"which is {ratio:.2f}× normal: {volume_band(ratio)}. ")
    if ratio >= 2:
        text += "Volume at 2× or more is what puts a stock on the 'shockers' list: something drew in far more buyers and sellers than usual."
    elif ratio >= 1.5:
        text += "Busier than normal, but below the 2× level that marks a real volume shock."
    elif ratio < 0.7:
        text += "Few people were trading it today, so the price move (if any) carries less weight."
    else:
        text += "Nothing unusual about the amount of trading. A price move on normal volume is usually treated as less significant than the same move on heavy volume."
    return text


def _delivery(r: dict) -> str:
    d, avg = r.get("deliv_pct"), r.get("avg_deliv_pct_20d")
    if not _ok(d):
        return "NSE did not publish delivery figures for this stock today."
    text = (f"{d:.0f}% of the shares traded were actually delivered, meaning the buyer kept them "
            f"overnight instead of selling the same day. ")
    if not _ok(avg):
        return text
    diff = d - avg
    text += f"Its usual delivery is {avg:.0f}%, so today was {abs(diff):.0f} points {'higher' if diff >= 0 else 'lower'}. "
    if diff >= 10:
        text += "More of today's buying came from people holding the shares, which traders read as more 'serious' money."
    elif diff <= -10:
        text += "A bigger share than usual was same-day trading: short-term traders were more active than long-term buyers."
    else:
        text += "That is in its normal range."
    return text


def _together(r: dict) -> str:
    chg, ratio, d, avg = (r.get(k) for k in ("change_pct", "vol_ratio", "deliv_pct", "avg_deliv_pct_20d"))
    if not (_ok(chg) and _ok(ratio)):
        return "Not enough data to combine the signals."
    up, heavy = chg > 0, ratio >= 1.5
    deliv_up = _ok(d) and _ok(avg) and d - avg >= 10
    deliv_down = _ok(d) and _ok(avg) and d - avg <= -10
    if heavy and up and deliv_up:
        return "Price up, volume high, delivery above normal: the pattern most often described as genuine accumulation (buyers building positions)."
    if heavy and not up and deliv_up:
        return "Price down on heavy volume with high delivery: holders were selling and the buyers who took the other side kept the shares. Often seen when large investors exit."
    if heavy and deliv_down:
        return "Heavy volume driven by same-day trading rather than delivery: a traders' day. Such moves often fade unless long-term buyers follow."
    if up and deliv_down:
        return "The price rose, but on normal volume and with less delivery than usual, so the move looks driven by short-term traders rather than fresh long-term buying. Treat it with some caution until delivery and volume confirm it."
    if up:
        return "A rise on ordinary volume and delivery: a routine up day, not a sign of big money moving in."
    if chg < 0 and deliv_down:
        return "A fall driven mostly by same-day trading, on ordinary volume: more noise than a decisive exit."
    return "A routine day: neither the volume nor the delivery stands out."


def _sector(r: dict, sector: pd.DataFrame | None) -> str | None:
    if sector is None or sector.empty or not _ok(r.get("change_pct")):
        return None
    peers = sector[sector["symbol"] != r["symbol"]]
    med_chg, med_vol = peers["change_pct"].median(), peers["vol_ratio"].median()
    pct_up = (peers["change_pct"] > 0).mean() * 100
    gap = r["change_pct"] - med_chg
    verdict = ("outperformed its sector" if gap >= 1 else "underperformed its sector" if gap <= -1
               else "moved roughly with its sector")
    return (f"The typical stock in its sector ({len(peers)} others) moved {med_chg:+.2f}% on {med_vol:.2f}× normal volume, "
            f"and {pct_up:.0f}% of them rose. This stock {verdict} by {abs(gap):.1f} points. "
            + ("When a stock moves with its sector, the cause is usually sector-wide news, not company news."
               if verdict.startswith("moved") else "A gap this size suggests news or flows specific to this company."))


def _history(r: dict, hist: pd.DataFrame | None) -> str | None:
    if hist is None or len(hist) < 5:
        return None
    h = hist.sort_values("date").reset_index(drop=True)  # rows come from many files: index labels repeat
    first, last = h.iloc[0], h.iloc[-1]
    month = (last["close"] / first["close"] - 1) * 100
    past = h.iloc[:-1]
    big = past.loc[past["volume"].idxmax()]
    big_chg = (big["close"] / big["prev_close"] - 1) * 100 if _ok(big.get("prev_close")) else float("nan")
    text = (f"Over the last {len(h)} trading days the price went from ₹{first['close']:,.2f} to ₹{last['close']:,.2f} ({month:+.1f}%). "
            f"The busiest day before today was {big['date']:%d %b}, with {big['volume']:,.0f} shares"
            + (f" and a {big_chg:+.1f}% move" if _ok(big_chg) else "") + ".")
    return text


def _deals(r: dict, deals: pd.DataFrame | None) -> str:
    if deals is None or deals.empty:
        return "No bulk or block deals were reported in this stock today."
    own = deals[deals["symbol"] == r["symbol"]]
    if own.empty:
        return "No bulk or block deals were reported in this stock today."
    lines = [f"{d.client} {d.side.lower()} {d.qty:,.0f} shares at ₹{d.price:,.2f} ({fmt_cr(d.value_cr)})"
             for d in own.itertuples()]
    return "Reported big deals: " + "; ".join(lines) + "."


CAVEAT = ("These are patterns traders watch, not predictions. The files do not say WHY people traded: "
          "check the company's exchange announcements and news (results, US FDA updates, price controls "
          "for pharma) before drawing conclusions. Education only, not investment advice.")


def detailed_comment(row: pd.Series | dict, sector: pd.DataFrame | None = None,
                     history: pd.DataFrame | None = None, deals: pd.DataFrame | None = None) -> list[Section]:
    """Full commentary as (heading, paragraph) sections, in reading order."""
    r = dict(row)
    if r.get("corp_action"):
        return [("Corporate action today",
                 "The opening price was more than 25% away from yesterday's close, which NSE's price limits "
                 "only allow after a split, bonus or demerger. Today's change and volume are not comparable "
                 "with earlier days."), ("Keep in mind", CAVEAT)]
    out: list[Section] = [("What happened today", _today(r)), ("Volume", _volume(r)),
                          ("Delivery (who kept the shares)", _delivery(r)), ("Putting it together", _together(r))]
    for head, text in (("Compared with its sector", _sector(r, sector)), ("The last month", _history(r, history))):
        if text:
            out.append((head, text))
    out += [("Big deals", _deals(r, deals)), ("Keep in mind", CAVEAT)]
    return out


if __name__ == "__main__":
    demo = {"symbol": "DEMO", "company": "Demo Pharma Ltd", "close": 1564.5, "change_pct": 3.38,
            "volume": 2_414_800, "avg_volume_20d": 2_047_675, "vol_ratio": 1.18, "deliv_pct": 37.5,
            "avg_deliv_pct_20d": 56.7, "turnover_cr": 373.6, "avg_turnover_20d": 304.7}
    for head, text in detailed_comment(demo):
        print(f"## {head}\n{text}\n")
