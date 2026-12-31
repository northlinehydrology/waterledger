"""Reproduces Water Ledger's published estimates at West Michigan's ERA5 cell from the public sources, as `waterledger era5 run` made them.

The cell is the one for 42.88 N, 85.52 W (Grand Rapids area): 43.00 N, 85.50 W. The test downloads the cell's 1995-2024 hourly ERA5 from the
open copy on S3 and the ISD records of the stations near it, corrects the weather toward those stations (design 0005) and runs the
ensembles for the default cooling plant (physics.DRAWS runs, seed 7). The reference is the cell's record in Michigan's published snapshot
for the package's model (data.waterledger.org/MI/<date>/cells/43.00_-85.50.json, checked against the snapshot's manifest). No reference is
kept or rewritten here.

The checks follow the order the estimate is made in. A failure says which part moved: the record is the run this test makes, the ERA5
weather is the published run's, the station correction is the published run's, the staff water draws are the published ones, and then the
ensembles' numbers at 100 MW and at 300 MW. Until Michigan's snapshot for a new model is published, every test here fails at once.

Set WATERLEDGER_FETCH=1 to run it; otherwise it is skipped. On an empty cache the downloads take about 2 minutes. Each ensemble takes about
20 minutes. The nightly build runs it.
"""
import os

import numpy as np
import pytest

from waterledger_models import snapshot_model
from waterledger_models.datacenter.ensemble import STATS, run_ensemble, summarize
from waterledger_models.datacenter.physics import DEFAULT_PLANT, DRAWS, STAFF_PARAMETERS, design_dry_bulb, sample_staff

LAT, LON = 42.88, -85.52            # Water Ledger's West Michigan point
FLOWS = ("withdrawn", "consumed", "returned")
WEATHER_C = 1e-4                    # degrees C, for the weather figures the record keeps (float sums differ slightly across machines)
REL = 1e-6                          # the ensembles against the record, relative: the same model on the same weather agrees far closer than this


def close(got, want):
    return abs(got - want) <= REL * abs(want) + 1e-12


@pytest.fixture(scope="module")
def snapshot():
    if not os.environ.get("WATERLEDGER_FETCH"):
        pytest.skip("set WATERLEDGER_FETCH=1 to run the reproduction test (it downloads the cell's ERA5 and its stations' records)")
    from waterledger.national.data import SnapshotData, fetch_snapshot
    return SnapshotData("MI", fetch_snapshot("MI"))


@pytest.fixture(scope="module")
def cell():
    from waterledger_data import era5
    return era5.cell(LAT, LON)


@pytest.fixture(scope="module")
def published(snapshot, cell):
    rec = snapshot.cell(cell["id"])
    if rec["model_version"] != snapshot_model():
        pytest.fail(f"Michigan's snapshot read here ({snapshot.date}) is at model {rec['model_version']}. This package's numbers are model "
                    f"{snapshot_model()}'s. Either that model's Michigan snapshot isn't published yet or WATERLEDGER_DATA_DATE names another.")
    return rec


@pytest.fixture(scope="module")
def weather(published, cell):
    """The cell's weather as `waterledger era5 run` makes it: (times, temperature, relative humidity, the correction's note)."""
    from waterledger.national import era5 as E
    from waterledger_data import era5
    era5.fetch([cell["id"]])
    stations = E.anchors({cell["id"]: {"cell": {k: cell[k] for k in ("id", "lat", "lon", "land")}}})
    times, t, rh, note = E.weather(cell["id"], stations)
    return np.array(times, dtype="datetime64[m]"), np.array(t), np.array(rh), note


def ensemble(weather, mw):
    times, t, rh, _ = weather
    return run_ensemble(times, t, rh, mw=mw, n=DRAWS, seed=7)


def flow_keys(per_100mw):
    """The flows summarize() reports, by stat: (design, key) for each in the record."""
    return [(d, k) for d, stats in per_100mw.items() for k in stats if k.partition("_")[0] in FLOWS and k.partition("_")[2] in STATS]


def test_published_record_is_the_run_made_here(published):
    got = {k: published[k] for k in ("model_version", "plant", "draws", "seed", "mw")}
    assert got == {"model_version": snapshot_model(), "plant": DEFAULT_PLANT, "draws": DRAWS, "seed": 7, "mw": 100.0}


def test_the_era5_weather_is_the_published_runs(weather, published):
    """The cell's ERA5 before correction, by the three figures the record keeps of it."""
    pub = published["correction"]
    assert pub["applied"] and weather[3]["applied"]
    got = {k: v[0] for k, v in weather[3]["change"].items()}
    assert got == pytest.approx({k: v[0] for k, v in pub["change"].items()}, abs=WEATHER_C), \
        f"ERA5's open copy differs from the weather the published run read ({published['source']['fetched']})"


def test_the_station_correction_is_the_published_runs(weather, published):
    times, t, rh, note = weather
    pub = published["correction"]
    used = lambda c: [(s["id"], s["km"], s["weight"]) for s in c["stations"]]
    assert used(note) == used(pub)
    assert {k: v[1] for k, v in note["change"].items()} == pytest.approx({k: v[1] for k, v in pub["change"].items()}, abs=WEATHER_C), \
        "the stations' ISD records differ from those the published run was corrected toward"
    assert len(times) == published["hours"]
    assert design_dry_bulb(t) == pytest.approx(published["design_dry_bulb_c"], abs=WEATHER_C)


def test_staff_draws_match_water_ledger(snapshot):
    s = sample_staff()
    np.testing.assert_allclose(np.stack([s[k] for k in STAFF_PARAMETERS], axis=1), snapshot.staff_runs(), rtol=1e-15)


def test_reproduces_water_ledger_west_michigan(weather, published):
    ds = ensemble(weather, 100)
    s = summarize(ds, staff=False)
    ref = published["per_100mw"]
    for design, key in flow_keys(ref):
        flow, stat = key.split("_", 1)
        for q, expected in ref[design][key].items():
            got = float(s[flow].sel(design=design, stat=stat, quantile=q))
            assert close(got, expected), f"{design}/{key} {q}: {got} vs {expected}"
    for design, stats in ref.items():
        for var, key in (("wue", "wue_l_per_kwh"), ("wue_makeup", "wue_makeup_l_per_kwh"), ("param_utilization", "utilization")):
            v = ds[var].sel(design=design) if "design" in ds[var].dims else ds[var]
            for q in ("p10", "p50", "p90"):
                got = float(v.quantile(int(q[1:]) / 100, dim="run"))
                assert close(got, stats[key][q]), f"{design}/{key} {q}: {got} vs {stats[key][q]}"


def test_campus_at_300_mw_matches_water_ledger(weather, published, snapshot):
    """At 300 MW, Water Ledger shows the per-100 MW figures scaled to the size plus staff water at that size, the
    two ranges added end to end (scenario.flow / WQ.flow). summarize() does the same."""
    s = summarize(ensemble(weather, 300))
    ref = published["per_100mw"]
    runs = np.array(snapshot.staff_runs())
    g = (runs[:, 0] + runs[:, 1] * 300) * runs[:, 2] / 1e6
    m = (runs[:, 4] + runs[:, 5] * 300) / 1e6      # maintenance
    used = g * runs[:, 3] + m * runs[:, 6]
    staff = {"withdrawn": g + m, "consumed": used, "returned": g + m - used}
    for design, key in flow_keys(ref):
        flow, stat = key.split("_", 1)
        k = 365.25 if key.endswith("_mg") else 1.0
        for q in ("p10", "p50", "p90"):
            expected = ref[design][key][q] * 3 + np.quantile(staff[flow], int(q[1:]) / 100) * k
            got = float(s[flow].sel(design=design, stat=stat, quantile=q))
            assert close(got, expected), f"{design}/{key} {q}: {got} vs {expected}"
