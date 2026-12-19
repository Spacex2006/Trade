"""Overlay helpers for news diamonds and earnings markers on the price chart.

Kept separate from ``figures_price.py`` so each module stays small and focused.
News markers sit just above the snapped bar's high so they do not obscure the
candle body; earnings lines span the plot height with an "E" tag at the top
carrying the EPS estimate, reported figure, and surprise percentage on hover.
"""

from __future__ import annotations

import math
import textwrap

import pandas as pd
import plotly.graph_objects as go

from dashboard import theme as th
from dashboard.events import news_in_window, snap_to_bars
from utils.timeutils import to_et

_SENTIMENT_COLOR = {"positive": th.UP, "negative": th.DOWN}


def _window_end_utc(df: pd.DataFrame) -> pd.Timestamp:
    """Return the inclusive UTC window end matching ``df``'s bar granularity.

    Yahoo daily bars are stamped at 00:00 UTC of the trading date itself, so
    extending the window through 23:59:59 UTC keeps same-day headlines visible
    on the latest daily candle.
    """
    end_ts = pd.Timestamp(df.index[-1])
    end_ts = end_ts.tz_localize("UTC") if end_ts.tzinfo is None else end_ts.tz_convert("UTC")
    if len(df) >= 2:
        step = (pd.Timestamp(df.index[-1]) - pd.Timestamp(df.index[0])) / (len(df) - 1)
        if step >= pd.Timedelta(hours=12):
            return end_ts + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
    return end_ts


def _format_title(title: str, max_chars: int = 90) -> str:
    """Truncate a headline to ~90 chars and wrap lightly for Plotly hover."""
    short = textwrap.shorten(str(title or ""), width=max_chars, placeholder="…")
    return "<br>".join(textwrap.wrap(short, width=48)) if short else "Untitled"


def _earnings_hover(row: pd.Series) -> str:
    """Build concise hover text, omitting any unavailable EPS fields."""
    et_dt = to_et(pd.Timestamp(row["date_utc"]).to_pydatetime())
    parts = [f"Earnings {et_dt:%b %d, %Y %H:%M %Z}"]
    est = row.get("eps_estimate", float("nan"))
    rep = row.get("eps_reported", float("nan"))
    surp = row.get("surprise_pct", float("nan"))
    if pd.notna(est) and math.isfinite(float(est)):
        parts.append(f"EPS est {float(est):.2f}")
    if pd.notna(rep) and math.isfinite(float(rep)):
        parts.append(f"reported {float(rep):.2f}")
    if pd.notna(surp) and math.isfinite(float(surp)):
        parts.append(f"surprise {float(surp):+.2f}%")
    return " · ".join(parts)


def add_news_markers(
    fig: go.Figure,
    df: pd.DataFrame,
    x: list,
    ticker: str,
    news: pd.DataFrame | None,
) -> None:
    """Plot diamond markers above the high of each bar containing news."""
    if df is None or df.empty or news is None or news.empty:
        return
    start_ts = pd.Timestamp(df.index[0])
    start_ts = start_ts.tz_localize("UTC") if start_ts.tzinfo is None else start_ts.tz_convert("UTC")
    end_ts = _window_end_utc(df)
    windowed = news_in_window(news, ticker, start_ts, end_ts)
    if windowed.empty:
        return

    positions = snap_to_bars(windowed["published_utc"], pd.DatetimeIndex(df.index))
    xs, ys, colors, hovers, urls = [], [], [], [], []
    highs = df["high"].to_numpy(dtype="float64")
    for (_, row), pos in zip(windowed.iterrows(), positions):
        if pos < 0 or pos >= len(x) or not math.isfinite(highs[pos]):
            continue
        label = str(row.get("sentiment_label") or "")
        tags = row.get("tags") if isinstance(row.get("tags"), (list, tuple)) else []
        tag_str = ", ".join(t.replace("_", " ") for t in tags) if tags else "—"
        publisher = str(row.get("publisher") or "Unknown")
        et_str = to_et(pd.Timestamp(row["published_utc"]).to_pydatetime()).strftime("%b %d %H:%M %Z")
        xs.append(x[pos])
        ys.append(highs[pos] * 1.002)
        colors.append(_SENTIMENT_COLOR.get(label, th.TEXT_2))
        hovers.append(f"{_format_title(row.get('title', ''))}<br>{publisher} · {tag_str}<br>{et_str}")
        urls.append(str(row.get("url") or ""))

    if not xs:
        return
    fig.add_trace(go.Scatter(
        x=xs,
        y=ys,
        mode="markers",
        name="News",
        marker={"symbol": "diamond", "size": 9, "color": colors, "line": {"width": 1, "color": th.PANEL}},
        text=hovers,
        customdata=urls,
        hovertemplate="%{text}<extra>News</extra>",
    ), row=1, col=1)


def add_earnings_markers(
    fig: go.Figure,
    df: pd.DataFrame,
    earnings: pd.DataFrame | None,
) -> None:
    """Draw dotted vertical lines and hoverable 'E' markers for earnings dates."""
    if df is None or df.empty or earnings is None or earnings.empty or "date_utc" not in earnings.columns:
        return
    start_ts = pd.Timestamp(df.index[0])
    start_ts = start_ts.tz_localize("UTC") if start_ts.tzinfo is None else start_ts.tz_convert("UTC")
    end_ts = _window_end_utc(df)

    for _, row in earnings.iterrows():
        raw_dt = row.get("date_utc")
        if raw_dt is None or pd.isna(raw_dt):
            continue
        ts = pd.Timestamp(raw_dt)
        ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
        if not (start_ts <= ts <= end_ts):
            continue
        x_et = to_et(ts.to_pydatetime()).replace(tzinfo=None)
        fig.add_shape(
            type="line",
            x0=x_et,
            x1=x_et,
            y0=0,
            y1=1,
            xref="x",
            yref="paper",
            line={"color": th.WARN, "width": 1, "dash": "dot"},
        )
        fig.add_annotation(
            x=x_et,
            y=1,
            xref="x",
            yref="paper",
            text="E",
            hovertext=_earnings_hover(row),
            showarrow=False,
            yanchor="top",
            font={"size": 10, "color": th.WARN},
            bgcolor=th.PANEL_2,
            bordercolor=th.WARN,
            borderwidth=1,
            borderpad=2,
        )
