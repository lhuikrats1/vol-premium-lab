"""League B: turn weekly price and IV readings into one row per stock per week, with signals B1 to B6."""
import numpy as np
import pandas as pd

from vollab.straddle import BIG_MOVE, split_factor


def clean_price(q):
    """Use the greeks price. If it disagrees with parity by more than 5%, trust neither."""
    price = q.spot.fillna(q.parity)
    clash = (q.spot / q.parity - 1).abs() > 0.05
    return price.mask(clash | (price <= 0))


# Checked by hand: XOP's real 1-for-4 reverse split; AIV's spin-off of AIRC (nan = skip)
BY_HAND = {("XOP", "2020-03-27"): 0.25, ("AIV", "2020-12-11"): np.nan}


def impossible(log_move, trading_days, hv_after):
    """True if a move is bigger than realized vol allows. The best case spreads it evenly over the days."""
    return log_move.abs() > np.maximum(hv_after * np.sqrt(trading_days / (252 / 30)), 0.08)


def build_panel(quotes, calendar, by_hand=BY_HAND):
    """Return for each (week, stock): Friday-to-Friday return, plus signals known before that Friday."""
    q = quotes.assign(price=clean_price(quotes))
    price, hv = (q.pivot(index="date", columns="act_symbol", values=c) for c in ("price", "hv"))
    fridays, signal_days = calendar.friday.tolist(), calendar.signal_day.tolist()

    rows = []
    for i in range(len(fridays) - 1):
        start, end = fridays[i], fridays[i + 1]
        path = price.loc[start:end]
        bought = path.iloc[0].dropna()
        last = path.ffill().iloc[-1]                     # a name that vanished settles at its last price
        ret = last[bought.index] / bought - 1
        for name in ret.index[np.log1p(ret).abs() > BIG_MOVE]:
            factor = by_hand.get((name, f"{start:%Y-%m-%d}"),
                                 split_factor(path[name].dropna(), hv.loc[start:end, name]))
            ret[name] = (1 + ret[name]) * factor - 1
        hv_after = hv.loc[start:end].ffill().iloc[-1][ret.index]
        ret = ret.mask(impossible(np.log1p(ret), np.busday_count(start.date(), end.date()), hv_after))
        rows.append(pd.DataFrame({"week": start, "signal_day": signal_days[i], "price": bought, "ret": ret}))
    p = pd.concat(rows).rename_axis("act_symbol").reset_index()

    s = q.set_index(["date", "act_symbol"])
    s["B1"] = s.c_atm - s.p_atm
    s["B2"] = -(s.p_otm - s.c_atm)
    s["B3"] = (s.c_atm + s.p_atm) / 2 - s.hv
    s["B5"] = -s.hv_1y
    p = p.merge(s[["B1", "B2", "B3", "B5"]], how="left", left_on=["signal_day", "act_symbol"], right_index=True)

    spread = p.pivot(index="week", columns="act_symbol", values="B1")
    growth = np.log1p(p.pivot(index="week", columns="act_symbol", values="ret"))
    four_weeks = spread - spread.shift(4)
    # growth in row i covers week i to i+1, so everything up to 4 weeks ago is rows i-52 ... i-5
    momentum = growth.shift(5).rolling(48, min_periods=44).sum()
    for name, table in (("B4", four_weeks), ("B6", momentum)):
        p = p.merge(table.stack().rename(name), how="left", left_on=["week", "act_symbol"], right_index=True)
    return p
