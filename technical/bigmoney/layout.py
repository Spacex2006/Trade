"""Plain-English Dash layout for Big Money Tracker (no network calls here)."""

from __future__ import annotations

from dash import dash_table, dcc, html

from bigmoney.watch import watch_tab
from dashboard import theme as th
from dashboard.components import learn_link, metric_card

_TBL_STYLE = {
    "style_as_list_view": True,
    "style_table": {"overflowX": "auto"},
    "style_header": {
        "backgroundColor": th.PANEL_2, "color": th.TEXT_2, "fontWeight": "600",
        "border": "none", "fontSize": "11px", "padding": "8px 10px",
    },
    "style_cell": {
        "backgroundColor": th.PANEL, "color": th.TEXT, "border": "none",
        "borderBottom": f"1px solid {th.BORDER}", "padding": "7px 10px", "fontSize": "12px",
    },
    "tooltip_delay": 200, "tooltip_duration": None,
}

EXTRA_CSS = f"""
.bm-help-box {{ background: {th.PANEL}; border: 1px solid {th.BORDER}; border-radius: 10px;
  padding: 12px 16px; margin-bottom: 14px; font-size: 12.5px; line-height: 1.5; color: {th.TEXT_2}; }}
.bm-help-btn {{ background: {th.PANEL_2}; color: {th.TEXT}; border: 1px solid {th.BORDER};
  border-radius: 8px; padding: 6px 12px; cursor: pointer; font-size: 12px; font-family: {th.FONT}; }}
.bm-help-btn:hover {{ border-color: {th.ACCENT}; }}
.bm-error {{ color: {th.DOWN}; background: {th.PANEL}; border: 1px solid {th.BORDER};
  border-radius: 8px; padding: 10px 14px; margin-bottom: 10px; font-size: 12px; }}
.bm-note {{ font-size: 12px; color: {th.TEXT_2}; margin-bottom: 10px; }}
.dash-table-tooltip {{ background: {th.PANEL_2} !important; color: {th.TEXT} !important;
  border: 1px solid {th.BORDER} !important; font-family: {th.FONT} !important; font-size: 11.5px !important; }}
"""


def _table(id_: str, columns: list[dict], tooltips: dict[str, str], **extra) -> dash_table.DataTable:
    return dash_table.DataTable(id=id_, data=[], columns=columns, tooltip_header=tooltips,
                                sort_action="native", **_TBL_STYLE, **extra)


def _help_box() -> html.Div:
    items = [
        ("Volume vs normal (×)", "How many times more shares traded today compared with the past 20-day average. 3.4× means over three times normal activity."),
        ("Delivery %", "Share of traded stock actually moved into buyers' demat accounts (taken home), instead of bought and sold the same day by traders."),
        ("Bulk vs Block deal", "Bulk deals are >= 0.5% of a company's shares traded during the day. Block deals are single huge trades (usually institutions) done in NSE's special block window."),
        ("What 'Cr' means", "1 Crore (₹1 Cr) = ₹10 million = 100 lakh. So ₹1,779 Cr is ₹17.79 billion."),
        ("Important", "These highlight unusual patterns, not predictions. Education only — not investment advice."),
    ]
    return html.Div(
        [html.P([html.B(f"{k}: ", style={"color": th.TEXT}), v], style={"margin": "4px 0"}) for k, v in items]
        + [html.P(["Want the full explanation with worked examples? ",
                   learn_link("11-volume-delivery-big-deals", "Read learning note 11 ↗")], style={"margin": "8px 0 0 0"})],
        id="bm-help-box", className="bm-help-box", style={"display": "none"},
    )


def _shockers_tab() -> dcc.Tab:
    cols = [
        {"name": "Stock", "id": "symbol", "type": "text"},
        {"name": "Company", "id": "company", "type": "text"},
        {"name": "Price (₹)", "id": "close", "type": "numeric", "format": {"specifier": ",.2f"}},
        {"name": "Change %", "id": "change_pct", "type": "numeric", "format": {"specifier": "+.2f"}},
        {"name": "Volume (× normal)", "id": "vol_ratio", "type": "numeric", "format": {"specifier": ".1f"}},
        {"name": "Delivery %", "id": "deliv_pct", "type": "numeric", "format": {"specifier": ".0f"}},
        {"name": "Turnover (₹ Cr)", "id": "turnover_cr", "type": "numeric", "format": {"specifier": ",.1f"}},
        {"name": "Reading", "id": "reading", "type": "text"},
    ]
    tips = {
        "symbol": "NSE ticker symbol (EQ series only)",
        "company": "Company name from NSE's list of listed companies",
        "close": "Closing price in Indian rupees",
        "change_pct": "Today's move vs yesterday's close",
        "vol_ratio": "Shares traded today ÷ past 20-day average (higher = more unusual)",
        "deliv_pct": "% of shares actually taken home to demat accounts",
        "turnover_cr": "Total rupees traded today in crores (1 Cr = 10 million)",
        "reading": "Plain-English pattern summary (not a prediction)",
    }
    tbl = _table(
        "bm-shockers-table", cols, tips, row_selectable=False, cell_selectable=True,
        style_cell_conditional=[{"if": {"column_id": c}, "textAlign": "left"} for c in ("symbol", "company", "reading")]
        + [{"if": {"column_id": "reading"}, "whiteSpace": "normal", "minWidth": "300px"}],
        style_data_conditional=[
            {"if": {"filter_query": "{change_pct} > 0", "column_id": "change_pct"}, "color": th.UP},
            {"if": {"filter_query": "{change_pct} < 0", "column_id": "change_pct"}, "color": th.DOWN},
            {"if": {"column_id": "symbol"}, "fontWeight": "700", "cursor": "pointer"},
            {"if": {"state": "active"}, "backgroundColor": th.PANEL_2, "border": "none"},
        ],
    )
    controls = html.Div([
        html.Div([
            html.Span("Stocks", className="tool-label"),
            dcc.RadioItems(
                id="bm-universe", className="seg", inline=True, value="all",
                options=[{"label": "All NSE", "value": "all"}, {"label": "Nifty 500 only", "value": "nifty500"}],
            ),
        ], style={"display": "flex", "alignItems": "center"}),
        html.Div([
            html.Span("Min turnover (₹ Cr)", className="tool-label"),
            html.Div(dcc.Slider(id="bm-min-turnover", min=1, max=100, step=1, value=5,
                                marks={1: "1", 10: "10", 25: "25", 50: "50", 100: "100"},
                                tooltip={"placement": "bottom", "always_visible": False}),
                     style={"width": "260px"}),
        ], style={"display": "flex", "alignItems": "center"}),
    ], className="toolbar")
    return dcc.Tab(label="Volume shockers", value="shockers", className="tab", selected_className="tab--selected", children=[
        controls,
        html.Div(id="bm-shockers-msg"),
        dcc.Loading(dcc.Graph(id="bm-bubble-chart", config=th.GRAPH_CONFIG), type="dot", color=th.ACCENT),
        html.Div("Click any row below for its 20-day volume chart and a detailed, expandable comment.", className="bm-note", style={"marginTop": "8px"}),
        tbl,
        html.Div([
            html.Div("20-day volume story", id="bm-stock-chart-title", className="panel-title"),
            dcc.Graph(id="bm-stock-chart", config=th.STATIC_CONFIG),
            html.Div(id="bm-shocker-detail"),
        ], style={"marginTop": "14px"}),
    ])


def _deal_table(id_: str) -> dash_table.DataTable:
    cols = [
        {"name": "Client", "id": "client", "type": "text"},
        {"name": "Stock", "id": "symbol", "type": "text"},
        {"name": "Action", "id": "side_label", "type": "text"},
        {"name": "Shares", "id": "qty", "type": "numeric", "format": {"specifier": ",.0f"}},
        {"name": "Avg Price (₹)", "id": "avg_price", "type": "numeric", "format": {"specifier": ",.2f"}},
        {"name": "Value (₹ Cr)", "id": "value_cr", "type": "numeric", "format": {"specifier": ",.1f"}},
    ]
    tips = {
        "client": "Institution, fund, or investor reported by NSE",
        "symbol": "Stock ticker traded",
        "side_label": "Whether the client bought or sold",
        "qty": "Total shares traded by this client in the stock today",
        "avg_price": "Volume-weighted average trade price (₹)",
        "value_cr": "Total deal size in rupees crore",
    }
    return _table(
        id_, cols, tips,
        style_cell_conditional=[{"if": {"column_id": c}, "textAlign": "left"} for c in ("client", "symbol", "side_label")],
        style_data_conditional=[
            {"if": {"filter_query": '{side} = "BUY"'}, "color": th.UP},
            {"if": {"filter_query": '{side} = "SELL"'}, "color": th.DOWN},
            {"if": {"column_id": "symbol"}, "fontWeight": "700"},
        ],
    )


def _deals_tab() -> dcc.Tab:
    return dcc.Tab(label="Big deals", value="deals", className="tab", selected_className="tab--selected", children=[
        html.Div(id="bm-deals-msg"),
        html.Div("Block deals (single large institutional trades)", className="panel-title"),
        _deal_table("bm-block-table"),
        html.Div("Bulk deals (>= 0.5% of company shares traded today)", className="panel-title", style={"marginTop": "18px"}),
        _deal_table("bm-bulk-table"),
    ])


def _delivery_tab() -> dcc.Tab:
    cols = [
        {"name": "Stock", "id": "symbol", "type": "text"},
        {"name": "Company", "id": "company", "type": "text"},
        {"name": "Price (₹)", "id": "close", "type": "numeric", "format": {"specifier": ",.2f"}},
        {"name": "Change %", "id": "change_pct", "type": "numeric", "format": {"specifier": "+.2f"}},
        {"name": "Delivery %", "id": "deliv_pct", "type": "numeric", "format": {"specifier": ".0f"}},
        {"name": "20d Avg Deliv %", "id": "avg_deliv_pct_20d", "type": "numeric", "format": {"specifier": ".0f"}},
        {"name": "Volume (× normal)", "id": "vol_ratio", "type": "numeric", "format": {"specifier": ".1f"}},
        {"name": "Turnover (₹ Cr)", "id": "turnover_cr", "type": "numeric", "format": {"specifier": ",.1f"}},
    ]
    tips = {
        "symbol": "NSE ticker symbol", "close": "Closing price (₹)",
        "change_pct": "Today's % move", "deliv_pct": "Today's delivery %",
        "avg_deliv_pct_20d": "Typical delivery % over the prior 20 trading days",
        "vol_ratio": "Volume vs 20-day normal", "turnover_cr": "Rupees traded today (Cr)",
    }
    tbl = _table(
        "bm-delivery-table", cols, tips,
        style_cell_conditional=[{"if": {"column_id": c}, "textAlign": "left"} for c in ("symbol", "company")],
        style_data_conditional=[
            {"if": {"filter_query": "{change_pct} > 0", "column_id": "change_pct"}, "color": th.UP},
            {"if": {"filter_query": "{change_pct} < 0", "column_id": "change_pct"}, "color": th.DOWN},
            {"if": {"column_id": "symbol"}, "fontWeight": "700"},
        ],
    )
    return dcc.Tab(label="Delivery leaders", value="delivery", className="tab", selected_className="tab--selected", children=[
        html.Div("Stocks with volume >= 1.5× normal and delivery % more than 15 points above their 20-day average.", className="bm-note"),
        html.Div(id="bm-delivery-msg"), tbl,
    ])


def _sectors_tab() -> dcc.Tab:
    cols = [
        {"name": "Industry", "id": "industry", "type": "text"},
        {"name": "Stocks", "id": "stocks", "type": "numeric", "format": {"specifier": ".0f"}},
        {"name": "Turnover (₹ Cr)", "id": "turnover_cr", "type": "numeric", "format": {"specifier": ",.0f"}},
        {"name": "Normal 20d (₹ Cr)", "id": "avg_turnover_20d", "type": "numeric", "format": {"specifier": ",.0f"}},
        {"name": "Flow (× normal)", "id": "turnover_ratio", "type": "numeric", "format": {"specifier": ".2f"}},
        {"name": "% Stocks Up", "id": "pct_up", "type": "numeric", "format": {"specifier": ".0f"}},
    ]
    tips = {
        "industry": "NSE industry group (Nifty 500)", "stocks": "Number of Nifty 500 stocks in group",
        "turnover_cr": "Total rupees traded today (Cr)", "avg_turnover_20d": "Average daily turnover over prior 20 days",
        "turnover_ratio": "Today's turnover ÷ 20-day average", "pct_up": "% of stocks in this industry that closed higher",
    }
    tbl = _table(
        "bm-sector-table", cols, tips,
        style_cell_conditional=[{"if": {"column_id": "industry"}, "textAlign": "left"}],
        style_data_conditional=[
            {"if": {"filter_query": "{pct_up} >= 50", "column_id": "pct_up"}, "color": th.UP},
            {"if": {"filter_query": "{pct_up} < 50", "column_id": "pct_up"}, "color": th.DOWN},
        ],
    )
    return dcc.Tab(label="Sector money flow", value="sectors", className="tab", selected_className="tab--selected", children=[
        html.Div("Nifty 500 industries ranked by today's money traded compared with their 20-day normal.", className="bm-note"),
        html.Div(id="bm-sector-msg"),
        dcc.Loading(dcc.Graph(id="bm-sector-chart", config=th.STATIC_CONFIG), type="dot", color=th.ACCENT),
        html.Div(tbl, style={"marginTop": "12px"}),
    ])


def placeholder_cards() -> list[html.Div]:
    return [metric_card(t, "—", "Loading…") for t in ("Biggest deal", "Most unusual volume", "Delivery shocker", "Market mood")]


def build_layout() -> html.Div:
    """Build the complete Big Money Tracker page layout (pure, offline)."""
    header = html.Header([
        html.Div([
            html.Span("Big Money Tracker", style={"fontWeight": "800", "fontSize": "20px", "marginRight": "12px"}),
            html.Span("NSE · end-of-day data for loading…", id="bm-subtitle", style={"fontSize": "13px", "color": th.TEXT_2}),
        ], style={"display": "flex", "alignItems": "baseline", "flexWrap": "wrap", "gap": "4px"}),
        html.Button("How to read this", id="bm-help-btn", n_clicks=0, className="bm-help-btn"),
    ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "8px", "marginBottom": "12px"})

    footer = html.Footer(
        "Source: NSE public end-of-day files (bhavcopy, bulk & block deals). Updated after market close, usually by evening IST. Education only, not investment advice.",
        className="foot",
    )
    tabs = dcc.Tabs(id="bm-tabs", value="shockers", className="tabs-bar",
                    children=[_shockers_tab(), watch_tab(), _deals_tab(), _delivery_tab(), _sectors_tab()])
    return html.Div([
        dcc.Interval(id="bm-refresh", interval=3600 * 1000, n_intervals=0),
        header, _help_box(),
        html.Div(id="bm-status"),
        html.Div(placeholder_cards(), id="bm-headline-cards", className="kpi-grid"),
        html.Div(tabs, className="panel"),
        footer,
    ], className="shell")


if __name__ == "__main__":
    root = build_layout()
    print("Built offline layout:", type(root).__name__, "children:", len(root.children))
