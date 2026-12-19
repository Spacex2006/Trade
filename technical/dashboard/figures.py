"""Small shared figures: empty placeholder, VIX context, volatility smile.

The main price chart lives in ``figures_price.py``; peer and compare charts
in ``figures_peers.py``. All read colours from ``theme.py``.
"""

from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go

from dashboard import theme as th


def empty_figure(message: str, height: int = 320) -> go.Figure:
    """Return a clean placeholder figure showing why data is unavailable."""
    fig = go.Figure()
    fig.add_annotation(text=message, x=0.5, y=0.5, xref="paper", yref="paper",
                       showarrow=False, font={"size": 13, "color": th.TEXT_2})
    fig.update_layout(paper_bgcolor=th.PANEL, plot_bgcolor=th.PANEL, height=height,
                      margin={"l": 10, "r": 10, "t": 10, "b": 10},
                      xaxis={"visible": False}, yaxis={"visible": False})
    return fig


def make_vix_context_chart(daily_map: dict[str, pd.DataFrame]) -> go.Figure:
    """60-day VIX line: the market's priced-in fear for the next 30 days.

    Rough reading: below ~15 calm, 15-25 normal, above ~25 stressed. The dotted
    line at 20 is the long-run average, a reference not a signal.
    """
    vix = daily_map.get("^VIX")
    tail = vix["close"].dropna().tail(60) if (vix is not None and not vix.empty) else pd.Series(dtype="float64")
    if tail.empty:
        return empty_figure("^VIX unavailable", 150)
    fig = go.Figure(go.Scatter(
        x=tail.index, y=tail.values, mode="lines", name="VIX",
        line={"color": th.SERIES[3], "width": 2}, fill="tozeroy", fillcolor="rgba(210,142,5,0.08)",
        hovertemplate="%{x|%b %d}: %{y:.2f}<extra></extra>",
    ))
    fig.add_hline(y=20, line_dash="dot", line_color=th.TEXT_3)
    fig.update_layout(**th.base_layout(150, {"l": 4, "r": 34, "t": 4, "b": 20}, showlegend=False, dragmode=False))
    fig.update_yaxes(range=[max(0.0, float(tail.min()) * 0.85), float(tail.max()) * 1.1])
    return fig


def make_smile_chart(smile_df: pd.DataFrame, spot: float) -> go.Figure:
    """Volatility smile: our Black-Scholes implied vol vs strike (OTM only).

    Puts below spot usually carry higher IV than calls above it ("skew"):
    traders pay extra for crash protection.
    """
    if smile_df is None or smile_df.empty:
        return empty_figure("IV smile unavailable (no valid OTM quotes)", 320)
    fig = go.Figure()
    for kind, label, colour in (("put", "OTM puts", th.SERIES[1]), ("call", "OTM calls", th.SERIES[0])):
        sub = smile_df[smile_df["kind"] == kind]
        if sub.empty:
            continue
        fig.add_trace(go.Scatter(
            x=sub["strike"], y=sub["iv"] * 100.0, mode="lines+markers", name=label,
            line={"color": colour, "width": 2}, marker={"size": 6, "line": {"width": 1.5, "color": th.PANEL}},
            hovertemplate="$%{x:.0f}: IV %{y:.1f}%<extra>" + label + "</extra>",
        ))
    yahoo = smile_df.dropna(subset=["yahoo_iv"])
    if not yahoo.empty:
        fig.add_trace(go.Scatter(
            x=yahoo["strike"], y=yahoo["yahoo_iv"] * 100.0, mode="markers", name="Yahoo IV",
            marker={"size": 5, "color": th.TEXT_3, "symbol": "x"},
            hovertemplate="$%{x:.0f}: Yahoo %{y:.1f}%<extra></extra>",
        ))
    if math.isfinite(spot) and spot > 0:
        fig.add_vline(x=spot, line_dash="dash", line_color=th.TEXT_2,
                      annotation_text=f"spot {spot:.2f}", annotation_position="bottom right",
                      annotation_font={"size": 10, "color": th.TEXT_2})
    fig.update_layout(**th.base_layout(320, {"l": 8, "r": 48, "t": 28, "b": 36}, hovermode="closest", uirevision="smile"))
    fig.update_xaxes(title={"text": "Strike ($)", "font": {"size": 11, "color": th.TEXT_3}})
    fig.update_yaxes(ticksuffix="%")
    return fig
