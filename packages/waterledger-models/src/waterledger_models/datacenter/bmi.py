"""CSDMS Basic Model Interface (BMI 2.0) for the cooling water model, so a coupling framework can drive it hour by
hour: set air temperature and humidity, call update(), read the water withdrawn, consumed and returned.
update() computes the step from the current time to the next from the inputs set for it; outputs change only on update(), so a framework
may set the next step's inputs before it reads this step's outputs.

One data center is one scalar grid point. A run uses a single parameter set (the central values by default, any of
them overridable in the configuration file); the Monte Carlo ensemble lives in waterledger_models.datacenter.ensemble.

Configuration (a YAML file, or the same keys as a dict passed to initialize):
    design: dry | assist | hybrid | towers      (default towers)
    plant: shared | warm | chilled               (default shared: the cooling plant inside the building, model.PLANTS; where the liquid
                                                  racks share the air loop (shared, chilled) liquid_water follows it and can't be set;
                                                  chilled_water is the chilled plant's only)
    it_capacity_mw: 100                          (IT capacity, MW; sets the cooling load and the staff on site)
    time_step: 3600                              (seconds; the model is calibrated hourly)
    end_time: 31536000                           (seconds; default one year)
    humidity: relative | specific                (default relative: which humidity inputs the component reads)
    forcing: path/to/open_meteo.json             (optional; otherwise inputs come from set_value each step; relative humidity)
    parameters: {coc: 5, utilization: 0.8, staff_gpcd: 20, ...}
                                                 (optional overrides of the central values: model.PARAMETERS and
                                                  model.STAFF_PARAMETERS)
    parameters: {design_db: 31.0}                (hybrid: the place's 0.4% design dry-bulb, C. A forcing file supplies it; when the
                                                  framework supplies the weather, compute it once from the place's hourly record
                                                  with waterledger_models.weather.design_dry_bulb)
    returns: {condensate: stream}                (optional: returns by destination, Basin Ledger's design 0028 B1. Each kind of the
                                                  return, blowdown (or pad bleed), condensate or staff (staff and maintenance water
                                                  returned), to sewer, stream, ground or land; kinds sent to one destination join.
                                                  Each destination named adds the three outputs below; the rest stays in the
                                                  return alone. Without it the outputs are as before, to the bit)

Variables (all on the one scalar grid point, float64):
    input   atmosphere_bottom_air__temperature                         degC     air (dry-bulb) temperature
    input   atmosphere_bottom_air_water~vapor__relative_saturation     percent  relative humidity (humidity: relative)
    input   atmosphere_bottom_air_water_vapor__mass_fraction           kg kg-1  specific humidity: water vapor over moist air (humidity: specific)
    input   atmosphere_bottom_air__pressure                            Pa       surface pressure (humidity: specific)
    output  data_center_cooling_water__withdrawal_volume_flux          m3 s-1   water taken: cooling makeup (evaporation,
                                                                                drift, blowdown, loop top-ups) plus staff water
    output  data_center_cooling_water__consumption_volume_flux         m3 s-1   water evaporated or lost: evaporation, drift, loop top-ups,
                                                                                humidifiers and the lost share of staff water
    output  data_center_cooling_water__return_volume_flux              m3 s-1   wastewater: blowdown, condensate and the rest of staff water
    output  data_center_cooling_water__condensate_volume_flux          m3 s-1   water a coil takes out of outside air; it comes from the air
                                                                                and is part of the wastewater, not of the withdrawal
    output  atmosphere_bottom_air__wet_bulb_temperature                degC     wet-bulb temperature (Stull 2011)
    output  data_center__electric_power                                MW       facility electricity: computers at the run's utilization, cooling
                                                                                and losses (hour's PUE x IT power), for the load cooled
Water limits, dry mode and return water (design 0006):
    input   water_user_water__withdrawal_volume_flux_limit             m3 s-1   the most the campus may take this step, staff water included;
                                                                                infinity (the default) is none
    input   water_user__dry_mode_flag                                  1        1: no evaporative cooling this step (a cooling limit of zero)
    input   water_user_intake_water_<name>__mass_concentration         kg m-3   in what is taken in, for dissolved_solids, chloride, phosphorus
                                                                                (default 0)
    output  data_center__unremoved_heat_power                          MW       heat the plant couldn't reject under the limit: the IT load that
                                                                                would have to be shed, never dropped silently
    output  data_center__setpoint_lost_time                            h        steps with heat not removed, summed since initialize
    output  water_user_return_water__temperature                       degC     the return's mixed temperature: blowdown at the tower basin's
                                                                                (wet-bulb plus approach) or the pads' sump, condensate at the
                                                                                indoor dew point limit, staff water at 20 C [A]
    output  water_user_return_water_<name>__mass_flux                  kg s-1   dissolved mass in the return; evaporation carries none
    output  water_user_unreturned_water_<name>__mass_flux              kg s-1   the rest of what was taken in: drift to the air, loop leaks, scale
                                                                                and the consumed share of staff water; with the return it is the
                                                                                intake's mass, every step
    output  water_user_water__withdrawal_volume_flux, __gain_ (condensate), __consumption_, __return_, water_user__electric_power
                                                                                the water-user names, the same values as the names above
Returns by destination, for each <dest> the config's returns names (Dec 14):
    output  water_user_water__<dest>_return_volume_flux                m3 s-1   the part of the return the kinds sent there make up
    output  water_user_<dest>_return_water__temperature                degC     its temperature, mixed by flow of its kinds' (as the return's)
    output  water_user_<dest>_return_water_<name>__mass_flux           kg s-1   the dissolved mass in it: blowdown's and staff water's, none
                                                                                in condensate. Within the return's, which the parts never exceed
The campus's heat (design 0026; Andrew, Dec 3), so a heat ledger closes: electricity = latent + sensible heat to water + heat to air
    input   water_user_intake_water__temperature                       degC     the makeup water as it arrives (default 15 C [A])
    output  water_user__latent_heat_to_water_power                     MW       evaporation x density x L(T) at the water's temperature (FAO-56)
    output  water_user__sensible_heat_to_water_power                   MW       the whole return's heat above the makeup's temperature:
                                                                                blowdown or pad bleed, condensate and staff water, so it is
                                                                                return x 1000 x 4186 x (return temperature - intake temperature)
    output  water_user__heat_to_air_power                              MW       the rest: the tower's or coil's heat to air, plus the fans'
                                                                                heat, less the outside air's
    output  data_center__fan_heat_power                                MW       the heat rejection fans' heat, straight to the exhaust air
    output  data_center__outside_air_heat_power                        MW       heat the ventilation air brings in (negative: takes out)
    These are the heat accounting only: no water number moves.
Under a limit the heat still goes: a hybrid's wet mode or assist's pads give up evaporative duty to the dry coolers and chillers, at more
electricity, and a towers plant, with no dry side, sheds the load it can't cool (waterledger_models.datacenter.physics.hourly_limited). With no
limit and dry mode off, every output above is what it was in 3.10.0, to the bit. Dry capacity needs the location's design dry-bulb (design_db),
for assist as for hybrid, once a limit binds; parameters dry_capacity_margin and dry_derate_per_k [A] size it.
With humidity: specific the component takes specific humidity and surface pressure, the pair NextGen's AORC and NWM forcing carries, and
converts them to relative humidity each step (waterledger_models.weather.relative_humidity, Bolton 1980); the relative humidity input is then
not read. Staff water is a constant flow at the configured capacity (it follows the people on site, not the weather or the
IT load); withdrawal plus condensate always equals consumption plus return.
"""
import functools
import json
import warnings

import numpy as np
from bmipy import Bmi

from waterledger_models import heat_rejection as hr, state
from waterledger_models.datacenter import lake, physics as model
from waterledger_models.weather import from_open_meteo_json, relative_humidity

GAL_PER_M3 = model.GAL_M3

CONSTITUENTS = ("dissolved_solids", "chloride", "phosphorus")
LIMIT = "water_user_water__withdrawal_volume_flux_limit"
DRY_MODE = "water_user__dry_mode_flag"
INTAKE = "water_user_intake_water_{}__mass_concentration"
RETURN_MASS = "water_user_return_water_{}__mass_flux"
UNRETURNED_MASS = "water_user_unreturned_water_{}__mass_flux"
INPUTS = {
    "atmosphere_bottom_air__temperature": "degC",
    "atmosphere_bottom_air_water~vapor__relative_saturation": "percent",
    "atmosphere_bottom_air_water_vapor__mass_fraction": "kg kg-1",
    "atmosphere_bottom_air__pressure": "Pa",
    LIMIT: "m3 s-1",
    DRY_MODE: "1",
    **{INTAKE.format(k): "kg m-3" for k in CONSTITUENTS},
    "water_user_intake_water__temperature": "degC",
}
HUMIDITY = ("relative", "specific")
OUTPUTS = {
    "data_center_cooling_water__withdrawal_volume_flux": "m3 s-1",
    "data_center_cooling_water__consumption_volume_flux": "m3 s-1",
    "data_center_cooling_water__return_volume_flux": "m3 s-1",
    "data_center_cooling_water__condensate_volume_flux": "m3 s-1",
    "atmosphere_bottom_air__wet_bulb_temperature": "degC",
    "data_center__electric_power": "MW",
    "data_center__unremoved_heat_power": "MW",
    "data_center__setpoint_lost_time": "h",
    "water_user_return_water__temperature": "degC",
    **{RETURN_MASS.format(k): "kg s-1" for k in CONSTITUENTS},
    **{UNRETURNED_MASS.format(k): "kg s-1" for k in CONSTITUENTS},
    "water_user__latent_heat_to_water_power": "MW",
    "water_user__sensible_heat_to_water_power": "MW",
    "water_user__heat_to_air_power": "MW",
    "data_center__fan_heat_power": "MW",
    "data_center__outside_air_heat_power": "MW",
}
# The water-user names every user model reports (Basin Ledger's roles), the same values as the data center names above; condensate is the gain.
ALIASES = {
    "water_user_water__withdrawal_volume_flux": "data_center_cooling_water__withdrawal_volume_flux",
    "water_user_water__gain_volume_flux": "data_center_cooling_water__condensate_volume_flux",
    "water_user_water__consumption_volume_flux": "data_center_cooling_water__consumption_volume_flux",
    "water_user_water__return_volume_flux": "data_center_cooling_water__return_volume_flux",
    "water_user__electric_power": "data_center__electric_power",
}
OUTPUTS.update({k: OUTPUTS[v] for k, v in ALIASES.items()})

# Returns by destination (Dec 14; Basin Ledger's design 0028, B1): the config's `returns` sends a kind of the return to a destination, and the
# component reports each destination's part apart, with its own temperature and dissolved mass. The rest stays in the return alone.
RETURN_KINDS = ("blowdown", "condensate", "staff")      # blowdown or pad bleed; the coil's condensate; staff and maintenance water returned
RETURN_DESTINATIONS = ("sewer", "stream", "ground", "land")
PART_VOLUME = "water_user_water__{}_return_volume_flux"
PART_TEMPERATURE = "water_user_{}_return_water__temperature"
PART_MASS = "water_user_{}_return_water_{}__mass_flux"


def _part_outputs(dest):
    return {PART_VOLUME.format(dest): "m3 s-1", PART_TEMPERATURE.format(dest): "degC", **{PART_MASS.format(dest, k): "kg s-1" for k in CONSTITUENTS}}


def _read_returns(given):
    """The config's `returns`, {kind: destination}, checked."""
    if given is None:
        return {}
    if not isinstance(given, dict) or not set(given) <= set(RETURN_KINDS) or not set(given.values()) <= set(RETURN_DESTINATIONS):
        raise ValueError(f"returns takes {{kind: destination}}, kinds {RETURN_KINDS} and destinations {RETURN_DESTINATIONS}; got {given!r}")
    return dict(given)


def read_config(config):
    """A component's configuration: a path to a YAML file (or a .toml file), or the same settings as a dict (a framework that runs several campuses need not
    write a file for each), or None for the defaults. The dict is copied, so the component never changes the caller's."""
    if config is None:
        return {}
    if isinstance(config, dict):
        return dict(config)
    if str(config).lower().endswith(".toml"):      # Basin Ledger's own configs are TOML (design 0028: a declared user swapped in for a ReportedUser)
        import tomllib
        with open(config, "rb") as f:
            return tomllib.load(f)
    try:                                    # only a YAML file needs pyyaml, so the components import with bmipy alone (Basin Ledger, Nov 4, 2026)
        import yaml
    except ImportError as e:
        raise ImportError(f"reading {config} needs pyyaml: pip install 'waterledger-models[bmi]', or pass the settings as a dict") from e
    with open(config, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


# Names replaced in 3.37.0 by the CSDMS Standard Names the other BMI wrappers share (one name per quantity; Northline's
# bmi-names round, Dec 21, 2026). The old names still work through 3.x, with a DeprecationWarning, and go in 4.0; the
# name lists (get_input_var_names, get_output_var_names) carry only the new ones.
RENAMED = {
    "atmosphere_bottom_air_flow__speed": "atmosphere_bottom_air_flow__reference_height_speed",
    "atmosphere_bottom_air__max_of_temperature": "atmosphere_bottom_air__diurnal_max_of_temperature",
    "atmosphere_bottom_air__min_of_temperature": "atmosphere_bottom_air__diurnal_min_of_temperature",
    "atmosphere_bottom_air_water_vapor__relative_saturation": "atmosphere_bottom_air_water~vapor__relative_saturation",
    "atmosphere_water__liquid_equivalent_precipitation_rate": "atmosphere_water__precipitation_leq-volume_flux",
    "land_surface_air__pressure": "atmosphere_bottom_air__pressure",
}
# An old name whose units differ from its new name's: (the old units, old value per new value). Precipitation was mm s-1;
# the shared name is m s-1, as in every other wrapper. An old name still reads and sets values in its old units; it has
# no pointer (get_value_ptr), as its array is in the new units.
RENAMED_UNITS = {
    "atmosphere_water__liquid_equivalent_precipitation_rate": ("mm s-1", 1000.0),
}
# The methods that take a variable's name; each reads a renamed name as its replacement.
_NAMED = ("get_var_grid", "get_var_type", "get_var_units", "get_var_itemsize", "get_var_nbytes", "get_var_location",
          "get_var_provenance", "get_value", "get_value_ptr", "get_value_at_indices", "set_value", "set_value_at_indices")


def _reads_renamed(method):
    @functools.wraps(method)
    def wrapped(self, name, *args, **kwargs):
        current = self._current_name(name)
        if current == name or name not in RENAMED_UNITS:
            return method(self, current, *args, **kwargs)
        units, k = RENAMED_UNITS[name]            # an old name in its old units
        what = method.__name__
        if what == "get_var_units":
            return units
        if what == "get_value_ptr":
            raise ValueError(f"{name} has no pointer: its values are in {units}, the array in {self._units(current)}; "
                             f"use {current}")
        if what in ("get_value", "get_value_at_indices"):
            dest = method(self, current, *args, **kwargs)
            dest *= k
            return dest
        if what == "set_value":
            return method(self, current, np.asarray(args[0], dtype=float) / k)
        if what == "set_value_at_indices":
            return method(self, current, args[0], np.asarray(args[1], dtype=float) / k)
        return method(self, current, *args, **kwargs)
    wrapped._reads_renamed = True
    return wrapped


class ScalarPointBmi(Bmi):
    """BMI 2.0 plumbing for a component at one point, shared by the components here and public for components built on them (such as a
    NextGen catchment component that steps several campuses). It supplies every BMI function except initialize().

    The grid: one node on grid 0, of type "scalar" (rank 0, size 1); the grid shape, spacing, origin and coordinates raise NotImplementedError.
    Values: every input and output is a float64 held in a 1-element array made at construction, so get_value_ptr returns a live view that
    stays valid for the component's life; a subclass writes into it (self._values[name][0] = x) and never replaces the array.
    Time: in seconds from 0 (get_start_time), a fixed step self._dt, and self._end; update_until steps whole steps up to the time asked.

    A subclass defines:
        INPUTS, OUTPUTS   dicts of standard name -> units, in the order get_input_var_names and get_output_var_names report
        _name             the component name
        initialize(config_file=None)
                          reads its settings (read_config takes a YAML path or a dict) and sets self._dt, self._end and self._time
        _compute()        reads the inputs in self._values and writes the outputs; it has no side effects other than the outputs
                          and the attributes named in _STATE
        _advance()        optional: loads the inputs for the step starting at self._time when the component reads forcing itself,
                          through self._force(name, value), which leaves alone any input set since the last update
        _STATE            optional: names of the attributes that change as it steps (beyond the values and the clock), which
                          get_state carries; every other attribute is a setting, covered by the state's fingerprint (design 0024)
    The order of a step: update() calls _advance(), then _compute() for the step from the current time to the next, then moves the clock
    one step on. set_value and set_value_at_indices only store inputs (an output raises KeyError), so outputs change on update() alone and
    always describe the last step taken; before the first update they are 0. A framework can set the next step's inputs before it reads
    this step's outputs. An input set with set_value wins over a forcing file for the step it was set for.
    """

    INPUTS: dict = {}
    OUTPUTS: dict = {}

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        for m in _NAMED:
            f = cls.__dict__.get(m)
            if f is not None and not getattr(f, "_reads_renamed", False):
                setattr(cls, m, _reads_renamed(f))

    def _state_name(self, name):
        new = RENAMED.get(name)
        return new if new is not None and name not in self._values and new in self._values else name

    def _current_name(self, name):
        """A name replaced in 3.37.0 (RENAMED) as its new name, with a DeprecationWarning; any other name as it is."""
        new = RENAMED.get(name)
        if new is not None and name not in self._values and new in self._values:
            warnings.warn(f"{name} is deprecated: use {new} (removed in 4.0)", DeprecationWarning, stacklevel=3)
            return new
        return name

    def __init__(self):
        self._values = {name: np.zeros(1) for name in list(self.INPUTS) + list(self.OUTPUTS)}
        self._time = 0.0
        self._dt = 3600.0
        self._end = 365 * 86400.0
        self._set = set()          # inputs set since the last update, which a forcing file does not overwrite

    def update(self):
        self._advance()
        self._compute()
        self._set.clear()
        self._time += self._dt

    def _advance(self):
        """Load the inputs for the step starting now, if the component reads forcing itself."""

    def _force(self, name, value):
        """An input from the component's own forcing, unless the framework set it for this step."""
        if name not in self._set:
            self._values[name][0] = value

    def update_until(self, time):
        while self._time + self._dt <= time + 1e-9:
            self.update()

    def finalize(self):
        pass

    # ---------- state (CSDMS bmi PR #112; not part of BMI 2.0; design 0024) ----------
    _STATE: tuple = ()             # names of the attributes, beyond the values and the clock, that carry state from step to step
    _NOT_SETTINGS = ("_values", "_time", "_set")

    def _settings(self):
        """Everything initialize set that stepping doesn't change: what a state's fingerprint covers."""
        skip = set(self._NOT_SETTINGS) | set(self._STATE)
        return {k: v for k, v in vars(self).items() if k not in skip}

    def get_state(self):
        """The component's whole state as one string (JSON): the clock, every input and output, the inputs set since the last update,
        and any state the component carries between steps (_STATE), exactly, with a fingerprint of its settings. A component
        initialized the same way and given it with set_state carries on as this one would, to the bit."""
        return json.dumps({
            "format": state.FORMAT, "version": state.VERSION, "component": type(self).__module__ + "." + type(self).__qualname__,
            "settings": state.fingerprint(self._settings()),
            "time": float(self._time).hex(),
            "values": {k: [float(x).hex() for x in v] for k, v in self._values.items()},
            "set": sorted(self._set),
            "carried": {k: state.pack(getattr(self, k)) for k in self._STATE},
        })

    def set_state(self, text):
        """Carry on from a state from get_state. The component must be initialized as the one that made it: same class and the same
        settings (configuration and forcing), or the state is refused. Values are written into the existing arrays, so pointers from
        get_value_ptr stay live."""
        s = json.loads(text)
        if s.get("format") != state.FORMAT:
            raise ValueError("not a waterledger-models BMI state")
        if s.get("version") != state.VERSION:
            raise ValueError(f"a version {s.get('version')} state; this waterledger-models reads version {state.VERSION}")
        here = type(self).__module__ + "." + type(self).__qualname__
        if s["component"] != here:
            raise ValueError(f"a state of {s['component']}, not {here}")
        if s["settings"] != state.fingerprint(self._settings()):
            raise ValueError("this state was made by a component initialized differently (configuration or forcing): initialize this one "
                             "the same way first")
        for k in [k for k in s["values"] if k in RENAMED_UNITS and self._state_name(k) != k]:     # old units to the new
            s["values"][k] = [(float.fromhex(x) / RENAMED_UNITS[k][1]).hex() for x in s["values"][k]]
        s["values"] = {self._state_name(k): v for k, v in s["values"].items()}       # a state made before 3.37.0's renames
        s["set"] = [self._state_name(k) for k in s["set"]]
        if set(s["values"]) != set(self._values) or set(s["carried"]) != set(self._STATE):
            raise ValueError("this state's variables aren't this component's")
        for k, v in s["values"].items():
            self._values[k][:] = [float.fromhex(x) for x in v]
        self._time = float.fromhex(s["time"])
        self._set = set(s["set"])
        for k, v in s["carried"].items():
            setattr(self, k, state.unpack(v))

    # ---------- mode and provenance (design 0028; not part of BMI 2.0) ----------
    def get_mode(self):
        """How the component runs (waterledger_models.users.frame.MODES): replay (its record), constrained (its model held to
        the record's totals) or free (its model alone). A component with no record runs free."""
        return "free"

    def get_var_provenance(self, name):
        """Where an output's value comes from (frame.PROVENANCE): reported, permit, declared, range, ratio, model or input.
        A component computes its outputs (model) unless it says otherwise."""
        self._units(name)
        return "input" if name in self.INPUTS else "model"

    def get_provenance(self):
        """{output: provenance} for every output."""
        return {n: self.get_var_provenance(n) for n in self.get_output_var_names()}

    # ---------- information ----------
    def get_component_name(self):
        return self._name

    def get_input_item_count(self):
        return len(self.INPUTS)

    def get_output_item_count(self):
        return len(self.OUTPUTS)

    def get_input_var_names(self):
        return tuple(self.INPUTS)

    def get_output_var_names(self):
        return tuple(self.OUTPUTS)

    # ---------- variables ----------
    def _units(self, name):
        if name in self.INPUTS:
            return self.INPUTS[name]
        if name in self.OUTPUTS:
            return self.OUTPUTS[name]
        raise KeyError(name)

    def get_var_grid(self, name):
        self._units(name)
        return 0

    def get_var_type(self, name):
        return str(self._values[name].dtype)

    def get_var_units(self, name):
        return self._units(name)

    def get_var_itemsize(self, name):
        return self._values[name].itemsize

    def get_var_nbytes(self, name):
        return self._values[name].nbytes

    def get_var_location(self, name):
        self._units(name)
        return "node"

    # ---------- time ----------
    def get_current_time(self):
        return self._time

    def get_start_time(self):
        return 0.0

    def get_end_time(self):
        return self._end

    def get_time_units(self):
        """Seconds, and since when where the component has a calendar ("s since 2010-01-01T00:00:00", from its start_date): a
        framework then holds its time 0 to its own clock. A clock stated with an offset from UTC ends in it ("+00:00")."""
        t0 = self._time_origin()
        return "s" if t0 is None else f"s since {t0}"

    def _time_origin(self):
        """Time 0 as ISO date and time, or None for a component with no calendar: a start_date (a dated record, shapes,
        the sun's estimates) starts at its midnight."""
        import datetime as dt
        start = getattr(self, "_place", (None, None))[1]
        if start is None and isinstance(getattr(self, "_start", None), dt.date):
            start = self._start.isoformat()
        return None if start is None else f"{str(start)[:10]}T00:00:00"

    def get_time_step(self):
        return self._dt

    # ---------- values ----------
    def get_value(self, name, dest):
        dest[:] = self._values[name]
        return dest

    def get_value_ptr(self, name):
        return self._values[name]

    def get_value_at_indices(self, name, dest, inds):
        dest[:] = self._values[name].take(inds)
        return dest

    def set_value(self, name, src):
        if name not in self.INPUTS:
            raise KeyError(f"{name} is not an input variable")
        self._values[name][:] = src
        self._set.add(name)

    def set_value_at_indices(self, name, inds, src):
        if name not in self.INPUTS:
            raise KeyError(f"{name} is not an input variable")
        self._values[name].put(inds, src)
        self._set.add(name)

    # ---------- grid: one scalar point ----------
    def get_grid_rank(self, grid):
        return 0

    def get_grid_size(self, grid):
        return 1

    def get_grid_type(self, grid):
        return "scalar"

    def get_grid_shape(self, grid, shape):
        raise NotImplementedError("scalar grid has no shape")

    def get_grid_spacing(self, grid, spacing):
        raise NotImplementedError("scalar grid has no spacing")

    def get_grid_origin(self, grid, origin):
        raise NotImplementedError("scalar grid has no origin")

    def get_grid_x(self, grid, x):
        raise NotImplementedError("scalar grid has no coordinates")

    def get_grid_y(self, grid, y):
        raise NotImplementedError("scalar grid has no coordinates")

    def get_grid_z(self, grid, z):
        raise NotImplementedError("scalar grid has no coordinates")

    def get_grid_node_count(self, grid):
        return 1

    def get_grid_edge_count(self, grid):
        return 0

    def get_grid_face_count(self, grid):
        return 0

    def get_grid_edge_nodes(self, grid, edge_nodes):
        raise NotImplementedError("scalar grid has no edges")

    def get_grid_face_edges(self, grid, face_edges):
        raise NotImplementedError("scalar grid has no faces")

    def get_grid_face_nodes(self, grid, face_nodes):
        raise NotImplementedError("scalar grid has no faces")

    def get_grid_nodes_per_face(self, grid, nodes_per_face):
        raise NotImplementedError("scalar grid has no faces")
for _m in _NAMED:
    setattr(ScalarPointBmi, _m, _reads_renamed(getattr(ScalarPointBmi, _m)))
_ScalarPointBmi = ScalarPointBmi      # its name through 3.9.0, kept so components built on it keep working


class CoolingWaterBmi(ScalarPointBmi):
    """BMI 2.0 wrapper around waterledger_models.datacenter.physics: hourly cooling-tower, hybrid and closed-loop water use."""

    INPUTS = INPUTS
    OUTPUTS = OUTPUTS

    _name = "Data center cooling water model"

    def __init__(self):
        super().__init__()
        self._design = "towers"
        self._humidity = "relative"
        self._mw = 100.0
        self._params = {**model.central_parameters(), **model.central_staff()}
        self._forcing = None
        self._returns = {}
        self._parts = {}

    # ---------- control ----------
    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        self._design = cfg.get("design", "towers")
        if self._design not in model.DESIGNS:
            raise ValueError(f"design must be one of {model.DESIGNS}")
        self._humidity = cfg.get("humidity", "relative")
        if self._humidity not in HUMIDITY:
            raise ValueError(f"humidity must be one of {HUMIDITY}")
        if self._humidity == "specific" and cfg.get("forcing"):
            raise ValueError("a forcing file carries relative humidity: use humidity: relative with it")
        self._mw = float(cfg.get("it_capacity_mw", 100.0))
        self._dt = float(cfg.get("time_step", 3600.0))
        self._plant = cfg.get("plant", model.DEFAULT_PLANT)
        if self._plant not in model.PLANTS:
            raise ValueError(f"plant must be one of {tuple(model.PLANTS)}")
        given = {k: float(v) for k, v in (cfg.get("parameters") or {}).items()}
        if model.SHARED[self._plant] and "liquid_water" in given:
            raise ValueError("on a shared loop the liquid racks take the air loop's water: set supply_air, air_rise or coil_eff, or use plant: warm")
        if "chilled_water" in given and self._plant != "chilled":
            raise ValueError("chilled_water is the chilled plant's: use plant: chilled")
        self._params = model.with_plant({**model.central_parameters(self._plant), **model.central_staff(), **model.central_limits(), **given}, self._plant)
        unknown = set(self._params) - set(model.PARAMETERS) - set(model.STAFF_PARAMETERS) - set(model.LIMIT_PARAMETERS) - {"design_db", "switch_on"}
        if unknown:
            raise ValueError(f"unknown parameters: {sorted(unknown)}")
        self._time = 0.0
        self._forcing_origin = None
        if cfg.get("forcing"):
            w = from_open_meteo_json(cfg["forcing"])
            self._forcing = (w["air_temperature"].values, w["relative_humidity"].values)
            off = w.attrs.get("utc_offset_h")
            self._forcing_origin = str(w.time.values[0].astype("datetime64[s]")) + ("" if off is None else f"{off:+03d}:00")
            self._params.setdefault("design_db", model.design_dry_bulb(self._forcing[0]))
            self._end = float(cfg.get("end_time", len(self._forcing[0]) * self._dt))
        else:
            self._forcing = None
            self._end = float(cfg.get("end_time", 365 * 86400.0))
        if self._design == "hybrid":
            model.hybrid_full(self._params)          # a hybrid without a design dry-bulb stops here, not at the first step
        self._returns = _read_returns(cfg.get("returns"))
        self._parts = {d: tuple(k for k in RETURN_KINDS if self._returns.get(k) == d) for d in RETURN_DESTINATIONS if d in self._returns.values()}
        self.OUTPUTS = {**OUTPUTS, **{n: u for d in self._parts for n, u in _part_outputs(d).items()}}
        keep = list(self.INPUTS) + list(self.OUTPUTS)
        self._values = {n: self._values.get(n, np.zeros(1)) for n in keep}   # arrays kept, so pointers stay live
        for v in self._values.values():
            v[:] = 0.0
        self._values[LIMIT][0] = np.inf
        self._values["water_user_intake_water__temperature"][0] = model.INTAKE_C
        self._set.clear()

    def _time_origin(self):
        """With its own forcing file, time 0 is the file's first hour, on the file's clock (weather.from_open_meteo_json)."""
        return self._forcing_origin

    def _load_forcing(self):
        i = min(int(self._time // self._dt), len(self._forcing[0]) - 1)
        self._force("atmosphere_bottom_air__temperature", self._forcing[0][i])
        self._force("atmosphere_bottom_air_water~vapor__relative_saturation", self._forcing[1][i])

    def _compute(self):
        tdb = self._values["atmosphere_bottom_air__temperature"]
        if self._humidity == "specific":
            rh = relative_humidity(tdb, self._values["atmosphere_bottom_air_water_vapor__mass_fraction"], self._values["atmosphere_bottom_air__pressure"])
        else:
            rh = self._values["atmosphere_bottom_air_water~vapor__relative_saturation"]
        twb = model.wet_bulb(tdb, rh)
        p = self._params
        kwh_per_s = self._mw * 1000.0 * p["utilization"] / 3600.0     # IT energy per second of model time
        it = lambda per_kw: per_kw * self._mw * p["utilization"]      # MW, in 3.10.0's order of operations, so results match it to the bit
        to_m3s = kwh_per_s / GAL_PER_M3
        mgd_to_m3s = 1e6 / 86400.0 / GAL_PER_M3
        sw, sc, sr = (x * mgd_to_m3s for x in model.staff_water(p, self._mw))
        load = kwh_per_s > 0      # none: a campus closed or not open yet, with its staff water alone (nothing is per IT kWh then)
        if self._values[DRY_MODE][0] >= 0.5:
            cap = 0.0
        else:
            cap = (self._values[LIMIT][0] - sw) / to_m3s if load else np.inf
        o = model.hourly_limited(tdb, twb, self._design, p, max(cap, 0.0), rh)
        out = self._values
        out["data_center_cooling_water__withdrawal_volume_flux"][0] = o["withdrawn"][0] * to_m3s + sw
        out["data_center_cooling_water__consumption_volume_flux"][0] = o["consumed"][0] * to_m3s + sc
        out["data_center_cooling_water__return_volume_flux"][0] = o["returned"][0] * to_m3s + sr
        out["data_center_cooling_water__condensate_volume_flux"][0] = o["condensate"][0] * to_m3s
        out["atmosphere_bottom_air__wet_bulb_temperature"][0] = twb[0]
        out["data_center__electric_power"][0] = it(o["power"][0])
        out["data_center__unremoved_heat_power"][0] = it(o["unremoved"][0])
        if o["unremoved"][0] > 0 and load:
            out["data_center__setpoint_lost_time"][0] += self._dt / 3600.0
        # return water: its temperature mixed by flow, and the dissolved mass taken in, split between the return and the rest
        blow, cond = o["blow"][0] * to_m3s, o["condensate"][0] * to_m3s
        flow = blow + cond + sr
        heat = blow * model.blowdown_temperature(twb[0], self._design, p) + cond * model.CONDENSATE_C + sr * model.STAFF_RETURN_C
        out["water_user_return_water__temperature"][0] = heat / flow if flow > 0 else model.STAFF_RETURN_C
        sewer, drift, left = (x[0] * to_m3s for x in model.dissolved_mass_split(o))
        staff_back = sr / sw if sw > 0 else 0.0
        for k in CONSTITUENTS:
            c_in = out[INTAKE.format(k)][0]
            out[RETURN_MASS.format(k)][0] = c_in * (sewer + sw * staff_back)
            out[UNRETURNED_MASS.format(k)][0] = c_in * (drift + left + sw * (1.0 - staff_back))
        if self._returns:   # returns by destination (Dec 14): each part's water, temperature and dissolved mass, its kinds together
            kinds = {"blowdown": (blow, model.blowdown_temperature(twb[0], self._design, p), sewer),
                     "condensate": (cond, model.CONDENSATE_C, 0.0),       # from the air: no dissolved mass taken in
                     "staff": (sr, model.STAFF_RETURN_C, sw * staff_back)}
            for dest, these in self._parts.items():
                q = sum(kinds[x][0] for x in these)
                out[PART_VOLUME.format(dest)][0] = q
                mixed = len(these) > 1 and q > 0       # one kind's part is at its own temperature, exactly
                out[PART_TEMPERATURE.format(dest)][0] = sum(kinds[x][0] * kinds[x][1] for x in these) / q if mixed else kinds[these[0]][1]
                for k in CONSTITUENTS:
                    out[PART_MASS.format(dest, k)][0] = out[INTAKE.format(k)][0] * sum(kinds[x][2] for x in these)
        # the campus's heat (design 0026): electricity = latent + sensible heat to water + heat to air, the air's including the fans' heat
        # and less what the outside air brought in; latent at L(T); sensible is the whole return's heat above the intake (blowdown, condensate
        # and staff water, Dec 14): the heat the return's flow at its mixed temperature carries to a reach
        t_in = out["water_user_intake_water__temperature"][0]
        a = model.heat_accounting(o, twb, self._design, p, t_in, sr / to_m3s if load else 0.0)
        for name, key in (("water_user__latent_heat_to_water_power", "latent"), ("water_user__sensible_heat_to_water_power", "sensible"),
                          ("water_user__heat_to_air_power", "air"), ("data_center__fan_heat_power", "fans"),
                          ("data_center__outside_air_heat_power", "outside_air")):
            out[name][0] = it(a[key][0])
        if not load:              # the staff water's heat, from the building's air, as heat_accounting has it with a load
            staff_heat = sr * GAL_PER_M3 * model.RETURN_KG_GAL * 4186.0 * (model.STAFF_RETURN_C - t_in) / 1e6     # MW
            out["water_user__sensible_heat_to_water_power"][0] = staff_heat
            out["water_user__heat_to_air_power"][0] = -staff_heat
        for alias, name in ALIASES.items():
            out[alias][0] = out[name][0]

    def _advance(self):
        if self._forcing is not None:
            self._load_forcing()

    def finalize(self):
        self._forcing = None




LAKE_INPUTS = {
    "lake_water_surface__temperature": "degC",
    "atmosphere_bottom_air_flow__reference_height_speed": "m s-1",
}
LAKE_OUTPUTS = {
    "data_center_cooling_water__withdrawal_volume_flux": "m3 s-1",
    "data_center_cooling_water__return_volume_flux": "m3 s-1",
    "data_center_cooling_water__condensate_volume_flux": "m3 s-1",
    "lake_water__forced_evaporation_volume_flux": "m3 s-1",
    "data_center_cooling_water__return_temperature_rise": "degC",
    "data_center_cooling_water__consumption_volume_flux": "m3 s-1",
    "data_center_cooling_water__outfall_temperature_rise": "degC",
    "water_user__heat_power": "MW",
    "water_user__sensible_heat_to_water_power": "MW",
    "water_user__latent_heat_to_water_power": "MW",
}


class LakeCoolingBmi(ScalarPointBmi):
    """BMI 2.0 wrapper around waterledger_models.datacenter.lake: once-through lake cooling, daily by default. Inputs are the
    lake's natural surface temperature and wind speed; outputs the water drawn and returned and the extra
    evaporation the returned heat causes.

    The forced evaporation is the returned water's, booked here once (design 0026; Andrew, Dec 3: nothing is ever double counted), as
    the gas plant's lake design and the thermal plant book it: consumption is the forced evaporation, the return is the withdrawal less
    it, and the return carries the heat less the evaporation's latent heat. So
        withdrawal = consumption + return
        heat = sensible + latent,  latent = forced evaporation x 1000 kg m-3 x L(T_lake) (FAO-56),
                                   sensible = return x 1000 x 4186 x return_temperature_rise
    and a ledger reading both heats counts each joule once. Until Dec 3 the return was the whole withdrawal at the full rise with the
    forced evaporation beside it, which a ledger booking both counted twice. outfall_temperature_rise is the exchangers' rise, before
    the lake sheds any of the heat: what a discharge permit reads. The water numbers (withdrawal, forced evaporation) don't change.

    Configuration (a YAML file, or the same keys as a dict):
        it_capacity_mw: 100
        time_step: 86400                         (seconds)
        end_time: 31536000
        forcing: path/to/temps.csv               (optional; one water temperature per line, one per step)
        wind_speed: 4.5                          (m s-1; used when no wind is set; default the middle of the range)
        parameters: {utilization: 0.75, heat_factor: 1.11, rise_c: 8}
    """

    INPUTS = LAKE_INPUTS
    OUTPUTS = LAKE_OUTPUTS
    _name = "Once-through lake cooling model"

    def __init__(self):
        super().__init__()
        self._dt = 86400.0
        self._mw = 100.0
        self._params = {k: (a + b) / 2 for k, (a, b) in lake.RANGES.items()}
        self._forcing = None

    def initialize(self, config_file=None):
        cfg = read_config(config_file)
        self._mw = float(cfg.get("it_capacity_mw", 100.0))
        self._dt = float(cfg.get("time_step", 86400.0))
        self._params = {**{k: (a + b) / 2 for k, (a, b) in lake.RANGES.items()},
                        **{k: float(v) for k, v in (cfg.get("parameters") or {}).items()}}
        unknown = set(self._params) - set(lake.RANGES)
        if unknown:
            raise ValueError(f"unknown parameters: {sorted(unknown)}")
        wind = cfg.get("wind_speed")
        self._values["atmosphere_bottom_air_flow__reference_height_speed"][0] = float(wind) if wind is not None else self._params["wind_mph"] / lake.MPH_PER_MS
        self._time = 0.0
        self._forcing = None
        if cfg.get("forcing"):
            with open(cfg["forcing"], encoding="utf-8") as f:
                self._forcing = np.array([float(line) for line in f if line.strip()])
            self._end = float(cfg.get("end_time", len(self._forcing) * self._dt))
        else:
            self._end = float(cfg.get("end_time", 365 * 86400.0))
        for name in self.OUTPUTS:
            self._values[name][:] = 0.0
        self._set.clear()

    def _advance(self):
        if self._forcing is not None:
            i = min(int(self._time // self._dt), len(self._forcing) - 1)
            self._force("lake_water_surface__temperature", self._forcing[i])

    def _compute(self):
        p = self._params
        t = self._values["lake_water_surface__temperature"]
        wind_mph = self._values["atmosphere_bottom_air_flow__reference_height_speed"] * lake.MPH_PER_MS
        q = lake.withdrawal_m3s(self._mw, p["utilization"], p["heat_factor"], p["rise_c"])
        evap = float(lake.forced_evaporation_m3s(self._mw, p["utilization"], p["heat_factor"], t, wind_mph, p["evap_error"])[0])
        heat = self._mw * p["utilization"] * p["heat_factor"]                        # MW: all of the campus's electricity, into the water
        latent = evap * lake.RHO * float(hr.latent_heat(float(t[0]))) / 1e6
        ret = q - evap
        v = self._values
        v["data_center_cooling_water__withdrawal_volume_flux"][0] = q
        v["data_center_cooling_water__consumption_volume_flux"][0] = evap
        v["data_center_cooling_water__return_volume_flux"][0] = ret
        v["lake_water__forced_evaporation_volume_flux"][0] = evap
        v["data_center_cooling_water__outfall_temperature_rise"][0] = p["rise_c"]
        v["data_center_cooling_water__return_temperature_rise"][0] = (heat - latent) * 1e6 / (lake.RHO * lake.CP * ret) if ret > 0 else 0.0
        v["water_user__heat_power"][0] = heat
        v["water_user__latent_heat_to_water_power"][0] = latent
        v["water_user__sensible_heat_to_water_power"][0] = heat - latent

    def finalize(self):
        self._forcing = None
