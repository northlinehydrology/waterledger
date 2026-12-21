"""Power supply plans in dated phases (design 0030, part D): the hourly balance in every phase, phases tiling the horizon, totals equal to the
phases' annual results times their years, a one-phase plan equal to est.supply to the bit, and a bridge's plant kept as built after the
connection. Offline, with the place's weather and grid stood in for as in tests/test_place_supply.py."""
import datetime as dt
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from golden import weather
from waterledger import supply
from waterledger.facility import DataCenter
from waterledger.national import era5 as E
from waterledger.supply_phases import _add, _scale, estimate_phased_supply
from waterledger_models.datacenter import cooling
from waterledger_models.supply import phases as P
from waterledger_models.supply import scenario as S

TIMES, T, RH = weather()
_h = np.arange(len(TIMES))
_sun = np.clip(np.sin(2 * np.pi * (_h % 24 - 6) / 24), 0, None)
WX = (np.array(TIMES, dtype="datetime64[h]") + np.timedelta64(5, "h"), 900 * _sun, 650 * _sun, 4 + 3 * np.sin(_h / 15.0), 2 + np.cos(_h / 9.0))
N = 6
RATES = {s: v for k, v in {"co2": 900.0, "nox": 0.5, "so2": 0.3, "ch4": 0.06, "n2o": 0.01}.items() for s in (k, "marginal_" + k)}   # lb/MWh, stand-ins as in tests/test_place_supply.py


@pytest.fixture
def stand_ins(monkeypatch):
    monkeypatch.setattr(supply, "place_weather", lambda place: ("42.75_-85.50", TIMES, list(T), list(RH), WX, {"applied": False}))
    monkeypatch.setattr(E, "grid_factors", lambda cid, times, temps, bas: {b: {k: np.full(len(times), v) for k, v in
                        {"consumed": 300.0, "withdrawn": 12000.0, "marginal_consumed": 280.0, "marginal_withdrawn": 11000.0}.items()} for b in bas})
    monkeypatch.setattr(E, "grid_emission_factors", lambda cid, times, temps, bas: {b: {k: np.full(len(times), v) for k, v in RATES.items()} for b in bas})


def _est(cooling_design="hybrid", it_mw=100):
    climate = SimpleNamespace(rain_in=34.0, design_storms_in={"10": 3.6})
    place = SimpleNamespace(lat=42.85, lon=-85.6, state="MI", context=lambda: SimpleNamespace(climate=climate))
    site = SimpleNamespace(place=place, facility=DataCenter(it_mw=it_mw, cooling=cooling_design), land_before="farm")
    return SimpleNamespace(site=site, grid_water=SimpleNamespace(balancing_authority="MISO"))


def test_load_schedule_reads_basin_ledgers_format():
    """Basin Ledger's phased-user format: mw sets the campus's size (kept by later phases), multiplier scales one phase, off before the first."""
    steps = P.load_schedule([{"from": "2027-01-01", "mw": 60}, {"from": "2030-01-01", "mw": 300}, {"from": "2031-01-01", "multiplier": 0.5}],
                            it_mw=300)
    assert [(s.start.isoformat(), s.multiplier) for s in steps] == [("2027-01-01", 0.2), ("2030-01-01", 1.0), ("2031-01-01", 0.5)]
    assert P._at(steps, dt.date(2026, 12, 31)) == 0.0
    with pytest.raises(ValueError, match="config"):
        P.load_schedule([{"from": "2027-01-01", "config": {"design": "hybrid"}}])
    with pytest.raises(ValueError, match="increase"):
        P.load_schedule([{"from": "2027-01-01"}, {"from": "2026-01-01"}])


def test_phases_tile_the_horizon():
    """Segments start at the first phase, end at the horizon's end, meet end to start with no gap or overlap, and their hours sum to the
    horizon's; a load step or phase after the horizon's end is cut off."""
    plan = P.bridge("2027-07-01", "2029-03-15", load=[{"from": "2027-07-01", "multiplier": 0.4}, {"from": "2028-10-01", "multiplier": 1.0},
                                                      {"from": "2060-01-01", "multiplier": 2.0}])
    segs = P.segments(plan)
    assert segs[0].start == plan.start == dt.date(2027, 7, 1) and segs[-1].end == plan.end
    assert all(a.end == b.start for a, b in zip(segs[:-1], segs[1:])) and all(s.days > 0 for s in segs)
    assert sum(s.days * 24 for s in segs) == (plan.end - plan.start).days * 24 == round(20 * 8766)
    assert sum(s.years for s in segs) == pytest.approx(20.0, rel=1e-12)
    assert [(s.phase, s.multiplier) for s in segs] == [(0, 0.4), (0, 1.0), (1, 1.0)]
    years = P.by_year(segs)
    assert years[0][0] == 2027 and years[-1][0] == 2047
    assert sum(y for _, parts in years for _, y in parts) == pytest.approx(20.0, rel=1e-12)


def _model(it_mw=100.0):
    return cooling._CoolingRuns(N, 7, it_mw, cooling.HOUR_BLOCK, cooling.DEFAULT_PLANT, True)


@pytest.mark.parametrize("after", P.AFTER)
def test_the_hourly_balance_closes_in_every_phase(after):
    """gas + grid + unserved = load every hour in each phase of a bridge, at a build-out's load; on standby the plant runs its hours a year
    and only those."""
    plan = P.bridge("2027-01-01", "2029-01-01", after=after, firm_mw=30.0 if after == "firm" else None)
    T_, RH_ = np.asarray(T, float), np.asarray(RH, float)
    sized = S.size(_model(), TIMES, T_, RH_, {f"p{k}": replace(sc, load_multiplier=0.6) for k, (_, sc) in enumerate(plan.phases)},
                   "hybrid", WX, 42.85, -85.6)
    sup = S.Supply(sized, WX, 42.85, -85.6, N)
    sup.setup(TIMES, T_, np.zeros_like(T_) + 10, RH_)
    load = 0.6 * (100.0 + 20 * np.sin(_h / 30.0))
    for name, sc in sized.items():
        d = sup._dispatch(sc, name, load, 0.0 * _sun, 0.0 * _sun, 0)
        gas = d["gas"]["served"] if d["gas"] is not None else 0.0
        np.testing.assert_allclose(load, gas + d["grid"] + d["unserved"], rtol=1e-12)
        assert (d["grid"] >= 0).all() and (d["unserved"] >= -1e-12).all()
    if after == "standby":
        runs = S.standby_hours(len(load), P.STANDBY_HOURS)
        assert runs.sum() == int(len(load) * P.STANDBY_HOURS // 8766)
        d = sup._dispatch(sized["p1"], "p1", load, 0.0 * _sun, 0.0 * _sun, 0)
        assert not d["gas"]["served"][~runs].any() and d["gas"]["served"][runs].sum() > 0


def test_one_phase_is_todays_est_supply_to_the_bit(stand_ins):
    """A one-phase plan at the site's own load gives est.supply's results to the bit, sizing included, and its horizon totals are a year's
    results times 20."""
    sc = S.Scenario(pv_share=0.5, gas=S.Gas("cc", "towers", unit_mw=50.0, firm_mw=40.0))
    today = supply.estimate_supply(_est(), {"d": sc}, n=N)["d"]
    out = estimate_phased_supply(_est(), P.Phased([("2027-01-01", sc)]), n=N)
    assert len(out.segments) == 1 and out.segments[0].scenario.model_dump() == today.model_dump()
    a = out.segments[0].annual
    assert a["grid_consumed_mg"].p50 == today.grid_water.consumed.p50 * 365.25
    assert a["gas_fuel_mmbtu"].p90 == today.gas_fuel_mw.p90 * (8766 * 3.412142)
    for k, r in out.totals.items():
        assert r == _scale(a[k], out.segments[0].years), k
    assert out.segments[0].years == 20.0


def test_totals_are_the_phases_years_exactly(stand_ins):
    """Horizon totals = Σ segment annual x years exactly, part years pro rata: a bridge from mid-2027 to March 2029 on a campus built out in
    two steps. The by-year rows sum to the totals, and each phase's totals to its segments'."""
    plan = P.bridge("2027-07-01", "2029-03-15", after="standby", load=[{"from": "2027-07-01", "mw": 40}, {"from": "2028-10-01", "mw": 100}])
    out = estimate_phased_supply(_est(), plan, n=N)
    assert [s.load_multiplier for s in out.segments] == [0.4, 1.0, 1.0]
    for k, r in out.totals.items():
        want = _scale(out.segments[0].annual[k], out.segments[0].years)
        for s in out.segments[1:]:
            want = _add(want, _scale(s.annual[k], s.years))
        assert r == want, k
        for q in ("p10", "p50", "p90"):
            assert sum(getattr(y.values[k], q) for y in out.by_year) == pytest.approx(getattr(r, q), rel=1e-12, abs=1e-12), k
            assert sum(getattr(p.totals[k], q) for p in out.phases) == pytest.approx(getattr(r, q), rel=1e-12, abs=1e-12), k
    first = out.by_year[0]
    assert first.year == 2027 and first.years == pytest.approx(184 / 365.25)                 # July 1 to December 31
    assert first.values["gas_fuel_mmbtu"].p50 == pytest.approx(out.segments[0].annual["gas_fuel_mmbtu"].p50 * 184 / 365.25)
    y2029 = next(y for y in out.by_year if y.year == 2029)
    assert y2029.phases == ["bridge", "grid_standby"]
    assert out.units["gas_nox_t"] == "metric tons" and out.totals["gas_nox_t"].p50 > 0
    out.model_dump_json()


def test_a_bridge_keeps_its_plant_and_is_judged_on_its_years(stand_ins):
    """The engines on standby after the connection are the bridge's own (same units); on standby they burn a small share of the bridge's fuel;
    removed, they burn none and the grid serves the whole load. The plan's totals sit between all-gas and all-grid for 20 years."""
    est = _est()
    standby = estimate_phased_supply(est, P.bridge("2027-01-01", "2030-01-01", after="standby"), n=N)
    removed = estimate_phased_supply(est, P.bridge("2027-01-01", "2030-01-01", after="removed"), n=N)
    b, s = standby.phases
    assert b.plan["gas"]["units"] == s.plan["gas"]["units"] and b.plan["gas"]["technology"] == "engine" and b.plan["gas"]["design"] == "dry"
    assert s.plan["gas"]["standby_hours"] == P.STANDBY_HOURS
    fuel_b, fuel_s = (seg.annual["gas_fuel_mmbtu"].p50 for seg in standby.segments)
    assert 0 < fuel_s < 0.05 * fuel_b
    assert removed.segments[1].annual["gas_fuel_mmbtu"].p50 == 0.0 and removed.segments[1].scenario.share_grid.p50 == 1.0
    assert removed.segments[0].scenario.model_dump() == standby.segments[0].scenario.model_dump()      # the same draws for the same phase
    all_gas = estimate_phased_supply(est, P.Phased([("2027-01-01", S.Scenario(residual="none", gas=S.Gas("engine", "dry", unit_mw=20.0)))]), n=N)
    all_grid = estimate_phased_supply(est, P.Phased([("2027-01-01", S.Scenario())]), n=N)
    for k in ("gas_fuel_mmbtu", "grid_consumed_mg"):
        lo, hi = sorted((all_gas.totals[k].p50, all_grid.totals[k].p50))
        assert lo < removed.totals[k].p50 < hi, k


def test_a_campus_off_before_its_first_load_phase(stand_ins):
    """Before the build-out's first date the campus is off: its segment carries zeros and no scenario."""
    out = estimate_phased_supply(_est(), P.Phased([("2027-01-01", S.Scenario())], load=[{"from": "2028-01-01", "multiplier": 1.0}],
                                                  horizon_years=3), n=N)
    off, on = out.segments
    assert off.scenario is None and off.load_multiplier == 0.0 and all(r.p90 == 0.0 for r in off.annual.values())
    assert on.scenario is not None and out.totals["grid_consumed_mg"].p50 == pytest.approx(on.annual["grid_consumed_mg"].p50 * on.years)
