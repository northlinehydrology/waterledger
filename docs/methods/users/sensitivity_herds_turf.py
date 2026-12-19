"""Morris screening of HerdBmi (a herd) and TurfIrrigationBmi (a golf course's irrigated turf), design 0028, S5, with the
elementary-effects functions of ../sensitivity/sensitivity.py unchanged (Morris 1991; mu*, Campolongo et al. 2007), as
sensitivity.py screens S3's town and homes.

    uv run python docs/methods/users/sensitivity_herds_turf.py            # full run, fixed seed, writes CSVs into each folder
    uv run python docs/methods/users/sensitivity_herds_turf.py --quick    # a few trajectories, prints only

Each run is one hypothetical user in `free`, the weather set through the inputs as Basin Ledger's B0 does:
    herds   500 milking cows, 95 dry cows, 400 heifers, 1,000 beef cows, 20,000 hogs and 50,000 laying hens, over ten years
            (2010-2019) of the Rappahannock study's Culpeper station (sta070; read only), S3's screen's weather
    turf    a 47-acre cool-season course (GCSAA's North Central median irrigated area), over 2009-2024 of the Dowagiac
            study's gridMET cell nearest Cass County's centre (read only), each year from January 1, where turf's
            skill is checked
Each prior is an independent uniform over its range: the packages' own ranges where they give one (OMAFRA 23-023's
drinking ranges, NASEM's two slopes, herds.PARLOR_RANGE, herds.CONSUMPTION_RANGE; FAO-56 Tables 12, 19 and 22 through
turf.KC_RANGE, turf.AWC_RANGE; turf.EFFICIENCY_RANGE), the rest marked [A] below. The screen ranks the priors for a
study's calibration; it says nothing about which values are right.

Outputs:
    herds   withdrawal_m3_day (the mean), season_ratio (Jul+Aug over Jan+Feb), max_day_ratio (the largest day over the
            mean), land_return_m3_day (the manure's water)
    turf    acre_feet_per_acre (a year's mean applied depth), irrigation_days (a year's), max_day_ratio (the largest
            day over the mean of the days watered), jul_aug_share (July and August's share of the year)
Written: herds/morris.csv and turf/morris.csv (mu, mu*, sigma by prior and output, and mu* over the output's mean so
outputs compare), and run_info_herds_turf.json beside this file.
"""
import argparse
import datetime as dt
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("dc_sensitivity", HERE.parent / "sensitivity" / "sensitivity.py")
sa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sa)
sys.path.insert(0, str(HERE / "home-wells"))
sys.path.insert(0, str(HERE / "turf"))

from skill_gcsaa_egle import COUNTIES, cell_weather  # noqa: E402
from skill_usgs_2015 import VA, swat_station  # noqa: E402

from waterledger_models.users import frame  # noqa: E402
from waterledger_models.users import herds as hd  # noqa: E402
from waterledger_models.users import turf as tf  # noqa: E402
from waterledger_models.users.supply_system import drive_day  # noqa: E402

SEED = 20261207
R_MORRIS = 60
DAY = 86400.0
AF_M3 = 1233.48183754752
SPACES = {   # (name, where, low, high): where is the config path
    "herds": [
        ("milking_drinking_l", ("kinds", "dairy_milking", "drinking_l"), *hd.KINDS["dairy_milking"].drinking_range),   # OMAFRA 23-023
        ("milking_slope_l_per_c", ("kinds", "dairy_milking", "slope_l_per_c"), 0.54, 0.76),     # NASEM 2021's two equations
        ("parlor_l", ("kinds", "dairy_milking", "parlor_l"), *hd.PARLOR_RANGE),
        ("sprinkler_share", ("kinds", "dairy_milking", "sprinkler_share"), 0.0, 1.0),          # [A] farm by farm
        ("beef_drinking_l", ("kinds", "beef_cow", "drinking_l"), *hd.KINDS["beef_cow"].drinking_range),
        ("beef_slope_l_per_c", ("kinds", "beef_cow", "slope_l_per_c"), 0.5 * 55 * hd.CATTLE_SLOPE, 1.5 * 55 * hd.CATTLE_SLOPE),  # [A] Linn's x0.5-1.5
        ("hog_drinking_l", ("kinds", "hogs", "drinking_l"), *hd.KINDS["hogs"].drinking_range),
        ("hog_wastage", ("kinds", "hogs", "wastage"), 0.0, 0.5),                               # [A] none to the pre-1990 barns' 50%
        ("layer_drinking_l", ("kinds", "layers", "drinking_l"), *hd.KINDS["layers"].drinking_range),
        ("reference_c", ("reference_c",), 6.5, 9.0),                                           # [A] Ottawa to Toronto
        ("floor_c", ("floor_c",), -5.0, 4.4),                                                  # [A] to Linn's coldest, 40 F
        ("consumption_fraction", ("consumption_fraction",), *hd.CONSUMPTION_RANGE),
    ],
    "turf": [
        ("kc", ("kc",), *tf.KC_RANGE),
        ("p", ("p",), 0.3, 0.6),                                                               # [A] around Table 22's 0.4 and 0.5
        ("awc", ("awc",), *tf.AWC_RANGE),
        ("root_depth_m", ("root_depth_m",), *tf.ROOT_DEPTH_RANGE),
        ("trigger", ("trigger",), 0.5, 1.5),                                                   # [A]
        ("ratio", ("ratio",), 0.3, 1.0),                                                       # [A] a refill short of field capacity
        ("efficiency", ("efficiency",), *tf.EFFICIENCY_RANGE),
    ],
}
HERD = {"dairy_milking": 500, "dairy_dry": 95, "dairy_heifer": 400, "beef_cow": 1000, "hogs": 20000, "layers": 50000}


def config(comp, x):
    if comp == "herds":
        cfg = {"start_date": "2010-01-01", "herd": dict(HERD), "kinds": {}, "end_time": 3652 * DAY}
    else:
        cfg = {"irrigated_acres": 47.0, "latitude": COUNTIES["Cass"][0]}
    for (_, where, lo, hi), u in zip(SPACES[comp], x):
        d = cfg
        for key in where[:-1]:
            d = d.setdefault(key, {})
        d[where[-1]] = lo + u * (hi - lo)
    return cfg


def herd_outputs(cfg, days, weather):
    m = hd.HerdBmi()
    m.initialize(cfg)
    v = np.zeros((len(days), 2))
    for i, d in enumerate(days):
        drive_day(m, weather.get(d))
        m.update()
        v[i] = [m.get_value_ptr(frame.WITHDRAWAL)[0], m.get_value_ptr(frame.RETURN_TO.format("land"))[0]]
    w = v[:, 0] * DAY
    mon = np.array([d.month for d in days])
    return {"withdrawal_m3_day": w.mean(), "season_ratio": w[(mon == 7) | (mon == 8)].sum() / w[(mon == 1) | (mon == 2)].sum(),
            "max_day_ratio": w.max() / w.mean(), "land_return_m3_day": v[:, 1].mean() * DAY}


def turf_outputs(cfg, years):
    qs, jul_aug = [], 0.0
    for y, w in years.items():
        n = len(w.days)
        m = tf.TurfIrrigationBmi()
        m.initialize({**cfg, "start_date": f"{y}-01-01", "end_time": n * DAY})
        for i in range(n):
            d = dt.date(y, 1, 1) + dt.timedelta(days=i)
            drive_day(m, w.get(d))
            m.update()
            q = m.get_value_ptr(frame.WITHDRAWAL)[0] * DAY
            qs.append(q)
            jul_aug += q if d.month in (7, 8) else 0.0
    q = np.array(qs)
    on = q[q > 0]
    return {"acre_feet_per_acre": q.sum() / AF_M3 / 47.0 / len(years), "irrigation_days": on.size / len(years),
            "max_day_ratio": on.max() / on.mean() if on.size else 0.0, "jul_aug_share": jul_aug / q.sum() if q.sum() > 0 else 0.0}


def run(quick=False):
    t0 = time.time()
    lat, lon = 38.49, -77.96
    w_va, sta, _ = swat_station(VA / "weather", VA / "stations.csv", lat, lon, elevcol="elev_m")
    days = [dt.date(2010, 1, 1) + dt.timedelta(days=i) for i in range(3652)]
    years = {y: cell_weather(*COUNTIES["Cass"], y)[0] for y in range(2009, 2025)}
    r = 4 if quick else R_MORRIS
    info = {"seed": SEED, "r": r, "levels": sa.LEVELS, "herds_weather": f"Rappahannock {sta}, 2010-2019",
            "turf_weather": "Dowagiac gridMET, the cell nearest Cass County's centre, 2009-2024"}
    for comp, space in SPACES.items():
        k = len(space)
        rng = np.random.default_rng(SEED)
        pts, order, steps = sa.morris_runs(rng, r, k)
        ys = [herd_outputs(config(comp, x), days, w_va) if comp == "herds" else turf_outputs(config(comp, x), years) for x in pts]
        rows = []
        for name in ys[0]:
            y = np.array([o[name] for o in ys])
            mu, mu_star, sigma = sa.analyse_morris(y, order, steps, k)
            for j, (p, _, lo, hi) in enumerate(space):
                rows.append({"output": name, "parameter": p, "low": lo, "high": hi, "mu": mu[j], "mu_star": mu_star[j], "sigma": sigma[j],
                             "mu_star_over_mean": mu_star[j] / abs(y.mean()), "output_mean": y.mean()})
        df = pd.DataFrame(rows)
        info[comp] = {"runs": len(pts), "k": k}
        top = df.sort_values("mu_star_over_mean", ascending=False).groupby("output").head(3)
        print(comp, len(pts), "runs\n", top[["output", "parameter", "mu_star", "mu_star_over_mean", "output_mean"]].to_string(index=False))
        if not quick:
            df.round(6).to_csv(HERE / comp / "morris.csv", index=False)
    info["seconds"] = round(time.time() - t0, 1)
    if not quick:
        (HERE / "run_info_herds_turf.json").write_text(json.dumps(info, indent=1) + "\n")
    print(info)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    run(ap.parse_args().quick)
