"""Trading-day rules shared by every page: which session a price belongs to, how many US sessions are left before an
expiry, and whether the last two closes in a series are really one session apart. Pure logic, no network."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
from pandas.tseries.holiday import (AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr,
                                    USMemorialDay, USPresidentsDay, USThanksgivingDay, nearest_workday, sunday_to_monday)

import config

NY = "America/New_York"
FUTURES_ROLLOVER_HOUR = 18           # CME: from 6 PM ET trading counts as the next business day


def exchange_tz(ticker: str) -> str:
    """Time zone of the exchange whose calendar day a daily bar uses."""
    if ticker in config.EXCHANGE_TZ:
        return config.EXCHANGE_TZ[ticker]
    if ticker.endswith("-USD"):
        return "UTC"                                    # crypto days run midnight to midnight UTC
    return "Europe/London" if ticker.endswith("=X") else NY


def trade_day(ticker: str, ts: pd.Timestamp) -> pd.Timestamp:
    """The session a quote belongs to. `ts` without a time zone is New York time (what every quote feed here returns)."""
    t = pd.Timestamp(ts)
    t = t.tz_localize(NY) if t.tzinfo is None else t
    local = t.tz_convert(exchange_tz(ticker)).tz_localize(None)
    day = local.normalize()
    if ticker.endswith("=F"):
        if local.hour >= FUTURES_ROLLOVER_HOUR:
            day += pd.Timedelta(days=1)
        while day.weekday() >= 5:
            day += pd.Timedelta(days=1)
    return day


# ----------------------------------------------------------------------------------- gaps in daily closes
def note_gaps(df: pd.DataFrame, days) -> pd.DataFrame:
    """Remember sessions that traded but have no close, so nobody reads a two-session move as one day."""
    df.attrs["gaps"] = sorted({f"{pd.Timestamp(d):%Y-%m-%d}" for d in days})
    return df


def one_day_ok(close: pd.Series) -> bool:
    """False when the change between the last two closes isn't a real 1-day move (missing session or contract roll)."""
    if close.attrs.get("roll_unknown"):
        return False
    s = close.dropna()
    if len(s) < 2:
        return False
    return not any(s.index[-2] < pd.Timestamp(g) < s.index[-1] for g in close.attrs.get("gaps", ()))


def day_change(close: pd.Series) -> float:
    """1-day % change, or NaN when the previous session's close isn't known."""
    s = close.dropna()
    return float((s.iloc[-1] / s.iloc[-2] - 1) * 100) if one_day_ok(close) else float("nan")


# ----------------------------------------------------------------------------------- US market calendar
class _NYSE(AbstractHolidayCalendar):
    rules = [Holiday("New Year", month=1, day=1, observance=sunday_to_monday), USMartinLutherKingJr, USPresidentsDay,
             GoodFriday, USMemorialDay,
             Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
             Holiday("Independence Day", month=7, day=4, observance=nearest_workday), USLaborDay, USThanksgivingDay,
             Holiday("Christmas", month=12, day=25, observance=nearest_workday)]


def us_holidays(start: dt.date, end: dt.date) -> np.ndarray:
    return _NYSE().holidays(pd.Timestamp(start), pd.Timestamp(end)).values.astype("datetime64[D]")


def sessions_left(asof: pd.Timestamp, expiry: pd.Timestamp) -> int:
    """US sessions still to trade through the expiry day's 4 PM close. `asof` without a time zone is New York time."""
    t = pd.Timestamp(asof)
    t = t.tz_convert(NY).tz_localize(None) if t.tzinfo else t
    first = t.normalize() + pd.Timedelta(days=1 if t.hour >= 16 else 0)
    end = pd.Timestamp(expiry).normalize() + pd.Timedelta(days=1)
    if end <= first:
        return 0
    return int(np.busday_count(first.date(), end.date(), holidays=us_holidays(first.date(), end.date())))
