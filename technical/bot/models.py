"""Data models for the local paper-trading bot.

Every component (feed, strategy, risk manager, simulated broker, journal)
exchanges these small, typed objects so data flow stays clear and easy to
read. All timestamps are stored as timezone-aware UTC datetimes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from utils.timeutils import to_utc


def _require_utc(ts: datetime) -> datetime:
    """Validate that a timestamp is timezone-aware and normalise it to UTC."""
    if ts.tzinfo is None:
        raise ValueError("Timestamps must be timezone-aware UTC datetimes")
    return to_utc(ts)


class SignalAction(str, Enum):
    """Possible trading decisions returned by a strategy on each bar."""

    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass(frozen=True)
class Bar:
    """One completed OHLCV price bar with a UTC start timestamp."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    # True for bars that happened BEFORE the bot started (today's backlog).
    # They only warm up the indicators: trading on them would mean "buying"
    # at prices that are already in the past, which no real trader can do.
    warmup: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "timestamp", _require_utc(self.timestamp))


@dataclass(frozen=True)
class Signal:
    """Strategy output pairing an action with a plain-English reason."""

    action: SignalAction
    reason: str = ""


@dataclass(frozen=True)
class Order:
    """Order request submitted by the runner to the simulated broker."""

    ticker: str
    side: SignalAction
    qty: int
    price: float
    timestamp: datetime
    strategy: str = ""
    reason: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "timestamp", _require_utc(self.timestamp))


@dataclass(frozen=True)
class Fill:
    """Executed simulated fill recorded by the broker and trade journal."""

    timestamp: datetime
    ticker: str
    side: SignalAction
    qty: int
    market_price: float
    fill_price: float
    slippage_cost: float
    commission: float
    cash_after: float
    equity_after: float
    realized_pnl: float
    strategy: str = ""
    reason: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "timestamp", _require_utc(self.timestamp))


@dataclass
class Position:
    """Long-only share holding and its weighted-average entry cost."""

    ticker: str
    qty: int = 0
    avg_cost: float = 0.0

    def market_value(self, price: float) -> float:
        """Current dollar value of this position at ``price``."""
        return self.qty * price

    def unrealized_pnl(self, price: float) -> float:
        """Open profit or loss relative to average entry cost."""
        return (price - self.avg_cost) * self.qty


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    sample_bar = Bar(now, 100.0, 101.0, 99.5, 100.5, 125_000.0)
    sample_sig = Signal(SignalAction.BUY, "example crossover")
    sample_pos = Position("NVDA", qty=10, avg_cost=100.0)
    print("Bar     :", sample_bar)
    print("Signal  :", sample_sig)
    print("Position:", sample_pos, "unrealized=", sample_pos.unrealized_pnl(102.0))
