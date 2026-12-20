"""EmergencyDieselBmi (design 0029): a campus's emergency generators and diesel fire pump. Each step closes carbon and energy, the default
factors are the cited standards' and AP-42's, a permit's factors replace them, the fire pump's part is its own, the engines take no water,
and settings no standard covers are refused."""
import numpy as np
import pytest

from waterledger_models import air
from waterledger_models.diesel import physics as dp
from waterledger_models.diesel.bmi import EMISSIONS, FIRE_PUMP_EMISSIONS, GEN_DEMAND, PUMP_DEMAND, WATER, EmergencyDieselBmi

# the Saline-Raisin study's campus shape: 14 generators and a fire pump [sizes illustrative]
CAMPUS = {"units": 14, "unit_kw": 2750, "fire_pump_kw": 300}
HOURS = [(0.0, 0.0), (2.75, 0.0), (5.5, 0.3), (38.5, 0.0), (50.0, 0.5), (0.0, 0.3)]   # MW asked of the generators, of the fire pump


def _step(m, gen, pump):
    m.set_value(GEN_DEMAND, np.array([gen]))
    m.set_value(PUMP_DEMAND, np.array([pump]))
    m.update()
    return {name: m.get_value(name, np.zeros(1))[0] for name in m.get_output_var_names()}


def _model(**cfg):
    m = EmergencyDieselBmi()
    m.initialize({**CAMPUS, **cfg})
    return m


def test_tier2_and_table4_defaults_cited():
    """Generators over 560 kW at Tier 2 (40 CFR 1039 appendix I, Table 2): NMHC + NOx 6.4, CO 3.5, PM 0.20 g/kW-hr; a 300 kW fire pump at
    Table 4 to Subpart IIII's 4.0, 3.5, 0.20; a fire pump over 560 kW at 6.4."""
    g = dp.factors("generator", 2750 / 0.96)
    assert (g["nox"], g["co"], g["pm"]) == (6.4, 3.5, 0.20)
    p = dp.factors("fire_pump", 300.0)
    assert (p["nox"], p["co"], p["pm"]) == (4.0, 3.5, 0.20)
    assert dp.factors("fire_pump", 600.0)["nox"] == 6.4
    assert dp.factors("fire_pump", 560.0)["nox"] == 4.0 and dp.factors("fire_pump", 130.0)["nox"] == 4.0
    assert dp.HEAT_RATE == pytest.approx(9387.15, abs=0.01)          # 7,000 Btu/hp-hr


def test_fuel_factors_from_their_sources():
    """SO2 from 15 ppm sulfur on 19,300 Btu/lb is about AP-42's 1.01 S1 lb/MMBtu at S1 = 0.0015%; formaldehyde and methane as cited."""
    f = dp.fuel_factors(2864.0)
    so2_lb_mmbtu = f["so2"] / (dp.G_PER_LB * dp.HEAT_RATE / 1e6)
    assert so2_lb_mmbtu == pytest.approx(1e6 / 19300 * 15e-6 * dp.SO2 / dp.S, rel=1e-12)
    assert so2_lb_mmbtu == pytest.approx(1.01 * 0.0015, rel=0.03)
    assert f["formaldehyde"] == pytest.approx(7.89e-5 * dp.G_PER_LB * dp.HEAT_RATE / 1e6, rel=1e-12)
    assert dp.fuel_factors(300.0)["formaldehyde"] == pytest.approx(1.18e-3 * dp.G_PER_LB * dp.HEAT_RATE / 1e6, rel=1e-12)
    assert f["ch4"] == pytest.approx(3.0e-3 * 1000 * dp.HEAT_RATE / 1e6, rel=1e-12)
    # VOC carries the carbon of 91% of AP-42's TOC (0.09 lb/MMBtu as CH4)
    voc_c = f["voc"] * air.CARBON_SHARE["voc"] / (dp.G_PER_LB * dp.HEAT_RATE / 1e6)
    assert voc_c == pytest.approx(0.09 * 0.91 * air.CARBON_SHARE["ch4"], rel=1e-12)


@pytest.mark.parametrize("cfg", [{}, {"emission_factors": {"nox": 5.9, "co": 0.6, "pm": 0.04}, "fire_pump_emission_factors": {"nox": 3.8}},
                                 {"heat_rate": 10500.0, "alternator_efficiency": 0.95, "fuel_sulfur_ppm": 0.0}])
def test_every_step_closes_carbon_and_energy(cfg):
    m = _model(**cfg)
    for gen, pump in HOURS:
        out = _step(m, gen, pump)
        fuel, el, shaft = out["water_user__fuel_power"], out["power_plant__electric_power_output"], out["fire_pump__shaft_power_output"]
        assert fuel == pytest.approx(el + shaft + out["water_user__rejected_heat_power"], rel=1e-12, abs=1e-15)
        assert out["water_user__rejected_heat_power"] >= 0
        e = {k: out[EMISSIONS[k]] for k in air.SPECIES}
        assert air.carbon_out(e) == pytest.approx(float(dp.fuel_carbon(fuel)), rel=1e-12, abs=1e-18)
        assert all(v >= 0 for v in e.values())
        for w in WATER:
            assert out[w] == 0.0


def test_output_unserved_and_factors_per_brake_kwh():
    """Electricity is what was asked up to the rating; the rest unserved. NOx is 6.4 g per brake kWh, brake = electric / 0.96."""
    m = _model()
    out = _step(m, 50.0, 0.0)
    assert out["power_plant__electric_power_output"] == pytest.approx(38.5)
    assert out["power_plant__unserved_electric_power"] == pytest.approx(11.5)
    assert out[EMISSIONS["nox"]] == pytest.approx(6.4 * 38.5 / 0.96 / 3600.0, rel=1e-12)    # kg s-1
    assert out["water_user__fuel_power"] == pytest.approx(38.5 / 0.96 * dp.HEAT_RATE / 3412.142, rel=1e-12)
    out = _step(m, 0.0, 0.5)
    assert out["fire_pump__shaft_power_output"] == pytest.approx(0.3) and out["fire_pump__unserved_shaft_power"] == pytest.approx(0.2)
    assert out[EMISSIONS["nox"]] == pytest.approx(4.0 * 0.3 / 3600.0, rel=1e-12)


def test_fire_pumps_part_is_its_own():
    """The fire pump's emissions are the total's when it runs alone, and the total less the generators' when both run."""
    m = _model()
    alone = _step(m, 0.0, 0.3)
    for k in air.SPECIES:
        assert alone[FIRE_PUMP_EMISSIONS[k]] == alone[EMISSIONS[k]]
    both = _step(m, 5.5, 0.3)
    gens = _step(m, 5.5, 0.0)
    for k in air.SPECIES:
        assert both[EMISSIONS[k]] == pytest.approx(gens[EMISSIONS[k]] + both[FIRE_PUMP_EMISSIONS[k]], rel=1e-12)
        assert both[FIRE_PUMP_EMISSIONS[k]] == pytest.approx(alone[FIRE_PUMP_EMISSIONS[k]], rel=1e-12)
        assert gens[FIRE_PUMP_EMISSIONS[k]] == 0.0


def test_permit_factors_replace_the_defaults_and_say_so():
    m = _model(emission_factors={"nox": 5.9})
    out = _step(m, 2.75, 0.0)
    assert out[EMISSIONS["nox"]] == pytest.approx(5.9 * 2.75 / 0.96 / 3600.0, rel=1e-12)
    assert out[EMISSIONS["co"]] == pytest.approx(3.5 * 2.75 / 0.96 / 3600.0, rel=1e-12)
    assert m.get_var_provenance(EMISSIONS["nox"]) == "permit" and m.get_var_provenance(EMISSIONS["co"]) == "model"
    assert m.get_var_provenance(EMISSIONS["co2"]) == "model"


def test_nothing_asked_nothing_emitted():
    out = _step(_model(), 0.0, 0.0)
    assert all(out[n] == 0.0 for n in out)


@pytest.mark.parametrize("cfg", [
    {"units": 4, "unit_kw": 400},                                   # a generator of 560 kW or less: no Tier 2 row carried
    {"fire_pump_kw": 100},                                          # a fire pump under 130 kW
    {"model_year": 2008, "unit_kw": 3000},                          # above 2,237 kW before 2011 (Table 1 to Subpart IIII)
    {"model_year": 2008},                                           # a 300 kW fire pump before 2009
    {"emission_factors": {"co2": 700.0}},
    {"emission_factors": {"mercury": 1.0}},
    {"emission_factors": {"co": 2000.0}},                           # more carbon than the fuel has
    {"emission_factors": {"nox": -1.0}},
    {"units": 0, "fire_pump_kw": 0},
    {"alternator_efficiency": 1.2},
    {"heat_rate": 3000.0},
    {"bogus": 1},
])
def test_bad_configurations_raise(cfg):
    with pytest.raises(ValueError):
        EmergencyDieselBmi().initialize({**CAMPUS, **cfg})


def test_permit_factors_cover_an_engine_no_standard_here_does():
    m = _model(units=4, unit_kw=400, emission_factors={"nox": 9.2, "co": 3.5, "pm": 0.3})
    out = _step(m, 1.0, 0.0)
    assert out[EMISSIONS["nox"]] == pytest.approx(9.2 * 1.0 / 0.96 / 3600.0, rel=1e-12)


def test_state_carries_to_the_bit():
    a, b = _model(), _model()
    for gen, pump in HOURS[:3]:
        _step(a, gen, pump)
    b.set_state(a.get_state())
    for gen, pump in HOURS[3:]:
        x, y = _step(a, gen, pump), _step(b, gen, pump)
        assert all(np.float64(x[k]).tobytes() == np.float64(y[k]).tobytes() for k in x)
