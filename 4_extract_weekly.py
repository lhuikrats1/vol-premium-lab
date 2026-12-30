"""Step 4: weekly stock prices and option signals for ~1,500 names, for the edge hunt.

Usage:  python3 4_extract_weekly.py [path to the Dolt repo, default ~/options]
Resumable: quarters already in data/weekly are skipped. About 20 minutes from scratch.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from vollab.db import query
from vollab.pricing import implied_spots
from vollab.stock_signals import smile_points, spots_from_greeks

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else "~/options").expanduser()
DATA = Path(__file__).parent / "data"
RATES = pd.read_csv(DATA / "fed_funds.csv", index_col="month").rate_pct / 100


def week_calendar(quote_days):
    """Fridays with quotes, each paired with the last quote day 1 to 3 days earlier."""
    days = pd.DatetimeIndex(sorted(quote_days))
    rows = []
    for friday in pd.date_range("2020-01-10", days[-1], freq="W-FRI"):
        before = days[(days < friday) & (days >= friday - pd.Timedelta(days=3))]
        if friday in days and len(before):
            rows.append((friday, before[-1]))
    return pd.DataFrame(rows, columns=["friday", "signal_day"])


def one_day(day):
    q = query(REPO, "select date, act_symbol, expiration, strike, call_put, bid, ask, vol, delta from option_chain "
                    f"where date='{day:%Y-%m-%d}' and (delta between -0.65 and -0.1 or delta between 0.25 and 0.75)")
    rate = RATES[f"{day:%Y-%m}"]
    out = smile_points(q)
    out["spot"] = spots_from_greeks(q, rate)
    out["parity"] = implied_spots(q, rate)
    return out.rename_axis("act_symbol").reset_index().assign(date=day)


def main():
    (DATA / "weekly").mkdir(exist_ok=True)
    counts = query(REPO, "select date, count(*) n from volatility_history group by date")
    weeks = week_calendar(counts.date[counts.n > 1200])
    weeks.to_csv(DATA / "weekly" / "calendar.csv", index=False)
    days = pd.Series(sorted(set(weeks.friday) | set(weeks.signal_day)))

    # League C: SPY puts on the 84 monthly entry dates from step 1
    entries = sorted(pd.read_csv(f, usecols=["entry"]).entry[0] for f in (DATA / "months").glob("*.csv.gz"))
    spy = query(REPO, "select date, act_symbol, expiration, strike, call_put, bid, ask, vol, delta from option_chain "
                      "where act_symbol='SPY' and call_put='Put' and delta between -0.45 and -0.03 "
                      "and date in (" + ",".join(f"'{d}'" for d in entries) + ")")
    spy.to_csv(DATA / "weekly" / "spy_puts.csv.gz", index=False)

    hv_file = DATA / "weekly" / "hv.csv.gz"
    if not hv_file.exists():
        vol = query(REPO, "select date, act_symbol, hv_current hv from volatility_history")
        wide = vol.pivot(index="date", columns="act_symbol", values="hv")
        year = np.sqrt((wide**2).rolling("365D", min_periods=20).mean())
        both = pd.concat({"hv": wide.loc[days], "hv_1y": year.loc[days]}, axis=1).stack(future_stack=True)
        both.dropna(how="all").round(4).to_csv(hv_file)

    for quarter, group in days.groupby(days.dt.to_period("Q")):
        file = DATA / "weekly" / f"{quarter}.csv.gz"
        if not file.exists():
            with ThreadPoolExecutor(4) as pool:
                rows = pd.concat(pool.map(one_day, group)).round(4)
            half_done = file.with_name("partial.csv.gz")      # rename at the end, so a stopped run leaves no broken file
            rows.to_csv(half_done, index=False)
            half_done.rename(file)
            print(quarter, len(group), "days", flush=True)


if __name__ == "__main__":
    main()
