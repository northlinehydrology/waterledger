"""CSDMS Basic Model Interface (BMI 2.0) for a campus's emergency diesel engines (design 0029): its standby generators and its diesel fire
pump, run in the hours a coupler sets (their tests, or a load shed), never on price. Set the generators' electricity and the fire pump's
shaft power asked for the step, call update(), read what they made, what they couldn't, the fuel they burned and what their stacks emitted.
Outputs change only on update(), as for the other water users' components. The physics and every factor's source: diesel.physics.

One installation is one scalar grid point: `units` identical generators and `fire_pumps` identical fire pump engines. Every unit is up.

Configuration (a YAML or TOML file, or the same keys as a dict passed to initialize):
    units: 14                                  generators (0 or more)
    unit_kw: 2750                              each generator's rating, electrical kW (standby) [the study's, from its permit]
    fire_pumps: 1                              diesel fire pump engines (default 1 where fire_pump_kw is given, else 0)
    fire_pump_kw: 0                            each fire pump engine's rating, brake kW (0: none)
    model_year: null                           the engines' model year, checked against the standards' first years (physics)
    alternator_efficiency: 0.96                [A]
    heat_rate: 9387                            Btu per brake kWh, HHV (AP-42's 7,000 Btu/hp-hr)
    fuel_sulfur_ppm: 15                        by weight (40 CFR 1090.305(b))
    emission_factors: {nox: 5.9, ...}          the generators' permit factors, g/kW-hr of brake output, any species but CO2
    fire_pump_emission_factors: {nox: 3.8}     the fire pump's, the same way
    time_step: 3600, end_time: 31536000        (seconds)

Variables (all on the one scalar grid point, float64):
    input   power_plant__electric_power_demand              MW       the generators' electricity asked this step
    input   fire_pump__shaft_power_demand                   MW       the fire pump engine's shaft power asked this step [A: name]
    output  power_plant__electric_power_output              MW       the generators' electricity made
    output  power_plant__unserved_electric_power            MW       asked beyond the generators' rating
    output  fire_pump__shaft_power_output                   MW       the fire pump engine's shaft power made
    output  fire_pump__unserved_shaft_power                 MW       asked beyond the fire pumps' rating
    output  water_user__fuel_power                          MW       diesel burned, HHV, by the generators and the fire pump
    output  water_user__rejected_heat_power                 MW       fuel - electricity - shaft power: radiators, exhaust, alternators,
                                                                     all to air
    output  water_user_water__withdrawal_volume_flux        m3 s-1   0: radiator-cooled engines take no water [A]; likewise gain,
            (and gain, consumption, return)                          consumption and return
    output  water_user_<species>__emission_rate             kg s-1   every engine together (air.SPECIES: carbon~dioxide, methane,
                                                                     nitrogen~oxides as NO2, carbon~monoxide, volatile~organic~compounds,
                                                                     particulate~matter, sulfur~dioxide, formaldehyde)
    output  fire_pump_<species>__emission_rate              kg s-1   the fire pump's part of each, for a coupler that gives it its own
                                                                     stack; the generators' is the total less it
The fuel's carbon equals the carbon emitted, and fuel = electricity + shaft power + rejected heat, every step. An output's provenance is
"permit" for a species a permit's factor sets, else "model".
"""

from waterledger_models import air
from waterledger_models.datacenter.bmi import ScalarPointBmi, read_config
from waterledger_models.diesel import physics as dp

GEN_DEMAND = "power_plant__electric_power_demand"
PUMP_DEMAND = "fire_pump__shaft_power_demand"
INPUTS = {GEN_DEMAND: "MW", PUMP_DEMAND: "MW"}
WATER = ("water_user_water__withdrawal_volume_flux", "water_user_water__gain_volume_flux", "water_user_water__consumption_volume_flux",
         "water_user_water__return_volume_flux")
OUTPUTS = {
    "power_plant__electric_power_output": "MW",
    "power_plant__unserved_electric_power": "MW",
    "fire_pump__shaft_power_output": "MW",
    "fire_pump__unserved_shaft_power": "MW",
    "water_user__fuel_power": "MW",
    "water_user__rejected_heat_power": "MW",
    **{w: "m3 s-1" for w in WATER},
}
EMISSIONS = {k: f"water_user_{air.NAMES[k]}__emission_rate" for k in air.SPECIES}
FIRE_PUMP_EMISSIONS = {k: f"fire_pump_{air.NAMES[k]}__emission_rate" for k in air.SPECIES}
OUTPUTS.update({name: "kg s-1" for name in [*EMISSIONS.values(), *FIRE_PUMP_EMISSIONS.values()]})
KEYS = {"units", "unit_kw", "fire_pumps", "fire_pump_kw", "model_year", "alternator_efficiency", "heat_rate", "fuel_sulfur_ppm",
        "emission_factors", "fire_pump_emission_factors", "time_step", "end_time"}


class EmergencyDieselBmi(ScalarPointBmi):
    """BMI 2.0 wrapper around waterledger_models.diesel.physics: a campus's emergency generators and diesel fire pump, hour by hour."""

    INPUTS = INPUTS
    OUTPUTS = OUTPUTS
    _name = "Emergency diesel engines"

    def __init__(self):
        super().__init__()
        self._n_gen, self._unit_kw, self._pumps, self._pump_kw = 0, 0.0, 0, 0.0
        self._alt, self._heat_rate = dp.ALTERNATOR_EFFICIENCY, dp.HEAT_RATE
        self._gen_f, self._pump_f = {}, {}
        self._permit = set()

    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        unknown = set(cfg) - KEYS
        if unknown:
            raise ValueError(f"unknown settings: {sorted(unknown)}")
        self._n_gen = int(cfg.get("units", 0))
        self._unit_kw = float(cfg.get("unit_kw", 0.0))
        self._pump_kw = float(cfg.get("fire_pump_kw", 0.0))
        self._pumps = int(cfg.get("fire_pumps", 1 if self._pump_kw > 0 else 0))
        if self._n_gen < 0 or self._pumps < 0 or self._unit_kw < 0 or self._pump_kw < 0:
            raise ValueError("units, unit_kw, fire_pumps and fire_pump_kw are 0 or more")
        if self._n_gen and not self._unit_kw > 0 or self._pumps and not self._pump_kw > 0:
            raise ValueError("generators need unit_kw, and fire pumps fire_pump_kw, above 0")
        if not (self._n_gen or self._pumps):
            raise ValueError("no engines: give units and unit_kw, or fire_pump_kw")
        self._alt = float(cfg.get("alternator_efficiency", dp.ALTERNATOR_EFFICIENCY))
        if not 0 < self._alt <= 1:
            raise ValueError("alternator_efficiency is above 0 and at most 1")
        self._heat_rate = float(cfg.get("heat_rate", dp.HEAT_RATE))
        if not self._heat_rate > dp.BTU_PER_KWH:
            raise ValueError(f"heat_rate is Btu per brake kWh, above {dp.BTU_PER_KWH} (100% efficient)")
        sulfur = float(cfg.get("fuel_sulfur_ppm", dp.FUEL_SULFUR_PPM))
        if not sulfur >= 0:
            raise ValueError("fuel_sulfur_ppm is 0 or more")
        year = cfg.get("model_year")
        year = None if year is None else int(year)
        gen_over, pump_over = cfg.get("emission_factors") or {}, cfg.get("fire_pump_emission_factors") or {}
        self._gen_f = dp.factors("generator", self._unit_kw / self._alt, year, self._heat_rate, sulfur, gen_over) if self._n_gen else {}
        self._pump_f = dp.factors("fire_pump", self._pump_kw, year, self._heat_rate, sulfur, pump_over) if self._pumps else {}
        if gen_over and not self._n_gen or pump_over and not self._pumps:
            raise ValueError("emission factors for engines the installation doesn't have")
        self._permit = set(gen_over) | set(pump_over)
        self._dt = float(cfg.get("time_step", 3600.0))
        self._end = float(cfg.get("end_time", 365 * 86400.0))
        self._time = 0.0
        for v in self._values.values():
            v[:] = 0.0
        self._set.clear()

    def get_var_provenance(self, name):
        self._units(name)
        if name in self.INPUTS:
            return "input"
        sp = next((k for k in air.SPECIES if name in (EMISSIONS[k], FIRE_PUMP_EMISSIONS[k])), None)
        if sp is not None and sp != "co2" and sp in self._permit:
            return "permit"
        return "model"

    def _compute(self):
        v = self._values
        asked = max(float(v[GEN_DEMAND][0]), 0.0)
        pump_asked = max(float(v[PUMP_DEMAND][0]), 0.0)
        made = min(asked, self._n_gen * self._unit_kw / 1000.0)
        shaft = min(pump_asked, self._pumps * self._pump_kw / 1000.0)
        gen_brake = made / self._alt
        fuel = (gen_brake + shaft) * self._heat_rate / dp.BTU_PER_KWH
        v["power_plant__electric_power_output"][0] = made
        v["power_plant__unserved_electric_power"][0] = asked - made
        v["fire_pump__shaft_power_output"][0] = shaft
        v["fire_pump__unserved_shaft_power"][0] = pump_asked - shaft
        v["water_user__fuel_power"][0] = fuel
        v["water_user__rejected_heat_power"][0] = fuel - made - shaft
        for w in WATER:
            v[w][0] = 0.0
        gen = dp.emissions(gen_brake, self._gen_f, self._heat_rate) if self._n_gen else dict.fromkeys(air.SPECIES, 0.0)
        pump = dp.emissions(shaft, self._pump_f, self._heat_rate) if self._pumps else dict.fromkeys(air.SPECIES, 0.0)
        for k in air.SPECIES:
            v[FIRE_PUMP_EMISSIONS[k]][0] = pump[k]
            v[EMISSIONS[k]][0] = gen[k] + pump[k]
