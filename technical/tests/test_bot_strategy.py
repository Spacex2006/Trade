"""Unit tests for bot.strategy (no network)."""

from __future__ import annotations

import pandas as pd
import pytest

from bot.models import SignalAction
from bot.strategy import SmaCrossStrategy, sizing


def _make_frame(closes: list[float]) -> pd.DataFrame:
    idx = pd.date_range("2025-01-02 14:30", periods=len(closes), freq="1min", tz="UTC", name="timestamp")
    return pd.DataFrame(
        {"open": closes, "high": closes, "low": closes, "close": closes, "volume": 1_000.0},
        index=idx,
    )


def test_sma_cross_emits_buy_then_sell_on_synthetic_series() -> None:
    # Flat baseline, steady rally, then sharp drop -> guaranteed BUY then SELL.
    closes = (
        [100.0] * 10
        + [100.0 + i * 1.0 for i in range(1, 11)]
        + [110.0 - i * 2.0 for i in range(1, 11)]
    )
    frame = _make_frame(closes)
    strategy = SmaCrossStrategy(fast=3, slow=6)

    actions = [
        strategy.on_bar(frame.iloc[:i]).action
        for i in range(1, len(frame) + 1)
    ]
    non_hold = [a for a in actions if a != SignalAction.HOLD]
    assert non_hold == [SignalAction.BUY, SignalAction.SELL]
    assert actions.index(SignalAction.BUY) < actions.index(SignalAction.SELL)


def test_sma_cross_holds_during_warmup() -> None:
    frame = _make_frame([100.0] * 5)
    strategy = SmaCrossStrategy(fast=3, slow=6)
    sig = strategy.on_bar(frame)
    assert sig.action == SignalAction.HOLD
    assert "warming up" in sig.reason.lower()


def test_sizing_returns_whole_shares_for_fixed_dollar_slice() -> None:
    # 20% of $10,000 = $2,000 -> at $125/share = 16 shares.
    assert sizing(125.0, max_position_usd=10_000.0, fraction=0.20) == 16
    # Floor division avoids overshooting target dollars.
    assert sizing(150.0, max_position_usd=10_000.0, fraction=0.20) == 13
    assert sizing(0.0, max_position_usd=10_000.0, fraction=0.20) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
