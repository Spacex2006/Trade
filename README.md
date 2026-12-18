# NVDA Market Intelligence & Paper-Trading Sandbox

> [!WARNING]
> **This is a fully AI-generated repository.** All code, documentation and explanations here were written by AI coding assistants under our direction, as part of a learning project. It may contain bugs, wrong formulas or flawed financial reasoning. Check everything yourself before relying on it. It is for education and paper trading only: not financial advice, and not meant for real money.

A one-semester learning project: data, statistics, news and options math around NVIDIA and its ecosystem, ending in a **paper-trading-only** bot. Not financial advice, and not a money printer: every signal is judged against buy-and-hold NVDA/QQQ, after costs, out of sample.

See `docs/SYLLABUS.md` for the shared week-by-week plan, and `docs/PROJECT_BRIEF.md` for the full brief.

## Setup (Python 3.11+)

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then fill in keys (optional until Phase 4/6)
```

```powershell
# Windows (PowerShell)
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Or with `uv`: `uv venv && uv pip install -r requirements.txt`.

## Check it works

```bash
python config.py                 # settings, keys present/missing, risk limits
python -m utils.timeutils        # now in UTC/ET/local time, next US open
python -m utils.logging_setup    # writes logs/sandbox.log
```

Run modules from the project root with `python -m package.module` so imports resolve.

## Layout

```
config.py            settings, universe, paths, risk limits (keys come from .env)
data/                providers and fetchers: prices, news, options      (Phases 1, 4, 5)
analytics/           returns/vol, momentum, correlations, Black-Scholes (Phases 1, 2, 3, 5)
sentiment/           headline scoring and keyword tags                   (Phase 4)
sim/                 backtester and Alpaca paper broker                  (Phase 6)
dashboard/           monitoring dashboard                                (Phase 6)
utils/               time zones, logging
tests/               pytest checks against hand-computed values
notebooks/           scratch exploration (never imported by modules)
cache/ logs/ journal/  generated, gitignored
```
