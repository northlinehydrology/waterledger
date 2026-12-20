"""Every script in examples/ runs. The BMI loop runs as it is; the weather examples run on synthetic weather in place of the
download, so a change to the package's API breaks a test, not a reader's first try. Live runs download as a reader would."""
import pathlib
import runpy

import pytest
import xarray as xr

from test_physics_properties import synthetic_weather

EXAMPLES = pathlib.Path(__file__).parent.parent / "examples"
WEATHER = ("michigan_eight_locations.py", "build_stac_catalog.py", "battery_cell_plants_ea_check.py")
NETWORK = ("trace_plaster_creek_map.py",)
LAGOON = "wastewater_lagoon_dmr_check.py"         # ECHO's DMRs and NASA POWER's weather: synthetic offline, downloaded live


def test_every_example_is_tested():
    assert {p.name for p in EXAMPLES.glob("*.py")} == {"bmi_coupling.py", LAGOON, *WEATHER, *NETWORK}


def test_bmi_coupling(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    runpy.run_path(str(EXAMPLES / "bmi_coupling.py"), run_name="__main__")
    assert "Water withdrawn over the week" in capsys.readouterr().out


def _synthetic(lat, lon, cache=None, **kw):
    time, t, rh = synthetic_weather(365, seed=int(abs(lat * 100)))
    return xr.Dataset({"air_temperature": ("time", t), "relative_humidity": ("time", rh)}, coords={"time": time})


@pytest.mark.parametrize("name", WEATHER)
def test_weather_examples_on_synthetic_weather(name, tmp_path, monkeypatch):
    pystac = pytest.importorskip("pystac")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("waterledger_models.weather.fetch_open_meteo", _synthetic)
    monkeypatch.setattr(pystac.Catalog, "validate_all", lambda self: 0)     # validating fetches the STAC schemas; the live run does it
    runpy.run_path(str(EXAMPLES / name), run_name="__main__")


@pytest.mark.live
@pytest.mark.parametrize("name", WEATHER + NETWORK)
def test_examples_live(name, tmp_path, monkeypatch):
    if name in NETWORK:
        pytest.importorskip("matplotlib")
        pytest.importorskip("geopandas")
        (tmp_path / "docs").mkdir()
    else:
        pytest.importorskip("jsonschema")
    monkeypatch.chdir(tmp_path)
    runpy.run_path(str(EXAMPLES / name), run_name="__main__")


def _dmr_row(month_end, stat, value, nodi=""):
    return {"parameter_desc": "Flow, in conduit or thru treatment plant", "monitoring_location_desc": "Effluent Gross",
            "monitoring_period_end_date": month_end, "statistical_base_short_desc": stat, "dmr_value_nmbr": value, "nodi_desc": nodi}


def test_lagoon_check_on_synthetic_dmrs_and_weather(capsys):
    """The DMR cleaning reads each mixed unit as its docstring says; the run and the comparison go through on synthetic weather."""
    import numpy as np

    c = runpy.run_path(str(EXAMPLES / LAGOON), run_name="lagoon_check")
    months = c["clean_flows"]([
        _dmr_row("10/31/2015", "MO AVG", "1019576"), _dmr_row("10/31/2015", "DAILY MX", "1165230"),    # gallons entered as MGD
        _dmr_row("04/30/2016", "MO AVG", "4.3"), _dmr_row("04/30/2016", "DAILY MX", ".7"),            # an average above the maximum
        _dmr_row("05/31/2016", "DAILY MX", "148.15"),                                                  # no lagoon outlet's rate
        _dmr_row("03/31/2016", "MO AVG", "", "No Discharge"), _dmr_row("11/30/2016", "MO AVG", ".9"), _dmr_row("11/30/2016", "DAILY MX", "1")])
    assert months["2015-10"]["avg"] == 1.019576 and months["2015-10"]["max"] == 1.16523
    assert months["2016-04"]["avg"] is None and months["2016-04"]["max"] == 0.7
    assert months["2016-05"]["max"] is None and months["2016-03"]["discharged"] is False and months["2016-11"]["discharged"]
    days = np.arange("2014-01-01", "2025-12-31", dtype="datetime64[D]")
    doy = np.array([d.astype(object).timetuple().tm_yday for d in days])
    season = np.sin(2 * np.pi * (doy - 105) / 365)
    w = {"date": [str(d) for d in days], c["TEMP"]: 9 + 13 * season, c["RH"]: 72 + 0 * season, c["WIND"]: 4 + 0 * season,
         c["SW"]: 180 + 130 * np.sin(2 * np.pi * (doy - 80) / 365), c["LW"]: 300 + 40 * season,
         c["RAIN"]: np.where(doy % 4 == 0, 9.0, 0.0) / 86400, c["PRESSURE"]: 98000 + 0 * season}
    r = c["run"]([21000.0, 21000.0], 1198, w, gpcd=70.0)
    assert r["discharge"].sum() > 0 and r["inflow"][0] == 1198 * 70.0 * c["GALLON"]
    c["compare"]("MIG580105", months, w, r, "synthetic")
    assert "months discharging" in capsys.readouterr().out


@pytest.mark.live
def test_lagoon_check_live(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runpy.run_path(str(EXAMPLES / LAGOON), run_name="__main__")
