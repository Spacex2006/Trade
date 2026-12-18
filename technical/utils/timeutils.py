"""Time-zone helpers: store everything in UTC, convert only for display.

Why this matters: US markets run on Eastern Time (ET), which switches between
EST (UTC-5) and EDT (UTC-4) for daylight saving. Most other countries change
clocks on different dates or not at all, so the US open moves by an hour in
*your* local time across the year. Hard-coding "the market opens at 7 PM" is a
classic bug. Mixing naive timestamps from different sources is also how
look-ahead bias sneaks into backtests: a news item can look like it arrived
*before* a price bar when it came after.

Rule: every timestamp inside the system is timezone-aware UTC.
Your local zone comes from LOCAL_TIMEZONE in .env (see config.py).
"""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import config

UTC = timezone.utc
ET = ZoneInfo("America/New_York")

REGULAR_OPEN_ET = time(9, 30)
REGULAR_CLOSE_ET = time(16, 0)


def _load_local_tz() -> tzinfo:
    """Local zone from .env, else this computer's zone."""
    if config.LOCAL_TIMEZONE:
        try:
            return ZoneInfo(config.LOCAL_TIMEZONE)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(
                f"LOCAL_TIMEZONE={config.LOCAL_TIMEZONE!r} is not a valid IANA "
                "zone name (examples: Europe/Berlin, America/Chicago)"
            ) from exc
    # Fallback: the OS zone. Note this is a fixed offset, so it will not
    # follow a daylight-saving change; set LOCAL_TIMEZONE to be exact.
    return datetime.now().astimezone().tzinfo or UTC


LOCAL = _load_local_tz()


def now_utc() -> datetime:
    """Current time as an aware UTC datetime."""
    return datetime.now(UTC)


def to_utc(ts: datetime, assume_tz: tzinfo = UTC) -> datetime:
    """Convert to UTC. A naive `ts` is interpreted in `assume_tz`.

    Be explicit about `assume_tz` when a source returns naive times:
    guessing wrong shifts data by hours.
    """
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=assume_tz)
    return ts.astimezone(UTC)


def to_et(ts: datetime) -> datetime:
    """Convert an aware datetime to US Eastern (handles EST/EDT)."""
    return to_utc(ts).astimezone(ET)


def to_local(ts: datetime) -> datetime:
    """Convert an aware datetime to our local time zone."""
    return to_utc(ts).astimezone(LOCAL)


def session_bounds_utc(day: datetime) -> tuple[datetime, datetime]:
    """Regular-session open and close (UTC) for the ET calendar date of `day`."""
    d = to_et(day).date()
    open_et = datetime.combine(d, REGULAR_OPEN_ET, tzinfo=ET)
    close_et = datetime.combine(d, REGULAR_CLOSE_ET, tzinfo=ET)
    return open_et.astimezone(UTC), close_et.astimezone(UTC)


def is_regular_session(ts: datetime) -> bool:
    """True if `ts` falls in 9:30-16:00 ET on a weekday.

    Limitation: ignores exchange holidays and early closes (e.g. the day after
    Thanksgiving). Phase 6 should confirm with Alpaca's market clock API.
    """
    et = to_et(ts)
    if et.weekday() >= 5:  # Saturday=5, Sunday=6
        return False
    return REGULAR_OPEN_ET <= et.time() < REGULAR_CLOSE_ET


def next_regular_open_utc(ts: datetime) -> datetime:
    """Next regular-session open strictly after `ts` (holidays ignored)."""
    day = to_et(ts)
    for _ in range(8):
        open_utc, _ = session_bounds_utc(day)
        if day.weekday() < 5 and open_utc > to_utc(ts):
            return open_utc
        day = day + timedelta(days=1)
    raise RuntimeError("No weekday found in the next 8 days; check the input")


def fmt_all(ts: datetime) -> str:
    """One-line view of a timestamp in UTC, ET and local time."""
    fmt = "%Y-%m-%d %H:%M %Z"
    return (f"UTC {to_utc(ts).strftime(fmt)} | ET {to_et(ts).strftime(fmt)}"
            f" | Local {to_local(ts).strftime(fmt)}")


if __name__ == "__main__":
    now = now_utc()
    print("Local zone    :", LOCAL)
    print("Now           :", fmt_all(now))
    print("Market open?  :", is_regular_session(now))
    nxt = next_regular_open_utc(now)
    print("Next open     :", fmt_all(nxt))
    print(f"Time until    : {nxt - now}")
    # Daylight saving demo: the same 9:30 ET open can land at different
    # local times in winter and summer.
    for label, day in (("January", datetime(2026, 1, 15, tzinfo=UTC)),
                       ("July", datetime(2026, 7, 15, tzinfo=UTC))):
        open_utc, close_utc = session_bounds_utc(day)
        print(f"{label:<8} open/close in local time: "
              f"{to_local(open_utc):%H:%M} - {to_local(close_utc):%H:%M}")
