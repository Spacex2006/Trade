# NVDA Market Intelligence & Paper-Trading Sandbox

> [!WARNING]
> **This is a fully AI-generated repository.** All code, documentation and explanations here were written by AI coding assistants under our direction, as part of a learning project. It may contain bugs, wrong formulas or flawed financial reasoning. Check everything yourself before relying on it. It is for education and paper trading only: not financial advice, and not meant for real money.

A study-group project for learning how markets work. **No real money is used anywhere:** the bot trades a simulated account that only exists on your computer.

## Three learning tracks, three sets of tools

| Track | What you learn | Tools | Notes |
|---|---|---|---|
| **1. NVDA (US)** | Returns, volatility, indicators, correlation, news, options, backtesting, bots, using NVIDIA and its suppliers, rivals and customers | `run_dashboard.py`, `run_analyser.py`, `run_bot.py` | 01–09 |
| **2. Cipla (India, NSE)** | The same tools on a second market: rupees, NSE hours, Nifty benchmarks, pharma catalysts (US FDA), relative strength | `run_cipla_dashboard.py`, `run_cipla.py` | 10 |
| **3. Whole Indian market** | Where the big money moved today: unusual volume, delivery %, bulk and block deals, sector flows, with expandable plain-English comments | `run_bigmoney.py` | 11 |

## What's inside

| Folder | What it is | Start here |
|---|---|---|
| [`learning/`](learning/) | Short concept notes (returns, volatility, indicators, correlation, news, options, backtesting, bots), each with formulas, common traps, exercises and free reading links | [`learning/README.md`](learning/README.md) |
| [`technical/`](technical/) | All the Python code, split into small readable files | see below |
| `docs/` | Project brief and week-by-week plan | [`docs/SYLLABUS.md`](docs/SYLLABUS.md) |

Inside `technical/`:
- **`dashboard/`** — the **live market dashboard**: a zoomable chart for any ticker in the universe (1D to 1Y, sessions shaded, VWAP, SMAs), a profile and peer comparison for every related stock, a live news feed with catalyst tags and sentiment, options (implied volatility, expected move, put/call ratios, our own Black-Scholes Greeks) and market context. Every panel links to its learning note.
- `news/` (headlines, tags, sentiment), `options/` (Black-Scholes, Greeks, implied vol, chain metrics).
- **`analyser/`** — the **market analyser**: downloads prices for NVDA and related stocks and builds an interactive chart report in your browser (price, momentum, volatility, correlations, drawdowns). News analysis comes in the next phase.
- **`bot/`** — the **local paper bot**: watches near-live NVDA prices, runs a simple example strategy, and trades a *simulated* account. It never connects to a brokerage. See [`technical/bot/README.md`](technical/bot/README.md) to write your own strategy.
- **`cipla/` + `cipla_dashboard/`** — the **Cipla (NSE) report and live desk**: pharma peers, Nifty 50 / Nifty Pharma / India VIX, relative strength, NSE session clock, Cipla's daily delivery %, and optional live prices from Angel One through a **data-only** client that cannot place orders.
- **`bigmoney/`** — the **Big Money Tracker**: reads NSE's public end-of-day files for every listed company and shows volume shockers, bulk and block deals, delivery leaders, sector money flow and a Pharma watch, each with a detailed comment you can expand.
- `data/` (price download + cache), `analytics/` (returns, indicators, correlation), `utils/` (time zones, logging), `tests/`.

## Setup (once, about 5 minutes)

Full step-by-step guide (for people and AI assistants), project structure and rules: **[`SETUP.txt`](SETUP.txt)**. Quick version:

1. **Install Python 3.11 or newer** from [python.org/downloads](https://www.python.org/downloads/). On Windows, tick **"Add python.exe to PATH"** in the installer.
2. **Get the project:** on the GitHub page click **Code → Download ZIP** and unzip it (or `git clone` it).
3. **Open a terminal in the project folder** (Windows: open the folder, type `cmd` in the address bar, press Enter) and run:

   ```bash
   python -m venv .venv
   # Windows:        .venv\Scripts\activate
   # macOS / Linux:  source .venv/bin/activate
   pip install -r requirements.txt
   ```
   Next time, you only need the `activate` line.

## Run it

**New here? Read [`GUIDE.md`](GUIDE.md)**: what every tool does, what each tab shows, and how to run it.

```bash
python run_dashboard.py         # LIVE dashboard in your browser (refreshes itself)
python run_analyser.py          # builds the market report and opens it in your browser
python run_bot.py               # paper bot on live prices (replays the last session if the market is closed)
python run_bot.py --replay      # always replay the last session (good for demos)
python run_bot.py --help        # all options
python run_cipla.py             # separate Cipla (NSE) report: pharma peers, Nifty 50, India VIX
python run_cipla.py --live      # also prints live NSE prices via Angel One (keys in api_keys.txt)
python run_cipla_dashboard.py   # live Cipla desk at http://127.0.0.1:8051 (runs beside the NVDA one)
python run_bigmoney.py          # Big Money Tracker: NSE volume shockers, bulk/block deals, delivery % (port 8052)
```

Stop the bot with **Ctrl+C**.

## API keys (optional — everything above works without any)

Keys live in **one file, `api_keys.txt`, in the project folder.** Git ignores it, so it is never uploaded.

1. Copy `api_keys.example.txt` and rename the copy to **`api_keys.txt`**.
   (Windows tip: if you don't see `.txt` at the end of file names, just name it `api_keys`; Windows keeps the hidden `.txt`. To check, run `python technical/config.py`: it should say `api_keys.txt found`.)
2. Open it in Notepad / TextEdit, paste keys after the `=` signs, save. That's all: the code reads it automatically.

How to get the keys (all free to sign up):

| Key | Used for | How to get it |
|---|---|---|
| `FINNHUB_API_KEY` | News headlines (next phase) | Sign up at [finnhub.io/register](https://finnhub.io/register) → your key is shown on the dashboard. Free tier: ~60 requests per minute. |
| `ANGEL_API_KEY`, `ANGEL_CLIENT_CODE`, `ANGEL_MPIN`, `ANGEL_TOTP_SECRET` | Optional live NSE prices for the Cipla tools | Create an app at [smartapi.angelbroking.com](https://smartapi.angelbroking.com). Angel One is a **real-money** broker; our client only reads prices and has no order functions, but an account with no money in it is safest. |
| `ALPACA_API_KEY` + `ALPACA_SECRET_KEY` | Optional extra live-data source (later) | Sign up at [alpaca.markets](https://alpaca.markets) → make sure the **Paper** account is selected → **API Keys → Generate**. The secret is shown only once. Paper keys start with `PK`; the code **refuses** real-money keys. |

**Key safety rules:** never paste keys into chat, screenshots, issues, or any file other than `api_keys.txt`. If a key leaks, delete it on the provider's website and generate a new one.

## Ground rules
- Paper trading only. The bot has no code path to a real brokerage, and a test checks that stays true.
- Every strategy is compared against simply buying and holding NVDA / QQQ, after trading costs.
- Timestamps are stored in UTC; your local time zone is optional (`LOCAL_TIMEZONE` in `api_keys.txt`).
