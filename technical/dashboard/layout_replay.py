"""Layout builder for the Replay & Prediction Quiz tab.

Kept separate from ``layout.py`` so each layout module stays short and readable.
Stores ONLY bar indices (never future prices) in session storage.
"""

from __future__ import annotations

from dash import dcc, html

from dashboard import theme as th
from dashboard.components import learn_link
from dashboard.replay_logic import MODES

_BTN_STYLE = {
    "background": th.PANEL_2,
    "border": f"1px solid {th.BORDER}",
    "borderRadius": "6px",
    "color": th.TEXT,
    "padding": "5px 10px",
    "fontSize": "12px",
    "cursor": "pointer",
}
_PRIMARY_BTN_STYLE = {
    **_BTN_STYLE,
    "background": th.ACCENT,
    "border": f"1px solid {th.ACCENT}",
    "fontWeight": "600",
}


def replay_tab() -> dcc.Tab:
    """Build the 5th workspace tab: Replay & prediction quiz."""
    mode_opts = [{"label": info["label"], "value": key} for key, info in MODES.items()]
    toolbar = html.Div([
        dcc.RadioItems(
            id="replay-mode",
            options=mode_opts,
            value="daily",
            className="seg",
            inline=True,
            persistence=True,
            persistence_type="local",
        ),
        html.Button("New random point", id="replay-new", n_clicks=0, style=_BTN_STYLE),
        html.Button("Step +1 bar", id="replay-step1", n_clicks=0, style=_BTN_STYLE),
        html.Button("Step +10 bars", id="replay-step10", n_clicks=0, style=_BTN_STYLE),
        html.Span(id="replay-step-note", style={"fontSize": "11px", "color": th.TEXT_3}),
        learn_link("09-replay-and-prediction"),
    ], className="toolbar")

    pred_row = html.Div([
        html.Span(id="replay-prompt", style={"fontSize": "13px", "color": th.TEXT}),
        dcc.RadioItems(
            id="replay-guess",
            options=[
                {"label": "▲ Up", "value": "up"},
                {"label": "▼ Down", "value": "down"},
            ],
            value=None,
            className="seg",
            inline=True,
        ),
        html.Div([
            html.Span("Confidence", className="tool-label"),
            html.Div(
                dcc.Slider(
                    id="replay-conf",
                    min=50,
                    max=90,
                    step=10,
                    value=60,
                    marks={v: {"label": f"{v}%", "style": {"color": th.TEXT_2, "fontSize": "11px"}} for v in range(50, 100, 10)},
                    included=False,
                ),
                style={"width": "190px", "display": "inline-block", "verticalAlign": "middle"},
            ),
        ], style={"display": "flex", "alignItems": "center"}),
        html.Button("Reveal", id="replay-reveal", n_clicks=0, style=_PRIMARY_BTN_STYLE),
    ], className="toolbar", style={"marginTop": "10px", "paddingTop": "10px", "borderTop": f"1px solid {th.BORDER}"})

    score_header = html.Div([
        html.Span("Scoreboard", className="panel-title", style={"marginBottom": 0}),
        html.Button("Reset score", id="replay-reset", n_clicks=0, style=_BTN_STYLE),
    ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "margin": "14px 0 8px"})

    return dcc.Tab(
        label="Replay",
        value="replay",
        className="tab",
        selected_className="tab--selected",
        children=[
            toolbar,
            dcc.Loading(
                dcc.Graph(id="replay-chart", config=th.GRAPH_CONFIG),
                type="dot",
                color=th.ACCENT,
                delay_show=400,
            ),
            pred_row,
            html.Div(id="replay-result", style={"marginTop": "6px", "minHeight": "22px"}),
            score_header,
            html.Div(id="replay-score"),
            dcc.Store(id="replay-state", storage_type="session"),
            dcc.Store(id="replay-history", storage_type="local", data=[]),
        ],
    )
