"""The declared water user (design 0028, section 4.1; 0010's "later, the declared user"; Basin Ledger's ideas note, item 6):
the frame with a declared demand. A user that has only a record or a permit, with no ratio or process behind it: a
groundwater cleanup pumping at a permitted rate, a ski area's snowmaking, a reported system whose model isn't built.
It is the one way studies bring in reported users (decision 4, Andrew, Dec 6); ReportedUser stays in Basin Ledger for
its own tests. A bottler (an extractor) is a declared user whose consumption is product.

Configuration (a YAML or TOML file, or the same keys as a dict passed to initialize; paths are relative to the file):
    start_date: 2010-10-01         the date at time 0 (required: records and shapes are dated)
    mode: replay | constrained | free     (default replay with a record, free without)
    record: series.csv             the user's record (frame.read_record): daily, monthly or annual volumes, a CSV, a dict
                                   or a DataFrame from waterledger_data.records; a ReportedUser series is read as it is
    record_provenance: reported    the record's label (default: its rows' `source`, else reported)
    record_granularity: month      only for a CSV whose monthly dates are written YYYY-MM-01
    missing: zero | free           replay: a day or period the record lacks withdraws nothing (default, as ReportedUser and
                                   the lagoon's replay), or runs free on the declared demand and is flagged
  The declared demand (free; constrained's shape; replay's shape for a monthly or annual record):
    rate_m3_day: 500 | rate_mgd: 0.13 | rate_gpm: 400        a steady rate, or
    permit_m3_year: 1.8e5 | permit_mg_year: 48               a permitted volume over each year
    demand_provenance: declared    the rate's label (default declared, permit for a permitted volume)
    monthly_shape: [12 numbers]    multipliers by month, scaled so each year's total stays the rate times its days
    calendar: {weekday: [7], holiday: 0.5, seasons: [[06-01, 08-31, 1.0]], off_season: 0, campaigns: [...]}   calendar.Calendar
    active_from: 2009-01-01, active_to: 2017-06-30   the user's dates (a cleanup that ends); outside them it takes nothing
  Where the water goes (fractions of the water used; consumption plus the returns is 1):
    consumption_fraction: 0.1      (default 1 less the returns)
    returns: {sewer: 0.9}          by destination (sewer, stream, ground, land); a record's return goes to them in proportion.
                                   Without destinations a record's or a declared return is the plain return role
    return_fraction: 0.9           a return with no destination (instead of returns)
    product_fraction: 0.97         the part of consumption leaving in product (a bottler; default 0)
    split_provenance: declared     the fractions' label
    outdoor_share: 0.2             the share of demand outdoors, which the restriction fraction cuts (default 0: no input)
  A limit and storage:
    shortage: run_short | draw_storage    how a limit's cut is met: the user runs short (default) or draws its storage
    storage: {capacity_m3: 5000, initial_m3: 5000, refill_m3_day: 2000}   with draw_storage: a tank or pond, full at the
                                   start unless initial_m3 says otherwise, refilled within the limit up to refill_m3_day
    receives_inflow: true          water received from another system (a town's sewer), taken in whole and used before
                                   any withdrawal; inflow_m3_day the flow unless set each step (default 0)
  Optional, each left out when unknown (no output for it):
    constituents: {chloride: {return_mg_l: 120}, nitrate: {return_mg_l: {ground: 30, stream: 8}, provenance: permit},
                   dissolved_solids: {}}    a species with a return concentration (one, or one per destination) has its
                                   returns at it and the difference from its intake as the mass it adds; one without is
                                   carried at its intake's (and inflow's) concentration, the rest left unreturned
    return_temperature_c: 14       the returns' temperature
    power: {mw: 0.3} | {kwh_per_m3: 0.5} | {lift_m: 60, efficiency: 0.65}   electricity: steady, per m3 withdrawn, or
                                   pumping at a fixed lift [A] (users.energy)
    fuel_mw: 0.1                   fuel burned on site
    provenance: {power: declared, return_temperature: permit, fuel: declared}
    time_step: 86400               seconds (default daily; a shorter step takes each day's rate all day)
    end_time: seconds              default: through the record's last period, else one year

Variables (one scalar grid point, float64; only those the configuration declares):
    input   water_user_water__withdrawal_volume_flux_limit     m3 s-1   the most withdrawal this step; infinity is none
    input   water_user_intake_water_<sp>__mass_concentration   kg m-3   per declared species
    input   water_user_outdoor_water__restriction_fraction     1        with outdoor_share: the share of outdoor use cut
    input   water_user_water__delivered_volume_flux            m3 s-1   with storage: last step's delivered withdrawal (B4)
    input   water_user_inflow_water__volume_flux (+ _<sp>__mass_concentration)   with receives_inflow; NaN is inflow_m3_day
    output  water_user_water__withdrawal_volume_flux, __gain_ (0), __consumption_, __return_      the roles
    output  water_user_water__<dest>_return_volume_flux        per declared destination
    output  water_user_water__unmet_demand_volume_flux         what the limit cut and storage didn't meet
    output  water_user_water__product_volume_flux              with product_fraction (or a record's product)
    output  water_user_water__inflow_volume_flux               with receives_inflow
    output  water_user_water__volume, __volume_change_rate, water_user_water__undelivered_volume   with storage
    output  water_user_water__record_factor                    constrained: the record over the declared demand, by period
    output  water_user__record_missing_flag                    replay and constrained: 1 on a step run free (a gap)
    output  water_user_return_water__temperature, water_user__electric_power, water_user__fuel_power   where declared
    output  water_user_return_water_<sp>__mass_flux, water_user_<dest>_return_water_<sp>__mass_flux,
            water_user_unreturned_water_<sp>__mass_flux, water_user_added_water_<sp>__mass_flux,
            water_user_stored_water_<sp>__mass (with storage)                                  per declared species

Every step: withdrawal + inflow = consumption + return + volume change rate, the destinations sum to the return, and each
species' intake and inflow mass plus what it adds = returned + unreturned + its stored mass's change.

`replay` reports its record exactly: a daily record's day volume over 86400 s, as ReportedUser does, and under a limit
every part scaled by the limit over the withdrawal (ReportedUser's arithmetic, so a swapped study's ledger is unchanged to
the bit). A monthly or annual record is spread over the declared demand's days (evenly without one). `constrained` takes
the declared demand times the record's total over the demand's for the step's period (frame.constrained_factors); with
no record for a period it runs free and says so. `free` is the declared demand alone.
"""
from __future__ import annotations

import datetime as dt
import math
import os
import re
from pathlib import Path

import numpy as np

from waterledger_models.datacenter.bmi import read_config
from waterledger_models.users import energy, frame
from waterledger_models.users.bmi import UserBmi
from waterledger_models.users.calendar import Calendar, monthly_factors

DAY = frame.DAY
KEYS = {
    "start_date", "mode", "record", "record_provenance", "record_granularity", "missing",
    "rate_m3_day", "rate_mgd", "rate_gpm", "permit_m3_year", "permit_mg_year", "demand_provenance", "monthly_shape", "calendar",
    "active_from", "active_to", "consumption_fraction", "returns", "return_fraction", "product_fraction", "split_provenance",
    "outdoor_share", "shortage", "storage", "receives_inflow", "inflow_m3_day", "constituents", "return_temperature_c", "power",
    "fuel_mw", "provenance", "time_step", "end_time",
}
SPECIES = r"[a-z][a-z0-9_]*[a-z0-9]"


class DeclaredUserBmi(UserBmi):
    """BMI 2.0 component for a water user defined by what is declared about it: a rate, a permit or a record (design 0028, 4.1)."""

    _name = "Declared water user"
    _STATE = ("_tank", "_last_withdrawal")

    def __init__(self):
        super().__init__()
        self._tank = None              # {"volume": m3, "mass": {species: kg}} with storage, else None
        self._last_withdrawal = 0.0    # m3 withdrawn last step, for delivered water given back

    # ---------------------------------------------------------------------------------------------------------------
    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        base = Path(config_file).parent if isinstance(config_file, (str, os.PathLike)) else Path(".")
        unknown = set(cfg) - KEYS
        if unknown:
            raise ValueError(f"unknown settings for a declared user: {sorted(unknown)}")
        if "start_date" not in cfg:
            raise ValueError("a declared user needs start_date: its record and shapes are dated")
        self._start = dt.date.fromisoformat(str(cfg["start_date"])[:10])
        given_prov = dict(cfg.get("provenance") or {})
        if set(given_prov) - {"power", "return_temperature", "fuel"}:
            raise ValueError("provenance takes power, return_temperature and fuel")

        # the record
        rec = cfg.get("record")
        if isinstance(rec, (str, os.PathLike)):
            rec = Path(rec) if Path(rec).is_absolute() else base / rec
        self._record = None if rec is None else frame.read_record(rec, cfg.get("record_provenance"), cfg.get("record_granularity"))
        self._mode = frame.check_mode(cfg.get("mode", "replay" if self._record is not None else "free"))
        if self._mode != "free" and self._record is None:
            raise ValueError(f"mode {self._mode} needs a record")
        self._missing = str(cfg.get("missing", "zero"))
        if self._missing not in ("zero", "free"):
            raise ValueError("missing is zero or free")

        # the declared demand
        rates = [k for k in ("rate_m3_day", "rate_mgd", "rate_gpm", "permit_m3_year", "permit_mg_year") if k in cfg]
        if len(rates) > 1:
            raise ValueError(f"declare one demand, not {rates}")
        self._rate = None              # m3 a day, or None
        self._permit = None            # m3 a year, or None
        if rates:
            k, x = rates[0], float(cfg[rates[0]])
            if not x >= 0:
                raise ValueError(f"{k} can't be negative")
            if k == "rate_m3_day":
                self._rate = x
            elif k == "rate_mgd":
                self._rate = x * frame.MGD_M3_DAY
            elif k == "rate_gpm":
                self._rate = x * frame.GAL_M3 * 1440.0
            elif k == "permit_m3_year":
                self._permit = x
            else:
                self._permit = x * 1e6 * frame.GAL_M3
        self._declared = bool(rates)
        if self._mode in ("free", "constrained") and not self._declared:
            raise ValueError(f"mode {self._mode} needs a declared demand (a rate or a permitted volume)")
        if self._mode == "replay" and self._missing == "free" and not self._declared:
            raise ValueError("missing: free needs a declared demand to run on")
        demand_prov = frame.check_provenance(cfg.get("demand_provenance", "permit" if self._permit is not None else "declared"))
        self._shape = None if cfg.get("monthly_shape") is None else [float(x) for x in cfg["monthly_shape"]]
        if self._shape is not None:
            monthly_factors(self._shape, 2001)                       # checks it
        self._calendar = Calendar.from_config(cfg.get("calendar"))
        self._active = tuple(None if cfg.get(k) is None else dt.date.fromisoformat(str(cfg[k])[:10]) for k in ("active_from", "active_to"))

        # where the water goes
        if "returns" in cfg and "return_fraction" in cfg:
            raise ValueError("give returns by destination or return_fraction, not both")
        returns = dict(cfg.get("returns") or {})
        if "return_fraction" in cfg:
            returns = {None: float(cfg["return_fraction"])}
        rec_split = self._record is not None and any("consumption" in p and "return" in p for p in self._record.values.values())
        if rec_split and not all("consumption" in p and "return" in p for p in self._record.values.values()):
            raise ValueError("a record gives consumption and return on every period or on none")
        consumption = cfg.get("consumption_fraction")
        if consumption is None and not returns:
            if not (self._mode == "replay" and rec_split):
                raise ValueError("declare where the water goes: consumption_fraction, returns or return_fraction "
                                 "(a replayed record that gives consumption and return needs none)")
            consumption, returns = 0.0, {None: 1.0}        # the record's own split; its return a plain return
        elif not returns and float(consumption) < 1:
            returns = {None: 1.0 - float(consumption)}
        c, returns, p = frame.check_split(consumption, returns, cfg.get("product_fraction", 0.0))
        if None in returns and len(returns) > 1:
            raise ValueError("a return without a destination can't be mixed with returns by destination")
        self._consumption_fraction, self._returns, self._product_fraction = c, returns, p
        self._rec_split = rec_split and self._mode == "replay"
        rsum = sum(returns.values())
        self._rec_return_share = {d: (x / rsum if rsum > 0 else 1.0 / len(returns)) for d, x in returns.items()} if returns else {None: 1.0}
        split_prov = frame.check_provenance(cfg.get("split_provenance", "declared"))

        self._outdoor = float(cfg.get("outdoor_share", 0.0))
        if not 0 <= self._outdoor <= 1:
            raise ValueError("outdoor_share is 0 to 1")
        self._shortage = str(cfg.get("shortage", "run_short"))
        if self._shortage not in ("run_short", "draw_storage"):
            raise ValueError("shortage is run_short or draw_storage")
        st = cfg.get("storage")
        if (st is not None) != (self._shortage == "draw_storage"):
            raise ValueError("storage goes with shortage: draw_storage, and draw_storage needs storage")
        self._storage = None
        if st is not None:
            unknown = set(st) - {"capacity_m3", "initial_m3", "refill_m3_day"}
            if unknown or "capacity_m3" not in st:
                raise ValueError("storage is {capacity_m3, initial_m3, refill_m3_day}")
            cap = float(st["capacity_m3"])
            v0 = float(st.get("initial_m3", cap))
            refill = float(st.get("refill_m3_day", math.inf))
            if not (cap > 0 and 0 <= v0 <= cap and refill >= 0):
                raise ValueError("storage needs capacity_m3 > 0, initial_m3 from 0 to it, refill_m3_day >= 0")
            self._storage = {"capacity": cap, "initial": v0, "refill": refill}
        self._inflow = bool(cfg.get("receives_inflow", False))
        self._inflow_m3_day = float(cfg.get("inflow_m3_day", 0.0))
        if not self._inflow_m3_day >= 0:
            raise ValueError("inflow_m3_day can't be negative")
        if "inflow_m3_day" in cfg and not self._inflow:
            raise ValueError("inflow_m3_day goes with receives_inflow")
        if self._inflow and self._rec_split:
            raise ValueError("a user that receives inflow splits its water by declared fractions, not a record's")

        # constituents, temperature, power, fuel
        self._species = {}
        for sp, spec in (cfg.get("constituents") or {}).items():
            if not re.fullmatch(SPECIES, str(sp)):
                raise ValueError(f"a constituent's name is lowercase letters, digits and _, not {sp!r}")
            spec = dict(spec or {})
            if set(spec) - {"return_mg_l", "provenance"}:
                raise ValueError(f"{sp}: a constituent takes return_mg_l and provenance")
            conc = spec.get("return_mg_l")
            if conc is not None:
                conc = {d: float(conc) for d in self._returns} if not isinstance(conc, dict) else {d: float(x) for d, x in conc.items()}
                if set(conc) != set(self._returns) or any(not x >= 0 for x in conc.values()):
                    raise ValueError(f"{sp}: return_mg_l is one concentration, or one for each return destination {sorted(map(str, self._returns))}")
                conc = {d: x * 1e-3 for d, x in conc.items()}          # mg/L = g m-3 -> kg m-3
            self._species[str(sp)] = {"conc": conc, "provenance": frame.check_provenance(spec.get("provenance", "declared" if conc is not None else "model"))}
        t = cfg.get("return_temperature_c")
        self._return_t = None if t is None else float(t)
        pw = cfg.get("power")
        self._power = None
        if pw is not None:
            pw = dict(pw)
            kinds = [k for k in ("mw", "kwh_per_m3", "lift_m") if k in pw]
            if len(kinds) != 1 or set(pw) - {"mw", "kwh_per_m3", "lift_m", "efficiency"} or ("efficiency" in pw and kinds[0] != "lift_m"):
                raise ValueError("power is {mw}, {kwh_per_m3} or {lift_m, efficiency}")
            self._power = {k: float(v) for k, v in pw.items()}
            if self._power[kinds[0]] < 0:
                raise ValueError("power can't be negative")
            if "lift_m" in self._power:
                energy.pumping_power_mw(0.0, self._power["lift_m"], self._power.get("efficiency", energy.EFFICIENCY))
        f = cfg.get("fuel_mw")
        self._fuel = None if f is None else float(f)

        # time
        self._dt = float(cfg.get("time_step", DAY))
        if not (self._dt > 0 and DAY % self._dt == 0):
            raise ValueError("time_step divides a day")
        if "end_time" in cfg:
            self._end = float(cfg["end_time"])
        elif self._record is not None and self._record.values:
            last = frame.period_days(self._record.last)[-1]
            self._end = max((last - self._start).days + 1, 0) * DAY
        else:
            self._end = 365 * DAY
        self._time = 0.0

        # the variables
        dests = [d for d in self._returns if d is not None]
        has_product = self._product_fraction > 0 or (self._record is not None and any("product" in p for p in self._record.values.values()))
        record_prov = self._record.provenance if self._record is not None else demand_prov
        w_prov = demand_prov if self._mode == "free" else record_prov
        s_prov = record_prov if self._rec_split else split_prov
        ins = {frame.LIMIT: "m3 s-1"}
        outs = {frame.WITHDRAWAL: "m3 s-1", frame.GAIN: "m3 s-1", frame.CONSUMPTION: "m3 s-1", frame.RETURN: "m3 s-1"}
        prov = {frame.WITHDRAWAL: w_prov, frame.GAIN: "declared", frame.CONSUMPTION: s_prov, frame.RETURN: s_prov}
        for d in dests:
            outs[frame.RETURN_TO.format(d)] = "m3 s-1"
            prov[frame.RETURN_TO.format(d)] = split_prov
        outs[frame.UNMET] = "m3 s-1"
        prov[frame.UNMET] = "model"
        if has_product:
            outs[frame.PRODUCT] = "m3 s-1"
            prov[frame.PRODUCT] = s_prov
        if self._inflow:
            ins[frame.INFLOW_IN] = "m3 s-1"
            outs[frame.INFLOW] = "m3 s-1"
            prov[frame.INFLOW] = "input"
        if self._outdoor > 0:
            ins[frame.RESTRICTION] = "1"
        if self._storage is not None:
            ins[frame.DELIVERED] = "m3 s-1"
            outs.update({frame.STORAGE: "m3", frame.STORAGE_CHANGE: "m3 s-1", frame.UNDELIVERED: "m3"})
            prov.update({frame.STORAGE: "model", frame.STORAGE_CHANGE: "model", frame.UNDELIVERED: "input"})
        if self._mode == "constrained":
            outs[frame.RECORD_FACTOR] = "1"
            prov[frame.RECORD_FACTOR] = "model"
        if self._mode != "free":
            outs[frame.FREE_FLAG] = "1"
            prov[frame.FREE_FLAG] = "model"
        if self._return_t is not None:
            outs[frame.RETURN_T] = "degC"
            prov[frame.RETURN_T] = frame.check_provenance(given_prov.get("return_temperature", "declared"))
        if self._power is not None:
            outs[frame.POWER] = "MW"
            prov[frame.POWER] = frame.check_provenance(given_prov.get("power", "declared"))
        if self._fuel is not None:
            outs[frame.FUEL] = "MW"
            prov[frame.FUEL] = frame.check_provenance(given_prov.get("fuel", "declared"))
        for sp, s in self._species.items():
            ins[frame.INTAKE.format(sp)] = "kg m-3"
            if self._inflow:
                ins[frame.INFLOW_CONC.format(sp)] = "kg m-3"
            names = [frame.RETURN_MASS.format(sp)] + [frame.RETURN_MASS_TO.format(d, sp) for d in dests] + [frame.UNRETURNED_MASS.format(sp)]
            if s["conc"] is not None:
                names.append(frame.ADDED_MASS.format(sp))
            for n in names:
                outs[n] = "kg s-1"
                prov[n] = s["provenance"]
            if self._storage is not None:
                outs[frame.STORED_MASS.format(sp)] = "kg"
                prov[frame.STORED_MASS.format(sp)] = "model"
        self._declare(ins, outs, prov)
        self._values[frame.LIMIT][0] = np.inf
        if self._inflow:
            self._values[frame.INFLOW_IN][0] = np.nan
        if self._storage is not None:
            self._values[frame.DELIVERED][0] = np.nan
            self._tank = {"volume": self._storage["initial"], "mass": {sp: 0.0 for sp in self._species}}
            self._values[frame.STORAGE][0] = self._storage["initial"]
        else:
            self._tank = None
        self._last_withdrawal = 0.0

    # ---------------------------------------------------------------------------------------------------------------
    def _active_on(self, date):
        a, b = self._active
        return (a is None or date >= a) and (b is None or date <= b)

    def _free(self, date):
        """The declared demand on a date, m3 a day."""
        if not self._declared or not self._active_on(date):
            return 0.0
        days = 366 if date.year % 4 == 0 and (date.year % 100 != 0 or date.year % 400 == 0) else 365
        x = self._rate if self._rate is not None else self._permit / days
        if self._shape is not None:
            f = self._cache.setdefault("months", {})
            m = f.get(date.year)
            if m is None:
                m = f[date.year] = monthly_factors(self._shape, date.year)
            x = x * m[date.month - 1]
        if not self._calendar.is_flat():
            x = x * self._calendar.factor(date)
        return x

    def _period_total(self, key):
        tot = self._cache.setdefault("totals", {})
        t = tot.get(key)
        if t is None:
            t = tot[key] = sum(self._free(d) for d in frame.period_days(key))
        return t

    def _declared_split(self, use):
        c, r, p = frame.split(use, self._returns, self._product_fraction)
        return {"consumption": c, "returns": r, "product": p}

    def _day(self, date):
        """The day's water as the mode gives it (m3 a day): {withdrawal, consumption, returns {dest: m3}, product, factor, free}."""
        cache = self._cache.setdefault("days", {})
        out = cache.get(date)
        if out is not None:
            return out
        factor, free = math.nan, 0.0
        parts = None
        if self._mode == "free":
            w = self._free(date)
        else:
            key = self._record.key(date)
            p = self._record.get(key)
            if self._mode == "replay":
                if p is None:
                    if self._missing == "zero":
                        w = 0.0
                        parts = {"withdrawal": 0.0, "consumption": 0.0, "returns": {d: 0.0 for d in self._returns}, "product": 0.0}
                    else:
                        w, free = self._free(date), 1.0
                elif self._record.granularity == "day":
                    w, parts = p["withdrawal"], self._recorded(p, 1.0, None)
                else:
                    days = frame.period_days(key)
                    weights = [self._free(d) for d in days] if self._declared else [1.0] * len(days)
                    s = float(sum(weights))
                    i = (date - days[0]).days
                    wi, n = (weights[i], s) if s > 0 else (1.0, float(len(days)))
                    w = p["withdrawal"] * wi / n
                    parts = self._recorded(p, wi, n)
            else:                                                       # constrained
                m = self._period_total(key)
                if p is None or not m > 0:
                    w, free = self._free(date), 1.0
                    factor = 1.0
                else:
                    factor = p["withdrawal"] / m
                    w = self._free(date) * factor
        if parts is None:
            parts = {"withdrawal": w, **self._declared_split(w)}
        out = cache[date] = {**parts, "factor": factor, "free": free}
        return out

    def _recorded(self, p, wi, n):
        """A record period's parts for one day: as recorded (a daily record's values exactly), spread by wi / n otherwise."""
        def day(x):
            return x if n is None else x * wi / n
        w = day(p["withdrawal"])
        if not self._rec_split:
            return {"withdrawal": w, **self._declared_split(w)}
        c, r = day(p["consumption"]), day(p["return"])
        declared = [d for d in self._returns if d is not None]
        if declared and all(f"{d}_return" in p for d in declared):
            dests = {d: day(p[f"{d}_return"]) for d in declared}           # the record's own destinations
        elif declared:
            dests = {d: r * self._rec_return_share[d] for d in declared}    # the record's return, to the declared destinations
        else:
            dests = {None: r}
        prod = day(p["product"]) if "product" in p else c * (self._product_fraction / self._consumption_fraction if self._consumption_fraction > 0 else 0.0)
        return {"withdrawal": w, "consumption": c, "returns": dests, "product": prod, "return_total": r}

    # ---------------------------------------------------------------------------------------------------------------
    def _compute(self):
        v = self._values
        step = self._dt / DAY                                          # the step as a share of a day
        date = self._start + dt.timedelta(days=int(math.floor(self._time / DAY + 1e-9)))
        d = self._day(date)
        w_want = d["withdrawal"]
        c, rets, prod = d["consumption"], dict(d["returns"]), d["product"]
        r_total = d.get("return_total")
        # a restriction stage cuts the outdoor share of the day's water, every part alike
        if self._outdoor > 0:
            k = 1.0 - self._outdoor * min(max(float(v[frame.RESTRICTION][0]), 0.0), 1.0)
            if k != 1.0:
                w_want, c, prod = w_want * k, c * k, prod * k
                rets = {x: y * k for x, y in rets.items()}
                r_total = None if r_total is None else r_total * k
        # inflow: taken in whole, used first; the declared demand or record is what is withdrawn beside it
        q = 0.0
        if self._inflow:
            q = float(v[frame.INFLOW_IN][0])
            q = self._inflow_m3_day if math.isnan(q) else max(q, 0.0) * DAY
        # delivered water given back: last step's undelivered withdrawal comes off storage now (B4) [A]
        undelivered = 0.0
        tank = None if self._tank is None else {"volume": self._tank["volume"], "mass": dict(self._tank["mass"])}
        if tank is not None:
            if frame.DELIVERED in self._set and not math.isnan(float(v[frame.DELIVERED][0])):
                undelivered = max(self._last_withdrawal - max(float(v[frame.DELIVERED][0]), 0.0) * self._dt, 0.0)
                take = min(undelivered, tank["volume"])
                if take > 0:
                    share = take / tank["volume"]
                    tank["mass"] = {sp: m * (1.0 - share) for sp, m in tank["mass"].items()}
                    tank["volume"] -= take
        v_start = None if tank is None else tank["volume"]
        # the limit (ReportedUser's arithmetic: every part times cap over the withdrawal)
        cap = max(float(v[frame.LIMIT][0]), 0.0) * DAY
        w = w_want
        unmet = 0.0
        if w_want > cap:
            met = cap
            drawn = 0.0
            if tank is not None:                                       # draw storage for what the limit cut
                drawn = min((w_want - cap) * step, tank["volume"]) / step
                met = cap + drawn
            c, prod = c * met / w_want, prod * met / w_want
            rets = {x: y * met / w_want for x, y in rets.items()}
            r_total = None if r_total is None else r_total * met / w_want
            unmet = w_want - met
            w = cap
            refill = 0.0
        else:
            drawn = 0.0
            refill = 0.0
            if tank is not None and tank["volume"] < self._storage["capacity"]:
                refill = min(self._storage["refill"], (self._storage["capacity"] - tank["volume"]) / step, cap - w_want)
                refill = max(refill, 0.0)
                w = w_want + refill
        # inflow is used beside the withdrawal, split by the declared fractions
        if q > 0:
            qc, qr, qp = frame.split(q, self._returns, self._product_fraction)
            c, prod = c + qc, prod + qp
            rets = {x: rets.get(x, 0.0) + qr.get(x, 0.0) for x in set(rets) | set(qr)}
            r_total = None
        r_sum = r_total if r_total is not None else sum(rets.values())
        # storage
        if tank is not None:
            c_t = {sp: (m / tank["volume"] if tank["volume"] > 0 else 0.0) for sp, m in tank["mass"].items()}
            tank["volume"] = min(max(tank["volume"] + (refill - drawn) * step, 0.0), self._storage["capacity"])
        # mass (m3 a day x kg m-3 = kg a day)
        use_total = c + r_sum
        masses = {}
        for sp, s in self._species.items():
            c_in = float(v[frame.INTAKE.format(sp)][0])
            c_q = float(v[frame.INFLOW_CONC.format(sp)][0]) if self._inflow else 0.0
            into_use = (w - refill) * c_in + q * c_q + (drawn * c_t[sp] if tank is not None else 0.0)
            if s["conc"] is not None:
                to = {x: rets[x] * s["conc"][x] for x in rets}
                returned = sum(to.values())
                unreturned, added = 0.0, returned - into_use
            else:
                cu = into_use / use_total if use_total > 0 else 0.0
                to = {x: rets[x] * cu for x in rets}
                returned = sum(to.values())
                unreturned, added = into_use - returned, 0.0
            if tank is not None:
                tank["mass"][sp] = max(tank["mass"][sp] + (refill * c_in - drawn * c_t[sp]) * step, 0.0)
            masses[sp] = (to, returned, unreturned, added)
        # outputs: the day's volumes over 86400 s (a daily record's values exactly)
        v[frame.WITHDRAWAL][0] = w / DAY
        v[frame.GAIN][0] = 0.0
        v[frame.CONSUMPTION][0] = c / DAY
        v[frame.RETURN][0] = r_sum / DAY
        for x, y in rets.items():
            if x is not None:
                v[frame.RETURN_TO.format(x)][0] = y / DAY
        v[frame.UNMET][0] = unmet / DAY
        if frame.PRODUCT in v:
            v[frame.PRODUCT][0] = prod / DAY
        if self._inflow:
            v[frame.INFLOW][0] = q / DAY
        if tank is not None:
            v[frame.STORAGE][0] = tank["volume"]
            v[frame.STORAGE_CHANGE][0] = (tank["volume"] - v_start) / self._dt
            v[frame.UNDELIVERED][0] = undelivered
            for sp in self._species:
                v[frame.STORED_MASS.format(sp)][0] = tank["mass"][sp]
        if self._mode == "constrained":
            v[frame.RECORD_FACTOR][0] = d["factor"]
        if self._mode != "free":
            v[frame.FREE_FLAG][0] = d["free"]
        if self._return_t is not None:
            v[frame.RETURN_T][0] = self._return_t
        if self._power is not None:
            pw = self._power
            if "mw" in pw:
                v[frame.POWER][0] = pw["mw"] if self._active_on(date) else 0.0
            elif "kwh_per_m3" in pw:
                v[frame.POWER][0] = energy.intensity_power_mw(w / DAY, pw["kwh_per_m3"])
            else:
                v[frame.POWER][0] = energy.pumping_power_mw(w / DAY, pw["lift_m"], pw.get("efficiency", energy.EFFICIENCY))
        if self._fuel is not None:
            v[frame.FUEL][0] = self._fuel if self._active_on(date) else 0.0
        for sp, (to, returned, unreturned, added) in masses.items():
            v[frame.RETURN_MASS.format(sp)][0] = returned / DAY
            for x, y in to.items():
                if x is not None:
                    v[frame.RETURN_MASS_TO.format(x, sp)][0] = y / DAY
            v[frame.UNRETURNED_MASS.format(sp)][0] = unreturned / DAY
            if self._species[sp]["conc"] is not None:
                v[frame.ADDED_MASS.format(sp)][0] = added / DAY
        if tank is not None:
            self._tank = tank
        self._last_withdrawal = w * step

    def finalize(self):
        pass
