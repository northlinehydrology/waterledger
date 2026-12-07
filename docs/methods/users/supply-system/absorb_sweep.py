"""One-at-a-time sweep of `outdoor_absorb_max` (constrained mode's cap on the outdoor share of a month's excess, [A]
1.0) on Little River's sewersheds, against the plants' DMRs (design 0028, S3; Andrew's rule of Dec 7).

    uv run python docs/methods/users/supply-system/absorb_sweep.py [path to little-river-basin-study]

Each system constrained to its own TWDB months as in skill_little_river.py (same configuration, same stations, the
campuses' returns added), for absorb 0 (the excess all on every class alike once outdoor has taken none), 0.5, 1, 2
and 1e9 (no cap). The Morris screen (../sensitivity.py) is in `free`, where the setting doesn't act, so this sweep is its
sensitivity. Written: absorb_sweep.csv (Jul-Aug over Jan-Feb, monthly r and bias by sewershed and value).
"""
import numpy as np
import pandas as pd

import skill_little_river as lr
from waterledger_models.users.supply_system import standalone_totals

VALUES = (0.0, 0.5, 1.0, 2.0, 1e9)


def main():
    pop = lr.twdb_population()
    info = lr.systems()
    sewer = {a: {} for a in VALUES}
    for name, si in info.items():
        lat, lon = lr.PLACES[name]
        weather, sta, elev = lr.station_weather(lat, lon)
        own, _ = lr.record_of(si["survey"])
        cfg = lr.config(name, si, pop, own, lat, elev)
        rec = {mo: float(x) for mo, x in zip(own.month, own.withdrawal_m3)}
        rcfg = {**cfg, "record": rec}
        tot, out = standalone_totals(rcfg, weather), standalone_totals(rcfg, weather, part="outdoor")
        camp = None
        if name in lr.CAMPUSES:
            camp = lr.campus_daily(lr.CAMPUSES[name]).resample("MS").sum()
            camp.index = camp.index.strftime("%Y-%m")
        for a in VALUES:
            o = lr.run({**rcfg, "mode": "constrained", "model_totals": tot, "model_outdoor_totals": out, "outdoor_absorb_max": a}, weather)
            mon = o.resample("MS").sum()
            mon.index = mon.index.strftime("%Y-%m")
            sw = mon.sewer + (camp.return_m3 if camp is not None else 0.0)
            sewer[a][si["shed"]] = sewer[a].get(si["shed"], 0.0) + sw
        print(name, "done")
    plants = pd.read_csv(lr.STUDY / "data/users/returns_vs_dmr.csv")
    rows = []
    for a in VALUES:
        for shed, model in sewer[a].items():
            p = plants[plants.sewershed.str.startswith(shed)].set_index("month").plants_m3
            mm = model.reindex(p.index)
            rows.append({"outdoor_absorb_max": a, "sewershed": shed, "bias": mm.sum() / p.sum() - 1.0,
                         "r_monthly": float(np.corrcoef(mm, p)[0, 1]), "jul_aug_over_jan_feb": lr.season_ratio(mm),
                         "jul_aug_over_jan_feb_plants": lr.season_ratio(p)})
            print(rows[-1])
    pd.DataFrame(rows).round(4).to_csv(lr.HERE / "absorb_sweep.csv", index=False)


if __name__ == "__main__":
    main()
