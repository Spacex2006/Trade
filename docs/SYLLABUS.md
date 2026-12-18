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

## How the phases work now
The tools are already built: the **live dashboard** (`run_dashboard.py`), the **market report** (`run_analyser.py`) and the **paper bot** (`run_bot.py`). Each phase is now a journey to *understand and improve* the panels on screen, so nothing stays a black box:

1. **Read** the phase's note in `learning/` and answer its "Try this together" questions.
2. **Open the panel** on the dashboard (its ⓘ link points to the note) and describe what it shows today.
3. **Open the code** behind it and trace one number from download to screen.
4. **Recompute one number by hand** (calculator or notebook) and check it matches.
5. **Improve something:** a test, a better chart, a new metric, or our own strategy.

## Weekly plan

| Wk | Learn (`learning/`) | Understand + improve (`technical/`) | Done |
|---|---|---|---|
| 1 | 01 Markets basics | Setup on every laptop; run all three tools; explain the dashboard header (sessions, countdown) | [ ] |
| 2 | 02 Returns & volatility | Related-stocks table: recompute realised vol and "move in sigmas" for NVDA by hand | [ ] |
| 3 | 02 (fat tails, drawdown) | Add a returns histogram vs normal curve to the report; tag every price bar with its session in `data/` | [ ] |
| 4 | 03 Indicators & regimes | RSI / SMA50 cards and VWAP line: recompute one value; make indicators reset per session | [ ] |
| 5 | 03 (regimes) | Write our first own bot strategy; compare it to buy-and-hold in replay | [ ] |
| 6 | 04 Correlation & beta | Correlation and beta columns: recompute one; add a rolling-correlation chart | [ ] |
| 7 | 04 (lead-lag) | Lead-lag test: does TSM/AVGO lead NVDA? Overnight research layer (needs Alpaca live quotes) | [ ] |
| 8 | 05 News & sentiment | News panel: check 10 headlines' tags and sentiment by hand; measure how often they're wrong | [ ] |
| 9 | 05 (event studies) | Event study around an NVDA earnings date with news aligned to trade dates (Finnhub key) | [ ] |
| 10 | 06 Options & Greeks | Options panel: recompute one Black-Scholes price and delta by hand; read the code | [ ] |
| 11 | 06 (implied vol) | Explain the smile and expected move; record IV before and after earnings (IV crush) | [ ] |
| 12 | 07 Backtesting & risk | `technical/backtest/`: historical backtest of our strategy with costs and a train/test split | [ ] |
| 13 | 08 Trading bots | Session-aware bot rules (overnight = limit only, ±20% band); journal analysis | [ ] |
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
