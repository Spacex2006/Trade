"""Dash layout and small view helpers for the Cipla (NSE) Market Desk.

Mirrors the structure of ``dashboard/layout.py`` so both desks share a calm
dark visual language while keeping NSE data, tickers, and controls separate.
No network calls happen during import or layout construction.
"""

from __future__ import annotations

import math

import pandas as pd
from dash import dash_table, dcc, html

from cipla import settings as S
from cipla_dashboard.data import TIMEFRAMES
from cipla_dashboard.nse_session import nse_status
from dashboard import theme as th
from dashboard.components import learn_link

KEEP = {"persistence": True, "persistence_type": "local"}
PEER_COLS = [
    ("name", "Name", None), ("last_price", "Last", ",.2f"), ("change_pct", "Chg %", "+.2f"),
    ("realised_vol_21d", "Vol 21d %", ".0f"), ("rsi_14", "RSI 14", ".0f"),
    ("beta_nifty_60d", "β Nifty", ".2f"), ("corr_cipla_60d", "Corr Cipla", ".2f"),
]


def _seg(id_: str, options: list[tuple[str, str]], value: str) -> dcc.RadioItems:
    return dcc.RadioItems(id=id_, options=[{"label": lbl, "value": v} for lbl, v in options],
                          value=value, className="seg", inline=True, **KEEP)


def _labelled(label: str, control) -> html.Div:
    return html.Div([html.Span(label, className="tool-label"), control],
                    style={"display": "flex", "alignItems": "center"})


def fmt(val: object, spec: str) -> str:
    """Format a finite number or return an em-dash placeholder (never fabricate)."""
    try:
        num = float(val)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "—"
    return format(num, spec) if math.isfinite(num) else "—"


def ticker_strip(snap: pd.DataFrame, active: str) -> list[html.Button]:
    """Clickable horizontal strip showing price and daily change per NSE ticker."""
    buttons: list[html.Button] = []
    for r in snap.itertuples(index=False):
        chg = float(r.change_pct)
        arrow = "▲" if chg > 0 else "▼" if chg < 0 else ""
        prefix = "" if str(r.ticker).startswith("^") else S.CURRENCY_SYMBOL
        buttons.append(html.Button([
            html.Div([html.B(r.name), html.Span(r.source, style={"color": th.TEXT_3, "fontSize": "9.5px", "marginLeft": "6px"})]),
            html.Div([
                html.Span(f"{prefix}{fmt(r.last_price, ',.2f')}", className="num", style={"marginRight": "6px"}),
                html.Span(f"{arrow} {fmt(chg, '+.2f')}%", className="num", style={"color": th.change_color(chg), "fontSize": "12px"}),
            ], style={"marginTop": "2px"}),
        ], id={"type": "cipla-tick", "ticker": r.ticker}, n_clicks=0, title=r.role,
            className="tick active" if r.ticker == active else "tick"))
    return buttons


def stock_profile(row: pd.Series | None) -> html.Div:
    """Compact stat row below the chart: day range, 52w range, beta, corr, role."""
    if row is None:
        return html.Div("Snapshot unavailable for this ticker.", style={"color": th.TEXT_2, "marginTop": "10px"})
    pfx = "" if str(row["ticker"]).startswith("^") else S.CURRENCY_SYMBOL
    stats = [
        ("Day range", f"{pfx}{fmt(row['day_low'], ',.2f')} – {pfx}{fmt(row['day_high'], ',.2f')}"),
        ("52w range", f"{pfx}{fmt(row['wk52_low'], ',.2f')} – {pfx}{fmt(row['wk52_high'], ',.2f')}"),
        ("Beta vs Nifty 60d", fmt(row["beta_nifty_60d"], ".2f")),
        ("Corr w/ Cipla 60d", fmt(row["corr_cipla_60d"], ".2f")),
        ("Role", str(row["role"])),
    ]
    return html.Div([html.Div([html.Div(k, className="stat-label"), html.Div(v, className="stat-value")]) for k, v in stats],
                    className="profile")


def peers_table_data(snap: pd.DataFrame) -> list[dict]:
    """Convert snapshot rows into JSON-safe dicts for Dash DataTable."""
    rows: list[dict] = []
    for rec in snap.to_dict("records"):
        out: dict = {}
        for key, _, _ in PEER_COLS:
            val = rec.get(key)
            if key == "realised_vol_21d" and isinstance(val, float) and math.isfinite(val):
                val = val * 100.0
            if isinstance(val, float) and not math.isfinite(val):
                val = None
            out[key] = round(val, 4) if isinstance(val, float) else val
        rows.append(out)
    return rows


def _peers_table() -> dash_table.DataTable:
    cols = [{"name": n, "id": k, "type": "numeric" if f else "text",
             **({"format": {"specifier": f}} if f else {})} for k, n, f in PEER_COLS]
    return dash_table.DataTable(
        id="peers-table", data=[], columns=cols, sort_action="native", style_as_list_view=True,
        style_table={"overflowX": "auto", "marginTop": "12px"},
        style_header={"backgroundColor": th.PANEL_2, "color": th.TEXT_2, "border": "none", "fontSize": "11px"},
        style_cell={"backgroundColor": th.PANEL, "color": th.TEXT, "border": "none",
                    "borderBottom": f"1px solid {th.BORDER}", "padding": "7px 10px", "fontSize": "12px"},
        style_cell_conditional=[{"if": {"column_id": "name"}, "textAlign": "left", "fontWeight": "700"}],
        style_data_conditional=[
            {"if": {"filter_query": "{change_pct} > 0", "column_id": "change_pct"}, "color": th.UP},
            {"if": {"filter_query": "{change_pct} < 0", "column_id": "change_pct"}, "color": th.DOWN},
        ],
    )


def _header() -> html.Header:
    info = nse_status()
    badge = {"marginLeft": "12px", "padding": "2px 9px", "borderRadius": "999px", "fontSize": "11px",
             "fontWeight": "600", "border": f"1px solid {info['badge_color']}", "color": info["badge_color"]}
    src_style = {"marginLeft": "12px", "padding": "2px 9px", "borderRadius": "999px", "fontSize": "11px",
                 "border": f"1px solid {th.BORDER}", "color": th.TEXT_2}
    return html.Header([
        html.Div([
            html.Span("Cipla", style={"fontWeight": "800", "fontSize": "18px", "marginRight": "8px"}),
            html.Span("Market Desk", style={"fontSize": "16px", "color": th.TEXT_2}),
            html.Span(f"● {info['session']}", id="session-badge", style=badge),
            html.Span("Yahoo Finance (delayed)", id="source-badge", style=src_style),
        ], style={"display": "flex", "alignItems": "center", "flexWrap": "wrap"}),
        html.Div([
            html.Span(info["ist_str"], id="clock-ist", className="num", style={"marginRight": "16px"}),
            html.Span(f"Local {info['local_str']}", id="clock-local", className="num", style={"marginRight": "16px", "color": th.TEXT_2}),
            html.Span(info["countdown_str"], id="clock-countdown", className="num", style={"color": th.TEXT_2}),
        ], style={"fontSize": "12px"}),
    ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center",
              "flexWrap": "wrap", "gap": "8px", "marginBottom": "14px"})


def build_layout() -> html.Div:
    """Construct the root Dash layout with zero network I/O."""
    tabs = dcc.Tabs(id="tabs", value="chart", className="tabs-bar", **KEEP, children=[
        dcc.Tab(label="Chart", value="chart", className="tab", selected_className="tab--selected", children=[
            html.Div([_labelled("Type", _seg("chart-type", [("Candles", "candle"), ("Line", "line")], "candle"))], className="toolbar"),
            dcc.Loading(dcc.Graph(id="price-chart", config=th.GRAPH_CONFIG), type="dot", color=th.ACCENT, delay_show=400),
            html.Div(id="stock-profile"),
        ]),
        dcc.Tab(label="Peers", value="peers", className="tab", selected_className="tab--selected", children=[
            dcc.Graph(id="peers-chart", config=th.GRAPH_CONFIG),
            _peers_table(),
        ]),
        dcc.Tab(label="Relative strength", value="relative", className="tab", selected_className="tab--selected", children=[
            dcc.Graph(id="relative-chart", config=th.GRAPH_CONFIG),
            html.Div(["A rising line above 100 means Cipla beat the benchmark over the past year, even if both fell. ",
                      learn_link("10-indian-market-cipla")], style={"fontSize": "12px", "color": th.TEXT_2, "marginTop": "8px"}),
        ]),
    ])
    workspace = html.Div([
        html.Div([
            _labelled("Symbol", dcc.Dropdown(id="symbol", options=[{"label": S.DISPLAY[t], "value": t} for t in S.UNIVERSE],
                                             value=S.CORE, clearable=False, style={"width": "145px"}, **KEEP)),
            _labelled("Timeframe", _seg("timeframe", [(k, k) for k in TIMEFRAMES], "1D")),
        ], className="toolbar ws-tools"),
        tabs,
    ], className="panel ws")
    side = html.Div([
        html.Div([html.Div(["India VIX · 6m implied fear", learn_link("02-returns-and-volatility")], className="panel-title"),
                  dcc.Graph(id="vix-chart", config=th.STATIC_CONFIG)], className="panel"),
        html.Div([
            html.Div(["News", dcc.RadioItems(id="news-scope", options=[{"label": "All stocks", "value": "all"}, {"label": "Cipla only", "value": "symbol"}],
                                             value="all", className="seg", inline=True, **KEEP)], className="panel-title"),
            html.Div(id="news-feed", style={"maxHeight": "calc(100vh - 380px)", "minHeight": "380px", "overflowY": "auto"}),
        ], className="panel"),
    ], className="side")
    timers = html.Div([
        dcc.Interval(id="clock-interval", interval=1000),
        dcc.Interval(id="prices-interval", interval=15000),
        dcc.Interval(id="news-interval", interval=300000),
    ])
    footer = html.Footer([
        html.Span("Prices: Yahoo Finance (delayed). ", id="footer-source"),
        "Education and paper analysis only, not financial advice. ",
        html.Span("Last updated: —", id="last-updated"),
    ], className="foot")
    return html.Div([timers, _header(), html.Div(id="ticker-strip", className="strip"),
                     html.Div(id="kpis", className="kpi-grid"),
                     html.Div([workspace, side], className="main-grid"), footer], className="shell")


if __name__ == "__main__":
    root = build_layout()
    print("Built Cipla layout root:", type(root).__name__, "children:", len(root.children))
