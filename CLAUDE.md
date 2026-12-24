# Project: NVDA Market Intelligence & Paper-Trading Sandbox
Original brief: `docs/PROJECT_BRIEF.md` (curriculum, data stack, quality rules). The layout below supersedes its file paths.

## Layout
Setup steps, file-placement rules and code rules for humans and AI: `SETUP.txt`.
- `learning/` — concise concept notes (intuition with an NVDA example, formulas, traps, exercises, verified free links). Teaching lives here, separate from code.
- `technical/` — all Python; run modules from inside it as `python -m <pkg>`. Packages: `data/` (provider interface + yfinance + Parquet cache), `analytics/`, `analyser/` (static market report), `dashboard/` (live one-screen Dash app), `news/`, `options/`, `bot/` (local paper bot), `cipla/` (Cipla NSE report + data-only Angel One client; settings in `cipla/settings.py`), `cipla_dashboard/` (live Cipla desk, port 8051), `bigmoney/` (NSE end-of-day Big Money Tracker, port 8052), `utils/`, `tests/`. `config.py` holds settings.
- Root launchers `run_analyser.py`, `run_bot.py`, `run_dashboard.py`, `run_cipla.py`, `run_cipla_dashboard.py`, `run_bigmoney.py` for non-technical users. Project venv: `.venv/` (`.venv/bin/python`).
- API keys: only in root `api_keys.txt` (gitignored; template `api_keys.example.txt`), read by `technical/config.py`.

## Rules
- NO REAL MONEY: the bot uses `SimulatedBroker` only; never add a broker SDK to `technical/bot/`. Angel One (a real-money broker) is used only through `cipla/angel_client.py`, which allowlists data endpoints; never add order endpoints (a test scans for them). Alpaca, if ever used, is paper-only (URL is a constant; keys must start with `PK`).
- Never fabricate prices or news. Compare every strategy to buy-and-hold NVDA/QQQ after costs, out of sample.
- Python 3.11+, small files (~200 lines), type hints, docstrings explain the finance, `__main__` demos, UTC timestamps.
- The repo is public: no personal names, countries, locations, or personal emails in files or commits (commit email is the GitHub no-reply address).
- The group learns and builds everything together; no per-person roles.
- Work in phases and stop at the end of each for the group's go-ahead.

# Orchestration & Delegation Rules
- **How to call agy:** the `agy-bridge` MCP server needs Node.js; until it connects, call agy from Bash:
  `agy -p "<task>" --settings .agy-allow.json --print-timeout 600s` (run from the project root).
  `.agy-allow.json` (gitignored) allows only `ls cat wc find python python3 pytest pip`. Never use `--dangerously-skip-permissions`.
- **Delegate to agy:** large code drafts (whole modules, test files), bulk edits, and web/docs lookups.
- **Do yourself:** small edits, teaching notes, reviewing every file agy writes (correctness, finance explanations, ~250-line limit, no personal info), and all git commits/pushes.
- **Session continuity:** use `agy -c` (continue last conversation) or `-r <id>` for follow-ups on the same task, so agy keeps its context.
