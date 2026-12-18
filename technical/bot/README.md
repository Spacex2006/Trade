# Paper-Trading Bot (Simulated Only)

A small, readable paper-trading showcase that watches near-live prices through
the existing `YahooProvider` and trades an in-memory simulated account with a
CSV journal. **No real money, no brokerage connection, ever.**

## Files

- `models.py` — Small UTC-validated dataclasses (`Bar`, `SignalAction`, `Signal`, `Order`, `Fill`, `Position`).
- `broker.py` — `SimulatedBroker`: in-memory cash/positions with slippage, commission, long-only checks, and P&L.
- `risk.py` — `RiskManager`: enforces max position value, daily loss stop, and the `technical/STOP` kill switch.
- `strategy.py` — Abstract `Strategy`, fixed-dollar `sizing` helper, and template `SmaCrossStrategy`.
- `feed.py` — `LiveFeed` (polls only completed 1-minute bars) and `ReplayFeed` (replays the latest full session).
- `journal.py` — `TradeJournal`: appends fills and daily summaries to CSV files in `technical/journal/`.
- `runner.py` — Main loop (`feed -> strategy -> risk -> broker -> journal`) and end-of-run summary vs buy-and-hold.
- `__main__.py` — CLI entry point (`python -m bot`) that auto-switches to replay when the US market is closed.
- `__init__.py` — Convenience package exports.

## How to Run

Run commands from inside the `technical/` folder:

```bash
# Replay the most recent full 1-minute session (fast demo)
../.venv/bin/python -m bot --replay --speed 0.05

# Instant replay (no delay between bars)
../.venv/bin/python -m bot --replay --speed 0

# Live polling mode (auto-falls back to replay when the market is closed)
../.venv/bin/python -m bot --ticker NVDA --poll 30 --fast 5 --slow 20
```

## How to Stop

- Press `Ctrl+C` for a graceful stop (the summary and journal row are still written).
- Or create a file named `STOP` inside `technical/` (`technical/STOP`). The bot detects it before the next bar and exits cleanly without placing more orders.

## How to Write Your Own Strategy (5 Steps)

1. Open `bot/strategy.py` and copy `SmaCrossStrategy` into a new class inheriting from `Strategy`.
2. Give your class a short, unique `name` property (shown in console logs and CSV journals).
3. Inside `on_bar(self, history: pd.DataFrame) -> Signal`, compute indicators from `analytics.indicators` using only the completed bars in `history`.
4. Return `Signal(SignalAction.BUY, "reason")`, `Signal(SignalAction.SELL, "reason")`, or `Signal(SignalAction.HOLD, "reason")`.
5. Swap your new class into `bot/__main__.py`, run `--replay --speed 0`, and compare your return and drawdown against buy-and-hold.
