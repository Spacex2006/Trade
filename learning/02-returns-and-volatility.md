# 02 — Returns and Volatility

In one sentence: Prices are hard to compare across stocks and time, so quants study returns and the shape and clustering of their swings.

## Why it matters

Comparing a $1 move in NVDA to a $1 move in MSFT is meaningless unless you scale by price. Over a multi-day stretch around NVDA earnings or AI capex headlines, raw percentage changes also compound asymmetrically (a −50% drop needs a +100% gain just to break even). Switching to returns, volatility estimators, and drawdowns puts NVDA, AMD, TSM, and QQQ on one common yardstick—and exposes how much bigger tail crashes are than a bell curve predicts.

## Core ideas

- **Simple vs log returns:** Simple returns combine across *assets* in a portfolio (weighted sum). Log returns add cleanly across *time* and treat equal up/down moves symmetrically.
- **Variance and standard deviation:** Variance averages squared deviations from the mean; standard deviation ($\sigma$) brings units back to return units.
- **Why $\sqrt{252}$:** There are roughly 252 trading days per year. If daily returns are roughly independent with constant variance, variance scales linearly with time ($252\,\sigma_d^2$), so standard deviation scales with $\sqrt{252}$.
- **Rolling volatility:** Computing $\sigma$ over a trailing window (e.g., 20 or 60 days) shows how risk shifts between calm trends and turbulent selloffs.
- **Parkinson high-low volatility:** Uses each bar's intraday high-low range instead of just close-to-close changes, capturing intrabar swings that end back near the prior close (statistically more efficient under zero-drift, no-gap assumptions).
- **Volatility clustering:** Quiet days tend to follow quiet days, and wild days tend to follow wild days—raw returns have near-zero autocorrelation, while $|r_t|$ and $r_t^2$ remain positively correlated for weeks.
- **Fat tails, skew, and kurtosis:** Equity returns are rarely Gaussian. Negative **skew** reflects sharper drops than rallies; positive **excess kurtosis** ("fat tails") means $4\sigma$–$6\sigma$ days happen far more often than a normal model expects.
- **Drawdown:** The percentage drop from the highest portfolio or price peak reached so far—what you actually feel holding through a downturn.

## Key formulas

- **Simple return and log return:**

  $$R_t = \frac{P_t - P_{t-1}}{P_{t-1}} = \frac{P_t}{P_{t-1}} - 1, \qquad r_t = \ln\!\left(\frac{P_t}{P_{t-1}}\right) = \ln(1 + R_t)$$

  - Multi-period log return: $r_{t \to t+k} = \sum_{i=1}^{k} r_{t+i} = \ln(P_{t+k} / P_t)$.
  - For small daily moves ($|R_t| \lesssim 2\%$), $r_t \approx R_t$; for large earnings gaps, they diverge.

- **Sample variance, std, and annualization:**

  $$s^2 = \frac{1}{N-1}\sum_{t=1}^{N}(r_t - \bar{r})^2, \qquad s = \sqrt{s^2}, \qquad \sigma_{\text{ann}} = s \cdot \sqrt{252}$$

  - $N$: number of return observations.
  - $\bar{r}$: sample mean return.

- **Parkinson annualized volatility:**

  $$\sigma_{\text{P,ann}} = \sqrt{\frac{252}{4 N \ln 2} \sum_{t=1}^{N} \left(\ln\frac{H_t}{L_t}\right)^2}$$

  - $H_t, L_t$: bar high and low prices. Assumes no overnight jumps and continuous trading.

- **Sample skewness and excess kurtosis:**

  $$\text{Skew} = \frac{1}{N}\sum_{t=1}^{N}\left(\frac{r_t - \bar{r}}{s}\right)^3, \qquad \text{Kurt}_{\text{ex}} = \frac{1}{N}\sum_{t=1}^{N}\left(\frac{r_t - \bar{r}}{s}\right)^4 - 3$$

  - A normal distribution has $\text{Skew} = 0$ and $\text{Kurt}_{\text{ex}} = 0$.

- **Drawdown at time $t$:**

  $$DD_t = \frac{P_t - \max_{u \le t} P_u}{\max_{u \le t} P_u} \le 0$$

  - $\max_{u \le t} P_u$: running peak price (or equity) up to and including bar $t$.

## Common traps

- **Summing simple returns:** Adding +10% and −10% gives 0%, but $1.10 \times 0.90 = 0.99$ (−1% loss). Log returns handle compounding accurately.
- **Using `ddof=0` by mistake:** NumPy's `np.std` defaults to population std (`ddof=0`), while pandas `.std()` defaults to sample std (`ddof=1`). Be explicit.
- **Blindly trusting $\sqrt{252}$:** Volatility clustering and autocorrelation violate the i.i.d. assumption; annualized vol from a short window can severely misstate long-horizon risk.
- **Forgetting overnight gaps in Parkinson vol:** If NVDA gaps up +8% at the open and trades flat all day ($H \approx L$), Parkinson vol near zero misses the jump completely.
- **Calling a $-5\sigma$ move "impossible":** Under fat tails, extreme NVDA earnings or macro days occur orders of magnitude more often than a Gaussian predicts.

## Try this together

1. NVDA goes from `$100` to `$120` on day 1, then back to `$100` on day 2. Compute the simple returns ($R_1, R_2$) and log returns ($r_1, r_2$). Sum each pair—which pair equals the true two-day return of 0%?
2. Suppose NVDA's daily return std over a calm month is `2.5%`, while QQQ's is `1.0%`. Estimate the annualized volatility of each using $\sqrt{252} \approx 15.87$. Why might a 20-day window right before earnings understate next week's realized move?
3. Sketch a day where NVDA opens at `$130` after a `$120` prior close, hits a high of `$131`, a low of `$129.50`, and closes at `$130.50`. Compare how close-to-close return vs Parkinson high-low range sees that day.

## Read / watch more

- [Wikipedia — Volatility (finance)](https://en.wikipedia.org/wiki/Volatility_(finance)) — Definitions of historical volatility, annualization, and range-based context.
- [Wikipedia — Skewness](https://en.wikipedia.org/wiki/Skewness) — Visual intuition for negative vs positive asymmetry in return distributions.
- [Wikipedia — Kurtosis](https://en.wikipedia.org/wiki/Kurtosis) — Explains excess kurtosis and why fat tails break normal-curve risk estimates.
- [Wikipedia — Drawdown (economics)](https://en.wikipedia.org/wiki/Drawdown_(economics)) — Clear definition of peak-to-trough losses and recovery math.
- [pandas `DataFrame.pct_change` docs](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.pct_change.html) — Official reference for simple returns and window alignment.
- [NumPy `std` docs](https://numpy.org/doc/stable/reference/generated/numpy.std.html) and [`log` docs](https://numpy.org/doc/stable/reference/generated/numpy.log.html) — Note the `ddof` parameter for sample standard deviation.

## In our code

Implemented in `technical/analytics/returns.py`.
