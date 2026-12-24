"""Command-line entry point: ``python -m cipla`` builds and opens the Cipla report."""

from __future__ import annotations

import argparse
import webbrowser
from collections.abc import Sequence

from cipla import settings as S
from cipla.report import generate_report
from data.prices import load_prices
from utils.logging_setup import get_logger

log = get_logger(__name__)


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="python -m cipla",
                                description="Build the Cipla (NSE) market report.")
    p.add_argument("--period", default="2y", help="History window: 6mo, 1y, 2y, 5y (default 2y).")
    p.add_argument("--refresh", action="store_true", help="Ignore the 12-hour cache.")
    p.add_argument("--no-open", action="store_true", help="Do not open the browser.")
    p.add_argument("--live", action="store_true",
                   help="Also print Cipla's live price from Angel One (needs ANGEL_* keys).")
    return p.parse_args(argv)


def _print_live_quote() -> None:
    """Optional: live prices for Cipla and peers via the data-only Angel One client.

    One quote call carries up to 50 symbols, so the whole stock universe costs
    a single request (indices are left to Yahoo).
    """
    import requests

    from cipla.angel_client import AngelDataClient, AngelError
    from cipla.angel_instruments import token_for, yahoo_to_angel

    stocks = [S.CORE] + S.PEERS
    try:
        tokens = {token_for(yahoo_to_angel(t)): t for t in stocks}
        with AngelDataClient.from_keys_file() as client:
            rows = client.quote(list(tokens), mode="LTP")
    except (AngelError, KeyError, requests.RequestException) as exc:
        log.error("Angel One live prices unavailable: %s", exc)
        return
    print("Live prices (Angel One, NSE):")
    for row in rows:
        ticker = tokens.get(str(row.get("symbolToken")))
        name = S.DISPLAY[ticker] if ticker else str(row.get("tradingSymbol", "?"))
        print(f"  {name:<12} {S.CURRENCY_SYMBOL}{float(row['ltp']):>10,.2f}")


def main(argv: Sequence[str] | None = None) -> int:
    """Download (or load cached) prices, write the report, optionally open it."""
    args = _parse_args(argv)
    prices = load_prices(S.UNIVERSE, period=args.period, interval="1d", refresh=args.refresh)
    if S.CORE not in prices:
        log.error("No data for %s; check the internet connection and retry", S.CORE)
        return 1
    path = generate_report(prices)
    print(f"Cipla report: {path.resolve()}")
    if args.live:
        _print_live_quote()
    if not args.no_open:
        webbrowser.open(path.resolve().as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
