"""The surface weather estimates (waterledger_models.weather) that let the ponds run on air temperature and humidity alone, as Basin
Ledger's user forcing gives them: their sun and sky against FAO-56's and Brutsaert's figures; a set input always wins; the lagoon uses
them by default and the cooling and tailings ponds only with latitude and start_date, so without them nothing changes."""
import math

import numpy as np
import pytest

from waterledger_models import weather
from waterledger_models.ponds.bmi import LW, RH, SW, TEMP, WIND, CoolingPondBmi, TailingsPondBmi

EVAP = "water_user_water__consumption_volume_flux"
AREA = "pond_water_surface__area"


def test_the_sun_and_the_sky():
    # FAO-56 example 8: 20 S on 3 September (day 246), Ra = 32.2 MJ m-2 a day
    assert weather.extraterrestrial_shortwave(-20.0, 246) * 86400 / 1e6 == pytest.approx(32.2, abs=0.1)
    # midsummer is several times midwinter at 42 N, and the polar night has none
    assert weather.estimated_shortwave(42.1, 172) > 3 * weather.estimated_shortwave(42.1, 355)
    assert weather.extraterrestrial_shortwave(80.0, 355) == pytest.approx(0.0, abs=1e-9)
    # Brutsaert: about 0.8 of a blackbody on a mild humid clear day; all cloud is a blackbody at the air's temperature
    sb = weather.SIGMA * 293.15 ** 4
    assert weather.estimated_longwave(20.0, 15.0, 0.0) / sb == pytest.approx(1.24 * (15.0 / 293.15) ** (1 / 7), rel=1e-12)
    assert weather.estimated_longwave(20.0, 15.0, 1.0) == pytest.approx(sb)
    assert weather.cloud_share(0.0, 42.1, 172) == 1.0 and weather.cloud_share(1e4, 42.1, 172) == 0.0


def test_a_set_input_always_wins():
    assert weather.surface_weather(200.0, 300.0, 4.0, 10.0, 8.0, None, 1) == (200.0, 300.0, 4.0)
    assert weather.surface_weather(200.0, 300.0, -1.0, 10.0, 8.0, 42.0, 1) == (200.0, 300.0, 0.0)
    sw, lw, wind = weather.surface_weather(math.nan, math.nan, math.nan, 10.0, 8.0, 42.0, 172)
    assert sw == pytest.approx(weather.estimated_shortwave(42.0, 172)) and wind == weather.FALLBACK_WIND_M_S
    assert lw == pytest.approx(weather.estimated_longwave(10.0, 8.0, weather.cloud_share(sw, 42.0, 172)))
    with pytest.raises(ValueError, match="latitude"):
        weather.surface_weather(math.nan, 300.0, 3.0, 10.0, 8.0, None, 1)


def _year(m, set_all=False):
    """A year of daily steps on temperature and humidity (and, with set_all, the estimates' own values set by hand)."""
    evap = 0.0
    for d in range(365):
        t = 9 + 13 * math.sin(2 * math.pi * (d - 105) / 365)
        m.set_value(TEMP, np.array([t]))
        m.set_value(RH, np.array([75.0]))
        m.update()
        evap += m.get_value(EVAP, np.empty(1))[0] * 86400 / m.get_value(AREA, np.empty(1))[0]
    return evap


@pytest.mark.parametrize("cls, cfg", [
    (CoolingPondBmi, {"area_m2": 2e5, "depth_m": 2.0, "heat_mw": 0.0, "time_step": 86400}),
    (TailingsPondBmi, {"capacity_m3": 2e6, "capacity_area_m2": 4e5, "tailings_t_per_day": 0.0, "initial_pool_m3": 4e5,
                       "time_step": 86400, "parameters": {"seepage_mm_day": 0.0}}),
])
def test_the_ponds_opt_in(cls, cfg):
    off = cls()
    off.initialize(cfg)
    assert "_place" not in vars(off)                                   # nothing new in the settings a saved state is fingerprinted on
    assert [off.get_value(k, np.empty(1))[0] for k in (SW, LW, WIND)] == [0.0, 0.0, 0.0]
    on = cls()
    on.initialize({**cfg, "latitude": 42.1, "start_date": "2021-01-01"})
    assert all(math.isnan(on.get_value(k, np.empty(1))[0]) for k in (SW, LW, WIND))
    evap = _year(on)
    assert 500 < evap * 1000 < 1100                                    # a Michigan pond on temperature and humidity alone
    with pytest.raises(ValueError, match="start_date"):
        cls().initialize({**cfg, "latitude": 42.1})
