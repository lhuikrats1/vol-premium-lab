import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm
from tests.test_pricing import make_chain
from vollab.stock_signals import smile_points, spots_from_greeks, turnover_cost, weekly_portfolio


def chain_with_greeks(spot, call_iv, put_iv, days=28, rate=0.05, strikes=(90, 95, 100, 105, 110)):
    q = make_chain("AAA", spot, rate, days, 0.3, strikes)
    q["vol"] = np.where(q.call_put == "Call", call_iv, put_iv)
    t = days / 365
    d1 = (np.log(spot / q.strike) + (rate + q.vol**2 / 2) * t) / (q.vol * np.sqrt(t))
    q["delta"] = norm.cdf(d1) - (q.call_put == "Put")
    return q


def test_spot_from_greeks_is_not_fooled_by_calls_priced_above_puts():
    # call IV > put IV breaks put-call parity, but the vendor's delta still encodes the true spot
    assert spots_from_greeks(chain_with_greeks(101.0, 0.34, 0.30), rate=0.05)["AAA"] == pytest.approx(101.0, abs=0.01)


def test_smile_points_read_atm_and_wing_vols():
    q = chain_with_greeks(100.0, 0.34, 0.30)
    q.loc[(q.call_put == "Put") & (q.strike == 95), "vol"] = 0.38     # delta about -0.25: the wing
    p = smile_points(q).loc["AAA"]
    assert p.c_atm == pytest.approx(0.34) and p.p_atm == pytest.approx(0.30) and p.p_otm == pytest.approx(0.38)


def test_smile_points_ignore_expiries_outside_15_to_60_days():
    assert smile_points(chain_with_greeks(100.0, 0.3, 0.3, days=7)).empty


def test_weekly_portfolio_buys_top_tenth_and_compares_with_everyone():
    panel = pd.DataFrame({"week": ["w"] * 20, "act_symbol": [f"S{i:02d}" for i in range(20)],
                          "signal": np.arange(20.0), "ret": [0.0] * 18 + [0.10, 0.20]})
    out = weekly_portfolio(panel)
    assert out.loc["w", "gross"] == pytest.approx(0.15)
    assert out.loc["w", "universe"] == pytest.approx(0.015)


def test_turnover_counts_both_the_sale_and_the_purchase():
    held = [{"A", "B"}, {"B", "C"}, {"B", "C"}]
    # week 1: buy everything (1.0). week 2: sell half, buy half (1.0). week 3: nothing
    assert turnover_cost(held, bps=5).tolist() == pytest.approx([0.0005, 0.0005, 0.0])
