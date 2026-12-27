"""waterledger doi ST --date D [--sandbox] [--dry-run] [--write-r2]: deposit a published state snapshot on Zenodo, so it has a DOI
(design 0032).

Run after `waterledger publish`, never from build-state. The step reads the snapshot from data.waterledger.org, checks every file
against its manifest's bytes and sha256, and zips it exactly as published. It then makes a Zenodo deposition: the state's first one
starts its record, and every later one is a new version of it. The zip goes to the deposition's bucket, the metadata is set and the
version is published. Each state has one concept DOI that cites all its versions, and each snapshot date has its own DOI.

A date already deposited is refused. The step knows what was deposited from the state's dois.json on data.waterledger.org and from
the copy kept on this machine (under the cache folder), and it also lists the account's Zenodo depositions, so a deposit whose
dois.json never reached R2 is still found. A draft left by a failed run stops it too, with the draft's address.

The token is read from the macOS keychain (service waterledger-zenodo, or waterledger-zenodo-sandbox with --sandbox) and else from the
environment's ZENODO_TOKEN. It is sent only in the Authorization header, to the Zenodo host named here, and is never printed, logged
or written. --dry-run needs no token and sends nothing: it downloads and checks the snapshot, writes the zip and prints the metadata.

dois.json goes to R2 (beside latest.json) only with --write-r2, which is used on Andrew's word. Sandbox records never go there.
"""
import datetime, hashlib, html, json, os, re, subprocess, sys, tempfile, urllib.error, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor

BASE = "https://data.waterledger.org"
BUCKET = "waterledger-data"
HOSTS = {False: "https://zenodo.org", True: "https://sandbox.zenodo.org"}
SERVICES = {False: "waterledger-zenodo", True: "waterledger-zenodo-sandbox"}
SOFTWARE_DOI = "10.5281/zenodo.23982423"          # the packages' concept DOI (CITATION.cff)
LICENSE = "cc-by-4.0"                             # docs/methods/data-licenses.md
# CITATION.cff's authors, as Zenodo writes creators (a test holds the two together)
CREATORS = [{"name": "Sommerlot, Andrew", "affiliation": "Northline Hydrology"}]
KEYWORDS = ["hydrology", "water use", "data centers", "cooling water", "public water systems", "watersheds", "wastewater",
            "electric utilities", "ERA5", "Water Ledger"]
UA = "waterledger-doi"
# states whose real deposit waits on a decision about a source's terms (docs/methods/data-licenses.md); dry runs and the sandbox still run
HOLD = {"TX": "the PUCT service areas behind its utilities layer state a Platts-subscribers-only licence"}

WHAT = {   # what each snapshot file holds, for the record's description
    "places.json": "the state's cities, villages, townships and counties, each linked to its climate region, ERA5 cell, water systems, "
                   "watersheds, sewer plants and electric utilities",
    "places.parquet": "the same places as a table",
    "climate.json": "climate divisions, design storms, rainfall, road-salt events and lake temperatures",
    "supply.json": "community water systems: service areas, population served, connections and wholesale sellers",
    "receiving.json": "watersheds (HUC8 and HUC12), the reaches downstream and their assessed impairments",
    "wastewater.json": "sewer plants: location, design flow, reported flow and receiving water",
    "energy.json": "electric utilities by place, their sales and peaks, and the water used by each balancing authority's power plants",
    "wateruse.json": "county water use by sector, national and the state's own where it reports it",
    "layers.json": "the state's own layers, which add to the national base or replace part of it",
}


# ---------------------------------------------------------------- the published snapshot

def _get(url, timeout=60):
    """(status, body) for a public URL: 404 is an answer, any other failure is raised."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return 404, None
        raise


def snapshot_files(manifest):
    """{path: {"bytes", "sha256"}} for every file the manifest lists: its files, its cells and its inputs."""
    out = {}
    for part in ("files", "cells", "inputs"):
        out.update(manifest.get(part) or {})
    return dict(sorted(out.items()))


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fetch(state, date, work, get=_get, base=BASE, workers=8, say=print):
    """Download <ST>/<date>/ into work/<ST>/<date>/ and check every file against the manifest; returns the manifest. A file already
    there with the right hash is kept. Anything missing or different stops the step: only the snapshot as published is deposited."""
    st = state.upper()
    code, body = get(f"{base}/{st}/{date}/manifest.json")
    if code != 200:
        raise SystemExit(f"{st}/{date} is not published at {base} (manifest: HTTP {code}): publish it first")
    manifest = json.loads(body)
    if manifest.get("date") not in (None, date, date.split(".")[0]) or manifest.get("state", st) != st:
        raise SystemExit(f"{st}/{date}'s manifest names {manifest.get('state')}/{manifest.get('date')}")
    if not manifest.get("checks"):
        raise SystemExit(f"{st}/{date}'s manifest has no checks: it was never checked, so it is not deposited")
    folder = os.path.join(work, st, date)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "manifest.json"), "wb") as f:
        f.write(body)
    files = snapshot_files(manifest)

    def one(item):
        rel, want = item
        path = os.path.join(folder, *rel.split("/"))
        if os.path.exists(path) and os.path.getsize(path) == want["bytes"] and _sha256(path) == want["sha256"]:
            return rel, None
        code, data = get(f"{base}/{st}/{date}/{rel}")
        if code != 200:
            return rel, f"HTTP {code}"
        if len(data) != want["bytes"] or hashlib.sha256(data).hexdigest() != want["sha256"]:
            return rel, "bytes or sha256 differ from the manifest"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".part", "wb") as f:
            f.write(data)
        os.replace(path + ".part", path)
        return rel, None

    with ThreadPoolExecutor(workers) as pool:
        bad = [(rel, why) for rel, why in pool.map(one, files.items()) if why]
    if bad:
        raise SystemExit(f"{st}/{date}: {len(bad)} of {len(files)} files don't match the manifest, so nothing is deposited: "
                         + "; ".join(f"{r} ({w})" for r, w in bad[:5]))
    say(f"{st}/{date}: {len(files)} files and the manifest match ({sum(f['bytes'] for f in files.values()) / 1e6:.1f} MB)")
    return manifest


def zip_name(state, date):
    return f"waterledger-{state.lower()}-{date}.zip"


def make_zip(state, date, work, manifest, out_dir):
    """One zip of the snapshot as published: <ST>/<date>/manifest.json and every file it lists, in path order, each dated the
    snapshot's date, so the same snapshot always gives the same zip. Returns (path, bytes, md5, sha256)."""
    st = state.upper()
    folder = os.path.join(work, st, date)
    path = os.path.join(out_dir, zip_name(st, date))
    stamp = tuple(int(x) for x in date.split(".")[0].split("-")) + (0, 0, 0)
    with zipfile.ZipFile(path + ".part", "w", zipfile.ZIP_DEFLATED) as z:
        for rel in ["manifest.json", *snapshot_files(manifest)]:
            info = zipfile.ZipInfo(f"{st}/{date}/{rel}", date_time=stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(os.path.join(folder, *rel.split("/")), "rb") as f:
                z.writestr(info, f.read())
    os.replace(path + ".part", path)
    md5, sha = hashlib.md5(), hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            md5.update(b)
            sha.update(b)
    return path, os.path.getsize(path), md5.hexdigest(), sha.hexdigest()


# ---------------------------------------------------------------- the record's metadata

def title(state, date):
    from waterledger.states import NAMES
    return f"Water Ledger {NAMES[state.upper()]} data, snapshot {date}"


def _p(text):
    return f"<p>{html.escape(text, quote=False)}</p>"


def description(state, date, manifest, base=BASE):
    """The record's description, from the manifest: what the snapshot is, what each file holds, how it was built and checked, its
    sources and the attribution they ask for."""
    from waterledger.states import NAMES
    st, name = state.upper(), NAMES[state.upper()]
    files = snapshot_files(manifest)
    cells = len(manifest.get("cells") or {})
    out = [_p(f"Water Ledger's public data for {name}, the snapshot published at {base}/{st}/{date}/ and read by the waterledger "
              f"Python packages for model {manifest.get('model_version')}. The zip holds the snapshot exactly as published: "
              f"manifest.json and the {len(files)} files it lists, each with its bytes and sha256 in the manifest."),
           "<p>Files:</p><ul>"]
    for f, what in WHAT.items():
        if f in files:
            out.append(f"<li>{html.escape(f, quote=False)}: {html.escape(what, quote=False)}</li>")
    if cells:
        out.append(f"<li>cells/ ({cells} files): the cooling model's runs on each ERA5 grid cell the state's places use, hourly weather "
                   f"over {html.escape(str((manifest.get('weather') or {}).get('period', 'the weather period')))}</li>")
    for rel in [r for r in files if r.startswith("inputs/")]:
        out.append(f"<li>{html.escape(rel, quote=False)}: an input kept with the state's code, as the build read it</li>")
    out.append("</ul>")
    packages = ", ".join(f"{k} {v}" for k, v in sorted((manifest.get("packages") or {}).items()))
    checks = manifest.get("checks") or {}
    built = f"Built with {packages}." if packages else ""
    if manifest.get("inputs_downloaded_since"):
        built += f" The oldest source download it used is dated {manifest['inputs_downloaded_since']}."
    if checks:
        built += (f" Checked before publishing: {checks.get('sampled', 'a sample of')} places run end to end, "
                  f"{len(checks.get('errors') or [])} errors.")
    out.append(_p(built.strip()))
    out.append("<p>Sources:</p><ul>")
    for k, v in sorted((manifest.get("sources") or {}).items()):
        out.append(f"<li>{html.escape(k, quote=False)}: {html.escape(v, quote=False)}</li>")
    for layer in manifest.get("layers") or []:
        out.append(f"<li>{html.escape(layer.get('category', ''), quote=False)} ({html.escape(layer.get('mode', ''), quote=False)}): "
                   f"{html.escape(layer.get('note', ''), quote=False)}</li>")
    out.append("</ul>")
    out.append("<p>Attribution:</p><ul>")
    for line in attribution(manifest):
        out.append(f"<li>{html.escape(line, quote=False)}</li>")
    out.append("</ul>")
    terms = "Released under CC BY 4.0"
    if any(r.startswith("inputs/") for r in files):
        terms += (", except the files under inputs/: they are copies of agency tables, kept as the build read them, and stay under "
                  "their sources' own terms")
    out.append(_p(terms + ". Each source's terms and the attribution it asks for are listed in the waterledger repository's "
                  f"docs/methods/data-licenses.md. The software that built and reads the data is cited separately (doi:{SOFTWARE_DOI})."))
    return "\n".join(out)


# the attribution CC BY sources ask for, and the credit public-domain sources request (docs/methods/data-licenses.md)
ATTRIBUTION = [
    "Weather: ERA5 hourly data on single levels (Hersbach et al. 2023, doi:10.24381/cds.adbb2d47), read from Open-Meteo's open-data "
    "copy (weather data by Open-Meteo.com, CC BY 4.0) and changed: corrected toward station records and run through the cooling model.",
    "Power plant water: Siddik, Shehabi, Rao and Marston, LBNL Water IMPACT (HydroShare, CC BY 4.0), after Siddik et al. 2024, "
    "doi:10.1029/2024WR038350.",
    "Sewer plant design flows: Hodson et al. 2026, Clean Watersheds Needs Surveys (1984-2022), HydroShare, CC BY 4.0, from U.S. EPA CWNS 2022.",
    "U.S. public domain sources, credited as they ask: U.S. Census Bureau (TIGERweb); U.S. EPA (CWS service areas, SDWIS, ECHO, "
    "ATTAINS); U.S. Geological Survey (WBD; Sleckman, Ross and Cook 2026, doi:10.5066/P14Q6AVK); NOAA NCEI and NWS (ISD, climate "
    "divisions, Climate at a Glance, Atlas 14) and NOAA GLERL; U.S. Energy Information Administration (EIA-861); Oak Ridge National "
    "Laboratory, HIFLD Electric Retail Service Territories (PNNL's copy). Made with Natural Earth.",
]
STATE_ATTRIBUTION = {
    "egle2025": "Michigan EGLE, Water Use Reporting Program, 2025 water use data.",
    "wellogic": "Michigan EGLE, Wellogic water well records.",
    "mdnr_trout": "Michigan Department of Natural Resources, Institute for Fisheries Research, National Hydrography Dataset (trout streams).",
    "mpsc_territory": "State of Michigan (Michigan Public Service Commission), Electric Utility Service Areas.",
    "attains2026": "Michigan EGLE, 2026 Integrated Report, through U.S. EPA ATTAINS.",
    "odnr_wwfr": "Ohio Department of Natural Resources, Division of Water Resources, Water Withdrawal Facility Registration.",
    "twdb_wus": "Texas Water Development Board, Historical Water Use Estimates.",
    "va_deq_awrr": "Virginia DEQ, Annual Water Resources Report, Appendix 2, Table 21.",
    "puct_territory": "Public Utility Commission of Texas, certified electric service areas (unofficial GIS layers; original source Platts).",
}


def attribution(manifest):
    """The attribution lines for a snapshot: the shared sources, the state's own layers, and the Copernicus and ECCC statements."""
    out = list(ATTRIBUTION)
    for s in sorted({s for layer in manifest.get("layers") or [] for s in layer.get("sources") or []}):
        if s in STATE_ATTRIBUTION:
            out.append(STATE_ATTRIBUTION[s])
    weather = manifest.get("weather") or {}
    if weather.get("attribution"):
        out.append(weather["attribution"])
    eccc = (manifest.get("correction") or {}).get("eccc")
    if eccc:
        out.append("Data source: Environment and Climate Change Canada (hourly station records through MSC GeoMet, under the ECCC "
                   "Data Servers End-use Licence, https://eccc-msc.github.io/open-data/en/licence/).")
    return out


def metadata(state, date, manifest, base=BASE):
    """The deposition's metadata (Zenodo's deposit API)."""
    st = state.upper()
    related = [{"identifier": SOFTWARE_DOI, "relation": "isSupplementTo", "resource_type": "software", "scheme": "doi"},
               {"identifier": f"{base}/{st}/{date}/manifest.json", "relation": "isIdenticalTo", "resource_type": "dataset", "scheme": "url"}]
    seen = {SOFTWARE_DOI}
    text = json.dumps(manifest.get("sources") or {}) + json.dumps(manifest.get("weather") or {})
    for doi in re.findall(r"10\.\d{4,9}/[^\s\"';,)]+", text):
        doi = doi.rstrip(".")
        if doi not in seen:
            seen.add(doi)
            related.append({"identifier": doi, "relation": "isDerivedFrom", "resource_type": "dataset", "scheme": "doi"})
    return {"upload_type": "dataset", "title": title(st, date), "publication_date": date.split(".")[0], "version": date,
            "creators": CREATORS, "description": description(st, date, manifest, base), "access_right": "open", "license": LICENSE,
            "keywords": KEYWORDS + [manifest.get("state", st)], "related_identifiers": related, "language": "eng",
            "notes": f"Model {manifest.get('model_version')}; snapshot format {manifest.get('format')}."}


# ---------------------------------------------------------------- the record kept: dois.json

def local_record_path(state, sandbox, cache=None):
    if cache is None:
        from waterledger_data.config import CACHE as cache
    return os.path.join(cache, "zenodo", "sandbox" if sandbox else "zenodo", state.upper(), "dois.json")


def published_record(state, get=_get, base=BASE):
    code, body = get(f"{base}/{state.upper()}/dois.json")
    return json.loads(body) if code == 200 else None


def merge(state, published, local):
    """The record that knows the most: the local copy may be ahead of R2 (a deposit before --write-r2), never behind or apart."""
    if not published:
        return local
    if not local:
        return published
    if published.get("concept_doi") != local.get("concept_doi"):
        raise SystemExit(f"{state}: dois.json on R2 names {published.get('concept_doi')}, the copy here {local.get('concept_doi')}: "
                         "settle which record is the state's before depositing")
    for d, v in published.get("versions", {}).items():
        if local.get("versions", {}).get(d, {}).get("doi") != v.get("doi"):
            raise SystemExit(f"{state}: dois.json on R2 has {d} as {v.get('doi')}, which the copy here doesn't: settle it first")
    return local


def record_after(record, state, date, done, host, zip_info):
    """dois.json after publishing `done` (Zenodo's answer to publish) for `date`."""
    record = json.loads(json.dumps(record or {}))
    concept = done.get("conceptdoi") or record.get("concept_doi")
    record.update({"state": state.upper(), "concept_doi": concept, "concept_record": str(done.get("conceptrecid") or record.get("concept_record")),
                   "url": f"https://doi.org/{concept}"})
    versions = record.setdefault("versions", {})
    versions[date] = {"doi": done.get("doi"), "record": str(done.get("id") or done.get("record_id")),
                      "url": (done.get("links") or {}).get("record_html") or (done.get("links") or {}).get("html")
                      or f"{host}/records/{done.get('id') or done.get('record_id')}",
                      "file": zip_info["name"], "bytes": zip_info["bytes"], "md5": zip_info["md5"], "sha256": zip_info["sha256"],
                      "deposited": datetime.date.today().isoformat()}
    record["versions"] = dict(sorted(versions.items()))
    record["latest"] = max(record["versions"], key=_date_key)
    return record


def _date_key(d):
    day, _, n = d.partition(".")
    return day, int(n or 1)


# ---------------------------------------------------------------- Zenodo

def token(sandbox, run=subprocess.run, env=os.environ):
    """The deposit token: the keychain item first, then ZENODO_TOKEN. Never printed or returned to a caller that shows it."""
    service = SERVICES[sandbox]
    if sys.platform == "darwin":
        r = run(["security", "find-generic-password", "-s", service, "-w"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    if env.get("ZENODO_TOKEN"):
        return env["ZENODO_TOKEN"]
    raise SystemExit(f"no Zenodo token: store it in the keychain as service {service} (security add-generic-password -s {service} "
                     "-a <you> -w) or set ZENODO_TOKEN. This step never asks for it.")


class ZenodoError(SystemExit):
    pass


def _http(method, url, headers, body=None, timeout=600):
    """(status, parsed JSON or None). The Authorization header is never part of what is raised."""
    req = urllib.request.Request(url, data=body, method=method, headers={"User-Agent": UA, **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, {"message": raw[:300].decode("utf-8", "replace")}


class Zenodo:
    """The few deposit API calls the step makes. `http(method, url, headers, body)` -> (status, json) is replaceable for tests."""

    def __init__(self, host, secret, http=_http):
        self.api, self.host, self._auth, self.http = host + "/api", host, {"Authorization": f"Bearer {secret}"}, http

    def _call(self, method, url, body=None, want=(200, 201, 202, 204), content="application/json"):
        if body is not None and content == "application/json":
            body = json.dumps(body).encode()
        code, data = self.http(method, url, {**self._auth, "Content-Type": content, "Accept": "application/json"}, body)
        if code not in want:
            msg = (data or {}).get("message") if isinstance(data, dict) else None
            errors = (data or {}).get("errors") if isinstance(data, dict) else None
            raise ZenodoError(f"Zenodo: {method} {url.replace(self.api, '')} answered {code}: {msg or ''} {json.dumps(errors) if errors else ''}".strip())
        return data

    def depositions(self):
        out, page = [], 1
        while True:
            batch = self._call("GET", f"{self.api}/deposit/depositions?page={page}&size=100&sort=mostrecent") or []
            out += batch
            if len(batch) < 100:
                return out
            page += 1

    def create(self):
        return self._call("POST", f"{self.api}/deposit/depositions", {})

    def new_version(self, record_id):
        d = self._call("POST", f"{self.api}/deposit/depositions/{record_id}/actions/newversion")
        latest = (d.get("links") or {}).get("latest_draft")
        return self._call("GET", latest) if latest and not latest.endswith(f"/{d.get('id')}") else d

    def files(self, dep):
        return self._call("GET", f"{self.api}/deposit/depositions/{dep['id']}/files") or []

    def delete_file(self, dep, file_id):
        self._call("DELETE", f"{self.api}/deposit/depositions/{dep['id']}/files/{file_id}")

    def upload(self, dep, path, name):
        with open(path, "rb") as f:
            return self._call("PUT", f"{dep['links']['bucket']}/{name}", f.read(), content="application/octet-stream")

    def set_metadata(self, dep, meta):
        return self._call("PUT", f"{self.api}/deposit/depositions/{dep['id']}", {"metadata": meta})

    def publish(self, dep):
        return self._call("POST", f"{self.api}/deposit/depositions/{dep['id']}/actions/publish")


def _ours(dep, state):
    """Whether a deposition is this state's Water Ledger data (by its title), and the snapshot date its metadata names."""
    from waterledger.states import NAMES
    meta = dep.get("metadata") or {}
    prefix = f"Water Ledger {NAMES[state.upper()]} data, snapshot "
    t = meta.get("title") or dep.get("title") or ""
    return t.startswith(prefix), meta.get("version") or t[len(prefix):]


# ---------------------------------------------------------------- the step

def deposit(state, date, sandbox=False, dry_run=False, write_r2=False, work=None, out=None, get=_get, base=BASE, zenodo=None,
            store=None, cache=None, say=print):
    """Deposit <ST>/<date> on Zenodo (or, with dry_run, show what would be deposited). Returns dois.json as it stands after."""
    st = state.upper()
    if write_r2 and sandbox:
        raise SystemExit("--write-r2 publishes the real record's dois.json: sandbox records never go to data.waterledger.org")
    host = HOSTS[sandbox]
    path_local = local_record_path(st, sandbox, cache)
    local = json.load(open(path_local, encoding="utf-8")) if os.path.exists(path_local) else None
    record = local if sandbox else merge(st, published_record(st, get, base), local)

    if date is None:                                   # --write-r2 alone: send the record already made here
        if not write_r2:
            raise SystemExit("give --date (the snapshot to deposit), or --write-r2 alone to send this machine's dois.json")
        return _write_r2(st, record, get, base, store, say)

    if record and date in record.get("versions", {}):
        raise SystemExit(f"{st}/{date} is already deposited: {record['versions'][date]['doi']} ({record['versions'][date]['url']})")
    work = work or os.path.join(cache or _cache(), "zenodo", "snapshots")
    out = out or os.path.join(cache or _cache(), "zenodo", "zips")
    os.makedirs(out, exist_ok=True)
    manifest = fetch(st, date, work, get=get, base=base, say=say)
    zpath, zbytes, md5, sha = make_zip(st, date, work, manifest, out)
    zip_info = {"name": zip_name(st, date), "bytes": zbytes, "md5": md5, "sha256": sha}
    meta = metadata(st, date, manifest, base)
    say(f"zip: {zpath} ({zbytes / 1e6:.1f} MB, md5 {md5}, sha256 {sha})")
    plan = (f"a new version of {record['concept_doi']} (after {record['latest']})" if record and record.get("versions")
            else "the state's first record (a new concept DOI)")
    if dry_run:
        say(f"dry run, nothing sent to {host}: would deposit {st}/{date} as {plan}")
        say(json.dumps({"metadata": meta}, indent=2))
        return record

    if st in HOLD and not sandbox:
        raise SystemExit(f"{st}'s real deposit is held: {HOLD[st]}. The decision is in docs/methods/data-licenses.md; "
                         "lift the hold in waterledger.national.doi.HOLD once it is made")
    z = zenodo or Zenodo(host, token(sandbox))
    mine = [(d, v) for d in z.depositions() for ok, v in [_ours(d, st)] if ok]
    for d, v in mine:
        if not d.get("submitted"):
            raise SystemExit(f"{st}: an unpublished Zenodo draft is waiting ({host}/deposit/{d['id']}, '{(d.get('metadata') or {}).get('title')}'): "
                             "publish or discard it there first")
        if v == date:
            raise SystemExit(f"{st}/{date} is already on Zenodo as {d.get('doi')} ({host}/records/{d['id']}): add it to dois.json, "
                             "don't deposit it again")
    if mine and not (record and record.get("versions")):
        raise SystemExit(f"{st} already has a Zenodo record ({', '.join(str(d.get('doi')) for d, _ in mine[:3])}) that this machine's "
                         "dois.json doesn't know: settle dois.json before depositing, or it would start a second record")

    if record and record.get("versions"):
        dep = z.new_version(record["versions"][record["latest"]]["record"])
        for f in z.files(dep):                        # a new version may start with the last version's files
            z.delete_file(dep, f["id"])
    else:
        dep = z.create()
    say(f"deposition {dep['id']} on {host}: uploading")
    z.upload(dep, zpath, zip_info["name"])
    z.set_metadata(dep, meta)
    done = z.publish(dep)
    record = record_after(record, st, date, done, host, zip_info)
    os.makedirs(os.path.dirname(path_local), exist_ok=True)
    with open(path_local + ".part", "w", encoding="utf-8") as f:
        json.dump(record, f, indent=1)
    os.replace(path_local + ".part", path_local)
    v = record["versions"][date]
    say(f"published {st}/{date}: DOI {v['doi']} ({v['url']}); all versions: {record['concept_doi']}")
    say(f"dois.json kept at {path_local}" + ("" if sandbox or write_r2 else "; send it to R2 with --write-r2 on Andrew's word"))
    if write_r2:
        _write_r2(st, record, get, base, store, say)
    return record


def _cache():
    from waterledger_data.config import CACHE
    return CACHE


def _write_r2(st, record, get, base, store, say):
    """Upload dois.json beside latest.json, after checking it only adds to what R2 has."""
    if not record or not record.get("versions"):
        raise SystemExit(f"{st}: no deposits recorded on this machine, so no dois.json to send")
    merge(st, published_record(st, get, base), record)
    if store is None:
        from waterledger_data import r2
        store = r2.from_env(bucket=BUCKET)
        if store is None:
            raise SystemExit("R2 is off: set WATERLEDGER_R2=wrangler (the wrangler login on this machine) or the R2_* credentials")
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "dois.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=1)
        store.publish(f"{st}/dois.json", p, "application/json", cache_control="max-age=300")
    say(f"{base}/{st}/dois.json is up: {record['concept_doi']}, latest {record['latest']}")
    return record
