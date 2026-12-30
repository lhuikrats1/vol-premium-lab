"""League A: rules that decide each day how much SPY to hold. Input columns: open, close, vix, rf (daily)."""
import numpy as np
import pandas as pd


def rsi(close, n):
    """Wilder's RSI."""
    change = close.diff()
    up = change.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    down = (-change.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 * up / (up + down)


def month_ends(index):
    """True on the last trading day of each month. The still-open final month doesn't count."""
    month = index.to_period("M")
    return np.r_[month[1:] != month[:-1], False]


def held_until_next_month(values, index):
    """Take a decision at each month-end and keep it until the next one."""
    return pd.Series(np.where(month_ends(index), values, np.nan), index).ffill().fillna(0)


def trend_10_months(m):
    monthly = m.close[month_ends(m.index)]
    return held_until_next_month((m.close > monthly.rolling(10).mean().reindex(m.index)).astype(float), m.index)


def vol_target(m, target=0.15, cap=1.5):
    vol = m.close.pct_change().rolling(21).std() * np.sqrt(252)
    return held_until_next_month((target / vol).clip(upper=cap), m.index)


def buy_the_dip(m):
    enter = (rsi(m.close, 2) < 10) & (m.close > m.close.rolling(200).mean())
    leave = m.close > m.close.rolling(5).mean()
    state = pd.Series(np.select([enter, leave], [1.0, 0.0], np.nan), m.index)
    return state.ffill().fillna(0)


def turn_of_month(m):
    """Long over 4 nights: from the second-last close of the month to the third close of the next."""
    month = pd.Series(m.index.to_period("M"), m.index)
    day = month.groupby(month).cumcount()
    size = month.groupby(month).transform("size")
    # The last month in the data may be unfinished, so don't pretend to know when it ends
    ending = (day >= size - 2) & (month != month.iloc[-1])
    return (ending | (day < 2)).astype(float)


def variance_premium(m):
    premium = m.vix - m.close.pct_change().rolling(21).std() * np.sqrt(252) * 100
    return (premium > premium.rolling(252).median()).astype(float)


RULES = {"A2": trend_10_months, "A3": vol_target, "A4": buy_the_dip, "A6": variance_premium}


def backtest(m, weight, fill, bps=1):
    """Net return above cash, and SPY's own return above cash over the same hours.

    fill = "next open": decide at close t, own it from open t+1 to open t+2
    fill = "close":     own it from close t to close t+1 (only for schedules known in advance)
    """
    held = m.open.shift(-2) / m.open.shift(-1) - 1 if fill == "next open" else m.close.shift(-1) / m.close - 1
    market = held - m.rf
    traded = weight.diff().abs().fillna(weight.abs())
    return weight * market - traded * bps / 10_000, market


def overnight(m, bps=1):
    market = m.close.shift(-1) / m.close - 1 - m.rf
    return m.open.shift(-1) / m.close - 1 - m.rf - 2 * bps / 10_000, market
