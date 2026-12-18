"""Dash callbacks connecting cached market data to UI panels.

Every callback traps exceptions, logs the error, and returns a friendly
"data unavailable: <reason>" placeholder so one flaky endpoint never breaks
the rest of the screen.
"""

from __future__ import annotations

import math

import dash
from dash import Input, Output, State, html

from dashboard.components import (
    greeks_table,
    metric_card,
    news_list,
    related_stocks_table,
    session_info_now,
)
from dashboard.figures import (
    empty_figure,
    make_comparison_chart,
    make_nvda_chart,
    make_smile_chart,
    make_vix_context_chart,
)
from dashboard.market_data import (
    build_snapshot,
    get_cached_expiries,
    get_cached_news,
    get_cached_options_metrics,
    get_daily_data,
    get_normalised_intraday,
    get_nvda_intraday_tagged,
    get_prev_regular_close,
)
from options.chain import default_expiry
from utils.logging_setup import get_logger
from utils.timeutils import now_utc, to_et, to_local

log = get_logger(__name__)


def _fmt_pct(val: float) -> str:
    return f"{val:+.2f}%" if math.isfinite(val) else "—"


def _change_color(val: float) -> str:
    if not math.isfinite(val):
        return "#e2e8f0"
    return "#4ade80" if val > 0 else "#f87171" if val < 0 else "#e2e8f0"


def _row_for(snapshot, ticker: str):
    if snapshot.empty:
        return None
    sub = snapshot[snapshot["ticker"] == ticker]
    return sub.iloc[0] if not sub.empty else None


def _build_context_cards(snapshot, atm_iv: float = float("nan")) -> list[html.Div]:
    nvda = _row_for(snapshot, "NVDA")
    vix = _row_for(snapshot, "^VIX")
    qqq = _row_for(snapshot, "QQQ")
    spy = _row_for(snapshot, "SPY")

    nvda_px = f"${nvda['last_price']:.2f}" if nvda is not None and math.isfinite(nvda["last_price"]) else "—"
    nvda_chg = float(nvda["change_pct"]) if nvda is not None else float("nan")
    nvda_sub = f"{_fmt_pct(nvda_chg)} vs prev close"
    vix_lvl = f"{vix['last_price']:.2f}" if vix is not None and math.isfinite(vix["last_price"]) else "—"
    vix_chg = float(vix["change_pct"]) if vix is not None else float("nan")
    qqq_chg = float(qqq["change_pct"]) if qqq is not None else float("nan")
    spy_chg = float(spy["change_pct"]) if spy is not None else float("nan")
    rv = float(nvda["realised_vol_21d"]) if nvda is not None else float("nan")
    iv_str = f"{atm_iv * 100:.1f}%" if math.isfinite(atm_iv) else "—"
    rv_str = f"{rv * 100:.1f}%" if math.isfinite(rv) else "—"
    rsi_val = float(nvda["rsi_14"]) if nvda is not None else float("nan")
    sma_pct = float(nvda["pct_from_sma50"]) if nvda is not None else float("nan")

    return [
        metric_card("NVDA Last", nvda_px, nvda_sub, _change_color(nvda_chg), "01-markets-basics"),
        metric_card("VIX", vix_lvl, _fmt_pct(vix_chg), "#fbbf24", "02-returns-and-volatility"),
        metric_card("QQQ / SPY", f"{_fmt_pct(qqq_chg)} / {_fmt_pct(spy_chg)}", "benchmarks", _change_color(qqq_chg), "04-correlation-beta-lead-lag"),
        metric_card("RV 21d / ATM IV", f"{rv_str} / {iv_str}", "realised vs implied", None, "02-returns-and-volatility"),
        metric_card("NVDA RSI(14)", f"{rsi_val:.0f}" if math.isfinite(rsi_val) else "—", "momentum (30/70)", None, "03-indicators-momentum-regimes"),
        metric_card("vs SMA(50)", _fmt_pct(sma_pct), "trend distance", _change_color(sma_pct), "03-indicators-momentum-regimes"),
    ]


def register_callbacks(app: dash.Dash) -> None:
    """Attach all periodic and interactive callbacks to ``app``."""

    @app.callback(
        Output("session-badge", "children"),
        Output("session-badge", "style"),
        Output("clock-et", "children"),
        Output("clock-local", "children"),
        Output("clock-countdown", "children"),
        Input("clock-interval", "n_intervals"),
    )
    def update_clock(_n: int):
        info = session_info_now()
        badge_style = {
            "marginLeft": "12px", "padding": "3px 9px", "borderRadius": "999px",
            "fontSize": "11px", "fontWeight": "700", "backgroundColor": info["badge_color"], "color": "#ffffff",
        }
        return info["session"], badge_style, f"ET: {info['et_str']}", f"Local: {info['local_str']}", info["countdown_str"]

    @app.callback(
        Output("context-cards", "children"),
        Output("nvda-chart", "figure"),
        Output("vix-chart", "figure"),
        Output("related-table", "children"),
        Output("comparison-chart", "figure"),
        Output("last-updated", "children"),
        Input("prices-interval", "n_intervals"),
    )
    def update_prices(_n: int):
        try:
            snap = build_snapshot()
            nvda_intra = get_nvda_intraday_tagged()
            prev_close = get_prev_regular_close("NVDA")
            daily_map = get_daily_data()
            norm_df = get_normalised_intraday()
            utc_now = now_utc()
            stamp = f"Last updated: {to_local(utc_now):%H:%M:%S %Z} ({to_et(utc_now):%H:%M:%S %Z})"
            return (
                _build_context_cards(snap),
                make_nvda_chart(nvda_intra, prev_close=prev_close),
                make_vix_context_chart(daily_map),
                related_stocks_table(snap),
                make_comparison_chart(norm_df),
                stamp,
            )
        except Exception as exc:
            log.exception("Price panel update failed")
            msg = f"data unavailable: {exc}"
            err_div = html.Div(msg, style={"color": "#f87171", "padding": "8px", "fontSize": "12px"})
            return [err_div], empty_figure(msg, 360), empty_figure(msg, 160), err_div, empty_figure(msg, 320), f"Last update failed: {exc}"

    @app.callback(Output("news-feed", "children"), Input("news-interval", "n_intervals"))
    def update_news(_n: int):
        try:
            return news_list(get_cached_news(limit=60))
        except Exception as exc:
            log.exception("News panel update failed")
            return html.Div(f"data unavailable: {exc}", style={"color": "#f87171", "padding": "8px", "fontSize": "12px"})

    @app.callback(
        Output("expiry-dropdown", "options"),
        Output("expiry-dropdown", "value"),
        Input("options-interval", "n_intervals"),
        State("expiry-dropdown", "value"),
    )
    def update_expiries(_n: int, current_value: str | None):
        try:
            expiries = get_cached_expiries("NVDA")
            if not expiries:
                return [], None
            opts = [{"label": exp, "value": exp} for exp in expiries]
            if current_value in expiries:
                return opts, current_value
            return opts, default_expiry(expiries, min_days=2)
        except Exception as exc:
            log.warning("Expiry refresh failed: %s", exc)
            return [], None

    @app.callback(
        Output("options-cards", "children"),
        Output("smile-chart", "figure"),
        Output("greeks-table", "children"),
        Input("expiry-dropdown", "value"),
        Input("options-interval", "n_intervals"),
    )
    def update_options(expiry: str | None, _n: int):
        try:
            if not expiry:
                msg = "Options chain unavailable (no expiry selected)"
                return [html.Div(msg, style={"color": "#94a3b8", "fontSize": "12px"})], empty_figure(msg, 290), html.Div(msg, style={"color": "#94a3b8", "padding": "8px"})
            snap = build_snapshot()
            nvda = _row_for(snap, "NVDA")
            spot = float(nvda["last_price"]) if nvda is not None else float("nan")
            metrics = get_cached_options_metrics("NVDA", expiry, spot)
            if not metrics:
                msg = f"data unavailable: empty option chain for {expiry}"
                return [html.Div(msg, style={"color": "#94a3b8", "fontSize": "12px"})], empty_figure(msg, 290), html.Div(msg, style={"color": "#94a3b8", "padding": "8px"})
            atm_iv = metrics.get("atm_iv", float("nan"))
            y_iv = metrics.get("yahoo_atm_iv", float("nan"))
            em_usd = metrics.get("expected_move_straddle_usd", float("nan"))
            em_pct = metrics.get("expected_move_straddle_pct", float("nan"))
            pc_v = metrics.get("put_call_vol_ratio", float("nan"))
            pc_oi = metrics.get("put_call_oi_ratio", float("nan"))
            cards = [
                metric_card("ATM IV (ours)", f"{atm_iv * 100:.1f}%" if math.isfinite(atm_iv) else "—", f"Yahoo: {y_iv * 100:.1f}%" if math.isfinite(y_iv) else "Yahoo: —", note_slug="06-options-and-greeks"),
                metric_card("Expected Move", f"±${em_usd:.2f}" if math.isfinite(em_usd) else "—", f"±{em_pct * 100:.1f}% straddle" if math.isfinite(em_pct) else "—", "#fbbf24", "06-options-and-greeks"),
                metric_card("ATM Strike", f"${metrics['atm_strike']:.2f}", f"expiry {expiry} · priced off ${metrics.get('pricing_spot', spot):.2f}", None, "06-options-and-greeks"),
                metric_card("Put/Call Volume", f"{pc_v:.2f}" if math.isfinite(pc_v) else "—", "hedging flow", None, "06-options-and-greeks"),
                metric_card("Put/Call OI", f"{pc_oi:.2f}" if math.isfinite(pc_oi) else "—", "positioning", None, "06-options-and-greeks"),
            ]
            return cards, make_smile_chart(metrics.get("smile"), spot), greeks_table(metrics.get("greeks_table"), metrics.get("atm_strike"))
        except Exception as exc:
            log.exception("Options panel update failed")
            msg = f"data unavailable: {exc}"
            err_div = html.Div(msg, style={"color": "#f87171", "padding": "8px", "fontSize": "12px"})
            return [err_div], empty_figure(msg, 290), err_div
