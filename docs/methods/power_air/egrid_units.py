"""Each combustion unit's fuel and emissions, from eGRID2023 (design 0029, tier 1, round 3: plant rates for a study's grid).

Input (read-only): eGRID2023 rev. 2, U.S. EPA (released June 2025),
  https://www.epa.gov/system/files/documents/2025-06/egrid2023_data_rev2.xlsx, sheets UNT23 (units) and PLNT23 (plants).
Output: packages/waterledger-data/src/waterledger_data/tables/egrid_units_2023.csv.gz

Usage: python docs/methods/power_air/egrid_units.py <egrid2023_data_rev2.xlsx>

Method. One row per unit that burned fuel in 2023 (unadjusted annual heat input above zero, primary fuel a combustion fuel):
  heat input (MMBtu), NOx, SO2 and CO2 (eGRID's short tons, written as kg) are the unit's own, unadjusted: the fuel it burned and
  all it emitted, with no CHP or biomass adjustment, so a rate per MWh of fuel is what leaves the stack per fuel burned.
  CH4 and N2O are not given by unit: each unit takes its plant's unadjusted CH4 and N2O per MMBtu of the plant's unadjusted
  combustion heat input, times its own heat input [A: exact where a plant burns one fuel; a blend where it burns several].
  The plant's state, balancing authority and location (eGRID's latitude and longitude) are joined on ORISPL.
  fuel_class groups eGRID's fuel codes: gas (NG), coal, oil, biomass (wood, liquors, landfill and other biogas), waste (MSW,
  tires), other_gas (process, blast furnace, coke oven and other gases) and other.
  <species>_source says where each figure comes from: "measured" (eGRID's EPA/CAPD, from continuous monitors), "estimated"
  (eGRID's emission factors or rates, with EIA's fuel) or blank, where eGRID gives none (fuel cells, and some steam and
  combined cycle steam parts: 0.12-0.16% of the units' heat input). A blank is unknown, not zero: a rate leaves the unit out.
  ch4_source is the plant's (CH4 and N2O alike).
The script prints how the units add up against each plant's own unadjusted totals.
"""
import csv
import gzip
import os
import sys
from collections import defaultdict

import openpyxl

SHORT_TON_KG = 907.18474
LB_KG = 0.45359237
FUEL_CLASS = {"NG": "gas",
              **dict.fromkeys(("BIT", "SUB", "LIG", "RC", "WC", "ANT", "SGC"), "coal"),
              **dict.fromkeys(("DFO", "RFO", "JF", "KER", "WO", "PC", "RG"), "oil"),
              **dict.fromkeys(("WDS", "WDL", "BLQ", "AB", "OBS", "OBL", "OBG", "LFG", "SLW"), "biomass"),
              **dict.fromkeys(("MSW", "MSB", "MSN", "TDF"), "waste"),
              **dict.fromkeys(("OG", "PG", "BFG", "COG", "SGP"), "other_gas"),
              **dict.fromkeys(("PRG", "PUR", "OTH", "H2", "WH"), "other")}
COLUMNS = ("orispl", "unit", "state", "ba", "lat", "lon", "prime_mover", "fuel", "fuel_class", "heat_mmbtu",
           "nox_kg", "so2_kg", "co2_kg", "ch4_kg", "n2o_kg", "nox_source", "so2_source", "co2_source", "ch4_source",
           "nox_control")


def source(v):
    """eGRID's source text, as measured, estimated or blank (none given)."""
    return "" if not v else "measured" if v == "EPA/CAPD" else "estimated"
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "..", "packages", "waterledger-data", "src", "waterledger_data", "tables",
                   "egrid_units_2023.csv.gz")


def sheet(wb, name):
    rows = wb[name].iter_rows(min_row=2, values_only=True)
    head = next(rows)
    return [dict(zip(head, r)) for r in rows if any(v is not None for v in r)]


def num(v):
    return float(v) if v not in (None, "") else 0.0


def main(path):
    wb = openpyxl.load_workbook(path, read_only=True)
    plants = {int(p["ORISPL"]): p for p in sheet(wb, "PLNT23") if p.get("ORISPL")}
    out, by_plant = [], defaultdict(lambda: defaultdict(float))
    for u in sheet(wb, "UNT23"):
        fuel, heat = u.get("FUELU1"), num(u.get("HTIAN"))
        if fuel not in FUEL_CLASS or heat <= 0:
            continue
        o = int(u["ORISPL"])
        p = plants[o]
        uh = num(p.get("UNHTI"))
        row = {"orispl": o, "unit": str(u["UNITID"]), "state": p["PSTATABB"], "ba": p.get("BACODE") or "",
               "lat": num(p.get("LAT")), "lon": num(p.get("LON")), "prime_mover": u.get("PRMVR") or "", "fuel": fuel,
               "fuel_class": FUEL_CLASS[fuel], "heat_mmbtu": heat,
               "nox_kg": num(u.get("NOXAN")) * SHORT_TON_KG, "so2_kg": num(u.get("SO2AN")) * SHORT_TON_KG,
               "co2_kg": num(u.get("CO2AN")) * SHORT_TON_KG,
               "ch4_kg": num(p.get("UNCH4")) * LB_KG * heat / uh if uh > 0 else 0.0,
               "n2o_kg": num(p.get("UNN2O")) * LB_KG * heat / uh if uh > 0 else 0.0,
               "nox_source": source(u.get("NOXANSRC")), "so2_source": source(u.get("SO2SRC")),
               "co2_source": source(u.get("CO2SRC")), "ch4_source": source(p.get("UNCH4SRC")),
               "nox_control": u.get("NOXCTLDV") or ""}
        out.append(row)
        for k in ("heat_mmbtu", "nox_kg", "so2_kg", "co2_kg"):
            by_plant[o][k] += row[k]
    with gzip.open(OUT, "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(COLUMNS)
        for r in out:
            w.writerow([f"{r[k]:.6g}" if isinstance(r[k], float) else r[k] for k in COLUMNS])
    # how the units add up against each plant's own unadjusted totals
    pairs = {"heat_mmbtu": ("UNHTI", 1.0), "nox_kg": ("UNNOX", SHORT_TON_KG), "so2_kg": ("UNSO2", SHORT_TON_KG),
             "co2_kg": ("UNCO2", SHORT_TON_KG)}
    print(f"{len(out)} units at {len(by_plant)} plants -> {os.path.normpath(OUT)}")
    for k, (col, f) in pairs.items():
        units = sum(v[k] for v in by_plant.values())
        plant = sum(num(plants[o].get(col)) * f for o in by_plant)
        close = sum(1 for o, v in by_plant.items() if abs(v[k] - num(plants[o].get(col)) * f) <= 0.01 * max(num(plants[o].get(col)) * f, 1e-9))
        print(f"  {k:11s} units {units:.4g}, their plants {plant:.4g} ({units / plant - 1:+.2%}); {close / len(by_plant):.0%} of plants within 1%")


if __name__ == "__main__":
    main(sys.argv[1])
