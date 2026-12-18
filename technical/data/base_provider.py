"""Abstract market-data interface for price history and live quotes.

Defining this contract separates *where* prices come from from *how* they are
analysed. Today the project uses Yahoo Finance, which is free and needs no API
key. Later, another exchange feed or brokerage API can be plugged in by
implementing :class:`PriceProvider` without changing a single line of the
analytics or reporting code.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd

PRICE_COLUMNS: tuple[str, ...] = ("open", "high", "low", "close", "volume")


def empty_price_frame() -> pd.DataFrame:
    """Return an empty OHLCV frame matching the standard UTC schema."""
    empty_index = pd.DatetimeIndex([], tz="UTC", name="timestamp")
    return pd.DataFrame(
        {col: pd.Series(dtype="float64") for col in PRICE_COLUMNS},
        index=empty_index,
    )


class PriceProvider(ABC):
    """Contract that every market-data provider must implement.

    All returned DataFrames share one schema so downstream indicators, returns
    and charts never need provider-specific branches:
      - Index: timezone-aware UTC ``DatetimeIndex`` named ``"timestamp"``
      - Columns: lowercase ``open, high, low, close, volume``
      - Adjustment: split- and dividend-adjusted OHLC prices

    Why adjust for splits and dividends? Without adjustment, a 10-for-1 stock
    split looks like a 90% crash and a dividend looks like a sudden drop,
    corrupting every return, volatility and indicator calculation.
    """

    @abstractmethod
    def get_history(
        self,
        ticker: str,
        period: str = "5y",
        interval: str = "1d",
    ) -> pd.DataFrame:
        """Fetch adjusted historical OHLCV bars for ``ticker``."""

    @abstractmethod
    def get_intraday(
        self,
        ticker: str,
        interval: str = "1m",
        period: str = "1d",
        prepost: bool = False,
    ) -> pd.DataFrame:
        """Fetch recent intraday OHLCV bars including the latest bars."""

    @abstractmethod
    def get_latest_price(self, ticker: str) -> float | None:
        """Return the latest traded price for ``ticker``, or ``None``."""


if __name__ == "__main__":
    print("PriceProvider abstract methods:", sorted(PriceProvider.__abstractmethods__))
    empty = empty_price_frame()
    print("Standard schema columns       :", list(empty.columns))
    print("Standard index name / tz      :", empty.index.name, "/", empty.index.tz)
    try:
        PriceProvider()  # type: ignore[abstract]
    except TypeError as exc:
        print("Direct instantiation blocked  :", exc)
