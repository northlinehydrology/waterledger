"""CSDMS Basic Model Interface (BMI 2.0, with get_state/set_state) for a thermal power plant as a water user (design 0026): a framework sets
the plant's dispatch, its intake's flow and temperature and the weather; update() runs the step; it reads the water withdrawn, consumed and
returned, the return's temperature, the plant's heat by where it went, and the capacity the water and air leave for the next window.
waterledger_models.thermal.physics has the physics. Outputs change only on update(), as for the other water users' components.

One plant is one scalar grid point and one parameter set. Only a pond carries state from step to step (its volume); the others' steps follow
from their inputs.

Configuration (a YAML file, or the same keys as a dict passed to initialize):
    technology: steam | cc | ct | engine          (default steam)
    fuel: coal | gas | oil | nuclear              (default the technology's first: physics.FUELS)
    cooling: once_through | tower | pond | dry | none   (default the technology's first: physics.COOLING)
    capacity_mw: 500                              (net capacity at the design point, MW)
    factors: tier1 | physics                      (default tier1: water per MWh at the design point is tier 1's, physics.design_point)
    permit_temperature_c: 32                      (a discharge temperature permit, C [A]; default none; the input below can change it)
    time_step: 3600, end_time: 31536000           (seconds)
    humidity: relative | specific                 (which humidity inputs it reads; default relative)
    initial_volume_share: 1.0                     (pond: its volume at the start over its operating volume)
    parameters: {area_m2: 4.0e6, depth_m: 5, beta: 0.003, design: {tdb: 15, rh: 60, intake_c: 15}, ...}
                                                  (physics.DEFAULTS and the plant's own values; a pond needs area_m2 and depth_m)

Variables (all on the one scalar grid point, float64; [A: name] for every name not in an earlier component):
    input   power_plant__electric_power                                 MW       the dispatch: net output asked this step
    input   power_plant_intake_water__volume_flow_rate                  m3 s-1   the reach's flow at the intake; infinity (default) is not limiting
    input   power_plant_intake_water__temperature                       degC     default the design point's
    input   atmosphere_bottom_air__temperature                          degC     default the design point's
    input   atmosphere_bottom_air_water_vapor__relative_saturation      percent  (humidity: relative) default the design point's
    input   atmosphere_bottom_air_water_vapor__mass_fraction            kg kg-1  (humidity: specific)
    input   land_surface_air__pressure                                  Pa       (humidity: specific; the tower's psychrometrics) default 101325
    input   atmosphere_bottom_air_flow__speed                           m s-1    once-through and pond: wind over the water
    input   water_user_water__withdrawal_volume_flux_limit              m3 s-1   infinity (default) is none
    input   water_user_water__consumption_volume_flux_limit             m3 s-1   a cap on what is consumed (evaporation); infinity is none
    input   water_user_return_water__temperature_limit                  degC     a discharge temperature permit (once-through's outfall)
    output  water_user_water__withdrawal_volume_flux                    m3 s-1
    output  water_user_water__gain_volume_flux                          m3 s-1   always 0
    output  water_user_water__consumption_volume_flux                   m3 s-1   cooling evaporation, drift and non-cooling consumption
    output  water_user_water__evaporation_volume_flux                   m3 s-1   the cooling's evaporation alone: latent heat over rho x L(T)
    output  water_user_water__return_volume_flux                        m3 s-1
    output  water_user_water__volume                                    m3       the pond's (the storage role, design 0010); 0 for the others
    output  water_user_water__volume_change_rate                        m3 s-1
    output  water_user_return_water__temperature                        degC     the return's: blowdown at the cold water's or the pond's;
                                                                                 once-through's after the downstream evaporation booked here
    output  power_plant_outfall_water__temperature                      degC     once-through: where the return leaves the plant, the permit's
    output  power_plant_cooling_water__circulation_volume_flux          m3 s-1   through the condenser
    output  power_plant__electric_power_output                          MW       net output made
    output  power_plant__curtailed_electric_power                       MW       dispatch the water couldn't carry (a water limit bound)
    output  power_plant__derated_electric_power                         MW       dispatch above what the air, the efficiency term and dry
                                                                                 cooling's back pressure allow
    output  power_plant__available_capacity_fraction                    1        MW the plant could make this step, all limits in, over capacity
    output  power_plant__thermal_capacity_fraction                      1        the same before the water's limits
    output  power_plant__efficiency_factor                              1        the water-side efficiency over design (physics item 2)
    output  water_user__electric_power                                  MW       the auxiliary load, from its own output
    output  water_user__fuel_power                                      MW       fuel heat, HHV
    output  water_user__sensible_heat_to_water_power                    MW
    output  water_user__latent_heat_to_water_power                      MW
    output  water_user__heat_to_air_power                               MW       the cooling's heat to air and the auxiliary load's heat
    output  water_user__stack_heat_power                                MW       stack and other losses (non-cooling evaporation inside it)
    output  atmosphere_bottom_air__wet_bulb_temperature                 degC
Every step: dispatch = output + curtailed + derated; withdrawal + gain = consumption + return + volume change rate; fuel = output + sensible +
latent + heat to air + stack; latent = evaporation x 1000 x L(T); sensible = 1000 x 4186 x (return x (return temperature - intake temperature)
+ volume change rate x (pond temperature - intake temperature)).
"""
import math

import numpy as np

from waterledger_models.datacenter.bmi import HUMIDITY, LIMIT, ScalarPointBmi, read_config
from waterledger_models.thermal import physics as tp
from waterledger_models.weather import relative_humidity

DISPATCH = "power_plant__electric_power"
RIVER = "power_plant_intake_water__volume_flow_rate"
INTAKE_T = "power_plant_intake_water__temperature"
TEMP = "atmosphere_bottom_air__temperature"
RH = "atmosphere_bottom_air_water_vapor__relative_saturation"
Q = "atmosphere_bottom_air_water_vapor__mass_fraction"
PRESSURE = "land_surface_air__pressure"
WIND = "atmosphere_bottom_air_flow__speed"
CONSUMPTION_LIMIT = "water_user_water__consumption_volume_flux_limit"
PERMIT = "water_user_return_water__temperature_limit"
INPUTS = {DISPATCH: "MW", RIVER: "m3 s-1", INTAKE_T: "degC", TEMP: "degC", RH: "percent", Q: "kg kg-1", PRESSURE: "Pa", WIND: "m s-1",
          LIMIT: "m3 s-1", CONSUMPTION_LIMIT: "m3 s-1", PERMIT: "degC"}
OUTPUTS = {
    "water_user_water__withdrawal_volume_flux": "m3 s-1",
    "water_user_water__gain_volume_flux": "m3 s-1",
    "water_user_water__consumption_volume_flux": "m3 s-1",
    "water_user_water__evaporation_volume_flux": "m3 s-1",
    "water_user_water__return_volume_flux": "m3 s-1",
    "water_user_water__volume": "m3",
    "water_user_water__volume_change_rate": "m3 s-1",
    "water_user_return_water__temperature": "degC",
    "power_plant_outfall_water__temperature": "degC",
    "power_plant_cooling_water__circulation_volume_flux": "m3 s-1",
    "power_plant__electric_power_output": "MW",
    "power_plant__curtailed_electric_power": "MW",
    "power_plant__derated_electric_power": "MW",
    "power_plant__available_capacity_fraction": "1",
    "power_plant__thermal_capacity_fraction": "1",
    "power_plant__efficiency_factor": "1",
    "water_user__electric_power": "MW",
    "water_user__fuel_power": "MW",
    "water_user__sensible_heat_to_water_power": "MW",
    "water_user__latent_heat_to_water_power": "MW",
    "water_user__heat_to_air_power": "MW",
    "water_user__stack_heat_power": "MW",
    "atmosphere_bottom_air__wet_bulb_temperature": "degC",
}
# output name -> the step's term (physics.step)
TERMS = {
    "water_user_water__withdrawal_volume_flux": "withdrawal", "water_user_water__consumption_volume_flux": "consumption",
    "water_user_water__evaporation_volume_flux": "evaporation", "water_user_water__return_volume_flux": "return",
    "water_user_water__volume_change_rate": "dstorage", "water_user_return_water__temperature": "return_c",
    "power_plant_outfall_water__temperature": "outfall_c", "power_plant_cooling_water__circulation_volume_flux": "circulation",
    "power_plant__electric_power_output": "output", "power_plant__curtailed_electric_power": "curtailed",
    "power_plant__derated_electric_power": "derated", "power_plant__efficiency_factor": "eff", "water_user__electric_power": "aux",
    "water_user__fuel_power": "fuel", "water_user__sensible_heat_to_water_power": "sensible", "water_user__latent_heat_to_water_power": "latent",
    "water_user__heat_to_air_power": "heat_to_air", "water_user__stack_heat_power": "stack",
}


class ThermalPlantBmi(ScalarPointBmi):
    """BMI 2.0 wrapper around waterledger_models.thermal.physics: a thermal power plant's water, heat and available capacity, step by step."""

    INPUTS = INPUTS
    OUTPUTS = OUTPUTS
    _name = "Thermal power plant water model"
    _STATE = ("_volume",)

    def __init__(self):
        super().__init__()
        self._p = tp.parameters("steam", "coal", "tower", 500.0)
        self._humidity = "relative"
        self._volume = 0.0

    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        tech = cfg.get("technology", "steam")
        if tech not in tp.TECHNOLOGIES:
            raise ValueError(f"technology must be one of {tp.TECHNOLOGIES}")
        fuel = cfg.get("fuel", tp.FUELS[tech][0])
        cooling = cfg.get("cooling", tp.COOLING[tech][0])
        cap = float(cfg.get("capacity_mw", 500.0))
        if not cap > 0:
            raise ValueError("capacity_mw must be above 0")
        self._p = tp.parameters(tech, fuel, cooling, cap, cfg.get("parameters"), cfg.get("factors", "tier1"))
        self._humidity = cfg.get("humidity", "relative")
        if self._humidity not in HUMIDITY:
            raise ValueError(f"humidity must be one of {HUMIDITY}")
        self._dt = float(cfg.get("time_step", 3600.0))
        self._end = float(cfg.get("end_time", 365 * 86400.0))
        self._time = 0.0
        for v in self._values.values():
            v[:] = 0.0
        d = self._p["design"]
        v = self._values
        v[RIVER][0], v[LIMIT][0], v[CONSUMPTION_LIMIT][0] = math.inf, math.inf, math.inf
        v[PERMIT][0] = float(cfg.get("permit_temperature_c", math.inf))
        v[INTAKE_T][0], v[TEMP][0], v[RH][0], v[WIND][0], v[PRESSURE][0] = d["intake_c"], d["tdb"], d["rh"], self._p["wind_ms"], 101325.0
        share = float(cfg.get("initial_volume_share", 1.0))
        self._volume = share * self._p["area_m2"] * self._p["depth_m"] if cooling == "pond" else 0.0
        v["water_user_water__volume"][0] = self._volume
        self._set.clear()

    def _compute(self):
        v, p = self._values, self._p
        tdb = float(v[TEMP][0])
        pa = float(v[PRESSURE][0]) if v[PRESSURE][0] > 0 else 101325.0
        if self._humidity == "specific":
            rh = float(relative_humidity(np.array([tdb]), v[Q].copy(), np.array([pa]))[0])
        else:
            rh = float(v[RH][0])
        w = tp.conditions(p, tdb, rh, float(v[INTAKE_T][0]), river=float(v[RIVER][0]), wind_ms=float(v[WIND][0]),
                          volume=self._volume if p["cooling"] == "pond" else None, dt=self._dt, permit_c=float(v[PERMIT][0]),
                          withdrawal_limit=float(v[LIMIT][0]), consumption_limit=float(v[CONSUMPTION_LIMIT][0]), p_kpa=pa / 1000.0)
        r = tp.step(p, float(v[DISPATCH][0]), w)
        for name, key in TERMS.items():
            v[name][0] = r[key]
        v["water_user_water__gain_volume_flux"][0] = 0.0
        v["power_plant__available_capacity_fraction"][0] = r["available"] / p["capacity_mw"]
        v["power_plant__thermal_capacity_fraction"][0] = r["thermal"] / p["capacity_mw"]
        v["atmosphere_bottom_air__wet_bulb_temperature"][0] = w["twb"]
        if p["cooling"] == "pond":
            self._volume += r["dstorage"] * self._dt
        v["water_user_water__volume"][0] = self._volume
        self._step = r                     # the last step's terms, for tests and diagnostics (not state: recomputed each update)

    _NOT_SETTINGS = ScalarPointBmi._NOT_SETTINGS + ("_step",)
