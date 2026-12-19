# 09 — Replay, Prediction, and Calibration

In one sentence: The fastest honest way to learn whether you can read a chart is to hide the future, write down a prediction with a confidence, then score yourself against the base rate and against a coin flip.

## Why it matters

Looking at a finished chart is misleading. Every breakout looks obvious once you can see where the price went next (**hindsight bias**). The dashboard's **Replay** tab removes that advantage. It picks a random point in NVDA's (or any peer's) recent history, shows only the bars up to that point, and asks you to commit: *up or down over the next hour (5-min mode) or next week (daily mode), and how sure are you?* Then it reveals what happened. After enough rounds you get a real answer to "do I have an edge?" instead of a feeling.

## Core ideas

- **Commit before you see:** A prediction only counts if you write it down before the outcome is visible. The replay chart never even sends the hidden bars to your browser, so peeking isn't possible.
- **Base rate:** The fraction of windows in the sample where the price simply went up. If NVDA rose in, say, 55% of all one-week windows during a bull run, then someone who *always* says "up" is right 55% of the time with zero skill. **Your hit rate must beat the base rate, not 50%.** The scoreboard shows the "always up" score on the same rounds you played.
- **Hit rate vs calibration:** Being right often is one thing. Being right *as often as you said you would be* is another. If you say "80% sure" twenty times, about sixteen of those should come true. Good forecasters are **calibrated**.
- **Brier score:** One number that rewards both accuracy and honest confidence. Lower is better. Always saying 50% scores exactly 0.25, so that's the coin-flip line to beat.
- **Small samples lie:** Twenty guesses can't tell skill from luck. The standard error shrinks only with the square root of the number of guesses, so you need roughly 4× the rounds to halve the uncertainty.
- **Random cutoffs:** The point is chosen at random so you can't cherry-pick the easy-looking setups. Real trading would force you to act at every bar, not only the obvious ones.

## Key formulas

- **Hit rate and its standard error** (from the binomial distribution):
  $$\hat{p} = \frac{\text{hits}}{n}, \qquad SE(\hat{p}) = \sqrt{\frac{\hat{p}(1-\hat{p})}{n}}$$
  - Rough rule: a result is only interesting if it is more than about $2 \times SE$ above the benchmark (base rate or 50%, whichever is higher).
- **Brier score** for one guess, where $p$ is your stated probability that the price goes *up* and $y = 1$ if it went up, else $0$:
  $$B = (p - y)^2, \qquad \bar{B} = \frac{1}{n}\sum_{i=1}^{n} (p_i - y_i)^2$$
  - Guessing "down, 70% sure" means $p = 0.30$ for "up".
- **Base rate** over a series of closes $C_t$ with horizon $h$ bars:
  $$\text{base rate} = \frac{\#\{t : C_{t+h} > C_t\}}{\#\text{windows}}$$

## Common traps

- **"I got 6 out of 10!"** With $n = 10$ and $\hat{p} = 0.6$, $SE \approx 0.15$. The plausible range runs from about 30% to 90%, so this tells you nothing yet.
- **Overconfidence costs more than being wrong:** Hit 60% of guesses but always claim 90% confidence and your Brier score is $0.6 \times 0.01 + 0.4 \times 0.81 = 0.33$, *worse* than a coin flip's 0.25. Claim 60% instead and it is $0.6 \times 0.16 + 0.4 \times 0.36 = 0.24$, slightly better.
- **Forgetting the drift:** Stocks that rose a lot in the sample make "up" look like skill. Always compare against the "always up" line.
- **Recognising the date:** If you remember what NVDA did after a particular earnings report, that round is not a fair test. Skip it.
- **Replay ≠ trading:** Even a real edge in replay ignores spreads, slippage and commissions (note 07). A 52% hit rate on 1-hour moves can easily lose money after costs.

## Try this together

1. You guessed 40 rounds and were right 24 times. The "always up" score on the same rounds was 22. Compute $\hat{p}$ and $SE$. Is your edge over "always up" bigger than 2 SE?
2. Two players each make 100 guesses with a 65% hit rate. Player A always says 90%; Player B always says 65%. Compute both Brier scores. Who is the better forecaster, and why?
3. Play 20 rounds each in intraday and daily mode. Is your Brier score better on one of them? Discuss why short-horizon moves might be closer to a coin flip.
4. Before revealing, write one sentence on *why* you predicted what you did (trend, VWAP, a news marker...). After 30 rounds, sort by reason: does any reason actually beat the base rate?

## Read / watch more

- [Wikipedia — Brier score](https://en.wikipedia.org/wiki/Brier_score) — The definition, worked examples, and how it splits into calibration and resolution.
- [Wikipedia — Base rate fallacy](https://en.wikipedia.org/wiki/Base_rate_fallacy) — Why ignoring how often something happens anyway leads to false conclusions.
- [Wikipedia — Hindsight bias](https://en.wikipedia.org/wiki/Hindsight_bias) — The "I knew it all along" effect that replay is built to defeat.
- [Wikipedia — Binomial test](https://en.wikipedia.org/wiki/Binomial_test) — The exact test for "is this hit rate different from p?".
- [Wikipedia — Standard error](https://en.wikipedia.org/wiki/Standard_error) — Why uncertainty shrinks with $\sqrt{n}$.

## In our code

- `technical/dashboard/replay_logic.py`: cutoff picking, outcome, base rate, Brier score and the scoreboard verdict (pure functions, unit-tested).
- `technical/dashboard/replay_data.py`, `figures_replay.py`, `callbacks_replay.py`, `layout_replay.py`: the **Replay** tab.
- News and earnings markers on the main chart (`technical/dashboard/events.py`) connect this note to note 05: was there a headline just before the move you missed?
