# Water Ledger

[![tests](https://github.com/northlinehydrology/waterledger/actions/workflows/tests.yml/badge.svg)](https://github.com/northlinehydrology/waterledger/actions/workflows/tests.yml)
[![nightly](https://github.com/northlinehydrology/waterledger/actions/workflows/nightly.yml/badge.svg)](https://github.com/northlinehydrology/waterledger/actions/workflows/nightly.yml)
[![PyPI](https://img.shields.io/pypi/v/waterledger.svg)](https://pypi.org/project/waterledger/)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23982423.svg)](https://doi.org/10.5281/zenodo.23982423)

Open Python tools for estimating the water and electricity that large new users add, starting with data
centers and battery cell plants, and for assembling the public U.S. water data around any place: water systems, watersheds, impaired waters,
sewer plants, weather and design storms.

- **Weather-driven cooling water model** for cooling towers, hybrid, dry coolers or air-cooled chillers, and dry coolers with evaporative pads on hot days,
  hour by hour over decades of weather, with Monte Carlo uncertainty over published parameter ranges; plus lake-source
  (once-through) cooling and staff water.
- **Battery cell plant model**: the plant's heat, electricity, fuel and water hour by hour per GWh/yr of cells, on the same
  cooling towers, hybrid and dry coolers and Great Lake once-through cooling, for NMC and LFP cells; where the water
  returns (the sewer or the source); checked against every U.S. plant whose environmental assessment projects its water.
- **Power supply scenarios**: what serves a user's hourly electricity, hypothetical new gas plants (combined cycle, turbines,
  engines, fuel cells, each a water user on the same cooling physics), new solar and wind from the same hourly weather, or the
  grid, with the water each takes, unserved hours, and solar and wind projects' land, runoff and construction water.
- **Mass and energy balances** that close in every hour of every run, for every cooling design, held to it by `tests/test_balances.py`.
- **Hourly electricity from the same heat balance**, by design and weather, after Lei and Masanet (2022): average power, PUE,
  and the hottest hour with every computer at capacity.
- **Vectorized ensembles** as xarray Datasets, with dask across many locations.
- **CSDMS Basic Model Interface (BMI 2.0) components**, so coupling frameworks such as NOAA's NextGen can drive the
  models step by step.
- **Existing water users for basin studies**: a town's supply system, homes on their own wells, and any user known only by a
  record or a permit, as daily components that replay a record, are held to its totals, or run free, with readers for the
  records they use (ECHO, SDWIS, EGLE, Virginia DEQ, TWDB).
- **Public data for any U.S. place**, fetched once and cached: Census, EPA, USGS, NOAA and EIA, with each place's
  downstream path traced across state lines. Michigan, Ohio, Virginia, Texas, Wisconsin, Indiana, Minnesota,
  Pennsylvania, Georgia, Illinois, New York and Arizona are published as checked snapshots.
- **Reproducible**: tests reproduce the published Water Ledger estimates exactly, and the data sources are checked nightly.

[waterledger.org](https://waterledger.org) is powered by these packages.

## Install

```bash
pip install waterledger
```

That installs all three packages. A framework that only needs the models can install `waterledger-models` (numpy
and numba), adding `[ensemble]`, `[bmi]`, `[stac]` or `[all]` for the optional parts.

| Package | Import | What it holds |
|---|---|---|
| `waterledger-models` | `waterledger_models` | the models: data center cooling water and electricity, lake-source cooling, staff water, site runoff quality; ensembles, BMI, STAC |
| `waterledger-data` | `waterledger_data` | public U.S. water data for any place, fetched once and cached; readers for a study's water user records |
| `waterledger` | `waterledger` | the objects (Place, Context, Facility, Site, Estimate), state providers and builders (`waterledger build mi`); `import waterledger as wl` brings everything |

## Quickstart

```python
import waterledger as wl

place = wl.place("Gaines charter township, MI")      # or wl.place(geoid="2608131240")
site = wl.Site(place=place, facility=wl.DataCenter(it_mw=300, cooling="hybrid"))
est = site.estimate()
warm = wl.Site(place=place, facility=wl.DataCenter(it_mw=300, cooling="hybrid", plant="warm")).estimate()   # the plant inside: shared (default), warm or chilled

est.water.withdrawn.avg          # Range(p10=..., p50=..., p90=...), million gallons a day
est.water.withdrawn.peak_day     # on a 1-in-10-year peak day
est.water.withdrawn_peak_full_capacity   # the same day with every computer at capacity all day: an upper case, not the main number
est.water.condensate.avg         # water a coil takes out of outside air; withdrawn + condensate = consumed + returned on the middle estimate
est.electricity.avg_mw           # average power, MW, from the hourly heat balance at this place's weather
est.electricity.peak_mw          # the 1-in-10-year hottest hour, every computer at capacity
est.electricity.peak_day_mw      # the 1-in-10-year peak day's average power (from model 1.9; None for lake-source cooling)
est.site.source, est.site.wastewater     # the choices, with defaults filled in
site.estimate(weather="local")   # the model run at the place's own point on Open-Meteo's best match instead of its ERA5 cell's results (about 30 seconds)
est.comparisons                  # against what is already there: the water system's connections, the county's water, the sewer plant and its spare room, the utilities and the state; a very small water system gets no percent
est.before_after                 # what changes at the place, today and after, as numbers
est.site_loads                   # sediment, phosphorus and nitrogen in runoff from the finished site alone, typical wet ponds and no controls; construction and cooling water phosphorus beside them
est.levels                       # the levels a reader sees on waterledger.org, by card; waterledger.levels has the bands and levels.compare the verdict against a reported figure
est.not_covered                  # what isn't covered yet for this state, in words
place.context().jurisdiction.rules   # the state's reviewed rules, each with its sources; empty where they aren't reviewed yet
wl.rules.load("OH")              # a state's rules as data (waterledger/rules/<st>.toml): withdrawal lines by basin, source, measure and period, and the discharge, septic, Lake Erie and large-load lines
wl.rules.septic_line("OH", 8000)  # who approves an on-site sewage system of that many gallons a day, from the state's septic lines

cells = wl.Site(place=place, facility=wl.BatteryCellPlant(capacity_gwh=40, design="towers")).estimate()   # a battery cell plant, GWh/yr of cells
cells.water.withdrawn.avg        # the same roles, comparisons, before and after and levels as a data center (design 0010)
cells.electricity.fuel_mw        # energy burned on site (ovens and boilers); pue is None, a data center's own measure
cells.extras["withdrawn_l_per_kwh"]      # a type's own measures: site_kwh_per_kwh, withdrawn_l_per_kwh, consumed_l_per_kwh, blowdown_avg
# A cell plant has no stored results: it is run at the place each time (Open-Meteo's best match, about 20 seconds a design after the download)

from waterledger_models.supply.scenario import Scenario, Gas   # power supply scenarios (design 0014): every plant hypothetical
est = site.estimate(supply={"own_gas": Scenario(residual="none", gas=Gas("cc", "towers", unit_mw=150)),
                            "pv_wind": Scenario(pv_share=0.6, wind_share=0.6)})     # runs at the place's ERA5 cell, about 30 seconds
est.supply["own_gas"].local_consumed     # water the campus's own gas plant evaporates, MGD, on the campus's source or system
est.supply["pv_wind"].share_grid         # the share of the year's MWh the grid still serves, hour by hour; also unserved_hours_annual, land
from waterledger_models.supply import phases   # a plan in dated phases (design 0030, part D): every phase on the same weather and draws
est = site.estimate(supply={"bridge": phases.bridge("2027-01-01", "2030-01-01", after="standby",
                                                    load=[{"from": "2027-01-01", "mw": 150}, {"from": "2029-01-01", "mw": 300}])})
est.supply_phases["bridge"].totals["gas_nox_t"]     # over 20 years [A]: water, fuel, the gas plant's air by species, unserved MWh
est.supply_phases["bridge"].by_year      # each calendar year, part years pro rata; also .phases (by year and totals) and .segments
est.household_wells              # the aquifer most household wells draw from, how deep, the water level, where a state has well records
site.by_design().best            # the cooling design that evaporates least in total, campus and power plants; also .designs and the dry-against-towers figures (`closed_loop_*`)
t = site.by_design(plants=("shared", "warm", "chilled")).plants["warm"]["dry"]   # 3.25.0: dry, pads, hybrid and towers by default, for each cooling plant asked for
t.evaporated_peak_day, t.grid_water, t.annual_mwh, t.peak_mw   # campus water, the balancing authority's hourly-mix plant water (average and peak day), MWh a year, hottest hour
t.more_electricity_pct, t.more_peak_mw, t.extra_grid_water_share   # against towers: % more electricity a year, hottest-hour MW, the extra electricity's plant water as % of towers' own water
est.equivalents.homes            # the water as homes at the state's own water for a home (.home_gpd: USGS 2015 over ACS 2015 households); also .golf_courses, .evaporated_share, .electricity_homes, .share_of_home_customers
est.power_plants["state_mix"].consumed   # water at power plants for one power option, MGD; also .withdrawn, .returned; est.site.power names the one in use
est.grid_water.consumed_peak_day         # the place's balancing authority, hour by hour (model 1.11): average day and peak day, average and marginal mix
est.grid_air.marginal_annual_t.nox       # the air there (3.36.0; design 0029, round 6): CO2, NOx, SO2, CH4, N2O, t a year and kg on the peak day, average and marginal
est.supply["pv_wind"].grid_air.annual_t.co2   # a supply scenario's residual grid hours' air; zero where the residual isn't the grid
est.model_dump_json()            # the whole estimate as JSON

ctx = place.context()            # the public water facts around the place, by category
ctx.supply.systems               # public water systems
ctx.wastewater.plants            # sewer plants: where EPA's needs survey says the place's sewers go first (.basis, .served_share), then the place's own, its water system's or its seller's town's, then nearest
ctx.supply.systems[0].buys_from  # the systems a water system buys its water from (EPA SDWIS)
ctx.receiving.downstream         # the path the water takes, with impaired waters and cleanup plans; a reach's .assessed says whether the state assessed it
ctx.climate.design_storms_in     # NOAA Atlas 14 design storms
ctx.climate.cell                 # the ERA5 cell the cooling weather comes from; .cell_land, .cell_moved, .weather_corrected
ctx.energy.utilities             # electric utilities and their loads
```

They are validated, round-trip through JSON, and are described in
[docs/design/0001-schema-and-api.md](docs/design/0001-schema-and-api.md).

### States

| State | Places | Weather | Methods |
|---|---|---|---|
| Michigan | 1,541 cities and townships | ERA5, each place's own cell (272 cells) | [waterledger.org/methods/mi](https://waterledger.org/methods/mi/), [brief](docs/methods/mi.pdf) |
| Ohio | 2,318 cities, villages, townships and counties | ERA5, each place's own cell (203 cells) | [waterledger.org/methods/oh](https://waterledger.org/methods/oh/), [brief](docs/methods/oh.pdf) |
| Virginia | 322 cities, towns and counties | ERA5, each place's own cell (148 cells) | [waterledger.org/methods/va](https://waterledger.org/methods/va/), [brief](docs/methods/va.pdf) |
| Texas | 1,481 cities, towns and counties | ERA5, each place's own cell (616 cells) | [waterledger.org/methods/tx](https://waterledger.org/methods/tx/), [brief](docs/methods/tx.pdf) |
| Wisconsin | 1,922 cities, villages, towns and counties | ERA5, each place's own cell (283 cells) | [waterledger.org/methods/wi](https://waterledger.org/methods/wi/), [brief](docs/methods/wi.pdf) |
| Indiana | 1,661 cities, towns, townships and counties | ERA5, each place's own cell (183 cells) | [waterledger.org/methods/in](https://waterledger.org/methods/in/), [brief](docs/methods/in.pdf) |
| Minnesota | 2,719 cities, townships and counties | ERA5, each place's own cell (401 cells) | [waterledger.org/methods/mn](https://waterledger.org/methods/mn/), [brief](docs/methods/mn.pdf) |
| Pennsylvania | 2,622 cities, boroughs, towns, townships and counties | ERA5, each place's own cell (230 cells) | [waterledger.org/methods/pa](https://waterledger.org/methods/pa/), [brief](docs/methods/pa.pdf) |
| Georgia | 697 cities, towns, consolidated governments and counties | ERA5, each place's own cell (222 cells) | [waterledger.org/methods/ga](https://waterledger.org/methods/ga/), [brief](docs/methods/ga.pdf) |
| Illinois | 2,807 cities, villages, towns, townships and counties | ERA5, each place's own cell (276 cells) | [waterledger.org/methods/il](https://waterledger.org/methods/il/), [brief](docs/methods/il.pdf) |
| New York | 1,584 cities and villages, towns and counties | ERA5, each place's own cell (250 cells) | [waterledger.org/methods/ny](https://waterledger.org/methods/ny/), [brief](docs/methods/ny.pdf) |
| Arizona | 107 cities, towns and counties | ERA5, each place's own cell (83 cells) | [waterledger.org/methods/az](https://waterledger.org/methods/az/), [brief](docs/methods/az.pdf) |

**Model 1.18** changes the water at power plants, and with it the data center, battery cell plant and supply numbers that count it, and
every state's snapshot is rebuilt for it (built; not released):
- **Tier 1's power plant water takes the thermal plant's energy balance** ([design 0026](docs/design/0026-thermal-plant-user.md)):
  a plant reporting more consumption than its condenser heat can evaporate at its own 2024 heat rate is flagged (`cons>heat`, 57
  plants), and flagged and missing reports, the non-reporters and each state's coal and nuclear plants take the balance's values on
  the fleet's 2024 operating heat rates (EIA-923) for towers, once-through and dry cooling, in place of Macknick et al.'s medians;
  ponds, biomass and solar thermal keep Macknick's. National plant consumption falls 4.1%; the snapshot states' mixes move from
  Minnesota's −32% to Wisconsin's +19%, with withdrawal under 1%. Macknick et al. stay as a reference check with a stated reason for
  every value outside their ranges (`docs/methods/heat_ledger/reference_check.py`).

**Model 1.17** changes the data center, battery cell plant, gas (fuel cells only) and supply numbers, and every state's snapshot is rebuilt for it:
- **Water-cooled chillers follow ASHRAE 90.1's curve** ([design 0021](docs/design/0021-water-cooled-chillers.md)): the
  fixed-loss form of design 0015, fitted to 90.1's water-cooled centrifugal curve within 3%, with no gain below the smallest lift
  the curve covers, in place of a cap of 8 that held in nearly every hour. Towers' electricity falls 0.3-1.3% a year and about
  1 MW per 100 MW in the hottest hour; `carnot_air`'s low end is corrected to 0.584 (COP 2.96 at the rating point).
- **A fifth design, outside air into the halls** ([design 0022](docs/design/0022-outside-air-evaporative.md)), with
  evaporative pads above the operator's setting and air-cooled trim chillers, as most hyperscale fleets run: `outside_air`, in
  the cell runs and `DataCenter(cooling="outside_air")` (not in `scenario.DESIGNS` or on waterledger.org yet). New sampled
  parameter `pad_full`.
- **The grid's plant water without EIA-930 spikes, missing fuel rows or double counts** (design 0008): screened hours, a Theil-Sen
  marginal slope, named plants' factors for fuel rows EIA-923 lacks (Four Corners for PNM), concentrating solar's water as solar,
  and no plant's generation in two balancing authorities (EIA-930 counted Palo Verde in both Arizona Public Service and Salt River
  Project until December 2019). Arizona Public Service's grid withdrawal falls from about 3,700 to 470 gal/MWh.
- **Design totals** (`Site.by_design`, design 0020): the peak day, the cooling plant, the balancing authority's hourly grid water
  and the differences against towers; pads join the default list.
- **Fuel cells are solid oxide** ([design 0019](docs/design/0019-solid-oxide-fuel-cells.md)), and solar and wind can run on a study's
  own forcing ([design 0018](docs/design/0018-supply-on-a-study-forcing.md)); the ERA5 supply path is unchanged.

**Model 1.16** changes the data center and battery cell plant numbers, and every state's snapshot is rebuilt for it:
- **Air-cooled chillers respond to the air** ([design 0015](docs/design/0015-air-cooled-chillers.md)): their COP has a
  fixed-loss term fitted to ASHRAE 90.1's reference curve, so it varies with the air below its cap, and the cap is sampled
  (`air_cop_cap`, 5-7.6) from the same curve and makers' part-load figures. In West Michigan (shared loop, 100 MW) a dry plant's
  peak day falls about 1 MW and its hottest hour rises about 1 MW; towers are unchanged.
- **The operator's switch setting** ([design 0016](docs/design/0016-operator-switch-setting.md)): pads and hybrid go wet at
  the later of a sampled setting (`switch_setting`, 26.5-32.0 C, from what operators state and what their stated time on
  water implies at their sites, `docs/methods/switch-setting/`) and the loop's limit plus its margin. Through model 1.15 they
  went wet at the loop's limit alone, 21.1 C on the shared and chilled plants. Pads' average water falls about tenfold and
  hybrid's five- to sevenfold; their peak day falls about half, since the hottest days are above any setting.
- **Design names say how heat leaves the building**: dry is "Dry coolers or air-cooled chillers (no evaporation)", and every
  design has a closed loop inside (`cooling.CLOSED_LOOP`). Codes are unchanged.
- **`scenario()` starts from pads on hot days** (`assist`) where no cooling is given, as waterledger.org does.

**Model 1.13** adds power supply scenarios ([design 0014](docs/design/0014-power-supply-scenarios.md)) and the shared Monte
Carlo runner, and changes no data center or place number, so it reads model 1.11's snapshots too:
- **The shared runner** (`waterledger_models.runs`): one Monte Carlo loop for every water user type: the draws, the standard
  loads (the run's, the peak day's, full capacity), the daily statistics, grid water and the result names
  ([design 0010](docs/design/0010-water-user-types.md)'s standard treatment). Data centers and battery cell plants run through
  it; every value matches their records from before, apart from the power figures, which differ in the last bit (at most
  5e-16 relative). `extra=` hands a caller each draw's hourly electricity.
- **New gas plants** (`waterledger_models.gas`): combined cycle (on towers, hybrid, assist, dry or lake cooling), simple-cycle
  turbines (dry low-NOx or water injection, inlet cooling as a setting), engines and fuel cells, units dispatched hour by hour
  with hot-weather derate, part load and outages, the condenser on the shared heat rejection. Wastewater goes where new plants'
  does (EIA-860 in aggregate): back to the source for a combined cycle on surface water, the sewer otherwise, with a stream
  discharge (the new `to_stream` return role) or zero discharge as settings. `GasPlantBmi`.
  - **Checked, not tuned:** a turbine's output at 100 F is 78% of its rating (EPA CHP Catalog, 80%); a combined cycle on towers
    at ISO weather gives 158 and 206 gal/MWh consumed and withdrawn against NETL's 186 and 240; against EIA's 2024 fleet, in
    aggregate, 21% under in the Great Lakes at a new plant's heat rate and 12% over at the fleet's own
    ([docs/methods/power_supply](docs/methods/power_supply/)); a year of weather lands inside the published ranges by design.
  - **Fuel cells are solid oxide** (model 1.17; [design 0019](docs/design/0019-solid-oxide-fuel-cells.md)):
    6,600-7,500 Btu/kWh HHV from EIA-923's gas fuel cell plants by age, with the fleet's age a setting (`age_years`, sampled when not
    given); start-up water consumed; the 325 kW server as the unit, with a reserve from the servers' availability.
- **New solar and wind** (`waterledger_models.supply`): PV by the PVWatts chain, within 0.04% of the AC rating of pvlib's in
  every hour of a test year; wind through the IEA 3.4 MW reference turbine's curve; both from ERA5 radiation and 100 m wind
  at the user's own cell (`waterledger_data.era5.fetch_supply`). PV is scaled to what EIA's 2024 tracking fleet delivered (944
  plants, 24.1% against the chain's 28.5% on ERA5; model 1.14), so West Michigan's tracking PV runs near 19%; wind matches its 2024 fleet in flat country (1,069
  plants; model 1.15), and a place whose cell averages under 5.5 m/s at 100 m gets a note, since ridge and pass sites run far above it.
  Land, runoff and one-time construction water and sediment by project size (`supply.land`).
  - **On a study's own forcing** (branch `supply-on-aorc`; [design 0018](docs/design/0018-supply-on-a-study-forcing.md)): PV from
    global horizontal radiation alone (`pv.hourly_from_ghi`; Erbs's split, PVsyst's default, AORC's time stamp checked), scaled by
    `pv.RANGES_AORC` to EIA's 2024 tracking fleet on AORC (0.89 overall, 0.73-1.03 by state, curtailment added back). Wind stays on ERA5's 100 m wind, a stated
    exception: AORC's 10 m wind steps down on January 1, 2018. Scenarios run on it through `supply.scenario.ForcingWeather`. The ERA5
    path's numbers are unchanged to the bit.
- **Scenarios** (`supply.scenario`): resources and a residual rule (the grid by default, or islanded), dispatched hour by
  hour; plants sized once (gas N+1 at the design dry-bulb, renewables by share of annual MWh); surplus exported without water
  credit; unserved hours reported, with the longest run (gas outages last 48 hours on average [A], model 1.14). The grid-only scenario is today's grid water to the bit.
- At a place, `site.estimate(supply=...)` gives `est.supply` for data centers (waterledger 3.18.0); other types follow with design
  0010's facility contract. waterledger.org is unchanged.
- **Dated phases** (`supply.phases`, design 0030, part D, waterledger 3.36.0): a plan whose supply changes on dated steps, such as
  a gas bridge until the grid connection, with the campus's build-out as load multipliers in Basin Ledger's phased-user format. Every
  phase runs in one Monte Carlo on the same weather and draws. `est.supply_phases` gives each phase's results by year and totals over
  a horizon, 20 years by default [A]. A one-phase plan is `est.supply` to the bit. New outputs only: no model version step.

**Model 1.12** adds battery cell plants ([design 0009](docs/design/0009-battery-cell-plants.md)) and changes no data
center or place number, so it skips the snapshots and reads model 1.11's (`waterledger_models.MODELS`):
- **The plant** (`waterledger_models.battery`): the energy to make a kWh of cells (nearly all of it electrode drying, dry
  rooms and formation), the share of it reaching the cooling water and the outdoor air load, hour by hour on the shared
  heat rejection; process water (anode slurry, water leaving in recovered NMP, boiler make-up, other purified water and the
  purification's reject) and staff water. Designs `dry`, `assist`, `hybrid`, `towers` and `lake`; full output by default,
  or a sampled utilization. LFP plants take 1.2-1.7 times the plant energy per
  kWh [A] (Degen et al. 2023: the same energy per m2 of electrode, about 1.67 times the area per kWh).
- **Returns by destination**: tower blowdown, process returns and staff water to the sewer; the lake design's once-through
  water, less its forced evaporation, to the source.
- **What data centers get, battery plants get** ([design 0010](docs/design/0010-water-user-types.md)'s standard treatment,
  Nov 10): water at the power plants (`grid=`, through the same `grid.RunWater`), the full-capacity peak day and highest
  hour, and every design the shared equipment allows. Still to come: the shared Monte Carlo runner, and water limits and
  dissolved mass in `BatteryCellBmi`.
- **Checked, not fit**, at the six U.S. plants with projected water in a DOE environmental assessment, each at its own
  location and size (`examples/battery_cell_plants_ea_check.py`): four inside the model's 80% range, Stanton, TN on the
  medians, Buckeye, AZ just above, and Delta Township (Lansing), MI well above, the most water per GWh/yr of any
  projection. No public figure checks the dry design.
- **Sensitivity** (Sobol' and Morris, `docs/methods/sensitivity/battery/`): with towers, the plant energy per kWh and its
  share to the cooling water carry about 85% of the variance in withdrawal; cycles of concentration carry the sewer flow;
  boiler make-up leads the dry and hybrid designs.
- **Shared by every water user**: the heat rejection with assist's pads (`heat_rejection`), Great Lake once-through cooling
  (`once_through`), daily statistics (`daily`) and water at the power plants in a run (`grid.RunWater`) moved out of
  `datacenter` unchanged, and the old names still import. Cycles of
  concentration and the hybrid's switch margin are each user's own (`heat_rejection.OPERATING`).
- The plant's place-based estimate (`wl.place(...)`) comes with design 0010's water user types; waterledger.org is
  unchanged.

**Model 1.11** adds the campus's water at the power plants hour by hour, and every state's cells are rerun for it
([design 0008](docs/design/0008-power-at-the-grid.md), part 1):
- **The grid component** (`waterledger_models.grid`, `GridWaterBmi`) turns any user's hourly electricity into water at the
  plants of a balancing authority (EIA-930 generation by fuel from 2019, with the BA's 2024 plant water per MWh by fuel and
  month), binned by month, hour and the temperature at the user, on the average mix and the marginal one.
  `GridEmissionsBmi` does the same for the plants' air (CO2, NOx, SO2, CH4, N2O, from eGRID2023's rates by fuel), so on-site
  generation is compared with a grid that carries its own emissions (design 0029).
- **In the cell runs**, for each BA serving the cell's places, so `est.grid_water` gives the place's BA's water for the
  campus's own electricity on the average day and the 1-in-10-year peak day. The table is fit on 2019-2024, the years the
  grid's hours and the cells' weather share, so it runs about 10-16% above 2024's plant water per MWh (methods log,
  Nov 9). Seven Virginia places have no utility in the snapshot and no hourly grid water. The annual power options in
  `est.power_plants` are unchanged.
- **A power plant's withdrawal is at least its consumption** in the state tables, as in the BA table: three plants that
  report consumption and no withdrawal (Florida 46.562 to 46.582 L/kWh withdrawn, North Carolina 33.057 to 33.077).

**Model 1.10** changes the numbers in three ways, and every state's snapshot is rebuilt for it ([design 0007](docs/design/0007-cooling-plants.md)):
- **The cooling plant inside the building is a choice** (`DataCenter(plant=...)`):
  - `shared`, the default: one facility water loop for the air handlers and the liquid racks;
  - `warm`: a separate warm-water loop for liquid-cooled computers;
  - `chilled`: a conventional chilled-water plant.

  Through model 1.9 every plant ran supply air at 27-35 C and liquid racks at 32-45 C, the warm-water best case. Each cell
  is now run for every plant, and the snapshots carry them all (`per_100mw` for the default, `per_100mw_plants` for the
  others). Against model 1.9, the default's hybrid and assist water rises 30-40% on the average day and about 20% on the
  peak day, towers' peak day 6-7%, and peak-day power 5-7 MW per 100 MW of IT; the warm plant stays within 2% of model
  1.9's water (methods log, Nov 8).
- **The weather correction maps the dew point itself** (qm-3), not the dew-point depression, so a hot-day temperature
  correction no longer makes peak days humid. The ERA5 check gains W7, a peak-day wet-bulb criterion.
- **The dry coolers' glycol** has propylene glycol's heat capacity and density (30-40% by volume; Dow's data sheet), not
  water's.

**Model 1.9** (3.12.0) changes the numbers in four ways, and every state's snapshot is rebuilt for it:
- **The dry coolers' glycol loop.** Dry, assist and hybrid plants carry a plate exchanger's approach and a glycol loop pump,
  as towers already did, so dry heat rejection costs more electricity than towers. In West Michigan at central values a dry
  plant takes 2.4% more on average, 7.8% more on the 1-in-10-year peak day and 7% more in the hottest hour. Assist and
  hybrid switch to wet sooner and use more water.
- **Peak-day power** (`power_mw_peak_day_1in10`): the 1-in-10-year peak day's average power at the peak-day load, beside the
  hottest hour at capacity.
- **Station correction on land cells.** Land cells (at least 90% land) are corrected toward the land stations within 100 km,
  as shore cells are toward shore stations ([design 0005](docs/design/0005-era5-quantile-mapping.md); methods log, Nov 6).
- **A place's own electric utility first**, where a larger one is drawn over whole counties (Madison, Bedford, Culpeper).

**Model 1.8** (3.10.0) changed where the cooling weather comes from. The cooling equations were unchanged.
- **Each place's own ERA5 cell.** Every place takes its weather from its ERA5 grid cell (0.25 degrees, about 10 km
  away), 1995-2024, in place of Michigan's eight regions and the other states' one NOAA station per climate division
  ([design 0004](docs/design/0004-era5-weather.md)).
- **The land rule.** Where a place's nearest cell is mostly water, it takes the nearest cell that is at least half land
  (189 places).
- **Shore correction.** Where a cell is under 90% land, its temperature and dew point are corrected toward NOAA and
  Environment and Climate Change Canada stations near the shore within 100 km (619 places;
  [design 0005](docs/design/0005-era5-quantile-mapping.md)).
- **Faster runs.** The runs work 4,096 hours at a time with the same numbers to the bit, about 40 s a cell at ten workers.
- **Snapshot format 3.** The snapshots carry each cell's results (`cells/`). Rainfall, road salt and golf stay with the
  regions and division stations.

Every state is built the same way, from national datasets ([design 0002](docs/design/0002-national-tier.md)), and a state can add
layers of its own that add to the base or replace it where they measure better ([design 0011](docs/design/0011-michigan-on-the-base.md);
`waterledger_data.layers`). Michigan's are the first: EGLE's reported water use and golf courses, domestic wells (Wellogic), trout
streams (DNR), EGLE's listed waters placed in their own watersheds, MPSC's utility territories and its road-salt regions; Ohio's,
Texas's and Virginia's county water use is theirs too, and Texas's utilities are PUCT's certified service areas (HIFLD draws most Texas utilities over whole counties). State rules are not part of a snapshot: a state whose rules have been read
against their primary sources carries a rules file in the package (`waterledger/rules/`; every state on waterledger.org: Michigan, Ohio, Georgia, Virginia, Texas, Wisconsin, Indiana, Minnesota, Pennsylvania, Illinois, New York and Arizona), which
`est.levels` reads for its legal lines; a state without one has no lines and says so. Where a rule applies only inside an area that doesn't follow county lines (Arizona's Active Management Areas, Virginia's groundwater management areas, Texas's groundwater districts, Pennsylvania's Southeastern Ground Water Protected Area), `rules/<st>_areas.json` (built by `tools/rule_areas.py` from the official boundaries) says which places are inside, and a place that straddles an area's edge gets both rules (`wl.rules.place_areas(st, geoid)`); any other state can be built locally with `waterledger build-state ST`.
Adding a state from start to publication, step by step with what each step writes and how to tell it's done, is in
[docs/add-a-state.md](docs/add-a-state.md).

### Data

Each state's data is a dated snapshot at [data.waterledger.org](https://data.waterledger.org), checked against its
manifest and cached on first use ([design 0003](docs/design/0003-data-releases.md)). A published snapshot never changes, and a
package reads the newest one for its own model version (or, for a version that skips the snapshots, the version it names
in `waterledger_models.MODELS`), so a new model's numbers don't reach an older package. An estimate's `model_version` is the model of the data it read. Offline, the newest cached snapshot is
used. If no snapshot can be had, the package can build the state from the public sources instead (15 to 30 minutes the
first time, resumable):

| Setting | Values |
|---|---|
| `WATERLEDGER_FALLBACK` | `ask` (default at a terminal), `build`, `fail` (default in scripts) |
| `WATERLEDGER_DATA` | `snapshot` (default) or `live` (skip snapshots, build from the sources) |
| `WATERLEDGER_DATA_DATE` | pin a snapshot date to reproduce an old result |
| `WATERLEDGER_WORKERS` | cooling runs at once in a local build: one by default, every core under `waterledger build-state` |

**Citing the data.** Each state's data has its own Zenodo record, separate from the software's: the record's concept DOI cites
every version, and each deposited snapshot has a DOI of its own, listed in `data.waterledger.org/<ST>/dois.json` ([design
0032](docs/design/0032-state-data-dois.md)). A deposit is one zip of the snapshot exactly as published, under CC BY 4.0; the
sources' terms and the attribution they ask for are in [docs/methods/data-licenses.md](docs/methods/data-licenses.md). After
`waterledger publish`, `waterledger doi ST --date <date>` checks the published snapshot against its manifest, zips it and deposits it
(`--dry-run` to see the metadata and zip, `--sandbox` for sandbox.zenodo.org). It reads the token from the macOS keychain (service
`waterledger-zenodo`) or `ZENODO_TOKEN`, and sends `dois.json` to R2 only with `--write-r2`.

### The models directly

```python
from waterledger_models.datacenter import run_ensemble, summarize
from waterledger_models.weather import fetch_open_meteo

w = fetch_open_meteo(42.88, -85.52, cache=".cache/grand_rapids.json")     # 30 years of hourly weather, best match
ds = run_ensemble(w.time.values, w.air_temperature.values, w.relative_humidity.values, mw=300, n=400)
s = summarize(ds)                                    # (design, stat, quantile), staff water included
s["withdrawn"].sel(design="towers", stat="peak_1in10")      # million gallons on a 1-in-10-year peak day

from waterledger_models.datacenter import physics
physics.RANGES["switch_margin"], physics.SOURCES["switch_margin"]    # a parameter's range and where it comes from

from waterledger_models.battery import plant                             # a battery cell plant, per GWh/yr of cells
times = [str(t)[:16] for t in w.time.values]
r = plant.run_location(times, w.air_temperature.values, w.relative_humidity.values, gwh=43.75, chemistry="nmc")
r["towers"]["withdrawn_avg"]["p50"], r["towers"]["to_sewer_avg"]["p50"]  # MGD: the median withdrawal and flow to the sewer
```

### Step by step through BMI

```python
from waterledger_models.datacenter import CoolingWaterBmi
from waterledger_models.weather import design_dry_bulb

m = CoolingWaterBmi()
m.initialize({"design": "hybrid", "it_capacity_mw": 300,       # or a YAML file with the same keys
              "humidity": "specific",                            # NextGen's AORC: specific humidity and pressure, converted inside
              "parameters": {"design_db": design_dry_bulb(t2m)}})   # a hybrid's 0.4% design dry-bulb, from the place's hourly record
m.set_value("atmosphere_bottom_air__temperature", ...)           # this hour's inputs
m.update()                                                       # computes the hour; outputs change only here
m.get_value("data_center_cooling_water__withdrawal_volume_flux", ...)
```

Under a water rule, set `water_user_water__withdrawal_volume_flux_limit` (m3 s-1) or `water_user__dry_mode_flag` before
`update()`. The heat still goes: a hybrid or assist plant moves it to dry coolers and chillers, at more electricity, and a towers
plant sheds the load it can't cool. `data_center__unremoved_heat_power` reports what isn't removed. With intake concentrations
set, the component reports the dissolved mass in its return and the return's temperature (design 0006).

`waterledger_models.battery.bmi.BatteryCellBmi` runs a battery cell plant the same way (`design`, `capacity_gwh`,
`chemistry`), reporting the water user roles, the return split to the sewer and to the source, electricity and fuel burned
on site. It has no water limits yet. `waterledger_models.gas.bmi.GasPlantBmi` serves the demand set each step
(`power_plant__electric_power_demand`) and reports what it served and could not, its fuel and the water roles, and what
its stacks emit (design 0029: CO2, methane, NOx, CO, VOC, particulate matter, SO2 and formaldehyde, from `waterledger_models.air`),
so an on-site plant's air comes with its water in the same run. It also reports its gas's upstream: methane lost producing
and carrying the gas, and the water used to produce it, by supply basin (`waterledger_models.gas.upstream`: MethaneAIR's basin loss
rates, transmission from Alvarez et al. 2018, fracturing water per GJ by play), so on-site gas is never counted from the fence in.
`waterledger_models.diesel.bmi.EmergencyDieselBmi` is a campus's emergency generators and diesel fire pump (`units`, `unit_kw`,
`fire_pump_kw`), run in the hours a coupler sets (`power_plant__electric_power_demand`, `fire_pump__shaft_power_demand`): tests and
load sheds, never dispatch. It reports the same air outputs as the gas plant, from the federal standards the engines are certified to
(40 CFR 60 Subpart IIII: Tier 2 above 560 kW, Table 4 for fire pumps) and AP-42's diesel factors, or a permit's own, with the fire
pump's part apart for its own stack. Its water is zero (radiator-cooled engines) and its carbon and energy close every step.

`waterledger_models.ponds.bmi.CoolingPondBmi` is a cooling pond that keeps state (design 0024): a plant's heat (`heat_mw`,
a data center's `it_capacity_mw`, or set each step) into a pond whose volume, temperature and dissolved mass carry from one
step to the next. Makeup holds its level and blowdown its cycles of concentration. Under a withdrawal limit it gives up
blowdown, then draws down and warms. It reports all its evaporation as consumption, and beside it what the same pond with no
plant heat would evaporate.

`waterledger_models.ponds.bmi.TailingsPondBmi` is a tailings pond (design 0025): a mine's impoundment and the mill's water
around it. The mill's water follows from its tailings solids; reclaim from the pool comes first and makeup covers the rest.
The settled tailings lock water in their pores, counted as consumption, and fill the impoundment over its life. Water above
the operating capacity is released, or held to the crest with zero discharge. Under a limit the mill processes only what its
water allows and reports what it lost.

`waterledger_models.ponds.bmi.WastewaterLagoonBmi` is a wastewater stabilization lagoon (design 0027). A town's sewage goes
into cells in series, which hold it for months. It evaporates and seeps to the aquifer, and is discharged only in the
permit's spring and fall windows, at the permit's drawdown and event limits, or on a replayed dated series such as the DMR
flows. Seepage and discharge are reported as separate returns, so a framework can send one to the ground and the other to
the stream.

`waterledger_models.thermal.bmi.ThermalPlantBmi` is a thermal power plant (design 0026): steam, combined cycle, turbine or
engine, on once-through, tower, pond or dry cooling, generating what the grid dispatches (`power_plant__electric_power`). Each
step closes its energy balance (fuel heat = electricity + heat to water, sensible and latent, + heat to air + stack) and its
water balance, and ties them. The weather sets a tower's evaporation, warm cooling water lowers its efficiency, and a limit on
the water (flow, withdrawal, consumption, a discharge permit) lowers what it can generate: it reports curtailment apart from
derating, and the capacity it has for the next window. It runs on the fleet's operating heat rates, and its water per MWh
at the design point is reported beside tier 1's published factors, not fitted to them.

`waterledger_models.users` holds the existing water users a basin study carries (design 0028), daily, on one frame: the same
role names, returns by destination (sewer, stream, ground, land) and a provenance label on every output (reported, permit,
declared, range, ratio, model or input). Each runs in one of three modes: `replay` reports its record, `constrained` holds its
model to the record's total for each month or year, and `free` is the model alone.

- `users.declared.DeclaredUserBmi` is a user known by a rate, a monthly shape, a permitted volume or a record (daily, monthly or
  annual). Replay gives a daily record back to the bit. Consumption is a fraction or product, and constituents, storage, power
  and fuel are reported only where declared.
- `users.supply_system.SupplySystemBmi` is a town's water supply system: demand by class each day from people and weather
  (indoor, lawns and the rest outdoors, pools, commercial), distribution and treatment losses, and returns to the sewer, the ground
  and land with nitrogen and chloride. In constrained mode a month's difference from the record goes on outdoor water first. A
  campus on the town's water comes off its record, so nothing is counted twice.
- `users.homes.HomeWellsBmi` is a group of homes on their own wells and septic (a HUC-12), each well an array entry with its own
  water column. A dry well stops drawing, and its septic return with it, until the head recovers.

Weather comes only through the inputs, so every user runs on the study's one forcing. `waterledger_data.records` reads the
records they replay or are held to, as the agencies serve them (ECHO DMRs, SDWIS, EGLE, Virginia DEQ, TWDB intake reports).

```python
from waterledger_models.users.declared import DeclaredUserBmi

u = DeclaredUserBmi()
u.initialize({"start_date": "2024-01-01", "mode": "constrained",
              "record": {"2024-01": 15500, "2024-02": 14500},   # m3 withdrawn by month, or a waterledger_data.records reader's rows
              "rate_m3_day": 400, "returns": {"sewer": 0.85}})
u.update()                                                       # one day: 500 m3 withdrawn (January's record over 31 days), 425 to the sewer
u.get_mode(), u.get_provenance()                                 # "constrained"; the withdrawal is "reported", the split "declared"
```

Every component has `get_state()` and `set_state(text)` (after CSDMS bmi PR #112): the whole state as one JSON string, exact
to the bit. A component initialized the same way carries on from it, so scenarios can start from a shared warm-up. A state is
refused by a component set up differently. Every component also reports its mode (`get_mode()`) and each output's provenance
(`get_var_provenance(name)`), and one with a calendar states its time 0 in `get_time_units()` ("s since 2024-01-01T00:00:00"), so
a framework can hold it to its own clock.

A component of your own at one point can build on `waterledger_models.datacenter.ScalarPointBmi`, which supplies every BMI
function but `initialize()`; its docstring has the contract. `waterledger_models.hydrology.stream_depletion` takes arrays,
for a well's response at every step of a run.

More in [examples/](examples/): a BMI coupling loop, eight Michigan locations in parallel, a STAC catalog of results, and the
battery cell plant model at every U.S. plant with projected water.

### Facility types

`Site.facility` takes any registered facility type (`waterledger.facilities`, [design 0010](docs/design/0010-water-user-types.md)):
`DataCenter` (`it_mw`, `cooling`, `plant`) and `BatteryCellPlant` (`capacity_gwh`, `design`, `chemistry`, `utilization`, `settings`).
A dict without `kind` is read as a data center. Each type declares its `DESIGNS`, which are `EVAPORATIVE` (the default source and
wastewater rules), its `size`, how its estimate is obtained (`results`), its BMI component (`bmi_config`) and two hooks,
`backup_generator_mw` and `cooling_blowdown`, each `None` where a type has none. Everything after `results` (comparisons,
equivalents, before and after, runoff loads, levels, power plant water) reads only the water and electricity roles and these hooks.
A new type is a subclass registered with `@register`; the shared conformance tests (`tests/test_facility_contract.py`) then run on it.

## Stability

The public API is `wl.place`, `Place`, `Context`, `Site`, `Estimate`, the facility contract (`Facility`, its hooks and the registered
types), the water user role names and standard statistic names, the BMI components and their role names, and the command line. Within
3.x it only grows: a breaking change to it waits for 4.0. A name replaced in 3.x keeps working, raises a `DeprecationWarning` naming its
replacement, is listed under **Deprecated** in [CHANGELOG.md](CHANGELOG.md), and is removed only in 4.0. Internal modules and names
with a leading underscore may change in a minor release. The numbers are versioned separately, by `MODEL_VERSION` (below).

## Model version

Three version numbers, each with one meaning:

- **Package versions** (semver) change with the code: a major version for breaking changes.
- **`waterledger_models.MODEL_VERSION`** (now 1.18) changes when the numbers change; the golden test fails until that is
  done deliberately. Every published estimate names the model version that produced it. One version covers every water
  user type. `waterledger_models.MODELS` records, from 1.12, which types a version changes and the model of the snapshots it
  reads: a version that leaves the snapshots' numbers alone (data centers, the places' water and power) skips them and reads
  the last rebuilt ones. Model 1.12 adds battery cell plants and reads model 1.11's snapshots and cell runs, so a data center
  estimate still names model 1.11. Model 1.13 adds gas plants and supply scenarios the same way, and model 1.14 changes them
  (outages that last days, PV against the 2024 fleet), and model 1.15 wind against its fleet. Model 1.16 changes the data
  center and battery numbers (air-cooled chillers, the operator's switch setting), and every state's snapshot is rebuilt for it;
  model 1.17 changes them again (water-cooled chillers, the outside air design, the grid's water) and rebuilds them, and model 1.18
  puts tier 1's power plant water on the thermal plant's energy balance and rebuilds them.
- **The snapshot format version** (now 3, in each snapshot's manifest) changes when the structure of a state's data
  files does. Format 3 (from model 1.8) carries cooling by ERA5 cell (`cells/`). The package still reads format 2, which the
  published model 1.7 snapshots are.

## Development

```bash
uv sync                  # one environment with all three packages, editable
uv run pytest            # unit tests, the golden model test and the ensemble-to-loop checks
uv run pytest -m live    # every public data source still answers
WATERLEDGER_FETCH=1 uv run pytest tests/test_reproduction.py    # reproduce the published estimates (downloads weather)
uv run waterledger build-state OH       # build any state, Michigan included, from the public sources (resumes from its cache)
uv run waterledger snapshot OH --out snapshots && uv run waterledger check-snapshot OH --dir snapshots
```

Checks: `tests` runs on every push (lint, tests on Python 3.11 to 3.13); `nightly` runs `tests` again, runs the tests on the
newest release of every dependency (Python 3.11 and 3.13 on Linux, 3.13 on macOS and Windows), builds the packages, tests the built
wheels in a clean environment, checks the data sources and reproduces the published estimates, and opens an issue if
anything fails (the snapshot tests need the ERA5 cell runs, so they skip there and run where the runs are); `publish` releases to PyPI from a `v*` tag by trusted publishing; `build-state` builds a state's layers on
GitHub (its snapshot needs the ERA5 cell runs, so they are written and checked locally and published with `waterledger publish`).

Paths (download cache, site output) come from `WATERLEDGER_CACHE` / `WATERLEDGER_SITE` or a `waterledger.toml` (see
`waterledger_data.config`).

### The ERA5 runs

The cooling numbers come from one run per ERA5 cell and cooling plant: about 9 hours for the five states' 1,507 cells,
model 1.11's three plants and the grid's hourly water, at twelve workers on one machine, on the compiled hourly loop
(`datacenter.kernel`), in parts started by hand ([design 0004](docs/design/0004-era5-weather.md), section 3). Each part fetches its cells from Open-Meteo's open
copy of ERA5, corrects them toward nearby stations ([design 0005](docs/design/0005-era5-quantile-mapping.md)), runs them and writes
`CACHE/era5/runs/model<version>/<cell>.json` as each finishes, so a stopped part resumes where it stopped:

```bash
uv sync                                              # the workspace includes waterledger-data[era5] (omfiles, s3fs) for the open copy
uv run waterledger era5 cells TX --part 1/3           # what a part holds, and how much of it is done
uv run waterledger era5 run TX --part 1/3 --workers 10
```

Saving to R2 is optional and off unless set up. With it on, each raw cell series goes to the private bucket `waterledger-raw` at
`era5/<cell>/<fetch date>.npz` (with its request and checksum) and each result to `runs/era5/model<version>/<cell>.json` as it
finishes. A file R2 already has with the same checksum is skipped. Before a part starts, whatever R2 has and this machine
doesn't is pulled, so a part can be restarted on another machine. A failed upload warns and keeps the local file; it never
stops the run.

Publishing uses the same setup, with the public bucket `waterledger-data` behind data.waterledger.org: `waterledger publish ST --dir
snapshot --build build-report/ST_build.json` uploads a snapshot written and checked on this machine, the files first, then its
manifest, then `latest.json`. It stops before sending anything if the snapshot has no checks or its date is already published.

| Setting | R2 through |
|---|---|
| `WATERLEDGER_R2=wrangler` | the wrangler login on this machine (`npx wrangler login`) |
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` | R2's S3 API, with a token limited to the bucket (`uv sync --extra r2` for boto3) |
| `WATERLEDGER_R2=off`, or `--no-r2` | nothing: off |

## Contributing and project standards

Corrections, bug reports and proposals are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Contributions follow EPA's
guidance on environmental models and the federal Information Quality Act guidelines, and the
[data problem](https://github.com/northlinehydrology/waterledger/issues/new?template=data-problem.yml) form is the
project's request-for-correction process. Also: [governance](GOVERNANCE.md), [code of conduct](CODE_OF_CONDUCT.md),
[security policy](SECURITY.md) and [how to cite](CITATION.cff).

To cite the software, use [doi:10.5281/zenodo.23982423](https://doi.org/10.5281/zenodo.23982423) (all versions;
each release also has its own DOI). Details in [CITATION.cff](CITATION.cff).

BSD 3-Clause. Copyright Northline Hydrology.
