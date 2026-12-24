# 11 — Volume, Delivery, and Big Deals (Reading the Whole Market)

In one sentence: Price tells you *where* a stock went; volume, delivery % and bulk/block deals tell you *how much money* moved it and *who* was likely behind it, which is what the Big Money Tracker shows for every NSE stock each evening.

## Why it matters

A 3% rise on a quiet day and a 3% rise on ten times the normal volume are different events. The first can be a few small orders; the second means a lot of capital changed its mind. Indian markets publish two extra clues most markets don't: **delivery %** (how much buying was kept, not day-traded) and named **bulk and block deals** (who bought or sold large stakes). Run `python run_bigmoney.py` and the "How to read this" box; this note explains every number on that screen.

## Core ideas

- **Volume vs normal:** Shares traded today divided by the average of the *previous* 20 trading days. Today is excluded, so a spike can't inflate its own baseline. 2× or more is what puts a stock on the "Volume shockers" list. On 23 Dec 2026 Atul Auto traded **227×** normal while Cipla traded **1.18×**.
- **Turnover (₹ crore):** Shares × price, the *money* traded. 1 crore = 100 lakh = ₹1,00,00,000. Use turnover to filter out tiny stocks: 100× normal volume on ₹20 lakh of trading means little.
- **Delivery %:** The share of traded shares that buyers took into their demat accounts and kept past the day, instead of squaring off the same day. India settles **T+1**, so delivered shares really change hands. Compare a stock's delivery with *its own* 20-day normal: Cipla's usual is about 57%; on 23 Dec it was 37%.
- **The four combinations the tracker reads:**
  - High volume, price up, high delivery: often described as **accumulation**, buyers building positions.
  - High volume, price down, high delivery: holders exiting, and buyers on the other side keeping the shares.
  - High volume, low delivery: a **traders' day**, which often fades. This was most of 23 Dec's shockers, e.g. Natco Pharma at 6.8× volume with 15% delivery.
  - Normal volume: the price move carries less weight, whichever way it went.
- **Bulk deal:** Any client's trades in a stock that add up to more than **0.5% of the company's shares** in one day. Brokers must report them, so NSE publishes the client name, side, quantity and price.
- **Block deal:** A single very large trade, with a high minimum size set by SEBI, done in short special trading windows. These are usually institutions, promoters or group companies moving stakes. On 23 Dec Reliance bought ₹1,779 Cr of Network18 this way, while several holding companies sold the same shares at the same price. Matched trades like that are often a reshuffle between related firms, not "smart money" spotting a bargain: check the company's exchange announcement before reading anything into it.
- **Sector money flow:** Add up turnover for every Nifty 500 stock in an industry and compare it with its 20-day normal. If 1.3× normal flows into autos while IT is at 0.5×, money is rotating between sectors.
- **Market breadth:** How many stocks rose vs fell (812 vs 611 on 23 Dec). An index can rise on a few heavyweights while most stocks fall. Breadth shows that.
- **Corporate actions:** A split or bonus changes the share count overnight. Bosch's 23 Dec file shows ₹54,735 → ₹2,815, which looks like a 94% crash on about 100× normal volume. NSE's daily price limits are at most 20%, so the tracker flags any gap over 25% and only measures "normal" volume from after the split.

## Key formulas

- **Volume ratio** (today $t$, prior 20 sessions):
  $$VR_t = \frac{V_t}{\frac{1}{20}\sum_{i=1}^{20} V_{t-i}}$$
- **Delivery %** and its change vs normal:
  $$D_t = 100 \times \frac{\text{delivered qty}_t}{\text{traded qty}_t}, \qquad \Delta D_t = D_t - \frac{1}{20}\sum_{i=1}^{20} D_{t-i}$$
  - The tracker treats $\Delta D \ge +10$ points as "more investor buying" and $\le -10$ as "more day-trading".
- **Deal value in crore:**
  $$\text{Value (₹ Cr)} = \frac{\text{quantity} \times \text{price}}{10^7}$$
  - Example: 1,00,00,000 shares at ₹50 = ₹50 Cr.
- **Sector flow ratio:** $\sum \text{turnover}_{\text{today}} \,/\, \sum \overline{\text{turnover}}_{20d}$ over the industry's stocks.

## Common traps

- **"Big volume = price will rise":** Volume shows that something happened, not which way the price goes next. Most of 23 Dec's top shockers were low-delivery traders' days.
- **Judging delivery % in absolute terms:** 40% is high for a heavily traded large cap and low for a sleepy small cap. Always compare with the stock's own normal.
- **Treating every block deal as conviction:** Promoter reshuffles, group restructurings and index-fund rebalancing produce huge block deals that say nothing about value.
- **Ignoring corporate actions:** Unadjusted daily files make splits look like crashes and bonus issues look like volume explosions.
- **Reading today's file at 11 am:** NSE publishes these files after the close, usually by evening. Before that, the tracker is showing the *previous* trading day. Check the date in the header.
- **Including ETFs:** Index funds trade in the same "EQ" series, often with 90%+ delivery. The tracker drops anything not on NSE's list of listed companies.

## Try this together

1. A stock's 20-day average volume is 2,00,000 shares and today it traded 9,00,000, up 4%, with 72% delivery against a usual 48%. Compute the volume ratio and the delivery change. Which of the four combinations is it? (Answers: 4.5×, +24 points, accumulation pattern.)
2. A client bought 15,00,000 shares at ₹820 in a bulk deal. What is the value in crore? If the company has 25 crore shares, how much of it was this? (Answers: ₹123 Cr, 0.6%.)
3. Open the tracker's **Pharma watch** tab. Find one healthcare stock whose price rose on normal volume and one on unusual volume. Expand both comments and explain to each other why traders would treat them differently.

## Read / watch more

- [Wikipedia — Volume (finance)](https://en.wikipedia.org/wiki/Volume_(finance)) — Why volume confirms or questions a price move.
- [Wikipedia — On-balance volume](https://en.wikipedia.org/wiki/On-balance_volume) — A classic indicator that adds up volume on up days and subtracts it on down days.
- [Wikipedia — Block trade](https://en.wikipedia.org/wiki/Block_trade) — What block trades are and why they are handled separately.
- [NSE — Bulk and block deals](https://www.nseindia.com/report-detail/display-bulk-and-block-deals) — The exchange's own daily deal reports (open in a browser).
- [Wikipedia — Market breadth](https://en.wikipedia.org/wiki/Market_breadth) — Advancers vs decliners and why the index can mislead.
- [Wikipedia — Stock split](https://en.wikipedia.org/wiki/Stock_split) and [Crore](https://en.wikipedia.org/wiki/Crore) — Corporate actions and Indian number units.

## In our code

The Big Money Tracker is in `technical/bigmoney/`:
- `nse_files.py` downloads and caches NSE's public files.
- `signals.py` holds the volume ratio, readings, corporate-action check, delivery leaders and sector flows.
- `explain.py` writes the detailed expandable comments.
- `watch.py` builds the Pharma watch tab.

The Cipla desk shows the same delivery figures for Cipla (`technical/cipla_dashboard/delivery.py`). Tests with hand-checked values are in `technical/tests/test_bigmoney.py`.
