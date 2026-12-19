"""Compare-chart colour slots: a ticker keeps its colour while it stays selected."""

from __future__ import annotations

from dashboard.callbacks_peers import assign_slots, limit_selection


def test_nvda_always_slot_zero_and_others_stable() -> None:
    first = assign_slots({}, ["NVDA", "TSM", "AMD"])
    assert first == {"NVDA": 0, "TSM": 1, "AMD": 2}
    # Removing TSM must not repaint AMD; a new ticker takes the freed slot.
    second = assign_slots(first, ["NVDA", "AMD", "MU"])
    assert second["AMD"] == 2 and second["MU"] == 1


def test_limit_selection_caps_new_ticks() -> None:
    prev = {"NVDA": 0, "TSM": 1, "AMD": 2, "MU": 3, "QQQ": 4}
    chosen = limit_selection(prev, ["NVDA", "TSM", "AMD", "MU", "QQQ", "SPY"])
    assert chosen == ["NVDA", "TSM", "AMD", "MU", "QQQ"]
    # Without NVDA there are still only 4 non-NVDA colours available.
    assert len(limit_selection({}, ["TSM", "AMD", "MU", "QQQ", "SPY"])) == 4


def test_et_naive_keeps_daily_bars_on_their_trading_date() -> None:
    """Monday's daily bar must stay on Monday, not slip into the weekend gap."""
    import pandas as pd

    from dashboard.figures_price import et_naive

    daily = pd.DatetimeIndex(["2026-12-11", "2026-12-14"], tz="UTC")  # Fri, Mon
    assert [d.strftime("%a %H:%M") for d in et_naive(daily)] == ["Fri 00:00", "Mon 00:00"]
    intraday = pd.DatetimeIndex(["2026-12-14 14:30"], tz="UTC")
    assert et_naive(intraday)[0].strftime("%H:%M") == "09:30"
