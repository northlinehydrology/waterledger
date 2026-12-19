"""SupplySystemBmi's skill on Little River (Brushy Creek, TX; design 0028, S3's done-when), from the study's own files.

    uv run python docs/methods/users/supply-system/skill_little_river.py

Read through waterledger_data.methods: TWDB's intake reports from the public set (twdb/), and from the study's own set
(bucket waterledger-study-little-river, its paths): each system's record and campus shares (data/users/sys_*), the
campuses' daily water (data/users/dc_*/daily.csv), the sewersheds' plant flows (data/users/returns_vs_dmr.csv), the
sewered shares its stand-in chain fitted to the DMRs (data/users/chain/fit.csv) and its gridMET stations as SWAT+ files
(data/forcing/study). The component reads its weather only through the inputs, each system's day set from its nearest
station, as Basin Ledger's B0 would.

Each system runs `free` over 1999-2025 (the skill: nothing fitted to the summers or the plants), with:
- people: TWDB's population served, by year (report 16);
- commercial: each year's January-February daily rate left after residential indoor (design 0028, 4.2: "a base from
  the winter pumping left after residential"), the study's standalone fit;
- sewered share: the study's stand-in's, per sewershed (fit.csv) [A: fitted to the DMRs by the stand-in; read, not refit];
- the residential priors with Texas's warm-season turf (FAO-56 Kc 0.85) and a watering season of March to November [A].

Written next to this file:
    little_river_systems.csv      production against each system's TWDB record: bias, monthly r, Jul-Aug over Jan-Feb
    little_river_sewersheds.csv   sewer returns (with the campuses') against the plants' DMR flows by sewershed: free;
                                  constrained to each system's TWDB months (its own record, the campuses' outside it), the
                                  month's difference on outdoor water first (Andrew, Dec 7); and, for comparison, the same
                                  months with every class scaled alike (the rule before Dec 7: the free month times the
                                  record over the model, exact because the day is linear in the classes when nothing acts)
    little_river_campuses.csv     constrained with the campuses inside their cities' records: own + campuses = record, the
                                  campuses' water grossed by the town's loss share (their production, as the chain asks it)
"""
import datetime as dt
import math
from pathlib import Path

import numpy as np
import pandas as pd

from waterledger_data import methods, records
from waterledger_models.users import frame, outdoor
from waterledger_models.users.supply_system import CUSTOMER_R, CUSTOMER_W, LOSS, SupplySystemBmi, drive_day, standalone_totals

HERE = Path(__file__).resolve().parent
STUDY = "little-river"           # the study's set (waterledger_data.methods.STUDIES)
START, END = dt.date(1999, 1, 1), dt.date(2025, 12, 31)
DAYS = (END - START).days + 1
DAY = 86400.0

# Place centroids [A: Census places and the WSCs' namesake communities, to 0.01 degree; the gridMET cell is 4 km]
PLACES = {
    "round_rock": (30.51, -97.68), "cedar_park": (30.51, -97.82), "leander": (30.58, -97.85), "brushy_creek_mud": (30.51, -97.74),
    "fern_bluff_mud": (30.53, -97.72), "hutto": (30.54, -97.55), "manville": (30.46, -97.42), "jonah": (30.65, -97.55),
    "taylor": (30.57, -97.41), "thorndale": (30.61, -97.21),
}
SHEDS = {"Round Rock": ("round_rock", "cedar_park", "leander", "brushy_creek_mud", "fern_bluff_mud"),
         "Hutto": ("hutto", "manville", "jonah"), "Taylor": ("taylor",), "Thorndale": ("thorndale",)}
CAMPUSES = {"round_rock": ("dc_switch_round_rock", "dc_sabey_round_rock"), "hutto": ("dc_skybox_hutto_2",),
            "pflugerville": ("dc_skybox_austin", "dc_heatherwilde_pflugerville")}
RESIDENTIAL = {"turf": "warm", "season": ["03-01", "11-30"]}        # [A] Texas


def study_file(name):
    """A local, checked copy of the study's file `name` (its path in the study)."""
    return methods.path(name, study=STUDY)


def station_weather(lat, lon):
    st = pd.read_csv(study_file("data/forcing/study/stations.csv"))
    k = ((st.lat - lat) ** 2 + ((st.lon - lon) * np.cos(np.radians(lat))) ** 2).idxmin()
    sta, elev = st.station[k], float(st.elev[k])

    def read(ext, cols):
        d = pd.read_csv(study_file(f"data/forcing/study/swatplus/{sta}.{ext}"), sep=r"\s+", skiprows=3, header=None, names=["yr", "jd"] + cols)
        d.index = [dt.date(int(y), 1, 1) + dt.timedelta(days=int(j) - 1) for y, j in zip(d.yr, d.jd)]
        return d[cols]
    w = read("tmp", ["tmax", "tmin"]).join(read("hmd", ["rh"])).join(read("pcp", ["pcp"])).join(read("slr", ["srad"])).join(read("wnd", ["wind"]))
    w["rh"] = np.minimum(w.rh * 100.0, 100.0)
    return outdoor.Weather({d: r for d, r in zip(w.index, w.to_dict("records"))}), sta, elev


def twdb_population():
    t = records.twdb_intake([methods.path(f"twdb/intake_municipal_{r}.csv") for r in ("G", "K")])
    return t.groupby(["survey_no", "year"]).population.max()


def systems():
    s = pd.read_csv(study_file("data/users/chain/systems.csv"), dtype={"survey": str})
    fit = pd.read_csv(study_file("data/users/chain/fit.csv"))
    shed_a = {"Round Rock": fit.a_sewered_indoor[0], "Hutto": fit.a_sewered_indoor[1], "Taylor": fit.a_sewered_indoor[2],
              "Thorndale": fit.a_sewered_indoor[3]}
    out = {}
    for shed, names in SHEDS.items():
        for n in names:
            a = shed_a[shed] if n not in ("manville", "jonah") else float(fit.b_manville_jonah[1])
            out[n] = {"survey": s.set_index("system").survey[n], "shed": shed, "sewered": float(a)}
    return out


def record_of(survey):
    """The system's own monthly use (record.csv), and with its campuses (the TWDB total net of sales)."""
    own = pd.read_csv(study_file(f"data/users/sys_{survey}/record.csv"))
    share = f"data/users/sys_{survey}_campus_share.csv"
    total = (pd.read_csv(study_file(share))[["month", "reported_m3"]].rename(columns={"reported_m3": "withdrawal_m3"})
             if share in methods.names(share, study=STUDY) else None)
    return own[["month", "withdrawal_m3"]], total


def config(name, sysinfo, pop, own, lat, elev):
    years = range(START.year, END.year + 1)
    people = {y: float(pop.get((sysinfo["survey"], str(y)), np.nan)) for y in years}
    people = {y: p for y, p in people.items() if p > 0 and not math.isnan(p)}
    cfg = {"start_date": START.isoformat(), "end_time": DAYS * DAY, "people": people, "sewered_share": sysinfo["sewered"],
           "latitude": lat, "elevation_m": elev, "residential": dict(RESIDENTIAL)}
    # commercial: each year's Jan-Feb daily rate, delivered, less residential indoor (the winter base), floored at 0
    m = SupplySystemBmi()
    m.initialize({**cfg, "end_time": DAY})
    k = m._k
    rec = own.set_index("month").withdrawal_m3
    com = {}
    for y in years:
        jf = [rec.get(f"{y}-01"), rec.get(f"{y}-02")]
        if any(x is None or math.isnan(x) for x in jf):
            continue
        rate = sum(jf) / (59 + (y % 4 == 0))
        ind = m._homes.indoor_m3(m._people(dt.date(y, 2, 1)))
        com[y] = max(rate * k - ind, 0.0)
    cfg["commercial"] = {"m3_day": com}
    return cfg


def run(cfg, weather, campus=None):
    m = SupplySystemBmi()
    m.initialize(cfg)
    names = [frame.WITHDRAWAL, frame.RETURN_TO.format("sewer"), LOSS]
    out = np.zeros((DAYS, 3))
    ptr = [m.get_value_ptr(n) for n in names]
    for i in range(DAYS):
        d = START + dt.timedelta(days=i)
        drive_day(m, weather.get(d))
        if campus is not None:
            m.set_value(CUSTOMER_W, np.array([campus.withdrawal_m3.iloc[i] / DAY]))
            m.set_value(CUSTOMER_R, np.array([campus.return_m3.iloc[i] / DAY]))
        m.update()
        out[i] = [p[0] * DAY for p in ptr]
    idx = pd.to_datetime([START + dt.timedelta(days=i) for i in range(DAYS)])
    return pd.DataFrame(out, index=idx, columns=["production", "sewer", "loss"])


def campus_daily(names):
    tot = None
    for n in names:
        d = pd.read_csv(study_file(f"data/users/{n}/daily.csv"), parse_dates=["date"]).set_index("date")
        d = d.reindex(pd.date_range(START, END)).fillna(0.0)
        tot = d if tot is None else tot + d
    return tot


def season_ratio(monthly):
    """July and August's water over January and February's, totals over every year (the study's definition: its
    plants give 1.003 Round Rock, 0.917 Hutto, 0.841 Taylor, 0.749 Thorndale). 62 days against 59.25, so a flat flow
    gives 1.046."""
    s = pd.Series(monthly).dropna()
    m = s.index.str[5:7]
    return float(s[m.isin(["07", "08"])].sum() / s[m.isin(["01", "02"])].sum())


def main():
    pop = twdb_population()
    info = systems()
    sys_rows, monthly_sewer, sewer_c, sewer_all = [], {}, {}, {}
    for name, si in info.items():
        lat, lon = PLACES[name]
        weather, sta, elev = station_weather(lat, lon)
        own, total = record_of(si["survey"])
        cfg = config(name, si, pop, own, lat, elev)
        o = run(cfg, weather)
        mon = o.resample("MS").sum()
        mon.index = mon.index.strftime("%Y-%m")
        rec = own.set_index("month").withdrawal_m3.reindex(mon.index)
        ok = rec.notna()
        sys_rows.append({"system": name, "survey": si["survey"], "station": sta, "sewershed": si["shed"],
                         "record_m3_day": rec[ok].sum() / o.loc[[m in set(rec[ok].index) for m in o.index.strftime("%Y-%m")]].shape[0],
                         "free_m3_day": mon.production[ok].sum() / o.loc[[m in set(rec[ok].index) for m in o.index.strftime("%Y-%m")]].shape[0],
                         "bias": mon.production[ok].sum() / rec[ok].sum() - 1.0,
                         "r_monthly": float(np.corrcoef(mon.production[ok], rec[ok])[0, 1]),
                         "jul_aug_over_jan_feb_free": season_ratio(mon.production[ok]),
                         "jul_aug_over_jan_feb_record": season_ratio(rec[ok]),
                         "max_day_ratio_free_median": float(o.production.groupby(o.index.year).apply(lambda x: x.max() / x.mean()).median())})
        # constrained to the system's own TWDB months: the difference on outdoor first
        rec_own = {mo: float(x) for mo, x in zip(own.month, own.withdrawal_m3)}
        rcfg = {**cfg, "record": rec_own}
        oc = run({**rcfg, "mode": "constrained", "model_totals": standalone_totals(rcfg, weather),
                  "model_outdoor_totals": standalone_totals(rcfg, weather, part="outdoor")}, weather)
        monc = oc.resample("MS").sum()
        monc.index = monc.index.strftime("%Y-%m")
        held = float((monc.production[ok] / rec[ok] - 1.0).abs().max())
        # every class alike (before Dec 7): the free month times the record over the model
        fac = (rec / mon.production).where(ok & (mon.production > 0), 1.0)
        sys_rows[-1].update({"constrained_max_rel_error": held,
                             "jul_aug_over_jan_feb_outdoor_first_sewer": season_ratio(monc.sewer[ok]),
                             "jul_aug_over_jan_feb_all_classes_sewer": season_ratio((mon.sewer * fac)[ok])})
        sw, swc, swa = mon.sewer, monc.sewer, mon.sewer * fac
        if name in CAMPUSES:
            c = campus_daily(CAMPUSES[name]).resample("MS").sum()
            c.index = c.index.strftime("%Y-%m")
            sw, swc, swa = sw + c.return_m3, swc + c.return_m3, swa + c.return_m3
        monthly_sewer[si["shed"]] = monthly_sewer.get(si["shed"], 0.0) + sw
        sewer_c[si["shed"]] = sewer_c.get(si["shed"], 0.0) + swc
        sewer_all[si["shed"]] = sewer_all.get(si["shed"], 0.0) + swa
        print(f"{name}: bias {sys_rows[-1]['bias']:+.3f}, r {sys_rows[-1]['r_monthly']:.2f}, "
              f"summer/winter free {sys_rows[-1]['jul_aug_over_jan_feb_free']:.3f} record {sys_rows[-1]['jul_aug_over_jan_feb_record']:.3f}")
    pd.DataFrame(sys_rows).round(4).to_csv(HERE / "little_river_systems.csv", index=False)

    plants = pd.read_csv(study_file("data/users/returns_vs_dmr.csv"))
    shed_rows = []
    for shed, model in monthly_sewer.items():
        p = plants[plants.sewershed.str.startswith(shed)].set_index("month").plants_m3
        mm = model.reindex(p.index)
        days = float(np.sum(pd.PeriodIndex(p.index, freq="M").days_in_month))
        mc, ma = sewer_c[shed].reindex(p.index), sewer_all[shed].reindex(p.index)
        shed_rows.append({"sewershed": shed, "plants_m3_day": p.sum() / days, "free_m3_day": mm.sum() / days,
                          "bias": mm.sum() / p.sum() - 1.0, "r_monthly": float(np.corrcoef(mm, p)[0, 1]),
                          "jul_aug_over_jan_feb_free": season_ratio(mm), "jul_aug_over_jan_feb_plants": season_ratio(p),
                          "bias_outdoor_first": mc.sum() / p.sum() - 1.0, "r_monthly_outdoor_first": float(np.corrcoef(mc, p)[0, 1]),
                          "jul_aug_over_jan_feb_outdoor_first": season_ratio(mc),
                          "bias_all_classes": ma.sum() / p.sum() - 1.0, "r_monthly_all_classes": float(np.corrcoef(ma, p)[0, 1]),
                          "jul_aug_over_jan_feb_all_classes": season_ratio(ma)})
        print(shed_rows[-1])
    pd.DataFrame(shed_rows).round(4).to_csv(HERE / "little_river_sewersheds.csv", index=False)

    # constrained with the campuses inside their cities' records (TWDB's months held)
    camp_rows = []
    for name, dcs in CAMPUSES.items():
        survey = {"round_rock": "0746600", "hutto": "0413200", "pflugerville": "0659800"}[name]
        own, total = record_of(survey)
        lat, lon = PLACES.get(name, (30.44, -97.62))            # Pflugerville [A]
        weather, sta, elev = station_weather(lat, lon)
        si = {"survey": survey, "sewered": 0.6158}               # [A] the stand-in's median for systems sewered outside the area
        cfg = config(name, si, pop, own, lat, elev)
        rec = {m: float(x) for m, x in zip(total.month, total.withdrawal_m3)}
        totals = standalone_totals({**cfg, "record": rec}, weather)
        outdoor_totals = standalone_totals({**cfg, "record": rec}, weather, part="outdoor")
        c = campus_daily(dcs)
        o = run({**cfg, "mode": "constrained", "record": rec, "model_totals": totals, "model_outdoor_totals": outdoor_totals,
                 "customers_in_record": True}, weather, c)
        # the campuses' water at the plant: their delivered water grossed by the day's loss share (LOSS over the
        # production), as Basin Ledger's chain asks a tap user's water
        o["campus_production"] = c.withdrawal_m3.to_numpy() / (1.0 - o.loss / o.production)
        mon = o.resample("MS").sum()
        mon.index = mon.index.strftime("%Y-%m")
        cm = c.resample("MS").sum()
        cm.index = cm.index.strftime("%Y-%m")
        r = pd.Series(rec).reindex(mon.index)
        ok = r.notna() & (r > 0)
        err = ((mon.production + mon.campus_production)[ok] / r[ok] - 1.0).abs()
        y25 = mon.index.str.startswith("2025")
        camp_rows.append({"city": name, "campuses": ";".join(dcs), "months": int(ok.sum()), "max_rel_error_own_plus_campuses": float(err.max()),
                          "campus_share_2025": float(mon.campus_production[y25].sum() / r[y25].sum()),
                          "campus_delivered_share_2025": float(cm.withdrawal_m3[cm.index.str.startswith("2025")].sum() / r[r.index.str.startswith("2025")].sum())})
        print(camp_rows[-1])
    pd.DataFrame(camp_rows).to_csv(HERE / "little_river_campuses.csv", index=False)


if __name__ == "__main__":
    main()
