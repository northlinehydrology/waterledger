"""HerdBmi's skill in `free` (design 0028, S5's done-when): each county's herds from the Census of Agriculture, on each
study's own weather (read only), against Lovelace (2009)'s coefficients for the same head and USGS's 2015 county
livestock withdrawals (waterledger_data.wateruse.usgs_2015; Sleckman, Ross and Cook 2026, doi:10.5066/P14Q6AVK).

    uv run python docs/methods/users/herds/skill_lovelace_usgs_2015.py              # from census_counts.csv
    uv run python docs/methods/users/herds/skill_lovelace_usgs_2015.py --extract    # first rebuild census_counts.csv

**Head.** USDA NASS Quick Stats' bulk file of animals and products (qs.animals_products_20261121.txt.gz, the public
download of the Census of Agriculture's tables; read only from the Rappahannock study's raw folder): county inventory,
head, 2012 and 2017, the items in herds.CENSUS_ITEMS. A withheld value (D) is counted, and the item is held at the
other Census's count [A]. Each county is one
herd with each kind by year {2012, 2017}, linear between (herds.head_series), so 2015 is 60% of the way: the Census
years either side of USGS's. Other cattle are cattle excluding cows less those on feed.

**Weather**, each study's own, the station or cell nearest the county's centre [A: centres to 0.01 degree], 2015, as
home-wells/skill_usgs_2015.py reads it: Texas (Little River's gridMET as SWAT+ stations), Michigan (the Dowagiac's
Basinworks gridMET pack), Virginia (the Rappahannock's forcing as SWAT+ stations). Only the temperatures are used.

**Compared**, each in Mgal/d over 2015:
    model       HerdBmi in free with the defaults (no sprinklers, hogs' 25% wastage [A])
    lovelace    the same 2015 head x Lovelace's median coefficients (herds.lovelace_gpd), and its 25th-75th
    usgs        USGS 2015's LI-WGWFr + LI-WSWFr
and, by Lovelace's kinds, the model's gallons a head a day over the year (lovelace_kinds.csv).
Written next to this file: census_counts.csv (with --extract), usgs_2015_livestock.csv, lovelace_kinds.csv.
"""
import argparse
import datetime as dt
import gzip
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "home-wells"))
from skill_usgs_2015 import TX, VA, gridmet, swat_station  # noqa: E402

from waterledger_data import wateruse  # noqa: E402
from waterledger_models.users import frame  # noqa: E402
from waterledger_models.users.herds import (CENSUS_ITEMS, LOVELACE, LOVELACE_OF, HerdBmi, census_herd,  # noqa: E402
                                            lovelace_gpd)
from waterledger_models.users.supply_system import CLASS_FLOW, drive_day  # noqa: E402

QS = Path("/Users/andrew/repos/virginia-basin-study/rappahannock/vegetation/data/nass/raw/qs/qs.animals_products_20261121.txt.gz")
DAY = 86400.0
YEAR = 2015
GAL = frame.GAL_M3
COUNTIES = {   # fips: (state, centre [A])
    "26027": ("MI", (41.92, -85.99)), "26159": ("MI", (42.24, -86.06)), "26021": ("MI", (41.95, -86.42)), "26149": ("MI", (41.91, -85.53)),
    "51047": ("VA", (38.49, -77.96)), "51061": ("VA", (38.74, -77.81)), "51113": ("VA", (38.41, -78.28)), "51137": ("VA", (38.25, -78.01)),
    "51157": ("VA", (38.68, -78.17)),
    "48491": ("TX", (30.65, -97.60)), "48331": ("TX", (30.79, -96.98)), "48027": ("TX", (31.04, -97.48)), "48453": ("TX", (30.33, -97.78)),
    "48021": ("TX", (30.10, -97.31)),
}
SHORT = {"milk_cows": "CATTLE, COWS, MILK - INVENTORY", "beef_cows": "CATTLE, COWS, BEEF - INVENTORY",
         "cattle_on_feed": "CATTLE, ON FEED - INVENTORY", "excl_cows": "CATTLE, (EXCL COWS) - INVENTORY", "hogs": "HOGS - INVENTORY",
         "layers": "CHICKENS, LAYERS - INVENTORY", "pullets": "CHICKENS, PULLETS, REPLACEMENT - INVENTORY",
         "broilers": "CHICKENS, BROILERS - INVENTORY", "turkeys": "TURKEYS - INVENTORY", "horses": "EQUINE, HORSES & PONIES - INVENTORY",
         "mules": "EQUINE, MULES & BURROS & DONKEYS - INVENTORY", "sheep": "SHEEP, INCL LAMBS - INVENTORY", "goats": "GOATS - INVENTORY"}


def extract():
    """census_counts.csv from the Quick Stats bulk file: one row a county, item and Census year (2012, 2017); value
    NaN where withheld."""
    want = {f[:2]: set() for f in COUNTIES}
    for f in COUNTIES:
        want[f[:2]].add(f[2:])
    by_short = {v: k for k, v in SHORT.items()}
    rows = []
    with gzip.open(QS, "rt", encoding="utf-8") as fh:
        head = fh.readline().rstrip("\n").split("\t")
        ix = {c: head.index(c) for c in ("SOURCE_DESC", "STATISTICCAT_DESC", "UNIT_DESC", "SHORT_DESC", "DOMAIN_DESC", "DOMAINCAT_DESC",
                                          "AGG_LEVEL_DESC", "STATE_FIPS_CODE", "COUNTY_CODE", "COUNTY_NAME", "YEAR", "VALUE")}
        for line in fh:
            if "\tCOUNTY\t" not in line or not line.startswith("CENSUS"):
                continue
            r = line.rstrip("\n").split("\t")
            if (r[ix["STATISTICCAT_DESC"]] != "INVENTORY" or r[ix["UNIT_DESC"]] != "HEAD" or r[ix["DOMAIN_DESC"]] != "TOTAL"
                    or r[ix["DOMAINCAT_DESC"]] != "NOT SPECIFIED" or r[ix["YEAR"]] not in ("2012", "2017")):
                continue
            st, co, short = r[ix["STATE_FIPS_CODE"]].zfill(2), r[ix["COUNTY_CODE"]].zfill(3), r[ix["SHORT_DESC"]]
            if co in want.get(st, ()) and short in by_short:
                v = r[ix["VALUE"]].replace(",", "")
                rows.append({"fips": st + co, "county": r[ix["COUNTY_NAME"]].title(), "year": int(r[ix["YEAR"]]), "item": by_short[short],
                             "value": float(v) if v.replace(".", "").isdigit() else np.nan, "as_published": r[ix["VALUE"]]})
    pd.DataFrame(rows).sort_values(["fips", "item", "year"]).to_csv(HERE / "census_counts.csv", index=False)


def counts_by_year(df, fips):
    """{year: {item: head}} for a county, other cattle as cattle excluding cows less those on feed."""
    out = {}
    for y, g in df[df.fips == fips].groupby("year"):
        c = dict(zip(g["item"], g["value"]))
        ex = c.pop("excl_cows", np.nan)
        feed = c.get("cattle_on_feed", np.nan)
        c["other_cattle"] = ex - (0.0 if np.isnan(feed) else feed) if not np.isnan(ex) else np.nan
        out[int(y)] = {k: v for k, v in c.items() if k in CENSUS_ITEMS}
    return out


def weather(state, lat, lon):
    if state == "TX":
        return swat_station(TX / "swatplus", TX / "stations.csv", lat, lon)[:2]
    if state == "VA":
        return swat_station(VA / "weather", VA / "stations.csv", lat, lon, elevcol="elev_m")[:2]
    return gridmet(lat, lon)[:2]


def main():
    df = pd.read_csv(HERE / "census_counts.csv", dtype={"fips": str})
    usgs = wateruse._usgs_table().set_index("fips")
    rows, kinds = [], []
    for fips, (state, (lat, lon)) in COUNTIES.items():
        cy = counts_by_year(df, fips)
        withheld = int(df[(df.fips == fips)].value.isna().sum())
        herd = {}
        for y, c in cy.items():
            for k, h in census_herd(c).items():
                herd.setdefault(k, {})[y] = h
        # a kind withheld (D) in one Census is held at the other's count (head_series is flat outside its years) [A],
        # as the Lovelace estimate below takes it
        w, where = weather(state, lat, lon)
        m = HerdBmi()
        m.initialize({"start_date": f"{YEAR}-01-01", "herd": herd, "end_time": 365 * DAY})
        q = np.zeros(365)
        for i in range(365):
            drive_day(m, w.get(dt.date(YEAR, 1, 1) + dt.timedelta(days=i)))
            m.update()
            q[i] = m.get_value_ptr(frame.WITHDRAWAL)[0]
        c15 = {}
        for item in CENSUS_ITEMS:
            a, b = cy.get(2012, {}).get(item, np.nan), cy.get(2017, {}).get(item, np.nan)
            c15[item] = a + 0.6 * (b - a) if not (np.isnan(a) or np.isnan(b)) else (a if np.isnan(b) else b)
        t = usgs.loc[fips]
        u = float(t["LI-WGWFr"]) + float(t["LI-WSWFr"])
        mgd = q.mean() * DAY / frame.MGD_M3_DAY
        lov = {p: lovelace_gpd(c15, p) / 1e6 for p in (1, 2, 3)}
        jul, jan = q[181:212].mean(), q[0:31].mean()
        rows.append({"fips": fips, "county": t["County Name"], "state": state, "weather": where, "withheld_items": withheld,
                     "model_mgd": mgd, "lovelace_median_mgd": lov[2], "lovelace_p25_mgd": lov[1], "lovelace_p75_mgd": lov[3],
                     "usgs_2015_mgd": u, "model_over_lovelace": mgd / lov[2] if lov[2] > 0 else np.nan,
                     "model_over_usgs": mgd / u if u > 0 else np.nan, "lovelace_over_usgs": lov[2] / u if u > 0 else np.nan,
                     "jul_over_jan": jul / jan, "usgs_ground_share": float(t["LI-WGWFr"]) / u if u > 0 else np.nan})
        print(rows[-1])
        # each Lovelace kind alone, gallons a head a day over the year on this weather
        for lk in LOVELACE:
            items = [i for i, k in LOVELACE_OF.items() if k == lk and not np.isnan(c15.get(i, np.nan)) and c15.get(i, 0) > 0]
            if not items:
                continue
            sub = {i: c15[i] for i in items}
            hk = census_herd(sub)
            mk = HerdBmi()
            mk.initialize({"start_date": f"{YEAR}-01-01", "herd": hk, "end_time": 365 * DAY})
            qk = 0.0
            for i in range(365):
                drive_day(mk, w.get(dt.date(YEAR, 1, 1) + dt.timedelta(days=i)))
                mk.update()
                qk += mk.get_value_ptr(frame.WITHDRAWAL)[0] * DAY
            heads = sum(sub.values())
            kinds.append({"fips": fips, "state": state, "lovelace_kind": lk, "head": round(heads), "model_gal_head_day": qk / 365 / GAL / heads,
                          "lovelace_min": LOVELACE[lk][0], "lovelace_p25": LOVELACE[lk][1], "lovelace_median": LOVELACE[lk][2],
                          "lovelace_p75": LOVELACE[lk][3], "lovelace_max": LOVELACE[lk][4]})
    pd.DataFrame(rows).round(4).to_csv(HERE / "usgs_2015_livestock.csv", index=False)
    pd.DataFrame(kinds).round(4).to_csv(HERE / "lovelace_kinds.csv", index=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract", action="store_true")
    if ap.parse_args().extract or not (HERE / "census_counts.csv").exists():
        extract()
    main()
