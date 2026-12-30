"""Step 1: pull what we need out of the 8 GB options database into small files in data/.

Usage:  python3 1_extract.py [path to the Dolt repo, default ~/options]
Needs the `dolt` command. You only have to rerun this if you update the database: months already
in data/months are skipped, so it carries on where it stopped. Delete that folder to rebuild it all
(do that if you change any code in vollab/, or you'll be mixing old and new logic).
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from vollab.db import query, trade_calendar
from vollab.pricing import implied_spots
from vollab.straddle import BIG_MOVE, pick_straddles, split_factor

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else "~/options").expanduser()
DATA = Path(__file__).parent / "data"
RATES = pd.read_csv(DATA / "fed_funds.csv", index_col="month").rate_pct / 100
# Corporate actions the automatic split check can't get right, looked up by hand (nan = skip the trade)
BY_HAND = {
    ("XOP", "2020-03-20"): 0.25,     # real 1-for-4 reverse split, but HV was already 170%
    ("IR", "2020-02-21"): np.nan,    # ticker reused: Ingersoll-Rand became TT, Gardner Denver took IR
    ("SITC", "2024-09-20"): np.nan,  # Curbline spin-off, happens to look like a clean 4:1
}
FIELDS = "date, act_symbol, expiration, strike, call_put, bid, ask, vol, delta"


def rate_on(day):
    return RATES[f"{day:%Y-%m}"]


def load_vol_history():
    """Vendor's realized (hv) and implied (iv) vol for every name and day."""
    vol = query(REPO, "select date, act_symbol, hv_current hv, iv_current iv from volatility_history")
    return vol.sort_values(["act_symbol", "date"]).reset_index(drop=True)


def quotes_on(day, where=""):
    return query(REPO, f"select {FIELDS} from option_chain where date='{day:%Y-%m-%d}' "
                       f"and abs(delta) between 0.2 and 0.8 {where}")


def signals_before(vol, day):
    """HV and IV known strictly before `day`: last IV, last HV, and RMS of HV over the past year."""
    past = vol[(vol.date < day) & (vol.date >= day - pd.Timedelta(days=365))]
    g = past.assign(hv2=past.hv**2).groupby("act_symbol")
    last = g[["date", "hv", "iv"]].last().rename(columns={"date": "signal_date"})
    last["hv_1y"] = np.sqrt(g.hv2.mean())
    last["n_hv"] = g.hv.count()
    return last[last.signal_date >= day - pd.Timedelta(days=8)]


def spot_paths(symbols, start, end):
    """Every recoverable price between two dates for a few names (days x symbols table)."""
    names = ",".join(f"'{s}'" for s in symbols)
    days = ",".join(f"'{d:%Y-%m-%d}'" for d in pd.date_range(start, end))
    q = query(REPO, f"select {FIELDS} from option_chain where date in ({days}) and act_symbol in ({names}) "
                    f"and abs(delta) between 0.2 and 0.8")
    return pd.DataFrame({day: implied_spots(chain, rate_on(day)) for day, chain in q.groupby("date")}).T


def settle(t, spot_T, vol, month):
    """Add the settlement price: handles vanished names and stock splits."""
    t["raw_spot_T"] = t.act_symbol.map(spot_T).astype(float)
    t["settled_on"] = month.settle
    t["split"] = 1.0
    during = vol[(vol.date > month.entry) & (vol.date <= month.settle)]
    t["hv_T"] = t.act_symbol.map(during.groupby("act_symbol").hv.last())

    # Only names that vanished or moved a lot need a closer look at their price path
    vanished = t.raw_spot_T.isna()
    big_move = np.log(t.raw_spot_T / t.spot).abs() > BIG_MOVE
    check = t.act_symbol[vanished | big_move].tolist()
    paths = spot_paths(check, month.entry, month.settle)
    hvs = vol[vol.act_symbol.isin(check) & vol.date.between(month.entry, month.settle)]
    hvs = hvs.pivot(index="date", columns="act_symbol", values="hv")

    for i, name in t.act_symbol[vanished | big_move].items():
        path = paths[name].dropna() if name in paths else pd.Series(dtype=float)
        if len(path) < 2 or name not in hvs:
            continue
        if vanished[i]:
            t.loc[i, ["raw_spot_T", "settled_on"]] = path.iloc[-1], path.index[-1]
        t.loc[i, "split"] = split_factor(path, hvs[name])
    for (symbol, entry), factor in BY_HAND.items():
        if month.entry == pd.Timestamp(entry):
            t.loc[t.act_symbol == symbol, "split"] = factor
    t["spot_T"] = t.raw_spot_T * t.split
    return t


def one_month(month):
    """All straddles for one monthly expiry, from entry quotes to settlement price."""
    file = DATA / "months" / f"{month.third_friday:%Y-%m}.csv.gz"
    if file.exists():
        return
    quotes = quotes_on(month.entry)
    spot_0 = implied_spots(quotes, rate_on(month.entry))
    spot_T = implied_spots(quotes_on(month.settle), rate_on(month.settle))
    this_expiry = quotes.expiration.between(month.third_friday - pd.Timedelta(days=2),
                                            month.third_friday + pd.Timedelta(days=1))
    t = pick_straddles(quotes[this_expiry], spot_0)
    t = t.merge(signals_before(VOL, month.entry), left_on="act_symbol", right_index=True, how="left")
    t = settle(t, spot_T, VOL, month)
    t.insert(0, "entry", month.entry)
    print(f"{month.entry:%Y-%m-%d}: {len(t)} straddles, {(t.settled_on != month.settle).sum()} vanished, "
          f"{(t.split != 1).sum()} splits", flush=True)
    t.round(5).to_csv(file, index=False)


def main():
    global VOL                      # shared with the worker threads
    (DATA / "months").mkdir(exist_ok=True)
    VOL = load_vol_history()
    days = np.sort(VOL.date.unique())
    calendar = trade_calendar(days, "2019-03", "2026-11")
    print(f"{len(VOL):,} vol readings, {len(calendar)} tradable months")
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one_month, [m for _, m in calendar.iterrows()]))

    spy = query(REPO, f"select {FIELDS} from option_chain where act_symbol='SPY' "
                      f"and abs(delta) between 0.2 and 0.8 and date in ("
                      + ",".join(f"'{d:%Y-%m-%d}'" for d in pd.DatetimeIndex(days)) + ")")
    spots = pd.Series({d: implied_spots(c, rate_on(d)).get("SPY") for d, c in spy.groupby("date")}, name="spot")
    out = VOL[VOL.act_symbol == "SPY"].set_index("date")[["hv", "iv"]].join(spots)
    out.round(5).to_csv(DATA / "spy_daily.csv.gz")


if __name__ == "__main__":
    main()
