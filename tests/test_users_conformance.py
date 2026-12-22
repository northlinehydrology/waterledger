"""The conformance test over every water user component, old and new, in every mode (design 0028, section 3; 0010's shared test):
every step closes water and mass, the returns by destination sum to the return, flows aren't negative, outputs are finite, the
component reports a mode and a provenance label per output, and its state carries to the bit.

Each case runs the component on synthetic weather with a limit that binds part of the time, dry mode toggled where a dry design
exists, and constituents in its intake or inflow. GridWaterBmi isn't a water user (the grid's water for a user's electricity)
and isn't here.
"""
import datetime as dt

import numpy as np
import pytest

from waterledger_models.battery.bmi import BatteryCellBmi
from waterledger_models.datacenter.bmi import CoolingWaterBmi, LakeCoolingBmi
from waterledger_models.diesel.bmi import EmergencyDieselBmi
from waterledger_models.gas.bmi import GasPlantBmi
from waterledger_models.ponds.bmi import CoolingPondBmi, TailingsPondBmi, WastewaterLagoonBmi
from waterledger_models.users import frame
from waterledger_models.users.declared import DeclaredUserBmi
from waterledger_models.users.herds import HerdBmi
from waterledger_models.users.homes import HomeWellsBmi
from waterledger_models.users.supply_system import CUSTOMER_R, CUSTOMER_W, SupplySystemBmi, standalone_totals
from waterledger_models.users.turf import TurfIrrigationBmi

HOUR, DAY = 3600.0, 86400.0
TEMP = "atmosphere_bottom_air__temperature"
RH = "atmosphere_bottom_air_water~vapor__relative_saturation"
RAIN = "atmosphere_water__precipitation_leq-volume_flux"
LAKE_T = "lake_water_surface__temperature"
DEMAND = "power_plant__electric_power_demand"
# LakeCoolingBmi reports the data center's names only: its roles, as Basin Ledger maps them (its config's variables)
LAKE_ROLES = {frame.WITHDRAWAL: "data_center_cooling_water__withdrawal_volume_flux", frame.GAIN: "data_center_cooling_water__condensate_volume_flux",
              frame.CONSUMPTION: "data_center_cooling_water__consumption_volume_flux",  # the forced evaporation, booked once (3.30.0)
              frame.RETURN: "data_center_cooling_water__return_volume_flux"}

# Where a component takes more than its limit, and why (each one a known behavior, not a balance error).
LIMIT_EXCEPTIONS = {
    # cap = limit - staff water, floored at 0 (datacenter/bmi.py): staff water is taken whatever the limit, so below the staff
    # water the withdrawal is the staff water. Its docstring says the limit includes staff water; to settle (S1 hand-over).
    CoolingWaterBmi: "staff water is taken whatever the limit",
}

START = dt.date(2021, 1, 1)
rng = np.random.default_rng(11)
DAILY_RECORD = {(START + dt.timedelta(days=i)).isoformat(): {"withdrawal_m3": w, "consumption_m3": 0.15 * w, "return_m3": w - 0.15 * w}
                for i, w in enumerate(rng.gamma(3.0, 300.0, 120)) if i % 17}
MONTHLY_RECORD = {"2021-01": 30000.0, "2021-02": 26000.0, "2021-03": float("nan"), "2021-04": 33000.0}
DECLARED = {"start_date": START.isoformat(), "rate_m3_day": 1000.0, "monthly_shape": [1, 1, 1, 1, 1.5, 2, 2, 2, 1.5, 1, 1, 1],
            "calendar": {"weekday": [1, 1, 1, 1, 1, 0.6, 0.6]}, "returns": {"sewer": 0.6, "ground": 0.25}, "consumption_fraction": 0.15,
            "product_fraction": 0.05, "constituents": {"chloride": {}, "nitrate": {"return_mg_l": {"sewer": 30, "ground": 5}}},
            "power": {"lift_m": 80}, "fuel_mw": 0.2, "return_temperature_c": 15}
STORE = {"shortage": "draw_storage", "storage": {"capacity_m3": 2500.0, "refill_m3_day": 800.0}}
TOWN = {"start_date": "2021-04-01", "people": {2020: 5000, 2022: 5400}, "sewered_share": 0.8, "latitude": 42.0,
        "commercial": {"m3_day": 300.0, "weekday": [1, 1, 1, 1, 1, 0.5, 0.5]}, "power": {"lift_m": 70},
        "residential": {"pool_share": 0.1}, "constituents": {"chloride": {}, "nitrate": {}, "iron": {}}}
TOWN_MONTHS = {"2021-04": 52000.0, "2021-05": 60000.0, "2021-06": float("nan"), "2021-07": 75000.0}
TOWN_DAYS = {(dt.date(2021, 4, 1) + dt.timedelta(days=i)).isoformat(): 1500.0 + 400 * np.sin(i / 9.0) for i in range(120) if i % 13}

HOMES = {"start_date": "2021-04-01", "people": {2020: 2400, 2022: 2500}, "latitude": 42.0, "end_time": 120 * DAY,
         "wells": {"pump_elevation_m": [90.0, 95.0, 98.0, 99.5, 101.0, 104.0], "weight": [1, 1, 2, 1, 1, 0.5]},
         "constituents": {"nitrate": {}, "chloride": {}, "iron": {}}, "power": {"lift_m": 40}, "residential": {"pool_share": 0.05}}

HERD = {"start_date": "2021-04-01", "end_time": 120 * DAY, "power": {"lift_m": 30},
        "herd": {"dairy_milking": {2020: 400, 2022: 440}, "dairy_dry": 80, "hogs": {"2021-05-01": 6000}, "layers": 20000},
        "kinds": {"dairy_milking": {"sprinkler_share": 0.5}}, "return_to": {"land": 0.8, "stream": 0.2},
        "constituents": {"chloride": {}, "nitrate": {}}}
HERD_MONTHS = {"2021-04": 2400.0, "2021-05": 3500.0, "2021-06": float("nan"), "2021-07": 4100.0}
TURF = {"start_date": "2021-04-01", "end_time": 120 * DAY, "irrigated_acres": {2020: 45, 2022: 50}, "latitude": 42.0,
        "power": {"lift_m": 70}, "constituents": {"chloride": {}}, "taw_mm": 20.0, "watering_days": [1, 1, 1, 1, 1, 0, 1]}
TURF_YEARS = {"2021": 9000.0}       # model_totals below are given by hand: the conformance weather has no standalone file

CASES = {
    "cooling towers": (CoolingWaterBmi, {"design": "towers", "it_capacity_mw": 50, "time_step": HOUR}, HOUR),
    "cooling hybrid": (CoolingWaterBmi, {"design": "hybrid", "it_capacity_mw": 50, "time_step": HOUR, "parameters": {"design_db": 33.0}}, HOUR),
    "lake cooling": (LakeCoolingBmi, {"it_capacity_mw": 50}, DAY),
    "gas plant": (GasPlantBmi, {"technology": "cc", "design": "towers", "units": 1, "unit_mw": 300, "time_step": HOUR}, HOUR),
    "emergency diesels": (EmergencyDieselBmi, {"units": 14, "unit_kw": 2750, "fire_pump_kw": 300, "time_step": HOUR}, HOUR),
    "battery plant": (BatteryCellBmi, {"design": "towers", "capacity_gwh": 10, "time_step": HOUR, "parameters": {"design_h": 70.0}}, HOUR),
    "cooling pond": (CoolingPondBmi, {"area_m2": 1e6, "depth_m": 3, "heat_mw": 100, "time_step": HOUR, "initial_temperature": 15}, HOUR),
    "tailings pond": (TailingsPondBmi, {"capacity_m3": 5e7, "capacity_area_m2": 4e6, "tailings_t_per_day": 50000, "initial_pool_m3": 1e5,
                                        "time_step": HOUR, "initial_temperature": 15}, HOUR),
    "lagoon free": (WastewaterLagoonBmi, {"cells": [21000, 21000], "start_date": "2021-02-15", "inflow_m3_day": 420, "initial_depth_m": 1.2,
                                          "latitude": 42.0, "mode": "free", "initial_concentration": {"chloride": 0.1}, "loss_per_day": {"nitrate": 0.02}}, DAY),
    "lagoon replay": (WastewaterLagoonBmi, {"cells": [21000, 21000], "start_date": "2021-02-15", "inflow_m3_day": 420, "initial_depth_m": 1.5,
                                            "latitude": 42.0, "mode": "replay", "replay": {"2021-03-02": 2000.0, "2021-03-20": 80000.0}}, DAY),
    "declared replay daily": (DeclaredUserBmi, {"start_date": START.isoformat(), "record": DAILY_RECORD, "returns": {"stream": 1.0},
                                                "constituents": {"chloride": {}}}, DAY),
    "declared replay monthly": (DeclaredUserBmi, {**DECLARED, "record": MONTHLY_RECORD, "mode": "replay", "missing": "free"}, DAY),
    "declared constrained": (DeclaredUserBmi, {**DECLARED, **STORE, "record": MONTHLY_RECORD, "mode": "constrained"}, DAY),
    "declared free": (DeclaredUserBmi, {**DECLARED, **STORE, "receives_inflow": True, "inflow_m3_day": 200.0, "outdoor_share": 0.3}, DAY),
    "declared free hourly": (DeclaredUserBmi, {**DECLARED, **STORE, "time_step": HOUR}, HOUR),
    "supply free": (SupplySystemBmi, {**TOWN, "end_time": 120 * DAY}, DAY),
    "supply free consumed": (SupplySystemBmi, {**TOWN, "outdoor_to": "consumed", "end_time": 120 * DAY}, DAY),
    "supply constrained": (SupplySystemBmi, {**TOWN, "mode": "constrained", "record": TOWN_MONTHS, "customers_in_record": True,
                                             "model_totals": standalone_totals({**TOWN, "end_time": 122 * DAY}, {}),
                                             "model_outdoor_totals": standalone_totals({**TOWN, "end_time": 122 * DAY}, {}, part="outdoor")}, DAY),
    "homes free": (HomeWellsBmi, HOMES, DAY),
    "homes free consumed": (HomeWellsBmi, {**HOMES, "outdoor_to": "consumed", "recover_m": 1.0}, DAY),
    "supply replay daily": (SupplySystemBmi, {**TOWN, "mode": "replay", "record": TOWN_DAYS, "customers_in_record": True}, DAY),
    "herd free": (HerdBmi, HERD, DAY),
    "herd constrained": (HerdBmi, {**HERD, "mode": "constrained", "record": HERD_MONTHS,
                                   "model_totals": standalone_totals({**HERD, "end_time": 122 * DAY}, {}, cls=HerdBmi)}, DAY),
    "herd replay daily": (HerdBmi, {**HERD, "mode": "replay", "record": {k: v / 2 for k, v in TOWN_DAYS.items()}, "missing": "zero"}, DAY),
    "turf free": (TurfIrrigationBmi, TURF, DAY),
    "turf free consumed": (TurfIrrigationBmi, {**TURF, "outdoor_to": "consumed", "max_mm_day": 8.0}, DAY),
    "turf constrained": (TurfIrrigationBmi, {**TURF, "mode": "constrained", "record": TURF_YEARS,
                                             "model_totals": {"2021": 6000.0}}, DAY),
    "turf replay monthly": (TurfIrrigationBmi, {**TURF, "mode": "replay", "record": TOWN_MONTHS,
                                                "model_totals": {"2021-04": 3000.0, "2021-05": 5000.0, "2021-07": 6000.0}}, DAY),
}


def drive(m, step, n):
    """Set the step's inputs: weather, a limit that binds on part of the run, dry mode where it exists, intake and inflow mass."""
    ins = set(m.get_input_var_names())
    hours = step / HOUR
    def setv(name, x):
        if name in ins:
            m.set_value(name, np.array([x], dtype=float))
    t = n * hours
    setv(TEMP, 12 + 14 * np.sin(2 * np.pi * (t / 24 - 100) / 365.25) + 6 * np.sin(2 * np.pi * (t % 24 - 9) / 24))
    setv(RH, 60 + 20 * np.sin(n / 5.0))
    setv(RAIN, 3e-8 if n % 7 == 0 else 0.0)                       # m s-1, about 2.6 mm a day
    setv(LAKE_T, 4 + 18 * max(np.sin(2 * np.pi * (t / 24 - 110) / 365.25), 0))
    setv(DEMAND, 250.0)
    w = m.get_value_ptr(frame.WITHDRAWAL)[0] if frame.WITHDRAWAL in m.get_output_var_names() else 0.0
    setv(frame.LIMIT, 0.4 * w if (n // 10) % 3 == 1 and w > 0 else (0.0 if n % 23 == 22 else np.inf))
    setv(frame.DRY_MODE, 1.0 if n % 29 == 28 else 0.0)
    setv(frame.RESTRICTION, 0.5 if (n // 15) % 2 else 0.0)
    setv(frame.INFLOW_IN, 250.0 / DAY if n % 5 else np.nan)
    setv(CUSTOMER_W, (300.0 + 2000.0 * (n % 31 == 30)) / DAY)        # a campus on the town's tap; now and then more than the town's day
    setv(CUSTOMER_R, 120.0 / DAY)
    setv(frame.WELL_HEAD, 100.0 + 4.0 * np.sin(n / 8.0))             # each well's cell head: some wells go short and dry
    for name in ins:
        if name.startswith("water_user_intake_water_") and name.endswith("__mass_concentration"):
            setv(name, 0.02 + 0.001 * (n % 7))
        if name.startswith("water_user_inflow_water_") and name.endswith("__mass_concentration"):
            setv(name, 0.05)


@pytest.mark.parametrize("case", list(CASES))
def test_every_component_closes_every_step(case):
    cls, cfg, step = CASES[case]
    m = cls()
    m.initialize(dict(cfg))
    outs = set(m.get_output_var_names())
    ins = set(m.get_input_var_names())
    assert m.get_mode() in frame.MODES
    prov = m.get_provenance()
    assert set(prov) == outs and set(prov.values()) <= set(frame.PROVENANCE)
    roles = LAKE_ROLES if cls is LakeCoolingBmi else {}
    species = frame.species_of(outs)
    stored = {sp: (m.get_value_ptr(frame.STORED_MASS.format(sp))[0] if frame.STORED_MASS.format(sp) in outs else 0.0) for sp in species}
    n_steps = 120 if step == DAY else 24 * 40
    bound = 0
    for n in range(n_steps):
        drive(m, step, n)
        m.update()
        values = {k: float(m.get_value_ptr(k)[0]) for k in outs | ins}
        assert all(np.isfinite(values[k]) or k in ins for k in outs), case

        def get(name):
            name = roles.get(name, name)
            return values.get(name, 0.0)
        scale = max(get(frame.WITHDRAWAL) + get(frame.INFLOW) + get(frame.GAIN), get(frame.CONSUMPTION) + get(frame.RETURN), 1e-12)
        assert abs(frame.water_residual(get)) <= 1e-9 * scale, (case, n, frame.water_residual(get))
        d = frame.destination_residual(get, outs)
        if d is not None:
            assert abs(d) <= 1e-9 * scale, (case, n, d)
        for name in [frame.WITHDRAWAL, frame.INFLOW, frame.GAIN, frame.CONSUMPTION, frame.RETURN, frame.UNMET, frame.PRODUCT] + \
                [frame.RETURN_TO.format(x) for x in frame.DESTINATIONS]:
            assert get(name) >= -1e-12 * scale, (case, n, name)
        if frame.PRODUCT in outs:
            assert get(frame.PRODUCT) <= get(frame.CONSUMPTION) * (1 + 1e-12) + 1e-18
        lim = values.get(frame.LIMIT, np.inf)
        if np.isfinite(lim):
            bound += 1
            if cls not in LIMIT_EXCEPTIONS:
                assert get(frame.WITHDRAWAL) <= lim * (1 + 1e-9) + 1e-15, (case, n)
        for sp in species:
            new = values.get(frame.STORED_MASS.format(sp), 0.0)
            res = frame.mass_residual(get, sp, (new - stored[sp]) / step)
            mscale = max(abs(get(frame.RETURN_MASS.format(sp))), abs(get(frame.INTAKE.format(sp)) * get(frame.WITHDRAWAL)),
                         abs(get(frame.INFLOW_CONC.format(sp)) * get(frame.INFLOW)), abs(stored[sp] - new) / step, 1e-15)
            assert abs(res) <= 1e-9 * mscale, (case, n, sp, res)
            stored[sp] = new
        if n == n_steps // 2:
            saved = m.get_state()
    assert bound > 0 or frame.LIMIT not in ins
    # the state carries to the bit
    m2 = cls()
    m2.initialize(dict(cfg))
    m2.set_state(saved)
    m3 = cls()
    m3.initialize(dict(cfg))
    m3.set_state(saved)
    for n in range(n_steps // 2 + 1, n_steps // 2 + 11):
        for x in (m2, m3):
            drive(x, step, n)
            x.update()
        assert all(m2.get_value_ptr(k).tobytes() == m3.get_value_ptr(k).tobytes() for k in outs)


def test_every_mode_is_covered():
    """The declared user, the town, the herd and turf in all three modes, the lagoon in the two it has, every other component free."""
    seen = {}
    for case, (cls, cfg, _) in CASES.items():
        m = cls()
        m.initialize(dict(cfg))
        seen.setdefault(cls.__name__, set()).add(m.get_mode())
    assert seen["DeclaredUserBmi"] == set(frame.MODES)
    assert seen["WastewaterLagoonBmi"] == {"replay", "free"}
    assert seen["SupplySystemBmi"] == set(frame.MODES)
    assert seen["HerdBmi"] == set(frame.MODES)
    assert seen["TurfIrrigationBmi"] == set(frame.MODES)
    assert {"CoolingWaterBmi", "LakeCoolingBmi", "GasPlantBmi", "EmergencyDieselBmi", "BatteryCellBmi", "CoolingPondBmi", "TailingsPondBmi"} <= set(seen)
