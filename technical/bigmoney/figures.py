"""Plotly charts for Big Money Tracker, styled with the shared dark theme.

All colours and layout defaults come from ``dashboard.theme`` so the app feels
consistent with the existing dashboards while using plain-English labels.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from bigmoney.signals import fmt_cr, fmt_ratio
from dashboard import theme as th
from dashboard.figures import empty_figure


def shockers_bubble(shockers: pd.DataFrame) -> go.Figure:
    """Bubble map of unusual-volume stocks.

    Horizontal axis: today's % price move. Vertical axis: volume compared with
    the past 20-day normal (log scale so a 20× spike does not squash 2×-5×).
    Bubble area shows turnover in ₹ crore; colour shows delivery %.
    """
    if shockers is None or shockers.empty:
        return empty_figure("No volume shockers match your filters.", 380)
    df = shockers.dropna(subset=["change_pct", "vol_ratio", "turnover_cr"]).copy()
    if df.empty:
        return empty_figure("No volume shockers with valid numbers.", 380)

    max_to = max(float(df["turnover_cr"].max()), 1.0)
    sizes = np.clip(df["turnover_cr"].astype(float), 1.0, max_to)
    sizeref = 2.0 * max_to / (52.0 ** 2)
    deliv = df["deliv_pct"].fillna(0.0).clip(0.0, 100.0)
    hovers = [
        (
            f"<b>{r.symbol}</b><br>"
            f"Price change: {r.change_pct:+.2f}%<br>"
            f"Volume: {fmt_ratio(r.vol_ratio)} normal<br>"
            f"Delivery: {r.deliv_pct:.0f}%<br>"
            f"Turnover: {fmt_cr(r.turnover_cr)}<br>"
            f"{r.reading}"
        )
        if math.isfinite(float(r.deliv_pct))
        else (
            f"<b>{r.symbol}</b><br>"
            f"Price change: {r.change_pct:+.2f}%<br>"
            f"Volume: {fmt_ratio(r.vol_ratio)} normal<br>"
            f"Delivery: —<br>"
            f"Turnover: {fmt_cr(r.turnover_cr)}<br>"
            f"{r.reading}"
        )
        for r in df.itertuples(index=False)
    ]

    fig = go.Figure(go.Scatter(
        x=df["change_pct"], y=df["vol_ratio"], mode="markers+text",
        # Label only the 15 biggest spikes; the rest show their name on hover.
        text=[sym if rank < 15 else "" for sym, rank in zip(df["symbol"], df["vol_ratio"].rank(ascending=False, method="first") - 1)],
        textposition="top center",
        textfont={"size": 10, "color": th.TEXT_2},
        marker={
            "size": sizes, "sizemode": "area", "sizeref": sizeref, "sizemin": 8,
            "color": deliv, "cmin": 0, "cmax": 80,
            "colorscale": [[0.0, "#6e6e6e"], [0.4, th.WARN], [0.7, th.ACCENT], [1.0, th.UP]],
            "colorbar": {"title": {"text": "Delivery %", "font": {"size": 11, "color": th.TEXT_2}},
                         "tickfont": {"size": 10, "color": th.TEXT_2}, "thickness": 12},
            "line": {"width": 1, "color": th.PANEL}, "opacity": 0.88,
        },
        hovertext=hovers, hovertemplate="%{hovertext}<extra></extra>",
        customdata=df["symbol"],
    ))
    fig.add_vline(x=0, line_dash="dot", line_color=th.TEXT_3)
    fig.add_hline(y=2.0, line_dash="dot", line_color=th.TEXT_3,
                  annotation_text="2× normal", annotation_position="top left",
                  annotation_font={"size": 10, "color": th.TEXT_3})
    fig.update_layout(**th.base_layout(
        390, {"l": 56, "r": 24, "t": 18, "b": 46},
        hovermode="closest", showlegend=False, dragmode="pan", uirevision="bm-bubble",
    ))
    fig.update_xaxes(title={"text": "Price change today (%)", "font": {"size": 11, "color": th.TEXT_2}},
                     ticksuffix="%", side="bottom")
    fig.update_yaxes(title={"text": "Volume vs 20-day normal (log scale)", "font": {"size": 11, "color": th.TEXT_2}},
                     type="log", ticksuffix="×", side="left")
    return fig


def sector_bars(flows: pd.DataFrame) -> go.Figure:
    """Horizontal bars showing each Nifty 500 industry's money flow vs normal."""
    if flows is None or flows.empty:
        return empty_figure("Sector money flow unavailable.", 360)
    df = flows.dropna(subset=["turnover_ratio"]).copy()
    if df.empty:
        return empty_figure("Not enough 20-day history for sector ratios.", 360)
    df = df.sort_values("turnover_ratio", ascending=True)
    colors = [th.UP if (math.isfinite(float(p)) and float(p) >= 50.0) else th.DOWN for p in df["pct_up"]]
    labels = [f"{fmt_ratio(r)} · {p:.0f}% up" if math.isfinite(float(p)) else fmt_ratio(r)
              for r, p in zip(df["turnover_ratio"], df["pct_up"])]
    hovers = [
        f"<b>{r.industry}</b><br>Money flow: {fmt_ratio(r.turnover_ratio)} normal<br>"
        f"Today: {fmt_cr(r.turnover_cr)}<br>Stocks up: {r.pct_up:.0f}% ({r.stocks} stocks)"
        for r in df.itertuples(index=False)
    ]
    height = max(320, 26 * len(df) + 70)
    fig = go.Figure(go.Bar(
        x=df["turnover_ratio"], y=df["industry"], orientation="h",
        marker={"color": colors, "opacity": 0.85},
        text=labels, textposition="outside", textfont={"size": 10, "color": th.TEXT_2},
        hovertext=hovers, hovertemplate="%{hovertext}<extra></extra>",
    ))
    fig.add_vline(x=1.0, line_dash="dot", line_color=th.TEXT_2,
                  annotation_text="1× normal", annotation_position="top",
                  annotation_font={"size": 10, "color": th.TEXT_2})
    max_x = max(float(df["turnover_ratio"].max()) * 1.25, 1.3)
    fig.update_layout(**th.base_layout(
        height, {"l": 195, "r": 24, "t": 24, "b": 40},
        hovermode="closest", showlegend=False, dragmode=False, uirevision="bm-sector",
    ))
    fig.update_xaxes(title={"text": "Today's turnover vs 20-day normal", "font": {"size": 11, "color": th.TEXT_2}},
                     range=[0, max_x], ticksuffix="×")
    fig.update_yaxes(side="left", tickfont={"size": 11, "color": th.TEXT})
    return fig


def stock_volume_chart(symbol: str, days: list[pd.DataFrame]) -> go.Figure:
    """Last ~20 trading days: delivered vs intraday shares plus closing price."""
    if not symbol or not days:
        return empty_figure("Click a stock row above to see its 20-day volume story.", 300)
    rows = []
    for df in days[:22]:
        if df is None or df.empty:
            continue
        sub = df[df["symbol"] == symbol]
        if not sub.empty:
            rows.append(sub.iloc[0])
    if not rows:
        return empty_figure(f"No recent trading history found for {symbol}.", 300)
    hist = pd.DataFrame(rows).sort_values("date")
    dates = pd.to_datetime(hist["date"], utc=True).dt.strftime("%d %b")
    vol = hist["volume"].fillna(0.0).clip(lower=0.0)
    deliv = hist["deliv_qty"].fillna(0.0).clip(lower=0.0)
    deliv = np.minimum(deliv, vol)
    intraday = (vol - deliv).clip(lower=0.0)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=dates, y=deliv, name="Delivered (shares taken home)",
        marker={"color": th.SERIES[0]},
        hovertemplate="%{x}: %{y:,.0f} delivered<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        x=dates, y=intraday, name="Intraday (in & out same day)",
        marker={"color": "rgba(51, 140, 237, 0.28)"},
        hovertemplate="%{x}: %{y:,.0f} intraday<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=dates, y=hist["close"], name="Close price (₹)", yaxis="y2",
        mode="lines+markers", line={"color": th.SERIES[3], "width": 2},
        marker={"size": 5},
        hovertemplate="%{x}: ₹%{y:,.2f}<extra></extra>",
    ))
    fig.update_layout(**th.base_layout(
        310, {"l": 64, "r": 64, "t": 32, "b": 38},
        barmode="stack", hovermode="x unified", dragmode=False, uirevision=f"bm-stk-{symbol}",
    ))
    fig.update_xaxes(title={"text": f"{symbol} — last {len(hist)} trading days", "font": {"size": 11, "color": th.TEXT_2}})
    fig.update_yaxes(title={"text": "Shares traded", "font": {"size": 11, "color": th.TEXT_2}}, side="left")
    fig.update_layout(yaxis2={
        "title": {"text": "Close price (₹)", "font": {"size": 11, "color": th.SERIES[3]}},
        "overlaying": "y", "side": "right", "showgrid": False,
        "tickfont": {"size": 11, "color": th.SERIES[3]},
    })
    return fig


if __name__ == "__main__":
    demo = pd.DataFrame([
        {"symbol": "ABC", "change_pct": 4.2, "vol_ratio": 5.1, "turnover_cr": 180.0,
         "deliv_pct": 62.0, "reading": "Heavy buying, mostly delivery (investors taking shares home)"},
        {"symbol": "XYZ", "change_pct": -2.1, "vol_ratio": 2.8, "turnover_cr": 60.0,
         "deliv_pct": 21.0, "reading": "Mostly intraday trading (traders in and out the same day)"},
    ])
    print("bubble traces:", len(shockers_bubble(demo).data))
    flows = pd.DataFrame([
        {"industry": "IT", "stocks": 10, "turnover_cr": 900.0, "turnover_ratio": 1.6, "pct_up": 70.0},
        {"industry": "Banks", "stocks": 12, "turnover_cr": 1200.0, "turnover_ratio": 0.9, "pct_up": 40.0},
    ])
    print("sector traces:", len(sector_bars(flows).data))
