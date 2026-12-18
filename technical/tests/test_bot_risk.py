"""Unit tests for bot.risk.RiskManager (no network)."""

from __future__ import annotations

from pathlib import Path

import pytest

from bot.models import SignalAction
from bot.risk import RiskManager


def test_position_cap_caps_and_blocks_buys(tmp_path: Path) -> None:
    rm = RiskManager(
        max_position_usd=1_000.0,
        max_daily_loss_usd=500.0,
        stop_file=tmp_path / "STOP",
    )
    rm.reset_day(10_000.0)

    # Empty position, $1,000 cap at $100 -> allows at most 10 shares.
    d1 = rm.check_order(SignalAction.BUY, 15, 100.0, current_position_qty=0, current_equity=10_000.0)
    assert d1.allowed is True
    assert d1.allowed_qty == 10
    assert "max position" in d1.reason.lower()

    # Already holding 10 shares ($1,000) -> blocked completely.
    d2 = rm.check_order(SignalAction.BUY, 1, 100.0, current_position_qty=10, current_equity=10_000.0)
    assert d2.allowed is False
    assert d2.allowed_qty == 0
    assert "max position" in d2.reason.lower()


def test_daily_loss_stop_blocks_new_buys_but_allows_sells(tmp_path: Path) -> None:
    rm = RiskManager(
        max_position_usd=10_000.0,
        max_daily_loss_usd=200.0,
        stop_file=tmp_path / "STOP",
    )
    rm.reset_day(10_000.0)

    # Down exactly $200: not yet "more than" max_daily_loss_usd.
    at_limit = rm.check_order(SignalAction.BUY, 5, 100.0, 0, current_equity=9_800.0)
    assert at_limit.allowed is True

    # Down $201: daily loss stop triggered -> new buys blocked.
    past_limit = rm.check_order(SignalAction.BUY, 5, 100.0, 0, current_equity=9_799.0)
    assert past_limit.allowed is False
    assert "daily loss" in past_limit.reason.lower()

    # Risk-reducing exit sell is still permitted when daily loss stop triggers.
    sell_exit = rm.check_order(SignalAction.SELL, 5, 100.0, current_position_qty=5, current_equity=9_799.0)
    assert sell_exit.allowed is True
    assert sell_exit.allowed_qty == 5


def test_kill_switch_stops_all_orders(tmp_path: Path) -> None:
    stop_path = tmp_path / "STOP"
    rm = RiskManager(
        max_position_usd=10_000.0,
        max_daily_loss_usd=1_000.0,
        stop_file=stop_path,
    )
    rm.reset_day(10_000.0)
    assert rm.kill_switch_active() is False

    stop_path.write_text("stop", encoding="utf-8")
    assert rm.kill_switch_active() is True

    buy_dec = rm.check_order(SignalAction.BUY, 5, 100.0, 0, current_equity=10_000.0)
    sell_dec = rm.check_order(SignalAction.SELL, 5, 100.0, 5, current_equity=10_000.0)
    assert buy_dec.allowed is False and "kill switch" in buy_dec.reason.lower()
    assert sell_dec.allowed is False and "kill switch" in sell_dec.reason.lower()


def test_sell_capped_to_held_position_long_only(tmp_path: Path) -> None:
    rm = RiskManager(stop_file=tmp_path / "STOP")
    rm.reset_day(10_000.0)
    no_pos = rm.check_order(SignalAction.SELL, 5, 100.0, 0, 10_000.0)
    assert no_pos.allowed is False
    capped = rm.check_order(SignalAction.SELL, 10, 100.0, 4, 10_000.0)
    assert capped.allowed_qty == 4
    assert "long-only" in capped.reason.lower()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
