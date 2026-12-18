# 04 — Correlation, Beta, and Lead-Lag

In one sentence: Measure how assets move together using *returns*, test whether relationships survive calm *and* selloff regimes, and never confuse co-movement with causation.

## Why it matters

NVDA does not trade in a vacuum. TSM builds its chips, ASML builds the lithography tools, AVGO/AMD/MU compete or supply nearby layers of AI hardware, and MSFT/AMZN/GOOGL/META fund the capital spending. You might wonder: *if TSM pops overnight, does NVDA follow the next day?* Or *how much of NVDA's drop was just QQQ selling off?* Answering those questions cleanly requires return-based correlation, beta, lag tests, and stationarity checks.

## Core ideas

- **Pearson vs Spearman:** **Pearson** measures linear co-movement of return magnitudes (sensitive to extreme earnings days). **Spearman** measures monotonic co-movement using *ranks* (robust to outliers).
- **Correlate returns, never raw prices:** Two unrelated trending stocks (or ice-cream sales and stock indices) can show a price correlation of `0.95` purely because both drift upward—classic **spurious correlation**.
- **Rolling correlation:** Co-movement is not constant. A 60-day rolling window shows correlation shifting across product cycles, earnings, and macro regimes.
- **Correlations rise in selloffs:** Diversification often weakens exactly when you need it most. During broad market panics (`^VIX` spiking), NVDA, AMD, TSM, and QQQ tend to drop together as funds cut risk across the board.
- **Beta to QQQ/SPY:** Measures the slope of an asset's return sensitivity to a benchmark. $\beta = 1.6$ means a +1% day in QQQ corresponds on average to +1.6% in NVDA (and roughly −1.6% on down days), *plus* idiosyncratic noise.
- **Lagged cross-correlation:** Checks whether asset $X$ at time $t-k$ correlates with asset $Y$ at time $t$. For liquid large-caps, daily lead-lag effects are usually near zero because markets price news quickly—watch out for timezone/close mismatches that create fake leads.
- **Stationarity & ADF test:** A series is (weakly) stationary when its mean, variance, and autocorrelation stay constant over time. Stock *prices* are non-stationary (random-walk-like); *returns* are roughly stationary. The **Augmented Dickey–Fuller (ADF)** test checks for a unit root.
- **Cointegration basics:** Occasionally, two non-stationary price series share a long-run tie such that a linear combination (spread) *is* stationary—the math behind classic pairs trading. High correlation of returns does **not** imply cointegration.
- **Correlation is not causation:** Shared macro drivers (interest rates, AI capex news, QQQ flows) move NVDA and TSM simultaneously without one causing the other.

## Key formulas

- **Pearson correlation** (returns $r_X, r_Y$):
  $$\rho_{X,Y} = \frac{\sum_{t=1}^{N} (r_{X,t} - \bar{r}_X)(r_{Y,t} - \bar{r}_Y)}{\sqrt{\sum_{t=1}^{N}(r_{X,t} - \bar{r}_X)^2}\sqrt{\sum_{t=1}^{N}(r_{Y,t} - \bar{r}_Y)^2}}$$
- **Spearman rank correlation:**
  $$\rho_s = \rho_{\text{rank}(X),\,\text{rank}(Y)}$$
  - Equals $1 - \frac{6\sum d_i^2}{N(N^2 - 1)}$ when there are no tied ranks ($d_i$ = rank difference).
- **Beta to benchmark $M$** (e.g., QQQ or SPY):
  $$\beta_i = \frac{\text{Cov}(r_i, r_M)}{\text{Var}(r_M)} = \rho_{i,M}\,\frac{\sigma_i}{\sigma_M}$$
- **Lagged cross-correlation** (lag $k > 0$ tests if $X$ precedes $Y$):
  $$\rho_{X,Y}(k) = \text{Corr}(r_{X,t-k},\, r_{Y,t})$$
- **ADF test regression** ($H_0$: unit root / non-stationary; reject if $\gamma$ is significantly negative):
  $$\Delta y_t = \alpha + \gamma y_{t-1} + \sum_{j=1}^{p} \delta_j \Delta y_{t-j} + \varepsilon_t$$
- **Cointegration spread** (two $I(1)$ price series $p^{(A)}, p^{(B)}$):
  $$u_t = p_t^{(A)} - \alpha - \beta p_t^{(B)}$$
  - Cointegrated if $u_t$ passes a unit-root test as stationary ($I(0)$). Note: `coint` uses stricter critical values than plain `adfuller` because $\alpha, \beta$ are estimated from the same sample.

## Common traps

- **Running `corr()` on close prices:** Almost every tech stock will show $> 0.85$ correlation just from sharing a multi-year bull drift.
- **Data-mining lags:** Testing 20 tickers $\times$ 10 lags produces 200 tests; at $p < 0.05$, expect ~10 false "lead-lag" hits by pure luck.
- **Timezone artifacts:** Matching one market's close to another's earlier or later close manufactures illusory overnight predictability.
- **Confusing $\beta$ with $\rho$:** A stock can have modest correlation ($\rho = 0.6$) with QQQ yet a high beta ($\beta = 1.8$) simply because its volatility is $3\times$ QQQ's.
- **Assuming stable pairs:** Cointegrated semi stocks can permanently decouple when one company wins or loses an entire product generation.

## Try this together

1. Suppose NVDA has daily vol $\sigma_{\text{NVDA}} = 3.0\%$, QQQ has $\sigma_{\text{QQQ}} = 1.2\%$, and their return correlation is $\rho = 0.72$. Compute NVDA's beta to QQQ. If QQQ drops −2% tomorrow, what is the expected drop in NVDA (ignoring idiosyncratic news)?
2. One extreme +20% earnings day hits NVDA while AMD moves +5%. Will Pearson or Spearman correlation change more dramatically? Why?
3. If you test whether each of the 9 ecosystem stocks leads NVDA by 1–5 days (45 tests total) and find one result with $p = 0.03$, why should the group remain skeptical until it holds out of sample?

## Read / watch more

- [Wikipedia — Pearson correlation coefficient](https://en.wikipedia.org/wiki/Pearson_correlation_coefficient) — Linear dependence formula, assumptions, and sensitivity to outliers.
- [Wikipedia — Spearman's rank correlation coefficient](https://en.wikipedia.org/wiki/Spearman%27s_rank_correlation_coefficient) — Rank-based alternative for skewed, fat-tailed returns.
- [Wikipedia — Beta (finance)](https://en.wikipedia.org/wiki/Beta_(finance)) — Connects covariance, correlation, and volatility ratios to market sensitivity.
- [Wikipedia — Spurious relationship](https://en.wikipedia.org/wiki/Spurious_relationship) — Why non-stationary trends produce misleadingly high correlations.
- [statsmodels `adfuller` docs](https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.adfuller.html) — Official API for Augmented Dickey–Fuller stationarity testing.
- [statsmodels `coint` docs](https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.coint.html) — Engle–Granger two-step cointegration test and p-values.

## In our code

Implemented in `technical/analytics/correlation.py`.
