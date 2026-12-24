# User Guide: Running the Tools

Six tools, in three learning tracks. Each is started with one command from the project folder, and each opens in your web browser. Nothing here uses real money.

**First time?** Do the one-time setup in [`SETUP.txt`](SETUP.txt) (Python, `.venv`, `pip install -r requirements.txt`). Then, every time you open a new terminal:

```bash
cd Trade                       # the project folder
source .venv/bin/activate      # Windows: .venv\Scripts\activate
```

Your prompt now starts with `(.venv)`. If you skip this you'll see `No module named ...`; you can also run any tool without activating, as `.venv/bin/python run_cipla.py` (Windows: `.venv\Scripts\python run_cipla.py`).

| # | Tool | Command | Opens at | Data | Learning notes |
|---|---|---|---|---|---|
| 1 | NVDA live dashboard | `python run_dashboard.py` | http://127.0.0.1:8050 | ~1 min delayed (Yahoo) | 01–09 |
| 2 | NVDA market report | `python run_analyser.py` | an HTML file | daily closes | 02–04 |
| 3 | Paper-trading bot | `python run_bot.py --replay` | the terminal | 1-minute bars | 07–08 |
| 4 | Cipla live desk | `python run_cipla_dashboard.py` | http://127.0.0.1:8051 | delayed, or live with Angel One keys | 10, 11 |
| 5 | Cipla market report | `python run_cipla.py` | an HTML file | daily closes | 10 |
| 6 | Big Money Tracker | `python run_bigmoney.py` | http://127.0.0.1:8052 | NSE end-of-day files | 11 |

**Stopping a dashboard:** press `Ctrl+C` in the terminal that started it. Each dashboard has its own port, so all three can run at the same time (one terminal each). Every tool accepts `--help` to list its options. Dashboards accept `--no-open` (don't open a browser) and `--port 8090` (use another port).

---

## Track 1: NVDA (US market)

### 1. NVDA live dashboard — `python run_dashboard.py`

**What it's for:** watching NVIDIA and the companies around it (suppliers TSM, ASML, MU; rivals AMD, AVGO; customers MSFT, AMZN, GOOGL, META) on one screen, refreshing by itself.

**What you'll see:**
- **Header:** the US session right now (pre-market, regular, after-hours, overnight), New York time and your local time, and a countdown to the next session.
- **Ticker strip:** every stock with price and % change. Click one to open its chart.
- **Context cards:** NVDA, Nasdaq-100 (QQQ), S&P 500 (SPY), VIX (market fear gauge), NVDA's 21-day volatility and RSI. The `?` on each card opens its learning note.
- **Tabs:**
  - **Chart:** candles, line or area, from 1 day to 1 year. Scroll to zoom, drag to pan. Toggle volume, VWAP, SMA 20/50, previous close, session shading, news markers and earnings dates.
  - **Peers:** a small chart for every related stock on the same scale, with NVDA as a grey reference line, plus a sortable table.
  - **Compare:** NVDA against up to four other tickers on one chart.
  - **Options:** NVDA's option chain (~15 min delayed): implied volatility smile, expected move, put/call ratios, and Greeks computed by our own Black-Scholes code.
  - **Replay:** a prediction quiz. It hides the future at a random point, you guess up or down and how sure you are, and it keeps score against a coin flip (note 09).
- **Side rail:** a VIX chart and a news feed. "All stocks" shows every headline; "NVDA only" shows the ones that mention the selected stock (by ticker or company name). The coloured dot is the tone of the headline's words, not a verdict on the news.

**Try first:** click NVDA's RSI card `?`, read the note, then switch the chart to 1Y and check whether NVDA is above its 50-day average.

### 2. NVDA market report — `python run_analyser.py`

**What it's for:** a one-off visual report you can save or share, with no live updates.

**What you'll see:** a summary table (returns, volatility, max drawdown, beta to QQQ, RSI, distance from the 50-day average) for the whole universe, then charts: price with moving averages, RSI/MACD momentum, volatility vs VIX, performance rebased to 100, a correlation heatmap, and drawdowns vs QQQ. Each chart has a plain-English explanation.

**Options:** `--ticker AMD` (focus on another stock), `--period 5y`, `--refresh` (ignore the 12-hour download cache), `--no-open`. The report is saved to `technical/output/market_report.html`.

### 3. Paper-trading bot — `python run_bot.py --replay`

**What it's for:** seeing how a trading bot works from the inside, on a *simulated* account that exists only on your computer. It can never reach a real broker.

**What you'll see:** the bot replays the last full trading session minute by minute, runs a simple example strategy (buy when a 5-minute average crosses above a 20-minute one, sell on the opposite cross), and prints each simulated trade. At the end it prints a summary that always compares the result with simply buying and holding. Trades are saved in `technical/journal/`.

**Options:** without `--replay` it trades near-live prices during US market hours and replays otherwise. `--speed 0` replays instantly; `--ticker`, `--fast`, `--slow` change the stock and strategy. **Stop it** with `Ctrl+C`, or create an empty file named `STOP` inside `technical/`. To write your own strategy, see [`technical/bot/README.md`](technical/bot/README.md).

---

## Track 2: Cipla (India, NSE)

### 4. Cipla live desk — `python run_cipla_dashboard.py`

**What it's for:** following Cipla, a large Indian pharmaceutical company, alongside its competitors and the Indian market, during NSE trading hours (09:15–15:30 India time).

**What you'll see:**
- **Header:** NSE session (Pre-open, Open, Closed), India time and your local time, a countdown, and the price source in use ("Yahoo Finance (delayed)" or "Angel One (live)").
- **Ticker strip:** Cipla, Sun Pharma, Dr Reddy's, Lupin, Zydus, Aurobindo, Nifty 50, Nifty Pharma and India VIX.
- **Cards:** Cipla's price and change, the two indices, India VIX, Cipla's 21-day volatility and RSI, and **Cipla's delivery %** from NSE's daily file (how much of yesterday's buying was kept rather than day-traded, compared with normal).
- **Tabs:**
  - **Chart:** Cipla or any other stock in the list, 1D to 1Y, in India time, with VWAP and the previous close. Below it: day range, 52-week range, beta to the Nifty, and correlation with Cipla.
  - **Peers:** % change of every competitor against Cipla, plus a table.
  - **Relative strength:** Cipla divided by Nifty Pharma and by Nifty 50. A rising line means Cipla is beating the index, whatever the market does.
- **Side rail:** an India VIX chart and pharma news tagged by type (US FDA, launches, results, pricing). "Cipla only" filters it to the selected stock.

**After the close** the price shown is NSE's *official* closing price (the volume-weighted average of the last 30 minutes), not the last trade.

**Live prices (optional):** with Angel One keys in `api_keys.txt` (see [`README.md`](README.md#api-keys-optional--everything-above-works-without-any)) the desk uses live NSE prices. The Angel One code can only read prices and has no way to place orders; a wrong PIN stops it trying, so the account can't get locked.

### 5. Cipla market report — `python run_cipla.py`

**What it's for:** the Cipla version of the NVDA report.

**What you'll see:** the same summary table (beta measured against the Nifty 50) and charts: price with moving averages, momentum, volatility vs India VIX, Cipla vs an average of its competitors, relative strength, correlations, and drawdowns vs the Nifty 50. Saved to `technical/output/cipla_report.html`.

**Options:** `--period 5y`, `--refresh`, `--no-open`, and `--live` to also print live prices for Cipla and its competitors from Angel One (needs keys).

---

## Track 3: The whole Indian market

### 6. Big Money Tracker — `python run_bigmoney.py`

**What it's for:** seeing where large amounts of money moved across all ~2,800 NSE-listed companies on the latest trading day, explained in plain English. Good for showing to someone who knows markets but not code.

**When the data updates:** NSE publishes its files after the close, usually by evening India time. Before then, the tracker shows the previous trading day; the date is always in the header. The first start downloads about a month of files (a minute or so); later starts use the saved copies.

**What you'll see:**
- **How to read this** (top right): explains volume vs normal, delivery %, bulk vs block deals and crores, and links to note 11.
- **Four cards:** the biggest deal of the day, the most unusual volume, the stock with the most delivery-heavy volume spike, and market mood (how many stocks rose vs fell).
- **Tabs:**
  - **Volume shockers:** stocks trading at least 2× their normal volume. The bubble chart plots price change against volume (bubble size = money traded, colour = delivery %). Filter by "All NSE" or "Nifty 500 only" and a minimum turnover. Click any stock for its 20-day volume chart and a **detailed comment** below it.
  - **Pharma watch:** Cipla and every Nifty 500 healthcare stock, shown every day, even when nothing unusual happened. Click a row to expand its full comment. "Explain any stock" gives the same comment for any company.
  - **Big deals:** every block and bulk deal: who bought or sold, how many shares, at what price, and the value in crore (green buy, red sell).
  - **Delivery leaders:** stocks where far more buyers than usual kept their shares.
  - **Sector money flow:** each industry's money traded today vs its normal, and how many of its stocks rose.

**Each detailed comment covers:** what happened today, how unusual the volume was, delivery vs normal, the combined reading, comparison with the sector, the last month, any big deals, and what the numbers *can't* tell you. They describe patterns, not predictions.

**Try first:** open Pharma watch and read Cipla's comment, then go to Volume shockers and click the top stock to compare.

---

## Common problems

| Problem | Fix |
|---|---|
| `command not found` / `pythopn: command not found` | Check the spelling: `python`. On some systems use `python3` (or `py` on Windows). |
| `No module named ...` | Activate `.venv` first (see the top), or run `pip install -r requirements.txt` again. |
| `Address already in use` | That dashboard is already running in another terminal. Use it, stop it with `Ctrl+C`, or start with `--port 8090`. |
| A panel says "data unavailable: ..." | The data source didn't answer (internet, Yahoo rate limit, NSE not published yet). Wait a few minutes; the rest of the screen keeps working. |
| Big Money Tracker shows yesterday's date | Normal before NSE publishes the evening files. |
| Cipla desk says "Yahoo Finance (delayed)" | Angel One keys are missing or were refused. Check the four `ANGEL_*` lines in `api_keys.txt`, then restart the desk. |
| Charts empty on a weekday | Probably a market holiday (NSE or US); holidays aren't built into the session clocks. |
| Bot says the market is closed | Normal outside US hours: it replays the last session instead. |

Everything here is for learning and paper trading only. Nothing is investment advice.
