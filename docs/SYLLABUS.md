# 14-Week Syllabus: One Shared Learning Journey

We learn every topic together and build every module together. Nobody "owns" data, math or options: by the end, each of us should be able to explain and rebuild any file in this repo.

## How we work together

- **Learn together first.** Each phase opens with a joint concept session: we read the teach-first notes aloud, work the formulas on paper, and agree on answers to the sanity-check questions before any code is written.
- **Build together (mob programming).** One screen, one keyboard. Whoever is typing just types; the others decide what to write. Swap the keyboard every 20–30 minutes, so everyone writes part of every module.
- **Explain it back.** A module is done only when *anyone* in the group, picked at random, can walk through its formulas and demo output without notes.
- **Shared exercises.** Everyone attempts each mini-exercise; we then compare answers and settle disagreements with data, not opinion.
- **One journal.** After each session we write one shared entry in `journal/`: what we learned, what surprised us, what didn't work.
- **Solo time is for practice, not ownership.** Between sessions anyone can explore in `notebooks/` and bring findings back to the group.

Each phase still covers three angles, and we do all three together every time:
1. **Data:** is the data clean, cached, and aligned in UTC? (gaps, NaNs, splits)
2. **Math:** are the formulas right? Check them with a `pytest` test against a value we worked out by hand.
3. **Reality check:** does it survive trading costs and beat buy-and-hold NVDA/QQQ out of sample?

## Weekly plan

| Wk | Phase | Concepts | Deliverable | Done |
|---|---|---|---|---|
| 1 | 0 | Market hours in UTC/ET/local time, what a bar is, bid/ask, why paper ≠ real fills | Repo runs; `python config.py` and `python -m utils.timeutils` work on everyone's laptop; keys in `.env` | [ ] |
| 2 | 1 | OHLCV, adjusted prices, simple vs log returns | `data/base_provider.py`, `data/prices.py` caching all 13 tickers (incl. ^VIX) to Parquet | [ ] |
| 3 | 1 | Variance, rolling std, √252 annualization, Parkinson vol, skew, kurtosis, fat tails | `analytics/returns.py`; histogram of NVDA returns vs a normal curve | [ ] |
| 4 | 2 | SMA/EMA, ROC, RSI, MACD from scratch | `analytics/momentum.py` with tests | [ ] |
| 5 | 2 | Rolling VWAP, z-score mean reversion, trend vs chop regimes | Plotly regime chart; first naive signal vs buy-and-hold (expect it to lose) | [ ] |
| 6 | 3 | Pearson vs Spearman, rolling correlation, beta to QQQ/SPY | `analytics/correlations.py`; heatmap of the 12 tradable tickers | [ ] |
| 7 | 3 | Correlation in selloffs, lagged cross-correlation, ADF, cointegration | Lead-lag test: does TSM/AVGO lead NVDA? Write up the (likely null) result | [ ] |
| 8 | 4 | News timestamps, dedup, look-ahead bias | `data/news.py` with a news cache aligned to the next bar | [ ] |
| 9 | 4 | VADER sentiment, keyword tags, abnormal returns, event windows t−1…t+3 | `sentiment/scorer.py`; event study around an NVDA earnings date | [ ] |
| 10 | 5 | Option basics, Black-Scholes, put-call parity | `data/options.py`, BS pricer matching a textbook example | [ ] |
| 11 | 5 | Greeks, implied vol (Newton/Brent), smile/skew, IV crush, theta | IV smile plot of a live NVDA chain; P/C ratios | [ ] |
| 12 | 6 | Backtest design, costs/slippage, Sharpe, Sortino, max drawdown, walk-forward | `sim/backtester.py` with a train/test split | [ ] |
| 13 | 6 | Risk limits, kill-switch, reconciliation, journaling | `sim/paper_broker.py` on Alpaca paper; `dashboard/app.py` | [ ] |
| 14 | 6 | Forward paper test, honest evaluation | 1-week live paper run + final report: what worked, what didn't, why | [ ] |

**Timing tip:** NVDA usually reports earnings in late February, May, August and November. Check the date and try to have Phase 4–5 tools ready to record a live event study and IV crush.

## Weekly rhythm (all sessions together)
- **Session 1 — Concepts:** teach-first notes, formulas on paper, sanity-check questions answered *before* opening the code.
- **Session 2 — Build:** mob-program the module with a rotating keyboard; write the hand-checked test first where possible.
- **Session 3 — Review:** run the `__main__` demo, do an "explain it back" round, write the shared journal entry, tick the box above.
