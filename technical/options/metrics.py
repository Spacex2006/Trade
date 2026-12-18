"""Summary metrics derived from a normalised option chain and spot price.

These metrics translate raw option quotes into intuition students can read:
  - Put/Call ratios (volume & OI): quick gauge of hedging vs bullish flow.
  - ATM implied volatility: the market's forecast of annualised volatility
    between now and expiry (compared to Yahoo's reported IV and realised vol).
  - Expected move: price of the ATM straddle (call + put), cross-checked with
    the rule-of-thumb ``S * IV * sqrt(T)``.
  - Volatility smile: why out-of-the-money puts often trade at higher IV than
    at-the-money options ("skew" = crash-protection demand).
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

import config
from options.black_scholes import greeks, implied_volatility


def _safe_ratio(numerator: float, denominator: float) -> float:
    if denominator <= 0.0 or not math.isfinite(numerator):
        return float("nan")
    return float(numerator / denominator)


def _mean_valid(*values: float) -> float:
    good = [v for v in values if v is not None and math.isfinite(v)]
    return float(np.mean(good)) if good else float("nan")


def iv_rv_premium(implied_vol: float, realised_vol: float) -> dict[str, float]:
    """Compare forward-looking implied vol against backward-looking realised vol.

    Options usually trade with a positive volatility risk premium (IV > RV):
    option sellers charge extra for absorbing sudden crash or earnings risk.
    """
    if not (math.isfinite(implied_vol) and math.isfinite(realised_vol)):
        return {"iv": implied_vol, "rv": realised_vol, "spread": float("nan"), "ratio": float("nan")}
    ratio = implied_vol / realised_vol if realised_vol > 0.0 else float("nan")
    return {
        "iv": float(implied_vol),
        "rv": float(realised_vol),
        "spread": float(implied_vol - realised_vol),
        "ratio": float(ratio),
    }


def _build_smile(
    chain: pd.DataFrame,
    spot: float,
    r: float,
    q: float,
) -> pd.DataFrame:
    """Compute our Black-Scholes IV for OTM puts (K <= S) and OTM calls (K >= S).

    Using out-of-the-money options on each wing avoids noisy deep-ITM quotes
    where bid-ask spreads are wide and intrinsic value dominates time value.
    """
    otm_puts = chain[(chain["kind"] == "put") & (chain["strike"] <= spot)]
    otm_calls = chain[(chain["kind"] == "call") & (chain["strike"] >= spot)]
    subset = pd.concat([otm_puts, otm_calls], ignore_index=True)

    rows: list[dict[str, Any]] = []
    for row in subset.itertuples(index=False):
        iv = implied_volatility(float(row.mid), spot, float(row.strike), float(row.T), r, row.kind, q)
        if not math.isfinite(iv):
            continue
        rows.append(
            {
                "strike": float(row.strike),
                "moneyness": float(row.strike) / spot,
                "kind": row.kind,
                "iv": iv,
                "yahoo_iv": float(row.yahoo_iv) if pd.notna(row.yahoo_iv) else float("nan"),
            }
        )
    if not rows:
        return pd.DataFrame(columns=["strike", "moneyness", "kind", "iv", "yahoo_iv"])
    return pd.DataFrame(rows).sort_values(["strike", "kind"]).reset_index(drop=True)


def _build_greeks_table(
    calls: pd.DataFrame,
    puts: pd.DataFrame,
    spot: float,
    atm_strike: float,
    r: float,
    q: float,
    strikes_each_side: int,
) -> pd.DataFrame:
    """Build a near-ATM table with our BS IV and Greeks for calls and puts."""
    all_strikes = sorted(set(calls["strike"]).union(set(puts["strike"])))
    if not all_strikes:
        return pd.DataFrame()
    idx = min(range(len(all_strikes)), key=lambda i: abs(all_strikes[i] - atm_strike))
    selected = all_strikes[max(0, idx - strikes_each_side): idx + strikes_each_side + 1]

    c_map = {float(row.strike): row for row in calls.itertuples(index=False)}
    p_map = {float(row.strike): row for row in puts.itertuples(index=False)}

    rows: list[dict[str, Any]] = []
    for strike in selected:
        rec: dict[str, Any] = {"strike": strike}
        for prefix, row, kind in (("call", c_map.get(strike), "call"), ("put", p_map.get(strike), "put")):
            if row is None:
                rec.update({f"{prefix}_{k}": float("nan") for k in ("mid", "iv", "delta", "gamma", "theta", "vega", "vol", "oi")})
                continue
            mid = float(row.mid)
            t_years = float(row.T)
            iv = implied_volatility(mid, spot, strike, t_years, r, kind, q)
            g = greeks(spot, strike, t_years, r, iv, kind, q) if math.isfinite(iv) else {
                k: float("nan") for k in ("delta", "gamma", "theta", "vega", "rho")
            }
            rec.update({
                f"{prefix}_mid": mid,
                f"{prefix}_iv": iv,
                f"{prefix}_delta": g["delta"],
                f"{prefix}_gamma": g["gamma"],
                f"{prefix}_theta": g["theta"],
                f"{prefix}_vega": g["vega"],
                f"{prefix}_vol": float(row.volume),
                f"{prefix}_oi": float(row.open_interest),
            })
        rows.append(rec)
    return pd.DataFrame(rows)


def compute_chain_metrics(
    chain: pd.DataFrame,
    spot: float,
    r: float = config.RISK_FREE_RATE,
    q: float = 0.0,
    strikes_each_side: int = 6,
) -> dict[str, Any]:
    """Compute ATM IV, expected move, put/call ratios, smile, and Greeks table."""
    if chain.empty or not math.isfinite(spot) or spot <= 0.0:
        return {}

    calls = chain[chain["kind"] == "call"].copy()
    puts = chain[chain["kind"] == "put"].copy()
    if calls.empty and puts.empty:
        return {}

    expiry = str(chain["expiry"].iloc[0])
    t_years = float(chain["T"].iloc[0])
    common_strikes = sorted(set(calls["strike"]).intersection(set(puts["strike"])))
    candidate_strikes = common_strikes or sorted(chain["strike"].unique())
    atm_strike = float(min(candidate_strikes, key=lambda k: abs(k - spot)))

    c_atm = calls[calls["strike"] == atm_strike]
    p_atm = puts[puts["strike"] == atm_strike]
    c_mid = float(c_atm["mid"].iloc[0]) if not c_atm.empty else float("nan")
    p_mid = float(p_atm["mid"].iloc[0]) if not p_atm.empty else float("nan")

    # Yahoo option quotes lag the live stock price by ~15 minutes. Pricing
    # them against the live price makes calls and puts disagree. Put-call
    # parity (C - P = S - K*e^{-rT}) tells us the stock price the option
    # quotes themselves imply, so we price the options against that.
    live_spot = spot
    implied = c_mid - p_mid + atm_strike * math.exp(-r * t_years)
    if math.isfinite(implied) and abs(implied / live_spot - 1.0) < 0.10:
        spot = implied

    c_iv = implied_volatility(c_mid, spot, atm_strike, t_years, r, "call", q) if math.isfinite(c_mid) else float("nan")
    p_iv = implied_volatility(p_mid, spot, atm_strike, t_years, r, "put", q) if math.isfinite(p_mid) else float("nan")
    atm_iv = _mean_valid(c_iv, p_iv)

    y_c_iv = float(c_atm["yahoo_iv"].iloc[0]) if not c_atm.empty else float("nan")
    y_p_iv = float(p_atm["yahoo_iv"].iloc[0]) if not p_atm.empty else float("nan")
    yahoo_atm_iv = _mean_valid(y_c_iv, y_p_iv)

    straddle = c_mid + p_mid if (math.isfinite(c_mid) and math.isfinite(p_mid)) else float("nan")
    rule_iv_move = spot * atm_iv * math.sqrt(t_years) if math.isfinite(atm_iv) else float("nan")

    return {
        "spot": float(live_spot),
        "pricing_spot": float(spot),  # parity-implied price used for IV/Greeks
        "expiry": expiry,
        "T": t_years,
        "atm_strike": atm_strike,
        "atm_call_mid": c_mid,
        "atm_put_mid": p_mid,
        "atm_call_iv": c_iv,
        "atm_put_iv": p_iv,
        "atm_iv": atm_iv,
        "yahoo_atm_iv": yahoo_atm_iv,
        "expected_move_straddle_usd": straddle,
        "expected_move_straddle_pct": straddle / live_spot if math.isfinite(straddle) else float("nan"),
        "expected_move_iv_usd": rule_iv_move,
        "expected_move_iv_pct": rule_iv_move / live_spot if math.isfinite(rule_iv_move) else float("nan"),
        "put_call_vol_ratio": _safe_ratio(float(puts["volume"].sum()), float(calls["volume"].sum())),
        "put_call_oi_ratio": _safe_ratio(float(puts["open_interest"].sum()), float(calls["open_interest"].sum())),
        "smile": _build_smile(chain, spot, r, q),
        "greeks_table": _build_greeks_table(calls, puts, spot, atm_strike, r, q, strikes_each_side),
    }
