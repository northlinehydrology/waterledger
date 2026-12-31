"""Power supply scenarios at a place (design 0014, step 6): est.supply. Offline with the place's weather and grid stood in for; the live test
runs Gaines on its own ERA5 cell."""
from types import SimpleNamespace

import numpy as np
import pytest

from golden import weather
from waterledger import supply
from waterledger.facility import DataCenter
from waterledger.national import era5 as E
from waterledger_models.supply import scenario as S

TIMES, T, RH = weather()
_h = np.arange(len(TIMES))
_sun = np.clip(np.sin(2 * np.pi * (_h % 24 - 6) / 24), 0, None)
WX = (np.array(TIMES, dtype="datetime64[h]") + np.timedelta64(5, "h"), 900 * _sun, 650 * _sun, 4 + 3 * np.sin(_h / 15.0), 2 + np.cos(_h / 9.0))


@pytest.fixture
def stand_ins(monkeypatch):
    monkeypatch.setattr(supply, "place_weather", lambda place: ("42.75_-85.50", TIMES, list(T), list(RH), WX, {"applied": False}))
    monkeypatch.setattr(E, "grid_factors", lambda cid, times, temps, bas: {b: {k: np.full(len(times), v) for k, v in
                        {"consumed": 300.0, "withdrawn": 12000.0, "marginal_consumed": 280.0, "marginal_withdrawn": 11000.0}.items()} for b in bas})
    monkeypatch.setattr(E, "grid_emission_factors", lambda cid, times, temps, bas: {b: {k: np.full(len(times), v) for k, v in RATES.items()} for b in bas})


# lb/MWh, constant over the hours, so each scenario's grid air is its grid MWh x the rate [stand-ins near PJM's 2023 averages]
RATES = {"co2": 716.0, "nox": 0.27, "so2": 0.4, "ch4": 0.06, "n2o": 0.009,
         "marginal_co2": 1000.0, "marginal_nox": 0.39, "marginal_so2": 0.46, "marginal_ch4": 0.07, "marginal_n2o": 0.01}


def _est(cooling="hybrid", ba="MISO"):
    climate = SimpleNamespace(rain_in=34.0, design_storms_in={"10": 3.6})
    place = SimpleNamespace(lat=42.85, lon=-85.6, state="MI", context=lambda: SimpleNamespace(climate=climate))
    site = SimpleNamespace(place=place, facility=DataCenter(it_mw=100, cooling=cooling), land_before="farm")
    return SimpleNamespace(site=site, grid_water=SimpleNamespace(balancing_authority=ba))


def test_est_supply_bands_at_the_sites_size(stand_ins):
    out = supply.estimate_supply(_est(), {"a": S.Scenario(), "b": S.Scenario(residual="none", gas=S.Gas("engine", "dry", unit_mw=20.0)),
                                          "c": S.Scenario(pv_share=1.0)}, n=6, storm_years=10)
    a, b, c = out["a"], out["b"], out["c"]
    assert a.share_grid.p50 == 1.0 and a.grid_water.balancing_authority == "MISO" and a.grid_water.consumed.p50 > 0
    assert b.share_gas.p50 > 0.99 and b.grid_water is None and b.gas["units"] >= 2 and b.local_consumed.p90 == 0.0
    assert 0 < c.share_pv.p50 < 1 and c.pv_mw > 100 and c.land["pv"]["fenced_acres"] > 0 and "storm_mg" in c.land["pv"]
    assert a.grid_water.consumed.p50 > c.grid_water.consumed.p50          # PV takes part of the grid's share
    for s in out.values():
        total = s.share_pv.p50 + s.share_wind.p50 + s.share_gas.p50 + s.share_grid.p50     # medians of separate shares, less any unserved load
        assert 0.99 < total <= 1.0 + 1e-9
        s.model_dump_json()


def test_lake_source_and_other_types_say_why(stand_ins):
    with pytest.raises(ValueError, match="Lake-source"):
        supply.estimate_supply(_est("lake"), {"a": S.Scenario()}, n=4)


@pytest.mark.live
def test_gaines_on_its_own_cell():
    """Gaines Charter Township, 300 MW hybrid: the grid-only scenario's grid water is the estimate's own, within the draws' sampling."""
    import waterledger as wl
    site = wl.Site(place=wl.place("Gaines charter township, MI"), facility=wl.DataCenter(it_mw=300, cooling="hybrid"))
    est = site.estimate(supply={"a": S.Scenario(), "c2": S.Scenario(pv_share=0.6, wind_share=0.6)}, supply_draws=100)
    assert est.supply["a"].grid_water.consumed.p50 == pytest.approx(est.grid_water.consumed.p50, rel=0.05)
    assert est.supply["c2"].share_grid.p50 < 0.5


def test_gas_water_closes_draw_by_draw(stand_ins):
    """The gas plant's withdrawn, consumed and returned water come from one set of draws: each percentile is one draw's (or the same pair's
    interpolation), so withdrawn = consumed + returned at p10, p50 and p90, not only on average across separate medians."""
    out = supply.estimate_supply(_est(), {"g": S.Scenario(gas=S.Gas("cc", "towers", unit_mw=50.0, firm_mw=60.0))}, n=12)
    g = out["g"]
    for q in ("p10", "p50", "p90"):
        back = sum(getattr(r, q) for r in g.gas_returned.values() if r is not None)
        assert getattr(g.gas_withdrawn["avg"], q) == pytest.approx(getattr(g.gas_consumed["avg"], q) + back, rel=1e-9), q


def test_gas_fuel_closes_on_electricity_and_heat(stand_ins):
    """est.supply returns the gas plant's fuel (MW HHV), and fuel = net electricity + heat rejected at p10, p50 and p90 (from the same draws),
    with the heat rate in a combined cycle's range."""
    out = supply.estimate_supply(_est(), {"g": S.Scenario(gas=S.Gas("cc", "towers", unit_mw=50.0, firm_mw=60.0))}, n=12)
    g = out["g"]
    for q in ("p10", "p50", "p90"):
        fuel, served, heat = (getattr(r, q) for r in (g.gas_fuel_mw, g.gas_served_mw, g.gas_heat_rejected_mw))
        assert fuel == pytest.approx(served + heat, rel=1e-9), q
        assert 6000 < fuel / served * 3412.14 < 9000, q        # Btu/kWh (HHV), a combined cycle's heat rate
    assert out["g"].gas_fuel_mw.p10 <= out["g"].gas_fuel_mw.p50 <= out["g"].gas_fuel_mw.p90
    assert supply.estimate_supply(_est(), {"a": S.Scenario()}, n=4)["a"].gas_fuel_mw is None


def test_gas_air_at_the_stacks(stand_ins):
    """est.supply returns the gas plant's own air, metric tons a year: a simple cycle off the grid burns the campus's whole load at a simple
    cycle's heat rate, its CO2 is the fuel's carbon (53.06 kg/MMBtu as CO2, less what CO, VOC and methane carry), and its NOx is the dry
    low-NOx factor less selective catalytic reduction's 90%, the default on a new turbine. No gas plant, no gas air."""
    from waterledger_models import air
    out = supply.estimate_supply(_est(), {"g": S.Scenario(residual="none", gas=S.Gas("ct", "none", unit_mw=50.0))}, n=12)
    g = out["g"]
    mmbtu = lambda q: getattr(g.gas_fuel_mw, q) * 3.412142 * 8766.0
    for q in ("p10", "p50", "p90"):
        assert 9000 < getattr(g.gas_fuel_mw, q) / getattr(g.gas_served_mw, q) * 3412.14 < 13000, q      # Btu/kWh (HHV), a simple cycle's
        assert getattr(g.gas_air_t["co2"], q) == pytest.approx(mmbtu(q) * 53.06 / 1000.0, rel=0.01), q
        assert getattr(g.gas_air_t["nox"], q) == pytest.approx(mmbtu(q) * 0.099 * 0.1 * 0.45359237 / 1000.0, rel=1e-6), q
    assert set(g.gas_air_t) == set(air.SPECIES)
    assert g.grid_air is None or g.grid_air.annual_t.co2.p50 == 0.0
    assert supply.estimate_supply(_est(), {"a": S.Scenario()}, n=4)["a"].gas_air_t is None


def test_grid_water_missing_is_said(monkeypatch):
    """A BA grid_factors can't fit is named in a warning, and est.supply's grid residual says it has no grid water rather than showing none."""
    from waterledger_data import grid930
    def missing(ba):
        raise FileNotFoundError(f"no EIA-930 file for {ba!r}")
    monkeypatch.setattr(grid930, "intensity", missing)
    monkeypatch.setattr(grid930, "emission_intensity", missing)   # grid air reads the same hours: missing there too, never fetched
    with pytest.warns(UserWarning, match="no hourly grid water for PJM"):
        assert E.grid_factors_offset(TIMES, T, ["PJM"], 5) == {}
    monkeypatch.setattr(supply, "place_weather", lambda place: ("38.50_-78.00", TIMES, list(T), list(RH), WX, {"applied": False}))
    with pytest.warns(UserWarning):
        out = supply.estimate_supply(_est(ba="PJM"), {"a": S.Scenario()}, n=4)
    assert out["a"].grid_water is None and "No hourly grid water: PJM" in out["a"].notes[0]


@pytest.mark.live
def test_pjm_grid_factors_at_culpeper():
    """Copper Ridge's cell (Town of Culpeper, VA; lat 38.465, lon -77.988): PJM's hourly grid factors fit on the cell's own weather."""
    from waterledger_data import era5
    c = era5.cell(38.465, -77.988)
    era5.fetch([c["id"]])                                                   # a fresh cache (GitHub's nightly) doesn't have it
    stations = E.anchors({c["id"]: {"cell": {k: c[k] for k in ("id", "lat", "lon", "land")}}})
    times, t, _, _ = E.weather(c["id"], stations)
    f = E.grid_factors(c["id"], times, t, ["PJM"])["PJM"]
    assert len(f["consumed"]) == len(times) and np.isfinite(f["consumed"]).all() and 100 < float(np.mean(f["consumed"])) < 1000
    a = E.grid_emission_factors(c["id"], times, t, ["PJM"])["PJM"]          # its air, on the same hours (design 0029, round 6)
    assert np.isfinite(a["co2"]).all() and 500 < float(np.mean(a["co2"])) < 1000 and float(np.mean(a["marginal_nox"])) > 0


def test_grid_air_follows_the_grid_share(stand_ins):
    """Design 0029, round 6: each scenario's grid air is its residual grid MWh x the rate, hour by hour. All grid: the campus's whole electricity.
    Gas covering every hour with the grid as residual: zero, exactly, as is a scenario whose residual isn't the grid. A firm gas plant at about
    half the load: between the two, in proportion to the grid's share."""
    from waterledger_models.grid import LB_KG
    full = S.Gas("cc", "towers", unit_mw=50.0, units=10, firm_mw=1000.0, outages=False)
    half = S.Gas("cc", "towers", unit_mw=50.0, units=3, firm_mw=60.0, outages=False)
    out = supply.estimate_supply(_est(), {"grid": S.Scenario(), "gas_firm": S.Scenario(gas=full), "half": S.Scenario(gas=half),
                                          "island": S.Scenario(residual="none", gas=full)}, n=8)
    g, z, h, i = (out[k] for k in ("grid", "gas_firm", "half", "island"))
    assert g.grid_air.balancing_authority == "MISO"
    for k in ("co2", "nox", "so2", "ch4", "n2o"):
        a = getattr(g.grid_air.annual_t, k).p50
        assert a > 0 and getattr(g.grid_air.marginal_annual_t, k).p50 / a == pytest.approx(RATES[f"marginal_{k}"] / RATES[k], rel=1e-9)
        for s in (z, i):
            assert s.share_grid.p90 == 0.0
            assert all(getattr(getattr(s.grid_air, f), k).p90 == 0.0 for f in ("annual_t", "peak_day_kg", "marginal_annual_t", "marginal_peak_day_kg"))
        assert 0 < getattr(h.grid_air.annual_t, k).p50 < a
        assert getattr(h.grid_air.annual_t, k).p50 / a == pytest.approx(h.share_grid.p50, rel=0.05)
    # both close on the same grid MWh, draw by draw: water at 300 gal/MWh (MGD) and air at the rate (t/yr), so one gives the other
    for q in ("p10", "p50", "p90"):
        mwh_a_day = getattr(g.grid_water.consumed, q) * 1e6 / 300.0
        assert getattr(g.grid_air.annual_t.co2, q) == pytest.approx(mwh_a_day * RATES["co2"] * LB_KG * 365.25 / 1000, rel=1e-9), q
        mwh_peak = getattr(g.grid_water.consumed_peak_day, q) * 1e6 / 300.0
        assert getattr(g.grid_air.peak_day_kg.nox, q) == pytest.approx(mwh_peak * RATES["nox"] * LB_KG, rel=1e-9), q
    g.model_dump_json()
