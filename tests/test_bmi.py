import json

import numpy as np
import pytest
import yaml

from waterledger_models.datacenter import physics as model
from waterledger_models.datacenter.bmi import CoolingWaterBmi
from waterledger_models.datacenter.bmi import DRY_MODE, INPUTS, LIMIT, OUTPUTS
from test_physics_properties import synthetic_weather

TEMP = "atmosphere_bottom_air__temperature"
RH = "atmosphere_bottom_air_water~vapor__relative_saturation"
WITHDRAWN = "data_center_cooling_water__withdrawal_volume_flux"
CONSUMED = "data_center_cooling_water__consumption_volume_flux"
RETURNED = "data_center_cooling_water__return_volume_flux"


def write_config(tmp_path, **cfg):
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(cfg))
    return str(path)


def test_information_and_variables(tmp_path):
    m = CoolingWaterBmi()
    m.initialize(write_config(tmp_path, design="towers", it_capacity_mw=100))
    assert m.get_component_name()
    assert m.get_input_item_count() == len(m.get_input_var_names()) == len(INPUTS) == 10
    assert m.get_output_item_count() == len(m.get_output_var_names()) == len(OUTPUTS) == 25
    for name in list(INPUTS) + list(OUTPUTS):
        assert m.get_var_grid(name) == 0
        assert m.get_var_type(name) == "float64"
        assert m.get_var_itemsize(name) == 8 and m.get_var_nbytes(name) == 8
        assert m.get_var_location(name) == "node"
        assert m.get_var_units(name)
    assert m.get_grid_type(0) == "scalar" and m.get_grid_rank(0) == 0 and m.get_grid_size(0) == 1
    assert m.get_time_units() == "s" and m.get_time_step() == 3600 and m.get_start_time() == 0
    with pytest.raises(NotImplementedError):
        m.get_grid_shape(0, np.empty(0, dtype=int))
    m.finalize()


def test_set_value_drives_the_model(tmp_path):
    m = CoolingWaterBmi()
    m.initialize(write_config(tmp_path, design="towers", it_capacity_mw=100))
    out = np.empty(1)
    m.set_value(TEMP, np.array([30.0]))
    m.set_value(RH, np.array([50.0]))
    m.update()
    hot = m.get_value(WITHDRAWN, out).copy()
    m.set_value(TEMP, np.array([0.0]))
    m.update()
    cold = m.get_value(WITHDRAWN, out).copy()
    assert hot > cold > 0
    w, c, r = (m.get_value(n, np.empty(1))[0] for n in (WITHDRAWN, CONSUMED, RETURNED))
    n = m.get_value("data_center_cooling_water__condensate_volume_flux", np.empty(1))[0]
    assert w + n == pytest.approx(c + r, rel=1e-12)
    # matches the model directly: gal per kWh x kWh per second / gal per m3, plus staff water at 100 MW
    p = model.central_parameters()
    gal = model.hourly_rates(np.array([0.0]), model.wet_bulb(np.array([0.0]), 50.0), "towers", p, 50.0)[0][0]
    staff = model.staff_water(model.central_staff(), 100)[0] * 1e6 / 86400 / model.GAL_M3
    assert w == pytest.approx(gal * 100 * 1000 * p["utilization"] / 3600 / model.GAL_M3 + staff, rel=1e-12)
    ptr = m.get_value_ptr(WITHDRAWN)
    m.set_value(TEMP, np.array([25.0]))
    m.update()
    assert ptr[0] == m.get_value(WITHDRAWN, np.empty(1))[0] > cold     # the pointer stays live
    idx = m.get_value_at_indices(TEMP, np.empty(1), np.array([0]))
    assert idx[0] == 25.0
    m.set_value_at_indices(TEMP, np.array([0]), np.array([10.0]))
    assert m.get_value(TEMP, np.empty(1))[0] == 10.0
    with pytest.raises(KeyError):
        m.set_value(WITHDRAWN, np.array([1.0]))


def test_forcing_file_and_update_until(tmp_path):
    time, t, rh = synthetic_weather(10)
    forcing = tmp_path / "weather.json"
    forcing.write_text(json.dumps({"hourly": {"time": [str(x) for x in time.astype("datetime64[m]")],
                                              "temperature_2m": t.tolist(), "relative_humidity_2m": rh.tolist()}}))
    m = CoolingWaterBmi()
    m.initialize(write_config(tmp_path, design="hybrid", it_capacity_mw=50, forcing=str(forcing), parameters={"coc": 4}))
    assert m.get_end_time() == len(t) * 3600
    total = 0.0
    while m.get_current_time() < m.get_end_time():
        m.update()
        total += m.get_value(WITHDRAWN, np.empty(1))[0] * 3600
    p = {**model.for_location(model.central_parameters(), t), "coc": 4.0}
    gal = model.hourly_rates(t, model.wet_bulb(t, rh), "hybrid", p, rh)[0]
    staff = model.staff_water(model.central_staff(), 50)[0] * 1e6 / 24     # gallons an hour
    expected = (gal * 50 * 1000 * p["utilization"] + staff).sum() / model.GAL_M3
    assert total == pytest.approx(expected, rel=1e-9)
    m.initialize(write_config(tmp_path, design="hybrid", forcing=str(forcing)))
    m.update_until(5 * 3600)
    assert m.get_current_time() == 5 * 3600
    assert m.get_value(TEMP, np.empty(1))[0] == pytest.approx(t[4])     # the inputs of the last step taken, hours 4 to 5


def test_outputs_change_on_update_not_on_set_value(tmp_path):
    """A framework that sets the next step's inputs before it reads this step's outputs gets this step's values."""
    weather = [(31.0, 45.0), (12.0, 85.0), (24.0, 60.0)]
    for design in model.DESIGNS:
        cfg = {"design": design, "it_capacity_mw": 100, "parameters": {"design_db": 31.0} if design == "hybrid" else {}}
        expected = []
        for t, rh in weather:                 # each hour on its own
            m = CoolingWaterBmi()
            m.initialize(cfg)
            m.set_value(TEMP, np.array([t]))
            m.set_value(RH, np.array([rh]))
            m.update()
            expected.append({n: m.get_value(n, np.empty(1))[0] for n in OUTPUTS})
        m = CoolingWaterBmi()
        m.initialize(cfg)
        assert all(m.get_value(n, np.empty(1))[0] == 0.0 for n in OUTPUTS)      # nothing before the first step
        m.set_value(TEMP, np.array([weather[0][0]]))
        m.set_value(RH, np.array([weather[0][1]]))
        for i, want in enumerate(expected):
            m.update()
            if i + 1 < len(weather):          # next hour's inputs first
                m.set_value(TEMP, np.array([weather[i + 1][0]]))
                m.set_value_at_indices(RH, np.array([0]), np.array([weather[i + 1][1]]))
            got = {n: m.get_value(n, np.empty(1))[0] for n in OUTPUTS}
            assert got == want, (design, i)
            assert m.get_current_time() == (i + 1) * 3600


def test_hybrid_without_design_dry_bulb_stops_at_initialize():
    with pytest.raises(ValueError, match="design dry-bulb"):
        CoolingWaterBmi().initialize({"design": "hybrid"})


def test_closed_loop_includes_staff_water_at_capacity(tmp_path):
    """A 300 MW closed-loop campus: loop top-ups plus staff water for the people on site, as Water Ledger 1.3."""
    m = CoolingWaterBmi()
    m.initialize(write_config(tmp_path, design="dry", it_capacity_mw=300))
    m.set_value(TEMP, np.array([20.0]))
    m.set_value(RH, np.array([60.0]))
    m.update()
    w, c, r = (m.get_value(n, np.empty(1))[0] * 86400 * model.GAL_M3 for n in (WITHDRAWN, CONSUMED, RETURNED))  # gal/day
    topup = 300 * 7000 * 0.03 / 365
    staff, maint = (40 + 0.3 * 300) * 20, 1000 + 11 * 300          # people, and maintenance at the middle of its ranges
    assert w == pytest.approx(topup + staff + maint, rel=1e-9)
    assert c == pytest.approx(topup + 0.1 * staff + 0.09 * maint, rel=1e-9) and w == pytest.approx(c + r, rel=1e-12)
    m.initialize(write_config(tmp_path, design="dry", it_capacity_mw=300, parameters={"staff_gpcd": 30, "topup": 0.01}))
    m.set_value(TEMP, np.array([20.0]))                              # initialize starts the component over, inputs included
    m.set_value(RH, np.array([60.0]))
    m.update()
    w2 = m.get_value(WITHDRAWN, np.empty(1))[0] * 86400 * model.GAL_M3
    assert w2 == pytest.approx(300 * 7000 * 0.01 / 365 + 130 * 30 + maint, rel=1e-9)


def test_specific_humidity_and_pressure(tmp_path):
    """NextGen's forcing carries specific humidity and pressure: the component converts them and gives what relative humidity gives."""
    from waterledger_models.weather import specific_humidity
    for design in model.DESIGNS:
        params = {"design_db": 31.0} if design == "hybrid" else {}
        rel, spec = CoolingWaterBmi(), CoolingWaterBmi()
        rel.initialize(write_config(tmp_path, design=design, parameters=params))
        spec.initialize(write_config(tmp_path, design=design, humidity="specific", parameters=params))
        for t, rh, p in ((30.0, 60.0, 98000.0), (5.0, 85.0, 101325.0), (-10.0, 40.0, 95000.0)):
            rel.set_value(TEMP, np.array([t]))
            rel.set_value(RH, np.array([rh]))
            spec.set_value(TEMP, np.array([t]))
            spec.set_value("atmosphere_bottom_air_water_vapor__mass_fraction", np.array([specific_humidity(t, rh, p)]))
            spec.set_value("atmosphere_bottom_air__pressure", np.array([p]))
            rel.update()
            spec.update()
            for name in OUTPUTS:
                assert spec.get_value(name, np.empty(1))[0] == pytest.approx(rel.get_value(name, np.empty(1))[0], rel=1e-9), (design, name)
            w, c, r, n = (spec.get_value(k, np.empty(1))[0] for k in (WITHDRAWN, CONSUMED, RETURNED, "data_center_cooling_water__condensate_volume_flux"))
            assert w + n == pytest.approx(c + r, rel=1e-12)


def test_configuration_as_a_dict(tmp_path):
    cfg = {"design": "hybrid", "it_capacity_mw": 50, "end_time": 7200, "parameters": {"design_db": 31.0, "coc": 4}}
    from_file, from_dict = CoolingWaterBmi(), CoolingWaterBmi()
    from_file.initialize(write_config(tmp_path, **cfg))
    from_dict.initialize(cfg)
    assert cfg["parameters"] == {"design_db": 31.0, "coc": 4}       # the caller's dict is left as it was
    for m in (from_file, from_dict):
        m.set_value(TEMP, np.array([29.0]))
        m.set_value(RH, np.array([55.0]))
        m.update()
    assert from_dict.get_end_time() == 7200
    for name in OUTPUTS:
        assert from_dict.get_value(name, np.empty(1))[0] == from_file.get_value(name, np.empty(1))[0]
    m = CoolingWaterBmi()
    m.initialize()                                                   # no configuration: towers at 100 MW
    assert m._design == "towers" and m._mw == 100.0


def test_the_components_import_and_run_without_pyyaml(tmp_path):
    """pyyaml is in the [bmi] extra but was imported with the module, so a framework with bmipy alone couldn't import the components
    (Basin Ledger, Nov 4, 2026). Only a YAML file needs it; a dict configuration runs without, and a file says what to install."""
    import subprocess, sys
    code = f"""
import sys; sys.modules["yaml"] = None                               # as if pyyaml weren't installed
import numpy as np
from waterledger_models.datacenter.bmi import CoolingWaterBmi, LakeCoolingBmi
m = CoolingWaterBmi(); m.initialize({{"design": "towers", "it_capacity_mw": 50}})
m.set_value("atmosphere_bottom_air__temperature", np.array([25.0])); m.set_value("atmosphere_bottom_air_water~vapor__relative_saturation", np.array([60.0])); m.update()
assert m.get_value("data_center_cooling_water__withdrawal_volume_flux", np.empty(1))[0] > 0
try:
    CoolingWaterBmi().initialize({str(write_config(tmp_path, design="towers"))!r})
except ImportError as e:
    assert "waterledger-models[bmi]" in str(e); print("ok")
"""
    got = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert got.returncode == 0 and got.stdout.strip() == "ok", got.stderr[-2000:]


def test_bad_configuration(tmp_path):
    m = CoolingWaterBmi()
    with pytest.raises(ValueError):
        m.initialize(write_config(tmp_path, design="spray-pond"))
    with pytest.raises(ValueError):
        m.initialize(write_config(tmp_path, parameters={"not_a_parameter": 1}))
    with pytest.raises(ValueError):
        m.initialize(write_config(tmp_path, humidity="dew point"))
    with pytest.raises(ValueError):
        m.initialize(write_config(tmp_path, humidity="specific", forcing="weather.json"))


def test_condensate_output_in_humid_air(tmp_path):
    m = CoolingWaterBmi()
    m.initialize(write_config(tmp_path, design="dry"))
    m.set_value(TEMP, np.array([32.0]))
    m.set_value("atmosphere_bottom_air_water~vapor__relative_saturation", np.array([80.0]))
    m.update()
    w, c, r, n = (m.get_value(k, np.empty(1))[0] for k in (WITHDRAWN, CONSUMED, RETURNED, "data_center_cooling_water__condensate_volume_flux"))
    assert n > 0 and w + n == pytest.approx(c + r, rel=1e-12)
    assert "data_center_cooling_water__condensate_volume_flux" in m.get_output_var_names()


def test_a_component_on_the_public_base():
    """A component built on ScalarPointBmi gets every BMI function but initialize(); the old private name still works."""
    from waterledger_models.datacenter import ScalarPointBmi
    from waterledger_models.datacenter.bmi import _ScalarPointBmi, read_config
    assert _ScalarPointBmi is ScalarPointBmi and issubclass(CoolingWaterBmi, ScalarPointBmi)

    class Doubler(ScalarPointBmi):
        INPUTS = {"x": "m"}
        OUTPUTS = {"y": "m"}
        _name = "doubler"

        def initialize(self, config_file=None):
            cfg = read_config(config_file)
            self._dt, self._end, self._time = float(cfg.get("time_step", 60)), float(cfg.get("end_time", 600)), 0.0

        def _compute(self):
            self._values["y"][0] = 2 * self._values["x"][0]

    m = Doubler()
    m.initialize({"time_step": 60})
    ptr = m.get_value_ptr("y")
    m.set_value("x", np.array([1.5]))
    m.update_until(300)
    assert m.get_current_time() == 300 and m.get_end_time() == 600 and m.get_time_step() == 60
    assert ptr[0] == 3.0 and m.get_value("y", np.empty(1))[0] == 3.0
    assert m.get_input_var_names() == ("x",) and m.get_output_var_names() == ("y",) and m.get_component_name() == "doubler"
    assert m.get_grid_type(m.get_var_grid("y")) == "scalar" and m.get_var_type("x") == "float64"
    with pytest.raises(KeyError):
        m.set_value("y", np.array([1.0]))


def test_update_path_gives_the_set_value_paths_hours(tmp_path):
    """Hour by hour, set, update, read gives what 3.9.0 gave on set_value for the same inputs (its _compute on those inputs), with no
    step's shift; a framework's set_value wins over a forcing file for that step."""
    time, t, rh = synthetic_weather(3)
    for design in model.DESIGNS:
        cfg = {"design": design, "it_capacity_mw": 300, "parameters": {"design_db": 30.0}}
        new, old = CoolingWaterBmi(), CoolingWaterBmi()
        new.initialize(cfg)
        old.initialize(cfg)
        for k in range(len(t)):
            for m in (new, old):
                m.set_value(TEMP, np.array([t[k]]))
                m.set_value(RH, np.array([rh[k]]))
            old._compute()                                       # what 3.9.0's set_value did
            new.update()
            for name in OUTPUTS:
                assert new.get_value(name, np.empty(1))[0] == old.get_value(name, np.empty(1))[0], (design, k, name)
    forcing = tmp_path / "weather.json"
    forcing.write_text(json.dumps({"hourly": {"time": [str(x) for x in time.astype("datetime64[m]")],
                                              "temperature_2m": t.tolist(), "relative_humidity_2m": rh.tolist()}}))
    a, b = CoolingWaterBmi(), CoolingWaterBmi()
    a.initialize({"forcing": str(forcing)})
    b.initialize({"forcing": str(forcing)})
    a.update()
    b.set_value(TEMP, np.array([35.0]))                          # this step only
    b.update()
    assert b.get_value(TEMP, np.empty(1))[0] == 35.0 and b.get_value(WITHDRAWN, np.empty(1))[0] > a.get_value(WITHDRAWN, np.empty(1))[0]
    a.update()
    b.update()                                                   # the next step is the file's again
    assert b.get_value(TEMP, np.empty(1))[0] == t[1] and b.get_value(WITHDRAWN, np.empty(1))[0] == a.get_value(WITHDRAWN, np.empty(1))[0]


# ---------- water limits, dry mode and return water (design 0006) ----------
from waterledger_models.datacenter import bmi as B


def _hour(m, t, rh=40.0, **inputs):
    m.set_value(TEMP, np.array([t]))
    m.set_value(RH, np.array([rh]))
    for k, v in inputs.items():
        m.set_value(k, np.array([v]))
    m.update()
    return {k: m.get_value(k, np.empty(1))[0] for k in OUTPUTS}


def _model(design, **params):
    m = CoolingWaterBmi()
    m.initialize({"design": design, "it_capacity_mw": 300, "parameters": {"design_db": 32.0, **params}})
    return m


@pytest.mark.parametrize("design", model.DESIGNS)
def test_a_limit_is_met_and_the_books_close(design):
    free = _hour(_model(design), 34.0)
    staff = model.staff_water(model.central_staff(), 300)[0] * 1e6 / 86400 / model.GAL_M3
    for share in (1.0, 0.6, 0.2, 0.0):
        limit = staff + share * (free[WITHDRAWN] - staff)
        o = _hour(_model(design), 34.0, **{B.LIMIT: limit})
        floor = _hour(_model(design), 34.0, **{B.DRY_MODE: 1.0})[WITHDRAWN]       # staff water, loop top-ups and humidifiers: not cooling duty
        assert o[WITHDRAWN] <= max(limit, floor) * (1 + 1e-9)
        assert o[WITHDRAWN] + o["data_center_cooling_water__condensate_volume_flux"] == pytest.approx(o[CONSUMED] + o[RETURNED], rel=1e-12)
        assert o["data_center__unremoved_heat_power"] >= 0
        if design in ("assist", "hybrid"):
            assert o["data_center__electric_power"] >= free["data_center__electric_power"] - 1e-9
    if design == "towers":
        assert o["data_center__unremoved_heat_power"] > 0 and o["data_center__setpoint_lost_time"] == 1.0


def test_dry_mode_is_a_cooling_limit_of_zero():
    a = _hour(_model("hybrid"), 34.0, **{B.DRY_MODE: 1.0})
    b = _hour(_model("hybrid"), 34.0, **{B.LIMIT: 0.0})
    dry = _hour(_model("dry"), 34.0)
    assert a == b
    assert a["data_center__electric_power"] == pytest.approx(dry["data_center__electric_power"], rel=1e-12)


def test_no_limit_is_the_default():
    m = _model("towers")
    assert m.get_value(B.LIMIT, np.empty(1))[0] == np.inf and m.get_value(B.DRY_MODE, np.empty(1))[0] == 0


@pytest.mark.parametrize("design", model.DESIGNS)
def test_dissolved_mass_in_equals_mass_out(design):
    c = {"dissolved_solids": 0.4, "chloride": 0.05, "phosphorus": 2e-5}
    for t in (5.0, 34.0):
        o = _hour(_model(design), t, **{B.INTAKE.format(k): v for k, v in c.items()})
        for k, v in c.items():
            assert o[B.RETURN_MASS.format(k)] + o[B.UNRETURNED_MASS.format(k)] == pytest.approx(v * o[WITHDRAWN], rel=1e-12)
            assert o[B.RETURN_MASS.format(k)] > 0


def test_return_water_is_warmer_than_the_wet_bulb_in_summer():
    o = _hour(_model("towers"), 30.0, rh=50.0)
    twb = o["atmosphere_bottom_air__wet_bulb_temperature"]
    assert twb < o["water_user_return_water__temperature"] <= twb + model.central_parameters()["tower_approach"] + 1e-9


def test_water_user_names_carry_the_same_values():
    o = _hour(_model("hybrid"), 30.0)
    for alias, name in B.ALIASES.items():
        assert o[alias] == o[name]


@pytest.mark.parametrize("design", ["towers", "hybrid", "assist", "dry", "outside_air"])
def test_the_campus_heat_closes_and_ties(design):
    """Design 0026 (Andrew, Dec 3): electricity in = latent + sensible heat to water + heat to air, every hour, where heat to air carries the
    heat rejection fans' heat and less the outside air's (either sign); latent heat is the evaporation at L(T) of the water where it
    evaporates, freezing hours included; the water outputs are the model's, unchanged by the accounting."""
    from waterledger_models import heat_rejection as hr
    from waterledger_models.datacenter import physics as ph
    m = CoolingWaterBmi()
    m.initialize({"design": design, "it_capacity_mw": 100, "parameters": {"design_db": 33.0}})
    p = m._params
    seen = set()
    for t, rh_, limit in ((-15, 70, np.inf), (-2, 90, np.inf), (10, 50, np.inf), (22, 60, np.inf), (35, 30, np.inf), (38, 20, 0.05), (30, 80, 0.02)):
        m.set_value(TEMP, np.array([float(t)]))
        m.set_value("atmosphere_bottom_air_water~vapor__relative_saturation", np.array([float(rh_)]))
        m.set_value("water_user_water__withdrawal_volume_flux_limit", np.array([limit]))
        m.update()
        o = {k: m.get_value(k, np.empty(1))[0] for k in m.get_output_var_names()}
        elec = o["data_center__electric_power"]
        parts = o["water_user__latent_heat_to_water_power"] + o["water_user__sensible_heat_to_water_power"] + o["water_user__heat_to_air_power"]
        assert elec == pytest.approx(parts, rel=1e-12)
        if design != "outside_air":
            assert o["data_center__fan_heat_power"] > 0
        seen.add(np.sign(o["data_center__outside_air_heat_power"]))
        # latent heat ties to the cooling's evaporation at L(T) of its water (staff water evaporates nowhere near the tower)
        twb = o["atmosphere_bottom_air__wet_bulb_temperature"]
        lim = ph.hourly_limited(np.array([float(t)]), np.array([twb]), design, p, np.inf if limit == np.inf else 1e9, np.array([float(rh_)]))
        if limit == np.inf:
            evap_m3s = lim["evap"][0] * 100 * 1000 * p["utilization"] / 3600 / ph.GAL_M3
            assert o["water_user__latent_heat_to_water_power"] == pytest.approx(
                evap_m3s * 1000 * hr.latent_heat(ph.evaporation_temperature(twb, design, p)) / 1e6, rel=1e-6, abs=1e-12)   # KG_GAL is 3.78541
    if design != "outside_air":
        assert seen >= {-1.0, 1.0}          # the outside air brings heat in on hot hours and takes it out on cold ones


@pytest.mark.parametrize("design", ["dry", "towers", "hybrid", "assist", "outside_air"])
def test_the_sensible_heat_is_the_whole_returns(design):
    """Dec 14 (the Saline-Raisin study's linked run): sensible heat to water is the heat the return carries above the intake, blowdown,
    condensate and staff water together, the tie a basin ledger closes on the return's flow and mixed temperature:
    sensible = return x 1000 x 4186 x (return temperature - intake temperature). Until 3.31.0 it was the blowdown's alone, so a dry
    campus reported none while its staff water and condensate warmed the reach, and its heat to air carried that heat a second time.
    Electricity = latent + sensible + air still closes every hour, under a limit and in dry mode too."""
    m = CoolingWaterBmi()
    m.initialize({"design": design, "it_capacity_mw": 1383, "parameters": {"design_db": 33.0}})
    seen = {"condensate": False, "staff": False, "below": False, "above": False}
    for t_in in (4.0, 15.0, 26.0):                     # a winter well, the default, a summer river warmer than staff water's 20 C
        m.set_value("water_user_intake_water__temperature", np.array([t_in]))
        for t, rh_, limit, dry in ((-15, 70, np.inf, 0), (10, 50, np.inf, 0), (24, 95, np.inf, 0), (30, 85, np.inf, 0), (35, 30, np.inf, 0),
                                   (38, 20, 0.05, 0), (30, 80, np.inf, 1)):
            m.set_value(TEMP, np.array([float(t)]))
            m.set_value(RH, np.array([float(rh_)]))
            m.set_value(B.LIMIT, np.array([limit]))
            m.set_value(B.DRY_MODE, np.array([float(dry)]))
            m.update()
            o = {k: m.get_value(k, np.empty(1))[0] for k in m.get_output_var_names()}
            ret, t_ret = o["data_center_cooling_water__return_volume_flux"], o["water_user_return_water__temperature"]
            of_return = ret * 1000.0 * 4186.0 * (t_ret - t_in) / 1e6     # MW, Basin Ledger's sensible_of_return
            sensible = o["water_user__sensible_heat_to_water_power"]
            assert sensible == pytest.approx(of_return, rel=1e-12, abs=1e-12 * o["data_center__electric_power"])
            parts = sensible + o["water_user__latent_heat_to_water_power"] + o["water_user__heat_to_air_power"]
            assert o["data_center__electric_power"] == pytest.approx(parts, rel=1e-12)
            seen["condensate"] |= o["data_center_cooling_water__condensate_volume_flux"] > 0
            seen["staff"] |= ret > o["data_center_cooling_water__condensate_volume_flux"]
            seen["below" if sensible < 0 else "above"] = True
    if design != "outside_air":                         # the outside air design has no dehumidifying coil (design 0022)
        assert seen["condensate"]
    assert seen["staff"] and seen["below"] and seen["above"]


def test_a_dry_campus_returns_its_staff_waters_heat():
    """A closed-loop campus has no blowdown: its sensible heat is its staff water's (at 20 C) and its condensate's (at the indoor dew point
    limit), each above the intake, and the same heat leaves the air's term, so electricity doesn't move."""
    m = CoolingWaterBmi()
    m.initialize({"design": "dry", "it_capacity_mw": 100})
    o = _hour(m, 10.0, rh=40.0)
    sw, sc, sr = (x * 1e6 / 86400.0 / model.GAL_M3 for x in model.staff_water(m._params, 100))
    assert o["data_center_cooling_water__condensate_volume_flux"] == 0
    assert o["data_center_cooling_water__return_volume_flux"] == pytest.approx(sr, rel=1e-12)
    assert o["water_user__sensible_heat_to_water_power"] == pytest.approx(sr * 1000 * 4186 * (model.STAFF_RETURN_C - model.INTAKE_C) / 1e6, rel=1e-12)
    assert o["water_user__sensible_heat_to_water_power"] > 0
    humid = _hour(m, 30.0, rh=85.0)
    cond = humid["data_center_cooling_water__condensate_volume_flux"]
    assert cond > 0
    assert humid["water_user__sensible_heat_to_water_power"] == pytest.approx(
        1000 * 4186 * (sr * (model.STAFF_RETURN_C - model.INTAKE_C) + cond * (model.CONDENSATE_C - model.INTAKE_C)) / 1e6, rel=1e-12)


def test_the_heat_accounting_moves_no_water():
    """The new outputs are accounting: the water and the electricity are hourly_limited's, exactly as before."""
    from waterledger_models.datacenter import physics as ph
    p = {**ph.with_plant(ph.central_parameters()), "design_db": 33.0}
    tdb = np.linspace(-20, 40, 61)
    rh_ = np.full_like(tdb, 55.0)
    twb = ph.wet_bulb(tdb, rh_)
    for design in ph.DESIGNS:
        power, heat = ph.hourly_heat_power(tdb, twb, design, p, rh_)
        w, c, r = ph.hourly_rates(tdb, twb, design, p, rh_)
        o = ph.hourly_limited(tdb, twb, design, p, np.inf, rh_)
        assert np.array_equal(o["power"], power) and np.array_equal(o["heat"], heat)
        assert np.array_equal(o["withdrawn"], w) and np.array_equal(o["consumed"], c) and np.array_equal(o["returned"], r)
        assert np.allclose(o["power"] + o["outside_air"], o["removed"] + o["fans"], rtol=0, atol=1e-12)


# ---------- returns by destination (Dec 14; Basin Ledger's design 0028, B1) ----------
EVERY_KIND = {"blowdown": "sewer", "condensate": "stream", "staff": "sewer"}
HOURS = ((-10, 70, np.inf, 0), (12, 50, np.inf, 0), (25, 70, np.inf, 0), (30, 90, np.inf, 0), (36, 30, np.inf, 0), (38, 20, 0.05, 0), (28, 80, np.inf, 1))


def _run_parts(design, returns, t_in=12.0, c=(0.4, 0.05, 2e-5)):
    """Every output, hour by hour, of a 1,383 MW campus over HOURS."""
    m = CoolingWaterBmi()
    cfg = {"design": design, "it_capacity_mw": 1383, "parameters": {"design_db": 33.0}}
    if returns is not None:
        cfg["returns"] = returns
    m.initialize(cfg)
    m.set_value("water_user_intake_water__temperature", np.array([t_in]))
    for k, v in zip(B.CONSTITUENTS, c):
        m.set_value(B.INTAKE.format(k), np.array([v]))
    rows = []
    for t, rh_, limit, dry in HOURS:
        rows.append(_hour(m, float(t), rh=float(rh_), **{B.LIMIT: limit, B.DRY_MODE: float(dry)}) | {
            n: m.get_value(n, np.empty(1))[0] for n in m.get_output_var_names()})
    return m, rows


@pytest.mark.parametrize("design", ["dry", "towers", "hybrid", "assist"])
def test_returns_by_destination_close_part_by_part(design):
    """Each destination's part is its kinds' water, at their flow-mixed temperature, with their dissolved mass: condensate carries none,
    blowdown its cycles' and staff water its returned share's. With every kind sent somewhere the parts are the return, its heat
    (flow x temperature), its mass and its sensible heat above the intake, to 1e-12; with only condensate sent, the stream part is the
    condensate output exactly and the rest stays in the return."""
    m, rows = _run_parts(design, EVERY_KIND)
    assert set(m.get_output_var_names()) - set(OUTPUTS) == {n for d in ("sewer", "stream") for n in B._part_outputs(d)}
    seen_cond = False
    for o in rows:
        ret = o["data_center_cooling_water__return_volume_flux"]
        parts = {d: o[B.PART_VOLUME.format(d)] for d in ("sewer", "stream")}
        assert sum(parts.values()) == pytest.approx(ret, rel=1e-12, abs=1e-15)
        assert parts["stream"] == o["data_center_cooling_water__condensate_volume_flux"]
        heat = sum(parts[d] * o[B.PART_TEMPERATURE.format(d)] for d in parts)
        assert heat == pytest.approx(ret * o["water_user_return_water__temperature"], rel=1e-12)
        t_in = 12.0
        sensible = sum(parts[d] * (o[B.PART_TEMPERATURE.format(d)] - t_in) for d in parts) * 1000 * 4186 / 1e6
        assert sensible == pytest.approx(o["water_user__sensible_heat_to_water_power"], rel=1e-9, abs=1e-12 * o["data_center__electric_power"])
        for k in B.CONSTITUENTS:
            assert o[B.PART_MASS.format("stream", k)] == 0.0
            assert o[B.PART_MASS.format("sewer", k)] == pytest.approx(o[B.RETURN_MASS.format(k)], rel=1e-12)
        if parts["stream"] > 0:
            seen_cond = True
            assert o[B.PART_TEMPERATURE.format("stream")] == model.CONDENSATE_C
    assert seen_cond
    _, alone = _run_parts(design, {"condensate": "stream"})
    for o, full in zip(alone, rows):
        assert o[B.PART_VOLUME.format("stream")] == full[B.PART_VOLUME.format("stream")]
        assert B.PART_VOLUME.format("sewer") not in o
        assert o[B.PART_VOLUME.format("stream")] <= o["data_center_cooling_water__return_volume_flux"]


@pytest.mark.parametrize("design", ["dry", "towers", "hybrid", "assist", "outside_air"])
def test_returns_by_destination_leave_every_other_output_alone(design):
    """Without returns the component's outputs are the ones it had; with them every one of those is the same to the bit."""
    m0, plain = _run_parts(design, None)
    assert tuple(m0.get_output_var_names()) == tuple(OUTPUTS)
    _, split = _run_parts(design, EVERY_KIND)
    for a, b in zip(plain, split):
        assert all(a[n] == b[n] or (np.isnan(a[n]) and np.isnan(b[n])) for n in OUTPUTS)


def test_returns_by_destination_restart_to_the_bit():
    """A state carries the parts: a campus stopped and set back carries on as one that never stopped."""
    a, _ = _run_parts("towers", EVERY_KIND)
    text = a.get_state()
    b = CoolingWaterBmi()
    b.initialize({"design": "towers", "it_capacity_mw": 1383, "parameters": {"design_db": 33.0}, "returns": EVERY_KIND})
    b.set_state(text)
    for m in (a, b):
        _hour(m, 31.0, rh=85.0)
    for n in a.get_output_var_names():
        assert a.get_value(n, np.empty(1))[0] == b.get_value(n, np.empty(1))[0]
    c = CoolingWaterBmi()
    c.initialize({"design": "towers", "it_capacity_mw": 1383, "parameters": {"design_db": 33.0}})
    with pytest.raises(ValueError):
        c.set_state(text)


@pytest.mark.parametrize("bad", [{"condensate": "river"}, {"steam": "stream"}, ["condensate"]])
def test_returns_by_destination_refuses_what_it_cant_send(bad):
    with pytest.raises(ValueError, match="returns"):
        CoolingWaterBmi().initialize({"design": "dry", "returns": bad})


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize("plant", list(model.PLANTS))
@pytest.mark.parametrize("design", list(model.DESIGNS))
def test_a_campus_with_no_load_steps_with_its_staff_water_alone(design, plant):
    """0 MW: a campus closed or not open yet, a phase of one that grows. No cooling water and no power, whatever the limit or
    the dry mode; the staff water's heat is all there is, and it balances. It is what a campus shrinking to nothing comes to."""
    def day(mw, limit=None, dry=0.0):
        m = CoolingWaterBmi()
        m.initialize({"design": design, "plant": plant, "it_capacity_mw": mw, "parameters": {"design_db": 33.0}})
        m.set_value(TEMP, np.array([39.0]))
        m.set_value(RH, np.array([30.0]))
        m.set_value(DRY_MODE, np.array([dry]))
        if limit is not None:
            m.set_value(LIMIT, np.array([limit]))
        m.update()
        return {n: float(m.get_value(n, np.empty(1))[0]) for n in m.get_output_var_names()}

    staff, used, back = (x * 1e6 / 86400.0 / model.GAL_M3 for x in model.staff_water(model.central_staff(), 0.0))
    none = day(0.0)
    assert all(np.isfinite(v) for v in none.values())
    assert (none[WITHDRAWN], none[CONSUMED], none[RETURNED]) == pytest.approx((staff, used, back), rel=1e-12)
    for name in ("data_center__electric_power", "data_center__unremoved_heat_power", "data_center__setpoint_lost_time",
                 "data_center_cooling_water__condensate_volume_flux", "water_user__latent_heat_to_water_power"):
        assert none[name] == 0.0, name
    warm = none[RETURNED] * 1000.0 * 4186.0 * (none["water_user_return_water__temperature"] - model.INTAKE_C) / 1e6
    assert none["water_user__sensible_heat_to_water_power"] == pytest.approx(warm, rel=1e-9)
    assert none["water_user__sensible_heat_to_water_power"] + none["water_user__heat_to_air_power"] == 0.0
    for limit in (0.0, staff, 1.0):
        assert day(0.0, limit) == none
    assert day(0.0, dry=1.0) == none
    nearly = day(1e-9)
    for name, v in none.items():
        if name != "data_center__setpoint_lost_time":     # hours, not a size: a campus of any load can lose its setpoint
            assert nearly[name] == pytest.approx(v, rel=1e-6, abs=1e-8), name
