"""Per-stock UI: clickable ticker strip, stock profile panel, sortable peer table.

The profile turns the snapshot row for one ticker into plain-language stats:
where today's price sits in its day and 52-week range, how unusual today's
move is (sigma), and how tightly it tracks NVDA and the Nasdaq (corr, beta).
"""

from __future__ import annotations

import math

import pandas as pd
from dash import dash_table, html

from dashboard import theme as th
from dashboard.components import learn_link


def _f(val: float, fmt: str) -> str:
    try:
        v = float(val)
    except (TypeError, ValueError):
        return "—"
    return fmt.format(v) if math.isfinite(v) else "—"


def _arrow(val: float) -> str:
    return "▲" if val > 0 else "▼" if val < 0 else ""


def ticker_strip(snap: pd.DataFrame, active: str) -> list[html.Button]:
    """One button per ticker with price and day change; the active one is outlined."""
    out: list[html.Button] = []
    for r in snap.itertuples(index=False):
        chg = float(r.change_pct)
        out.append(html.Button([
            html.Div([html.B(r.ticker), html.Span(r.group, style={"color": th.TEXT_3, "fontSize": "10px", "marginLeft": "6px"})]),
            html.Div([
                html.Span(_f(r.last_price, "{:,.2f}"), className="num", style={"marginRight": "6px"}),
                html.Span(f"{_arrow(chg)} {_f(chg, '{:+.2f}%')}", className="num", style={"color": th.change_color(chg), "fontSize": "12px"}),
            ], style={"marginTop": "2px"}),
        ], id={"type": "tick", "ticker": r.ticker}, n_clicks=0, title=r.role,
            className="tick active" if r.ticker == active else "tick"))
    return out


def _stat(label: str, value: str, color: str | None = None, hint: str = "") -> html.Div:
    return html.Div([html.Div(label, className="stat-label", title=hint),
                     html.Div(value, className="stat-value", style={"color": color or th.TEXT})], title=hint)


def _range_bar(label: str, low: float, high: float, last: float) -> html.Div:
    """Where the last price sits between low and high (0% = at low)."""
    ok = all(math.isfinite(v) for v in (low, high, last)) and high > low
    pos = min(max((last - low) / (high - low), 0.0), 1.0) * 100 if ok else 50.0
    return html.Div([
        html.Div(label, className="stat-label"),
        html.Div(className="range-track", children=html.Div(className="range-dot", style={"left": f"{pos:.0f}%"})),
        html.Div([html.Span(_f(low, "{:,.2f}")), html.Span(_f(high, "{:,.2f}"))], className="num",
                 style={"display": "flex", "justifyContent": "space-between", "fontSize": "11px", "color": th.TEXT_2, "marginTop": "6px"}),
    ], style={"gridColumn": "span 2"})


def stock_profile(row: pd.Series | None) -> html.Div:
    """Header line plus a grid of key stats for the selected ticker."""
    if row is None:
        return html.Div("Snapshot unavailable for this ticker.", style={"color": th.TEXT_2})
    chg, sig = float(row["change_pct"]), float(row["move_sigma"])
    unusual = "unusual" if math.isfinite(sig) and abs(sig) >= 2 else "normal"
    header = html.Div([
        html.Span(row["ticker"], style={"fontSize": "22px", "fontWeight": "700", "marginRight": "12px"}),
        html.Span(_f(row["last_price"], "${:,.2f}"), className="num", style={"fontSize": "22px", "marginRight": "10px"}),
        html.Span(f"{_arrow(chg)} {_f(chg, '{:+.2f}%')}", className="num", style={"fontSize": "15px", "color": th.change_color(chg), "marginRight": "14px"}),
        html.Span(row["role"], style={"color": th.TEXT_2}),
    ], style={"display": "flex", "alignItems": "baseline", "flexWrap": "wrap", "gap": "2px"})
    ext = float(row["ext_change_pct"])
    stats = html.Div([
        _range_bar("Day range", row["day_low"], row["day_high"], row["last_price"]),
        _range_bar("52-week range", row["wk52_low"], row["wk52_high"], row["last_price"]),
        _stat("Prev close", _f(row["prev_close"], "${:,.2f}")),
        _stat("Extended hrs", _f(ext, "{:+.2f}%"), th.change_color(ext), "Move outside 09:30-16:00 ET; thin volume, can reverse."),
        _stat("Volume today", _f(row["volume"], "{:,.0f}")),
        _stat("Move size", f"{_f(sig, '{:+.1f}σ')} · {unusual}", None, "Today's move divided by typical daily move (21-day vol). |σ| ≥ 2 happens ~5% of days."),
        _stat("Vol 21d (ann.)", _f(row["realised_vol_21d"] * 100, "{:.0f}%"), None, "Realised volatility: how much it has actually swung, annualised."),
        _stat("Corr to NVDA 60d", _f(row["corr_nvda_60d"], "{:.2f}"), None, "+1 moves in lockstep with NVDA, 0 unrelated."),
        _stat("Beta to QQQ", _f(row["beta_qqq"], "{:.2f}"), None, "β 1.5 → tends to move 1.5% when the Nasdaq-100 moves 1%."),
        _stat("RSI 14", _f(row["rsi_14"], "{:.0f}"), None, "Momentum gauge 0-100; >70 stretched up, <30 stretched down. Not a signal by itself."),
        _stat("vs SMA 50", _f(row["pct_from_sma50"], "{:+.1f}%"), th.change_color(float(row["pct_from_sma50"])), "Distance from the 50-day average price: the medium-term trend."),
    ], className="profile")
    return html.Div([header, stats, html.Div(learn_link("04-correlation-beta-lead-lag", "what do corr and beta mean? ↗"), style={"marginTop": "10px"})])


PEER_COLUMNS = [
    ("ticker", "Ticker", None), ("group", "Group", None), ("last_price", "Last", "{:,.2f}"),
    ("change_pct", "Chg %", "{:+.2f}"), ("ext_change_pct", "Ext %", "{:+.2f}"), ("move_sigma", "σ move", "{:+.2f}"),
    ("realised_vol_21d", "Vol 21d %", "pct"), ("corr_nvda_60d", "Corr NVDA", "{:.2f}"),
    ("beta_qqq", "β QQQ", "{:.2f}"), ("rsi_14", "RSI 14", "{:.0f}"), ("pct_from_sma50", "vs SMA50 %", "{:+.1f}"),
]


def peer_table_data(snap: pd.DataFrame) -> list[dict]:
    """Snapshot rows as plain JSON-safe dicts (NaN -> empty cell)."""
    data = []
    for r in snap.to_dict("records"):
        row = {}
        for key, _, fmt in PEER_COLUMNS:
            v = r.get(key)
            if fmt == "pct":
                v = v * 100 if isinstance(v, float) and math.isfinite(v) else None
            elif isinstance(v, float) and not math.isfinite(v):
                v = None
            row[key] = round(v, 4) if isinstance(v, float) else v
        data.append(row)
    return data


def peer_table() -> dash_table.DataTable:
    """Sortable universe table (empty; rows arrive via callback). Click a row to chart it."""
    up = [{"if": {"filter_query": f"{{{c}}} > 0", "column_id": c}, "color": th.UP} for c in ("change_pct", "ext_change_pct")]
    down = [{"if": {"filter_query": f"{{{c}}} < 0", "column_id": c}, "color": th.DOWN} for c in ("change_pct", "ext_change_pct")]
    num_fmt = {"{:,.2f}": ",.2f", "{:+.2f}": "+.2f", "{:.2f}": ".2f", "{:.0f}": ".0f", "{:+.1f}": "+.1f", "pct": ".0f"}
    columns = [{"name": n, "id": k, "type": "numeric" if f else "text",
                **({"format": {"specifier": num_fmt[f]}} if f else {})} for k, n, f in PEER_COLUMNS]
    return dash_table.DataTable(
        id="peer-table", data=[], columns=columns, sort_action="native", cell_selectable=True,
        style_as_list_view=True,
        style_table={"overflowX": "auto"},
        style_header={"backgroundColor": th.PANEL_2, "color": th.TEXT_2, "fontWeight": "500", "border": "none", "fontSize": "11px"},
        style_cell={"backgroundColor": th.PANEL, "color": th.TEXT, "border": "none", "borderBottom": f"1px solid {th.BORDER}",
                    "padding": "7px 10px", "fontSize": "12px", "cursor": "pointer"},
        style_cell_conditional=[{"if": {"column_id": c}, "textAlign": "left"} for c in ("ticker", "group")],
        style_data_conditional=[*up, *down,
                                {"if": {"column_id": "ticker"}, "fontWeight": "700"},
                                {"if": {"state": "active"}, "backgroundColor": th.PANEL_2, "border": "none"},
                                {"if": {"filter_query": "{ticker} = NVDA", "column_id": "ticker"}, "color": th.ACCENT}],
    )
