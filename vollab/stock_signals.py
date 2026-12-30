"""Turn option quotes into stock-picking signals, and signals into a weekly portfolio."""
import numpy as np
import pandas as pd
from scipy.stats import norm


def spots_from_greeks(quotes, rate):
    """Back the vendor's own stock price out of its call deltas (nearest live expiry).

    delta = N(d1), so d1 = N^-1(delta) and spot = strike * exp(d1 * vol * sqrt(T) - (rate + vol^2/2) * T).
    Unlike put-call parity this doesn't move when calls are bid up against puts, which is exactly
    what signal B1 measures. Using parity prices there would mix the signal into the return.
    """
    q = quotes[(quotes.call_put == "Call") & (quotes.expiration > quotes.date) & (quotes.vol > 0)
               & quotes.delta.between(0.25, 0.75)]
    q = q[q.expiration == q.groupby("act_symbol").expiration.transform("min")]
    t = (q.expiration - q.date).dt.days / 365
    spot = q.strike * np.exp(norm.ppf(q.delta) * q.vol * np.sqrt(t) - (rate + q.vol**2 / 2) * t)
    return spot.groupby(q.act_symbol).median()


def smile_points(quotes):
    """Per stock, about a month out: ATM call IV, ATM put IV, and 20-delta put IV."""
    days = (quotes.expiration - quotes.date).dt.days
    q = quotes[days.between(15, 60) & (quotes.vol > 0)].assign(off=(days - 30).abs())
    q = q[q.off == q.groupby("act_symbol").off.transform("min")]

    def nearest(kind, target, low, high):
        side = q[(q.call_put == kind) & q.delta.between(low, high)]
        order = (side.delta - target).abs().sort_values().index
        return side.loc[order].groupby("act_symbol").vol.first()

    return pd.DataFrame({"c_atm": nearest("Call", 0.5, 0.35, 0.65), "p_atm": nearest("Put", -0.5, -0.65, -0.35),
                         "p_otm": nearest("Put", -0.2, -0.30, -0.10)}).dropna(how="all")


def turnover_cost(holdings, bps):
    """Cost per week of changing an equal-weight portfolio. holdings = list of sets of names."""
    costs, before = [], {}
    for names in holdings:
        now = {n: 1 / len(names) for n in names}
        traded = sum(abs(now.get(n, 0) - before.get(n, 0)) for n in now.keys() | before.keys())
        costs.append(traded * bps / 10_000)
        before = now
    return np.array(costs)


def weekly_portfolio(panel, top=0.10, bps=5):
    """Each week buy the top slice by signal, equal weight. 'universe' is every ranked name."""
    p = panel.dropna(subset=["signal", "ret"])
    chosen = p[p.groupby("week").signal.rank(ascending=False, method="first")
               <= p.groupby("week").signal.transform("size") * top + 1e-9]
    out = pd.DataFrame({"gross": chosen.groupby("week").ret.mean(), "universe": p.groupby("week").ret.mean()})
    out["cost"] = turnover_cost([set(g) for _, g in chosen.groupby("week").act_symbol], bps)
    out["net"] = out.gross - out.cost
    return out
