"""Each BMI component says since when its time counts where it has a calendar (Dec 7, 2026), so a framework holds its
time 0 to its own clock: "s since <date>T00:00:00" from a start_date, the first hour of its own forcing file on that
file's clock, the grid's start in UTC; plain "s" for a component with no calendar."""
import json

from waterledger_models import weather
from waterledger_models.datacenter.bmi import CoolingWaterBmi
from waterledger_models.grid.bmi import GridWaterBmi
from waterledger_models.ponds import bmi as P
from test_bmi_state import _grid_table, _open_meteo


def test_no_calendar_is_plain_seconds():
    m = CoolingWaterBmi()
    m.initialize({"design": "towers", "it_capacity_mw": 10})
    assert m.get_time_units() == "s"


def test_a_start_date_is_midnight():
    m = P.WastewaterLagoonBmi()
    m.initialize({"cells": [9000, 6000], "start_date": "2021-02-20", "initial_depth_m": 1.4})
    assert m.get_time_units() == "s since 2021-02-20T00:00:00"
    p = P.CoolingPondBmi()
    p.initialize({"area_m2": 2e5, "depth_m": 2.0, "heat_mw": 40, "time_step": 86400, "latitude": 42.9, "start_date": "2015-06-01"})
    assert p.get_time_units() == "s since 2015-06-01T00:00:00"


def test_the_grid_counts_from_its_utc_start():
    g = GridWaterBmi()
    g.initialize({"table": _grid_table(), "start": "2021-07-01T05"})
    assert g.get_time_units() == "s since 2021-07-01T05:00:00+00:00"


def test_own_forcing_counts_from_its_first_hour_on_its_clock(tmp_path):
    path = _open_meteo(tmp_path)                                   # no clock stated
    m = CoolingWaterBmi()
    m.initialize({"design": "towers", "it_capacity_mw": 10, "forcing": path})
    first = json.loads(open(path, encoding="utf-8").read())["hourly"]["time"][0]
    assert m.get_time_units() == f"s since {first}:00"
    utc = {"timezone": "GMT", "utc_offset_seconds": 0,
           "hourly": {"time": [f"1999-12-31T{h:02d}:00" for h in range(24)] + [f"2000-01-01T{h:02d}:00" for h in range(24)]
                      + [f"2000-01-02T{h:02d}:00" for h in range(24)],
                      "temperature_2m": [10.0] * 72, "relative_humidity_2m": [50.0] * 72}}
    solar = weather.open_meteo_local_standard(utc, -85.5, "2000-01-01", "2000-01-01")
    (tmp_path / "solar.json").write_text(json.dumps(solar), encoding="utf-8")
    m.initialize({"design": "towers", "it_capacity_mw": 10, "forcing": str(tmp_path / "solar.json")})
    assert m.get_time_units() == "s since 2000-01-01T00:00:00-06:00"


def test_a_weather_files_clock():
    assert weather._fixed_offset({"timezone": "GMT", "utc_offset_seconds": 0}) == 0
    assert weather._fixed_offset({"timezone": "local solar time, UTC-6", "utc_offset_seconds": -21600}) == -6
    assert weather._fixed_offset({"timezone": "local standard time, UTC-6", "utc_offset_seconds": 0}) == -6   # saved before Dec 7
    assert weather._fixed_offset({"timezone": "America/Detroit", "utc_offset_seconds": -14400}) is None       # moves with daylight time
    assert weather._fixed_offset({}) is None
