import numpy as np
import pandas as pd
import pytest
from vollab.straddle import delta_neutral_weights, pick_straddles, straddle_returns, split_factor
from tests.test_pricing import make_chain


def one_trade(**kw):
    base = dict(strike=100.0, c_bid=4.8, c_ask=5.2, p_bid=4.8, p_ask=5.2, c_delta=0.5, p_delta=-0.5, spot_T=100.0)
    return pd.DataFrame([{**base, **kw}])


def test_weights_cancel_delta_and_add_to_one():
    wc, wp = delta_neutral_weights(0.6, -0.4)
    assert wc * 0.6 + wp * -0.4 == pytest.approx(0)
    assert wc + wp == pytest.approx(1)


def test_long_loses_everything_if_stock_pins_the_strike():
    assert straddle_returns(one_trade(), cost=0).long[0] == pytest.approx(-1.0)


def test_long_and_short_are_mirror_images_at_mid():
    r = straddle_returns(one_trade(spot_T=112.0), cost=0)
    assert r.long[0] == pytest.approx(0.2)      # payoff 0.5*12=6 on a mid cost of 5
    assert r.short[0] == pytest.approx(-0.2)


def test_full_spread_costs_both_sides_half_a_spread_each():
    # half-spread is 0.2 on a 5.0 mid = 4%
    r = straddle_returns(one_trade(spot_T=112.0), cost=1.0)
    assert r.long[0] == pytest.approx(0.2 - 0.04)
    assert r.short[0] == pytest.approx(-0.2 - 0.04)


def test_commission_is_per_contract_of_100_shares():
    free = straddle_returns(one_trade(), cost=0).long[0]
    paid = straddle_returns(one_trade(), cost=0, commission=0.65).long[0]
    assert free - paid == pytest.approx(0.0065 / 5.0)


def test_pick_takes_strike_closest_to_spot_with_both_legs():
    q = make_chain("AAA", 101, 0.0, 28, 0.3, [95, 100, 105])
    q["delta"] = np.where(q.call_put == "Call", 0.5, -0.5)
    q["vol"] = 0.3
    out = pick_straddles(q, pd.Series({"AAA": 101.0}))
    assert out.strike.tolist() == [100]
    q2 = q[~((q.strike == 100) & (q.call_put == "Put"))]
    assert pick_straddles(q2, pd.Series({"AAA": 101.0})).strike.tolist() == [105]


def path(prices, hv):
    """Price readings two days apart, with the vendor's realized vol on each day."""
    days = pd.date_range("2020-02-21", periods=len(prices), freq="2D")
    return pd.Series(prices, index=days, dtype=float), pd.Series(hv, index=days, dtype=float)


def test_forward_split_is_found():
    assert split_factor(*path([1200, 1210, 122, 126], [0.45, 0.45, 0.46, 0.46])) == 10


def test_reverse_split_is_found():
    assert split_factor(*path([2.0, 2.0, 41.0], [0.60, 0.60, 0.61])) == pytest.approx(1 / 20)


def test_one_day_crash_is_not_a_split():
    # -50% in a day looks like a 2:1 split, but realized vol explodes
    assert split_factor(*path([100, 50, 50], [0.4, 2.2, 2.2])) == 1


def test_covid_style_slide_is_not_a_split():
    # Regression: -65% over four weeks was once "corrected" as a 3:1 split
    prices = [100, 95, 82, 78, 60, 52, 41, 35]
    hv = [0.35, 0.45, 0.65, 0.7, 1.0, 1.1, 1.3, 1.4]
    assert split_factor(*path(prices, hv)) == 1


def test_split_inside_a_volatile_month_still_leaves_the_real_move():
    # 4:1 split plus a real 10% drop: factor must be 4, so the drop survives
    assert split_factor(*path([400, 396, 97, 90], [0.6, 0.6, 0.62, 0.65])) == 4


def test_weekly_readings_allow_for_a_move_spread_over_five_days():
    # -50% spread over a full week can legitimately show HV of only ~0.95
    days = pd.date_range("2019-06-22", periods=2, freq="7D")
    assert split_factor(pd.Series([100.0, 50.0], days), pd.Series([0.4, 0.95], days)) == 1


def test_earnings_crash_at_the_theoretical_minimum_hv_is_not_a_split():
    # Regression: FMC, 30 Oct 2025. Real one-day -47%, and HV jumped only to 1.82
    days = pd.to_datetime(["2025-10-29", "2025-10-30", "2025-10-31"])
    assert split_factor(pd.Series([29.0, 15.4, 15.2], days), pd.Series([0.33, 1.82, 1.82], days)) == 1


def test_impossible_jump_that_is_no_clean_ratio_cannot_be_settled():
    # Spin-off: price drops 57% overnight, HV flat, and 2.35 is not a split ratio
    assert np.isnan(split_factor(*path([82, 81.5, 34.7, 35], [0.3, 0.3, 0.31, 0.31])))


def test_one_bad_reading_in_the_middle_changes_nothing():
    assert split_factor(*path([14, 14, 7, 14, 14.2], [0.3] * 5)) == 1


def test_three_for_two_split_partly_hidden_by_a_rally():
    # Regression: WRB, 24 Mar 2022. Net move only -28%, still a split
    days = pd.to_datetime(["2022-03-18", "2022-03-23", "2022-03-25", "2022-04-15"])
    spots = pd.Series([96.19, 97.76, 65.99, 73.50], days)
    assert split_factor(spots, pd.Series([0.243, 0.243, 0.242, 0.167], days)) == 1.5
