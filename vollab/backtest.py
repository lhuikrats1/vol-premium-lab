"""The cross-sectional test: rank stocks by cheap vs expensive vol, trade the extremes."""
import numpy as np
import pandas as pd

from vollab.portfolio import buckets, long_short
from vollab.straddle import delta_neutral_weights, straddle_returns

COMMISSION = 0.65          # dollars per contract
MIN_SPOT, MAX_MONEYNESS, MAX_SPREAD, MIN_HV_READINGS = 5.0, 0.05, 0.50, 20


def load_trades(data_dir):
    files = sorted((data_dir / "months").glob("*.csv.gz"))
    return pd.concat([pd.read_csv(f, parse_dates=["entry", "settled_on", "signal_date"],
                                  keep_default_na=False, na_values=[""]) for f in files], ignore_index=True)


def add_quote_stats(t):
    """Mid price and relative bid/ask spread of the delta-neutral straddle."""
    wc, wp = delta_neutral_weights(t.c_delta, t.p_delta)
    mid = wc * (t.c_bid + t.c_ask) / 2 + wp * (t.p_bid + t.p_ask) / 2
    return t.assign(mid=mid, spread=(wc * (t.c_ask - t.c_bid) + wp * (t.p_ask - t.p_bid)) / mid)


def eligible(t):
    """Apply the filters from DESIGN.md, compute the signal, and rank into 10 buckets each month."""
    t = add_quote_stats(t)
    t["signal"] = np.log(t.hv_1y / t.iv)       # high = vol is cheap relative to how the stock moves
    keep = ((t.spot >= MIN_SPOT) & (t.c_bid > 0) & (t.p_bid > 0)
            & (np.log(t.strike / t.spot).abs() <= MAX_MONEYNESS)
            & (t.spread <= MAX_SPREAD) & (t.spread >= 0)
            & (t.n_hv >= MIN_HV_READINGS) & np.isfinite(t.signal) & t.spot_T.notna())
    t = t[keep].copy()
    t["bucket"] = t.groupby("entry").signal.transform(buckets) if len(t) else pd.Series(dtype=int)
    return t


def run(t, cost, commission=COMMISSION):
    """Monthly long-short returns at a given cost level (0 = mid, 1 = cross the whole spread)."""
    return long_short(t.join(straddle_returns(t, cost, commission)))


def break_even_cost(t, commission=COMMISSION):
    """Fraction of the spread you could pay before the average long-short return is zero."""
    free = run(t, 0, commission).ls.mean()
    full = run(t, 1, commission).ls.mean()
    return free / (free - full)                # returns fall in a straight line with cost
