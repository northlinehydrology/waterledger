"""Livestock water (design 0028, section 4.6): `HerdBmi`, one herd or flock (a CAFO from its permit, or a HUC-12's
pasture herds from county head counts), its water each day from head by kind x drinking water by air temperature, plus
service water, with consumption and the return by destination.

**Level 2: per head, with a temperature term** (the evidence ladder). Drinking water by kind is OMAFRA's typical figure
(Ward and McKague 2023, Factsheet 23-023, *Water Requirements of Livestock*: the annual-average daily use under Ontario
conditions), moved each day by the air temperature:
    dairy, milking    + 0.54 L a cow a day per degC of the day's mean (NASEM 2021, the lactating cow's equation without
                      dry matter intake, after Appuhamy et al. 2016; 0.76 in the equation with it), or with
                      temperature: min, + 1.20 L per degC of the day's minimum (Murphy et al. 1983, NRC 2001)
    dairy, dry        NASEM 2021's dry cow: 0.44 T + 0.061 (T - 16.4)^2, T the day's mean, as a change from the reference
    other cattle      + 2.7% of the typical a degC [A]: Linn (1991)'s dry cow, 9.7 to 16.2 gallons from 40 to 80 F
                      (1.11 L a degC) over OMAFRA's 41 L dry cow
    poultry           x 1.5 on a day whose maximum passes 30 degC (OMAFRA 23-023: water use can rise 50 percent above
                      normal above 30 C)
    hogs, horses, sheep, goats    no temperature term [A: no figure in the evidence; to source]
OMAFRA's typical is the annual average under Ontario conditions, so the linear terms are taken from a reference of
8 degC on the day's mean (3 degC on the minimum) [A: southern Ontario's annual mean, about 6.5-9 degC from Ottawa to
Toronto]; below 0 degC the temperature is held at 0 [A: waterers are heated and animals housed, so intake stops
falling]. Drinking water is never below zero.

**Service water** (parlor, flush, sprinklers on hot days), per head a day where it applies:
    parlor and cleaning   milking cows 23.8 L (6.3 gallons, a metered Ohio farm's cleaning water, MSU Extension), up
                          to 64 L (17 gallons, Ohio State's "possibly up to"); others 0
    sprinklers            milking cows 66 L (17.5 gallons, Harner 2013's 15-20 planning figure) on a day whose maximum
                          passes 26.7 degC (80 F, the Kentucky study's switch), for the share of the herd under them
                          (sprinkler_share, default 0 [A]: farm by farm)
    flush                 farm by farm (default 0; often recycled lagoon water, which is not a withdrawal)
    wastage               a share of drinking water spilled at the drinkers, to the manure: hogs 0.25 [A: half of the
                          pre-1990 barns' 50%, OMAFRA 23-023]; others 0
Lovelace (2009)'s coefficients (USGS SIR 2009-5041, Table 1: drinking, cooling, sanitation and waste disposal) are the
check, not a setting (LOVELACE).

**Where it goes.** About 83% consumed (Shaffer and Runkle 2007, USGS SIR 2007-5197, Table 9: the Great Lakes Basin's
livestock median; 80-90 its quartiles); the rest is the manure's water, a return to `land` by default (the manure is
spread on fields), or split among destinations. The manure's nitrogen and phosphorus are not routed here: manure stays
in SWAT+'s management (decision 9, Q9) until the nitrate stage. Milk's water (88.1%, USDA FoodData Central, whole milk)
is product, inside consumption. Where the water comes from (wells or ponds) is Basin Ledger's routes, not chosen here.

Configuration (a YAML or TOML file, or the same keys as a dict):
    start_date: 2015-01-01       the date at time 0 (required)
    herd: {dairy_milking: 420, dairy_dry: 80, hogs: {2012: 15000, 2017: 14000}, broilers: {"2019-06-01": 60000}}
                                 head by kind (required): a number, or by year {year: head} linear between years and
                                 flat outside (the Census of Agriculture's counts), or by date {YYYY-MM-DD: head}, each
                                 value held from its date and none before the first (a permit's phases)
    kinds: {dairy_milking: {drinking_l: 120, slope_l_per_c: 0.76, temperature: min, ref_c: 3, parlor_l: 40,
            sprinkler_share: 0.6, sprinkler_l: 66, sprinkler_above_c: 26.7, flush_l: 0, wastage: 0, milk_kg: 33}}
                                 a kind's settings over KINDS; a kind not in KINDS needs drinking_l (and takes no
                                 temperature term unless slope_l_per_c is given)
    reference_c: 8.0, floor_c: 0.0      the temperature term's reference (mean) and floor [A]
    consumption_fraction: 0.83   (Shaffer and Runkle 2007)
    return_to: land | {land: 0.9, stream: 0.1}    the rest's destination, or shares among destinations
    mode: free | constrained | replay     (default free: permits give head, not water; constrained and replay need a
                                 record, such as a large farm's reported withdrawals)
    record, record_provenance, record_granularity, missing, model_totals     as SupplySystemBmi's (model_totals from
                                 standalone_totals(config, weather, cls=HerdBmi))
    constituents: {chloride: {}}   species carried at the intake's concentration (no loads added: manure stays in SWAT+)
    power: {lift_m: 30, efficiency: 0.65} | {kwh_per_m3: 0.3}   pumping [A]
    end_time: seconds            default: through the record's last period, else a year

Variables (one scalar point, float64, daily step):
    input   atmosphere_bottom_air__diurnal_max_of_temperature, __diurnal_min_of_temperature, __temperature   degC (B0); NaN is not
            given: the mean is (max + min) / 2 where both are given, else the mean input; with no temperature, the
            reference (no temperature term)
    input   water_user_water__withdrawal_volume_flux_limit; water_user_intake_water_<sp>__mass_concentration
    output  the roles: withdrawal, gain (0), consumption, return; the returns by destination
    output  water_user_drinking_water__volume_flux, water_user_service_water__volume_flux   by class [A: names]
    output  water_user_drinking_water__unmet_demand_volume_flux, water_user_service_water__..., the total unmet
            (a limit cuts service water first, then drinking [A])
    output  water_user_water__product_volume_flux     milk's water, with milking cows
    output  water_user_water__record_factor, water_user__record_missing_flag    constrained, replay
    output  water_user__electric_power                with power
    output  per species: return mass and by destination, unreturned
"""
from __future__ import annotations

import datetime as dt
import math
import os
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from waterledger_models.datacenter.bmi import read_config
from waterledger_models.users import energy, frame, outdoor
from waterledger_models.users.bmi import UserBmi
from waterledger_models.users.supply_system import CLASS_FLOW, CLASS_UNMET, by_year

DAY = frame.DAY
L_GAL = 3.785411784                     # L in one US gallon
CLASSES = ("drinking", "service")
REFERENCE_C = 8.0                       # [A] southern Ontario's annual mean, about 6.5-9 degC (OMAFRA's typical: Ontario's annual average)
REFERENCE_MIN_C = 3.0                   # [A] the same on the day's minimum
FLOOR_C = 0.0                           # [A] below freezing intake stops falling with temperature
CONSUMPTION = 0.83                      # Shaffer and Runkle 2007, Table 9: livestock, Great Lakes Basin median
CONSUMPTION_RANGE = (0.80, 0.90)        # its 25th-75th percentiles
CATTLE_SLOPE = 1.11 / 41.0              # [A] Linn (1991)'s dry cow, 1.11 L a degC, over OMAFRA's 41 L dry cow: 2.7% a degC
MILK_WATER = 0.881                      # USDA FoodData Central, milk, whole, 3.25% fat: 88.1 g water in 100 g
MILK_KG = 33.0                          # [A] 22,393 lb a cow in 2015 (USDA NASS, Milk Production, Disposition and Income),
                                        # 27.8 kg a day over every milk cow, over the 84% milking (a 60-day dry period)
MILKING_SHARE = 305.0 / 365.0           # [A] a 305-day lactation and a 60-day dry period: the milk cows milking at a time
SPRINKLER_L = 17.5 * L_GAL              # Harner (2013): plan 15-20 gallons a cow a day in summer
SPRINKLER_ABOVE_C = (80.0 - 32.0) / 1.8  # 80 F, the Kentucky study's switch (MSU Extension, Water use for heat abatement)
PARLOR_L = 6.3 * L_GAL                  # a metered Ohio farm's cleaning water, 6.3 gallons a cow a day (MSU Extension)
PARLOR_RANGE = (6.3 * L_GAL, 17.0 * L_GAL)   # to Ohio State's "possibly up to 17 gal/cow/day" (Eastridge, Buckeye Dairy News 8(1))
POULTRY_ABOVE_C = 30.0                  # OMAFRA 23-023: poultry use rises 50% above 30 C
POULTRY_FACTOR = 1.5
HOG_WASTAGE = 0.25                      # [A] half of OMAFRA's pre-1990 barns' 50% spillage


@dataclass(frozen=True)
class Kind:
    """One kind's water a head a day (L). response: linear (slope_l_per_c on the day's `temperature`, mean or min),
    nasem_dry (NASEM 2021's dry cow), hot_day (x factor above above_c on the day's maximum) or none."""
    drinking_l: float
    drinking_range: tuple
    response: str = "none"
    slope_l_per_c: float = 0.0
    temperature: str = "mean"
    ref_c: float | None = None
    above_c: float = POULTRY_ABOVE_C
    factor: float = POULTRY_FACTOR
    parlor_l: float = 0.0
    sprinkler_share: float = 0.0
    sprinkler_l: float = 0.0
    sprinkler_above_c: float = SPRINKLER_ABOVE_C
    flush_l: float = 0.0
    wastage: float = 0.0
    milk_kg: float = 0.0
    source: str = ""


def _cattle(typical, rng, source):
    return Kind(typical, rng, "linear", CATTLE_SLOPE * typical, source=source)


def _poultry(per_bird, rng, source):
    return Kind(per_bird, rng, "hot_day", source=source)


# OMAFRA 23-023 (Ward and McKague 2023), L a head a day: typical and range. Per bird for poultry (the factsheet's per 1,000).
KINDS = {
    "dairy_milking": Kind(115.0, (68.0, 155.0), "linear", 0.54, parlor_l=PARLOR_L, sprinkler_l=SPRINKLER_L, milk_kg=MILK_KG,
                          source="OMAFRA 23-023 milking cow; NASEM 2021 0.54 L/degC"),
    "dairy_dry": Kind(41.0, (34.0, 49.0), "nasem_dry", source="OMAFRA 23-023 dry cow; NASEM 2021 dry cow"),
    "dairy_heifer": _cattle(25.0, (14.4, 36.3), "OMAFRA 23-023 dairy heifer 5-24 months"),
    "dairy_calf": _cattle(9.0, (4.9, 13.2), "OMAFRA 23-023 dairy calf 1-4 months"),
    "beef_cow": _cattle(55.0, (43.0, 67.0), "OMAFRA 23-023 beef cow with calf"),
    "beef_feeder": _cattle(33.0, (15.0, 55.0), "[A] OMAFRA 23-023 feedlot, the middle of 181-364 kg (25) and 364-636 kg (41)"),
    "cattle_other": _cattle(25.0, (9.0, 38.0), "[A] OMAFRA 23-023 heifer 5-24 months, between calves (9) and bulls (38)"),
    "bulls": _cattle(38.0, (22.0, 54.0), "OMAFRA 23-023 dry cows, bred heifers, bulls"),
    "hogs": Kind(6.5, (2.0, 10.0), wastage=HOG_WASTAGE,
                 source="[A] OMAFRA 23-023 by an inventory's mix: a tenth breeding (sows 15-20) and the rest market hogs (2.0, 4.5, 5.9, 9)"),
    "hogs_finishing": Kind(9.0, (7.3, 10.0), wastage=HOG_WASTAGE, source="OMAFRA 23-023 feeder pig 70-110 kg"),
    "hogs_nursery": Kind(2.0, (1.0, 3.2), wastage=HOG_WASTAGE, source="OMAFRA 23-023 weaner 7-22 kg"),
    "sows": Kind(16.0, (13.6, 22.7), wastage=HOG_WASTAGE, source="[A] OMAFRA 23-023 gestating 15, lactating 20: four-fifths gestating"),
    "layers": _poultry(0.25, (0.18, 0.32), "OMAFRA 23-023 laying hens, 250 L a 1,000"),
    "broilers": _poultry(0.28, (0.28, 0.45), "OMAFRA 23-023 broilers, 280 L a 1,000 (450 in summer)"),
    "turkeys": _poultry(0.513, (0.513, 0.723), "OMAFRA 23-023 turkey toms, 513 L a 1,000 (723 in summer)"),
    "horses": Kind(32.5, (13.0, 59.0), source="OMAFRA 23-023 horse, 1,000 lb"),
    "sheep": Kind(4.4, (3.6, 5.2), source="[A] OMAFRA 23-023 feeder lamb, for every sheep"),
    "goats": Kind(2.0 * L_GAL, (1.0 * L_GAL, 4.0 * L_GAL), source="[A] Lovelace 2009's goat median, whole-farm, as drinking"),
}
KIND_SETTINGS = ("drinking_l", "slope_l_per_c", "temperature", "ref_c", "above_c", "factor", "parlor_l", "sprinkler_share",
                 "sprinkler_l", "sprinkler_above_c", "flush_l", "wastage", "milk_kg")

# Lovelace (2009), USGS SIR 2009-5041, Table 1: gallons a head a day (drinking, cooling, sanitation and waste disposal),
# minimum, 25th percentile, median, 75th percentile and maximum across the states' coefficients. The check, not a setting.
LOVELACE = {
    "dairy": (18.0, 20.0, 35.0, 35.0, 65.0),
    "beef_and_other_cattle": (6.6, 10.0, 12.0, 12.0, 16.0),
    "hogs": (2.0, 2.6, 3.5, 4.5, 8.1),
    "layers": (0.03, 0.05, 0.06, 0.09, 0.12),
    "broilers": (0.02, 0.04, 0.06, 0.07, 0.10),
    "turkeys": (0.05, 0.08, 0.10, 0.12, 0.22),
    "sheep": (0.7, 1.5, 2.0, 2.0, 3.3),
    "goats": (1.0, 2.0, 2.0, 2.0, 4.0),
    "horses": (8.5, 12.0, 12.0, 12.0, 15.0),
}

KEYS = {"start_date", "herd", "kinds", "reference_c", "floor_c", "consumption_fraction", "return_to", "mode", "record",
        "record_provenance", "record_granularity", "missing", "model_totals", "constituents", "power", "end_time", "time_step"}


def nasem_dry(t_c):
    """NASEM (2021)'s dry cow's temperature terms, L a day: 0.44 T + 0.061 (T - 16.4)^2."""
    return 0.44 * t_c + 0.061 * (t_c - 16.4) ** 2


def drinking_l(kind, tmean, tmin, tmax, reference_c=REFERENCE_C, floor_c=FLOOR_C):
    """A head's drinking water for a day, L, from its kind and the day's temperatures (degC; NaN where not given: the
    reference is taken, so no temperature term)."""
    k = kind
    if k.response in ("linear", "nasem_dry"):
        use_min = k.response == "linear" and k.temperature == "min"
        ref = k.ref_c if k.ref_c is not None else (REFERENCE_MIN_C if use_min else reference_c)
        t = tmin if use_min else tmean
        t = ref if math.isnan(t) else t
        t, ref = max(t, floor_c), max(ref, floor_c)
        if k.response == "linear":
            d = k.drinking_l + k.slope_l_per_c * (t - ref)
        else:
            d = k.drinking_l + nasem_dry(t) - nasem_dry(ref)
    elif k.response == "hot_day":
        d = k.drinking_l * (k.factor if (not math.isnan(tmax) and tmax > k.above_c) else 1.0)
    else:
        d = k.drinking_l
    return max(d, 0.0)


def service_l(kind, drinking, tmax):
    """A head's service water for a day, L: parlor and cleaning, flush, sprinklers on a hot day, and drinkers' wastage."""
    k = kind
    s = k.parlor_l + k.flush_l + k.wastage * drinking
    if k.sprinkler_share > 0 and not math.isnan(tmax) and tmax > k.sprinkler_above_c:
        s += k.sprinkler_share * k.sprinkler_l
    return s


def head_series(spec, name):
    """Head as a function of a date: a number; {year: head}, linear between years and flat outside (the Census of
    Agriculture's counts, supply_system.by_year); or {YYYY-MM-DD: head}, each value held from its date, none before the
    first (a permit's phases)."""
    if isinstance(spec, dict) and spec and all(isinstance(k, (str, dt.date)) and len(str(k)) == 10 for k in spec):
        pts = sorted((dt.date.fromisoformat(str(k)), float(v)) for k, v in spec.items())
        if any(not v >= 0 for _, v in pts):
            raise ValueError(f"{name}: head can't be negative")

        def f(date):
            h = 0.0
            for d, v in pts:
                if date >= d:
                    h = v
            return h
        return f
    return by_year(spec, name)


class HerdBmi(UserBmi):
    """BMI 2.0 component for a herd or flock: head by kind x drinking water by temperature, plus service water; about
    83% consumed, the rest to land (design 0028, 4.6)."""

    _name = "Livestock herd"

    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        base = Path(config_file).parent if isinstance(config_file, (str, os.PathLike)) else Path(".")
        unknown = set(cfg) - KEYS
        if unknown:
            raise ValueError(f"unknown settings for a herd: {sorted(unknown)}")
        for k in ("start_date", "herd"):
            if k not in cfg:
                raise ValueError(f"a herd needs {k}")
        self._start = dt.date.fromisoformat(str(cfg["start_date"])[:10])
        self._dt = float(cfg.get("time_step", DAY))
        if self._dt != DAY:
            raise ValueError("a herd steps daily")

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
            raise ValueError(f"mode {self._mode} with a {self._record.granularity}ly record needs model_totals: the herd's "
                             "withdrawal by period from its standalone run on the study's weather (standalone_totals)")

        # the herd: head by kind, and each kind's settings
        herd = dict(cfg["herd"] or {})
        if not herd:
            raise ValueError("a herd needs head of at least one kind")
        over = dict(cfg.get("kinds") or {})
        if set(over) - set(herd):
            raise ValueError(f"settings for kinds not in the herd: {sorted(set(over) - set(herd))}")
        self._kinds, self._head = {}, {}
        for name, spec in herd.items():
            name = str(name)
            o = dict(over.get(name) or {})
            if set(o) - set(KIND_SETTINGS):
                raise ValueError(f"{name}: a kind's settings are {KIND_SETTINGS}")
            if name in KINDS:
                k = KINDS[name]
            elif "drinking_l" in o:
                k = Kind(float(o["drinking_l"]), (float(o["drinking_l"]),) * 2, source="declared")
            else:
                raise ValueError(f"{name} is not one of {sorted(KINDS)}: give its drinking_l")
            if "slope_l_per_c" in o and k.response != "linear":
                k = replace(k, response="linear")
            k = replace(k, **{x: (str(v) if x == "temperature" else (None if v is None else float(v))) for x, v in o.items()})
            if k.temperature not in ("mean", "min"):
                raise ValueError(f"{name}: temperature is mean or min")
            if not (k.drinking_l >= 0 and 0 <= k.sprinkler_share <= 1 and 0 <= k.wastage < 1 and k.factor >= 0
                    and min(k.parlor_l, k.sprinkler_l, k.flush_l, k.milk_kg) >= 0):
                raise ValueError(f"{name}: water, shares and milk can't be negative (shares 0 to 1)")
            self._kinds[name] = k
            self._head[name] = head_series(spec, name)
        self._specs = {"herd": herd, "kinds": over}       # as given, so a state's fingerprint covers them
        self._ref = float(cfg.get("reference_c", REFERENCE_C))
        self._floor = float(cfg.get("floor_c", FLOOR_C))
        self._cf = float(cfg.get("consumption_fraction", CONSUMPTION))
        if not 0 <= self._cf <= 1:
            raise ValueError("consumption_fraction is 0 to 1")
        rt = cfg.get("return_to", "land")
        rt = {str(rt): 1.0} if isinstance(rt, str) else {str(d): float(x) for d, x in dict(rt).items()}
        if set(rt) - set(frame.DESTINATIONS) or any(not x >= 0 for x in rt.values()) or abs(sum(rt.values()) - 1.0) > 1e-9:
            raise ValueError(f"return_to is a destination ({frame.DESTINATIONS}) or shares among them summing to 1")
        self._return_to = rt
        self._species = [str(sp) for sp in (cfg.get("constituents") or {})]
        for sp, spec in (cfg.get("constituents") or {}).items():
            if spec:
                raise ValueError(f"{sp}: a herd's constituents are carried at the intake's concentration (no settings)")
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
        if "end_time" in cfg:
            self._end = float(cfg["end_time"])
        elif self._record is not None and self._record.values:
            self._end = max((frame.period_days(self._record.last)[-1] - self._start).days + 1, 0) * DAY
        else:
            self._end = 365 * DAY
        self._time = 0.0

        # the variables
        ins = {outdoor.TMAX: "degC", outdoor.TMIN: "degC", outdoor.TEMP: "degC", frame.LIMIT: "m3 s-1"}
        outs = {frame.WITHDRAWAL: "m3 s-1", frame.GAIN: "m3 s-1", frame.CONSUMPTION: "m3 s-1", frame.RETURN: "m3 s-1"}
        rec_prov = self._record.provenance if self._record is not None else "ratio"
        prov = {frame.WITHDRAWAL: "ratio" if self._mode == "free" else rec_prov, frame.GAIN: "declared",
                frame.CONSUMPTION: "ratio", frame.RETURN: "ratio"}
        for d in self._return_to:
            outs[frame.RETURN_TO.format(d)] = "m3 s-1"
            prov[frame.RETURN_TO.format(d)] = "ratio"
        for c in CLASSES:
            outs[CLASS_FLOW.format(c)] = "m3 s-1"
            outs[CLASS_UNMET.format(c)] = "m3 s-1"
            prov[CLASS_FLOW.format(c)] = "ratio"
            prov[CLASS_UNMET.format(c)] = "model"
        outs[frame.UNMET] = "m3 s-1"
        prov[frame.UNMET] = "model"
        self._milk = any(k.milk_kg > 0 for k in self._kinds.values())
        if self._milk:
            outs[frame.PRODUCT] = "m3 s-1"
            prov[frame.PRODUCT] = "ratio"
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
            for n in [frame.RETURN_MASS.format(sp), frame.UNRETURNED_MASS.format(sp)] + \
                    [frame.RETURN_MASS_TO.format(d, sp) for d in self._return_to]:
                outs[n] = "kg s-1"
                prov[n] = "model"
        self._declare(ins, outs, prov)
        for n in (outdoor.TMAX, outdoor.TMIN, outdoor.TEMP):
            self._values[n][0] = np.nan
        self._values[frame.LIMIT][0] = np.inf

    # ---------------------------------------------------------------------------------------------------------------
    def temperatures(self):
        """The day's (mean, minimum, maximum) from the inputs: the mean is (max + min) / 2 where both are given (B0 hands
        a daily user the step's start of its hourly curve as the mean input), else the mean input; a missing maximum or
        minimum takes the mean."""
        v = self._values
        tx, tn, tm = float(v[outdoor.TMAX][0]), float(v[outdoor.TMIN][0]), float(v[outdoor.TEMP][0])
        mean = 0.5 * (tx + tn) if not (math.isnan(tx) or math.isnan(tn)) else tm
        return mean, (tm if math.isnan(tn) else tn), (tm if math.isnan(tx) else tx)

    def model_day(self, date, tmean, tmin, tmax):
        """The herd's water for a day, m3, by class, and its milk's water, m3."""
        d = {"drinking": 0.0, "service": 0.0}
        milk = 0.0
        for name, k in self._kinds.items():
            head = self._head[name](date)
            if head <= 0:
                continue
            dr = drinking_l(k, tmean, tmin, tmax, self._ref, self._floor)
            d["drinking"] += head * dr / 1000.0
            d["service"] += head * service_l(k, dr, tmax) / 1000.0
            milk += head * k.milk_kg * MILK_WATER / 1000.0
        return d, milk

    def _compute(self):
        v = self._values
        date = self._start + dt.timedelta(days=int(math.floor(self._time / DAY + 1e-9)))
        d, milk = self.model_day(date, *self.temperatures())
        p_model = d["drinking"] + d["service"]
        target, factor, free = frame.record_day(self._record, self._mode, self._missing, self._totals, date, p_model)
        if target is not None:                     # the record's day: every class alike
            d = {c: x * target / p_model for c, x in d.items()} if p_model > 0 else {"drinking": target, "service": 0.0}
            want = target                          # exactly, so a daily replay gives its record back to the bit
        else:
            want = d["drinking"] + d["service"]
        # the limit: service water first, then drinking [A]
        cap = max(float(v[frame.LIMIT][0]), 0.0) * DAY
        unmet = {c: 0.0 for c in CLASSES}
        w = want
        if want > cap:
            excess = want - cap
            for c in ("service", "drinking"):
                cut = min(d[c], excess)
                d[c] -= cut
                unmet[c] = cut
                excess -= cut
            w = min(d["drinking"] + d["service"], cap)
        rets = {dest: w * (1.0 - self._cf) * x for dest, x in self._return_to.items()}
        r_sum = sum(rets.values())
        cons = w - r_sum
        v[frame.WITHDRAWAL][0] = w / DAY
        v[frame.GAIN][0] = 0.0
        v[frame.CONSUMPTION][0] = cons / DAY
        v[frame.RETURN][0] = r_sum / DAY
        for dest, x in rets.items():
            v[frame.RETURN_TO.format(dest)][0] = x / DAY
        tot = d["drinking"] + d["service"]
        for c in CLASSES:
            v[CLASS_FLOW.format(c)][0] = (w * d[c] / tot if tot > 0 else (w if c == "drinking" else 0.0)) / DAY
            v[CLASS_UNMET.format(c)][0] = unmet[c] / DAY
        v[frame.UNMET][0] = max(want - w, 0.0) / DAY
        if self._milk:
            v[frame.PRODUCT][0] = min(milk, cons) / DAY
        if self._mode == "constrained":
            v[frame.RECORD_FACTOR][0] = factor
        if self._mode != "free":
            v[frame.FREE_FLAG][0] = free
        if self._power is not None:
            pw = self._power
            v[frame.POWER][0] = (energy.pumping_power_mw(w / DAY, pw["lift_m"], pw.get("efficiency", energy.EFFICIENCY))
                                 if "lift_m" in pw else energy.intensity_power_mw(w / DAY, pw["kwh_per_m3"]))
        for sp in self._species:
            c_in = float(v[frame.INTAKE.format(sp)][0])
            c_in = 0.0 if math.isnan(c_in) else max(c_in, 0.0)
            to = {dest: x * c_in for dest, x in rets.items()}
            returned = sum(to.values())
            v[frame.RETURN_MASS.format(sp)][0] = returned / DAY
            for dest, x in to.items():
                v[frame.RETURN_MASS_TO.format(dest, sp)][0] = x / DAY
            v[frame.UNRETURNED_MASS.format(sp)][0] = max(w * c_in - returned, 0.0) / DAY

    def finalize(self):
        pass


# ---------------------------------------------------------------------------------------------------------------------
# County head counts (the Census of Agriculture's inventory items) as a herd, and Lovelace's estimate for the same counts.
CENSUS_ITEMS = ("milk_cows", "beef_cows", "cattle_on_feed", "other_cattle", "hogs", "layers", "pullets", "broilers",
                "turkeys", "horses", "mules", "sheep", "goats")


def census_herd(counts):
    """A herd by kind from the Census of Agriculture's county inventory, {item: head} with items from CENSUS_ITEMS, for
    a county's or a HUC-12's pasture herds [A: the mapping]:
        milk_cows      -> dairy_milking (MILKING_SHARE, a 305-day lactation) and dairy_dry
        beef_cows      -> beef_cow
        cattle_on_feed -> beef_feeder
        other_cattle   -> cattle_other (cattle excluding cows, less those on feed)
        hogs; layers and pullets -> layers; broilers; turkeys; horses and mules -> horses; sheep; goats
    Items not given, withheld (NaN) or zero are left out. Returns {kind: head}."""
    unknown = set(counts) - set(CENSUS_ITEMS)
    if unknown:
        raise ValueError(f"Census items are {CENSUS_ITEMS}, not {sorted(unknown)}")
    c = {k: float(x) for k, x in counts.items() if x is not None and float(x) == float(x)}
    out = {}

    def add(kind, x):
        if x > 0:
            out[kind] = out.get(kind, 0.0) + x
    add("dairy_milking", MILKING_SHARE * c.get("milk_cows", 0.0))
    add("dairy_dry", (1.0 - MILKING_SHARE) * c.get("milk_cows", 0.0))
    add("beef_cow", c.get("beef_cows", 0.0))
    add("beef_feeder", c.get("cattle_on_feed", 0.0))
    add("cattle_other", c.get("other_cattle", 0.0))
    for item, kind in (("hogs", "hogs"), ("layers", "layers"), ("pullets", "layers"), ("broilers", "broilers"),
                       ("turkeys", "turkeys"), ("horses", "horses"), ("mules", "horses"), ("sheep", "sheep"), ("goats", "goats")):
        add(kind, c.get(item, 0.0))
    return out


LOVELACE_OF = {"milk_cows": "dairy", "beef_cows": "beef_and_other_cattle", "cattle_on_feed": "beef_and_other_cattle",
               "other_cattle": "beef_and_other_cattle", "hogs": "hogs", "layers": "layers", "pullets": "layers",
               "broilers": "broilers", "turkeys": "turkeys", "sheep": "sheep", "goats": "goats", "horses": "horses",
               "mules": "horses"}


def lovelace_gpd(counts, which=2):
    """Lovelace (2009)'s estimate for the same Census counts, gallons a day: each item's head times Table 1's
    coefficient (which: 0 minimum, 1 25th percentile, 2 median, 3 75th, 4 maximum). Milk cows are dairy; beef cows,
    cattle on feed and other cattle are beef and other cattle; pullets are layers; mules go with horses."""
    return sum(float(x) * LOVELACE[LOVELACE_OF[k]][which] for k, x in counts.items()
               if k in LOVELACE_OF and x is not None and float(x) == float(x))
