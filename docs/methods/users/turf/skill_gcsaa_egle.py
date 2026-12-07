"""TurfIrrigationBmi's skill in `free` (design 0028, S5's done-when): a golf course's irrigated turf on the Dowagiac
study's own weather (read only), against GCSAA's 2020 North Central medians and EGLE's reported course volumes.

    uv run python docs/methods/users/turf/skill_gcsaa_egle.py

**Weather.** The Dowagiac's Basinworks gridMET pack, the methods inputs' public set's gridmet-dowagiac/
(waterledger_data.methods): tmmx, tmmn, pr and gridMET's grass reference ETo, which the component takes as its
reference ET input, as B0 passes it; the cell nearest each of four southwest Michigan
counties' centres [A: centres to 0.01 degree], each year 2009-2025 from January 1 (the bucket full). The pack's 2025
ends September 30, so 2025 lacks the season's last two weeks (their share in 2009-2024 is in summary.csv).

**The course.** GCSAA's North Central median irrigated area, 47 acres (Golf Course Environmental Profile, Phase III,
Vol. I, 2022: 47.1 in 2020), cool-season turf and every other setting the component's default: Kc 0.95, a 0.3 m root
zone over a sandy loam, watering April 15 to October 15 when the depletion passes RAW, back to field capacity, at a
0.75 application efficiency.

**Compared.**
    GCSAA 2020, North Central: a median 0.77 acre-feet an irrigated acre, 47 irrigated acres and 40.5 acre-feet a
        facility (waterledger_data.wateruse.GCSAA_REGION_ACRE_FEET)
    EGLE: Michigan's median course, 43,500 gallons a day (wateruse.GOLF["MI"], 2025, 453 courses reporting); and the
        2025 file's courses in the four counties and Kalamazoo (wateruse.egle_use_file(): names removed, so a
        course's irrigated area is not known). Each reported volume over the model's 2025 depth at its county's cell
        is the irrigated area that volume implies, set beside GCSAA's 47 acres
    constrained: the southwest Michigan median course's 2025 volume held on a 47-acre course; its factor is the
        record over the model
    what moves it: the 2009-2024 median depth at Cass's cell with one setting changed at a time, and a few together
        (sweep.csv): which of the bucket, the coefficient, the rule and the efficiency a study would fit to its region
Written next to this file: gcsaa_cells_years.csv, egle_2025_courses.csv, summary.csv, sweep.csv.
"""
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import netcdf_file

from waterledger_data import methods, wateruse
from waterledger_models.users import frame, outdoor
from waterledger_models.users.supply_system import drive_day
from waterledger_models.users.turf import TurfIrrigationBmi

HERE = Path(__file__).resolve().parent
GRIDMET = "gridmet-dowagiac"             # the Dowagiac's pack, in the methods inputs' public set (waterledger_data.methods)
DAY = 86400.0
AF_M3 = 1233.48183754752                 # m3 in an acre-foot (43,560 ft3)
YEARS = range(2009, 2026)
ACRES = 47.0
COUNTIES = {"Cass": (41.92, -85.99), "Van Buren": (42.24, -86.06), "Berrien": (41.95, -86.42), "St. Joseph": (41.91, -85.53)}
EGLE_COUNTIES = {**{c: c for c in COUNTIES}, "Kalamazoo": "Van Buren"}   # Kalamazoo is east of the pack: Van Buren's cell [A]
_cache = {}


def gridmet_year(var, year):
    k = (var, year)
    if k not in _cache:
        f = netcdf_file(methods.path(f"{GRIDMET}/{var}_{year}.nc"), mmap=False)
        name = [n for n in f.variables if n not in ("day", "lat", "lon", "crs")][0]
        v = f.variables[name]
        _cache[k] = (v[:].astype(float) * float(getattr(v, "scale_factor", 1.0)) + float(getattr(v, "add_offset", 0.0)),
                     f.variables["lat"][:].copy(), f.variables["lon"][:].copy())
    return _cache[k]


def cell_weather(lat, lon, year):
    out = {}
    for var in ("tmmx", "tmmn", "pr", "pet"):
        a, la, lo = gridmet_year(var, year)
        i, j = int(np.abs(la - lat).argmin()), int(np.abs(lo - lon).argmin())
        out[var] = a[:, i, j]
        where = f"gridMET {la[i]:.3f},{lo[j]:.3f}"
    start = dt.date(year, 1, 1)
    return outdoor.Weather({start + dt.timedelta(days=d): {"tmax": out["tmmx"][d] - 273.15, "tmin": out["tmmn"][d] - 273.15,
                                                           "pcp": out["pr"][d], "eto": out["pet"][d]} for d in range(len(out["pr"]))}), where


def course_year(lat, year, w, cfg=None):
    n = len(w.days)                       # 2025's pack ends September 30
    m = TurfIrrigationBmi()
    m.initialize({"start_date": f"{year}-01-01", "irrigated_acres": ACRES, "latitude": lat, "end_time": n * DAY, **(cfg or {})})
    q = np.zeros(n)
    eto = pcp = late = 0.0
    for i in range(n):
        d = dt.date(year, 1, 1) + dt.timedelta(days=i)
        day = w.get(d)
        drive_day(m, day)
        m.update()
        q[i] = m.get_value_ptr(frame.WITHDRAWAL)[0] * DAY
        late += q[i] if d.month >= 10 else 0.0
        if "04-15" <= d.isoformat()[5:] <= "10-15":
            eto += day.eto
            pcp += day.pcp
    return q, eto, pcp, late, m


def main():
    rows = []
    for county, (lat, lon) in COUNTIES.items():
        for y in YEARS:
            w, where = cell_weather(lat, lon, y)
            q, eto, pcp, late, _ = course_year(lat, y, w)
            af = q.sum() / AF_M3
            rows.append({"county": county, "cell": where, "year": y, "days": len(q), "season_eto_mm": eto, "season_rain_mm": pcp,
                         "october_share": late / q.sum() if q.sum() > 0 else 0.0,
                         "acre_feet": af, "acre_feet_per_acre": af / ACRES, "inches": af / ACRES * 12.0, "gal_day": q.sum() / (366 if y % 4 == 0 else 365) / frame.GAL_M3,
                         "irrigation_days": int((q > 0).sum())})
    cy = pd.DataFrame(rows)
    cy.round(4).to_csv(HERE / "gcsaa_cells_years.csv", index=False)
    print(cy.groupby("year")[["acre_feet_per_acre", "season_eto_mm", "season_rain_mm"]].median())

    # EGLE's 2025 courses in the four counties and Kalamazoo
    df = pd.read_csv(wateruse.egle_use_file())
    g = df[(df["Golf"] == 1) & df["County"].isin(list(EGLE_COUNTIES)) & (df["Total Gallons"] > 0)].copy()
    depth25 = cy[cy.year == 2025].set_index("county")["acre_feet_per_acre"]
    g["reported_gal_day"] = g["Total Gallons"] / 365
    g["reported_acre_feet"] = g["Total Gallons"] * frame.GAL_M3 / AF_M3
    g["model_2025_af_per_acre"] = g["County"].map(EGLE_COUNTIES).map(depth25)
    g["implied_irrigated_acres"] = g["reported_acre_feet"] / g["model_2025_af_per_acre"]
    g["ground_share"] = g["Gallons from Groundwater"] / g["Total Gallons"]
    g = g[["County", "Total Gallons", "reported_gal_day", "reported_acre_feet", "model_2025_af_per_acre", "implied_irrigated_acres", "ground_share"]]
    g.sort_values(["County", "Total Gallons"]).round(3).to_csv(HERE / "egle_2025_courses.csv", index=False)
    print(g.describe())

    # constrained: the southwest Michigan median course's 2025 volume on a 47-acre course at Cass's cell
    lat, lon = COUNTIES["Cass"]
    w, _ = cell_weather(lat, lon, 2025)
    q_free = course_year(lat, 2025, w)[0]
    rec = {"2025": float(g["Total Gallons"].median()) * frame.GAL_M3}
    q_con, _, _, _, mc = course_year(lat, 2025, w, {"mode": "constrained", "record": rec, "model_totals": {"2025": q_free.sum()}})
    factor = float(mc.get_value_ptr(frame.RECORD_FACTOR)[0])

    s2020 = cy[cy.year == 2020]
    full = cy[cy.year <= 2024]
    summary = [
        ("model acre-feet an irrigated acre, median of 4 cells x 16 years (2009-2024)", full.acre_feet_per_acre.median(), "GCSAA 2020 North Central median", 0.77),
        ("the same, 10th-90th percentile", f"{full.acre_feet_per_acre.quantile(0.1):.2f}-{full.acre_feet_per_acre.quantile(0.9):.2f}", "", ""),
        ("model acre-feet an irrigated acre, 2020, median of 4 cells", s2020.acre_feet_per_acre.median(), "GCSAA 2020 North Central median", 0.77),
        ("model acre-feet a 47-acre facility, median", full.acre_feet.median(), "GCSAA 2020 North Central median facility", 40.5),
        ("model gallons a day a 47-acre course, median", full.gal_day.median(), "EGLE 2025 Michigan median course (wateruse.GOLF)", wateruse.GOLF["MI"]["gpd"]),
        ("the season's water after September 30, median share (2009-2024)", full.october_share.median(), "2025's pack ends Sep 30", ""),
        ("model gallons a day a 47-acre course, 2025 (through Sep 30, over 365 days), median of 4 cells", cy[cy.year == 2025].gal_day.median(),
         "EGLE 2025 median course in Cass, Van Buren, Berrien, St. Joseph, Kalamazoo", float(g.reported_gal_day.median())),
        ("EGLE 2025 courses there (reporting > 0)", len(g), "", ""),
        ("implied irrigated acres at the model's 2025 depth, median (25th-75th)",
         f"{g.implied_irrigated_acres.median():.0f} ({g.implied_irrigated_acres.quantile(0.25):.0f}-{g.implied_irrigated_acres.quantile(0.75):.0f})",
         "GCSAA 2020 North Central median irrigated acres", 47.1),
        ("constrained 2025 factor, the median course's volume on 47 acres at Cass's cell", factor, "record over the model", ""),
        ("constrained 2025 total, m3 (held)", q_con.sum(), "record, m3", rec["2025"]),
    ]
    pd.DataFrame(summary, columns=["model", "value", "reference", "reference_value"]).to_csv(HERE / "summary.csv", index=False)
    for r in summary:
        print(r)

    # what moves the depth: one setting at a time from the defaults, then a few together, at Cass's cell, 2009-2024
    ws = {y: cell_weather(lat, lon, y)[0] for y in range(2009, 2025)}
    sweep = [("defaults", {}), ("kc 0.85 (FAO-56's managed deficit)", {"kc": 0.85}), ("efficiency 1.0", {"efficiency": 1.0}),
             ("ratio 0.5", {"ratio": 0.5}), ("trigger 1.5", {"trigger": 1.5}), ("root depth 0.5 m", {"root_depth_m": 0.5}),
             ("TAW 120 mm", {"taw_mm": 120.0}), ("season May 1 to Sep 30", {"season": ["05-01", "09-30"]}),
             ("TAW 120 mm, kc 0.85", {"taw_mm": 120.0, "kc": 0.85}), ("TAW 120 mm, ratio 0.5", {"taw_mm": 120.0, "ratio": 0.5}),
             ("TAW 120 mm, kc 0.85, ratio 0.5, efficiency 0.85", {"taw_mm": 120.0, "kc": 0.85, "ratio": 0.5, "efficiency": 0.85})]
    rows = []
    for name, cfg in sweep:
        d = [course_year(lat, y, ws[y], cfg)[0].sum() / AF_M3 / ACRES for y in ws]
        rows.append({"settings": name, "acre_feet_per_acre_median": float(np.median(d)), "over_gcsaa": float(np.median(d)) / 0.77})
        print(rows[-1])
    pd.DataFrame(rows).round(3).to_csv(HERE / "sweep.csv", index=False)


if __name__ == "__main__":
    main()
