"""A thermal power plant as a water user (design 0026; Basin Ledger's power design, round P2). Its generation is set from outside (the
grid's dispatch). Each step it closes two balances and ties them together:

    energy   fuel heat (HHV) = electricity + sensible heat to water + latent heat to water + heat to air + stack and other losses
    water    withdrawal + gain = consumption + return + change in storage

and the ties, held by tests every step:

    latent heat    = cooling evaporation (m3 s-1) x density x latent heat of vaporization at the water's temperature
    sensible heat  = density x specific heat x (return x (return temperature - intake temperature)
                                                + storage change x (pond temperature - intake temperature))

Electricity is the net output, what the grid books. The auxiliary load (gross - net) ends as heat in the plant and is booked to air [A].
Non-cooling consumption (scrubbers, boiler makeup) is evaporated by the flue gas, so its latent heat is inside the stack term.

Technologies: steam (coal, gas, oil, nuclear), combined cycle, combustion turbine and engine (gas or oil). Cooling: once-through, tower,
pond, dry. A combustion turbine has none: its heat leaves in the exhaust. An engine's jacket water goes to radiators (dry) or a tower.

Each step:
1. **Air side.** Combustion turbines, combined cycles and engines lose capacity and efficiency as the air warms (gas.physics, design 0014:
   EPA CHP Catalog, Sathaye et al. 2011, Meng and Sanders 2019). Steam boilers don't [A].
2. **Warm cooling water costs efficiency.** The steam cycle's efficiency falls by `beta` (relative) per K that the condenser's cooling medium
   is above its design temperature. The medium is the intake (once-through), the pond, the tower's cold water (wet-bulb + approach), or the air
   (dry). The term applies to the steam share of output: all of a steam plant's, and a combined cycle's bottoming cycle on once-through or pond
   cooling. A combined cycle on a tower or dry cooling has its condenser following the air, and Sathaye's wet and dry derates already carry
   that, so it gets no second term. Lower efficiency means more fuel per MWh, so more heat rejected per MWh, and at full fuel it means less
   output. One term gives both effects. It is not a derating curve: derating (van Vliet, Miara) is the limit in item 5 (design 0026).
3. **Fuel and heat.** fuel = net x heat rate (x the air's and part load's factors) / the water-side efficiency factor. Stack and other losses
   are a share of fuel; auxiliary load is a share of gross; the condenser gets the rest.
4. **Cooling.** The condenser heat leaves by the plant's cooling:
   - **tower:** a share leaves as latent heat, set by the weather (below), and evaporation follows from it. Blowdown holds the cycles of
     concentration, drift is a share of the circulating flow, and blowdown returns at the cold water's temperature.
   - **once-through:** the withdrawal carries the heat at its design rise, or less under a permit. A share evaporates downstream, by USGS's
     linearized surface heat balance (once_through, Ward 1980). It is booked at the plant, as tier 1 and USGS book it, and the return carries
     the rest of the heat. The outfall's temperature (before that evaporation) is what a permit reads.
   - **pond:** the plant circulates a cooling pond and the heat leaves at its surface, with the evaporative share worked as for once-through.
     The pond sits above its natural temperature (the intake's [A]) by heat / (surface coefficient x area). Makeup replaces evaporation and
     blowdown and refills the pond. Its volume is the storage, which a limit draws down to its lowest workable volume.
   - **dry:** all of it goes to air. Hot air raises the condensing temperature, and at the turbine's back-pressure alarm the condenser can
     reject only (alarm - dry-bulb) / design ITD of its design heat (EPRI 1007688). That limit comes from the air, not the water: it is
     derating.
5. **Water limits power.** A cap on withdrawal or consumption, a share of the river's flow, the circulating pumps, a discharge temperature
   permit [A] or a permitted rise caps the heat the water can take. The generation that heat allows comes from the energy balance (bisection
   on output). What the dispatch asked beyond it is curtailment, reported apart from derating (what the air, the efficiency term and dry
   cooling's back pressure took).

**The tower's split.** Air enters at the dry-bulb and humidity and leaves saturated (Merkel's assumption, also the Leung and Moore balance
that USGS SIR 2013-5188 Eq. 8 uses). Its enthalpy is raised by L/G x c_p,w x range, and the latent share is (w_out - w_in) x h_fg / (h_out -
h_in). Hot, dry air leaves more of the heat to evaporate and humid air less. In hot, very dry air the share passes 1: the air is cooled, gives
heat to the water, and heat to air is negative. At 60% relative humidity, the humidity Rutberg's dry-bulb relation was fitted at (the one the
package's other towers use, heat_rejection), it runs 0.03-0.08 below that relation from 10 to 35 C: Rutberg's fit was for 40 C water coming
in, hotter than this tower's at those temperatures.

**The balance wins over published factors** (Andrew, Dec 3). The plant runs on the fleet's operating heat rates (HEAT_RATE) and its sourced
physics; no term is solved to hit a published factor. Its water per MWh at the design conditions (DESIGN) is set beside tier 1's factor for its
technology and cooling (TIER1) by tier1_comparison(), with the gap; design 0026 gives the likely reason for each.

All values are per step, at the step's rates: MW and m3 s-1. Sources: SOURCES and the comments; [A] marks an assumption.
"""
import math

import numpy as np

from waterledger_models import heat_rejection as hr
from waterledger_models import once_through as ot
from waterledger_models.gas import physics as gp

RHO, CP = 1000.0, 4186.0                 # kg m-3, J kg-1 K-1: the water Basin Ledger's reach heat balance uses (temperature.RHO_C), as once_through
KWH_BTU = hr.KWH_BTU
P_KPA = 101.325
GAL_M3 = ot.GAL_M3
GAL_MWH = 3600.0 * GAL_M3                # m3 s-1 per MW to gal/MWh


latent_heat = hr.latent_heat               # J kg-1 at t_c: FAO-56 Annex 3 Eq. 3-1, shared with the campus models' heat accounting


TECHNOLOGIES = ("steam", "cc", "ct", "engine")
FUELS = {"steam": ("coal", "gas", "oil", "nuclear"), "cc": ("gas", "oil"), "ct": ("gas", "oil"), "engine": ("gas", "oil")}
COOLING = {"steam": ("once_through", "tower", "pond", "dry"), "cc": ("once_through", "tower", "pond", "dry"), "ct": ("none",),
           "engine": ("dry", "tower")}

# Net heat rate, Btu/kWh HHV: the fleet's average operating heat rate in 2024, fuel for electricity over net generation by prime mover and fuel,
# EIA-923 2024 Page 1, utilities and independent power producers without combined heat and power, the basis of EIA's Electric Power Annual
# Table 8.1 (docs/methods/heat_ledger/fleet_heat_rates.py; a test holds the two equal). By fuel it gives Table 8.1's 2023 values within 2%.
# HHV: EIA's thermal factors are gross (Monthly Energy Review, Appendix A). It is the fleet's rate as run, part load included; the plant takes
# it as its full-load rate, and a turbine's or engine's part-load term (gas.physics) adds to it [A]. The combined cycle on oil rests on 1.4 TWh.
HEAT_RATE = {("steam", "coal"): 10775.0, ("steam", "gas"): 11103.0, ("steam", "oil"): 11421.0, ("steam", "nuclear"): 10445.0,
             ("cc", "gas"): 7168.0, ("cc", "oil"): 8638.0, ("ct", "gas"): 11352.0, ("ct", "oil"): 13544.0,
             ("engine", "gas"): 9394.0, ("engine", "oil"): 10227.0}
# Share of fuel heat lost before the condenser and the busbar. Steam boilers: stack loss (1 - boiler efficiency; USGS SIR 2013-5188 Table 3,
# p. 20: bituminous 89.0%, natural gas 86.0%, residual oil 89.2%) plus equipment loss, 2% of total heat (Eq. 2, p. 18). Nuclear has no stack,
# only the 2%. A combined cycle's is NETL B31A's: 1 - (condenser 390.6 + gross 740) / 1,354.9 MW HHV (Rev. 4a, Exhibits 5-9 and 5-16).
STACK_SHARE = {"coal": 0.13, "gas": 0.16, "oil": 0.128, "nuclear": 0.02, "cc": 1.0 - (390.6 + 740.0) / 1354.9}
# Auxiliary load over gross: NETL Rev. 4a B11A (subcritical coal, 37.5 of 688 MW) and B31A (13.6 of 740); turbines and engines gas.physics'
# central aux_share; gas and oil steam and nuclear [A] (no primary source found for nuclear station service).
AUX_SHARE = {("steam", "coal"): 37.5 / 688.0, ("steam", "gas"): 0.03, ("steam", "oil"): 0.03, ("steam", "nuclear"): 0.04,
             ("cc", "gas"): 13.6 / 740.0, ("cc", "oil"): 13.6 / 740.0, ("ct", "gas"): 0.01, ("ct", "oil"): 0.01, ("engine", "gas"): 0.02,
             ("engine", "oil"): 0.02}
CC_STEAM_SHARE = 263.0 / 740.0           # a combined cycle's steam turbine over gross output (NETL B31A: 263 of 740 MW)
ENGINE_JACKET = 0.325                    # an engine's jacket and lube oil heat over its losses, to its cooling (gas.physics jacket_share, central) [A]
# Efficiency lost per K of the condenser's cooling water, relative. Nuclear: about 0.45% of output per K at fixed reactor heat, which is the
# relative efficiency loss (Durmayaz and Sogut 2006, Int. J. Energy Res. 30:799, abstract; Attia 2015, Ann. Nucl. Energy 80:371, 0.444% per C
# over 15-30 C). Fossil steam: Henry and Pratson 2016 (ES&T 50:9764) measured 0.05-0.11 percentage points of efficiency per C of intake on
# once-through units, about 0.15-0.3% relative at 35% (as Meng and Sanders 2019 report it, not read in the original): 0.0025 [A within it].
BETA = {"nuclear": 0.0045, "coal": 0.0025, "gas": 0.0025, "oil": 0.0025}
# Dry cooling: the turbine's back-pressure alarm, 7.0 inHgA (EPRI 1007688, 2005, pp. 3-3 and 3-4; trip at 8.0), whose saturation temperature
# is about 63.7 C (23.7 kPa, steam tables); design ITD about 45 F, 25 K (Maulbetsch and DiFilippo 2006, CEC-500-2006-034, p. 14).
ALARM_C = 63.7

# Defaults, each a parameter a configuration can set.
DEFAULTS = {
    "choke_k": 10.0,             # K below design past which colder water gains nothing (the last stage chokes) [A]
    "approach_k": 5.55,          # tower: cold water above the wet-bulb (Miara et al. 2017 SI, TP2M)
    "range_k": 10.0,             # tower: hot water above cold [A]
    "lg": 1.2,                   # tower: water over air mass flow [A: power plant towers run about 1-1.5]
    "drift": 0.000125,           # tower: drift over circulating flow (heat_rejection.EQUIPMENT's central: EPA WaterSense, AP-42 13.4)
    "itd_k": 25.0,               # dry: condensing temperature above the dry-bulb at design (Maulbetsch and DiFilippo 2006, p. 14)
    "alarm_c": ALARM_C,          # dry: condensing temperature at the back-pressure alarm (EPRI 1007688)
    "evap_scale": 1.0,           # scale on the cooling's evaporative share [A: 1, the physics as sourced]
    "coc": 4.5,                  # tower: cycles of concentration (Miara et al. 2017 SI: 4.5, range 2-10)
    "rise_k": 10.0,              # once-through and pond: the condenser's design rise, K [A]
    "process_gal_mwh": 0.0,      # non-cooling consumption, gal/MWh: coal steam 66.7 (SOURCES), others 0
    "pond_coc": 4.0,             # pond: cycles of concentration it is held to (ponds.physics default) [A]
    "pond_min_share": 0.3,       # pond: lowest workable volume over the operating volume (ponds.physics default) [A]
    "area_m2": math.nan,         # pond: surface area, m2 (required for a pond)
    "depth_m": math.nan,         # pond: mean depth at the operating volume, m (required for a pond)
    "pump_margin": 1.0,          # once-through and pond: circulating pumps' capacity over the design full-load flow [A]
    "max_rise_share": 1.5,       # once-through: the most rise the condenser takes, over its design rise, when the pumps or the river can't
                                 # give more flow (its tubes' and back pressure's bound) [A]
    "max_river_share": 1.0,      # share of the river's flow the plant may withdraw [A]; Miara et al. 2017 cap at 0.7
    "permit_rise_k": math.inf,   # once-through: permitted rise of the outfall over the intake, K [A: a permit's; none by default]
    "wind_ms": 10.0 / ot.MPH_PER_MS,   # once-through and pond: wind when none is set (once_through.RANGES' middle, 10 mph)
}
PROCESS_COAL = 57.5 + 9.2               # gal/MWh: FGD makeup and boiler makeup, NETL Baseline Rev. 4a B11A (Exhibit 4-24); not cooling, so dry too
# The design point: ISO air, the reference NETL's balances and gas.physics' NETL check use; intake water at the air's temperature [A]; full load.
DESIGN = {"tdb": 15.0, "rh": 60.0, "intake_c": 15.0, "wind_ms": 10.0 / ot.MPH_PER_MS}

# The published factors by technology and cooling that tier 1 has used, gal/MWh (consumed, withdrawn): Macknick et al. 2012 medians (Table 2
# consumption, Table 3 withdrawal), for the comparison (tier1_comparison). Steam on oil takes the gas steam row, as tier 1 maps petroleum; a
# combined cycle on oil the gas one's. The dry rows for steam are tier 1's [A]. Turbines and engines have no row (Macknick et al. have none).
TIER1 = {
    ("nuclear", "once"): (269, 44350), ("nuclear", "tower"): (672, 1101), ("nuclear", "pond"): (610, 7050),
    ("coal", "once"): (250, 36350), ("coal", "tower"): (687, 1005), ("coal", "pond"): (545, 12225),
    ("ngcc", "once"): (100, 11380), ("ngcc", "tower"): (205, 255), ("ngcc", "pond"): (240, 5950), ("ngcc", "dry"): (2, 2),
    ("gas_steam", "once"): (240, 35000), ("gas_steam", "tower"): (826, 1203), ("gas_steam", "pond"): (545, 12225),
    ("coal", "dry"): (2, 2), ("gas_steam", "dry"): (2, 2), ("nuclear", "dry"): (2, 2),
}

# Macknick et al. 2012's ranges for the same rows, gal/MWh: ((min, median, max) consumed (Table 2), (min, median, max) withdrawn (Table 3)), as
# printed (iopscience.iop.org/article/10.1088/1748-9326/7/4/045802, read Dec 4, 2026). A reference check only (Andrew, Dec 4: balance values
# everywhere, Macknick kept as a reference, never a source and never fitted to; reference_check()). Rows Macknick doesn't print take the row
# tier 1 took [A]: gas steam ponds the generic coal pond's, steam on dry cooling the NGCC dry row's.
MACKNICK = {
    ("nuclear", "tower"): ((581, 672, 845), (800, 1101, 2600)), ("nuclear", "once"): ((100, 269, 400), (25000, 44350, 60000)),
    ("nuclear", "pond"): ((560, 610, 720), (500, 7050, 13000)),
    ("coal", "tower"): ((480, 687, 1100), (500, 1005, 1200)), ("coal", "once"): ((100, 250, 317), (20000, 36350, 50000)),
    ("coal", "pond"): ((300, 545, 700), (300, 12225, 24000)),
    ("ngcc", "tower"): ((130, 205, 300), (150, 255, 283)), ("ngcc", "once"): ((20, 100, 100), (7500, 11380, 20000)),
    ("ngcc", "pond"): ((240, 240, 240), (5950, 5950, 5950)), ("ngcc", "dry"): ((0, 2, 4), (0, 2, 4)),
    ("gas_steam", "tower"): ((662, 826, 1170), (950, 1203, 1460)), ("gas_steam", "once"): ((95, 240, 291), (10000, 35000, 60000)),
    ("gas_steam", "pond"): ((300, 545, 700), (300, 12225, 24000)),
    ("coal", "dry"): ((0, 2, 4), (0, 2, 4)), ("gas_steam", "dry"): ((0, 2, 4), (0, 2, 4)), ("nuclear", "dry"): ((0, 2, 4), (0, 2, 4)),
}

SOURCES = {
    "heat_rate": "EIA-923 2024 Page 1, fuel for electricity over net generation by prime mover and fuel, sectors 1-2 (EIA EPA Table 8.1's basis)",
    "stack_share": "USGS SIR 2013-5188 (Diehl et al.), Table 3 boiler efficiencies and Eq. 2 equipment loss; NETL Baseline Rev. 4a B31A",
    "aux_share": "NETL Baseline Rev. 4a B11A and B31A; gas.physics; others [A]",
    "beta": "Durmayaz and Sogut 2006; Attia 2015 (nuclear); Henry and Pratson 2016 via Meng and Sanders 2019 (fossil) [A within it]",
    "latent_heat": "FAO-56 Annex 3 Eq. 3-1",
    "tower_split": "air-side heat and mass balance, saturated exit air (Merkel 1925; Leung and Moore 1971, as USGS SIR 2013-5188 Eq. 8)",
    "forced_evaporation": "USGS SIR 2013-5188 Eqs. 10-20, Ward (1980) wind function (once_through)",
    "process_water": "NETL Baseline Rev. 4a Exhibit 4-24 (B11A: FGD 57.5, boiler makeup 9.2 gal/MWh); NETL DOE/NETL-402/080108 Fig. 4-2",
    "dry_limit": "EPRI 1007688 (2005) pp. 3-3, 3-4; Maulbetsch and DiFilippo 2006 p. 14",
    "tier1": "Macknick et al. 2012 Tables 2 and 3 medians (docs/methods/power_water/states.py MK), for comparison only",
}


# ---------- psychrometrics and surfaces ----------
def _es_kpa(t):
    return 0.6112 * math.exp(17.62 * t / (243.12 + t))


def _w(e_kpa, p_kpa=P_KPA):
    return 0.622 * e_kpa / (p_kpa - e_kpa)


def _h(t, w):
    return 1.006 * t + w * (2501.0 + 1.86 * t)        # kJ per kg of dry air (ASHRAE Fundamentals)


def _t_sat_from_h(h, p_kpa=P_KPA):
    lo, hi = -40.0, 100.0
    for _ in range(60):
        m = 0.5 * (lo + hi)
        if _h(m, _w(_es_kpa(m), p_kpa)) < h:
            lo = m
        else:
            hi = m
    return 0.5 * (lo + hi)


def tower_split(tdb, rh, p, p_kpa=P_KPA):
    """The share of a tower's heat that leaves as latent heat, before evap_scale, and the air's exit temperature, C (module docstring)."""
    w_in = _w(_es_kpa(tdb) * min(max(rh, 0.0), 100.0) / 100.0, p_kpa)
    dh = p["lg"] * CP / 1000.0 * p["range_k"]
    t_out = _t_sat_from_h(_h(tdb, w_in) + dh, p_kpa)
    w_out = _w(_es_kpa(t_out), p_kpa)
    return (w_out - w_in) * (2501.0 - 2.361 * t_out) / dh, t_out


def surface_coefficient(t_c, wind_ms):
    """(W m-2 K-1, evaporative share): the heat a water surface sheds per K above its natural temperature t_c, and the share of it that leaves
    as evaporation, by the linearized balance once_through uses (USGS SIR 2013-5188 Eqs. 12-20, Ward's wind function)."""
    f = 7.0e-8 * wind_ms * ot.MPH_PER_MS
    de = ot._es(t_c + 0.5) - ot._es(t_c - 0.5)
    d_e, d_c, d_r = 585.0 * f * de, 585.0 * f * ot.BOWEN, 4 * ot.EMIS * ot.SIGMA * (t_c + 273.15) ** 3
    return (d_e + d_c + d_r) * 41868.0, d_e / (d_e + d_c + d_r)


# ---------- the plant ----------
def check(technology, fuel, cooling):
    if technology not in TECHNOLOGIES:
        raise ValueError(f"technology must be one of {TECHNOLOGIES}")
    if fuel not in FUELS[technology]:
        raise ValueError(f"{technology} fuels are {FUELS[technology]}, not {fuel!r}")
    if cooling not in COOLING[technology]:
        raise ValueError(f"{technology} cooling is one of {COOLING[technology]}, not {cooling!r}")


def steam_share(technology, cooling):
    """Share of output the water-side efficiency term applies to (module docstring, item 2)."""
    if technology == "steam":
        return 1.0
    if technology == "cc" and cooling in ("once_through", "pond"):
        return CC_STEAM_SHARE
    return 0.0


def tier1_key(technology, fuel, cooling):
    """The TIER1 row for a plant, or None."""
    kind = {"coal": "coal", "nuclear": "nuclear", "gas": "gas_steam", "oil": "gas_steam"}[fuel] if technology == "steam" else (
        "ngcc" if technology == "cc" else None)
    key = (kind, {"once_through": "once"}.get(cooling, cooling))
    return key if key in TIER1 else None


def parameters(technology, fuel, cooling, capacity_mw, given=None):
    """A plant's parameters: the sourced and assumed defaults, gas.physics' air-side relations for turbines and engines, and the overrides in
    `given` (a `design` dict among them replaces DESIGN's values)."""
    check(technology, fuel, cooling)
    given = dict(given or {})
    design = {**DESIGN, **(given.pop("design", None) or {})}
    p = {**DEFAULTS, "technology": technology, "fuel": fuel, "cooling": cooling, "capacity_mw": float(capacity_mw),
         "heat_rate": HEAT_RATE[(technology, fuel)], "aux_share": AUX_SHARE[(technology, fuel)],
         "stack_share": STACK_SHARE["cc" if technology == "cc" else fuel], "steam_share": steam_share(technology, cooling),
         "beta": BETA[fuel] if technology == "steam" else BETA["gas"],
         "process_gal_mwh": PROCESS_COAL if (technology, fuel) == ("steam", "coal") else 0.0,
         "flow_design": math.inf}
    if technology in ("cc", "ct", "engine"):
        g = gp.central_parameters(technology, gp.DESIGNS[technology][0])
        p.update({k: g[k] for k in ("derate_wet", "derate_dry", "hr_slope", "part_load_half")})
    else:
        p.update({"derate_wet": 0.0, "derate_dry": 0.0, "hr_slope": 0.0, "part_load_half": 0.0})
    unknown = set(given) - set(p)
    if unknown:
        raise ValueError(f"unknown parameters: {sorted(unknown)}")
    if cooling == "pond" and not (given.get("area_m2", 0) > 0 and given.get("depth_m", 0) > 0):
        raise ValueError("a pond needs its area_m2 and depth_m")
    p.update({k: float(v) for k, v in given.items()})
    p["design"] = design
    twb = float(hr.wet_bulb(np.array([design["tdb"]]), np.array([design["rh"]]))[0])
    p["t_design"] = design["intake_c"] if cooling in ("once_through", "pond") else (twb + p["approach_k"] if cooling == "tower" else design["tdb"])
    # the condenser's heat and flow at design, full load: dry cooling's limit and the circulating pumps scale from them
    w = conditions(p, design["tdb"], design["rh"], design["intake_c"], wind_ms=design["wind_ms"])
    q = energy(p, p["capacity_mw"], 1.0, 1.0, p["capacity_mw"])["cooling"]
    p["q_design"] = q
    p["flow_design"] = q * 1e6 / (RHO * CP * p["rise_k"])
    if cooling == "pond":                     # the pond at design runs above its natural temperature: that is its design medium
        p["t_design"] = _medium(p, w, q)
    return p


def design_water(p):
    """The plant's water per MWh at full load at its design point, gal/MWh: {"consumed", "withdrawn", "circulation", "share", "plant_only"}
    (share: the cooling's latent share of its heat; plant_only: the consumption less the evaporation a once-through return's heat drives
    downstream, which is the plant's non-cooling water; the consumption itself for the other coolings. A pond's consumption here is the
    forced evaporation alone, never the pond's natural evaporation)."""
    d = p["design"]
    w = conditions(p, d["tdb"], d["rh"], d["intake_c"], wind_ms=d["wind_ms"])
    r = step(p, p["capacity_mw"], w)
    per_mwh = lambda m3s: m3s * GAL_MWH / r["output"]      # noqa: E731
    downstream = r["evaporation"] if p["cooling"] == "once_through" else 0.0
    return {"consumed": per_mwh(r["consumption"]), "withdrawn": per_mwh(r["withdrawal"]), "circulation": per_mwh(r["circulation"]),
            "share": r["share"], "plant_only": per_mwh(r["consumption"] - downstream)}


def heat_limit(p):
    """The most water per MWh the plant's heat can evaporate at its design point, gal/MWh: all of the condenser's heat leaving as latent heat
    (a latent share of 1), plus drift and non-cooling water. No annual climate in the U.S. drives a tower's share to 1: the hottest, driest
    (24 C and 30%, about Phoenix's year) gives 0.88, which leaves room for warm water's efficiency loss and part load. Tier 1 flags a plant
    report above it (docs/methods/power_water/states.py, design 0026)."""
    d = design_water(p)
    if d["share"] <= 0:
        return d["consumed"]
    fixed = p["process_gal_mwh"] + (p["drift"] * d["circulation"] if p["cooling"] == "tower" else 0.0)
    return (d["consumed"] - fixed) / d["share"] + fixed


def tier1_comparison(pond=None):
    """Each plant with a tier-1 row, its balance at the design point beside the published factor: a list of dicts with technology, fuel,
    cooling, consumed and withdrawn (the balance), circulation (the condenser's flow), share (the cooling's latent share), tier1_consumed and
    tier1_withdrawn, and the gaps (balance over factor, minus 1). A pond's withdrawal is its makeup; tier 1's pond factors mix plants that
    report makeup with plants that report circulation (design 0026), so the circulation is given beside it. `pond` sets the pond's area and
    depth (default 4 km2, 4 m; its forced evaporation doesn't depend on them at the design point's natural temperature)."""
    rows = []
    for t in TECHNOLOGIES:
        for f in FUELS[t]:
            for c in COOLING[t]:
                key = tier1_key(t, f, c)
                if key is None:
                    continue
                p = parameters(t, f, c, 500.0, (pond or {"area_m2": 4e6, "depth_m": 4.0}) if c == "pond" else None)
                d = design_water(p)
                tc, tw = TIER1[key]
                rows.append({"technology": t, "fuel": f, "cooling": c, "consumed": d["consumed"], "withdrawn": d["withdrawn"],
                             "circulation": d["circulation"], "share": d["share"], "tier1_consumed": float(tc), "tier1_withdrawn": float(tw),
                             "consumed_gap": d["consumed"] / tc - 1.0, "withdrawn_gap": d["withdrawn"] / tw - 1.0})
    return rows


def _position(x, lo, hi):
    return "inside" if lo <= x <= hi else ("below" if x < lo else "above")


def reference_check(pond=None):
    """The balance's water per MWh at its design point beside Macknick et al.'s range for the same row (MACKNICK; Andrew, Dec 4: a reference
    check, which never changes a number). One dict per plant with a tier-1 row and per quantity ("consumed", "withdrawn"):

      full        the balance's value: a once-through plant's includes the downstream evaporation its return's heat drives; a pond's is the
                  forced evaporation only, since the natural evaporation needs the pond's own area (tier 1 keeps Macknick's median, which
                  counts it, for ponds: `tier1`)
      plant_only  like for like with Macknick's plant reports: once-through without the downstream evaporation; the same as full otherwise
                  (withdrawal is all at the intake)
      tier1       what tier 1 uses: full, or Macknick's median for ponds
      mk_min, mk_median, mk_max, position (of plant_only: inside, below or above), gap (plant_only / median - 1), full_position
    """
    rows = []
    for c in tier1_comparison(pond):
        t, f, cool = c["technology"], c["fuel"], c["cooling"]
        key = tier1_key(t, f, cool)
        p = parameters(t, f, cool, 500.0, (pond or {"area_m2": 4e6, "depth_m": 4.0}) if cool == "pond" else None)
        d = design_water(p)
        for i, q in enumerate(("consumed", "withdrawn")):
            lo, med, hi = MACKNICK[key][i]
            full = d[q]
            only = d["plant_only"] if q == "consumed" else full
            rows.append({"technology": t, "fuel": f, "cooling": cool, "macknick_row": "/".join(key), "quantity": q, "full": full,
                         "plant_only": only, "tier1": float(med) if cool == "pond" else full, "mk_min": float(lo), "mk_median": float(med),
                         "mk_max": float(hi), "position": _position(only, lo, hi), "full_position": _position(full, lo, hi),
                         "gap": only / med - 1.0 if med else math.inf})
    return rows


def conditions(p, tdb, rh, intake_c, river=math.inf, wind_ms=None, volume=None, dt=3600.0, permit_c=math.inf, withdrawal_limit=math.inf,
               consumption_limit=math.inf, p_kpa=P_KPA):
    """A step's conditions as the physics reads them."""
    split = tower_split(float(tdb), float(rh), p, p_kpa)[0] if p["cooling"] == "tower" else math.nan     # once a step: the weather's alone
    return {"tdb": float(tdb), "rh": float(rh), "twb": float(hr.wet_bulb(np.array([tdb]), np.array([rh]))[0]), "intake_c": float(intake_c),
            "split": split,
            "river": float(river), "wind_ms": float(p["wind_ms"] if wind_ms is None else wind_ms),
            "volume": float(p["area_m2"] * p["depth_m"] if volume is None else volume), "dt": float(dt), "permit_c": float(permit_c),
            "withdrawal_limit": float(withdrawal_limit), "consumption_limit": float(consumption_limit), "p_kpa": float(p_kpa)}


def efficiency_factor(p, t_medium):
    """The plant's efficiency over its design efficiency from the water side (module docstring, item 2)."""
    return 1.0 - p["beta"] * p["steam_share"] * max(t_medium - p["t_design"], -p["choke_k"])


def air_side(p, tdb):
    """(capacity factor, heat rate factor) from the air: gas.physics' derate and heat rate slope above its T_REF; the dry derate for a dry-cooled
    combined cycle, the wet one otherwise (design 0014)."""
    t = p["technology"]
    if t == "steam":
        return 1.0, 1.0
    dt = max(tdb - gp.T_REF[t], 0.0)
    derate = p["derate_dry"] if (t == "cc" and p["cooling"] == "dry") else p["derate_wet"]
    return max(1.0 - derate * dt, 0.0), 1.0 + p["hr_slope"] * dt


def energy(p, net_mw, eff, hr_air, capacity_now):
    """Fuel and its split for `net_mw`, MW: fuel, gross, aux, stack, cooling (the condenser's or jacket's heat)."""
    t = p["technology"]
    load = min(net_mw / capacity_now, 1.0) if capacity_now > 0 else 1.0
    fuel = net_mw * p["heat_rate"] * hr_air * (1.0 + p["part_load_half"] * (1.0 - load) / 0.5) / eff / KWH_BTU
    gross = net_mw / (1.0 - p["aux_share"])
    if t in ("steam", "cc"):
        stack = p["stack_share"] * fuel
        cooling = fuel - gross - stack
    elif t == "ct":
        stack, cooling = fuel - gross, 0.0
    else:                                     # an engine: its jacket heat to the tower or the radiators, the rest out the exhaust
        cooling = ENGINE_JACKET * (fuel - gross)
        stack = fuel - gross - cooling
    return {"fuel": fuel, "gross": gross, "aux": gross - net_mw, "stack": stack, "cooling": cooling}


def cool(p, q_mw, w):
    """Water and heat for q_mw of condenser heat, with the makeup the step allows (w["withdrawal_limit"], for the pond's storage): a dict of
    m3 s-1, MW and C, with "short" true where a pond can't keep its lowest volume."""
    c, tin = p["cooling"], w["intake_c"]
    out = {"withdrawal": 0.0, "evaporation": 0.0, "drift": 0.0, "return": 0.0, "dstorage": 0.0, "circulation": 0.0, "latent": 0.0,
           "sensible": 0.0, "air": q_mw, "return_c": tin, "outfall_c": tin, "pond_c": math.nan, "share": 0.0, "short": False}
    q = q_mw * 1e6
    if c == "pond":
        out["pond_c"] = tin
    if c in ("dry", "none") or q <= 0:
        return out
    if c == "tower":
        share = w["split"] * p["evap_scale"]
        cold = w["twb"] + p["approach_k"]
        lat = latent_heat(cold + 0.5 * p["range_k"])          # at the water's mean temperature in the fill [A]
        evap = share * q / (RHO * lat)
        circ = q / (RHO * CP * p["range_k"])
        drift = p["drift"] * circ
        blow = max(evap / (p["coc"] - 1.0) - drift, 0.0)
        latent, sensible = evap * RHO * lat, RHO * CP * blow * (cold - tin)
        return {**out, "withdrawal": evap + drift + blow, "evaporation": evap, "drift": drift, "return": blow, "circulation": circ,
                "latent": latent / 1e6, "sensible": sensible / 1e6, "air": (q - latent - sensible) / 1e6, "return_c": cold, "outfall_c": cold,
                "share": share}
    k, share = surface_coefficient(tin, w["wind_ms"])
    k, share = float(k), float(share) * p["evap_scale"]
    if c == "once_through":
        # the pumps run at the flow that holds the design rise, as far as they and the river allow; past that the rise grows, up to what the
        # permit allows, and past that the heat can't leave (short)
        allowed = min(p["permit_rise_k"], w["permit_c"] - tin, p["max_rise_share"] * p["rise_k"])
        cap = min(p["flow_design"] * p["pump_margin"], w["withdrawal_limit"])
        if allowed <= 0 or cap <= 0:
            return {**out, "short": True}
        flow = max(min(q / (RHO * CP * p["rise_k"]), cap), q / (RHO * CP * allowed))
        short = flow > cap * (1 + 1e-12)
        rise = q / (RHO * CP * flow)
        lat = latent_heat(tin)                                  # downstream, at the natural water's temperature, where the balance is linearized
        evap = share * q / (RHO * lat)
        latent = evap * RHO * lat
        ret = flow - evap
        return {**out, "withdrawal": flow, "evaporation": evap, "return": ret, "circulation": flow, "latent": latent / 1e6,
                "sensible": (q - latent) / 1e6, "air": 0.0, "return_c": tin + (q - latent) / (RHO * CP * ret), "outfall_c": tin + rise,
                "share": share, "short": short}
    # pond
    t_p = tin + q / (k * p["area_m2"])
    lat = latent_heat(t_p)
    evap = share * q / (RHO * lat)
    blow = evap / (p["pond_coc"] - 1.0)
    v_op, v_min = p["area_m2"] * p["depth_m"], p["pond_min_share"] * p["area_m2"] * p["depth_m"]
    refill = max(v_op - w["volume"], 0.0) / w["dt"]
    makeup = min(evap + blow + refill, w["withdrawal_limit"])
    if makeup >= evap + blow:
        ds = makeup - evap - blow
    elif makeup >= evap:                                       # blowdown gives way first (design 0024)
        blow, ds = makeup - evap, 0.0
    else:                                                      # then the pond draws down
        blow, ds = 0.0, makeup - evap
    short = w["volume"] + ds * w["dt"] < v_min - 1e-9
    latent, sensible = evap * RHO * lat, RHO * CP * (blow + ds) * (t_p - tin)
    return {**out, "withdrawal": makeup, "evaporation": evap, "return": blow, "dstorage": ds, "circulation": q / (RHO * CP * p["rise_k"]),
            "latent": latent / 1e6, "sensible": sensible / 1e6, "air": (q - latent - sensible) / 1e6, "return_c": t_p, "outfall_c": t_p,
            "pond_c": t_p, "share": share, "short": short}


def _medium(p, w, q_mw):
    if p["cooling"] == "pond":
        return w["intake_c"] + q_mw * 1e6 / (float(surface_coefficient(w["intake_c"], w["wind_ms"])[0]) * p["area_m2"])
    if p["cooling"] == "tower":
        return w["twb"] + p["approach_k"]
    if p["cooling"] == "once_through":
        return w["intake_c"]
    return w["tdb"]


def at(p, w, net_mw, cap_air, hr_air):
    """Everything at `net_mw` of output: the efficiency factor (solved with the pond's temperature, which depends on the heat), the energy
    split, the cooling, and whether the water allows it ("ok")."""
    q = p["q_design"] * net_mw / p["capacity_mw"]
    for _ in range(30):                       # fixed point: the pond's temperature sets the efficiency, which sets the heat
        eff = efficiency_factor(p, _medium(p, w, q))
        e = energy(p, net_mw, eff, hr_air, p["capacity_mw"] * cap_air * eff)
        if abs(e["cooling"] - q) <= 1e-12 * max(1.0, q):
            break
        q = e["cooling"]
    pm, ptl = process_water(p, net_mw)
    room = min(w["withdrawal_limit"], p["max_river_share"] * w["river"])
    o = cool(p, e["cooling"], {**w, "withdrawal_limit": max(room - pm, 0.0)})
    consumption = o["evaporation"] + o["drift"] + pm
    withdrawal = o["withdrawal"] + pm
    ok = (not o["short"] and consumption <= w["consumption_limit"] * (1 + 1e-12) + 1e-15
          and withdrawal <= room * (1 + 1e-12) + 1e-15)
    return {"eff": eff, **e, **o, "process": pm, "process_latent": ptl, "consumption": consumption, "withdrawal": withdrawal, "ok": ok}


def process_water(p, net_mw):
    """Non-cooling consumption, m3 s-1, and its latent heat, MW, at the flue gas's [A: the intake water's] temperature."""
    m3s = p["process_gal_mwh"] * net_mw / GAL_MWH
    return m3s, m3s * RHO * latent_heat(25.0) / 1e6


def _bisect(fn, hi, iterations=60):
    """The largest x in [0, hi] with fn(x) true, fn monotone (true below some x)."""
    if fn(hi):
        return hi
    lo = 0.0
    for _ in range(iterations):
        mid = 0.5 * (lo + hi)
        if fn(mid):
            lo = mid
        else:
            hi = mid
    return lo


def thermal_capacity(p, w):
    """MW the plant can make this step from the air side, the efficiency term and dry cooling's back pressure, before any water limit; and
    the air's factors."""
    cap_air, hr_air = air_side(p, w["tdb"])
    full = p["capacity_mw"] * cap_air
    cap = _bisect(lambda x: x <= full * at(p, w, x, cap_air, hr_air)["eff"] + 1e-9, full)
    if p["cooling"] == "dry" and p["technology"] in ("steam", "cc"):
        q_max = p["q_design"] * max(p["alarm_c"] - w["tdb"], 0.0) / p["itd_k"]
        cap = _bisect(lambda x: at(p, w, x, cap_air, hr_air)["cooling"] <= q_max * (1 + 1e-12), cap)
    return cap, cap_air, hr_air


def step(p, demand_mw, w):
    """One step: the dispatch `demand_mw` against what the air, the efficiency and the water allow. A dict of MW, m3 s-1 and C:
    output, derated (demand above the thermal capacity), curtailed (demand the water couldn't carry), available (MW the plant could make,
    water limits included), thermal (MW before water limits), and at()'s terms for the output."""
    cap, cap_air, hr_air = thermal_capacity(p, w)
    available = _bisect(lambda x: at(p, w, x, cap_air, hr_air)["ok"], cap)
    demand = max(float(demand_mw), 0.0)
    out = min(demand, available)
    r = at(p, w, out, cap_air, hr_air)
    return {**r, "output": out, "derated": max(demand - cap, 0.0), "curtailed": max(min(demand, cap) - out, 0.0), "available": available,
            "thermal": cap, "heat_to_air": r["aux"] + r["air"]}


# ---------- the derating curves, for comparison (design 0026) ----------
def van_vliet_once_through(river_m3s, water_c, heat_per_mwh, max_c, max_rise_k, share=1.0):
    """Usable capacity of a once-through plant, MW: van Vliet et al. 2012 SI Eq. 3b (Koch and Vogele 2009), KWmax = min(share x Q, q) x rho x
    c_p x D / heat to water per unit electricity, D = max(min(T_max - T_w, dT_max), 0), with the efficiency held (lambda = 1). heat_per_mwh is
    their (1 - eta) / eta x (1 - alpha): MW of heat to the water per MW of output."""
    d = max(min(max_c - water_c, max_rise_k), 0.0)
    return share * river_m3s * RHO * CP * d / 1e6 / heat_per_mwh


def miara_efficiency_loss(t_inlet):
    """TP2M's relative steam-cycle efficiency loss at condenser inlet temperature t_inlet, C (Miara et al. 2017 SI): X1 (T - 10)^2 + X2 (T - 10),
    X1 = 0.0165, X2 = 0.1604, in percent [as the SI is read: units not printed], applied above 20 C; 0 at or below."""
    dt = t_inlet - 10.0
    return np.where(t_inlet > 20.0, (0.0165 * dt * dt + 0.1604 * dt) / 100.0, 0.0)
