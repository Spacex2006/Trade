"""Unit tests for option-chain normalisation and summary metrics."""

from __future__ import annotations

import math
from datetime import datetime

import pandas as pd

from options.black_scholes import bs_price
from options.chain import normalise_chain_frame
from options.metrics import compute_chain_metrics, iv_rv_premium
from utils.timeutils import UTC


def _synthetic_chain(spot: float, flat_iv: float, r: float = 0.04) -> pd.DataFrame:
    expiry = "2027-01-15"
    now = datetime(2026, 12, 16, 15, 0, tzinfo=UTC)
    t_years = ((datetime(2027, 1, 15, 21, 0, tzinfo=UTC) - now).total_seconds()) / (365.0 * 24.0 * 3600.0)

    strikes = [spot + d for d in range(-30, 35, 5)]
    calls_rows = []
    puts_rows = []
    for k in strikes:
        c_px = bs_price(spot, k, t_years, r, flat_iv, kind="call")
        p_px = bs_price(spot, k, t_years, r, flat_iv, kind="put")
        calls_rows.append(
            {
                "strike": k,
                "bid": max(c_px - 0.05, 0.01),
                "ask": c_px + 0.05,
                "lastPrice": c_px,
                "volume": 100,
                "openInterest": 1000,
                "impliedVolatility": flat_iv,
            }
        )
        puts_rows.append(
            {
                "strike": k,
                "bid": max(p_px - 0.05, 0.01),
                "ask": p_px + 0.05,
                "lastPrice": p_px,
                "volume": 150,
                "openInterest": 2000,
                "impliedVolatility": flat_iv,
            }
        )
    return normalise_chain_frame(pd.DataFrame(calls_rows), pd.DataFrame(puts_rows), expiry, now=now)


def test_metrics_recover_flat_iv_and_pc_ratios() -> None:
    spot = 140.0
    flat_iv = 0.48
    chain = _synthetic_chain(spot=spot, flat_iv=flat_iv)
    metrics = compute_chain_metrics(chain, spot=spot, r=0.04, strikes_each_side=4)

    assert metrics["atm_strike"] == 140.0
    assert math.isclose(metrics["atm_iv"], flat_iv, abs_tol=1e-3)
    assert math.isclose(metrics["yahoo_atm_iv"], flat_iv, abs_tol=1e-6)
    assert math.isclose(metrics["put_call_vol_ratio"], 1.5, abs_tol=1e-9)
    assert math.isclose(metrics["put_call_oi_ratio"], 2.0, abs_tol=1e-9)
    assert len(metrics["greeks_table"]) == 9  # ATM + 4 each side
    assert not metrics["smile"].empty
    assert metrics["expected_move_straddle_usd"] > 0.0


def test_mid_falls_back_to_last_when_quotes_zero() -> None:
    calls = pd.DataFrame(
        [{"strike": 100.0, "bid": 0.0, "ask": 0.0, "lastPrice": 3.5, "volume": 1, "openInterest": 5, "impliedVolatility": 0.4}]
    )
    chain = normalise_chain_frame(calls, pd.DataFrame(), "2027-01-15", now=datetime(2026, 12, 16, 15, 0, tzinfo=UTC))
    assert chain.loc[0, "mid"] == 3.5
    assert bool(chain.loc[0, "mid_from_last"]) is True


def test_iv_rv_premium() -> None:
    res = iv_rv_premium(0.55, 0.40)
    assert math.isclose(res["spread"], 0.15, abs_tol=1e-9)
    assert math.isclose(res["ratio"], 1.375, abs_tol=1e-9)
