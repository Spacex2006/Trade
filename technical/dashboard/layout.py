"""Single-screen responsive CSS-grid layout for the live NVDA dashboard."""

from __future__ import annotations

from dash import dcc, html

import config
from dashboard.components import learn_link, session_info_now

PANEL_STYLE: dict[str, str] = {
    "backgroundColor": "#121826",
    "border": "1px solid #1e293b",
    "borderRadius": "10px",
    "padding": "12px",
    "minWidth": "0",
}

SECTION_HEAD_STYLE: dict[str, str] = {
    "display": "flex",
    "alignItems": "center",
    "justifyContent": "space-between",
    "fontSize": "13px",
    "fontWeight": "600",
    "color": "#e2e8f0",
    "marginBottom": "8px",
}


def build_layout() -> html.Div:
    """Create the root Dash layout (all panels on one responsive screen)."""
    info = session_info_now()
    header = html.Header(
        [
            html.Div(
                [
                    html.Span("NVDA", style={"color": "#76b900", "fontWeight": "800", "fontSize": "20px", "marginRight": "8px"}),
                    html.Span("Live Market Dashboard", style={"fontSize": "16px", "fontWeight": "600", "color": "#f1f5f9"}),
                    html.Span(
                        info["session"],
                        id="session-badge",
                        style={
                            "marginLeft": "12px",
                            "padding": "3px 9px",
                            "borderRadius": "999px",
                            "fontSize": "11px",
                            "fontWeight": "700",
                            "backgroundColor": info["badge_color"],
                            "color": "#ffffff",
                        },
                    ),
                ],
                style={"display": "flex", "alignItems": "center", "flexWrap": "wrap"},
            ),
            html.Div(
                [
                    html.Span(f"ET: {info['et_str']}", id="clock-et", style={"marginRight": "14px", "fontSize": "12px", "color": "#cbd5e1"}),
                    html.Span(f"Local: {info['local_str']}", id="clock-local", style={"marginRight": "14px", "fontSize": "12px", "color": "#cbd5e1"}),
                    html.Span(info["countdown_str"], id="clock-countdown", style={"fontSize": "12px", "color": "#fbbf24", "fontWeight": "600"}),
                ],
                style={"display": "flex", "alignItems": "center", "flexWrap": "wrap"},
            ),
        ],
        style={
            "display": "flex",
            "justifyContent": "space-between",
            "alignItems": "center",
            "flexWrap": "wrap",
            "gap": "8px",
            "padding": "12px 16px",
            "backgroundColor": "#0f172a",
            "border": "1px solid #1e293b",
            "borderRadius": "10px",
            "marginBottom": "12px",
        },
    )

    main_grid = html.Div(
        [
            html.Div(
                [
                    html.Div(id="context-cards", className="kpi-grid", style={"marginBottom": "12px"}),
                    html.Div(
                        [
                            html.Div([html.Span("Price & Sessions"), learn_link("01-markets-basics")], style=SECTION_HEAD_STYLE),
                            dcc.Graph(id="nvda-chart", config={"displayModeBar": False}),
                            html.Div(style={"height": "8px"}),
                            dcc.Graph(id="vix-chart", config={"displayModeBar": False}),
                        ],
                        style={**PANEL_STYLE, "marginBottom": "12px"},
                    ),
                    html.Div(
                        [
                            html.Div([html.Span("Related Stocks & Relative Move"), learn_link("04-correlation-beta-lead-lag")], style=SECTION_HEAD_STYLE),
                            html.Div(id="related-table", style={"marginBottom": "12px"}),
                            dcc.Graph(id="comparison-chart", config={"displayModeBar": False}),
                        ],
                        style=PANEL_STYLE,
                    ),
                ],
                style={"minWidth": "0"},
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.Div([html.Span("Live News Feed"), learn_link("05-news-sentiment-event-studies")], style=SECTION_HEAD_STYLE),
                            html.Div(id="news-feed", style={"maxHeight": "1020px", "overflowY": "auto"}),
                        ],
                        style=PANEL_STYLE,
                    )
                ],
                style={"minWidth": "0"},
            ),
        ],
        className="main-grid",
    )

    options_panel = html.Div(
        [
            html.Div(
                [
                    html.Div([html.Span("NVDA Options & Greeks (~15 min delayed)"), learn_link("06-options-and-greeks")], style={"display": "flex", "alignItems": "center"}),
                    html.Div(
                        dcc.Dropdown(id="expiry-dropdown", clearable=False, placeholder="Loading expiries...", style={"width": "180px", "color": "#0f172a"}),
                    ),
                ],
                style=SECTION_HEAD_STYLE,
            ),
            html.Div(id="options-cards", className="kpi-grid", style={"marginBottom": "12px"}),
            html.Div(
                [
                    dcc.Graph(id="smile-chart", config={"displayModeBar": False}),
                    html.Div(id="greeks-table", style={"overflowX": "auto"}),
                ],
                className="options-grid",
            ),
        ],
        style={**PANEL_STYLE, "marginTop": "12px"},
    )

    footer = html.Footer(
        [
            html.Span("Sources: Yahoo Finance (prices/chains/news), optional Finnhub (news). "),
            html.Span("Prices ~1 min, options ~15 min delayed — paper/education only, not financial advice. "),
            html.Span("Last updated: —", id="last-updated", style={"color": "#cbd5e1"}),
        ],
        style={"marginTop": "12px", "padding": "10px 14px", "fontSize": "11px", "color": "#64748b", "textAlign": "center"},
    )

    timers = html.Div(
        [
            dcc.Interval(id="clock-interval", interval=1000, n_intervals=0),
            dcc.Interval(id="prices-interval", interval=config.REFRESH_PRICES_SECONDS * 1000, n_intervals=0),
            dcc.Interval(id="news-interval", interval=config.REFRESH_NEWS_SECONDS * 1000, n_intervals=0),
            dcc.Interval(id="options-interval", interval=config.REFRESH_OPTIONS_SECONDS * 1000, n_intervals=0),
        ]
    )

    return html.Div([timers, header, main_grid, options_panel, footer], className="dashboard-shell")
