"""A water user's calendar (design 0028, section 3): weekdays, holidays, seasonal occupancy (campgrounds, schools),
production campaigns, and a growing-degree-day shift of a harvest campaign [A]. numpy only.

A calendar gives each date a factor on a user's daily demand. Every shape is normalized so a declared rate keeps its
meaning: a weekday shape averages 1 over the week, a monthly shape makes the year's total the rate times its days.
"""
from __future__ import annotations

import calendar as _calendar
import datetime as dt

import numpy as np

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def monthly_factors(shape, year):
    """Twelve multipliers for a year, scaled so the year's days times them sum to the year's days: a rate times the
    factor of each day's month gives the year the rate times its days (a permitted volume over a year stays the permit)."""
    s = np.asarray(shape, dtype=float)
    if s.shape != (12,) or (s < 0).any() or not s.sum() > 0:
        raise ValueError("a monthly shape is 12 non-negative numbers, not all zero")
    days = np.array([_calendar.monthrange(year, m)[1] for m in range(1, 13)], dtype=float)
    return s * days.sum() / (s * days).sum()


def weekday_factors(shape):
    """Seven multipliers, Monday first, scaled to average 1 over the week."""
    s = np.asarray(shape, dtype=float)
    if s.shape != (7,) or (s < 0).any() or not s.sum() > 0:
        raise ValueError("a weekday shape is 7 non-negative numbers, Monday first, not all zero")
    return s * 7.0 / s.sum()


def _observed(d):
    """A federal holiday on a Saturday is observed the Friday before, on a Sunday the Monday after (5 U.S.C. 6103(b))."""
    if d.weekday() == 5:
        return d - dt.timedelta(days=1)
    if d.weekday() == 6:
        return d + dt.timedelta(days=1)
    return d


def _nth_weekday(year, month, weekday, n):
    """The nth (1-based; -1 for the last) given weekday (0 Monday) of a month."""
    if n > 0:
        first = dt.date(year, month, 1)
        return first + dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    last = dt.date(year, month, _calendar.monthrange(year, month)[1])
    return last - dt.timedelta(days=(last.weekday() - weekday) % 7)


def us_federal_holidays(year):
    """The observed dates of the U.S. federal holidays in a year (5 U.S.C. 6103(a); Juneteenth from 2021)."""
    days = {
        _observed(dt.date(year, 1, 1)),                 # New Year's Day
        _nth_weekday(year, 1, 0, 3),                    # Birthday of Martin Luther King, Jr. (from 1986)
        _nth_weekday(year, 2, 0, 3),                    # Washington's Birthday
        _nth_weekday(year, 5, 0, -1),                   # Memorial Day
        _observed(dt.date(year, 7, 4)),                 # Independence Day
        _nth_weekday(year, 9, 0, 1),                    # Labor Day
        _nth_weekday(year, 10, 0, 2),                   # Columbus Day
        _observed(dt.date(year, 11, 11)),               # Veterans Day
        _nth_weekday(year, 11, 3, 4),                   # Thanksgiving Day
        _observed(dt.date(year, 12, 25)),               # Christmas Day
    }
    if year >= 2021:
        days.add(_observed(dt.date(year, 6, 19)))       # Juneteenth National Independence Day (Pub. L. 117-17)
    if year < 1986:
        days.discard(_nth_weekday(year, 1, 0, 3))
    return days


def _mmdd(text):
    text = str(text)
    dt.date.fromisoformat("2000-" + text)               # a leap year, so 02-29 passes
    return text


def in_window(mmdd, start, end):
    """Whether a MM-DD is in a window, both ends included; a window from autumn to spring wraps the year's end."""
    return start <= mmdd <= end if start <= end else (mmdd >= start or mmdd <= end)


class Calendar:
    """A user's factor on each date: weekday shape x holiday factor x seasonal factors x campaign factors.

        weekday: [7 numbers, Monday first]     normalized to average 1 (default flat)
        holiday: 0.5                           the factor on a federal holiday (default 1: holidays like any day)
        seasons: [[MM-DD, MM-DD, factor]]      occupancy windows (a campground's summer, a school's term); outside every
                                               window the factor is `off_season` (default 1); a window wraps the year's end
        off_season: 0                          the factor outside every season window
        campaigns: [[YYYY-MM-DD, YYYY-MM-DD, factor]]   dated production runs (a cannery's pack); outside them `off_campaign`
        off_campaign: 1
    """

    def __init__(self, weekday=None, holiday=1.0, seasons=None, off_season=1.0, campaigns=None, off_campaign=1.0):
        self.weekday = None if weekday is None else weekday_factors(weekday)
        self.holiday = float(holiday)
        self.seasons = tuple((_mmdd(a), _mmdd(b), float(f)) for a, b, f in (seasons or ()))
        self.off_season = float(off_season)
        self.campaigns = tuple((dt.date.fromisoformat(str(a)), dt.date.fromisoformat(str(b)), float(f)) for a, b, f in (campaigns or ()))
        self.off_campaign = float(off_campaign)
        for x in (self.holiday, self.off_season, self.off_campaign, *(s[2] for s in self.seasons), *(c[2] for c in self.campaigns)):
            if not x >= 0:
                raise ValueError("calendar factors can't be negative")
        self._holidays = {}

    @classmethod
    def from_config(cls, cfg):
        cfg = dict(cfg or {})
        unknown = set(cfg) - {"weekday", "holiday", "seasons", "off_season", "campaigns", "off_campaign"}
        if unknown:
            raise ValueError(f"unknown calendar settings: {sorted(unknown)}")
        return cls(**cfg)

    def is_flat(self):
        return (self.weekday is None and self.holiday == 1.0 and not self.seasons and self.off_season == 1.0
                and not self.campaigns and self.off_campaign == 1.0)

    def factor(self, date):
        f = 1.0
        if self.weekday is not None:
            f *= self.weekday[date.weekday()]
        if self.holiday != 1.0:
            hol = self._holidays.get(date.year)
            if hol is None:
                hol = self._holidays[date.year] = us_federal_holidays(date.year)
            if date in hol:
                f *= self.holiday
        if self.seasons:
            mmdd = date.isoformat()[5:]
            hits = [s[2] for s in self.seasons if in_window(mmdd, s[0], s[1])]
            f *= hits[0] if hits else self.off_season
        if self.campaigns:
            hits = [c[2] for c in self.campaigns if c[0] <= date <= c[1]]
            f *= hits[0] if hits else self.off_campaign
        return f


def growing_degree_days(tmax_c, tmin_c, base_c=10.0, cap_c=30.0):
    """Daily growing degree days by the averaging method with the maximum capped at cap_c and both limits raised to
    base_c (the 50/86 F method for corn and many vegetables; McMaster and Wilhelm 1997, method 2) [A: base and cap by crop]."""
    hi = np.clip(np.asarray(tmax_c, dtype=float), base_c, cap_c)
    lo = np.clip(np.asarray(tmin_c, dtype=float), base_c, cap_c)
    return (hi + lo) / 2.0 - base_c


def gdd_date(start, gdd_daily, target):
    """The first date the growing degree days accumulated from `start` (a date, the first day of `gdd_daily`) reach
    `target`, or None if they never do."""
    c = np.cumsum(np.asarray(gdd_daily, dtype=float))
    i = int(np.searchsorted(c, target))
    return None if i >= c.size else start + dt.timedelta(days=i)


def shift_campaign(campaign, normal_start, start):
    """A harvest campaign moved by the difference between this year's start (from gdd_date) and its normal start [A]:
    ((first, last, factor), normal date, this year's date) -> the moved campaign, its length kept."""
    first, last, f = campaign
    d = start - normal_start
    return (first + d, last + d, f)
