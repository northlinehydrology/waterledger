"""CSDMS Basic Model Interface (BMI 2.0, with get_state/set_state) for a cooling pond (design 0024, part 2): a plant's heat into a built pond,
step by step, the pond keeping its volume, temperature and dissolved mass from one step to the next. waterledger_models.ponds.physics has the
physics.

One pond is one scalar grid point. Its state carries with get_state and set_state, so a scenario can start from a warm-up's pond.

Configuration (a YAML file, or the same keys as a dict passed to initialize):
    area_m2: 2.0e6                 the pond's surface area at its operating volume, m2 (required)
    depth_m: 4.0                   its mean depth at the operating volume, m (required); the operating volume is area x depth
    heat_mw: 500                   the plant's heat into the pond, MW; or, for a data center,
    it_capacity_mw: 100            IT capacity, its heat IT x utilization x heat factor (the lake design's parameters, central values unless given)
    time_step: 3600                seconds (hourly default; daily works, the heat balance is solved implicitly)
    end_time: 31536000             seconds; default one year
    humidity: relative | specific  which humidity inputs are read (default relative)
    initial_temperature: 20        C; default the first step's air temperature
    initial_volume_share: 1.0      share of the operating volume at the start
    initial_concentration: {chloride: 0.03}     kg m-3 in the pond at the start (default 0)
    parameters: {coc: 4, seepage_mm_day: 1, max_supply_c: 35, ...}   physics.POND_PARAMETERS, and utilization and heat_factor
    latitude: 42.1, start_date: 2021-01-01   optional, together: shortwave, longwave and wind left unset (NaN, then their default) are
                                   estimated (weather.surface_weather), for a framework that gives only temperature and humidity. Without
                                   them, unset weather is 0 as before.
A heat set through set_value on water_user__waste_heat_power is used instead of heat_mw or it_capacity_mw from then on, as any input holds
until it is set again; setting it to NaN goes back to the configured heat.

Variables (one scalar grid point, float64):
    input   atmosphere_bottom_air__temperature                          degC     air temperature; rain falls at it [A]
    input   atmosphere_bottom_air_water~vapor__relative_saturation      percent  (humidity: relative)
    input   atmosphere_bottom_air_water_vapor__mass_fraction            kg kg-1  (humidity: specific)
    input   atmosphere_bottom_air__pressure                             Pa       default 101325
    input   atmosphere_bottom_air_flow__reference_height_speed          m s-1    wind at wind_height_m (default 10 m)
    input   land_surface_radiation~incoming~shortwave__energy_flux      W m-2
    input   land_surface_radiation~incoming~longwave__energy_flux       W m-2
    input   atmosphere_water__precipitation_leq-volume_flux             m s-1    rain on the pond
    input   water_user__waste_heat_power                                MW       the plant's heat; NaN (the default) is the configured heat
    input   water_user_intake_water__temperature                        degC     the makeup's temperature; NaN (the default) is the air's [A]
    input   water_user_water__withdrawal_volume_flux_limit              m3 s-1   the most makeup this step; infinity (the default) is none
    input   water_user__dry_mode_flag                                   1        1: no makeup this step (a limit of zero)
    input   water_user_intake_water_<name>__mass_concentration          kg m-3   in the makeup, for dissolved_solids, chloride, phosphorus
    output  water_user_water__withdrawal_volume_flux                    m3 s-1   makeup
    output  water_user_water__gain_volume_flux                          m3 s-1   rain on the pond
    output  water_user_water__consumption_volume_flux                   m3 s-1   the pond's evaporation, all of it (Andrew, Nov 26)
    output  water_user_water__natural_evaporation_volume_flux           m3 s-1   what the same pond with no plant heat would evaporate
    output  water_user_water__forced_evaporation_volume_flux            m3 s-1   the plant's share: the two above's difference
    output  water_user_water__return_volume_flux                        m3 s-1   the two returns below together
    output  water_user_water__stream_return_volume_flux                 m3 s-1   blowdown and spill, to a stream
    output  water_user_water__ground_return_volume_flux                 m3 s-1   seepage through the bed
    output  water_user_water__volume                                    m3       water in the pond at the step's end (the storage role, 0010)
    output  water_user_water__volume_change_rate                        m3 s-1   its change over the step
    output  water_user_return_water__temperature                        degC     the pond's temperature: the returns leave at it
    output  pond_water_surface__area                                    m2
    output  water_user__unremoved_heat_power                            MW       the plant's heat not taken: the pond below its lowest
                                                                                 workable volume
    output  water_user__setpoint_lost_time                              h        steps with the pond above the plant's highest supply
                                                                                 temperature or below its lowest volume, summed since
                                                                                 initialize
    output  water_user_return_water_<name>__mass_flux                   kg s-1   dissolved mass in the returns
    output  water_user_ground_return_water_<name>__mass_flux            kg s-1   the part of it in seepage
    output  water_user_stored_water_<name>__mass                        kg       dissolved mass in the pond
Every step: withdrawal + gain = consumption + return + volume change rate; each constituent's intake mass = its return mass + its stored
mass's change; and the pond's heat closes (physics.step's terms).
"""
import math

import numpy as np

from waterledger_models.datacenter import lake
from waterledger_models.datacenter.bmi import CONSTITUENTS, DRY_MODE, INTAKE, LIMIT, RETURN_MASS, ScalarPointBmi, read_config
from waterledger_models.ponds import lagoon, physics, tailings
from waterledger_models import weather
from waterledger_models.weather import relative_humidity

TEMP = "atmosphere_bottom_air__temperature"
RH = "atmosphere_bottom_air_water~vapor__relative_saturation"
Q = "atmosphere_bottom_air_water_vapor__mass_fraction"
PRESSURE = "atmosphere_bottom_air__pressure"
WIND = "atmosphere_bottom_air_flow__reference_height_speed"
SW = "land_surface_radiation~incoming~shortwave__energy_flux"
LW = "land_surface_radiation~incoming~longwave__energy_flux"
RAIN = "atmosphere_water__precipitation_leq-volume_flux"
MM_PER_M = 1000.0           # RAIN is m s-1 at the BMI; the pond physics takes mm s-1
HEAT = "water_user__waste_heat_power"
MAKEUP_T = "water_user_intake_water__temperature"
GROUND_MASS = "water_user_ground_return_water_{}__mass_flux"
STORED_MASS = "water_user_stored_water_{}__mass"

INPUTS = {
    TEMP: "degC", RH: "percent", Q: "kg kg-1", PRESSURE: "Pa", WIND: "m s-1", SW: "W m-2", LW: "W m-2", RAIN: "m s-1", HEAT: "MW",
    MAKEUP_T: "degC", LIMIT: "m3 s-1", DRY_MODE: "1",
    **{INTAKE.format(k): "kg m-3" for k in CONSTITUENTS},
}
OUTPUTS = {
    "water_user_water__withdrawal_volume_flux": "m3 s-1",
    "water_user_water__gain_volume_flux": "m3 s-1",
    "water_user_water__consumption_volume_flux": "m3 s-1",
    "water_user_water__natural_evaporation_volume_flux": "m3 s-1",
    "water_user_water__forced_evaporation_volume_flux": "m3 s-1",
    "water_user_water__return_volume_flux": "m3 s-1",
    "water_user_water__stream_return_volume_flux": "m3 s-1",
    "water_user_water__ground_return_volume_flux": "m3 s-1",
    "water_user_water__volume": "m3",
    "water_user_water__volume_change_rate": "m3 s-1",
    "water_user_return_water__temperature": "degC",
    "pond_water_surface__area": "m2",
    "water_user__unremoved_heat_power": "MW",
    "water_user__setpoint_lost_time": "h",
    **{RETURN_MASS.format(k): "kg s-1" for k in CONSTITUENTS},
    **{GROUND_MASS.format(k): "kg s-1" for k in CONSTITUENTS},
    **{STORED_MASS.format(k): "kg" for k in CONSTITUENTS},
}
HUMIDITY = ("relative", "specific")


def _read_place(cfg, required_start=False):
    """A pond's place and dates for the weather estimates: (latitude or None, start date ISO or None). A latitude needs a start date."""
    import datetime as dt

    lat, start = cfg.get("latitude"), cfg.get("start_date")
    if lat is not None:
        lat = float(lat)
        if not -90 < lat < 90:
            raise ValueError("latitude is in degrees north, between -90 and 90")
    if start is not None:
        start = dt.date.fromisoformat(str(start)[:10]).isoformat()
    elif lat is not None or required_start:
        raise ValueError("start_date is needed with latitude: the estimated shortwave follows the day of the year")
    return lat, start


def _surface_weather(m, air, ea_hpa):
    """The step's (shortwave, longwave, wind at its height), estimated where unset (NaN; weather.surface_weather)."""
    import datetime as dt

    latitude, start = getattr(m, "_place", (None, None))
    doy = (dt.date.fromisoformat(start) + dt.timedelta(seconds=m._time)).timetuple().tm_yday if start else 1
    v = m._values
    return weather.surface_weather(float(v[SW][0]), float(v[LW][0]), float(v[WIND][0]), air, ea_hpa, latitude, doy)


def _opt_in_place(m, cfg):
    """The cooling and tailings ponds' estimates are opt-in: with latitude and start_date their unset shortwave, longwave and wind are
    estimated; without, nothing about them changes (not even the settings a saved state is fingerprinted on)."""
    m.__dict__.pop("_place", None)
    place = _read_place(cfg)
    if place[0] is not None:
        m._place = place
        for k in (SW, LW, WIND):
            m._values[k][0] = np.nan


class CoolingPondBmi(ScalarPointBmi):
    """BMI 2.0 component for a cooling pond that keeps its volume, temperature and dissolved mass between steps (design 0024)."""

    INPUTS = INPUTS
    OUTPUTS = OUTPUTS
    _name = "Cooling pond"
    _STATE = ("_pond", "_last")

    def __init__(self):
        super().__init__()
        self._params = None
        self._heat_w = 0.0
        self._humidity = "relative"
        self._initial_t = None
        self._pond = None          # the pond's state: volume, temperature (None until the first step), mass, natural_temperature
        self._last = None          # the last step's terms, for the balances (physics.step's fluxes); None before the first step

    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        for key in ("area_m2", "depth_m"):
            if key not in cfg:
                raise ValueError(f"a cooling pond needs {key}: its surface area (m2) and mean depth (m) at the operating volume")
        area, depth = float(cfg["area_m2"]), float(cfg["depth_m"])
        if not (area > 0 and depth > 0):
            raise ValueError("a cooling pond's area and depth must be positive")
        self._humidity = cfg.get("humidity", "relative")
        if self._humidity not in HUMIDITY:
            raise ValueError(f"humidity must be one of {HUMIDITY}")
        given = {k: float(v) for k, v in (cfg.get("parameters") or {}).items()}
        lake_central = {k: (a + b) / 2 for k, (a, b) in lake.RANGES.items() if k in ("utilization", "heat_factor")}
        unknown = set(given) - set(physics.POND_PARAMETERS) - set(lake_central)
        if unknown:
            raise ValueError(f"unknown parameters: {sorted(unknown)}")
        self._params = {**physics.POND_PARAMETERS, **{k: v for k, v in given.items() if k in physics.POND_PARAMETERS},
                        "area_m2": area, "volume_m3": area * depth}
        if self._params["coc"] <= 1.0:
            raise ValueError("coc, the cycles of concentration, must be above 1")
        if "heat_mw" in cfg and "it_capacity_mw" in cfg:
            raise ValueError("give heat_mw or it_capacity_mw, not both")
        if "it_capacity_mw" in cfg:
            p = {**lake_central, **{k: v for k, v in given.items() if k in lake_central}}
            self._heat_w = float(cfg["it_capacity_mw"]) * 1e6 * p["utilization"] * p["heat_factor"]
        else:
            self._heat_w = float(cfg.get("heat_mw", 0.0)) * 1e6
        self._dt = float(cfg.get("time_step", 3600.0))
        self._end = float(cfg.get("end_time", 365 * 86400.0))
        self._time = 0.0
        t0 = cfg.get("initial_temperature")
        self._initial_t = None if t0 is None else float(t0)
        share = float(cfg.get("initial_volume_share", 1.0))
        if not 0 < share <= 1:
            raise ValueError("initial_volume_share must be in (0, 1]")
        conc = {k: float(v) for k, v in (cfg.get("initial_concentration") or {}).items()}
        if set(conc) - set(CONSTITUENTS):
            raise ValueError(f"initial_concentration takes {CONSTITUENTS}")
        v0 = share * self._params["volume_m3"]
        self._pond = {"volume": v0, "temperature": self._initial_t, "natural_temperature": self._initial_t,
                      "mass": {k: conc.get(k, 0.0) * v0 for k in CONSTITUENTS}}
        self._last = None
        for v in self._values.values():
            v[:] = 0.0
        self._values[PRESSURE][0] = 101325.0
        self._values[HEAT][0] = np.nan            # NaN: the configured heat
        self._values[MAKEUP_T][0] = np.nan
        self._values[LIMIT][0] = np.inf
        self._values["water_user_water__volume"][0] = v0
        for k in CONSTITUENTS:
            self._values[STORED_MASS.format(k)][0] = self._pond["mass"][k]
        _opt_in_place(self, cfg)
        self._set.clear()

    def _compute(self):
        v, p = self._values, self._params
        air = float(v[TEMP][0])
        pressure = float(v[PRESSURE][0])
        if self._humidity == "specific":
            rh = float(relative_humidity(v[TEMP], v[Q], v[PRESSURE])[0])
        else:
            rh = float(v[RH][0])
        ea = rh / 100.0 * float(physics._es(air))
        heat = float(v[HEAT][0])
        heat_w = self._heat_w if math.isnan(heat) else heat * 1e6
        cap = 0.0 if v[DRY_MODE][0] >= 0.5 else max(float(v[LIMIT][0]), 0.0)
        makeup_c = float(v[MAKEUP_T][0])
        sw, lw, wind = _surface_weather(self, air, ea)
        w = {"air": air, "ea": ea, "pressure_hpa": pressure / 100.0, "sw": sw, "lw": lw,
             "u2": physics.wind_at_2m(wind, p["wind_height_m"]), "rain": max(float(v[RAIN][0]) * MM_PER_M, 0.0),
             "makeup_c": air if math.isnan(makeup_c) else makeup_c,
             "conc": {k: float(v[INTAKE.format(k)][0]) for k in CONSTITUENTS}}
        s = dict(self._pond)
        if s["temperature"] is None:                     # the first step starts at the air's temperature unless one was given
            s["temperature"] = air
            s["natural_temperature"] = air
        v0 = s["volume"]
        new, f = physics.step(s, w, heat_w, cap, self._dt, p)
        self._pond = new
        self._last = {k: x for k, x in f.items() if not isinstance(x, dict)} | {"mass_in": f["mass_in"], "mass_out": f["mass_out"],
                                                                               "mass_to_ground": f["mass_to_ground"], "volume_before": v0}
        stream = f["blowdown"] + f["spill"]
        v["water_user_water__withdrawal_volume_flux"][0] = f["makeup"]
        v["water_user_water__gain_volume_flux"][0] = f["rain"]
        v["water_user_water__consumption_volume_flux"][0] = f["evaporation"]
        v["water_user_water__natural_evaporation_volume_flux"][0] = f["natural_evaporation"]
        v["water_user_water__forced_evaporation_volume_flux"][0] = f["evaporation"] - f["natural_evaporation"]
        v["water_user_water__stream_return_volume_flux"][0] = stream
        v["water_user_water__ground_return_volume_flux"][0] = f["seepage"]
        v["water_user_water__return_volume_flux"][0] = stream + f["seepage"]
        v["water_user_water__volume"][0] = new["volume"]
        v["water_user_water__volume_change_rate"][0] = (new["volume"] - v0) / self._dt
        v["water_user_return_water__temperature"][0] = new["temperature"]
        v["pond_water_surface__area"][0] = f["area"]
        v["water_user__unremoved_heat_power"][0] = f["heat_unremoved"] / 1e6
        if new["temperature"] > p["max_supply_c"] or not f["running"]:
            v["water_user__setpoint_lost_time"][0] += self._dt / 3600.0
        for k in CONSTITUENTS:
            v[RETURN_MASS.format(k)][0] = f["mass_out"][k]
            v[GROUND_MASS.format(k)][0] = f["mass_to_ground"][k]
            v[STORED_MASS.format(k)][0] = new["mass"][k]

    def finalize(self):
        pass


# A tailings pond (design 0025).
SOLIDS = "water_user_tailings__mass_flux"
LOCKED_MASS = "water_user_tailings_water_{}__mass_flux"

TAILINGS_INPUTS = {
    TEMP: "degC", RH: "percent", Q: "kg kg-1", PRESSURE: "Pa", WIND: "m s-1", SW: "W m-2", LW: "W m-2", RAIN: "m s-1",
    SOLIDS: "kg s-1", LIMIT: "m3 s-1", DRY_MODE: "1",
    **{INTAKE.format(k): "kg m-3" for k in CONSTITUENTS},
}
TAILINGS_OUTPUTS = {
    "water_user_water__withdrawal_volume_flux": "m3 s-1",
    "water_user_water__gain_volume_flux": "m3 s-1",
    "water_user_water__consumption_volume_flux": "m3 s-1",
    "water_user_water__evaporation_volume_flux": "m3 s-1",
    "water_user_water__entrained_volume_flux": "m3 s-1",
    "water_user_water__demand_volume_flux": "m3 s-1",
    "water_user_water__reclaim_volume_flux": "m3 s-1",
    "water_user_water__unmet_demand_volume_flux": "m3 s-1",
    "water_user_water__return_volume_flux": "m3 s-1",
    "water_user_water__stream_return_volume_flux": "m3 s-1",
    "water_user_water__ground_return_volume_flux": "m3 s-1",
    "water_user_water__volume": "m3",
    "water_user_water__volume_change_rate": "m3 s-1",
    "water_user_water__freeboard_used_volume": "m3",
    "water_user_tailings__volume": "m3",
    "water_user_processed_tailings__mass_flux": "kg s-1",
    "water_user_return_water__temperature": "degC",
    "pond_water_surface__area": "m2",
    "water_user__lost_production_time": "h",
    **{RETURN_MASS.format(k): "kg s-1" for k in CONSTITUENTS},
    **{GROUND_MASS.format(k): "kg s-1" for k in CONSTITUENTS},
    **{LOCKED_MASS.format(k): "kg s-1" for k in CONSTITUENTS},
    **{STORED_MASS.format(k): "kg" for k in CONSTITUENTS},
}


class TailingsPondBmi(ScalarPointBmi):
    """BMI 2.0 component for a tailings pond and the mill's water around it, keeping the pool's volume, temperature and dissolved mass and
    the tailings' volume between steps (design 0025).

    One impoundment is one scalar grid point. Its state carries with get_state and set_state.

    Configuration (a YAML file, or the same keys as a dict passed to initialize):
        capacity_m3: 5.0e7             the impoundment's volume to its maximum operating level, m3 (required)
        capacity_area_m2: 4.0e6        its surface area at that level, m2 (required)
        tailings_t_per_day: 50000      tailings solids the mill sends at full throughput, t a day (required)
        initial_pool_m3: 2.0e6         the pool's volume at the start, m3 (required)
        initial_tailings_m3: 0         tailings already in the impoundment, m3
        min_pool_m3: 5.0e5             the reclaim can't draw the pool below this, m3 (default a quarter of the initial pool) [A]
        reclaim_max_m3_s: .inf         the reclaim pumps' capacity, m3 s-1 (default none)
        catchment_m2: 0                land outside the impoundment draining to the pool, m2
        discharge: release | zero      above the operating capacity: release to a stream (default), or hold to the crest
        solids_release: {dissolved_solids: 0.1}   kg each constituent the solids release into the water per tonne [A]
        time_step: 3600                seconds (hourly default; daily works)
        end_time: 31536000             seconds; default one year
        humidity: relative | specific  which humidity inputs are read (default relative)
        initial_temperature: 15        C; default the first step's air temperature
        initial_concentration: {dissolved_solids: 2.0}   kg m-3 in the pool at the start (default 0)
        parameters: {solids_share: 0.35, dry_density_t_m3: 1.4, ...}   tailings.TAILINGS_PARAMETERS
        latitude: 42.1, start_date: 2021-01-01   optional, together: unset shortwave, longwave and wind estimated, as CoolingPondBmi
    A solids rate set through set_value on water_user_tailings__mass_flux is used instead of tailings_t_per_day until it is set again;
    NaN (the default) goes back to the configured rate. A scenario's schedules (Basin Ledger) set it to slow or stop the mill.

    Variables (one scalar grid point, float64), beside the weather inputs CoolingPondBmi reads:
        input   water_user_tailings__mass_flux                    kg s-1   the mill's tailings solids at full throughput; NaN is the configured
        input   water_user_water__withdrawal_volume_flux_limit    m3 s-1   the most makeup this step; infinity (the default) is none
        input   water_user__dry_mode_flag                         1        1: no makeup this step (a limit of zero)
        input   water_user_intake_water_<name>__mass_concentration   kg m-3   in the makeup
        output  water_user_water__withdrawal_volume_flux          m3 s-1   the mill's makeup from its source
        output  water_user_water__gain_volume_flux                m3 s-1   rain on the pool, runoff from the beach and catchment, the ore's moisture
        output  water_user_water__consumption_volume_flux         m3 s-1   evaporation, the water locked in the tailings and the mill's other use
        output  water_user_water__evaporation_volume_flux         m3 s-1   the pool's evaporation
        output  water_user_water__entrained_volume_flux           m3 s-1   water locked in the settled tailings' pores (Andrew, Nov 26: consumption)
        output  water_user_water__demand_volume_flux              m3 s-1   the mill's water at full throughput, less the ore's moisture
        output  water_user_water__reclaim_volume_flux             m3 s-1   water pumped from the pool to the mill
        output  water_user_water__unmet_demand_volume_flux        m3 s-1   the demand neither reclaim nor makeup could meet
        output  water_user_water__return_volume_flux              m3 s-1   the two returns below together
        output  water_user_water__stream_return_volume_flux       m3 s-1   release above the operating capacity (or the crest)
        output  water_user_water__ground_return_volume_flux       m3 s-1   seepage under the pool
        output  water_user_water__volume                          m3       the pool at the step's end (the storage role, 0010)
        output  water_user_water__volume_change_rate              m3 s-1   its change over the step
        output  water_user_water__freeboard_used_volume           m3       with zero discharge: the pool held above the operating capacity
        output  water_user_tailings__volume                       m3       the settled tailings in the impoundment
        output  water_user_processed_tailings__mass_flux          kg s-1   the solids the mill processed on the water it had
        output  water_user_return_water__temperature              degC     the pool's temperature
        output  pond_water_surface__area                          m2       the pool's
        output  water_user__lost_production_time                  h        the mill's hours lost to unmet water, summed since initialize
        output  water_user_return_water_<name>__mass_flux         kg s-1   dissolved mass in the returns
        output  water_user_ground_return_water_<name>__mass_flux  kg s-1   the part of it in seepage
        output  water_user_tailings_water_<name>__mass_flux       kg s-1   dissolved mass locked in the tailings and lost with the mill's other use
        output  water_user_stored_water_<name>__mass              kg       dissolved mass in the pool
    Every step: withdrawal + gain = consumption + return + volume change rate; each constituent's mass in (the makeup's and the solids'
    release) = its return mass + its locked mass + its stored mass's change; and the pool's heat closes (tailings.step's terms).
    """

    INPUTS = TAILINGS_INPUTS
    OUTPUTS = TAILINGS_OUTPUTS
    _name = "Tailings pond"
    _STATE = ("_pond", "_last")

    def __init__(self):
        super().__init__()
        self._params = None
        self._solids_t_s = 0.0
        self._humidity = "relative"
        self._release = {}
        self._pond = None          # pool (m3), tailings (m3), temperature (None until the first step), mass {constituent: kg}
        self._last = None          # the last step's terms (tailings.step's fluxes); None before the first step

    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        for key in ("capacity_m3", "capacity_area_m2", "tailings_t_per_day", "initial_pool_m3"):
            if key not in cfg:
                raise ValueError(f"a tailings pond needs {key}")
        self._humidity = cfg.get("humidity", "relative")
        if self._humidity not in HUMIDITY:
            raise ValueError(f"humidity must be one of {HUMIDITY}")
        given = {k: float(v) for k, v in (cfg.get("parameters") or {}).items()}
        unknown = set(given) - set(tailings.TAILINGS_PARAMETERS)
        if unknown:
            raise ValueError(f"unknown parameters: {sorted(unknown)}")
        pool0 = float(cfg["initial_pool_m3"])
        if not pool0 > 0:
            raise ValueError("initial_pool_m3 must be positive")
        self._params = {**tailings.TAILINGS_PARAMETERS, **given,
                        "capacity_m3": float(cfg["capacity_m3"]), "capacity_area_m2": float(cfg["capacity_area_m2"]),
                        "min_pool_m3": float(cfg.get("min_pool_m3", 0.25 * pool0)),
                        "reclaim_max_m3_s": float(cfg.get("reclaim_max_m3_s", math.inf)),
                        "catchment_m2": float(cfg.get("catchment_m2", 0.0)), "discharge": str(cfg.get("discharge", "release"))}
        tailings.check(self._params)
        rate = float(cfg["tailings_t_per_day"])
        if not rate >= 0:
            raise ValueError("tailings_t_per_day can't be negative")
        self._solids_t_s = rate / 86400.0
        self._release = {k: float(v) for k, v in (cfg.get("solids_release") or {}).items()}
        conc = {k: float(v) for k, v in (cfg.get("initial_concentration") or {}).items()}
        for name, d in (("solids_release", self._release), ("initial_concentration", conc)):
            if set(d) - set(CONSTITUENTS):
                raise ValueError(f"{name} takes {CONSTITUENTS}")
        d0 = float(cfg.get("initial_tailings_m3", 0.0))
        if not 0 <= d0 < self._params["capacity_m3"]:
            raise ValueError("initial_tailings_m3 must be at least 0 and below capacity_m3")
        if pool0 + d0 > self._params["capacity_m3"] * (1.0 + (self._params["freeboard_share"] if self._params["discharge"] == "zero" else 0.0)):
            raise ValueError("the initial pool and tailings are more than the impoundment holds")
        self._dt = float(cfg.get("time_step", 3600.0))
        self._end = float(cfg.get("end_time", 365 * 86400.0))
        self._time = 0.0
        t0 = cfg.get("initial_temperature")
        self._pond = {"pool": pool0, "tailings": d0, "temperature": None if t0 is None else float(t0),
                      "mass": {k: conc.get(k, 0.0) * pool0 for k in CONSTITUENTS}}
        self._last = None
        for v in self._values.values():
            v[:] = 0.0
        self._values[PRESSURE][0] = 101325.0
        self._values[SOLIDS][0] = np.nan          # NaN: the configured rate
        self._values[LIMIT][0] = np.inf
        self._values["water_user_water__volume"][0] = pool0
        self._values["water_user_tailings__volume"][0] = d0
        for k in CONSTITUENTS:
            self._values[STORED_MASS.format(k)][0] = self._pond["mass"][k]
        _opt_in_place(self, cfg)
        self._set.clear()

    def _compute(self):
        v, p = self._values, self._params
        air = float(v[TEMP][0])
        if self._humidity == "specific":
            rh = float(relative_humidity(v[TEMP], v[Q], v[PRESSURE])[0])
        else:
            rh = float(v[RH][0])
        given = float(v[SOLIDS][0])
        solids = self._solids_t_s if math.isnan(given) else max(given, 0.0) / 1000.0
        cap = 0.0 if v[DRY_MODE][0] >= 0.5 else max(float(v[LIMIT][0]), 0.0)
        ea = rh / 100.0 * float(physics._es(air))
        sw, lw, wind = _surface_weather(self, air, ea)
        w = {"air": air, "ea": ea, "pressure_hpa": float(v[PRESSURE][0]) / 100.0, "sw": sw, "lw": lw,
             "u2": physics.wind_at_2m(wind, p["wind_height_m"]), "rain": max(float(v[RAIN][0]) * MM_PER_M, 0.0),
             "conc": {k: float(v[INTAKE.format(k)][0]) for k in CONSTITUENTS}, "release": self._release}
        s = dict(self._pond)
        if s["temperature"] is None:                     # the first step starts at the air's temperature unless one was given
            s["temperature"] = air
        v0 = s["pool"]
        new, f = tailings.step(s, w, solids, cap, self._dt, p)
        self._pond = new
        self._last = {k: x for k, x in f.items() if not isinstance(x, dict)} | {
            k: f[k] for k in ("mass_in", "mass_out", "mass_to_ground", "mass_locked")} | {"volume_before": v0}
        v["water_user_water__withdrawal_volume_flux"][0] = f["makeup"]
        v["water_user_water__gain_volume_flux"][0] = f["rain"] + f["runoff"] + f["ore"]
        v["water_user_water__consumption_volume_flux"][0] = f["evaporation"] + f["locked"] + f["mill_other"]
        v["water_user_water__evaporation_volume_flux"][0] = f["evaporation"]
        v["water_user_water__entrained_volume_flux"][0] = f["locked"]
        v["water_user_water__demand_volume_flux"][0] = f["demand"]
        v["water_user_water__reclaim_volume_flux"][0] = f["reclaim"]
        v["water_user_water__unmet_demand_volume_flux"][0] = f["unmet"]
        v["water_user_water__stream_return_volume_flux"][0] = f["release"]
        v["water_user_water__ground_return_volume_flux"][0] = f["seepage"]
        v["water_user_water__return_volume_flux"][0] = f["release"] + f["seepage"]
        v["water_user_water__volume"][0] = new["pool"]
        v["water_user_water__volume_change_rate"][0] = (new["pool"] - v0) / self._dt
        v["water_user_water__freeboard_used_volume"][0] = f["freeboard_used"]
        v["water_user_tailings__volume"][0] = new["tailings"]
        v["water_user_processed_tailings__mass_flux"][0] = f["solids"] * 1000.0
        v["water_user_return_water__temperature"][0] = new["temperature"]
        v["pond_water_surface__area"][0] = f["area"]
        v["water_user__lost_production_time"][0] += self._dt / 3600.0 * (1.0 - f["share"])
        for k in CONSTITUENTS:
            v[RETURN_MASS.format(k)][0] = f["mass_out"][k]
            v[GROUND_MASS.format(k)][0] = f["mass_to_ground"][k]
            v[LOCKED_MASS.format(k)][0] = f["mass_locked"][k]
            v[STORED_MASS.format(k)][0] = new["mass"][k]

    def finalize(self):
        pass


# A wastewater stabilization lagoon (design 0027).
LAGOON_CONSTITUENTS = ("chloride", "nitrate", "phosphorus", "dissolved_solids")
INFLOW = "water_user_inflow_water__volume_flux"
INFLOW_T = "water_user_inflow_water__temperature"
INFLOW_CONC = "water_user_inflow_water_{}__mass_concentration"
DISCHARGE_SCHEDULE = "water_user_discharge_water__volume_flux_schedule"
DISCHARGE_LIMIT = "water_user_water__discharge_volume_flux_limit"
STREAM_MASS = "water_user_stream_return_water_{}__mass_flux"
TRANSFORMED_MASS = "water_user_transformed_water_{}__mass_flux"

LAGOON_INPUTS = {
    TEMP: "degC", RH: "percent", Q: "kg kg-1", PRESSURE: "Pa", WIND: "m s-1", SW: "W m-2", LW: "W m-2", RAIN: "m s-1",
    INFLOW: "m3 s-1", INFLOW_T: "degC", DISCHARGE_SCHEDULE: "m3 s-1", DISCHARGE_LIMIT: "m3 s-1",
    **{INFLOW_CONC.format(k): "kg m-3" for k in LAGOON_CONSTITUENTS},
}
LAGOON_OUTPUTS = {
    "water_user_water__inflow_volume_flux": "m3 s-1",
    "water_user_water__withdrawal_volume_flux": "m3 s-1",
    "water_user_water__gain_volume_flux": "m3 s-1",
    "water_user_water__consumption_volume_flux": "m3 s-1",
    "water_user_water__evaporation_volume_flux": "m3 s-1",
    "water_user_water__return_volume_flux": "m3 s-1",
    "water_user_water__stream_return_volume_flux": "m3 s-1",
    "water_user_water__discharge_volume_flux": "m3 s-1",
    "water_user_water__overflow_volume_flux": "m3 s-1",
    "water_user_water__ground_return_volume_flux": "m3 s-1",
    "water_user_water__unmet_discharge_volume_flux": "m3 s-1",
    "water_user_water__volume": "m3",
    "water_user_water__volume_change_rate": "m3 s-1",
    "water_user_water__freeboard_used_volume": "m3",
    "water_user_discharge_cell_water__depth": "m",
    "water_user__discharge_window_flag": "1",
    "water_user_return_water__temperature": "degC",
    "pond_water_surface__area": "m2",
    **{RETURN_MASS.format(k): "kg s-1" for k in LAGOON_CONSTITUENTS},
    **{STREAM_MASS.format(k): "kg s-1" for k in LAGOON_CONSTITUENTS},
    **{GROUND_MASS.format(k): "kg s-1" for k in LAGOON_CONSTITUENTS},
    **{TRANSFORMED_MASS.format(k): "kg s-1" for k in LAGOON_CONSTITUENTS},
    **{STORED_MASS.format(k): "kg" for k in LAGOON_CONSTITUENTS},
}
MGD_M3_DAY = 3785.411784                    # m3 a day in one million US gallons a day


def read_replay(replay, start):
    """A dated discharge series: a CSV path (columns date and discharge_m3_day or discharge_mgd; a day not listed discharges nothing) or a
    dict {date: m3 a day}. Returned as {YYYY-MM-DD: m3 a day}, sorted, for days from the start on."""
    import csv
    import datetime as dt

    if isinstance(replay, dict):
        rows = {str(k)[:10]: float(x) for k, x in replay.items()}
    else:
        rows = {}
        with open(replay, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if "discharge_m3_day" in r:
                    x = float(r["discharge_m3_day"] or 0.0)
                elif "discharge_mgd" in r:
                    x = float(r["discharge_mgd"] or 0.0) * MGD_M3_DAY
                else:
                    raise ValueError(f"{replay}: a replay needs columns date and discharge_m3_day (or discharge_mgd)")
                rows[str(r["date"])[:10]] = x
    for k, x in rows.items():
        dt.date.fromisoformat(k)
        if not x >= 0:
            raise ValueError(f"replay: a discharge on {k} is negative or missing")
    return {k: rows[k] for k in sorted(rows) if k >= start}


class WastewaterLagoonBmi(ScalarPointBmi):
    """BMI 2.0 component for a wastewater stabilization lagoon: a town's sewage held in cells in series and discharged in the permit's
    windows (or on a replayed dated series), keeping each cell's volume and dissolved mass and the water's temperature between steps
    (design 0027). waterledger_models.ponds.lagoon has the physics.

    One lagoon system (all its cells) is one scalar grid point. Its state carries with get_state and set_state.

    Configuration (a YAML file, or the same keys as a dict passed to initialize):
        cells: [35000, 36000]          each cell's surface area at its highest operating depth, m2, in series from the one the sewer
                                       fills (required); or dicts {area_m2, max_depth_m, min_depth_m, freeboard_m} to set a cell's own
        start_date: 2015-01-01         the date at time 0 (required: the windows and the replay are dated)
        latitude: 42.1                 degrees north: the shortwave fallback's sun (needed only if shortwave isn't set)
        inflow_m3_day: 600             the sewage, m3 a day, unless set each step (default 0)
        discharge: permit | replay     the permit's windows (default), or a dated series
        mode: free | replay            the same as the frame's mode (design 0028): free is permit, replay is replay; constrained
                                       doesn't apply (a lagoon's record is its discharges, not a total to hold)
        windows: [[03-01, 05-31], [10-01, 12-31]]   the discharge windows, MM-DD, both days included (default lagoon.PERMIT_WINDOWS)
        replay: dmr_discharge.csv      with discharge: replay, the dated series (date, discharge_m3_day or discharge_mgd), or a dict
        initial_depth_m: 0.61          each cell's depth at the start, one number or one per cell (default the lowest operating depth)
        initial_temperature: 10        C; default the first step's air temperature
        initial_concentration: {chloride: 0.1}   kg m-3 in every cell at the start (default 0)
        loss_per_day: {nitrate: 0.02}  first-order loss in the cells, d-1 [A] (default 0: carried by volume)
        time_step: 86400               seconds (daily default)
        end_time: 31536000             seconds; default one year
        humidity: relative | specific  which humidity inputs are read (default relative)
        parameters: {seepage_mm_day: 0.47, drawdown_m_day: 0.3, ...}   lagoon.LAGOON_PARAMETERS
    The sewage set through set_value on water_user_inflow_water__volume_flux is used instead of inflow_m3_day until it is set again; NaN
    (the default) goes back to the configured flow. A discharge set on water_user_discharge_water__volume_flux_schedule is that step's
    discharge wanted, in either mode, until set again; NaN (the default) is the mode's own rule.

    Weather a framework doesn't set (Basin Ledger's user forcing gives air temperature and humidity only) falls back, so the energy balance
    and its evaporation stay sane on temperature and humidity alone [A]:
        shortwave   NaN (the default): weather.estimated_shortwave, half the extraterrestrial (FAO-56 eq. 21 and 35) at `latitude`
        longwave    NaN (the default): weather.estimated_longwave, Brutsaert's clear sky from the air's temperature and humidity, raised for
                    the cloud the day's shortwave implies (Crawford and Duchon 1999; a third cloud without a latitude)
        wind        NaN (the default): 3 m s-1 at wind_height_m
        pressure    101325 Pa by default
        precipitation  0 by default: no gain. A study should set it; without it the lagoon gets no rain and its net loss is overstated.

    Variables (one scalar grid point, float64), beside the weather inputs CoolingPondBmi reads:
        input   water_user_inflow_water__volume_flux              m3 s-1   the sewage the town's utility sends; NaN is the configured flow
        input   shortwave, longwave and wind                       as CoolingPondBmi's; NaN (the default) is the fallback above
        input   water_user_inflow_water__temperature              degC     the sewage's temperature; NaN (the default) is the air's [A]
        input   water_user_inflow_water_<name>__mass_concentration   kg m-3   in the sewage: chloride, nitrate, phosphorus, dissolved_solids
        input   water_user_discharge_water__volume_flux_schedule  m3 s-1   the step's discharge (a replay driven from outside); NaN: the mode's
        input   water_user_water__discharge_volume_flux_limit     m3 s-1   the most discharge this step (a stream's dilution); infinity is none
        output  water_user_water__inflow_volume_flux              m3 s-1   the sewage taken in (received from the utility, not withdrawn)
        output  water_user_water__withdrawal_volume_flux          m3 s-1   0: the lagoon draws on no source
        output  water_user_water__gain_volume_flux                m3 s-1   precipitation on the cells
        output  water_user_water__consumption_volume_flux         m3 s-1   evaporation from the cells
        output  water_user_water__evaporation_volume_flux         m3 s-1   the same
        output  water_user_water__return_volume_flux              m3 s-1   the two returns below together
        output  water_user_water__stream_return_volume_flux       m3 s-1   discharge and overflow, to the outfall's stream
        output  water_user_water__discharge_volume_flux           m3 s-1   the permitted (or replayed) discharge
        output  water_user_water__overflow_volume_flux            m3 s-1   water above the last cell's dike top (not permitted)
        output  water_user_water__ground_return_volume_flux       m3 s-1   seepage through the cells' bottoms, to the aquifer
        output  water_user_water__unmet_discharge_volume_flux     m3 s-1   a set or replayed discharge the cells couldn't supply
        output  water_user_water__volume                          m3       in all the cells at the step's end (the storage role, 0010)
        output  water_user_water__volume_change_rate              m3 s-1   its change over the step
        output  water_user_water__freeboard_used_volume           m3       the last cell above its highest operating depth
        output  water_user_discharge_cell_water__depth            m        the last cell's depth at the step's end
        output  water_user__discharge_window_flag                 1        1 on a step that starts inside a discharge window
        output  water_user_return_water__temperature              degC     the water's temperature: the returns leave at it
        output  pond_water_surface__area                          m2       the cells' together
        output  water_user_return_water_<name>__mass_flux         kg s-1   dissolved mass in the returns
        output  water_user_stream_return_water_<name>__mass_flux  kg s-1   the part of it in discharge and overflow
        output  water_user_ground_return_water_<name>__mass_flux  kg s-1   the part of it in seepage
        output  water_user_transformed_water_<name>__mass_flux    kg s-1   lost in the cells at loss_per_day
        output  water_user_stored_water_<name>__mass              kg       dissolved mass in the cells
    Every step: inflow + withdrawal (0) + gain = consumption + return + volume change rate; each constituent's inflow mass = its return
    mass + its transformed mass + its stored mass's change; and the water's heat closes (lagoon.step's terms).
    No withdrawal limit or dry mode (0010, item 6): the lagoon withdraws nothing; its limit is on discharge.
    get_mode() and get_var_provenance() give the frame's mode and each output's provenance (design 0028): the discharge and
    stream return are reported in replay and the permit's in free, the inflow is input, the rest model.
    """

    INPUTS = LAGOON_INPUTS
    OUTPUTS = LAGOON_OUTPUTS
    _name = "Wastewater stabilization lagoon"
    _STATE = ("_lagoon", "_last")

    def __init__(self):
        super().__init__()
        self._params = None
        self._cells = None
        self._inflow_m3_s = 0.0
        self._humidity = "relative"
        self._start = None
        self._mode = "permit"
        self._windows = lagoon.PERMIT_WINDOWS
        self._place = (None, None)
        self._replay = {}
        self._loss = {}
        self._lagoon = None        # volumes [m3 per cell], mass {constituent: [kg per cell]}, temperature (None until the first step),
                                   # drawn (the window's drawdown done), event and rest (days into the event, since the last)
        self._last = None          # the last step's terms (lagoon.step's fluxes); None before the first step

    def initialize(self, config_file=None):
        import datetime as dt

        cfg = read_config(config_file)
        for key in ("cells", "start_date"):
            if key not in cfg:
                raise ValueError(f"a wastewater lagoon needs {key}")
        self._humidity = cfg.get("humidity", "relative")
        if self._humidity not in HUMIDITY:
            raise ValueError(f"humidity must be one of {HUMIDITY}")
        given = {k: float(v) for k, v in (cfg.get("parameters") or {}).items()}
        unknown = set(given) - set(lagoon.LAGOON_PARAMETERS)
        if unknown:
            raise ValueError(f"unknown parameters: {sorted(unknown)}")
        p = {**lagoon.LAGOON_PARAMETERS, **given}
        lagoon.check(p)
        self._params = p
        raw = cfg["cells"]
        if not isinstance(raw, (list, tuple)) or not raw:
            raise ValueError("cells is a list of the cells' surface areas (m2), or of dicts with area_m2, in series")
        cells = []
        for c in raw:
            c = {"area_m2": c} if not isinstance(c, dict) else c
            extra = set(c) - {"area_m2", "max_depth_m", "min_depth_m", "freeboard_m"}
            if extra or "area_m2" not in c:
                raise ValueError("a cell is its area_m2, with max_depth_m, min_depth_m and freeboard_m if its own")
            area = float(c["area_m2"])
            if not area > 0:
                raise ValueError("a cell's area must be positive")
            cells.append(lagoon.Cell(area, float(c.get("max_depth_m", p["max_depth_m"])), float(c.get("min_depth_m", p["min_depth_m"])),
                                     float(c.get("freeboard_m", p["freeboard_m"])), p["side_slope"]))
        self._cells = cells
        self._place = _read_place(cfg, required_start=True)        # (latitude or None, start date): the weather estimates' sun
        self._start = self._place[1]
        rate = float(cfg.get("inflow_m3_day", 0.0))
        if not rate >= 0:
            raise ValueError("inflow_m3_day can't be negative")
        self._inflow_m3_s = rate / 86400.0
        if "mode" in cfg:                   # the frame's mode (design 0028): free is the permit's rule, replay the dated series
            mode = str(cfg["mode"])
            if mode == "constrained":
                raise ValueError("a lagoon runs replay or free: its record is its discharges, not a total to hold (design 0028, 4.10)")
            if mode not in ("replay", "free"):
                raise ValueError("mode must be replay or free for a lagoon")
            if "discharge" in cfg and {"free": "permit", "replay": "replay"}[mode] != str(cfg["discharge"]):
                raise ValueError(f"mode {mode} and discharge {cfg['discharge']} disagree: give one")
            cfg["discharge"] = {"free": "permit", "replay": "replay"}[mode]
        self._mode = str(cfg.get("discharge", "permit"))
        if self._mode not in lagoon.MODES:
            raise ValueError(f"discharge must be one of {lagoon.MODES}")
        windows = cfg.get("windows", lagoon.PERMIT_WINDOWS)
        self._windows = tuple((str(a), str(b)) for a, b in windows)
        for a, b in self._windows:
            for d in (a, b):
                dt.date.fromisoformat("2000-" + d)          # MM-DD, a leap year so 02-29 passes
        if self._mode == "replay":
            if "replay" not in cfg:
                raise ValueError("discharge: replay needs replay, the dated series (a CSV or a dict)")
            self._replay = read_replay(cfg["replay"], self._start)
        elif "replay" in cfg:
            raise ValueError("replay is read only with discharge: replay")
        self._loss = {k: float(v) for k, v in (cfg.get("loss_per_day") or {}).items()}
        conc = {k: float(v) for k, v in (cfg.get("initial_concentration") or {}).items()}
        for name, d in (("loss_per_day", self._loss), ("initial_concentration", conc)):
            if set(d) - set(LAGOON_CONSTITUENTS):
                raise ValueError(f"{name} takes {LAGOON_CONSTITUENTS}")
            if any(not x >= 0 for x in d.values()):
                raise ValueError(f"{name} can't be negative")
        h0 = cfg.get("initial_depth_m")
        h0 = [c.hmin for c in cells] if h0 is None else ([float(h0)] * len(cells) if not isinstance(h0, (list, tuple)) else [float(x) for x in h0])
        if len(h0) != len(cells) or any(not 0 <= h <= c.top for h, c in zip(h0, cells)):
            raise ValueError("initial_depth_m is one depth or one per cell, each from 0 to the cell's dike top")
        v0 = [c.volume(h) for c, h in zip(cells, h0)]
        self._dt = float(cfg.get("time_step", 86400.0))
        self._end = float(cfg.get("end_time", 365 * 86400.0))
        self._time = 0.0
        t0 = cfg.get("initial_temperature")
        self._lagoon = {"volumes": v0, "temperature": None if t0 is None else float(t0), "drawn": False, "event": 0.0, "rest": 1e9,
                        "mass": {k: [conc.get(k, 0.0) * v for v in v0] for k in LAGOON_CONSTITUENTS}}
        self._last = None
        for v in self._values.values():
            v[:] = 0.0
        self._values[PRESSURE][0] = 101325.0
        for k in (INFLOW, INFLOW_T, DISCHARGE_SCHEDULE, SW, LW, WIND):
            self._values[k][0] = np.nan             # NaN: the configured flow, the air's temperature, the mode's rule, the weather's fallbacks
        self._values[DISCHARGE_LIMIT][0] = np.inf
        self._values["water_user_water__volume"][0] = sum(v0)
        self._values["water_user_discharge_cell_water__depth"][0] = h0[-1]
        for k in LAGOON_CONSTITUENTS:
            self._values[STORED_MASS.format(k)][0] = sum(self._lagoon["mass"][k])
        self._set.clear()

    def _date(self):
        """The date the current step starts on."""
        import datetime as dt

        return dt.date.fromisoformat(self._start) + dt.timedelta(seconds=self._time)

    def get_mode(self):
        """The frame's mode (design 0028): replay with a dated discharge series, free with the permit's rule."""
        return "replay" if self._mode == "replay" else "free"

    def get_var_provenance(self, name):
        """The discharge (and the stream return it is most of) is the record's in replay and the permit's rule in free; the
        sewage is the utility's (input); everything else the lagoon computes (model)."""
        self._units(name)
        if name in self.INPUTS or name == "water_user_water__inflow_volume_flux":
            return "input"
        if name in ("water_user_water__discharge_volume_flux", "water_user_water__stream_return_volume_flux"):
            return "reported" if self._mode == "replay" else "permit"
        return "model"

    def _compute(self):
        v, p = self._values, self._params
        air = float(v[TEMP][0])
        if self._humidity == "specific":
            rh = float(relative_humidity(v[TEMP], v[Q], v[PRESSURE])[0])
        else:
            rh = float(v[RH][0])
        inflow = float(v[INFLOW][0])
        inflow = self._inflow_m3_s if math.isnan(inflow) else inflow
        inflow_c = float(v[INFLOW_T][0])
        day = self._date()
        window = lagoon.in_window(day.isoformat()[5:], self._windows)
        ea = rh / 100.0 * float(physics._es(air))
        sw, lw, wind = _surface_weather(self, air, ea)
        scheduled = float(v[DISCHARGE_SCHEDULE][0])
        if not math.isnan(scheduled):
            discharge = scheduled
        elif self._mode == "replay":
            discharge = self._replay.get(day.isoformat(), 0.0) / 86400.0
        else:
            discharge = None
        w = {"air": air, "ea": ea, "pressure_hpa": float(v[PRESSURE][0]) / 100.0, "sw": sw, "lw": lw,
             "u2": physics.wind_at_2m(wind * p["wind_factor"], p["wind_height_m"]), "rain": max(float(v[RAIN][0]) * MM_PER_M, 0.0),
             "inflow": inflow, "inflow_c": air if math.isnan(inflow_c) else inflow_c,
             "conc": {k: float(v[INFLOW_CONC.format(k)][0]) for k in LAGOON_CONSTITUENTS}, "loss": self._loss,
             "discharge": discharge, "window": window, "limit": float(v[DISCHARGE_LIMIT][0])}
        s = {"volumes": list(self._lagoon["volumes"]), "mass": {k: list(m) for k, m in self._lagoon["mass"].items()},
             "temperature": self._lagoon["temperature"], **{k: self._lagoon[k] for k in ("drawn", "event", "rest")}}
        if s["temperature"] is None:                     # the first step starts at the air's temperature unless one was given
            s["temperature"] = air
        v0 = sum(s["volumes"])
        new, f = lagoon.step(s, w, self._cells, self._dt, p)
        self._lagoon = new
        self._last = {k: x for k, x in f.items() if not isinstance(x, dict)} | {
            k: f[k] for k in ("mass_in", "mass_out", "mass_to_ground", "mass_to_stream", "mass_lost")} | {"volume_before": v0}
        stream = f["discharge"] + f["overflow"]
        v["water_user_water__inflow_volume_flux"][0] = f["inflow"]
        v["water_user_water__withdrawal_volume_flux"][0] = 0.0
        v["water_user_water__gain_volume_flux"][0] = f["rain"]
        v["water_user_water__consumption_volume_flux"][0] = f["evaporation"]
        v["water_user_water__evaporation_volume_flux"][0] = f["evaporation"]
        v["water_user_water__stream_return_volume_flux"][0] = stream
        v["water_user_water__discharge_volume_flux"][0] = f["discharge"]
        v["water_user_water__overflow_volume_flux"][0] = f["overflow"]
        v["water_user_water__ground_return_volume_flux"][0] = f["seepage"]
        v["water_user_water__return_volume_flux"][0] = stream + f["seepage"]
        v["water_user_water__unmet_discharge_volume_flux"][0] = f["unmet"]
        v["water_user_water__volume"][0] = f["volume"]
        v["water_user_water__volume_change_rate"][0] = (f["volume"] - v0) / self._dt
        v["water_user_water__freeboard_used_volume"][0] = f["freeboard_used"]
        v["water_user_discharge_cell_water__depth"][0] = f["depths"][-1]
        v["water_user__discharge_window_flag"][0] = 1.0 if window else 0.0
        v["water_user_return_water__temperature"][0] = new["temperature"]
        v["pond_water_surface__area"][0] = f["area"]
        for k in LAGOON_CONSTITUENTS:
            v[RETURN_MASS.format(k)][0] = f["mass_out"][k]
            v[STREAM_MASS.format(k)][0] = f["mass_to_stream"][k]
            v[GROUND_MASS.format(k)][0] = f["mass_to_ground"][k]
            v[TRANSFORMED_MASS.format(k)][0] = f["mass_lost"][k]
            v[STORED_MASS.format(k)][0] = sum(new["mass"][k])

    def finalize(self):
        pass
