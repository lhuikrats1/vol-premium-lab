"""Step 2: run every test listed in DESIGN.md and save the numbers to results/.

Usage:  python3 2_backtest.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

from vollab.backtest import COMMISSION, add_quote_stats, break_even_cost, eligible, load_trades, run
from vollab.portfolio import summary
from vollab.straddle import straddle_returns

HERE = Path(__file__).parent
OUT = HERE / "results"
EARNINGS_MONTHS, QUIET_MONTHS = [2, 5, 8, 11], [1, 4, 7, 10]


def both_costs(label, trades):
    """One row at mid prices, one row after paying the full spread and commission."""
    return [{"test": label, "costs": "none (mid)", **summary(run(trades, 0, 0).ls)},
            {"test": label, "costs": "full spread + fees", **summary(run(trades, 1).ls)}]


def cross_section(trades):
    expiry_month = (trades.entry + pd.Timedelta(days=28)).dt.month
    halfway = trades.entry.drop_duplicates().sort_values().iloc[trades.entry.nunique() // 2]
    tight = trades.spread <= trades.groupby("entry").spread.transform(lambda s: s.quantile(1 / 3))
    on_time = trades.settled_on >= trades.groupby("entry").settled_on.transform("max")

    def rerank(t):                              # buckets must be rebuilt inside a subset of stocks
        return eligible(t.drop(columns=["bucket", "signal", "mid", "spread"]))

    rows = both_costs("PRIMARY: long cheap vol, short expensive vol", trades)
    rows += both_costs(f"first half (before {halfway:%b %Y})", trades[trades.entry < halfway])
    rows += both_costs(f"second half (from {halfway:%b %Y})", trades[trades.entry >= halfway])
    rows += both_costs("earnings-heavy expiries", trades[expiry_month.isin(EARNINGS_MONTHS)])
    rows += both_costs("quiet expiries", trades[expiry_month.isin(QUIET_MONTHS)])
    rows += both_costs("tightest-spread third only", rerank(trades[tight]))
    rows += both_costs("without vanished names", rerank(trades[on_time]))
    return pd.DataFrame(rows)


def spy_short_straddle(raw):
    """Sell one delta-neutral SPY straddle every month."""
    t = add_quote_stats(raw[raw.act_symbol == "SPY"].dropna(subset=["spot_T"])).set_index("entry")
    return pd.DataFrame({"mid": straddle_returns(t, 0).short, "net": straddle_returns(t, 1, COMMISSION).short,
                         "spread": t.spread})


def spy_implied_vs_realized():
    """Implied vol each month against the realized vol of the 30 trading days that followed."""
    spy = pd.read_csv(HERE / "data" / "spy_daily.csv.gz", parse_dates=["date"]).set_index("date")
    later = spy.hv.copy()
    later.index = later.index - pd.Timedelta(days=43)      # 30 trading days is about 43 calendar days
    out = pd.merge_asof(spy[["iv"]].reset_index(), later.rename("realized").rename_axis("date").reset_index(),
                        on="date", direction="nearest", tolerance=pd.Timedelta(days=4))
    return out.dropna().set_index("date")


def main():
    OUT.mkdir(exist_ok=True)
    raw = load_trades(HERE / "data")
    trades = eligible(raw[raw.act_symbol != "SPY"])

    table = cross_section(trades)
    table.round(4).to_csv(OUT / "cross_section.csv", index=False)

    monthly = pd.DataFrame({f"cost_{int(c * 100)}pct": run(trades, c, COMMISSION if c else 0).ls
                            for c in (0, 0.25, 0.5, 0.75, 1)})
    monthly.join(run(trades, 0, 0)[["long_leg", "short_leg"]]).round(5).to_csv(OUT / "monthly_returns.csv")

    r = trades.join(straddle_returns(trades, 0))
    by_bucket = r.groupby(["entry", "bucket"]).agg(long=("long", "mean"), iv=("iv", "median"),
                                                   hv_1y=("hv_1y", "median"), spread=("spread", "median"))
    by_bucket = by_bucket.groupby("bucket").mean()
    by_bucket.round(4).to_csv(OUT / "buckets.csv")

    spy = spy_short_straddle(raw)
    spy.round(5).to_csv(OUT / "spy_short_straddle.csv")
    gap = spy_implied_vs_realized()
    gap.round(4).to_csv(OUT / "spy_implied_vs_realized.csv")

    all_spreads = add_quote_stats(raw[raw.act_symbol != "SPY"]).spread
    headline = {
        "first entry": f"{trades.entry.min():%Y-%m-%d}", "last entry": f"{trades.entry.max():%Y-%m-%d}",
        "months": trades.entry.nunique(), "straddles traded or ranked": len(trades),
        "names per month (median)": int(trades.groupby("entry").size().median()),
        "median spread, every name": all_spreads.median(), "median spread, after filters": trades.spread.median(),
        "break-even share of spread (no fees)": break_even_cost(trades, 0),
        "break-even share of spread (with fees)": break_even_cost(trades),
        "SPY median spread": spy.spread.median(),
        "SPY implied > realized (share of days)": (gap.iv > gap.realized).mean(),
        "SPY implied minus realized (vol points)": (gap.iv - gap.realized).mean() * 100,
        **{f"SPY short straddle {k} {s}": summary(spy[k])[s] for k in ("mid", "net") for s in ("mean", "t", "sharpe", "worst")},
        "SPY months": len(spy),
        "SPY short straddle net win rate": (spy.net > 0).mean(), "SPY short straddle net median": spy.net.median(),
        "SPY short straddle net mean without worst month": spy.net.sort_values().iloc[1:].mean(),
        "exploratory: long-short at mid, best month": monthly.cost_0pct.max(),
        "exploratory: long-short at mid without best 3 months": monthly.cost_0pct.sort_values().iloc[:-3].mean(),
    }
    pd.Series(headline, name="value").to_csv(OUT / "headline.csv", index_label="number")

    pd.set_option("display.width", 200, "display.float_format", "{:.3f}".format)
    print(table.to_string(index=False), "\n\n", by_bucket.to_string(), "\n")
    print("\n".join(f"{k:45s} {v:.3f}" if isinstance(v, float) else f"{k:45s} {v}" for k, v in headline.items()))


if __name__ == "__main__":
    main()
