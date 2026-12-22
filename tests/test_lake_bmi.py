"""The lake-source BMI component (ported from dc-cooling-water): a daily run against NOAA GLERL temperatures."""
import json, os

import numpy as np
import pytest
import yaml

from waterledger_models.datacenter import lake
from waterledger_models.datacenter.bmi import LakeCoolingBmi

REF = json.load(open(os.path.join(os.path.dirname(__file__), "data", "water_ledger_lakes.json"), encoding="utf-8"))
WITHDRAWN = "data_center_cooling_water__withdrawal_volume_flux"
RETURNED = "data_center_cooling_water__return_volume_flux"
EVAP = "lake_water__forced_evaporation_volume_flux"
TEMP = "lake_water_surface__temperature"


def test_bmi_daily_run(tmp_path):
    temps = REF["Lake Michigan"]["temps"]
    (tmp_path / "t.csv").write_text("\n".join(str(t) for t in temps))
    cfg = tmp_path / "c.yaml"
    cfg.write_text(yaml.safe_dump({"it_capacity_mw": 100, "forcing": str(tmp_path / "t.csv"), "wind_speed": 4.47}))
    m = LakeCoolingBmi()
    m.initialize(str(cfg))
    assert m.get_time_step() == 86400 and m.get_end_time() == len(temps) * 86400
    evap = []
    while m.get_current_time() < m.get_end_time():
        m.update()
        w, r, e = (m.get_value(n, np.empty(1))[0] for n in (WITHDRAWN, RETURNED, EVAP))
        assert w == pytest.approx(r + e, rel=1e-12) and 0 < e < w
        evap.append(e)
    p = {k: (a + b) / 2 for k, (a, b) in lake.RANGES.items()}
    expected = lake.forced_evaporation_m3s(100, p["utilization"], p["heat_factor"], np.array(temps), 4.47 * lake.MPH_PER_MS)
    np.testing.assert_allclose(evap, expected, rtol=1e-12)
    assert np.argmax(evap) > 150        # more evaporation from warm summer water
    m = LakeCoolingBmi()
    m.initialize({"it_capacity_mw": 100})
    m.set_value(TEMP, np.array([20.0]))
    m.update()
    warm = m.get_value(EVAP, np.empty(1))[0]
    m.set_value(TEMP, np.array([4.0]))
    assert m.get_value(EVAP, np.empty(1))[0] == warm        # outputs change on update(), not on set_value
    m.update()
    assert warm > m.get_value(EVAP, np.empty(1))[0]
    m.finalize()


def test_bmi_configuration_as_a_dict(tmp_path):
    temps = REF["Lake Michigan"]["temps"][:10]
    (tmp_path / "t.csv").write_text("\n".join(str(t) for t in temps))
    cfg = {"it_capacity_mw": 100, "forcing": str(tmp_path / "t.csv"), "wind_speed": 4.47}
    (tmp_path / "c.yaml").write_text(yaml.safe_dump(cfg))
    a, b = LakeCoolingBmi(), LakeCoolingBmi()
    a.initialize(str(tmp_path / "c.yaml"))
    b.initialize(cfg)
    for _ in range(5):
        a.update()
        b.update()
    assert a.get_value(EVAP, np.empty(1))[0] == b.get_value(EVAP, np.empty(1))[0] > 0


def test_bmi_rejects_unknown_parameters(tmp_path):
    cfg = tmp_path / "c.yaml"
    cfg.write_text(yaml.safe_dump({"parameters": {"coc": 4}}))
    with pytest.raises(ValueError):
        LakeCoolingBmi().initialize(str(cfg))


def test_forced_evaporation_is_booked_once():
    """Design 0026 (Andrew, Dec 3: nothing is ever double counted). The forced evaporation is the returned water's: consumption = forced
    evaporation, withdrawal = consumption + return, and the heat splits into the return's sensible heat and the evaporation's latent heat at
    L(T_lake), adding to all of the campus's electricity. Before, the return was the whole withdrawal at the full rise with the evaporation
    beside it, and the two heats came to 136-164% of the electricity."""
    m = LakeCoolingBmi()
    m.initialize({"it_capacity_mw": 100})
    p = m._params
    for t, wind in ((0.5, 2.0), (4.0, 4.5), (12.0, 6.0), (24.0, 8.0)):
        m.set_value(TEMP, np.array([t]))
        m.set_value("atmosphere_bottom_air_flow__reference_height_speed", np.array([wind]))
        m.update()
        o = {k: m.get_value(k, np.empty(1))[0] for k in m.get_output_var_names()}
        w, r, e = o[WITHDRAWN], o[RETURNED], o[EVAP]
        assert o["data_center_cooling_water__consumption_volume_flux"] == e and w == pytest.approx(e + r, rel=1e-12)
        heat = 100 * p["utilization"] * p["heat_factor"]
        assert o["water_user__heat_power"] == pytest.approx(heat, rel=1e-12)
        latent = e * 1000.0 * (2.501e6 - 2361.0 * t) / 1e6
        sensible = r * 1000.0 * 4186.0 * o["data_center_cooling_water__return_temperature_rise"] / 1e6
        assert o["water_user__latent_heat_to_water_power"] == pytest.approx(latent, rel=1e-12)
        assert o["water_user__sensible_heat_to_water_power"] == pytest.approx(sensible, rel=1e-9)
        assert sensible + latent == pytest.approx(heat, rel=1e-9)         # each joule once
        # the exchangers' rise is the outfall's; the return's is lower by the heat the evaporation took
        assert o["data_center_cooling_water__outfall_temperature_rise"] == p["rise_c"] > o["data_center_cooling_water__return_temperature_rise"]
        # the water numbers are the model's, as before
        assert w == pytest.approx(lake.withdrawal_m3s(100, p["utilization"], p["heat_factor"], p["rise_c"]), rel=1e-12)
