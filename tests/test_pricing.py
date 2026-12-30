import numpy as np
import pandas as pd
import pytest
from vollab.pricing import bs_price, implied_spots


def make_chain(symbol, spot, rate, days, vol, strikes, date="2024-01-19"):
    """Build a fake quote table from Black-Scholes so we know the true spot."""
    date = pd.Timestamp(date)
    rows = []
    for k in strikes:
        for cp in ("Call", "Put"):
            p = bs_price(spot, k, days / 365, rate, vol, cp)
            rows.append((date, symbol, date + pd.Timedelta(days=days), k, cp, p - 0.01, p + 0.01))
    return pd.DataFrame(rows, columns=["date", "act_symbol", "expiration", "strike", "call_put", "bid", "ask"])


def test_black_scholes_matches_textbook_value():
    # Hull's classic example: S=42 K=40 r=10% vol=20% T=0.5 -> call 4.76, put 0.81
    assert bs_price(42, 40, 0.5, 0.10, 0.20, "Call") == pytest.approx(4.76, abs=0.005)
    assert bs_price(42, 40, 0.5, 0.10, 0.20, "Put") == pytest.approx(0.81, abs=0.005)


def test_implied_spot_recovers_true_spot_when_rates_are_high():
    chain = make_chain("AAA", 191.56, 0.05, 28, 0.25, [185, 190, 195, 200])
    assert implied_spots(chain, rate=0.05)["AAA"] == pytest.approx(191.56, abs=0.01)


def test_implied_spot_ignores_options_expiring_the_same_day():
    good = make_chain("AAA", 100, 0.0, 28, 0.3, [95, 100, 105])
    stale = make_chain("AAA", 80, 0.0, 28, 0.3, [95, 100, 105])
    stale["expiration"] = stale["date"]
    assert implied_spots(pd.concat([stale, good]), rate=0.0)["AAA"] == pytest.approx(100, abs=0.01)


def test_implied_spot_needs_both_legs():
    chain = make_chain("AAA", 100, 0.0, 28, 0.3, [100])
    assert "AAA" not in implied_spots(chain[chain.call_put == "Call"], rate=0.0)
