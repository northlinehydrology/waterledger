"""HomeWellsBmi's skill against USGS's 2015 county self-supplied domestic withdrawals (design 0028, S3's done-when;
waterledger_data.wateruse.usgs_2015, Sleckman, Ross and Cook 2026, doi:10.5066/P14Q6AVK), in `free`.

    uv run python docs/methods/users/home-wells/skill_usgs_2015.py

Each county runs one group of homes over 2015 with USGS's own self-supplied population (total population less public
supply's, the table's TP-TotPop - PS-TOPop, or less PS-GWPop + PS-SWPop where only the parts are given), so the comparison is the use a person: the component's flat indoor use
(REU2016's 58.6 gpcd) and its summer extra from the weather, against USGS's coefficient (Michigan's is a flat 72 gpcd).
Households are people over REU2016's 2.65 a home [A]. No heads are given, so no well goes dry: the check is the water.

Weather, each study's own, the station or cell nearest the county's centre [A: centres to 0.01 degree], read through
waterledger_data.methods (the study's set in its own bucket, or the public set):
    Texas (Little River)        gridMET as SWAT+ stations, data/forcing/study/swatplus; warm-season turf, watering
                                March to November [A]. Bastrop's centre is south of the stations: the nearest is used
    Michigan (Dowagiac)         the Basinworks gridMET pack (the public set's gridmet-dowagiac/): tmmx, tmmn, pr and
                                gridMET's ETo
    Virginia (Rappahannock)     the study's forcing as SWAT+ stations, forcing/swatplus/weather
Written next to this file: usgs_2015_counties.csv.
"""
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import netcdf_file

from waterledger_data import methods, wateruse
from waterledger_models.users import frame, outdoor
from waterledger_models.users.homes import HomeWellsBmi
from waterledger_models.users.supply_system import drive_day

HERE = Path(__file__).resolve().parent
TX = ("little-river", "data/forcing/study/stations.csv", "data/forcing/study/swatplus")    # (study, stations, station files)
VA = ("rappahannock", "forcing/swatplus/stations.csv", "forcing/swatplus/weather")
GRIDMET = "gridmet-dowagiac"                                                                  # in the public set
DAY = 86400.0
YEAR = 2015
COUNTIES = {   # fips: (state's weather, centre [A])
    "48491": ("TX", (30.65, -97.60)), "48453": ("TX", (30.33, -97.78)), "48331": ("TX", (30.79, -96.98)), "48021": ("TX", (30.10, -97.31)),
    "26027": ("MI", (41.92, -85.99)), "26159": ("MI", (42.24, -86.06)), "26021": ("MI", (41.95, -86.42)),
    "51047": ("VA", (38.49, -77.96)), "51061": ("VA", (38.74, -77.81)),
}
TEXAS = {"turf": "warm", "season": ["03-01", "11-30"]}       # [A]


def swat_station(where, lat, lon, latcol="lat", loncol="lon", elevcol="elev"):
    """The SWAT+ station nearest (lat, lon) in a study's set: where is (study, stations.csv, the station files' folder)."""
    study, stations, folder = where
    st = pd.read_csv(methods.path(stations, study=study))
    k = ((st[latcol] - lat) ** 2 + ((st[loncol] - lon) * np.cos(np.radians(lat))) ** 2).idxmin()
    sta, elev = st.station[k], float(st[elevcol][k])

    def read(ext, cols):
        d = pd.read_csv(methods.path(f"{folder}/{sta}.{ext}", study=study), sep=r"\s+", skiprows=3, header=None, names=["yr", "jd"] + cols)
        d.index = [dt.date(int(y), 1, 1) + dt.timedelta(days=int(j) - 1) for y, j in zip(d.yr, d.jd)]
        return d[cols]
    w = read("tmp", ["tmax", "tmin"]).join(read("hmd", ["rh"])).join(read("pcp", ["pcp"])).join(read("slr", ["srad"])).join(read("wnd", ["wind"]))
    w["rh"] = np.minimum(w.rh * 100.0, 100.0)
    return outdoor.Weather({d: r for d, r in zip(w.index, w.to_dict("records"))}), sta, elev


def gridmet(lat, lon):
    def cell(var):
        f = netcdf_file(methods.path(f"{GRIDMET}/{var}_{YEAR}.nc"), mmap=False)
        name = [k for k in f.variables if k not in ("day", "lat", "lon", "crs")][0]
        v = f.variables[name]
        la, lo = f.variables["lat"][:], f.variables["lon"][:]
        i, j = int(np.abs(la - lat).argmin()), int(np.abs(lo - lon).argmin())
        return v[:].astype(float)[:, i, j] * float(getattr(v, "scale_factor", 1.0)) + float(getattr(v, "add_offset", 0.0)), (la[i], lo[j])
    tx, c = cell("tmmx")
    tn, pr, et = cell("tmmn")[0], cell("pr")[0], cell("pet")[0]
    start = dt.date(YEAR, 1, 1)
    return outdoor.Weather({start + dt.timedelta(days=i): {"tmax": tx[i] - 273.15, "tmin": tn[i] - 273.15, "pcp": pr[i], "eto": et[i]}
                            for i in range(len(tx))}), f"gridMET {c[0]:.3f},{c[1]:.3f}", 0.0


def main():
    table = wateruse._usgs_table().set_index("fips")
    rows = []
    for fips, (state, (lat, lon)) in COUNTIES.items():
        t = table.loc[fips]
        ps = float(t["PS-TOPop"]) if pd.notna(t["PS-TOPop"]) else float(t["PS-GWPop"]) + float(t["PS-SWPop"])   # Virginia gives the parts
        people = (float(t["TP-TotPop"]) - ps) * 1000.0                              # USGS's populations are in thousands
        usgs = float(t["DO-WGWFr"]) + float(t["DO-WSWFr"])                          # Mgal/d
        if state == "TX":
            w, where, elev = swat_station(TX, lat, lon)
        elif state == "VA":
            w, where, elev = swat_station(VA, lat, lon, elevcol="elev_m")
        else:
            w, where, elev = gridmet(lat, lon)
        m = HomeWellsBmi()
        m.initialize({"start_date": f"{YEAR}-01-01", "people": people, "latitude": lat, "elevation_m": elev, "end_time": 365 * DAY,
                      "wells": {"pump_elevation_m": [0.0]}, "residential": TEXAS if state == "TX" else {}})
        q = np.zeros(365)
        out = np.zeros((365, 3))
        for i in range(365):
            drive_day(m, w.get(dt.date(YEAR, 1, 1) + dt.timedelta(days=i)))
            m.update()
            q[i] = m.get_value_ptr(frame.WITHDRAWAL)[0]
            out[i] = [m.get_value_ptr(f"water_user_{c}_water__volume_flux")[0] for c in ("indoor", "outdoor", "pool")]
        mgd = q.mean() * DAY / frame.MGD_M3_DAY
        rows.append({"fips": fips, "county": t["County Name"], "state": state, "weather": where, "self_supplied_people": round(people),
                     "usgs_domestic_mgd": usgs, "usgs_gpcd": usgs * 1e6 / people, "model_mgd": mgd, "model_gpcd": mgd * 1e6 / people,
                     "model_over_usgs": mgd / usgs, "outdoor_share_year": out[:, 1:].sum() / out.sum(),
                     "max_day_ratio": q.max() / q.mean()})
        print(rows[-1])
    pd.DataFrame(rows).round(4).to_csv(HERE / "usgs_2015_counties.csv", index=False)


if __name__ == "__main__":
    main()
