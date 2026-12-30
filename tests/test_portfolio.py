import numpy as np
import pandas as pd
import pytest
from vollab.portfolio import buckets, long_short, max_drawdown, newey_west_t, summary


def test_buckets_put_lowest_signal_in_bucket_one():
    b = buckets(pd.Series(np.arange(100.0)), 10)
    assert b.iloc[0] == 1 and b.iloc[-1] == 10
    assert b.value_counts().eq(10).all()


def test_long_short_buys_top_bucket_and_sells_bottom():
    df = pd.DataFrame({"entry": ["m"] * 4, "bucket": [1, 1, 10, 10],
                       "long": [-0.3, -0.1, 0.1, 0.3], "short": [0.2, 0.0, -0.2, -0.4]})
    out = long_short(df, top=10)
    assert out.loc["m", "long_leg"] == pytest.approx(0.2)    # buys bucket 10
    assert out.loc["m", "short_leg"] == pytest.approx(0.1)   # sells bucket 1
    assert out.loc["m", "ls"] == pytest.approx(0.3)


def test_newey_west_with_zero_lags_is_the_plain_t_stat():
    x = np.array([1.0, 2.0, 3.0, 4.0])
    plain = x.mean() / np.sqrt(((x - x.mean()) ** 2).mean() / len(x))
    assert newey_west_t(x, 0) == pytest.approx(plain)


def test_newey_west_shrinks_t_when_returns_are_positively_autocorrelated():
    x = np.repeat([2.0, 0.0, 2.0, 0.0, 1.0], 6)
    assert newey_west_t(x, 3) < newey_west_t(x, 0)


def test_max_drawdown():
    assert max_drawdown(np.array([0.10, -0.50, 0.20])) == pytest.approx(-0.50)


def test_summary_annualises_monthly_sharpe():
    s = summary(np.array([0.01, 0.03] * 12))
    assert s["mean"] == pytest.approx(0.02)
    assert s["sharpe"] == pytest.approx(0.02 / np.std([0.01, 0.03] * 12, ddof=1) * np.sqrt(12))
