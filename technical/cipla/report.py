"""Assemble the Cipla HTML report from the shared summary table and charts.

Same layout as the NVDA report (`analyser/report.py`, left unchanged) but
benchmarked against the Nifty 50, with India VIX and a pharma peer group.
"""

from __future__ import annotations

import html
from pathlib import Path

import pandas as pd
import plotly.io as pio

import config
from analyser.charts import correlation_heatmap, drawdown_chart, momentum_panel, price_chart
from analyser.report import _STYLE, _section_html
from analyser.summary import CHART_EXPLANATIONS, build_summary_table, format_summary_html
from cipla import settings as S
from cipla.charts import india_volatility_chart, performance_chart, relative_strength_chart
from data.prices import close_matrix
from utils.logging_setup import get_logger
from utils.timeutils import now_utc, to_local

log = get_logger(__name__)

EXPLAIN: dict[str, str] = {
    "performance": (
        "Every line starts at 100. 'Pharma peers' is an equal-weight average of "
        "Sun Pharma, Dr Reddy's, Lupin, Zydus and Aurobindo. Cipla above the peers "
        "means stock-specific strength, not just a good sector."
    ),
    "relative": (
        "Cipla's price divided by the index, rebased to 100. It removes the market's "
        "mood: a rising line during a sell-off means Cipla fell less than the sector."
    ),
    "volatility": (
        "Realised volatility (21 and 63 trading days, annualised with the square "
        "root of 252) against India VIX, the option-implied 30-day volatility of "
        "the Nifty 50. Cipla's own volatility jumps around results and US FDA news."
    ),
    "drawdown": (
        "Percentage below each series' previous peak. Pharma is usually called "
        "'defensive': check whether Cipla really fell less than the Nifty 50."
    ),
}


def _summary_html(prices: dict[str, pd.DataFrame]) -> str:
    """Shared summary table, with beta measured against the Nifty 50."""
    table = build_summary_table(prices, benchmark=S.BENCHMARK)
    if not table.empty:
        table["ticker"] = table["ticker"].map(lambda t: f"{S.DISPLAY.get(t, t)} ({t})")
    return format_summary_html(table).replace("Beta (QQQ)", "Beta (Nifty 50)")


def build_sections(prices: dict[str, pd.DataFrame]) -> list[tuple[str, str, object]]:
    """Return (title, explanation, figure) for every chart we have data for."""
    closes = close_matrix(prices)
    out: list[tuple[str, str, object]] = []
    core = prices.get(S.CORE)
    if core is not None and not core.empty:
        out += [
            ("Cipla Price & Moving Averages (\u20b9)", CHART_EXPLANATIONS["price"], price_chart(core, "Cipla")),
            ("Cipla Momentum (RSI & MACD)", CHART_EXPLANATIONS["momentum"], momentum_panel(core, "Cipla")),
            ("Cipla Volatility vs India VIX", EXPLAIN["volatility"],
             india_volatility_chart(core, prices.get(S.VOL_INDEX))),
        ]
    else:
        log.warning("%s: no price data; skipping single-stock charts", S.CORE)
    if not closes.empty:
        tradable = [t for t in closes.columns if not t.startswith("^")]
        out += [
            ("Normalised Performance", EXPLAIN["performance"], performance_chart(closes)),
            ("Relative Strength", EXPLAIN["relative"], relative_strength_chart(closes)),
            ("Return Correlation Heatmap", CHART_EXPLANATIONS["correlation"],
             correlation_heatmap(closes, tradable)),
            ("Drawdown: Cipla vs Nifty 50", EXPLAIN["drawdown"],
             drawdown_chart(closes, ticker=S.CORE, benchmark=S.BENCHMARK)),
        ]
    return out


def generate_report(prices: dict[str, pd.DataFrame], output_path: Path | None = None,
                    source_note: str = "Yahoo Finance daily bars (adjusted)") -> Path:
    """Write the self-contained Cipla report and return its path."""
    config.ensure_dirs()
    out_path = output_path or (config.OUTPUT_DIR / S.REPORT_FILENAME)
    gen_utc = now_utc()
    charts = []
    for i, (title, text, fig) in enumerate(build_sections(prices)):
        div = pio.to_html(fig, full_html=False, include_plotlyjs="cdn" if i == 0 else False)
        charts.append(_section_html(title, text, div))

    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Market Analysis Report — Cipla (NSE)</title><style>{_STYLE}</style></head>
<body><div class="container">
<header><h1>Visual Market Report — Cipla &amp; Indian Pharma</h1>
<div class="meta">Generated: {gen_utc:%Y-%m-%d %H:%M %Z} &nbsp;|&nbsp; Local: {to_local(gen_utc):%Y-%m-%d %H:%M %Z}
&nbsp;|&nbsp; Prices in {S.CURRENCY} &nbsp;|&nbsp; NSE session {S.NSE_OPEN:%H:%M}–{S.NSE_CLOSE:%H:%M} IST
&nbsp;|&nbsp; Source: {html.escape(source_note)}</div></header>
<section><h2>Universe Summary Snapshot</h2>
<p class="explain">Returns, volatility, drawdown, beta to the Nifty 50, RSI(14) and distance from the
50-day average, from adjusted daily closes. Index rows (^) are not tradable.</p>
{_summary_html(prices)}</section>
{"".join(charts)}
</div></body></html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(page, encoding="utf-8")
    log.info("Wrote Cipla report: %s", out_path)
    return out_path


if __name__ == "__main__":
    from data.prices import load_prices

    path = generate_report(load_prices(S.UNIVERSE, period="1y", interval="1d"))
    print(f"Report generated: {path} ({path.stat().st_size:,} bytes)")
