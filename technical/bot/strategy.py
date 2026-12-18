"""Strategy interface, position-sizing helper and example SMA crossover.

The example :class:`SmaCrossStrategy` is intentionally simple so the study
group can copy it and experiment with their own ideas (RSI, EMA, Bollinger
bands, breakout rules, etc.).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np
import pandas as pd

import config
from analytics.indicators import sma
from bot.models import Signal, SignalAction


def sizing(
    price: float,
    max_position_usd: float = config.RISK.max_position_usd,
    fraction: float = 0.20,
) -> int:
    """Calculate whole shares for a fixed-dollar trade size.

    By default, each buy targets 20% of ``max_position_usd`` (for example,
    $2,000 when the position cap is $10,000). Whole shares are returned via
    floor division so we never accidentally exceed the target dollar slice.
    """
    if price <= 0 or max_position_usd <= 0 or fraction <= 0:
        return 0
    target_dollars = max_position_usd * fraction
    return int(target_dollars // price)


class Strategy(ABC):
    """Contract that every paper-trading strategy must implement."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Short human-readable name shown in logs, output and journals."""

    @abstractmethod
    def on_bar(self, history: pd.DataFrame) -> Signal:
        """Inspect completed bars up to the latest bar and return a Signal.

        ``history`` has a UTC ``DatetimeIndex`` and columns ``open, high, low,
        close, volume``. Only completed past bars are passed in, so strategies
        never peek into the future.
        """


# TEMPLATE: copy this class to write your own strategy.
class SmaCrossStrategy(Strategy):
    """TEMPLATE: copy this class to write your own strategy.

    Simple moving-average crossover on 1-minute closing prices:
      - BUY  when the fast SMA crosses above the slow SMA (upward shift).
      - SELL when the fast SMA crosses below the slow SMA (downward shift).
      - HOLD on all other bars, or while warming up enough history.
    """

    def __init__(self, fast: int = 5, slow: int = 20) -> None:
        if fast < 1 or slow < 2 or fast >= slow:
            raise ValueError("fast must be >= 1 and strictly smaller than slow")
        self.fast = fast
        self.slow = slow

    @property
    def name(self) -> str:
        return f"sma_cross_{self.fast}_{self.slow}"

    def on_bar(self, history: pd.DataFrame) -> Signal:
        if history.empty or "close" not in history.columns:
            return Signal(SignalAction.HOLD, "no price history")

        needed = self.slow + 1
        if len(history) < needed:
            return Signal(
                SignalAction.HOLD,
                f"warming up ({len(history)}/{needed} bars)",
            )

        close = history["close"]
        fast_ma = sma(close, self.fast)
        slow_ma = sma(close, self.slow)

        prev_fast, curr_fast = float(fast_ma.iloc[-2]), float(fast_ma.iloc[-1])
        prev_slow, curr_slow = float(slow_ma.iloc[-2]), float(slow_ma.iloc[-1])
        if not np.isfinite([prev_fast, curr_fast, prev_slow, curr_slow]).all():
            return Signal(SignalAction.HOLD, "indicators contain NaN")

        if prev_fast <= prev_slow and curr_fast > curr_slow:
            return Signal(
                SignalAction.BUY,
                f"SMA({self.fast}) crossed above SMA({self.slow})",
            )
        if prev_fast >= prev_slow and curr_fast < curr_slow:
            return Signal(
                SignalAction.SELL,
                f"SMA({self.fast}) crossed below SMA({self.slow})",
            )
        return Signal(SignalAction.HOLD, "no crossover")


if __name__ == "__main__":
    idx = pd.date_range("2025-01-02 14:30", periods=30, freq="1min", tz="UTC", name="timestamp")
    closes = [100.0] * 10 + [100.0 + i * 0.5 for i in range(1, 11)] + [
        105.0 - i * 0.8 for i in range(1, 11)
    ]
    frame = pd.DataFrame(
        {"open": closes, "high": closes, "low": closes, "close": closes, "volume": 1_000.0},
        index=idx,
    )
    strat = SmaCrossStrategy(fast=3, slow=6)
    print(f"Strategy: {strat.name} | 20% slice at $100 = {sizing(100.0)} shares")
    for i in range(1, len(frame) + 1):
        sig = strat.on_bar(frame.iloc[:i])
        if sig.action != SignalAction.HOLD:
            print(f"Bar {i:2d} ({frame.index[i - 1]:%H:%M} UTC): {sig.action.value} — {sig.reason}")
