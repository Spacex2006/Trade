"""Pre-trade risk guardrails for the paper-trading bot.

Even with fake money, enforcing strict risk rules builds real trading habits:
1. Max position cap prevents betting too much on one ticker.
2. Daily loss stop halts new buys after a bad day so losses do not snowball.
3. File-based kill switch lets you stop the bot immediately by creating a file
   named ``STOP`` inside ``technical/``.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import config
from bot.models import SignalAction

DEFAULT_STOP_FILE: Path = config.TECH_DIR / "STOP"


@dataclass(frozen=True)
class RiskDecision:
    """Result of checking a proposed order against all risk limits."""

    allowed_qty: int
    reason: str = ""

    @property
    def allowed(self) -> bool:
        """True when at least one share is permitted to trade."""
        return self.allowed_qty > 0


class RiskManager:
    """Checks every proposed order before it reaches the simulated broker."""

    def __init__(
        self,
        max_position_usd: float = config.RISK.max_position_usd,
        max_daily_loss_usd: float = config.RISK.max_daily_loss_usd,
        stop_file: Path = DEFAULT_STOP_FILE,
    ) -> None:
        if max_position_usd < 0:
            raise ValueError("max_position_usd must be non-negative")
        if max_daily_loss_usd < 0:
            raise ValueError("max_daily_loss_usd must be non-negative")
        self.max_position_usd: float = float(max_position_usd)
        self.max_daily_loss_usd: float = float(max_daily_loss_usd)
        self.stop_file: Path = Path(stop_file)
        self._day_start_equity: float | None = None

    @property
    def day_start_equity(self) -> float | None:
        """Equity recorded at the start of the trading session."""
        return self._day_start_equity

    def reset_day(self, starting_equity: float) -> None:
        """Record the session's baseline equity for daily loss tracking."""
        self._day_start_equity = float(starting_equity)

    def kill_switch_active(self) -> bool:
        """True when the STOP file exists on disk."""
        return self.stop_file.exists()

    def daily_loss_triggered(self, current_equity: float) -> bool:
        """True when equity is down more than ``max_daily_loss_usd`` today."""
        if self._day_start_equity is None:
            return False
        return (self._day_start_equity - current_equity) > self.max_daily_loss_usd

    def check_order(
        self,
        side: SignalAction,
        desired_qty: int,
        price: float,
        current_position_qty: int,
        current_equity: float,
    ) -> RiskDecision:
        """Return the allowed share count and a reason if capped or blocked."""
        if self.kill_switch_active():
            return RiskDecision(0, f"kill switch active ({self.stop_file.name} exists)")

        if side == SignalAction.HOLD:
            return RiskDecision(0, "hold signal")

        if desired_qty <= 0 or price <= 0:
            return RiskDecision(0, "quantity and price must be positive")

        if side == SignalAction.SELL:
            if current_position_qty <= 0:
                return RiskDecision(0, "long-only: no open position to sell")
            if desired_qty > current_position_qty:
                return RiskDecision(
                    current_position_qty,
                    f"capped from {desired_qty} to {current_position_qty} (long-only)",
                )
            return RiskDecision(desired_qty, "")

        # BUY checks: daily loss stop first, then per-ticker position cap.
        if self.daily_loss_triggered(current_equity):
            loss = (self._day_start_equity or 0.0) - current_equity
            return RiskDecision(
                0,
                f"daily loss stop hit (-${loss:,.2f} exceeds ${self.max_daily_loss_usd:,.2f})",
            )

        current_value = current_position_qty * price
        headroom = self.max_position_usd - current_value
        if headroom < price:
            return RiskDecision(
                0,
                f"max position limit (${self.max_position_usd:,.2f}) reached",
            )

        max_add_qty = int(headroom // price)
        if desired_qty > max_add_qty:
            return RiskDecision(
                max_add_qty,
                f"capped from {desired_qty} to {max_add_qty} by max position limit",
            )
        return RiskDecision(desired_qty, "")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        stop_path = Path(tmp) / "STOP"
        rm = RiskManager(max_position_usd=1_000.0, max_daily_loss_usd=100.0, stop_file=stop_path)
        rm.reset_day(10_000.0)
        print("Normal buy   :", rm.check_order(SignalAction.BUY, 5, 100.0, 0, 10_000.0))
        print("Capped buy   :", rm.check_order(SignalAction.BUY, 15, 100.0, 0, 10_000.0))
        print("Loss stop    :", rm.check_order(SignalAction.BUY, 5, 100.0, 0, 9_850.0))
        stop_path.write_text("halt\n", encoding="utf-8")
        print("Kill switch  :", rm.check_order(SignalAction.BUY, 5, 100.0, 0, 10_000.0))
