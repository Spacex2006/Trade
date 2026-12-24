"""Tests for the Cipla tracker: settings sanity and hand-checked chart math."""

from __future__ import annotations

import pandas as pd
import pytest

from cipla import settings as S
from cipla.charts import peer_average, relative_strength
from cipla.report import build_sections

IDX = pd.date_range("2026-01-01", periods=3, freq="D", tz="UTC")


def test_universe_is_separate_from_nvda_config() -> None:
    import config

    assert S.CORE == "CIPLA.NS"
    assert not set(S.UNIVERSE) & set(config.UNIVERSE)
    assert all(t in S.TICKER_ROLES and t in S.DISPLAY for t in S.UNIVERSE)


def test_peer_average_rebases_before_averaging() -> None:
    # A ₹1000 stock up 10% and a ₹100 stock down 10%: typical peer is flat.
    closes = pd.DataFrame({"A": [1000.0, 1050.0, 1100.0], "B": [100.0, 95.0, 90.0]}, index=IDX)
    avg = peer_average(closes, ["A", "B", "MISSING"])
    assert avg.tolist() == pytest.approx([100.0, 100.0, 100.0])


def test_relative_strength_by_hand() -> None:
    # Cipla -5%, index -10%  ->  95 / 90 * 100 = 105.56
    asset = pd.Series([100.0, 95.0, 95.0], index=IDX)
    index = pd.Series([200.0, 180.0, 190.0], index=IDX)
    rs = relative_strength(asset, index)
    assert rs.iloc[0] == pytest.approx(100.0)
    assert rs.iloc[1] == pytest.approx(95 / 90 * 100)
    assert rs.iloc[2] == pytest.approx(95 / 95 * 100)


def test_report_sections_skip_missing_data_instead_of_inventing_it() -> None:
    assert build_sections({}) == []


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
