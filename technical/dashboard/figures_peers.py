"""Peer charts: a small-multiples grid and an overlay comparison chart.

Both plot % change from a common start, so a $100 stock and a $900 stock share
one scale. In the grid every panel has the same y-range and NVDA drawn as a
faint grey reference, so "moved more than NVDA today" is visible at a glance.
"""

from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from dashboard import theme as th
from dashboard.figures import empty_figure
from dashboard.figures_price import et_naive, range_breaks

GRID_COLS = 4


def _last(series: pd.Series) -> float:
    s = series.dropna()
    return float(s.iloc[-1]) if not s.empty else float("nan")


def make_peer_grid(rebased: pd.DataFrame, timeframe: str, roles: dict[str, str]) -> go.Figure:
    """One mini chart per ticker (same y-scale), NVDA as grey reference line.

    Click a panel to open that ticker in the Chart tab (``customdata`` holds
    the ticker so the callback knows which one was clicked).
    """
    if rebased.empty:
        return empty_figure("Peer data unavailable", 560)
    tickers = list(rebased.columns)
    rows = math.ceil(len(tickers) / GRID_COLS)
    titles = []
    for t in tickers:
        chg = _last(rebased[t])
        arrow = "▲" if chg > 0 else "▼" if chg < 0 else ""
        colour = th.change_color(chg)
        titles.append(f"<b>{t}</b>  <span style='color:{colour}'>{arrow} {chg:+.2f}%</span>" if math.isfinite(chg) else f"<b>{t}</b>")
    fig = make_subplots(rows=rows, cols=GRID_COLS, shared_xaxes=False, shared_yaxes="all",
                        subplot_titles=titles, vertical_spacing=0.09, horizontal_spacing=0.025)
    x = et_naive(rebased.index)
    nvda = rebased["NVDA"] if "NVDA" in rebased.columns else None
    for i, t in enumerate(tickers):
        r, c = i // GRID_COLS + 1, i % GRID_COLS + 1
        if nvda is not None and t != "NVDA":
            fig.add_trace(go.Scatter(x=x, y=nvda, mode="lines", line={"color": th.TEXT_3, "width": 1},
                                     hoverinfo="skip", showlegend=False, customdata=[t] * len(x)), row=r, col=c)
        colour = th.SERIES[0] if t == "NVDA" else th.change_color(_last(rebased[t]))
        fig.add_trace(go.Scatter(
            x=x, y=rebased[t], mode="lines", name=t, showlegend=False, customdata=[t] * len(x),
            line={"color": colour, "width": 1.8},
            hovertemplate=f"<b>{t}</b> %{{y:+.2f}}%<br>%{{x|%b %d %H:%M}}<extra>{roles.get(t, '')[:40]}</extra>",
        ), row=r, col=c)
        fig.add_hline(y=0, line_color=th.BORDER, line_width=1, row=r, col=c)
    fig.update_layout(**th.base_layout(170 * rows + 30, {"l": 8, "r": 40, "t": 30, "b": 10},
                                       hovermode="closest", dragmode=False, showlegend=False, uirevision=f"grid|{timeframe}"))
    fig.update_xaxes(showticklabels=False, showgrid=False, showspikes=False, rangebreaks=range_breaks(timeframe))
    fig.update_yaxes(ticksuffix="%", side="right", gridcolor=th.GRID, showspikes=False, tickfont={"size": 10, "color": th.TEXT_3})
    fig.update_annotations(font={"size": 12, "color": th.TEXT}, xanchor="left", x=None)
    for ann, i in zip(fig.layout.annotations, range(len(tickers))):
        dom = fig.layout[f"xaxis{'' if i == 0 else i + 1}"].domain
        ann.x = dom[0]
    return fig


def make_compare_chart(rebased: pd.DataFrame, slots: dict[str, int], timeframe: str) -> go.Figure:
    """Overlay % paths of the chosen tickers, each named at its line end.

    Colours follow the ticker (``slots``), not its position, so removing one
    ticker never repaints the others.
    """
    if rebased.empty:
        return empty_figure("Pick tickers to compare", 520)
    x = et_naive(rebased.index)
    fig = go.Figure()
    for t in rebased.columns:
        colour = th.SERIES[slots.get(t, 0) % len(th.SERIES)]
        fig.add_trace(go.Scatter(
            x=x, y=rebased[t], mode="lines", name=t,
            line={"color": colour, "width": 2.6 if t == "NVDA" else 1.8},
            hovertemplate=f"{t} %{{y:+.2f}}%<extra></extra>",
        ))
        last = _last(rebased[t])
        if math.isfinite(last):
            fig.add_annotation(x=x[-1], y=last, text=f"<b>{t}</b> {last:+.2f}%", showarrow=False,
                               xanchor="left", xshift=6, font={"size": 11, "color": th.TEXT}, bgcolor=th.PANEL)
    fig.add_hline(y=0, line_color=th.TEXT_3, line_dash="dot", line_width=1)
    fig.update_layout(**th.base_layout(520, {"l": 8, "r": 110, "t": 8, "b": 28}, uirevision=f"cmp|{timeframe}"))
    fig.update_xaxes(rangebreaks=range_breaks(timeframe), range=[x[0], x[-1]])
    fig.update_yaxes(ticksuffix="%", side="left")
    return fig
