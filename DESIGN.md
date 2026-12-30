# Design: written before any returns were computed

**Date:** 2026-12-26. **Status:** frozen. Anything added after seeing results is labelled "exploratory" in the README.

## Question
Options are usually priced for more movement than shows up (implied vol > realized vol).
Can someone who pays the bid/ask spread actually keep that premium?

## Data
Local clone of DoltHub `post-no-preference/options` (Feb 2019 to 18 Nov 2026): real bid/ask, IV and
delta for ~1,500 US stocks plus SPY, and a daily history of realized (HV) and implied (IV) vol per name.

## Primary test: cross-section of single stocks
Follows the idea in Goyal & Saretto (2009), "Cross-section of option returns and volatility".

| Choice | Fixed value |
|---|---|
| Entry | 4 weeks before each monthly (third-Friday) expiry, on that day's quotes |
| Signal | ln(HV_1y / IV). HV_1y = root-mean-square of the vendor's HV over the past 365 days (min. 20 readings) |
| Signal timing | Last reading **before** the entry date, so a noisy quote can't both create the signal and set the entry price |
| Trade | Delta-neutral ATM straddle, held to expiry, settled at intrinsic value |
| Filters (known at entry) | spot >= $5, both bids > 0, strike within 5% of spot, straddle spread <= 50% of mid |
| Portfolio | 10 equal-weight buckets. Long bucket 10 (cheap vol), short bucket 1 (expensive vol) |
| Return unit | P&L divided by the straddle's mid price |
| Costs | Buy at ask, sell at bid, plus $0.65 per contract |

**Pass/fail, decided now**
- H1, the effect exists: mean long-short return at mid prices > 0 with t > 2.
- H2, you can keep it: mean long-short return after costs > 0 with t > 2.
- "Tradable" needs H2. H1 alone means "real but not harvestable by a spread-payer".

## Secondary tests
1. SPY: implied vs next-month realized vol, and selling the ATM straddle every month.
2. Break-even: what fraction of the spread can you pay before the long-short profit is zero?
3. Stability: first half vs second half of the sample.
4. Earnings: compare expiry months whose holding window is full of earnings (Feb/May/Aug/Nov)
   with quiet ones (Jan/Apr/Jul/Oct). If the effect only lives in earnings months it's an earnings trade.
5. Liquidity: repeat on the tightest-spread third of names.

## Known traps and how they are handled
- **Spot price is not in the database.** Recovered from put-call parity.
- **Stock splits** would look like -90% crashes. Detected by comparing the move with that month's HV, then undone.
- **Names that vanish** (takeovers) are not silently dropped: settled at their last recoverable price.
- **Missing dates**: if there are no quotes on the entry or expiry date, the whole month is skipped for everyone.
