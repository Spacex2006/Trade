# Live Market Dashboard

A single-screen local browser dashboard for learning how **NVDA**, its semiconductor/cloud peers, live news, and options move together.

## How to run

From the repository root:

```bash
python run_dashboard.py
```

Or from `technical/`:

```bash
python -m dashboard --port 8050 --no-open
```

## What each panel shows

- **Header bar** — Current US exchange session badge (`PRE-MARKET`, `REGULAR`, `AFTER-HOURS`, `OVERNIGHT`, `CLOSED`), live ET and local clocks, and a countdown to the next session boundary.
- **Context KPI cards** — NVDA last price & % move, VIX level/change, QQQ & SPY changes, NVDA 21-day realised volatility vs ATM implied volatility, RSI(14), and % distance from the 50-day SMA.
- **NVDA 1-min chart** — Intraday candlesticks including pre-market and after-hours bars, shaded by session, with a regular-session VWAP line (resets each session so thin extended-hours trades do not distort it) and a previous-close reference.
- **VIX 30-day context** — Compact trend of expected 30-day S&P 500 volatility (broad market risk gauge).
- **Related stocks table** — Entire universe grouped by role (Core, Supply Chain, Hyperscalers, Benchmarks) showing last price, change %, extended-hours %, 21-day vol, move in sigmas, 60-day correlation with NVDA, beta to QQQ, RSI(14), and % from SMA50.
- **Intraday comparison chart** — Normalised % move vs previous close for NVDA (bold green), QQQ (dashed blue), and peers.
- **Live news feed** — Merged Yahoo Finance (plus optional Finnhub) headlines de-duplicated by title, tagged with catalyst categories, VADER sentiment dots, related ticker chips, and local publish timestamps.
- **Options & Greeks panel** — Expiry selector (defaults to nearest expiry ≥ 2 days out), ATM IV (computed with our Black-Scholes solver vs Yahoo's IV), expected move from the ATM straddle, put/call volume & OI ratios, volatility smile chart, and a near-ATM Greeks table.

Every panel includes a **ⓘ learn** link pointing to the matching concept note in `learning/`.

## Refresh rates

- **Clocks & countdown**: every 1 second
- **Prices, charts & snapshot table**: every 30 seconds (`config.REFRESH_PRICES_SECONDS`)
- **News feed**: every 300 seconds (`config.REFRESH_NEWS_SECONDS`)
- **Options chain, smile & Greeks**: every 300 seconds (`config.REFRESH_OPTIONS_SECONDS`)
- **Daily history (vol, beta, corr, RSI, SMA50)**: cached for 1 hour

## Data limits & disclaimer

- **Yahoo Finance is unofficial** and may throttle or return empty frames transiently; failed panels show a clear `"data unavailable"` message instead of fabricated values.
- **Prices are ~1 minute delayed** and Yahoo does **not** supply overnight (21:00–04:00 ET) bars.
- **Options chains are ~15 minutes delayed** and Yahoo provides no Greeks (all Greeks and our IV column are computed by `options/black_scholes.py`).
- **Education / paper analysis only** — not financial advice and contains no real-money trading code.
