"""Grid emissions per MWh by balancing authority and EIA-930 fuel class (design 0029, tier 1, round 2: the grid's share).

Input (read-only): eGRID2023 rev. 2, U.S. EPA (released June 2025),
  https://www.epa.gov/system/files/documents/2025-06/egrid2023_data_rev2.xlsx, sheets BA23 and US23.
Output: packages/waterledger-data/src/waterledger_data/tables/ba_fuel_emissions_2023.csv

Usage: python docs/methods/power_air/ba_fuel_emissions.py <egrid2023_data_rev2.xlsx>

Method. eGRID's own annual output emission rates (lb/MWh of net generation) by fuel in each BA, for CO2, NOx, SO2, CH4 and N2O:
  coal, gas, oil     eGRID's coal, gas and oil output rates in the BA (BAC*, BAG*, BAO*); basis "ba". A BA with no rate for the
                     class (none of that generation in eGRID) takes the U.S. rate (US23); basis "us" [A].
  other              EIA-930's "other" (biomass, waste, other fossil, other purchased fuel) and geothermal's emissions: the residual,
                     the BA's total emissions (total output rate x net generation) less its coal, oil and gas emissions (each rate x
                     that class's generation), over its biomass, other fossil, other unknown and geothermal generation; basis
                     "residual". So the classes add back to eGRID's total for the BA: applied to eGRID's own mix, the rates give
                     eGRID's total rate exactly. EIA-930's "other" can be far larger than eGRID's residual generation (FPL: 16% of
                     its 2023 generation against eGRID's 1.4%; it carries gas and dual-fuel units there), so only as much of it as
                     eGRID has takes the residual: the rest (EIA-930's 2023 "other" share x eGRID's generation, less the residual
                     generation) takes the BA's combustion output rate (BA*CRT) [A]; basis "residual+combustion". Where there is
                     no residual generation, or the residual is negative, the combustion rate alone; basis "ba_combustion" [A].
                     Needs the EIA-930 cache (waterledger_data.grid930.build()); without a BA's file, the residual alone.
  unknown            the BA's total output rate (BA*RTA); basis "ba_total" [A].
  nuclear, hydro, solar, wind, geothermal, storage: zero (geothermal's emissions are in "other"'s residual) [A].
The rates are annual: every month of the year takes them, and the hourly variation comes from EIA-930's mix. eGRID2023 is the
latest release; the water table is 2024 [A: the year apart].
"""
import csv
import os
import sys

import openpyxl

FUELS = ("coal", "gas", "nuclear", "oil", "hydro", "solar", "wind", "geothermal", "storage", "other", "unknown")
SPECIES = ("co2", "nox", "so2", "ch4", "n2o")
# eGRID column stems, BA and U.S. sheets: {species: (coal, oil, gas, combustion, total)}
COLS = {"co2": ("CCO2RT", "OCO2RT", "GCO2RT", "CO2CRT", "CO2RTA"), "nox": ("CNOXRT", "ONOXRT", "GNOXRT", "NOXCRT", "NOXRTA"),
        "so2": ("CSO2RT", "OSO2RT", "GSO2RT", "SO2CRT", "SO2RTA"), "ch4": ("CCH4RT", "OCH4RT", "GCH4RT", "CH4CRT", "CH4RTA"),
        "n2o": ("CN2ORT", "ON2ORT", "GN2ORT", "N2OCRT", "N2ORTA")}
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "..", "packages", "waterledger-data", "src", "waterledger_data", "tables",
                   "ba_fuel_emissions_2023.csv")


def sheet(wb, name):
    rows = wb[name].iter_rows(min_row=2, values_only=True)
    head = next(rows)
    return [dict(zip(head, r)) for r in rows if any(v is not None for v in r)]


def num(v):
    return float(v) if v not in (None, "") else None


GEN = {"coal": "GENACL", "oil": "GENAOL", "gas": "GENAGS"}
REST = ("GENABM", "GENAOF", "GENAOP", "GENAGT")


def other_share_930(code):
    """EIA-930's "other" share of the BA's own 2023 generation, or None without its file."""
    try:
        from waterledger_data import grid930
        import numpy as np
        d = grid930.hourly(code)
    except (OSError, KeyError, ImportError):
        return None
    m = (d["hour"].astype("datetime64[h]").astype("datetime64[Y]").astype(int) + 1970) == 2023
    total = sum(float(np.nansum(d[f][m])) for f in grid930.FUELS)
    return float(np.nansum(d["other"][m])) / total if total > 0 else None


def residual(ba, sp, prefix, share930=None):
    """The 'other' rate: total emissions less coal, oil and gas, over the remaining combustion and geothermal generation; None if
    there is none, or it comes out negative."""
    c, o, g, comb, tot = COLS[sp]
    total = (num(ba.get(prefix + tot)) or 0.0) * (num(ba.get(prefix + "NGENAN")) or 0.0)
    known = sum((num(ba.get(prefix + stem)) or 0.0) * (num(ba.get(prefix + GEN[f])) or 0.0) for f, stem in (("coal", c), ("oil", o), ("gas", g)))
    gen = sum(num(ba.get(prefix + k)) or 0.0 for k in REST)
    if gen <= 0 or total - known < 0:
        return None
    excess = max(0.0, share930 * (num(ba.get(prefix + "NGENAN")) or 0.0) - gen) if share930 is not None else 0.0
    comb = num(ba.get(prefix + comb)) or 0.0
    return (total - known + excess * comb) / (gen + excess), excess > 0


def main(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    us = sheet(wb, "US23")[0]
    out = []
    for ba in [{"BACODE": "US", **{k.replace("US", "BA", 1): v for k, v in us.items()}}] + sheet(wb, "BA23"):
        code = ba["BACODE"]
        share930 = other_share_930(code) if code != "US" else None
        for fuel in FUELS:
            row, basis = {"ba": code, "fuel": fuel}, ""
            for sp, (c, o, g, comb, tot) in COLS.items():
                stem = {"coal": c, "oil": o, "gas": g, "other": comb, "unknown": tot}.get(fuel)
                if stem is None:
                    v, b = 0.0, "zero"
                else:
                    v = num(ba.get("BA" + stem))
                    b = {"other": "ba_combustion", "unknown": "ba_total"}.get(fuel, "ba")
                    if fuel == "other":
                        r = residual(ba, sp, "BA", share930)
                        if r is not None:
                            v, b = r[0], "residual+combustion" if r[1] else "residual"
                    if v is None:
                        v, b = num(us["US" + stem]), "us"
                row[f"{sp}_lb_mwh"] = round(v, 4)
                basis = basis or b
            row["basis"] = "us" if code == "US" and basis != "zero" else basis
            out.append(row)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["ba", "fuel", *[f"{s}_lb_mwh" for s in SPECIES], "basis"])
        w.writeheader()
        w.writerows(out)
    print(f"{len(out)} rows, {len(out) // len(FUELS)} BAs (U.S. first) -> {os.path.normpath(OUT)}")


if __name__ == "__main__":
    main(sys.argv[1])
