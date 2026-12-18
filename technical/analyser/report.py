"""Assemble summary metrics and interactive Plotly charts into one HTML report."""

from __future__ import annotations

import html
from pathlib import Path

import pandas as pd
import plotly.io as pio

import config
from analyser.charts import (
    correlation_heatmap,
    drawdown_chart,
    momentum_panel,
    normalised_performance_chart,
    price_chart,
    volatility_chart,
)
from analyser.summary import CHART_EXPLANATIONS, build_summary_table, format_summary_html
from data.prices import close_matrix
from utils.logging_setup import get_logger
from utils.timeutils import now_utc, to_local

log = get_logger(__name__)

_STYLE = """
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
       margin: 0; padding: 24px 32px; background: #f6f8fa; color: #1f2328; }
.container { max-width: 1220px; margin: 0 auto; }
header { border-bottom: 2px solid #d0d7de; padding-bottom: 14px; margin-bottom: 24px; }
h1 { margin: 0 0 6px 0; font-size: 28px; }
.meta { color: #57606a; font-size: 14px; }
section { background: #ffffff; border: 1px solid #d0d7de; border-radius: 8px;
          padding: 18px 22px; margin-bottom: 22px; }
h2 { margin: 0 0 10px 0; font-size: 19px; color: #1f2328; }
.explain { color: #4a5568; font-size: 14px; line-height: 1.5; margin: 0 0 12px 0; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
th, td { padding: 8px 10px; border-bottom: 1px solid #e6ebf1; text-align: right; }
th { background: #f0f3f6; font-weight: 600; color: #24292f; }
th:first-child, td.ticker { text-align: left; font-weight: 600; }
.pos { color: #1a7f37; }
.neg { color: #cf222e; }
.placeholder { color: #57606a; font-style: italic; }
"""


def _section_html(title: str, explanation: str, chart_html: str) -> str:
    return (
        "<section>"
        f"<h2>{html.escape(title)}</h2>"
        f"<p class='explain'>{html.escape(explanation)}</p>"
        f"{chart_html}"
        "</section>"
    )


def generate_report(
    prices: dict[str, pd.DataFrame],
    ticker: str = "NVDA",
    output_path: Path | None = None,
) -> Path:
    """Build the self-contained visual HTML market report and return its path."""
    config.ensure_dirs()
    out_path = output_path or (config.OUTPUT_DIR / "market_report.html")
    gen_utc = now_utc()
    gen_local = to_local(gen_utc)

    summary_df = build_summary_table(prices, benchmark="QQQ")
    table_html = format_summary_html(summary_df)
    closes = close_matrix(prices)

    sections_spec: list[tuple[str, str, object]] = []
    if ticker in prices and not prices[ticker].empty:
        focus = prices[ticker]
        sections_spec.extend([
            (f"{ticker} Price & Moving Averages", CHART_EXPLANATIONS["price"],
             price_chart(focus, ticker)),
            (f"{ticker} Momentum (RSI & MACD)", CHART_EXPLANATIONS["momentum"],
             momentum_panel(focus, ticker)),
            (f"{ticker} Volatility vs ^VIX", CHART_EXPLANATIONS["volatility"],
             volatility_chart(focus, ticker, prices.get("^VIX"))),
        ])
    else:
        log.warning("%s: missing price data; omitting single-ticker charts", ticker)

    if not closes.empty:
        sections_spec.extend([
            ("Normalised Performance (Start = 100)", CHART_EXPLANATIONS["performance"],
             normalised_performance_chart(closes, ticker=ticker)),
            ("Return Correlation Heatmap", CHART_EXPLANATIONS["correlation"],
             correlation_heatmap(closes, [t for t in closes.columns if not t.startswith("^")])),
            (f"Drawdown: {ticker} vs QQQ", CHART_EXPLANATIONS["drawdown"],
             drawdown_chart(closes, ticker=ticker, benchmark="QQQ")),
        ])

    # Load plotly.js from CDN exactly once, on the first embedded chart.
    chart_sections: list[str] = []
    for idx, (title, explanation, fig) in enumerate(sections_spec):
        include_js: str | bool = "cdn" if idx == 0 else False
        chart_div = pio.to_html(fig, full_html=False, include_plotlyjs=include_js)
        chart_sections.append(_section_html(title, explanation, chart_div))

    report_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Market Analysis Report — {html.escape(ticker)}</title>
  <style>{_STYLE}</style>
</head>
<body>
  <div class="container">
    <header>
      <h1>Visual Market Report — {html.escape(ticker)} &amp; Ecosystem</h1>
      <div class="meta">
        Generated: {gen_utc:%Y-%m-%d %H:%M:%S %Z} &nbsp;|&nbsp;
        Local: {gen_local:%Y-%m-%d %H:%M:%S %Z}
      </div>
    </header>
    <section>
      <h2>Universe Summary Snapshot</h2>
      <p class="explain">Key return, volatility, drawdown, beta (to QQQ), RSI(14) and moving-average distance metrics computed from adjusted daily close prices.</p>
      {table_html}
    </section>
    {"".join(chart_sections)}
    <section>
      <h2>News analysis: coming in the next phase</h2>
      <p class="placeholder">Sentiment tracking, headline timelines and event-window reaction charts will appear here in the next phase.</p>
    </section>
  </div>
</body>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report_html, encoding="utf-8")
    log.info("Wrote market report: %s", out_path)
    return out_path


if __name__ == "__main__":
    from data.prices import load_prices

    sample = load_prices(config.UNIVERSE, period="1y", interval="1d")
    path = generate_report(sample, ticker="NVDA")
    print(f"Report generated: {path} ({path.stat().st_size:,} bytes)")
