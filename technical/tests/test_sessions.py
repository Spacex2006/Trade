"""23/5 session labels and next-day trade-date rule (ET wall clock)."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from utils.sessions import check_overnight_order, classify_us_session, trade_date
from utils.timeutils import ET

# Week of Mon 2027-01-11 (US winter time). Sun = 10th, Fri = 15th.
CASES = [
    ((2027, 1, 9, 12, 0), "exchange", "closed", None),             # Saturday
    ((2027, 1, 10, 20, 30), "exchange", "closed", None),           # Sun before 21:00
    ((2027, 1, 10, 20, 30), "ats", "overnight", date(2027, 1, 11)),
    ((2027, 1, 10, 21, 0), "exchange", "overnight", date(2027, 1, 11)),
    ((2027, 1, 11, 3, 59), "exchange", "overnight", date(2027, 1, 11)),
    ((2027, 1, 11, 4, 0), "exchange", "pre_market", date(2027, 1, 11)),
    ((2027, 1, 11, 9, 30), "exchange", "regular", date(2027, 1, 11)),
    ((2027, 1, 11, 16, 0), "exchange", "after_hours", date(2027, 1, 11)),
    ((2027, 1, 11, 20, 15), "exchange", "maintenance", None),
    ((2027, 1, 11, 20, 15), "ats", "overnight", date(2027, 1, 12)),
    ((2027, 1, 14, 22, 0), "exchange", "overnight", date(2027, 1, 15)),  # Thu night
    ((2027, 1, 15, 19, 59), "exchange", "after_hours", date(2027, 1, 15)),
    ((2027, 1, 15, 21, 0), "exchange", "closed", None),            # Friday night
]


@pytest.mark.parametrize("when, venue, session, tdate", CASES)
def test_session_and_trade_date(when, venue, session, tdate) -> None:
    ts = datetime(*when, tzinfo=ET)
    assert classify_us_session(ts, venue) == session
    assert trade_date(ts, venue) == tdate


def test_dst_is_handled_by_et_clock() -> None:
    # 09:30 ET is 14:30 UTC in winter but 13:30 UTC in summer; both regular.
    assert classify_us_session(datetime(2027, 1, 11, 14, 30, tzinfo=timezone.utc)) == "regular"
    assert classify_us_session(datetime(2027, 7, 12, 13, 30, tzinfo=timezone.utc)) == "regular"
    assert classify_us_session(datetime(2027, 7, 12, 13, 29, tzinfo=timezone.utc)) == "pre_market"


def test_overnight_order_rules() -> None:
    assert check_overnight_order("market", None, 100.0)[0] is False
    assert check_overnight_order("limit", 121.0, 100.0)[0] is False
    assert check_overnight_order("limit", 80.0, 100.0)[0] is True
    # Two references: floor from the lower, ceiling from the higher.
    assert check_overnight_order("limit", 124.0, 100.0, 104.0)[0] is True
    assert check_overnight_order("limit", 79.0, 100.0, 104.0)[0] is False
