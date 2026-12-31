"""New gas plants (design 0014): a plant's output, fuel, heat and water hour by hour, for the hourly demand it is asked to serve.

A gas plant is a water user like the others (design 0010's standard treatment): its condenser heat goes through the shared heat rejection
(`heat_rejection`: towers, hybrid, assist, dry) or once-through lake water (`once_through`), exactly as a data center's or a cell plant's heat
does. Every plant is hypothetical: a technology, a number of identical units, a cooling design. None stands for a real plant. Each hour:

  inlet air: the dry-bulb, or with inlet evaporative cooling above its switch-on temperature, cooled toward the wet-bulb by the media's effectiveness
  unit capacity = ISO net rating x (1 - derate x max(0, T - T_ref)), at the inlet temperature (combustion turbine and combined cycle) or the
      dry-bulb (engines); a combined cycle's derate is its wet-cooled one in the hours its condenser is wet and its dry-cooled one otherwise
  units available: every unit, or with outages each unit's up and out runs (outages(): outages average OUTAGE_HOURS) at the sampled availability
  served = min(demand, available capacity); unserved = the rest, reported, never filled
  units online = enough to carry the hour, each at the same share of its capacity
  heat rate = ISO heat rate x (1 + slope x max(0, T - T_ref)) x (1 + part-load penalty x (1 - load) / 0.5), the penalty given at half load
  fuel = served x heat rate (HHV); auxiliary load = gross - net, from its share of gross
  condenser heat (combined cycle) = a share of fuel - net (NETL B31A: 391 of 628 MW); an engine on towers sends its jacket water's share there;
      the rest leaves in the exhaust, the stack and the generator
  water: the condenser heat through heat_rejection or once_through; NOx injection water (water-to-fuel mass ratio x fuel mass) from
      demineralized water, whose reject goes to the sewer; inlet cooling water (air flow x the rise in humidity ratio), evaporated

Energy closes: fuel = net + auxiliary + condenser + other (exhaust, stack, generator), and no term is negative. Mass closes: withdrawn =
consumed + returned, returned = to_sewer + to_source + to_stream.

Where the wastewater goes (design 0014, decision 10; research note sec. 8, agreed by Andrew Nov 10): `discharge` is "sewer", "source" (back to
the water the plant draws from), "stream" (a permitted discharge to another surface water) or "none" (zero liquid discharge: the blowdown and the
demineralizer's reject are evaporated, so they count as consumed). default_discharge gives the agreed default by technology, design and supply:
a combined cycle on wet cooling drawing surface water returns to its source (41 of 49 such plants since 2005, EIA-860 in aggregate); on wells or a
utility's water it follows the place's sewer rule (15 of 35; 10 discharge to a stream and 10 nothing, as settings); everything else, small or
near-zero flows, to the sewer [A]. A lake-cooled plant's once-through water always returns to the lake. Gas used to make the fuel, and water upstream of the plant, are outside this module
(design 0014, decision 11): gas.upstream gives the water used to produce the plant's gas, reported apart (revised Dec 28, 2026). Ranges and sources: RANGES and SOURCES below; the evidence is in docs/research/power-supply-water.md.

Fuel cells are solid oxide units on pipeline gas, as data centers buy them (design 0019, decided Nov 16, 2026): the heat rate from EIA-923's gas
fuel cell plants by age, 2022-2024, in aggregate (about 6,650 at one to three years to 7,400 at six to eight; Bloom's Energy Server 6.5 data
sheet gives 5,811 new to 7,127 before the stacks are swapped), a little water at start-up and restarts, consumed, and the unit the 325 kW
server with a reserve share from the servers' availability rather than N + k. A plant's age is in the draws, or an `age_years` setting; the
model holds no state from hour to hour.

Departure from design 0014: the cooling's own fans and pumps are not worked from heat_rejection.loop, which models a facility water loop with
chillers, not a steam condenser; they are in the auxiliary share, with dry cooling's larger fans as its own range [A].
"""
import numpy as np

from waterledger_models import heat_rejection as hr
from waterledger_models import once_through as ot

TECHNOLOGIES = ("cc", "ct", "engine", "fuel_cell")
# Every design the shared equipment allows (design 0010, item 1), with the exceptions stated: a simple-cycle turbine has no condenser (its heat
# leaves in the exhaust), engines run on radiators unless towers are chosen for the jacket water (EPA CHP Catalog p. 2-8), and fuel cells are dry.
DESIGNS = {"cc": ("towers", "hybrid", "assist", "dry", "lake"), "ct": ("none",), "engine": ("dry", "towers"), "fuel_cell": ("dry",)}
KWH_BTU = hr.KWH_BTU
GAS_BTU_LB = 22480.0          # natural gas HHV, Btu/lb: NETL Rev. 4a, B31A fuel input over fuel flow (Exhibit ES-4, p. 9)
KG_LB = 0.45359237
AIR_KG_H_PER_MW = 8040.0      # combustion air per MW of gas turbine output: NETL B31A stream 1, 3,834,126 kg/h for 477 MW (Exhibit 5-9, p. 564)
CC_TURBINE_SHARE = 477.0 / 740.0    # a combined cycle's gas turbine output over its gross output (NETL B31A)
T_REF = {"cc": 15.0, "ct": 15.0, "engine": 25.0, "fuel_cell": 15.0}   # C: ISO conditions; engines' derate starts about 77 F (EPA CHP Catalog p. 2-12)

# (low, high) by technology. Heat rates are HHV, net.
TECH = {
    "cc": {"heat_rate": (6200.0, 6450.0), "derate_wet": (0.003, 0.005), "derate_dry": (0.006, 0.008), "hr_slope": (0.0005, 0.002),
           "part_load_half": (0.15, 0.25), "cond_share": (0.55, 0.65), "aux_share": (0.017, 0.025)},
    "ct": {"heat_rate": (9100.0, 10500.0), "derate_wet": (0.009, 0.010), "derate_dry": (0.009, 0.010), "hr_slope": (0.003, 0.004),
           "part_load_half": (0.15, 0.25), "aux_share": (0.005, 0.015)},
    "engine": {"heat_rate": (8200.0, 9900.0), "derate_wet": (0.0015, 0.0021), "derate_dry": (0.0015, 0.0021), "hr_slope": (0.0, 0.001),
               "part_load_half": (0.08, 0.10), "jacket_share": (0.25, 0.40), "aux_share": (0.01, 0.03)},
    "fuel_cell": {"heat_rate": (6600.0, 7500.0), "derate_wet": (0.0, 0.0), "derate_dry": (0.0, 0.0), "hr_slope": (0.0, 0.0),
                  "part_load_half": (0.0, 0.05), "aux_share": (0.01, 0.03), "process_water": (0.01, 0.69)},
}
# A solid oxide fuel cell plant's heat rate by its age, years since it came online (design 0019, decision 2): EIA-923 2022-2024 for gas fuel cell
# plants of 1-5 MW, not CHP, over 50% capacity factor each year, by the year they came online (aggregate; 73 plants) [A: the bands]. The range
# in TECH spans them, for a plant of any age.
AGE_HEAT_RATE = ((0.0, 3.0, (6600.0, 7000.0)), (3.0, 5.0, (6800.0, 7200.0)), (5.0, float("inf"), (7200.0, 7500.0)))
# The unit a plant is built of, MW, where it is not the caller's: a fuel cell's is the 325 kW server (Bloom Energy Server 6.5 data sheet).
UNIT_MW = {"fuel_cell": 0.325}
# A forced outage's mean length by technology, hours, where it is not OUTAGE_HOURS: a fuel cell server's modules are swapped with the server
# running (Bloom, Form S-1, 2018; a 2023 state air filing) [A: 24].
OUTAGE_HOURS_BY_TECH = {"fuel_cell": 24.0}
# Modular plants (fuel cells) carry a reserve share, not N + k: the fewest units with the chance that fewer than needed are up in an hour under this
# at the central availability (design 0019, decision 5) [A: about four nines, inside the vendor's claims of 99.9-99.999%].
RESERVE_RISK = 1e-4
MODULAR = ("fuel_cell",)

# Shared by every technology
COMMON = {
    "availability": (0.90, 0.97),          # a unit's share of hours available [A]
    "demin_recovery": (0.70, 0.80),        # demineralized water out over water in [A]
    "inlet_eff": (0.85, 0.95),             # inlet evaporative media's effectiveness toward the wet-bulb [A]
    "inlet_on": (15.0, 25.0),              # C, dry-bulb above which inlet cooling runs [A]
    "dry_aux_extra": (0.005, 0.015),       # added auxiliary share for a dry or assist condenser's fans [A]
    "switch_on": (20.0, 30.0),             # C, dry-bulb at which a hybrid or assist condenser goes wet [A]
}
# Operating settings (heat_rejection.OPERATING): cycles of concentration 3-6, central 4 (NETL Rev. 4a p. 35; Diehl and Harris 2014 p. 12).
OPERATING = {"coc": (3.0, 6.0)}
DISCHARGES = ("sewer", "source", "stream", "none")
SUPPLIES = ("surface", "ground", "utility")


def default_discharge(technology, design, supply="utility"):
    """Where a plant's wastewater goes by default (module docstring): "source" for a combined cycle on wet cooling drawing surface water, else "sewer"."""
    if supply not in SUPPLIES:
        raise ValueError(f"supply must be one of {SUPPLIES}")
    return "source" if technology == "cc" and design in ("towers", "hybrid", "assist") and supply == "surface" else "sewer"


# NOx control is a setting, not a draw: dry low-NOx (0) or water injection at a water-to-fuel mass ratio of 0.5-1.0 (AP-42 sec. 3.1.4.1, p. 3.1-6).
NOX = {"dln": 0.0, "water": (0.5, 1.0)}
SOURCES = {
    "heat_rate": "EIA AEO2023 Table 1; NETL Rev. 4a Exhibit ES-4; EPA CHP Catalog Tables 2-2, 3-2; fuel cells: EIA-923 2022-2024 in aggregate "
                 "(design 0019) and Bloom Energy Server 6.5 data sheet (Feb 2026)",
    "process_water": "fuel cells' start-up and restart water, gal/MWh, consumed: Bloom (about 780 gal a year per 10 MW, 2026; 0.69 gal/MWh in a "
                     "2023 state air filing) [A: the range]",
    "derate_wet": "EPA CHP Catalog p. 3-10 (turbines), p. 2-12 (engines); Sathaye et al. 2011 p. 11 (combined cycle, wet)",
    "derate_dry": "Sathaye et al. 2011 p. 11 (combined cycle, dry, about 0.7%) [A]",
    "hr_slope": "EPA CHP Catalog p. 3-10 (turbines); Meng and Sanders 2019 sec. 4 (combined cycle) [A]",
    "part_load_half": "EPA CHP Catalog p. 2-11 (engines); turbines and combined cycle [A]",
    "cond_share": "NETL Rev. 4a Exhibit 5-9 p. 564 (B31A: 391 of 628 MW), sampled around it [A]",
    "jacket_share": "[A]: an engine's jacket and lube oil heat as a share of its losses, for the towers design",
    "aux_share": "NETL Rev. 4a ES-4 (B31A: 13 of 740 MW gross, 1.8%) for combined cycle; [A] for the others",
    "availability": "[A] (NERC GADS not yet read)", "demin_recovery": "[A]", "inlet_eff": "[A]", "inlet_on": "[A]",
    "dry_aux_extra": "[A]", "switch_on": "[A]",
    "coc": "NETL Rev. 4a p. 35; Diehl and Harris 2014 p. 12",
    "nox_ratio": "AP-42 sec. 3.1.4.1, p. 3.1-6 (water-to-fuel weight ratio under one)",
}


def heat_rate_for_age(age_years):
    """A fuel cell plant's heat rate range, Btu/kWh HHV, at its age (AGE_HEAT_RATE)."""
    if age_years < 0:
        raise ValueError("age_years must be 0 or more")
    return next(r for lo, hi, r in AGE_HEAT_RATE if lo <= age_years < hi)


def ranges(technology, design, nox="dln", age_years=None):
    """Every sampled parameter for this technology and design: its own, the shared ones, and the heat rejection's or the lake's where it has one.
    age_years (fuel cells only): the plant's age, which narrows the heat rate to that age's (heat_rate_for_age); without it the draws span every
    age."""
    if technology not in TECHNOLOGIES:
        raise ValueError(f"technology must be one of {TECHNOLOGIES}")
    if design not in DESIGNS[technology]:
        raise ValueError(f"{technology} designs are {DESIGNS[technology]}, not {design!r}")
    r = {**TECH[technology], **COMMON}
    if age_years is not None:
        if technology != "fuel_cell":
            raise ValueError("age_years is for fuel cells")
        r["heat_rate"] = heat_rate_for_age(float(age_years))
    if design in ("towers", "hybrid", "assist"):
        r.update({**hr.EQUIPMENT, **OPERATING})
    if design == "lake":
        r.update(ot.RANGES)
    if nox == "water":
        if technology not in ("ct", "cc"):
            raise ValueError("water injection is for combustion turbines (simple cycle or combined cycle)")
        r["nox_ratio"] = NOX["water"]
    elif nox != "dln":
        raise ValueError("nox must be 'dln' or 'water'")
    return r


def central_parameters(technology, design, nox="dln", age_years=None):
    return {k: (a + b) / 2 for k, (a, b) in ranges(technology, design, nox, age_years).items()}


def unit_mw(technology, given=None):
    """A unit's net MW at ISO: the caller's, else the technology's (UNIT_MW), else 300."""
    return float(given) if given is not None else UNIT_MW.get(technology, 300.0)


def outage_hours(technology):
    return OUTAGE_HOURS_BY_TECH.get(technology, OUTAGE_HOURS)


def units_for(technology, need_mw, unit_capacity_mw, availability, k=1):
    """Units to build to carry need_mw on units of unit_capacity_mw each: N + k for the large-unit technologies, N the units that carry it; for a
    modular plant (MODULAR) the fewest units M with P(fewer than N of M up in an hour) under RESERVE_RISK, each up at `availability` (binomial;
    k is not used)."""
    n = int(np.ceil(need_mw / unit_capacity_mw - 1e-9))
    if technology not in MODULAR:
        return n + k
    from math import exp, lgamma, log
    a = float(availability)
    if a >= 1.0:
        return n
    m = n
    while True:
        logs = [lgamma(m + 1) - lgamma(j + 1) - lgamma(m - j + 1) + j * log(a) + (m - j) * log(1 - a) for j in range(n)]
        if sum(exp(x) for x in logs) < RESERVE_RISK:
            return m
        m += 1


def _humidity_ratio(tdb, rh):
    return hr._humidity_ratio(hr._saturation_kpa(tdb) * np.clip(rh, 0.0, 100.0) / 100.0)


def hourly(demand_mw, tdb, twb, rh, technology, design, p, units, unit_mw, inlet_cooling=False, water_t=None, available=None, discharge="sewer"):
    """Each hour, for `units` identical units of `unit_mw` net MW at ISO serving `demand_mw`: a dict of MW and gallons for the hour (module
    docstring). `available`: units up each hour (outages(), or None for every unit). The lake design needs `water_t`, the lake's surface
    temperature each hour, C; hybrid and assist need p["design_db"] (heat_rejection.for_location).

    MW: "served", "unserved", "fuel", "gross", "aux", "condenser", "other", "capacity" (available), "units_online", "inlet_t" (C).
    Gallons: "withdrawn", "consumed", "returned" (= "to_sewer" + "to_source" + "to_stream"), and the parts "evap", "drift", "blow", "once_through",
    "lake_evap", "nox", "nox_reject", "inlet", "process" (a fuel cell's start-up water). discharge: where the blowdown and the demineralizer's reject go (DISCHARGES, default_discharge)."""
    if discharge not in DISCHARGES:
        raise ValueError(f"discharge must be one of {DISCHARGES}")
    if technology not in TECHNOLOGIES or design not in DESIGNS[technology]:
        raise ValueError(f"no {technology!r} plant with design {design!r}: {DESIGNS}")
    if design == "lake" and water_t is None:
        raise ValueError("the lake design needs the lake's surface temperature each hour (water_t)")
    tdb, twb, rh = (np.asarray(x, dtype=float) for x in (tdb, twb, rh))
    demand = np.maximum(np.asarray(demand_mw, dtype=float) * np.ones_like(tdb), 0.0)
    ones = np.ones_like(tdb)
    turbine = technology in ("ct", "cc")
    # inlet air: evaporative media cool it toward the wet-bulb above their switch-on temperature
    cooled = inlet_cooling and turbine
    inlet_t = np.where(tdb >= p["inlet_on"], tdb - p["inlet_eff"] * (tdb - twb), tdb) if cooled else tdb
    # the condenser's wet share: towers and the lake all wet, dry none, hybrid a ramp from its switch-on to the design dry-bulb; assist's pads ahead
    # of an air-cooled condenser count as dry for the derate, at the air the pads leave
    if design in ("towers", "lake"):
        wet = ones
    elif design == "hybrid":
        wet = hr.wet_share(tdb, "hybrid", p, p["switch_on"])
    else:
        wet = 0.0 * ones
    t_ref = T_REF[technology]
    t = inlet_t if turbine else tdb
    t_dry = hr.coil_air(tdb, twb, "assist", p, p["switch_on"]) if design == "assist" else t
    derate = wet * p["derate_wet"] * np.maximum(t - t_ref, 0.0) + (1.0 - wet) * p["derate_dry"] * np.maximum(t_dry - t_ref, 0.0)
    unit_cap = unit_mw * np.clip(1.0 - derate, 0.0, None)
    up = units * ones if available is None else np.asarray(available, dtype=float)
    capacity = up * unit_cap
    served = np.minimum(demand, capacity)
    unserved = demand - served
    online = np.where(served > 0, np.ceil(served / np.maximum(unit_cap, 1e-12) - 1e-9), 0.0)
    load = np.where(online > 0, served / np.maximum(online * unit_cap, 1e-12), 1.0)
    heat_rate = p["heat_rate"] * (1.0 + p["hr_slope"] * np.maximum(t - t_ref, 0.0)) * (1.0 + p["part_load_half"] * (1.0 - load) / 0.5)
    fuel = served * heat_rate / KWH_BTU                   # MW of fuel (HHV): MW x Btu/kWh / (Btu/kWh per kW)
    # a combined cycle's dry or assist condenser, and the dry part of a hybrid's, adds its fans; engines' radiators and fuel cells are in aux_share
    aux_share = p["aux_share"] + (p["dry_aux_extra"] * (1.0 - wet) if technology == "cc" and design != "lake" else 0.0)
    gross = served / (1.0 - aux_share)
    aux = gross - served
    losses = fuel - served
    if technology == "cc":
        condenser = p["cond_share"] * losses
    elif technology == "engine" and design == "towers":
        condenser = p["jacket_share"] * losses
    else:
        condenser = 0.0 * ones
    other = fuel - served - aux - condenser
    # water: the condenser's heat through the shared heat rejection or the lake, per hour
    btu = condenser * 1000.0 * KWH_BTU
    gal_hour = 3600.0 * ot.GAL_M3
    zero = 0.0 * ones
    evap = drift = blow = once = lake_evap = zero
    if design in ("towers", "hybrid"):
        evap, drift, blow = hr.tower_water(btu, tdb, wet, p)
    elif design == "assist":
        evap, drift, blow = hr.pad_water(btu, tdb, twb, p, p["switch_on"])
    elif design == "lake":
        once = ot.withdrawal_m3s(condenser * 1e6, p["rise_c"]) * gal_hour * ones
        lake_evap = ot.forced_evaporation_m3s(condenser * 1e6, water_t, p["wind_mph"], p["evap_error"]) * gal_hour
    # NOx injection: demineralized water at the water-to-fuel mass ratio, all of it out the stack; the demineralizer's reject to the sewer
    fuel_kg = fuel * 1000.0 * KWH_BTU / GAS_BTU_LB * KG_LB            # kg of gas an hour
    nox = p.get("nox_ratio", 0.0) * fuel_kg / hr.KG_GAL
    nox_reject = nox * (1.0 / p["demin_recovery"] - 1.0)
    # inlet cooling: the water the air takes up, at constant wet-bulb (sensible heat to latent), all of it evaporated
    if cooled:
        turbine_mw = gross * (CC_TURBINE_SHARE if technology == "cc" else 1.0)
        inlet = AIR_KG_H_PER_MW * turbine_mw * hr.CP_AIR * (tdb - inlet_t) / hr.LATENT_KJ / hr.KG_GAL
    else:
        inlet = zero
    waste = blow + nox_reject                       # the wastewater, wherever it goes
    to_sewer = waste if discharge == "sewer" else zero
    to_stream = waste if discharge == "stream" else zero
    to_source = once - lake_evap + (waste if discharge == "source" else zero)
    evaporated = waste if discharge == "none" else zero        # zero liquid discharge: evaporated on site
    # a fuel cell's start-up and restart water, per MWh served: raised to steam for the reformer, reacted or out the exhaust, so consumed
    process = p.get("process_water", 0.0) * served
    return {
        "served": served, "unserved": unserved, "fuel": fuel, "gross": gross, "aux": aux, "condenser": condenser, "other": other,
        "capacity": capacity, "units_online": online, "inlet_t": inlet_t,
        "evap": evap, "drift": drift, "blow": blow, "once_through": once, "lake_evap": lake_evap, "nox": nox, "nox_reject": nox_reject, "inlet": inlet,
        "process": process,
        "withdrawn": evap + drift + blow + once + nox + nox_reject + inlet + process,
        "consumed": evap + drift + lake_evap + nox + inlet + evaporated + process,
        "returned": to_sewer + to_source + to_stream, "to_sewer": to_sewer, "to_source": to_source, "to_stream": to_stream,
    }


OUTAGE_HOURS = 48.0     # a forced outage's mean length, hours [A: set, not sampled; large units are typically back in a day to a few days]


def outages(units, availability, n_hours, seed, mean_outage_hours=OUTAGE_HOURS):
    """Units up each hour. Each unit alternates between up and out, with geometric run lengths: outages average `mean_outage_hours`, and
    the time up is set so the unit is up `availability` of the hours on average (a two-state Markov chain, the standard model of a unit's
    forced outages). Each unit starts up with probability `availability`. Units are independent. mean_outage_hours=1 makes every outage
    an hour long, close to the independent hourly draws of releases before 3.18.0."""
    rng = np.random.default_rng(seed)
    n, a = int(n_hours), float(availability)
    if a >= 1.0:
        return np.full(n, float(units))
    if a <= 0.0:
        return np.zeros(n)
    down_mean = max(float(mean_outage_hours), 1.0)
    up_mean = down_mean * a / (1.0 - a)
    total = np.zeros(n)
    for _ in range(int(units)):
        up = rng.random() < a
        seg = int(2 * n / (up_mean + down_mean)) + 16
        while True:
            ups = rng.geometric(1.0 / max(up_mean, 1.0), seg)
            downs = rng.geometric(1.0 / down_mean, seg)
            lengths = np.column_stack([ups, downs] if up else [downs, ups]).ravel()
            if lengths.sum() >= n:
                break
            seg *= 2
        states = np.tile([1.0, 0.0] if up else [0.0, 1.0], seg)
        total += np.repeat(states, lengths)[:n]
    return total
