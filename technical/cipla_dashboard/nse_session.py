"""NSE trading-session clock and countdown helper (IST = Asia/Kolkata).

The National Stock Exchange (NSE) runs a fixed schedule all year because India
does not observe daylight saving time:
- Pre-open auction: 09:00–09:15 IST (03:30–03:45 UTC) — orders are collected
  and matched at a single equilibrium opening price to dampen overnight gaps.
- Regular session:  09:15–15:30 IST (03:45–10:00 UTC) — continuous trading.
- Closed:           all other hours, plus Saturdays and Sundays.

Limitation: NSE exchange holidays are not modelled here, so the badge may show
``Open`` or ``Pre-open`` on a weekday holiday; the price chart will simply have
no bars for that date.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

from cipla import settings as S
from dashboard import theme as th
from utils.timeutils import now_utc, to_local, to_utc

NSE_PRE_OPEN: time = time(9, 0)
_BADGE_COLORS: dict[str, str] = {
    "Open": th.UP,
    "Pre-open": th.WARN,
    "Closed": th.TEXT_3,
}


def _next_regular_open_ist(ist_now: datetime) -> datetime:
    """Return the next Mon–Fri 09:15 IST regular open strictly after ``ist_now``."""
    for offset in range(8):
        day = (ist_now + timedelta(days=offset)).date()
        if day.weekday() >= 5:
            continue
        candidate = datetime.combine(day, S.NSE_OPEN, tzinfo=S.NSE_TZ)
        if candidate > ist_now:
            return candidate
    raise RuntimeError("No weekday found in the next 8 days")


def _format_duration(delta: timedelta) -> str:
    """Format a non-negative duration as ``Xh YYm`` (minutes rounded down)."""
    total_minutes = max(0, int(delta.total_seconds()) // 60)
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours}h {minutes:02d}m"


def nse_status(ref_utc: datetime | None = None) -> dict[str, str]:
    """Classify the NSE session at ``ref_utc`` with clocks and countdown.

    All internal timestamps are UTC; IST is used strictly for NSE session
    classification and display, alongside the user's local timezone.
    Note: NSE holidays are not modelled (a weekday holiday may display Open
    while the chart shows no new bars).
    """
    utc_dt = to_utc(ref_utc) if ref_utc is not None else now_utc()
    ist_dt = utc_dt.astimezone(S.NSE_TZ)
    loc_dt = to_local(utc_dt)

    if ist_dt.weekday() < 5 and S.NSE_OPEN <= ist_dt.time() < S.NSE_CLOSE:
        session = "Open"
        close_ist = datetime.combine(ist_dt.date(), S.NSE_CLOSE, tzinfo=S.NSE_TZ)
        countdown = f"closes in {_format_duration(close_ist - ist_dt)}"
    elif ist_dt.weekday() < 5 and NSE_PRE_OPEN <= ist_dt.time() < S.NSE_OPEN:
        session = "Pre-open"
        open_ist = datetime.combine(ist_dt.date(), S.NSE_OPEN, tzinfo=S.NSE_TZ)
        countdown = f"opens in {_format_duration(open_ist - ist_dt)}"
    else:
        session = "Closed"
        nxt_open = _next_regular_open_ist(ist_dt)
        countdown = f"opens in {_format_duration(nxt_open - ist_dt)}"

    return {
        "session": session,
        "badge_color": _BADGE_COLORS[session],
        "ist_str": ist_dt.strftime("%H:%M:%S IST"),
        "local_str": loc_dt.strftime("%H:%M:%S %Z"),
        "countdown_str": countdown,
    }


if __name__ == "__main__":
    from utils.timeutils import UTC

    for label, ts in (
        ("Now", None),
        ("Wed 03:35 UTC (pre-open)", datetime(2026, 1, 7, 3, 35, tzinfo=UTC)),
        ("Wed 04:00 UTC (open)", datetime(2026, 1, 7, 4, 0, tzinfo=UTC)),
        ("Wed 10:30 UTC (closed)", datetime(2026, 1, 7, 10, 30, tzinfo=UTC)),
        ("Sat 05:00 UTC (weekend)", datetime(2026, 1, 10, 5, 0, tzinfo=UTC)),
    ):
        print(f"{label:<26} -> {nse_status(ts)}")
