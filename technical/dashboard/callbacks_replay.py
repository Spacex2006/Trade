"""Callbacks for the Replay & Prediction Quiz tab.

Tracks directional accuracy versus the sample's base rate ("always guess up")
and calibration via Brier score. Only bar indices are stored in session state
so the browser never holds future prices before the user clicks Reveal.
"""

from __future__ import annotations

import math
import random
import time
from typing import Any

import dash
from dash import Input, Output, State, ctx, html

from dashboard import theme as th
from dashboard.components import metric_card
from dashboard.figures import empty_figure
from dashboard.figures_replay import make_replay_figure
from dashboard.replay_data import get_replay_bars
from dashboard.replay_logic import MODES, base_rate_up, outcome, pick_cutoff, same_day_windows, score_summary
from utils.logging_setup import get_logger

log = get_logger(__name__)


def _render_score(history: list[dict[str, Any]]) -> html.Div:
    """Render scoreboard KPI tiles and honest small-sample verdict."""
    s = score_summary(history)
    n = s["n"]
    hit_val = f"{s['hit_rate'] * 100:.1f}%" if math.isfinite(s["hit_rate"]) else "—"
    hit_sub = f"±{s['std_err'] * 100:.1f}% SE ({s['hits']}/{n})" if n else "no guesses yet"
    always_up_rate = (s["always_up_hits"] / n * 100.0) if n else float("nan")
    up_val = f"{always_up_rate:.1f}%" if math.isfinite(always_up_rate) else "—"
    up_sub = f"{s['always_up_hits']}/{n} rounds went up" if n else "same-round benchmark"
    brier_val = f"{s['mean_brier']:.3f}" if math.isfinite(s["mean_brier"]) else "—"
    cards = html.Div([
        metric_card("Guesses", str(n), "completed rounds"),
        metric_card("Hit rate", hit_val, hit_sub),
        metric_card("Always up", up_val, up_sub),
        metric_card("Mean Brier", brier_val, f"vs coin-flip {s['coin_flip_brier']:.2f}"),
    ], className="kpi-grid")
    verdict = html.Div(s["verdict"], style={"fontSize": "12px", "color": th.TEXT_2, "marginTop": "-4px"})
    return html.Div([cards, verdict])


def _render_result(ret_pct: float, guess: str, base_rate: float) -> html.Div:
    """Show the revealed horizon outcome, correctness, and sample base rate."""
    arrow = "▲" if ret_pct > 0 else "▼" if ret_pct < 0 else "→"
    went_up = ret_pct > 0
    correct = (guess == "up") == went_up
    verdict_txt = "Correct" if correct else "Wrong"
    verdict_col = th.UP if correct else th.DOWN
    br_txt = f"{base_rate * 100:.1f}%" if math.isfinite(base_rate) else "—"
    return html.Div([
        html.Span(f"{arrow} {ret_pct:+.2f}%", className="num", style={"color": th.change_color(ret_pct), "fontWeight": "600", "marginRight": "10px"}),
        html.Span(f"{verdict_txt} (guessed {guess})", style={"color": verdict_col, "fontWeight": "600", "marginRight": "10px"}),
        html.Span(f"· sample base rate up: {br_txt}", style={"color": th.TEXT_2, "fontSize": "12px"}),
    ])


def _allowed(df, mode: str):
    """Valid-cutoff mask: intraday windows must stay inside one trading day."""
    cfg = MODES[mode]
    return same_day_windows(df.index, int(cfg["horizon"])) if cfg.get("same_day") else None


def _new_round_state(df, ticker: str, mode: str) -> dict[str, Any]:
    cfg = MODES[mode]
    rng = random.Random(time.time_ns())
    cutoff = pick_cutoff(len(df), int(cfg["context"]), int(cfg["horizon"]), rng, _allowed(df, mode))
    return {
        "ticker": ticker,
        "mode": mode,
        "cutoff": cutoff,
        "cursor": cutoff,
        "revealed": False,
        "guessed": False,
    }


def register_replay_callbacks(app: dash.Dash) -> None:
    """Attach callbacks powering the Replay & Prediction Quiz tab."""

    @app.callback(Output("replay-score", "children"), Input("replay-history", "data"))
    def update_scoreboard(history):
        return _render_score(history or [])

    @app.callback(
        Output("replay-chart", "figure"),
        Output("replay-prompt", "children"),
        Output("replay-result", "children"),
        Output("replay-step-note", "children"),
        Output("replay-state", "data"),
        Output("replay-history", "data"),
        Output("replay-guess", "value"),
        Input("tabs", "value"),
        Input("symbol", "value"),
        Input("replay-mode", "value"),
        Input("replay-new", "n_clicks"),
        Input("replay-reveal", "n_clicks"),
        Input("replay-step1", "n_clicks"),
        Input("replay-step10", "n_clicks"),
        Input("replay-reset", "n_clicks"),
        State("replay-state", "data"),
        State("replay-history", "data"),
        State("replay-guess", "value"),
        State("replay-conf", "value"),
    )
    def update_replay(
        tab, symbol, mode, _new_n, _rev_n, _s1_n, _s10_n, _reset_n,
        state, history, guess, conf_pct,
    ):
        trig = ctx.triggered_id
        history = list(history or [])

        if trig == "replay-reset":
            return (dash.no_update,) * 5 + ([], dash.no_update)

        if tab != "replay" and trig in (None, "tabs", "symbol", "replay-mode"):
            return (dash.no_update,) * 7

        mode = mode if mode in MODES else "daily"
        cfg = MODES[mode]
        horizon = int(cfg["horizon"])
        prompt = f"Over the {cfg['horizon_label']}, {symbol} will…"

        try:
            df = get_replay_bars(symbol, mode)
            if df.empty or len(df) < int(cfg["context"]) + horizon + 1:
                msg = f"data unavailable: not enough {mode} bars for {symbol}"
                return empty_figure(msg, 440), prompt, html.Div(msg, style={"color": th.TEXT_2}), "", None, history, dash.no_update

            need_new = (
                not state
                or state.get("ticker") != symbol
                or state.get("mode") != mode
                or trig in ("replay-new", "symbol", "replay-mode")
            )
            step_note = ""
            result_el: Any = ""
            guess_out: Any = dash.no_update

            if need_new:
                state = _new_round_state(df, symbol, mode)
                guess_out = None
            elif trig == "replay-reveal":
                if not state.get("revealed"):
                    if guess not in ("up", "down"):
                        step_note = ""
                        result_el = html.Div("Pick Up or Down before revealing.", style={"color": th.WARN, "fontSize": "12px"})
                        fig = make_replay_figure(df, symbol, state["cursor"], state["cutoff"], horizon, False, mode)
                        return fig, prompt, result_el, step_note, state, history, dash.no_update
                    cutoff = int(state["cutoff"])
                    ret_pct = outcome(df["close"], cutoff, horizon)
                    br = base_rate_up(df["close"], horizon, _allowed(df, mode))
                    went_up = bool(ret_pct > 0)
                    state = {**state, "revealed": True, "guessed": True, "cursor": min(len(df) - 1, cutoff + horizon)}
                    history.append({
                        "ticker": symbol,
                        "mode": mode,
                        "cutoff_ts": str(df.index[cutoff]),
                        "guess": guess,
                        "confidence": float(conf_pct or 50) / 100.0,
                        "went_up": went_up,
                        "ret_pct": float(ret_pct),
                        "base_rate": float(br),
                    })
                    result_el = _render_result(ret_pct, guess, br)
            elif trig in ("replay-step1", "replay-step10"):
                if not state.get("revealed"):
                    step_note = "commit a prediction first"
                else:
                    delta = 1 if trig == "replay-step1" else 10
                    state = {**state, "cursor": min(len(df) - 1, int(state["cursor"]) + delta)}

            if state.get("revealed") and not result_el:
                ret_pct = outcome(df["close"], int(state["cutoff"]), horizon)
                br = base_rate_up(df["close"], horizon, _allowed(df, mode))
                shown_guess = guess if guess in ("up", "down") else (history[-1]["guess"] if history else "up")
                result_el = _render_result(ret_pct, shown_guess, br)

            fig = make_replay_figure(
                df, symbol, int(state["cursor"]), int(state["cutoff"]), horizon, bool(state["revealed"]), mode,
            )
            return fig, prompt, result_el, step_note, state, history, guess_out
        except Exception as exc:
            log.exception("Replay update failed")
            err = f"data unavailable: {exc}"
            return empty_figure(err, 440), prompt, html.Div(err, style={"color": th.DOWN}), "", dash.no_update, history, dash.no_update
