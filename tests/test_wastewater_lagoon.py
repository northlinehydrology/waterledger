"""The wastewater stabilization lagoon (design 0027): its water, heat and dissolved mass close every day; it discharges only in the
permit's windows, once a window, never below the cells' lowest depths and no faster than the drawdown, outlet and limit allow; a replay
discharges a dated series and reports what the cells can't supply; seepage goes to the ground at its rate; water above the dike top
overflows; its state carries (tests/test_bmi_state.py)."""
import math

import numpy as np
import pytest

from waterledger_models.ponds import lagoon
from waterledger_models.ponds.bmi import (DISCHARGE_LIMIT, DISCHARGE_SCHEDULE, GROUND_MASS, INFLOW, INFLOW_CONC, LW, RAIN, RH, STORED_MASS,
                                          STREAM_MASS, SW, TEMP, TRANSFORMED_MASS, WIND, MGD_M3_DAY, WastewaterLagoonBmi)
from waterledger_models.datacenter.bmi import RETURN_MASS

IN_ = "water_user_water__inflow_volume_flux"
W_ = "water_user_water__withdrawal_volume_flux"
G_ = "water_user_water__gain_volume_flux"
C_ = "water_user_water__consumption_volume_flux"
R_ = "water_user_water__return_volume_flux"
STREAM = "water_user_water__stream_return_volume_flux"
GROUND = "water_user_water__ground_return_volume_flux"
OUT = "water_user_water__discharge_volume_flux"
OVER = "water_user_water__overflow_volume_flux"
UNMET = "water_user_water__unmet_discharge_volume_flux"
DV = "water_user_water__volume_change_rate"
VOL = "water_user_water__volume"
DEPTH = "water_user_discharge_cell_water__depth"
WINDOW = "water_user__discharge_window_flag"
FREEBOARD = "water_user_water__freeboard_used_volume"
AREA = "pond_water_surface__area"
TOWN = {"cells": [21000, 21000], "start_date": "2021-01-01", "inflow_m3_day": 300.0, "initial_temperature": 2.0, "end_time": 4 * 365 * 86400}


def _lagoon(**cfg):
    m = WastewaterLagoonBmi()
    m.initialize({**TOWN, **cfg})
    return m


def _get(m, k):
    return m.get_value(k, np.empty(1))[0]


def _step(m, **inputs):
    for k, x in inputs.items():
        m.set_value(k, np.array([float(x)]))
    m.update()
    return {k: _get(m, k) for k in m.get_output_var_names()}


def _weather(d):
    """A Michigan-like day: a seasonal cycle, a storm every few days, a winter below freezing."""
    doy = d % 365
    season = math.sin(2 * math.pi * (doy - 105) / 365)
    return {TEMP: 9 + 13 * season + 4 * math.sin(d / 3.1), RH: 72 + 12 * math.sin(d / 5.3), WIND: 2 + 3 * abs(math.sin(d / 4.0)),
            SW: max(25.0, 180 + 130 * math.sin(2 * math.pi * (doy - 80) / 365) + 50 * math.sin(d / 2.3)), LW: 300 + 40 * season,
            RAIN: 12e-3 / 86400 if d % 4 == 0 else 0.0}


def _run(m, days, first=0, **inputs):
    return [_step(m, **{**_weather(first + d), **inputs}) for d in range(days)]


def test_water_heat_and_mass_close_every_day():
    m = _lagoon(cells=[30000, {"area_m2": 20000, "max_depth_m": 1.5}, 12000], initial_depth_m=[1.0, 0.8, 0.7],
                initial_concentration={"chloride": 0.12, "nitrate": 0.002}, loss_per_day={"nitrate": 0.03})
    for d in range(3 * 365):
        extra = {INFLOW_CONC.format("chloride"): 0.1 + 0.02 * math.sin(d / 9), INFLOW_CONC.format("nitrate"): 0.004,
                 INFLOW: (300 + 250 * (d % 30 < 4)) / 86400}                       # wet-weather inflow now and then
        extra[DISCHARGE_LIMIT] = 0.01 if 400 <= d < 430 else math.inf                # a stream too low for the full rate for a while
        extra[DISCHARGE_SCHEDULE] = 2000 / 86400 if d in (500, 501) else math.nan    # a discharge set from outside on two summer days
        before = {k: _get(m, STORED_MASS.format(k)) for k in ("chloride", "nitrate")}
        o = _step(m, **_weather(d), **extra)
        assert o[W_] == 0.0
        assert o[IN_] + o[G_] == pytest.approx(o[C_] + o[R_] + o[DV], rel=1e-12, abs=1e-12)
        assert o[R_] == pytest.approx(o[STREAM] + o[GROUND], rel=1e-15)
        assert o[STREAM] == pytest.approx(o[OUT] + o[OVER], rel=1e-15)
        assert o[OUT] <= extra[DISCHARGE_LIMIT] * (1 + 1e-12)
        f = m._last
        heat = (f["shortwave"] + f["longwave_in"] - f["longwave_out"] - f["evaporation_heat"] - f["conduction"]
                + f["heat_in_water"] - f["heat_out_water"] + f["freeze_heat"])
        assert f["stored_heat_change"] == pytest.approx(heat, rel=1e-7, abs=1e-2)
        for k in ("chloride", "nitrate"):
            mass_in = extra[INFLOW_CONC.format(k)] * o[IN_] * 86400
            out = (o[RETURN_MASS.format(k)] + o[TRANSFORMED_MASS.format(k)]) * 86400
            assert mass_in == pytest.approx(out + o[STORED_MASS.format(k)] - before[k], rel=1e-9, abs=1e-9)
            assert o[RETURN_MASS.format(k)] == pytest.approx(o[STREAM_MASS.format(k)] + o[GROUND_MASS.format(k)], rel=1e-12, abs=1e-18)
        assert o[TRANSFORMED_MASS.format("chloride")] == 0.0


def test_the_cells_shape():
    c = lagoon.Cell(21000.0, 1.83, 0.61, 0.91, 3.0)
    for h in (0.0, 0.3, 0.61, 1.0, 1.83, 2.74):
        assert c.depth(c.volume(h)) == pytest.approx(h, abs=1e-12)
    assert c.surface(c.vmax) == pytest.approx(21000.0, rel=1e-12)
    assert c.surface(0.0) == pytest.approx(c.b ** 2)
    # the volume is the integral of the area
    hs = np.linspace(0, 1.83, 20001)
    assert np.trapezoid([(c.b + 6 * h) ** 2 for h in hs], hs) == pytest.approx(c.vmax, rel=1e-8)
    walls = lagoon.Cell(10000.0, 2.0, 0.5, 1.0, 0.0)
    assert walls.vmax == pytest.approx(20000.0) and walls.depth(5000.0) == pytest.approx(0.5)
    with pytest.raises(ValueError, match="no bottom"):
        lagoon.Cell(100.0, 2.0, 0.6, 0.9, 3.0)


def test_discharge_only_in_the_windows_in_events_once_a_window():
    m = _lagoon()
    rows = _run(m, 3 * 365)
    for d, o in enumerate(rows):
        day = (np.datetime64("2021-01-01") + np.timedelta64(d, "D")).astype(str)
        assert o[WINDOW] == float(lagoon.in_window(day[5:], lagoon.PERMIT_WINDOWS))
        if not o[WINDOW]:
            assert o[OUT] == 0.0
    # each window: one run of discharge days, from the window's first day, down to the lowest depths, then nothing
    flags = [o[WINDOW] for o in rows]
    starts = [d for d in range(1, len(rows)) if flags[d] and not flags[d - 1]]
    assert len(starts) == 6                                             # spring and fall, three years
    for s in starts:
        end = next((d for d in range(s, len(rows)) if not flags[d]), len(rows))
        days = [d for d in range(s, end) if rows[d][OUT] > 0]
        assert days[0] == s
        events = [[days[0]]]                                            # runs of discharge days
        for d in days[1:]:
            if d == events[-1][-1] + 1:
                events[-1].append(d)
            else:
                events.append([d])
        assert all(len(e) <= 10 for e in events)                        # MIG580000: 10 days at most, 7 days apart
        assert all(b[0] - a[-1] - 1 >= 7 for a, b in zip(events, events[1:]))
        assert all(len(e) == 10 for e in events[:-1])
        assert rows[days[-1]][DEPTH] == pytest.approx(lagoon.LAGOON_PARAMETERS["min_depth_m"], abs=1e-9)
    assert max(o[OVER] for o in rows) == 0.0


def test_the_drawdown_the_outlet_and_the_limit_cap_the_rate():
    p = lagoon.LAGOON_PARAMETERS
    full = {"initial_depth_m": 1.8, "start_date": "2021-03-01"}
    m = _lagoon(**full)
    o = _step(m, **_weather(60))
    a_last = lagoon.Cell(21000.0, p["max_depth_m"], p["min_depth_m"], p["freeboard_m"], p["side_slope"]).surface(m._last["volume_before"] / 2)
    assert o[OUT] == pytest.approx(p["drawdown_m_day"] * a_last / 86400, rel=1e-12)
    m = _lagoon(**full, parameters={"outlet_max_m3_s": 0.02})
    assert _step(m, **_weather(60))[OUT] == pytest.approx(0.02)
    m = _lagoon(**full)
    assert _step(m, **_weather(60), **{DISCHARGE_LIMIT: 0.005})[OUT] == pytest.approx(0.005)
    assert _step(m, **_weather(61), **{DISCHARGE_LIMIT: 0.0})[OUT] == 0.0


def test_never_below_the_lowest_depths_the_nearest_cell_first():
    m = _lagoon(cells=[20000, 20000, 20000], initial_depth_m=[0.9, 0.7, 0.62], start_date="2021-03-01", parameters={"drawdown_m_day": 5.0})
    o = _step(m, **_weather(60))
    v = m._lagoon["volumes"]
    p = lagoon.LAGOON_PARAMETERS
    c = lagoon.Cell(20000.0, p["max_depth_m"], p["min_depth_m"], p["freeboard_m"], p["side_slope"])
    assert all(x == pytest.approx(c.vmin, rel=1e-12) for x in v)       # all three drawn down to their lowest
    assert o[OUT] > 0 and m._lagoon["drawn"]
    assert _step(m, **_weather(61))[OUT] == 0.0                         # done for this window
    # a small discharge takes from the last cell, then the cell before it, before the first
    m = _lagoon(cells=[20000, 20000, 20000], initial_depth_m=[0.9, 0.7, 0.62], start_date="2021-07-01")
    before = list(m._lagoon["volumes"])
    _step(m, **_weather(180), **{DISCHARGE_SCHEDULE: 900 / 86400}, **{INFLOW: 0.0})
    f = m._last
    assert f["discharge"] == pytest.approx(900 / 86400)
    after = m._lagoon["volumes"]
    assert after[2] == pytest.approx(c.vmin, rel=1e-12) and after[1] < before[1]
    assert f["transfer"][0] == 0.0 and f["transfer"][1] > 0.0          # the middle cell sent it; the first wasn't touched


def test_a_window_over_the_new_year():
    assert lagoon.in_window("12-20", (("11-15", "01-15"),)) and lagoon.in_window("01-10", (("11-15", "01-15"),))
    assert not lagoon.in_window("02-01", (("11-15", "01-15"),))
    m = _lagoon(windows=[["12-15", "01-10"]], start_date="2021-12-10", initial_depth_m=1.5)
    rows = _run(m, 40, first=343)
    assert [o[WINDOW] for o in rows] == [0.0] * 5 + [1.0] * 27 + [0.0] * 8


def test_a_replay_discharges_the_dated_series(tmp_path):
    csv = tmp_path / "dmr.csv"
    csv.write_text("date,discharge_mgd\n2021-07-04,0.5\n2021-07-05,0.5\n2021-07-06,40\n2020-12-31,9\n", encoding="utf-8")
    m = _lagoon(discharge="replay", replay=str(csv), start_date="2021-07-01", initial_depth_m=1.2)
    rows = _run(m, 10, first=180)
    out = [o[OUT] * 86400 for o in rows]
    assert out[:3] == [0.0] * 3 and out[3] == pytest.approx(0.5 * MGD_M3_DAY) and out[4] == pytest.approx(0.5 * MGD_M3_DAY)
    # the 6th: more than the cells hold above their lowest depths, the rest unmet
    assert 0 < out[5] < 40 * MGD_M3_DAY
    assert (out[5] + rows[5][UNMET] * 86400) == pytest.approx(40 * MGD_M3_DAY)
    assert rows[5][DEPTH] == pytest.approx(lagoon.LAGOON_PARAMETERS["min_depth_m"], abs=1e-9)
    assert all(x == 0.0 for x in out[6:]) and m._replay == {"2021-07-04": 0.5 * MGD_M3_DAY, "2021-07-05": 0.5 * MGD_M3_DAY,
                                                            "2021-07-06": 40 * MGD_M3_DAY}
    # a dict, and a schedule set from outside winning over it
    m = _lagoon(discharge="replay", replay={"2021-07-02": 1000.0}, start_date="2021-07-01", initial_depth_m=1.2)
    assert _step(m, **_weather(180))[OUT] == 0.0
    assert _step(m, **_weather(181), **{DISCHARGE_SCHEDULE: 500 / 86400})[OUT] * 86400 == pytest.approx(500.0)
    assert _step(m, **_weather(182), **{DISCHARGE_SCHEDULE: math.nan})[OUT] == 0.0


def test_seepage_at_its_rate_to_the_ground():
    m = _lagoon(cells=[42000], parameters={"seepage_mm_day": 2.0}, initial_concentration={"chloride": 0.1})
    o = _step(m, **_weather(200))
    assert o[GROUND] * 86400 == pytest.approx(m._cells[0].surface(m._last["volume_before"]) * 0.002, rel=1e-12)
    assert o[GROUND_MASS.format("chloride")] == pytest.approx(o[GROUND] * o[STORED_MASS.format("chloride")] / o[VOL], rel=1e-12)
    m = _lagoon(parameters={"seepage_mm_day": 0.0})
    assert _step(m, **_weather(200))[GROUND] == 0.0


def test_overflow_above_the_dike_top():
    m = _lagoon(windows=[["06-01", "06-02"]], inflow_m3_day=1500.0)
    rows = _run(m, 2 * 365)
    over = [o[OVER] for o in rows]
    assert max(over) > 0
    first = next(d for d, x in enumerate(over) if x > 0)
    assert rows[first - 1][FREEBOARD] > 0
    p = lagoon.LAGOON_PARAMETERS
    assert rows[first][DEPTH] == pytest.approx(p["max_depth_m"] + p["freeboard_m"], abs=1e-9)


def test_constituents_concentrate_and_nitrate_can_be_lost():
    m = _lagoon(inflow_m3_day=0.0, initial_depth_m=1.0, initial_concentration={"chloride": 0.1, "nitrate": 0.01},
                loss_per_day={"nitrate": 0.05}, start_date="2021-06-01", parameters={"seepage_mm_day": 0.0})
    rows = _run(m, 30, first=150, **{RAIN: 0.0})
    v1 = rows[-1][VOL]
    c_cl = rows[-1][STORED_MASS.format("chloride")] / v1
    assert v1 < _first_volume() and c_cl > 0.1                                       # evaporation leaves the chloride behind
    assert rows[-1][STORED_MASS.format("chloride")] == pytest.approx(0.1 * _first_volume(), rel=1e-12)
    n = rows[-1][STORED_MASS.format("nitrate")]
    assert n == pytest.approx(0.01 * _first_volume() / (1 + 0.05) ** 30, rel=1e-12)
    assert all(o[TRANSFORMED_MASS.format("nitrate")] > 0 for o in rows)


def _first_volume():
    m = _lagoon(initial_depth_m=1.0)
    return _get(m, VOL)


def test_the_inflow_set_each_step_holds_and_nan_goes_back():
    m = _lagoon(inflow_m3_day=864.0)
    assert _step(m, **_weather(0))[IN_] == pytest.approx(0.01)
    assert _step(m, **_weather(1), **{INFLOW: 0.02})[IN_] == pytest.approx(0.02)
    assert _step(m, **_weather(2))[IN_] == pytest.approx(0.02)
    assert _step(m, **_weather(3), **{INFLOW: math.nan})[IN_] == pytest.approx(0.01)


def test_area_and_volume_reported():
    m = _lagoon(initial_depth_m=1.83)
    assert _get(m, VOL) == pytest.approx(2 * lagoon.Cell(21000.0, 1.83, 0.61, 0.91, 3.0).vmax, rel=1e-3)
    o = _step(m, **_weather(100))
    assert o[AREA] == pytest.approx(sum(c.surface(v) for c, v in zip(m._cells, m._lagoon["volumes"])))


@pytest.mark.parametrize("bad, match", [
    ({"cells": []}, "cells"),
    ({"cells": [-5]}, "positive"),
    ({"cells": [{"area": 100}]}, "area_m2"),
    ({"start_date": "Jan 1"}, "Invalid isoformat|isoformat"),
    ({"discharge": "always"}, "discharge"),
    ({"discharge": "replay"}, "replay"),
    ({"replay": {"2021-01-01": 3}}, "only with discharge: replay"),
    ({"discharge": "replay", "replay": {"2021-01-01": -3}}, "negative"),
    ({"windows": [["13-01", "05-31"]]}, "month|isoformat"),
    ({"parameters": {"seepage": 1}}, "unknown"),
    ({"parameters": {"min_depth_m": 2.0}}, "below"),
    ({"parameters": {"seepage_mm_day": -1}}, "negative"),
    ({"initial_depth_m": [1.0]}, "initial_depth_m"),
    ({"initial_depth_m": 9.0}, "initial_depth_m"),
    ({"loss_per_day": {"ammonia": 0.1}}, "loss_per_day"),
    ({"inflow_m3_day": -1}, "negative"),
])
def test_bad_configurations_are_refused(bad, match):
    with pytest.raises(ValueError, match=match):
        _lagoon(**bad)
    for key in ("cells", "start_date"):
        cfg = dict(TOWN)
        del cfg[key]
        with pytest.raises(ValueError, match=key):
            WastewaterLagoonBmi().initialize(cfg)


def test_a_cell_running_dry_stops_the_run():
    m = _lagoon(inflow_m3_day=0.0, initial_depth_m=0.05, start_date="2021-07-01", parameters={"seepage_mm_day": 30.0, "min_depth_m": 0.0})
    with pytest.raises(RuntimeError, match="ran dry"):
        _run(m, 30, first=180, **{RAIN: 0.0})


def test_on_air_temperature_and_humidity_alone():
    """Basin Ledger's user forcing gives air temperature and humidity only: shortwave, longwave and wind fall back, and a year's evaporation
    stays in a Michigan pond's range (lake evaporation about 600-900 mm a year)."""
    m = _lagoon(latitude=42.1, inflow_m3_day=250.0)
    evap = 0.0
    for d in range(365):
        w = _weather(d)
        o = _step(m, **{TEMP: w[TEMP], RH: w[RH], INFLOW: 250.0 / 86400})
        assert o[IN_] == 250.0 / 86400                                  # the inflow taken in is the inflow set, exactly
        evap += o[C_] * 86400 / o[AREA]
    assert 500 < evap * 1000 < 1000


def test_no_shortwave_and_no_latitude_is_refused():
    m = _lagoon()
    m.set_value(TEMP, np.array([10.0]))
    with pytest.raises(ValueError, match="latitude"):
        m.update()
    m = _lagoon()
    assert _step(m, **{TEMP: 10.0, RH: 70.0, SW: 150.0})[C_] > 0       # shortwave set: no latitude needed, longwave falls back


def test_the_frames_mode_and_provenance():
    """Design 0028 (S1): the lagoon takes the frame's mode (free is its permit's rule, replay its dated series; constrained doesn't
    apply) and labels each output's provenance, with no number changed."""
    replay = {"2021-03-10": 900.0}
    a, b = _lagoon(mode="replay", replay=replay), _lagoon(discharge="replay", replay=replay)
    assert a.get_mode() == b.get_mode() == "replay" and _lagoon().get_mode() == "free" and _lagoon(mode="free").get_mode() == "free"
    assert a.get_state() == b.get_state()                     # the same settings: mode is discharge's other name
    assert a.get_var_provenance(OUT) == "reported" and _lagoon().get_var_provenance(OUT) == "permit"
    assert a.get_var_provenance(IN_) == "input" and a.get_var_provenance(GROUND) == "model" and a.get_var_provenance(INFLOW) == "input"
    assert set(a.get_provenance()) == set(a.get_output_var_names())
    with pytest.raises(ValueError, match="not a total to hold"):
        _lagoon(mode="constrained")
    with pytest.raises(ValueError, match="disagree"):
        _lagoon(mode="free", discharge="replay", replay=replay)
