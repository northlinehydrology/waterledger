"""Each BA's 2023 grid emissions per MWh from the hourly method (waterledger_data.grid930.emission_intensity: EIA-930's mix x the
eGRID rates by fuel) against eGRID2023's own total output rate for the BA. Where the two differ, it is the mix: the rates add
back to eGRID's totals by construction (ba_fuel_emissions.py), so a gap means EIA-930 classes the BA's generation differently.

Usage: python docs/methods/power_air/compare_egrid.py <egrid2023_data_rev2.xlsx>
Output: docs/methods/power_air/compare_egrid_2023.csv
"""
import csv
import os
import sys

import numpy as np
import openpyxl

from waterledger_data import grid930

OUT = os.path.join(os.path.dirname(__file__), "compare_egrid_2023.csv")


def main(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = wb["BA23"].iter_rows(min_row=2, values_only=True)
    head = next(rows)
    egrid = {r[head.index("BACODE")]: dict(zip(head, r)) for r in rows if r[0] is not None}
    out = []
    for code in sorted(egrid):
        e = egrid[code]
        try:
            d = grid930.emission_intensity(code)
        except (KeyError, FileNotFoundError, OSError):
            continue
        year = d["hour"].astype("datetime64[h]").astype("datetime64[Y]").astype(int) + 1970
        ok = np.isfinite(d["co2"]) & (year == 2023)
        if not ok.any() or not e["BACO2RTA"]:
            continue
        g = d["generation"][ok]
        row = {"ba": code, "hours_2023": int(ok.sum()), "egrid_gen_twh": round(e["BANGENAN"] / 1e6, 2)}
        for sp, col in (("co2", "BACO2RTA"), ("nox", "BANOXRTA"), ("so2", "BASO2RTA")):
            mine = float(np.sum(d[sp][ok] * g) / g.sum())
            row[f"{sp}_hourly"], row[f"{sp}_egrid"] = round(mine, 3), e[col]
            row[f"{sp}_diff"] = round(mine / e[col] - 1, 3) if e[col] else ""
        out.append(row)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    big = [r["ba"] for r in out if r["co2_diff"] != "" and abs(r["co2_diff"]) > 0.10]
    print(f"{len(out)} BAs -> {OUT}; CO2 more than 10% from eGRID: {big}")


if __name__ == "__main__":
    main(sys.argv[1])
