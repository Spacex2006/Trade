"""Core callbacks: clock, ticker strip, KPIs, main chart, stock profile, news.

Every callback traps exceptions, logs them and shows "data unavailable:
<reason>" so one flaky endpoint never blanks the rest of the screen.
"""

from __future__ import annotations

import math

import dash
from dash import ALL, ClientsideFunction, Input, Output, State, ctx, html

from dashboard import theme as th
from dashboard.callbacks_options import register_options_callbacks
from dashboard.callbacks_peers import register_peer_callbacks
from dashboard.callbacks_replay import register_replay_callbacks
from dashboard.components import metric_card, news_list, session_info_now
from dashboard.components_stock import stock_profile, ticker_strip
from dashboard.events import get_earnings_dates, get_ticker_news
from dashboard.figures import empty_figure, make_vix_context_chart
from dashboard.figures_price import make_price_chart
from dashboard.history import get_history
from dashboard.market_data import build_snapshot, get_cached_news, get_daily_data, get_prev_regular_close
from utils.logging_setup import get_logger
from utils.timeutils import now_utc, to_et, to_local

log = get_logger(__name__)


def _pct(val: float) -> str:
    return f"{val:+.2f}%" if math.isfinite(val) else "—"


def row_for(snapshot, ticker: str):
    """Snapshot row for ``ticker`` or None."""
    if snapshot is None or snapshot.empty:
        return None
    sub = snapshot[snapshot["ticker"] == ticker]
    return sub.iloc[0] if not sub.empty else None


def _context_cards(snap) -> list[html.Div]:
    """Market context: NVDA, VIX, the two benchmarks, NVDA volatility & trend."""
    nvda, vix, qqq, spy = (row_for(snap, t) for t in ("NVDA", "^VIX", "QQQ", "SPY"))
    g = lambda r, k: float(r[k]) if r is not None else float("nan")  # noqa: E731
    n_chg, v_chg, q_chg, s_chg = g(nvda, "change_pct"), g(vix, "change_pct"), g(qqq, "change_pct"), g(spy, "change_pct")
    rv, rsi_v, sma_p = g(nvda, "realised_vol_21d"), g(nvda, "rsi_14"), g(nvda, "pct_from_sma50")
    vix_lvl = g(vix, "last_price")
    mood = "calm" if vix_lvl < 15 else "normal" if vix_lvl < 25 else "stressed" if math.isfinite(vix_lvl) else ""
    return [
        metric_card("NVDA", f"${g(nvda, 'last_price'):,.2f}" if nvda is not None else "—", f"{_pct(n_chg)} vs prev close", th.change_color(n_chg), "01-markets-basics"),
        metric_card("Nasdaq-100 (QQQ)", _pct(q_chg), "tech benchmark", th.change_color(q_chg), "04-correlation-beta-lead-lag"),
        metric_card("S&P 500 (SPY)", _pct(s_chg), "broad market", th.change_color(s_chg), "04-correlation-beta-lead-lag"),
        metric_card("VIX", f"{vix_lvl:.2f}" if math.isfinite(vix_lvl) else "—", f"{_pct(v_chg)} · {mood}", None, "02-returns-and-volatility"),
        metric_card("NVDA vol 21d", f"{rv * 100:.0f}%" if math.isfinite(rv) else "—", "annualised realised", None, "02-returns-and-volatility"),
        metric_card("NVDA RSI 14", f"{rsi_v:.0f}" if math.isfinite(rsi_v) else "—", f"vs SMA50 {_pct(sma_p)}", None, "03-indicators-momentum-regimes"),
    ]


def register_callbacks(app: dash.Dash) -> None:
    """Attach all callbacks to ``app``."""

    @app.callback(Output("session-badge", "children"), Output("session-badge", "style"), Output("clock-et", "children"),
                  Output("clock-local", "children"), Output("clock-countdown", "children"), Input("clock-interval", "n_intervals"))
    def update_clock(_n):
        info = session_info_now()
        badge = {"marginLeft": "14px", "padding": "2px 9px", "borderRadius": "999px", "fontSize": "11px", "fontWeight": "600",
                 "border": f"1px solid {info['badge_color']}", "color": info["badge_color"]}
        return f"● {info['session']}", badge, f"ET {info['et_str']}", f"Local {info['local_str']}", info["countdown_str"]

    @app.callback(Output("symbol", "value"), Output("tabs", "value"),
                  Input({"type": "tick", "ticker": ALL}, "n_clicks"), Input("peer-grid", "clickData"),
                  Input("peer-table", "active_cell"), State("peer-table", "derived_viewport_data"), prevent_initial_call=True)
    def pick_symbol(_clicks, grid_click, cell, table_rows):
        """Any ticker click (strip, peer panel, table row) opens it in the Chart tab."""
        trig = ctx.triggered_id
        if isinstance(trig, dict) and ctx.triggered[0]["value"]:
            return trig["ticker"], "chart"
        if trig == "peer-grid" and grid_click:
            return grid_click["points"][0]["customdata"], "chart"
        if trig == "peer-table" and cell and table_rows:
            return table_rows[cell["row"]]["ticker"], "chart"
        return dash.no_update, dash.no_update

    @app.callback(Output("ticker-strip", "children"), Output("context-cards", "children"), Output("stock-profile", "children"),
                  Output("vix-chart", "figure"), Output("last-updated", "children"),
                  Input("prices-interval", "n_intervals"), Input("symbol", "value"))
    def update_snapshot(_n, symbol):
        try:
            snap = build_snapshot()
            t = now_utc()
            stamp = f"Last updated {to_local(t):%H:%M:%S} local ({to_et(t):%H:%M:%S} ET)"
            return (ticker_strip(snap, symbol), _context_cards(snap), stock_profile(row_for(snap, symbol)),
                    make_vix_context_chart(get_daily_data()), stamp)
        except Exception as exc:
            log.exception("Snapshot update failed")
            err = html.Div(f"data unavailable: {exc}", style={"color": th.DOWN, "padding": "8px"})
            return [], [err], err, empty_figure(str(exc), 150), f"Last update failed: {exc}"

    @app.callback(Output("price-chart", "figure"), Input("prices-interval", "n_intervals"), Input("symbol", "value"),
                  Input("timeframe", "value"), Input("chart-type", "value"), Input("overlays", "value"))
    def update_price_chart(_n, symbol, timeframe, chart_type, overlays):
        try:
            df = get_history(symbol, timeframe)
            prev = get_prev_regular_close(symbol) if timeframe == "1D" else float("nan")
            try:
                news = get_ticker_news(symbol)
            except Exception as exc:
                log.warning("News overlay unavailable: %s", exc)
                news = None
            try:
                earnings = get_earnings_dates(symbol)
            except Exception as exc:
                log.warning("Earnings overlay unavailable for %s: %s", symbol, exc)
                earnings = None
            return make_price_chart(df, symbol, timeframe, chart_type, overlays, prev, news=news, earnings=earnings)
        except Exception as exc:
            log.exception("Price chart failed")
            return empty_figure(f"data unavailable: {exc}", 520)

    @app.callback(Output("news-scope", "options"), Input("symbol", "value"))
    def label_news_scope(symbol):
        """Name the selected stock on the filter button, so 'only' is unambiguous."""
        return [{"label": "All stocks", "value": "all"}, {"label": f"{symbol} only", "value": "symbol"}]

    @app.callback(Output("news-feed", "children"), Input("news-interval", "n_intervals"), Input("news-scope", "value"), Input("symbol", "value"))
    def update_news(_n, scope, symbol):
        try:
            return news_list(get_cached_news(limit=60), focus=symbol if scope == "symbol" else None)
        except Exception as exc:
            log.exception("News update failed")
            return html.Div(f"data unavailable: {exc}", style={"color": th.DOWN, "padding": "8px"})

    for graph_id in ("price-chart", "compare-chart"):
        app.clientside_callback(ClientsideFunction("desk", "autoscale"), Output(graph_id, "className"),
                                Input(graph_id, "relayoutData"), State(graph_id, "id"), prevent_initial_call=True)

    register_peer_callbacks(app)
    register_options_callbacks(app)
    register_replay_callbacks(app)
