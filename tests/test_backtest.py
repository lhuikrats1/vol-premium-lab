import numpy as np
import pandas as pd
import pytest
from vollab.backtest import break_even_cost, eligible, run


def panel(n=20, **kw):
    """n made-up stocks in one month. Stock i has HV rising with i, so i=0 is the most 'expensive'."""
    base = dict(entry=pd.Timestamp("2024-01-19"), settled_on=pd.Timestamp("2024-02-16"), strike=100.0, spot=100.0,
                c_bid=4.9, c_ask=5.1, p_bid=4.9, p_ask=5.1, c_delta=0.5, p_delta=-0.5, iv=0.3, n_hv=100,
                spot_T=100.0)
    rows = [{**base, "act_symbol": f"S{i:02d}", "hv_1y": 0.2 + i / 100, **kw} for i in range(n)]
    return pd.DataFrame(rows)


@pytest.mark.parametrize("bad", [dict(spot=4.0, strike=4.0), dict(c_bid=0.0), dict(strike=106.0),
                                 dict(c_ask=9.9, p_ask=9.9), dict(n_hv=5), dict(spot_T=np.nan)])
def test_each_filter_removes_bad_trades(bad):
    assert len(eligible(panel())) == 20
    assert eligible(panel(**bad)).empty


def test_bucket_one_is_the_most_expensive_vol():
    t = eligible(panel())
    assert t[t.bucket == 1].act_symbol.tolist() == ["S00", "S01"]
    assert t[t.bucket == 10].act_symbol.tolist() == ["S18", "S19"]


def test_run_makes_money_when_cheap_vol_moves_and_expensive_vol_does_not():
    p = panel()
    p.loc[p.act_symbol.isin(["S18", "S19"]), "spot_T"] = 120.0   # payoff 10 on a mid of 5
    ls = run(eligible(p), cost=0, commission=0)
    assert ls.long_leg.iloc[0] == pytest.approx(1.0)
    assert ls.short_leg.iloc[0] == pytest.approx(1.0)


def test_break_even_cost_is_where_the_average_hits_zero():
    p = panel()
    p.loc[p.act_symbol.isin(["S18", "S19"]), "spot_T"] = 110.05  # payoff 5.025, long earns 0.5% at mid
    p.loc[p.act_symbol.isin(["S00", "S01"]), "spot_T"] = 109.95  # payoff 4.975, short earns 0.5% at mid
    t = eligible(p)                                              # half-spread is 2% per leg
    assert break_even_cost(t, commission=0) == pytest.approx(0.25)
