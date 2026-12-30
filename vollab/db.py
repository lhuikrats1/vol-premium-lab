"""Talking to the local Dolt options database, and working out which dates to trade."""
import io
import subprocess
import pandas as pd


def query(repo, sql):
    """Run SQL in a cloned Dolt repo and return a DataFrame."""
    out = subprocess.run(["dolt", "sql", "-r", "csv", "-q", sql], cwd=repo,
                         capture_output=True, text=True, check=True).stdout
    df = pd.read_csv(io.StringIO(out), keep_default_na=False, na_values=[""])  # keep tickers that look like "NA"
    for col in ("date", "expiration"):
        if col in df:
            df[col] = pd.to_datetime(df[col])
    return df


def trade_calendar(quote_days, first, last):
    """One trade per monthly expiry: enter 4 weeks before the third Friday, settle on it.

    A Saturday snapshot holds Friday's close, so it counts. Months where either date is missing
    are skipped for every stock, which can't favour winners or losers.
    """
    days = set(pd.to_datetime(quote_days))
    rows = []
    for month in pd.period_range(first, last, freq="M"):
        friday = pd.date_range(month.start_time, periods=31, freq="D")
        friday = friday[friday.dayofweek == 4][2]
        found = []
        for target in (friday - pd.Timedelta(days=28), friday):
            hit = [d for d in (target, target + pd.Timedelta(days=1)) if d in days]
            found.append(hit[0] if hit else None)
        if all(found):
            rows.append((friday, *found))
    return pd.DataFrame(rows, columns=["third_friday", "entry", "settle"])
