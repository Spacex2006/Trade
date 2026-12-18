"""Quantitative return, indicator and correlation analytics."""

from analytics.correlation import beta, correlation_matrix, rolling_correlation
from analytics.indicators import (
    bollinger_bands,
    ema,
    macd,
    rate_of_change,
    rolling_zscore,
    rsi,
    sma,
)
from analytics.returns import (
    drawdown,
    log_returns,
    max_drawdown,
    parkinson_volatility,
    rolling_volatility,
    simple_returns,
    summary_stats,
)

__all__ = [
    "simple_returns",
    "log_returns",
    "rolling_volatility",
    "parkinson_volatility",
    "drawdown",
    "max_drawdown",
    "summary_stats",
    "sma",
    "ema",
    "rsi",
    "macd",
    "rate_of_change",
    "rolling_zscore",
    "bollinger_bands",
    "correlation_matrix",
    "rolling_correlation",
    "beta",
]
