"""Offline unit tests for technical/bigmoney (no network requests)."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from bigmoney import app as bm_app
from bigmoney import figures, nse_files, signals


def _make_day(day_offset: int, rows: list[tuple[str, float, float, float, float, float]]) -> pd.DataFrame:
    """Helper: (symbol, close, prev_close, volume, turnover_cr, deliv_pct)."""
    dt = datetime(2026, 12, 23, tzinfo=timezone.utc) - timedelta(days=day_offset)
    return pd.DataFrame([
        {
            "symbol": sym, "date": dt, "prev_close": pc, "open": pc, "high": c,
            "low": pc, "close": c, "volume": vol, "turnover_cr": to_cr,
            "trades": 100.0, "deliv_qty": vol * (dp / 100.0) if math.isfinite(dp) else float("nan"),
            "deliv_pct": dp,
        }
        for sym, c, pc, vol, to_cr, dp in rows
    ])


def test_parse_bhavcopy_spaces_eq_filter_and_dash_delivery() -> None:
    sample = (
        "SYMBOL, SERIES, DATE1, PREV_CLOSE, OPEN_PRICE, HIGH_PRICE, LOW_PRICE, "
        "LAST_PRICE, CLOSE_PRICE, AVG_PRICE, TTL_TRD_QNTY, TURNOVER_LACS, "
        "NO_OF_TRADES, DELIV_QTY, DELIV_PER\n"
        " RELIANCE, EQ, 23-Dec-2026, 2500.00, 2510, 2550, 2495, 2540, 2540, "
        "2525, 100000, 2525.00, 4000, 55000, 55.00\n"
        " NEWCO, EQ, 23-Dec-2026, 100.00, 101, 105, 99, 104, 104, "
        "102, 50000, 510.00, 200, -, -\n"
        " BONDX, BE, 23-Dec-2026, 50.00, 50, 51, 49, 50, 50, "
        "50, 1000, 5.00, 10, 500, 50.00\n"
    )
    df = nse_files.parse_bhavcopy(sample)
    assert list(df["symbol"]) == ["RELIANCE", "NEWCO"]
    rel = df.iloc[0]
    assert rel["turnover_cr"] == pytest.approx(25.25)
    assert rel["deliv_pct"] == pytest.approx(55.0)
    assert pd.Timestamp(rel["date"]).tzinfo is not None
    newco = df.iloc[1]
    assert math.isnan(newco["deliv_qty"])
    assert math.isnan(newco["deliv_pct"])


def test_volume_table_ratio_excludes_today_and_min_history() -> None:
    today = _make_day(0, [("AAA", 110.0, 100.0, 300.0, 50.0, 60.0),
                          ("SHORT", 50.0, 50.0, 500.0, 10.0, 40.0)])
    prior = [
        _make_day(i + 1, [("AAA", 100.0, 100.0, 100.0, 20.0, 40.0)]
                  + ([("SHORT", 50.0, 50.0, 100.0, 5.0, 35.0)] if i < 9 else []))
        for i in range(20)
    ]
    tbl = signals.volume_table([today, *prior])
    aaa = tbl[tbl["symbol"] == "AAA"].iloc[0]
    assert aaa["avg_volume_20d"] == pytest.approx(100.0)
    assert aaa["vol_ratio"] == pytest.approx(3.0)
    assert aaa["change_pct"] == pytest.approx(10.0)
    assert aaa["reading"] == signals.READING_HEAVY_BUY

    short = tbl[tbl["symbol"] == "SHORT"].iloc[0]
    assert math.isnan(short["avg_volume_20d"])
    assert math.isnan(short["vol_ratio"])


@pytest.mark.parametrize(
    "row, expected",
    [
        ({"vol_ratio": 2.5, "change_pct": 1.2, "deliv_pct": 55.0}, signals.READING_HEAVY_BUY),
        ({"vol_ratio": 2.5, "change_pct": -1.5, "deliv_pct": 50.0}, signals.READING_HEAVY_SELL),
        ({"vol_ratio": 2.0, "change_pct": 0.2, "deliv_pct": 25.0}, signals.READING_INTRADAY),
        ({"vol_ratio": 2.0, "change_pct": 0.2, "deliv_pct": 40.0}, signals.READING_UNCLEAR),
        ({"vol_ratio": 1.9, "change_pct": 3.0, "deliv_pct": 80.0}, signals.READING_NORMAL),
    ],
)
def test_reading_rules(row: dict[str, float], expected: str) -> None:
    assert signals.reading(row) == expected


def test_parse_deals_value_cr_and_summary() -> None:
    sample = (
        "Date,Symbol,Security Name,Client Name,Buy/Sell,Quantity Traded,"
        "Trade Price / Wght. Avg. Price\n"
        '23-DEC-2026,INFY,Infosys Ltd,Alpha Fund,buy,"1,00,00,000",50.00\n'
        "23-DEC-2026,INFY,Infosys Ltd,Alpha Fund,BUY,5000000,52.00\n"
    )
    deals = nse_files.parse_deals(sample)
    assert deals.iloc[0]["value_cr"] == pytest.approx(50.0)
    assert deals.iloc[0]["side"] == "BUY"
    summary = signals.deals_summary(deals)
    assert len(summary) == 1
    assert summary.iloc[0]["value_cr"] == pytest.approx(76.0)
    assert summary.iloc[0]["qty"] == pytest.approx(15_000_000)


def test_fmt_cr_and_ratio() -> None:
    assert signals.fmt_cr(1234.4) == "₹1,234 Cr"
    assert signals.fmt_cr(123456.2) == "₹1,23,456 Cr"
    assert signals.fmt_cr(12.34) == "₹12.3 Cr"
    assert signals.fmt_cr(-12.34) == "-₹12.3 Cr"
    assert signals.fmt_cr(float("nan")) == "—"
    assert signals.fmt_ratio(3.42) == "3.4×"
    assert signals.fmt_ratio(None) == "—"


def test_create_app_offline_no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*_args, **_kwargs):
        raise AssertionError("network must not be called during create_app()")

    monkeypatch.setattr(nse_files._SESSION, "get", _boom)
    app = bm_app.create_app()
    assert app.title == "Big Money Tracker — NSE"
    assert app.layout is not None


def test_signals_and_figures_smoke() -> None:
    today = _make_day(0, [("AAA", 110.0, 100.0, 300.0, 50.0, 65.0),
                          ("BBB", 95.0, 100.0, 250.0, 30.0, 20.0)])
    prior = [_make_day(i + 1, [("AAA", 100.0, 100.0, 100.0, 20.0, 40.0),
                               ("BBB", 100.0, 100.0, 100.0, 20.0, 35.0)]) for i in range(15)]
    tbl = signals.volume_table([today, *prior])
    shk = signals.volume_shockers(tbl)
    assert len(shk) == 2
    leaders = signals.delivery_leaders(tbl)
    assert list(leaders["symbol"]) == ["AAA"]
    nifty = pd.DataFrame([{"symbol": "AAA", "company": "A Ltd", "industry": "IT"},
                          {"symbol": "BBB", "company": "B Ltd", "industry": "Auto"}])
    flows = signals.sector_flows(tbl, nifty)
    assert list(flows["industry"]) == ["IT", "Auto"]
    facts = signals.headline_facts(tbl, pd.DataFrame(), pd.DataFrame())
    assert facts["breadth"]["advancers"] == 1
    assert facts["breadth"]["decliners"] == 1
    assert len(figures.shockers_bubble(shk).data) == 1
    assert len(figures.sector_bars(flows).data) == 1
    assert len(figures.stock_volume_chart("AAA", [today, *prior]).data) == 3


def test_split_day_is_flagged_not_a_crash() -> None:
    from bigmoney.signals import READING_CORP, volume_table

    def day(d: int, prev: float, open_: float, close: float, vol: float) -> pd.DataFrame:
        return pd.DataFrame({"symbol": ["SPLITCO"], "date": [pd.Timestamp(2026, 12, d)], "prev_close": [prev],
                             "open": [open_], "close": [close], "volume": [vol], "turnover_cr": [10.0],
                             "deliv_pct": [40.0]})
    # 12 normal days at ₹5,000 on 100 shares, then a 1:10 split (₹500, 1,000 shares).
    history = [day(1 + i, 5000.0, 5000.0, 5000.0, 100.0) for i in range(12)]
    row = volume_table([day(20, 5000.0, 500.0, 510.0, 1000.0)] + history[::-1]).iloc[0]
    assert bool(row["corp_action"])
    assert pd.isna(row["vol_ratio"]) and pd.isna(row["change_pct"])
    assert row["reading"] == READING_CORP


def test_companies_only_drops_etfs_and_adds_names() -> None:
    from bigmoney.companies import companies_only, parse_equity_list

    eq = parse_equity_list("SYMBOL,NAME OF COMPANY, SERIES\nCIPLA,Cipla Limited,EQ\n")
    tbl = pd.DataFrame({"symbol": ["CIPLA", "NIFTYBEES"], "vol_ratio": [1.2, 3.0]})
    out = companies_only(tbl, eq)
    assert out["symbol"].tolist() == ["CIPLA"]
    assert out["company"].tolist() == ["Cipla Limited"]


def test_detailed_comment_cipla_like_day() -> None:
    from bigmoney.explain import detailed_comment

    row = {"symbol": "CIPLA", "company": "Cipla Limited", "close": 1564.5, "change_pct": 3.38,
           "volume": 2_414_800, "avg_volume_20d": 2_047_675, "vol_ratio": 1.18, "deliv_pct": 37.5,
           "avg_deliv_pct_20d": 56.7, "turnover_cr": 373.6, "avg_turnover_20d": 304.7}
    sections = dict(detailed_comment(row))
    assert "1.18× normal: about normal" in sections["Volume"]
    assert "19 points lower" in sections["Delivery (who kept the shares)"]
    assert "short-term traders" in sections["Putting it together"]
    assert "not predictions" in sections["Keep in mind"]


def test_watch_rows_pin_cipla_first() -> None:
    from bigmoney.watch import watch_rows

    table = pd.DataFrame({"symbol": ["SUNPHARMA", "CIPLA", "TCS"], "turnover_cr": [500.0, 100.0, 900.0]})
    nifty = pd.DataFrame({"symbol": ["SUNPHARMA", "CIPLA", "TCS"],
                          "industry": ["Healthcare", "Healthcare", "Information Technology"]})
    assert watch_rows({"table": table, "nifty": nifty})["symbol"].tolist() == ["CIPLA", "SUNPHARMA"]
