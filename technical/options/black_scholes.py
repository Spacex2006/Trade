"""Black-Scholes-Merton pricing, Greeks, implied volatility and parity.

Variables used throughout:
  S     : spot price of the underlying stock ($)
  K     : strike price of the option ($)
  T     : time to expiration in years (e.g. 30 calendar days = 30 / 365)
  r     : annualised continuously compounded risk-free rate (e.g. 0.04)
  sigma : annualised volatility of log returns (e.g. 0.50 for 50%)
  q     : annualised continuous dividend yield (0.0 if negligible)
  kind  : "call" (right to buy at K) or "put" (right to sell at K)

Intuition behind the Greeks:
  delta : sensitivity to a $1 rise in S (roughly hedge ratio / finish-ITM prob).
  gamma : rate of change of delta per $1 move in S (curvature / convexity).
  theta : time decay per CALENDAR DAY (usually negative for long options).
  vega  : price change per +1 volatility point (+0.01 in sigma, i.e. +1% vol).
  rho   : price change per +1 percentage point in r (+0.01 in risk-free rate).
"""

from __future__ import annotations

import math
from typing import Literal

from scipy.optimize import brentq
from scipy.stats import norm

OptionKind = Literal["call", "put"]

_IV_LOW = 1e-4
_IV_HIGH = 5.0
_DAYS_PER_YEAR = 365.0


def _validate_kind(kind: str) -> str:
    k = kind.lower().strip()
    if k not in ("call", "put"):
        raise ValueError(f"kind must be 'call' or 'put', got {kind!r}")
    return k


def _d1_d2(S: float, K: float, T: float, r: float, sigma: float, q: float) -> tuple[float, float]:
    """Compute standard Black-Scholes d1 and d2 terms."""
    sqrt_t = math.sqrt(T)
    d1 = (math.log(S / K) + (r - q + 0.5 * sigma * sigma) * T) / (sigma * sqrt_t)
    d2 = d1 - sigma * sqrt_t
    return d1, d2


def _intrinsic(S: float, K: float, kind: str) -> float:
    return max(S - K, 0.0) if kind == "call" else max(K - S, 0.0)


def bs_price(
    S: float,
    K: float,
    T: float,
    r: float,
    sigma: float,
    kind: OptionKind = "call",
    q: float = 0.0,
) -> float:
    """European option price under the Black-Scholes-Merton model.

    At expiration (``T <= 0``), an option has zero time value and equals its
    intrinsic payoff: ``max(S - K, 0)`` for a call, ``max(K - S, 0)`` for a put.
    """
    k = _validate_kind(kind)
    if S <= 0.0 or K <= 0.0:
        return float("nan")
    if T <= 0.0:
        return _intrinsic(S, K, k)
    if sigma <= 0.0:
        # Deterministic limit: discounted intrinsic payoff of the forward price.
        df_q = math.exp(-q * T)
        df_r = math.exp(-r * T)
        return max(S * df_q - K * df_r, 0.0) if k == "call" else max(K * df_r - S * df_q, 0.0)

    d1, d2 = _d1_d2(S, K, T, r, sigma, q)
    df_q = math.exp(-q * T)
    df_r = math.exp(-r * T)
    if k == "call":
        return float(S * df_q * norm.cdf(d1) - K * df_r * norm.cdf(d2))
    return float(K * df_r * norm.cdf(-d2) - S * df_q * norm.cdf(-d1))


def greeks(
    S: float,
    K: float,
    T: float,
    r: float,
    sigma: float,
    kind: OptionKind = "call",
    q: float = 0.0,
) -> dict[str, float]:
    """Compute analytical Black-Scholes Greeks.

    Returns a dict with ``delta``, ``gamma``, ``theta`` (per calendar day),
    ``vega`` (per 0.01 vol point), and ``rho`` (per 0.01 rate point).
    """
    k = _validate_kind(kind)
    if S <= 0.0 or K <= 0.0:
        return {name: float("nan") for name in ("delta", "gamma", "theta", "vega", "rho")}
    if T <= 0.0 or sigma <= 0.0:
        if S > K:
            delta = 1.0 if k == "call" else 0.0
        elif S < K:
            delta = 0.0 if k == "call" else -1.0
        else:
            delta = 0.5 if k == "call" else -0.5
        return {"delta": delta, "gamma": 0.0, "theta": 0.0, "vega": 0.0, "rho": 0.0}

    sqrt_t = math.sqrt(T)
    d1, d2 = _d1_d2(S, K, T, r, sigma, q)
    df_q = math.exp(-q * T)
    df_r = math.exp(-r * T)
    pdf_d1 = float(norm.pdf(d1))

    # Gamma and vega are identical for calls and puts by put-call parity.
    gamma = df_q * pdf_d1 / (S * sigma * sqrt_t)
    vega = 0.01 * S * df_q * pdf_d1 * sqrt_t  # per +1 volatility point (0.01)

    common_theta = -(S * df_q * pdf_d1 * sigma) / (2.0 * sqrt_t)
    if k == "call":
        delta = df_q * float(norm.cdf(d1))
        theta_annual = (
            common_theta
            - r * K * df_r * float(norm.cdf(d2))
            + q * S * df_q * float(norm.cdf(d1))
        )
        rho = 0.01 * K * T * df_r * float(norm.cdf(d2))
    else:
        delta = df_q * (float(norm.cdf(d1)) - 1.0)
        theta_annual = (
            common_theta
            + r * K * df_r * float(norm.cdf(-d2))
            - q * S * df_q * float(norm.cdf(-d1))
        )
        rho = -0.01 * K * T * df_r * float(norm.cdf(-d2))

    return {
        "delta": float(delta),
        "gamma": float(gamma),
        "theta": float(theta_annual / _DAYS_PER_YEAR),
        "vega": float(vega),
        "rho": float(rho),
    }


def implied_volatility(
    price: float,
    S: float,
    K: float,
    T: float,
    r: float,
    kind: OptionKind = "call",
    q: float = 0.0,
) -> float:
    """Invert Black-Scholes via Brent's method to find implied volatility.

    Implied volatility is the constant ``sigma`` that makes the theoretical
    option price match the observed market price. Returns ``NaN`` if the price
    is outside no-arbitrage bounds or cannot be bracketed in ``[1e-4, 5.0]``.
    """
    k = _validate_kind(kind)
    if not all(math.isfinite(x) for x in (price, S, K, T, r, q)):
        return float("nan")
    if S <= 0.0 or K <= 0.0 or T <= 0.0 or price <= 0.0:
        return float("nan")

    df_q = math.exp(-q * T)
    df_r = math.exp(-r * T)
    if k == "call":
        lower = max(0.0, S * df_q - K * df_r)
        upper = S * df_q
    else:
        lower = max(0.0, K * df_r - S * df_q)
        upper = K * df_r

    if price < lower or price > upper:
        return float("nan")

    f_low = bs_price(S, K, T, r, _IV_LOW, k, q) - price
    f_high = bs_price(S, K, T, r, _IV_HIGH, k, q) - price
    if f_low * f_high > 0.0:
        return float("nan")

    try:
        return float(brentq(lambda sig: bs_price(S, K, T, r, sig, k, q) - price, _IV_LOW, _IV_HIGH))
    except ValueError:
        return float("nan")


def put_call_parity_gap(
    call: float,
    put: float,
    S: float,
    K: float,
    T: float,
    r: float,
    q: float = 0.0,
) -> float:
    """Deviation from European put-call parity: ``(C - P) - (S*e^-qT - K*e^-rT)``.

    A gap near zero confirms calls and puts are mutually consistent. Large gaps
    usually signal stale quotes, wide bid-ask spreads, dividends, or early
    exercise value on American-style options.
    """
    lhs = call - put
    rhs = S * math.exp(-q * T) - K * math.exp(-r * T)
    return float(lhs - rhs)
