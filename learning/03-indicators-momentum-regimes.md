# 03 — Indicators, Momentum, and Regimes

In one sentence: Indicators are just averages and ratios of past prices that compress "trend", "speed" and "stretch" into one number, and whether a reading means "keep going" or "snap back" depends on the market regime you are in.

## Why it matters

The dashboard shows NVDA's RSI, its distance from the 50-day average and MACD on every refresh. Traders quote these numbers constantly ("NVDA is overbought at RSI 78"), but each one is a simple formula over past closes, with no information that isn't already in the price. Knowing exactly how they are built tells you what they can and cannot see: how much they lag, why they disagree, and why "overbought" can stay overbought for weeks during a strong AI-driven rally.

## Core ideas

- **Simple moving average (SMA):** The plain mean of the last $N$ closes. It smooths noise but **lags**: on a steady trend an $N$-day SMA sits about $(N-1)/2$ days behind the price. Price above a *rising* 50- or 200-day SMA is the classic definition of an uptrend.
- **Exponential moving average (EMA):** A weighted mean where each older bar counts a fixed fraction less. It reacts faster than an SMA of the same length, at the cost of more false turns.
- **RSI (Relative Strength Index):** Compares the average size of up-days with down-days over ~14 bars, scaled 0–100. Above 70 is called "overbought", below 30 "oversold". We use **Wilder's smoothing**, the original 1978 method, so our numbers match most charting platforms.
- **MACD:** The gap between a fast (12) and slow (26) EMA. When the gap widens, momentum is building. The **signal line** (9-EMA of MACD) and the **histogram** (MACD − signal) show whether that momentum is accelerating or fading.
- **Rate of change (ROC):** The raw return over $N$ bars. It's the most honest momentum measure because it has no smoothing at all.
- **Z-score and Bollinger Bands:** How many standard deviations today's price sits from its recent mean. Bollinger Bands draw that ±2σ envelope around the 20-day SMA. The bands widen in turbulent markets and squeeze in quiet ones.
- **VWAP:** The volume-weighted average price since the session opened, i.e. the average price everyone actually paid today. Institutions judge their own fills against it. Price above VWAP means buyers have been willing to pay up all session.
- **Momentum vs mean reversion:** **Momentum** means winners tend to keep winning for a while. Across stocks this is a well-documented effect over roughly 3–12 months. **Mean reversion** means stretched prices tend to snap back, which is more common over days and in range-bound markets. The *same* indicator reading supports opposite trades depending on which effect dominates.
- **Regimes:** Markets alternate between **trending** and **ranging** states, and between **calm** and **volatile** ones (watch `^VIX`). An RSI of 75 in a trending regime often means "strong", not "about to fall". Simple regime filters include price vs a rising 200-day SMA, or realised volatility above or below its 1-year median.

## Key formulas

- **SMA and EMA** over closes $P_t$:
  $$SMA_t = \frac{1}{N}\sum_{i=0}^{N-1} P_{t-i}, \qquad EMA_t = \alpha P_t + (1-\alpha)\,EMA_{t-1}, \quad \alpha = \frac{2}{N+1}$$
  - For $N = 12$: $\alpha = 2/13 \approx 0.154$, so today's close gets about 15% of the weight.
- **RSI with Wilder smoothing** ($\alpha = 1/N$, which equals an EMA with span $2N-1$, i.e. 27 for $N=14$):
  $$RS_t = \frac{\overline{\text{gain}}_t}{\overline{\text{loss}}_t}, \qquad RSI_t = 100 - \frac{100}{1 + RS_t}$$
  - Example: average gain 1.2, average loss 0.8 → $RS = 1.5$ → $RSI = 100 - 100/2.5 = 60$.
- **MACD:**
  $$MACD_t = EMA_{12}(P)_t - EMA_{26}(P)_t, \quad Signal_t = EMA_9(MACD)_t, \quad Hist_t = MACD_t - Signal_t$$
- **Rate of change and z-score:**
  $$ROC_t = \frac{P_t}{P_{t-N}} - 1, \qquad z_t = \frac{P_t - \bar{P}_{t,N}}{s_{t,N}}$$
  - $\bar{P}_{t,N}$, $s_{t,N}$: rolling mean and sample standard deviation (`ddof=1`). Bollinger Bands are $\bar{P}_{t,20} \pm 2\,s_{t,20}$.
- **Session VWAP** with typical price $TP_i = (H_i + L_i + C_i)/3$ and volume $V_i$ for each bar since the open:
  $$VWAP_t = \frac{\sum_{i \le t} TP_i\,V_i}{\sum_{i \le t} V_i}$$
  - Example: bars at 100 (1,000 shares), 102 (3,000), 101 (1,000) → $VWAP = 507{,}000 / 5{,}000 = 101.4$. The heavy-volume bar pulls it toward 102.

## Common traps

- **"Overbought means sell":** In a strong trend, RSI can sit above 70 for weeks. Shorting every 70 during a sustained NVDA rally would have meant repeated losses. Treat 70/30 as "stretched", not "reversal due".
- **Ignoring warm-up:** A 200-day SMA needs 200 bars, so our code returns `NaN` until then. EMAs and Wilder averages also depend on where they started. Trimming history and recomputing can change early values slightly, so don't compare readings from different start dates.
- **Look-ahead bias:** Today's RSI uses today's *close*. A backtest that "buys at today's open because RSI < 30" is using information it didn't have yet. Act on the next bar.
- **Indicator soup:** RSI, MACD, ROC and the SMA distance are all functions of the same past prices, so four indicators agreeing is not four independent confirmations.
- **Mixing sessions:** Pre-market and after-hours bars are thin. Including them in VWAP or intraday RSI distorts both, which is why our VWAP resets each session and uses regular-hours bars.
- **Optimising the lookback:** Testing RSI(5…30) and picking the best period on past data finds noise. Fix the standard periods (14, 12/26/9, 20, 50, 200) or tune only on data you then never test on (note 07).

## Try this together

1. Over 14 days NVDA's average gain is \$2 and average loss is \$1. Compute RSI. Now the average gain rises to \$3 with the same loss. What is RSI? (Answers: 66.7 and 75.) Why does RSI move less and less as it approaches 100?
2. NVDA closes at \$132. Its 20-day mean is \$120 with a standard deviation of \$4. Compute the z-score and the Bollinger Bands. Is \$132 inside them? Would a momentum trader and a mean-reversion trader read this the same way?
3. Open the dashboard. Note NVDA's RSI, its distance from SMA 50, and whether it's above or below VWAP. In one sentence, describe the regime (trending or ranging, calm or volatile, using `^VIX`). Then recompute the "vs SMA 50" number by hand from the chart.

## Read / watch more

- [Wikipedia — Moving average](https://en.wikipedia.org/wiki/Moving_average) — SMA, EMA and weighted averages, with the lag intuition.
- [Wikipedia — Relative strength index](https://en.wikipedia.org/wiki/Relative_strength_index) — Wilder's original definition and smoothing.
- [Wikipedia — MACD](https://en.wikipedia.org/wiki/MACD) — Line, signal and histogram, with the standard 12/26/9 settings.
- [Wikipedia — Bollinger Bands](https://en.wikipedia.org/wiki/Bollinger_Bands) — The ±2σ envelope and the "squeeze".
- [Wikipedia — Volume-weighted average price](https://en.wikipedia.org/wiki/Volume-weighted_average_price) — Why institutions benchmark fills against VWAP.
- [Wikipedia — Momentum (finance)](https://en.wikipedia.org/wiki/Momentum_(finance)) and [Mean reversion (finance)](https://en.wikipedia.org/wiki/Mean_reversion_(finance)) — The two competing effects behind every indicator signal.
- [Wikipedia — Standard score](https://en.wikipedia.org/wiki/Standard_score) — The z-score in plain terms.
- [pandas `Series.ewm`](https://pandas.pydata.org/docs/reference/api/pandas.Series.ewm.html) and [`Series.rolling`](https://pandas.pydata.org/docs/reference/api/pandas.Series.rolling.html) — `span`, `alpha`, `adjust` and `min_periods` explained.

## In our code

Implemented in `technical/analytics/indicators.py` (`sma`, `ema`, `rsi`, `macd`, `rate_of_change`, `rolling_zscore`, `bollinger_bands`). Session VWAP lives in `technical/dashboard/market_data.py` (`_regular_vwap`). Tests with hand-checked values are in `technical/tests/test_indicators.py`.
