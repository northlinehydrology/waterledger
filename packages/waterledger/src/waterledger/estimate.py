"""Estimates: what the model says a site would take, use up and send back, as ranges (p10, p50, p90 of the Monte Carlo)."""
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from waterledger.site import Site


class Range(BaseModel):
    """The range across assumptions: p10 and p90 bracket 80% of the Monte Carlo runs across the parameter ranges, which are not a probability that the real value falls inside; p50 is the middle estimate. Full values, not rounded for display."""
    model_config = ConfigDict(frozen=True)
    p10: float
    p50: float
    p90: float

    @classmethod
    def from_band(cls, b):
        """From the lo/mid/hi form the page and waterledger.scenario use."""
        return cls(p10=b["lo"], p50=b["mid"], p90=b["hi"])


class Flow(BaseModel):
    """A water flow, million gallons a day: on an average day and on a 1-in-10-year peak day."""
    model_config = ConfigDict(frozen=True)
    avg: Range
    peak_day: Range


class WaterUse(BaseModel):
    """Water a site takes (withdrawn), evaporates or loses (consumed: evaporation, drift, top-ups, humidifiers, staff use) and sends out as wastewater (returned).
    On the middle estimate withdrawn + condensate = consumed + returned; condensate comes out of the outside air, not a water system. Flows in million gallons a day; annual in million gallons."""
    model_config = ConfigDict(frozen=True)
    withdrawn: Flow
    withdrawn_annual_mg: Range
    consumed: Flow
    returned: Flow
    to_sewer: Range                      # to the wastewater destination; with a septic system, without the condensate, which is assumed to go to a site drain or stormwater [A]
    lake_source: bool = False
    reuse: bool = False
    to_source: Range | None = None       # handed back where it came from (once-through lake water), on an average day; also in returned. None for designs that hand nothing back (design 0010)
    withdrawn_peak_full_capacity: Range | None = None   # the upper case: the peak day with every computer at capacity all day; peak_day is at average utilization
    condensate: Flow | None = None       # also in returned and to_sewer; none for lake-source's lake water or data from before model 1.5
    withdrawn_max_month: Range | None = None    # the highest month's average day: the period of Part 327's 30-day test. Lake-source: constant, as the withdrawal
    consumed_max_90day: Range | None = None     # the highest 90 straight days' average: the Compact's period. None for data from before model 1.7. Lake-source: its highest month, which is no lower
    blowdown: Range | None = None        # cooling blowdown and pad bleed on an average day, also in returned: the model's returned water less condensate, no staff water (3.25.0). None for lake-source


def water_use(E):
    """WaterUse from the lo/mid/hi form waterledger.scenario gives."""
    R = Range.from_band
    return WaterUse(withdrawn=Flow(avg=R(E["wAvg"]), peak_day=R(E["wPeak"])), withdrawn_annual_mg=R(E["wAnn"]),
                    consumed=Flow(avg=R(E["cAvg"]), peak_day=R(E["cPeak"])), returned=Flow(avg=R(E["rAvg"]), peak_day=R(E["rPeak"])),
                    to_sewer=R(E["sewer"]), lake_source=E["lake"], reuse=E["reuse"],
                    condensate=Flow(avg=R(E["condAvg"]), peak_day=R(E["condPeak"])) if "condAvg" in E else None,
                    withdrawn_peak_full_capacity=R(E["wPeakFull"]) if "wPeakFull" in E else None,
                    withdrawn_max_month=R(E["wMonth"]) if "wMonth" in E else None, consumed_max_90day=R(E["c90"]) if "c90" in E else None,
                    blowdown=R(E["blowAvg"]) if "blowAvg" in E else None)


def electricity(e):
    """Electricity from waterledger.scenario.electricity's form; None for data from before model 1.4."""
    R = Range.from_band
    if not e:
        return None
    return Electricity(avg_mw=R(e["mw"]), peak_mw=R(e["peak_mw"]), pue=R(e["pue"]), peak_pue=R(e["peak_pue"]),
                       peak_day_mw=R(e["peak_day_mw"]) if "peak_day_mw" in e else None)


class Electricity(BaseModel):
    """A site's electricity, from the hourly heat balance at its weather (model 1.4). avg_mw: computers at their average utilization, plus cooling
    and losses. peak_mw: the 1-in-10-year hottest hour with every computer at capacity. pue and peak_pue: facility power over IT power.
    peak_day_mw: the 1-in-10-year peak day's average power at the peak day's load (model 1.9; None for lake-source cooling and older data).
    pue and peak_pue are a data center's own measure: always set for a data center, None for other types (design 0010, decision 4). fuel_mw:
    energy burned on site on an average day (a cell plant's ovens and boilers), None where a type burns none."""
    model_config = ConfigDict(frozen=True)
    avg_mw: Range
    peak_mw: Range
    pue: Range | None = None
    peak_pue: Range | None = None
    peak_day_mw: Range | None = None
    fuel_mw: Range | None = None


class Percent(BaseModel):
    """A percent on an average day and on a 1-in-10-year peak day, each a range like the water it comes from."""
    model_config = ConfigDict(frozen=True)
    avg: Range
    peak_day: Range | None = None


class Comparison(BaseModel):
    """An estimate against something already there. `measure` and `basis` say what it compares, because a percent of connections is not a
    percent of water use. `percent` is None where a percent would mean nothing (a very small water system), and `basis` says why."""
    model_config = ConfigDict(frozen=True)
    against: str
    name: str
    measure: str
    existing: float
    unit: str
    percent: Percent | None
    basis: str
    second_system: str | None = None            # another water system covering at least a quarter of the place (comparisons.second_system); the percent stays the main system's
    second_system_share: float | None = None


class Equivalents(BaseModel):
    """An estimate in things people know. Homes at `home_gpd`, the state's own water for a home (USGS 2015 over ACS 2015 households); golf courses at the state's typical course; electricity homes at the state's
    average residential use. `homes` and `golf_courses` count water taken on an average day, or for lake-source cooling what the lake loses.
    `evaporated_share` is the percent of the water taken that evaporates, from the middle estimates. None where a state's data doesn't have the value.
    Full values: waterledger.org works these out from the rounded water it shows, so its figures can differ by that rounding."""
    model_config = ConfigDict(frozen=True)
    homes: Range
    homes_peak_day: Range
    home_gpd: float | None = None
    golf_courses: Range | None = None
    golf_course_gpd: float | None = None
    evaporated_share: float
    electricity_homes: Range | None = None
    electricity_homes_peak: Range | None = None
    share_of_home_customers: Range | None = None


class BeforeAfterRow(BaseModel):
    """One row of what changes at a place with the campus: today, after (with its range across assumptions where there is one) and the percent added to today's
    figure where that means something. `unit` says what the numbers are; a row with no `today` is new to the place."""
    model_config = ConfigDict(frozen=True)
    key: str
    today: float | None = None
    after: float
    after_low: float | None = None
    after_high: float | None = None
    today_low: float | None = None
    today_high: float | None = None
    percent: float | None = None
    controls: str | None = None     # for a load: "typical_wet_pond" or "none"
    unit: str


class PlantWater(BaseModel):
    """Water at power plants for a site's average electricity under one power option, MGD: what they evaporate, what they withdraw, and what they
    return on the middle estimates. Withdrawn water is mostly returned, warmer, to lakes and rivers, so it is never added to a site's own water."""
    model_config = ConfigDict(frozen=True)
    option: str
    label: str
    consumed: Range
    withdrawn: Range
    returned: float
    withdrawn_fresh: float | None = None    # of withdrawn's middle estimate, where the option's plants are known: fresh and saline (with brackish) add to it
    withdrawn_saline: float | None = None
    sources: list[str] = []


class GridWater(BaseModel):
    """Water at the power plants of the place's balancing authority for the campus's own electricity, hourly (design 0008, model 1.11), MGD. Each
    hour of the campus's electricity meets the BA's mix in that month and hour at that temperature (EIA-930 from 2019, with the BA's 2024 plant water
    per MWh by fuel and month). `consumed` and `withdrawn` are on the average mix: the plants running, shared among all load. The marginal figures are
    the water of the generation that follows a change in load (Siler-Evans et al. 2012). The BA's own plants; imports are not counted."""
    model_config = ConfigDict(frozen=True)
    balancing_authority: str
    consumed: Range
    withdrawn: Range
    consumed_peak_day: Range
    withdrawn_peak_day: Range
    marginal_consumed: Range
    marginal_withdrawn: Range
    marginal_consumed_peak_day: Range
    marginal_withdrawn_peak_day: Range
    note: str = "the balancing authority's own generation; imports not counted"
    sources: list[str] = ["eia930", "eia923_2024", "macknick2012", "silerevans2012"]


def grid_water(g, ba):
    """A GridWater from scenario.grid_water's lo/mid/hi bands, or None."""
    if not g:
        return None
    R = lambda b: Range(p10=b["lo"], p50=b["mid"], p90=b["hi"])
    return GridWater(balancing_authority=ba, **{f"{k}{'_peak_day' if t == 'peak_day' else ''}": R(g[k][t]) for k in g for t in ("avg", "peak_day")})


class AirMass(BaseModel):
    """One amount for each species the grid's plants emit: carbon dioxide, nitrogen oxides (as NO2), sulfur dioxide, methane and nitrous oxide."""
    model_config = ConfigDict(frozen=True)
    co2: Range
    nox: Range
    so2: Range
    ch4: Range
    n2o: Range


AIR_SPECIES = ("co2", "nox", "so2", "ch4", "n2o")


class GridAir(BaseModel):
    """Air at the power plants of the place's balancing authority for the user's own electricity, hourly (design 0029, round 6), the air
    counterpart of GridWater. Each hour of the user's grid electricity meets the BA's EIA-930 mix in that month and hour at that temperature, at
    eGRID2023's rates by fuel class. annual_t: metric tons a year; peak_day_kg: kg on the 1-in-10-year highest day at the peak day's load.
    The marginal figures are the rates of the generation that follows a change in load (Siler-Evans et al. 2012): a statistical slope, which can
    be negative where the BA's coal falls as its gas rises. The BA's own plants; imports are not counted. Rates are annual, so an hour's rate moves
    with the mix only, not with a plant's start-ups or part load. A gas plant's own electricity is the stated exception: it is not drawn from the grid."""
    model_config = ConfigDict(frozen=True)
    balancing_authority: str
    annual_t: AirMass
    peak_day_kg: AirMass
    marginal_annual_t: AirMass
    marginal_peak_day_kg: AirMass
    note: str = "the balancing authority's own generation; imports not counted; eGRID2023 annual rates by fuel class"
    sources: list[str] = ["eia930", "egrid2023", "silerevans2012"]

    @classmethod
    def zero(cls, ba):
        """No grid hours (a supply scenario whose residual isn't the grid): zero air, exactly."""
        z = AirMass(**{k: Range(p10=0.0, p50=0.0, p90=0.0) for k in AIR_SPECIES})
        return cls(balancing_authority=ba, annual_t=z, peak_day_kg=z, marginal_annual_t=z, marginal_peak_day_kg=z)


def grid_air(g, ba):
    """A GridAir from lo/mid/hi bands, {species or "marginal_" + species: {"annual_t", "peak_day_kg"}} (scenario.grid_air), or None."""
    if not g:
        return None
    R = Range.from_band
    mass = lambda pre, stat: AirMass(**{k: R(g[f"{pre}{k}"][stat]) for k in AIR_SPECIES})
    return GridAir(balancing_authority=ba, annual_t=mass("", "annual_t"), peak_day_kg=mass("", "peak_day_kg"),
                   marginal_annual_t=mass("marginal_", "annual_t"), marginal_peak_day_kg=mass("marginal_", "peak_day_kg"))


GAS_SUPPLY = "us"           # the basin the gas comes from, grid and on-site alike [A]: MethaneAIR's 12 basins together, whose water is Raimi 2020's six plays
GAL_PER_M3 = 264.17205235814845
DAYS_A_YEAR = 365.25


class GasSupplyWater(BaseModel):
    """Water used to produce the gas burned for a user's electricity (design 0014, decision 11 as revised Dec 28, 2026), in the supply basin: the water
    to hydraulically fracture new wells per unit of the oil and gas they produce (waterledger_models.gas.upstream: Raimi 2020, Table 1, from Kondash et
    al. 2018), times the gas burned. It is its own line, used far from the site: never in the campus's water, the gas plant's own water or the power
    plants' water. fuel_mmbtu_annual: gas burned a year, MMBtu (HHV). consumed_annual_mg: million gallons a year at the central case (2016's
    intensity); consumed: the same as an average day, MGD. low_case_annual_mg and high_case_annual_mg: the least and most of 2012-2016's intensities
    [A]. No peak day: the water is used when the wells are drilled, not hour by hour with the burning. Water to process gas and test pipelines is left
    out, and the intensity is over new wells' production in the year, so it overstates the water over a well's life [A]."""
    model_config = ConfigDict(frozen=True)
    supply: str | dict[str, float] = GAS_SUPPLY
    fuel_mmbtu_annual: Range
    consumed_annual_mg: Range
    consumed: Range
    low_case_annual_mg: Range
    high_case_annual_mg: Range
    note: str = "in the gas supply basin, not the site's; hydraulic fracturing water only"
    sources: list[str] = ["raimi2020", "kondash2018"]


def gas_supply_water(fuel, supply=GAS_SUPPLY):
    """A GasSupplyWater from gas burned a year, MMBtu (a Range, or a lo/mid/hi band), or None. The same factor for a campus's own gas plant and the
    grid's gas plants (waterledger_models.gas.upstream.supply_water)."""
    if fuel is None:
        return None
    from waterledger_models.gas import upstream
    f = fuel if isinstance(fuel, Range) else Range.from_band(fuel)
    mg = lambda case: Range(**{q: upstream.supply_water(getattr(f, q), supply, case) * GAL_PER_M3 / 1e6 for q in ("p10", "p50", "p90")})
    central = mg("central")
    return GasSupplyWater(supply=supply, fuel_mmbtu_annual=f, consumed_annual_mg=central,
                          consumed=Range(**{q: getattr(central, q) / DAYS_A_YEAR for q in ("p10", "p50", "p90")}),
                          low_case_annual_mg=mg("low"), high_case_annual_mg=mg("high"))


class GridGasSupplyWater(BaseModel):
    """The gas burned at the place's balancing authority's plants for the user's own grid electricity, hourly, and the water used to produce it
    (design 0014, decision 11 as revised Dec 28, 2026), GridWater's gas counterpart. Each hour of the user's grid electricity meets the BA's EIA-930
    gas share in that month and hour at that temperature, at the BA's gas heat rate (eGRID2023's gas CO2 rate over 40 CFR 98 Table C-1's carbon).
    average: on the average mix; marginal: the gas of the generation that follows a change in load (Siler-Evans et al. 2012), which can be below the
    average where coal or imports follow load. The BA's own plants; imports are not counted. A gas plant's own electricity is the stated exception: it
    is not drawn from the grid."""
    model_config = ConfigDict(frozen=True)
    balancing_authority: str
    average: GasSupplyWater
    marginal: GasSupplyWater
    note: str = "the balancing authority's own generation; imports not counted; eGRID2023's gas heat rate on EIA-930's gas generation"
    sources: list[str] = ["eia930", "egrid2023", "cfr98_c1", "silerevans2012", "raimi2020", "kondash2018"]

    @classmethod
    def zero(cls, ba, supply=GAS_SUPPLY):
        """No grid hours (a supply scenario whose residual isn't the grid): no gas and no water, exactly."""
        z = gas_supply_water(Range(p10=0.0, p50=0.0, p90=0.0), supply)
        return cls(balancing_authority=ba, average=z, marginal=z)


def grid_gas_supply_water(g, ba, supply=GAS_SUPPLY):
    """A GridGasSupplyWater from lo/mid/hi bands, {"gas" | "marginal_gas": {"annual_mmbtu", ...}} (scenario.grid_gas_fuel), or None."""
    if not g:
        return None
    return GridGasSupplyWater(balancing_authority=ba, average=gas_supply_water(g["gas"]["annual_mmbtu"], supply),
                              marginal=gas_supply_water(g["marginal_gas"]["annual_mmbtu"], supply))


class SupplyScenarioEstimate(BaseModel):
    """One power supply scenario at the site (design 0014): what served the campus's hourly electricity, and the water that took. Shares are of
    the year's MWh, counted hourly; annual_matching is the renewables' MWh over the load's. Local water (the gas plant's and the panels' washing)
    is on the campus's own source or system, MGD on an average day; grid_water and grid_air are the residual's, at the place's balancing authority. Every plant
    is hypothetical. Land, runoff and construction water are by size, once, apart from annual water (supply.land)."""
    model_config = ConfigDict(frozen=True)
    residual: str
    pv_mw: float | None = None
    wind_mw: float | None = None
    gas: dict[str, Any] | None = None
    share_pv: Range
    share_wind: Range
    share_gas: Range
    share_grid: Range
    annual_matching: Range
    unserved_hours_annual: Range
    unserved_mwh_annual: Range
    unserved_run_max_hours: Range | None = None     # the longest run of hours short in the weather years; None before 3.18.0
    surplus_mwh_annual: Range
    pv_cf: Range | None = None
    wind_cf: Range | None = None
    local_withdrawn: Range
    local_consumed: Range
    gas_withdrawn: dict[str, Range] | None = None     # {"avg", "peak_day"}, MGD
    gas_consumed: dict[str, Range] | None = None
    gas_returned: dict[str, Range | None] | None = None   # average day by destination: to_sewer, to_source, to_stream
    # The gas plant's average-day water and energy each close at p10, p50 and p90 (3.36.0): consumed and the returned destinations are taken at
    # the draws of withdrawn's percentiles, served electricity and heat rejected at the draws of fuel's. Peak days are each flow's own 1-in-10 day.
    gas_fuel_mw: Range | None = None                # fuel burned, MW (HHV), on an average hour; None before 3.36.0 or without a gas plant
    gas_served_mw: Range | None = None              # the gas plant's net electricity, MW, on an average hour
    gas_heat_rejected_mw: Range | None = None       # fuel less net electricity: condenser, stack and other losses, and the plant's own use
    gas_air_t: dict[str, Range] | None = None       # metric tons a year at the gas plant's stacks, by species (waterledger_models.air.SPECIES), with its NOx
                                                    # controls (supply.gas_air_t, design 0029 round 1); None before 3.38.0 or without a gas plant
    grid_water: GridWater | None = None
    grid_air: GridAir | None = None                 # the residual grid MWh's air, hourly (design 0029, round 6); zero where the residual isn't the grid
    gas_supply_water: GasSupplyWater | None = None  # the on-site gas plant's gas production water, in the supply basin; None without a gas plant
    grid_gas_supply_water: GridGasSupplyWater | None = None   # the residual grid MWh's gas and its production water; zero where the residual isn't the grid
    land: dict[str, Any] = {}
    weather: dict[str, Any] = {}
    notes: list[str] = []                           # what a reader must know to use the numbers (3.19.0: a calm cell's wind, check 5)


class DesignTotal(BaseModel):
    """One cooling design at a site: water evaporated at the campus and at power plants, MGD, and its electricity, MW. Full values.

    evaporated and evaporated_peak_day: the campus's evaporated or lost water (est.water.consumed, staff water included), average and 1-in-10 peak day.
    at_power_plants and at_power_plants_peak_day: power-plant water on the site's power option (the state's annual mix unless the site picks another),
    for the average and peak-day MW. grid_water and grid_water_peak_day: power-plant water at the place's balancing authority on its hourly average mix
    (est.grid_water.consumed, design 0008), the main grid number from 3.25.0 (design 0020, decision 1a); None for lake-source cooling and older data.
    avg_mw, peak_day_mw and peak_mw: average, 1-in-10 peak-day and 1-in-10 hottest-hour electricity; annual_mwh is avg_mw x 8,760 h.

    Against the reference design (towers unless asked otherwise; 3.25.0), on the middle estimates, None where the reference isn't among the designs:
    more_electricity_pct, the percent more electricity a year; more_peak_mw, the hottest hour's added MW; saves_on_site, the reference's campus
    water less this design's, MGD; extra_grid_water and extra_plant_water, the power-plant water of the added electricity (hourly BA mix, power
    option), MGD; and each as a percent of the reference's own campus water (extra_grid_water_share, extra_plant_water_share), None where that is zero."""
    model_config = ConfigDict(frozen=True)
    design: str
    evaporated: Range
    at_power_plants: Range
    avg_mw: Range
    peak_mw: Range
    plant: str | None = None                        # the cooling plant inside the building (a data center's); None for types without one
    evaporated_peak_day: Range | None = None
    at_power_plants_peak_day: Range | None = None   # None where the data has no peak-day MW (lake-source cooling, before model 1.9)
    grid_water: Range | None = None
    grid_water_peak_day: Range | None = None
    annual_mwh: Range | None = None
    peak_day_mw: Range | None = None
    reference: str | None = None
    more_electricity_pct: float | None = None
    more_peak_mw: float | None = None
    saves_on_site: float | None = None
    extra_grid_water: float | None = None
    extra_grid_water_share: float | None = None
    extra_plant_water: float | None = None
    extra_plant_water_share: float | None = None

    @property
    def total(self):
        """Evaporated at the campus and at power plants, middle estimates."""
        return self.evaporated.p50 + self.at_power_plants.p50

    @property
    def total_hourly_grid(self):
        """Evaporated at the campus and at the balancing authority's power plants on its hourly mix, middle estimates; None without grid water."""
        return self.evaporated.p50 + self.grid_water.p50 if self.grid_water else None


class DesignComparison(BaseModel):
    """The same campus with each cooling design, on one power option. `best` evaporates least in total on the power option; `best_hourly_grid` on the
    balancing authority's hourly mix (3.25.0; None where a design has no grid water). `thirstiest_power` is the option other than wind and solar and the state's
    starting mix that uses the most water. The closed_loop figures compare a dry plant (no evaporation) with cooling towers; None unless both designs are among them.
    `designs` is the site's own cooling plant; `plants` (3.25.0) holds every plant asked for, {plant: {design: DesignTotal}}, empty for types without one."""
    model_config = ConfigDict(frozen=True)
    power: str
    designs: dict[str, DesignTotal]
    best: str
    thirstiest_power: str | None = None
    closed_loop_more_power_pct: float | None = None
    closed_loop_more_peak_mw: float | None = None
    closed_loop_saves_on_site: float | None = None
    reference: str | None = None
    balancing_authority: str | None = None
    best_hourly_grid: str | None = None
    plants: dict[str, dict[str, DesignTotal]] = {}


class SupplyYear(BaseModel):
    """One calendar year of a phased supply plan (design 0030, part D): its segments' annual results times the share of the year each covers.
    `years` is the year's days in the horizon over 365.25 (a part year at either end counts pro rata); `phases` the supply phases in it."""
    model_config = ConfigDict(frozen=True)
    year: int
    years: float
    phases: list[str]
    values: dict[str, Range]


class SupplySegment(BaseModel):
    """A stretch of a phased plan with one supply phase and one load multiplier, from `start` to `end` (ISO dates, end exclusive). `annual` is
    a year's results there (PhasedSupplyEstimate.units); `scenario` the 0014 results the annual figures come from, None while the campus is off."""
    model_config = ConfigDict(frozen=True)
    phase: str
    start: str
    end: str
    years: float
    load_multiplier: float
    annual: dict[str, Range]
    scenario: SupplyScenarioEstimate | None = None


class SupplyPhase(BaseModel):
    """One supply phase of a plan: when it runs in the horizon, its sized scenario (`plan`: residual, PV and wind MW, the gas plant), its results
    by calendar year and its totals over its years."""
    model_config = ConfigDict(frozen=True)
    name: str
    start: str
    end: str
    years: float
    plan: dict[str, Any] = {}
    by_year: list[SupplyYear] = []
    totals: dict[str, Range] = {}


class PhasedSupplyEstimate(BaseModel):
    """A power supply plan in dated phases (design 0030, part D), such as a gas bridge followed by the grid, over a horizon from its first phase
    (20 years by default [A]). Every phase ran on the same weather and draws. Each percentile of a total is the sum of that percentile over the
    segments [A: the segments' draws are paired, so this is close to, not exactly, the percentile of the sum]. Totals over the horizon are the
    sum of the segments' annual results times their years, so they equal the sum of `by_year`. A value missing from `totals` was unknown in
    some segment (`notes` says which)."""
    model_config = ConfigDict(frozen=True)
    start: str
    end: str
    horizon_years: float
    phases: list[SupplyPhase]
    segments: list[SupplySegment]
    by_year: list[SupplyYear]
    totals: dict[str, Range]
    units: dict[str, str] = {}
    notes: list[str] = []


class WellsSummary(BaseModel):
    """Household wells on record for a place, by the aquifer most draw from: `main` is "drift" (glacial deposits) or "rock" (bedrock). Depth and water level (ft) are that aquifer's
    averages. `other_share` is the percent drawing from the other."""
    model_config = ConfigDict(frozen=True)
    wells: int
    main: str
    depth_ft: float
    water_level_ft: float | None = None
    other_share: float


class Estimate(BaseModel):
    """What the model says about a site: its water use and electricity (none where the data predate model 1.4), with every choice resolved
    (defaults filled in), the model version that produced it and the date of the data behind it."""
    model_config = ConfigDict(frozen=True)
    site: "Site"
    water: WaterUse
    electricity: Electricity | None = None
    comparisons: list[Comparison] = []
    equivalents: Equivalents | None = None
    before_after: list[BeforeAfterRow] = []
    site_loads: list[BeforeAfterRow] = []
    household_wells: WellsSummary | None = None
    levels: dict[str, Any] = {}    # what a reader sees, by card (waterledger.levels): words, numbers and flags. Never changes an estimate
    not_covered: dict[str, str] = {}   # what isn't covered yet for this state, in words: labeled, not silently empty
    power_plants: dict[str, PlantWater] = {}    # every power option for the state; site.power says which one the site uses
    grid_water: GridWater | None = None         # the place's balancing authority, hourly (model 1.11); None for lake-source cooling and older data
    grid_air: GridAir | None = None             # the air there, hourly (design 0029, round 6; 3.36.0); None for lake-source cooling and for stored runs from before 3.36.0
    grid_gas_supply_water: GridGasSupplyWater | None = None   # the gas burned there and the water to produce it, in the supply basin (design 0014,
                                                # decision 11 as revised Dec 28, 2026); None for lake-source cooling and for stored runs from before it
    weather: str = "region"     # "region": the stored results for the place's weather region or division; "local": the model run at the place (Open-Meteo best match)
    supply: dict[str, SupplyScenarioEstimate] = {}   # power supply scenarios at the place (design 0014), when asked for: site.estimate(supply=...)
    extras: dict[str, Range] = {}   # the type's own measures (design 0010, decision 4): a cell plant's site_kwh_per_kwh, withdrawn_l_per_kwh, consumed_l_per_kwh, blowdown_avg
    supply_phases: dict[str, PhasedSupplyEstimate] = {}   # power supply plans in dated phases (design 0030, part D), when asked for
    model_version: str
    data_date: str
