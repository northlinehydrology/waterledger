"""ThermalPlantBmi (design 0026): every plant closes its energy and water balances every step, and the two are tied (latent heat to the
evaporated water at its temperature, sensible heat to the return and the pond's storage); the weather sets a tower's split; warm cooling water
costs efficiency; water limits power through the energy balance, apart from derating; the once-through limit is van Vliet et al.'s with the
efficiency held; the plant runs on the fleet's operating heat rates; and its water per MWh at the design point is reported beside tier 1's
factors, with nothing solved to meet them (Andrew, Dec 3: the balance wins)."""
import ast
import csv
import itertools
import math
import pathlib

import numpy as np
import pytest

from waterledger_models import heat_rejection as hr
from waterledger_models.datacenter.bmi import LIMIT
from waterledger_models.thermal import bmi as T
from waterledger_models.thermal import physics as tp

ROOT = pathlib.Path(__file__).resolve().parents[1]
POND = {"area_m2": 4e6, "depth_m": 4.0}
PLANTS = [(t, f, c) for t in tp.TECHNOLOGIES for f in tp.FUELS[t] for c in tp.COOLING[t]]


def _plant(t, f, c, cap=500.0, parameters=None, **cfg):
    m = T.ThermalPlantBmi()
    params = {**(POND if c == "pond" else {}), **(parameters or {})}
    m.initialize({"technology": t, "fuel": f, "cooling": c, "capacity_mw": cap, "parameters": params, **cfg})
    return m


def _step(m, **inputs):
    for k, v in inputs.items():
        m.set_value(k, np.array([float(v)]))
    m.update()
    return {k: m.get_value(k, np.empty(1))[0] for k in m.get_output_var_names()}


def _hours(n=48, seed=3):
    """Varied hours: weather, intake, dispatch, and limits that bind on some of them."""
    rng = np.random.default_rng(seed)
    for i in range(n):
        yield {T.TEMP: rng.uniform(-10, 40), T.RH: rng.uniform(15, 100), T.INTAKE_T: rng.uniform(2, 31), T.WIND: rng.uniform(1, 8),
               T.DISPATCH: rng.uniform(0, 560), T.RIVER: (rng.uniform(5, 60) if i % 3 == 0 else math.inf),
               LIMIT: (rng.uniform(0.05, 0.6) if i % 4 == 1 else math.inf),
               T.CONSUMPTION_LIMIT: (rng.uniform(0.05, 0.4) if i % 5 == 2 else math.inf), T.PERMIT: (33.0 if i % 2 else math.inf)}


def _water_temperature(m, out, inputs):
    """The temperature at which the plant's evaporation is worked, from its outputs and inputs alone."""
    p = m._p
    if p["cooling"] == "tower":
        return out["atmosphere_bottom_air__wet_bulb_temperature"] + p["approach_k"] + 0.5 * p["range_k"]
    if p["cooling"] == "pond":
        return out["water_user_return_water__temperature"]
    return inputs[T.INTAKE_T]


@pytest.mark.parametrize("plant", PLANTS, ids=["-".join(x) for x in PLANTS])
def test_both_balances_close_and_tie_every_step(plant):
    m = _plant(*plant, time_step=3600)
    for inputs in _hours():
        o = _step(m, **inputs)
        # power: the dispatch is made, curtailed or derated
        assert inputs[T.DISPATCH] == pytest.approx(o["power_plant__electric_power_output"] + o["power_plant__curtailed_electric_power"]
                                                   + o["power_plant__derated_electric_power"], abs=1e-6)
        assert o["power_plant__electric_power_output"] <= o["power_plant__available_capacity_fraction"] * 500.0 + 1e-6
        assert o["power_plant__available_capacity_fraction"] <= o["power_plant__thermal_capacity_fraction"] + 1e-12
        # energy: fuel = electricity + sensible + latent + air + stack
        fuel = o["water_user__fuel_power"]
        parts = (o["power_plant__electric_power_output"] + o["water_user__sensible_heat_to_water_power"]
                 + o["water_user__latent_heat_to_water_power"] + o["water_user__heat_to_air_power"] + o["water_user__stack_heat_power"])
        assert fuel == pytest.approx(parts, rel=1e-12, abs=1e-9)
        assert o["water_user__stack_heat_power"] >= 0 and o["water_user__latent_heat_to_water_power"] >= 0
        # water: withdrawal + gain = consumption + return + storage change
        w, g, c, r, ds = (o[f"water_user_water__{k}"] for k in ("withdrawal_volume_flux", "gain_volume_flux", "consumption_volume_flux",
                                                                "return_volume_flux", "volume_change_rate"))
        assert w + g == pytest.approx(c + r + ds, rel=1e-12, abs=1e-12)
        assert min(w, c, r) >= -1e-15 and o["water_user_water__evaporation_volume_flux"] <= c + 1e-15
        # the limits hold
        assert w <= inputs[LIMIT] * (1 + 1e-9) + 1e-12 and c <= inputs[T.CONSUMPTION_LIMIT] * (1 + 1e-9) + 1e-12
        assert w <= inputs[T.RIVER] * (1 + 1e-9) + 1e-12
        if plant[2] == "once_through" and o["power_plant__electric_power_output"] > 0:
            assert o["power_plant_outfall_water__temperature"] <= inputs[T.PERMIT] + 1e-9
        # tie 1: latent heat is the evaporated water's at its temperature
        evap = o["water_user_water__evaporation_volume_flux"]
        t_w = _water_temperature(m, o, inputs)
        assert o["water_user__latent_heat_to_water_power"] == pytest.approx(evap * 1000.0 * (2.501e6 - 2361.0 * t_w) / 1e6, rel=1e-12, abs=1e-12)
        # tie 2: sensible heat is the return's (and the pond's storage's) above the intake
        t_in = inputs[T.INTAKE_T]
        t_pond = o["water_user_return_water__temperature"]
        sensible = 1000.0 * 4186.0 * (r * (o["water_user_return_water__temperature"] - t_in) + ds * (t_pond - t_in)) / 1e6
        assert o["water_user__sensible_heat_to_water_power"] == pytest.approx(sensible, rel=1e-9, abs=1e-9)


def _rows():
    """Tier 1's technology and cooling factors as the methods script holds them (docs/methods/power_water/states.py, MK)."""
    tree = ast.parse((ROOT / "docs/methods/power_water/states.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "MK":
            return ast.literal_eval(node.value)
    raise AssertionError("no MK in states.py")


def test_tier1_factors_are_the_methods_table():
    mk = _rows()
    for key, value in tp.TIER1.items():
        assert mk[key] == value, key


def _csv(name):
    return list(csv.DictReader(open(ROOT / "docs/methods/heat_ledger" / name, encoding="utf-8")))


def test_heat_rates_are_the_fleets_2024_operating_rates():
    """physics.HEAT_RATE is fleet_heat_rates.py's table (EIA-923 2024, fuel for electricity over net generation)."""
    rows = {(r["technology"], r["fuel"]): float(r["heat_rate_btu_kwh"]) for r in _csv("fleet_heat_rates.csv")}
    assert rows == tp.HEAT_RATE


def test_nothing_is_solved_to_meet_a_published_factor():
    for plant in PLANTS:
        p = tp.parameters(*plant, 500.0, POND if plant[2] == "pond" else None)
        assert (p["evap_scale"], p["coc"], p["rise_k"]) == (1.0, tp.DEFAULTS["coc"], tp.DEFAULTS["rise_k"])
        assert p["process_gal_mwh"] == (tp.PROCESS_COAL if plant[:2] == ("steam", "coal") else 0.0)


def test_the_comparison_with_tier_1_is_the_reported_table():
    """The balance at the design point against tier 1's factors (docs/methods/heat_ledger/tier1_comparison.csv; design 0026 has what each gap
    means). Every case with a tier-1 row is in it, and a change on either side shows here."""
    table = {(r["technology"], r["fuel"], r["cooling"]): r for r in _csv("tier1_comparison.csv")}
    rows = tp.tier1_comparison()
    assert len(rows) == len(table) == 24
    for r in rows:
        t = table[(r["technology"], r["fuel"], r["cooling"])]
        for k in ("consumed", "withdrawn", "circulation", "tier1_consumed", "tier1_withdrawn"):
            assert r[k] == pytest.approx(float(t[k]), abs=0.5), k
        assert r["consumed_gap"] == pytest.approx(float(t["consumed_gap"]), abs=5e-4) and t["reason"]


def test_macknick_is_a_reference_check_with_a_reason_for_every_value_outside_it():
    """Andrew, Dec 4: Macknick et al. 2012 is a reference check on the balance, never a source. docs/methods/heat_ledger/reference_check.csv
    is the plant's reference_check(), and a balance value outside Macknick's range (plant-only, or the full value where tier 1 uses it)
    carries a stated reason."""
    table = {(r["technology"], r["fuel"], r["cooling"], r["quantity"]): r for r in _csv("reference_check.csv")}
    rows = tp.reference_check()
    assert len(rows) == len(table) == 48
    for r in rows:
        t = table[(r["technology"], r["fuel"], r["cooling"], r["quantity"])]
        for k in ("full", "plant_only", "tier1", "mk_min", "mk_median", "mk_max"):
            assert r[k] == pytest.approx(float(t[k]), abs=0.05), k
        assert (r["position"], r["full_position"]) == (t["position"], t["full_position"])
        assert (r["mk_min"], r["mk_median"], r["mk_max"]) == tuple(map(float, tp.MACKNICK[tuple(r["macknick_row"].split("/"))][r["quantity"] == "withdrawn"]))
        assert r["mk_min"] <= r["mk_median"] <= r["mk_max"]
        tier1_outside = r["full_position"] != "inside" and r["cooling"] != "pond"
        if r["position"] != "inside" or tier1_outside:
            assert t["reason"].strip(), f"outside Macknick's range with no reason: {r['technology']} {r['fuel']} {r['cooling']} {r['quantity']}"
        # like for like: only a once-through plant's consumption leaves anything out, and what it leaves out is the downstream evaporation
        if r["cooling"] == "once_through" and r["quantity"] == "consumed":
            assert r["plant_only"] == pytest.approx(tp.PROCESS_COAL if r["fuel"] == "coal" else 0.0, abs=1e-6)
        else:
            assert r["plant_only"] == r["full"]


def test_every_power_option_outside_macknicks_range_says_why():
    """Each state's coal and nuclear option (reference_check_options.csv) against the same mix of Macknick's rows: one outside names its rows."""
    rows = _csv("reference_check_options.csv")
    assert len(rows) == 2 * len(_csv_tables("state_fuel_water_2024.csv"))
    for r in rows:
        if r["position"] != "inside":
            assert r["reason"].strip(), (r["state"], r["fuel"], r["quantity"])
        assert float(r["mk_min"]) <= float(r["mk_median"]) + 0.05 <= float(r["mk_max"]) + 0.1


def test_the_reference_check_never_changes_a_number(monkeypatch):
    """Macknick's table feeds no number: the balance and its heat limit are the same with Macknick's and tier 1's published factors scaled ten
    times, and tier 1's factor for every row the balance has is the balance's (docs/methods/power_water/states.py factor)."""
    cases = {pl: tp.parameters(*pl, 500.0, POND if pl[2] == "pond" else None) for pl in PLANTS}
    before = {pl: (tp.design_water(p), tp.heat_limit(p)) for pl, p in cases.items()}
    monkeypatch.setattr(tp, "MACKNICK", {k: tuple(tuple(10 * x for x in q) for q in v) for k, v in tp.MACKNICK.items()})
    monkeypatch.setattr(tp, "TIER1", {k: tuple(10 * x for x in v) for k, v in tp.TIER1.items()})
    for pl, p in cases.items():
        assert (tp.design_water(p), tp.heat_limit(p)) == before[pl]
    monkeypatch.syspath_prepend(str(ROOT / "docs/methods/power_water"))
    import states
    for tech, (t, f) in states.THERMAL.items():
        for cool, c in states.BALANCED_COOL.items():
            d = before[(t, f, c)][0]
            assert states.factor(tech, cool) == (round(d["consumed"], 1), round(d["withdrawn"], 1)), (tech, cool)
        assert states.factor(tech, "pond") == states.MK[(tech, "pond")]        # ponds: Macknick's median, natural evaporation included


def _csv_tables(name):
    return list(csv.DictReader(open(ROOT / "packages/waterledger-data/src/waterledger_data/tables" / name, encoding="utf-8")))


def test_the_design_point_is_the_plants_own_step():
    """design_water is the BMI's step at the design point: the same water per MWh either way."""
    for plant in (("steam", "coal", "tower"), ("steam", "nuclear", "once_through"), ("cc", "gas", "pond")):
        m = _plant(*plant)
        d = m._p["design"]
        o = _step(m, **{T.DISPATCH: 500.0, T.TEMP: d["tdb"], T.RH: d["rh"], T.INTAKE_T: d["intake_c"], T.WIND: d["wind_ms"]})
        per_mwh = lambda x: x * tp.GAL_MWH / o["power_plant__electric_power_output"]      # noqa: E731
        dw = tp.design_water(m._p)
        assert per_mwh(o["water_user_water__consumption_volume_flux"]) == pytest.approx(dw["consumed"], rel=1e-9)
        assert per_mwh(o["water_user_water__withdrawal_volume_flux"]) == pytest.approx(dw["withdrawn"], rel=1e-9)


def _tower(t, rh, **cfg):
    m = _plant("steam", "nuclear", "tower", **cfg)
    return _step(m, **{T.DISPATCH: 500.0, T.TEMP: t, T.RH: rh})


def test_weather_sets_a_towers_split():
    """Hotter air, or drier at the same temperature, sends more of the heat out as evaporation and less to the air."""
    base = {"parameters": {"beta": 0.0}}      # hold the efficiency, so the split alone moves
    by_t = [_tower(t, 60, **base) for t in (0, 10, 20, 30, 38)]
    evap = [o["water_user_water__evaporation_volume_flux"] for o in by_t]
    air = [o["water_user__heat_to_air_power"] for o in by_t]
    assert all(b > a for a, b in zip(evap, evap[1:])) and all(b < a for a, b in zip(air, air[1:]))
    by_rh = [_tower(30, rh, **base)["water_user_water__evaporation_volume_flux"] for rh in (20, 40, 60, 80, 95)]
    assert all(b < a for a, b in zip(by_rh, by_rh[1:]))
    # hot, very dry air: the share passes 1, the air is cooled, heat to air is negative, and the balances still close (test above)
    assert _tower(40, 15, **base)["water_user__heat_to_air_power"] < 0


def test_the_split_runs_near_rutbergs_at_its_humidity():
    """At 60% relative humidity, where Rutberg's dry-bulb relation was fitted, the air-side balance runs 0.03-0.08 below it from 10 to 35 C
    (Rutberg's fit was for 40 C water coming in, hotter than this tower's)."""
    p = tp.parameters("steam", "nuclear", "tower", 500.0)
    for t in (10, 15, 20, 25, 30, 35):
        gap = float(hr.evaporative_ratio(t)) - tp.tower_split(float(t), 60.0, p)[0]
        assert 0.02 < gap < 0.085, t


def _once(intake, beta=None, cap=1000.0, **inputs):
    params = {} if beta is None else {"beta": beta}
    m = _plant("steam", "nuclear", "once_through", cap=cap, parameters=params)
    return _step(m, **{T.DISPATCH: cap, T.TEMP: 25.0, T.RH: 60.0, T.INTAKE_T: intake, **inputs}), m._p


def test_warm_cooling_water_costs_efficiency():
    """Warmer intake: lower efficiency, more fuel and more heat per MWh, less capacity, reported as derated, not curtailed."""
    rows = [_once(t)[0] for t in (15, 18, 21, 24)]
    out = [o["power_plant__electric_power_output"] for o in rows]
    eff = [o["power_plant__efficiency_factor"] for o in rows]
    heat = [(o["water_user__sensible_heat_to_water_power"] + o["water_user__latent_heat_to_water_power"]) / o["power_plant__electric_power_output"]
            for o in rows]
    fuel = [o["water_user__fuel_power"] / o["power_plant__electric_power_output"] for o in rows]
    assert all(b < a for a, b in zip(eff, eff[1:])) and all(b > a for a, b in zip(heat, heat[1:])) and all(b > a for a, b in zip(fuel, fuel[1:]))
    assert all(b < a for a, b in zip(out, out[1:]))
    assert all(o["power_plant__curtailed_electric_power"] == pytest.approx(0.0, abs=1e-6) for o in rows)
    assert rows[-1]["power_plant__derated_electric_power"] == pytest.approx(1000.0 * tp.BETA["nuclear"] * 9.0, rel=1e-6)
    # fuel at full output holds: the reactor's heat is the same, the output less
    assert rows[0]["water_user__fuel_power"] == pytest.approx(rows[-1]["water_user__fuel_power"], rel=1e-9)


def test_a_combined_cycle_on_a_tower_gets_no_second_water_term():
    """Its condenser follows the air, which the gas plant's wet derate already carries (nothing counted twice)."""
    m = _plant("cc", "gas", "tower")
    o = _step(m, **{T.DISPATCH: 500.0, T.TEMP: 35.0, T.RH: 50.0})
    assert o["power_plant__efficiency_factor"] == 1.0 and o["power_plant__thermal_capacity_fraction"] < 1.0


def test_water_limits_power_through_the_energy_balance():
    """River flow: available capacity falls with it, and the binding withdrawal is met exactly by the output the heat allows."""
    flows = (200.0, 40.0, 30.0, 20.0, 10.0)
    rows = [_once(20.0, **{T.RIVER: q})[0] for q in flows]
    avail = [o["power_plant__available_capacity_fraction"] for o in rows]
    assert all(b <= a for a, b in zip(avail, avail[1:])) and avail[-1] < 0.5 * avail[0]
    for q, o in zip(flows[2:], rows[2:]):
        assert o["water_user_water__withdrawal_volume_flux"] == pytest.approx(q, rel=1e-6)
        assert o["power_plant__curtailed_electric_power"] > 0
    # half the flow at a fixed rise carries half the heat, so half the output (the plant runs at a heat rate that doesn't move with load)
    assert rows[4]["power_plant__electric_power_output"] == pytest.approx(rows[3]["power_plant__electric_power_output"] / 2, rel=1e-6)


def test_a_permit_takes_capacity_to_zero_at_its_temperature():
    rows = [_once(t, **{T.PERMIT: 32.0})[0] for t in (20, 24, 28, 31, 32)]
    avail = [o["power_plant__available_capacity_fraction"] for o in rows]
    assert all(b < a for a, b in zip(avail, avail[1:])) and avail[-1] == 0.0
    assert all(o["power_plant_outfall_water__temperature"] <= 32.0 + 1e-9 for o in rows[:-1])


def test_warm_water_and_the_permit_compound():
    """With the efficiency term, warm water raises heat per MWh while the permit lowers the heat the water takes: capacity falls below the
    permit alone (the efficiency held)."""
    for t in (24.0, 28.0):
        with_term = _once(t, **{T.PERMIT: 32.0})[0]["power_plant__available_capacity_fraction"]
        held = _once(t, beta=0.0, **{T.PERMIT: 32.0})[0]["power_plant__available_capacity_fraction"]
        assert with_term < held


@pytest.mark.parametrize("beta", [0.0, None])
def test_the_once_through_limit_is_van_vliets_with_the_efficiency_held(beta):
    """van Vliet et al. 2012 SI Eq. 3b (Koch and Vogele 2009) is the water limit with the efficiency fixed: with beta 0, unlimited pumps and the
    design rise out of the way, the plant's available capacity is theirs. With beta on, it is lower by the efficiency term alone."""
    params = {"pump_margin": math.inf, "rise_k": 1e9, **({} if beta is None else {"beta": beta})}
    p = tp.parameters("steam", "nuclear", "once_through", 1000.0, params)
    heat_per_mw = tp.energy(p, 1000.0, 1.0, 1.0, 1000.0)["cooling"] / 1000.0
    for t_w, river in ((26.0, 60.0), (29.0, 60.0), (30.0, 40.0)):
        r = tp.step(p, 1000.0, tp.conditions(p, 25.0, 60.0, t_w, river=river, permit_c=32.0))
        theirs = min(tp.van_vliet_once_through(river, t_w, heat_per_mw, 32.0, math.inf), 1000.0)
        if beta == 0.0:
            assert r["available"] == pytest.approx(theirs, rel=1e-9)
        else:
            assert r["available"] < theirs


def test_miaras_efficiency_loss_is_zero_to_20c_and_grows():
    loss = tp.miara_efficiency_loss(np.array([10.0, 20.0, 20.5, 25.0, 30.0]))
    assert loss[0] == 0 and loss[1] == 0 and np.all(np.diff(loss[2:]) > 0)


def test_a_consumption_cap_on_a_tower_binds_harder_on_hot_dry_hours():
    m = _plant("steam", "nuclear", "tower")
    mild = _step(m, **{T.DISPATCH: 500.0, T.TEMP: 15.0, T.RH: 70.0, T.CONSUMPTION_LIMIT: 0.25})
    hot = _step(m, **{T.DISPATCH: 500.0, T.TEMP: 36.0, T.RH: 25.0, T.CONSUMPTION_LIMIT: 0.25})
    for o in (mild, hot):
        assert o["water_user_water__consumption_volume_flux"] == pytest.approx(0.25, rel=1e-6)
    assert hot["power_plant__electric_power_output"] < mild["power_plant__electric_power_output"]


def test_dry_cooling_loses_capacity_past_the_back_pressure_alarm():
    m = _plant("steam", "coal", "dry")
    p = m._p
    rows = [_step(m, **{T.DISPATCH: 500.0, T.TEMP: t, T.RH: 30.0}) for t in (15, 30, 38, 44)]
    thermal = [o["power_plant__thermal_capacity_fraction"] for o in rows]
    assert all(b < a for a, b in zip(thermal, thermal[1:]))
    assert all(o["power_plant__curtailed_electric_power"] == 0.0 for o in rows)        # the air's limit is derating, not a water limit
    assert p["alarm_c"] - 44.0 < p["itd_k"]
    # dry: no cooling water, only coal's scrubber and boiler water
    assert rows[-1]["water_user_water__withdrawal_volume_flux"] == pytest.approx(rows[-1]["power_plant__electric_power_output"] * tp.PROCESS_COAL
                                                                               / tp.GAL_MWH)


def test_a_pond_draws_down_under_a_limit_then_curtails():
    m = _plant("steam", "coal", "pond", parameters={"area_m2": 1e6, "depth_m": 2.0}, time_step=86400)
    v0 = m.get_value("water_user_water__volume", np.empty(1))[0]
    vols, curt = [], []
    for _ in range(100):
        o = _step(m, **{T.DISPATCH: 500.0, T.TEMP: 28.0, T.RH: 45.0, T.INTAKE_T: 22.0, LIMIT: 0.05})
        vols.append(o["water_user_water__volume"])
        curt.append(o["power_plant__curtailed_electric_power"])
    assert vols[0] < v0 and all(b <= a + 1e-6 for a, b in zip(vols, vols[1:]))
    assert vols[-1] == pytest.approx(0.3 * v0, rel=1e-6) and curt[0] == 0.0 and curt[-1] > 0
    assert o["water_user_water__withdrawal_volume_flux"] == pytest.approx(0.05, rel=1e-6)


def test_a_combustion_turbine_uses_no_water_and_sends_its_heat_up_the_stack():
    o = _step(_plant("ct", "gas", "none"), **{T.DISPATCH: 100.0, T.TEMP: 15.0, T.RH: 60.0})
    assert o["water_user_water__withdrawal_volume_flux"] == 0.0
    assert o["water_user__stack_heat_power"] > o["power_plant__electric_power_output"]


@pytest.mark.parametrize("cfg", [{"technology": "boiler"}, {"technology": "steam", "fuel": "hydrogen"}, {"technology": "ct", "cooling": "tower"},
                                 {"technology": "steam", "cooling": "pond"}, {"parameters": {"bogus": 1.0}},
                                 {"capacity_mw": 0}, {"humidity": "dew"}])
def test_bad_configurations_raise(cfg):
    with pytest.raises(ValueError):
        T.ThermalPlantBmi().initialize(cfg)


def test_every_plant_is_offered():
    assert len(PLANTS) == len(set(PLANTS)) == sum(len(tp.FUELS[t]) * len(tp.COOLING[t]) for t in tp.TECHNOLOGIES)
    assert set(itertools.chain.from_iterable(tp.COOLING.values())) == {"once_through", "tower", "pond", "dry", "none"}
