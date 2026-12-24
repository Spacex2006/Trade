# Quantitative Finance Study Notes

Short, hands-on study notes for a small group learning quantitative finance in three tracks:

1. **NVDA (notes 01–09):** the core toolkit, taught on NVIDIA and its ecosystem (listed below).
2. **Cipla on the NSE (note 10):** the same tools on a second market, with Indian conventions and pharma drivers.
3. **The whole Indian market (note 11):** volume, delivery % and bulk/block deals, as shown in the Big Money Tracker.

The NVDA universe:

- **Semiconductors & supply chain:** NVDA, TSM, ASML, AVGO, AMD, MU
- **Hyperscale customers:** MSFT, AMZN, GOOGL, META
- **Benchmarks & volatility:** QQQ, SPY, `^VIX`

> **Education and paper trading only.** Nothing in this folder is financial advice or meant for real money. Every strategy idea is tested in simulation, after realistic costs, and compared against buy-and-hold NVDA and QQQ.

## Suggested Order & Index

| # | Note | Core Focus | Code Location |
|---|---|---|---|
| 01 | [01-markets-basics.md](01-markets-basics.md) | Order books, bid/ask, order types, session hours, OHLCV, splits, paper-fill optimism | `technical/analyser/`, `technical/bot/` |
| 02 | [02-returns-and-volatility.md](02-returns-and-volatility.md) | Simple vs log returns, $\sqrt{252}$ scaling, Parkinson vol, fat tails, drawdown | `technical/analytics/returns.py` |
| 03 | [03-indicators-momentum-regimes.md](03-indicators-momentum-regimes.md) | SMA, EMA, Wilder RSI, MACD, ROC, VWAP, z-scores, momentum vs mean reversion | `technical/analytics/indicators.py` |
| 04 | [04-correlation-beta-lead-lag.md](04-correlation-beta-lead-lag.md) | Pearson vs Spearman, spurious correlation, beta, lag tests, ADF, cointegration | `technical/analytics/correlation.py` |
| 05 | [05-news-sentiment-event-studies.md](05-news-sentiment-event-studies.md) | Timestamps, deduplication, VADER, abnormal returns, event windows | `technical/news/` (planned) |
| 06 | [06-options-and-greeks.md](06-options-and-greeks.md) | Payoffs, Black-Scholes, put-call parity, Greeks, implied vol, skew, IV crush | `technical/options/` (planned) |
| 07 | [07-backtesting-and-risk.md](07-backtesting-and-risk.md) | Biases, overfitting, walk-forward splits, costs, Sharpe/Sortino, benchmarks | `technical/backtest/` (planned) |
| 08 | [08-trading-bots-explained.md](08-trading-bots-explained.md) | Bot pipeline, sizing, daily loss limits, kill switch, local simulated account | `technical/bot/` |
| 09 | [09-replay-and-prediction.md](09-replay-and-prediction.md) | Hindsight bias, base rates, hit rate vs calibration, Brier score, small samples | `technical/dashboard/replay_logic.py` |
| 10 | [10-indian-market-cipla.md](10-indian-market-cipla.md) | A second market: NSE hours, rupees, Nifty benchmarks, pharma catalysts, relative strength | `technical/cipla/`, `technical/cipla_dashboard/` |
| 11 | [11-volume-delivery-big-deals.md](11-volume-delivery-big-deals.md) | Volume vs normal, delivery %, bulk and block deals, sector flows, breadth, corporate actions | `technical/bigmoney/` |

## How to Use These Notes as a Group

Work through the notes in numerical order—each note builds directly on the previous one. For every topic:

1. **Read the note together** (about 10–15 minutes). Talk through the NVDA example and the common traps.
2. **Skim the linked resources** if a formula or definition feels fuzzy; you do not need to read every page cover to cover.
3. **Answer "Try this together" before opening the code.** Sketch the math on paper or a whiteboard and agree on sanity-check numbers first.
4. **Open the matching module in `technical/`** and verify that the code matches the formulas and handles the traps.
5. **Re-check every claim with data.** Question every indicator, news signal, and backtest against buy-and-hold NVDA and QQQ.

## Notation Conventions

- Prices at bar $t$: $P_t$ (close), $O_t, H_t, L_t, C_t$ (OHLC), volume $V_t$.
- Simple return: $R_t$; continuously compounded (log) return: $r_t$.
- All timestamps in code are stored in **UTC** and converted to market time (**ET** for US stocks, **IST** for NSE) only when checking session boundaries or displaying charts.
- Planned paths marked *(planned)* are part of the roadmap and may not exist in `technical/` yet.
