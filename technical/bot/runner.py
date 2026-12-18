"""Main paper-trading loop: feed -> strategy -> risk -> broker -> journal."""

from __future__ import annotations

import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from bot.broker import SimulatedBroker
from bot.feed import ReplayFeed
from bot.journal import TradeJournal
from bot.models import Bar, SignalAction
from bot.risk import RiskManager
from bot.strategy import SmaCrossStrategy, Strategy, sizing
from data.base_provider import PRICE_COLUMNS, empty_price_frame
from utils.logging_setup import get_logger
from utils.timeutils import to_local

log = get_logger(__name__)

PAPER_BANNER = "PAPER MODE — simulated account, no real money, no brokerage connection"


@dataclass(frozen=True)
class RunSummary:
    """End-of-run performance snapshot printed and journaled by the runner."""

    ticker: str
    strategy_name: str
    bars_processed: int
    trades: int
    start_equity: float
    final_equity: float
    return_pct: float
    max_drawdown_pct: float
    buy_hold_return_pct: float
    stopped_by_kill_switch: bool = False
    interrupted: bool = False


def _max_drawdown_pct(equity_curve: list[float]) -> float:
    """Worst peak-to-trough percentage drop observed in ``equity_curve``."""
    if not equity_curve:
        return 0.0
    peak = equity_curve[0]
    worst = 0.0
    for value in equity_curve:
        if value > peak:
            peak = value
        if peak > 0:
            drop = (peak - value) / peak * 100.0
            if drop > worst:
                worst = drop
    return worst


def _append_bar(history: pd.DataFrame, bar: Bar) -> pd.DataFrame:
    """Append one completed bar to the rolling UTC OHLCV history frame."""
    row = pd.DataFrame(
        [[bar.open, bar.high, bar.low, bar.close, bar.volume]],
        index=pd.DatetimeIndex([bar.timestamp], tz="UTC", name="timestamp"),
        columns=list(PRICE_COLUMNS),
    )
    return row if history.empty else pd.concat([history, row])


def _print_summary(summary: RunSummary, output: Callable[[str], None]) -> None:
    """Print a compact end-of-session performance comparison."""
    output("")
    output("=== Paper Run Summary ===")
    output(f"Ticker / Strategy : {summary.ticker} / {summary.strategy_name}")
    output(f"Bars processed    : {summary.bars_processed}")
    output(f"Trades executed   : {summary.trades}")
    output(f"Start equity      : ${summary.start_equity:,.2f}")
    output(f"Final equity      : ${summary.final_equity:,.2f}")
    output(f"Strategy return   : {summary.return_pct:+.2f}%")
    output(f"Max drawdown      : {summary.max_drawdown_pct:.2f}%")
    output(f"Buy-and-hold      : {summary.buy_hold_return_pct:+.2f}%")
    if summary.stopped_by_kill_switch:
        output("Stop reason       : kill switch file detected")
    elif summary.interrupted:
        output("Stop reason       : interrupted by user (Ctrl+C)")


def run_bot(
    feed: Iterable[Bar],
    strategy: Strategy,
    broker: SimulatedBroker,
    risk: RiskManager,
    journal: TradeJournal,
    ticker: str,
    trade_fraction: float = 0.20,
    output: Callable[[str], None] = print,
) -> RunSummary:
    """Run the paper-trading loop until the feed ends, STOP appears, or Ctrl+C."""
    symbol = ticker.upper()
    output(PAPER_BANNER)
    output(f"Watching {symbol} | strategy={strategy.name} | cash=${broker.cash:,.2f}")

    history = empty_price_frame()
    equity_curve: list[float] = []
    start_equity = broker.cash
    first_close: float | None = None
    last_close: float | None = None
    trades = 0
    warmup_bars = 0
    stopped = False
    interrupted = False

    try:
        for bar in feed:
            if risk.kill_switch_active():
                log.warning("Kill switch detected at %s; stopping cleanly", risk.stop_file)
                output(f"Kill switch file found ({risk.stop_file}); exiting cleanly.")
                stopped = True
                break

            history = _append_bar(history, bar)
            if bar.warmup:
                warmup_bars += 1
                continue  # history only: never trade on past prices
            if warmup_bars and first_close is None:
                output(f"Warmed up indicators on {warmup_bars} earlier bars; "
                       "trading from the next new bar.")
            prices = {symbol: bar.close}
            if first_close is None:
                first_close = bar.close
                start_equity = broker.equity(prices)
                risk.reset_day(start_equity)
            last_close = bar.close

            signal = strategy.on_bar(history)
            pos_qty = broker.position_qty(symbol)
            current_equity = broker.equity(prices)
            note = ""

            if signal.action == SignalAction.BUY:
                desired = sizing(bar.close, risk.max_position_usd, trade_fraction)
                decision = risk.check_order(
                    SignalAction.BUY, desired, bar.close, pos_qty, current_equity,
                )
                if decision.allowed:
                    fill = broker.buy(
                        symbol, decision.allowed_qty, bar.close, bar.timestamp,
                        strategy=strategy.name, reason=signal.reason, prices=prices,
                    )
                    if fill is not None:
                        trades += 1
                        journal.record_fill(fill)
                        note = f" | FILL BUY {fill.qty} @ ${fill.fill_price:.2f}"
                elif decision.reason:
                    note = f" | BLOCKED: {decision.reason}"
            elif signal.action == SignalAction.SELL:
                decision = risk.check_order(
                    SignalAction.SELL, pos_qty, bar.close, pos_qty, current_equity,
                )
                if decision.allowed:
                    fill = broker.sell(
                        symbol, decision.allowed_qty, bar.close, bar.timestamp,
                        strategy=strategy.name, reason=signal.reason, prices=prices,
                    )
                    if fill is not None:
                        trades += 1
                        journal.record_fill(fill)
                        note = f" | FILL SELL {fill.qty} @ ${fill.fill_price:.2f}"
                elif pos_qty > 0 and decision.reason:
                    note = f" | BLOCKED: {decision.reason}"

            end_bar_equity = broker.equity(prices)
            equity_curve.append(end_bar_equity)
            local_ts = to_local(bar.timestamp).strftime("%H:%M:%S %Z")
            output(
                f"{local_ts} | ${bar.close:8.2f} | {signal.action.value:<4} | "
                f"pos={broker.position_qty(symbol):4d} | eq=${end_bar_equity:,.2f}{note}"
            )
    except KeyboardInterrupt:
        interrupted = True
        output("\nInterrupted by user; wrapping up cleanly.")

    final_equity = equity_curve[-1] if equity_curve else broker.cash
    return_pct = ((final_equity / start_equity) - 1.0) * 100.0 if start_equity > 0 else 0.0
    buy_hold_pct = (
        ((last_close / first_close) - 1.0) * 100.0
        if first_close and last_close
        else 0.0
    )
    summary = RunSummary(
        ticker=symbol,
        strategy_name=strategy.name,
        bars_processed=len(equity_curve),
        trades=trades,
        start_equity=start_equity,
        final_equity=final_equity,
        return_pct=return_pct,
        max_drawdown_pct=_max_drawdown_pct(equity_curve),
        buy_hold_return_pct=buy_hold_pct,
        stopped_by_kill_switch=stopped,
        interrupted=interrupted,
    )
    journal.record_summary(
        ticker=symbol,
        strategy=strategy.name,
        bars_processed=summary.bars_processed,
        trades=summary.trades,
        start_equity=summary.start_equity,
        end_equity=summary.final_equity,
        return_pct=summary.return_pct,
        max_drawdown_pct=summary.max_drawdown_pct,
        buy_hold_return_pct=summary.buy_hold_return_pct,
    )
    _print_summary(summary, output)
    return summary


if __name__ == "__main__":
    idx = pd.date_range("2025-01-02 14:30", periods=30, freq="1min", tz="UTC", name="timestamp")
    closes = [100.0] * 10 + [100.0 + i * 0.5 for i in range(1, 11)] + [
        105.0 - i * 0.8 for i in range(1, 11)
    ]
    demo_df = pd.DataFrame(
        {"open": closes, "high": closes, "low": closes, "close": closes, "volume": 1_000.0},
        index=idx,
    )
    with tempfile.TemporaryDirectory() as tmp:
        run_bot(
            feed=ReplayFeed(None, "NVDA", speed=0.0, bars=demo_df),
            strategy=SmaCrossStrategy(fast=3, slow=6),
            broker=SimulatedBroker(),
            risk=RiskManager(stop_file=Path(tmp) / "STOP"),
            journal=TradeJournal(journal_dir=Path(tmp), run_id="demo"),
            ticker="NVDA",
        )
