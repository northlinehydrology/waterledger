"""Irrigated turf (design 0028, section 4.7): `TurfIrrigationBmi`, a golf course's, a campus's or a school's irrigated
turf, its water each day from a root-zone bucket over the irrigated area (outdoor's FAO-56 chapter 8 bucket), with a
turf crop coefficient, a watering season, days and rule, a restriction input, and the water applied through Basin
Ledger's `land:` route (decision 7) or consumed.

**Level 3: a root zone that keeps its water** (the evidence ladder), because irrigation is the whole user: water from
ET and rain each day.
    the bucket     total available water TAW = 1000 (theta_fc - theta_wp) Zr (FAO-56 eq. 82): 0.13 m3 m-3, the middle of
                   FAO-56 Table 19's sandy loam (0.11-0.15), over a 0.3 m root zone [A: managed turf roots far shallower
                   than Table 22's 0.5-1.0 m maximum; a USGA green's root zone is 0.3 m]; readily available RAW = p TAW,
                   p 0.40 cool season, 0.50 warm (Table 22); water stress below RAW (eq. 84)
    ET             Kc x ETo x Ks, Kc 0.95 cool season, 0.85 warm (FAO-56 Table 12, turf grass mid-season; design 0028:
                   cool-season turf 0.90-0.95 against Penman-Monteith, Smeal et al. 2003). ETo is the input where the
                   run sets it (B0), else FAO-56 Penman-Monteith from the inputs (outdoor.day_eto)
    the rule       in the season (04-15 to 10-15 [A], as residential's) and on a watering day, irrigate when the
                   depletion passes trigger x RAW (1.0: the management allowed depletion), `ratio` of it (1.0: back to
                   field capacity); gross = net over the application efficiency, 0.75 for sprinklers (Brouwer et al.
                   1989, FAO Irrigation Water Management Training Manual 4), up to max_mm_day where the system's
                   capacity is known. Rain and irrigation enter the root zone whole (no runoff [A]); water past field
                   capacity percolates
    a restriction  water_user_outdoor_water__restriction_fraction cuts the day's water by its share; a limit cuts what
                   is left, reported unmet. The bucket gets the water applied, so a cut leaves the turf drier and it
                   asks for more on the next watering day
Where it goes (outdoor_to): `land` (default, decision 7): every drop a land return onto the course's HRUs, where
SWAT+ evaporates and percolates it (about 90% is consumed there, Shaffer and Runkle 2007's irrigation median);
`consumed`: consumption_fraction 0.90 consumed here (Shaffer and Runkle 2007, Table 9: irrigation, Great Lakes Basin
median, 90-96 its quartiles), the rest to the ground as deep percolation.

**The modes.** `free` where there's no record (most small turf). `constrained` where there is one (EGLE's yearly volume
for a course able to withdraw 100,000 gallons a day): the period's record over the model's total from its standalone
run on the study's weather (standalone_totals(config, weather, cls=TurfIrrigationBmi)), each day the model's water
times that factor. Turf's water is all outdoor, so SupplySystemBmi's outdoor-first rule is this factor. The bucket gets
the model's own water (the record's water over the factor, less what a restriction or limit cut): the factor says the
course's area or practice differs from the settings, not that the turf got wetter. `replay`: a daily record's day
exactly; a monthly or annual one spread over the model's days.

Configuration (a YAML or TOML file, or the same keys as a dict):
    start_date: 2015-01-01        the date at time 0 (required)
    irrigated_acres: 47 | irrigated_m2: 190000 | {2010: ..., 2020: ...}    the irrigated area (required; by year,
                                  linear between years); GCSAA's North Central median is 47 acres
    turf: cool | warm             (default cool)
    kc, p, awc, root_depth_m      the bucket's settings (defaults above), or taw_mm for the total available water
    initial_depletion: 0.0        the depletion at the start, a share of TAW [A: field capacity]
    season: [04-15, 10-15]        the watering season (MM-DD, both ends in; wraps the year's end), or null for all year
    watering_days: [1, 1, 1, 1, 1, 1, 1]    Monday first: 1 a watering day
    trigger: 1.0, ratio: 1.0, efficiency: 0.75, max_mm_day: null      the rule, above
    outdoor_to: land | consumed, consumption_fraction: 0.90
    mode, record, record_provenance, record_granularity, missing, model_totals    as SupplySystemBmi's
    constituents: {chloride: {}}  species carried at the intake's concentration: to land, or all to the ground with
                                  the percolating water when consumed [A]
    power: {lift_m: 70, efficiency: 0.65} | {kwh_per_m3: 0.4}     pumping [A]
    latitude, elevation_m, wind_height_m       for reference ET where the run doesn't give it
    end_time: seconds             default: through the record's last period, else a year

Variables (one scalar point, float64, daily step):
    input   the weather (outdoor.WEATHER_INPUTS); water_user_water__withdrawal_volume_flux_limit;
            water_user_outdoor_water__restriction_fraction; water_user_intake_water_<sp>__mass_concentration
    output  the roles: withdrawal, gain (0), consumption, return; land (or ground) return
    output  water_user_water__unmet_demand_volume_flux       what a limit cut
    output  water_user_turf_root_zone_water__depletion_depth  m, at the day's end [A: name]
    output  water_user_turf_water__evapotranspiration_volume_flux, water_user_turf_water__percolation_volume_flux
            m3 s-1 over the irrigated area, the bucket's: diagnostics, not the ledger (with land, SWAT+ has them) [A: names]
    output  water_user_water__record_factor, water_user__record_missing_flag      constrained, replay
    output  water_user__electric_power                       with power
    output  per species: return mass and by destination, unreturned
"""
from __future__ import annotations

import datetime as dt
import math
import os
from pathlib import Path

import numpy as np

from waterledger_models.datacenter.bmi import read_config
from waterledger_models.users import energy, frame, outdoor
from waterledger_models.users.bmi import UserBmi
from waterledger_models.users.supply_system import by_year

DAY = frame.DAY
ACRE_M2 = 4046.8564224                  # m2 in an international acre
DEPLETION = "water_user_turf_root_zone_water__depletion_depth"            # m [A: name]
TURF_ET = "water_user_turf_water__evapotranspiration_volume_flux"          # m3 s-1 [A: name]
TURF_PERC = "water_user_turf_water__percolation_volume_flux"               # m3 s-1 [A: name]
AWC = 0.13                              # m3 m-3, FAO-56 Table 19, sandy loam theta_fc - theta_wp 0.11-0.15
AWC_RANGE = (0.06, 0.18)                # FAO-56 Table 19: loamy sand's low (0.06) to loam's high (0.18)
ROOT_DEPTH_M = 0.3                      # [A] managed turf; Table 22's 0.5-1.0 m is the maximum
ROOT_DEPTH_RANGE = (0.15, 0.5)          # [A]
EFFICIENCY = 0.75                       # Brouwer et al. 1989 (FAO Training Manual 4): sprinkler field application efficiency
EFFICIENCY_RANGE = (0.65, 0.85)         # [A]
CONSUMPTION = 0.90                      # Shaffer and Runkle 2007, Table 9: irrigation, Great Lakes Basin median
CONSUMPTION_RANGE = (0.90, 0.96)        # its 25th-75th percentiles
SEASON = ("04-15", "10-15")             # [A] residential.SEASON's; a study sets its own
KC_RANGE = (0.80, 0.95)                 # FAO-56 Table 12's cool-season 0.95, less its 0.10 for managed deficit, to warm 0.85's low

KEYS = {"start_date", "irrigated_acres", "irrigated_m2", "turf", "kc", "p", "awc", "root_depth_m", "taw_mm",
        "initial_depletion", "season", "watering_days", "trigger", "ratio", "efficiency", "max_mm_day", "outdoor_to",
        "consumption_fraction", "mode", "record", "record_provenance", "record_granularity", "missing", "model_totals",
        "constituents", "power", "latitude", "elevation_m", "wind_height_m", "end_time", "time_step"}


def turf_day(dr_mm, rain_mm, eto_mm, taw_mm, p, kc, irrigate, trigger=1.0, ratio=1.0):
    """The bucket's day before irrigation (FAO-56 eqs. 84-85): (depletion before irrigation, ET, net irrigation the
    rule asks), mm. outdoor.Bucket.step is this with settle() and the net water all applied."""
    raw = p * taw_mm
    ks = 1.0 if dr_mm <= raw else max((taw_mm - dr_mm) / ((1.0 - p) * taw_mm), 0.0)
    et = ks * kc * eto_mm
    dr = dr_mm - rain_mm + et
    want = ratio * dr if irrigate and dr > trigger * raw else 0.0
    return dr, et, want


def settle(dr_mm, net_mm, et_mm, taw_mm):
    """The day's end after net irrigation: (depletion, ET held to what was there, deep percolation), mm."""
    dr = dr_mm - net_mm
    dp = 0.0
    if dr < 0:
        dp, dr = -dr, 0.0
    if dr > taw_mm:
        et_mm -= dr - taw_mm
        dr = taw_mm
    return dr, et_mm, dp


class TurfIrrigationBmi(UserBmi):
    """BMI 2.0 component for irrigated turf: a root-zone bucket over the irrigated area with a turf Kc, a watering
    season, days and rule and a restriction input; applied on land or consumed (design 0028, 4.7)."""

    _name = "Irrigated turf"
    _STATE = ("_dr",)

    def __init__(self):
        super().__init__()
        self._dr = 0.0

    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        base = Path(config_file).parent if isinstance(config_file, (str, os.PathLike)) else Path(".")
        unknown = set(cfg) - KEYS
        if unknown:
            raise ValueError(f"unknown settings for irrigated turf: {sorted(unknown)}")
        if "start_date" not in cfg:
            raise ValueError("irrigated turf needs start_date")
        areas = [k for k in ("irrigated_acres", "irrigated_m2") if k in cfg]
        if len(areas) != 1:
            raise ValueError("irrigated turf needs its irrigated_acres or irrigated_m2 (one of them)")
        self._start = dt.date.fromisoformat(str(cfg["start_date"])[:10])
        self._dt = float(cfg.get("time_step", DAY))
        if self._dt != DAY:
            raise ValueError("irrigated turf steps daily")

        def path(p):
            if isinstance(p, (str, os.PathLike)):
                return Path(p) if Path(p).is_absolute() else base / p
            return p
        rec = cfg.get("record")
        self._record = None if rec is None else frame.read_record(path(rec), cfg.get("record_provenance"), cfg.get("record_granularity"))
        self._mode = frame.check_mode(cfg.get("mode", "free"))
        if self._mode != "free" and self._record is None:
            raise ValueError(f"mode {self._mode} needs a record")
        self._missing = str(cfg.get("missing", "free"))
        if self._missing not in ("zero", "free"):
            raise ValueError("missing is free or zero")
        mt = cfg.get("model_totals")
        if mt is not None and not isinstance(mt, dict):
            mt = {k: p["withdrawal"] for k, p in frame.read_record(path(mt), "model").values.items()}
        self._totals = None if mt is None else {str(k): float(x) for k, x in mt.items()}
        if self._mode != "free" and not (self._mode == "replay" and self._record.granularity == "day") and self._totals is None:
            raise ValueError(f"mode {self._mode} with a {self._record.granularity}ly record needs model_totals: the turf's "
                             "water by period from its standalone run on the study's weather (standalone_totals)")

        a = areas[0]
        self._area = by_year(cfg[a], a)
        self._area_k = ACRE_M2 if a == "irrigated_acres" else 1.0
        self._specs = {a: cfg[a]}                         # as given, so a state's fingerprint covers it
        self._turf = str(cfg.get("turf", "cool"))
        if self._turf not in outdoor.KC_TURF:
            raise ValueError("turf is cool or warm")
        self._kc = float(cfg.get("kc", outdoor.KC_TURF[self._turf]))
        self._p = float(cfg.get("p", outdoor.P_TURF[self._turf]))
        if "taw_mm" in cfg and ("awc" in cfg or "root_depth_m" in cfg):
            raise ValueError("give taw_mm, or awc and root_depth_m")
        self._taw = float(cfg["taw_mm"]) if "taw_mm" in cfg else \
            1000.0 * float(cfg.get("awc", AWC)) * float(cfg.get("root_depth_m", ROOT_DEPTH_M))
        if not (self._taw > 0 and self._kc >= 0 and 0 < self._p < 1):
            raise ValueError("the bucket needs taw_mm > 0, kc >= 0 and 0 < p < 1")
        d0 = float(cfg.get("initial_depletion", 0.0))
        if not 0 <= d0 <= 1:
            raise ValueError("initial_depletion is a share of TAW, 0 to 1")
        self._d0 = d0 * self._taw
        season = cfg.get("season", SEASON)
        self._season = None if season is None else tuple(str(x) for x in season)
        if self._season is not None:
            for x in self._season:
                dt.date.fromisoformat("2000-" + x)
        days = cfg.get("watering_days")
        self._days = None if days is None else tuple(bool(x) for x in days)
        if self._days is not None and len(self._days) != 7:
            raise ValueError("watering_days is 7 numbers, Monday first")
        self._trigger = float(cfg.get("trigger", 1.0))
        self._ratio = float(cfg.get("ratio", 1.0))
        self._eff = float(cfg.get("efficiency", EFFICIENCY))
        mx = cfg.get("max_mm_day")
        self._max = None if mx is None else float(mx)
        if not (self._trigger >= 0 and 0 < self._ratio <= 1 and 0 < self._eff <= 1 and (self._max is None or self._max >= 0)):
            raise ValueError("trigger >= 0, 0 < ratio <= 1, 0 < efficiency <= 1, max_mm_day >= 0")
        self._outdoor_to = str(cfg.get("outdoor_to", "land"))
        if self._outdoor_to not in ("land", "consumed"):
            raise ValueError("outdoor_to is land or consumed")
        self._cf = float(cfg.get("consumption_fraction", CONSUMPTION))
        if not 0 <= self._cf <= 1:
            raise ValueError("consumption_fraction is 0 to 1")
        self._dest = "land" if self._outdoor_to == "land" else "ground"
        self._species = [str(sp) for sp in (cfg.get("constituents") or {})]
        for sp, spec in (cfg.get("constituents") or {}).items():
            if spec:
                raise ValueError(f"{sp}: turf's constituents are carried at the intake's concentration (no settings)")
        pw = cfg.get("power")
        self._power = None
        if pw is not None:
            pw = {k: float(v) for k, v in dict(pw).items()}
            kinds = [k for k in ("lift_m", "kwh_per_m3") if k in pw]
            if len(kinds) != 1 or set(pw) - {"lift_m", "efficiency", "kwh_per_m3"} or ("efficiency" in pw and kinds[0] != "lift_m"):
                raise ValueError("power is {lift_m, efficiency} or {kwh_per_m3}")
            if "lift_m" in pw:
                energy.pumping_power_mw(0.0, pw["lift_m"], pw.get("efficiency", energy.EFFICIENCY))
            elif pw["kwh_per_m3"] < 0:
                raise ValueError("kwh_per_m3 can't be negative")
            self._power = pw
        self._lat = None if cfg.get("latitude") is None else float(cfg["latitude"])
        self._elev = float(cfg.get("elevation_m", 0.0))
        self._wind_h = float(cfg.get("wind_height_m", 10.0))
        if "end_time" in cfg:
            self._end = float(cfg["end_time"])
        elif self._record is not None and self._record.values:
            self._end = max((frame.period_days(self._record.last)[-1] - self._start).days + 1, 0) * DAY
        else:
            self._end = 365 * DAY
        self._time = 0.0

        # the variables
        ins = dict(outdoor.WEATHER_INPUTS)
        ins.update({frame.LIMIT: "m3 s-1", frame.RESTRICTION: "1"})
        outs = {frame.WITHDRAWAL: "m3 s-1", frame.GAIN: "m3 s-1", frame.CONSUMPTION: "m3 s-1", frame.RETURN: "m3 s-1",
                frame.RETURN_TO.format(self._dest): "m3 s-1", frame.UNMET: "m3 s-1", DEPLETION: "m", TURF_ET: "m3 s-1",
                TURF_PERC: "m3 s-1"}
        rec_prov = self._record.provenance if self._record is not None else "model"
        prov = {frame.WITHDRAWAL: "model" if self._mode == "free" else rec_prov, frame.GAIN: "declared",
                frame.CONSUMPTION: "model" if self._outdoor_to == "land" else "ratio",
                frame.RETURN: "model" if self._outdoor_to == "land" else "ratio",
                frame.RETURN_TO.format(self._dest): "model" if self._outdoor_to == "land" else "ratio",
                frame.UNMET: "model", DEPLETION: "model", TURF_ET: "model", TURF_PERC: "model"}
        if self._mode == "constrained":
            outs[frame.RECORD_FACTOR] = "1"
            prov[frame.RECORD_FACTOR] = "model"
        if self._mode != "free":
            outs[frame.FREE_FLAG] = "1"
            prov[frame.FREE_FLAG] = "model"
        if self._power is not None:
            outs[frame.POWER] = "MW"
            prov[frame.POWER] = "ratio"
        for sp in self._species:
            ins[frame.INTAKE.format(sp)] = "kg m-3"
            for n in (frame.RETURN_MASS.format(sp), frame.RETURN_MASS_TO.format(self._dest, sp), frame.UNRETURNED_MASS.format(sp)):
                outs[n] = "kg s-1"
                prov[n] = "model"
        self._declare(ins, outs, prov)
        for n in outdoor.WEATHER_INPUTS:
            self._values[n][0] = np.nan
        self._values[frame.LIMIT][0] = np.inf
        self._dr = self._d0

    # ---------------------------------------------------------------------------------------------------------------
    def _weather_day(self):
        v = self._values
        w = outdoor.Day()
        for attr, name, k in (("tmax", outdoor.TMAX, 1.0), ("tmin", outdoor.TMIN, 1.0), ("tmean", outdoor.TEMP, 1.0),
                              ("rh", outdoor.RH, 1.0), ("pcp", outdoor.PRECIP, 1000.0 * DAY),
                              ("srad", outdoor.SHORTWAVE, outdoor.W_M2_TO_MJ_DAY), ("wind", outdoor.WIND, 1.0),
                              ("eto", outdoor.ETO, 1000.0 * DAY)):
            setattr(w, attr, float(v[name][0]) * k)
        return w

    def area_m2(self, date):
        return self._area(date) * self._area_k

    def _compute(self):
        v = self._values
        date = self._start + dt.timedelta(days=int(math.floor(self._time / DAY + 1e-9)))
        w = self._weather_day()
        pcp = 0.0 if math.isnan(w.pcp) else max(w.pcp, 0.0)
        eto = outdoor.day_eto(w, date, self._lat, self._elev, self._wind_h)
        area = self.area_m2(date)
        on = outdoor.in_season(date, self._season) and (self._days is None or self._days[date.weekday()])
        dr, et, want = turf_day(self._dr, pcp, eto, self._taw, self._p, self._kc, on, self._trigger, self._ratio)
        gross = want / self._eff
        if self._max is not None:
            gross = min(gross, self._max)
        model = gross * area / 1000.0                       # m3: the model's water today
        target, factor, free = frame.record_day(self._record, self._mode, self._missing, self._totals, date, model)
        asked = model if target is None else target
        r = float(v[frame.RESTRICTION][0])
        r = 0.0 if math.isnan(r) else min(max(r, 0.0), 1.0)
        allowed = asked * (1.0 - r) if r > 0 else asked
        cap = max(float(v[frame.LIMIT][0]), 0.0) * DAY
        applied = min(allowed, cap)
        # the bucket gets the model's own water, less the share a restriction or limit cut
        share = applied / asked if asked > 0 else 1.0
        dr, et, dp = settle(dr, gross * share * self._eff, et, self._taw)
        self._dr = dr
        if self._outdoor_to == "land":
            ret, cons = applied, 0.0
        else:
            ret = applied * (1.0 - self._cf)
            cons = applied - ret
        v[frame.WITHDRAWAL][0] = applied / DAY
        v[frame.GAIN][0] = 0.0
        v[frame.CONSUMPTION][0] = cons / DAY
        v[frame.RETURN][0] = ret / DAY
        v[frame.RETURN_TO.format(self._dest)][0] = ret / DAY
        v[frame.UNMET][0] = max(allowed - applied, 0.0) / DAY
        v[DEPLETION][0] = dr / 1000.0
        v[TURF_ET][0] = et * area / 1000.0 / DAY
        v[TURF_PERC][0] = dp * area / 1000.0 / DAY
        if self._mode == "constrained":
            v[frame.RECORD_FACTOR][0] = factor
        if self._mode != "free":
            v[frame.FREE_FLAG][0] = free
        if self._power is not None:
            pw = self._power
            v[frame.POWER][0] = (energy.pumping_power_mw(applied / DAY, pw["lift_m"], pw.get("efficiency", energy.EFFICIENCY))
                                 if "lift_m" in pw else energy.intensity_power_mw(applied / DAY, pw["kwh_per_m3"]))
        for sp in self._species:
            c_in = float(v[frame.INTAKE.format(sp)][0])
            c_in = 0.0 if math.isnan(c_in) else max(c_in, 0.0)
            m = applied * c_in                          # all of it with the return: to land, or down with the percolation [A]
            v[frame.RETURN_MASS.format(sp)][0] = m / DAY
            v[frame.RETURN_MASS_TO.format(self._dest, sp)][0] = m / DAY
            v[frame.UNRETURNED_MASS.format(sp)][0] = 0.0

    def finalize(self):
        pass
