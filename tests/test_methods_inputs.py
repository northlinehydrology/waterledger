"""The methods scripts' inputs (waterledger_data.methods): a set built from synthetic files, staged as R2 would hold it, and read back by
name, checked against its manifest. The public set is read from a file:// URL standing in for data.waterledger.org; a study's
private bucket from WATERLEDGER_R2=dir:."""
import hashlib, json, os, re

import pytest

from waterledger_data import methods

DATE = "2026-12-07"


@pytest.fixture
def env(tmp_path, monkeypatch):
    import waterledger_data.config as cfg
    monkeypatch.setattr(cfg, "CACHE", str(tmp_path / "cache"))
    for v in ("WATERLEDGER_DATA_URL", "WATERLEDGER_METHODS_DATE", "WATERLEDGER_R2", "WATERLEDGER_R2_BUCKET", "R2_ACCOUNT_ID",
              "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(methods, "DATE", DATE)
    methods.manifest.cache_clear()
    yield tmp_path
    methods.manifest.cache_clear()


def _write(p, body):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(body)
    return p


def _spec(src):
    """Synthetic files under src: a raw public file, a pack folder with .source.json records, and a study's weather and records."""
    _write(src / "lit" / "table.csv", b"ba,x\nPJM,1\n")
    for v in ("pr", "tmmx"):
        body = f"netcdf {v}".encode()
        _write(src / "pack" / f"{v}_2015.nc", body)
        _write(src / "pack" / f"{v}_2015.nc.source.json", json.dumps(
            {"sha256": hashlib.sha256(body).hexdigest(), "url": f"http://thredds.example/{v}", "fetched": "2026-12-03T21:15:41Z",
             "request": {"var": v}, "source": "gridMET", "licence": "CC0 1.0", "citation": "Abatzoglou (2013)"}).encode())
    _write(src / "study" / "forcing" / "stations.csv", b"station,lat,lon,elev\nsta001,30.5,-97.7,200\n")
    _write(src / "study" / "forcing" / "swatplus" / "sta001.tmp", b"tmp\n")
    _write(src / "study" / "forcing" / "swatplus" / "tmp.cli", b"list\n")                        # not matched by the glob
    _write(src / "study" / "users" / "sys_1" / "record.csv", b"month,withdrawal_m3\n2020-01,5\n")
    _write(src / "study" / "users" / "dc_a" / "daily.csv", b"date,withdrawal_m3,return_m3\n")
    _write(src / "study" / "users" / "dc_a" / "settings.json", b"{}")                             # nor this
    study = {"licence": "the study's own [A]", "citation": "a study", "source": "built", "built_by": "build.py"}
    return {"date": DATE,
            "roots": {"lit": str(src / "lit"), "pack": str(src / "pack"), "lr": str(src / "study")},
            "studies": {"little-river": {"bucket": "waterledger-study-little-river", "access": "private", "repository": "o/lr"}},
            "files": [
                {"set": "public", "name": "siddik2024/table.csv", "from": "lit:table.csv", "source": "LBNL", "url": "https://hs.example/t",
                 "fetched": "2026-10-25", "licence": "CC BY 4.0", "citation": "Siddik et al. (2024)", "read_by": ["a.py"]},
                {"set": "public", "name": "gridmet-dowagiac/", "from": "pack:", "glob": "*.nc", "provenance": "source.json"},
                {"set": "little-river", "name": "data/forcing/study/stations.csv", "from": "lr:forcing/stations.csv", **study},
                {"set": "little-river", "name": "data/forcing/study/swatplus/", "from": "lr:forcing/swatplus", "glob": "sta*.*", **study},
                {"set": "little-river", "name": "data/users/", "from": "lr:users", "glob": ["sys_*/*", "dc_*/daily.csv"], **study},
            ]}


@pytest.fixture
def staged(env, monkeypatch):
    """The spec built and staged under env/r2, with the reader pointed at it."""
    spec = _spec(env / "src")
    sets, plan = methods.build(spec)
    methods.stage(sets, plan, str(env / "r2"))
    monkeypatch.setenv("WATERLEDGER_DATA_URL", (env / "r2" / "waterledger-data").as_uri())
    monkeypatch.setenv("WATERLEDGER_R2", f"dir:{env / 'r2'}")
    return sets, plan


def test_build_lists_every_file_with_its_source(env):
    sets, plan = methods.build(_spec(env / "src"))
    pub, lr = sets["public"], sets["little-river"]
    assert pub["bucket"] == "waterledger-data" and pub["access"] == "public" and pub["prefix"] == f"methods/{DATE}"
    assert lr["bucket"] == "waterledger-study-little-river" and lr["access"] == "private" and lr["repository"] == "o/lr"
    assert sorted(pub["files"]) == ["gridmet-dowagiac/pr_2015.nc", "gridmet-dowagiac/tmmx_2015.nc", "siddik2024/table.csv"]
    assert sorted(lr["files"]) == ["data/forcing/study/stations.csv", "data/forcing/study/swatplus/sta001.tmp",
                                   "data/users/dc_a/daily.csv", "data/users/sys_1/record.csv"]
    t = pub["files"]["siddik2024/table.csv"]
    assert t == {"bytes": 11, "sha256": hashlib.sha256(b"ba,x\nPJM,1\n").hexdigest(), "from": "siddik2024/table.csv", "fetched": "2026-10-25"}
    assert pub["sources"]["siddik2024/table.csv"]["licence"] == "CC BY 4.0"
    g = pub["files"]["gridmet-dowagiac/pr_2015.nc"]                      # a pack file's own record: its url, fetch time and request
    assert g["url"] == "http://thredds.example/pr" and g["fetched"].startswith("2026-12-03") and g["request"] == {"var": "pr"}
    assert pub["sources"]["gridmet-dowagiac/"]["licence"] == "CC0 1.0"
    assert "written" in lr["files"]["data/users/sys_1/record.csv"]            # a study's file: when it was written, not fetched
    assert {r[1] for r in plan} == {"waterledger-data", "waterledger-study-little-river"}
    assert all(key.startswith(f"methods/{DATE}/") for _, _, key, _, _ in plan)


def test_build_refuses_a_file_without_licence_or_in_the_wrong_set(env):
    spec = _spec(env / "src")
    del spec["files"][0]["licence"]
    with pytest.raises(ValueError, match="licence"):
        methods.build(spec)
    spec = _spec(env / "src")
    spec["files"][0]["built_by"] = "x.py"                                      # a study's file can't go public
    with pytest.raises(ValueError, match="study's bucket"):
        methods.build(spec)


def test_build_refuses_a_pack_file_that_isnt_its_record(env):
    spec = _spec(env / "src")
    _write(env / "src" / "pack" / "pr_2015.nc", b"changed")
    with pytest.raises(ValueError, match="source.json"):
        methods.build(spec)


def test_a_root_can_be_moved(env):
    spec = _spec(env / "src")
    os.rename(env / "src" / "lit", env / "elsewhere")
    with pytest.raises(ValueError, match="not a file"):
        methods.build(spec)
    sets, _ = methods.build(spec, {"lit": str(env / "elsewhere")})
    assert "siddik2024/table.csv" in sets["public"]["files"]


def test_public_file_by_name(staged):
    p = methods.path("siddik2024/table.csv")
    assert open(p, "rb").read() == b"ba,x\nPJM,1\n"
    assert methods.names("gridmet-dowagiac/") == ["gridmet-dowagiac/pr_2015.nc", "gridmet-dowagiac/tmmx_2015.nc"]


def test_study_file_by_name_from_its_bucket(staged):
    p = methods.path("data/users/sys_1/record.csv", study="little-river")
    assert open(p, "rb").read() == b"month,withdrawal_m3\n2020-01,5\n"
    assert "little-river" in p
    with pytest.raises(methods.InputUnavailable, match="has no"):
        methods.path("data/users/sys_1/record.csv")                          # not in the public set


def test_cached_file_is_not_fetched_again(staged, monkeypatch):
    methods.path("siddik2024/table.csv")
    asked = []
    real = methods._get
    monkeypatch.setattr(methods, "_get", lambda url, part, timeout=300: (asked.append(url), real(url, part, timeout)))
    methods.manifest.cache_clear()
    methods.path("siddik2024/table.csv")
    assert [u for u in asked if not u.endswith("manifest.json")] == []


def test_tampered_file_is_refused_and_not_cached(staged, env):
    _, plan = staged
    key = next(k for _, b, k, _, _ in plan if k.endswith("table.csv"))
    dst = env / "r2" / "waterledger-data" / key
    os.remove(dst)
    _write(dst, b"tampered")
    with pytest.raises(methods.InputUnavailable, match="sha256"):
        methods.path("siddik2024/table.csv")
    assert not os.path.exists(os.path.join(methods._folder(None, DATE), "siddik2024", "table.csv"))


def test_a_changed_cached_copy_is_fetched_again(staged):
    p = methods.path("siddik2024/table.csv")
    _write(p, b"edited by hand")
    assert open(methods.path("siddik2024/table.csv"), "rb").read() == b"ba,x\nPJM,1\n"


def test_offline_uses_the_cached_manifest(staged, monkeypatch, capsys):
    methods.path("siddik2024/table.csv")
    monkeypatch.setenv("WATERLEDGER_DATA_URL", "file:///nowhere/at/all")
    methods.manifest.cache_clear()
    assert open(methods.path("siddik2024/table.csv"), "rb").read() == b"ba,x\nPJM,1\n"
    assert "cached manifest" in capsys.readouterr().err


def test_no_set_no_cache_says_so(env, monkeypatch):
    monkeypatch.setenv("WATERLEDGER_DATA_URL", "file:///nowhere/at/all")
    with pytest.raises(methods.InputUnavailable, match="can't be had"):
        methods.path("siddik2024/table.csv")


def test_private_bucket_needs_credentials(env):
    with pytest.raises(methods.InputUnavailable, match="R2_ACCOUNT_ID"):
        methods.path("data/users/sys_1/record.csv", study="little-river")
    with pytest.raises(methods.InputUnavailable, match="no study"):
        methods.path("x", study="nowhere")


def test_private_bucket_reads_through_r2_credentials(env, monkeypatch):
    """With the R2_* variables, a study's bucket is read through R2's S3 API (waterledger_data.r2.S3Store), the bucket named outright."""
    from waterledger_data import r2
    made = {}

    class Fake(r2.S3Store):
        def __init__(self, bucket, account, key_id, secret, client=None):
            made.update(bucket=bucket, account=account)
            self.bucket = bucket

    monkeypatch.setattr(r2, "S3Store", Fake)
    for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(k, "x")
    monkeypatch.setenv("WATERLEDGER_R2_BUCKET", "waterledger-raw")              # the raw store's setting doesn't move a study's bucket
    s = methods.store("little-river")
    assert isinstance(s, Fake) and made["bucket"] == "waterledger-study-little-river"


def test_another_date_is_another_set(staged, monkeypatch):
    monkeypatch.setenv("WATERLEDGER_METHODS_DATE", "2027-01-01")
    with pytest.raises(methods.InputUnavailable, match="2027-01-01"):
        methods.path("siddik2024/table.csv")


def test_upload_sends_the_manifest_last(env):
    sets, plan = methods.build(_spec(env / "src"))
    manifests = methods.write(sets, str(env / "out"))
    sent = []

    class Store:
        def __init__(self, bucket):
            self.bucket = bucket

        def publish(self, key, path, content_type, cache_control=None):
            sent.append((self.bucket, key, content_type))
    methods.upload(sets, plan, manifests, {m["bucket"]: Store(m["bucket"]) for m in sets.values()})
    for bucket in ("waterledger-data", "waterledger-study-little-river"):
        keys = [k for b, k, _ in sent if b == bucket]
        assert keys[-1] == f"methods/{DATE}/manifest.json" and len(keys) == len(sets_files(sets, bucket)) + 1
    assert ("waterledger-data", f"methods/{DATE}/siddik2024/table.csv", "text/csv") in sent


def _pending_spec(src):
    spec = _spec(src)
    spec["files"][0]["pending"] = "too big for wrangler; goes up later"
    return spec


def test_a_pending_file_is_in_the_manifest_but_not_uploaded(env):
    sets, plan = methods.build(_pending_spec(env / "src"))
    e = sets["public"]["files"]["siddik2024/table.csv"]
    assert e["pending"] == "too big for wrangler; goes up later" and len(e["sha256"]) == 64
    assert sets["public"]["sources"]["siddik2024/table.csv"]["pending"] == e["pending"]
    sent = []

    class Store:
        def publish(self, key, path, content_type, cache_control=None):
            sent.append(key)
    methods.upload(sets, plan, methods.write(sets, str(env / "out")), {m["bucket"]: Store() for m in sets.values()})
    assert f"methods/{DATE}/siddik2024/table.csv" not in sent
    assert f"methods/{DATE}/gridmet-dowagiac/pr_2015.nc" in sent and sent.count(f"methods/{DATE}/manifest.json") == 2
    assert any("pending, not uploaded" in line for line in methods.summary(sets, plan))


def test_reading_a_pending_file_says_so_unless_a_copy_is_held(env, monkeypatch):
    sets, plan = methods.build(_pending_spec(env / "src"))
    methods.stage(sets, plan, str(env / "r2"))
    os.remove(env / "r2" / "waterledger-data" / "methods" / DATE / "siddik2024" / "table.csv")     # as on R2: not there
    monkeypatch.setenv("WATERLEDGER_DATA_URL", (env / "r2" / "waterledger-data").as_uri())
    with pytest.raises(methods.InputUnavailable, match="siddik2024/table.csv is not uploaded yet: too big for wrangler"):
        methods.path("siddik2024/table.csv")
    assert methods.path("gridmet-dowagiac/pr_2015.nc")                                            # the rest of the set reads
    _write(env / "cache" / "methods" / "public" / DATE / "siddik2024" / "table.csv", b"ba,x\nPJM,1\n")
    assert open(methods.path("siddik2024/table.csv"), "rb").read() == b"ba,x\nPJM,1\n"


def test_a_missing_public_file_is_named(env, monkeypatch):
    import io, urllib.error
    sets, plan = methods.build(_spec(env / "src"))
    methods.stage(sets, plan, str(env / "r2"))
    monkeypatch.setenv("WATERLEDGER_DATA_URL", "https://data.example")
    man = (env / "r2" / "waterledger-data" / "methods" / DATE / "manifest.json").read_bytes()

    def get(url, part, timeout=300):
        if url.endswith("manifest.json"):
            return _write(part, man)
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO())
    monkeypatch.setattr(methods, "_get", get)
    with pytest.raises(methods.InputUnavailable, match=f"https://data.example has no methods/{DATE}/siddik2024/table.csv"):
        methods.path("siddik2024/table.csv")


def sets_files(sets, bucket):
    return next(m["files"] for m in sets.values() if m["bucket"] == bucket)


def test_command_is_a_dry_run_unless_told(env, monkeypatch):
    import tomllib
    spec = _spec(env / "src")
    path = env / "spec.toml"
    lines = [f'date = "{DATE}"', "[roots]"] + [f"{k} = {json.dumps(v)}" for k, v in spec["roots"].items()]   # escaped, or a Windows path's backslashes read as TOML escapes
    lines += ['[studies.little-river]', 'bucket = "waterledger-study-little-river"', 'access = "private"']
    for g in spec["files"]:
        lines.append("[[files]]")
        lines += [f"{k} = {json.dumps(v)}" for k, v in g.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert tomllib.load(open(path, "rb"))["files"][1]["glob"] == "*.nc"
    from waterledger import cli
    from waterledger_data import r2
    monkeypatch.setattr(r2, "from_env", lambda *a, **k: pytest.fail("a dry run must not reach R2"))
    cli.main(["methods-inputs", "--spec", str(path), "--out", str(env / "out"), "--files"])
    assert os.path.exists(env / "out" / "waterledger-study-little-river" / "methods" / DATE / "manifest.json")


def test_the_repository_spec_reads():
    """tools/methods_inputs.toml parses, and names only the sets and fields build() knows."""
    import tomllib
    root = os.path.join(os.path.dirname(__file__), "..")
    spec = tomllib.load(open(os.path.join(root, "tools", "methods_inputs.toml"), "rb"))
    assert set(spec["studies"]) == set(methods.STUDIES) and all(spec["studies"][s]["bucket"] == b for s, b in methods.STUDIES.items())
    assert spec["date"] == methods.DATE
    known = {"set", "name", "from", "glob", "provenance", "fetched", *methods.SOURCE_KEYS}
    for g in spec["files"]:
        assert set(g) <= known, g["name"]
        assert g["set"] in ("public", *methods.STUDIES)
        assert g["provenance"] == "source.json" if "licence" not in g else {"source", "citation"} <= set(g)



def test_no_methods_script_reads_a_local_path():
    """docs/methods/ names no file on one machine (a home folder or a cache): its inputs come through the reader."""
    root = os.path.join(os.path.dirname(__file__), "..", "docs", "methods")
    found = []
    for d, _, files in os.walk(root):
        for n in files:
            p = os.path.join(d, n)
            try:
                text = open(p, encoding="utf-8").read()
            except UnicodeDecodeError:
                continue
            found += [f"{os.path.relpath(p, root)}:{i}" for i, line in enumerate(text.splitlines(), 1) if re.search(r"/Users/|\.cache/", line)]
    assert found == []
