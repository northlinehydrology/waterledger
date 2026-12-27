"""waterledger doi with a stand-in for data.waterledger.org and for Zenodo's deposit API, no network: the snapshot is checked against its
manifest and zipped as published, the first deposit starts the state's record and the next is a new version of it, a date already
deposited is refused (from dois.json or from Zenodo itself), the token never appears in what the step says, and dois.json reaches R2
only with --write-r2."""
import hashlib, io, json, os, re, zipfile

import pytest

from waterledger.national import doi as D
from waterledger_data import r2

ROOT = os.path.join(os.path.dirname(__file__), "..")
SECRET = "test-token-not-real-0000"


def _snapshot(date="2026-12-26", tamper=None):
    """{url: bytes} for a small published snapshot of WI."""
    files = {"places.json": b'[{"geoid": "5500100000"}]', "climate.json": b"{}", "cells/42.50_-88.00.json": b'{"p50": 1}',
             "inputs/wateruse/usgs2015_county_WI.csv": b"county,gal\n1,2\n"}
    listed = {k: {"bytes": len(v), "sha256": hashlib.sha256(v).hexdigest()} for k, v in files.items()}
    manifest = {"state": "WI", "date": date, "format": 3, "model_version": "1.18", "checks": {"sampled": 50, "errors": []},
                "packages": {"waterledger": "3.37.0"}, "inputs_downloaded_since": "2026-11-01",
                "files": {k: listed[k] for k in ("places.json", "climate.json")}, "cells": {"cells/42.50_-88.00.json": listed["cells/42.50_-88.00.json"]},
                "inputs": {"inputs/wateruse/usgs2015_county_WI.csv": listed["inputs/wateruse/usgs2015_county_WI.csv"]},
                "sources": {"wateruse": "USGS 2015 county estimates, revised (doi:10.5066/P14Q6AVK)", "places": "Census TIGERweb"},
                "weather": {"doi": "10.24381/cds.adbb2d47", "period": "1995-2024",
                            "attribution": "Generated using Copernicus Climate Change Service information 2026."},
                "layers": []}
    if tamper:
        files[tamper] = files[tamper] + b" "
    web = {f"{D.BASE}/WI/{date}/{k}": v for k, v in files.items()}
    web[f"{D.BASE}/WI/{date}/manifest.json"] = json.dumps(manifest).encode()
    return web


def _get(web):
    return lambda url: (200, web[url]) if url in web else (404, None)


class FakeZenodo:
    """Zenodo's deposit API, as much of it as the step uses, held in memory; `calls` records every request without its headers."""

    def __init__(self, host="https://sandbox.zenodo.org"):
        self.host, self.api, self.deps, self.next, self.calls, self.auth = host, host + "/api", {}, 100, [], set()

    def _dep(self, concept=None, files=()):
        i = self.next = self.next + 1
        d = {"id": i, "submitted": False, "conceptrecid": concept or str(i + 1000), "metadata": {}, "files": list(files),
             "links": {"bucket": f"{self.api}/files/bucket-{i}", "html": f"{self.host}/deposit/{i}"}}
        self.deps[i] = d
        return d

    def __call__(self, method, url, headers, body=None):
        self.calls.append((method, url))
        self.auth.add(headers.get("Authorization"))
        path = url.replace(self.api, "")
        if method == "GET" and path.startswith("/deposit/depositions?"):
            return 200, [json.loads(json.dumps(d)) for d in self.deps.values()]
        if method == "POST" and path == "/deposit/depositions":
            return 201, self._dep()
        m = re.fullmatch(r"/deposit/depositions/(\d+)(/.*)?", path)
        if m:
            d, rest = self.deps[int(m.group(1))], m.group(2) or ""
            if rest == "/actions/newversion":           # the legacy shape: the old record, with a link to the new draft
                new = self._dep(d["conceptrecid"], files=[{"id": "old-file", "filename": "old.zip"}])
                return 201, {**d, "links": {**d["links"], "latest_draft": f"{self.api}/deposit/depositions/{new['id']}"}}
            if method == "GET" and rest == "":
                return 200, d
            if method == "GET" and rest == "/files":
                return 200, d["files"]
            if method == "DELETE" and rest.startswith("/files/"):
                d["files"] = [f for f in d["files"] if f["id"] != rest.split("/")[-1]]
                return 204, None
            if method == "PUT" and rest == "":
                d["metadata"] = json.loads(body)["metadata"]
                return 200, d
            if method == "POST" and rest == "/actions/publish":
                assert d["files"] and d["metadata"], "publish before upload or metadata"
                d.update(submitted=True, doi=f"10.5072/zenodo.{d['id']}", conceptdoi=f"10.5072/zenodo.{d['conceptrecid']}",
                         links={**d["links"], "record_html": f"{self.host}/records/{d['id']}"})
                return 202, d
        m = re.fullmatch(r"/files/bucket-(\d+)/(.+)", path)
        if m and method == "PUT":
            self.deps[int(m.group(1))]["files"].append({"id": f"f{len(self.calls)}", "filename": m.group(2), "body": body.hex()[:0],
                                                        "md5": hashlib.md5(body).hexdigest()})
            return 201, {"key": m.group(2)}
        return 404, {"message": "not found"}


def _run(tmp_path, web, zen=None, record_r2=None, **kw):
    said = []
    get = _get({**web, **({f"{D.BASE}/WI/dois.json": json.dumps(record_r2).encode()} if record_r2 else {})})
    rec = D.deposit("wi", kw.pop("date", "2026-12-26"), sandbox=kw.pop("sandbox", True), get=get,
                    zenodo=D.Zenodo(zen.host, SECRET, http=zen) if zen else None, cache=str(tmp_path / "cache"),
                    say=said.append, **kw)
    return rec, "\n".join(said)


def test_dry_run_checks_zips_and_sends_nothing(tmp_path):
    zen = FakeZenodo()
    rec, said = _run(tmp_path, _snapshot(), dry_run=True)
    assert rec is None and "nothing sent" in said and not zen.calls
    meta = json.loads(said[said.index("{"):])["metadata"]
    assert meta["title"] == "Water Ledger Wisconsin data, snapshot 2026-12-26" and meta["version"] == "2026-12-26"
    assert meta["license"] == "cc-by-4.0" and meta["upload_type"] == "dataset" and meta["publication_date"] == "2026-12-26"
    rel = {(r["identifier"], r["relation"]) for r in meta["related_identifiers"]}
    assert ("10.5281/zenodo.23982423", "isSupplementTo") in rel
    assert (f"{D.BASE}/WI/2026-12-26/manifest.json", "isIdenticalTo") in rel
    assert {("10.5066/P14Q6AVK", "isDerivedFrom"), ("10.24381/cds.adbb2d47", "isDerivedFrom")} <= rel
    assert "Copernicus Climate Change Service" in meta["description"] and "inputs/wateruse/usgs2015_county_WI.csv" in meta["description"]
    assert "Open-Meteo.com" in meta["description"] and "except the files under inputs/" in meta["description"]
    assert "Environment and Climate Change Canada" not in meta["description"]          # WI's corrections use no ECCC station
    z = zipfile.ZipFile(tmp_path / "cache" / "zenodo" / "zips" / "waterledger-wi-2026-12-26.zip")
    web = _snapshot()
    assert sorted(z.namelist()) == sorted(k.replace(f"{D.BASE}/", "") for k in web)
    for name in z.namelist():                       # the files exactly as published
        assert z.read(name) == web[f"{D.BASE}/{name}"]


def test_state_layers_and_eccc_are_credited():
    m = {"layers": [{"sources": ["puct_territory", "twdb_wus"]}], "correction": {"eccc": {"licence": "x"}}, "weather": {"attribution": "Generated using Copernicus"}}
    lines = D.attribution(m)
    assert any("Platts" in l for l in lines) and any("Texas Water Development Board" in l for l in lines)
    assert any("Environment and Climate Change Canada" in l for l in lines) and any("Copernicus" in l for l in lines)


def test_the_same_snapshot_gives_the_same_zip(tmp_path):
    a = _run(tmp_path / "a", _snapshot(), dry_run=True)[1]
    b = _run(tmp_path / "b", _snapshot(), dry_run=True)[1]
    sha = lambda s: re.search(r"sha256 ([0-9a-f]{64})", s).group(1)
    assert sha(a) == sha(b)


def test_a_file_that_differs_from_the_manifest_stops_it(tmp_path):
    with pytest.raises(SystemExit, match="don't match the manifest"):
        _run(tmp_path, _snapshot(tamper="cells/42.50_-88.00.json"), dry_run=True)


def test_an_unpublished_or_unchecked_snapshot_is_refused(tmp_path):
    with pytest.raises(SystemExit, match="not published"):
        _run(tmp_path, {}, dry_run=True)
    web = _snapshot()
    m = json.loads(web[f"{D.BASE}/WI/2026-12-26/manifest.json"])
    m["checks"] = None
    web[f"{D.BASE}/WI/2026-12-26/manifest.json"] = json.dumps(m).encode()
    with pytest.raises(SystemExit, match="no checks"):
        _run(tmp_path, web, dry_run=True)


def test_first_deposit_starts_the_record_and_the_next_is_a_new_version(tmp_path):
    zen = FakeZenodo()
    rec, said = _run(tmp_path, _snapshot(), zen)
    first = rec["versions"]["2026-12-26"]
    assert rec["concept_doi"].startswith("10.5072/zenodo.") and first["doi"] != rec["concept_doi"]
    assert first["url"] == f"{zen.host}/records/{first['record']}" and first["file"] == "waterledger-wi-2026-12-26.zip"
    assert ("POST", f"{zen.api}/deposit/depositions") in zen.calls
    kept = json.load(open(D.local_record_path("WI", True, str(tmp_path / "cache")), encoding="utf-8"))
    assert kept == rec

    rec2, _ = _run(tmp_path, _snapshot("2027-01-05"), zen, date="2027-01-05")
    second = rec2["versions"]["2027-01-05"]
    assert rec2["concept_doi"] == rec["concept_doi"] and second["doi"] not in (first["doi"], rec["concept_doi"])
    assert rec2["latest"] == "2027-01-05" and set(rec2["versions"]) == {"2026-12-26", "2027-01-05"}
    assert ("POST", f"{zen.api}/deposit/depositions/{first['record']}/actions/newversion") in zen.calls
    draft = zen.deps[int(second["record"])]
    assert [f["filename"] for f in draft["files"]] == ["waterledger-wi-2027-01-05.zip"]       # the last version's file was removed
    assert draft["metadata"]["version"] == "2027-01-05"


def test_a_date_already_deposited_is_refused(tmp_path):
    zen = FakeZenodo()
    _run(tmp_path, _snapshot(), zen)
    n = len(zen.calls)
    with pytest.raises(SystemExit, match="already deposited"):
        _run(tmp_path, _snapshot(), zen)
    assert len(zen.calls) == n


def test_zenodo_itself_stops_a_second_record_when_dois_json_is_lost(tmp_path):
    zen = FakeZenodo()
    _run(tmp_path, _snapshot(), zen)
    os.remove(D.local_record_path("WI", True, str(tmp_path / "cache")))
    with pytest.raises(SystemExit, match="already on Zenodo"):
        _run(tmp_path, _snapshot(), zen)
    with pytest.raises(SystemExit, match="doesn't know"):
        _run(tmp_path, _snapshot("2027-01-05"), zen, date="2027-01-05")


def test_a_draft_left_by_a_failed_run_stops_it(tmp_path):
    zen = FakeZenodo()
    d = zen._dep()
    d["metadata"] = {"title": "Water Ledger Wisconsin data, snapshot 2026-12-26", "version": "2026-12-26"}
    with pytest.raises(SystemExit, match="unpublished Zenodo draft"):
        _run(tmp_path, _snapshot(), zen)


def test_the_token_goes_only_in_the_header(tmp_path, capsys):
    zen = FakeZenodo()
    _, said = _run(tmp_path, _snapshot(), zen)
    assert zen.auth == {f"Bearer {SECRET}"}
    assert SECRET not in said and SECRET not in json.dumps(zen.calls) and SECRET not in "".join(capsys.readouterr())
    for root, _, names in os.walk(tmp_path):
        for n in names:
            assert SECRET.encode() not in open(os.path.join(root, n), "rb").read()


def test_a_zenodo_error_names_the_call_not_the_token(tmp_path):
    z = D.Zenodo("https://sandbox.zenodo.org", SECRET, http=lambda *a: (403, {"message": "forbidden"}))
    with pytest.raises(SystemExit) as e:
        z.create()
    assert "403" in str(e.value) and SECRET not in str(e.value)


def test_token_from_keychain_then_environment(monkeypatch):
    monkeypatch.setattr(D.sys, "platform", "darwin")
    seen = []

    class R:
        def __init__(self, code, out):
            self.returncode, self.stdout = code, out

    def run(cmd, **kw):
        seen.append(cmd)
        return R(0, "from-keychain\n")
    assert D.token(True, run=run, env={}) == "from-keychain"
    assert seen[-1] == ["security", "find-generic-password", "-s", "waterledger-zenodo-sandbox", "-w"]
    assert D.token(False, run=lambda cmd, **kw: R(44, ""), env={"ZENODO_TOKEN": "from-env"}) == "from-env"
    with pytest.raises(SystemExit, match="never asks"):
        D.token(False, run=lambda cmd, **kw: R(44, ""), env={})


class Recording(r2.FolderStore):
    def __init__(self, root):
        super().__init__(root)
        self.sent = []

    def _put_file(self, key, path, content_type=None, cache_control=None):
        self.sent.append(key)
        super()._put_file(key, path)


def test_dois_json_reaches_r2_only_with_write_r2(tmp_path):
    zen, store = FakeZenodo("https://zenodo.org"), Recording(str(tmp_path / "bucket"))
    rec, said = _run(tmp_path, _snapshot(), zen, sandbox=False, store=store)
    assert not store.sent and "--write-r2" in said
    D.deposit("wi", None, write_r2=True, get=_get({}), store=store, cache=str(tmp_path / "cache"), say=lambda m: None)
    assert store.sent == ["WI/dois.json"]
    assert json.load(open(tmp_path / "bucket" / "WI" / "dois.json", encoding="utf-8")) == rec


def test_sandbox_records_never_go_to_r2(tmp_path):
    with pytest.raises(SystemExit, match="sandbox"):
        D.deposit("wi", "2026-12-26", sandbox=True, write_r2=True, get=_get({}), cache=str(tmp_path), say=lambda m: None)


def test_a_dois_json_on_r2_that_disagrees_stops_it(tmp_path):
    zen = FakeZenodo("https://zenodo.org")
    rec, _ = _run(tmp_path, _snapshot(), zen, sandbox=False)
    other = {**rec, "concept_doi": "10.5281/zenodo.1"}
    with pytest.raises(SystemExit, match="settle"):
        _run(tmp_path, _snapshot("2027-01-05"), zen, sandbox=False, date="2027-01-05", record_r2=other)
    # R2's record is used when this machine has none: its date is refused without asking Zenodo
    os.remove(D.local_record_path("WI", False, str(tmp_path / "cache")))
    n = len(zen.calls)
    with pytest.raises(SystemExit, match="already deposited"):
        _run(tmp_path, _snapshot(), zen, sandbox=False, record_r2=rec)
    assert len(zen.calls) == n


def test_creators_follow_citation_cff():
    text = open(os.path.join(ROOT, "CITATION.cff"), encoding="utf-8").read()
    authors = re.findall(r"family-names: (.+)\n\s+given-names: (.+)\n\s+affiliation: (.+)", text)
    assert [{"name": f"{f.strip()}, {g.strip()}", "affiliation": a.strip()} for f, g, a in authors] == D.CREATORS
    assert D.SOFTWARE_DOI in text


def test_a_held_state_is_refused_before_zenodo_is_asked(monkeypatch, tmp_path):
    monkeypatch.setitem(D.HOLD, "WI", "a source's terms")
    zen = FakeZenodo("https://zenodo.org")
    with pytest.raises(SystemExit, match="held"):
        _run(tmp_path, _snapshot(), zen, sandbox=False)
    assert not zen.calls
    _run(tmp_path, _snapshot(), FakeZenodo(), sandbox=True)                              # the sandbox still runs
    assert "TX" in D.HOLD
