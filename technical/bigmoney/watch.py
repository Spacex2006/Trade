"""Expandable detailed comments: the "Pharma watch" tab and stock explainers.

The short one-line reading in the tables answers "anything unusual?". When a
user clicks to expand, they get the full story from `bigmoney.explain`.
Pharma watch always lists Cipla and the other Nifty 500 healthcare stocks,
even on quiet days when none of them reaches the 2× volume shock level:
a quiet day is information too.
"""

from __future__ import annotations

import math

import dash
import pandas as pd
from dash import Input, Output, State, dcc, html

from bigmoney.explain import detailed_comment, volume_band
from dashboard import theme as th

PINNED = "CIPLA"  # shown first and expanded
WATCH_INDUSTRY = "Healthcare"  # NSE's Nifty 500 industry label for pharma, hospitals, diagnostics

WATCH_CSS = f"""
.bm-detail {{ background: {th.PANEL}; border: 1px solid {th.BORDER}; border-radius: 10px;
  margin-bottom: 8px; }}
.bm-detail > summary {{ cursor: pointer; padding: 10px 14px; font-size: 13px; list-style: none;
  display: flex; flex-wrap: wrap; gap: 6px 14px; align-items: baseline; }}
.bm-detail > summary::before {{ content: "▸"; color: {th.TEXT_3}; }}
.bm-detail[open] > summary::before {{ content: "▾"; }}
.bm-detail[open] > summary {{ border-bottom: 1px solid {th.BORDER}; }}
.bm-detail-body {{ padding: 6px 16px 12px 30px; font-size: 13px; line-height: 1.6; color: {th.TEXT_2}; }}
.bm-detail-body h4 {{ margin: 10px 0 2px 0; font-size: 12px; color: {th.TEXT}; text-transform: uppercase;
  letter-spacing: 0.04em; }}
"""


def _fmt(x: float, spec: str, fallback: str = "—") -> str:
    return format(x, spec) if isinstance(x, (int, float)) and math.isfinite(x) else fallback


def stock_details(row: pd.Series, snap: dict, open_: bool = False) -> html.Details:
    """One expandable card: a summary line, and the full commentary inside."""
    chg = row.get("change_pct", float("nan"))
    summary = html.Summary([
        html.B(f"{row.get('company', row['symbol'])} ({row['symbol']})"),
        html.Span(f"₹{_fmt(row.get('close'), ',.2f')}", className="num"),
        html.Span(_fmt(chg, "+.2f") + "%", className="num", style={"color": th.change_color(chg)}),
        html.Span(f"volume {_fmt(row.get('vol_ratio'), '.2f')}× ({volume_band(row.get('vol_ratio'))})"),
        html.Span(f"delivery {_fmt(row.get('deliv_pct'), '.0f')}% (usual {_fmt(row.get('avg_deliv_pct_20d'), '.0f')}%)"),
        html.Span(row.get("reading", ""), style={"color": th.TEXT_3}),
    ])
    sections = detailed_comment(row, sector_of(row["symbol"], snap), history_of(row["symbol"], snap["days"]),
                                all_deals(snap))
    body = html.Div([el for head, text in sections for el in (html.H4(head), html.P(text, style={"margin": 0}))],
                    className="bm-detail-body")
    return html.Details([summary, body], open=open_, className="bm-detail")


def history_of(symbol: str, days: list[pd.DataFrame]) -> pd.DataFrame:
    """This stock's rows from the recent daily files (for 'the last month')."""
    rows = [d[d["symbol"] == symbol] for d in days if d is not None and not d.empty]
    rows = [r for r in rows if not r.empty]
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def sector_of(symbol: str, snap: dict) -> pd.DataFrame | None:
    """Today's rows for every Nifty 500 stock in the same NSE industry."""
    nifty, table = snap["nifty"], snap["table"]
    hit = nifty[nifty["symbol"] == symbol]
    if hit.empty:
        return None
    members = nifty.loc[nifty["industry"] == hit.iloc[0]["industry"], "symbol"]
    return table[table["symbol"].isin(members)]


def all_deals(snap: dict) -> pd.DataFrame:
    parts = [d for d in (snap.get("bulk"), snap.get("block")) if d is not None and not d.empty]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def watch_rows(snap: dict) -> pd.DataFrame:
    """Cipla first, then the other healthcare stocks by money traded today."""
    nifty, table = snap["nifty"], snap["table"]
    members = set(nifty.loc[nifty["industry"] == WATCH_INDUSTRY, "symbol"]) | {PINNED}
    rows = table[table["symbol"].isin(members)].copy()
    rows["_pin"] = rows["symbol"] != PINNED
    return rows.sort_values(["_pin", "turnover_cr"], ascending=[True, False]).drop(columns="_pin")


def watch_tab() -> dcc.Tab:
    """Layout only (no downloads), so the app can be built offline."""
    return dcc.Tab(label="Pharma watch", value="watch", className="tab", selected_className="tab--selected", children=[
        html.Div([
            html.Span("Explain any stock", className="tool-label"),
            dcc.Dropdown(id="bm-explain-pick", value=PINNED, clearable=False, placeholder="Type a company or symbol…",
                         style={"width": "380px"}),
        ], className="toolbar"),
        html.Div(id="bm-explain-card"),
        html.Div("Cipla and every Nifty 500 healthcare stock, shown every day, even when nothing is unusual. "
                 "Click a row to expand its full comment.", className="bm-note", style={"marginTop": "14px"}),
        dcc.Loading(html.Div(id="bm-watch-list"), type="dot", color=th.ACCENT),
    ])


def register_watch_callbacks(app: dash.Dash, load_snapshot) -> None:
    """Wire the Pharma watch tab and the expandable comment under the shockers table."""

    @app.callback(Output("bm-explain-pick", "options"), Output("bm-watch-list", "children"),
                  Input("bm-refresh", "n_intervals"))
    def fill_watch(_n):
        try:
            snap = load_snapshot()
            t = snap["table"].sort_values("symbol")
            opts = [{"label": f"{c} ({s})", "value": s} for s, c in zip(t["symbol"], t["company"])]
            return opts, [stock_details(r, snap) for _, r in watch_rows(snap).iterrows()]
        except Exception as exc:
            return [], html.Div(f"data unavailable: {exc}", className="bm-error")

    @app.callback(Output("bm-explain-card", "children"), Input("bm-explain-pick", "value"),
                  Input("bm-refresh", "n_intervals"))
    def explain_pick(symbol, _n):
        return _detail_for(symbol, load_snapshot)

    @app.callback(Output("bm-shocker-detail", "children"), Input("bm-shockers-table", "active_cell"),
                  Input("bm-bubble-chart", "clickData"), State("bm-shockers-table", "data"))
    def explain_shocker(cell, click, rows):
        symbol = ""
        if dash.ctx.triggered_id == "bm-bubble-chart" and click and click.get("points"):
            symbol = str(click["points"][0].get("customdata", ""))
        elif cell and rows and 0 <= cell.get("row", -1) < len(rows):
            symbol = str(rows[cell["row"]].get("symbol", ""))
        return _detail_for(symbol, load_snapshot) if symbol else ""


def _detail_for(symbol: str | None, load_snapshot) -> html.Div | html.Details | str:
    if not symbol:
        return ""
    try:
        snap = load_snapshot()
        hit = snap["table"][snap["table"]["symbol"] == symbol]
        if hit.empty:
            return html.Div(f"{symbol} did not trade in the latest NSE file.", className="bm-note")
        return stock_details(hit.iloc[0], snap, open_=True)
    except Exception as exc:
        return html.Div(f"data unavailable: {exc}", className="bm-error")


if __name__ == "__main__":
    tab = watch_tab()
    print("Pharma watch tab built offline:", tab.label)
