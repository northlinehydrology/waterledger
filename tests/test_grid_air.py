"""Grid air in the runs and the estimate (design 0029, round 6): the campus's air at the power plants closes hour by hour on its own
electricity, the cell runs carry it beside the grid water, every BA with hourly grid water has hourly grid air on the same hours, and the
BA's rates weighted by its 2023 generation give back eGRID2023's BA totals. The checks against the EIA-930 cache are skipped without it."""
import csv
import json
import os
import warnings

import numpy as np
import pytest

from waterledger import scenario as sc
from waterledger.estimate import AIR_SPECIES, GridAir, grid_air
from waterledger.national import era5 as E
from waterledger_data import grid930 as g
from waterledger_models import grid as G
from waterledger_models.datacenter import cooling
from waterledger_models.grid.bmi import NAMES, GridEmissionsBmi

HERE = os.path.dirname(__file__)
ROOT = os.path.dirname(HERE)
_W = json.load(open(os.path.join(HERE, "data", "west_michigan_2023_2024.json"), encoding="utf-8"))
TDB = np.array(_W["temperature_2m"], dtype=float)
RH = np.array(_W["relative_humidity_2m"], dtype=float)
TIMES = [str(t)[:13].replace(" ", "T") + ":00" for t in np.datetime64(_W["start"][:13]) + np.arange(len(TDB)).astype("timedelta64[h]")]
RATES = {"co2": 982.0, "nox": 0.63, "so2": 0.9, "ch4": 0.08, "n2o": 0.013}      # lb/MWh [stand-ins near MISO's 2023 rates]
KINDS = tuple(p + k for p in ("", "marginal_") for k in G.SPECIES)


def _synthetic(n=24 * 400, seed=3):
    rng = np.random.default_rng(seed)
    hours = np.arange(n) + 24 * 365 * 54
    temp = 10 + 12 * np.sin(np.arange(n) / 24 / 365 * 2 * np.pi) + rng.normal(0, 3, n)
    gen = 5000 + 800 * np.sin(np.arange(n) / 24 * 2 * np.pi) + rng.normal(0, 200, n)
    share = np.clip(0.3 + 0.0001 * (gen - 5000), 0, 1)
    inten = {k: share * a + (1 - share) * b for k, a, b in
             (("co2", 900, 300), ("nox", 0.4, 0.1), ("so2", 0.02, 0.2), ("ch4", 0.02, 0.01), ("n2o", 0.002, 0.001))}
    return hours, inten, gen, temp


def test_run_air_is_each_hours_mwh_times_its_rate():
    """RunAir over hourly rates and electricity that both vary: a year's tons are the sum over hours of MWh x lb/MWh x 0.45359237 kg/lb, and the
    peak day is the 1-in-10-year highest day's kg at the peak load."""
    rng = np.random.default_rng(5)
    ndays = 3 * 365
    day_index = np.repeat(np.arange(ndays), 24)
    mw, mw_peak = rng.uniform(50, 150, 24 * ndays), rng.uniform(80, 200, 24 * ndays)
    rate = {k: rng.uniform(0.5, 1.5, 24 * ndays) * v for k, v in RATES.items()}
    r = G.RunAir({"MISO": rate}, day_index, ndays, [0, 365, 730]).stats(mw, mw_peak)
    for k, v in rate.items():
        kg = mw * v * G.LB_KG
        assert r[f"grid_MISO_air_{k}_annual_t"] == pytest.approx(kg.sum() / ndays * 365.25 / 1000, rel=1e-12), k
        day = (mw_peak * v * G.LB_KG).reshape(ndays, 24).sum(axis=1)
        assert r[f"grid_MISO_air_{k}_peak_1in10_kg"] == pytest.approx(np.quantile([day[a:a + 365].max() for a in (0, 365, 730)], 0.9), rel=1e-12), k


def test_run_air_matches_the_bmi_stepped_hour_by_hour():
    """The estimate's air (RunAir on emission_lookup's rates) and GridEmissionsBmi stepped through the same hours give the same kg for every
    species: one calculation, two ways to run it."""
    hours, inten, gen, temp = _synthetic()
    t = G.fit_emissions("X", hours, inten, gen, temp)
    n = 24 * 30
    start = np.datetime64("2024-07-01T00", "h")
    utc = start + np.arange(n)
    month, hod, _ = G.calendar(utc)
    tc = 20 + 8 * np.sin(np.arange(n) / 24 * 2 * np.pi)
    mw = 100 + 30 * np.cos(np.arange(n) / 24 * 2 * np.pi)
    rates = G.emission_lookup(t, month, hod, tc)
    r = G.RunAir({"X": rates}, np.repeat(np.arange(30), 24), 30, [0]).stats(mw, mw)
    m = GridEmissionsBmi()
    m.initialize({"table": t, "start": "2024-07-01T00", "end_time": n * 3600})
    kg = {k: 0.0 for k in KINDS}
    for i in range(n):
        m.set_value("water_user__electric_power", np.array([mw[i]]))
        m.set_value("atmosphere_bottom_air__temperature", np.array([tc[i]]))
        m.update()
        for k in G.SPECIES:
            kg[k] += m.get_value(f"power_plant_{NAMES[k]}__emission_rate", np.zeros(1))[0] * 3600
            kg[f"marginal_{k}"] += m.get_value(f"power_plant_{NAMES[k]}__marginal_emission_rate", np.zeros(1))[0] * 3600
    for k in KINDS:
        assert r[f"grid_X_air_{k}_annual_t"] == pytest.approx(kg[k] / 30 * 365.25 / 1000, rel=1e-9), k


def test_cell_runs_close_on_the_campus_electricity():
    """Constant rates: each draw's tons a year are its average MW x 8,766 h x the rate, and its peak-day kg the peak day's average MW x 24 h x
    the rate, beside the grid water; grid air leaves every other result as it was."""
    air = {"MISO": {k: np.full(len(TDB), v) for k, v in RATES.items()}}
    grid = {"MISO": {"consumed": np.full(len(TDB), 300.0)}}
    a = cooling.run_location(TIMES, TDB, RH, n=6, plant="shared", grid=grid)
    b = cooling.run_location(TIMES, TDB, RH, n=6, plant="shared", grid=grid, air=air)
    for design, r in b.items():
        assert {k: v for k, v in r.items() if "_air_" not in k} == a[design]
        for k, v in RATES.items():
            for q in ("p10", "p50", "p90", "central"):
                assert r[f"grid_MISO_air_{k}_annual_t"][q] == pytest.approx(r["power_mw_avg"][q] * v * G.LB_KG * 24 * 365.25 / 1000, rel=1e-12)
                assert r[f"grid_MISO_air_{k}_peak_1in10_kg"][q] == pytest.approx(r["power_mw_peak_day_1in10"][q] * v * G.LB_KG * 24, rel=1e-12)


def test_the_estimate_reads_what_the_run_wrote():
    """scenario.grid_air scales the per-100 MW results to the site, as grid water; results from before 3.36.0 (no air) and lake-source cooling give
    None, and a GridAir with no grid hours is zero."""
    air = {"MISO": {f"{p}{k}": np.full(len(TDB), v) for p in ("", "marginal_") for k, v in RATES.items()}}
    r = cooling.run_location(TIMES, TDB, RH, n=6, plant="shared", air=air)
    D = {"regions": {"c": {"per_100mw": r}}}
    est = grid_air(sc.grid_air(D, "c", "hybrid", 300, "MISO"), "MISO")
    assert est.annual_t.nox.p50 == pytest.approx(3 * r["hybrid"]["grid_MISO_air_nox_annual_t"]["p50"], rel=1e-12)
    assert est.marginal_peak_day_kg.co2.p90 == pytest.approx(3 * r["hybrid"]["grid_MISO_air_marginal_co2_peak_1in10_kg"]["p90"], rel=1e-12)
    old = {"regions": {"c": {"per_100mw": {d: {k: v for k, v in x.items() if "_air_" not in k} for d, x in r.items()}}}}
    assert sc.grid_air(old, "c", "hybrid", 300, "MISO") is None and sc.grid_air(D, "c", "lake", 300, "MISO") is None
    assert sc.grid_air(D, "c", "hybrid", 300, "PJM") is None
    z = GridAir.zero("MISO")
    assert all(getattr(z.annual_t, k).p90 == 0.0 for k in AIR_SPECIES)


def test_a_ba_without_rates_is_left_out_and_said(monkeypatch):
    def missing(ba):
        raise KeyError(f"no eGRID emission rates for {ba!r}")
    monkeypatch.setattr(g, "emission_intensity", missing)
    with pytest.warns(UserWarning, match="no hourly grid air for XYZ"):
        assert E.grid_emission_factors("42.75_-85.50", TIMES, TDB, ["XYZ"]) == {}


def test_local_hours_meet_the_emission_tables_utc_hours(monkeypatch):
    """A BA whose CO2 per MWh is its UTC hour of day: the cell's local solar hours read it back shifted, as for the water."""
    hours = np.arange(np.datetime64("2019-01-01T00"), np.datetime64("2025-01-01T00"), np.timedelta64(1, "h"))
    hod = (hours.astype(int) % 24).astype(float)
    monkeypatch.setattr(g, "emission_intensity", lambda ba: {"hour": hours, **{k: hod * (i + 1) for i, k in enumerate(G.SPECIES)},
                                                             "generation": np.full(len(hours), 1000.0)})
    cid = "42.75_-85.50"
    times = [str(x)[:16] for x in (hours + np.timedelta64(-6, "h")).astype("datetime64[m]")]
    t = np.random.default_rng(1).normal(10, 8, len(hours))
    f = E.grid_emission_factors(cid, times, t, ["MISO"])["MISO"]
    utc_hod = (np.array([int(x[11:13]) for x in times]) + 6) % 24
    assert np.allclose(f["co2"], utc_hod) and np.allclose(f["n2o"], 5 * utc_hod) and set(f) == set(KINDS)


@pytest.fixture(scope="module")
def cache():
    if not os.path.exists(os.path.join(g.RAW, "ba", "MISO.npz")):
        pytest.skip("needs the EIA-930 cache (waterledger_data.grid930.build())")


def _cached_bas():
    folder = os.path.join(g.RAW, "ba")
    return sorted(f[:-4] for f in os.listdir(folder) if f.endswith(".npz") and not f.endswith(".part.npz")) if os.path.isdir(folder) else []


def test_every_ba_with_grid_water_has_grid_air_on_the_same_hours(cache):
    """Every BA in the EIA-930 cache with hourly grid water also has hourly grid air, kept on the same hours and hour pairs, so grid_emission_factors
    leaves out no BA that grid_factors keeps (both fit with _fit_bas, on the same screen)."""
    both = 0
    for ba in _cached_bas():
        try:
            w = g.intensity(ba)
        except (KeyError, FileNotFoundError):
            continue
        a = g.emission_intensity(ba)
        assert np.array_equal(np.isfinite(w["generation"]), np.isfinite(a["generation"])), ba
        assert np.array_equal(w["pair_ok"], a["pair_ok"]), ba
        both += 1
    assert both >= 60                                        # 62 of the 67 in the 2019-2025 cache; AEC, EEI, GLHB, NSB and SIKE have no plant water


def test_2023_rates_give_back_egrids_ba_totals(cache):
    """Each BA's 2023 hours fit into a table and applied to its own 2023 generation give its generation-weighted rate, which is
    compare_egrid_2023.csv's hourly figure; over the 53 BAs there the median BA is within 5% of eGRID2023's own BA rate for CO2 and NOx
    (docs/methods/power_air/README.md). The gaps are the mix: EIA-930 and eGRID class some BAs' generation differently."""
    rows = list(csv.DictReader(open(os.path.join(ROOT, "docs", "methods", "power_air", "compare_egrid_2023.csv"), encoding="utf-8")))
    gaps = {"co2": [], "nox": []}
    for r in rows:
        x = g.emission_intensity(r["ba"])
        year = x["hour"].astype("datetime64[h]").astype("datetime64[Y]").astype(int) + 1970
        ok = np.isfinite(x["co2"]) & (year == 2023)
        h, gen = x["hour"][ok], x["generation"][ok]
        temp = 10 + 12 * np.sin(np.arange(ok.sum()) / 24 / 365 * 2 * np.pi)
        with warnings.catch_warnings():                      # a month with no hours of its own in a small BA: its mean of nothing
            warnings.simplefilter("ignore", RuntimeWarning)
            t = G.fit_emissions(r["ba"], h, {k: x[k][ok] for k in G.SPECIES}, gen, temp, pair_ok=x["pair_ok"][ok])
        month, hod, _ = G.calendar(h)
        e = G.plant_emissions(t, gen, month, hod, temp)
        for sp in gaps:
            mine = e[sp].sum() / G.LB_KG / gen.sum()
            assert mine == pytest.approx(float(r[f"{sp}_hourly"]), rel=1e-3, abs=2e-3), (r["ba"], sp)
            gaps[sp].append(abs(mine / float(r[f"{sp}_egrid"]) - 1))
    assert len(gaps["co2"]) == 53
    assert np.median(gaps["co2"]) <= 0.05 and np.median(gaps["nox"]) <= 0.05

