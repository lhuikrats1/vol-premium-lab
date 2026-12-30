"""Option pricing helpers: Black-Scholes, and backing the stock price out of option quotes."""
import numpy as np
import pandas as pd
from scipy.stats import norm


def bs_price(spot, strike, years, rate, vol, kind):
    """Black-Scholes price of a European option (no dividends)."""
    d1 = (np.log(spot / strike) + (rate + vol**2 / 2) * years) / (vol * np.sqrt(years))
    d2 = d1 - vol * np.sqrt(years)
    call = spot * norm.cdf(d1) - strike * np.exp(-rate * years) * norm.cdf(d2)
    if kind == "Call":
        return call
    return call - spot + strike * np.exp(-rate * years)  # put-call parity


def implied_spots(quotes, rate):
    """Recover each stock's price from one day of option quotes.

    Put-call parity:  call - put = spot - strike * exp(-rate * T)
    so                spot = call - put + strike * exp(-rate * T)

    Uses the nearest expiry that is still alive, and the median over the three strikes
    closest to at-the-money (where call and put prices are closest to each other).
    """
    q = quotes[quotes.expiration > quotes.date]
    mid = q.assign(mid=(q.bid + q.ask) / 2)
    legs = mid.pivot_table(index=["act_symbol", "expiration", "date", "strike"],
                           columns="call_put", values="mid").reset_index()
    if "Call" not in legs or "Put" not in legs:
        return pd.Series(dtype=float)
    legs = legs.dropna(subset=["Call", "Put"])
    legs = legs[legs.expiration == legs.groupby("act_symbol").expiration.transform("min")]

    years = (legs.expiration - legs.date).dt.days / 365
    legs["spot"] = legs.Call - legs.Put + legs.strike * np.exp(-rate * years)
    legs["gap"] = (legs.Call - legs.Put).abs()
    nearest = legs.sort_values("gap").groupby("act_symbol").head(3)
    spots = nearest.groupby("act_symbol").spot.median()
    return spots[spots > 0]
