"""Peers and Compare tab callbacks, plus stable colour slots for compare lines."""

from __future__ import annotations

import dash
from dash import Input, Output, State

import config
from dashboard import theme as th
from dashboard.components_stock import peer_table_data
from dashboard.figures import empty_figure
from dashboard.figures_peers import make_compare_chart, make_peer_grid
from dashboard.history import get_rebased
from dashboard.market_data import build_snapshot
from utils.logging_setup import get_logger

log = get_logger(__name__)


def assign_slots(prev: dict[str, int], selected: list[str], n_slots: int = th.MAX_COMPARE) -> dict[str, int]:
    """Give each selected ticker a colour slot that never changes while selected.

    NVDA always owns slot 0. Tickers that were already shown keep their slot;
    new ones take the lowest free slot. So un-ticking AMD does not repaint TSM.
    """
    slots = {t: s for t, s in prev.items() if t in selected and t != "NVDA" and 0 < s < n_slots}
    if "NVDA" in selected:
        slots["NVDA"] = 0
    free = [s for s in range(1, n_slots) if s not in slots.values()]
    for t in selected:
        if t not in slots and free:
            slots[t] = free.pop(0)
    return slots


def limit_selection(prev: dict[str, int], selected: list[str], n_slots: int = th.MAX_COMPARE) -> list[str]:
    """NVDA plus at most ``n_slots - 1`` others; ticks beyond the cap are undone."""
    others = [t for t in selected if t != "NVDA"]
    kept = [t for t in others if t in prev]
    new = [t for t in others if t not in prev]
    return (["NVDA"] if "NVDA" in selected else []) + (kept + new)[: n_slots - 1]


def register_peer_callbacks(app: dash.Dash) -> None:
    """Attach peer-grid, peer-table and compare callbacks."""

    @app.callback(Output("peer-grid", "figure"), Output("peer-table", "data"),
                  Input("prices-interval", "n_intervals"), Input("timeframe", "value"), Input("tabs", "value"))
    def update_peers(_n, timeframe, tab):
        if tab != "peers":
            return dash.no_update, dash.no_update  # skip work while the tab is hidden
        try:
            rebased = get_rebased(config.TRADABLE, timeframe)
            return make_peer_grid(rebased, timeframe, config.TICKER_ROLES), peer_table_data(build_snapshot())
        except Exception as exc:
            log.exception("Peer panel failed")
            return empty_figure(f"data unavailable: {exc}", 560), []

    @app.callback(Output("compare-pick", "value"), Output("compare-slots", "data"),
                  Input("compare-pick", "value"), State("compare-slots", "data"))
    def update_slots(selected, prev):
        prev = prev or {}
        chosen = limit_selection(prev, selected or [])
        slots = assign_slots(prev, chosen)
        ordered = [t for t in config.TRADABLE if t in chosen]
        return (ordered if ordered != selected else dash.no_update), slots

    @app.callback(Output("compare-chart", "figure"), Input("prices-interval", "n_intervals"), Input("compare-slots", "data"),
                  Input("timeframe", "value"), Input("tabs", "value"))
    def update_compare(_n, slots, timeframe, tab):
        if tab != "compare":
            return dash.no_update
        try:
            tickers = [t for t in config.TRADABLE if t in (slots or {})]
            return make_compare_chart(get_rebased(tickers, timeframe), slots or {}, timeframe)
        except Exception as exc:
            log.exception("Compare chart failed")
            return empty_figure(f"data unavailable: {exc}", 520)
