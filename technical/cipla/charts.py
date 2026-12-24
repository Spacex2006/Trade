"""Cipla-specific charts. The generic ones (candles, RSI/MACD, drawdown,
correlation) are reused from `analyser.charts` unchanged.

New here:
- performance vs the pharma peer group and the two Indian indices;
- relative strength vs Nifty Pharma, which separates "Cipla news" from
  "sector news";
- a relabelled volatility chart that uses India VIX instead of ^VIX.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from analyser.charts import (
    BLUE, GREEN, ORANGE, SLATE, TEMPLATE, volatility_chart, _rebase_100,
)
from cipla import settings as S

_LEGEND_TOP = {"orientation": "h", "y": 1.09}


def peer_average(closes: pd.DataFrame, peers: list[str]) -> pd.Series:
    """Equal-weight peer index: rebase each peer to 100, then average.

    Rebasing first matters: averaging raw prices would let a high-priced
    stock (e.g. a ₹6,000 share) dominate a ₹600 one. After rebasing, each
    peer counts the same, so the line shows the *typical* peer's return.
    """
    cols = [p for p in peers if p in closes.columns]
    if not cols:
        return pd.Series(dtype="float64")
    return pd.concat([_rebase_100(closes[c]) for c in cols], axis=1).mean(axis=1)


def relative_strength(asset: pd.Series, index: pd.Series) -> pd.Series:
    """Ratio of two rebased series (start = 100).

    A rising line means the asset beats the index, whatever the market does:
    if the sector falls 10% and Cipla falls 5%, relative strength still rises.
    """
    a, b = _rebase_100(asset), _rebase_100(index)
    joined = pd.concat([a, b], axis=1, join="inner").dropna()
    if joined.empty:
        return pd.Series(dtype="float64")
    ratio = joined.iloc[:, 0] / joined.iloc[:, 1]
    return ratio / ratio.iloc[0] * 100.0


def performance_chart(closes: pd.DataFrame) -> go.Figure:
    """Cipla vs equal-weight peers vs Nifty Pharma vs Nifty 50, start = 100."""
    fig = go.Figure()
    if S.CORE in closes.columns:
        ser = _rebase_100(closes[S.CORE])
        fig.add_trace(go.Scatter(x=ser.index, y=ser, name="Cipla", line={"color": GREEN, "width": 2.6}))
    peers = peer_average(closes, S.PEERS)
    if not peers.empty:
        fig.add_trace(go.Scatter(x=peers.index, y=peers, name="Pharma peers (eq-wt)",
                                 line={"color": BLUE, "width": 2.0}))
    for sym, colour in ((S.SECTOR_INDEX, ORANGE), (S.BENCHMARK, SLATE)):
        if sym in closes.columns:
            ser = _rebase_100(closes[sym])
            fig.add_trace(go.Scatter(x=ser.index, y=ser, name=S.DISPLAY[sym],
                                     line={"color": colour, "width": 1.7, "dash": "dash"}))
    fig.add_hline(y=100, line_dash="dot", line_color="#999999")
    fig.update_layout(template=TEMPLATE, height=450, hovermode="x unified",
                      title="Normalised Performance (Start = 100): Cipla vs Peers & Indices",
                      xaxis_title="Date (UTC)", yaxis_title="Indexed Value", legend=_LEGEND_TOP)
    return fig


def relative_strength_chart(closes: pd.DataFrame) -> go.Figure:
    """Cipla relative to Nifty Pharma and to Nifty 50 (start = 100)."""
    fig = go.Figure()
    if S.CORE in closes.columns:
        for sym, colour in ((S.SECTOR_INDEX, ORANGE), (S.BENCHMARK, SLATE)):
            if sym in closes.columns:
                rs = relative_strength(closes[S.CORE], closes[sym])
                fig.add_trace(go.Scatter(x=rs.index, y=rs, name=f"Cipla / {S.DISPLAY[sym]}",
                                         line={"color": colour, "width": 2.0}))
    fig.add_hline(y=100, line_dash="dot", line_color="#999999")
    fig.update_layout(template=TEMPLATE, height=400, hovermode="x unified",
                      title="Relative Strength: above 100 = Cipla beat the index since the start",
                      xaxis_title="Date (UTC)", yaxis_title="Ratio (Start = 100)", legend=_LEGEND_TOP)
    return fig


def india_volatility_chart(df: pd.DataFrame, vix: pd.DataFrame | None) -> go.Figure:
    """Reuse the shared volatility chart, relabelled for India VIX and 'Cipla'."""
    fig = volatility_chart(df, "Cipla", vix)
    fig.for_each_trace(lambda t: t.update(name=t.name.replace("^VIX", "India VIX")))
    fig.update_layout(title="Cipla — Rolling Annualised Volatility vs India VIX")
    fig.update_yaxes(title_text="India VIX Level (Annualised %)", secondary_y=True)
    return fig


if __name__ == "__main__":
    idx = pd.date_range("2026-01-01", periods=4, freq="D", tz="UTC")
    demo = pd.DataFrame({"CIPLA.NS": [100, 95, 97, 99], "^CNXPHARMA": [100, 90, 92, 94]}, index=idx)
    print("Relative strength (sector fell more, so Cipla 'wins'):")
    print(relative_strength(demo["CIPLA.NS"], demo["^CNXPHARMA"]).round(2).to_string())
