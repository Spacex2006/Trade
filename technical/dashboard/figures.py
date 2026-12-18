"""Plotly figures for the live NVDA learning dashboard.

Uses a consistent dark theme (``plotly_dark``) with high-contrast colours so
session boundaries, NVDA relative performance, and the volatility smile are
readable at a glance.
"""

from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go

from utils.timeutils import to_et

TEMPLATE = "plotly_dark"
BG_PANEL = "#121826"
BG_PLOT = "#0f1522"
NVDA_GREEN = "#76b900"
ACCENT_BLUE = "#60a5fa"
ACCENT_RED = "#f87171"
ACCENT_AMBER = "#fbbf24"

SESSION_SHADES = {
    "pre_market": "rgba(251, 191, 36, 0.08)",
    "regular": "rgba(118, 185, 0, 0.06)",
    "after_hours": "rgba(96, 165, 250, 0.09)",
    "overnight": "rgba(167, 139, 250, 0.08)",
}
SESSION_LABELS = {
    "pre_market": "Pre-market",
    "regular": "Regular",
    "after_hours": "After-hours",
    "overnight": "Overnight",
}


def _base_layout(title: str, height: int, yaxis_title: str, margin: dict[str, int] | None = None) -> dict:
    return {
        "template": TEMPLATE,
        "paper_bgcolor": BG_PANEL,
        "plot_bgcolor": BG_PLOT,
        "height": height,
        "margin": margin or {"l": 46, "r": 16, "t": 34, "b": 34},
        "title": {"text": title, "font": {"size": 13}},
        "yaxis_title": yaxis_title,
    }


def empty_figure(message: str, height: int = 320) -> go.Figure:
    """Return a clean placeholder figure showing why data is unavailable."""
    fig = go.Figure()
    fig.add_annotation(
        text=message, x=0.5, y=0.5, xref="paper", yref="paper",
        showarrow=False, font={"size": 13, "color": "#94a3b8"},
    )
    fig.update_layout(
        template=TEMPLATE, paper_bgcolor=BG_PANEL, plot_bgcolor=BG_PLOT, height=height,
        margin={"l": 20, "r": 20, "t": 30, "b": 20},
        xaxis={"visible": False}, yaxis={"visible": False},
    )
    return fig


def _add_session_shading(fig: go.Figure, et_times: list, sessions: list[str]) -> None:
    """Shade contiguous session blocks on the intraday chart background."""
    start_idx = 0
    for i in range(1, len(sessions) + 1):
        if i == len(sessions) or sessions[i] != sessions[start_idx]:
            sess = sessions[start_idx]
            colour = SESSION_SHADES.get(sess)
            if colour:
                fig.add_vrect(
                    x0=et_times[start_idx], x1=et_times[i - 1],
                    fillcolor=colour, layer="below", line_width=0,
                    annotation_text=SESSION_LABELS.get(sess, sess),
                    annotation_position="top left",
                    annotation_font={"size": 10, "color": "#cbd5e1"},
                )
            start_idx = i


def make_nvda_chart(intraday_df: pd.DataFrame, prev_close: float = float("nan")) -> go.Figure:
    """1-minute NVDA candlestick with session shading and regular-session VWAP."""
    if intraday_df.empty:
        return empty_figure("NVDA intraday data unavailable", height=360)

    et_times = [to_et(ts.to_pydatetime()) for ts in intraday_df.index]
    fig = go.Figure(
        go.Candlestick(
            x=et_times, open=intraday_df["open"], high=intraday_df["high"],
            low=intraday_df["low"], close=intraday_df["close"], name="NVDA",
            increasing_line_color=NVDA_GREEN, decreasing_line_color=ACCENT_RED,
        )
    )
    if "vwap" in intraday_df.columns and intraday_df["vwap"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=et_times, y=intraday_df["vwap"], mode="lines",
                name="VWAP (regular session)", line={"color": ACCENT_AMBER, "width": 1.8},
                hovertemplate="VWAP: $%{y:.2f}<extra></extra>",
            )
        )
    if math.isfinite(prev_close) and prev_close > 0:
        fig.add_hline(
            y=prev_close, line_dash="dot", line_color="#64748b",
            annotation_text=f"Prev close ${prev_close:.2f}",
            annotation_position="bottom right",
            annotation_font={"size": 10, "color": "#94a3b8"},
        )
    if "session" in intraday_df.columns:
        _add_session_shading(fig, et_times, intraday_df["session"].astype(str).tolist())

    fig.update_layout(
        **_base_layout("NVDA 1-min (ET) — Extended Hours Shaded & Session VWAP", 360, "Price ($)", {"l": 50, "r": 16, "t": 34, "b": 34}),
        xaxis_rangeslider_visible=False, hovermode="x unified",
        legend={"orientation": "h", "y": 1.02, "x": 1, "xanchor": "right", "font": {"size": 10}},
    )
    return fig


def make_comparison_chart(norm_df: pd.DataFrame) -> go.Figure:
    """Intraday % change vs previous close for NVDA (bold) and related stocks."""
    if norm_df.empty:
        return empty_figure("Intraday comparison unavailable", height=320)

    et_times = [to_et(ts.to_pydatetime()) for ts in norm_df.index]
    fig = go.Figure()
    for col in norm_df.columns:
        is_nvda, is_qqq = col == "NVDA", col == "QQQ"
        line = (
            {"width": 3.0, "color": NVDA_GREEN} if is_nvda
            else {"width": 2.0, "color": ACCENT_BLUE, "dash": "dash"} if is_qqq
            else {"width": 1.1}
        )
        fig.add_trace(
            go.Scatter(
                x=et_times, y=norm_df[col], mode="lines", name=col, line=line,
                opacity=1.0 if (is_nvda or is_qqq) else 0.72,
                hovertemplate=f"{col}: %{{y:+.2f}}%<extra></extra>",
            )
        )
    fig.add_hline(y=0.0, line_dash="dot", line_color="#475569")
    fig.update_layout(
        **_base_layout("Intraday % Change vs Prev Close (NVDA bold, QQQ dashed)", 320, "% Change"),
        legend={"orientation": "h", "y": -0.22, "font": {"size": 10}}, hovermode="x unified",
    )
    return fig


def make_smile_chart(smile_df: pd.DataFrame, spot: float) -> go.Figure:
    """Volatility smile: our BS implied vol vs strike for OTM puts and calls."""
    if smile_df is None or smile_df.empty:
        return empty_figure("IV smile unavailable (no valid OTM quotes)", height=290)

    fig = go.Figure()
    for kind, label, colour in (("put", "OTM Puts (our IV)", ACCENT_RED), ("call", "OTM Calls (our IV)", NVDA_GREEN)):
        sub = smile_df[smile_df["kind"] == kind]
        if sub.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=sub["strike"], y=sub["iv"] * 100.0, mode="lines+markers", name=label,
                line={"color": colour, "width": 2}, marker={"size": 5},
                hovertemplate="Strike $%{x:.2f} | IV %{y:.1f}%<extra></extra>",
            )
        )
    yahoo_valid = smile_df.dropna(subset=["yahoo_iv"])
    if not yahoo_valid.empty:
        fig.add_trace(
            go.Scatter(
                x=yahoo_valid["strike"], y=yahoo_valid["yahoo_iv"] * 100.0, mode="markers",
                name="Yahoo IV", marker={"size": 4, "color": "#94a3b8", "symbol": "x"},
                hovertemplate="Strike $%{x:.2f} | Yahoo %{y:.1f}%<extra></extra>",
            )
        )
    if math.isfinite(spot) and spot > 0:
        fig.add_vline(
            x=spot, line_dash="dash", line_color=ACCENT_AMBER,
            annotation_text=f"Spot ${spot:.2f}", annotation_position="top",
            annotation_font={"size": 10, "color": ACCENT_AMBER},
        )
    fig.update_layout(
        **_base_layout("Volatility Smile (OTM Implied Vol vs Strike)", 290, "Implied Vol (%)"),
        xaxis_title="Strike ($)",
        legend={"orientation": "h", "y": 1.02, "x": 1, "xanchor": "right", "font": {"size": 10}},
    )
    return fig


def make_vix_context_chart(daily_map: dict[str, pd.DataFrame]) -> go.Figure:
    """Compact 30-day VIX trend for broad market risk context."""
    vix = daily_map.get("^VIX")
    tail = vix["close"].dropna().tail(30) if (vix is not None and not vix.empty) else pd.Series(dtype="float64")
    if tail.empty:
        return empty_figure("^VIX context unavailable", height=160)
    fig = go.Figure(
        go.Scatter(
            x=tail.index, y=tail.values, mode="lines", fill="tozeroy", name="VIX",
            line={"color": ACCENT_AMBER, "width": 2}, fillcolor="rgba(251, 191, 36, 0.12)",
            hovertemplate="%{x|%Y-%m-%d}: %{y:.2f}<extra></extra>",
        )
    )
    fig.update_layout(**_base_layout("VIX — 30-Day Market Fear Gauge", 160, "Level", {"l": 40, "r": 12, "t": 28, "b": 24}))
    return fig
