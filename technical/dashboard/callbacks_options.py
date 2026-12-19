"""Options tab callbacks: expiry list, headline option metrics, smile, Greeks."""

from __future__ import annotations

import math

import dash
from dash import Input, Output, State, html

from dashboard import theme as th
from dashboard.components import greeks_table, metric_card
from dashboard.figures import empty_figure, make_smile_chart
from dashboard.market_data import build_snapshot, get_cached_expiries, get_cached_options_metrics
from options.chain import default_expiry
from utils.logging_setup import get_logger

log = get_logger(__name__)


def _fmt(val: float, fmt: str) -> str:
    return fmt.format(val) if isinstance(val, float) and math.isfinite(val) else "—"


def _note(msg: str, colour: str = th.TEXT_2) -> html.Div:
    return html.Div(msg, style={"color": colour, "padding": "8px"})


def register_options_callbacks(app: dash.Dash) -> None:
    """Attach expiry and option-chain callbacks."""

    @app.callback(Output("expiry-dropdown", "options"), Output("expiry-dropdown", "value"),
                  Input("options-interval", "n_intervals"), State("expiry-dropdown", "value"))
    def update_expiries(_n, current):
        try:
            expiries = get_cached_expiries("NVDA")
            if not expiries:
                return [], None
            opts = [{"label": e, "value": e} for e in expiries]
            return opts, current if current in expiries else default_expiry(expiries, min_days=2)
        except Exception as exc:
            log.warning("Expiry refresh failed: %s", exc)
            return [], None

    @app.callback(Output("options-cards", "children"), Output("smile-chart", "figure"), Output("greeks-table", "children"),
                  Input("expiry-dropdown", "value"), Input("options-interval", "n_intervals"), Input("tabs", "value"))
    def update_options(expiry, _n, tab):
        if tab != "options":
            return dash.no_update, dash.no_update, dash.no_update
        try:
            if not expiry:
                msg = "Options chain unavailable (no expiry selected)"
                return [_note(msg)], empty_figure(msg, 320), _note(msg)
            snap = build_snapshot()
            sub = snap[snap["ticker"] == "NVDA"]
            spot = float(sub["last_price"].iloc[0]) if not sub.empty else float("nan")
            m = get_cached_options_metrics("NVDA", expiry, spot)
            if not m:
                msg = f"data unavailable: empty option chain for {expiry}"
                return [_note(msg)], empty_figure(msg, 320), _note(msg)
            iv, y_iv = m.get("atm_iv", float("nan")), m.get("yahoo_atm_iv", float("nan"))
            em_usd, em_pct = m.get("expected_move_straddle_usd", float("nan")), m.get("expected_move_straddle_pct", float("nan"))
            cards = [
                metric_card("ATM implied vol", _fmt(iv * 100, "{:.1f}%"), f"Yahoo {_fmt(y_iv * 100, '{:.1f}%')}", None, "06-options-and-greeks"),
                metric_card("Expected move", _fmt(em_usd, "±${:.2f}"), f"{_fmt(em_pct * 100, '±{:.1f}%')} by {expiry} (straddle)", None, "06-options-and-greeks"),
                metric_card("ATM strike", f"${m['atm_strike']:.2f}", f"priced off ${m.get('pricing_spot', spot):.2f}", None, "06-options-and-greeks"),
                metric_card("Put/Call volume", _fmt(m.get("put_call_vol_ratio", float("nan")), "{:.2f}"), ">1 = more puts traded today", None, "06-options-and-greeks"),
                metric_card("Put/Call open int.", _fmt(m.get("put_call_oi_ratio", float("nan")), "{:.2f}"), "positioning held", None, "06-options-and-greeks"),
            ]
            return cards, make_smile_chart(m.get("smile"), spot), greeks_table(m.get("greeks_table"), m.get("atm_strike"))
        except Exception as exc:
            log.exception("Options panel failed")
            return [_note(f"data unavailable: {exc}", th.DOWN)], empty_figure(str(exc), 320), _note(str(exc), th.DOWN)
