"""The grid's share of a user's air (design 0029, tier 1, round 2): eGRID's rates by BA and fuel class, the hourly intensity on
EIA-930's mix, the emission table fit like the water table, and GridEmissionsBmi. The checks against the EIA-930 cache are
skipped without it (as in test_grid_intensity.py)."""
import csv
import os

import numpy as np
import pytest

from waterledger_data import energy as en
from waterledger_data import grid930 as g
from waterledger_models import grid
from waterledger_models.grid.bmi import NAMES, GridEmissionsBmi

BURN_NOTHING = ("nuclear", "hydro", "solar", "wind", "geothermal", "storage")


def test_rates_are_egrids():
    us = en.ba_fuel_emissions("US")
    # eGRID2023 rev. 2, US23: gas and coal output emission rates, lb/MWh
    assert (us["gas"]["co2"], us["gas"]["nox"], us["coal"]["co2"], us["coal"]["nox"]) == (898.964, 0.418, 2227.964, 1.336)
    for ba in ("US", "MISO", "ERCO", "PJM"):
        r = en.ba_fuel_emissions(ba)
        assert all(r[f][k] == 0.0 for f in BURN_NOTHING for k in en.EMISSION_SPECIES), ba
        assert r["coal"]["co2"] > r["gas"]["co2"] > 0, ba
    assert en.ba_fuel_emissions("XXXX") is None


def test_every_eia930_ba_with_water_has_rates():
    with open(en.BA_FUEL_TABLE, encoding="utf-8") as f:
        water = {r["ba"] for r in csv.DictReader(f)} - {"State-Fuel Level Increment"}
    missing = sorted(b for b in water if en.ba_fuel_emissions(b) is None)
    assert not missing, missing


def test_intensity_is_the_mix_times_the_rates(monkeypatch):
    n = 300
    hours = np.arange(n) + 24 * 365 * 54
    rng = np.random.default_rng(0)
    d = {"hour": hours, "demand": np.full(n, 1000.0), "net_generation": np.full(n, 1000.0), "interchange": np.zeros(n)}
    for f in g.FUELS:
        d[f] = np.full(n, np.nan)
    d["coal"], d["gas"], d["wind"] = 200 + rng.normal(0, 5, n), 500 + rng.normal(0, 5, n), 300 + rng.normal(0, 5, n)
    monkeypatch.setattr(g, "hourly", lambda ba, raw=False: d)
    rates = en.ba_fuel_emissions("MISO")
    x = g.emission_intensity("MISO")
    ok = np.isfinite(x["co2"])
    assert ok.sum() > 0.9 * n
    want = (d["coal"] * rates["coal"]["nox"] + d["gas"] * rates["gas"]["nox"]) / (d["coal"] + d["gas"] + d["wind"])
    np.testing.assert_allclose(x["nox"][ok], want[ok], rtol=1e-12)


def _synthetic(n=24 * 400, seed=3):
    rng = np.random.default_rng(seed)
    hours = np.arange(n) + 24 * 365 * 54
    temp = 10 + 12 * np.sin(np.arange(n) / 24 / 365 * 2 * np.pi) + rng.normal(0, 3, n)
    gen = 5000 + 800 * np.sin(np.arange(n) / 24 * 2 * np.pi) + rng.normal(0, 200, n)
    share = np.clip(0.3 + 0.0001 * (gen - 5000), 0, 1)                   # gas follows load
    inten = {k: share * r_gas + (1 - share) * r_base for k, r_gas, r_base in
             (("co2", 900, 300), ("nox", 0.4, 0.1), ("so2", 0.02, 0.2), ("ch4", 0.02, 0.01), ("n2o", 0.002, 0.001))}
    return hours, inten, gen, temp


def test_fit_gives_back_the_fit_hours_and_saves():
    hours, inten, gen, temp = _synthetic()
    t = grid.fit_emissions("X", hours, inten, gen, temp)
    month, hod, _ = grid.calendar(hours)
    e = grid.plant_emissions(t, gen, month, hod, temp)
    for k in grid.SPECIES:
        assert e[k].sum() == pytest.approx(np.sum(inten[k] * gen) * grid.LB_KG, rel=1e-9), k
    # gas follows load at 0.0001 a MW: the marginal CO2 is the slope of (share x 900 + (1 - share) x 300) x gen on gen
    assert np.nanmean(t.marginal["co2"]) == pytest.approx(600 * 0.0001 * 2 * 5000 + 600 * (0.3 - 0.5) + 300, rel=0.05)
    path = os.path.join(os.environ.get("TMPDIR", "/tmp"), "grid_emissions_test.npz")
    t.save(path)
    u = grid.EmissionTable.load(path)
    os.remove(path)
    assert u.ba == "X" and u.years == t.years
    for k in grid.SPECIES:
        np.testing.assert_array_equal(u.average[k], t.average[k])
        np.testing.assert_array_equal(u.marginal[k], t.marginal[k])


def test_bmi_is_the_electricity_times_the_rate():
    hours, inten, gen, temp = _synthetic()
    t = grid.fit_emissions("X", hours, inten, gen, temp)
    m = GridEmissionsBmi()
    m.initialize({"table": t, "start": "2024-07-01T00", "end_time": 3 * 3600})
    assert m.get_var_units("power_plant_nitrogen~oxides__emission_rate") == "kg s-1"
    for step, (mw, tc) in enumerate([(100.0, 30.0), (250.0, 18.0), (0.0, 25.0)]):
        m.set_value("water_user__electric_power", np.array([mw]))
        m.set_value("atmosphere_bottom_air__temperature", np.array([tc]))
        m.update()
        hod = step % 24
        want = grid.plant_emissions(t, np.array([mw]), np.array([6]), np.array([hod]), np.array([tc]))
        for k in grid.SPECIES:
            got = m.get_value(f"power_plant_{NAMES[k]}__emission_rate", np.zeros(1))[0]
            assert got == pytest.approx(want[k][0] / 3600.0, rel=1e-12, abs=0.0)
            got = m.get_value(f"power_plant_{NAMES[k]}__marginal_emission_rate", np.zeros(1))[0]
            assert got == pytest.approx(want[f"marginal_{k}"][0] / 3600.0, rel=1e-12, abs=0.0)


@pytest.mark.parametrize("cfg", [{"start": "2024-01-01T00"}, {"table": None}])
def test_bmi_needs_a_table_and_a_start(cfg):
    hours, inten, gen, temp = _synthetic()
    if "table" in cfg:
        cfg = {"table": grid.fit_emissions("X", hours, inten, gen, temp)}
    with pytest.raises(ValueError):
        GridEmissionsBmi().initialize(cfg)


@pytest.fixture(scope="module")
def cache():
    if not os.path.exists(os.path.join(g.RAW, "ba", "MISO.npz")):
        pytest.skip("needs the EIA-930 cache (waterledger_data.grid930.build())")


# The rates add back to eGRID's totals by construction, so a gap is the mix: within 6% where EIA-930 and eGRID class the BA's
# generation alike (docs/methods/power_air/compare_egrid_2023.csv has every BA, with DUK, NYIS, BPAT and CISO's larger gaps).
@pytest.mark.parametrize("ba,co2,nox", [("ERCO", 734, 0.446), ("PJM", 716, 0.266), ("MISO", 982, 0.626), ("TVA", 641, 0.228),
                                        ("ISNE", 541, 0.290), ("SWPP", 872, 0.656)])
def test_2023_gives_back_egrids_ba_rate(cache, ba, co2, nox):
    x = g.emission_intensity(ba)
    year = x["hour"].astype("datetime64[h]").astype("datetime64[Y]").astype(int) + 1970
    ok = np.isfinite(x["co2"]) & (year == 2023)
    gen = x["generation"][ok]
    assert np.sum(x["co2"][ok] * gen) / gen.sum() / co2 == pytest.approx(1.0, abs=0.06)
    assert np.sum(x["nox"][ok] * gen) / gen.sum() / nox == pytest.approx(1.0, abs=0.08)
