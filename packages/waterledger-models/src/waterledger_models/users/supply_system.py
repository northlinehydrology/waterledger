"""A town's water supply system (design 0028, section 4.2): `SupplySystemBmi`, the frame with each customer class's
demand computed each day from people and weather, its losses, and its returns by destination with their mass.

Split by job (decision 3, Andrew, Dec 6): this component owns the demand, outdoor water, the restriction response,
losses and leaks, the treatment loss, the returns by destination with mass, and pumping energy. Basin Ledger's
`[[utilities]]` chain owns the sources and their split, the users on the system (a campus on the town's tap), reuse,
the overnight hold, shortfall and the routes (B3, `[[utilities]] component = ...`). The component never chooses a
route, and the chain never models demand.

Everything about a place comes from the configuration (Andrew, Dec 6: components stay general): its people, homes,
shares, record and campuses. The defaults are literature priors (residential, outdoor) or marked [A].

Configuration (a YAML or TOML file, or the same keys as a dict):
    start_date: 2010-01-01          the date at time 0 (required)
    mode: free | constrained | replay      (default free; constrained and replay need a record)
    record: record.csv               the system's production (frame.read_record: daily, monthly or annual; a DataFrame
                                     from waterledger_data.records.twdb_record, egle_record or virginia_record)
    record_provenance, record_granularity      as DeclaredUserBmi's
    missing: free | zero             replay: a day or period the record lacks runs free and is flagged (default), or
                                     takes nothing; constrained always runs free there
    customers_in_record: false       true: users on this system inside its record (a campus on city water) are given each
                                     day as inputs, and the town's own water is the record less theirs (section 4.2)
    people: 6350 | {2010: 6000, 2020: 6500}    people served (SDWIS, Census, TWDB), required; by year, linear between
                                     years and flat outside them [A]
    households: 2500 | {...}         default people over residential.persons_per_household
    sewered_share: 0.9               share of indoor water to the sewer (the rest on septic, to the ground); required
    residential: {...}               residential.Homes's settings: indoor_gpcd, irrigated_m2_per_home, season, ...
    commercial: {m3_day: 800 | {2010: 700, ...}, weekday: [7], sewered_share: 0.95}   commercial, institutional and
                                     industrial customers: a base (the winter pumping left after residential, a study's
                                     fit), flat by weekday unless a shape is given [A]; default none
    outdoor_to: land | consumed      lawns and the rest of outdoor water as a land return onto the urban land (default,
                                     decision 8) or consumed; pool water is consumed either way [A]
    losses: {fraction: 0.16, real_share: 0.6}    distribution losses as a share of what leaves the plant (EPA 2013:
                                     16% on average); the real (leaked) share is a ground return, the rest (apparent,
                                     unaccounted) consumed [A: real half to two-thirds, towns-and-homes.md 1.6]
    treatment_loss: 0.01             a plant's loss (iron removal backwash) as a share of production, to the sewer [A]
    constituents: {chloride: {}, nitrate: {load: nitrogen}}    species carried at the intake's concentration, plus the
                                     residential load named (residential.load_of: by name when not given); nitrogen on
                                     septic loses residential.drainfield_n_removal in the drainfield (transformed mass)
    power: {lift_m: 60, efficiency: 0.65} | {kwh_per_m3: 0.5}    pumping at a fixed lift [A] or a declared intensity
    latitude: 42.0, elevation_m: 250, wind_height_m: 10        for reference ET where a run doesn't give it
    model_totals: {2021-07: 51000, ...} | totals.csv   constrained and a spread replay: the model's production (m3) by
                                     record period from its standalone run on the study's weather before the coupled
                                     run (section 2), made by standalone_totals() through the inputs. The component
                                     reads weather only from its inputs (the one-forcing rule, Andrew, Dec 6)
    model_outdoor_totals: {...} | outdoor.csv    constrained: the same run's outdoor water (lawns and the rest) by
                                     period, in production terms (standalone_totals(..., part="outdoor")); required
    outdoor_absorb_max: 1.0          constrained: a period's excess of the record over the model goes on outdoor water up
                                     to this times the period's modelled outdoor (1.0: outdoor at most doubles) [A]
    end_time: seconds                default: through the record's last period, else a year

Variables (one scalar point, float64, daily step; only those the configuration declares):
    input   the weather (outdoor.WEATHER_INPUTS): max, min and mean temperature, humidity, precipitation, shortwave, wind,
            reference ET; NaN is not given
    input   water_user_water__withdrawal_volume_flux_limit, water_user_outdoor_water__restriction_fraction
    input   water_user_intake_water_<sp>__mass_concentration            per species
    input   water_user_customer_water__withdrawal_volume_flux, __return_volume_flux   with customers_in_record [A: names]
    output  the roles: withdrawal (production), gain (0), consumption, return; returns to sewer, ground and land
    output  water_user_<class>_water__volume_flux, class in indoor, outdoor, pool, commercial  delivered by class [A: names]
    output  water_user_<class>_water__unmet_demand_volume_flux       what a limit cut, by class [A: names]
    output  water_user_water__unmet_demand_volume_flux, water_user_loss_water__volume_flux (every loss: the
                                                      treatment loss and distribution losses, leaked and apparent; the
                                                      classes plus it are the withdrawal, Basin Ledger B3)
    output  water_user_water__day_over_mean_ratio     production over the mean of the last 365 days: the maximum-day
                                                      ratio's diagnostic [A: name]
    output  water_user_water__record_factor, water_user__record_missing_flag       constrained, replay
    output  water_user_customer_water__from_indoor_volume_flux, __uncovered_volume_flux   with customers_in_record
    output  water_user_outdoor_water__withdrawal_volume_flux   the outdoor class's share of production (the production
                                                      times its share of the delivered water), for model_outdoor_totals
                                                      (Basin Ledger's B20 sums it) [A: name]
    output  water_user__electric_power                with power
    output  per species: return mass and by destination, unreturned, added, transformed

**Weather** comes only from the inputs: in a study, Basin Ledger sets the study's stations' weather on every user (B0,
the one-forcing rule); a standalone run or a test sets it the same way (drive_day). Never Water Ledger's published
layers or its 30-year weather.

**The modes** (decision 2). `free`: the model. `constrained`: the record's period total held, the period's difference
from the model's total (its standalone run on the study's weather, model_totals) put on outdoor water first (Andrew,
Dec 7): indoor use is steady, and a month's departure from the model is lawns and weather. D = record - model, in
production terms. D < 0 comes off outdoor first, down to none, the rest off the other classes alike (pools among them
[A]); D > 0 goes on outdoor up to outdoor_absorb_max x the period's modelled outdoor (model_outdoor_totals) [A], the
rest on every class alike. Each class keeps its daily shape: the outdoor change is spread over the days in proportion
to each day's modelled outdoor. A period with no record runs free and is flagged. `replay`: a daily record's day exactly (to the bit with no customer, limit or
restriction acting); a monthly or annual record spread over the model's daily shape. In both, every class is scaled
alike, then a restriction and a limit act.

**A campus inside the record** (section 4.2, the Rappahannock's and Little River's case). With customers_in_record, the
day's total is the record's, and the customers' water (set each day from their components through the chain) comes
off it: their return off the indoor classes, their consumption off outdoor first, then indoor, which is reported. Their
water is delivered water, so at the plant it is their withdrawal over k, the system's losses on it included (Basin
Ledger's chain grosses a tap user's water by the same loss share, LOSS over the withdrawal). So the town's own
production plus the customers' withdrawal over k is the record every day, and nothing is counted twice. In free mode the
customers are on top of the town (the chain adds them).

**The day** (production = what leaves the sources):
    delivered = production (1 - treatment_loss)(1 - losses), split among indoor, outdoor (lawns and the rest), pools
    and commercial; a limit cuts outdoor, then pools, then commercial, then indoor [A]; a restriction cuts outdoor
    (not pools [A]) by its fraction
    indoor and commercial: consumed (residential.indoor_consumed), sewered (their shares), septic (ground)
    sewer = sewered indoor and commercial + the treatment loss; ground = septic + leaks; land = outdoor (outdoor_to land)
    consumption = production - the returns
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
from waterledger_models.users.calendar import weekday_factors
from waterledger_models.users.residential import Homes, RainMemory, load_of

DAY = frame.DAY
CLASSES = ("indoor", "outdoor", "pool", "commercial")
CLASS_FLOW = "water_user_{}_water__volume_flux"                       # m3 s-1 delivered to a class [A: name]
CLASS_UNMET = "water_user_{}_water__unmet_demand_volume_flux"         # m3 s-1 a class's demand a limit cut [A: name]
OUTDOOR_W = "water_user_outdoor_water__withdrawal_volume_flux"         # m3 s-1 the outdoor class's water in production terms (B20)
LOSS = "water_user_loss_water__volume_flux"                           # m3 s-1 every loss: treatment, and distribution leaked and apparent [A: name]
DAY_RATIO = "water_user_water__day_over_mean_ratio"                   # 1  production over the last 365 days' mean [A: name]
CUSTOMER_W = "water_user_customer_water__withdrawal_volume_flux"      # m3 s-1 input: users on the system inside its record [A: name]
CUSTOMER_R = "water_user_customer_water__return_volume_flux"          # m3 s-1 input: their return to its sewer [A: name]
CUSTOMER_FROM_INDOOR = "water_user_customer_water__from_indoor_volume_flux"   # their consumption outdoor couldn't cover [A: name]
CUSTOMER_UNCOVERED = "water_user_customer_water__uncovered_volume_flux"       # their water the town's day couldn't cover [A: name]
LOSS_FRACTION = 0.16                  # EPA (2013), Water Audits and Water Loss Control, EPA 816-F-13-002: average 16%
LOSS_RANGE = (0.05, 0.30)             # [A]
REAL_SHARE = 0.6                      # [A] half to two-thirds of losses are real (towns-and-homes.md 1.6)
OUTDOOR_ABSORB_MAX = 1.0             # [A] constrained: outdoor takes a period's excess up to this times its own (doubles)
TREATMENT_LOSS = 0.01                 # [A] iron removal backwash, small
MEAN_DAYS = 365

KEYS = {"start_date", "mode", "record", "record_provenance", "record_granularity", "missing", "customers_in_record",
        "people", "households", "sewered_share", "residential", "commercial", "outdoor_to", "losses", "treatment_loss",
        "constituents", "power", "latitude", "elevation_m", "wind_height_m", "model_totals", "model_outdoor_totals",
        "outdoor_absorb_max", "end_time", "time_step"}


def by_year(spec, name):
    """A number, or {year: number} interpolated linearly between years and flat outside them [A]: a function of a date."""
    if isinstance(spec, dict):
        pts = sorted((int(k), float(v)) for k, v in spec.items())
        if not pts or any(not v >= 0 for _, v in pts):
            raise ValueError(f"{name} by year needs non-negative numbers")
        ys = np.array([p[0] for p in pts], dtype=float)
        vs = np.array([p[1] for p in pts])

        def f(date):
            t = date.year + (date.timetuple().tm_yday - 0.5) / (366 if date.year % 4 == 0 else 365) - 0.5
            return float(np.interp(t, ys, vs))
        return f
    x = float(spec)
    if not x >= 0:
        raise ValueError(f"{name} can't be negative")
    return lambda date: x


class SupplySystemBmi(UserBmi):
    """BMI 2.0 component for a town's water supply system: demand by class from people and weather, losses, and
    returns by destination with mass (design 0028, 4.2)."""

    _name = "Water supply system"
    _STATE = ("_rain", "_recent")

    def __init__(self):
        super().__init__()
        self._rain = []          # the last days' rain, mm
        self._recent = []        # the last 365 days' production, m3, oldest first

    # ---------------------------------------------------------------------------------------------------------------
    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        base = Path(config_file).parent if isinstance(config_file, (str, os.PathLike)) else Path(".")
        unknown = set(cfg) - KEYS
        if unknown:
            raise ValueError(f"unknown settings for a supply system: {sorted(unknown)}")
        for k in ("start_date", "people", "sewered_share"):
            if k not in cfg:
                raise ValueError(f"a supply system needs {k}")
        self._start = dt.date.fromisoformat(str(cfg["start_date"])[:10])
        self._dt = float(cfg.get("time_step", DAY))
        if self._dt != DAY:
            raise ValueError("a supply system steps daily")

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
        self._customers = bool(cfg.get("customers_in_record", False))

        self._homes = Homes.from_config(cfg.get("residential"))
        self._people = by_year(cfg["people"], "people")
        hh = cfg.get("households")
        pph = self._homes.persons_per_household
        self._households = by_year(hh, "households") if hh is not None else (lambda d: self._people(d) / pph)
        self._sewered = float(cfg["sewered_share"])
        if not 0 <= self._sewered <= 1:
            raise ValueError("sewered_share is 0 to 1")
        com = dict(cfg.get("commercial") or {})
        if set(com) - {"m3_day", "gpcd", "weekday", "sewered_share"} or ("m3_day" in com and "gpcd" in com):
            raise ValueError("commercial is {m3_day or gpcd, weekday, sewered_share}")
        self._com_m3 = by_year(com.get("m3_day", 0.0), "commercial m3_day")
        # the by-year settings as given, so a state's fingerprint covers them (functions fingerprint by type alone)
        self._specs = {"people": cfg["people"], "households": hh, "commercial": com.get("m3_day", 0.0)}
        self._com_gpcd = float(com["gpcd"]) if "gpcd" in com else None
        self._com_week = None if com.get("weekday") is None else weekday_factors(com["weekday"])
        self._com_sewered = float(com.get("sewered_share", self._sewered))
        if not 0 <= self._com_sewered <= 1:
            raise ValueError("commercial sewered_share is 0 to 1")
        self._outdoor_to = str(cfg.get("outdoor_to", "land"))
        if self._outdoor_to not in ("land", "consumed"):
            raise ValueError("outdoor_to is land or consumed")
        lo = dict(cfg.get("losses") or {})
        if set(lo) - {"fraction", "real_share"}:
            raise ValueError("losses is {fraction, real_share}")
        self._loss = float(lo.get("fraction", LOSS_FRACTION))
        self._real = float(lo.get("real_share", REAL_SHARE))
        self._treat = float(cfg.get("treatment_loss", TREATMENT_LOSS))
        for k, x in (("losses fraction", self._loss), ("losses real_share", self._real), ("treatment_loss", self._treat)):
            if not 0 <= x < 1 or (k == "losses real_share" and not x <= 1):
                raise ValueError(f"{k} is 0 to below 1")
        self._k = (1.0 - self._loss) * (1.0 - self._treat)          # delivered over production

        self._species = {}
        for sp, spec in (cfg.get("constituents") or {}).items():
            spec = dict(spec or {})
            if set(spec) - {"load"}:
                raise ValueError(f"{sp}: a constituent takes load (nitrogen, chloride or none)")
            self._species[str(sp)] = load_of(str(sp), spec.get("load"))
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
        mt = cfg.get("model_totals")
        if mt is not None and not isinstance(mt, dict):
            mt = frame.read_record(path(mt), "model").values
            mt = {k: p["withdrawal"] for k, p in mt.items()}
        self._totals = None if mt is None else {str(k): float(x) for k, x in mt.items()}
        mo = cfg.get("model_outdoor_totals")
        if mo is not None and not isinstance(mo, dict):
            mo = frame.read_record(path(mo), "model").values
            mo = {k: p["withdrawal"] for k, p in mo.items()}
        self._outdoor_totals = None if mo is None else {str(k): float(x) for k, x in mo.items()}
        self._absorb = float(cfg.get("outdoor_absorb_max", OUTDOOR_ABSORB_MAX))
        if not self._absorb >= 0:
            raise ValueError("outdoor_absorb_max is a number, 0 or more")

        if "end_time" in cfg:
            self._end = float(cfg["end_time"])
        elif self._record is not None and self._record.values:
            self._end = max((frame.period_days(self._record.last)[-1] - self._start).days + 1, 0) * DAY
        else:
            self._end = 365 * DAY
        self._time = 0.0

        # the variables
        rec_prov = self._record.provenance if self._record is not None else "model"
        ins = dict(outdoor.WEATHER_INPUTS)
        ins[frame.LIMIT] = "m3 s-1"
        ins[frame.RESTRICTION] = "1"
        outs = {frame.WITHDRAWAL: "m3 s-1", frame.GAIN: "m3 s-1", frame.CONSUMPTION: "m3 s-1", frame.RETURN: "m3 s-1"}
        w_prov = "model" if self._mode == "free" else rec_prov
        prov = {frame.WITHDRAWAL: w_prov, frame.GAIN: "declared", frame.CONSUMPTION: "model", frame.RETURN: "model"}
        dests = ["sewer", "ground"] + (["land"] if self._outdoor_to == "land" else [])
        for d in dests:
            outs[frame.RETURN_TO.format(d)] = "m3 s-1"
            prov[frame.RETURN_TO.format(d)] = "model"
        self._dests = dests
        for c in CLASSES:
            outs[CLASS_FLOW.format(c)] = "m3 s-1"
            outs[CLASS_UNMET.format(c)] = "m3 s-1"
            prov[CLASS_FLOW.format(c)] = "ratio" if c in ("indoor", "commercial") else "model"
            prov[CLASS_UNMET.format(c)] = "model"
        outs.update({frame.UNMET: "m3 s-1", LOSS: "m3 s-1", DAY_RATIO: "1", OUTDOOR_W: "m3 s-1"})
        prov.update({frame.UNMET: "model", LOSS: "ratio", DAY_RATIO: "model", OUTDOOR_W: "model"})
        if self._mode == "constrained":
            outs[frame.RECORD_FACTOR] = "1"
            prov[frame.RECORD_FACTOR] = "model"
        if self._mode != "free":
            outs[frame.FREE_FLAG] = "1"
            prov[frame.FREE_FLAG] = "model"
        if self._customers:
            ins[CUSTOMER_W] = "m3 s-1"
            ins[CUSTOMER_R] = "m3 s-1"
            outs[CUSTOMER_FROM_INDOOR] = "m3 s-1"
            outs[CUSTOMER_UNCOVERED] = "m3 s-1"
            prov[CUSTOMER_FROM_INDOOR] = "model"
            prov[CUSTOMER_UNCOVERED] = "model"
        if self._power is not None:
            outs[frame.POWER] = "MW"
            prov[frame.POWER] = "ratio"
        for sp, load in self._species.items():
            ins[frame.INTAKE.format(sp)] = "kg m-3"
            names = [frame.RETURN_MASS.format(sp)] + [frame.RETURN_MASS_TO.format(d, sp) for d in dests] + \
                [frame.UNRETURNED_MASS.format(sp)]
            if load is not None:
                names.append(frame.ADDED_MASS.format(sp))
            if load == "nitrogen":
                names.append(frame.TRANSFORMED_MASS.format(sp))
            for n in names:
                outs[n] = "kg s-1"
                prov[n] = "ratio" if load is not None else "model"
        self._declare(ins, outs, prov)
        for n in outdoor.WEATHER_INPUTS:
            self._values[n][0] = np.nan
        self._values[frame.LIMIT][0] = np.inf
        self._rain = RainMemory.new(self._homes.rain_days)
        self._recent = []
        spread = self._mode == "constrained" or (self._mode == "replay" and self._record.granularity != "day")
        if spread and self._totals is None:
            raise ValueError(f"mode {self._mode} with a {self._record.granularity}ly record needs model_totals: the model's "
                             "production by period from its standalone run on the study's weather (standalone_totals)")
        self._factors = dict(self._totals or {})
        self._split = {}
        if self._mode == "constrained":
            if self._outdoor_totals is None:
                raise ValueError("constrained mode needs model_outdoor_totals: the model's outdoor water by period from the "
                                 "same standalone run (standalone_totals(..., part=\"outdoor\"))")
            for key, m in self._factors.items():
                p = self._record.get(key)
                if p is not None and m > 0:
                    self._split[key] = outdoor_first(p["withdrawal"], m, self._outdoor_totals.get(key, 0.0), self._absorb)

    # ---------------------------------------------------------------------------------------------------------------
    def _weather_day(self):
        """The day's weather from the inputs (NaN where not given)."""
        v = self._values
        w = outdoor.Day()
        for attr, name, k in (("tmax", outdoor.TMAX, 1.0), ("tmin", outdoor.TMIN, 1.0), ("tmean", outdoor.TEMP, 1.0),
                              ("rh", outdoor.RH, 1.0), ("pcp", outdoor.PRECIP, 1000.0 * DAY),
                              ("srad", outdoor.SHORTWAVE, outdoor.W_M2_TO_MJ_DAY), ("wind", outdoor.WIND, 1.0),
                              ("eto", outdoor.ETO, 1000.0 * DAY)):
            setattr(w, attr, float(v[name][0]) * k)
        return w

    def _model(self, date, w, rain):
        """The model's demand for a day, m3 delivered by class, and the rain memory after it."""
        h = self._homes
        people, homes = self._people(date), self._households(date)
        pcp = 0.0 if math.isnan(w.pcp) else max(w.pcp, 0.0)
        rain, recent = RainMemory.push(rain, pcp)
        eto = outdoor.day_eto(w, date, self._lat, self._elev, self._wind_h)
        lawn, pool, other = h.summer_m3(date, homes, people, eto, pcp, recent)
        com = self._com_m3(date) if self._com_gpcd is None else people * self._com_gpcd * frame.GAL_M3
        if self._com_week is not None:
            com *= self._com_week[date.weekday()]
        d = {"indoor": h.indoor_m3(people), "outdoor": lawn + other, "pool": pool, "commercial": com}
        return d, rain, people, homes

    # ---------------------------------------------------------------------------------------------------------------
    def _compute(self):
        v = self._values
        date = self._start + dt.timedelta(days=int(math.floor(self._time / DAY + 1e-9)))
        k = self._k
        d, self._rain, people, homes = self._model(date, self._weather_day(), self._rain)
        p_model = sum(d.values()) / k
        factor, free = math.nan, 0.0
        target = None                            # the day's total production where the record sets it, m3
        if self._mode != "free":
            key = self._record.key(date)
            p = self._record.get(key)
            m = self._factors.get(key, 0.0)
            if p is None:
                if self._mode == "replay" and self._missing == "zero":
                    target = 0.0
                else:
                    free, factor = 1.0, 1.0
            elif self._record.granularity == "day" and self._mode == "replay":
                target = p["withdrawal"]
            elif self._mode == "constrained" and m > 0:
                # the period's difference on outdoor first (Andrew, Dec 7), each class keeping its daily shape
                factor = p["withdrawal"] / m
                f_out, f_rest = self._split[key]
                d = {c: x * (f_out if c == "outdoor" else f_rest) for c, x in d.items()}
                target = sum(d.values()) / k
            elif m > 0:
                factor = p["withdrawal"] / m
                target = p_model * factor
            else:                                # the model gives nothing in a period the record has water in [A]
                free, factor = 1.0, 1.0
        exact = target                           # production as the record gives it, kept where nothing acts
        if target is not None and self._mode != "constrained":         # replay: every class alike (constrained split above)
            s = target / p_model if p_model > 0 else 0.0
            d = {c: x * s for c, x in d.items()} if p_model > 0 else {"indoor": target * k, "outdoor": 0.0, "pool": 0.0, "commercial": 0.0}
        # users on the system inside its record
        from_indoor = uncovered = 0.0
        if self._customers:
            cw = max(float(v[CUSTOMER_W][0]), 0.0) * DAY if not math.isnan(float(v[CUSTOMER_W][0])) else 0.0
            cr = min(max(float(v[CUSTOMER_R][0]), 0.0) * DAY if not math.isnan(float(v[CUSTOMER_R][0])) else 0.0, cw)
            if target is not None and cw > 0:
                # the customers' water is delivered water: at the plant it is cw / k, the town's losses on it included,
                # as Basin Ledger's chain asks a tap user's water grossed by the loss share (LOSS over the withdrawal,
                # 1 - k). Taking cw off the delivered classes takes cw / k off production, so the town's production
                # plus the customers' cw / k is the record
                exact = None
                take_out = cw - cr                   # their consumption off outdoor first
                take_in = cr                         # their return off indoor
                take_out, left = self._take(d, ("outdoor", "pool"), take_out)
                from_indoor = left
                rest = self._take(d, ("indoor", "commercial"), take_in + left)[1]
                rest = self._take(d, ("outdoor", "pool"), rest)[1]
                uncovered = rest
        # a restriction stage cuts outdoor water (lawns and the rest)
        r = float(v[frame.RESTRICTION][0])
        r = 0.0 if math.isnan(r) else min(max(r, 0.0), 1.0)
        if r > 0 and d["outdoor"] > 0:
            d["outdoor"] *= 1.0 - r
            exact = None
        # the limit: outdoor, then pools, then commercial, then indoor [A]
        want = sum(d.values()) / k if exact is None else exact
        cap = max(float(v[frame.LIMIT][0]), 0.0) * DAY
        unmet = {c: 0.0 for c in CLASSES}
        indoor_before = d["indoor"]
        if want > cap:
            excess = (want - cap) * k
            for c in ("outdoor", "pool", "commercial", "indoor"):
                cut = min(d[c], excess)
                d[c] -= cut
                unmet[c] = cut
                excess -= cut
            exact = None
        w = sum(d.values()) / k if exact is None else exact
        if exact is None and want > cap:
            w = min(w, cap)
        # where the water goes (m3 a day)
        treat = w * self._treat
        loss = (w - treat) * self._loss
        delivered = w - treat - loss
        tot = sum(d.values())
        share = {c: (x / tot if tot > 0 else (1.0 if c == "indoor" else 0.0)) for c, x in d.items()}
        flow = {c: delivered * share[c] for c in CLASSES}
        cin = self._homes.indoor_consumed
        res_in, com_in = flow["indoor"], flow["commercial"]
        sewer = res_in * (1 - cin) * self._sewered + com_in * (1 - cin) * self._com_sewered + treat
        septic_res = res_in * (1 - cin) * (1 - self._sewered)
        septic = septic_res + com_in * (1 - cin) * (1 - self._com_sewered)
        leak = loss * self._real
        rets = {"sewer": sewer, "ground": septic + leak}
        if self._outdoor_to == "land":
            rets["land"] = flow["outdoor"]
        r_sum = sum(rets.values())
        cons = max(w - r_sum, 0.0)
        # mass (kg a day): the intake's concentration on every path; residential loads on indoor water
        masses = {}
        # the people's loads, cut only where a limit cut their indoor water [A]
        load_share = 1.0 - (unmet["indoor"] / indoor_before if indoor_before > 0 else 0.0)
        for sp, load in self._species.items():
            c_in = float(v[frame.INTAKE.format(sp)][0])
            c_in = 0.0 if math.isnan(c_in) else max(c_in, 0.0)
            # indoor water's solutes all go down the drain, the consumed part's with the rest [A]
            to = {"sewer": treat * c_in + (res_in * self._sewered + com_in * self._com_sewered) * c_in,
                  "ground": (res_in * (1 - self._sewered) + com_in * (1 - self._com_sewered) + leak) * c_in}
            if self._outdoor_to == "land":
                to["land"] = flow["outdoor"] * c_in
            added = transformed = 0.0
            if load is not None:
                load_kg = load_share * (self._homes.nitrogen_kg_day(people) if load == "nitrogen"
                                        else self._homes.chloride_kg_day(people, homes))
                sew_kg = load_kg * self._sewered
                sep_kg = load_kg - sew_kg
                added = load_kg
                if load == "nitrogen":
                    transformed = sep_kg * self._homes.drainfield_n_removal
                to["sewer"] += sew_kg
                to["ground"] += sep_kg - transformed
            returned = sum(to.values())
            unreturned = w * c_in + added - transformed - returned
            if unreturned < 0:                 # rounding only
                unreturned = 0.0
            masses[sp] = (to, returned, unreturned, added, transformed)
        # outputs
        v[frame.WITHDRAWAL][0] = w / DAY
        v[frame.GAIN][0] = 0.0
        v[frame.CONSUMPTION][0] = cons / DAY
        v[frame.RETURN][0] = r_sum / DAY
        for x, y in rets.items():
            v[frame.RETURN_TO.format(x)][0] = y / DAY
        for c in CLASSES:
            v[CLASS_FLOW.format(c)][0] = flow[c] / DAY
            v[CLASS_UNMET.format(c)][0] = unmet[c] / DAY
        v[frame.UNMET][0] = max(want - w, 0.0) / DAY
        v[LOSS][0] = (w - sum(flow.values())) / DAY            # treatment + distribution: the classes plus it are the withdrawal
        f_tot = sum(flow.values())
        v[OUTDOOR_W][0] = w * flow["outdoor"] / f_tot / DAY if f_tot > 0 else 0.0   # outdoor's share of production
        self._recent = (list(self._recent) + [w])[-MEAN_DAYS:]
        mean = float(np.mean(self._recent))
        v[DAY_RATIO][0] = w / mean if mean > 0 else 0.0
        if self._mode == "constrained":
            v[frame.RECORD_FACTOR][0] = factor
        if self._mode != "free":
            v[frame.FREE_FLAG][0] = free
        if self._customers:
            v[CUSTOMER_FROM_INDOOR][0] = from_indoor / DAY
            v[CUSTOMER_UNCOVERED][0] = uncovered / DAY
        if self._power is not None:
            pw = self._power
            v[frame.POWER][0] = (energy.pumping_power_mw(w / DAY, pw["lift_m"], pw.get("efficiency", energy.EFFICIENCY))
                                 if "lift_m" in pw else energy.intensity_power_mw(w / DAY, pw["kwh_per_m3"]))
        for sp, (to, returned, unreturned, added, transformed) in masses.items():
            v[frame.RETURN_MASS.format(sp)][0] = returned / DAY
            for x, y in to.items():
                v[frame.RETURN_MASS_TO.format(x, sp)][0] = y / DAY
            v[frame.UNRETURNED_MASS.format(sp)][0] = unreturned / DAY
            if self._species[sp] is not None:
                v[frame.ADDED_MASS.format(sp)][0] = added / DAY
            if self._species[sp] == "nitrogen":
                v[frame.TRANSFORMED_MASS.format(sp)][0] = transformed / DAY

    @staticmethod
    def _take(d, classes, amount):
        """Take `amount` (m3) off the classes in proportion to them; returns (taken, what they couldn't give)."""
        have = sum(d[c] for c in classes)
        t = min(have, amount)
        if have > 0 and t > 0:
            for c in classes:
                d[c] -= t * d[c] / have
                d[c] = max(d[c], 0.0)
        return t, amount - t

    def finalize(self):
        pass


def drive_day(m, w):
    """Set a day's weather (an outdoor.Day, or None for none) on a user component's inputs, as Basin Ledger's B0 does:
    for standalone runs and tests, from a study's station file the caller reads (outdoor.Weather). Only the weather
    the component declares is set."""
    w = w or outdoor.Day()
    ins = set(m.get_input_var_names())
    for name, x in ((outdoor.TMAX, w.tmax), (outdoor.TMIN, w.tmin), (outdoor.TEMP, w.tmean), (outdoor.RH, w.rh),
                    (outdoor.PRECIP, w.pcp / (1000.0 * DAY)), (outdoor.SHORTWAVE, w.srad / outdoor.W_M2_TO_MJ_DAY),
                    (outdoor.WIND, w.wind), (outdoor.ETO, w.eto / (1000.0 * DAY))):
        if name in ins:                          # a user reads only the weather it declares (a herd: temperatures)
            m.set_value(name, np.array([x], dtype=float))


def outdoor_first(record, model, model_outdoor, absorb=OUTDOOR_ABSORB_MAX):
    """Constrained mode's split of a period's difference (Andrew, Dec 7), in production terms: D = record - model.
    D < 0 comes off outdoor first, down to none, the rest off the other classes alike; D > 0 goes on outdoor up to
    `absorb` x the modelled outdoor, the rest on every class alike. Returns (outdoor factor, other classes' factor), so
    model_outdoor x the first plus (model - model_outdoor) x the second is the record."""
    m = float(model)
    o = min(max(float(model_outdoor), 0.0), m)
    d = float(record) - m
    rest = m - o
    if d <= 0:
        a = max(d, -o)
        r = d - a                                   # left once outdoor is gone: off the others
        f_out = 1.0 + a / o if o > 0 else 1.0
        f_rest = 1.0 + r / rest if rest > 0 else 1.0
        return f_out, f_rest
    a = min(d, absorb * o)
    g = (m + d) / (m + a)                           # the rest on every class alike
    f_out = (1.0 + a / o if o > 0 else 1.0) * g
    return f_out, g


def standalone_totals(config, weather, granularity=None, cls=None, part="withdrawal"):
    """The model's production (m3) by record period over a run in free mode on `weather` (an outdoor.Weather, or what
    it reads: the study's weather, fed through the inputs), for model_totals. `granularity` is the record's (day, month
    or year; default the record's in config, else month). Limits, restrictions and customers don't act in it.
    part="outdoor": the same run's outdoor water (lawns and the rest) in production terms, the sum of
    water_user_outdoor_water__withdrawal_volume_flux (its share of the day's delivered water times the production), for
    model_outdoor_totals; Basin Ledger's B20 sums the same output."""
    if part not in ("withdrawal", "outdoor"):
        raise ValueError("part is withdrawal or outdoor")
    cfg = dict(read_config(config))
    rec = cfg.get("record")
    if granularity is None:
        granularity = frame.read_record(rec, cfg.get("record_provenance"), cfg.get("record_granularity")).granularity \
            if rec is not None else "month"
    cfg["mode"] = "free"
    for k in ("model_totals", "model_outdoor_totals", "outdoor_absorb_max", "customers_in_record", "missing"):
        cfg.pop(k, None)
    weather = weather if isinstance(weather, outdoor.Weather) else outdoor.Weather(weather)
    m = (cls or SupplySystemBmi)()
    m.initialize(cfg)
    ptr = m.get_value_ptr(frame.WITHDRAWAL)
    if part == "outdoor":
        ptr = m.get_value_ptr(OUTDOOR_W)
    totals = {}
    start = m._start
    for i in range(int(round(m.get_end_time() / DAY))):
        date = start + dt.timedelta(days=i)
        drive_day(m, weather.get(date))
        m.update()
        k = frame.period_key(date, granularity)
        totals[k] = totals.get(k, 0.0) + float(ptr[0]) * DAY
    return totals
