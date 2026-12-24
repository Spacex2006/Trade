"""Offline unit tests for the Cipla (NSE) live dashboard package.

No network access is used: fake daily/intraday frames verify the IST date
alignment, percentage change math, Angel live override, pharma headline
tagging, Plotly figure generation, and offline Dash app construction.
"""

from __future__ import annotations


from datetime import datetime, timezone

import pandas as pd
import plotly.graph_objects as go
import pytest

from cipla_dashboard.app import create_app
from cipla_dashboard.data import snapshot_from
from cipla_dashboard.news import tag_pharma
from cipla_dashboard.figures import make_price_chart
from cipla_dashboard.nse_session import nse_status
from utils.timeutils import UTC


def test_nse_status_open() -> None:
    st = nse_status(datetime(2026, 1, 7, 4, 0, tzinfo=UTC))  # Wed 09:30 IST
    assert st["session"] == "Open"
    assert st["ist_str"] == "09:30:00 IST"
    assert st["countdown_str"] == "closes in 6h 00m"


def test_nse_status_pre_open() -> None:
    st = nse_status(datetime(2026, 1, 7, 3, 35, tzinfo=UTC))  # Wed 09:05 IST
    assert st["session"] == "Pre-open"
    assert st["ist_str"] == "09:05:00 IST"
    assert st["countdown_str"] == "opens in 0h 10m"


def test_nse_status_closed_weekday_evening() -> None:
    st = nse_status(datetime(2026, 1, 7, 10, 30, tzinfo=UTC))  # Wed 16:00 IST
    assert st["session"] == "Closed"
    assert "opens in" in st["countdown_str"]
    assert st["countdown_str"] == "opens in 17h 15m"


def test_nse_status_saturday_counts_to_monday_open() -> None:
    # Sat 2026-01-10 03:45 UTC = Sat 09:15 IST -> Mon 2026-01-12 09:15 IST = 48h 00m
    st = nse_status(datetime(2026, 1, 10, 3, 45, tzinfo=UTC))
    assert st["session"] == "Closed"
    assert st["countdown_str"] == "opens in 48h 00m"


DURING = datetime(2026, 1, 7, 4, 2, tzinfo=timezone.utc)  # 09:32 IST, market open


def test_snapshot_from_change_pct_and_angel_override() -> None:
    # Yahoo stamps NSE daily bars at midnight IST = 18:30 UTC the previous day.
    # 2026-01-05 18:30 UTC -> 2026-01-06 00:00 IST (prev close = 1000.0)
    # 2026-01-06 18:30 UTC -> 2026-01-07 00:00 IST (today's partial daily bar)
    daily_idx = pd.DatetimeIndex(
        ["2026-01-05 18:30:00+00:00", "2026-01-06 18:30:00+00:00"], tz="UTC"
    )
    cipla_daily = pd.DataFrame(
        {"open": [990.0, 1005.0], "high": [1010.0, 1030.0], "low": [985.0, 1000.0],
         "close": [1000.0, 1020.0], "volume": [100_000.0, 50_000.0]},
        index=daily_idx,
    )
    sun_daily = cipla_daily.copy()
    sun_daily["close"] = [2000.0, 2020.0]

    intra_idx = pd.DatetimeIndex(["2026-01-07 04:00:00+00:00", "2026-01-07 04:01:00+00:00"], tz="UTC")
    cipla_intra = pd.DataFrame(
        {"open": [1015.0, 1020.0], "high": [1025.0, 1035.0], "low": [1010.0, 1018.0],
         "close": [1020.0, 1030.0], "volume": [1000.0, 1500.0]},
        index=intra_idx,
    )

    # Without live quote: Cipla uses Yahoo 1m close 1030 vs prev_close 1000 -> +3.00%
    snap_y = snapshot_from({"CIPLA.NS": cipla_daily, "SUNPHARMA.NS": sun_daily}, {"CIPLA.NS": cipla_intra}, {}, now=DURING)
    c_y = snap_y.loc[snap_y["ticker"] == "CIPLA.NS"].iloc[0]
    assert c_y["prev_close"] == pytest.approx(1000.0)
    assert c_y["last_price"] == pytest.approx(1030.0)
    assert c_y["change_pct"] == pytest.approx(3.0)
    assert c_y["source"] == "Yahoo"

    # With Angel live quote: overrides last_price to 1050 -> +5.00%, source = "Angel"
    snap_a = snapshot_from(
        {"CIPLA.NS": cipla_daily, "SUNPHARMA.NS": sun_daily},
        {"CIPLA.NS": cipla_intra},
        {"CIPLA.NS": 1050.0},
        now=DURING,
    )
    c_a = snap_a.loc[snap_a["ticker"] == "CIPLA.NS"].iloc[0]
    s_a = snap_a.loc[snap_a["ticker"] == "SUNPHARMA.NS"].iloc[0]
    assert c_a["last_price"] == pytest.approx(1050.0)
    assert c_a["change_pct"] == pytest.approx(5.0)
    assert c_a["source"] == "Angel"
    assert s_a["source"] == "Yahoo"
    assert s_a["change_pct"] == pytest.approx(1.0)


def test_after_close_uses_official_close_not_last_trade_or_live() -> None:
    # Official close 1020 (daily bar dated 07 Jan IST) beats last 1m trade 1030
    # and the live quote 1050 once the session is over (16:00 IST).
    idx = pd.DatetimeIndex(["2026-01-05 18:30:00+00:00", "2026-01-06 18:30:00+00:00"], tz="UTC")
    daily = pd.DataFrame({"open": [990.0, 1005.0], "high": [1010.0, 1030.0], "low": [985.0, 1000.0],
                          "close": [1000.0, 1020.0], "volume": [1e5, 5e4]}, index=idx)
    intra = pd.DataFrame({"open": [1020.0], "high": [1035.0], "low": [1018.0], "close": [1030.0],
                          "volume": [1500.0]}, index=pd.DatetimeIndex(["2026-01-07 09:59:00+00:00"], tz="UTC"))
    after = datetime(2026, 1, 7, 10, 30, tzinfo=timezone.utc)
    row = snapshot_from({"CIPLA.NS": daily}, {"CIPLA.NS": intra}, {"CIPLA.NS": 1050.0}, now=after).iloc[0]
    assert row["last_price"] == pytest.approx(1020.0)
    assert row["change_pct"] == pytest.approx(2.0)
    assert row["source"] == "Yahoo close"


def test_tag_pharma_usfda() -> None:
    tags = tag_pharma("USFDA issues warning letter to Cipla plant")
    assert "us_fda" in tags


def test_make_price_chart_returns_figure() -> None:
    idx = pd.date_range("2026-01-07 03:45", periods=4, freq="1min", tz="UTC")
    df = pd.DataFrame(
        {"open": [1500.0, 1502.0, 1501.0, 1505.0], "high": [1503.0, 1504.0, 1506.0, 1507.0],
         "low": [1499.0, 1500.0, 1500.0, 1503.0], "close": [1502.0, 1501.0, 1505.0, 1504.0],
         "volume": [1000.0, 1500.0, 900.0, 1200.0]},
        index=idx,
    )
    fig = make_price_chart(df, "CIPLA.NS", "1D", "candle", prev_close=1498.0)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) >= 3  # candlestick + VWAP + volume
    assert "Cipla" in fig.layout.title.text
    assert "\u20b9" in fig.layout.title.text


def test_create_app_builds_offline() -> None:
    app = create_app()
    assert app.title == "Cipla Market Desk"
    assert app.layout is not None


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))


def test_delivery_summary_uses_prior_days_as_normal() -> None:
    from cipla_dashboard.delivery import summarise

    def day(d: int, vol: float, dp: float) -> pd.DataFrame:
        return pd.DataFrame({"symbol": ["CIPLA"], "date": [pd.Timestamp(2026, 12, d)], "prev_close": [100.0],
                             "open": [100.0], "close": [101.0], "volume": [vol], "turnover_cr": [10.0],
                             "deliv_pct": [dp]})
    out = summarise([day(23, 300.0, 40.0)] + [day(22 - i, 100.0, 60.0) for i in range(12)])
    assert out["vol_ratio"] == pytest.approx(3.0)
    assert out["deliv_pct"] == pytest.approx(40.0) and out["avg_deliv_pct_20d"] == pytest.approx(60.0)
