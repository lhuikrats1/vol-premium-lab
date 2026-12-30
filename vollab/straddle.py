"""Everything about one trade: choosing the straddle, hedging it, and working out its return."""
import numpy as np
import pandas as pd

SPLIT_RATIOS = [1.5, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50]
BIG_MOVE = 0.25  # log move above which we ask "was that a split?" (a 3:2 split is 0.41)


def delta_neutral_weights(c_delta, p_delta):
    """How many calls and puts to hold so the position has zero delta. Weights add to 1."""
    wc = -p_delta / (c_delta - p_delta)
    return wc, 1 - wc


def pick_straddles(quotes, spots):
    """For each stock pick the strike closest to spot that has both a call and a put quoted."""
    legs = quotes.pivot_table(index=["act_symbol", "expiration", "strike"], columns="call_put",
                              values=["bid", "ask", "delta", "vol"]).dropna()
    legs.columns = [f"{'c' if cp == 'Call' else 'p'}_{field}" for field, cp in legs.columns]
    legs = legs.reset_index()
    legs["spot"] = legs.act_symbol.map(spots)
    legs = legs.dropna(subset=["spot"])
    legs["dist"] = np.log(legs.strike / legs.spot).abs()
    return (legs.sort_values(["dist", "strike"]).groupby("act_symbol").head(1)
            .sort_values("act_symbol").reset_index(drop=True))


def straddle_returns(t, cost, commission=0.0):
    """Return of a long and of a short straddle held to expiry, as a fraction of its mid price.

    cost        0 = trade at mid, 1 = cross the full spread (buy at ask, sell at bid)
    commission  dollars per contract (one contract = 100 shares)
    """
    wc, wp = delta_neutral_weights(t.c_delta, t.p_delta)
    mid = wc * (t.c_bid + t.c_ask) / 2 + wp * (t.p_bid + t.p_ask) / 2
    half_spread = wc * (t.c_ask - t.c_bid) / 2 + wp * (t.p_ask - t.p_bid) / 2
    fee = cost * half_spread + commission / 100
    payoff = wc * (t.spot_T - t.strike).clip(lower=0) + wp * (t.strike - t.spot_T).clip(lower=0)
    return pd.DataFrame({"long": (payoff - mid - fee) / mid, "short": (mid - fee - payoff) / mid})


def split_factor(spots, hv):
    """Combined split ratio along one stock's price readings (10 = a 10-for-1 split, 1 = none).

    A split and a crash both look like a sudden drop. The difference is realized vol: the vendor's
    HV (a 30-day close-to-close vol) is split-adjusted, so a split leaves it flat, while a real
    move has to show up in it. Spread a move m evenly over n of the 30 days and HV is still at
    least |m| * sqrt(252 / 30 / n). If HV is well under that, the jump didn't really happen:
      - near a clean ratio: it's a split, return the ratio
      - otherwise: spin-off or reused ticker, return NaN (this trade can't be settled)
    """
    total = np.log(spots.iloc[-1] / spots.iloc[0])
    if abs(total) <= BIG_MOVE:                   # nothing to explain
        return 1.0
    factor = 1.0
    ratios = np.array(SPLIT_RATIOS + [1 / r for r in SPLIT_RATIOS])
    moves = np.log(spots).diff()
    previous = spots.index.to_series().shift()
    for day, m in moves[moves.abs() > BIG_MOVE].items():
        trading_days = max(1, np.busday_count(previous[day].date(), day.date()))
        least_possible_hv = abs(m) * np.sqrt(252 / 30 / trading_days)
        hv_after = hv.loc[day:].iloc[:2].max()   # this reading or the next, in case HV lags a day
        if not hv_after < 0.6 * least_possible_hv:
            continue                             # HV saw it, so it was real
        leftover = np.abs(m + np.log(ratios))
        if leftover.min() > 0.12:
            return np.nan
        factor *= ratios[leftover.argmin()]
    if factor != 1 and abs(total + np.log(factor)) >= abs(total):
        return np.nan                            # the "fix" made things worse: bad data
    return factor
