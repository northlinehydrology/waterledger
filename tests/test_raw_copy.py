"""fetching.save with a raw key: R2's copy comes before the source, a fresh download is saved to R2, and with the store off nothing changes.
The store is a folder (WATERLEDGER_R2=dir:...), so no network is used."""
import io
import urllib.error

import pytest

from waterledger_data import fetching, grid930, r2

CSV = b'"Balancing Authority","UTC Time at End of Hour"\nMISO,01/01/2024 01:00:00 AM\n'


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("WATERLEDGER_R2", f"dir:{tmp_path / 'r2'}")
    monkeypatch.setattr(fetching.time, "sleep", lambda s: None)
    return r2.from_env()


def _source(monkeypatch, body=None, code=None):
    """The source answers `body`, or refuses with HTTP `code`; returns the list of URLs asked."""
    asked = []

    def urlopen(req, timeout=None):
        asked.append(req.full_url)
        if code:
            raise urllib.error.HTTPError(req.full_url, code, "Forbidden", {}, None)
        return io.BytesIO(body)
    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    return asked


def test_r2_copy_comes_before_a_source_that_refuses(store, tmp_path, monkeypatch):
    src = tmp_path / "copy.csv"
    src.write_bytes(CSV)
    assert store.put("grid930/files/x.csv", str(src))
    asked = _source(monkeypatch, code=403)
    out = fetching.save("https://example.org/x.csv", str(tmp_path / "cache" / "x.csv"), raw_key="grid930/files/x.csv")
    assert open(out, "rb").read() == CSV and asked == []


def test_a_fresh_download_is_saved_to_r2(store, tmp_path, monkeypatch):
    asked = _source(monkeypatch, body=CSV)
    fetching.save("https://example.org/y.csv", str(tmp_path / "cache" / "y.csv"), raw_key="grid930/files/y.csv")
    assert asked == ["https://example.org/y.csv"]
    back = tmp_path / "back.csv"
    assert store.get("grid930/files/y.csv", str(back)) and back.read_bytes() == CSV


def test_no_copy_and_a_refusal_still_raises(store, tmp_path, monkeypatch):
    _source(monkeypatch, code=403)
    with pytest.raises(urllib.error.HTTPError):
        fetching.save("https://example.org/z.csv", str(tmp_path / "cache" / "z.csv"), raw_key="grid930/files/z.csv")


def test_store_off_is_the_plain_download(tmp_path, monkeypatch):
    monkeypatch.setenv("WATERLEDGER_R2", "off")
    asked = _source(monkeypatch, body=CSV)
    fetching.save("https://example.org/w.csv", str(tmp_path / "w.csv"), raw_key="grid930/files/w.csv")
    assert asked == ["https://example.org/w.csv"]


def test_grid930_files_use_their_raw_key(store, tmp_path, monkeypatch):
    src = tmp_path / "copy.csv"
    src.write_bytes(CSV)
    store.put("grid930/files/EIA930_BALANCE_2024_Jan_Jun.csv", str(src))
    monkeypatch.setattr(grid930, "RAW", str(tmp_path / "grid930"))
    _source(monkeypatch, code=403)
    path = grid930._half_file(2024, "Jan_Jun")
    assert path.endswith("EIA930_BALANCE_2024_Jan_Jun.csv") and open(path, "rb").read() == CSV


def test_a_copy_that_fails_its_checksum_falls_back_to_the_source(store, tmp_path, monkeypatch, capsys):
    src = tmp_path / "copy.csv"
    src.write_bytes(CSV)
    store.put("grid930/files/v.csv", str(src))
    (tmp_path / "r2" / "grid930" / "files" / "v.csv").write_bytes(b"not the file")
    asked = _source(monkeypatch, body=CSV)
    out = fetching.save("https://example.org/v.csv", str(tmp_path / "cache" / "v.csv"), raw_key="grid930/files/v.csv")
    assert "could not download grid930/files/v.csv" in capsys.readouterr().err
    assert asked == ["https://example.org/v.csv"] and open(out, "rb").read() == CSV
    assert not any(p.name.endswith(".r2part") for p in (tmp_path / "cache").iterdir())


def test_a_failed_upload_keeps_the_download(store, tmp_path, monkeypatch, capsys):
    _source(monkeypatch, body=CSV)

    def refuse(*a, **k):
        raise OSError("no room")
    monkeypatch.setattr(r2.FolderStore, "_put_file", refuse)
    out = fetching.save("https://example.org/u.csv", str(tmp_path / "cache" / "u.csv"), raw_key="grid930/files/u.csv")
    assert "could not upload grid930/files/u.csv" in capsys.readouterr().err
    assert open(out, "rb").read() == CSV
