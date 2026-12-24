"""Reusable Dash UI components for the live learning dashboard."""

from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Any

import pandas as pd
from dash import html

import config
from utils.sessions import (
    AFTER_CLOSE,
    EXCHANGE_OVERNIGHT_OPEN,
    PRE_OPEN,
    REGULAR_CLOSE,
    REGULAR_OPEN,
    classify_us_session,
)
from dashboard import theme as th
from utils.timeutils import ET, now_utc, to_et, to_local

SESSION_BADGE_COLORS: dict[str, str] = {
    "regular": th.UP,
    "pre_market": th.SERIES[3],
    "after_hours": th.ACCENT,
    "overnight": "#9887ef",
    "maintenance": th.TEXT_3,
    "closed": th.TEXT_3,
}


def learn_link(note_slug: str, label: str = "learn ↗") -> html.A:
    """Small link to the matching concept note in ``learning/``."""
    return html.A(label, href=f"{config.LEARNING_BASE_URL}/{note_slug}.md", target="_blank",
                  rel="noopener noreferrer", className="learn")


def metric_card(
    title: str,
    value: str,
    subtitle: str = "",
    color: str | None = None,
    note_slug: str | None = None,
) -> html.Div:
    """Compact KPI tile: label, big number, one-line context, learn link."""
    return html.Div([
        html.Div([html.Span(title), learn_link(note_slug, "?") if note_slug else None], className="kpi-label"),
        html.Div(value, className="kpi-value", style={"color": color or th.TEXT}),
        html.Div(subtitle, className="kpi-sub"),
    ], className="kpi")


def _next_boundary(et_now: datetime) -> tuple[datetime, str]:
    """Find the next US exchange session boundary strictly after ``et_now``."""
    boundaries = [
        (PRE_OPEN, "Pre-market"),
        (REGULAR_OPEN, "Regular open"),
        (REGULAR_CLOSE, "Regular close"),
        (AFTER_CLOSE, "After-hours close"),
        (EXCHANGE_OVERNIGHT_OPEN, "Overnight open"),
    ]
    cur_sess = classify_us_session(et_now, venue="exchange")
    for offset in range(5):
        day = (et_now + timedelta(days=offset)).date()
        wd = day.weekday()
        if wd == 5:
            continue
        if wd == 6:
            cand = datetime.combine(day, EXCHANGE_OVERNIGHT_OPEN, tzinfo=ET)
            if cand > et_now:
                return cand, "Overnight open"
            continue
        for b_time, label in boundaries:
            if wd == 4 and b_time == EXCHANGE_OVERNIGHT_OPEN:
                continue
            cand = datetime.combine(day, b_time, tzinfo=ET)
            if cand > et_now:
                if cur_sess == "closed" and label != "Pre-market":
                    continue
                return cand, label
    return et_now + timedelta(hours=1), "Next session"


def session_info_now(ref_utc: datetime | None = None) -> dict[str, str]:
    """Return formatted session badge, clocks, and countdown strings."""
    utc_now = ref_utc if ref_utc is not None else now_utc()
    et_now = to_et(utc_now)
    loc_now = to_local(utc_now)
    sess = classify_us_session(utc_now, venue="exchange")
    nxt_dt, nxt_label = _next_boundary(et_now)
    delta = max(0, int((nxt_dt - et_now).total_seconds()))
    hh, rem = divmod(delta, 3600)
    mm, ss = divmod(rem, 60)
    return {
        "session": sess.replace("_", " ").upper(),
        "badge_color": SESSION_BADGE_COLORS.get(sess, "#64748b"),
        "et_str": et_now.strftime("%H:%M:%S %Z"),
        "local_str": loc_now.strftime("%H:%M:%S %Z"),
        "countdown_str": f"{nxt_label} in {hh:02d}:{mm:02d}:{ss:02d}",
    }


def _fmt_num(val: Any, fmt: str, fallback: str = "—") -> str:
    try:
        f = float(val)
        return fmt.format(f) if math.isfinite(f) else fallback
    except (TypeError, ValueError):
        return fallback


def news_list(df: pd.DataFrame, focus: str | None = None, focus_name: str | None = None) -> html.Div:
    """Headline list; with ``focus`` only stories tagged with that ticker.

    The dot is VADER sentiment (a word-list score, often wrong on finance
    jargon): green positive, red negative, grey neutral, with the score on hover.
    """
    if df is None or df.empty:
        return html.Div("News feed unavailable", style={"color": th.TEXT_2, "padding": "12px"})
    total, name = len(df), focus_name or focus
    if focus:
        df = df[df["related"].apply(lambda rel: focus in (rel or []))]
        if df.empty:
            return html.Div(f"None of the latest {total} headlines mention {name}. Switch to 'All stocks'.",
                            style={"color": th.TEXT_2, "padding": "12px"})
    count = (f"{len(df)} of the latest {total} headlines mention {name}" if focus
             else f"Latest {total} headlines across all tracked stocks")
    header = html.Div([count, html.Br(), html.Span(
        "Dot = tone of the words (green positive, red negative, grey neutral), not whether the news is good "
        "for the stock. Hover it for the score.", style={"color": th.TEXT_3})],
        style={"fontSize": "11px", "color": th.TEXT_2, "padding": "2px 2px 8px 2px"})
    dot_cols = {"positive": th.UP, "negative": th.DOWN}
    items: list[html.Div] = []
    for r in df.itertuples(index=False):
        loc_ts = to_local(r.published_utc).strftime("%b %d %H:%M")
        et_ts = to_et(r.published_utc).strftime("%Y-%m-%d %H:%M %Z")
        chips = [html.Span(t, className="chip") for t in (r.related or [])[:4]]
        tags = [html.Span(tag.replace("_", " "), className="chip", style={"color": th.ACCENT}) for tag in (r.tags or [])]
        items.append(html.Div([
            html.A(r.title, href=r.url or "#", target="_blank", rel="noopener noreferrer"),
            html.Div([
                html.Span("●", title=f"Word tone {r.sentiment:+.2f} ({r.sentiment_label})",
                          style={"color": dot_cols.get(r.sentiment_label, th.TEXT_3), "marginRight": "6px", "fontSize": "9px"}),
                html.Span(loc_ts, title=et_ts, style={"color": th.TEXT_3, "marginRight": "6px"}),
                html.Span(r.publisher, style={"color": th.TEXT_2, "marginRight": "8px"}), *chips, *tags,
            ], style={"marginTop": "5px", "display": "flex", "flexWrap": "wrap", "alignItems": "center", "gap": "2px", "fontSize": "11px"}),
        ], className="news-item"))
    return html.Div([header, *items])


def greeks_table(df: pd.DataFrame, atm_strike: float | None = None) -> html.Div:
    """Near-the-money option table with our Black-Scholes IV and Greeks.

    Delta: $ change per $1 stock move. Gamma: how fast delta changes.
    Theta: $ lost per day from time decay. Vega: $ change per 1 vol point.
    """
    if df is None or df.empty:
        return html.Div("Greeks table unavailable", style={"color": th.TEXT_2, "padding": "12px"})
    headers = ["C mid", "C IV", "C Δ", "C Γ", "C Θ", "C ν", "Strike", "P mid", "P IV", "P Δ", "P Θ", "P ν"]
    cell = {"padding": "5px 7px", "textAlign": "right", "borderBottom": f"1px solid {th.BORDER}"}
    thead = html.Tr([html.Th(h, style={**cell, "textAlign": "center" if h == "Strike" else "right", "color": th.TEXT_3,
                                       "fontWeight": "500", "fontSize": "11px", "background": th.PANEL_2}) for h in headers])
    rows = []
    for r in df.itertuples(index=False):
        is_atm = atm_strike is not None and math.isclose(float(r.strike), float(atm_strike), rel_tol=1e-6)
        pct = lambda v: v * 100.0 if math.isfinite(v) else float("nan")  # noqa: E731
        vals = [
            _fmt_num(r.call_mid, "{:.2f}"), _fmt_num(pct(r.call_iv), "{:.1f}%"),
            _fmt_num(r.call_delta, "{:.2f}"), _fmt_num(r.call_gamma, "{:.3f}"),
            _fmt_num(r.call_theta, "{:.3f}"), _fmt_num(r.call_vega, "{:.3f}"),
            _fmt_num(r.strike, "{:.1f}"),
            _fmt_num(r.put_mid, "{:.2f}"), _fmt_num(pct(r.put_iv), "{:.1f}%"),
            _fmt_num(r.put_delta, "{:.2f}"), _fmt_num(r.put_theta, "{:.3f}"), _fmt_num(r.put_vega, "{:.3f}"),
        ]
        cells = [html.Td(v, style={**cell, "textAlign": "center" if i == 6 else "right",
                                   "fontWeight": "700" if i == 6 else "400", "background": th.PANEL_2 if i == 6 else "transparent"})
                 for i, v in enumerate(vals)]
        rows.append(html.Tr(cells, title="at the money" if is_atm else None,
                            style={"boxShadow": f"inset 3px 0 0 {th.ACCENT}" if is_atm else None, "fontWeight": "600" if is_atm else None}))
    return html.Div(html.Table([html.Thead(thead), html.Tbody(rows)], className="num",
                               style={"width": "100%", "borderCollapse": "collapse", "fontSize": "12px"}), style={"overflowX": "auto"})
