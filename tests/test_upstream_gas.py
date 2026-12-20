"""Upstream gas (waterledger_models.gas.upstream; design 0029, decision 11): methane lost and water used per MMBtu delivered, by
supply basin, from the sources as stated; GasPlantBmi's own water and stacks untouched by it."""
import csv

import numpy as np
import pytest

from test_air import _run
from waterledger_models import air
from waterledger_models.gas import upstream as up
from waterledger_models.gas.bmi import EMISSIONS, UPSTREAM, WATER


def test_the_gas_closes_on_part_98s_heating_value_and_carbon():
    """The methane per MMBtu comes from a gas of methane, ethane and inerts with Table C-1's 1.026 MMBtu/Mcf and 53.06 kg
    CO2/MMBtu: rebuild both from it."""
    mol_scf = 453.59237 / 379.48
    x = up.CH4_KG_PER_MMBTU * 1.026e-3 * 1000.0 / 16.0425 / mol_scf           # methane, mol per mol
    c = 53.06e-3 * 1026.0 / 44.0095 / mol_scf
    y = (c - x) / 2.0                                                          # ethane
    assert 1010.0 * x + 1769.7 * y == pytest.approx(1026.0, rel=1e-9)
    assert 0.85 < x < 0.95 and 0.0 < y < 0.1 and x + y < 1.0
    # and so the same carbon the stacks burn (air.FUEL_CARBON_KG_PER_MMBTU)
    assert (x + 2 * y) * mol_scf * 12.011 / 1026.0 == pytest.approx(air.FUEL_CARBON_KG_PER_MMBTU / 1000.0, rel=2e-3)


def test_loss_is_mackays_basin_plus_alvarezs_transmission():
    assert up.LOSS["permian"] == pytest.approx((0.024 * 0.66, 0.024, 0.024 * 1.34))
    assert [up.LOSS[b][1] for b in ("us", "appalachian", "uinta")] == pytest.approx([0.016, 0.009, 0.077], rel=1e-12)
    assert up.TRANSMISSION == pytest.approx((0.023 * 1.58 / 13, 0.023 * 1.8 / 13, 0.023 * 2.15 / 13))
    f = up.factors("haynesville")
    assert f["loss_fraction"] == pytest.approx(0.009 + 0.023 * 1.8 / 13)
    L = f["loss_fraction"]
    assert f["methane_kg_per_mmbtu"] == pytest.approx(L / (1 - L) * up.CH4_KG_PER_MMBTU)


def test_water_is_raimis_by_play():
    assert up.WATER["marcellus"] == (6.1, 6.1, 23.3) and up.WATER["haynesville"] == (8.0, 9.7, 10.7)
    assert up.WATER["bakken"] == (9.1, 16.3, 16.3) and up.WATER["cumulative"] == (10.2, 15.3, 15.3)
    assert up.factors("appalachian")["water_m3_per_mmbtu"] == pytest.approx(6.1 * 1.055056 / 1000)
    assert up.factors("uinta")["water_m3_per_mmbtu"] == pytest.approx(15.3 * 1.055056 / 1000)   # no play: the six together


def test_cases_order_and_mixes():
    for b in up.BASINS:
        lo, mid, hi = (up.factors(b, c)["methane_kg_per_mmbtu"] for c in up.CASES)
        assert 0 < lo < mid < hi
        lo, mid, hi = (up.factors(b, c)["water_m3_per_mmbtu"] for c in up.CASES)
        assert 0 < lo <= mid <= hi
    m = up.factors({"permian": 0.5, "haynesville": 0.5})
    assert m["loss_fraction"] == pytest.approx((0.024 + 0.009) / 2 + up.TRANSMISSION[1])
    assert m["water_m3_per_mmbtu"] == pytest.approx((22.9 + 9.7) / 2 * 1.055056 / 1000)


@pytest.mark.parametrize("supply,case", [("marcellus", "central"), ({"permian": 0.5}, "central"),
                                         ({"permian": 1.2, "uinta": -0.2}, "central"), ("us", "worst")])
def test_bad_supply_or_case_raises(supply, case):
    with pytest.raises(ValueError):
        up.factors(supply, case)


def test_the_plants_upstream_follows_its_fuel_and_moves_nothing_else():
    base = {"technology": "cc", "design": "towers"}
    m, a = _run(base)
    _, b = _run({**base, "gas_supply": {"permian": 0.7, "haynesville": 0.3}, "upstream_case": "high"})
    for x, y in zip(a, b):
        for name in [*WATER.values(), *EMISSIONS.values(), "water_user__fuel_power", "power_plant__electric_power_output"]:
            assert x[name] == y[name], name
        mmbtu_s = x["water_user__fuel_power"] * up.MMBTU_PER_MWH / 3600.0
        assert x["gas_supply_methane__emission_rate"] == pytest.approx(mmbtu_s * up.factors()["methane_kg_per_mmbtu"], rel=1e-12)
        k = up.factors({"permian": 0.7, "haynesville": 0.3}, "high")
        assert y["gas_supply_water__consumption_volume_flux"] == pytest.approx(mmbtu_s * k["water_m3_per_mmbtu"], rel=1e-12)
    assert {m.get_var_units(n) for n, _ in UPSTREAM.values()} == {"kg s-1", "m3 s-1"}
    # upstream methane is far above the stack's own (turbines: AP-42's 8.6e-3 lb/MMBtu)
    assert a[0]["gas_supply_methane__emission_rate"] > 20 * a[0][EMISSIONS["ch4"]]
    assert np.isfinite(a[0]["gas_supply_water__consumption_volume_flux"])


def test_bad_supply_in_the_plant_raises():
    from waterledger_models.gas.bmi import GasPlantBmi
    with pytest.raises(ValueError, match="unknown gas supply"):
        GasPlantBmi().initialize({"gas_supply": "marcellus"})


def test_by_generator_from_basin_ledgers_file(tmp_path):
    p = tmp_path / "grid_generators.csv"
    cols = ["day", "date", "generator", "carrier", "bus", "basin", "plant_user", "dispatched_MWh", "electricity_MWh", "fuel_MWh",
            "fuel_mmbtu", "co2_t", "nox_t"]
    rows = [[0, "2023-01-01", "Gas A", "CCGT", "b", 1, "", 10, 10, 20, 68.24, 3.6, 0.01],
            [0, "2023-01-01", "Wind", "onwind", "b", 1, "", 5, 5, 0, 0.0, 0.0, 0.0],
            [1, "2023-01-02", "Gas A", "CCGT", "b", 1, "", 10, 10, 20, 68.24, 3.6, 0.01],
            [1, "2023-01-02", "Gas B", "OCGT", "b", 0, "", 1, 1, 3, 10.0, 0.5, 0.01]]
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)
    out = up.by_generator(p, supply="appalachian", supplies={"Gas B": "permian"})
    assert [(r["day"], r["generator"]) for r in out] == [(0, "Gas A"), (1, "Gas A"), (1, "Gas B")]
    assert out[0]["upstream_methane_t"] == pytest.approx(68.24 * up.factors("appalachian")["methane_kg_per_mmbtu"] / 1000)
    assert out[2]["upstream_water_m3"] == pytest.approx(10.0 * up.factors("permian")["water_m3_per_mmbtu"])
