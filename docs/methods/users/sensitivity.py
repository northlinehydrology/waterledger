"""Morris screening of SupplySystemBmi (a town) and HomeWellsBmi (homes on their own wells and septic), design 0028, S3,
with the elementary-effects functions of ../sensitivity/sensitivity.py unchanged (Morris 1991; mu*, Campolongo et al. 2007).

    uv run python docs/methods/users/sensitivity.py            # full run, fixed seed, writes CSVs into each component's folder
    uv run python docs/methods/users/sensitivity.py --quick    # a few trajectories, prints only

Each run is one hypothetical group, in `free`, over ten years (2010-2019) of the Rappahannock study's Culpeper forcing
station (sta070, AORC corrected to GHCN-Daily; read only), the weather set through the inputs as Basin Ledger's B0 does:
a town of 10,000 people, and 1,000 people on five wells with no heads (no well goes dry: the screen is the water and
the septic loads). Each prior is an independent uniform over its range: the packages' own ranges where they give one
(residential's, read at run time with their sources there; supply_system.LOSS_RANGE; FAO-56 Table 12's turf Kc from
warm-season low to cool-season high), the rest marked [A] below. The screen ranks the priors for a study's
calibration; it says nothing about which values are right.

Outputs, each over the ten years:
    production_gpcd / withdrawal_gpcd   the water drawn a person a day (a town's includes commercial and losses)
    season_ratio                        Jul+Aug over Jan+Feb, totals (the Little River study's definition)
    max_day_ratio                       the largest day over the mean
    sewer_share, ground_share           a town's sewer and ground returns over production
    consumed_share                      consumption over withdrawal
    septic_nitrate_mg_l, septic_chloride_mg_l   homes' ground return's mean concentration (zero in the wells' water)
Written: supply-system/morris.csv and home-wells/morris.csv (mu, mu*, sigma by prior and output, and mu* over the
output's mean so outputs compare), and run_info.json beside this file.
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

from skill_usgs_2015 import VA, swat_station  # noqa: E402

from waterledger_models.users import frame, outdoor  # noqa: E402
from waterledger_models.users import residential as res  # noqa: E402
from waterledger_models.users import supply_system as ss  # noqa: E402
from waterledger_models.users.homes import HomeWellsBmi  # noqa: E402
from waterledger_models.users.supply_system import SupplySystemBmi, drive_day  # noqa: E402

SEED = 20261206
R_MORRIS = 60
LAT, LON = 38.49, -77.96
START, YEARS = dt.date(2010, 1, 1), 10
DAY = 86400.0

COMMON = [   # (name, where, low, high): where is the config path. The packages' own ranges where they give one
    ("indoor_gpcd", ("residential", "indoor_gpcd"), *res.INDOOR_GPCD_RANGE),           # REU2016's potential to REU1999
    ("persons_per_household", ("residential", "persons_per_household"), 2.2, 3.1),     # [A] around REU2016's 2.65
    ("irrigated_m2_per_home", ("residential", "irrigated_m2_per_home"), *res.IRRIGATED_RANGE),
    ("application_ratio", ("residential", "application_ratio"), *res.APPLICATION_RANGE),
    ("turf_kc", ("residential", "kc"), outdoor.KC_TURF_RANGE["warm"][0], outdoor.KC_TURF_RANGE["cool"][1]),   # FAO-56 Table 12
    ("rain_skip_mm", ("residential", "rain_skip_mm"), 0.0, 10.0),                      # [A]
    ("pool_share", ("residential", "pool_share"), *res.POOL_SHARE_RANGE),
    ("other_gpcd", ("residential", "other_gpcd"), *res.OTHER_RANGE),
]
SPACES = {
    "supply-system": COMMON + [
        ("commercial_gpcd", ("commercial", "gpcd"), 10.0, 60.0),                      # [A] a study fits its own base
        ("loss_fraction", ("losses", "fraction"), *ss.LOSS_RANGE),
        ("real_loss_share", ("losses", "real_share"), 0.5, 2.0 / 3.0),                 # [A] half to two-thirds
        ("treatment_loss", ("treatment_loss",), 0.0, 0.03),                            # [A]
        ("sewered_share", ("sewered_share",), 0.6, 1.0),                               # [A] a study fits its own
    ],
    "home-wells": COMMON + [
        ("n_kg_person_year", ("residential", "n_kg_person_year"), *res.N_RANGE),
        ("drainfield_n_removal", ("residential", "drainfield_n_removal"), 0.1, 0.4),   # [A] around the panel's 0.2
        ("softener_share", ("residential", "softener_share"), *res.SOFTENER_RANGE),
    ],
}
BASE = {
    "supply-system": {"people": 10000, "sewered_share": 0.9, "commercial": {"gpcd": 30.0}},
    "home-wells": {"people": 1000, "wells": {"pump_elevation_m": [0.0] * 5}, "constituents": {"nitrate": {}, "chloride": {}}},
}
CLS = {"supply-system": SupplySystemBmi, "home-wells": HomeWellsBmi}


def config(comp, x, elev):
    cfg = json.loads(json.dumps(BASE[comp]))
    cfg.update({"start_date": START.isoformat(), "latitude": LAT, "elevation_m": elev, "end_time": YEARS * 365.25 * DAY})
    for (_, where, lo, hi), u in zip(SPACES[comp], x):
        d = cfg
        for key in where[:-1]:
            d = d.setdefault(key, {})
        d[where[-1]] = lo + u * (hi - lo)
    return cfg


def outputs(comp, cfg, days, weather):
    m = CLS[comp]()
    m.initialize(cfg)
    n = len(days)
    names = [frame.WITHDRAWAL, frame.CONSUMPTION, frame.RETURN_TO.format("ground")]
    if comp == "supply-system":
        names.append(frame.RETURN_TO.format("sewer"))
    else:
        names += ["water_user_ground_return_water_nitrate__mass_flux", "water_user_ground_return_water_chloride__mass_flux"]
    v = np.zeros((n, len(names)))
    for i, d in enumerate(days):
        drive_day(m, weather.get(d))
        m.update()
        v[i] = [m.get_value_ptr(k)[0] for k in names]
    w = v[:, 0]
    mon = np.array([d.month for d in days])
    out = {"production_gpcd" if comp == "supply-system" else "withdrawal_gpcd": w.mean() * DAY / frame.GAL_M3 / cfg["people"],
           "season_ratio": w[(mon == 7) | (mon == 8)].sum() / w[(mon == 1) | (mon == 2)].sum(),
           "max_day_ratio": w.max() / w.mean(), "consumed_share": v[:, 1].sum() / w.sum(), "ground_share": v[:, 2].sum() / w.sum()}
    if comp == "supply-system":
        out["sewer_share"] = v[:, 3].sum() / w.sum()
    else:
        out["septic_nitrate_mg_l"] = v[:, 3].sum() / v[:, 2].sum() * 1000.0       # kg m-3 to mg/L
        out["septic_chloride_mg_l"] = v[:, 4].sum() / v[:, 2].sum() * 1000.0
    return out


def run(quick=False):
    t0 = time.time()
    w, sta, elev = swat_station(VA / "weather", VA / "stations.csv", LAT, LON, elevcol="elev_m")
    n = int(round(YEARS * 365.25))
    days = [START + dt.timedelta(days=i) for i in range(n)]
    r = 4 if quick else R_MORRIS
    info = {"seed": SEED, "r": r, "levels": sa.LEVELS, "weather": f"Rappahannock {sta}", "years": f"{START.year}-{START.year + YEARS - 1}"}
    for comp, space in SPACES.items():
        k = len(space)
        rng = np.random.default_rng(SEED)
        pts, order, steps = sa.morris_runs(rng, r, k)
        ys = [outputs(comp, config(comp, x, elev), days, w) for x in pts]
        rows = []
        for name in ys[0]:
            y = np.array([o[name] for o in ys])
            mu, mu_star, sigma = sa.analyse_morris(y, order, steps, k)
            for j, (p, _, lo, hi) in enumerate(space):
                rows.append({"output": name, "parameter": p, "low": lo, "high": hi, "mu": mu[j], "mu_star": mu_star[j], "sigma": sigma[j],
                             "mu_star_over_mean": mu_star[j] / abs(y.mean())})
        df = pd.DataFrame(rows)
        info[comp] = {"runs": len(pts), "k": k}
        top = df.sort_values("mu_star_over_mean", ascending=False).groupby("output").head(3)
        print(comp, len(pts), "runs\n", top[["output", "parameter", "mu_star", "mu_star_over_mean"]].to_string(index=False))
        if not quick:
            df.round(6).to_csv(HERE / comp / "morris.csv", index=False)
    info["seconds"] = round(time.time() - t0, 1)
    if not quick:
        (HERE / "run_info.json").write_text(json.dumps(info, indent=1) + "\n")
    print(info)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    run(ap.parse_args().quick)
