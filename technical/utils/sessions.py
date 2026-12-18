"""23/5 US trading sessions: label every timestamp, and find its trade date.

US equities now trade almost around the clock on weekdays (23/5):

    Session       ET wall clock          Notes
    overnight     21:00 - 04:00          exchanges (ATS venues from 20:00)
    pre_market    04:00 - 09:30
    regular       09:30 - 16:00          official open/close, most volume
    after_hours   16:00 - 20:00
    maintenance   20:00 - 21:00 Mon-Thu  exchanges pause; ATS stays open

The week runs Sunday 21:00 ET (20:00 on ATS) to Friday 20:00 ET.

Why we care:
- Overnight candles are thin and have wide spreads. Mixing them into
  volatility or correlation math makes NVDA look noisier than it really is
  during normal trading, so core statistics use `regular` bars only.
- An overnight trade at Sunday 22:00 ET belongs to MONDAY's trade date.
  Getting this wrong shifts news events and daily P&L by one day.

Everything is computed on the ET wall clock, so US daylight-saving changes
are handled by the time-zone database, never by a hard-coded offset.
Limitation: exchange holidays and early closes are not modelled yet; the
Alpaca calendar API will supply them in Phase 6.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

import pandas as pd

import config
from utils.timeutils import ET, UTC, to_et, to_local

PRE_OPEN = time(4, 0)
REGULAR_OPEN = time(9, 30)
REGULAR_CLOSE = time(16, 0)
AFTER_CLOSE = time(20, 0)  # end of after-hours; exchange maintenance starts
EXCHANGE_OVERNIGHT_OPEN = time(21, 0)
ATS_OVERNIGHT_OPEN = time(20, 0)  # ATS (e.g. BOATS) skips the pause

SESSIONS = ("overnight", "pre_market", "regular", "after_hours",
            "maintenance", "closed")
MON, FRI, SAT, SUN = 0, 4, 5, 6


def classify_us_session(ts: datetime, venue: str = "exchange") -> str:
    """Return the session label for a timestamp (start time of a bar).

    venue="exchange" uses Nasdaq / NYSE Arca hours (pause 20:00-21:00 ET);
    venue="ats" uses alternative trading systems, which run overnight from
    20:00 ET with no pause but thinner liquidity.
    """
    if venue not in ("exchange", "ats"):
        raise ValueError("venue must be 'exchange' or 'ats'")
    et = to_et(ts)
    day, t = et.weekday(), et.time()
    night_open = ATS_OVERNIGHT_OPEN if venue == "ats" else EXCHANGE_OVERNIGHT_OPEN

    if day == SAT:
        return "closed"
    if day == SUN:  # the trading week starts Sunday evening
        return "overnight" if t >= night_open else "closed"

    # Monday-Friday daytime: same on every weekday.
    if t < PRE_OPEN:
        # Early Monday hours continue Sunday night's session.
        return "overnight"
    if t < REGULAR_OPEN:
        return "pre_market"
    if t < REGULAR_CLOSE:
        return "regular"
    if t < AFTER_CLOSE:
        return "after_hours"
    if day == FRI:  # the week ends Friday 20:00 ET
        return "closed"
    return "overnight" if t >= night_open else "maintenance"


def trade_date(ts: datetime, venue: str = "exchange") -> date | None:
    """Trade date a timestamp belongs to; None if the market is closed.

    Rule: evening overnight trading (from 20:00/21:00 ET) counts toward the
    NEXT trading day. Sunday night -> Monday, Thursday night -> Friday.
    Early-morning overnight (00:00-04:00 ET) is already on the right date.
    """
    session = classify_us_session(ts, venue)
    if session in ("closed", "maintenance"):
        return None
    et = to_et(ts)
    if session == "overnight" and et.time() >= ATS_OVERNIGHT_OPEN:
        return et.date() + timedelta(days=1)  # Sun->Mon ... Thu->Fri
    return et.date()


def tag_sessions(index: pd.DatetimeIndex, venue: str = "exchange") -> pd.Series:
    """Session label for each bar timestamp in a DataFrame index."""
    if index.tz is None:
        raise ValueError("index must be timezone-aware (store bars in UTC)")
    labels = [classify_us_session(ts.to_pydatetime(), venue) for ts in index]
    return pd.Series(labels, index=index, name="session")


def core_only(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only the sessions used for core statistics (regular by default)."""
    if "session" not in df.columns:
        df = df.assign(session=tag_sessions(pd.DatetimeIndex(df.index)))
    return df[df["session"].isin(config.CORE_STATS_SESSIONS)]


def check_overnight_order(order_type: str, limit_price: float | None,
                          official_close: float,
                          evening_reference: float | None = None,
                          ) -> tuple[bool, str]:
    """Validate an overnight order: limit only, inside the static price band.

    The exchanges build the band from two prices: the official close and
    the last sale at 19:30 ET. The floor is 20% below the LOWER of the two,
    the ceiling 20% above the HIGHER. This stops a fat-finger order from
    trading far from fair value when few buyers and sellers are around.
    (Exchanges also apply small minimum dollar widths for cheap stocks;
    irrelevant for NVDA-sized prices, so not modelled.)
    """
    if order_type.lower() != "limit" or limit_price is None:
        return False, "overnight orders must be limit orders"
    band = config.OVERNIGHT_PRICE_BAND_PCT
    refs = [official_close] + ([evening_reference] if evening_reference else [])
    low, high = min(refs) * (1 - band), max(refs) * (1 + band)
    if not low <= limit_price <= high:
        return False, (f"limit {limit_price:.2f} outside overnight band "
                       f"{low:.2f}-{high:.2f}")
    return True, "ok"


def session_table(day: date) -> list[tuple[str, str, str, str]]:
    """Session windows on one ET date as (name, ET, UTC, local) strings."""
    rows = [("overnight (ATS)", ATS_OVERNIGHT_OPEN, PRE_OPEN),
            ("overnight (exchange)", EXCHANGE_OVERNIGHT_OPEN, PRE_OPEN),
            ("pre_market", PRE_OPEN, REGULAR_OPEN),
            ("regular", REGULAR_OPEN, REGULAR_CLOSE),
            ("after_hours", REGULAR_CLOSE, AFTER_CLOSE),
            ("maintenance (exchange)", AFTER_CLOSE, EXCHANGE_OVERNIGHT_OPEN)]
    out = []
    for name, start, end in rows:
        s_et = datetime.combine(day, start, tzinfo=ET)
        e_et = datetime.combine(day, end, tzinfo=ET)
        if end <= start:  # overnight windows cross midnight
            e_et += timedelta(days=1)
        fmt = lambda a, b: f"{a:%H:%M}-{b:%H:%M}"  # noqa: E731
        out.append((name, fmt(s_et, e_et),
                    fmt(s_et.astimezone(UTC), e_et.astimezone(UTC)),
                    fmt(to_local(s_et), to_local(e_et))))
    return out


if __name__ == "__main__":
    for label, d in (("Winter (EST)", date(2027, 1, 13)),
                     ("Summer (EDT)", date(2027, 7, 14))):
        print(f"\n{label}, sessions starting on {d:%a %Y-%m-%d}")
        print(f"  {'session':<24}{'ET':<14}{'UTC':<14}local")
        for name, et_w, utc_w, loc_w in session_table(d):
            print(f"  {name:<24}{et_w:<14}{utc_w:<14}{loc_w}")

    print("\nExamples (ET time -> session, trade date):")
    for y, m, dd, hh, mm in [(2027, 1, 10, 21, 30), (2027, 1, 11, 2, 0),
                             (2027, 1, 11, 10, 0), (2027, 1, 11, 20, 30),
                             (2027, 1, 15, 19, 59), (2027, 1, 15, 21, 0)]:
        ts = datetime(y, m, dd, hh, mm, tzinfo=ET)
        print(f"  {ts:%a %H:%M} ET -> {classify_us_session(ts):<12} "
              f"trade date {trade_date(ts)}")
    print("\nOvernight order checks (close $100, 19:30 ET sale $104):")
    for kind, px in [("market", None), ("limit", 125.0), ("limit", 124.0)]:
        print(f"  {kind:<6} {px}: {check_overnight_order(kind, px, 100.0, 104.0)}")
