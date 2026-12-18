"""Command-line entry point: ``python -m analyser``."""

from __future__ import annotations

import argparse
import webbrowser
from collections.abc import Sequence

import config
from analyser.report import generate_report
from data.prices import load_prices
from utils.logging_setup import get_logger

log = get_logger(__name__)


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m analyser",
        description="Fetch market data and generate a visual HTML market report.",
    )
    parser.add_argument(
        "--ticker",
        default="NVDA",
        help="Focus ticker symbol for candlestick, momentum and volatility panels (default: NVDA).",
    )
    parser.add_argument(
        "--period",
        default="2y",
        help="Yahoo Finance history window such as 6mo, 1y, 2y, 5y (default: 2y).",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Bypass the 12-hour Parquet cache and download fresh prices.",
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Do not open the generated HTML report in a web browser.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Fetch universe prices, build the HTML report, and optionally open it."""
    args = _parse_args(argv)
    ticker = args.ticker.strip().upper()
    tickers = list(config.UNIVERSE)
    if ticker not in tickers:
        tickers.insert(0, ticker)

    log.info("Loading %d tickers (period=%s, refresh=%s)", len(tickers), args.period, args.refresh)
    prices = load_prices(tickers, period=args.period, interval="1d", refresh=args.refresh)
    if not prices:
        log.error("No price data loaded; aborting report generation")
        return 1

    report_path = generate_report(prices, ticker=ticker)
    log.info("Report ready at %s", report_path.resolve())
    if not args.no_open:
        webbrowser.open(report_path.resolve().as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
