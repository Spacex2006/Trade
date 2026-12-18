"""Plotly figure builders for the visual market analyser.

Each function returns a standalone :class:`plotly.graph_objects.Figure` styled
with the ``plotly_white`` template so reports look cohesive and stay readable.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

import config
from analytics.correlation import correlation_matrix
from analytics.indicators import macd, rsi, sma
from analytics.returns import drawdown, log_returns, rolling_volatility

TEMPLATE = "plotly_white"
BLUE, ORANGE, GREEN, RED, PURPLE, SLATE = (
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#5c6670",
)
_LEGEND_TOP = {"orientation": "h", "y": 1.09}


def _rebase_100(series: pd.Series) -> pd.Series:
    """Scale a price series so its first valid observation equals 100."""
    clean = series.dropna()
    return (clean / clean.iloc[0]) * 100.0 if not clean.empty else clean


def price_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Candlestick price chart with SMA 20/50/200 and volume bars."""
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.05,
        row_heights=[0.74, 0.26], subplot_titles=(f"{ticker} Price & Moving Averages", "Volume"),
    )
    fig.add_trace(go.Candlestick(
        x=df.index, open=df["open"], high=df["high"], low=df["low"], close=df["close"],
        name=ticker, increasing_line_color=GREEN, decreasing_line_color=RED,
    ), row=1, col=1)
    for window, color in ((20, BLUE), (50, ORANGE), (200, PURPLE)):
        fig.add_trace(go.Scatter(
            x=df.index, y=sma(df["close"], window), mode="lines",
            name=f"SMA {window}", line={"width": 1.6, "color": color},
        ), row=1, col=1)
    vol_colors = [GREEN if c >= o else RED for o, c in zip(df["open"], df["close"])]
    fig.add_trace(go.Bar(
        x=df.index, y=df["volume"], name="Volume", marker_color=vol_colors, opacity=0.65,
    ), row=2, col=1)
    fig.update_layout(
        template=TEMPLATE, height=580, hovermode="x unified",
        title=f"{ticker} — Price Action, Moving Averages & Volume",
        xaxis_rangeslider_visible=False, legend=_LEGEND_TOP,
    )
    fig.update_yaxes(title_text="Adjusted Price", row=1, col=1)
    fig.update_yaxes(title_text="Shares", row=2, col=1)
    fig.update_xaxes(title_text="Date (UTC)", row=2, col=1)
    return fig


def momentum_panel(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Two-panel momentum view: Wilder RSI(14) and MACD(12, 26, 9)."""
    macd_df = macd(df["close"])
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08,
        subplot_titles=(f"{ticker} RSI (14)", f"{ticker} MACD (12, 26, 9)"),
    )
    fig.add_trace(go.Scatter(
        x=df.index, y=rsi(df["close"], 14), name="RSI(14)", line={"color": BLUE},
    ), row=1, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color=RED, annotation_text="70", row=1, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color=GREEN, annotation_text="30", row=1, col=1)
    hist_colors = [GREEN if v >= 0 else RED for v in macd_df["histogram"].fillna(0.0)]
    fig.add_trace(go.Bar(
        x=df.index, y=macd_df["histogram"], name="Histogram",
        marker_color=hist_colors, opacity=0.55,
    ), row=2, col=1)
    fig.add_trace(go.Scatter(
        x=df.index, y=macd_df["macd"], name="MACD", line={"color": BLUE, "width": 1.6},
    ), row=2, col=1)
    fig.add_trace(go.Scatter(
        x=df.index, y=macd_df["signal"], name="Signal", line={"color": ORANGE, "width": 1.4},
    ), row=2, col=1)
    fig.update_layout(
        template=TEMPLATE, height=520, hovermode="x unified",
        title=f"{ticker} — Momentum Panel (RSI & MACD)", legend=_LEGEND_TOP,
    )
    fig.update_yaxes(title_text="RSI", range=[0, 100], row=1, col=1)
    fig.update_yaxes(title_text="MACD", row=2, col=1)
    fig.update_xaxes(title_text="Date (UTC)", row=2, col=1)
    return fig


def volatility_chart(
    df: pd.DataFrame, ticker: str, vix: pd.DataFrame | None = None,
) -> go.Figure:
    """Rolling 21-day and 63-day annualised volatility vs VIX on secondary axis."""
    rets = log_returns(df["close"])
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    for window, color in ((21, BLUE), (63, ORANGE)):
        vol = rolling_volatility(rets, window=window) * 100.0
        fig.add_trace(go.Scatter(
            x=vol.index, y=vol, name=f"{ticker} {window}d Realised Vol (%)",
            line={"color": color, "width": 1.8},
        ), secondary_y=False)
    if vix is not None and not vix.empty and "close" in vix.columns:
        vix_aligned = vix["close"].reindex(df.index).ffill()
        fig.add_trace(go.Scatter(
            x=vix_aligned.index, y=vix_aligned, name="^VIX (Implied Vol %)",
            line={"color": SLATE, "width": 1.4, "dash": "dot"},
        ), secondary_y=True)
    fig.update_layout(
        template=TEMPLATE, height=440, hovermode="x unified",
        title=f"{ticker} — Rolling Annualised Volatility vs ^VIX", legend=_LEGEND_TOP,
    )
    fig.update_xaxes(title_text="Date (UTC)")
    fig.update_yaxes(title_text=f"{ticker} Realised Volatility (%)", secondary_y=False)
    fig.update_yaxes(title_text="^VIX Level (Annualised %)", secondary_y=True)
    return fig


def normalised_performance_chart(closes: pd.DataFrame, ticker: str = "NVDA") -> go.Figure:
    """Rebase prices to 100 to compare relative performance across groups."""
    fig = go.Figure()
    if ticker in closes.columns:
        ser = _rebase_100(closes[ticker])
        fig.add_trace(go.Scatter(x=ser.index, y=ser, name=ticker, line={"color": GREEN, "width": 2.6}))
    for label, members, color in (
        ("Supply Chain (eq-wt)", config.SUPPLY_CHAIN, BLUE),
        ("Hyperscalers (eq-wt)", config.HYPERSCALERS, PURPLE),
    ):
        cols = [t for t in members if t in closes.columns and t != ticker]
        if cols:
            avg = pd.concat([_rebase_100(closes[c]) for c in cols], axis=1).mean(axis=1)
            fig.add_trace(go.Scatter(x=avg.index, y=avg, name=label, line={"color": color, "width": 2.0}))
    for bench, color in (("QQQ", ORANGE), ("SPY", SLATE)):
        if bench in closes.columns and bench != ticker:
            ser = _rebase_100(closes[bench])
            fig.add_trace(go.Scatter(
                x=ser.index, y=ser, name=bench, line={"color": color, "width": 1.7, "dash": "dash"},
            ))
    fig.add_hline(y=100, line_dash="dot", line_color="#999999")
    fig.update_layout(
        template=TEMPLATE, height=450, hovermode="x unified",
        title=f"Normalised Performance (Start = 100): {ticker} vs Ecosystem & Benchmarks",
        xaxis_title="Date (UTC)", yaxis_title="Indexed Value (Start = 100)", legend=_LEGEND_TOP,
    )
    return fig


def correlation_heatmap(closes: pd.DataFrame, tradable: list[str] | None = None) -> go.Figure:
    """Correlation heatmap of daily log returns for the tradable universe."""
    cols = [t for t in (tradable or config.TRADABLE) if t in closes.columns]
    # Correlate daily log returns (stationary changes), never raw price levels.
    corr = correlation_matrix(closes[cols].apply(log_returns).dropna(how="all"))
    fig = go.Figure(go.Heatmap(
        z=corr.values, x=list(corr.columns), y=list(corr.index),
        zmin=-1, zmax=1, colorscale="RdBu_r", text=corr.round(2).values, texttemplate="%{text}",
        hovertemplate="%{y} vs %{x}: %{z:.2f}<extra></extra>", colorbar={"title": "Corr"},
    ))
    fig.update_layout(
        template=TEMPLATE, height=540, yaxis={"autorange": "reversed"},
        title="Daily Log-Return Correlation Heatmap (Tradable Universe)",
        xaxis_title="Ticker", yaxis_title="Ticker",
    )
    return fig


def drawdown_chart(closes: pd.DataFrame, ticker: str = "NVDA", benchmark: str = "QQQ") -> go.Figure:
    """Compare peak-to-trough percentage declines for ``ticker`` vs ``benchmark``."""
    fig = go.Figure()
    if ticker in closes.columns:
        dd = drawdown(closes[ticker].dropna()) * 100.0
        fig.add_trace(go.Scatter(
            x=dd.index, y=dd, name=f"{ticker} Drawdown",
            line={"color": RED, "width": 1.8}, fill="tozeroy", fillcolor="rgba(214,39,40,0.16)",
        ))
    if benchmark in closes.columns and benchmark != ticker:
        dd_b = drawdown(closes[benchmark].dropna()) * 100.0
        fig.add_trace(go.Scatter(
            x=dd_b.index, y=dd_b, name=f"{benchmark} Drawdown",
            line={"color": BLUE, "width": 1.6, "dash": "dash"},
        ))
    fig.update_layout(
        template=TEMPLATE, height=400, hovermode="x unified",
        title=f"Drawdown Comparison: {ticker} vs {benchmark}",
        xaxis_title="Date (UTC)", yaxis_title="Drawdown from Prior Peak (%)", legend=_LEGEND_TOP,
    )
    return fig


if __name__ == "__main__":
    from data.prices import close_matrix, load_prices

    sample = load_prices(["NVDA", "QQQ", "SPY", "^VIX"], period="6mo", interval="1d")
    panel = close_matrix(sample)
    if "NVDA" in sample:
        for f in (
            price_chart(sample["NVDA"], "NVDA"), momentum_panel(sample["NVDA"], "NVDA"),
            volatility_chart(sample["NVDA"], "NVDA", sample.get("^VIX")),
            normalised_performance_chart(panel, "NVDA"),
            correlation_heatmap(panel, [t for t in panel.columns if not t.startswith("^")]),
            drawdown_chart(panel, "NVDA", "QQQ"),
        ):
            print(f"Built figure: {f.layout.title.text} ({len(f.data)} traces)")
