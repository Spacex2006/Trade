"""Unit tests for bot.broker.SimulatedBroker (no network)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from bot.broker import SimulatedBroker
from bot.models import SignalAction

TS = datetime(2025, 1, 2, 15, 0, tzinfo=timezone.utc)


def test_buy_and_sell_apply_slippage_and_commission() -> None:
    broker = SimulatedBroker(starting_cash=10_000.0, slippage_bps=10.0, commission_per_trade=2.0)

    buy_fill = broker.buy("NVDA", 10, 100.0, TS, strategy="test", reason="entry")
    assert buy_fill is not None
    # 10 bps on $100 = $0.10/share adverse slippage -> fill at $100.10
    assert buy_fill.side == SignalAction.BUY
    assert buy_fill.fill_price == pytest.approx(100.10)
    assert buy_fill.slippage_cost == pytest.approx(1.00)
    assert buy_fill.commission == pytest.approx(2.00)
    assert broker.cash == pytest.approx(10_000.0 - 1_001.0 - 2.0)
    assert broker.position_qty("NVDA") == 10

    # Mark at $110 -> unrealized P&L = (110 - 100.10) * 10 = 99.00
    assert broker.unrealized_pnl({"NVDA": 110.0}) == pytest.approx(99.0)
    assert broker.equity({"NVDA": 110.0}) == pytest.approx(broker.cash + 1_100.0)

    sell_fill = broker.sell("NVDA", 10, 110.0, TS, strategy="test", reason="exit")
    assert sell_fill is not None
    # 10 bps on $110 = $0.11/share adverse slippage -> fill at $109.89
    assert sell_fill.side == SignalAction.SELL
    assert sell_fill.fill_price == pytest.approx(109.89)
    assert sell_fill.slippage_cost == pytest.approx(1.10)
    expected_realized = (109.89 - 100.10) * 10 - 2.0
    assert sell_fill.realized_pnl == pytest.approx(expected_realized)
    assert broker.realized_pnl == pytest.approx(expected_realized)
    assert broker.position_qty("NVDA") == 0
    assert broker.unrealized_pnl({"NVDA": 110.0}) == pytest.approx(0.0)


def test_buy_rejected_when_exceeding_cash() -> None:
    broker = SimulatedBroker(starting_cash=500.0, slippage_bps=5.0, commission_per_trade=0.0)
    fill = broker.buy("NVDA", 10, 100.0, TS)
    assert fill is None
    assert broker.cash == pytest.approx(500.0)
    assert broker.position_qty("NVDA") == 0
    assert len(broker.fills) == 0


def test_long_only_rejects_short_sales() -> None:
    broker = SimulatedBroker(starting_cash=10_000.0, slippage_bps=0.0, commission_per_trade=0.0)
    assert broker.sell("NVDA", 5, 100.0, TS) is None
    assert broker.buy("NVDA", 4, 100.0, TS) is not None
    assert broker.sell("NVDA", 5, 100.0, TS) is None
    assert broker.position_qty("NVDA") == 4


def test_weighted_average_cost_and_partial_sell_pnl() -> None:
    broker = SimulatedBroker(starting_cash=10_000.0, slippage_bps=0.0, commission_per_trade=0.0)
    assert broker.buy("NVDA", 10, 100.0, TS) is not None
    assert broker.buy("NVDA", 10, 120.0, TS) is not None
    assert broker.positions["NVDA"].avg_cost == pytest.approx(110.0)

    sell_fill = broker.sell("NVDA", 5, 130.0, TS)
    assert sell_fill is not None
    assert sell_fill.realized_pnl == pytest.approx(100.0)
    assert broker.position_qty("NVDA") == 15
    assert broker.unrealized_pnl({"NVDA": 130.0}) == pytest.approx(300.0)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
