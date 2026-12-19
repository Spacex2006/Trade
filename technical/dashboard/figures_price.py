"""Main price chart: candles or line, volume pane, optional overlays.

The x-axis uses New York (ET) wall-clock time because that is the clock US
sessions are defined in. Range buttons ("15m", "1h", ...) jump to the most
recent bars; scroll-wheel zoom and drag-pan work anywhere, and ``uirevision``
keeps that view through the 30-second data refresh.
"""

from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from analytics.indicators import sma
from dashboard import theme as th
from dashboard.figures import empty_figure
from dashboard.figures_events import add_earnings_markers, add_news_markers
from utils.timeutils import to_et

RANGE_BUTTONS: dict[str, list[tuple[int, str, str]]] = {
    "1D": [(15, "minute", "15m"), (30, "minute", "30m"), (1, "hour", "1h"), (2, "hour", "2h")],
    "5D": [(2, "hour", "2h"), (1, "day", "1d"), (2, "day", "2d")],
    "1M": [(1, "day", "1d"), (7, "day", "1w"), (14, "day", "2w")],
    "6M": [(1, "month", "1m"), (3, "month", "3m")],
    "1Y": [(1, "month", "1m"), (3, "month", "3m"), (6, "month", "6m")],
}
OVERLAY_COLORS = {"vwap": th.SERIES[3], "sma20": th.SERIES[2], "sma50": th.SERIES[4]}


def et_naive(index: pd.Index) -> list:
    """Convert UTC timestamps to naive ET datetimes (what Plotly should show).

    Daily bars are stamped 00:00 UTC on their trading date. Shifting those to
    ET would move each candle to 19:00/20:00 the evening before, so Monday's
    bar would land on Sunday and vanish inside the hidden weekend. A series
    made only of midnight stamps is therefore kept on its own calendar date.
    """
    idx = pd.DatetimeIndex(index)
    utc = idx.tz_convert("UTC") if idx.tz is not None else idx
    if len(utc) and (utc == utc.normalize()).all():
        return list(utc.tz_localize(None).to_pydatetime()) if utc.tz is not None else list(utc.to_pydatetime())
    return [to_et(ts.to_pydatetime()).replace(tzinfo=None) for ts in idx]


def range_breaks(timeframe: str) -> list[dict]:
    """Hide weekends (and the empty overnight hours) so candles sit edge to edge."""
    if timeframe == "1D":
        return []
    breaks = [{"bounds": ["sat", "mon"]}]
    if timeframe in ("5D", "1M"):
        breaks.append({"bounds": [20, 4], "pattern": "hour"})  # Yahoo has no 20:00-04:00 ET bars
    return breaks


def _range_selector(timeframe: str) -> dict:
    buttons = [{"count": c, "step": s, "stepmode": "backward", "label": lbl} for c, s, lbl in RANGE_BUTTONS.get(timeframe, [])]
    buttons.append({"step": "all", "label": "All"})
    return {"buttons": buttons, "x": 0, "y": 1.0, "yanchor": "bottom", "bgcolor": th.PANEL_2,
            "activecolor": th.BORDER, "bordercolor": th.BORDER, "borderwidth": 1,
            "font": {"size": 11, "color": th.TEXT_2}}


def _shade_sessions(fig: go.Figure, x: list, sessions: list[str]) -> None:
    """Tint pre-market / after-hours blocks; regular hours stay unshaded."""
    start = 0
    for i in range(1, len(sessions) + 1):
        if i == len(sessions) or sessions[i] != sessions[start]:
            colour = th.SESSION_SHADES.get(sessions[start])
            if colour:
                label = th.SESSION_LABELS.get(sessions[start], "") if (i - start) > len(x) * 0.06 else ""
                fig.add_vrect(x0=x[start], x1=x[i - 1], fillcolor=colour, layer="below", line_width=0, row="all", col=1)
                if label:
                    fig.add_annotation(x=x[start], y=1, xref="x", yref="paper", text=label, showarrow=False,
                                       xanchor="left", yanchor="top", font={"size": 10, "color": th.TEXT_3})
            start = i


def make_price_chart(
    df: pd.DataFrame,
    ticker: str,
    timeframe: str,
    chart_type: str = "candle",
    overlays: list[str] | None = None,
    prev_close: float = float("nan"),
    news: pd.DataFrame | None = None,
    earnings: pd.DataFrame | None = None,
) -> go.Figure:
    """Build the main chart for one ticker with the user's chosen options."""
    overlays = overlays or []
    if df is None or df.empty:
        return empty_figure(f"{ticker} {timeframe} data unavailable", 520)
    x = et_naive(df.index)
    show_vol = "volume" in overlays and df["volume"].fillna(0).sum() > 0
    fig = make_subplots(rows=2 if show_vol else 1, cols=1, shared_xaxes=True,
                        vertical_spacing=0.02, row_heights=[0.8, 0.2] if show_vol else [1.0])

    if chart_type == "candle":
        fig.add_trace(go.Candlestick(
            x=x, open=df["open"], high=df["high"], low=df["low"], close=df["close"], name=ticker,
            increasing={"line": {"color": th.UP, "width": 1}, "fillcolor": th.UP},
            decreasing={"line": {"color": th.DOWN, "width": 1}, "fillcolor": th.DOWN},
        ), row=1, col=1)
    else:
        fig.add_trace(go.Scatter(
            x=x, y=df["close"], mode="lines", name=ticker, line={"color": th.SERIES[0], "width": 2},
            fill="tozeroy" if chart_type == "area" else None, fillcolor="rgba(51,140,237,0.10)",
            hovertemplate="$%{y:.2f}<extra>" + ticker + "</extra>",
        ), row=1, col=1)

    if "vwap" in overlays and "vwap" in df.columns and df["vwap"].notna().any():
        fig.add_trace(go.Scatter(x=x, y=df["vwap"], mode="lines", name="VWAP",
                                 line={"color": OVERLAY_COLORS["vwap"], "width": 1.5},
                                 hovertemplate="VWAP $%{y:.2f}<extra></extra>"), row=1, col=1)
    for key, window in (("sma20", 20), ("sma50", 50)):
        if key in overlays and len(df) > window:
            fig.add_trace(go.Scatter(x=x, y=sma(df["close"], window), mode="lines", name=f"SMA {window}",
                                     line={"color": OVERLAY_COLORS[key], "width": 1.3},
                                     hovertemplate=f"SMA {window} $%{{y:.2f}}<extra></extra>"), row=1, col=1)
    if "prev" in overlays and timeframe == "1D" and math.isfinite(prev_close) and prev_close > 0:
        fig.add_hline(y=prev_close, line_dash="dot", line_color=th.TEXT_3, row=1, col=1,
                      annotation_text=f"prev close {prev_close:.2f}", annotation_position="bottom left",
                      annotation_font={"size": 10, "color": th.TEXT_2})
    if show_vol:
        up = (df["close"] >= df["open"]).to_numpy()
        fig.add_trace(go.Bar(x=x, y=df["volume"], name="Volume", showlegend=False,
                             marker={"color": [th.UP if u else th.DOWN for u in up], "opacity": 0.45, "line": {"width": 0}},
                             hovertemplate="Vol %{y:,.0f}<extra></extra>"), row=2, col=1)
    if "sessions" in overlays and "session" in df.columns and timeframe in ("1D", "5D", "1M"):
        _shade_sessions(fig, x, df["session"].astype(str).tolist())
    if "news" in overlays:
        add_news_markers(fig, df, x, ticker, news)
    if "earnings" in overlays:
        add_earnings_markers(fig, df, earnings)

    layout = th.base_layout(520, uirevision=f"{ticker}|{timeframe}", showlegend=len(fig.data) > (2 if show_vol else 1))
    fig.update_layout(**layout, xaxis_rangeslider_visible=False, bargap=0.1)
    fig.update_xaxes(**{k: v for k, v in layout["xaxis"].items()}, rangebreaks=range_breaks(timeframe))
    fig.update_yaxes(**layout["yaxis"])
    fig.update_xaxes(rangeselector=_range_selector(timeframe), row=1, col=1)
    fig.update_yaxes(tickprefix="$", row=1, col=1)
    if show_vol:
        # Opening/closing auctions print 10-50x normal volume; cap the axis so
        # the rest of the day is still readable (spikes are clipped, not hidden).
        cap = float(df["volume"].quantile(0.98)) * 1.3
        fig.update_yaxes(showspikes=False, tickformat="~s", row=2, col=1,
                         range=[0, cap] if cap > 0 else None, fixedrange=True)
    fig.update_layout(legend={"x": 0.35, "xanchor": "left"})
    return fig
