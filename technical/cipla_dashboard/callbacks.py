"""Dash callbacks for the Cipla (NSE) Market Desk.

Every callback catches exceptions, logs them, and renders a clear
``data unavailable: <reason>`` message so one failing data source never blanks
the entire dashboard.
"""

from __future__ import annotations

import math

import dash
import pandas as pd
from dash import ALL, Input, Output, ctx, html

from cipla import settings as S
from cipla_dashboard.delivery import cipla_delivery
from cipla_dashboard.data import (
    build_snapshot,
    get_daily,
    get_history,
    live_source,
)
from cipla_dashboard.news import get_news
from cipla_dashboard.figures import (
    make_peers_chart,
    make_price_chart,
    make_relative_chart,
    make_vix_chart,
)
from cipla_dashboard.layout import fmt, peers_table_data, stock_profile, ticker_strip
from cipla_dashboard.nse_session import nse_status
from dashboard import theme as th
from dashboard.components import metric_card, news_list
from dashboard.figures import empty_figure
from utils.logging_setup import get_logger
from utils.timeutils import now_utc, to_local

log = get_logger(__name__)


def _row(snap: pd.DataFrame, ticker: str) -> pd.Series | None:
    if snap is None or snap.empty:
        return None
    sub = snap[snap["ticker"] == ticker]
    return sub.iloc[0] if not sub.empty else None


def _kpi_cards(snap: pd.DataFrame) -> list[html.Div]:
    """Top KPI cards: Cipla, Nifty 50, Nifty Pharma, VIX, vol, RSI, and NSE delivery %."""
    cipla, nifty, pharma, vix = (_row(snap, t) for t in (S.CORE, S.BENCHMARK, S.SECTOR_INDEX, S.VOL_INDEX))
    g = lambda r, k: float(r[k]) if r is not None else float("nan")  # noqa: E731
    c_chg, n_chg, p_chg, v_chg = g(cipla, "change_pct"), g(nifty, "change_pct"), g(pharma, "change_pct"), g(vix, "change_pct")
    vix_lvl = g(vix, "last_price")
    mood = ("calm" if vix_lvl < 13 else "normal" if vix_lvl < 20 else "stressed") if math.isfinite(vix_lvl) else "—"
    rv, rsi_v, sma_p = g(cipla, "realised_vol_21d"), g(cipla, "rsi_14"), g(cipla, "pct_from_sma50")
    return [
        metric_card("Cipla", f"{S.CURRENCY_SYMBOL}{fmt(g(cipla, 'last_price'), ',.2f')}", f"{fmt(c_chg, '+.2f')}% vs prev close", th.change_color(c_chg), "10-indian-market-cipla"),
        metric_card("Nifty 50", fmt(g(nifty, "last_price"), ",.0f"), f"{fmt(n_chg, '+.2f')}%", th.change_color(n_chg), "10-indian-market-cipla"),
        metric_card("Nifty Pharma", fmt(g(pharma, "last_price"), ",.0f"), f"{fmt(p_chg, '+.2f')}%", th.change_color(p_chg), "10-indian-market-cipla"),
        metric_card("India VIX", fmt(vix_lvl, ".2f"), f"{fmt(v_chg, '+.2f')}% · {mood}", None, "02-returns-and-volatility"),
        metric_card("Cipla vol 21d", f"{fmt(rv * 100.0 if math.isfinite(rv) else rv, '.0f')}%", "annualised realised", None, "02-returns-and-volatility"),
        metric_card("Cipla RSI 14", fmt(rsi_v, ".0f"), f"vs SMA50 {fmt(sma_p, '+.1f')}%", None, "03-indicators-momentum-regimes"),
        _delivery_card(),
    ]


def _delivery_card() -> html.Div:
    """Yesterday's (latest published) delivery % from NSE: investor vs day-trader buying."""
    d = cipla_delivery()
    if not d:
        return metric_card("Cipla delivery (NSE)", "—", "end-of-day file unavailable", None, "11-volume-delivery-big-deals")
    diff = d["deliv_pct"] - d["avg_deliv_pct_20d"]
    colour = th.UP if diff >= 10 else th.DOWN if diff <= -10 else None
    return metric_card("Cipla delivery (NSE)", f"{fmt(d['deliv_pct'], '.0f')}%",
                       f"usual {fmt(d['avg_deliv_pct_20d'], '.0f')}% · vol {fmt(d['vol_ratio'], '.2f')}× · {d['date']:%d %b}",
                       colour, "11-volume-delivery-big-deals")


def register_callbacks(app: dash.Dash) -> None:
    """Attach all reactive callbacks to the Dash ``app``."""

    @app.callback(
        Output("session-badge", "children"), Output("session-badge", "style"),
        Output("clock-ist", "children"), Output("clock-local", "children"),
        Output("clock-countdown", "children"), Input("clock-interval", "n_intervals"),
    )
    def update_clock(_n: int):
        info = nse_status()
        style = {"marginLeft": "12px", "padding": "2px 9px", "borderRadius": "999px", "fontSize": "11px",
                 "fontWeight": "600", "border": f"1px solid {info['badge_color']}", "color": info["badge_color"]}
        return f"● {info['session']}", style, info["ist_str"], f"Local {info['local_str']}", info["countdown_str"]

    @app.callback(
        Output("symbol", "value"), Output("tabs", "value"),
        Input({"type": "cipla-tick", "ticker": ALL}, "n_clicks"), prevent_initial_call=True,
    )
    def pick_ticker(_clicks):
        trig = ctx.triggered_id
        if isinstance(trig, dict) and ctx.triggered and ctx.triggered[0].get("value"):
            return trig["ticker"], "chart"
        return dash.no_update, dash.no_update

    @app.callback(
        Output("ticker-strip", "children"), Output("kpis", "children"), Output("stock-profile", "children"),
        Output("source-badge", "children"), Output("vix-chart", "figure"),
        Output("footer-source", "children"), Output("last-updated", "children"),
        Input("prices-interval", "n_intervals"), Input("symbol", "value"),
    )
    def update_snapshot(_n: int, symbol: str):
        try:
            snap = build_snapshot()
            src = live_source()
            now = now_utc()
            stamp = f"Last updated {now.astimezone(S.NSE_TZ):%H:%M:%S} IST ({to_local(now):%H:%M:%S} local)"
            return (ticker_strip(snap, symbol), _kpi_cards(snap), stock_profile(_row(snap, symbol)),
                    src, make_vix_chart(get_daily()), f"Prices: {src}. ", stamp)
        except Exception as exc:
            log.exception("Cipla snapshot callback failed")
            err = html.Div(f"data unavailable: {exc}", style={"color": th.DOWN, "padding": "8px"})
            return [], [err], err, "data unavailable", empty_figure(f"data unavailable: {exc}", 160), "Prices: unavailable. ", f"Last update failed: {exc}"

    @app.callback(
        Output("price-chart", "figure"),
        Input("prices-interval", "n_intervals"), Input("symbol", "value"),
        Input("timeframe", "value"), Input("chart-type", "value"),
    )
    def update_price(_n: int, symbol: str, timeframe: str, chart_type: str):
        try:
            df = get_history(symbol, timeframe)
            prev = float("nan")
            if timeframe == "1D":
                row = _row(build_snapshot(), symbol)
                prev = float(row["prev_close"]) if row is not None else float("nan")
            return make_price_chart(df, symbol, timeframe, chart_type, prev_close=prev)
        except Exception as exc:
            log.exception("Cipla price chart callback failed")
            return empty_figure(f"data unavailable: {exc}", 500)

    @app.callback(
        Output("peers-chart", "figure"), Output("peers-table", "data"),
        Input("prices-interval", "n_intervals"), Input("timeframe", "value"),
    )
    def update_peers(_n: int, timeframe: str):
        try:
            hist_map = {t: get_history(t, timeframe) for t in [S.CORE] + S.PEERS + [S.SECTOR_INDEX]}
            return make_peers_chart(hist_map, timeframe=timeframe), peers_table_data(build_snapshot())
        except Exception as exc:
            log.exception("Cipla peers callback failed")
            return empty_figure(f"data unavailable: {exc}", 400), []

    @app.callback(Output("relative-chart", "figure"), Input("prices-interval", "n_intervals"))
    def update_relative(_n: int):
        try:
            return make_relative_chart(get_daily())
        except Exception as exc:
            log.exception("Cipla relative chart callback failed")
            return empty_figure(f"data unavailable: {exc}", 420)

    @app.callback(Output("news-scope", "options"), Input("symbol", "value"))
    def label_news_scope(symbol):
        """Name the selected stock on the filter button, so 'only' is unambiguous."""
        return [{"label": "All stocks", "value": "all"},
                {"label": f"{S.DISPLAY.get(symbol, symbol)} only", "value": "symbol"}]

    @app.callback(
        Output("news-feed", "children"),
        Input("news-interval", "n_intervals"), Input("news-scope", "value"), Input("symbol", "value"),
    )
    def update_news(_n: int, scope: str, symbol: str):
        try:
            return news_list(get_news(limit=60), focus=symbol if scope == "symbol" else None,
                             focus_name=S.DISPLAY.get(symbol, symbol))
        except Exception as exc:
            log.exception("Cipla news callback failed")
            return html.Div(f"data unavailable: {exc}", style={"color": th.DOWN, "padding": "8px"})


if __name__ == "__main__":
    print("Callbacks module loaded. Use `python -m cipla_dashboard` to run the live app.")
