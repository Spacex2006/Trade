"""Pure scoring and sampling logic for the Replay & Prediction Quiz tab.

Finance intuition:
  Directional accuracy alone is misleading because stocks drift upward over
  time. A trader who guesses "up" every day beats 50% in a bull market with
  zero skill. That is why every score is compared against the sample's **base
  rate** (how often prices simply went up over the same horizon).

  Calibration matters too: the **Brier score** ``(p - y)^2`` rewards well-
  calibrated probabilities and punishes overconfident misses (0 = perfect,
  0.25 = always predicting 50%). Finally, small samples are noisy: the
  binomial standard error ``sqrt(p * (1 - p) / n)`` shrinks slowly, so a 60%
  hit rate over 20 guesses is easily within luck.
"""

from __future__ import annotations

import math
import random
from typing import Any

import numpy as np
import pandas as pd

MODES: dict[str, dict[str, Any]] = {
    # context: bars shown before the cutoff (78 five-minute bars = one regular session)
    "intraday": {"label": "5-min bars, last ~60 days", "horizon": 12, "horizon_label": "next hour",
                 "context": 78, "same_day": True},
    "daily": {"label": "daily bars, last ~2 years", "horizon": 5, "horizon_label": "next week",
              "context": 120, "same_day": False},
}


def same_day_windows(index: pd.DatetimeIndex, horizon: int, tz: str = "America/New_York") -> np.ndarray:
    """``mask[i]`` is True when bar ``i`` and bar ``i + horizon`` share one trading day.

    An intraday "next hour" question must not secretly span the overnight
    gap: a 15:30 cutoff scored against tomorrow's 10:25 bar would mix the
    overnight news reaction into what is meant to be a one-hour move.
    """
    days = pd.DatetimeIndex(index).tz_convert(tz).normalize().asi8 if index.tz is not None \
        else pd.DatetimeIndex(index).normalize().asi8
    mask = np.zeros(len(days), dtype=bool)
    if horizon > 0 and len(days) > horizon:
        mask[:-horizon] = days[:-horizon] == days[horizon:]
    return mask


def pick_cutoff(n_bars: int, context: int, horizon: int, rng: random.Random,
                allowed: np.ndarray | None = None) -> int:
    """Pick the last visible bar index with ``context`` before and ``horizon`` after.

    ``allowed`` (optional bool mask, e.g. from :func:`same_day_windows`) limits
    the choice to cutoffs whose outcome window is valid.
    """
    if context < 0 or horizon <= 0:
        raise ValueError("context must be >= 0 and horizon must be > 0")
    low, high = context, n_bars - 1 - horizon
    if high < low:
        raise ValueError(f"Need at least {context + horizon + 1} bars (got {n_bars}).")
    if allowed is None:
        return rng.randint(low, high)
    candidates = [i for i in range(low, high + 1) if i < len(allowed) and allowed[i]]
    if not candidates:
        raise ValueError("No valid cutoff in the allowed windows.")
    return rng.choice(candidates)


def outcome(close: pd.Series, cutoff: int, horizon: int) -> float:
    """Return percentage change from ``close[cutoff]`` to ``close[cutoff + horizon]``."""
    if horizon <= 0 or cutoff < 0 or cutoff + horizon >= len(close):
        raise ValueError("cutoff/horizon out of bounds for close series")
    start = float(close.iloc[cutoff])
    end = float(close.iloc[cutoff + horizon])
    if not (math.isfinite(start) and math.isfinite(end)) or start <= 0.0:
        return float("nan")
    return (end / start - 1.0) * 100.0


def base_rate_up(close: pd.Series, horizon: int, allowed: np.ndarray | None = None) -> float:
    """Fraction of ``horizon``-bar windows in ``close`` with a positive return.

    This is the "always guess up" benchmark on the same price series. Pass
    the same ``allowed`` mask used for cutoffs so the benchmark is measured
    on exactly the kind of window the player is asked about.
    """
    vals = close.to_numpy(dtype="float64")
    if horizon <= 0 or len(vals) <= horizon:
        return float("nan")
    start, end = vals[:-horizon], vals[horizon:]
    ok = np.isfinite(start) & np.isfinite(end)
    if allowed is not None:
        ok &= np.asarray(allowed[: len(start)], dtype=bool)
    return float((end[ok] > start[ok]).mean()) if ok.any() else float("nan")


def brier(prob_up: float, went_up: bool) -> float:
    """Brier score ``(p - y)^2`` for a probability forecast of an up move."""
    y = 1.0 if went_up else 0.0
    return (float(prob_up) - y) ** 2


def score_summary(history: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarise quiz guesses against the base rate and coin-flip Brier score.

    Each record expects: ``ticker``, ``mode``, ``cutoff_ts``, ``guess``
    (``"up"`` or ``"down"``), ``confidence`` (0.5-0.9 probability assigned to
    the guessed direction), ``went_up`` (bool), ``ret_pct``, ``base_rate``.
    """
    records = list(history or [])
    n = len(records)
    if n == 0:
        return {
            "n": 0,
            "hits": 0,
            "hit_rate": float("nan"),
            "std_err": float("nan"),
            "base_rate_avg": float("nan"),
            "always_up_hits": 0,
            "mean_brier": float("nan"),
            "coin_flip_brier": 0.25,
            "verdict": "Make your first prediction to start tracking skill vs luck.",
        }

    hits = 0
    always_up_hits = 0
    brier_scores: list[float] = []
    base_rates: list[float] = []
    for rec in records:
        guess_up = rec.get("guess") == "up"
        went_up = bool(rec.get("went_up"))
        conf = float(rec.get("confidence", 0.5))
        prob_up = conf if guess_up else 1.0 - conf
        if guess_up == went_up:
            hits += 1
        if went_up:
            always_up_hits += 1
        brier_scores.append(brier(prob_up, went_up))
        br = float(rec.get("base_rate", float("nan")))
        if math.isfinite(br):
            base_rates.append(br)

    hit_rate = hits / n
    std_err = math.sqrt(hit_rate * (1.0 - hit_rate) / n)
    base_rate_avg = float(np.mean(base_rates)) if base_rates else float("nan")
    mean_brier = float(np.mean(brier_scores))

    if n < 30:
        verdict = (
            f"Sample too small (n={n} < 30) to distinguish skill from luck "
            f"(binomial SE ±{std_err * 100:.1f}%)."
        )
    else:
        bench = max(base_rate_avg, 0.5) if math.isfinite(base_rate_avg) else 0.5
        margin = 2.0 * std_err
        if hit_rate > bench + margin:
            verdict = (
                f"Beating the {bench * 100:.1f}% benchmark by >2 SE "
                f"(hit {hit_rate * 100:.1f}% ±{std_err * 100:.1f}%)."
            )
        elif hit_rate < bench - margin:
            verdict = (
                f"Below the {bench * 100:.1f}% benchmark by >2 SE "
                f"(hit {hit_rate * 100:.1f}% ±{std_err * 100:.1f}%)."
            )
        else:
            verdict = (
                f"Indistinguishable from the {bench * 100:.1f}% benchmark within ~2 SE "
                f"(hit {hit_rate * 100:.1f}% ±{std_err * 100:.1f}%)."
            )

    return {
        "n": n,
        "hits": hits,
        "hit_rate": hit_rate,
        "std_err": std_err,
        "base_rate_avg": base_rate_avg,
        "always_up_hits": always_up_hits,
        "mean_brier": mean_brier,
        "coin_flip_brier": 0.25,
        "verdict": verdict,
    }


if __name__ == "__main__":
    # SYNTHETIC random-walk demo (for illustrating the math only; never used in UI)
    rng = random.Random(42)
    prices = [100.0]
    for _ in range(250):
        prices.append(prices[-1] * math.exp(rng.gauss(0.0005, 0.02)))
    close = pd.Series(prices)
    mode = MODES["daily"]
    br = base_rate_up(close, mode["horizon"])
    print(f"SYNTHETIC demo ({len(close)} bars) | base rate up (5-bar): {br * 100:.1f}%")
    sample_hist = []
    for _ in range(20):
        cut = pick_cutoff(len(close), mode["context"], mode["horizon"], rng)
        ret = outcome(close, cut, mode["horizon"])
        sample_hist.append({
            "ticker": "SYNTH",
            "mode": "daily",
            "cutoff_ts": str(cut),
            "guess": rng.choice(["up", "down"]),
            "confidence": rng.choice([0.5, 0.6, 0.7]),
            "went_up": ret > 0,
            "ret_pct": ret,
            "base_rate": br,
        })
    print("Summary:", score_summary(sample_hist))
