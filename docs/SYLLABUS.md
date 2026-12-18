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

## Two tracks, done together
- **Learning track** (`learning/`): read the note for the week, skim its links, answer "Try this together" as a group.
- **Building track** (`technical/`): extend the code for the same topic. The prototypes already work, so each week is about understanding them, testing them, and adding something of our own.

## Weekly plan

| Wk | Learn (`learning/`) | Build (`technical/`) | Done |
|---|---|---|---|
| 1 | 01 Markets basics | Setup; run `run_analyser.py` and `run_bot.py --replay` on everyone's laptop; `api_keys.txt` made | [ ] |
| 2 | 02 Returns & volatility | Read `data/` and `analytics/returns.py`; add a new stat to the summary table | [ ] |
| 3 | 02 (fat tails, drawdown) | Histogram of NVDA returns vs a normal curve in the report | [ ] |
| 4 | 03 Indicators & regimes | Read `analytics/indicators.py`; add one indicator to the analyser | [ ] |
| 5 | 03 (regimes) | Write our first own bot strategy in `bot/strategy.py`; compare it to buy-and-hold in replay | [ ] |
| 6 | 04 Correlation & beta | Read `analytics/correlation.py`; rolling correlation chart NVDA vs TSM/AMD | [ ] |
| 7 | 04 (lead-lag, cointegration) | Lead-lag test: does TSM/AVGO lead NVDA? Write up the (likely null) result. Research layer: does overnight NVDA react to Asian chip stocks before the US open? | [ ] |
| 8 | 05 News & event studies | **Analyser phase 2:** `technical/news/` fetching and deduplicating headlines (Finnhub key) | [ ] |
| 9 | 05 (event studies) | Sentiment scoring + catalyst tags + news panel in the report; event study around an NVDA earnings date, with news aligned to trade dates | [ ] |
| 10 | 06 Options & Greeks | `technical/options/`: Black-Scholes pricer checked against a textbook example | [ ] |
| 11 | 06 (implied vol) | Implied-volatility smile of a live NVDA chain in the report; IV crush around earnings | [ ] |
| 12 | 07 Backtesting & risk | `technical/backtest/`: historical backtest of our strategy with costs and a train/test split | [ ] |
| 13 | 08 Trading bots | Harden the paper bot: session-aware rules (overnight = limit only, ±20% band), journal analysis, live dashboard | [ ] |
| 14 | Review all notes | One-week live paper run + final report: what worked, what didn't, why | [ ] |

**Timing tip:** NVDA usually reports earnings in late February, May, August and November. Check the date and try to have Phase 4–5 tools ready to record a live event study and IV crush.

## Locked project rules (apply to every phase)
- **Universe:** NVDA; supply chain and rivals TSM, ASML, AVGO, AMD, MU; customers MSFT, AMZN, GOOGL, META; benchmarks QQQ, SPY, ^VIX (`technical/config.py`).
- **23/5 sessions:** every bar is tagged `overnight`, `pre_market`, `regular` or `after_hours` (`technical/utils/sessions.py`). Core statistics, indicators, correlations and first backtests use **regular-session bars only**. Overnight and extended hours are a separate research layer (Weeks 7, 9 and 13).
- **Trade dates:** evening overnight trading counts toward the **next** trading day (Sunday night is Monday). Use `trade_date()` for event alignment and daily P&L.
- **Data split:** Yahoo Finance for price history and options chains; Finnhub for news, earnings calendar and filings; Alpaca paper for live and overnight data.

## Pacing: balanced
Phases stay in strict order and each ends with a milestone we verify together. Timing is flexible: shift a week around exams rather than skipping a phase, and take a tangent whenever the math or market intuition needs more time. The 14 weeks are a target, not a deadline.

## Weekly rhythm (all sessions together)
- **Session 1 — Concepts:** teach-first notes, formulas on paper, sanity-check questions answered *before* opening the code.
- **Session 2 — Build:** mob-program this week's code with a rotating keyboard; write the hand-checked test first where possible.
- **Session 3 — Review:** run the `__main__` demo, do an "explain it back" round, write the shared journal entry, tick the box above.
