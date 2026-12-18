"""Simulated in-memory paper-trading broker (no real money, no brokerage link).

This class tracks fake cash, long-only share positions, average entry cost,
realised P&L and simulated fills entirely inside this Python process.

Why charge slippage?
In a real market, orders do not fill at the last printed bar close: buys tend
to cross the bid-ask spread and fill slightly higher, while sells fill slightly
lower. Charging ``config.SLIPPAGE_BPS`` per side forces a strategy to overcome
that friction instead of looking profitable on paper while losing money live.

Why are paper fills still optimistic?
A real exchange can reject orders, fill only part of your size, move the price
against large orders, or suffer delays and outages. Our simulated fills assume
instant, complete execution at the slipped price, so treat results as an upper
bound on what a live strategy could achieve.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone

import config
from bot.models import Fill, Position, SignalAction
from utils.logging_setup import get_logger

log = get_logger(__name__)


class SimulatedBroker:
    """Simulated long-only broker account living only in memory.

    No real money is used and no connection to any brokerage is ever made.
    """

    def __init__(
        self,
        starting_cash: float = config.RISK.starting_cash_usd,
        slippage_bps: float = config.SLIPPAGE_BPS,
        commission_per_trade: float = config.COMMISSION_PER_TRADE_USD,
    ) -> None:
        if starting_cash < 0:
            raise ValueError("starting_cash must be non-negative")
        if slippage_bps < 0:
            raise ValueError("slippage_bps must be non-negative")
        if commission_per_trade < 0:
            raise ValueError("commission_per_trade must be non-negative")
        self.starting_cash: float = float(starting_cash)
        self.cash: float = float(starting_cash)
        self.slippage_bps: float = float(slippage_bps)
        self.commission_per_trade: float = float(commission_per_trade)
        self.positions: dict[str, Position] = {}
        self.realized_pnl: float = 0.0
        self.fills: list[Fill] = []

    def _slippage_per_share(self, price: float) -> float:
        """Convert basis-point slippage into dollars per share."""
        return price * (self.slippage_bps / 10_000.0)

    def position_qty(self, ticker: str) -> int:
        """Current share count held for ``ticker`` (0 if flat)."""
        pos = self.positions.get(ticker)
        return pos.qty if pos else 0

    def position_value(self, ticker: str, price: float) -> float:
        """Dollar market value of ``ticker`` at ``price``."""
        return self.position_qty(ticker) * price

    def unrealized_pnl(self, prices: Mapping[str, float]) -> float:
        """Total open profit or loss across all held positions."""
        total = 0.0
        for ticker, pos in self.positions.items():
            if pos.qty == 0:
                continue
            price = prices.get(ticker)
            if price is None:
                log.warning("Missing price for %s; using avg_cost for unrealized P&L", ticker)
                price = pos.avg_cost
            total += pos.unrealized_pnl(price)
        return total

    def equity(self, prices: Mapping[str, float]) -> float:
        """Total simulated account value: cash plus open positions at market."""
        market_val = 0.0
        for ticker, pos in self.positions.items():
            if pos.qty == 0:
                continue
            price = prices.get(ticker)
            if price is None:
                log.warning("Missing price for %s; using avg_cost for equity", ticker)
                price = pos.avg_cost
            market_val += pos.market_value(price)
        return self.cash + market_val

    def buy(
        self,
        ticker: str,
        qty: int,
        price: float,
        ts: datetime,
        strategy: str = "",
        reason: str = "",
        prices: Mapping[str, float] | None = None,
    ) -> Fill | None:
        """Simulate a long BUY order with adverse slippage and commission."""
        if qty <= 0 or price <= 0:
            log.warning("Rejected BUY %s qty=%s price=%s: must be positive", ticker, qty, price)
            return None

        slip = self._slippage_per_share(price)
        # Buys pay slightly above the quoted price (adverse slippage).
        fill_price = price + slip
        slippage_cost = slip * qty
        commission = self.commission_per_trade
        total_cost = fill_price * qty + commission

        if total_cost > self.cash:
            log.warning(
                "Rejected BUY %s x%d at %.2f: cost %.2f exceeds cash %.2f",
                ticker, qty, fill_price, total_cost, self.cash,
            )
            return None

        self.cash -= total_cost
        pos = self.positions.get(ticker)
        if pos is None or pos.qty == 0:
            self.positions[ticker] = Position(ticker=ticker, qty=qty, avg_cost=fill_price)
        else:
            new_qty = pos.qty + qty
            # Weighted-average cost across existing and newly bought shares.
            pos.avg_cost = ((pos.avg_cost * pos.qty) + (fill_price * qty)) / new_qty
            pos.qty = new_qty

        mark_prices = dict(prices or {})
        mark_prices[ticker] = price
        fill = Fill(
            timestamp=ts,
            ticker=ticker,
            side=SignalAction.BUY,
            qty=qty,
            market_price=price,
            fill_price=fill_price,
            slippage_cost=slippage_cost,
            commission=commission,
            cash_after=self.cash,
            equity_after=self.equity(mark_prices),
            realized_pnl=0.0,
            strategy=strategy,
            reason=reason,
        )
        self.fills.append(fill)
        return fill

    def sell(
        self,
        ticker: str,
        qty: int,
        price: float,
        ts: datetime,
        strategy: str = "",
        reason: str = "",
        prices: Mapping[str, float] | None = None,
    ) -> Fill | None:
        """Simulate a long-only SELL order with adverse slippage and commission."""
        if qty <= 0 or price <= 0:
            log.warning("Rejected SELL %s qty=%s price=%s: must be positive", ticker, qty, price)
            return None

        pos = self.positions.get(ticker)
        if pos is None or qty > pos.qty:
            held = pos.qty if pos else 0
            log.warning(
                "Rejected SELL %s x%d: long-only account holds only %d shares",
                ticker, qty, held,
            )
            return None

        slip = self._slippage_per_share(price)
        # Sells receive slightly below the quoted price (adverse slippage).
        fill_price = price - slip
        slippage_cost = slip * qty
        commission = self.commission_per_trade
        proceeds = fill_price * qty - commission

        trade_pnl = (fill_price - pos.avg_cost) * qty - commission
        self.cash += proceeds
        self.realized_pnl += trade_pnl

        pos.qty -= qty
        if pos.qty == 0:
            del self.positions[ticker]

        mark_prices = dict(prices or {})
        mark_prices[ticker] = price
        fill = Fill(
            timestamp=ts,
            ticker=ticker,
            side=SignalAction.SELL,
            qty=qty,
            market_price=price,
            fill_price=fill_price,
            slippage_cost=slippage_cost,
            commission=commission,
            cash_after=self.cash,
            equity_after=self.equity(mark_prices),
            realized_pnl=trade_pnl,
            strategy=strategy,
            reason=reason,
        )
        self.fills.append(fill)
        return fill


if __name__ == "__main__":
    broker = SimulatedBroker(starting_cash=10_000.0, slippage_bps=5.0, commission_per_trade=1.0)
    now = datetime.now(timezone.utc)
    f1 = broker.buy("NVDA", 10, 100.0, now, strategy="demo", reason="demo entry")
    f2 = broker.sell("NVDA", 10, 105.0, now, strategy="demo", reason="demo exit")
    print("Buy fill :", f1)
    print("Sell fill:", f2)
    print(f"Cash: ${broker.cash:,.2f} | Realized P&L: ${broker.realized_pnl:,.2f}")
