"""Candlestick figure builder for the Replay & Prediction Quiz tab.

Anti-peeking guarantee:
  Before the user commits a prediction and clicks Reveal, bars strictly after
  ``cutoff`` are NEVER passed into the Plotly figure. Inspecting the browser
  DOM or Plotly trace JSON therefore cannot leak the future price path.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from dashboard import theme as th
from dashboard.figures import empty_figure
from dashboard.figures_price import et_naive, range_breaks
from dashboard.replay_logic import MODES


def make_replay_figure(
    df: pd.DataFrame,
    ticker: str,
    cursor: int,
    cutoff: int,
    horizon: int,
    revealed: bool,
    mode: str,
) -> go.Figure:
    """Build the replay chart showing bars up to ``cursor`` only."""
    if df is None or df.empty:
        return empty_figure(f"{ticker} replay data unavailable", 440)
    n = len(df)
    cutoff = max(0, min(int(cutoff), n - 1))
    # Never allow bars after the cutoff to enter the figure before reveal.
    safe_cursor = max(cutoff, min(int(cursor), n - 1)) if revealed else cutoff
    context = int(MODES.get(mode, MODES["daily"])["context"])
    start = max(0, cutoff - context)

    visible = df.iloc[start : safe_cursor + 1]
    x = et_naive(visible.index)
    cutoff_pos = cutoff - start
    x_cutoff = x[cutoff_pos]
    cutoff_close = float(visible["close"].iloc[cutoff_pos])

    fig = go.Figure(go.Candlestick(
        x=x,
        open=visible["open"],
        high=visible["high"],
        low=visible["low"],
        close=visible["close"],
        name=ticker,
        increasing={"line": {"color": th.UP, "width": 1}, "fillcolor": th.UP},
        decreasing={"line": {"color": th.DOWN, "width": 1}, "fillcolor": th.DOWN},
    ))

    # Vertical prediction-point marker (use add_shape for safe datetime axes).
    fig.add_shape(
        type="line",
        x0=x_cutoff,
        x1=x_cutoff,
        y0=0,
        y1=1,
        xref="x",
        yref="paper",
        line={"color": th.WARN, "width": 1.5, "dash": "dash"},
    )
    fig.add_annotation(
        x=x_cutoff,
        y=1,
        xref="x",
        yref="paper",
        text="your prediction point",
        showarrow=False,
        xanchor="right",
        yanchor="top",
        font={"size": 10, "color": th.WARN},
        bgcolor=th.PANEL_2,
        borderpad=2,
    )

    if revealed:
        horizon_end_pos = min(len(x) - 1, cutoff_pos + max(1, int(horizon)))
        fig.add_vrect(
            x0=x_cutoff,
            x1=x[horizon_end_pos],
            fillcolor="rgba(51,140,237,0.14)",
            line_width=0,
            layer="below",
        )
        fig.add_hline(
            y=cutoff_close,
            line_dash="dot",
            line_color=th.TEXT_2,
            annotation_text=f"cutoff ${cutoff_close:.2f}",
            annotation_position="bottom left",
            annotation_font={"size": 10, "color": th.TEXT_2},
        )

    # Replay intraday bars are regular-session only (09:30-16:00 ET), so hide
    # the 16:00-09:30 gap as well as weekends; daily bars only hide weekends.
    breaks = range_breaks("1Y")
    if mode == "intraday":
        breaks = breaks + [{"bounds": [16, 9.5], "pattern": "hour"}]
    layout = th.base_layout(
        440,
        uirevision=f"replay|{ticker}|{mode}|{cutoff}",
        showlegend=False,
    )
    fig.update_layout(**layout, xaxis_rangeslider_visible=False)
    fig.update_xaxes(**layout["xaxis"], rangebreaks=breaks)
    fig.update_yaxes(**layout["yaxis"], tickprefix="$")
    return fig
