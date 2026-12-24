"""Dash callbacks for Big Money Tracker with 1-hour shared data caching.

Data is downloaded only inside callbacks (never when importing or building the
app) and cached for one hour via ``dashboard.cache.ttl_cache`` so switching
tabs or moving sliders stays instant and polite to NSE servers.
"""

from __future__ import annotations

import math
from typing import Any

import dash
import pandas as pd
from dash import Input, Output, State, html

from bigmoney import nse_files, signals
from bigmoney.companies import companies_only, load_equity_list
from bigmoney.figures import sector_bars, shockers_bubble, stock_volume_chart
from dashboard import theme as th
from dashboard.cache import ttl_cache
from dashboard.components import metric_card
from dashboard.figures import empty_figure


@ttl_cache(3600)
def load_snapshot() -> dict[str, Any]:
    """Download and precompute one hour's worth of NSE end-of-day data."""
    days = nse_files.recent_bhavcopies(n_days=21, max_lookback=45)
    if not days:
        raise RuntimeError("no recent NSE bhavcopies returned")
    table = signals.volume_table(days)
    try:  # drop ETFs, add company names
        table, eq_err = companies_only(table, load_equity_list()), ""
    except Exception as exc:
        table, eq_err = companies_only(table, pd.DataFrame()), f"company list unavailable (ETFs not filtered): {exc}"
    bulk, bulk_err = _safe_deals("bulk")
    block, block_err = _safe_deals("block")
    try:
        nifty = nse_files.load_nifty500()
        nifty_err = ""
    except Exception as exc:
        nifty, nifty_err = pd.DataFrame(columns=nse_files.NIFTY_COLS), f"data unavailable: {exc}"
    data_date = pd.to_datetime(days[0]["date"].dropna().iloc[0], utc=True).strftime("%d %b %Y")
    return {
        "days": days, "table": table, "bulk": bulk, "block": block,
        "nifty": nifty, "data_date": data_date,
        "errors": [e for e in (bulk_err, block_err, nifty_err, eq_err) if e],
    }


def _safe_deals(kind: str) -> tuple[pd.DataFrame, str]:
    try:
        return nse_files.load_deals(kind), ""  # type: ignore[arg-type]
    except Exception as exc:
        return pd.DataFrame(columns=nse_files.DEAL_COLS), f"{kind} deals data unavailable: {exc}"


def _clean_records(df: pd.DataFrame, cols: list[str]) -> list[dict]:
    if df is None or df.empty:
        return []
    out = []
    for r in df.to_dict("records"):
        row = {}
        for c in cols:
            v = r.get(c)
            row[c] = None if isinstance(v, float) and not math.isfinite(v) else v
        out.append(row)
    return out


def _err_div(msg: str) -> html.Div:
    return html.Div(msg, className="bm-error")


def _headline_cards(facts: dict[str, Any]) -> list[html.Div]:
    bd = facts.get("biggest_deal")
    if bd:
        col = th.UP if bd["side"] == "BUY" else th.DOWN
        c1 = metric_card(
            f"Biggest {bd['kind']} deal",
            f"{bd['symbol']} · {signals.fmt_cr(bd['value_cr'])}",
            f"{'▲ BUY' if bd['side'] == 'BUY' else '▼ SELL'} · {bd['client'][:34]}",
            color=col,
        )
    else:
        c1 = metric_card("Biggest deal", "—", "No bulk or block deals today")

    uv = facts.get("most_unusual_volume")
    if uv:
        c2 = metric_card(
            "Most unusual volume",
            f"{uv['symbol']} · {signals.fmt_ratio(uv['vol_ratio'])}",
            f"{uv['change_pct']:+.1f}% today · {signals.fmt_cr(uv['turnover_cr'])}",
            color=th.change_color(uv["change_pct"]),
        )
    else:
        c2 = metric_card("Most unusual volume", "—", "Need >= 10 days of history")

    ds = facts.get("most_delivery_shocker")
    if ds:
        c3 = metric_card(
            "Delivery-heavy shocker",
            f"{ds['symbol']} · {ds['deliv_pct']:.0f}%",
            f"{signals.fmt_ratio(ds['vol_ratio'])} volume · {ds['change_pct']:+.1f}%",
            color=th.change_color(ds["change_pct"]),
        )
    else:
        c3 = metric_card("Delivery-heavy shocker", "—", "No shockers today")

    br = facts["breadth"]
    mood_col = th.UP if br["advancers"] > br["decliners"] else th.DOWN if br["decliners"] > br["advancers"] else th.TEXT
    c4 = metric_card(
        "Market mood (turnover >= ₹1 Cr)",
        f"▲ {br['advancers']} / ▼ {br['decliners']}",
        f"{br['unchanged']} unchanged of {br['total']} stocks",
        color=mood_col,
    )
    return [c1, c2, c3, c4]


def _deal_records(df: pd.DataFrame) -> list[dict]:
    if df.empty:
        return []
    s = signals.deals_summary(df)
    s["side_label"] = s["side"].map(lambda x: "▲ BUY" if x == "BUY" else "▼ SELL")
    return _clean_records(s, ["client", "symbol", "side", "side_label", "qty", "avg_price", "value_cr"])


def register_callbacks(app: dash.Dash) -> None:
    """Attach all interactive callbacks to the Dash app."""

    @app.callback(
        Output("bm-help-box", "style"),
        Input("bm-help-btn", "n_clicks"),
        prevent_initial_call=True,
    )
    def toggle_help(n_clicks: int) -> dict[str, str]:
        return {"display": "block"} if (n_clicks or 0) % 2 == 1 else {"display": "none"}

    @app.callback(
        Output("bm-subtitle", "children"),
        Output("bm-status", "children"),
        Output("bm-headline-cards", "children"),
        Output("bm-block-table", "data"),
        Output("bm-bulk-table", "data"),
        Output("bm-deals-msg", "children"),
        Output("bm-delivery-table", "data"),
        Output("bm-delivery-msg", "children"),
        Output("bm-sector-chart", "figure"),
        Output("bm-sector-table", "data"),
        Output("bm-sector-msg", "children"),
        Input("bm-refresh", "n_intervals"),
    )
    def populate_overview(_n: int):
        try:
            snap = load_snapshot()
            table = snap["table"]
            facts = signals.headline_facts(table, snap["bulk"], snap["block"])
            deliv = signals.delivery_leaders(table)
            flows = signals.sector_flows(table, snap["nifty"])
            note = _err_div(" | ".join(snap["errors"])) if snap["errors"] else ""
            deals_msg = "" if (not snap["bulk"].empty or not snap["block"].empty) else html.Div("No bulk or block deals published yet for today.", className="bm-note")
            return (
                f"NSE · end-of-day data for {snap['data_date']}",
                note,
                _headline_cards(facts),
                _deal_records(snap["block"]),
                _deal_records(snap["bulk"]),
                deals_msg,
                _clean_records(deliv, ["symbol", "company", "close", "change_pct", "deliv_pct", "avg_deliv_pct_20d", "vol_ratio", "turnover_cr"]),
                "",
                sector_bars(flows),
                _clean_records(flows, ["industry", "stocks", "turnover_cr", "avg_turnover_20d", "turnover_ratio", "pct_up"]),
                "",
            )
        except Exception as exc:
            err = f"data unavailable: {exc}"
            err_box = _err_div(err)
            return (
                "NSE · data unavailable", err_box,
                [metric_card("Status", "Offline", err)],
                [], [], err_box, [], err_box, empty_figure(err), [], err_box,
            )

    @app.callback(
        Output("bm-bubble-chart", "figure"),
        Output("bm-shockers-table", "data"),
        Output("bm-shockers-msg", "children"),
        Input("bm-refresh", "n_intervals"),
        Input("bm-universe", "value"),
        Input("bm-min-turnover", "value"),
    )
    def update_shockers(_n: int, universe_mode: str, min_turnover: float):
        try:
            snap = load_snapshot()
            uni = None
            msg: Any = ""
            if universe_mode == "nifty500":
                if not snap["nifty"].empty:
                    uni = set(snap["nifty"]["symbol"])
                else:
                    msg = html.Div("Nifty 500 list unavailable — showing All NSE instead.", className="bm-note")
            shk = signals.volume_shockers(snap["table"], min_ratio=2.0, min_turnover_cr=float(min_turnover or 5), universe=uni)
            cols = ["symbol", "company", "close", "change_pct", "vol_ratio", "deliv_pct", "turnover_cr", "reading"]
            return shockers_bubble(shk), _clean_records(shk, cols), msg
        except Exception as exc:
            err = f"data unavailable: {exc}"
            return empty_figure(err), [], _err_div(err)

    @app.callback(
        Output("bm-stock-chart", "figure"),
        Output("bm-stock-chart-title", "children"),
        Input("bm-shockers-table", "active_cell"),
        Input("bm-bubble-chart", "clickData"),
        State("bm-shockers-table", "data"),
    )
    def update_stock_chart(active_cell: dict | None, click_data: dict | None, rows: list[dict] | None):
        try:
            trig = dash.ctx.triggered_id
            symbol = ""
            if trig == "bm-bubble-chart" and click_data and click_data.get("points"):
                symbol = str(click_data["points"][0].get("customdata", ""))
            elif active_cell and rows:
                idx = active_cell.get("row")
                if idx is not None and 0 <= idx < len(rows):
                    symbol = str(rows[idx].get("symbol", ""))
            if not symbol:
                return empty_figure("Click a stock row or bubble to see its 20-day volume story.", 300), "20-day volume story"
            snap = load_snapshot()
            return stock_volume_chart(symbol, snap["days"]), f"{symbol} — 20-day delivered vs intraday volume"
        except Exception as exc:
            err = f"data unavailable: {exc}"
            return empty_figure(err, 300), f"20-day volume story ({err})"


if __name__ == "__main__":
    print("Callback helpers ok:", _deal_records(pd.DataFrame()))
