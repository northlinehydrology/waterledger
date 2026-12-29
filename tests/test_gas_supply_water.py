"""Gas production water for a user's electricity, on the grid and on site (design 0014, decision 11 as revised Dec 28, 2026): the gas burned at the
grid's plants closes hour by hour on the user's own electricity, the cell runs carry it beside the grid water without moving any other number, one
factor turns gas into water for the grid and for a campus's own gas plant, no gas gives no water, and the water is never in the site's or the power
plants' water. The checks against the EIA-930 cache are skipped without it."""
import json
import os

import numpy as np
import pytest

from waterledger import scenario as sc
from waterledger.estimate import (GAL_PER_M3, GasSupplyWater, GridGasSupplyWater, Range, gas_supply_water, grid_gas_supply_water)
from waterledger.national import era5 as E
from waterledger_data import energy
from waterledger_data import grid930 as g
from waterledger_models import grid as G
from waterledger_models.datacenter import cooling
from waterledger_models.gas import upstream
from waterledger_models.grid.bmi import MMBTU_PER_MWH, GridGasSupplyBmi

HERE = os.path.dirname(__file__)
_W = json.load(open(os.path.join(HERE, "data", "west_michigan_2023_2024.json"), encoding="utf-8"))
TDB = np.array(_W["temperature_2m"], dtype=float)
RH = np.array(_W["relative_humidity_2m"], dtype=float)
TIMES = [str(t)[:13].replace(" ", "T") + ":00" for t in np.datetime64(_W["start"][:13]) + np.arange(len(TDB)).astype("timedelta64[h]")]
GAS = 3.2            # MMBtu of gas per MWh of the BA's generation [a stand-in near ERCOT's: 44% gas at 7.4 MMBtu/MWh]


def _synthetic(n=24 * 400, seed=3):
    rng = np.random.default_rng(seed)
    hours = np.arange(n) + 24 * 365 * 54
    temp = 10 + 12 * np.sin(np.arange(n) / 24 / 365 * 2 * np.pi) + rng.normal(0, 3, n)
    gen = 5000 + 800 * np.sin(np.arange(n) / 24 * 2 * np.pi) + rng.normal(0, 200, n)
    share = np.clip(0.3 + 0.0001 * (gen - 5000), 0, 1)
    return hours, {"gas": share * 7.4}, gen, temp


def test_the_heat_rate_closes_on_the_grids_own_carbon():
    """A BA's gas heat rate is eGRID's gas CO2 rate over Table C-1's 53.06 kg CO2 per MMBtu: burning it gives back the rate the grid's air uses."""
    for ba in ("ERCO", "MISO", "PJM", "US"):
        hr = energy.ba_gas_heat_rate(ba)
        assert hr * 53.06 * 2.2046226218 == pytest.approx(energy.ba_fuel_emissions(ba)["gas"]["co2"], rel=1e-12), ba
        assert 6.0 < hr < 10.5, ba                                  # a gas fleet's heat rate, MMBtu/MWh (HHV)
    assert energy.ba_gas_heat_rate("NOT-A-BA") is None
    us = energy.ba_gas_heat_rate("US")
    for ba in ("HST", "YAD", "SCL"):                                # eGRID's negative, zero and implausible gas rates take the U.S. rate
        assert energy.ba_gas_heat_rate(ba) == us, ba


def test_gas_fuel_is_the_hours_gas_generation_times_the_heat_rate(monkeypatch):
    """gas_fuel_intensity x the BA's generation / the heat rate gives back EIA-930's gas generation in every kept hour, and an hour with no gas is
    zero gas, not missing."""
    n = 24 * 30
    hours = np.arange(np.datetime64("2023-06-01T00"), np.datetime64("2023-06-01T00") + np.timedelta64(n, "h"))
    rng = np.random.default_rng(2)
    d = {"hour": hours, **{f: np.zeros(n) for f in g.FUELS}}
    d["gas"] = rng.uniform(0, 3000, n)
    d["gas"][:24] = 0.0
    d["wind"] = rng.uniform(500, 2000, n)
    d["coal"] = rng.uniform(1000, 1500, n)
    monkeypatch.setattr(g, "hourly", lambda ba, raw=False: d)
    out = g.gas_fuel_intensity("X", heat_rate=7.5)
    ok = np.isfinite(out["gas"])
    assert ok.sum() > n * 0.9
    assert np.allclose(out["gas"][ok] * out["generation"][ok] / 7.5, d["gas"][ok], rtol=1e-12)
    assert np.all(out["gas"][:24][ok[:24]] == 0.0)


def test_run_fuel_is_each_hours_mwh_times_its_rate():
    """RunFuel: a year's MMBtu is the sum over hours of MWh x MMBtu/MWh, per day x 365.25, and the peak day is the 1-in-10-year highest day at the
    peak load."""
    rng = np.random.default_rng(5)
    ndays = 3 * 365
    day_index = np.repeat(np.arange(ndays), 24)
    mw, mw_peak = rng.uniform(50, 150, 24 * ndays), rng.uniform(80, 200, 24 * ndays)
    rate = {"gas": rng.uniform(1.0, 5.0, 24 * ndays), "marginal_gas": rng.uniform(2.0, 7.0, 24 * ndays)}
    r = G.RunFuel({"ERCO": rate}, day_index, ndays, [0, 365, 730]).stats(mw, mw_peak)
    for k, v in rate.items():
        assert r[f"grid_ERCO_fuel_{k}_annual_mmbtu"] == pytest.approx((mw * v).sum() / ndays * 365.25, rel=1e-12), k
        day = (mw_peak * v).reshape(ndays, 24).sum(axis=1)
        assert r[f"grid_ERCO_fuel_{k}_peak_1in10_mmbtu"] == pytest.approx(np.quantile([day[a:a + 365].max() for a in (0, 365, 730)], 0.9),
                                                                        rel=1e-12), k


def test_run_fuel_matches_the_bmi_stepped_hour_by_hour():
    """The estimate's gas (RunFuel on fuel_lookup's rates, then gas_supply_water) and GridGasSupplyBmi stepped through the same hours give the same
    MMBtu and the same water: one calculation, two ways to run it."""
    hours, inten, gen, temp = _synthetic()
    t = G.fit_fuel("X", hours, inten, gen, temp)
    n = 24 * 30
    utc = np.datetime64("2024-07-01T00", "h") + np.arange(n)
    month, hod, _ = G.calendar(utc)
    tc = 20 + 8 * np.sin(np.arange(n) / 24 * 2 * np.pi)
    mw = 100 + 30 * np.cos(np.arange(n) / 24 * 2 * np.pi)
    r = G.RunFuel({"X": G.fuel_lookup(t, month, hod, tc)}, np.repeat(np.arange(30), 24), 30, [0]).stats(mw, mw)
    m = GridGasSupplyBmi()
    m.initialize({"table": t, "start": "2024-07-01T00", "end_time": n * 3600, "gas_supply": "permian"})
    fuel = {"": 0.0, "marginal_": 0.0}
    water = {"": 0.0, "marginal_": 0.0}
    for i in range(n):
        m.set_value("water_user__electric_power", np.array([mw[i]]))
        m.set_value("atmosphere_bottom_air__temperature", np.array([tc[i]]))
        m.update()
        for pre in fuel:
            fuel[pre] += m.get_value(f"power_plant__{pre}fuel_power", np.zeros(1))[0] * MMBTU_PER_MWH           # MW for an hour -> MMBtu
            water[pre] += m.get_value(f"gas_supply_water__{pre}consumption_volume_flux", np.zeros(1))[0] * 3600.0
    for pre, kind in (("", "gas"), ("marginal_", "marginal_gas")):
        annual = r[f"grid_X_fuel_{kind}_annual_mmbtu"]
        assert annual == pytest.approx(fuel[pre] / 30 * 365.25, rel=1e-9), kind
        w = gas_supply_water(Range(p10=annual, p50=annual, p90=annual), "permian")
        assert w.consumed_annual_mg.p50 == pytest.approx(water[pre] / 30 * 365.25 * GAL_PER_M3 / 1e6, rel=1e-9), kind


def test_grid_and_on_site_gas_take_the_same_factor():
    """An MMBtu of gas carries the same water whether a campus's own plant burns it (GasPlantBmi, est.supply) or the grid's plants do: the factor is
    gas.upstream's, at the same basin and case, and the cases bracket the central."""
    for supply in ("us", "permian", "haynesville", {"permian": 0.6, "haynesville": 0.4}):
        k = upstream.factors(supply, "central")["water_m3_per_mmbtu"]
        w = gas_supply_water(Range(p10=1e6, p50=2e6, p90=3e6), supply)
        assert w.consumed_annual_mg.p50 == pytest.approx(2e6 * k * GAL_PER_M3 / 1e6, rel=1e-12)
        assert w.consumed.p50 == pytest.approx(w.consumed_annual_mg.p50 / 365.25, rel=1e-12)
        assert w.low_case_annual_mg.p50 <= w.consumed_annual_mg.p50 <= w.high_case_annual_mg.p50
        assert upstream.supply_water(1.0, supply) == pytest.approx(k, rel=1e-15)


def test_direction_and_size():
    """The size expected before building (Dec 28, 2026): at a combined cycle's 7,500 Btu/kWh the U.S. supply's central water is about 32 gal/MWh of gas
    generation, Permian's about 48 and Haynesville's about 20; per MWh of ERCOT's whole mix (gas ~44%) about 14."""
    gal_per_mmbtu = lambda s: upstream.factors(s, "central")["water_m3_per_mmbtu"] * GAL_PER_M3
    assert 7.5 * gal_per_mmbtu("us") == pytest.approx(32, abs=1.5)
    assert 7.5 * gal_per_mmbtu("permian") == pytest.approx(48, abs=1.5)
    assert 7.5 * gal_per_mmbtu("haynesville") == pytest.approx(20, abs=1.5)
    assert 0.44 * energy.ba_gas_heat_rate("ERCO") * gal_per_mmbtu("us") == pytest.approx(14, abs=1.0)


def test_no_gas_gives_no_water():
    """Zero gas burned is zero water, exactly, on site and on the grid; a supply scenario off the grid has a zero GridGasSupplyWater."""
    z = gas_supply_water(Range(p10=0.0, p50=0.0, p90=0.0))
    assert isinstance(z, GasSupplyWater)
    assert all(getattr(getattr(z, f), q) == 0.0 for f in ("consumed", "consumed_annual_mg", "low_case_annual_mg", "high_case_annual_mg")
               for q in ("p10", "p50", "p90"))
    zg = GridGasSupplyWater.zero("ERCO")
    assert zg.average.consumed_annual_mg.p90 == 0.0 and zg.marginal.consumed_annual_mg.p90 == 0.0
    assert gas_supply_water(None) is None and grid_gas_supply_water(None, "ERCO") is None
    fuel = {"X": {"gas": np.zeros(len(TDB)), "marginal_gas": np.zeros(len(TDB))}}
    r = cooling.run_location(TIMES, TDB, RH, n=4, plant="shared", fuel=fuel)
    assert all(r[d][f"grid_X_fuel_{k}_annual_mmbtu"][q] == 0.0 for d in r for k in ("gas", "marginal_gas") for q in ("p10", "p50", "p90", "central"))


def test_cell_runs_close_on_the_campus_electricity_and_move_nothing_else():
    """Constant rates: each draw's MMBtu a year is its average MW x 8,766 h x the rate, and its peak day the peak day's average MW x 24 h x the rate;
    adding the grid's gas leaves every other result, the grid water and air among them, as it was (nothing double counted, no number moved)."""
    air = {"MISO": {"co2": np.full(len(TDB), 982.0)}}
    grid = {"MISO": {"consumed": np.full(len(TDB), 300.0), "withdrawn": np.full(len(TDB), 2000.0)}}
    fuel = {"MISO": {"gas": np.full(len(TDB), GAS), "marginal_gas": np.full(len(TDB), 6.0)}}
    a = cooling.run_location(TIMES, TDB, RH, n=6, plant="shared", grid=grid, air=air)
    b = cooling.run_location(TIMES, TDB, RH, n=6, plant="shared", grid=grid, air=air, fuel=fuel)
    for design, r in b.items():
        assert {k: v for k, v in r.items() if "_fuel_" not in k} == a[design]
        for kind, v in (("gas", GAS), ("marginal_gas", 6.0)):
            for q in ("p10", "p50", "p90", "central"):
                assert r[f"grid_MISO_fuel_{kind}_annual_mmbtu"][q] == pytest.approx(r["power_mw_avg"][q] * v * 24 * 365.25, rel=1e-12)
                assert r[f"grid_MISO_fuel_{kind}_peak_1in10_mmbtu"][q] == pytest.approx(r["power_mw_peak_day_1in10"][q] * v * 24, rel=1e-12)


def test_the_estimate_reads_what_the_run_wrote():
    """scenario.grid_gas_fuel scales the per-100 MW results to the site, as grid water and air; results from before it (no gas), lake-source cooling and
    a BA the run didn't cover give None. The water is the gas times the factor, and it is not in the grid water."""
    fuel = {"MISO": {"gas": np.full(len(TDB), GAS), "marginal_gas": np.full(len(TDB), 5.0)}}
    grid = {"MISO": {k: np.full(len(TDB), v) for k, v in (("consumed", 300.0), ("withdrawn", 2000.0), ("marginal_consumed", 400.0),
                                                           ("marginal_withdrawn", 2500.0))}}
    r = cooling.run_location(TIMES, TDB, RH, n=6, plant="shared", grid=grid, fuel=fuel)
    D = {"regions": {"c": {"per_100mw": r}}}
    got = sc.grid_gas_fuel(D, "c", "hybrid", 300, "MISO")
    est = grid_gas_supply_water(got, "MISO")
    mmbtu = 3 * r["hybrid"]["grid_MISO_fuel_gas_annual_mmbtu"]["p50"]
    assert est.average.fuel_mmbtu_annual.p50 == pytest.approx(mmbtu, rel=1e-12)
    k = upstream.factors("us", "central")["water_m3_per_mmbtu"]
    assert est.average.consumed_annual_mg.p50 == pytest.approx(mmbtu * k * GAL_PER_M3 / 1e6, rel=1e-12)
    assert est.marginal.fuel_mmbtu_annual.p90 == pytest.approx(3 * r["hybrid"]["grid_MISO_fuel_marginal_gas_annual_mmbtu"]["p90"], rel=1e-12)
    w = sc.grid_water(D, "c", "hybrid", 300, "MISO")
    assert w["consumed"]["avg"]["mid"] == pytest.approx(3 * r["hybrid"]["grid_MISO_consumed_avg"]["p50"], rel=1e-12)      # unchanged by the gas
    old = {"regions": {"c": {"per_100mw": {d: {k: v for k, v in x.items() if "_fuel_" not in k} for d, x in r.items()}}}}
    assert sc.grid_gas_fuel(old, "c", "hybrid", 300, "MISO") is None and sc.grid_gas_fuel(D, "c", "lake", 300, "MISO") is None
    assert sc.grid_gas_fuel(D, "c", "hybrid", 300, "PJM") is None


def test_the_cell_record_says_it_has_grid_gas(tmp_path, monkeypatch):
    """A done cell with grid air but no grid gas is one `--add-grid-air` runs again; one with both is not."""
    monkeypatch.setattr(E, "result_path", lambda c: str(tmp_path / f"{c}.json"))
    (tmp_path / "a.json").write_text(json.dumps({"grid": {"air": "0029 round 6"}}))
    (tmp_path / "b.json").write_text(json.dumps({"grid": {"air": "0029 round 6", "fuel": "0014 decision 11"}}))
    (tmp_path / "c.json").write_text(json.dumps({"grid": {}}))
    assert E._short_of_air(["a", "b", "c", "d"]) == ["a", "c"]


def test_a_ba_without_a_heat_rate_is_left_out_and_said(monkeypatch):
    def missing(ba):
        raise KeyError(f"no gas heat rate for {ba!r}")
    monkeypatch.setattr(g, "gas_fuel_intensity", missing)
    with pytest.warns(UserWarning, match="no hourly grid gas for XYZ"):
        assert E.grid_fuel_factors("42.75_-85.50", TIMES, TDB, ["XYZ"]) == {}


@pytest.fixture(scope="module")
def cache():
    if not os.path.exists(os.path.join(g.RAW, "ba", "ERCO.npz")):
        pytest.skip("needs the EIA-930 cache (waterledger_data.grid930.build())")


def _cached_bas():
    folder = os.path.join(g.RAW, "ba")
    return sorted(f[:-4] for f in os.listdir(folder) if f.endswith(".npz") and not f.endswith(".part.npz")) if os.path.isdir(folder) else []


def test_every_ba_with_grid_water_has_grid_gas_on_the_same_hours(cache):
    """Every BA in the EIA-930 cache with hourly grid water and eGRID rates has hourly grid gas, on the same kept hours and hour pairs, never
    negative (an hour of negative net gas generation burns none), and its generation-weighted gas per MWh is under its heat rate (gas is at most all
    of its generation)."""
    for ba in _cached_bas():
        if energy.ba_fuel_water(ba) is None or energy.ba_fuel_emissions(ba) is None:
            continue
        w, f = g.intensity(ba), g.gas_fuel_intensity(ba)
        assert np.array_equal(np.isfinite(w["consumed"]), np.isfinite(f["gas"])), ba
        assert np.array_equal(w["pair_ok"], f["pair_ok"]), ba
        ok = np.isfinite(f["gas"])
        assert np.all(f["gas"][ok] >= 0.0), ba
        mean = np.sum(f["gas"][ok] * f["generation"][ok]) / np.sum(f["generation"][ok])
        assert 0.0 <= mean <= energy.ba_gas_heat_rate(ba) * (1 + 1e-6), ba          # float32 hours: an all-gas BA (DEAA) sits at it


def test_ercot_and_miso_gas_per_mwh(cache):
    """ERCOT's grid burns about 3.2 MMBtu of gas per MWh of its own generation (44% gas at 7.4 MMBtu/MWh) and MISO about 2.6 over 2019-2025."""
    for ba, want in (("ERCO", 3.25), ("MISO", 2.55)):
        f = g.gas_fuel_intensity(ba)
        ok = np.isfinite(f["gas"])
        assert np.sum(f["gas"][ok] * f["generation"][ok]) / np.sum(f["generation"][ok]) == pytest.approx(want, abs=0.15), ba
