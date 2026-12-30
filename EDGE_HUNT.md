# Edge hunt: does anything beat the market after costs?

**Answer: nothing I can prove.** 13 published ideas went in, 1 survived the older data, and it missed the pass mark on data it
had never seen. Rules and pass marks were fixed first in [EDGE_HUNT_DESIGN.md](EDGE_HUNT_DESIGN.md).

![Scoreboard](figures/4_scoreboard.png)

## The one that nearly made it: buying dips
Buy SPY when RSI(2) drops below 10 while price is above its 200-day average. Sell when it closes above its 5-day average.

| After costs | 1994 to 2012 | 2013 to 2026 (unseen) |
|---|---|---|
| Trades | 145 | 118 (about 8 a year) |
| Winners | 77% | 71% |
| Average trade | +0.70% | +0.37% |
| Worst trade | -9.4% | -4.5% |
| Edge beyond market exposure | 4.4% a year | 1.1% a year |
| t-stat / pass mark | 3.39 / 2.67 | **0.82 / 1.64, fail** |

![Dip buying](figures/5_dip_buying.png)

**Why it isn't simply dead** *(exploratory: checked after the fail)*. The design fills orders at the next open. Filling at the
close instead gives 2.4% a year and t = 1.76 on the newer data, which would have passed. Picking the version that passes
after seeing both is exactly how people fool themselves, so this is a lead, not a win. With 8 trades a year, live
testing would take years to settle it.

## What the rest says
- **Trend following** (10-month average) was second: 4.5% a year, t = 2.1. Not enough for 13 tries, so its newer data stays unopened.
- **Overnight drift** is real before costs, but trading twice a day eats it: 0.3% a year left.
- **All six stock-picking signals failed**, option-based ones included. Only 3.5 years of older data, so small edges could hide.
- **SPY put spreads** won often, but that was mostly market exposure (beta 3.0), not an edge.

## What did win
Just holding SPY. From 1994 to 2026, $1 became about $28 with dividends (10.6% a year). It also fell 55% along the way.
That's the benchmark any strategy, including a day-trading one, has to beat after costs.

## Run it
```
python3 5_edge_hunt.py                  # older data only
python3 5_edge_hunt.py --open-holdout   # also scores survivors on newer data
python3 6_edge_charts.py
python3 4_extract_weekly.py             # only to rebuild data/weekly (needs dolt)
```

## How far to trust it
- The dip-buying trades were recomputed with separate code: same 145 trades, same average.
- Fed pure noise, the judge "finds" an edge 5.2% of the time. It should be 5%.
- 39 of 495,197 weekly stock moves were bigger than realized vol allows (bad data, splits). They're dropped, except XOP, which is fixed by hand.
- These rules are famous. I knew roughly how some had done before I picked them.
- Not tested on QQQ or NQ: those prices aren't on the current FMP plan.
- Fed funds rates before 2019 are yearly averages, entered from memory and spot-checked against FMP for 2000 and 2008.

Data: DoltHub `post-no-preference/options`, FMP (SPY, VIX, fed funds). Research, not investment advice.
