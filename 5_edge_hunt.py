"""Step 5: the contest from EDGE_HUNT_DESIGN.md.

Usage:  python3 5_edge_hunt.py                  older data only
        python3 5_edge_hunt.py --open-holdout   newer data, only for ideas that passed. Meant to be run once
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from vollab import index_rules as ir
from vollab.judge import alpha, bar
from vollab.spy_options import put_spread_return
from vollab.stock_panel import build_panel
from vollab.stock_signals import weekly_portfolio

HERE = Path(__file__).parent
DATA, OUT = HERE / "data", HERE / "results"
TRIES = 13
NAMES = {"A1": "Overnight drift", "A2": "10-month trend", "A3": "Volatility targeting", "A4": "Buy the dip (RSI-2)",
         "A5": "Turn of the month", "A6": "Variance premium", "B1": "IV spread", "B2": "Flat skew", "B3": "IV above HV",
         "B4": "Call IV rising", "B5": "Low volatility", "B6": "Momentum", "C1": "SPY put spread"}
#         first day of newer data, periods per year, Newey-West lags
LEAGUES = {"A": ("2013-01-01", 252, 5), "B": ("2023-07-01", 52, 4), "C": ("2023-01-01", 12, 3)}


def market():
    m = pd.read_csv(DATA / "spy_vix_daily.csv", index_col="date", parse_dates=True)
    old = pd.read_csv(DATA / "fed_funds_before_2019.csv", index_col="year").rate_pct
    new = pd.read_csv(DATA / "fed_funds.csv", index_col="month").rate_pct
    rate = [new.get(f"{d:%Y-%m}", new.iloc[-1]) if d.year >= 2019 else old[d.year] for d in m.index]
    return m.assign(rf=np.array(rate) / 100 / 252, vix=m.vix.ffill())


def stock_quotes():
    text = dict(parse_dates=["date"], keep_default_na=False, na_values=[""])
    quotes = pd.concat([pd.read_csv(f, **text) for f in sorted((DATA / "weekly").glob("20*.csv.gz"))])
    quotes = quotes.merge(pd.read_csv(DATA / "weekly" / "hv.csv.gz", **text), on=["date", "act_symbol"], how="left")
    return quotes, pd.read_csv(DATA / "weekly" / "calendar.csv", parse_dates=["friday", "signal_day"])


def spy_put_spreads():
    puts = pd.read_csv(DATA / "weekly" / "spy_puts.csv.gz", parse_dates=["date", "expiration"])
    rows = {}
    for f in sorted((DATA / "months").glob("*.csv.gz")):
        spy = pd.read_csv(f, parse_dates=["entry", "expiration"]).query("act_symbol == 'SPY'")
        if spy.empty or spy.spot_T.isna().all():
            continue
        spy = spy.iloc[0]
        q = puts[(puts.date == spy.entry) & (puts.expiration == spy.expiration) & (puts.bid > 0)]
        short = q.loc[(q.delta + 0.30).abs().idxmin()]
        long = q.loc[(q.delta + 0.10).abs().idxmin()]
        rows[spy.entry] = (put_spread_return(short.strike, short.bid, long.strike, long.ask, spy.spot_T),
                           spy.spot_T / spy.spot - 1)
    return pd.DataFrame(rows, index=["net", "benchmark"]).T


def all_strategies():
    """Name -> table with columns net (after costs) and benchmark, one row per day, week or month."""
    m = market()
    runs = {"A1": ir.overnight(m), "A5": ir.backtest(m, ir.turn_of_month(m), "close")}
    runs |= {k: ir.backtest(m, rule(m), "next open") for k, rule in ir.RULES.items()}
    out = {k: pd.DataFrame({"net": net, "benchmark": b}).iloc[252:].dropna() for k, (net, b) in runs.items()}

    panel = build_panel(*stock_quotes())
    panel = panel[panel.price >= 5]
    for k in ("B1", "B2", "B3", "B4", "B5", "B6"):
        out[k] = weekly_portfolio(panel.assign(signal=panel[k])).rename(columns={"universe": "benchmark"})
    out["C1"] = spy_put_spreads()
    return dict(sorted(out.items()))


def score(strategies, newer):
    rows = []
    for k, s in strategies.items():
        split, per_year, lags = LEAGUES[k[0]]
        part = s[s.index >= split] if newer else s[s.index < split]
        a = alpha(part.net, part.benchmark, lags)
        rows.append({"id": k, "idea": NAMES[k], "from": f"{part.index[0]:%Y-%m}", "to": f"{part.index[-1]:%Y-%m}",
                     "periods": len(part), "net per year": part.net.mean() * per_year,
                     "benchmark per year": part.benchmark.mean() * per_year,
                     "beta": a["beta"], "alpha per year": a["alpha"] * per_year, "t": a["t"],
                     "sharpe": part.net.mean() / part.net.std() * np.sqrt(per_year)})
    return pd.DataFrame(rows).sort_values("t", ascending=False)


def main():
    strategies = all_strategies()
    old = score(strategies, newer=False)
    old["pass"] = old.t >= bar(TRIES)
    pd.set_option("display.width", 200, "display.float_format", "{:.3f}".format)
    print(f"OLDER DATA. Pass mark t >= {bar(TRIES):.2f}\n{old.to_string(index=False)}")
    old.round(4).to_csv(OUT / "edge_hunt_older.csv", index=False)

    survivors = old.id[old["pass"]].tolist()
    print("\nSurvivors:", survivors or "none")
    if "--open-holdout" in sys.argv and survivors:
        new = score({k: strategies[k] for k in survivors}, newer=True)
        new["pass"] = new.t >= bar(len(survivors))
        print(f"\nNEWER DATA. Pass mark t >= {bar(len(survivors)):.2f}\n{new.to_string(index=False)}")
        new.round(4).to_csv(OUT / "edge_hunt_newer.csv", index=False)


if __name__ == "__main__":
    main()
