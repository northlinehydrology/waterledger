"""SDWIS counts with gaps: a missing connections count is 0, whether it comes as None or as NaN (Iowa, Dec 31, 2026)."""
import math

from waterledger_data.supply import _count


def test_count_reads_missing_as_zero():
    assert _count(None) == 0
    assert _count(math.nan) == 0
    assert _count(float("nan")) == 0


def test_count_keeps_reported_values():
    assert _count(3362) == 3362
    assert _count(3362.0) == 3362
    assert _count(0) == 0


def test_water_systems_counts_are_ints(tmp_path, monkeypatch):
    """water_systems gives every reader ints: a system with no connections count reads 0 (snapshot.write, systems_by_place)."""
    import json
    from waterledger_data import supply
    ring = [[-93.0, 42.0], [-92.9, 42.0], [-92.9, 42.1], [-93.0, 42.0]]
    feats = [{"a": {"PWSID": "IA0000001", "PWS_Name": "A", "Population_Served_Count": 3362, "Service_Connections_Count": None}, "rings": [ring]},
             {"a": {"PWSID": "IA0000002", "PWS_Name": "B", "Population_Served_Count": 500, "Service_Connections_Count": 210}, "rings": [ring]}]
    monkeypatch.setattr(supply, "RAW", str(tmp_path))
    json.dump(feats, open(tmp_path / "IA_systems.json", "w"))
    g = supply.water_systems("IA")
    assert list(g.connections) == [0, 210] and list(g.population) == [3362, 500]
    assert str(g.connections.dtype).startswith("int")
