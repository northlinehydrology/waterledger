"""Cooling water model v2 for Water Ledger: weather-driven, literature-aligned, with uncertainty.

Hour by hour over the weather record it is given (30 years for the published results):
  facility power and heat rejected, from one heat balance (physics.hourly_heat_power; model 1.5): facility power less the heat rejection
      fans, with the economizer carrying what the weather allows. Facility power over IT power is the hour's PUE.
  evaporation = heat × evaporative ratio ÷ latent heat, with the evaporative ratio from Rutberg et al. 2011
      (the dry-bulb relation USGS SIR 2013-5188 uses for cooling towers).
  drift = a small fraction of circulating flow (physics.RANGES: 0.005-0.02%); circulating flow from heat ÷ (500 × range °F).
  blowdown + drift = evaporation ÷ (cycles of concentration − 1)  (the dissolved solids balance; Lei and Masanet Eq. 7; DOE FEMP BMP #10).
Designs differ in when they evaporate:
  dry       air-cooled / dry closed loop, designed to use no water for cooling: loop top-ups only, plus the staff water every design has
  assist    dry coolers with adiabatic pre-cooling above a dry-bulb switch point tied to the loop's temperature, an operator's setting: water evaporates into the air ahead of the
            coil, in proportion to the wet-bulb depression; no tower drift
  hybrid    dry coolers most of the year, evaporative in warm weather (ramp from the same switch point; the top at the location's own 0.4% design dry-bulb)
  towers    open cooling towers, evaporative all year (upper bound for typical practice)
  outside_air  outside air straight into the halls, mixed with return air when cold and through evaporative pads above the operator's setting, with
            air-cooled trim chillers for what the pads can't do (model 1.17, design 0022); its water is the pads' evaporation and bleed
Outputs per run: withdrawn (makeup), consumed (evaporation + drift + loop top-up + humidifiers), returned to sewer (blowdown + condensate),
condensate (from the outside air, not withdrawn, so withdrawn + condensate = consumed + returned).
Monte Carlo over parameter ranges (Latin hypercube, linked parameters grouped: physics.sample_parameters) gives percentiles, per 100 MW of IT capacity.

Staff water (restrooms, kitchens, cleaning) is not per kWh: it follows the people on site, which grow slowly with size, so it
is a separate term, staff_runs() and staff_q(), added to the per-100 MW results at the campus's size (model 1.2). Dry, assist, hybrid and towers
recirculate indoor air, so outside air comes in only to pressurize and ventilate (model 1.5, physics.OUTSIDE): humidifiers may use a little
water in dry winters and a coil condenses some in humid summers. The outside air design (model 1.17) takes all the halls' air from outside
(physics.outside_air_hall).

Parameter ranges and their sources are in RANGES and documented on the Water Ledger methods page
(docs/research/water-ledger-methods-alignment.md).
"""
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from waterledger_models.datacenter import kernel
from waterledger_models.daily import daily_stats, groups, summarize  # noqa: F401  (shared with every water user, design 0009)
from waterledger_models import runs
from waterledger_models.datacenter.physics import sample_staff
from waterledger_models.datacenter.physics import (ADIABATIC, DEFAULT_PLANT, DRAWS, DESIGNS as _DESIGNS, PLANTS, HFG, KWH_BTU, LB_GAL, OUTSIDE, POWER, RANGES, STAFF, TOPUP, _ramp,  # noqa: F401
                                                   central_parameters, evaporative_ratio, hourly_heat_power, hourly_rates, for_location, hourly_condensate, hourly_water_with_air, peak_utilization, sample_parameters, wet_bulb)

DESIGNS = list(_DESIGNS)
# Named by how heat leaves the building (Nov 15, 2026; through 3.23 dry was "Closed loop (designed to use no water for cooling)"). "Closed loop" says how
# water moves inside the building: every water-loop design here has one (the plants, PLANT_LABELS), and campuses that claim closed loop have each of these outside.
LABELS = {
    "dry": "Dry coolers or air-cooled chillers (no evaporation)",
    "assist": "Dry with evaporative pads on hot days",
    "hybrid": "Hybrid (evaporative in warm weather)",
    "towers": "Cooling towers (evaporative all year)",
    "outside_air": "Outside air into the halls, with evaporative pads on hot days",
}
# The four water-loop designs; the outside air design (model 1.17, design 0022) has no water loop for its halls, only for any liquid-cooled racks.
CLOSED_LOOP = ("Dry, pads, hybrid and towers can all be called closed loop: each has a closed loop of water inside the building. The design names how "
               "heat leaves it, which is what decides the water.")


def hourly(tdb, twb, design, p, rh=None, heat=None):
    """Gallons per IT kWh, by hour: (withdrawn, consumed, returned). See physics.hourly_rates."""
    return hourly_rates(tdb, twb, design, p, rh, heat)


def sample(n=DRAWS, seed=7, plant=DEFAULT_PLANT):
    """The Monte Carlo draws, run by run: physics.sample_parameters as a list of {name: value}."""
    v = sample_parameters(n, seed, plant)
    return [{k: float(a[i]) for k, a in v.items()} for i in range(n)]


def central(plant=DEFAULT_PLANT):
    return central_parameters(plant)


STAFF_KEYS = ("core", "per_mw", "gpcd", "used", "maint_base", "maint_per_mw", "maint_used")


def staff_runs(n=DRAWS, seed=13):
    """Non-cooling water parameters per run, on their own stream: [core people, people per MW, gal per person a day, share used up,
    maintenance gal a day for the campus, maintenance gal a day per MW, maintenance share lost]."""
    d = sample_staff(n, seed)
    return [[float(d[f"staff_{k}"][i]) for k in STAFF_KEYS] for i in range(n)]


def _nc(r, mw):
    """One run's non-cooling water at `mw` MW, MGD: (withdrawn, consumed). Runs of four (before model 1.3) have no maintenance."""
    g = (r[0] + r[1] * mw) * r[2] / 1e6
    m = (r[4] + r[5] * mw) / 1e6 if len(r) > 4 else 0.0
    return g + m, g * r[3] + (m * r[6] if len(r) > 4 else 0.0)


def staff_q(runs, mw, part=None):
    """Non-cooling water (staff plus maintenance) at `mw` MW of IT capacity, MGD: {"withdrawn"|"consumed"|"returned": {"p10","p50","p90"}}.
    part="staff" or "maint" gives one part only. Same as WQ.staff on the page."""
    if part:
        runs = [r[:4] + [0.0, 0.0, 0.0] if part == "staff" else [0.0, 0.0, 0.0, 0.0] + list(r[4:]) for r in runs]
    wc = np.array([_nc(r, mw) for r in runs])
    q = lambda v: {"p10": float(np.quantile(v, 0.1)), "p50": float(np.quantile(v, 0.5)), "p90": float(np.quantile(v, 0.9))}
    return {"withdrawn": q(wc[:, 0]), "consumed": q(wc[:, 1]), "returned": q(wc[:, 0] - wc[:, 1])}


def daily(times, temps, rhs, design, mw, p=None, plant=DEFAULT_PLANT):
    """One run's daily series at `mw` MW of IT capacity (central parameters by default), staff water at its central values included:
    (days, withdrawn MGD, returned MGD), at the average load. For seasonal figures and record days; the pages and reviews use the Monte Carlo percentiles."""
    tdb, rh = np.array(temps, dtype=float), np.array(rhs, dtype=float)
    p = {**for_location(central(plant), tdb), **(p or {})}
    w, c, r = hourly(tdb, wet_bulb(tdb, rh), design, p, rh)
    days = np.array([t[:10] for t in times])
    uniq, idx = np.unique(days, return_inverse=True)
    kw = mw * 1000 * p["utilization"]
    g, gu = _nc([sum(STAFF[k]) / 2 for k in STAFF_KEYS], mw)
    wd = np.bincount(idx, weights=w * kw, minlength=len(uniq)) / 1e6 + g
    rd = np.bincount(idx, weights=r * kw, minlength=len(uniq)) / 1e6 + g - gu
    return [str(d) for d in uniq], wd.tolist(), rd.tolist()


def run_locations(weather, n=DRAWS, seed=7, mw=100.0, workers=None, plant=DEFAULT_PLANT):
    """run_location for several places at once, one process each: {name: (times, temps, rhs)} to {name: results}. Each place's results are the same as
    running it alone. workers defaults to WATERLEDGER_WORKERS, else one, because a process pool needs the caller's script to have the usual `if __name__ == "__main__"`
    guard (on macOS it breaks without it) and a library can't know that. `waterledger build-state` and `build` turn on every core."""
    names = list(weather)
    workers = workers or int(os.environ.get("WATERLEDGER_WORKERS") or 1)
    if workers == 1 or len(names) == 1:
        return {k: run_location(*weather[k], n=n, seed=seed, mw=mw, plant=plant) for k in names}
    with ProcessPoolExecutor(min(workers, len(names))) as pool:
        jobs = {k: pool.submit(run_location, *weather[k], n=n, seed=seed, mw=mw, plant=plant) for k in names}
        return {k: job.result() for k, job in jobs.items()}


def run_plants(times, temps, rhs, n=DRAWS, seed=7, mw=100.0, block=None, plants=None, compiled=True, grid=None, air=None, fuel=None):
    """run_location for each cooling plant (physics.PLANTS, the default first): {plant: results}. Each plant's draws share the same strata."""
    return {k: run_location(times, temps, rhs, n=n, seed=seed, mw=mw, block=block or HOUR_BLOCK, plant=k, compiled=compiled, grid=grid, air=air,
                         fuel=fuel)
            for k in (plants or [DEFAULT_PLANT] + [k for k in PLANTS if k != DEFAULT_PLANT])}


# Hours worked at a time (model 1.8, Nov 4, 2026). Each step of the heat balance is a NumPy operation over every hour of a run, and over
# 30 years each step's result is 2.1 MB, so with six runs at once the steps wait on memory rather than the processor. Worked 4,096 hours
# at a time, the in-between results stay in the processor's cache. Every step is the same calculation on each hour, so the results are
# the same to the bit (tests/test_cooling_blocks.py). None works the whole record at once, as before.
HOUR_BLOCK = 4096


def _hourly_run(tdb, twb, rh, design, p, at_peak, block=HOUR_BLOCK):
    """One run's hourly series, block by block: PUE; withdrawn, consumed, returned and condensate at the run's load and at its peak
    load; withdrawn with every computer at capacity; and PUE at the peak load."""
    out = [np.empty_like(tdb) for _ in range(11)]
    at_capacity = {**p, "utilization": 1.0}
    for a in range(0, len(tdb), block or len(tdb)):
        s = slice(a, a + (block or len(tdb)))
        t, wb, h = tdb[s], twb[s], rh[s]
        pue, heat = hourly_heat_power(t, wb, design, p, h)      # the slow part: once for the run's water and PUE, once at the peak load
        pue_peak, heat_peak = hourly_heat_power(t, wb, design, at_peak, h)
        got = (pue, *hourly(t, wb, design, p, h, heat), hourly_condensate(t, wb, design, p, h),
               *hourly(t, wb, design, at_peak, h, heat_peak), hourly_condensate(t, wb, design, at_peak, h), hourly(t, wb, design, at_capacity, h)[0],
               pue_peak)
        for o, v in zip(out, got):
            o[s] = v
    return out


def run_location(times, temps, rhs, n=DRAWS, seed=7, mw=100.0, block=HOUR_BLOCK, plant=DEFAULT_PLANT, compiled=True, grid=None, air=None,
                 fuel=None):
    """Monte Carlo for every design at one location, per `mw` MW of IT capacity, for one cooling plant (physics.PLANTS). `block`: hours worked at a time (HOUR_BLOCK)
    on the NumPy path. compiled: the hours through kernel.py's compiled heat balance (model 1.10), which agrees with physics.py's NumPy path to about
    1e-15 of each value; False runs physics.py itself.

    Returns {design: {stat: {"p10","p50","p90"}}} for withdrawn/consumed/returned average, peak and annual, and electricity,
    plus the central-parameter run. Peak = 1-in-10-year peak day (90th percentile of annual maxima) at the peak load, average load over the load factor; the record
    day is at the same load, and averages, months and years at the average load. withdrawn_peak_full_capacity is the upper case, every computer at capacity all day. Electricity: pue_avg (energy over IT
    energy), power_mw_avg (at the run's utilization), pue_peak_1in10 and power_mw_peak_1in10 (the 1-in-10-year hottest hour, every computer
    running at capacity), and power_mw_peak_day_1in10 (the 1-in-10-year peak day's average power at the peak load, as the peak-day water; model 1.9).
    Each statistic takes its own days, so the peak power day and the peak water day are usually, not always, the same day.

    grid: {balancing authority: {"consumed", "withdrawn", "marginal_consumed", "marginal_withdrawn"}}, gal/MWh at the BA's power plants for
    each hour of `times` (waterledger_models.grid.lookup on the BA's GridTable; design 0008, model 1.11). Each adds the campus's water at those
    plants, MGD per `mw`: grid_<BA>_<kind>_avg from the hourly electricity at the run's load, and grid_<BA>_<kind>_peak_1in10, the 1-in-10-year
    peak day at the peak load, as the peak-day water and power. Hour by hour, plant water = facility MW x gal/MWh, so a year of it is the
    year's electricity times its generation-weighted factor.

    air: {balancing authority: {species or "marginal_" + species: lb/MWh for each hour}} (waterledger_models.grid.emission_lookup; design 0029,
    round 6): the campus's air at those plants per `mw`, grid_<BA>_air_<kind>_annual_t (metric tons a year) and _peak_1in10_kg (kg on the
    1-in-10-year highest day at the peak load), through grid.RunAir.

    fuel: {balancing authority: {"gas", "marginal_gas": MMBtu/MWh for each hour}} (waterledger_models.grid.fuel_lookup; design 0014, decision 11 as
    revised Dec 28, 2026): the gas burned at those plants for the campus per `mw`, grid_<BA>_fuel_<kind>_annual_mmbtu and _peak_1in10_mmbtu, through
    grid.RunFuel. No other result depends on it.
    """
    return runs.run_location(_CoolingRuns(n, seed, mw, block, plant, compiled), times, temps, rhs, grid=grid, air=air, fuel=fuel)


class _CoolingRuns:
    """The data center's part of the shared runner (waterledger_models.runs): its draws, and each draw's hours through the compiled kernel or
    physics.py. Its loads: the run's utilization; the peak day at the peak load, average load over the load factor (model 1.7); every computer at
    capacity for the full-capacity withdrawal and the highest hour."""
    designs = DESIGNS

    def __init__(self, n, seed, mw, block, plant, compiled):
        self.n, self.seed, self.mw, self.block, self.plant, self.compiled = n, seed, mw, block, plant, compiled

    def draws(self):
        return sample(self.n, self.seed, self.plant) + [central(self.plant)]

    def setup(self, times, tdb, twb, rh):
        self.tdb, self.twb, self.rh = tdb, twb, rh
        self.weather = kernel.weather_terms(tdb, twb) if self.compiled else None
        hour_years = np.array([t[:4] for t in times])
        self.year_ends = np.r_[np.flatnonzero(hour_years[1:] != hour_years[:-1]) + 1, len(hour_years)]

    def run(self, design, p):
        tdb, twb, rh, mw = self.tdb, self.twb, self.rh, self.mw
        p = for_location(p, tdb)
        kw = mw * 1000 * p["utilization"]
        # the peak day and the record day: the same weather at the peak load, average load over the load factor (model 1.7)
        at_peak = {**p, "utilization": float(peak_utilization(p))}
        kw_peak = mw * 1000 * at_peak["utilization"]
        pue, w, c, r, cond, wp, cp, rp, condp, at_capacity, pue_peak = (kernel.hourly_run(tdb, twb, rh, self.weather, design, p, at_peak) if self.compiled else
                                                                         _hourly_run(tdb, twb, rh, design, p, at_peak, self.block))
        extras = {
            # water use effectiveness: liters consumed per IT kWh (annual average), for comparison with LBNL/operators
            "wue_l_per_kwh": float(np.average(c)) * 3.78541,          # consumed basis
            "wue_makeup_l_per_kwh": float(np.average(w)) * 3.78541,   # LBNL/Lei basis (evaporation + drift + blowdown)
            "pue_avg": float(pue.mean()),
            "pue_peak_1in10": float(np.quantile([part.max() for part in np.split(pue, self.year_ends[:-1])], 0.9)),   # the hottest hour
        }
        return runs.Hours(water={"withdrawn": (w, kw), "consumed": (c, kw), "returned": (r, kw), "condensate": (cond, kw)},
                          peak={"withdrawn": (wp, kw_peak), "consumed": (cp, kw_peak), "returned": (rp, kw_peak), "condensate": (condp, kw_peak)},
                          full=(at_capacity, mw * 1000.0),               # the upper case: every computer at capacity all day
                          mw=pue * (mw * p["utilization"]), mw_peak=pue_peak * kw_peak / 1000.0, mw_full=pue * mw,
                          utilization=p["utilization"], extras=extras)
