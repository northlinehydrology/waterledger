"""Model 1.11's cooling runs: the cooling Monte Carlo on each place's ERA5 cell (design 0004), corrected toward nearby stations by quantile
mapping (design 0005; shore cells from model 1.8, land cells from 1.9), one result file per cell. From model 1.11 a run also gives the
campus's water at the power plants of each balancing authority serving the cell's places, hour by hour (design 0008, part 1, step 5), and from
3.36.0 the air there (design 0029, round 6). `waterledger era5 run ST --part k/n --workers 10` runs one part by hand.

    state_cells(ST)         {cell: {"cell": era5.cell's record, "places": [geoid, ...]}} for every place in the state's snapshot
    part(cells, k, n)       the k-th of n parts: the cells in id order, cut into n runs of near-equal size
    anchors(cells)          the stations that can correct these cells, qualified and fitted once (cached)
    cell_bas(ST, cells)     {cell: [balancing authority, ...]}: the BAs of the utilities serving the cell's places (design 0008)
    grid_factors(cid, ...)  each BA's hourly plant water per MWh over the run's hours, fit on the cell's own weather
    grid_emission_factors(cid, ...)  the same for the plants' air, lb/MWh of CO2, NOx, SO2, CH4 and N2O (design 0029, round 6)
    grid_fuel_factors(cid, ...)      the same for the gas burned there, MMBtu/MWh (design 0014, decision 11 as revised Dec 28, 2026)
    run_part(ST, k, n)      fetch the part's weather, correct it, run each cell and write CACHE/era5/runs/model<RUN_MODEL>/<cell>.json

A cell's result is written the moment it finishes, so a stopped part resumes where it stopped. With R2 set up (waterledger_data.r2:
WATERLEDGER_R2=wrangler, or R2 credentials in the environment), each raw cell series is uploaded as it is fetched and each result as it
is written, both skipped when R2 already has the same file; and before a part starts, results and raw series already in R2 are pulled,
so a part can be restarted on another machine. An upload that fails warns and leaves the local file; it never stops the run.
"""
import json, os, re, sys, warnings

import numpy as np

from waterledger_data import era5
from waterledger_data.config import CACHE

RUN_MODEL = "1.18"          # the cooling model on ERA5 cell weather, corrected toward stations near the shore and, from 1.9, inland; from 1.10 each cooling plant; from 1.11 the grid's water hour by hour; from 1.16 air-cooled chillers that respond to the air and the operator's switch setting; from 1.17 water-cooled chillers on 90.1's curve, the outside air design and the grid's screened hours; from 1.18 the grid's plant water on the thermal plant's balance (design 0026): what these runs are for; waterledger_models.snapshot_model(), held by a test (model 1.12 skips the snapshots)
SEED, MW = 7, 100.0


def default_workers():
    """Cells at once: the machine's performance cores where macOS reports them (10 on Andrew's M3 Max), else every core. With the runs
    worked in hour blocks a cell takes about as long with nine others as alone; more than the performance cores was not measured (0004, section 3)."""
    import subprocess
    try:
        return int(subprocess.run(["sysctl", "-n", "hw.perflevel0.physicalcpu"], capture_output=True, text=True, timeout=5).stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return os.cpu_count() or 1
RUNS = os.path.join(CACHE, "era5", "runs", f"model{RUN_MODEL}")
ANCHORS = os.path.join(CACHE, "era5", "anchors")
R2_RUNS = f"runs/era5/model{RUN_MODEL}"


def _say(msg):
    print(msg, file=sys.stderr, flush=True)


def state_places(state, date=None):
    """The places in the state's snapshot (the latest for this package's model, or `date`), each with geoid, name, level, lat and lon;
    for a state with no snapshot published or cached, the places of its local build (`waterledger build-state ST`), the same set."""
    from waterledger.national.data import _newest_cached, fetch_snapshot
    state = state.upper()
    try:
        folder = fetch_snapshot(state, date)
    except Exception as e:                                  # noqa: BLE001  offline: the newest complete copy we have
        folder = None if date else _newest_cached(state)
        if not folder and not date and state != "MI":       # a state not yet published: its local build's places, the ones its snapshot will carry
            from waterledger.national.data import LiveData
            _say(f"{state}: no snapshot reachable or cached ({type(e).__name__}); using the places of its local build")
            pl = LiveData(state).places()
            return [{"geoid": r.geoid, "name": r.name, "level": r.level, "lat": float(r.lat), "lon": float(r.lon)} for r in pl.itertuples()]
        if not folder:
            raise RuntimeError(f"no {state} snapshot reachable or cached ({type(e).__name__}: {e})") from e
    d = json.load(open(os.path.join(folder, "places.json"), encoding="utf-8"))
    rows = d["places"] if isinstance(d, dict) and "places" in d else d
    rows = list(rows.values()) if isinstance(rows, dict) else rows
    return [{k: r[k] for k in ("geoid", "name", "level", "lat", "lon")} for r in rows]


def state_cells(state, date=None, places=None):
    """{cell id: {"cell": era5.cell's record at the cell, "places": [{geoid, name, km, moved}]}} for the state's places."""
    out = {}
    for p in places if places is not None else state_places(state, date):
        c = era5.cell(float(p["lat"]), float(p["lon"]))
        e = out.setdefault(c["id"], {"cell": {k: c[k] for k in ("id", "lat", "lon", "land")}, "places": []})
        e["places"].append({"geoid": p["geoid"], "name": p.get("name"), "km": round(c["km"], 2), "moved": c["moved"],
                            **({"nearest": c["nearest"]["id"], "nearest_km": round(c["nearest"]["km"], 2), "nearest_land": c["nearest"]["land"]} if c["moved"] else {})})
    return dict(sorted(out.items()))


def cell_bas(state, cells, date=None):
    """{cell: sorted balancing authorities} serving the cell's places (design 0008): every utility's EIA-930 code on the place in the state's
    snapshot (energy.json's by_place) and in its own utility layer (layers.json; PUCT's in Texas), so the estimate finds whichever utility
    comes first. A new state, with no snapshot yet, takes them
    from its local build through the same call the snapshot makes. Michigan's are MISO and PJM, by its own rule
    (states.mi.provider.balancing_authority), so its cells take both. A place no territory covers takes the nearest served place's (provider.nearest_served). A cell with none takes none, and its
    estimate has no hourly grid water."""
    state = state.upper()
    if state == "MI":
        return {c: ["MISO", "PJM"] for c in cells}
    from waterledger.national.data import fetch_snapshot
    try:
        folder = fetch_snapshot(state, date)
        by_place = json.load(open(os.path.join(folder, "energy.json"), encoding="utf-8"))["by_place"]
        lp = os.path.join(folder, "layers.json")
        own = (json.load(open(lp, encoding="utf-8")) if os.path.exists(lp) else {}).get("utilities") or {}
    except Exception as e:                                  # noqa: BLE001  a new state: its local build, as its snapshot will carry it
        from waterledger_data import energy
        from waterledger.national.data import LiveData
        _say(f"{state}: no snapshot energy data ({type(e).__name__}); using the utilities of its local build")
        live = LiveData(state)
        by_place, own = energy.utilities_by_place(state, live.places()), live.layer("utilities") or {}
    for g, us in own.items():                               # the state's own utility layer (Texas's PUCT areas), which the estimate takes first
        by_place[g] = list(us) + list(by_place.get(g) or [])
    def utilities(geoid):
        if by_place.get(geoid):
            return by_place[geoid]
        try:                                                # no territory covers the place: the nearest served place's, as the estimate takes them
            from waterledger.national.provider import nearest_served
            near, _ = nearest_served(state, geoid)
        except Exception:                                   # noqa: BLE001  no places to search (a new state before its build)
            near = None
        return by_place.get(near, []) if near else []
    return {c: sorted({u["balancing_authority"] for p in v["places"] for u in utilities(p["geoid"]) if u.get("balancing_authority")})
            for c, v in cells.items()}


def grid_factors(cid, times, temps, bas):
    """{BA: {"consumed", "withdrawn", "marginal_consumed", "marginal_withdrawn"}} gal/MWh at the BA's power plants for each run hour (design
    0008, part 1, step 5). Each BA's GridTable is fit on its EIA-930 hours (2019 on) paired with the cell's own corrected temperature in the
    same UTC hours, then applied to all the run's hours, so the 30 weather years meet the grid's mix by month, hour and temperature. The run's
    times are local solar time at the cell's longitude (era5.local); the table's hours are UTC. A BA with no EIA-930 file or plant
    water table, or under a year of hours in common, is left out, with a warning naming the BA and why (3.36.0; it was silent). A month-hour-bin the fit left empty takes the BA's mean for that kind.
    Hours EIA-930 screening leaves out (grid930.intensity: spikes, dropouts, gaps) are in neither the averages nor the hour pairs of the
    marginal slope, and every factor is checked against the BA's fuel factors (model 1.17)."""
    return grid_factors_offset(times, temps, bas, round(era5.indexes(cid)[1] / 4 / 15))


def grid_factors_at(lon, times, temps, bas):
    """grid_factors for a run at a point rather than a cell, its times in local solar time at `lon` by the rule hourly_weather uses (round(lon / 15)
    hours from UTC): a facility run at its place (design 0010)."""
    return grid_factors_offset(times, temps, bas, round(lon / 15))


def grid_factors_offset(times, temps, bas, offset_h):
    """grid_factors with the run's times `offset_h` hours from UTC."""
    from waterledger_data import grid930
    from waterledger_models import grid as G

    def fit(ba, common, hours, ia, t):
        pair_ok = hours["pair_ok"][ia] if "pair_ok" in hours else None      # screened hours (model 1.17)
        return G.fit(ba, common, hours["consumed"][ia], hours["withdrawn"][ia], hours["generation"][ia], t, pair_ok=pair_ok, bounds=hours.get("bounds"))
    return _fit_bas(times, temps, bas, offset_h, grid930.intensity, fit, G.lookup, "water")


def grid_emission_factors(cid, times, temps, bas):
    """{BA: {species, "marginal_" + species}} lb/MWh at the BA's power plants for each run hour, for CO2, NOx (as NO2), SO2, CH4 and N2O (design 0029,
    round 6): grid_factors' air sibling. Each BA's EmissionTable (waterledger_models.grid.fit_emissions) is fit on its EIA-930 hours x eGRID2023's
    rates by fuel class (waterledger_data.grid930.emission_intensity), paired with the cell's corrected temperature in the same UTC hours, on the
    same screened hours and hour pairs as the water and with the same fallbacks: a BA with no EIA-930 file or eGRID rates, or under a year of hours
    in common, is left out with a warning, and a month-hour-bin the fit left empty takes the BA's mean for that kind. The marginal rates are
    reported as fit, a negative one included (a coal class falling while gas rises)."""
    return grid_emission_factors_offset(times, temps, bas, round(era5.indexes(cid)[1] / 4 / 15))


def grid_emission_factors_at(lon, times, temps, bas):
    """grid_emission_factors for a run at a point, its times in local solar time at `lon` (as grid_factors_at)."""
    return grid_emission_factors_offset(times, temps, bas, round(lon / 15))


def grid_emission_factors_offset(times, temps, bas, offset_h):
    """grid_emission_factors with the run's times `offset_h` hours from UTC."""
    from waterledger_data import grid930
    from waterledger_models import grid as G

    def fit(ba, common, hours, ia, t):
        pair_ok = hours["pair_ok"][ia] if "pair_ok" in hours else None
        return G.fit_emissions(ba, common, {k: hours[k][ia] for k in G.SPECIES}, hours["generation"][ia], t, pair_ok=pair_ok)
    return _fit_bas(times, temps, bas, offset_h, grid930.emission_intensity, fit, G.emission_lookup, "air")


def grid_fuel_factors(cid, times, temps, bas):
    """{BA: {"gas", "marginal_gas"}} MMBtu of gas burned (HHV) per MWh at the BA's power plants for each run hour (design 0014, decision 11 as revised
    Dec 28, 2026): grid_factors' gas sibling, for the water used to produce that gas (waterledger_models.gas.upstream). Each BA's FuelTable
    (waterledger_models.grid.fit_fuel) is fit on its EIA-930 gas generation x its gas heat rate (waterledger_data.grid930.gas_fuel_intensity), paired
    with the cell's corrected temperature in the same UTC hours, on the same screened hours, hour pairs and fallbacks as the water and the air."""
    return grid_fuel_factors_offset(times, temps, bas, round(era5.indexes(cid)[1] / 4 / 15))


def grid_fuel_factors_at(lon, times, temps, bas):
    """grid_fuel_factors for a run at a point, its times in local solar time at `lon` (as grid_factors_at)."""
    return grid_fuel_factors_offset(times, temps, bas, round(lon / 15))


def grid_fuel_factors_offset(times, temps, bas, offset_h):
    """grid_fuel_factors with the run's times `offset_h` hours from UTC."""
    from waterledger_data import grid930
    from waterledger_models import grid as G

    def fit(ba, common, hours, ia, t):
        pair_ok = hours["pair_ok"][ia] if "pair_ok" in hours else None
        return G.fit_fuel(ba, common, {k: hours[k][ia] for k in G.FUEL_KINDS}, hours["generation"][ia], t, pair_ok=pair_ok)
    return _fit_bas(times, temps, bas, offset_h, grid930.gas_fuel_intensity, fit, G.fuel_lookup, "gas")


def _fit_bas(times, temps, bas, offset_h, read, fit, lookup, what):
    """The fit both grid_factors and grid_emission_factors share: each BA's hours from `read`, paired with the run's temperatures in the same UTC
    hours, fit, and looked up on every run hour, with a BA left out (and a warning) where it has no hours or under a year in common."""
    from waterledger_models import grid as G
    utc = np.array(times, dtype="datetime64[m]").astype("datetime64[h]") - np.timedelta64(offset_h, "h")
    t = np.asarray(temps, dtype=float)
    month, hod, _ = G.calendar(utc)
    out = {}
    for ba in bas:
        try:
            hours = read(ba)
        except (FileNotFoundError, KeyError) as e:
            warnings.warn(f"no hourly grid {what} for {ba}: {e}", stacklevel=3)
            continue
        common, ia, ib = np.intersect1d(hours["hour"].astype("datetime64[h]"), utc, return_indices=True)
        if len(common) < 8760:
            warnings.warn(f"no hourly grid {what} for {ba}: {len(common)} hours in common with the run's weather, under a year", stacklevel=3)
            continue
        table = fit(ba, common, hours, ia, t[ib])
        f = {k: np.asarray(v, dtype=float) for k, v in lookup(table, month, hod, t).items()}
        out[ba] = {k: np.where(np.isfinite(v), v, np.nanmean(v)) for k, v in f.items()}
    return out


def part(cells, k, n):
    """The k-th (1-based) of n parts of `cells`, in id order, near-equal in size, so parts never overlap and together cover every cell."""
    ids = sorted(cells)
    if not 1 <= k <= n:
        raise ValueError(f"part {k}/{n}: k must be 1 to {n}")
    lo, hi = (k - 1) * len(ids) // n, k * len(ids) // n
    return ids[lo:hi]


def parse_part(text):
    m = re.fullmatch(r"(\d+)/(\d+)", text or "1/1")
    if not m:
        raise ValueError(f"--part {text!r}: give k/n, such as 2/3")
    return int(m[1]), int(m[2])


# --- anchors: the stations that correct the cells (design 0005) -------------------------------------------------------------------

def _elevations():
    """ISD's station elevations (m) by USAF-WBAN, from isd-history."""
    import csv

    from waterledger_data import climate
    path = climate._fetch(climate.ISD_HISTORY, os.path.join(climate.RAW, "isd", "isd-history.csv"))
    bad = ("", "-999", "-999.0", "-0999.0", "+9999.0")
    return {f"{r['USAF']}-{r['WBAN']}": float(r["ELEV(M)"]) for r in csv.DictReader(open(path, encoding="utf-8")) if r["ELEV(M)"] not in bad}


def candidates(cells):
    """The ISD (one ID or linked) and ECCC sites that could correct a cell in `cells`, before the 85% rule: for a shore cell, those within
    R_KM whose own nearest cell is a shore cell; for a land cell (model 1.9), those within R_KM whose own nearest cell is a land cell. `cells`: {id: {"cell": {lat, lon, land}}}.
    A station keeps its land-rule cell (`cell`, `cell_land`) as a place there would get it, and is judged a shore station by its nearest
    (`shore_land`; Nov 5)."""
    from waterledger_data import climate
    from waterledger_models import quantile_mapping as Q
    if not cells:
        return []
    pts = np.array([(c["cell"]["lat"], c["cell"]["lon"]) for c in cells.values()])
    shore = np.array([c["cell"]["land"] < Q.SHORE_LAND for c in cells.values()])
    elev = _elevations()
    sites = [{**s, "source": "isd-linked" if "parts" in s else "isd", "elev_m": elev.get(s.get("fallback_for", s["id"]))} for s in climate.isd_sites()]
    sites += [{**s, "source": "eccc"} for s in climate.eccc_sites()]
    out = []
    for s in sites:
        near_cells = Q.km(pts[:, 0], pts[:, 1], s["lat"], s["lon"]) <= Q.R_KM
        if not near_cells.any():
            continue
        try:
            own, near = era5.cell(s["lat"], s["lon"]), era5.cell(s["lat"], s["lon"], land=None)
        except ValueError:                                  # outside the shipped grid
            continue
        on_shore = near["land"] < Q.SHORE_LAND
        if (near_cells & (shore if on_shore else ~shore)).any():
            out.append({**s, "cell": own["id"], "cell_land": own["land"], "shore_land": near["land"]})
    return out


def anchor(site, store=None):
    """One station qualified under the snapshots' rule and fitted (quantile_mapping.fit on its own hours), cached in ANCHORS as
    <id>.json (and <id>.<quantile_mapping.FIT>.npy, its quantiles): the station record quantile_mapping.correct takes, or None if it fails the 85% rule."""
    from waterledger_data import climate
    from waterledger_models import quantile_mapping as Q
    os.makedirs(ANCHORS, exist_ok=True)
    q_name = f"{site['id']}.{Q.FIT}.npy"                   # the fit is keyed by what it fits (model 1.10: T and Td); a fit of another kind is never reused
    meta_path, q_path = os.path.join(ANCHORS, site["id"] + ".json"), os.path.join(ANCHORS, q_name)
    if not os.path.exists(meta_path) and store:
        store.get(f"anchors/{site['id']}.json", meta_path)
    if not os.path.exists(q_path) and store:
        store.get(f"anchors/{q_name}", q_path)
    if os.path.exists(meta_path):
        meta = json.load(open(meta_path, encoding="utf-8"))
        if not meta["qualifies"]:
            return None
        if os.path.exists(q_path):
            return {**meta, "shore_land": site.get("shore_land", meta["cell_land"]), "qt": np.load(q_path)}
    got = (climate.eccc_hourly if site["source"] == "eccc" else climate.isd_hourly)(site)
    keep = ("id", "name", "state", "source", "lat", "lon", "elev_m", "cell", "cell_land", "shore_land", "parts", "fallback_for")
    meta = {k: site[k] for k in keep if k in site} | {"qualifies": bool(got)}
    if got:
        times, t, rh, share, screen = got
        t = np.asarray(t, float)
        g = np.log(np.asarray(rh, float) / 100) + era5.MAGNUS[0] * t / (era5.MAGNUS[1] + t)
        td = era5.MAGNUS[1] * g / (era5.MAGNUS[0] - g)
        np.save(q_path, Q.fit(times, t, td))
        meta |= {"share_observed": share, "screen": screen}
    json.dump(meta, open(meta_path, "w", encoding="utf-8"), indent=1, default=str)
    if store:
        store.put(f"anchors/{site['id']}.json", meta_path)
        if got:
            store.put(f"anchors/{q_name}", q_path)
    return {**meta, "shore_land": site.get("shore_land", meta["cell_land"]), "qt": np.load(q_path)} if got else None


def anchors(cells, store=None):
    """The qualified stations for `cells` (quantile_mapping's station records). A linked fallback (climate.isd_sites' "fallback_for")
    is tried only where its station fails the 85% rule on its own ID, so a station that qualifies keeps its own record."""
    out, failed = [], set()
    cands = candidates(cells)
    for s in [s for s in cands if "fallback_for" not in s] + [s for s in cands if "fallback_for" in s]:
        if "fallback_for" in s and s["fallback_for"] not in failed:
            continue
        a = anchor(s, store)
        if a:
            out.append(a)
        else:
            failed.add(s["id"])
    return out


# --- runs ---------------------------------------------------------------------------------------------------------

def result_path(cid):
    return os.path.join(RUNS, f"{cid}.json")


def _summer_pm(times, t):
    m = np.array([x[5:7] in ("06", "07", "08") and 12 <= int(x[11:13]) < 18 for x in times])
    return float(np.mean(np.asarray(t)[m]))


def weather(cid, stations):
    """A cell's run weather: (times, temp_c, rh_pct, correction note), corrected under 0005 where a station is near enough (a shore cell from
    shore stations within 100 km; from model 1.9 a land cell from land stations within 100 km). The note records what was done and the change it made."""
    from waterledger_models import quantile_mapping as Q
    from waterledger_models.datacenter.physics import design_dry_bulb
    times, t, td = era5.local(cid)
    c = {"lat": era5.indexes(cid)[0] / 4, "lon": era5.indexes(cid)[1] / 4, "land": era5.land(cid), "elev_m": era5.elevation(cid)}
    tc, tdc, note = Q.correct(times, t, td, c, stations)
    if note["applied"]:
        note["change"] = {"design_dry_bulb_c": [design_dry_bulb(t), design_dry_bulb(tc)], "summer_afternoon_c": [_summer_pm(times, t), _summer_pm(times, tc)],
                          "mean_dew_point_c": [float(td.mean()), float(tdc.mean())]}
        by_id = {s["id"]: s for s in stations}
        note["stations"] = [{"id": i, "name": n, "source": by_id[i]["source"], "km": k, "weight": w, "elev_m": by_id[i].get("elev_m")}
                            for i, n, k, w in note["stations"]]
    return times, list(tc), list(era5.rh_from(tc, tdc)), note


def _record(cid, cells, times, temps, note, res, draws):
    from waterledger_models.datacenter.physics import design_dry_bulb
    raw = era5.raw_path(cid)
    meta = json.load(open(raw[:-4] + ".json", encoding="utf-8"))
    c = cells[cid]["cell"]
    return {"cell": cid, "lat": c["lat"], "lon": c["lon"], "land": c["land"], "elev_m": era5.elevation(cid), "model_version": RUN_MODEL,
            "draws": draws, "seed": SEED, "mw": MW, "period": f"{era5.FIRST}-{era5.LAST}", "hours": len(times), "time": "local solar",
            "design_dry_bulb_c": design_dry_bulb(temps), "correction": note, "grid": {"bas": cells[cid].get("bas", []), "design": "0008",
            "years": "EIA-930 2019 on, with the cell's weather", "note": "each BA's own generation; imports not counted",
            "air": "0029 round 6: eGRID2023 rates by fuel class on EIA-930's mix",
            "fuel": "0014 decision 11 (Dec 28, 2026): gas burned, EIA-930's gas generation x eGRID2023's gas heat rate"},
            "weather": {"source": meta["request"]["source"], "fetched": meta["fetched"], "sha256": meta["sha256"], "attribution": era5.ATTRIBUTION,
                        "citation": era5.CITATION},
            **by_plant(res)}


def by_plant(res):
    """A run's results as a cell record carries them: per_100mw for the default plant, per_100mw_plants for the others (model 1.10). A run of one plant
    (cooling.run_location, or a stand-in in tests) is the default's."""
    from waterledger_models.datacenter.physics import DEFAULT_PLANT, PLANTS
    if not set(res) <= set(PLANTS):
        return {"per_100mw": res}
    return {"plant": DEFAULT_PLANT, "per_100mw": res[DEFAULT_PLANT], "per_100mw_plants": {k: v for k, v in res.items() if k != DEFAULT_PLANT}}


def _raw_keys(cid):
    path = era5.raw_path(cid)
    date = os.path.basename(path)[:-4]
    return [(f"era5/{cid}/{date}.npz", path), (f"era5/{cid}/{date}.json", path[:-4] + ".json")]


def push_raw(store, cid):
    """Upload a cell's raw series and its record to era5/<cell>/<fetch date>, and point era5/<cell>/latest.json at them."""
    ok = all(store.put(k, p) for k, p in _raw_keys(cid))
    if ok:
        store.put(f"era5/{cid}/latest.json", era5.raw_path(cid)[:-4] + ".json")
    return ok


def pull(store, ids):
    """Before a part starts: copy down the results and raw series R2 has and this machine doesn't. Returns (results, raw) counts."""
    from concurrent.futures import ThreadPoolExecutor

    def one(cid):
        res = os.path.exists(result_path(cid)) or store.get(f"{R2_RUNS}/{cid}.json", result_path(cid))
        raw = bool(era5.raw_path(cid))
        if not raw:
            d = os.path.join(era5.RAW, cid)
            latest = os.path.join(d, ".r2-latest.json")
            if store.get(f"era5/{cid}/latest.json", latest):
                date = json.load(open(latest, encoding="utf-8"))["fetched"]
                raw = store.get(f"era5/{cid}/{date}.json", os.path.join(d, f"{date}.json")) and store.get(f"era5/{cid}/{date}.npz", os.path.join(d, f"{date}.npz"))
                os.remove(latest)
        return bool(res), bool(raw)
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(one, ids))
    return sum(r for r, _ in got), sum(w for _, w in got)


def _ignore_interrupts():
    """A worker's start: Ctrl-C goes to the whole terminal's process group, and only the main process should act on it."""
    import signal
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _stop(pool):
    """Cancel the cells not started and end the workers now; a cell in progress is lost and runs again next time. The workers are
    taken before shutdown, which forgets them, and ended first, so the pool's manager thread sees them gone and Python's exit, which
    joins that thread, doesn't wait on cells that will never finish."""
    procs = list((getattr(pool, "_processes", None) or {}).values())
    for p in procs:
        p.terminate()
    pool.shutdown(wait=False, cancel_futures=True)
    for p in procs:
        p.join(5)


def _grid_kw(cid, cells, times, temps):
    bas = cells[cid].get("bas")
    return {"grid": grid_factors(cid, times, temps, bas), "air": grid_emission_factors(cid, times, temps, bas),
            "fuel": grid_fuel_factors(cid, times, temps, bas)} if bas else {}


def _short_of_air(ids):
    """The done cells whose run has no grid air (run before 3.36.0) or no grid gas (run before the gas production water, Dec 28, 2026): the cells
    `waterledger era5 run --add-grid-air` runs again. Their water and electricity come out the same, the draws and weather being the same; the run
    adds grid_<BA>_air_* and grid_<BA>_fuel_* beside them."""
    out = []
    for c in ids:
        path = result_path(c)
        if os.path.exists(path):
            g = json.load(open(path, encoding="utf-8")).get("grid") or {}
            if not (g.get("air") and g.get("fuel")):
                out.append(c)
    return out


def _short_of_bas(ids, cells):
    """The done cells whose run fit grid water for fewer balancing authorities than `cells` asks: a cell on a state line, run first for the
    neighbor (Pennsylvania's PJM at Binghamton's cell, where New York's places take NYIS). Each gets its run's BAs and these together, so
    the rerun serves both states; a cell's own numbers don't change, its draws and weather being the same."""
    out = []
    for c in ids:
        want = set(cells[c].get("bas") or [])
        path = result_path(c)
        if not want or not os.path.exists(path):
            continue
        have = set((json.load(open(path, encoding="utf-8")).get("grid") or {}).get("bas") or [])
        if not want <= have:
            cells[c]["bas"] = sorted(want | have)
            out.append(c)
    return out


def run_part(state, k=1, n=1, workers=6, draws=None, store=None, cells=None, run=None, fetch=None, add_air=False):
    """Run part k of n of a state's cells, every cooling plant (cooling.run_plants); return {cell: result path}. `run` and `fetch` stand in for cooling.run_plants and
    era5.fetch in tests; `cells` for state_cells(state). add_air: also run again the done cells that have no grid air or no grid gas
    (_short_of_air), so the state's snapshot can carry them; off by default, since it reruns every cell run before 3.36.0, and before the grid gas.

    Ctrl-C stops it cleanly: the cells not started are cancelled and the workers ended (a cell in progress runs again next time),
    uploads under way finish, and uploads not yet started are dropped with a warning; the next start uploads them, since it sends
    every done cell's result and raw series that R2 doesn't have (skipped by checksum where it does)."""
    from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed

    from waterledger_models.datacenter import cooling
    from waterledger_models.datacenter.physics import DRAWS
    draws = draws or DRAWS
    real = run is None                                      # the package's own run, not a stand-in from a test
    run, fetch = run or cooling.run_plants, fetch or era5.fetch
    cells = cells if cells is not None else state_cells(state)
    if real:                                         # the grid's water hour by hour (model 1.11): each cell's balancing authorities
        for c, bas in cell_bas(state, cells).items():
            cells[c]["bas"] = bas
    ids = part(cells, k, n)
    _say(f"{state.upper()} part {k}/{n}: {len(ids)} cells" + (f"; R2 ({store.name}) on" if store else "; R2 off"))
    if store:
        res, raw = pull(store, ids)
        _say(f"from R2: {res} results, {raw} raw series already there")
    short = _short_of_bas(ids, cells)
    if short:
        _say(f"{len(short)} done cells lack a balancing authority this state's places need (a neighbor's run); running them again with both: "
             + ", ".join(short[:5]) + ("..." if len(short) > 5 else ""))
    no_air = [c for c in _short_of_air(ids) if c not in short] if add_air else []
    if no_air:
        _say(f"{len(no_air)} done cells have no grid air or no grid gas; running them again to add them")
    todo = [c for c in ids if c in short or c in no_air or not os.path.exists(result_path(c))]
    missing = [c for c in todo if not era5.raw_path(c)]
    if missing:
        _say(f"fetching {len(missing)} cells from the open copy")
        fetch(missing)
    stations = anchors({c: cells[c] for c in todo}, store) if todo else []
    _say(f"{len(ids) - len(todo)} cells done before, {len(todo)} to run; {len(stations)} stations to correct them")
    os.makedirs(RUNS, exist_ok=True)
    out = {c: result_path(c) for c in ids if c not in todo}
    uploads, sent = ThreadPoolExecutor(2), []               # uploads go up while the cells run; put() never raises
    if store:
        for c in ids:                                       # every cell's raw series, and the results already done: skipped by checksum where R2 has them
            if era5.raw_path(c):
                sent.append(uploads.submit(push_raw, store, c))
            if c in out:
                sent.append(uploads.submit(store.put, f"{R2_RUNS}/{c}.json", out[c]))

    def finish(cid, times, temps, note, res):
        path = result_path(cid)
        json.dump(_record(cid, cells, times, temps, note, res, draws), open(path + ".part", "w", encoding="utf-8"))
        os.replace(path + ".part", path)
        out[cid] = path
        if store:
            sent.append(uploads.submit(store.put, f"{R2_RUNS}/{cid}.json", path))
        _say(f"  {cid} done ({len(out)}/{len(ids)})" + (", corrected" if note["applied"] else ""))

    interrupted = False
    try:
        if workers <= 1:
            for cid in todo:
                times, temps, rhs, note = weather(cid, stations)
                finish(cid, times, temps, note, run(times, temps, rhs, n=draws, seed=SEED, mw=MW, **_grid_kw(cid, cells, times, temps)))
            return out
        pool = ProcessPoolExecutor(workers, initializer=_ignore_interrupts)
        try:
            queue, live = list(todo), {}
            while queue or live:
                while queue and len(live) < 2 * workers:        # weather for a few cells ahead, not the whole part, in memory
                    cid = queue.pop(0)
                    times, temps, rhs, note = weather(cid, stations)
                    live[pool.submit(run, times, temps, rhs, n=draws, seed=SEED, mw=MW, **_grid_kw(cid, cells, times, temps))] = (cid, times, temps, note)
                done = next(as_completed(live))
                cid, times, temps, note = live.pop(done)
                finish(cid, times, temps, note, done.result())
        except BaseException:
            _stop(pool)
            raise
        pool.shutdown(wait=True)
        return out
    except KeyboardInterrupt:
        interrupted = True
        _say(f"interrupted: {len(out)} of {len(ids)} cells done and kept; the cells in progress run again next time")
        raise
    finally:
        if interrupted:
            dropped = sum(f.cancel() for f in sent)
            if dropped:
                _say(f"Water Ledger R2: {dropped} uploads not started were dropped; the next start sends them")
            _say("waiting for the uploads under way to finish")
        uploads.shutdown(wait=True)
