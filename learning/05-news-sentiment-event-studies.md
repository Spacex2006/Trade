# 05 — News, Sentiment, and Event Studies

In one sentence: To test whether headlines move NVDA beyond the broader market, align news timestamps strictly before the next tradable bar, remove duplicates, and measure abnormal returns around the event.

## Why it matters

Three recurring catalysts dominate NVDA headlines: **quarterly earnings** (revenue beat/miss and next-quarter guidance), **semiconductor export-control news** (restrictions or licensing changes on AI chips), and **hyperscaler capex announcements** (MSFT, AMZN, GOOGL, or META raising or cutting AI infrastructure budgets). A headline released at 16:20 ET after the bell cannot be traded on that day's 16:00 close—it must map to the *next* tradable session. Event studies separate NVDA's true news reaction from a day when QQQ simply rallied or sold off.

## Core ideas

- **News timestamps & look-ahead bias:** Always store publication time in UTC (`published_at`). Map each item to the **first bar that opens strictly after** the article was published—never to a bar that already closed or was underway when the headline hit.
- **Deduplication:** Wire services syndicate the same press release across dozens of outlets. Without deduplicating by URL, normalized title, or text similarity, one big headline gets counted 15 times and swamps the daily sentiment score.
- **Lexicon sentiment (VADER):** A rule- and dictionary-based scorer that outputs negative, neutral, positive proportions and a normalized **compound score** in $[-1, +1]$. It is fast, transparent, and needs no training—ideal for a first baseline.
- **Our finance fix:** `technical/news/sentiment.py` overrides VADER's scores for about 70 market words (beats, upgrade, approval, plunges, recall…) and sets topic words (cancer, tariffs, a bare "no") to neutral. Scores between −0.2 and +0.2 count as neutral. It's still a word list: the dashboard's dot shows the *tone of the words*, not whether the news is good for the stock.
- **Limits of VADER on financial news:** Built on social-media text, not earnings calls. It struggles with domain jargon ("short squeeze", "beat estimates but cut guidance", "liability", "margin compression"), sarcasm, and expectation gaps (a "strong" +40% revenue jump can still sell off if the market expected +50%).
- **Expected vs abnormal returns:** Raw return on an event day mixes company news with overall market movement. **Expected return** estimates what NVDA *would* have done given QQQ/SPY's move (using $\hat{\alpha}, \hat{\beta}$ fit *before* the event); **abnormal return** is the surprise left over.
- **Cumulative abnormal return (CAR):** Summing daily abnormal returns across an event window captures delayed reaction, drift, and partial reversal.
- **Event window `t-1` to `t+3`:** Day `t = 0` is the first regular trading session reacting to the event. Looking at `t-1` checks for pre-event leakage or positioning; `t+1..t+3` checks for post-event continuation or fade.

## Key formulas

- **VADER compound normalization:**
  $$c = \frac{x}{\sqrt{x^2 + \alpha_{\text{v}}}}, \qquad \alpha_{\text{v}} = 15$$
  - $x$: sum of adjusted word-valence scores in the text; $c \in (-1, +1)$ maps any text length onto a fixed scale.
- **Market-model expected return** ($\hat{\alpha}_i, \hat{\beta}_i$ estimated on a clean pre-event window, e.g., `[t-120, t-20]`):
  $$\hat{r}_{i,t} = \hat{\alpha}_i + \hat{\beta}_i \, r_{m,t}$$
  - $r_{m,t}$: benchmark return (e.g., QQQ or SPY) on day $t$.
- **Abnormal return (AR) on day $t$:**
  $$AR_{i,t} = r_{i,t} - \hat{r}_{i,t}$$
  - $r_{i,t}$: actual return of stock $i$ on day $t$.
- **Cumulative abnormal return (CAR) over window $[t_1, t_2]$** (e.g., `t-1` to `t+3`):
  $$\text{CAR}_i(t_1, t_2) = \sum_{t=t_1}^{t_2} AR_{i,t}$$
  - Averaging CAR across many similar events gives the CAAR (cumulative average abnormal return) to test if the pattern is systematic rather than one lucky day.

## Common traps

- **After-hours timestamp bug:** Attaching an earnings release at 16:20 ET to day `t`'s close makes your sentiment signal "predict" the exact move that already happened after hours.
- **Syndication inflation:** Counting 10 copies of the same wire-service blurb as 10 independent bullish signals.
- **Headline vs reality:** A bullish headline ("NVDA beats earnings") often coincides with a falling stock if forward guidance misses high expectations ("sell the news").
- **Contaminated estimation window:** Fitting $\hat{\beta}_i$ using days inside the event window (or right over a previous earnings shock) biases expected returns and distorts $AR_{i,t}$.
- **Tiny sample size:** Drawing sweeping rules from 2 or 3 NVDA earnings reports confuses random macro noise with an edge.

## Try this together

1. NVDA releases earnings on Wednesday at `16:20 ET`. Which date is `t = 0` for a daily OHLCV event study? If the stock gaps up +7% on Thursday while QQQ gains +1.5%, and NVDA's pre-event model has $\hat{\alpha} = 0$, $\hat{\beta} = 1.6$, what is Thursday's abnormal return?
2. Score these two headlines intuitively as VADER would vs how the market reacts: (a) *"Chipmaker delivers record revenue growth, guides below consensus"*, (b) *"Export-control fears ease slightly after agency review."* Where does a word-list scorer go wrong?
3. Two duplicate headlines arrive 4 minutes apart with slightly different punctuation and tracking query parameters in the URL. List two deterministic rules you would use to collapse them before scoring.

## Read / watch more

- [Wikipedia — Event study](https://en.wikipedia.org/wiki/Event_study) — Standard timeline diagram (estimation window, event window, AR, CAR).
- [Wikipedia — Sentiment analysis](https://en.wikipedia.org/wiki/Sentiment_analysis) — Compares lexicon-based scorers against machine-learning approaches and common errors.
- [VADER GitHub repository](https://github.com/cjhutto/vaderSentiment) — Original code, compound-score formula, and scoring heuristics directly from the source.
- [Wikipedia — Efficient-market hypothesis](https://en.wikipedia.org/wiki/Efficient-market_hypothesis) — Frames why public headlines are often priced in before retail-speed bots react.
- [MIT OCW 18.S096 — Topics in Mathematics with Applications in Finance](https://ocw.mit.edu/courses/18-s096-topics-in-mathematics-with-applications-in-finance-fall-2013/) — Free quantitative finance lectures covering statistical estimation and regressions.

## In our code

Headlines, tags and sentiment live in `technical/news/`. The dashboard's Chart tab draws each headline at the bar it was published in and each earnings date as an "E" line (`technical/dashboard/events.py`). Hover an "E" on the 1Y chart and compare the EPS surprise with the next session's move. Event-window (CAR) helpers are still planned.
