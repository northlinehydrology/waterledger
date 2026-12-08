"""The inputs of Water Ledger's methods scripts (docs/methods/), read from Cloudflare R2 by name and checked against a manifest.

    from waterledger_data import methods
    methods.path("siddik2024/water_impact_consumption_2022_v1.1.csv")              # the public set: a checked local path
    methods.path("data/users/chain/fit.csv", study="little-river")                 # a study's own bucket
    methods.manifest(study="little-river")                                         # what a set holds, and where each file came from

Two kinds of set, each a dated folder with a manifest.json (the snapshots' style: each file's bytes and sha256, with where it
came from):
- the public set, raw public files (gridMET, NASS, TWDB, Virginia DEQ, Siddik et al.): methods/<date>/ in the public bucket
  waterledger-data, read over https from data.waterledger.org;
- a study's set, files a basin study built (its SWAT+ station weather, its users' records): methods/<date>/ in the study's own
  bucket (STUDIES), private unless Andrew says otherwise [A], read through R2 with the credentials waterledger_data.r2 reads:
  R2_ACCOUNT_ID, R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY, or WATERLEDGER_R2=wrangler, or WATERLEDGER_R2=dir:PATH (a folder
  holding one folder a bucket, for tests and for checking a set before it is uploaded).

A file is downloaded once into CACHE/methods/<set>/<date>/ and used from there while it matches its checksum
(waterledger_data.fetching.verified, which the snapshot reader shares). The date is DATE, the set the methods notes' numbers came
from, unless WATERLEDGER_METHODS_DATE names another; WATERLEDGER_DATA_URL moves the public set, as it moves the snapshots.

build(spec, roots) lists what a set would hold from the files on the machine that has them, and writes its manifests;
`waterledger methods-inputs` shows that list, and only uploads when told to.
"""
import datetime as dt, functools, glob, json, mimetypes, os, shutil, sys, urllib.error, urllib.request

from waterledger_data import r2
from waterledger_data.fetching import ChecksumMismatch, sha256, verified

DATA_URL = "https://data.waterledger.org"
PUBLIC_BUCKET = "waterledger-data"
DATE = "2026-12-07"
FORMAT = 1
STUDIES = {"little-river": "waterledger-study-little-river", "rappahannock": "waterledger-study-rappahannock"}


class InputUnavailable(RuntimeError):
    """A methods input could not be had: not in its set's manifest, unreachable, or not the file the manifest names."""


def _date(date=None):
    return date or os.environ.get("WATERLEDGER_METHODS_DATE") or DATE


def _set(study):
    if study is not None and study not in STUDIES:
        raise InputUnavailable(f"no study {study!r}: the studies with a bucket are {', '.join(sorted(STUDIES))}")
    return study or "public"


def _folder(study, date):
    from waterledger_data.config import CACHE
    return os.path.join(CACHE, "methods", _set(study), date)


def _get(url, part, timeout=300):
    """Stream `url` to the file `part` (the public set's files run to 464 MB)."""
    req = urllib.request.Request(url, headers={"User-Agent": "waterledger (methods inputs)"})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(part, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)


def store(study):
    """The R2 store holding a study's bucket, from the environment as waterledger_data.r2 sets it up; dir:PATH means PATH/<bucket>."""
    bucket = STUDIES[study]
    mode = os.environ.get("WATERLEDGER_R2", "").strip()
    if mode.startswith("dir:"):
        return r2.FolderStore(os.path.join(mode[4:], bucket))
    s = r2.from_env(bucket=bucket)
    if s is None:
        raise InputUnavailable(f"{study}'s inputs are in the private bucket {bucket}: set R2_ACCOUNT_ID, R2_ACCESS_KEY_ID and "
                               "R2_SECRET_ACCESS_KEY (a token that can read it), or WATERLEDGER_R2=wrangler")
    return s


def _fetcher(study, date):
    """fetch(name, part): writes the set's file `name` to `part`."""
    if study is None:
        url = (os.environ.get("WATERLEDGER_DATA_URL") or DATA_URL).rstrip("/")

        def get(name, part):
            try:
                _get(f"{url}/methods/{date}/{name}", part)
            except urllib.error.HTTPError as e:
                if e.code in (403, 404):
                    raise InputUnavailable(f"{url} has no methods/{date}/{name} (HTTP {e.code})") from None
                raise
        return get
    s = store(study)

    def fetch(name, part):
        if not s._get_file(f"methods/{date}/{name}", part):
            raise InputUnavailable(f"{STUDIES[study]} has no methods/{date}/{name}")
    return fetch


@functools.lru_cache(maxsize=None)
def manifest(study=None, date=None):
    """The set's manifest: fetched once a run, the cached copy when it can't be reached."""
    date = _date(date)
    folder = _folder(study, date)
    mpath = os.path.join(folder, "manifest.json")
    part = f"{mpath}.{os.getpid()}.part"
    os.makedirs(folder, exist_ok=True)
    try:
        _fetcher(study, date)("manifest.json", part)
        json.load(open(part, encoding="utf-8"))
        os.replace(part, mpath)
    except Exception as e:                           # noqa: BLE001  offline, or no such set: the cached copy, if any
        if os.path.exists(part):
            os.remove(part)
        if not os.path.exists(mpath):
            raise InputUnavailable(f"the {_set(study)} methods set {date} can't be had ({type(e).__name__}: {str(e)[:200]})") from e
        print(f"Water Ledger: using the cached manifest of the {_set(study)} methods set {date} ({type(e).__name__})", file=sys.stderr)
    return json.load(open(mpath, encoding="utf-8"))


def path(name, study=None, date=None):
    """A local path holding the set's file `name`, checked against the manifest's sha256 (downloaded the first time)."""
    date = _date(date)
    f = manifest(study, date)["files"].get(name)
    if f is None:
        raise InputUnavailable(f"the {_set(study)} methods set {date} has no {name}")

    def fetch(part):
        if f.get("pending"):                         # listed with its checksum, not uploaded yet: a copy already held still reads
            raise InputUnavailable(f"the {_set(study)} methods set {date}'s {name} is not uploaded yet: {f['pending']}")
        _fetcher(study, date)(name, part)
    try:
        return verified(os.path.join(_folder(study, date), name), f["sha256"], fetch)
    except ChecksumMismatch as e:
        raise InputUnavailable(f"the {_set(study)} methods set {date}: {e}") from None


def names(prefix="", study=None, date=None):
    """The set's files whose names start with `prefix`, sorted."""
    return sorted(n for n in manifest(study, _date(date))["files"] if n.startswith(prefix))


# ---- building a set (the machine that holds the files) ----

def _expand(root):
    return os.path.abspath(os.path.expanduser(root))


def _mtime_date(p):
    return dt.datetime.fromtimestamp(os.path.getmtime(p), dt.timezone.utc).date().isoformat()


def _group_files(g, roots):
    """[(name, local path)] for one of the spec's [[files]] entries: one file, or (a name ending in /) the files under a folder that
    match `glob` (a pattern or a list, relative to the folder, as glob.glob reads them: "sys_*/*", "dc_*/daily.csv")."""
    root, _, rel = g["from"].partition(":")
    if root not in roots:
        raise ValueError(f"{g['name']}: no root {root!r} (give it in the spec's [roots] or as --root {root}=PATH)")
    src = os.path.join(_expand(roots[root]), rel)
    if not g["name"].endswith("/"):
        if not os.path.isfile(src):
            raise ValueError(f"{g['name']}: {src} is not a file")
        return [(g["name"], src)]
    if not os.path.isdir(src):
        raise ValueError(f"{g['name']}: {src} is not a folder")
    pats = g.get("glob", "*")
    found = {p for pat in ([pats] if isinstance(pats, str) else pats) for p in glob.glob(os.path.join(src, pat))}
    return sorted((g["name"] + os.path.relpath(p, src).replace(os.sep, "/"), p) for p in found
                  if os.path.isfile(p) and not p.endswith(".source.json"))


SOURCE_KEYS = ("source", "url", "licence", "citation", "built_by", "read_by", "note", "pending")


def build(spec, roots=None, date=None):
    """{set: manifest} and [(set, bucket, key, local path, bytes)] for the spec (tools/methods_inputs.toml, as read by tomllib),
    from the files under its roots (`roots` overrides them). Every file is hashed; nothing is written or uploaded."""
    import waterledger_data
    roots = {**spec.get("roots", {}), **(roots or {})}
    date = date or spec["date"]
    studies = spec.get("studies", {})
    sets, plan = {}, []
    for g in spec["files"]:
        st = g["set"]
        if st != "public" and st not in studies:
            raise ValueError(f"{g['name']}: set {st!r} is neither public nor a study in the spec's [studies]")
        if st == "public" and g.get("built_by"):
            raise ValueError(f"{g['name']}: a study-built file goes in its study's bucket, not the public set")
        bucket = PUBLIC_BUCKET if st == "public" else studies[st]["bucket"]
        m = sets.setdefault(st, {"format": FORMAT, "kind": "methods-inputs", "set": st, "date": date, "bucket": bucket,
                                 "access": "public" if st == "public" else studies[st].get("access", "private"),
                                 "prefix": f"methods/{date}",
                                 **({"url": f"{DATA_URL}/methods/{date}"} if st == "public" else
                                    {"study": studies[st].get("title", st), "repository": studies[st].get("repository")}),
                                 "packages": {"waterledger-data": waterledger_data.__version__},
                                 "sources": {}, "files": {}})
        m["sources"][g["name"]] = {k: g[k] for k in SOURCE_KEYS if k in g}
        files = _group_files(g, roots)
        if not files:
            raise ValueError(f"{g['name']}: no files under {g['from']} match {g.get('glob', '*')}")
        for name, p in files:
            if name in m["files"]:
                raise ValueError(f"{name} is listed twice in the {st} set")
            e = {"bytes": os.path.getsize(p), "sha256": sha256(p), "from": g["name"]}
            if g.get("pending"):                                # in the manifest with its checksum, held back from the upload
                e["pending"] = g["pending"]
            if g.get("provenance") == "source.json":            # a Basinworks pack's file: its own record of where it came from
                rec = json.load(open(p + ".source.json", encoding="utf-8"))
                if rec.get("sha256") and rec["sha256"] != e["sha256"]:
                    raise ValueError(f"{name}: the pack's source.json gives sha256 {rec['sha256'][:12]}..., the file is {e['sha256'][:12]}...")
                e.update({"url": rec["url"], "fetched": rec["fetched"], "request": rec.get("request")})
                for k in ("source", "licence", "citation"):
                    m["sources"][g["name"]].setdefault(k, rec[k])
            elif st == "public":
                e["fetched"] = g.get("fetched") or _mtime_date(p)
            else:
                e["written"] = _mtime_date(p)
            m["files"][name] = e
            plan.append((st, bucket, f"methods/{date}/{name}", p, e["bytes"]))
    for st, m in sets.items():
        missing = [k for k in ("source", "licence", "citation") for s in m["sources"].values() if k not in s]
        if missing:
            raise ValueError(f"the {st} set lacks {', '.join(sorted(set(missing)))} for a group: every file needs a source, licence and citation")
    return sets, plan


def write(sets, out):
    """Write each set's manifest to out/<bucket>/methods/<date>/manifest.json; returns {set: path}."""
    paths = {}
    for st, m in sets.items():
        p = os.path.join(out, m["bucket"], m["prefix"], "manifest.json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(m, f, indent=1, sort_keys=False)
            f.write("\n")
        paths[st] = p
    return paths


def stage(sets, plan, out):
    """A local copy of every bucket under `out` (symlinks to the files, and the manifests), the same layout R2 would have: read it with
    WATERLEDGER_DATA_URL=file://<out>/waterledger-data and WATERLEDGER_R2=dir:<out> to check the scripts before anything is uploaded."""
    for _, bucket, key, p, _ in plan:
        dst = os.path.join(out, bucket, key)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.lexists(dst):
            os.remove(dst)
        os.symlink(p, dst)
    return write(sets, out)


def upload(sets, plan, manifests, stores):
    """Upload each file, then each set's manifest last (a reader sees a set only once it is whole). `stores` is {bucket: r2 store}.
    A file marked pending is left out: it goes up later, and the manifest is rebuilt without its mark."""
    for st, bucket, key, p, _ in plan:
        if sets[st]["files"][key[len(sets[st]["prefix"]) + 1:]].get("pending"):
            continue
        stores[bucket].publish(key, p, mimetypes.guess_type(key)[0] or "application/octet-stream", "public, max-age=31536000, immutable")
    for st, m in sets.items():
        stores[m["bucket"]].publish(f"{m['prefix']}/manifest.json", manifests[st], "application/json", "public, max-age=300")


def summary(sets, plan):
    """Lines saying what goes where: each bucket and its access, then each source group's files and bytes."""
    out = []
    for st, m in sets.items():
        rows = [r for r in plan if r[0] == st]
        out.append(f"{m['bucket']} ({m['access']}), {m['prefix']}/: {len(rows)} files, {_mb(sum(r[4] for r in rows))}")
        for g in m["sources"]:
            gr = [r for r in rows if m["files"][r[2][len(m['prefix']) + 1:]]["from"] == g]
            out.append(f"    {g:<58} {len(gr):>5} files {_mb(sum(r[4] for r in gr)):>10}   {m['sources'][g].get('licence', '')[:60]}")
            if m["sources"][g].get("pending"):
                out.append(f"        pending, not uploaded: {m['sources'][g]['pending']}")
    out.append(f"in all: {len(plan)} files, {_mb(sum(r[4] for r in plan))}")
    return out


def _mb(n):
    return f"{n / 1e6:,.1f} MB"
