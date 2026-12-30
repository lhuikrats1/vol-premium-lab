"""Sorting stocks into buckets, and judging whether a return series is luck."""
import numpy as np
import pandas as pd


def buckets(signal, n=10):
    """Rank into n equal-sized buckets. 1 = lowest signal, n = highest."""
    return np.ceil(signal.rank(method="first") / len(signal) * n).astype(int)


def long_short(trades, top=10):
    """Each month: buy straddles in the top bucket, sell straddles in bucket 1."""
    long_leg = trades[trades.bucket == top].groupby("entry").long.mean()
    short_leg = trades[trades.bucket == 1].groupby("entry").short.mean()
    out = pd.DataFrame({"long_leg": long_leg, "short_leg": short_leg})
    out["ls"] = out.long_leg + out.short_leg
    return out


def newey_west_t(x, lags=3):
    """t-stat of the mean that stays honest when neighbouring months are correlated."""
    x = np.asarray(x, float)
    e = x - x.mean()
    var = (e @ e) / len(x)
    for k in range(1, lags + 1):
        var += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / len(x)
    return x.mean() / np.sqrt(var / len(x))


def max_drawdown(returns):
    wealth = np.concatenate([[1.0], np.cumprod(1 + np.asarray(returns))])
    return float((wealth / np.maximum.accumulate(wealth) - 1).min())


def summary(x, per_year=12):
    x = np.asarray(x, float)
    return {"months": len(x), "mean": x.mean(), "sd": x.std(ddof=1), "t": newey_west_t(x),
            "sharpe": x.mean() / x.std(ddof=1) * np.sqrt(per_year),
            "hit": (x > 0).mean(), "worst": x.min()}
