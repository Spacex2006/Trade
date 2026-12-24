# 10 — A Second Market: Cipla on the NSE

In one sentence: The same tools (returns, volatility, beta, drawdown) work on any stock, but the market around it (hours, currency, costs, benchmarks and what moves the price) has to be set up again from scratch.

## Why it matters

Everything so far has been built around NVDA, a US chip stock. Cipla is an Indian pharmaceutical company listed on the **National Stock Exchange of India (NSE)**. Running the same analysis on it is a good test of whether we understand *why* each number exists, and not just how to read it off the NVDA dashboard. Run it with `python run_cipla.py`. The NVDA tools are untouched.

## Core ideas

- **Different session, no daylight saving:** NSE trades 09:15–15:30 India Standard Time (UTC+05:30), with a pre-open auction from 09:00. India has no daylight saving, so the session is always 03:45–10:00 UTC. There is no 23/5 overnight trading. We still store every timestamp in UTC.
- **Different currency:** Prices are in rupees (₹). Returns, volatility and beta don't depend on the currency, but comparing a ₹1,500 Cipla share with a $180 NVDA share directly means nothing. Compare returns, never raw prices.
- **Different benchmark:** Beta is measured against the **Nifty 50** (`^NSEI`), not QQQ. The **Nifty Pharma** index (`^CNXPHARMA`) is the sector benchmark. **India VIX** plays the role of ^VIX.
- **Different drivers:** Cipla makes mostly generic medicines. A large part of its profit comes from US generics, so **US FDA** inspections matter a lot. A "Form 483" (inspection observations), a warning letter or an import alert on a plant can move the stock more than its quarterly results. Domestic drug price controls and generic launches (first-to-market generics carry high margins for a few months) are the other big catalysts.
- **Defensive sector:** People buy medicines in recessions too, so pharma is called *defensive*. In numbers, that should mean beta below 1 and smaller drawdowns than the Nifty 50. The report lets us check whether that is actually true instead of assuming it.
- **Stock vs sector:** The **relative strength** chart divides Cipla by Nifty Pharma. If both fall 10%, the ratio stays flat: the news was about the sector. If Cipla falls and the ratio falls with it, the news was about Cipla.
- **Settlement and costs:** Indian equities settle **T+1** (the trade completes the next business day). Delivery trades pay **Securities Transaction Tax (STT)** on both buy and sell, plus exchange fees, stamp duty and GST on fees. Any paper strategy has to beat buy-and-hold *after* these costs.
- **Adjusted vs raw prices:** Yahoo Finance's daily bars are adjusted for splits and dividends. Broker candle data (Angel One) is generally the raw traded price. Mixing the two puts a fake "drop" on every dividend date. That's why the report uses Yahoo for history and Angel One only for live and intraday prices.

## Key formulas

- **Relative strength**, with both series rebased to 100 at the start:
  $$RS_t = 100 \times \frac{P^{\text{Cipla}}_t / P^{\text{Cipla}}_0}{P^{\text{index}}_t / P^{\text{index}}_0}$$
- **Equal-weight peer index** (each peer rebased first, so a ₹6,000 share doesn't outweigh a ₹600 one):
  $$\text{Peer}_t = \frac{1}{N}\sum_{i=1}^{N} 100 \times \frac{P^{i}_t}{P^{i}_0}$$
- **Beta to the Nifty 50** (same formula as note 04, different benchmark):
  $$\beta = \frac{\operatorname{Cov}(r^{\text{Cipla}}, r^{\text{Nifty}})}{\operatorname{Var}(r^{\text{Nifty}})}$$

## Common traps

- **Ignoring the calendar:** Indian market holidays differ from US ones. Correlating Cipla with a US stock day by day lines up the wrong days. Keep Cipla's comparisons inside the Indian universe.
- **Ex-dividend "crashes":** On raw prices, a ₹13 dividend looks like a ₹13 loss. Use adjusted closes for returns.
- **Price bands:** Many NSE stocks have daily price limits (circuits). Stocks in the futures & options segment, Cipla among them, use wider dynamic bands instead. A limit move can make a stop-loss order impossible to fill.
- **A broker API is not a paper account:** Angel One's API connects to a real brokerage account. In this project it is used **only to read prices**. All trading stays in `SimulatedBroker`.

## Try this together

1. Open the report's summary table. Is Cipla's beta to the Nifty 50 below 1? Is its maximum drawdown smaller than the Nifty's? Does "defensive" hold up over this window?
2. Cipla falls 4% in a day while Nifty Pharma falls 1%. Roughly how much does the relative-strength line move? Was this sector news or Cipla news?
3. Find one recent US FDA headline about any of the six pharma stocks and look at that day on the relative-strength chart. Did the stock move against its sector?
