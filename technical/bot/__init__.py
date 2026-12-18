"""Local paper-trading bot showcase (simulated account, no real money)."""

from bot.broker import SimulatedBroker
from bot.feed import LiveFeed, ReplayFeed
from bot.journal import TradeJournal
from bot.models import Bar, Fill, Order, Position, Signal, SignalAction
from bot.risk import RiskDecision, RiskManager
from bot.runner import PAPER_BANNER, RunSummary, run_bot
from bot.strategy import SmaCrossStrategy, Strategy, sizing

__all__ = [
    "Bar",
    "Fill",
    "LiveFeed",
    "Order",
    "PAPER_BANNER",
    "Position",
    "ReplayFeed",
    "RiskDecision",
    "RiskManager",
    "RunSummary",
    "Signal",
    "SignalAction",
    "SimulatedBroker",
    "SmaCrossStrategy",
    "Strategy",
    "TradeJournal",
    "run_bot",
    "sizing",
]
