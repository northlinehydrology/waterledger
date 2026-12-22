"""CSDMS Basic Model Interface (BMI 2.0) for a new gas plant (design 0014), so a coupling framework can drive it hour by hour: set the demand it is
asked to serve and the hour's weather (and, for the lake design, the lake's surface temperature), call update(), read what it served, what it could
not, its fuel and the water it withdrew, consumed and returned, and where the return went. Outputs change only on update(), as for the other
water users' components (waterledger_models.datacenter.bmi, waterledger_models.battery.bmi).

One plant is one scalar grid point and one parameter set (the central values by default, any overridable). Every unit is up: outages are the
Monte Carlo's (gas.plant, physics.outages), not a coupled run's.

Configuration (a YAML file, or the same keys as a dict passed to initialize):
    technology: cc | ct | engine | fuel_cell        (default cc)
    design: towers | hybrid | assist | dry | lake | none   (one of physics.DESIGNS[technology]; default the technology's first)
    units: 2                                         (identical units)
    unit_mw: 300                                     (each unit's net rating at ISO, MW; default physics.UNIT_MW's, else 300: a fuel cell's 0.325)
    age_years: 4                                     (fuel cells: the plant's age, which sets its central heat rate; physics.heat_rate_for_age)
    nox: dln | water                                 (default dln; water injection for turbines)
    scr: true | false                                (selective catalytic reduction; default waterledger_models.air.default_scr: on for
                                                      turbines, off for engines; fuel cells have none)
    oxidation_catalyst: false                        (engines: cuts CO by 90%)
    emission_factors: {nox: 0.009, ...}              (a permit's own factors, lb/MMBtu, or lb/MWh for fuel cells; air.emissions)
    gas_supply: us                                   (the basin its gas comes from, or shares of several, {permian: 0.6, haynesville: 0.4};
                                                      gas.upstream.BASINS; default "us", MethaneAIR's 12 basins together)
    upstream_case: central                           (low | central | high: gas.upstream's methane and water cases [A])
    inlet_cooling: false                             (inlet evaporative cooling, turbines)
    supply: surface | ground | utility               (default utility: where its water comes from, which sets discharge's default)
    discharge: sewer | source | stream | none        (default physics.default_discharge: where the wastewater goes)
    time_step: 3600, end_time: 31536000              (seconds)
    humidity: relative | specific                    (which humidity inputs it reads; default relative)
    parameters: {coc: 4, design_db: 31.0, ...}       (overrides of the central values; hybrid and assist need design_db, the place's 0.4%
                                                      design dry-bulb, C, from its hourly record: heat_rejection.design_dry_bulb)

Variables (all on the one scalar grid point, float64):
    input   power_plant__electric_power_demand                         MW       the output asked of the plant this step [A: name]
    input   atmosphere_bottom_air__temperature                         degC
    input   atmosphere_bottom_air_water~vapor__relative_saturation     percent  (humidity: relative)
    input   atmosphere_bottom_air_water_vapor__mass_fraction           kg kg-1  (humidity: specific)
    input   atmosphere_bottom_air__pressure                            Pa       (humidity: specific)
    input   lake_water_surface__temperature                            degC     the lake design's intake, standing for it [A]
    input   atmosphere_bottom_air_flow__reference_height_speed         m s-1    wind over the lake (lake design)
    output  water_user_water__withdrawal_volume_flux                   m3 s-1
    output  water_user_water__gain_volume_flux                         m3 s-1   always 0
    output  water_user_water__consumption_volume_flux                  m3 s-1
    output  water_user_water__return_volume_flux                       m3 s-1   the two returns below together
    output  water_user_water__sewer_return_volume_flux                 m3 s-1   tower blowdown, the demineralizer's reject
    output  water_user_water__source_return_volume_flux                m3 s-1   the lake design's once-through water less its forced evaporation,
                                                                                and the wastewater with discharge: source
    output  water_user_water__stream_return_volume_flux                m3 s-1   the wastewater with discharge: stream (another surface water)
    output  power_plant__electric_power_output                         MW       net output served
    output  power_plant__unserved_electric_power                       MW       demand the available units could not carry
    output  water_user__electric_power                                 MW       the plant's own auxiliary load (from its own output)
    output  water_user__fuel_power                                     MW       gas burned, HHV
    output  atmosphere_bottom_air__wet_bulb_temperature                degC
    output  water_user_<species>__emission_rate                        kg s-1   what the stacks emit (design 0029, waterledger_models.air), for
                                                                                carbon~dioxide, methane, nitrogen~oxides (as NO2), carbon~monoxide,
                                                                                volatile~organic~compounds, particulate~matter, sulfur~dioxide and
                                                                                formaldehyde; no water number depends on them
    output  gas_supply_methane__emission_rate                          kg s-1   methane lost producing and carrying its gas (gas.upstream,
                                                                                design 0029 decision 11), in the supply basin and along the line
    output  gas_supply_water__consumption_volume_flux                  m3 s-1   water used to produce its gas, in the supply basin, not the
                                                                                campus's; neither is in the plant's own water balance
Withdrawal equals consumption plus return, and return equals the sewer's, the source's and the stream's, every step. The carbon in the
emissions equals the carbon in the fuel, every step.
"""

from waterledger_models import air
from waterledger_models import heat_rejection as hr
from waterledger_models import once_through as ot
from waterledger_models.datacenter.bmi import HUMIDITY, ScalarPointBmi, read_config
from waterledger_models.gas import physics as gp
from waterledger_models.gas import upstream
from waterledger_models.weather import relative_humidity

INPUTS = {
    "power_plant__electric_power_demand": "MW",
    "atmosphere_bottom_air__temperature": "degC",
    "atmosphere_bottom_air_water~vapor__relative_saturation": "percent",
    "atmosphere_bottom_air_water_vapor__mass_fraction": "kg kg-1",
    "atmosphere_bottom_air__pressure": "Pa",
    "lake_water_surface__temperature": "degC",
    "atmosphere_bottom_air_flow__reference_height_speed": "m s-1",
}
OUTPUTS = {
    "water_user_water__withdrawal_volume_flux": "m3 s-1",
    "water_user_water__gain_volume_flux": "m3 s-1",
    "water_user_water__consumption_volume_flux": "m3 s-1",
    "water_user_water__return_volume_flux": "m3 s-1",
    "water_user_water__sewer_return_volume_flux": "m3 s-1",
    "water_user_water__source_return_volume_flux": "m3 s-1",
    "water_user_water__stream_return_volume_flux": "m3 s-1",
    "power_plant__electric_power_output": "MW",
    "power_plant__unserved_electric_power": "MW",
    "water_user__electric_power": "MW",
    "water_user__fuel_power": "MW",
    "atmosphere_bottom_air__wet_bulb_temperature": "degC",
}
EMISSIONS = {k: f"water_user_{air.NAMES[k]}__emission_rate" for k in air.SPECIES}
OUTPUTS.update({name: "kg s-1" for name in EMISSIONS.values()})
UPSTREAM = {"methane_kg_per_mmbtu": ("gas_supply_methane__emission_rate", "kg s-1"),
            "water_m3_per_mmbtu": ("gas_supply_water__consumption_volume_flux", "m3 s-1")}
OUTPUTS.update(dict(UPSTREAM.values()))
WATER = {"withdrawn": "water_user_water__withdrawal_volume_flux", "consumed": "water_user_water__consumption_volume_flux",
         "returned": "water_user_water__return_volume_flux", "to_sewer": "water_user_water__sewer_return_volume_flux",
         "to_source": "water_user_water__source_return_volume_flux", "to_stream": "water_user_water__stream_return_volume_flux"}
TO_M3S = 1.0 / ot.GAL_M3 / 3600.0      # gallons in the hour to m3 s-1


class GasPlantBmi(ScalarPointBmi):
    """BMI 2.0 wrapper around waterledger_models.gas.physics: a new gas plant's output, fuel and water, hour by hour."""

    INPUTS = INPUTS
    OUTPUTS = OUTPUTS
    _name = "Gas plant water model"

    def __init__(self):
        super().__init__()
        self._tech, self._design, self._n_units, self._unit_mw = "cc", "towers", 2, 300.0
        self._humidity, self._inlet, self._discharge = "relative", False, "sewer"
        self._params = gp.central_parameters("cc", "towers")
        self._air = {"combustion": "dln", "scr": None, "oxidation_catalyst": False, "overrides": {}}
        self._upstream = upstream.factors()

    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        self._tech = cfg.get("technology", "cc")
        if self._tech not in gp.TECHNOLOGIES:
            raise ValueError(f"technology must be one of {gp.TECHNOLOGIES}")
        self._design = cfg.get("design", gp.DESIGNS[self._tech][0])
        nox = cfg.get("nox", "dln")
        r = gp.ranges(self._tech, self._design, nox)            # checks the design and the NOx setting
        self._humidity = cfg.get("humidity", "relative")
        if self._humidity not in HUMIDITY:
            raise ValueError(f"humidity must be one of {HUMIDITY}")
        self._n_units, self._unit_mw = int(cfg.get("units", 2)), gp.unit_mw(self._tech, cfg.get("unit_mw"))
        self._inlet = bool(cfg.get("inlet_cooling", False))
        self._discharge = cfg.get("discharge") or gp.default_discharge(self._tech, self._design, cfg.get("supply", "utility"))
        if self._discharge not in gp.DISCHARGES:
            raise ValueError(f"discharge must be one of {gp.DISCHARGES}")
        given = {k: float(v) for k, v in (cfg.get("parameters") or {}).items()}
        unknown = set(given) - set(r) - {"design_db"}
        if unknown:
            raise ValueError(f"unknown parameters: {sorted(unknown)}")
        self._params = {**gp.central_parameters(self._tech, self._design, nox, cfg.get("age_years")), **given}
        if self._design in ("hybrid", "assist") and "design_db" not in self._params:
            raise ValueError("a hybrid or assist condenser needs the place's design dry-bulb: set design_db (heat_rejection.design_dry_bulb)")
        scr = cfg.get("scr")
        if self._tech == "fuel_cell" and (scr or cfg.get("oxidation_catalyst")):
            raise ValueError("a fuel cell has no combustion: no SCR or oxidation catalyst")
        self._air = {"combustion": nox, "scr": None if scr is None else bool(scr),
                     "oxidation_catalyst": bool(cfg.get("oxidation_catalyst", False)),
                     "overrides": {k: float(v) for k, v in (cfg.get("emission_factors") or {}).items()}}
        if self._tech != "fuel_cell":
            air.factors(self._tech, nox, self._air["scr"], self._air["oxidation_catalyst"])     # checks the controls
        air.emissions(self._tech, 0.0, 0.0, **self._air)                                           # checks the overrides
        self._upstream = upstream.factors(cfg.get("gas_supply", "us"), cfg.get("upstream_case", "central"))
        self._dt = float(cfg.get("time_step", 3600.0))
        self._end = float(cfg.get("end_time", 365 * 86400.0))
        self._time = 0.0
        for v in self._values.values():
            v[:] = 0.0
        if "wind_mph" in self._params:
            self._values["atmosphere_bottom_air_flow__reference_height_speed"][0] = self._params["wind_mph"] / ot.MPH_PER_MS
        self._set.clear()

    def _compute(self):
        v = self._values
        tdb = v["atmosphere_bottom_air__temperature"].copy()
        if self._humidity == "specific":
            rh = relative_humidity(tdb, v["atmosphere_bottom_air_water_vapor__mass_fraction"], v["atmosphere_bottom_air__pressure"])
        else:
            rh = v["atmosphere_bottom_air_water~vapor__relative_saturation"].copy()
        twb = hr.wet_bulb(tdb, rh)
        lake = self._design == "lake"
        p = {**self._params, "wind_mph": float(v["atmosphere_bottom_air_flow__reference_height_speed"][0]) * ot.MPH_PER_MS} if lake else self._params
        h = gp.hourly(v["power_plant__electric_power_demand"].copy(), tdb, twb, rh, self._tech, self._design, p, self._n_units, self._unit_mw,
                      self._inlet, v["lake_water_surface__temperature"].copy() if lake else None, discharge=self._discharge)
        for key, name in WATER.items():                           # the physics gives gallons in the hour: a rate, whatever the step
            v[name][0] = h[key][0] * TO_M3S
        v["power_plant__electric_power_output"][0] = h["served"][0]
        v["power_plant__unserved_electric_power"][0] = h["unserved"][0]
        v["water_user__electric_power"][0] = h["aux"][0]
        v["water_user__fuel_power"][0] = h["fuel"][0]
        v["atmosphere_bottom_air__wet_bulb_temperature"][0] = twb[0]
        e = air.emissions(self._tech, h["fuel"][0], h["served"][0], **self._air)
        for key, name in EMISSIONS.items():
            v[name][0] = e[key]
        mmbtu_s = h["fuel"][0] * upstream.MMBTU_PER_MWH / 3600.0            # MW of fuel -> MMBtu s-1
        for key, (name, _) in UPSTREAM.items():
            v[name][0] = mmbtu_s * self._upstream[key]
