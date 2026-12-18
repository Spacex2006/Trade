# 08 — Trading Bots Explained

In one sentence: A trading bot is mostly plumbing and risk guardrails—the strategy rule is only a tiny piece, and ours trades strictly inside a local simulated account.

## Why it matters

Beginners imagine a bot as a clever formula printing trades automatically. In practice, a single bad data tick, duplicate order bug, or runaway loop can send dozens of unintended trades in seconds. Running our bot strictly on a **local simulated account** lets us learn every piece of real-world architecture—data validation, sizing, daily loss limits, kill switches, and journaling—with zero risk of losing real money.

## Core ideas

- **Anatomy of a bot (5-stage pipeline):**
  1. **Data feed:** Fetches OHLCV/quote bars in UTC, checks for missing values, splits, and stale timestamps.
  2. **Strategy:** Pure function turning clean historical data into a *desired* signal or target weight—never touches the ledger directly.
  3. **Risk checks:** Hard gatekeeper that validates max position size, max open exposure, daily loss limit, duplicate-order protection, and kill-switch state. Can *shrink or reject* any signal.
  4. **Simulated broker / execution engine:** Fills approved orders against the local simulated account using conservative spread/slippage assumptions and updates cash and positions.
  5. **Journal:** Logs every input bar timestamp, signal, risk decision (approved or rejected + why), simulated fill price, cost, and resulting equity for post-mortem review.
- **Position sizing:** Decides *how many shares* to hold—not just *buy* or *sell*. Fixed small risk budgets (e.g., risking 0.5%–1% of simulated equity per trade based on stop distance or volatility) keep one bad NVDA gap from wrecking the account.
- **Daily loss limit & kill switch:** A daily loss limit automatically halts new entries if intraday drawdown exceeds a threshold (e.g., −2% of starting equity). A **kill switch** is a manual or automated emergency stop (stale feed, repeated exceptions, unexpected position mismatch) that cancels open orders and locks trading until a human resets it.
- **Why most naive retail bots lose money:**
  - Trading noisy public indicators with no genuine edge.
  - Overfitting backtests and ignoring out-of-sample decay.
  - Underestimating bid-ask spreads, slippage, and turnover costs.
  - Oversizing positions without accounting for fat tails and earnings gaps.
  - Letting software bugs, stale data, or mid-session tinkering override the rules.
- **Why our bot uses only a local simulated account:** Zero financial risk, zero API-key/broker exposure in a public repo, full control over conservative cost/slippage modeling, reproducible replay from cached data, and clear separation between learning software engineering and risking real capital.

## Key formulas

- **Risk-budget position sizing** (capped by max notional weight $w_{\max}$):
  $$\text{shares} = \min\!\left(\left\lfloor \frac{E \cdot f_{\text{risk}}}{d_{\text{stop}}} \right\rfloor,\; \left\lfloor \frac{E \cdot w_{\max}}{P} \right\rfloor\right)$$
  - $E$: current simulated equity; $f_{\text{risk}}$: fraction risked per trade (e.g., `0.005` = 0.5%); $d_{\text{stop}}$: per-share stop distance (e.g., $k \cdot \text{volatility}$); $P$: current share price; $w_{\max}$: max share of equity allowed in one ticker.
- **Daily loss limit trigger:**
  $$\frac{E_t - E_{\text{day\_open}}}{E_{\text{day\_open}}} \le -L_{\max} \implies \text{halt trading for the session}$$
  - $E_{\text{day\_open}}$: simulated equity at session open; $L_{\max}$: max tolerated daily drawdown fraction (e.g., `0.02` = 2%).
- **Kelly fraction (intuition only—why over-betting fails):**
  $$f^* = p - \frac{1 - p}{b}$$
  - $p$: true win probability; $b$: average win / average loss ratio. Because real $p$ and $b$ are noisy estimates, full Kelly severely over-bets and causes huge drawdowns; use small fixed risk budgets in practice.

## Common traps

- **Putting risk checks inside the strategy:** Every strategy eventually has a bug. Keep risk checks as an independent, non-bypassable layer in front of execution.
- **No idempotency:** Re-running a cron script or retrying after a timeout without checking if the bar was already processed doubles your position silently.
- **Trusting zero-latency fills:** Even in simulation, apply a spread/slippage haircut and reject orders when data is stale or outside regular hours (9:30–16:00 ET).
- **Chasing a triggered loss limit:** Widening `L_max` mid-session defeats the entire purpose of a guardrail.
- **Skipping the journal:** Without recording *rejected* signals and exact inputs, you cannot debug why the bot behaved differently from your backtest.

## Try this together

1. Simulated equity is `$10,000`, `f_risk = 0.01` (1%), NVDA trades at `$125`, your stop distance is `$5/share`, and `w_max = 0.25` (max 25% of equity in one stock). Compute both terms inside `min(...)`—which constraint binds?
2. Design 3 automatic conditions (besides daily loss limit) that should trip the bot's kill switch before placing any simulated order.
3. Why is it valuable to test a bot on a week of *live-clock* forward paper data rather than relying purely on a historical backtest—even if both use a local simulated account?

## Read / watch more

- [Wikipedia — Algorithmic trading](https://en.wikipedia.org/wiki/Algorithmic_trading) — Overview of automated execution pipelines, risks, and failure modes.
- [Wikipedia — Kelly criterion](https://en.wikipedia.org/wiki/Kelly_criterion) — Mathematical basis of position sizing and why estimation error makes full Kelly risky.
- [Investor.gov — Investing Glossary](https://www.investor.gov/introduction-investing/investing-basics/glossary) — Quick reference for order-handling and market-structure terminology.
- [Plotly Python Candlestick Charts](https://plotly.com/python/candlestick-charts/) — Useful for building a read-only visual monitor of simulated fills and stops.
- [MIT OCW 18.S096 — Topics in Mathematics with Applications in Finance](https://ocw.mit.edu/courses/18-s096-topics-in-mathematics-with-applications-in-finance-fall-2013/) — Free foundational lectures tying together risk, volatility, and portfolio theory.

## In our code

Implemented in `technical/bot/` (paper bot), running exclusively against a local simulated account.
