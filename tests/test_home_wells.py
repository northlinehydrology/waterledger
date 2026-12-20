"""HomeWellsBmi and users.wells (design 0028, S3, section 4.3): homes on their own wells and septic, each well an array
entry with its own state. Weather and heads are synthetic and set through the inputs, as Basin Ledger's B0 and B7 do."""
import datetime as dt
import math

import numpy as np
import pytest

from waterledger_models.users import frame, outdoor, wells
from waterledger_models.users.homes import WELL_COLUMN, WELL_GROUND, WELL_Q, HomeWellsBmi
from waterledger_models.users.supply_system import drive_day

DAY = 86400.0
START = dt.date(2021, 1, 1)
PUMPS = np.array([90.0, 95.0, 98.0, 100.5, 103.0])
CFG = {"start_date": START.isoformat(), "people": 1000, "households": 400, "latitude": 42.0,
       "wells": {"pump_elevation_m": list(PUMPS), "land_surface_m": [120.0] * 5, "weight": [1, 1, 1, 1, 1], "x": [0, 1, 2, 3, 4],
                 "y": [5, 5, 5, 5, 5]},
       "constituents": {"nitrate": {}, "chloride": {}}}


def day_weather(i):
    t = 10.0 - 14.0 * math.cos(2 * math.pi * (i - 15) / 365.0)
    return outdoor.Day(tmax=t + 6, tmin=t - 6, rh=65.0, pcp=10.0 if i % 5 == 0 else 0.0, srad=15.0, wind=3.0)


def step(m, i, head=None, conc=None):
    drive_day(m, day_weather(i))
    if head is not None:
        m.set_value(frame.WELL_HEAD, np.asarray(head, dtype=float))
    for sp, c in (conc or {}).items():
        m.set_value(frame.INTAKE.format(sp), np.asarray(c, dtype=float))
    m.update()
    return {k: m.get_value_ptr(k).copy() for k in m.get_output_var_names()}


def new(cfg=CFG):
    m = HomeWellsBmi()
    m.initialize(dict(cfg))
    return m


def test_wells_step_short_dry_and_recover():
    pump = np.array([10.0, 10.0, 10.0, 10.0])
    col, short, dry = wells.step([20.0, 12.0, 10.0, np.nan], pump, np.zeros(4, bool), margin=3.0)
    assert list(short) == [False, True, False, False] and list(dry) == [False, False, True, False] and np.isnan(col[3])
    _, _, dry = wells.step([10.5, 10.5, 10.5, 10.5], pump, np.array([True, False, True, False]), recover=1.0)
    assert list(dry) == [True, False, True, False]                       # a dry well waits for the head to recover
    assert wells.standard_of("nitrate") == 10.0 and wells.standard_of("chloride") == 250.0 and wells.standard_of("iron") is None
    with pytest.raises(ValueError):
        wells.read_wells({"pump_depth_m": [10.0]})


def test_a_dry_well_stops_drawing_and_its_septic_stops():
    m = new()
    full = step(m, 100, head=[150.0] * 5)
    assert full[frame.WELLS_DRY][0] == 0 and full[frame.UNMET][0] == 0.0
    m2 = new()
    head = [150.0, 150.0, 150.0, 100.0, 150.0]                           # the fourth well's pump is above the head
    out = step(m2, 100, head=head)
    assert out[frame.WELLS_DRY][0] == 1 and out[WELL_Q][3] == 0.0 and out[WELL_GROUND][3] == 0.0
    assert out[frame.WITHDRAWAL][0] == pytest.approx(0.8 * full[frame.WITHDRAWAL][0], rel=1e-12)
    assert out[frame.UNMET][0] == pytest.approx(0.2 * full[frame.WITHDRAWAL][0], rel=1e-12)
    assert out[frame.RETURN_TO.format("ground")][0] == pytest.approx(0.8 * full[frame.RETURN_TO.format("ground")][0], rel=1e-12)
    assert out[WELL_Q].sum() == pytest.approx(out[frame.WITHDRAWAL][0], rel=1e-12)
    assert out[WELL_GROUND].sum() == pytest.approx(out[frame.RETURN_TO.format("ground")][0], rel=1e-12)
    assert list(out[WELL_COLUMN]) == pytest.approx([60.0, 55.0, 52.0, -0.5, 47.0])


def test_counts_short_dry_over_and_the_summary():
    m = new()
    head = [96.0, 96.0, 96.0, 96.0, 96.0]           # columns 6, 1, -2, -4.5, -7: one short, three dry
    conc = {"nitrate": [0.012, 0.002, 0.020, 0.005, 0.0], "chloride": [0.3, 0.01, 0.01, 0.01, np.nan]}   # kg m-3 = g/L
    for i in range(3):
        out = step(m, i, head=head, conc=conc)
    assert out[frame.WELLS_SHORT][0] == 1 and out[frame.WELLS_DRY][0] == 3 and out[frame.WELLS_OVER][0] == 2
    s = m.well_summary()
    assert list(s["days_dry"]) == [0, 0, 3, 3, 3] and list(s["days_short"]) == [0, 3, 0, 0, 0] and list(s["days_over"]) == [3, 0, 3, 0, 0]
    assert s["min_column_m"][0] == pytest.approx(6.0)
    assert m.get_standards() == {"nitrate": 10.0, "chloride": 250.0}


def test_mass_follows_each_wells_water_and_the_septic_loads():
    m = new()
    out = step(m, 30, head=[150.0] * 5, conc={"nitrate": [0.001, 0.002, 0.003, 0.004, 0.005], "chloride": [0.02] * 5})
    q = out[WELL_Q]
    n_in = float((q * np.array([0.001, 0.002, 0.003, 0.004, 0.005])).sum())
    added = out[frame.ADDED_MASS.format("nitrate")][0]
    assert added == pytest.approx(1000 * 5.0 / 365.25 / DAY)              # 5 kg a person a year (Chesapeake Bay panel)
    tr = out[frame.TRANSFORMED_MASS.format("nitrate")][0]
    assert tr == pytest.approx(0.2 * added)
    res = n_in + added - tr - out[frame.RETURN_MASS.format("nitrate")][0] - out[frame.UNRETURNED_MASS.format("nitrate")][0]
    assert abs(res) < 1e-15


def test_annual_use_a_person_and_the_summer_extra():
    m = new()
    w = np.array([step(m, i, head=[150.0] * 5)[frame.WITHDRAWAL][0] for i in range(365)])
    gpcd = w.mean() * DAY / frame.GAL_M3 / 1000
    assert 58.6 < gpcd < 100                                            # indoor flat, plus lawns, pools and the rest in season
    jan, jul = w[:31].mean(), w[181:212].mean()
    assert jan * DAY == pytest.approx(1000 * 58.6 * frame.GAL_M3, rel=1e-12) and jul > jan


def test_wells_grid_power_and_free_only():
    m = new({**CFG, "power": {"pressure_psi": 50.0, "efficiency": 0.5}})
    assert m.get_var_grid(frame.WELL_HEAD) == 1 and m.get_var_grid(frame.WITHDRAWAL) == 0
    assert m.get_grid_size(1) == 5 and m.get_grid_type(1) == "points" and m.get_grid_rank(1) == 1
    assert list(m.get_grid_x(1, np.zeros(5))) == [0, 1, 2, 3, 4]
    out = step(m, 100, head=[110.0] * 5)
    lift = 10.0 + 50.0 * 6894.757293168 / (1000.0 * 9.80665)
    assert out[frame.POWER][0] == pytest.approx(1000.0 * 9.80665 * out[frame.WITHDRAWAL][0] * lift / 0.5 / 1e6)
    with pytest.raises(ValueError):
        HomeWellsBmi().initialize({**CFG, "mode": "constrained"})
    with pytest.raises(ValueError, match="unknown"):
        HomeWellsBmi().initialize({**CFG, "weather": "x.csv"})


def test_basin_ledger_b7_order_sums_and_restart():
    """B7: the arrays follow the configuration's well list (ids kept), the scalar withdrawal and ground (septic) return
    are exactly the arrays' sums, and a restart from get_state carries every well's state (dry, column, water) to the bit."""
    cfg = {**CFG, "wells": {**CFG["wells"], "id": ["w9", "w3", "w7", "w1", "w5"]}}
    assert new(cfg).well_ids() == ("w9", "w3", "w7", "w1", "w5") and new().well_ids() == ("0", "1", "2", "3", "4")
    with pytest.raises(ValueError):
        new({**CFG, "wells": {**CFG["wells"], "id": ["a", "a", "b", "c", "d"]}})
    m = new(cfg)

    def heads(i):
        return [150.0, 96.0 + 3 * math.sin(i / 4), 99.0 + 2 * math.sin(i / 5), 101.0, 150.0]
    conc = {"nitrate": [0.001, 0.012, 0.003, 0.004, 0.005], "chloride": [0.02, 0.3, 0.02, 0.02, 0.02]}
    for i in range(40):
        out = step(m, 150 + i, head=heads(i), conc=conc)
        assert out[frame.WITHDRAWAL][0] == out[WELL_Q].sum() and out[frame.RETURN_TO.format("ground")][0] == out[WELL_GROUND].sum()
    assert m.well_summary()["days_dry"].max() > 0 and m.well_summary()["days_short"].max() > 0
    saved = m.get_state()
    m2 = new(cfg)
    m2.set_state(saved)
    for i in range(40, 80):
        a, b = step(m, 150 + i, head=heads(i), conc=conc), step(m2, 150 + i, head=heads(i), conc=conc)
        for k in a:
            assert np.array_equal(a[k], b[k], equal_nan=True), k
    for k, x in m.well_summary().items():
        assert np.array_equal(x, m2.well_summary()[k]), k
    with pytest.raises(ValueError):
        new({**cfg, "margin_m": 2.0}).set_state(saved)
