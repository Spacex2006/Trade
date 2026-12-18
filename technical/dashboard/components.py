"""Reusable Dash UI components for the live learning dashboard."""

from __future__ import annotations

import math
from datetime import datetime, time, timedelta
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
from utils.timeutils import ET, now_utc, to_et, to_local

SESSION_BADGE_COLORS: dict[str, str] = {
    "regular": "#16a34a",
    "pre_market": "#d97706",
    "after_hours": "#2563eb",
    "overnight": "#7c3aed",
    "maintenance": "#64748b",
    "closed": "#dc2626",
}

SENTIMENT_COLORS: dict[str, str] = {
    "positive": "#4ade80",
    "negative": "#f87171",
    "neutral": "#94a3b8",
}

CARD_STYLE: dict[str, str] = {
    "backgroundColor": "#121826",
    "border": "1px solid #1e293b",
    "borderRadius": "8px",
    "padding": "10px 12px",
    "minWidth": "0",
}


def learn_link(note_slug: str, label: str = "ⓘ learn") -> html.A:
    """Build a small link to the matching concept note in ``learning/``."""
    return html.A(
        label,
        href=f"{config.LEARNING_BASE_URL}/{note_slug}.md",
        target="_blank",
        rel="noopener noreferrer",
        style={"fontSize": "11px", "color": "#60a5fa", "textDecoration": "none", "marginLeft": "6px"},
    )


def metric_card(
    title: str,
    value: str,
    subtitle: str = "",
    color: str | None = None,
    note_slug: str | None = None,
) -> html.Div:
    """Compact KPI card with optional colour highlight and 'ⓘ learn' link."""
    header = html.Div(
        [html.Span(title), learn_link(note_slug) if note_slug else None],
        style={"fontSize": "11px", "color": "#94a3b8", "marginBottom": "4px"},
    )
    val_style = {"fontSize": "18px", "fontWeight": "600", "color": color or "#f1f5f9"}
    return html.Div(
        [header, html.Div(value, style=val_style), html.Div(subtitle, style={"fontSize": "11px", "color": "#64748b", "marginTop": "2px"})],
        style=CARD_STYLE,
    )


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


def related_stocks_table(df: pd.DataFrame) -> html.Div:
    """HTML table of the universe grouped by role with green/red change cues."""
    if df is None or df.empty:
        return html.Div("Market snapshot unavailable", style={"color": "#94a3b8", "padding": "12px"})

    cols = ["Ticker", "Last", "Chg %", "Ext %", "Vol 21d", "σ Move", "Corr", "β QQQ", "RSI14", "SMA50 %"]
    header_row = html.Tr([html.Th(c, style={"padding": "6px 8px", "textAlign": "left" if i == 0 else "right", "fontSize": "11px", "color": "#94a3b8", "borderBottom": "1px solid #334155"}) for i, c in enumerate(cols)])
    body_rows: list[html.Tr] = []
    for group in ("Core", "Supply Chain", "Hyperscalers", "Benchmarks"):
        sub = df[df["group"] == group]
        if sub.empty:
            continue
        body_rows.append(html.Tr([html.Td(group.upper(), colSpan=len(cols), style={"padding": "5px 8px", "fontSize": "10px", "fontWeight": "700", "color": "#60a5fa", "backgroundColor": "#0f172a", "letterSpacing": "0.05em"})]))
        for r in sub.itertuples(index=False):
            chg = float(r.change_pct) if math.isfinite(r.change_pct) else None
            chg_col = "#4ade80" if (chg is not None and chg > 0) else "#f87171" if (chg is not None and chg < 0) else "#e2e8f0"
            body_rows.append(
                html.Tr([
                    html.Td(r.ticker, title=r.role, style={"padding": "4px 8px", "fontWeight": "600", "color": "#76b900" if r.ticker == "NVDA" else "#e2e8f0"}),
                    html.Td(_fmt_num(r.last_price, "${:.2f}"), style={"padding": "4px 8px", "textAlign": "right"}),
                    html.Td(_fmt_num(r.change_pct, "{:+.2f}%"), style={"padding": "4px 8px", "textAlign": "right", "color": chg_col, "fontWeight": "600"}),
                    html.Td(_fmt_num(r.ext_change_pct, "{:+.2f}%"), style={"padding": "4px 8px", "textAlign": "right", "color": "#cbd5e1"}),
                    html.Td(_fmt_num(r.realised_vol_21d * 100.0 if math.isfinite(r.realised_vol_21d) else float("nan"), "{:.0f}%"), style={"padding": "4px 8px", "textAlign": "right"}),
                    html.Td(_fmt_num(r.move_sigma, "{:+.2f}σ"), style={"padding": "4px 8px", "textAlign": "right"}),
                    html.Td(_fmt_num(r.corr_nvda_60d, "{:.2f}"), style={"padding": "4px 8px", "textAlign": "right"}),
                    html.Td(_fmt_num(r.beta_qqq, "{:.2f}"), style={"padding": "4px 8px", "textAlign": "right"}),
                    html.Td(_fmt_num(r.rsi_14, "{:.0f}"), style={"padding": "4px 8px", "textAlign": "right"}),
                    html.Td(_fmt_num(r.pct_from_sma50, "{:+.1f}%"), style={"padding": "4px 8px", "textAlign": "right"}),
                ], style={"borderBottom": "1px solid #1e293b", "fontSize": "12px"})
            )
    return html.Div(html.Table([html.Thead(header_row), html.Tbody(body_rows)], style={"width": "100%", "borderCollapse": "collapse"}), style={"overflowX": "auto"})


def news_list(df: pd.DataFrame) -> html.Div:
    """Scrollable list of normalised headlines with chips and sentiment dots."""
    if df is None or df.empty:
        return html.Div("News feed unavailable", style={"color": "#94a3b8", "padding": "12px"})
    items: list[html.Div] = []
    for r in df.itertuples(index=False):
        loc_ts = to_local(r.published_utc).strftime("%m-%d %H:%M")
        et_ts = to_et(r.published_utc).strftime("%Y-%m-%d %H:%M %Z")
        dot_col = SENTIMENT_COLORS.get(r.sentiment_label, "#94a3b8")
        chips = [html.Span(t, style={"fontSize": "10px", "padding": "1px 5px", "borderRadius": "4px", "backgroundColor": "#1e293b", "color": "#cbd5e1", "marginRight": "4px"}) for t in (r.related or [])[:4]]
        tags = [html.Span(tag.replace("_", " "), style={"fontSize": "10px", "padding": "1px 5px", "borderRadius": "4px", "backgroundColor": "#172554", "color": "#93c5fd", "marginRight": "4px"}) for tag in (r.tags or [])]
        title_node = html.A(r.title, href=r.url or "#", target="_blank", rel="noopener noreferrer", style={"color": "#f1f5f9", "textDecoration": "none", "fontSize": "12.5px", "fontWeight": "500"})
        items.append(html.Div([
            html.Div([html.Span("●", style={"color": dot_col, "marginRight": "6px"}, title=f"VADER {r.sentiment:+.2f} ({r.sentiment_label})"), title_node]),
            html.Div([html.Span(loc_ts, title=et_ts, style={"fontSize": "10px", "color": "#64748b", "marginRight": "6px"}), html.Span(r.publisher, style={"fontSize": "10px", "color": "#94a3b8", "marginRight": "6px"}), *chips, *tags], style={"marginTop": "4px", "display": "flex", "flexWrap": "wrap", "alignItems": "center", "gap": "2px"}),
        ], style={"padding": "8px 10px", "borderBottom": "1px solid #1e293b"}))
    return html.Div(items)


def greeks_table(df: pd.DataFrame, atm_strike: float | None = None) -> html.Div:
    """Near-ATM options table showing our Black-Scholes IV and Greeks."""
    if df is None or df.empty:
        return html.Div("Greeks table unavailable", style={"color": "#94a3b8", "padding": "12px"})
    headers = ["C Mid", "C IV", "C Δ", "C Γ", "C Θ", "C ν", "Strike", "P Mid", "P IV", "P Δ", "P Θ", "P ν"]
    thead = html.Tr([html.Th(h, style={"padding": "5px 6px", "textAlign": "center" if h == "Strike" else "right", "fontSize": "11px", "color": "#94a3b8", "borderBottom": "1px solid #334155"}) for h in headers])
    rows = []
    for r in df.itertuples(index=False):
        is_atm = atm_strike is not None and math.isclose(float(r.strike), float(atm_strike), rel_tol=1e-6)
        row_bg = "rgba(118, 185, 0, 0.14)" if is_atm else "transparent"
        vals = [
            _fmt_num(r.call_mid, "${:.2f}"),
            _fmt_num(r.call_iv * 100.0 if math.isfinite(r.call_iv) else float("nan"), "{:.1f}%"),
            _fmt_num(r.call_delta, "{:.2f}"), _fmt_num(r.call_gamma, "{:.3f}"),
            _fmt_num(r.call_theta, "{:.3f}"), _fmt_num(r.call_vega, "{:.3f}"),
            _fmt_num(r.strike, "${:.2f}"),
            _fmt_num(r.put_mid, "${:.2f}"),
            _fmt_num(r.put_iv * 100.0 if math.isfinite(r.put_iv) else float("nan"), "{:.1f}%"),
            _fmt_num(r.put_delta, "{:.2f}"), _fmt_num(r.put_theta, "{:.3f}"), _fmt_num(r.put_vega, "{:.3f}"),
        ]
        cells = [html.Td(v, style={"padding": "4px 6px", "textAlign": "center" if i == 6 else "right", "fontWeight": "700" if i == 6 else "400", "color": "#fbbf24" if i == 6 and is_atm else "#e2e8f0"}) for i, v in enumerate(vals)]
        rows.append(html.Tr(cells, style={"backgroundColor": row_bg, "borderBottom": "1px solid #1e293b", "fontSize": "11.5px"}))
    return html.Div(html.Table([html.Thead(thead), html.Tbody(rows)], style={"width": "100%", "borderCollapse": "collapse"}), style={"overflowX": "auto"})
