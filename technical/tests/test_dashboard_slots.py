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
