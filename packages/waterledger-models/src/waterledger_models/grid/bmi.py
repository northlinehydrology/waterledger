"""CSDMS Basic Model Interface (BMI 2.0) for the grid component (design 0008): water at the power plants supplying a water
user's electricity, step by step. Couple it to any user that reports water_user__electric_power (CoolingWaterBmi does).

Configuration (a YAML file, or the same keys as a dict passed to initialize):
    table: path/to/grid_table.npz      a GridTable (waterledger_models.grid.fit) for the user's balancing authority and location
    start: "2024-07-01T00"             UTC time of the first step (sets the month and hour each step looks up)
    time_step: 3600                    seconds
    end_time: 31536000                 seconds; default one year

Variables (one scalar grid point, float64):
    input   water_user__electric_power                              MW      the user's electricity this step
    input   atmosphere_bottom_air__temperature                      degC    air temperature at the user this step
    output  power_plant_water__consumption_volume_flux              m3 s-1  water evaporated at the plants, average mix
    output  power_plant_water__withdrawal_volume_flux               m3 s-1  water taken in at the plants, average mix
    output  power_plant_water__marginal_consumption_volume_flux     m3 s-1  the same at the plants that follow added load
    output  power_plant_water__marginal_withdrawal_volume_flux      m3 s-1
    output  power_plant_water__consumption_intensity                gal MWh-1  the step's average factor, for reporting
Water at the plants is the user's electricity times the step's factor: no state carries from one step to the next.
"""
import numpy as np

from waterledger_models.datacenter.bmi import ScalarPointBmi, read_config
from waterledger_models.grid import SPECIES, EmissionTable, FuelTable, GridTable, fuel_lookup, lookup, plant_emissions

GAL_PER_M3 = 264.17205235814845

INPUTS = {"water_user__electric_power": "MW", "atmosphere_bottom_air__temperature": "degC"}
OUTPUTS = {
    "power_plant_water__consumption_volume_flux": "m3 s-1",
    "power_plant_water__withdrawal_volume_flux": "m3 s-1",
    "power_plant_water__marginal_consumption_volume_flux": "m3 s-1",
    "power_plant_water__marginal_withdrawal_volume_flux": "m3 s-1",
    "power_plant_water__consumption_intensity": "gal MWh-1",
}
_FLUX = {"consumed": "power_plant_water__consumption_volume_flux", "withdrawn": "power_plant_water__withdrawal_volume_flux",
         "marginal_consumed": "power_plant_water__marginal_consumption_volume_flux",
         "marginal_withdrawn": "power_plant_water__marginal_withdrawal_volume_flux"}


class GridWaterBmi(ScalarPointBmi):
    """BMI 2.0 wrapper around waterledger_models.grid: power plant water for a user's electricity."""

    INPUTS = INPUTS
    OUTPUTS = OUTPUTS
    _name = "Grid power plant water"

    def __init__(self):
        super().__init__()
        self._table = None
        self._start = None

    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        if "table" not in cfg:
            raise ValueError("the grid component needs a table: a GridTable file (waterledger_models.grid.fit)")
        self._table = cfg["table"] if isinstance(cfg["table"], GridTable) else GridTable.load(cfg["table"])
        if "start" not in cfg:
            raise ValueError("the grid component needs start: the UTC time of the first step")
        self._start = np.datetime64(str(cfg["start"]), "s")
        self._dt = float(cfg.get("time_step", 3600.0))
        self._end = float(cfg.get("end_time", 365 * 86400.0))
        self._time = 0.0
        for v in self._values.values():
            v[:] = 0.0
        self._set.clear()

    def _time_origin(self):
        """start, the UTC time of the first step."""
        return f"{self._start}+00:00"

    def _compute(self):
        t = (self._start + np.timedelta64(int(self._time), "s")).astype("datetime64[h]")
        month = np.array([t.astype("datetime64[M]").astype(int) % 12])
        hod = np.array([t.astype(int) % 24])
        f = lookup(self._table, month, hod, np.array([self._values["atmosphere_bottom_air__temperature"][0]]))
        mwh_per_s = self._values["water_user__electric_power"][0] / 3600.0
        for k, name in _FLUX.items():
            self._values[name][0] = mwh_per_s * float(f[k][0]) / GAL_PER_M3
        self._values["power_plant_water__consumption_intensity"][0] = float(f["consumed"][0])

    def finalize(self):
        self._table = None


NAMES = {"co2": "carbon~dioxide", "nox": "nitrogen~oxides", "so2": "sulfur~dioxide", "ch4": "methane", "n2o": "nitrous~oxide"}
EMISSION_OUTPUTS = {}
for _k in SPECIES:
    EMISSION_OUTPUTS[f"power_plant_{NAMES[_k]}__emission_rate"] = "kg s-1"
    EMISSION_OUTPUTS[f"power_plant_{NAMES[_k]}__marginal_emission_rate"] = "kg s-1"


class GridEmissionsBmi(ScalarPointBmi):
    """BMI 2.0 component for the grid's share of a user's air (design 0029, tier 1, round 2): emissions at the power plants supplying
    its electricity, step by step, the air counterpart of GridWaterBmi, so on-site generation is compared with a grid that carries
    its own emissions.

    Configuration: as GridWaterBmi, with `table` an EmissionTable file (waterledger_models.grid.fit_emissions).

    Variables (one scalar grid point, float64):
        input   water_user__electric_power                              MW      the user's electricity this step
        input   atmosphere_bottom_air__temperature                      degC    air temperature at the user this step
        output  power_plant_<species>__emission_rate                    kg s-1  at the BA's average mix, for carbon~dioxide,
                                                                                nitrogen~oxides (as NO2), sulfur~dioxide, methane, nitrous~oxide
        output  power_plant_<species>__marginal_emission_rate           kg s-1  at the plants that follow added load
    Emissions are the user's electricity times the step's rate: no state carries from one step to the next. Imports are not
    counted (the BA's own plants)."""

    INPUTS = INPUTS
    OUTPUTS = EMISSION_OUTPUTS
    _name = "Grid power plant emissions"

    def __init__(self):
        super().__init__()
        self._table = None
        self._start = None

    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        if "table" not in cfg:
            raise ValueError("the grid emissions component needs a table: an EmissionTable file (waterledger_models.grid.fit_emissions)")
        self._table = cfg["table"] if isinstance(cfg["table"], EmissionTable) else EmissionTable.load(cfg["table"])
        if set(self._table.average) != set(SPECIES):
            raise ValueError(f"the table needs every species: {SPECIES}")
        if "start" not in cfg:
            raise ValueError("the grid emissions component needs start: the UTC time of the first step")
        self._start = np.datetime64(str(cfg["start"]), "s")
        self._dt = float(cfg.get("time_step", 3600.0))
        self._end = float(cfg.get("end_time", 365 * 86400.0))
        self._time = 0.0
        for v in self._values.values():
            v[:] = 0.0
        self._set.clear()

    def _time_origin(self):
        return f"{self._start}+00:00"

    def _compute(self):
        t = (self._start + np.timedelta64(int(self._time), "s")).astype("datetime64[h]")
        month = np.array([t.astype("datetime64[M]").astype(int) % 12])
        hod = np.array([t.astype(int) % 24])
        e = plant_emissions(self._table, np.array([self._values["water_user__electric_power"][0]]), month, hod,
                            np.array([self._values["atmosphere_bottom_air__temperature"][0]]))
        for k in SPECIES:
            self._values[f"power_plant_{NAMES[k]}__emission_rate"][0] = float(e[k][0]) / 3600.0
            self._values[f"power_plant_{NAMES[k]}__marginal_emission_rate"][0] = float(e[f"marginal_{k}"][0]) / 3600.0

    def finalize(self):
        self._table = None


MMBTU_PER_MWH = 3.412142
GAS_OUTPUTS = {
    "power_plant__fuel_power": "MW",
    "power_plant__marginal_fuel_power": "MW",
    "gas_supply_water__consumption_volume_flux": "m3 s-1",
    "gas_supply_water__marginal_consumption_volume_flux": "m3 s-1",
}


class GridGasSupplyBmi(ScalarPointBmi):
    """BMI 2.0 component for the gas burned at the grid's plants for a user's electricity, and the water used to produce it (design 0014, decision 11
    as revised Dec 28, 2026), the gas counterpart of GridWaterBmi, so a campus's own gas plant (GasPlantBmi's gas_supply_water__consumption_volume_flux)
    is compared with a grid whose gas carries the same water.

    Configuration: as GridWaterBmi, with `table` a FuelTable file (waterledger_models.grid.fit_fuel), and
        gas_supply: us                 the basin the grid's gas comes from, or shares of several (gas.upstream.BASINS; default "us") [A]
        upstream_case: central         low | central | high (gas.upstream's water cases) [A]

    Variables (one scalar grid point, float64):
        input   water_user__electric_power                              MW      the user's electricity this step
        input   atmosphere_bottom_air__temperature                      degC    air temperature at the user this step
        output  power_plant__fuel_power                                 MW      gas burned for it at the BA's plants (HHV), average mix
        output  power_plant__marginal_fuel_power                        MW      the same at the plants that follow added load
        output  gas_supply_water__consumption_volume_flux               m3 s-1  water used to produce that gas, in the supply basin, average mix
        output  gas_supply_water__marginal_consumption_volume_flux      m3 s-1  the same for the marginal gas
    Neither the fuel nor its water is in the plants' own water (GridWaterBmi). No state carries from one step to the next. Imports are not counted."""

    INPUTS = INPUTS
    OUTPUTS = GAS_OUTPUTS
    _name = "Grid gas and its production water"

    def __init__(self):
        super().__init__()
        self._table = None
        self._start = None
        self._water = None

    def initialize(self, config_file=None):
        from waterledger_models.gas import upstream
        cfg = read_config(config_file)
        if "table" not in cfg:
            raise ValueError("the grid gas component needs a table: a FuelTable file (waterledger_models.grid.fit_fuel)")
        self._table = cfg["table"] if isinstance(cfg["table"], FuelTable) else FuelTable.load(cfg["table"])
        if "gas" not in self._table.average:
            raise ValueError("the table needs the gas class")
        if "start" not in cfg:
            raise ValueError("the grid gas component needs start: the UTC time of the first step")
        self._water = upstream.factors(cfg.get("gas_supply", "us"), cfg.get("upstream_case", "central"))["water_m3_per_mmbtu"]
        self._start = np.datetime64(str(cfg["start"]), "s")
        self._dt = float(cfg.get("time_step", 3600.0))
        self._end = float(cfg.get("end_time", 365 * 86400.0))
        self._time = 0.0
        for v in self._values.values():
            v[:] = 0.0
        self._set.clear()

    def _time_origin(self):
        return f"{self._start}+00:00"

    def _compute(self):
        t = (self._start + np.timedelta64(int(self._time), "s")).astype("datetime64[h]")
        month = np.array([t.astype("datetime64[M]").astype(int) % 12])
        hod = np.array([t.astype(int) % 24])
        f = fuel_lookup(self._table, month, hod, np.array([self._values["atmosphere_bottom_air__temperature"][0]]))
        mw = self._values["water_user__electric_power"][0]
        for kind, pre in (("gas", ""), ("marginal_gas", "marginal_")):
            fuel_mw = mw * float(f[kind][0]) / MMBTU_PER_MWH                 # MWh of user electricity x MMBtu/MWh -> MMBtu/h -> MW of fuel
            self._values[f"power_plant__{pre}fuel_power"][0] = fuel_mw
            self._values[f"gas_supply_water__{pre}consumption_volume_flux"][0] = fuel_mw * MMBTU_PER_MWH / 3600.0 * self._water

    def finalize(self):
        self._table = None
