"""Outdoor water (design 0028, section 3, `outdoor`): reference ET, the simple lawn term homes and towns use, and an
FAO-56 root-zone bucket for turf, where irrigation is the whole user. numpy only.

**Reference ET.** The input where a run sets it (`atmosphere_bottom_air__reference_evapotranspiration_volume_flux`,
m s-1: gridMET's ETo from the study's pack through Basin Ledger's B0). Otherwise FAO-56 Penman-Monteith for a grass
reference at a daily step (Allen et al. 1998, FAO Irrigation and Drainage Paper 56, eq. 6; the ASCE standardized short
reference gridMET reports is the same equation at a daily step, ASCE-EWRI 2005) from the users' five weather
variables (B0: SWAT+'s station: maximum and minimum temperature, humidity, solar radiation, wind) [A: the fallback;
S2, Dec 6]. SWAT+'s own PET is not passed: SWAT+ computes it during its day, after the users have stepped.

Fallbacks for a variable a run doesn't give, each FAO-56's own:
    humidity      ea from the minimum temperature as the dew point (eq. 48)
    solar         Hargreaves' radiation formula, kRs 0.16 for an interior site (eq. 50); with no temperature range,
                  half the extraterrestrial radiation [A: Angstrom's as + bs n/N at n/N 0.5]
    wind          2 m s-1 at 2 m (FAO-56, chapter 3: the average over 2,000 stations, "as a temporary estimate")
    pressure      from the elevation (eq. 7): gridMET has no pressure
    max and min   the day's mean for both, where only a mean temperature is given [A]: Basin Ledger's B0 hands a daily
                  user the step's start of its hourly curve, so a daily user should be given the day's maximum and minimum

**The lawn term** (homes and towns; Andrew, Dec 6: simple first). In the watering season, on a day without rain over
the skip depth: irrigated area x an application ratio below 1 x max(0, Kc ETo - the mean rain of the last days), no
soil store. REU2016 found 72% of homes applied less than 70% of the lawn's theoretical requirement (DeOreo et al.
2016), so the ratio is below 1 [A: central 0.5]. Turf's Kc is FAO-56 Table 12's (turf grass, mid-season: cool season
0.95, warm season 0.85); older "0.8 of ET" figures were fitted to other ET methods (Smeal et al. 2003).

**The turf bucket** (FAO-56 chapter 8, eqs. 82-86): a root zone's depletion, with water stress below the readily
available water and irrigation when the depletion passes it, refilling the zone by an application ratio of the
depletion. For golf courses, campuses and school fields (S5).
"""
from __future__ import annotations

import csv
import datetime as dt
import math
from dataclasses import dataclass

import numpy as np

# Names (design 0028 section 3; Basin Ledger's weather names, B0)
TMAX = "atmosphere_bottom_air__max_of_temperature"                      # degC   (Basin Ledger weather.py's name)
TMIN = "atmosphere_bottom_air__min_of_temperature"                      # degC
TEMP = "atmosphere_bottom_air__temperature"                             # degC   the day's mean, where max and min aren't given
RH = "atmosphere_bottom_air_water_vapor__relative_saturation"           # percent
PRECIP = "atmosphere_water__liquid_equivalent_precipitation_rate"       # mm s-1 (B0: the day's mean rate)
SHORTWAVE = "land_surface_radiation~incoming~shortwave__energy_flux"    # W m-2
WIND = "atmosphere_bottom_air_flow__speed"                              # m s-1 at the station's height (gridMET: 10 m)
ETO = "atmosphere_bottom_air__reference_evapotranspiration_volume_flux"  # m s-1 (S2, Basin Ledger 4aa2bd8)
WEATHER_INPUTS = {TMAX: "degC", TMIN: "degC", TEMP: "degC", RH: "percent", PRECIP: "mm s-1", SHORTWAVE: "W m-2",
                  WIND: "m s-1", ETO: "m s-1"}

DAY = 86400.0
GSC = 0.0820            # MJ m-2 min-1, the solar constant (FAO-56 eq. 21)
SIGMA = 4.903e-9        # MJ K-4 m-2 day-1, Stefan-Boltzmann (FAO-56 eq. 39)
KRS = 0.16              # Hargreaves' radiation adjustment, interior sites (FAO-56 eq. 50)
U2_DEFAULT = 2.0        # m s-1 at 2 m where no wind is measured (FAO-56, chapter 3)
W_M2_TO_MJ_DAY = 0.0864  # W m-2 over a day in MJ m-2 day-1

# Turf (FAO-56 Table 12, turf grass, mid-season Kc; Table 22, depletion fraction p)
KC_TURF = {"cool": 0.95, "warm": 0.85}
KC_TURF_RANGE = {"cool": (0.90, 0.95), "warm": (0.80, 0.85)}
P_TURF = {"cool": 0.40, "warm": 0.50}
KC_OPEN_WATER = 1.05    # FAO-56 Table 12, open water < 2 m deep (a pool's surface)


def sat_vapor_pressure(t_c):
    """e°(T), kPa (FAO-56 eq. 11)."""
    t = np.asarray(t_c, dtype=float)
    return 0.6108 * np.exp(17.27 * t / (t + 237.3))


def pressure_kpa(elevation_m):
    """Atmospheric pressure from elevation, kPa (FAO-56 eq. 7)."""
    return 101.3 * ((293.0 - 0.0065 * np.asarray(elevation_m, dtype=float)) / 293.0) ** 5.26


def extraterrestrial_radiation(latitude_deg, doy):
    """Ra, MJ m-2 day-1 (FAO-56 eqs. 21-25)."""
    phi = np.radians(latitude_deg)
    j = np.asarray(doy, dtype=float)
    dr = 1.0 + 0.033 * np.cos(2 * np.pi * j / 365.0)
    delta = 0.409 * np.sin(2 * np.pi * j / 365.0 - 1.39)
    ws = np.arccos(np.clip(-np.tan(phi) * np.tan(delta), -1.0, 1.0))
    return 24.0 * 60.0 / np.pi * GSC * dr * (ws * np.sin(phi) * np.sin(delta) + np.cos(phi) * np.cos(delta) * np.sin(ws))


def wind_2m(u, height_m):
    """Wind at 2 m from wind at a height, log profile over grass (FAO-56 eq. 47)."""
    if height_m == 2.0:
        return np.asarray(u, dtype=float)
    return np.asarray(u, dtype=float) * 4.87 / math.log(67.8 * height_m - 5.42)


def reference_et(tmax, tmin, latitude_deg, doy, rh=None, ea=None, rs_mj=None, u=None, wind_height_m=2.0, elevation_m=0.0):
    """FAO-56 Penman-Monteith grass reference ET, mm a day (eq. 6, G = 0 at a daily step). Vectorized.

    tmax, tmin degC; rh the day's mean relative humidity, percent (eq. 19), or ea the actual vapor pressure, kPa; rs_mj
    solar radiation, MJ m-2 day-1; u wind, m s-1 at wind_height_m. A None (or NaN) takes the fallback in the module's
    docstring."""
    tmax, tmin = np.asarray(tmax, dtype=float), np.asarray(tmin, dtype=float)
    tmean = 0.5 * (tmax + tmin)
    es = 0.5 * (sat_vapor_pressure(tmax) + sat_vapor_pressure(tmin))
    fallback_ea = sat_vapor_pressure(tmin)                                   # eq. 48: Tdew ~ Tmin
    if ea is None and rh is not None:
        ea = np.clip(np.asarray(rh, dtype=float), 0.0, 100.0) / 100.0 * es
    ea = fallback_ea if ea is None else np.where(np.isnan(ea), fallback_ea, ea)
    ea = np.minimum(ea, es)
    delta = 4098.0 * sat_vapor_pressure(tmean) / (tmean + 237.3) ** 2
    gamma = 0.665e-3 * pressure_kpa(elevation_m)
    ra = extraterrestrial_radiation(latitude_deg, doy)
    rso = (0.75 + 2e-5 * np.asarray(elevation_m, dtype=float)) * ra
    rng = np.maximum(tmax - tmin, 0.0)
    fallback_rs = np.where(rng > 0, KRS * np.sqrt(rng) * ra, 0.5 * ra)
    rs = fallback_rs if rs_mj is None else np.where(np.isnan(rs_mj), fallback_rs, np.asarray(rs_mj, dtype=float))
    rs = np.clip(rs, 0.0, None)
    ratio = np.clip(np.divide(rs, rso, out=np.ones_like(rs * rso), where=rso > 0), 0.25, 1.0)   # Rs/Rso in [0.25, 1] (FAO-56, eq. 39 notes)
    rns = 0.77 * rs                                                          # albedo 0.23 (eq. 38)
    rnl = SIGMA * 0.5 * ((tmax + 273.16) ** 4 + (tmin + 273.16) ** 4) * (0.34 - 0.14 * np.sqrt(ea)) * (1.35 * ratio - 0.35)
    rn = rns - rnl
    u2 = U2_DEFAULT if u is None else wind_2m(np.where(np.isnan(u), np.nan, u), wind_height_m)
    u2 = np.where(np.isnan(u2), U2_DEFAULT, u2)
    num = 0.408 * delta * rn + gamma * 900.0 / (tmean + 273.0) * u2 * (es - ea)
    den = delta + gamma * (1.0 + 0.34 * u2)
    return np.maximum(num / den, 0.0)


# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class Day:
    """One day's weather as a user reads it: NaN where not given. Precipitation mm a day; ETo mm a day (NaN: compute)."""
    tmax: float = math.nan
    tmin: float = math.nan
    tmean: float = math.nan
    rh: float = math.nan            # percent
    pcp: float = math.nan           # mm a day
    srad: float = math.nan          # MJ m-2 a day
    wind: float = math.nan          # m s-1 at the weather's height
    eto: float = math.nan           # mm a day


def day_eto(w: Day, date, latitude_deg, elevation_m=0.0, wind_height_m=10.0):
    """The day's reference ET, mm: the weather's ETo where given, else FAO-56 Penman-Monteith from what is there; 0 with
    no temperature at all [A: a run that gives no weather has no outdoor water]."""
    if not math.isnan(w.eto):
        return max(w.eto, 0.0)
    tx, tn = w.tmax, w.tmin
    if math.isnan(tx) or math.isnan(tn):
        if math.isnan(w.tmean):
            return 0.0
        tx = tn = w.tmean
    if latitude_deg is None:
        raise ValueError("reference ET from the weather needs the user's latitude")
    return float(reference_et(tx, tn, latitude_deg, date.timetuple().tm_yday, rh=None if math.isnan(w.rh) else w.rh,
                              rs_mj=None if math.isnan(w.srad) else w.srad, u=None if math.isnan(w.wind) else w.wind,
                              wind_height_m=wind_height_m, elevation_m=elevation_m))


WEATHER_COLUMNS = {
    "tmax": ("tmax", "tmax_c", "temperature_max"), "tmin": ("tmin", "tmin_c", "temperature_min"),
    "tmean": ("tmean", "tmean_c", "temperature"), "rh": ("rh", "rh_pct", "humidity"),
    "pcp": ("pcp", "pcp_mm", "precipitation", "precipitation_mm"), "srad": ("srad", "srad_mj", "solar_mj"),
    "srad_w": ("srad_w_m2", "solar_w_m2"), "wind": ("wind", "wind_ms", "wind_m_s"), "eto": ("eto", "eto_mm"),
}


class Weather:
    """A user's own daily weather, for a run without a framework's (standalone, and the constrained mode's standalone run
    before a coupled run): a CSV or a DataFrame with a `date` column (YYYY-MM-DD) and any of tmax, tmin, tmean (degC),
    rh (percent), pcp (mm a day), srad (MJ m-2 a day; or srad_w_m2), wind (m s-1 at the weather's height), eto (mm a day);
    or a dict {date: {column: value}}. Blank cells are NaN."""

    def __init__(self, src):
        rows = {}
        if isinstance(src, Weather):
            self.days = dict(src.days)
            return
        if isinstance(src, dict):
            items = [(k, dict(v)) for k, v in src.items()]
        elif hasattr(src, "columns"):
            cols = list(src.columns)
            recs = src.to_dict("records")
            if "date" in cols:
                items = [(r.pop("date"), r) for r in recs]
            else:
                items = list(zip(src.index, recs))
        else:
            with open(src, encoding="utf-8-sig", newline="") as f:
                items = [(r.pop("date"), r) for r in csv.DictReader(f)]
        for k, r in items:
            d = k if isinstance(k, dt.date) and not isinstance(k, dt.datetime) else dt.date.fromisoformat(str(k)[:10])
            vals = {}
            for ours, names in WEATHER_COLUMNS.items():
                for n in names:
                    if n in r:
                        x = r[n]
                        vals[ours] = math.nan if x is None or (isinstance(x, str) and not x.strip()) else float(x)
                        break
            if "srad" not in vals and "srad_w" in vals:
                vals["srad"] = vals["srad_w"] * W_M2_TO_MJ_DAY
            vals.pop("srad_w", None)
            rows[d] = Day(**vals)
        self.days = rows

    def get(self, date):
        return self.days.get(date)


# ---------------------------------------------------------------------------------------------------------------------
def in_season(date, season):
    """Whether a date is in a (MM-DD, MM-DD) season, both ends in; a season may wrap the year's end."""
    if season is None:
        return True
    a, b = season
    m = date.isoformat()[5:]
    return a <= m <= b if a <= b else (m >= a or m <= b)


def lawn_mm(eto_mm, rain_today_mm, rain_recent_mm, ratio, kc, skip_mm):
    """The lawn term's depth for a day in the season, mm over the irrigated area: 0 on a rain day at or over the skip
    depth, else ratio x max(0, Kc ETo - the recent days' mean rain)."""
    if rain_today_mm > 0.0 and rain_today_mm >= skip_mm:          # a dry day is never skipped; skip 0 skips every rain day
        return 0.0
    return ratio * max(kc * eto_mm - rain_recent_mm, 0.0)


@dataclass
class Bucket:
    """A turf root zone (FAO-56 chapter 8). taw_mm = 1000 (theta_fc - theta_wp) Zr (eq. 82); raw = p taw (eq. 83).
    Irrigation when the depletion passes `trigger` x raw, `ratio` of the depletion (1 refills to field capacity)."""
    taw_mm: float
    p: float = P_TURF["cool"]
    kc: float = KC_TURF["cool"]
    ratio: float = 1.0
    trigger: float = 1.0

    @property
    def raw_mm(self):
        return self.p * self.taw_mm

    def step(self, dr_mm, rain_mm, eto_mm, irrigate=True):
        """One day: (depletion at the day's end, irrigation, actual ET, deep percolation), mm. Rain and irrigation enter
        the root zone whole (no runoff [A]); water past field capacity percolates."""
        taw, raw = self.taw_mm, self.raw_mm
        ks = 1.0 if dr_mm <= raw else max((taw - dr_mm) / ((1.0 - self.p) * taw), 0.0)    # eq. 84
        et = ks * self.kc * eto_mm
        dr = dr_mm - rain_mm + et                                                           # eq. 85, before irrigation
        irr = 0.0
        if irrigate and dr > self.trigger * raw:
            irr = self.ratio * dr
        dr -= irr
        dp = 0.0
        if dr < 0:
            dp, dr = -dr, 0.0
        if dr > taw:                                                                        # ET held to what is there
            et -= dr - taw
            dr = taw
        return dr, irr, et, dp
