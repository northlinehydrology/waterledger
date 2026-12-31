"""Michigan receiving waters and sewer plants, cached under engine/data/raw/waters/.

Sources (all public):
  EPA ATTAINS        2026 Integrated Report assessment units and parameters for Michigan (EGLE's 303(d)/305(b) listings),
                     via the ATTAINS_Assessment map service (no key needed)
  USGS WBD           HUC12 downstream links (tohuc), via The National Map REST
  NOAA NCEI          county annual precipitation, 1991-2020 mean (Climate at a Glance, nClimGrid)
  EPA ECHO           Michigan sewer plants (POTWs): location, receiving water, combined sewer flag, last year's average flow
"""
import collections, functools, glob, json, os, re, time, urllib.error, urllib.parse, urllib.request

from waterledger_data.config import CACHE
from waterledger_data.fetching import save

RAW = os.path.join(CACHE, "waters")
ATTAINS = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
WBD6 = "https://hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer/6/query"
ECHO = "https://echodata.epa.gov/echo/cwa_rest_services"

# ATTAINS parameter groups -> plain groups. Runoff and wastewater can add to the first set; the "fish" group is legacy
# contamination (mercury, PCBs, PFAS in fish tissue) that a new campus would not change much.
GROUPS = {
    "SEDIMENT": "sed", "TURBIDITY": "sed",
    "CAUSE UNKNOWN - IMPAIRED BIOTA": "bio", "CAUSE UNKNOWN": "bio",
    "NUTRIENTS": "nut", "ALGAL GROWTH": "nut", "NOXIOUS AQUATIC PLANTS": "nut",
    "ORGANIC ENRICHMENT/OXYGEN DEPLETION": "do",
    "PATHOGENS": "ecoli",
    "TEMPERATURE": "temp",
    "SALINITY/TOTAL DISSOLVED SOLIDS/CHLORIDES/SULFATES": "salt",
    "HYDROLOGIC ALTERATION": "flow", "HABITAT ALTERATIONS": "flow",
    "OIL AND GREASE": "oil",
    "METALS (OTHER THAN MERCURY)": "metal", "PH/ACIDITY/CAUSTIC CONDITIONS": "metal",
    "MERCURY": "fish", "POLYCHLORINATED BIPHENYLS (PCBS)": "fish", "PER- AND POLYFLUOROALKYL SUBSTANCES (PFAS)": "fish",
    "DIOXINS": "fish", "PESTICIDES": "fish", "TOXIC ORGANICS": "fish", "TOTAL TOXICS": "fish",
}
LABELS = {
    "sed": "Sediment", "bio": "Fish and stream insects in poor shape", "nut": "Phosphorus and algae", "do": "Low oxygen",
    "ecoli": "Bacteria (E. coli)", "temp": "Water too warm", "salt": "Salt (chloride)", "flow": "Flow and habitat changes",
    "oil": "Oil and grease", "metal": "Metals", "fish": "Chemicals in fish (mercury, PCBs, PFAS)",
}
ORDER = ["sed", "nut", "temp", "salt", "do", "bio", "flow", "ecoli", "oil", "metal", "fish"]


def _echo_error(d):
    """ECHO's own error message, which it sends with HTTP 200 inside Results ("QueryID 937 not found in ECHO."), or None."""
    r = d.get("Results") if isinstance(d, dict) else None
    e = r.get("Error") if isinstance(r, dict) else None
    if not e:
        return None
    return (e.get("ErrorMessage") if isinstance(e, dict) else None) or str(e)


def _get(url, params, timeout=180, tries=8, wait=15):
    """One answer from a public service. A busy service (a 429 or 5xx, or an error in a 200 answer) or a dropped connection is asked again;
    a build shouldn't stop for either. Waits double up to 5 minutes (about 18 in all). A Retry-After that asks for longer is honored. ECHO
    turned nightly runs away with 429s for more than 4 minutes at a time in Dec 2026. Any other 4xx won't change, so it fails at once."""
    from waterledger_data.places import checked
    for i in range(tries):
        pause = min(wait * 2 ** i, 300)
        try:
            with urllib.request.urlopen(url + "?" + urllib.parse.urlencode(params), timeout=timeout) as r:
                d = checked(json.load(r), params)
            err = _echo_error(d)
            if err:
                raise RuntimeError(f"ECHO: {err}")
            return d
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429 or i == tries - 1:
                raise
            pause = _retry_after(e, pause)
        except Exception:
            if i == tries - 1:
                raise
        time.sleep(pause)


def _retry_after(e, pause):
    """The longer of `pause` and the wait an HTTP error's Retry-After asks for (in seconds), at most 5 minutes."""
    try:
        return min(max(pause, float(e.headers.get("Retry-After"))), 300)
    except (AttributeError, TypeError, ValueError):
        return pause


def _paged(url, where, fields="*", page=2000):
    rows, off = [], 0
    while True:
        d = _get(url, {"where": where, "outFields": fields, "returnGeometry": "false", "resultOffset": off,
                       "resultRecordCount": page, "orderByFields": "OBJECTID" if "ATTAINS" in url else "huc12", "f": "json"})
        feats = d.get("features", [])
        rows += [f["attributes"] for f in feats]
        if len(feats) < page and not d.get("exceededTransferLimit"):
            return rows
        off += len(feats)


EMPTY_PAGE_WAITS = (30, 60, 120)      # seconds. ECHO sent an empty page partway through Texas's and Ohio's plants on Dec 17 and 18, 2026.


def echo_rows(state, get=None):
    """A state's sewer plants from EPA ECHO, every page, or an error if ECHO gives fewer than it counted. A page that comes back empty before
    the count is reached is asked for again after each of EMPTY_PAGE_WAITS."""
    get = get or _get
    q = get(f"{ECHO}.get_facilities", {"output": "JSON", "p_st": state, "p_pcomp": "POT", "responseset": 1000})["Results"]
    rows, page = [], 1

    def ask():
        return get(f"{ECHO}.get_qid", {"output": "JSON", "qid": q["QueryID"], "pageno": page, "responseset": 1000, "qcolumns": ECHO_COLS})["Results"]
    while len(rows) < int(q["QueryRows"]):
        r = ask()
        for w in EMPTY_PAGE_WAITS:
            if r.get("Facilities"):
                break
            time.sleep(w)
            r = ask()
        if not r.get("Facilities"):
            raise RuntimeError(f"ECHO gave {len(rows)} of {q['QueryRows']} sewer plants in {state}: page {page} came back empty ({r.get('Message')!r})")
        rows += r["Facilities"]
        page += 1
    return rows


def _cached(name, fn):
    path = os.path.join(RAW, name)
    if not os.path.exists(path):
        os.makedirs(RAW, exist_ok=True)
        json.dump(fn(), open(path, "w", encoding="utf-8"))
    return json.load(open(path, encoding="utf-8"))


def attains():
    """Michigan assessment units (names, categories) and their parameters, 2026 cycle."""
    aus = {}
    for p in sorted(glob.glob(os.path.join(RAW, "attains_[012]_*.json"))):
        for f in json.load(open(p, encoding="utf-8"))["features"]:
            a = f["attributes"]
            aus[a["assessmentunitidentifier"]] = {"name": a["assessmentunitname"], "cat": a["ircategory"], "cycle": a["reportingcycle"]}
    if not aus:
        for layer in (0, 1, 2):
            for a in _paged(f"{ATTAINS}/{layer}/query", "state='MI'", "assessmentunitidentifier,assessmentunitname,ircategory,reportingcycle"):
                aus[a["assessmentunitidentifier"]] = {"name": a["assessmentunitname"], "cat": a["ircategory"], "cycle": a["reportingcycle"]}
    params = _cached("attains_table8_mi.json", lambda: _paged(f"{ATTAINS}/8/query", "organizationid='21MICH'"))
    return aus, params


@functools.lru_cache(None)
def huc12_links():
    return {r["huc12"]: r for r in _cached("wbd_huc12_tohuc_mi.json", lambda: _paged(WBD6, "states LIKE '%MI%'", "huc12,name,tohuc,hutype", 1000))}


@functools.lru_cache(None)
def county_precip():
    from waterledger_data.divisions import cag_json

    def fetch():
        out = {}
        for i in range(1, 166, 2):
            d = cag_json(f"https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/county/time-series/MI-{i:03d}/pcp/12/12/1991-2020/data.json")
            v = [x["value"] for x in d["data"].values()]
            out[f"26{i:03d}"] = {"name": d["description"]["title"].split(",")[0], "annual_in": round(sum(v) / len(v), 2), "n": len(v)}
        return {"source": "NOAA NCEI Climate at a Glance, county time series (nClimGrid), January-December precipitation, mean 1991-2020", "counties": out}
    return {k: v["annual_in"] for k, v in _cached("noaa_county_precip_1991_2020.json", fetch)["counties"].items()}


@functools.lru_cache(None)
def by_huc12():
    """Impairments of the waters in each HUC12 (assessment units whose ID carries that HUC12), with whether a TMDL covers each,
    plus the downstream HUC12 so the client can follow the water. Returns {huc12: {"n": name, "t": tohuc, "i": [[group, tmdl, waters]]}}."""
    aus, params = attains()
    links = huc12_links()
    found = collections.defaultdict(lambda: collections.defaultdict(lambda: {"tmdl": 0, "w": set()}))
    recoded = recode_aus()
    for r in params:
        if r["parameterstatus"] not in ("Cause", "Observed effect"):
            continue
        g = GROUPS.get(r["parametergroupname"])
        m = re.match(r"MI(\d{12})", r["assessmentunitidentifier"] or "")
        if not g or not m:
            continue
        e = found[recoded.get(r["assessmentunitidentifier"], m.group(1))][g]
        e["tmdl"] |= int(r["parametercategorycode"] == "4A")
        name = aus.get(r["assessmentunitidentifier"], {}).get("name") or ""
        if name and " in HUC " not in name:   # named lakes and rivers; generic "Rivers/Streams in HUC ..." units go unnamed
            e["w"].add(name.title() if name.isupper() else name)
    assessed = {recoded.get(a, re.match(r"MI(\d{12})", a).group(1)) for a, v in aus.items()
                if re.match(r"MI(\d{12})", a) and not a.endswith(("-NA", "-NAL"))}
    out = {}
    for h, L in links.items():
        rec = {"n": L["name"], "t": L["tohuc"] if L["tohuc"] in links else None, "a": int(h in assessed)}
        if h in found:
            rec["i"] = [[g, found[h][g]["tmdl"], sorted(found[h][g]["w"])[:3]] for g in ORDER if g in found[h]]
        out[h] = rec
    return out


ECHO_COLS = "1,2,4,13,15,26,27,28,29,30,31,53,56,62,150,158,159,161,168,172,173,175,176,178,179"


@functools.lru_cache(None)
def potws():
    """Michigan's wastewater plants, by the rule every state has (waterledger_data.wastewater.plants)."""
    from waterledger_data.wastewater import plants
    return plants("MI")


TROUT = "https://services3.arcgis.com/Jdnp1TjADvSDxMAX/ArcGIS/rest/services/DNRFisheriesTroutRegsOPENDATA/FeatureServer/0/query"


@functools.lru_cache(None)
def trout_by_huc12():
    """Designated trout streams (coldwater under R 323.1100(7)) per HUC12: number of designated segments whose midpoint falls inside
    the HUC12 and a few stream names. Michigan DNR's layer; it lists only streams classified by type, so it can miss some designated waters."""
    from waterledger_data import places as pl

    def fetch():
        out, off = [], 0
        while True:
            d = _get(TROUT, {"where": "Designated=1 AND isActive=1", "outFields": "DNRName,StreamType", "outSR": 4326, "geometryPrecision": 4,
                             "maxAllowableOffset": 0.002, "resultOffset": off, "resultRecordCount": 2000, "orderByFields": "OBJECTID", "f": "json"}, 300)
            for f in d["features"]:
                pts = [p for path in (f.get("geometry") or {}).get("paths", []) for p in path]
                if pts:
                    out.append({"name": f["attributes"]["DNRName"], "type": f["attributes"]["StreamType"], "mid": pts[len(pts) // 2], "len": len(pts)})
            if len(d["features"]) < 2000 and not d.get("exceededTransferLimit"):
                return {"source": "Michigan DNR, Trout and Salmon Regulations Stream Main, Designated=1 and isActive=1; segment midpoints", "segments": out}
            off += len(d["features"])
    segs = _cached("mdnr_trout_streams_mid.json", fetch)["segments"]
    polys = pl._layer_polys(6, "huc12,name", "wbd_huc12_mi.json")
    out = {}
    for s in segs:
        x, y = s["mid"]
        for q in polys:
            b = q["bbox"]
            if b[0] <= x <= b[2] and b[1] <= y <= b[3] and pl._inside(x, y, q["rings"]):
                e = out.setdefault(q["huc12"], {"n": 0, "names": set()})
                e["n"] += 1
                if s["name"]:
                    e["names"].add(s["name"])
                break
    return {h: {"n": e["n"], "names": sorted(e["names"])[:3]} for h, e in out.items()}


CWNS = "https://www.hydroshare.org/resource/3dab07fd628a4af2ba812f038b1af89f/data/contents/2022"


@functools.lru_cache(None)
def cwns_design_flows():
    """Current design flow (MGD) of Michigan wastewater plants by NPDES permit, EPA Clean Watersheds Needs Survey 2022
    (HydroShare mirror, Hodson et al. 2026). CWNS has no actual flows."""
    import csv
    for f in ("FLOW", "FACILITY_PERMIT"):
        save(f"{CWNS}/{f}.csv", os.path.join(RAW, f"cwns2022_{f}.csv"))
    total = {}
    for r in csv.DictReader(open(os.path.join(RAW, "cwns2022_FLOW.csv"), encoding="utf-8")):
        if r["STATE_CODE"] == "MI" and r["FLOW_TYPE"] == "Total Flow" and r["CURRENT_DESIGN_FLOW"]:
            total[r["CWNS_ID"]] = float(r["CURRENT_DESIGN_FLOW"])
    out = {}
    for r in csv.DictReader(open(os.path.join(RAW, "cwns2022_FACILITY_PERMIT.csv"), encoding="utf-8")):
        if r["STATE_CODE"] == "MI" and r["CWNS_ID"] in total and r["PERMIT_NUMBER"]:
            out[r["PERMIT_NUMBER"]] = total[r["CWNS_ID"]]
    return out


def plant_name(n):
    """'YCUA REGIONAL WWTP' -> 'YCUA Regional WWTP', 'CADILLAC TWP WTW' -> 'Cadillac Twp WTW' (as on Water Ledger). Abbreviations stay in capitals: those for a plant
    (WWTP, STP, WTW, WPCF...) and for an authority (YCUA, GLWA; SA, a sewer authority)."""
    up = {"WWTP", "WRRF", "WWTF", "WTF", "WWSL", "STP", "RTB", "RTF", "CSO", "GLWA", "YCUA", "SCI",
          "WTW", "WTP", "WWTL", "WWTS", "WWS", "WWP", "WPCF", "WPCP", "WRF", "WRP", "WSA", "SA", "CS", "PFAS"}
    # as the page's plantName: a letter is capitalized only at the start or after a space, dash, bracket, slash or ampersand ('69TH STREET' -> '69th Street')
    s = re.sub(r"(^|[\s\-(/&])([a-z])", lambda m: m.group(1) + m.group(2).upper(), str(n).lower())
    return re.sub(r"\b(" + "|".join(sorted({w.capitalize() for w in up} | {"Co"}, key=len, reverse=True)) + r")\b",
                  lambda m: "County" if m.group(1) == "Co" else m.group(1).upper(), s)


def locate(lat, lon):
    """HUC12 and county containing a point (USGS WBD, Census TIGERweb)."""
    from waterledger_data import places as pl
    h = next((q for q in pl._layer_polys(6, "huc12,name", "wbd_huc12_mi.json")
              if q["bbox"][0] <= lon <= q["bbox"][2] and q["bbox"][1] <= lat <= q["bbox"][3] and pl._inside(lon, lat, q["rings"])), None)
    c = next((c for c in pl.counties() if pl._inside(lon, lat, c["rings"])), None)
    return {"huc12": h["huc12"] if h else None, "huc12_name": h["name"] if h else None,
            "county_fips": c["geoid"] if c else None, "county": c["name"] if c else None}


def downstream(huc12, hops=25):
    """The HUC12s the water passes through, starting with the site's own: [{code, name, listings, trout}]."""
    H, T = by_huc12(), trout_by_huc12()
    out, h = [], huc12
    while h and h in H and len(out) < hops:
        out.append({"code": h, "name": H[h]["n"], "listings": H[h].get("i", []), "trout": T.get(h), "assessed": bool(H[h].get("a"))})
        h = H[h]["t"]
    return out


def huc_name(n, cap=False):
    """In a sentence, 'Headwaters Little Rabbit River' -> 'the headwaters of the Little Rabbit River' (same rule as wq.js hucName)."""
    m = re.match(r"^Headwaters (.+)$", n or "")
    s = (f"the headwaters of {'the ' if re.search(r'River$', m.group(1)) else ''}{m.group(1)}" if m
         else f"the {n}" if n and re.search(r"River$", n) and "-" not in n else (n or ""))
    return s[:1].upper() + s[1:] if cap else s


def place_stem(name):
    """'Gaines Charter Township' / 'Gaylord city' -> 'gaines' / 'gaylord', to match a plant's city."""
    return re.sub(r"\s+(charter township|township|city)$", "", str(name).strip(), flags=re.I).lower()


def nearest_plants(lat, lon, k=3, km=40, stem=None, township=False, systems=None):
    """Sewer plants for a place, as on Water Ledger (wastewater.rank): the place's own first (any size; wastewater.is_own), then the plant named for the water system
    serving most of it (`systems`: the place's [{name, share}]), then the nearest plants of 0.5 MGD design or more within km."""
    from waterledger_data.wastewater import is_own, main_system, rank
    import math
    rows = []
    for p in potws():
        d = 6371 * math.acos(min(1, math.sin(math.radians(lat)) * math.sin(math.radians(p["lat"])) +
                                 math.cos(math.radians(lat)) * math.cos(math.radians(p["lat"])) * math.cos(math.radians(p["lon"] - lon))))
        own = is_own(bool(stem) and p["city"].lower() == stem, d)
        if (own and d <= km) or (d <= km and p["design_mgd"] >= 0.5):
            rows.append({**p, "km": round(d, 1), "own": own})
    return rank(rows, stem, township, main_system(systems))[:k]


@functools.lru_cache(None)
def recode_aus():
    """USGS recoded some Michigan HUC12s after EGLE assigned assessment-unit IDs (e.g. the Huron River moved from 0409 to 0410).
    For units whose ID carries a code no longer in WBD, find the current HUC12 from the unit's own geometry (a middle vertex).
    Returns {assessment unit ID: current HUC12}."""
    def fetch():
        links = huc12_links()
        aus, _ = attains()
        stale = sorted(a for a in aus if re.match(r"MI(\d{12})", a) and re.match(r"MI(\d{12})", a).group(1) not in links)
        pts = {}
        for layer in (0, 1, 2):
            for i in range(0, len(stale), 100):
                ids = ",".join(f"'{a}'" for a in stale[i:i + 100])
                d = _get(f"{ATTAINS}/{layer}/query", {"where": f"assessmentunitidentifier IN ({ids})", "outFields": "assessmentunitidentifier",
                                                      "returnGeometry": "true", "outSR": 4326, "maxAllowableOffset": 0.002, "geometryPrecision": 4, "f": "json"})
                for f in d.get("features", []):
                    g = f.get("geometry") or {}
                    v = ([p for path in g.get("paths", []) for p in path] or [p for ring in g.get("rings", []) for p in ring]
                         or ([[g["x"], g["y"]]] if "x" in g else []))
                    if v:
                        if g.get("rings"):
                            v = [[sum(p[0] for p in v) / len(v), sum(p[1] for p in v) / len(v)]]
                        pts[f["attributes"]["assessmentunitidentifier"]] = v[len(v) // 2]
        return pts
    pts = _cached("attains_stale_au_points.json", fetch)
    from waterledger_data import places as pl
    polys = pl._layer_polys(6, "huc12,name", "wbd_huc12_mi.json")
    out = {}
    for au, (x, y) in pts.items():
        for q in polys:
            b = q["bbox"]
            if b[0] <= x <= b[2] and b[1] <= y <= b[3] and pl._inside(x, y, q["rings"]):
                out[au] = q["huc12"]
                break
    return out


WELLOGIC = "https://gisagoegle.state.mi.us/arcgis/rest/services/EGLE/DwOpenData/MapServer/3/query"


@functools.lru_cache(None)
def household_wells():
    """Household wells logged in EGLE's Wellogic by county and township: how many draw from glacial deposits (drift) vs bedrock,
    their average depth and static water level (ft). Returns {(county, township): {"drift": {...}, "rock": {...}}}."""
    from waterledger_data import places as pl

    def fetch():
        out = []
        for c in sorted({c["name"] for c in pl.counties()}):
            stats = [{"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "n"},
                     {"statisticType": "avg", "onStatisticField": "WELL_DEPTH", "outStatisticFieldName": "depth"},
                     {"statisticType": "avg", "onStatisticField": "SWL", "outStatisticFieldName": "swl"}]
            d = _get(WELLOGIC, {"where": f"COUNTY='{c}' AND WELL_TYPE='HOSHLD' AND AQ_TYPE IS NOT NULL", "outStatistics": json.dumps(stats),
                                "groupByFieldsForStatistics": "TOWNSHIP,AQ_TYPE", "f": "json"}, 300)
            out += [{"county": c, **f["attributes"]} for f in d.get("features", [])]
        return out
    out = {}
    for r in _cached("wellogic_household_by_township.json", fetch):
        if not r["TOWNSHIP"]:
            continue
        e = out.setdefault((r["county"], r["TOWNSHIP"].strip().lower()), {})
        e[r["AQ_TYPE"].lower()] = {"n": r["n"], "depth": round(r["depth"] or 0), "swl": round(r["swl"]) if r["swl"] else None}
    return out
