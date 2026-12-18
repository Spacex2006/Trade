"""Command-line entry point: ``python -m bot``.

Runs the simulated paper-trading bot in live polling mode during regular US
market hours, or replays the most recent full 1-minute session when ``--replay``
is passed (or automatically when the market is closed).
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

import config
from bot.broker import SimulatedBroker
from bot.feed import LiveFeed, ReplayFeed
from bot.journal import TradeJournal
from bot.risk import RiskManager
from bot.runner import run_bot
from bot.strategy import SmaCrossStrategy
from data.yahoo_provider import YahooProvider
from utils.timeutils import is_regular_session, next_regular_open_utc, now_utc, to_local


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m bot",
        description="Local paper-trading bot (simulated account, no real money).",
    )
    parser.add_argument(
        "--ticker",
        default="NVDA",
        help="Ticker symbol to trade in paper mode (default: NVDA).",
    )
    parser.add_argument(
        "--replay",
        action="store_true",
        help="Replay the most recent full 1-minute session instead of live polling.",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=0.05,
        help="Seconds to pause between replayed bars (default: 0.05; 0 for instant).",
    )
    parser.add_argument(
        "--poll",
        type=float,
        default=30.0,
        help="Seconds between live data polls (default: 30).",
    )
    parser.add_argument(
        "--fast",
        type=int,
        default=5,
        help="Fast SMA window in minutes (default: 5).",
    )
    parser.add_argument(
        "--slow",
        type=int,
        default=20,
        help="Slow SMA window in minutes (default: 20).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Wire up feed, strategy, risk manager, simulated broker and journal."""
    args = _parse_args(argv)
    config.ensure_dirs()
    ticker = args.ticker.strip().upper()
    provider = YahooProvider()

    use_replay = args.replay
    if not use_replay:
        now = now_utc()
        if not is_regular_session(now):
            nxt = next_regular_open_utc(now)
            fmt = "%Y-%m-%d %H:%M %Z"
            print(
                f"US regular market is currently closed.\n"
                f"Next open (UTC)  : {nxt.strftime(fmt)}\n"
                f"Next open (Local): {to_local(nxt).strftime(fmt)}\n"
                f"Switching automatically to --replay mode for the latest full session."
            )
            use_replay = True

    if use_replay:
        feed = ReplayFeed(provider=provider, ticker=ticker, speed=args.speed)
    else:
        feed = LiveFeed(provider=provider, ticker=ticker, poll_seconds=args.poll)

    strategy = SmaCrossStrategy(fast=args.fast, slow=args.slow)
    broker = SimulatedBroker()
    risk = RiskManager()
    journal = TradeJournal()

    run_bot(
        feed=feed,
        strategy=strategy,
        broker=broker,
        risk=risk,
        journal=journal,
        ticker=ticker,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
