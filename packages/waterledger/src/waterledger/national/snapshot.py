"""Write a state's snapshot (design 0003): the files the package and waterledger.org read, plus a manifest.

    <out>/<ST>/<date>/manifest.json   what the snapshot is: state, date, format and model versions, sources, files with
                                      sizes and checksums, and the build's statewide checks; format 3 adds "cells" (each cell
                                      file's size and checksum, read when a place needs it), "cell_rule", "weather" (ERA5, its
                                      citation, licence and fetch dates) and "correction" (0005's method, the stations, ISD's
                                      citation and, where a Canadian station is used, ECCC's licence and attribution)
                      places.json     every place: Census ID, name, kind, level, county, point, climate division; format 3: its
                                      ERA5 cell, distance, land fraction, whether the land rule moved it, and weather_corrected
                      cells/          format 3: cells/<cell>.json, each cell's cooling results per 100 MW and how its weather was
                                      made; cells/index.json, every cell's center, land fraction and places (national.cells)
                      places.parquet  the same places with boundaries (GeoParquet, for point lookups and maps in Python)
                      supply.json     water systems, and the ones serving each place with their shares
                      wastewater.json sewer plants
                      receiving.json  each place's watersheds; impairments and TMDLs by HUC12; each place's downstream path; places on a Great Lake
                      climate.json    climate divisions (station, what its screens removed; in format 2 cooling results per 100 MW), staff water draws, design
                                      storms and rainfall by county, lake-source results for the state's Great Lakes
                      energy.json     utilities by place, their loads, grid region and power-plant water per kWh
                      wateruse.json   water use by county: USGS's 2015 estimates ("national") and the state's own reported
                                      figures where Water Ledger has them ("state"), each with its basis (format 2)
                      inputs/         the downloaded files behind wateruse.json (the state's USGS rows; ODNR's records, TWDB's
                                      CSV or DEQ's table as read), listed in the manifest's "inputs" with checksums; the
                                      package doesn't download them

Run after `waterledger build-state` (which fills the cache): `waterledger snapshot OH --out DIR`.

`--no-cells` writes the same files without the ERA5 cells (no cells/, no cell fields on the places, no weather or correction
in the manifest) for local use before the cell runs, such as northline-data's trackers, which read only places, supply and
energy. Its manifest says `"no_cells": true` and `publish` refuses it; the full snapshot is written again once the cells are run.
"""
import datetime, hashlib, json, os

from waterledger import states
from waterledger_data.config import CACHE

SNAPSHOT_ID = r"\d{4}-\d{2}-\d{2}(\.\d+)?"    # a date, with .2, .3 ... for another snapshot of a state built the same day; a published snapshot never changes
FORMAT = 3              # 2 (Oct 30, 2026): adds wateruse.json and inputs/; readers treat a format 1 snapshot as having no water use.
                        # 3 (model 1.8, Nov 4, 2026): cooling by ERA5 cell (cells/, the places' cell fields, the manifest's cells, weather and
                        # correction); climate.json's divisions keep their stations, for rainfall, salt and golf, but no cooling results
WATERUSE_FORMAT = 1
DOWNSTREAM_HUCS = 25


def _write(path, obj):
    """JSON with sorted keys, so a file's checksum changes only when its data does. Paths were keyed through a set of strings, whose order differs between Python runs,
    which is why two builds of Virginia's receiving.json differed only in key order."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, separators=(",", ":"), sort_keys=True)


def _downstream(state, starts):
    """{start huc12: [codes, up to DOWNSTREAM_HUCS]} and {code: {"n", "i"}} for every reach on those paths. Paths follow the
    state's own WBD links and continue through the tracer only where the water leaves the state (once per exit)."""
    from waterledger_data import receiving as rc
    H = rc.by_huc12(state)
    reaches = {h: {"n": v["n"], "i": v.get("i", []), "a": v.get("a", 0)} for h, v in H.items()}
    exits = {}
    paths = {}
    from tqdm.auto import tqdm
    for s in tqdm(starts, desc=f"{state} downstream paths", unit="watershed", disable=None):
        path, h = [], s
        while h and len(path) < DOWNSTREAM_HUCS:
            if h in H:
                path.append(h)
                nxt = H[h]["t"]
                if nxt is None and h not in exits:                        # leaves the state (or ends): continue with the tracer
                    exits[h] = rc.downstream(h, hops=DOWNSTREAM_HUCS)
                h = nxt if nxt is not None else None
                if nxt is None and len(exits[path[-1]]) > 1:
                    for r in exits[path[-1]][1:DOWNSTREAM_HUCS - len(path) + 1]:
                        path.append(r["code"])
                        reaches.setdefault(r["code"], {"n": r["name"], "i": r["listings"], "a": int(bool(r.get("assessed")))})
            else:
                break
        paths[s] = path
    used = {c for p in paths.values() for c in p}
    return paths, {c: reaches[c] for c in used if c in reaches}


def write_water_use(state, folder, state_layer=None):
    """Write wateruse.json (USGS's 2015 county estimates and the state's own layer, if any) and the downloaded inputs behind it
    (inputs/wateruse/). `state_layer` replaces waterledger_data.wateruse.state_layer(state) (Michigan passes EGLE's). Returns
    the manifest's entries: (source description, {input path: bytes and checksum}, {layer: data year})."""
    from waterledger_data import wateruse
    national = wateruse.usgs_2015(state)
    st = wateruse.state_layer(state) if state_layer is None else state_layer
    _write(os.path.join(folder, "wateruse.json"), {"format": WATERUSE_FORMAT, "national": national, "state": st})
    inputs = {}
    for name, data in sorted(wateruse.inputs(state).items()):
        rel = f"inputs/wateruse/{name}"
        os.makedirs(os.path.dirname(os.path.join(folder, rel)), exist_ok=True)
        open(os.path.join(folder, rel), "wb").write(data)
        inputs[rel] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    b = national["basis"]
    src = f"USGS 2015 county estimates, revised (doi:{b['doi']})"
    if st:
        src += f"; {st['basis']['citation']}, {st['basis']['year']} ({st['basis']['kind']} {st['basis']['measure']})"
    return src, inputs, {"national": b["year"], "state": st["basis"]["year"] if st else None}


def pointer(existing, state, snapshot_id, model):
    """The state's latest.json after publishing `snapshot_id` of `model`. by_model names the newest snapshot for each model version, which is what a package reads;
    `latest` stays where it is, for packages before 3.8.1, so they are not moved onto numbers they do not understand."""
    existing = existing or {}
    return {"state": state, "latest": existing.get("latest", snapshot_id), "current": snapshot_id, "by_model": {**existing.get("by_model", {}), model: snapshot_id}}


def _oldest_download():
    """The date of the oldest file in the cache: a rebuild reuses the month's raw downloads, so a snapshot's own date doesn't say when its sources were read."""
    times = [os.path.getmtime(os.path.join(d, f)) for d, _, names in os.walk(CACHE) for f in names]
    return datetime.date.fromtimestamp(min(times)).isoformat() if times else None


def write(state, out, date=None, checks=None, runs_dir=None, no_cells=False):
    """Write the snapshot for `state` under out/<ST>/<date>/ from the cached layers and the ERA5 cells' runs (`runs_dir`, default
    CACHE/era5/runs/model1.8; every cell the state's places use must have one); returns the snapshot folder."""
    from waterledger.national import cells, climate as nc
    from waterledger_data import era5
    from waterledger_data import divisions, energy, greatlakes, power as pw, receiving, supply, wastewater
    from waterledger_models import MODEL_VERSION
    from waterledger_models.datacenter import cooling as cw
    from waterledger_models.datacenter.physics import DRAWS
    import waterledger
    import waterledger_data
    import waterledger_models
    state = state.upper()
    date = date or datetime.date.today().isoformat()
    folder = os.path.join(out, state, date)
    os.makedirs(folder, exist_ok=True)
    from waterledger.national.data import LiveData as _Live
    pl = _Live(state).places()
    cd = divisions.county_divisions()

    pl.to_parquet(os.path.join(folder, "places.parquet"))
    rows = [{"geoid": r.geoid, "name": r.name, "base": r.base, "kind": r.kind.lower(), "level": r.level, "county": r.county,
             "county_fips": r.county_fips, "lat": round(float(r.lat), 5), "lon": round(float(r.lon), 5), "division": cd.get(r.county_fips)}
            for r in pl.itertuples()]
    # each place's ERA5 cell, from the same rounded point era5 run used (design 0004); the cells' results go in cells/
    if no_cells:                                  # local use before the cell runs: no cell fields, nothing to publish
        at, cell_files, weather, correction = {r["geoid"]: {} for r in rows}, None, None, None
    else:
        at, cell_files, weather, correction = cells.write(folder, rows, runs_dir)
    _write(os.path.join(folder, "places.json"), {"places": [{**r, **at[r["geoid"]]} for r in rows]})

    sy = supply.water_systems(state)
    by = supply.systems_by_place(state, pl)
    from waterledger.national.data import LiveData
    live = LiveData(state)
    # places with no system on 5% or more of them: the nearest sizable one (supply.nearest_sizable)
    nearest = {g: [w["pwsid"], km] for g, (w, km) in live.nearest_systems([g for g in pl.geoid if not any(v["share"] >= supply.SERVES_SHARE for v in by.get(g, []))]).items() if w}
    _write(os.path.join(folder, "supply.json"), {
        "systems": {r.pwsid: {"name": r.name, "population": int(r.population or 0), "connections": int(r.connections or 0)} for r in sy.itertuples()},
        "by_place": {g: [[w["pwsid"], w["share"]] for w in ws] for g, ws in by.items()}, "nearest": nearest,
        "sellers": supply.sellers(state)})                     # who each system buys from (design 0023)

    _write(os.path.join(folder, "wastewater.json"), {"plants": wastewater.plants(state), "served": wastewater.served_by(state, pl)})      # design 0023

    sheds = receiving.watersheds_by_place(state, pl)
    starts = sorted({v["h12"][0]["code"] for v in sheds.values() if v["h12"]})
    paths, reaches = _downstream(state, starts)
    shore = greatlakes.near(pl)
    _write(os.path.join(folder, "receiving.json"), {"by_place": sheds, "reaches": reaches, "downstream": paths, "great_lakes": shore,
                                                     "attains": dict(zip(("organization", "cycle"), receiving.organization(state)))})

    storms, rain = nc.storms_and_rain(state)
    divs = nc.division_stations(state)            # format 3: the divisions' stations, for rainfall, salt and golf; cooling is by cell
    _write(os.path.join(folder, "climate.json"), {"divisions": divs, "staff_runs": cw.staff_runs(DRAWS),         # the model's own draws, as Michigan's build has used (design 0011: 200 before, in every state)
                                                   "design_storms_in": storms, "rain_in": rain, "rain_from": nc.rain_from(state), "salt_events": nc.salt_events(divs),
                                                   "lake_source": nc.lake_source(sorted({v["lake"] for v in shore.values()}))})

    us = energy.mark_counties(state, energy.utilities_by_place(state, pl), pl)       # EIA-861 county lists, for the screen (design 0011)
    loads = energy.loads(state)
    bas = {u["balancing_authority"] for v in us.values() for u in v if u["balancing_authority"]}
    _write(os.path.join(folder, "energy.json"), {"by_place": us, "loads": {str(k): v for k, v in loads.items()},
                                                  "grid_water": {b: w for b, w in energy.grid_water().items() if b in bas},
                                                  "residential": pw.residential(state, pw.latest_eia861()), "state_retail_mwh": pw.state_retail_mwh(state, pw.latest_eia861())})

    wu_source, inputs, wu_years = write_water_use(state, folder)

    from waterledger_data import layers
    own = layers.build(state, pl)                 # the state's own layers on the base (design 0011): read by the provider wherever present
    if own:
        _write(os.path.join(folder, "layers.json"), own)

    files = {}
    for name in sorted(os.listdir(folder)):
        if name == "manifest.json" or os.path.isdir(os.path.join(folder, name)):
            continue
        data = open(os.path.join(folder, name), "rb").read()
        files[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    from waterledger.national.era5 import RUN_MODEL
    manifest = {"format": FORMAT, "state": state, "fips": next(f for f, s in states.FIPS.items() if s == state), "date": date,
                "model_version": RUN_MODEL,                 # the cooling numbers are the cell runs' (model 1.8), whatever MODEL_VERSION the writing package has
                "package_model_version": MODEL_VERSION, "packages": {"waterledger": waterledger.__version__, "waterledger-data": waterledger_data.__version__,
                                                              "waterledger-models": waterledger_models.__version__},
                "sources": {"places": "Census TIGERweb", "supply": "EPA CWS service areas, SDWIS", "wastewater": "EPA CWNS 2022, ECHO",
                            "receiving": "USGS WBD, EPA ATTAINS (assessments by HUC12), Natural Earth 1:50m lakes", "climate": "NOAA ISD, NCEI climate divisions, Atlas 14, Climate at a Glance, NOAA GLERL",
                            "cooling_weather": "Copernicus ERA5 (Open-Meteo's open copy), corrected near the shore toward NOAA ISD and ECCC stations (designs 0004, 0005)",
                            "energy": "HIFLD retail service territories (PNNL), EIA-861, Siddik et al. 2024", "wateruse": wu_source},
                "water_use_years": wu_years, "inputs_downloaded_since": _oldest_download(), "files": files, "inputs": inputs, "checks": checks,
                "cells": cell_files, "cell_rule": {"land_at_least": era5.LAND}, "weather": weather, "correction": correction,
                "layers": layers.describe(state)}
    if no_cells:
        manifest["no_cells"] = True
    _write(os.path.join(folder, "manifest.json"), manifest)
    return folder
