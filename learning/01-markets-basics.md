# 01 — Markets Basics

In one sentence: Prices come from an auction between buyers and sellers in an order book, and clean bar data plus realistic fill assumptions matter more than any strategy formula.

## Why it matters

Before measuring NVDA's returns or building a paper bot, you have to know what a single price bar actually represents. On **June 10, 2024**, NVDA began trading on a split-adjusted basis after a **10-for-1 stock split** (record date June 6; extra shares distributed after the close on June 7). If your dataset mixes raw pre-split prices near $1,200 with post-split prices near $120, every indicator and return calculation breaks with a fake −90% crash.

## Core ideas

- **Stock & exchange:** A stock represents fractional ownership of a company. Electronic exchanges match buy and sell orders using strict price-time priority.
- **Order book:** A live ledger of resting **bids** (highest prices buyers will pay) and **asks** (lowest prices sellers will accept). Every trade executes when an order crosses the opposite side.
- **Bid-ask spread:** The gap between the best ask and best bid. Liquid names like NVDA and QQQ usually have tight spreads (a penny or a few basis points) during regular hours, but spreads widen sharply at the open, close, and around earnings.
- **Market vs limit orders:** A **market order** buys/sells immediately at available book prices (fast fill, uncertain price). A **limit order** sets a maximum buy or minimum sell price (price control, uncertain fill).
- **Regular trading hours & DST:** Regular cash session is **9:30–16:00 ET** (Monday–Friday, excluding exchange holidays). Because ET shifts between **EST (UTC−5)** and **EDT (UTC−4)** for daylight saving time, always store timestamps in **UTC** and convert using an IANA timezone (`America/New_York`), never a fixed offset.
- **OHLCV bars:** Raw trades are summarized into Open, High, Low, Close, and Volume for a time bucket (e.g., 1 min, 1 day). Inside a bar you lose the exact order in which H and L happened.
- **Adjusted prices:** Historical bars are retroactively scaled for splits (and, in total-return series, dividends) so returns reflect actual shareholder value rather than mechanical share-count changes.
- **Why paper-trading fills are optimistic:** Simulators often fill at the last trade or midpoint with zero latency, infinite liquidity, and no market impact. In real markets you pay the spread, move thin books, and miss limit fills when price touches your level without clearing the queue ahead of you.

## 23/5 trading sessions (since December 2026)
Nasdaq and NYSE Arca now trade from Sunday 21:00 ET to Friday 20:00 ET, pausing 20:00–21:00 ET Monday to Thursday. Every bar gets a session label:

| Session | ET | What it's like |
|---|---|---|
| `overnight` | 21:00–04:00 (ATS venues from 20:00) | Very thin volume, wide spreads, limit orders only, ±20% price band |
| `pre_market` | 04:00–09:30 | Reacts to overnight news; still thin |
| `regular` | 09:30–16:00 | Official open and close, most of the volume: **our core statistics use only these bars** |
| `after_hours` | 16:00–20:00 | Earnings are often released here, so big jumps can happen |

- **Trade date:** evening overnight trading counts toward the *next* day (Sunday 22:00 ET is part of Monday).
- **Your local time:** these windows move by one hour when US clocks change, unless your country changes clocks on the same dates. Run `python -m utils.sessions` in `technical/` to see them in your time zone.

## Key formulas

- **Bid-ask spread and relative spread:**
  $$s = P_{\text{ask}} - P_{\text{bid}}, \qquad s_{\text{rel}} = \frac{P_{\text{ask}} - P_{\text{bid}}}{P_{\text{mid}}}, \qquad P_{\text{mid}} = \frac{P_{\text{bid}} + P_{\text{ask}}}{2}$$
  - $P_{\text{bid}}, P_{\text{ask}}$: best resting buy and sell prices.
  - $P_{\text{mid}}$: midpoint between bid and ask.
- **Split adjustment for a $k$-for-1 split** (e.g., $k = 10$ for NVDA in June 2024):
  $$P_{\text{adj}} = \frac{P_{\text{raw}}}{k}, \qquad V_{\text{adj}} = k \cdot V_{\text{raw}}$$
  - Note that dollar volume stays unchanged: $P_{\text{adj}} V_{\text{adj}} = P_{\text{raw}} V_{\text{raw}}$.
- **Approximate one-way crossing cost** (market order vs midpoint):
  $$c_{\text{1-way}} \approx \frac{s_{\text{rel}}}{2} + \text{slippage} + \text{fees}$$
  - $s_{\text{rel}}/2$: half-spread paid to cross from midpoint to ask (buy) or bid (sell).

## Common traps

- **Hardcoding UTC offsets:** Using `UTC−5` year-round shifts session opens by one hour from March to November during EDT.
- **Unadjusted splits:** Mixing raw and split-adjusted OHLCV turns NVDA's June 2024 split into a fake −90% loss (and breaks TSM/AVGO/AMZN splits too).
- **Assuming `Close` is tradable:** Backtesting fills at the exact close that triggered the signal is look-ahead bias unless you actually trade at the closing auction.
- **Ignoring queue priority:** Assuming a limit buy fills the instant `Low <= limit_price` overstates simulated profits.
- **Mixing extended hours into daily bars:** Pre-market and after-hours prints are thin and carry wide spreads, distorting volatility and opening gaps.

## Try this together

1. NVDA's pre-split close on June 7, 2024 was roughly $1,208.88. If the market opens unchanged on June 10 after the 10-for-1 split, what are the adjusted price and relative volume multiplier? If you held 3 shares before the split, how did your total value change?
2. A quote for a semi stock shows bid `$150.00` and ask `$150.06`. Compute the dollar spread, midpoint, and relative spread in basis points ($1\text{ bp} = 0.01\%$). If you buy with a market order and immediately sell with a market order, how much do you lose per share?
3. If your local clock does not observe DST, how does your local time for the 9:30 ET open change between January and July?

## Read / watch more

- [Investor.gov — Investing Glossary](https://www.investor.gov/introduction-investing/investing-basics/glossary) — Plain-language SEC definitions of bid, ask, market order, limit order, and stock splits.
- [Wikipedia — Order book](https://en.wikipedia.org/wiki/Order_book) — Clear overview of how resting bids and asks match and create depth.
- [Wikipedia — Bid–ask spread](https://en.wikipedia.org/wiki/Bid%E2%80%93ask_spread) — Why spreads exist and what makes them widen during volatile news.
- [Wikipedia — Open-high-low-close chart](https://en.wikipedia.org/wiki/Open-high-low-close_chart) — How individual trades roll up into OHLCV bars and what information is lost.
- [Wikipedia — Stock split](https://en.wikipedia.org/wiki/Stock_split) — Mechanics of forward splits and why share price scales inversely with share count.
- [yfinance documentation](https://ranaroussi.github.io/yfinance/) — Reference for auto-adjustment flags and historical bar intervals.

## In our code
Sessions and trade dates: `technical/utils/sessions.py`. 
Data ingestion and market-hours checks feed into `technical/analyser/` (market analyser) and `technical/bot/` (paper bot).
