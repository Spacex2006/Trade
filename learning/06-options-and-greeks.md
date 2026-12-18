# 06 — Options and Greeks

In one sentence: Options price the market's expectation of future volatility and tail risk—Black-Scholes connects option prices to implied volatility, and the Greeks measure every source of sensitivity.

## Why it matters

Right before NVDA reports earnings, option prices inflate dramatically even if the stock barely moves during the day. That is the market pricing in a large post-earnings jump via **implied volatility (IV)**. The instant earnings are out and uncertainty collapses, **IV crush** deflates both calls and puts overnight—so someone who bought an NVDA call right before earnings can *lose* paper money even if NVDA rises slightly. Understanding payoffs, Black-Scholes, Greeks, and skew explains what the options market is actually saying.

## Core ideas

- **Calls & puts:** A **call** gives the buyer the *right* (not obligation) to buy 100 shares at strike $K$ by expiry; a **put** gives the right to sell 100 shares at strike $K$. Buyers pay a **premium** (max loss = premium); sellers collect it in exchange for open-ended or large downside obligation.
- **Payoff vs profit:** Payoff is the value at expiry $\max(\cdot, 0)$; profit subtracts the premium originally paid (and any fees).
- **Put-call parity:** For European options with identical strike $K$ and expiry $T$, calls and puts are locked together by arbitrage—you cannot misprice one without mispricing the other.
- **The Greeks in plain words:**
  - **Delta ($\Delta$):** How much the option price moves for a `$1` move in the stock (also a rough proxy for finish-in-the-money probability).
  - **Gamma ($\Gamma$):** How fast Delta changes for a `$1` move in the stock (curvature; highest near-the-money and close to expiry).
  - **Theta ($\Theta$):** Time decay—how much value an option loses each passing day, all else equal (usually negative for buyers, accelerating near expiry).
  - **Vega ($\mathcal{V}$):** How much the option price changes for a 1 percentage-point move in implied volatility.
- **Implied volatility (IV):** Market prices are observable; future volatility $\sigma$ is not. Plugging market price into Black-Scholes and solving backward for $\sigma$ gives IV—a forward-looking annualized expected-move gauge.
- **Solving for IV (Newton / Brent):** Because Black-Scholes has no closed-form inverse for $\sigma$, we solve numerically. **Newton-Raphson** uses analytical Vega as the derivative (very fast when well-behaved); **Brent's method** brackets the root `[a, b]` with guaranteed convergence when Vega is tiny (deep ITM/OTM options).
- **Volatility smile / skew:** Real markets violate Black-Scholes' constant-$\sigma$ assumption. Equity options usually show **skew** (higher IV for downside puts than upside calls, reflecting crash insurance demand) or a **smile** around big binary events like earnings.
- **Earnings IV crush & theta decay:** Uncertainty drops abruptly after earnings, crushing Vega value immediately—on top of steady daily Theta bleed.

## Key formulas

- **Payoff at expiry $T$** (per share; 1 standard equity contract = 100 shares):
  $$\text{Call payoff} = \max(S_T - K, 0), \qquad \text{Put payoff} = \max(K - S_T, 0)$$
- **Black-Scholes (European options, continuous dividend yield $q$):**
  $$C = S e^{-qT} N(d_1) - K e^{-rT} N(d_2), \qquad P = K e^{-rT} N(-d_2) - S e^{-qT} N(-d_1)$$
  $$d_1 = \frac{\ln(S/K) + \left(r - q + \frac{1}{2}\sigma^2\right)T}{\sigma\sqrt{T}}, \qquad d_2 = d_1 - \sigma\sqrt{T}$$
  - $S$: spot price; $K$: strike price; $T$: time to expiry in years; $r$: continuously compounded risk-free rate; $q$: continuous dividend yield (often near 0 for NVDA); $\sigma$: annualized volatility; $N(\cdot)$: standard normal CDF.
- **Put-call parity:**
  $$C + K e^{-rT} = P + S e^{-qT}$$
- **Core Greeks** (with standard normal PDF $n(x) = \frac{1}{\sqrt{2\pi}} e^{-x^2/2}$):
  $$\Delta_C = e^{-qT} N(d_1), \quad \Delta_P = \Delta_C - e^{-qT}, \quad \Gamma = \frac{e^{-qT} n(d_1)}{S\sigma\sqrt{T}}, \quad \mathcal{V} = S e^{-qT} n(d_1)\sqrt{T}$$
  - $\Theta = -\frac{\partial V}{\partial T}$ (time decay; divide by 365 for per-calendar-day decay). Divide $\mathcal{V}$ by 100 for price change per +1% (1 vol point) IV move.
- **Implied volatility root problem & Newton step:**
  $$f(\sigma) = V_{\text{BS}}(\sigma) - V_{\text{mkt}} = 0, \qquad \sigma_{k+1} = \sigma_k - \frac{V_{\text{BS}}(\sigma_k) - V_{\text{mkt}}}{\mathcal{V}(\sigma_k)}$$

## Common traps

- **Applying Black-Scholes blindly to American options:** Single-stock options are American-style (early exercise possible), though for low-dividend calls like NVDA the gap is usually small; deep ITM puts differ more.
- **Using stale last trade instead of mid-quote:** Illiquid strikes print old trades; solving IV from a stale price creates fake kinks in the smile or unsolvable prices below intrinsic value.
- **Letting Newton diverge:** Far out-of-the-money options have $\mathcal{V} \approx 0$, so dividing by Vega blows up. Always guard with bounds or fall back to Brent's method.
- **Forgetting `T` units:** `T` is in *years* (e.g., `30 / 365`), not days. Note `^VIX` quotes annualized percentage points (e.g., `20` means $\sigma = 0.20$).
- **Ignoring bid-ask width in options:** Option spreads are far wider in percentage terms than stock spreads, making paper option fills wildly optimistic.

## Try this together

1. NVDA trades at `$120`. You buy a `$125` call expiring Friday for a `$3.00` premium (simulated). What is the breakeven stock price at expiry? What are your payoff and profit per share if NVDA closes at `$127`?
2. Check put-call parity: if $S = 120, K = 120, T = 0.25, r = 0.04, q = 0$, and the European call costs `$10.50`, approximately what should the matching put cost? (Hint: $e^{-0.01} \approx 0.99005$.)
3. Suppose an ATM NVDA option has $\Delta = 0.50$, $\mathcal{V} = 0.08$ per 1% IV move, and $\Theta = -0.15$ per day. After earnings overnight, NVDA rises `+$2.00` while IV drops 25 points (1 day passes). Estimate the net option price change—do you make or lose money?

## Read / watch more

- [Options Industry Council (optionseducation.org)](https://www.optionseducation.org) — Free structured courses covering calls, puts, Greeks, and volatility basics.
- [Cboe Education](https://www.cboe.com/education/) — Authoritative guides on options mechanics, skew, and the VIX volatility index.
- [Wikipedia — Black–Scholes model](https://en.wikipedia.org/wiki/Black%E2%80%93Scholes_model) — Full formula, assumptions, and derivation context.
- [Wikipedia — Put–call parity](https://en.wikipedia.org/wiki/Put%E2%80%93call_parity) — Arbitrage intuition linking calls, puts, stock, and cash.
- [Wikipedia — Greeks (finance)](https://en.wikipedia.org/wiki/Greeks_(finance)) and [Volatility smile](https://en.wikipedia.org/wiki/Volatility_smile) — Formulas for Delta/Gamma/Theta/Vega and real-world IV skew.
- [SciPy `brentq` docs](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.brentq.html) and [`newton` docs](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.newton.html) — Standard Python solvers for implied volatility.

## In our code

Planned in `technical/options/` (planned).
