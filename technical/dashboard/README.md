# Live Market Dashboard

A local browser dashboard for learning how **NVDA**, its semiconductor/cloud peers, live news, and options move together.

## How to run

From the repository root:

```bash
python run_dashboard.py
```

Or from `technical/`:

```bash
python -m dashboard --port 8050 --no-open
```

## Layout

- **Header** — session badge (`PRE MARKET`, `REGULAR`, `AFTER HOURS`, `OVERNIGHT`, `CLOSED`), ET and local clocks, countdown to the next session boundary.
- **Ticker strip** — every universe ticker with price and day change. Click one to open it in the Chart tab.
- **Context tiles** — NVDA, QQQ, SPY, VIX (calm / normal / stressed), NVDA 21-day realised vol, RSI(14) and distance from SMA50.
- **Workspace** (tabs, so charts get full size instead of all being squeezed onto one screen). *Symbol* and *Timeframe* (1D 1-min, 5D 5-min, 1M 30-min, 6M/1Y daily) apply to every tab.
  - **Chart** — candles / line / area for the chosen symbol with toggles for volume, VWAP, SMA 20/50, previous close and session shading. Below it, the **stock profile**: day and 52-week range, extended-hours move, volume, move size in σ, 21-day vol, correlation to NVDA, beta to QQQ, RSI, distance from SMA50 (hover a label for a plain-English explanation).
  - **Peers** — small multiples: % change of every ticker on one shared scale, with NVDA as a grey reference line in each panel; plus a sortable table of all stats. Click a panel or row to chart it.
  - **Compare** — overlay NVDA and up to 4 others as % change from a common start, each line named at its end. A ticker keeps its colour while it is selected.
  - **Options** — NVDA expiry picker, ATM IV (ours vs Yahoo), straddle expected move, put/call ratios, volatility smile and near-ATM Greeks.
- **Side rail** — 60-day VIX and the news feed (All, or only headlines tagged with the current symbol).

Your choices (symbol, timeframe, overlays, tab, compare list) are remembered in the browser.

## Zoom and navigation

- **Scroll** to zoom, **drag** to pan, **double-click** to reset. The mode bar (top-right on hover) also has zoom, pan, reset and PNG export.
- **Range buttons** (15m, 30m, 1h, … / 1d, 1w, … / 1m, 3m, …) jump to the most recent bars.
- After any zoom the price axis re-fits to the bars on screen (`assets/autoscale.js`), so small recent moves are not flattened by the full-day range.
- Zoom survives the 30-second data refresh; changing symbol or timeframe starts a fresh view.

Every section has a **learn ↗** link to the matching concept note in `learning/`. Colours live in `theme.py` (neutral dark, one blue accent; up/down always shown with ▲▼ or a sign, never colour alone).

## Refresh rates

- **Clocks & countdown**: every 1 second
- **Prices, charts & snapshot table**: every 30 seconds (`config.REFRESH_PRICES_SECONDS`)
- **News feed**: every 300 seconds (`config.REFRESH_NEWS_SECONDS`)
- **Options chain, smile & Greeks**: every 300 seconds (`config.REFRESH_OPTIONS_SECONDS`)
- **5D / 1M bars**: every ~2 minutes
- **Daily history (1 year: vol, beta, corr, RSI, SMA50, 52-week range)**: cached for 1 hour

## Data limits & disclaimer

- **Yahoo Finance is unofficial** and may throttle or return empty frames transiently; failed panels show a clear `"data unavailable"` message instead of fabricated values.
- **Prices are ~1 minute delayed** and Yahoo does **not** supply overnight (21:00–04:00 ET) bars.
- **Options chains are ~15 minutes delayed** and Yahoo provides no Greeks (all Greeks and our IV column are computed by `options/black_scholes.py`).
- **Education / paper analysis only** — not financial advice and contains no real-money trading code.
