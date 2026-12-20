"""SupplySystemBmi's skill in `free` on the Rappahannock's systems against Virginia DEQ's months, and Cassopolis's
maximum-day ratio (design 0028, S3's done-when). Each study's files are read only.

    uv run python docs/methods/users/supply-system/skill_virginia_michigan.py

**Rappahannock** (virginia-basin-study): DEQ's monthly withdrawals (the methods inputs' public set's
va-deq/deq_withdrawals_monthly.csv, waterledger_data.records.virginia_deq), the study's forcing as SWAT+ station files (its
own set's forcing/swatplus/weather, AORC v1.1 corrected to GHCN-Daily), 1999-2025, each read through waterledger_data.methods. Three town systems: Culpeper, New Baltimore and Bealeton (Fauquier County WSA's Warrenton Service Area reports only
a few wells, 234 m3 a day against 11,801 people, so it is left out). People and
households: SDWIS's population served and connections (waterledger_data.supply, EPA's service areas), held over the
years [A]; commercial: each year's January-February daily rate left after residential indoor (design 0028, 4.2), the
standalone fit; cool-season turf and the default watering season.

**Cassopolis** (dowagiac-basin-study's Basinworks gridMET pack, the public set's gridmet-dowagiac/: tmmx, tmmn, pr and
gridMET's ETo, the cell nearest the village [A]): 2017, SDWIS's 1,815 people and 842 connections as households [A]. Wightman (2019), the village's asset
management plan: 2017 average day 218,000 gallons, maximum day 431,000, a ratio of 1.98. The commercial base is set so
the year's mean is the plan's average day (the only use of the plan's numbers in the run), so the skill is the
maximum day from the weather.

Written next to this file: virginia_systems.csv, cassopolis_2017.csv.
"""
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import netcdf_file

from waterledger_data import methods, records
from waterledger_data.supply import water_systems
from waterledger_models.users import frame, outdoor
from waterledger_models.users.supply_system import CLASS_FLOW, SupplySystemBmi, drive_day

HERE = Path(__file__).resolve().parent
VA = "rappahannock"                         # the study's set (waterledger_data.methods.STUDIES)
GRIDMET = "gridmet-dowagiac"                # in the public set
DAY = 86400.0
GAL = frame.GAL_M3
SYSTEMS_VA = {   # DEQ facility: (SDWIS name, place centroid [A])
    "Culpeper Water Treatment": ("CULPEPER, TOWN OF", (38.47, -78.00)),
    "NEW BALTIMORE REGIONAL": ("NEW BALTIMORE REGIONAL", (38.77, -77.73)),
    "BEALETON REGIONAL WATER SYSTEM": ("BEALETON REGIONAL", (38.57, -77.76)),
}
CASSOPOLIS = (41.912, -86.010)              # [A] the village's centre
AMP_AVG_GPD, AMP_MAX_GPD = 218000.0, 431000.0   # Wightman (2019), 2017


def season_ratio(monthly):
    s = pd.Series(monthly).dropna()
    m = s.index.str[5:7]
    return float(s[m.isin(["07", "08"])].sum() / s[m.isin(["01", "02"])].sum())


def va_station(lat, lon):
    st = pd.read_csv(methods.path("forcing/swatplus/stations.csv", study=VA))
    k = ((st.lat - lat) ** 2 + ((st.lon - lon) * np.cos(np.radians(lat))) ** 2).idxmin()
    sta, elev = st.station[k], float(st.elev_m[k])

    def read(ext, cols):
        d = pd.read_csv(methods.path(f"forcing/swatplus/weather/{sta}.{ext}", study=VA), sep=r"\s+", skiprows=3, header=None, names=["yr", "jd"] + cols)
        d.index = [dt.date(int(y), 1, 1) + dt.timedelta(days=int(j) - 1) for y, j in zip(d.yr, d.jd)]
        return d[cols]
    w = read("tmp", ["tmax", "tmin"]).join(read("hmd", ["rh"])).join(read("pcp", ["pcp"])).join(read("slr", ["srad"])).join(read("wnd", ["wind"]))
    w["rh"] = np.minimum(w.rh * 100.0, 100.0)
    return outdoor.Weather({d: r for d, r in zip(w.index, w.to_dict("records"))}), sta, elev


def run(cfg, weather, start, days):
    m = SupplySystemBmi()
    m.initialize(cfg)
    names = [frame.WITHDRAWAL] + [CLASS_FLOW.format(c) for c in ("indoor", "outdoor", "pool", "commercial")]
    ptr = [m.get_value_ptr(n) for n in names]
    out = np.zeros((days, len(names)))
    for i in range(days):
        drive_day(m, weather.get(start + dt.timedelta(days=i)))
        m.update()
        out[i] = [p[0] * DAY for p in ptr]
    idx = pd.to_datetime([start + dt.timedelta(days=i) for i in range(days)])
    return pd.DataFrame(out, index=idx, columns=["production", "indoor", "outdoor", "pool", "commercial"])


def virginia():
    deq = records.virginia_deq(methods.path("va-deq/deq_withdrawals_monthly.csv"))
    sdwis = water_systems("VA")
    start, end = dt.date(1999, 1, 1), dt.date(2025, 12, 31)
    days = (end - start).days + 1
    rows = []
    for fac, (sname, (lat, lon)) in SYSTEMS_VA.items():
        rec = records.virginia_record(deq, fac).set_index("month").withdrawal_m3
        rec = rec[(rec.index >= "1999-01") & (rec.index <= "2025-12")]
        s = sdwis[sdwis.name == sname].iloc[0]
        weather, sta, elev = va_station(lat, lon)
        base = {"start_date": start.isoformat(), "end_time": days * DAY, "people": float(s.population),
                "households": float(s.connections), "sewered_share": 0.9, "latitude": lat, "elevation_m": elev}
        m = SupplySystemBmi()
        m.initialize({**base, "end_time": DAY})
        com = {}
        for y in range(start.year, end.year + 1):
            jf = [rec.get(f"{y}-01"), rec.get(f"{y}-02")]
            if any(x is None or not x > 0 for x in jf):
                continue
            com[y] = max(sum(jf) / (59 + (y % 4 == 0)) * m._k - m._homes.indoor_m3(float(s.population)), 0.0)
        o = run({**base, "commercial": {"m3_day": com}}, weather, start, days)
        mon = o.resample("MS").sum()
        mon.index = mon.index.strftime("%Y-%m")
        r = rec.reindex(mon.index)
        ok = r.notna() & (r > 0)
        summer = o[o.index.month.isin([6, 7, 8])]
        rows.append({"facility": fac, "sdwis": sname, "people": int(s.population), "station": sta, "months": int(ok.sum()),
                     "record_m3_day": r[ok].sum() / float(np.sum([pd.Period(k).days_in_month for k in mon.index[ok]])),
                     "bias": mon.production[ok].sum() / r[ok].sum() - 1.0, "r_monthly": float(np.corrcoef(mon.production[ok], r[ok])[0, 1]),
                     "jul_aug_over_jan_feb_free": season_ratio(mon.production[ok]), "jul_aug_over_jan_feb_record": season_ratio(r[ok]),
                     "summer_outdoor_share_free": float((summer.outdoor + summer.pool).sum() / summer[["indoor", "outdoor", "pool", "commercial"]].sum().sum()),
                     "year_outdoor_share_free": float((o.outdoor + o.pool).sum() / o[["indoor", "outdoor", "pool", "commercial"]].sum().sum())})
        print(rows[-1])
    pd.DataFrame(rows).round(4).to_csv(HERE / "virginia_systems.csv", index=False)


def gridmet_cell(var, year, lat, lon):
    f = netcdf_file(methods.path(f"{GRIDMET}/{var}_{year}.nc"), mmap=False)
    name = [k for k in f.variables if k not in ("day", "lat", "lon", "crs")][0]
    v = f.variables[name]
    la, lo = f.variables["lat"][:], f.variables["lon"][:]
    i, j = int(np.abs(la - lat).argmin()), int(np.abs(lo - lon).argmin())
    x = v[:].astype(float)                                  # (day, lat, lon), as gridMET serves it
    assert x.shape == (f.variables["day"].shape[0], la.size, lo.size)
    vals = x[:, i, j] * float(getattr(v, "scale_factor", 1.0)) + float(getattr(v, "add_offset", 0.0))
    return vals, float(la[i]), float(lo[j])


def cassopolis():
    year = 2017
    lat, lon = CASSOPOLIS
    tx, cla, clo = gridmet_cell("tmmx", year, lat, lon)
    tn = gridmet_cell("tmmn", year, lat, lon)[0]
    pr = gridmet_cell("pr", year, lat, lon)[0]
    et = gridmet_cell("pet", year, lat, lon)[0]
    start = dt.date(year, 1, 1)
    w = outdoor.Weather({start + dt.timedelta(days=i): {"tmax": tx[i] - 273.15, "tmin": tn[i] - 273.15, "pcp": pr[i], "eto": et[i]}
                         for i in range(len(tx))})
    s = water_systems("MI")
    s = s[s.pwsid == "MI0001250"].iloc[0]
    base = {"start_date": start.isoformat(), "end_time": 365 * DAY, "people": float(s.population), "households": float(s.connections),
            "sewered_share": 1.0, "latitude": lat}
    o0 = run(base, w, start, 365)
    m = SupplySystemBmi()
    m.initialize({**base, "end_time": DAY})
    com = max((AMP_AVG_GPD * GAL - o0.production.mean()) * m._k, 0.0)
    o = run({**base, "commercial": {"m3_day": com}}, w, start, 365)
    p = o.production / GAL
    row = {"gridmet_cell": f"{cla:.4f},{clo:.4f}", "people": int(s.population), "households_as_connections": int(s.connections),
           "commercial_gpd_fit_to_amp_average": com / GAL, "average_gpd": p.mean(), "max_day_gpd": p.max(), "max_day": str(p.idxmax().date()),
           "max_day_ratio_free": p.max() / p.mean(), "max_day_ratio_amp": AMP_MAX_GPD / AMP_AVG_GPD,
           "max_day_ratio_no_commercial": float(o0.production.max() / o0.production.mean()),
           "summer_outdoor_share": float((o.outdoor + o.pool)[o.index.month.isin([6, 7, 8])].sum()
                                         / o[["indoor", "outdoor", "pool", "commercial"]][o.index.month.isin([6, 7, 8])].sum().sum()),
           "jul_aug_over_jan_feb": float(o.production[o.index.month.isin([7, 8])].sum() / o.production[o.index.month.isin([1, 2])].sum())}
    print(row)
    pd.DataFrame([row]).round(4).to_csv(HERE / "cassopolis_2017.csv", index=False)


if __name__ == "__main__":
    cassopolis()
    virginia()
