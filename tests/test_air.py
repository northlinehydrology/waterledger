"""Air emissions (design 0029, tier 1, round 1): carbon closes every hour, the factors are AP-42's and the standards' as cited, controls act
as stated, standards are context and never change a number, and GasPlantBmi's water is untouched by its new outputs."""
import numpy as np
import pytest

from waterledger_models import air
from waterledger_models.gas.bmi import EMISSIONS, WATER, GasPlantBmi


def test_method_19_reproduces_kkkka_conversions():
    # KKKKa Table 1 gives each ppm standard in lb/MMBtu too: 5 -> 0.018, 9 -> 0.033, 15 -> 0.055, 25 -> 0.092, 42 -> 0.15
    for ppm, lb in [(5, 0.018), (9, 0.033), (15, 0.055), (25, 0.092), (42, 0.15)]:
        assert float(f"{air.ppm_to_lb_per_mmbtu(ppm):.2g}") == lb, ppm      # the CFR gives two significant figures


@pytest.mark.parametrize("tech,kw", [("cc", {}), ("ct", {"combustion": "water", "scr": False}), ("engine", {}),
                                     ("engine", {"scr": True, "oxidation_catalyst": True}), ("fuel_cell", {})])
def test_carbon_out_equals_carbon_in(tech, kw):
    fuel = np.array([0.0, 1.0, 350.0, 2600.0])
    e = air.emissions(tech, fuel, fuel / 2.0, **kw)
    carbon_in = air.FUEL_CARBON_KG_PER_MMBTU * fuel * air.MMBTU_PER_MWH / 3600.0
    np.testing.assert_allclose(air.carbon_out(e), carbon_in, rtol=1e-12, atol=0.0)
    assert all(np.all(e[k] >= 0.0) for k in air.SPECIES)


def test_co2_is_near_the_part_98_factor():
    # turbines and fuel cells within 0.5% of 53.06 kg/MMBtu; engines slip methane (AP-42: 1.25 lb/MMBtu), about 3.7% of the fuel's carbon,
    # landing between Part 98's factor and AP-42's own engine CO2 (110 lb/MMBtu, 49.9 kg)
    for tech, low in (("cc", 0.995), ("fuel_cell", 0.995), ("engine", 49.9 / 53.06)):
        e = air.emissions(tech, 1.0, 0.5)
        kg_per_mmbtu = e["co2"] * 3600.0 / air.MMBTU_PER_MWH
        assert low * air.CO2_KG_PER_MMBTU < kg_per_mmbtu < air.CO2_KG_PER_MMBTU, tech


def test_factors_are_ap42s():
    t = air.factors("ct", "dln", scr=False)
    assert (t["nox"], t["co"], t["formaldehyde"]) == (0.099, 0.015, 7.1e-4)
    assert air.factors("cc", "water", scr=False)["nox"] == 0.13
    e = air.factors("engine")
    assert (e["co"], e["ch4"], e["voc"], e["formaldehyde"]) == (0.317, 1.25, 0.118, 5.28e-2)
    assert e["nox"] == pytest.approx(0.302, abs=0.001)          # JJJJ's 82 ppm at 15% O2, the engine's build spec


def test_controls():
    assert air.factors("cc")["nox"] == pytest.approx(0.099 * 0.1)            # turbines get SCR by default
    assert air.factors("engine")["nox"] == pytest.approx(air.ENGINE["nox"])  # engines don't
    assert air.factors("engine", scr=True)["nox"] == pytest.approx(air.ENGINE["nox"] * 0.1)
    assert air.factors("engine", oxidation_catalyst=True)["co"] == pytest.approx(0.0317)
    assert air.factors("engine", oxidation_catalyst=True)["formaldehyde"] == 5.28e-2   # AP-42 gives no reduction: an upper bound
    with pytest.raises(ValueError):
        air.factors("engine", "water")
    with pytest.raises(ValueError):
        air.factors("ct", oxidation_catalyst=True)
    with pytest.raises(ValueError):
        air.emissions("cc", 1.0, overrides={"co2": 1.0})
    with pytest.raises(ValueError):
        air.emissions("cc", 1.0, overrides={"mercury": 1.0})


def test_standards_are_context_and_never_change_the_number():
    s = air.standard("ct", 1900.0)
    assert s["nox"][1] == 5.0 and "KKKKa" in s["nox"][2]
    assert air.standard("ct", 400.0, utilization_above_45=False)["nox"][1] == 25.0
    assert air.standard("ct", 1900.0, utilization_above_45=False, design_efficiency=0.36)["nox"][1] == 9.0
    assert air.standard("ct", 30.0)["nox"][1] == 25.0
    assert air.standard("engine")["nox"][1] == 82.0 and air.standard("fuel_cell") == {}
    # a turbine on dry low-NOx alone is above its standard, and keeps its number
    dln = air.factors("ct", scr=False)["nox"]
    assert dln > s["nox"][0]
    assert air.emissions("ct", 1.0, scr=False)["nox"] == pytest.approx(dln * air.MMBTU_PER_MWH / 3600.0 * air.LB_KG)


def _run(cfg, hours=((24.0, 60.0, 500.0), (33.0, 40.0, 650.0), (5.0, 80.0, 200.0))):
    m = GasPlantBmi()
    m.initialize({"end_time": 3600 * len(hours), **cfg})
    out = []
    for t, rh, demand in hours:
        m.set_value("atmosphere_bottom_air__temperature", np.array([t]))
        m.set_value("atmosphere_bottom_air_water_vapor__relative_saturation", np.array([rh]))
        m.set_value("power_plant__electric_power_demand", np.array([demand]))
        m.update()
        out.append({n: m.get_value(n, np.zeros(1))[0] for n in m.get_output_var_names()})
    return m, out


@pytest.mark.parametrize("cfg", [{"technology": "cc", "design": "towers"}, {"technology": "ct", "design": "none", "nox": "water"},
                                 {"technology": "engine", "design": "dry", "units": 4, "unit_mw": 200},
                                 {"technology": "fuel_cell", "design": "dry", "units": 3000}])
def test_bmi_emissions_follow_the_fuel_and_close(cfg):
    m, out = _run(cfg)
    for o in out:
        e = air.emissions(m._tech, o["water_user__fuel_power"], o["power_plant__electric_power_output"], **m._air)
        for k, name in EMISSIONS.items():
            assert o[name] == pytest.approx(e[k], rel=1e-12, abs=0.0), k
            assert m.get_var_units(name) == "kg s-1"
        fuel_c = air.FUEL_CARBON_KG_PER_MMBTU * o["water_user__fuel_power"] * air.MMBTU_PER_MWH / 3600.0
        assert air.carbon_out({k: o[n] for k, n in EMISSIONS.items()}) == pytest.approx(fuel_c, rel=1e-12)


def test_air_settings_move_no_water_number():
    base = {"technology": "engine", "design": "towers", "units": 4, "unit_mw": 200}
    _, a = _run(base)
    _, b = _run({**base, "scr": True, "oxidation_catalyst": True, "emission_factors": {"nox": 0.01}})
    for x, y in zip(a, b):
        for name in list(WATER.values()) + ["water_user__fuel_power", "power_plant__electric_power_output"]:
            assert x[name] == y[name], name
    assert b[0][EMISSIONS["nox"]] < a[0][EMISSIONS["nox"]]


@pytest.mark.parametrize("cfg", [{"technology": "fuel_cell", "design": "dry", "scr": True},
                                 {"technology": "ct", "design": "none", "oxidation_catalyst": True},
                                 {"technology": "cc", "emission_factors": {"co2": 1.0}}])
def test_bad_air_settings_raise(cfg):
    with pytest.raises(ValueError):
        GasPlantBmi().initialize(cfg)
