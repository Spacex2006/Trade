"""Plotly dark-theme figures for the Cipla (NSE) live dashboard.

All internal timestamps are UTC and converted to naive IST (``Asia/Kolkata``)
for display; rangebreaks hide weekends and non-trading NSE hours.
"""

from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from cipla import settings as S
from cipla.charts import relative_strength
from dashboard import theme as th
from dashboard.figures import empty_figure


def ist_naive(index: pd.Index) -> list:
    """Convert UTC timestamps to naive IST datetimes for Plotly display.

    Yahoo Finance stamps NSE daily bars at midnight IST (18:30 UTC the prior
    day), so converting to IST places every bar on its true trading date.
    """
    idx = pd.DatetimeIndex(index)
    ist = idx.tz_convert(S.NSE_TZ) if idx.tz is not None else idx
    return list(ist.tz_localize(None).to_pydatetime()) if ist.tz is not None else list(ist.to_pydatetime())


def _range_breaks(timeframe: str) -> list[dict]:
    """Hide weekends and, on intraday views, hours outside 09:15–15:30 IST."""
    breaks: list[dict] = [{"bounds": ["sat", "mon"]}]
    if timeframe in ("1D", "5D", "1M"):
        breaks.append({"bounds": [15.5, 9.25], "pattern": "hour"})
    return breaks


def _session_vwap(df: pd.DataFrame) -> pd.Series:
    """Session VWAP = ``cumsum(typical * vol) / cumsum(vol)`` (avg price paid today)."""
    typical = (df["high"] + df["low"] + df["close"]) / 3.0
    vol = df["volume"].fillna(0.0).clip(lower=0.0)
    return (typical * vol).cumsum() / vol.cumsum().replace(0.0, float("nan"))


def make_price_chart(
    df: pd.DataFrame,
    ticker: str,
    timeframe: str,
    chart_type: str = "candle",
    prev_close: float = float("nan"),
) -> go.Figure:
    """Price + volume chart (with VWAP and prior-close line on 1D view)."""
    name = S.DISPLAY.get(ticker, ticker)
    if df is None or df.empty:
        return empty_figure(f"{name} {timeframe} data unavailable", 500)

    is_index = ticker.startswith("^")
    unit = "pts" if is_index else S.CURRENCY_SYMBOL
    x = ist_naive(df.index)
    show_vol = bool("volume" in df.columns and df["volume"].fillna(0.0).sum() > 0)
    fig = make_subplots(
        rows=2 if show_vol else 1, cols=1, shared_xaxes=True,
        vertical_spacing=0.02, row_heights=[0.8, 0.2] if show_vol else [1.0],
    )

    if chart_type == "candle":
        fig.add_trace(go.Candlestick(
            x=x, open=df["open"], high=df["high"], low=df["low"], close=df["close"], name=name,
            increasing={"line": {"color": th.UP, "width": 1}, "fillcolor": th.UP},
            decreasing={"line": {"color": th.DOWN, "width": 1}, "fillcolor": th.DOWN},
        ), row=1, col=1)
    else:
        prefix = "" if is_index else S.CURRENCY_SYMBOL
        fig.add_trace(go.Scatter(
            x=x, y=df["close"], mode="lines", name=name, line={"color": th.SERIES[0], "width": 2},
            hovertemplate=f"{prefix}%{{y:,.2f}}<extra>{name}</extra>",
        ), row=1, col=1)

    if timeframe == "1D":
        if show_vol:
            fig.add_trace(go.Scatter(
                x=x, y=_session_vwap(df), mode="lines", name="VWAP", line={"color": th.SERIES[3], "width": 1.6},
                hovertemplate=f"VWAP {S.CURRENCY_SYMBOL if not is_index else ''}%{{y:,.2f}}<extra></extra>",
            ), row=1, col=1)
        if math.isfinite(prev_close) and prev_close > 0:
            fig.add_hline(y=prev_close, line_dash="dash", line_color=th.TEXT_3, row=1, col=1,
                          annotation_text=f"prev close {prev_close:,.2f}", annotation_position="bottom left",
                          annotation_font={"size": 10, "color": th.TEXT_2})

    if show_vol:
        up = (df["close"] >= df["open"]).to_numpy()
        fig.add_trace(go.Bar(x=x, y=df["volume"], name="Volume", showlegend=False,
                             marker={"color": [th.UP if u else th.DOWN for u in up], "opacity": 0.45, "line": {"width": 0}},
                             hovertemplate="Vol %{y:,.0f}<extra></extra>"), row=2, col=1)

    layout = th.base_layout(
        500, margin={"l": 8, "r": 62, "t": 34, "b": 28},
        title={"text": f"{name} · {timeframe} ({unit})", "x": 0.01, "y": 0.98,
               "font": {"size": 13, "color": th.TEXT}},
        uirevision=f"{ticker}|{timeframe}", showlegend=timeframe == "1D" and show_vol,
    )
    fig.update_layout(**layout, xaxis_rangeslider_visible=False, bargap=0.1)
    fig.update_layout(legend={"x": 0.35, "xanchor": "left"})  # keep clear of the title (as the NVDA chart does)
    fig.update_xaxes(**layout["xaxis"], rangebreaks=_range_breaks(timeframe))
    fig.update_yaxes(**layout["yaxis"])
    if not is_index:
        fig.update_yaxes(tickprefix=S.CURRENCY_SYMBOL, row=1, col=1)
    if show_vol:
        cap = float(df["volume"].quantile(0.98)) * 1.3
        fig.update_yaxes(showspikes=False, tickformat="~s", row=2, col=1,
                         range=[0, cap] if math.isfinite(cap) and cap > 0 else None, fixedrange=True)
    return fig


def make_peers_chart(history_map: dict[str, pd.DataFrame], timeframe: str = "1Y") -> go.Figure:
    """Percentage change from first bar for Cipla, pharma peers, and Nifty Pharma.

    Rebasing every stock to 0% lets you compare a ₹600 stock and a ₹6,000 stock
    on the same axis; Cipla is bold so stock-specific moves stand out.
    """
    ordered = [S.CORE] + S.PEERS + [S.SECTOR_INDEX]
    palette = th.SERIES + ["#9887ef", th.TEXT_2]
    fig = go.Figure()
    for i, sym in enumerate(ordered):
        df = history_map.get(sym)
        if df is None or df.empty or "close" not in df.columns:
            continue
        close = df["close"].dropna()
        if len(close) < 1 or float(close.iloc[0]) <= 0:
            continue
        pct = (close / float(close.iloc[0]) - 1.0) * 100.0
        is_core, is_sec = sym == S.CORE, sym == S.SECTOR_INDEX
        fig.add_trace(go.Scatter(
            x=ist_naive(pct.index), y=pct.values, mode="lines", name=S.DISPLAY[sym],
            line={"color": th.SERIES[0] if is_core else palette[i % len(palette)],
                  "width": 2.8 if is_core else 1.6, "dash": "dash" if is_sec else "solid"},
            hovertemplate=f"{S.DISPLAY[sym]} %{{y:+.2f}}%<extra></extra>",
        ))
    if not fig.data:
        return empty_figure("Peer history unavailable", 400)
    fig.add_hline(y=0, line_dash="dot", line_color=th.TEXT_3)
    fig.update_layout(**th.base_layout(400, margin={"l": 8, "r": 52, "t": 28, "b": 28}, uirevision=f"peers|{timeframe}"))
    fig.update_xaxes(rangebreaks=_range_breaks(timeframe))
    fig.update_yaxes(ticksuffix="%")
    return fig


def make_relative_chart(daily_map: dict[str, pd.DataFrame]) -> go.Figure:
    """1Y relative strength: Cipla / Nifty Pharma and Cipla / Nifty 50 (start = 100)."""
    cipla = daily_map.get(S.CORE, pd.DataFrame())
    if cipla is None or cipla.empty:
        return empty_figure("Cipla daily history unavailable", 420)
    fig = go.Figure()
    for sym, colour in ((S.SECTOR_INDEX, th.SERIES[1]), (S.BENCHMARK, th.TEXT_2)):
        idx_df = daily_map.get(sym)
        if idx_df is None or idx_df.empty:
            continue
        rs = relative_strength(cipla["close"], idx_df["close"])
        if rs.empty:
            continue
        fig.add_trace(go.Scatter(
            x=ist_naive(rs.index), y=rs.values, mode="lines",
            name=f"Cipla / {S.DISPLAY[sym]}", line={"color": colour, "width": 2.0},
            hovertemplate=f"Cipla/{S.DISPLAY[sym]} %{{y:.1f}}<extra></extra>",
        ))
    if not fig.data:
        return empty_figure("Benchmark history unavailable", 420)
    fig.add_hline(y=100, line_dash="dot", line_color=th.TEXT_3)
    fig.update_layout(**th.base_layout(420, margin={"l": 8, "r": 52, "t": 28, "b": 28}, uirevision="rel|1Y"))
    fig.update_yaxes(title={"text": "Start = 100", "font": {"size": 11, "color": th.TEXT_3}})
    return fig


def make_vix_chart(daily_map: dict[str, pd.DataFrame]) -> go.Figure:
    """India VIX over the last 6 months (~126 trading days) — implied 30d fear."""
    vix = daily_map.get(S.VOL_INDEX)
    tail = vix["close"].dropna().tail(126) if (vix is not None and not vix.empty) else pd.Series(dtype="float64")
    if tail.empty:
        return empty_figure("India VIX unavailable", 160)
    fig = go.Figure(go.Scatter(
        x=ist_naive(tail.index), y=tail.values, mode="lines", name="India VIX",
        line={"color": th.SERIES[3], "width": 2}, fill="tozeroy", fillcolor="rgba(210,142,5,0.08)",
        hovertemplate="%{x|%b %d}: %{y:.2f}<extra></extra>",
    ))
    fig.add_hline(y=20, line_dash="dot", line_color=th.TEXT_3)
    fig.update_layout(**th.base_layout(160, {"l": 4, "r": 36, "t": 4, "b": 20}, showlegend=False, dragmode=False))
    fig.update_yaxes(range=[max(0.0, float(tail.min()) * 0.85), float(tail.max()) * 1.1])
    return fig


if __name__ == "__main__":
    idx = pd.date_range("2026-01-07 03:45", periods=5, freq="1min", tz="UTC")
    sample = pd.DataFrame({"open": [1500, 1502, 1501, 1505, 1504], "high": [1503, 1504, 1506, 1507, 1508],
                           "low": [1499, 1500, 1500, 1503, 1503], "close": [1502, 1501, 1505, 1504, 1507],
                           "volume": [1000, 1500, 900, 1200, 800]}, index=idx)
    fig = make_price_chart(sample, "CIPLA.NS", "1D", "candle", prev_close=1498.0)
    print("Demo figure traces:", len(fig.data), "title:", fig.layout.title.text)
