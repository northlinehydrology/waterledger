"""The BMI names replaced in 3.37.0 by the CSDMS Standard Names the other wrappers share: the components list only the new
names, and an old name still reads and sets the same value, with a DeprecationWarning, through 3.x."""
import contextlib
import json

import numpy as np
import pytest

from waterledger_models.battery.bmi import BatteryCellBmi
from waterledger_models.datacenter.bmi import RENAMED, CoolingWaterBmi, LakeCoolingBmi
from waterledger_models.gas.bmi import GasPlantBmi
from waterledger_models.ponds.bmi import CoolingPondBmi
from waterledger_models.thermal.bmi import ThermalPlantBmi
from waterledger_models.users import outdoor

OLD_RH = "atmosphere_bottom_air_water_vapor__relative_saturation"
NEW_RH = RENAMED[OLD_RH]


def test_the_shared_names():
    """Each new name is the one the other wrappers use for the quantity (Northline's bmi-names round, C6)."""
    assert RENAMED == {
        "atmosphere_bottom_air_flow__speed": "atmosphere_bottom_air_flow__reference_height_speed",
        "atmosphere_bottom_air__max_of_temperature": "atmosphere_bottom_air__diurnal_max_of_temperature",
        "atmosphere_bottom_air__min_of_temperature": "atmosphere_bottom_air__diurnal_min_of_temperature",
        "atmosphere_bottom_air_water_vapor__relative_saturation": "atmosphere_bottom_air_water~vapor__relative_saturation",
        "atmosphere_water__liquid_equivalent_precipitation_rate": "atmosphere_water__precipitation_leq-volume_flux",
        "land_surface_air__pressure": "atmosphere_bottom_air__pressure",
    }
    assert {outdoor.TMAX, outdoor.TMIN, outdoor.RH, outdoor.PRECIP, outdoor.WIND} <= set(RENAMED.values())


@pytest.mark.parametrize("cls", [CoolingWaterBmi, LakeCoolingBmi, BatteryCellBmi, GasPlantBmi, CoolingPondBmi, ThermalPlantBmi])
def test_components_list_only_new_names(cls):
    m = cls()
    names = set(m.get_input_var_names()) | set(m.get_output_var_names())
    assert not names & set(RENAMED)


def test_old_name_still_works_with_a_warning():
    m = CoolingWaterBmi()
    m.initialize({"design": "towers", "it_capacity_mw": 100})
    with pytest.warns(DeprecationWarning, match="use " + NEW_RH):
        m.set_value(OLD_RH, np.array([55.0]))
    assert m.get_value_ptr(NEW_RH)[0] == 55.0
    with pytest.warns(DeprecationWarning):
        assert m.get_var_units(OLD_RH) == "percent"
    with pytest.warns(DeprecationWarning):
        assert m.get_value(OLD_RH, np.zeros(1))[0] == 55.0
    with pytest.warns(DeprecationWarning):
        assert m.get_var_provenance(OLD_RH) == "input"
    with pytest.raises(KeyError):
        m.set_value("atmosphere_bottom_air__no_such_name", np.array([1.0]))


def test_old_name_steps_as_the_new():
    """Setting an input by its old name gives the step, to the bit, that its new name gives."""
    out = []
    for rh_name in (OLD_RH, NEW_RH):
        m = CoolingWaterBmi()
        m.initialize({"design": "towers", "it_capacity_mw": 100})
        m.set_value("atmosphere_bottom_air__temperature", np.array([28.0]))
        with pytest.warns(DeprecationWarning) if rh_name == OLD_RH else contextlib.nullcontext():
            m.set_value(rh_name, np.array([60.0]))
        m.update()
        out.append(m.get_value_ptr("data_center_cooling_water__withdrawal_volume_flux")[0])
    assert out[0] == out[1]


def test_state_from_before_the_renames():
    """A state saved under the old names is read under the new ones."""
    m = CoolingWaterBmi()
    m.initialize({"design": "towers", "it_capacity_mw": 100})
    m.set_value(NEW_RH, np.array([60.0]))
    s = json.loads(m.get_state())
    s["values"] = {OLD_RH if k == NEW_RH else k: v for k, v in s["values"].items()}
    s["set"] = [OLD_RH if k == NEW_RH else k for k in s["set"]]
    n = CoolingWaterBmi()
    n.initialize({"design": "towers", "it_capacity_mw": 100})
    n.set_state(json.dumps(s))
    assert n.get_value_ptr(NEW_RH)[0] == 60.0

