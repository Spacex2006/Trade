"""Page layout: header, ticker strip, KPI row, tabbed workspace, side rail.

Instead of squeezing every chart onto one screen, the workspace has four tabs
(Chart, Peers, Compare, Options). The ticker strip, symbol and timeframe stay
visible above all tabs; each tab only shows the controls it uses. Choices are
saved in the browser (``persistence``) so a reload keeps your setup.
"""

from __future__ import annotations

from dash import dcc, html

import config
from dashboard import theme as th
from dashboard.components import learn_link, session_info_now
from dashboard.components_stock import peer_table
from dashboard.history import TIMEFRAMES
from dashboard.layout_replay import replay_tab

KEEP = {"persistence": True, "persistence_type": "local"}
OVERLAYS = [("Volume", "volume"), ("VWAP", "vwap"), ("SMA 20", "sma20"), ("SMA 50", "sma50"),
            ("Prev close", "prev"), ("Sessions", "sessions"), ("News", "news"), ("Earnings", "earnings")]


def _seg(id_: str, options: list[tuple[str, str]], value: str) -> dcc.RadioItems:
    return dcc.RadioItems(id=id_, options=[{"label": lbl, "value": v} for lbl, v in options], value=value,
                          className="seg", inline=True, **KEEP)


def _labelled(label: str, control) -> html.Div:
    return html.Div([html.Span(label, className="tool-label"), control], style={"display": "flex", "alignItems": "center"})


def _header() -> html.Header:
    info = session_info_now()
    return html.Header([
        html.Div([
            html.Span("NVDA", style={"fontWeight": "800", "fontSize": "18px", "marginRight": "8px"}),
            html.Span("Market Desk", style={"fontSize": "16px", "color": th.TEXT_2}),
            html.Span(info["session"], id="session-badge", style={"marginLeft": "14px"}),
        ], style={"display": "flex", "alignItems": "center"}),
        html.Div([
            html.Span(f"ET {info['et_str']}", id="clock-et", className="num", style={"marginRight": "16px"}),
            html.Span(f"Local {info['local_str']}", id="clock-local", className="num", style={"marginRight": "16px", "color": th.TEXT_2}),
            html.Span(info["countdown_str"], id="clock-countdown", className="num", style={"color": th.TEXT_2}),
        ], style={"fontSize": "12px"}),
    ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap",
              "gap": "8px", "marginBottom": "14px"})


def _chart_tab() -> dcc.Tab:
    tools = html.Div([
        _labelled("Type", _seg("chart-type", [("Candles", "candle"), ("Line", "line"), ("Area", "area")], "candle")),
        _labelled("Show", dcc.Checklist(id="overlays", options=[{"label": lbl, "value": v} for lbl, v in OVERLAYS],
                                        value=["volume", "vwap", "prev", "sessions", "news", "earnings"], className="chips", inline=True, **KEEP)),
    ], className="toolbar")
    hint = html.Div("Scroll to zoom · drag to pan · double-click to reset · range buttons jump to the latest bars",
                    style={"fontSize": "11px", "color": th.TEXT_3, "marginTop": "-4px"})
    return dcc.Tab(label="Chart", value="chart", className="tab", selected_className="tab--selected", children=[
        tools, dcc.Loading(dcc.Graph(id="price-chart", config=th.GRAPH_CONFIG), type="dot", color=th.ACCENT, delay_show=400),
        hint, html.Div(id="stock-profile"),
    ])


def _peers_tab() -> dcc.Tab:
    return dcc.Tab(label="Peers", value="peers", className="tab", selected_className="tab--selected", children=[
        html.Div(["Each panel: % change over the timeframe, same scale for all. Grey line = NVDA. Click a panel or row to open its chart. ",
                  learn_link("04-correlation-beta-lead-lag")], style={"fontSize": "12px", "color": th.TEXT_2, "marginBottom": "8px"}),
        dcc.Graph(id="peer-grid", config=th.STATIC_CONFIG),
        html.Div(peer_table(), style={"marginTop": "14px"}),
    ])


def _compare_tab() -> dcc.Tab:
    choices = [{"label": t, "value": t} for t in config.TRADABLE]
    return dcc.Tab(label="Compare", value="compare", className="tab", selected_className="tab--selected", children=[
        html.Div([_labelled(f"NVDA + up to {th.MAX_COMPARE - 1}",
                            dcc.Checklist(id="compare-pick", options=choices, value=["NVDA", "QQQ", "TSM", "AMD"],
                                          className="chips", inline=True, **KEEP))], className="toolbar"),
        dcc.Graph(id="compare-chart", config=th.GRAPH_CONFIG),
        dcc.Store(id="compare-slots", data={}, storage_type="local"),
    ])


def _options_tab() -> dcc.Tab:
    return dcc.Tab(label="Options", value="options", className="tab", selected_className="tab--selected", children=[
        html.Div([
            _labelled("Expiry", dcc.Dropdown(id="expiry-dropdown", clearable=False, placeholder="Loading…", style={"width": "170px"})),
            html.Span(["NVDA chain, ~15 min delayed. IV and Greeks computed by our Black-Scholes code. ", learn_link("06-options-and-greeks")],
                      style={"fontSize": "12px", "color": th.TEXT_2}),
        ], className="toolbar"),
        html.Div(id="options-cards", className="kpi-grid"),
        html.Div([dcc.Graph(id="smile-chart", config=th.GRAPH_CONFIG), html.Div(id="greeks-table")],
                 style={"display": "grid", "gridTemplateColumns": "minmax(0,1fr) minmax(0,1.2fr)", "gap": "14px"}),
    ])


def build_layout() -> html.Div:
    """Create the root Dash layout."""
    workspace = html.Div([
        html.Div([
            _labelled("Symbol", dcc.Dropdown(id="symbol", options=[{"label": t, "value": t} for t in config.UNIVERSE],
                                             value="NVDA", clearable=False, style={"width": "120px"}, **KEEP)),
            _labelled("Timeframe", _seg("timeframe", [(k, k) for k in TIMEFRAMES], "1D")),
        ], className="toolbar ws-tools"),
        dcc.Tabs(id="tabs", value="chart", className="tabs-bar",
                 children=[_chart_tab(), _peers_tab(), _compare_tab(), _options_tab(), replay_tab()], **KEEP),
    ], className="panel ws")

    side = html.Div([
        html.Div([html.Div(["VIX · market fear gauge", learn_link("02-returns-and-volatility")], className="panel-title"),
                  dcc.Graph(id="vix-chart", config=th.STATIC_CONFIG)], className="panel"),
        html.Div([
            html.Div(["News", dcc.RadioItems(id="news-scope", options=[{"label": "All stocks", "value": "all"}, {"label": "NVDA only", "value": "symbol"}],
                                             value="all", className="seg", inline=True, **KEEP)], className="panel-title"),
            html.Div(id="news-feed", style={"maxHeight": "calc(100vh - 360px)", "minHeight": "420px", "overflowY": "auto"}),
        ], className="panel"),
    ], className="side")

    timers = html.Div([
        dcc.Interval(id="clock-interval", interval=1000),
        dcc.Interval(id="prices-interval", interval=config.REFRESH_PRICES_SECONDS * 1000),
        dcc.Interval(id="news-interval", interval=config.REFRESH_NEWS_SECONDS * 1000),
        dcc.Interval(id="options-interval", interval=config.REFRESH_OPTIONS_SECONDS * 1000),
    ])
    footer = html.Footer([
        "Yahoo Finance prices ~1 min delayed, options ~15 min. Education and paper analysis only, not financial advice. ",
        html.Span("Last updated: —", id="last-updated"),
    ], className="foot")
    return html.Div([timers, _header(), html.Div(id="ticker-strip", className="strip"),
                     html.Div(id="context-cards", className="kpi-grid"),
                     html.Div([workspace, side], className="main-grid"), footer], className="shell")
