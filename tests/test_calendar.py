import pandas as pd
from vollab.db import trade_calendar


def test_calendar_skips_month_when_expiry_quotes_are_missing():
    days = pd.to_datetime(["2023-10-20", "2023-11-17", "2023-11-29", "2023-12-15"])
    cal = trade_calendar(days, "2023-11", "2023-12")
    assert cal.entry.tolist() == [pd.Timestamp("2023-10-20"), pd.Timestamp("2023-11-17")]
    cal = trade_calendar(days.drop(pd.Timestamp("2023-11-17")), "2023-11", "2023-12")
    assert cal.empty


def test_saturday_snapshots_count_as_friday_close():
    days = pd.to_datetime(["2019-06-22", "2019-07-20"])
    cal = trade_calendar(days, "2019-07", "2019-07")
    assert cal.entry[0] == pd.Timestamp("2019-06-22") and cal.settle[0] == pd.Timestamp("2019-07-20")
