# Edge hunt: rules, written before any of it was run

**Date:** 2026-12-26. **Status:** frozen.

**Question:** is there anything a small trader can do that makes money after costs, *beyond* what just holding
the market pays?

## Why so strict
Try 13 useless ideas and there's about a 50% chance that at least one looks good at the usual 5% level. So:
1. The ideas are fixed now. Each comes from published research, with standard settings. No tuning.
2. Every idea is first judged on the **older** data only.
3. The bar is raised for having 13 tries: t >= 2.67 (5% one-sided, divided by 13).
4. Survivors get **one** look at the newer data. With k survivors they need p < 5% / k there, after costs.

**The score** is alpha: the return left after removing whatever comes from simply being exposed to the market
(regression on the benchmark, Newey-West t-stat). Going up because stocks went up is not a win.

## League A: SPY timing (daily, 1993 to 2026). Older data: to end 2012. Newer: from 2013
Cost 1 basis point per side. Decisions made on a close are filled at the **next open**, except A1 and A5, where
the schedule is known in advance. Idle money earns the fed funds rate.

| # | Idea | Rule |
|---|---|---|
| A1 | Overnight drift | Buy every close, sell the next open |
| A2 | 10-month trend (Faber 2007) | In SPY when the month-end close is above its 10-month average, else cash |
| A3 | Volatility targeting (Moreira & Muir 2017) | Size = 15% / 21-day vol, max 1.5x, set monthly |
| A4 | Buy the dip (Connors RSI-2) | Buy when RSI(2) < 10 and price > 200-day average; sell when close > 5-day average |
| A5 | Turn of the month (McConnell & Xu 2008) | Long from the second-last close of the month to the third close of the next |
| A6 | Variance premium (Bollerslev et al. 2009) | In SPY when VIX minus 21-day vol is above its 1-year median, else cash |

## League B: stocks picked by what their options say (weekly, about 1,500 names). Older: Jan 2020 to Jun 2023. Newer: from Jul 2023
Signal from the last quotes **before** Friday (usually Wednesday). Buy at Friday's price, hold a week.
Long the top 10%, equal weight, against the equal-weight average of all names. Long side only, because the short side
is where shares are hard and expensive to borrow. Cost 5 basis points per side. Price >= $5.

| # | Idea | Buy stocks with |
|---|---|---|
| B1 | IV spread (Cremers & Weinbaum 2010) | call IV well above put IV |
| B2 | Skew (Xing, Zhang & Zhao 2010) | the flattest put skew |
| B3 | IV vs HV (Bali & Hovakimian 2009) | implied vol high relative to realized |
| B4 | IV changes (An, Ang, Bali & Cakici 2014) | call IV rising more than put IV over 4 weeks |
| B5 | Low volatility | the lowest 1-year realized vol |
| B6 | Momentum | the best return from 12 months to 1 month ago |

## League C: SPY options with a capped loss (monthly, real quotes). Older: to end 2022. Newer: from 2023
| # | Idea | Rule |
|---|---|---|
| C1 | Put spread | 4 weeks out, sell the 30-delta put, buy the 10-delta put, hold to expiry. Cross the spread, $0.65 a contract. Return = P&L / max loss |

## Limits known in advance
- These ideas are famous, so I roughly know how some did before. That's why the newer data matters most.
- QQQ and NQ prices aren't available on the current FMP plan, so timing is tested on SPY.
- Stock prices are recovered from option greeks and exclude dividends. That understates B5 slightly.
