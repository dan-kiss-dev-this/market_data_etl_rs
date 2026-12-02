# S&P 500 RS Ratings

Daily IBD-style relative-strength ratings for S&P 500 companies, computed from Massive price data.

## Language

**Trading day**:
A weekday on which the US stock market was open. Market holidays are weekdays but not trading days.
_Avoid_: Market day, business day

**Daily refresh**:
The scheduled, unattended ETL run that brings prices and ratings up to the latest trading day Massive has published.
_Avoid_: ETL update, nightly job, market-close update

**Backfill**:
An ETL run that fetches many trading days of history at once, such as the first run or a gap of several days.
_Avoid_: Initial load, full load

**Rated date**:
The latest trading day that has RS Ratings.
_Avoid_: Last updated, as-of date

**Leader**:
One of the 50 highest-rated companies across the whole S&P 500 on the rated date. A sector filter never makes a company a Leader.
_Avoid_: Top stock, top pick

**Blurb**:
A short AI-written explanation of why a Leader is leading, as of one rated date.
_Avoid_: Brief, summary, report, research note

**Blurb run**:
A manual run that writes a Blurb for each current Leader. It is separate from the daily refresh.
_Avoid_: Research job, brief run

**Catalyst**:
A specific, dated event in the news that plausibly explains a Leader's move, such as a product launch, an earnings beat or a major contract. A plain analyst rating change is not a Catalyst.
_Avoid_: Driver, trigger

**Market condition**:
The state of the S&P 500: Strong market, Normal market or Shaky market.
_Avoid_: Market direction, market trend, regime, market status

**Strong market**:
The Market condition when the S&P 500 is above rising 50- and 200-day averages, with the 50-day above the 200-day. Pullbacks are shallow and bought fast, and it makes new highs after confirming rallies.
_Avoid_: Uptrend, bull market

**Normal market**:
The Market condition when the S&P 500 is neither a Strong market nor a Shaky market. It is usually above the 200-day and mostly above the 50-day, but advancing unevenly. Pullbacks happen, and some breakouts work while others fail.
_Avoid_: Under pressure, choppy, sideways

**Shaky market**:
The Market condition when the S&P 500 is below its 200-day average, below a falling 50-day average, or repeatedly failing at the 50-day. Rallies fade quickly and breakdowns hit new lows.
_Avoid_: Downtrend, bear market, correction

**Breadth**:
The share of S&P 500 companies whose latest close is above their own 50-day average. Companies with fewer than 50 closes are left out. It is shown next to the Market condition for context only and does not decide it.
_Avoid_: Market breadth, participation, advance-decline

**50-day average volume**:
A ticker's average daily share volume over the 50 trading days before the rated date, leaving out the rated date itself. It's shown as 50DayVol in the leaders table, and 1.4 times it is the High volume threshold in the AI Researcher.
_Avoid_: ADV, avg volume

**2-year high close**:
A ticker's highest daily close in the stored history, which goes back about 2 years, with its date. In chat it answers "all-time high" and "past year high" questions, and the reply says it covers only the last 2 years.
_Avoid_: All-time high, ATH

**Chat allowance**:
The messages a visitor can still send the AI Researcher today: 5 per visitor per UTC day, within a site-wide cap of 100. Only Leaders can be chatted about.
_Avoid_: Quota, credits
