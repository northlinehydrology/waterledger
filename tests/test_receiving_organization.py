"""receiving.organization finds a state's ATTAINS organization past the assessment areas (offline)."""
import pytest

from waterledger_data import receiving as rc


def _service(by_layer, asked):
    def get(url, params, post=False):
        layer = int(url.rsplit("/", 2)[-2])
        asked.append(layer)
        return {"features": [{"attributes": a} for a in by_layer.get(layer, [])]}
    return get


def test_a_state_with_no_area_units_is_read_from_its_lines(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(rc, "RAW", str(tmp_path))
    monkeypatch.setattr(rc, "_get", _service({1: [{"organizationid": "21SC60WQ", "reportingcycle": 2024}]}, asked))
    assert rc.organization("SC") == ("21SC60WQ", 2024)
    assert asked == [2, 1]


def test_the_areas_come_first(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(rc, "RAW", str(tmp_path))
    monkeypatch.setattr(rc, "_get", _service({2: [{"organizationid": "21OHIO", "reportingcycle": 2024}],
                                              1: [{"organizationid": "OTHER", "reportingcycle": 2022}]}, asked))
    assert rc.organization("OH") == ("21OHIO", 2024)
    assert asked == [2]


def test_no_state_organization_anywhere_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(rc, "RAW", str(tmp_path))
    monkeypatch.setattr(rc, "_get", _service({}, []))
    with pytest.raises(LookupError, match="no state organization for ZZ"):
        rc.organization("ZZ")
    assert not (tmp_path / "ZZ_org.json").exists()
