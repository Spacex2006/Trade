"""Unit tests for Black-Scholes pricing, Greeks, IV solver, and parity."""

from __future__ import annotations

import math

import pytest

from options.black_scholes import (
    bs_price,
    greeks,
    implied_volatility,
    put_call_parity_gap,
)


def test_textbook_hull_prices() -> None:
    """Hull textbook example: S=42, K=40, r=0.10, sigma=0.20, T=0.5."""
    call = bs_price(S=42.0, K=40.0, T=0.5, r=0.10, sigma=0.20, kind="call")
    put = bs_price(S=42.0, K=40.0, T=0.5, r=0.10, sigma=0.20, kind="put")
    assert round(call, 2) == 4.76
    assert round(put, 2) == 0.81


def test_put_call_parity_gap_is_zero() -> None:
    S, K, T, r, q, sigma = 140.0, 145.0, 0.25, 0.04, 0.01, 0.45
    call = bs_price(S, K, T, r, sigma, kind="call", q=q)
    put = bs_price(S, K, T, r, sigma, kind="put", q=q)
    gap = put_call_parity_gap(call, put, S, K, T, r, q=q)
    assert abs(gap) < 1e-10


def test_implied_vol_round_trip() -> None:
    S, K, T, r, q = 135.0, 140.0, 30 / 365.0, 0.04, 0.005
    for sigma in (0.15, 0.45, 0.90):
        for kind in ("call", "put"):
            price = bs_price(S, K, T, r, sigma, kind=kind, q=q)
            iv = implied_volatility(price, S, K, T, r, kind=kind, q=q)
            assert math.isclose(iv, sigma, rel_tol=1e-5, abs_tol=1e-5)


def test_implied_vol_out_of_bounds_returns_nan() -> None:
    assert math.isnan(implied_volatility(0.01, 100.0, 80.0, 0.5, 0.05, kind="call"))
    assert math.isnan(implied_volatility(150.0, 100.0, 80.0, 0.5, 0.05, kind="call"))
    assert math.isnan(implied_volatility(5.0, 100.0, 100.0, 0.0, 0.05, kind="call"))


def test_greeks_identities_and_vega_finite_diff() -> None:
    S, K, T, r, sigma = 120.0, 125.0, 0.3, 0.04, 0.50
    gc = greeks(S, K, T, r, sigma, kind="call", q=0.0)
    gp = greeks(S, K, T, r, sigma, kind="put", q=0.0)

    assert 0.0 < gc["delta"] < 1.0
    assert math.isclose(gp["delta"], gc["delta"] - 1.0, abs_tol=1e-12)
    assert math.isclose(gc["gamma"], gp["gamma"], abs_tol=1e-12)
    assert math.isclose(gc["vega"], gp["vega"], abs_tol=1e-12)

    # Finite-difference check: vega is reported per +0.01 (+1 vol point).
    bump = 1e-4
    p_up = bs_price(S, K, T, r, sigma + bump, kind="call")
    p_dn = bs_price(S, K, T, r, sigma - bump, kind="call")
    fd_vega = (p_up - p_dn) / (2.0 * bump) * 0.01
    assert math.isclose(gc["vega"], fd_vega, rel_tol=1e-4)


def test_t_zero_returns_intrinsic() -> None:
    assert bs_price(105.0, 100.0, 0.0, 0.04, 0.3, kind="call") == pytest.approx(5.0)
    assert bs_price(105.0, 100.0, -0.1, 0.04, 0.3, kind="put") == pytest.approx(0.0)
    assert greeks(105.0, 100.0, 0.0, 0.04, 0.3, kind="call")["delta"] == pytest.approx(1.0)
