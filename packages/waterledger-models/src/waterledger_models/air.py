"""Air emissions from water users (design 0029, tier 1, round 1): what an on-site gas plant's stacks emit, hour by hour, from the fuel it burns.

The point (Andrew, Dec 9, 2026) is that on-site gas engines, turbines or fuel cells are never modeled as a water win with nothing counted
against them: the same run that gives a plant's water gives its air. Factors are per MMBtu of fuel (HHV), on the fuel the plant reports each
hour, set by technology and control (set, not sampled: each carries its source and can be overridden). Every factor is AP-42's for natural gas
unless stated.

  Turbines (`ct`, `cc`): AP-42 Tables 3.1-1, 3.1-2a and 3.1-3 (April 2000). NOx and CO by combustion control: lean premix (dry low-NOx, `dln`)
      or water-steam injection (`water`). SCR removes 90% of the NOx, the top of AP-42's 65-90% for an SCR in good order (sec. 3.1.4.3,
      p. 3.1-6) [A].
  Engines: 4-stroke lean burn, AP-42 Table 3.2-2 (July 2000), at 90-105% load [A: the type of the large gas gensets now proposed]. Engine-out
      NOx is NSPS JJJJ's 82 ppm at 15% O2 (non-emergency, >= 500 hp, made after July 1, 2010; 40 CFR 60 Subpart JJJJ, Table 1): new engines are
      certified and tuned to it, and AP-42's 4.08 lb/MMBtu describes a pre-2000 fleet that couldn't be sold today [A]. This is the one place a
      standard sets a number, as the engine's build specification. SCR removes 90% ("as high as 90 percent", sec. 3.2.4.2, p. 3.2-5) [A]; an
      oxidation catalyst removes 90% of the CO (4-stroke lean burn, p. 3.2-5). AP-42 gives no formaldehyde reduction for the catalyst, so
      formaldehyde stays uncontrolled, an upper bound.
  Fuel cells (solid oxide, design 0019): nothing burns. NOx, CO and VOC per MWh of output, the vendor's figures (Bloom Energy Server data
      sheets: NOx < 0.01, CO < 0.10, VOC < 0.02 lb/MWh) [S, vendor; to verify against the Feb 2026 sheet 0019 cites].

Carbon closes by construction. The fuel's carbon is 40 CFR 98 Table C-1's 53.06 kg CO2/MMBtu (natural gas) taken as carbon; CO, VOC (as
propane) and methane carry their carbon out of it, and CO2 is what is left. So the carbon out equals the carbon in every hour. Formaldehyde is
part of AP-42's VOC, not added to it.

NOx is reported as NO2 (AP-42's basis); particulate matter is filterable plus condensable, all of it taken as PM2.5 [A, AP-42's natural gas
particulate is under 1 um]. N2O, ammonia slip from SCR and lead are not reported.

Standards are context, never caps (the Nov 1 rule: a limit never changes a number). `standard()` gives the federal NOx (and engines' CO)
standard a new unit would face, to set beside the number: NSPS KKKKa for turbines started after Dec 13, 2024 (91 FR 43568, July 16, 2026), and
JJJJ for engines. A unit set to a control that cannot meet its standard keeps its number. ppm at 15% O2 converts to lb/MMBtu with EPA
Method 19's F-factor for natural gas (40 CFR 60 Appendix A-7: Fd 8,710 dscf/MMBtu, 385.3 scf per lb-mol at 68 F), which reproduces
KKKKa's own conversions.
"""
import numpy as np

LB_KG = 0.45359237
MMBTU_PER_MWH = 3.412142                   # MMBtu in a MWh
CO2_KG_PER_MMBTU = 53.06                   # natural gas, 40 CFR 98 Table C-1
C, O, H = 12.011, 15.999, 1.008
MW = {"co2": C + 2 * O, "co": C + O, "ch4": C + 4 * H, "voc": 3 * C + 8 * H, "no2": 14.007 + 2 * O}
CARBON_SHARE = {"co2": C / MW["co2"], "co": C / MW["co"], "ch4": C / MW["ch4"], "voc": 3 * C / MW["voc"]}   # VOC as propane
FUEL_CARBON_KG_PER_MMBTU = CO2_KG_PER_MMBTU * CARBON_SHARE["co2"]
FD_DSCF_PER_MMBTU = 8710.0                 # Method 19, Table 19-2, natural gas
SCF_PER_LBMOL = 385.3                      # Method 19, at 68 F and 1 atm

SPECIES = ("co2", "ch4", "nox", "co", "voc", "pm", "so2", "formaldehyde")
NAMES = {"co2": "carbon~dioxide", "ch4": "methane", "nox": "nitrogen~oxides", "co": "carbon~monoxide",
         "voc": "volatile~organic~compounds", "pm": "particulate~matter", "so2": "sulfur~dioxide", "formaldehyde": "formaldehyde"}
COMBUSTION = ("ct", "cc", "engine")
SCR_REMOVAL = 0.90                         # turbines AP-42 p. 3.1-6 (65-90%), engines p. 3.2-5 (as high as 90%) [A: the top]
OXCAT_CO_REMOVAL = 0.90                    # 4-stroke lean burn, AP-42 p. 3.2-5


def ppm_to_lb_per_mmbtu(ppm, molar_mass=MW["no2"]):
    """A concentration in ppm by volume, dry, at 15% O2, as lb per MMBtu of natural gas (Method 19's F-factor)."""
    return ppm * molar_mass / SCF_PER_LBMOL * 1e-6 * FD_DSCF_PER_MMBTU * 20.9 / (20.9 - 15.0)


# lb/MMBtu, natural gas, HHV. NOx and CO for turbines are by combustion control; an engine's NOx is engine-out.
TURBINE = {"nox": {"dln": 0.099, "water": 0.13}, "co": {"dln": 0.015, "water": 0.030},
           "ch4": 8.6e-3, "voc": 2.1e-3, "pm": 6.6e-3, "so2": 3.4e-3, "formaldehyde": 7.1e-4}
ENGINE = {"nox": ppm_to_lb_per_mmbtu(82.0), "co": 0.317, "ch4": 1.25, "voc": 0.118, "pm": 7.71e-5 + 9.91e-3, "so2": 5.88e-4,
          "formaldehyde": 5.28e-2}
FUEL_CELL_LB_PER_MWH = {"nox": 0.01, "co": 0.10, "voc": 0.02}
SOURCES = {
    "turbine": "AP-42 sec. 3.1 (4/00): Table 3.1-1 (NOx, CO by control), Table 3.1-2a (CH4, VOC, PM total; SO2 from note h's default), "
               "Table 3.1-3 (formaldehyde); natural gas, at high load",
    "engine": "AP-42 sec. 3.2 (7/00), Table 3.2-2, 4-stroke lean burn, 90-105% load (CO; CH4; VOC; PM filterable + condensable; SO2; "
              "formaldehyde); engine-out NOx: 40 CFR 60 Subpart JJJJ Table 1, 82 ppm at 15% O2 [A: built to it]",
    "fuel_cell": "Bloom Energy Server data sheets: NOx < 0.01, CO < 0.10, VOC < 0.02 lb/MWh [S, vendor]",
    "scr": "AP-42 p. 3.1-6 (turbines, 65-90%) and p. 3.2-5 (engines, as high as 90%) [A: 90%]",
    "oxidation_catalyst": "AP-42 p. 3.2-5 (CO, 90% for 4-stroke lean burn)",
    "co2": "40 CFR 98 Table C-1 (53.06 kg/MMBtu), less the carbon in CO, VOC and CH4",
}


def factors(technology, combustion="dln", scr=None, oxidation_catalyst=False):
    """lb/MMBtu of fuel (HHV) by species, CO2 excepted, for a combustion technology and its controls. combustion: "dln" or "water" (turbines;
    engines take "dln", meaning none). scr: None for the default (default_scr)."""
    if technology not in COMBUSTION:
        raise ValueError(f"emission factors per MMBtu are for {COMBUSTION}; fuel cells are per MWh (emissions())")
    scr = default_scr(technology) if scr is None else bool(scr)
    if technology == "engine":
        if combustion != "dln":
            raise ValueError("water injection is for combustion turbines")
        f = dict(ENGINE)
        if oxidation_catalyst:
            f["co"] *= 1.0 - OXCAT_CO_REMOVAL
    else:
        if combustion not in TURBINE["nox"]:
            raise ValueError("combustion must be 'dln' or 'water'")
        if oxidation_catalyst:
            raise ValueError("AP-42 gives no oxidation catalyst factor for gas turbines")
        f = {k: (v[combustion] if isinstance(v, dict) else v) for k, v in TURBINE.items()}
    if scr:
        f["nox"] *= 1.0 - SCR_REMOVAL
    return f


def default_scr(technology):
    """The least control that meets the unit's federal NOx standard [A]: SCR on a new turbine, whose dry low-NOx factor (0.099 lb/MMBtu) is
    above every KKKKa standard for new natural gas turbines; none on an engine, which JJJJ's engine-out standard covers."""
    return technology in ("ct", "cc")


def emissions(technology, fuel_mw, served_mw=0.0, combustion="dln", scr=None, oxidation_catalyst=False, overrides=None):
    """kg s-1 of each species (SPECIES) for the hour's fuel burned, MW HHV, and (fuel cells) net output served, MW. overrides: lb/MMBtu by
    species for a combustion unit, or lb/MWh for a fuel cell (a permit's own figures); CO2 can't be overridden: it is the carbon left over."""
    if "co2" in (overrides or {}):
        raise ValueError("CO2 is the fuel's carbon less the carbon in CO, VOC and CH4; it can't be overridden")
    unknown = set(overrides or {}) - set(SPECIES)
    if unknown:
        raise ValueError(f"unknown species: {sorted(unknown)}")
    fuel = np.asarray(fuel_mw, dtype=float)
    mmbtu_s = fuel * MMBTU_PER_MWH / 3600.0
    if technology == "fuel_cell":
        rates = {**FUEL_CELL_LB_PER_MWH, **(overrides or {})}
        mwh_s = np.asarray(served_mw, dtype=float) / 3600.0
        out = {k: rates.get(k, 0.0) * mwh_s * LB_KG for k in SPECIES if k != "co2"}
    else:
        f = {**factors(technology, combustion, scr, oxidation_catalyst), **(overrides or {})}
        out = {k: f[k] * mmbtu_s * LB_KG for k in SPECIES if k != "co2"}
    carbon = FUEL_CARBON_KG_PER_MMBTU * mmbtu_s - sum(out[k] * CARBON_SHARE[k] for k in ("co", "voc", "ch4"))
    out["co2"] = carbon / CARBON_SHARE["co2"]
    return {k: out[k] for k in SPECIES}


def carbon_out(e):
    """kg s-1 of carbon in an emissions() result, for the balance against the fuel's."""
    return sum(e[k] * CARBON_SHARE[k] for k in ("co2", "co", "voc", "ch4"))


# NSPS KKKKa Table 1, new natural gas turbines (ppm at 15% O2), by base-load heat input (MMBtu/h HHV), utilization and design efficiency.
# The part-load (< 70% of base load) and other special rows are not included.
def standard(technology, heat_input_mmbtu_h=None, utilization_above_45=True, design_efficiency=None):
    """The federal standard a new unit would face, as {"nox": (lb/MMBtu, ppm, citation)} (and "co" for engines): context beside the number,
    never applied to it. Turbines need their base-load heat input; at > 850 MMBtu/h and utilization of 45% or less, the design efficiency
    (a fraction) too. Fuel cells: {}."""
    if technology == "fuel_cell":
        return {}
    if technology == "engine":
        cite = "40 CFR 60 Subpart JJJJ, Table 1 (non-emergency natural gas, >= 500 hp, after July 1, 2010)"
        return {"nox": (ppm_to_lb_per_mmbtu(82.0), 82.0, cite), "co": (ppm_to_lb_per_mmbtu(270.0, MW["co"]), 270.0, cite)}
    if technology not in ("ct", "cc"):
        raise ValueError(f"technology must be one of {COMBUSTION + ('fuel_cell',)}")
    if heat_input_mmbtu_h is None:
        raise ValueError("a turbine's standard depends on its base-load heat input, MMBtu/h")
    q = float(heat_input_mmbtu_h)
    if q > 850.0:
        if utilization_above_45:
            ppm, row = 5.0, "> 850 MMBtu/h, utilization > 45%"
        else:
            if design_efficiency is None:
                raise ValueError("above 850 MMBtu/h at utilization of 45% or less, the standard depends on the design efficiency")
            ppm, row = (25.0, "> 850 MMBtu/h, utilization <= 45%, efficiency >= 38%") if design_efficiency >= 0.38 else \
                (9.0, "> 850 MMBtu/h, utilization <= 45%, efficiency < 38%")
    elif q > 50.0:
        ppm, row = (15.0, "50-850 MMBtu/h, utilization > 45%") if utilization_above_45 else (25.0, "50-850 MMBtu/h, utilization <= 45%")
    else:
        ppm, row = 25.0, "<= 50 MMBtu/h"
    return {"nox": (ppm_to_lb_per_mmbtu(ppm), ppm, f"40 CFR 60 Subpart KKKKa, Table 1 (new, natural gas, {row}; 91 FR 43568, July 16, 2026)")}
