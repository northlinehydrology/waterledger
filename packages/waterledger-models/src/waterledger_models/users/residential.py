"""A home's water, simple first (design 0028, section 3, `residential`; Andrew, Dec 6: "simple indoor, plus a summer
extra for lawn watering and pool filling"). Shared by HomeWellsBmi and SupplySystemBmi's residential class, so a home's
water is computed the same way on a town's system or its own well. numpy only.

Every default here is a literature prior with its source, or marked [A]. Nothing is a place's number: a study sets its
people, homes, shares and season from its own records (Andrew, Dec 6: components stay general).

**Indoor:** people x a use a person, flat through the year. REU2016's 58.6 gallons a person a day is the prior (down
from REU1999's 69.3; DeOreo et al. 2016, Residential End Uses of Water, Version 2, Water Research Foundation 4309,
Executive Report, Figure 5). Its range runs from the efficient-fixture potential, 36.7 (same report), to REU1999's 69.3.
No end-use breakdown and no day-of-week shape at first. A small part of indoor water is consumed (drinking, cooking,
humidifiers): 2-5% [A: towns-and-homes.md 3.2], central 3%.

**The summer extra**, on top of indoor in the watering season:
- *lawns:* homes' irrigated area x an application ratio below 1 x max(0, Kc ETo - recent rain), a rain-day skip and no
  soil store (`outdoor.lawn_mm`). REU2016: 72% of homes put on less than 70% of the lawn's theoretical need.
- *pools:* a share of homes with pools x a refill spread over the opening weeks, plus top-ups at the open water's
  evaporation (Kc 1.05 x ETo, FAO-56 Table 12) less the rain on it. Pool water is consumed [A].
- *the rest* (gardens, car washing, filling): a small summer use a person [A].

**Loads**, as mass added to the wastewater a home returns:
- nitrogen: 5 kg a person a year leaving the septic tank, about 4 reaching groundwater after 20% drainfield
  attenuation (the Chesapeake Bay Program's onsite expert panel, Tetra Tech 2012; USGS's Wisconsin nitrate model uses
  4.13). The same load a person reaches a sewer [A: raw sewage at EPA 1992's 11.2 g a person a day, 4.1 kg a year, is
  within the range].
- chloride: diet, about 1.9 kg a person a year [A: CDC's average U.S. sodium intake above 3,400 mg a day, as NaCl,
  1.54 g Cl per g Na, all to wastewater]; and water softeners, about 83 kg Cl a softening household a year [A: the
  Minnesota DNR's 25 lb of salt a month, 300 lb a year = 136 kg NaCl, 61% chloride] times the share of homes that
  soften [A: no source found; 0.5, range 0.2-0.8].
"""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass, field, fields

import numpy as np

from waterledger_models.users import outdoor

GAL_M3 = 3.785411784e-3
YEAR_DAYS = 365.25

INDOOR_GPCD = 58.6                  # DeOreo et al. 2016 (REU2016)
INDOOR_GPCD_RANGE = (36.7, 69.3)    # REU2016's efficient-fixture potential to REU1999
PERSONS_PER_HOUSEHOLD = 2.65        # REU2016's homes; a study sets its Census figure
INDOOR_CONSUMED = 0.03              # [A] 2-5%
INDOOR_CONSUMED_RANGE = (0.02, 0.05)
# The summer extra
SEASON = ("04-15", "10-15")         # [A] a study sets its own watering season
IRRIGATED_M2_PER_HOME = 200.0       # [A] lawn watered, averaged over every home (those that don't water count 0)
IRRIGATED_RANGE = (50.0, 500.0)     # [A]
APPLICATION_RATIO = 0.5             # [A] below 1: REU2016, 72% of homes under 70% of the theoretical requirement
APPLICATION_RANGE = (0.2, 1.0)
RAIN_SKIP_MM = 2.5                  # [A] no watering on a day with this much rain
RAIN_DAYS = 7                       # [A] the recent rain's window
POOL_SHARE = 0.05                   # [A] about 8% of U.S. households have a pool (10.4 million residential pools,
                                    #     PHTA, over ACS's 128 million households); lower in the North
POOL_SHARE_RANGE = (0.0, 0.15)
POOL_AREA_M2 = 37.0                 # [A] 400 sq ft
POOL_VOLUME_M3 = 75.7               # [A] 20,000 gallons
POOL_REFILL = 0.3                   # [A] share of the volume refilled at opening
POOL_OPENING = ("05-15", "06-15")   # [A] the refill spread over these weeks
POOL_SEASON = ("05-15", "09-15")    # [A] top-ups
OTHER_GPCD = 2.0                    # [A] gardens, car washing, filling, in the watering season
OTHER_RANGE = (0.0, 5.0)
# Loads
N_KG_PERSON_YEAR = 5.0              # leaving the tank (Chesapeake Bay Program panel, Tetra Tech 2012)
N_RANGE = (4.1, 5.6)                # EPA 1992's 11.2 g a day; Wisconsin single-family 5.6
DRAINFIELD_N_REMOVAL = 0.2          # same panel: 5 -> 4 kg to groundwater
DIET_CL_KG_PERSON_YEAR = 1.9        # [A] CDC sodium intake, as NaCl
SOFTENER_CL_KG_HOME_YEAR = 83.0     # [A] Minnesota DNR, 300 lb salt a year
SOFTENER_SHARE = 0.5                # [A]
SOFTENER_RANGE = (0.2, 0.8)


def _mmdd(x):
    x = str(x)
    dt.date.fromisoformat("2000-" + x)
    return x


@dataclass
class Homes:
    """The settings of a group of homes' water (every one a prior with its source above). Built from a config dict by
    Homes.from_config; unknown keys are refused."""
    indoor_gpcd: float = INDOOR_GPCD
    indoor_consumed: float = INDOOR_CONSUMED
    persons_per_household: float = PERSONS_PER_HOUSEHOLD
    season: tuple = SEASON
    irrigated_m2_per_home: float = IRRIGATED_M2_PER_HOME
    application_ratio: float = APPLICATION_RATIO
    turf: str = "cool"                         # FAO-56 Table 12: cool (Kc 0.95) or warm season (0.85) turf
    kc: float | None = None                    # overrides the turf's Kc
    rain_skip_mm: float = RAIN_SKIP_MM
    rain_days: int = RAIN_DAYS
    pool_share: float = POOL_SHARE
    pool_area_m2: float = POOL_AREA_M2
    pool_volume_m3: float = POOL_VOLUME_M3
    pool_refill: float = POOL_REFILL
    pool_opening: tuple = POOL_OPENING
    pool_season: tuple = POOL_SEASON
    other_gpcd: float = OTHER_GPCD
    n_kg_person_year: float = N_KG_PERSON_YEAR
    drainfield_n_removal: float = DRAINFIELD_N_REMOVAL
    diet_cl_kg_person_year: float = DIET_CL_KG_PERSON_YEAR
    softener_cl_kg_home_year: float = SOFTENER_CL_KG_HOME_YEAR
    softener_share: float = SOFTENER_SHARE
    provenance: dict = field(default_factory=dict)

    @classmethod
    def from_config(cls, cfg):
        cfg = dict(cfg or {})
        names = {f.name for f in fields(cls)} - {"provenance"}
        unknown = set(cfg) - names
        if unknown:
            raise ValueError(f"unknown residential settings: {sorted(unknown)}")
        h = cls(**{k: (tuple(_mmdd(x) for x in v) if k in ("season", "pool_opening", "pool_season") else v) for k, v in cfg.items()})
        h.provenance = {k: ("declared" if k in cfg else "ratio") for k in names}
        h.check()
        return h

    def check(self):
        for k in ("indoor_gpcd", "persons_per_household", "irrigated_m2_per_home", "application_ratio", "rain_skip_mm",
                  "pool_area_m2", "pool_volume_m3", "other_gpcd", "n_kg_person_year", "diet_cl_kg_person_year",
                  "softener_cl_kg_home_year"):
            if not getattr(self, k) >= 0:
                raise ValueError(f"{k} can't be negative")
        for k in ("indoor_consumed", "pool_share", "pool_refill", "drainfield_n_removal", "softener_share"):
            if not 0 <= getattr(self, k) <= 1:
                raise ValueError(f"{k} is 0 to 1")
        if self.turf not in outdoor.KC_TURF:
            raise ValueError(f"turf is one of {tuple(outdoor.KC_TURF)}")
        if not self.persons_per_household > 0:
            raise ValueError("persons_per_household must be positive")
        if int(self.rain_days) < 1:
            raise ValueError("rain_days is at least 1")
        self.rain_days = int(self.rain_days)

    @property
    def lawn_kc(self):
        return outdoor.KC_TURF[self.turf] if self.kc is None else float(self.kc)

    # -----------------------------------------------------------------------------------------------------------------
    def indoor_m3(self, people):
        """Indoor water, m3 a day."""
        return people * self.indoor_gpcd * GAL_M3

    def summer_m3(self, date, homes, people, eto_mm, rain_mm, rain_recent_mm):
        """The summer extra, m3 a day: (lawns, pools, the rest). `rain_recent_mm` is the mean rain of the last
        rain_days days, today included."""
        lawn = pool = other = 0.0
        if outdoor.in_season(date, self.season):
            lawn = homes * self.irrigated_m2_per_home * outdoor.lawn_mm(
                eto_mm, rain_mm, rain_recent_mm, self.application_ratio, self.lawn_kc, self.rain_skip_mm) / 1000.0
            other = people * self.other_gpcd * GAL_M3
        if self.pool_share > 0:
            pools = homes * self.pool_share
            if outdoor.in_season(date, self.pool_opening):
                a, b = (dt.date.fromisoformat(f"{date.year}-{x}") if x != "02-29" else dt.date(date.year, 3, 1)
                        for x in self.pool_opening)
                n = ((b - a).days if b >= a else (b - a).days + 365) + 1
                pool += pools * self.pool_volume_m3 * self.pool_refill / n
            if outdoor.in_season(date, self.pool_season):
                pool += pools * self.pool_area_m2 * max(outdoor.KC_OPEN_WATER * eto_mm - rain_mm, 0.0) / 1000.0
        return lawn, pool, other

    # -----------------------------------------------------------------------------------------------------------------
    def nitrogen_kg_day(self, people):
        """Nitrogen people put in their wastewater, kg a day (leaving a septic tank; reaching a sewer [A])."""
        return people * self.n_kg_person_year / YEAR_DAYS

    def chloride_kg_day(self, people, homes):
        """Chloride people and their softeners put in their wastewater, kg a day."""
        return (people * self.diet_cl_kg_person_year + homes * self.softener_share * self.softener_cl_kg_home_year) / YEAR_DAYS


LOADS = ("nitrogen", "chloride")


def load_of(species, kind=None):
    """Which residential load a species carries: `kind` where a configuration names it (nitrogen, chloride or none),
    else by name [A]: a name with "chlor" is chloride, one with "nitr" (nitrate, nitrogen) nitrogen, others none."""
    if kind is not None:
        if kind not in LOADS + ("none",):
            raise ValueError(f"a species' load is one of {LOADS + ('none',)}")
        return None if kind == "none" else kind
    s = species.lower()
    if "chlor" in s:
        return "chloride"
    if "nitr" in s:
        return "nitrogen"
    return None


class RainMemory:
    """The last days' rain (mm), for the lawn term's recent rain; a list carried as a component's state."""

    @staticmethod
    def new(n):
        return [math.nan] * int(n)

    @staticmethod
    def push(mem, rain_mm):
        """Today's rain in; returns (the new memory, the mean over the days known, today included)."""
        mem = list(mem[1:]) + [float(rain_mm)]
        known = [x for x in mem if not math.isnan(x)]
        return mem, (float(np.mean(known)) if known else 0.0)
