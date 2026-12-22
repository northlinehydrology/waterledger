"""Homes on their own wells and septic (design 0028, section 4.3): `HomeWellsBmi`, one component per group of homes (a
HUC-12), each household well an array entry with its own state (Andrew, Dec 6: residential at the industrial users'
fidelity; section 6: every well, without a component per well).

The demand is a home's water from `residential` (simple first: people x a flat indoor use, plus the summer extra from
`outdoor`), the same as a town's homes. The wells are `wells`: each day the framework sets each well's head (B7) and,
when the run carries them, its water's concentrations; a dry well stops drawing, and its household's septic return
stops with it, until the head recovers [A]. So the group's pumping falls by its dry wells' share: the household's answer
to the aquifer. Indoor water returns to the ground through septic (less the small part consumed indoors), with the
people's nitrogen (less the drainfield's attenuation) and chloride; outdoor water is a land return or consumed
(decision 8); pool water is consumed [A].

Homes have no record: the component runs `free` in every run (section 4.3; USGS's county self-supply is itself a
coefficient times population, so it is the check). Everything about a place comes from the configuration (its people,
homes and wells); the defaults are literature priors (residential, outdoor, wells) or [A].

Configuration (a YAML or TOML file, or the same keys as a dict):
    start_date: 2010-01-01           the date at time 0 (required)
    group: "040500010203"            a label (the HUC-12), for the metadata
    people: 2400 | {2010: 2300, 2020: 2500}     people on their own wells (Census outside public water service, by year)
    households: 950 | {...}          default people over residential.persons_per_household
    wells: wells.csv | {pump_elevation_m: [...], weight: [...]}   one entry per household well (wells.read_wells): the
                                     recorded wells, and the wells placed for homes without a record [A]; the group's homes
                                     are spread over them by weight. Optional `id`. Every array (inputs, outputs,
                                     well_summary, grid 1) is in this list's order, well_ids() gives it; a framework's
                                     points file (Basin Ledger's B7) lists each well's cell in the same order
    residential: {...}               residential.Homes's settings
    outdoor_to: land | consumed      lawns and the rest as a land return (default, decision 8) or consumed
    margin_m: 3.0, recover_m: 0.0    a well is short below the margin, and a dry one draws again `recover_m` above its pump [A]
    constituents: {nitrate: {load: nitrogen, standard_mg_l: 10}, chloride: {}}   species in the wells' water (an array
                                     input) and the residential loads; standard_mg_l (default by name: wells.STANDARDS)
    power: {lift_m: 40, efficiency: 0.5} | {pressure_psi: 50, efficiency: 0.5}   each home's pump: a fixed lift, or
                                     each well's lift from its head to its land surface plus the pressure tank's
                                     setting (needs land_surface_m) [A]
    latitude, elevation_m, wind_height_m       for reference ET where the run doesn't give it
    end_time: seconds                default a year

Variables (scalars on grid 0; arrays of one value a well on grid 1, a set of points):
    input   the weather (outdoor.WEATHER_INPUTS); water_user_water__withdrawal_volume_flux_limit (the group's);
            water_user_outdoor_water__restriction_fraction
    input   water_user_well_water__head                           m       array: each well's cell head (B7); NaN unknown
    input   water_user_intake_water_<sp>__mass_concentration      kg m-3  array: each well's water, per species
    output  the roles: withdrawal, gain (0), consumption, return; ground (septic) and land returns
    output  water_user_<class>_water__volume_flux, class in indoor, outdoor, pool; and their unmet demand
    output  water_user_water__unmet_demand_volume_flux            the demand of homes whose well is dry, and a limit's cut
    output  water_user_wells__short_count, __dry_count, __over_standard_count     wells (the standards in metadata)
    output  water_user_well_water__withdrawal_volume_flux         array: each well's pumping, for placing on its cell [A: name]
    output  water_user_well_water__ground_return_volume_flux      array: each home's septic return [A: name]
    output  water_user_well_water__column_height                  array: each well's water column above its pump, m [A: name]
    output  water_user__electric_power                            with power
    output  per species: return mass and by destination, unreturned, added, transformed (nitrogen)
`well_summary()` gives each well's days short, dry and over a standard, and its smallest column, for the run so far.
Counts by area are public; a single well's record is never published with its place (section 4.3).

For Basin Ledger (B7, B1): the scalar withdrawal and ground (septic) return are exactly the sums of the wells' arrays;
get_state/set_state carry every well's state (dry, the day's column and short count, the heads and concentrations set,
the days short, dry and over, the smallest column) and the rain memory, to the bit, refused under other settings.
"""
from __future__ import annotations

import datetime as dt
import math
import os
from pathlib import Path

import numpy as np

from waterledger_models.datacenter.bmi import read_config
from waterledger_models.users import energy, frame, outdoor, wells
from waterledger_models.users.bmi import UserBmi
from waterledger_models.users.residential import Homes, RainMemory, load_of
from waterledger_models.users.supply_system import CLASS_FLOW, CLASS_UNMET, by_year

DAY = frame.DAY
CLASSES = ("indoor", "outdoor", "pool")
WELL_Q = "water_user_well_water__withdrawal_volume_flux"              # m3 s-1, array [A: name]
WELL_GROUND = "water_user_well_water__ground_return_volume_flux"      # m3 s-1, array [A: name]
WELL_COLUMN = "water_user_well_water__column_height"                  # m, array [A: name]
ARRAY_GRID = 1

KEYS = {"start_date", "group", "people", "households", "wells", "residential", "outdoor_to", "margin_m", "recover_m",
        "constituents", "power", "latitude", "elevation_m", "wind_height_m", "end_time", "time_step", "mode"}


class HomeWellsBmi(UserBmi):
    """BMI 2.0 component for a group of homes on their own wells and septic, each well an array entry with its own state
    (design 0028, 4.3)."""

    _name = "Homes on their own wells"
    _STATE = ("_rain", "_dry", "_days_short", "_days_dry", "_days_over", "_min_column")

    def __init__(self):
        super().__init__()
        self._arrays = set()
        self._n = 1
        self._rain = []
        self._dry = np.zeros(0, dtype=bool)
        self._days_short = self._days_dry = self._days_over = np.zeros(0)
        self._min_column = np.zeros(0)

    # ---------------------------------------------------------------------------------------------------------------
    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        base = Path(config_file).parent if isinstance(config_file, (str, os.PathLike)) else Path(".")
        unknown = set(cfg) - KEYS
        if unknown:
            raise ValueError(f"unknown settings for homes on wells: {sorted(unknown)}")
        for k in ("start_date", "people", "wells"):
            if k not in cfg:
                raise ValueError(f"homes on wells need {k}")
        self._mode = frame.check_mode(cfg.get("mode", "free"), allowed=("free",))
        self._start = dt.date.fromisoformat(str(cfg["start_date"])[:10])
        self._dt = float(cfg.get("time_step", DAY))
        if self._dt != DAY:
            raise ValueError("homes on wells step daily")
        self._group = str(cfg.get("group", ""))
        self._homes = Homes.from_config(cfg.get("residential"))
        self._people = by_year(cfg["people"], "people")
        hh = cfg.get("households")
        pph = self._homes.persons_per_household
        self._households = by_year(hh, "households") if hh is not None else (lambda d: self._people(d) / pph)
        self._specs = {"people": cfg["people"], "households": hh}
        src = cfg["wells"]
        if isinstance(src, (str, os.PathLike)):
            src = Path(src) if Path(src).is_absolute() else base / src
        self._wells = wells.read_wells(src)
        self._well_ids = wells.well_ids(src)
        self._n = n = self._wells["pump_elevation_m"].size
        self._share = self._wells["weight"] / self._wells["weight"].sum()
        self._outdoor_to = str(cfg.get("outdoor_to", "land"))
        if self._outdoor_to not in ("land", "consumed"):
            raise ValueError("outdoor_to is land or consumed")
        self._margin = float(cfg.get("margin_m", wells.MARGIN_M))
        self._recover = float(cfg.get("recover_m", wells.RECOVER_M))
        if not (self._margin >= 0 and self._recover >= 0):
            raise ValueError("margin_m and recover_m can't be negative")
        self._species = {}
        for sp, spec in (cfg.get("constituents") or {}).items():
            spec = dict(spec or {})
            if set(spec) - {"load", "standard_mg_l"}:
                raise ValueError(f"{sp}: a constituent takes load and standard_mg_l")
            std = spec.get("standard_mg_l", wells.standard_of(str(sp)))
            self._species[str(sp)] = {"load": load_of(str(sp), spec.get("load")), "standard": None if std is None else float(std)}
        pw = cfg.get("power")
        self._power = None
        if pw is not None:
            pw = {k: float(v) for k, v in dict(pw).items()}
            kinds = [k for k in ("lift_m", "pressure_psi") if k in pw]
            if len(kinds) != 1 or set(pw) - {"lift_m", "pressure_psi", "efficiency"}:
                raise ValueError("power is {lift_m, efficiency} or {pressure_psi, efficiency}")
            if "pressure_psi" in pw and "land_surface_m" not in self._wells:
                raise ValueError("power from the head needs each well's land_surface_m")
            energy.pumping_power_mw(0.0, pw.get("lift_m", 0.0), pw.get("efficiency", energy.EFFICIENCY))
            self._power = pw
        self._lat = None if cfg.get("latitude") is None else float(cfg["latitude"])
        self._elev = float(cfg.get("elevation_m", 0.0))
        self._wind_h = float(cfg.get("wind_height_m", 10.0))
        self._end = float(cfg.get("end_time", 365 * DAY))
        self._time = 0.0

        ins = dict(outdoor.WEATHER_INPUTS)
        ins.update({frame.LIMIT: "m3 s-1", frame.RESTRICTION: "1", frame.WELL_HEAD: "m"})
        outs = {frame.WITHDRAWAL: "m3 s-1", frame.GAIN: "m3 s-1", frame.CONSUMPTION: "m3 s-1", frame.RETURN: "m3 s-1"}
        prov = {frame.WITHDRAWAL: "ratio", frame.GAIN: "declared", frame.CONSUMPTION: "model", frame.RETURN: "model"}
        self._dests = ["ground"] + (["land"] if self._outdoor_to == "land" else [])
        for d in self._dests:
            outs[frame.RETURN_TO.format(d)] = "m3 s-1"
            prov[frame.RETURN_TO.format(d)] = "model"
        for c in CLASSES:
            outs[CLASS_FLOW.format(c)] = "m3 s-1"
            outs[CLASS_UNMET.format(c)] = "m3 s-1"
            prov[CLASS_FLOW.format(c)] = "ratio" if c == "indoor" else "model"
            prov[CLASS_UNMET.format(c)] = "model"
        outs.update({frame.UNMET: "m3 s-1", frame.WELLS_SHORT: "1", frame.WELLS_DRY: "1", frame.WELLS_OVER: "1",
                     WELL_Q: "m3 s-1", WELL_GROUND: "m3 s-1", WELL_COLUMN: "m"})
        prov.update({frame.UNMET: "model", frame.WELLS_SHORT: "model", frame.WELLS_DRY: "model", frame.WELLS_OVER: "model",
                     WELL_Q: "model", WELL_GROUND: "model", WELL_COLUMN: "model"})
        if self._power is not None:
            outs[frame.POWER] = "MW"
            prov[frame.POWER] = "ratio"
        for sp, s in self._species.items():
            ins[frame.INTAKE.format(sp)] = "kg m-3"
            names = [frame.RETURN_MASS.format(sp)] + [frame.RETURN_MASS_TO.format(d, sp) for d in self._dests] + \
                [frame.UNRETURNED_MASS.format(sp)]
            if s["load"] is not None:
                names.append(frame.ADDED_MASS.format(sp))
            if s["load"] == "nitrogen":
                names.append(frame.TRANSFORMED_MASS.format(sp))
            for nm in names:
                outs[nm] = "kg s-1"
                prov[nm] = "ratio" if s["load"] is not None else "model"
        self._declare(ins, outs, prov)
        self._arrays = {frame.WELL_HEAD, WELL_Q, WELL_GROUND, WELL_COLUMN} | {frame.INTAKE.format(sp) for sp in self._species}
        for nm in self._arrays:
            self._values[nm] = np.zeros(n)
        for nm in outdoor.WEATHER_INPUTS:
            self._values[nm][0] = np.nan
        self._values[frame.WELL_HEAD][:] = np.nan
        self._values[frame.LIMIT][0] = np.inf
        self._rain = RainMemory.new(self._homes.rain_days)
        self._dry = np.zeros(n, dtype=bool)
        self._days_short, self._days_dry, self._days_over = np.zeros(n), np.zeros(n), np.zeros(n)
        self._min_column = np.full(n, np.inf)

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

    def _compute(self):
        v = self._values
        h = self._homes
        date = self._start + dt.timedelta(days=int(math.floor(self._time / DAY + 1e-9)))
        people, homes = self._people(date), self._households(date)
        w = self._weather_day()
        pcp = 0.0 if math.isnan(w.pcp) else max(w.pcp, 0.0)
        self._rain, recent = RainMemory.push(self._rain, pcp)
        eto = outdoor.day_eto(w, date, self._lat, self._elev, self._wind_h)
        lawn, pool, other = h.summer_m3(date, homes, people, eto, pcp, recent)
        r = float(v[frame.RESTRICTION][0])
        r = 0.0 if math.isnan(r) else min(max(r, 0.0), 1.0)
        want = {"indoor": h.indoor_m3(people), "outdoor": (lawn + other) * (1.0 - r), "pool": pool}   # the group's, m3 a day
        # the wells: each one's column, short and dry; a dry well's homes draw nothing
        column, short, dry = wells.step(v[frame.WELL_HEAD], self._wells["pump_elevation_m"], self._dry, self._margin, self._recover)
        self._dry = dry
        on = self._share * ~dry                              # each well's share of the group's homes, working
        per = {c: want[c] * on for c in CLASSES}             # each well's water by class
        unmet = {c: want[c] * float(self._share[dry].sum()) for c in CLASSES}
        # the group's limit: outdoor, then pools, then indoor, across the wells alike [A]
        cap = max(float(v[frame.LIMIT][0]), 0.0) * DAY
        tot = sum(float(x.sum()) for x in per.values())
        if tot > cap:
            excess = tot - cap
            for c in ("outdoor", "pool", "indoor"):
                have = float(per[c].sum())
                cut = min(have, excess)
                if have > 0 and cut > 0:
                    per[c] = per[c] * (1.0 - cut / have)
                    unmet[c] += cut
                excess -= cut
        q = per["indoor"] + per["outdoor"] + per["pool"]     # each well's withdrawal, m3 a day
        cin = h.indoor_consumed
        septic = per["indoor"] * (1.0 - cin)
        # the scalars are the arrays' sums, in m3 s-1, so a framework summing the arrays onto its cells (B7) gets the
        # group's withdrawal and ground (septic) return exactly
        q_s, septic_s = q / DAY, septic / DAY
        wtot = float(q_s.sum())
        rets = {"ground": float(septic_s.sum())}
        if self._outdoor_to == "land":
            rets["land"] = float(per["outdoor"].sum()) / DAY
        r_sum = sum(rets.values())
        cons = max(wtot - r_sum, 0.0)
        # mass: each well's water carries its own concentration; indoor solutes all to septic [A]; the people's loads on
        # the homes whose wells work, cut where a limit cut their indoor water
        masses, over = {}, np.zeros(self._n, dtype=bool)
        indoor_full = want["indoor"] * float(self._share.sum())
        load_share = float(per["indoor"].sum()) / indoor_full if indoor_full > 0 else 0.0
        for sp, s in self._species.items():
            c = np.asarray(v[frame.INTAKE.format(sp)], dtype=float)
            known = ~np.isnan(c)
            cz = np.where(known, np.maximum(c, 0.0), 0.0)
            if s["standard"] is not None:
                over |= wells.over_standard(c, s["standard"])
            to = {"ground": float((per["indoor"] * cz).sum())}
            if self._outdoor_to == "land":
                to["land"] = float((per["outdoor"] * cz).sum())
            added = transformed = 0.0
            if s["load"] is not None:
                load_kg = load_share * (h.nitrogen_kg_day(people) if s["load"] == "nitrogen" else h.chloride_kg_day(people, homes))
                added = load_kg
                if s["load"] == "nitrogen":
                    transformed = load_kg * h.drainfield_n_removal
                to["ground"] += load_kg - transformed
            returned = sum(to.values())
            unreturned = max(float((q * cz).sum()) + added - transformed - returned, 0.0)
            masses[sp] = (to, returned, unreturned, added, transformed)
        # each well's record of the run
        known = ~np.isnan(column)
        self._days_short = self._days_short + short
        self._days_dry = self._days_dry + dry
        self._days_over = self._days_over + over
        self._min_column = np.where(known, np.minimum(self._min_column, np.where(known, column, np.inf)), self._min_column)
        # outputs
        v[frame.WITHDRAWAL][0] = wtot
        v[frame.GAIN][0] = 0.0
        v[frame.CONSUMPTION][0] = cons
        v[frame.RETURN][0] = r_sum
        for x, y in rets.items():
            v[frame.RETURN_TO.format(x)][0] = y
        for c in CLASSES:
            v[CLASS_FLOW.format(c)][0] = float(per[c].sum()) / DAY
            v[CLASS_UNMET.format(c)][0] = unmet[c] / DAY
        v[frame.UNMET][0] = sum(unmet.values()) / DAY
        v[frame.WELLS_SHORT][0] = float(short.sum())
        v[frame.WELLS_DRY][0] = float(dry.sum())
        v[frame.WELLS_OVER][0] = float(over.sum())
        v[WELL_Q][:] = q_s
        v[WELL_GROUND][:] = septic_s
        v[WELL_COLUMN][:] = column
        if self._power is not None:
            pw = self._power
            eff = pw.get("efficiency", energy.EFFICIENCY)
            if "lift_m" in pw:
                v[frame.POWER][0] = energy.pumping_power_mw(wtot, pw["lift_m"], eff)
            else:
                head = np.where(known, v[frame.WELL_HEAD], self._wells["pump_elevation_m"])
                lift = np.maximum(self._wells["land_surface_m"] - head, 0.0) + energy.psi_to_m(pw["pressure_psi"])
                v[frame.POWER][0] = float((energy.RHO * energy.G * q / DAY * lift).sum() / eff / 1e6)
        for sp, (to, returned, unreturned, added, transformed) in masses.items():
            v[frame.RETURN_MASS.format(sp)][0] = returned / DAY
            for x, y in to.items():
                v[frame.RETURN_MASS_TO.format(x, sp)][0] = y / DAY
            v[frame.UNRETURNED_MASS.format(sp)][0] = unreturned / DAY
            if self._species[sp]["load"] is not None:
                v[frame.ADDED_MASS.format(sp)][0] = added / DAY
            if self._species[sp]["load"] == "nitrogen":
                v[frame.TRANSFORMED_MASS.format(sp)][0] = transformed / DAY

    def well_summary(self):
        """Each well's run so far: days short, dry and over a standard, and its smallest water column (m; inf where no
        head was ever given). Arrays in the wells' order."""
        return {"days_short": self._days_short.copy(), "days_dry": self._days_dry.copy(), "days_over": self._days_over.copy(),
                "min_column_m": self._min_column.copy()}

    def well_ids(self):
        """Each well's id, in the arrays' order: the order of the configuration's well list (its `id` column, else the
        position). Every array input and output, the summary and grid 1's points follow it; a framework's points file
        (Basin Ledger's B7) lists each well's cell in this order."""
        return self._well_ids

    def get_standards(self):
        """{species: standard, mg/L} that water_user_wells__over_standard_count counts against."""
        return {sp: s["standard"] for sp, s in self._species.items() if s["standard"] is not None}

    # ---------- the wells' grid (grid 1: a set of points, one a well) ----------
    def get_var_grid(self, name):
        self._units(name)
        return ARRAY_GRID if name in self._arrays else 0

    def get_grid_rank(self, grid):
        return 1 if grid == ARRAY_GRID else 0

    def get_grid_size(self, grid):
        return self._n if grid == ARRAY_GRID else 1

    def get_grid_type(self, grid):
        return "points" if grid == ARRAY_GRID else "scalar"

    def get_grid_node_count(self, grid):
        return self.get_grid_size(grid)

    def get_grid_x(self, grid, x):
        if grid != ARRAY_GRID or "x" not in self._wells:
            raise NotImplementedError("no coordinates")
        x[:] = self._wells["x"]
        return x

    def get_grid_y(self, grid, y):
        if grid != ARRAY_GRID or "y" not in self._wells:
            raise NotImplementedError("no coordinates")
        y[:] = self._wells["y"]
        return y

    def finalize(self):
        pass
