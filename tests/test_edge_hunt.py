import numpy as np
import pandas as pd
import pytest
from vollab import index_rules as ir
from vollab.judge import alpha, bar
from vollab.stock_panel import build_panel
from vollab.spy_options import put_spread_return


def fake_market(n=900, seed=0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2000-01-03", periods=n)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, n)))
    open_ = np.r_[100, close[:-1]] * np.exp(rng.normal(0, 0.004, n))
    return pd.DataFrame({"open": open_, "close": close, "vix": 20 + rng.normal(0, 3, n), "rf": 0.0}, index=days)


# --- the judge ---
def test_alpha_ignores_pure_market_exposure():
    b = np.random.default_rng(1).normal(0.001, 0.01, 2000)
    a = alpha(0.5 * b, b)
    assert a["alpha"] == pytest.approx(0, abs=1e-12) and a["beta"] == pytest.approx(0.5)


def test_alpha_finds_a_planted_edge():
    rng = np.random.default_rng(2)
    b = rng.normal(0.001, 0.01, 4000)
    noise = rng.normal(0, 0.005, 4000)
    a = alpha(0.5 * b + 0.0005 + noise - noise.mean(), b)      # centred, so the true answer is exactly 5bp
    assert a["alpha"] == pytest.approx(0.0005, abs=0.00002) and a["t"] > 4


def test_alpha_rarely_cries_wolf_on_noise():
    rng = np.random.default_rng(3)
    ts = []
    for _ in range(1000):
        b = rng.normal(0.0003, 0.01, 1000)
        ts.append(alpha(0.7 * b + rng.normal(0, 0.006, 1000), b)["t"])
    assert np.mean(np.array(ts) > 1.645) == pytest.approx(0.05, abs=0.02)


def test_bar_rises_with_number_of_tries():
    assert bar(1) == pytest.approx(1.645, abs=0.001)
    assert bar(13) == pytest.approx(2.665, abs=0.005)


# --- SPY timing ---
@pytest.mark.parametrize("rule", ir.RULES)
def test_no_rule_can_see_the_future(rule):
    m = fake_market()
    cut = 700
    changed = m.copy()
    changed.iloc[cut + 1:, :2] *= 3.0                    # rewrite every price after day `cut`
    before = ir.RULES[rule](m).iloc[:cut + 1]
    after = ir.RULES[rule](changed).iloc[:cut + 1]
    pd.testing.assert_series_equal(before, after)


def test_rsi2_is_zero_after_only_losses_and_100_after_only_gains():
    down = pd.Series(np.arange(60, 30, -1.0))
    assert ir.rsi(down, 2).iloc[-1] == pytest.approx(0)
    assert ir.rsi(down[::-1].reset_index(drop=True), 2).iloc[-1] == pytest.approx(100)


def test_turn_of_month_is_four_nights():
    w = ir.turn_of_month(fake_market())
    assert w.groupby(w.index.to_period("M")).sum().iloc[1:-1].eq(4).all()


def test_weights_are_filled_at_the_next_open():
    m = fake_market(5)
    m["open"] = [100, 110, 121, 121, 121.0]
    w = pd.Series([1, 0, 0, 0, 0.0], m.index)            # decide on day 0, own it from open 1 to open 2
    net, _ = ir.backtest(m, w, fill="next open", bps=0)
    assert net.iloc[0] == pytest.approx(0.10) and net.iloc[1] == 0


def test_overnight_pays_two_trades_every_day():
    m = fake_market()
    free, _ = ir.overnight(m, bps=0)
    paid, _ = ir.overnight(m, bps=1)
    assert (free - paid).dropna().round(10).eq(0.0002).all()


# --- weekly stock panel ---
def weekly_inputs(prices, hv=0.3):
    fridays = pd.date_range("2024-01-05", periods=len(prices), freq="7D")
    cal = pd.DataFrame({"friday": fridays, "signal_day": fridays - pd.Timedelta(days=2)})
    rows = [dict(date=d, act_symbol="AAA", spot=p, parity=p, c_atm=0.3, p_atm=0.28, p_otm=0.35, hv=hv, hv_1y=0.3)
            for f, p in zip(fridays, prices) if p for d in (f - pd.Timedelta(days=2), f)]
    return pd.DataFrame(rows), cal


def test_panel_return_runs_friday_to_friday():
    p = build_panel(*weekly_inputs([100, 110, 99]))
    assert p.ret.tolist() == pytest.approx([0.10, -0.10])
    assert p.B1.tolist() == pytest.approx([0.02, 0.02])


def test_panel_undoes_a_split():
    assert build_panel(*weekly_inputs([100, 51])).ret.iloc[0] == pytest.approx(0.02)


def test_panel_keeps_a_name_that_disappears():
    quotes, cal = weekly_inputs([100, None])
    p = build_panel(quotes, cal)
    assert len(p) == 1 and p.ret.iloc[0] == 0            # settled at its last known price


# --- SPY put spread ---
def test_put_spread_keeps_credit_when_market_rises():
    r = put_spread_return(short_k=95, short_bid=2.0, long_k=90, long_ask=1.0, spot_T=100, commission=0)
    assert r == pytest.approx(1.0 / 4.0)                 # credit 1, max loss 5 - 1 = 4


def test_put_spread_never_loses_more_than_everything():
    assert put_spread_return(95, 2.0, 90, 1.0, 10, commission=0) == pytest.approx(-1.0)


def test_panel_drops_a_move_that_realized_vol_says_never_happened():
    # -49% in a week with HV at 60%: too much HV to be sure it's a split, too little for a real move
    quotes, cal = weekly_inputs([100, 51], hv=0.6)
    quotes.loc[quotes.date == cal.signal_day[1], ["spot", "parity"]] = 75.0
    assert np.isnan(build_panel(quotes, cal).ret.iloc[0])


def test_panel_uses_hand_checked_splits():
    quotes, cal = weekly_inputs([100, 400], hv=5.0)
    p = build_panel(quotes, cal, by_hand={("AAA", "2024-01-05"): 0.25})
    assert p.ret.iloc[0] == pytest.approx(0.0)
