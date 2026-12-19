"""Emergency diesel engines (design 0029, tier 1): what a campus's standby generators and its diesel fire pump burn and emit in the hours
they run.

A data center's emergency engines never run on price. They run in their tests and when the grid can't serve the campus, so a coupler sets
the hours: the generators' electricity asked (MW) and the fire pump's shaft power asked (MW). Each hour:

  generators: electricity = min(asked, units x unit_kw); unserved = the rest, reported, never filled
              engine (brake) power = electricity / alternator efficiency [A: 0.96]
  fire pump:  shaft power = min(asked, fire_pumps x fire_pump_kw), the engine's brake power; unserved = the rest
  fuel (HHV) = brake power x heat rate: AP-42's average brake-specific fuel consumption, 7,000 Btu/hp-hr (Sec. 3.4, Table 3.4-1, note e;
              Sec. 3.3, Table 3.3-1, note a), 9,387 Btu/kWh [A: at any load; tests at low load burn more per kWh]
  rejected heat = fuel - electricity - shaft power (radiator, exhaust, alternator), all to air: the engines are radiator-cooled and take
              no water [A]. Withdrawal, consumption and return are 0, stated.

Energy closes: fuel = electricity + shaft power + rejected heat, every hour, none negative.

Emissions are per kWh of the engine's brake output (g/kW-hr), the basis of the standards an engine is certified to:

  generators (emergency, not fire pumps, < 10 L per cylinder; 40 CFR 60.4205(b) -> 60.4202(a)(2), and (b)(2) above 2,237 kW): Tier 2,
      40 CFR 1039 appendix I, Table 2, kW > 560 (from model year 2006): NMHC + NOx 6.4, CO 3.5, PM 0.20 g/kW-hr. Model year 2007 or later,
      2011 or later above 2,237 kW (2007-2010 above 2,237 kW is Table 1 to Subpart IIII, not carried here).
  fire pump (40 CFR 60.4205(c), Table 4 to Subpart IIII): CO 3.5 and PM 0.20 g/kW-hr in every band from 130 kW; NMHC + NOx 4.0 for
      130 <= kW <= 560 (model year 2009 or later) and 6.4 above 560 kW (2008 or later). Below 130 kW, or earlier model years: a permit's
      factors (emission_factors), which this module doesn't carry.
  NOx is the whole NMHC + NOx standard [A: an upper bound; the standard doesn't split it, and permits take NOx at it], as NO2. PM is all
      PM2.5 [A, as air.py's; Tier 2 diesel PM is fine particulate].
  Per MMBtu of fuel, from AP-42 (uncontrolled engines [A]), by the engine's size: Sec. 3.4 (10/96, large stationary diesel, > 600 hp) or
      Sec. 3.3 (10/96, diesel industrial engines, up to 600 hp):
      VOC: TOC less methane, 9% of TOC by weight (Sec. 3.4 Table 3.4-1 note f; taken for both sizes [A]); TOC 0.09 lb/MMBtu as CH4
          (Table 3.4-1) or 0.35 exhaust + 0.01 crankcase (Table 3.3-1, taken as CH4 [A]). Reported as propane with the same carbon,
          as air.py reports VOC.
      formaldehyde: 7.89e-5 lb/MMBtu (Table 3.4-3) or 1.18e-3 (Table 3.3-2); part of VOC, not added to it.
  methane: 40 CFR 98 Table C-2, petroleum products, 3.0e-3 kg/MMBtu.
  SO2: all the fuel's sulfur (AP-42 Table 3.4-1 note d), at 15 ppm by weight: 40 CFR 60.4207(b) requires diesel fuel meeting 40 CFR
      1090.305 (ULSD, (b): 15 ppm at most) [A: at the limit], on AP-42's 19,300 Btu/lb (Table 3.4-1 note a).
  CO2: the fuel's carbon, 40 CFR 98 Table C-1's 73.96 kg CO2/MMBtu (distillate fuel oil No. 2) taken as carbon, less the carbon in CO, VOC
      and methane, so carbon closes every hour, as air.py's does.

Overrides take a permit's own factors, g/kW-hr of brake output, for any species but CO2 (the carbon left over). A set of overrides whose CO,
VOC and methane would carry more carbon than the fuel has is refused.

Standards are context, never caps (the Nov 1 rule). 40 CFR 60.4211(f)(2) holds an emergency engine to 100 hours a calendar year of
maintenance checks and readiness testing (and (f)(3) 50 of them in non-emergency situations); a schedule asking more keeps its number.
"""
import numpy as np

from waterledger_models import air

KW_PER_HP = 0.745699872
BSFC_BTU_PER_HP_HR = 7000.0                         # AP-42 Table 3.4-1 note e; Table 3.3-1 note a
HEAT_RATE = BSFC_BTU_PER_HP_HR / KW_PER_HP          # Btu per brake kWh, HHV: 9,387
BTU_PER_KWH = 3412.142
DIESEL_BTU_PER_LB = 19300.0                         # AP-42 Table 3.4-1 note a
CO2_KG_PER_MMBTU = 73.96                            # 40 CFR 98 Table C-1, distillate fuel oil No. 2
FUEL_CARBON_KG_PER_MMBTU = CO2_KG_PER_MMBTU * air.CARBON_SHARE["co2"]
CH4_KG_PER_MMBTU = 3.0e-3                           # 40 CFR 98 Table C-2, petroleum products
FUEL_SULFUR_PPM = 15.0                              # 40 CFR 60.4207(b) -> 40 CFR 1090.305(b)
ALTERNATOR_EFFICIENCY = 0.96                        # [A]
S, SO2 = 32.06, 32.06 + 2 * 15.999
METHANE_SHARE_OF_TOC = 0.09                         # AP-42 Table 3.4-1 note f
LARGE_KW = 600.0 * KW_PER_HP                        # AP-42's line between Sec. 3.3 and Sec. 3.4: 600 hp, 447 kW
TOC_LB_PER_MMBTU = {"large": 0.09, "small": 0.35 + 0.01}            # as CH4: Table 3.4-1; Table 3.3-1 exhaust + crankcase
FORMALDEHYDE_LB_PER_MMBTU = {"large": 7.89e-5, "small": 1.18e-3}    # Table 3.4-3; Table 3.3-2
G_PER_LB = 453.59237

# g/kW-hr of brake output
TIER2_OVER_560 = {"nox": 6.4, "co": 3.5, "pm": 0.20}                # 40 CFR 1039 appendix I, Table 2, kW > 560 (NMHC + NOx as NOx [A])
# Table 4 to Subpart IIII: (lowest kW, highest kW, NMHC + NOx, first model year); CO 3.5 and PM 0.20 in each
FIRE_PUMP_BANDS = ((130.0, 225.0, 4.0, 2009), (225.0, 450.0, 4.0, 2009), (450.0, 560.0, 4.0, 2009), (560.0, np.inf, 6.4, 2008))
FIRE_PUMP_CO, FIRE_PUMP_PM = 3.5, 0.20
GENSET_FIRST_YEAR = ((2237.0, 2007), (np.inf, 2011))                # 40 CFR 60.4202(a)(2); (b)(2) above 2,237 kW (3,000 HP)
STANDARD_KEYS = ("nox", "co", "pm")
OTHER = tuple(k for k in air.SPECIES if k not in ("co2",) + STANDARD_KEYS)   # ch4, voc, so2, formaldehyde: per MMBtu of fuel

SOURCES = {
    "generators": "40 CFR 60.4205(b), 60.4202(a)(2) and (b)(2); 40 CFR 1039 appendix I, Table 2 (Tier 2, kW > 560): NMHC + NOx 6.4, "
                  "CO 3.5, PM 0.20 g/kW-hr [A: NOx the whole NMHC + NOx]",
    "fire_pump": "40 CFR 60.4205(c), Table 4 to Subpart IIII: NMHC + NOx 4.0 (130-560 kW, 2009+) or 6.4 (> 560 kW, 2008+), CO 3.5, "
                 "PM 0.20 g/kW-hr [A: NOx the whole NMHC + NOx]",
    "heat_rate": "AP-42 Sec. 3.4 Table 3.4-1 note e and Sec. 3.3 Table 3.3-1 note a: BSFC 7,000 Btu/hp-hr [A: at every load]",
    "voc": "AP-42 Table 3.4-1 (TOC 0.09 lb/MMBtu as CH4, 9% methane by weight, note f) or Table 3.3-1 (TOC 0.35 exhaust + 0.01 crankcase) "
           "[A: the 9% for both]; as propane with the same carbon",
    "formaldehyde": "AP-42 Table 3.4-3 (7.89e-5 lb/MMBtu) or Table 3.3-2 (1.18e-3 lb/MMBtu)",
    "ch4": "40 CFR 98 Table C-2, petroleum products: 3.0e-3 kg/MMBtu",
    "so2": "all fuel sulfur to SO2 (AP-42 Table 3.4-1 note d) at 15 ppm (40 CFR 60.4207(b); 40 CFR 1090.305(b)) [A: at the limit], "
           "19,300 Btu/lb (AP-42 Table 3.4-1 note a)",
    "co2": "40 CFR 98 Table C-1, distillate fuel oil No. 2: 73.96 kg CO2/MMBtu, less the carbon in CO, VOC and CH4",
    "alternator_efficiency": "[A] 0.96",
}


def lb_mmbtu_to_g_kwh(lb_per_mmbtu, heat_rate=HEAT_RATE):
    """A factor per MMBtu of fuel as g per brake kWh, at the heat rate (Btu per brake kWh)."""
    return lb_per_mmbtu * G_PER_LB * heat_rate / 1e6


def fuel_factors(kw, heat_rate=HEAT_RATE, sulfur_ppm=FUEL_SULFUR_PPM):
    """g/kW-hr of brake output for the species set per MMBtu of fuel (ch4, voc, so2, formaldehyde), for an engine of `kw` brake kW."""
    size = "large" if kw > LARGE_KW else "small"
    toc = TOC_LB_PER_MMBTU[size]
    voc_carbon = toc * (1.0 - METHANE_SHARE_OF_TOC) * air.CARBON_SHARE["ch4"]        # lb C per MMBtu
    so2 = 1e6 / DIESEL_BTU_PER_LB * sulfur_ppm * 1e-6 * SO2 / S                      # lb SO2 per MMBtu
    return {"ch4": CH4_KG_PER_MMBTU * 1000.0 * heat_rate / 1e6,
            "voc": lb_mmbtu_to_g_kwh(voc_carbon / air.CARBON_SHARE["voc"], heat_rate),
            "so2": lb_mmbtu_to_g_kwh(so2, heat_rate),
            "formaldehyde": lb_mmbtu_to_g_kwh(FORMALDEHYDE_LB_PER_MMBTU[size], heat_rate)}


def standard_factors(kind, kw, model_year=None):
    """g/kW-hr of brake output for NOx, CO and PM from the standard an emergency engine of `kw` brake kW is certified to (kind "generator"
    or "fire_pump"); None where this module carries no standard for it (a permit's factors are needed)."""
    if kind == "generator":
        if kw <= 560.0:
            return None
        first = next(y for top, y in GENSET_FIRST_YEAR if kw <= top)
        return None if model_year is not None and model_year < first else dict(TIER2_OVER_560)
    if kind != "fire_pump":
        raise ValueError("kind is 'generator' or 'fire_pump'")
    for lo, hi, nox, first in FIRE_PUMP_BANDS:
        if lo <= kw < hi or (hi == 560.0 and kw == 560.0):
            if model_year is not None and model_year < first:
                return None
            return {"nox": nox, "co": FIRE_PUMP_CO, "pm": FIRE_PUMP_PM}
    return None


def factors(kind, kw, model_year=None, heat_rate=HEAT_RATE, sulfur_ppm=FUEL_SULFUR_PPM, overrides=None):
    """g/kW-hr of brake output by species, CO2 excepted, for one engine: the standard's NOx, CO and PM, the fuel's CH4, VOC, SO2 and
    formaldehyde, and a permit's overrides over them. Refused where no standard covers the engine and the overrides don't give NOx, CO
    and PM, or where the overrides' carbon would exceed the fuel's."""
    overrides = {k: float(v) for k, v in (overrides or {}).items()}
    if "co2" in overrides:
        raise ValueError("CO2 is the fuel's carbon less the carbon in CO, VOC and CH4; it can't be overridden")
    unknown = set(overrides) - set(air.SPECIES)
    if unknown:
        raise ValueError(f"unknown species: {sorted(unknown)}")
    if any(not v >= 0 for v in overrides.values()):
        raise ValueError("an emission factor is 0 or more")
    std = standard_factors(kind, kw, model_year)
    if std is None:
        missing = [k for k in STANDARD_KEYS if k not in overrides]
        if missing:
            what = "an emergency generator of 560 kW or less" if kind == "generator" and kw <= 560.0 else \
                "a fire pump under 130 kW" if kind == "fire_pump" and kw < 130.0 else f"model year {model_year}"
            raise ValueError(f"no federal standard is carried here for {what} ({kind}, {kw:.0f} brake kW): give the permit's "
                             f"{', '.join(missing)} in g/kW-hr")
        std = {}
    f = {**std, **fuel_factors(kw, heat_rate, sulfur_ppm), **overrides}
    fuel_c = FUEL_CARBON_KG_PER_MMBTU * 1000.0 * heat_rate / 1e6                     # g C per brake kWh
    if sum(f[k] * air.CARBON_SHARE[k] for k in ("co", "voc", "ch4")) > fuel_c:
        raise ValueError("these factors' CO, VOC and CH4 carry more carbon than the fuel has")
    return f


def emissions(brake_mw, f, heat_rate=HEAT_RATE):
    """kg s-1 by species (air.SPECIES) for `brake_mw` of engine output at the factors `f` (g/kW-hr); CO2 is the fuel's carbon left over."""
    b = np.asarray(brake_mw, dtype=float)
    out = {k: f[k] * b / 3600.0 for k in air.SPECIES if k != "co2"}                   # g/kWh x MW x 1000 kW/MW / 1000 g/kg / 3600 s
    carbon = FUEL_CARBON_KG_PER_MMBTU * b * heat_rate / 1e6 * 1000.0 / 3600.0        # kg C s-1 in the fuel
    out["co2"] = (carbon - sum(out[k] * air.CARBON_SHARE[k] for k in ("co", "voc", "ch4"))) / air.CARBON_SHARE["co2"]
    return {k: out[k] for k in air.SPECIES}


def fuel_carbon(fuel_mw):
    """kg s-1 of carbon in `fuel_mw` of diesel (HHV), for the balance against air.carbon_out."""
    return FUEL_CARBON_KG_PER_MMBTU * np.asarray(fuel_mw, dtype=float) * BTU_PER_KWH / 1e6 * 1000.0 / 3600.0
