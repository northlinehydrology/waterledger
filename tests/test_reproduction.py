"""Reproduces West Michigan's estimates (the model version in the reference file, from the per-run loop as the Michigan build writes them; tests/reproduction_reference.py) with
the ensembles, from the same inputs: 30 years of hourly Open-Meteo best match weather at 42.88 N, 85.52 W (Grand Rapids area), physics.DRAWS runs, seed 7, and staff water from as many draws, seed 13.

The weather tests need the weather file (about 7 MB). Set WATERLEDGER_WEST_MICHIGAN_WEATHER to a saved Open-Meteo JSON,
or set WATERLEDGER_FETCH=1 to download it (one Open-Meteo request); otherwise they are skipped. The nightly build fetches it.
"""
import json
import os
from pathlib import Path

import numpy as np
import pytest

from waterledger_models import MODEL_VERSION
from waterledger_models.datacenter.ensemble import run_ensemble, summarize
from waterledger_models.datacenter.physics import DRAWS, STAFF_PARAMETERS, sample_staff
from waterledger_models.weather import fetch_open_meteo, from_open_meteo_json, local_standard_offset

REF = json.loads((Path(__file__).parent / "data" / "water_ledger_west_michigan.json").read_text())
PUBLISHED = 0.5e-5 + 1e-12          # published values are rounded to 5 decimal places
FLOW_KEYS = [(d, k) for d, stats in REF["per_100mw"].items() for k in stats if k.split("_")[0] in ("withdrawn", "consumed", "returned")]


@pytest.fixture(scope="module")
def weather():
    path = os.environ.get("WATERLEDGER_WEST_MICHIGAN_WEATHER")
    if path and os.path.exists(path):
        return from_open_meteo_json(path)
    if os.environ.get("WATERLEDGER_FETCH"):
        return fetch_open_meteo(42.88, -85.52, cache=str(Path(__file__).parent / ".cache" / f"west_michigan_utc{local_standard_offset(-85.52):+d}.json"))
    pytest.skip("set WATERLEDGER_WEST_MICHIGAN_WEATHER or WATERLEDGER_FETCH=1 to run the reproduction test")


def ensemble(w, mw):
    return run_ensemble(w.time.values, w.air_temperature.values, w.relative_humidity.values, mw=mw, n=DRAWS, seed=7)


def test_reference_is_at_the_model_version():
    """The reference is rewritten with each model version (tests/reproduction_reference.py), so the nightly checks the model as released."""
    assert REF["model_version"] == MODEL_VERSION, f"rerun tests/reproduction_reference.py: the reference is at model {REF['model_version']}, the package at {MODEL_VERSION}"


def test_staff_draws_match_water_ledger():
    s = sample_staff()
    np.testing.assert_allclose(np.stack([s[k] for k in STAFF_PARAMETERS], axis=1), REF["staff_runs"], rtol=1e-15)


def test_reproduces_water_ledger_west_michigan(weather):
    ds = ensemble(weather, 100)
    s = summarize(ds, staff=False)
    for design, key in FLOW_KEYS:
        flow, stat = key.split("_", 1)
        for q, expected in REF["per_100mw"][design][key].items():
            got = float(s[flow].sel(design=design, stat=stat, quantile=q))
            assert abs(got - expected) <= PUBLISHED, f"{design}/{key} {q}: {got} vs {expected}"
    for design, stats in REF["per_100mw"].items():
        for var, key in (("wue", "wue_l_per_kwh"), ("wue_makeup", "wue_makeup_l_per_kwh"), ("param_utilization", "utilization")):
            v = ds[var].sel(design=design) if "design" in ds[var].dims else ds[var]
            for q in ("p10", "p50", "p90"):
                got = float(v.quantile(int(q[1:]) / 100, dim="run"))
                assert abs(got - stats[key][q]) <= PUBLISHED, f"{design}/{key} {q}"


def test_campus_at_300_mw_matches_water_ledger(weather):
    """At 300 MW, Water Ledger shows the per-100 MW figures scaled to the size plus staff water at that size, the
    two ranges added end to end (scenario.flow / WQ.flow). summarize() does the same."""
    s = summarize(ensemble(weather, 300))
    runs = np.array(REF["staff_runs"])
    g = (runs[:, 0] + runs[:, 1] * 300) * runs[:, 2] / 1e6
    m = (runs[:, 4] + runs[:, 5] * 300) / 1e6      # maintenance
    used = g * runs[:, 3] + m * runs[:, 6]
    staff = {"withdrawn": g + m, "consumed": used, "returned": g + m - used}
    for design, key in FLOW_KEYS:
        flow, stat = key.split("_", 1)
        k = 365.25 if key.endswith("_mg") else 1.0
        for q in ("p10", "p50", "p90"):
            expected = REF["per_100mw"][design][key][q] * 3 + np.quantile(staff[flow], int(q[1:]) / 100) * k
            got = float(s[flow].sel(design=design, stat=stat, quantile=q))
            assert abs(got - expected) <= 3 * PUBLISHED, f"{design}/{key} {q}: {got} vs {expected}"
    # the figures on the page: a 300 MW closed-loop campus takes about 7,200 gallons a day, nearly all staff water (about 6,900 at
    # 400 draws since staff water moved to the Latin hypercube on Nov 1, 2026; it read 6,646 before), plus loop top-ups
    dry = s.sel(design="dry", stat="avg", quantile="p50")
    assert round(float(dry["withdrawn"]) * 1e6, -2) == 7200
