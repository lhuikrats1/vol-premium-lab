# Vol Premium Lab

Can you still earn the option volatility premium after paying real trading costs?

*Part 2 is in [EDGE_HUNT.md](EDGE_HUNT.md): 13 published strategies, tested to see if anything beats the market.*

**Question:** options usually cost more than the movement they end up covering. If you pay the
bid/ask spread like a normal person, can you keep that premium?

**Answer: no.** Tested on real quotes: 72,262 US stock straddles ranked over 80 months, Jun 2019 to Oct 2026.

![Then vs now](figures/1_then_vs_now.png)

## The test
Each month, rank about 900 stocks by how cheap their options look: past-year realized vol divided by
implied vol. Buy straddles on the cheapest 10%, sell them on the most expensive 10%, hold to expiry.
The idea is from Goyal & Saretto (2009). The rules and the pass mark were fixed in
[DESIGN.md](DESIGN.md) before any return was computed.

| Long-short, average per month | Return | t-stat | Pass mark | Verdict |
|---|---|---|---|---|
| At mid prices (does the effect exist?) | +3.9% | 1.3 | t > 2 | Fail |
| After spread and fees (can you keep it?) | -14.7% | -5.2 | t > 2 | Fail, badly |

Returns are a share of the premium traded on each side, not of account size.

## What the numbers say
1. **The spread is the whole story.** The typical stock straddle has a spread of 24% of its price
   (14% after filters). You break even only if you pay less than about 18% of the spread, fees included.
   For SPY the spread is 0.4%.
2. **The mid-price "edge" is mostly one month.** Feb to Mar 2020 made +158%. Without the best 3 of 80
   months the average falls from 3.9% to 0.3%. *(Exploratory: I looked at this after seeing the result.)*
3. **It fails in every cut.** Both halves of the sample, earnings-heavy months, quiet months, and the
   tightest-spread third of stocks all lose money after costs.
4. **Selling SPY vol wins 60% of months and still isn't a clear edge.** Implied beat realized on 68% of days,
   but one month lost 865% of the premium collected. Average: +3.5% a month, t = 0.3. Leave that month
   out and it looks like +14%, which is how people talk themselves into this trade.

![Cost paths](figures/2_cost_paths.png)
![SPY](figures/3_spy_short_straddle.png)

## Run it
```
pip install -r requirements.txt
python3 -m pytest          # 61 tests, no data needed
python3 1_extract.py       # builds data/ from the DoltHub options database (needs dolt)
python3 2_backtest.py      # all results
python3 3_charts.py        # charts
```

## Read the code in this order
1. `vollab/pricing.py`: put-call parity. The database has no stock prices, so they are backed out of the options.
2. `vollab/straddle.py`: delta-neutral weights, the return of one trade, telling a split from a crash.
3. `vollab/portfolio.py`: buckets, and a t-stat that isn't fooled by correlated months.
4. `vollab/backtest.py`: the test itself, about 50 lines.

## Next questions
1. **Swap the signal.** In `eligible()`, replace `hv_1y` with `hv` (last 30 days). Better or worse? That is
   two tests on the same data, so should the pass mark still be t > 2?
2. **Trade passively.** Call `run(trades, 0.25)`: you get filled near mid. What does that quietly assume about
   *which* orders get filled? 
3. **Delta-hedge SPY.** Holding to expiry bets on where SPY ends up. Rehedging every reading bets on how much it
   moves. `data/spy_daily.csv.gz` has price and vol to start with. Does the t-stat improve?

## Who did what

This is an AI-assisted project. Claude wrote most of the code, ran the tests and drafted this page. I set the questions, and I use the project to learn how a strategy is tested properly.

## How far to trust it
- **Recovered prices:** checked against SPY's real closes on 1,309 days. Typical error 0.07%, 99% within 0.8%,
  worst 2.4%.
- **Bugs caught on the way:** the first split detector "corrected" the COVID crash as if it were 29 stock splits,
  which would have flattered every option seller. There's a regression test for it now.
- **By hand:** three corporate actions (XOP, IR, SITC) are set manually in `1_extract.py`.
- **Not an exact copy of the paper:** different stocks, filters and vol data, so compare the size of the numbers, not
  the decimals. The paper's figures are from a 2007 draft.
- **Left out:** margin on short options (makes it worse), early exercise, and dividends (small, hit both sides).
- **Gaps:** 8 of 92 months are skipped because the database has no quotes on the entry or expiry day.
- 80 months is short for returns this wild. A small real effect at mid prices can't be ruled out.

Data: DoltHub `post-no-preference/options`. Fed funds rate: FMP. The market data isn't included in this repository, so the scripts need it rebuilt first.
This is research, not investment advice.
