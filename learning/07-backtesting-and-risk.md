# 07 — Backtesting and Risk

In one sentence: A backtest is easy to fool and hard to trust—judge every rule out of sample, after realistic costs, and directly against buy-and-hold NVDA and QQQ.

## Why it matters

It takes five minutes to write an indicator rule that crushes NVDA on past data—especially if you tweak moving-average lengths until the chart looks smooth. In fact, during a powerful multi-year bull run in semiconductors, *almost any* long-biased rule looks brilliant until you measure it against simply holding **NVDA** or **QQQ**. A rigorous backtest tries hard to *break* your idea before it ever reaches the paper bot.

## Core ideas

- **Look-ahead bias:** Accidentally letting a strategy see future information—such as trading at the same day's `Close` that computed the signal, or normalizing with full-sample mean/std instead of trailing windows.
- **Survivorship bias:** Testing on today's winners (NVDA, MSFT, AVGO, META) ignores companies that faded, merged, or went bankrupt. Picking AI winners with hindsight automatically inflates backtest returns.
- **Overfitting & data snooping:** The more rules and parameters you test on the same history, the higher the chance a lucky noise fit passes as "alpha." Complexity helps in sample and hurts out of sample.
- **Train/test and walk-forward splits:** Tune parameters *only* on an earlier **train** window, then evaluate once on an untouched **test** window. **Walk-forward testing** repeats this on rolling chunks (train on past $\to$ test on next block $\to$ roll forward) to check stability across regimes.
- **Transaction costs & slippage:** Every flip of a position pays commissions (even if zero, regulatory/exchange fees exist), half the bid-ask spread, and slippage. High-turnover rules often look profitable gross of costs and bleed out net of costs.
- **Sharpe vs Sortino ratio:** **Sharpe** measures excess return per unit of *total* volatility; **Sortino** penalizes only *downside* volatility so huge upside surges (common in NVDA) are not punished the same as crashes.
- **Max drawdown (MDD):** The single worst peak-to-trough percentage drop over the backtest—often more informative than annual return when judging whether a rule is survivable.
- **Win rate vs profit factor:** A high win rate (e.g., 70%) can still lose money if average losses dwarf average wins. **Profit factor** compares total gross gains to total gross losses.
- **Always compare to buy-and-hold:** If your active strategy trails **buy-and-hold NVDA** (or **QQQ** on a risk-adjusted basis) after costs and out of sample, the simplest benchmark already beat you.

## Key formulas

- **Net strategy return with turnover cost** ($w_{t-1}$ decided at end of $t-1$ to avoid look-ahead):
  $$r_t^{\text{net}} = w_{t-1}\, r_t - c\,|w_t - w_{t-1}|$$
  - $w_t$: target portfolio weight (e.g., `0` cash, `1` long); $r_t$: asset return on bar $t$; $c$: one-way cost fraction (half-spread + slippage + fees).
- **Annualized Sharpe ratio** (daily excess returns $e_t = r_t^{\text{net}} - r_{f,t}$):
  $$\text{Sharpe} = \frac{\bar{e}}{\sigma(e)} \cdot \sqrt{252}$$
- **Annualized Sortino ratio:**
  $$\text{Sortino} = \frac{\bar{e}}{\sigma_{\text{down}}} \cdot \sqrt{252}, \qquad \sigma_{\text{down}} = \sqrt{\frac{1}{N}\sum_{t=1}^{N} \min(0,\, e_t)^2}$$
- **Maximum drawdown:**
  $$\text{MDD} = \min_{t} \left(\frac{V_t - \max_{u \le t} V_u}{\max_{u \le t} V_u}\right)$$
  - $V_t$: simulated equity curve at bar $t$.
- **Win rate and profit factor** (across closed trades with trade returns $g_i$):
  $$\text{WR} = \frac{N_{\text{win}}}{N_{\text{total}}}, \qquad \text{PF} = \frac{\sum_{g_i > 0} g_i}{\left|\sum_{g_i < 0} g_i\right|}$$
  - $\text{PF} > 1.0$ means gross profits exceed gross losses before taxes; always check net of costs.

## Common traps

- **Missing `.shift(1)`:** Multiplying `signal * returns` instead of `signal.shift(1) * returns` silently trades yesterday's signal with today's outcome—guaranteed fake riches.
- **Re-tuning on the test set:** Peeking at the test period, adjusting a threshold, and re-running turns the test set into another training set.
- **Ignoring cash yield & benchmark risk:** Comparing a rule that sits in cash half the time to 100% invested NVDA only tells half the story—show both total return *and* Sharpe, Sortino, and MDD side by side.
- **Testing 500 parameter combos and showing only #1:** Report the distribution across neighboring parameters. A real effect forms a broad plateau, not a lonely spike.
- **Forgetting fat tails in Sharpe:** A rule that sells tiny wins and risks occasional blow-ups can display a deceptive Sharpe until one crash wipes it out.

## Try this together

1. A strategy makes 100 trades in a year: 65 winners averaging `+$80`, and 35 losers averaging `-$170`. Compute the win rate, gross profit, gross loss, net P&L, and profit factor. Would you judge this rule by win rate alone?
2. An active NVDA crossover strategy trades 40 times per year (round-trip) at `0.15%` total cost (spread + slippage) per round trip. How much annual return drag comes purely from trading costs?
3. Explain why evaluating a strategy on `[2022 bear market, 2023–2024 AI rally]` with a single parameter set is a better stress test than evaluating only on 2023–2024.

## Read / watch more

- [Wikipedia — Backtesting](https://en.wikipedia.org/wiki/Backtesting) — Overview of historical simulation, pitfalls, and out-of-sample evaluation.
- [Wikipedia — Overfitting](https://en.wikipedia.org/wiki/Overfitting) — Why excessive model complexity fails on unseen market data.
- [Wikipedia — Survivorship bias](https://en.wikipedia.org/wiki/Survivorship_bias) — How picking today's surviving winners skews historical results.
- [Wikipedia — Sharpe ratio](https://en.wikipedia.org/wiki/Sharpe_ratio) — Formula, annualization assumptions, and limitations under non-normal returns.
- [Wikipedia — Sortino ratio](https://en.wikipedia.org/wiki/Sortino_ratio) — Downside-only risk adjustment explained clearly.
- [Plotly Python Financial Charts](https://plotly.com/python/financial-charts/) — Docs for plotting interactive equity curves, candlesticks, and drawdowns.

## In our code

Planned in `technical/backtest/` (planned), comparing every strategy against buy-and-hold NVDA and QQQ.
