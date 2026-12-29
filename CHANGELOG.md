# Changelog

Package changes (code). Changes to the numbers are listed by model version on the Water Ledger methods page.

## Unreleased

- waterledger-data. **Cooling-reservoir plants on one basis** (design 0024, part 3; methods log, Dec 28, 2026).
  `tables/state_power_water_2024.csv`, `ba_fuel_water_2024.csv` and `state_fuel_water_2024.csv` are rebuilt with every pond plant's
  consumption put on forced plus natural evaporation: its report read as forced-only or total against the cooling pond balance on ERA5
  2024, with natural evaporation counted over the area its average heat needs (2.84 acres per MW [A]). The plant table is
  `docs/methods/power_water/pond_basis_2024.csv`, written by `pond_basis.py`. Pond plants' consumption rises 40% (213 to 298 billion
  gallons in 2024), all U.S. plants' 8.8%. ERCOT's consumption factors: coal 485 to 696 gal/MWh, gas 176 to 214, nuclear 672 to 778.
  Withdrawal doesn't move outside SD and OK. `MODEL_VERSION` is not bumped yet. The state table reaches a place's context directly
  (`energy.state_power_water`). The hourly grid water is fit in the stored cell runs (`national.era5.grid_factors`), so it moves
  once they're rerun.
- waterledger-data and waterledger-models. **Natural evaporation only for reservoirs built for cooling, and never as marginal** (design
  0024, part 3; methods log, Dec 29, 2026). `docs/methods/power_water/pond_reservoirs.csv` records each pond plant's water body, who
  built it and for what. 8 plants on city, Corps, hydro or natural lakes are charged forced evaporation only. Mountain Creek Lake takes
  TWDB's 2,710 acres in place of the counted 155. New columns, adding back to the totals: `ba_fuel_water_2024.csv`
  `consumed_forced_gal_mwh`, `consumed_natural_gal_mwh`, `withdrawn_forced_gal_mwh`, `withdrawn_natural_gal_mwh`;
  `state_power_water_2024.csv` `consumed_forced_l_per_kwh`, `consumed_natural_l_per_kwh`; `state_fuel_water_2024.csv`
  `reported_consumed_natural_gal_mwh`. `energy.ba_fuel_water` returns `consumed_forced`, `consumed_natural`, `withdrawn_forced` and
  `withdrawn_natural` per fuel, `energy.state_power_water` returns `consumed_forced` and `consumed_natural`, and `grid930.intensity`
  returns `consumed_forced` and `withdrawn_forced`. `grid.fit` takes `consumed_forced` and `withdrawn_forced` and fits the marginal
  slope on them. `national.era5.grid_factors` passes them, so the averages stay the totals and the marginal leaves natural evaporation
  out. Pond plants' consumption is 293,798 million gallons (298,349 in the first build, 213,050 before), all U.S. plants' 1,045,434.
  ERCOT's average consumption factors: coal 696 gal/MWh, gas 196 (213 in the first build), nuclear 778; forced: coal 378, gas 165,
  nuclear 358. Texas's state consumption is +21% on 3.38.1 (+25% in the first build).

## 3.38.1 (Dec 28, 2026; model 1.18)

- waterledger-models. **`CoolingWaterBmi` steps a campus at 0 MW.** A campus closed or not open yet, such as a phase of one that grows,
  stopped the run with a `ZeroDivisionError` from 3.32.0 to 3.38.0. It now takes its base staff water and no cooling water or power,
  counts no setpoint hours lost, and books the staff water's heat. No number changes for a campus above 0 MW, and `MODEL_VERSION` stays 1.18.

## 3.38.0 (Dec 27, 2026; model 1.18)

- waterledger. **The gas plant's own air in `est.supply`.** `SupplyScenarioEstimate.gas_air_t`: metric tons a year at the on-site gas
  plant's stacks for each species `waterledger_models.air` reports (CO2, methane, NOx, CO, VOC, PM, SO2, formaldehyde), from the plant's
  fuel and net output at p10, p50 and p90, with its NOx controls (selective catalytic reduction on a new turbine by default,
  `air.default_scr`). It is `supply.gas_air_t`, which `supply_phases` now shares, so a phased plan's gas tons are unchanged. `None` without a
  gas plant. No number changes, and `MODEL_VERSION` stays 1.18.

## 3.37.0 (Dec 22, 2026; model 1.18)

waterledger-models' BMI weather inputs take the CSDMS Standard Names the BMI wrappers share (swatplus-bmi, hecras-bmi, hechms-bmi,
epaswmm-bmi, aermod-bmi), one name per quantity, so a framework sets the same variable on every component. Names only: no number
changes, and `MODEL_VERSION` stays 1.18.

- waterledger-models. **Renamed BMI inputs** (`waterledger_models.datacenter.bmi.RENAMED`), in every component that has them
  (`CoolingWaterBmi`, `LakeCoolingBmi`, `BatteryCellBmi`, `GasPlantBmi`, `ThermalPlantBmi`, `CoolingPondBmi`, the outdoor-water users):
  - `atmosphere_bottom_air_flow__speed` -> `atmosphere_bottom_air_flow__reference_height_speed`
  - `atmosphere_bottom_air__max_of_temperature` -> `atmosphere_bottom_air__diurnal_max_of_temperature`
  - `atmosphere_bottom_air__min_of_temperature` -> `atmosphere_bottom_air__diurnal_min_of_temperature`
  - `atmosphere_bottom_air_water_vapor__relative_saturation` -> `atmosphere_bottom_air_water~vapor__relative_saturation`
  - `atmosphere_water__liquid_equivalent_precipitation_rate` -> `atmosphere_water__precipitation_leq-volume_flux`
  - `land_surface_air__pressure` -> `atmosphere_bottom_air__pressure`
- waterledger-models. **Precipitation in m s-1 at the BMI.** `atmosphere_water__precipitation_leq-volume_flux` takes and reports m s-1,
  as in every other wrapper and Basin Ledger (`CoolingPondBmi`, `TailingsPondBmi`, `WastewaterLagoonBmi`, and the homes, turf and
  supply-system users); the components convert to their own mm s-1 inside, so no number changes. The deprecated old name keeps mm s-1
  (`get_var_units` says so, and `get_value` and `set_value` convert); it has no `get_value_ptr`, since its array is in m s-1.
- Design 0029 uses aermod-bmi's renamed variables (`source_exit_flue-gas__temperature`, `source_exit_flue-gas_flow__speed`,
  `atmosphere_air_pollutant__mass_concentration:<group>`, `land_surface_pollutant__one-hour_time_integral_of_dry_deposition_mass_flux:<group>`).

**Deprecated** (kept, with a warning, through 3.x): the six old input names. `set_value`, `get_value`, `get_value_ptr`, the `get_var_*`
functions and `get_var_provenance` read an old name as its new one and raise a `DeprecationWarning`; `set_state` reads a state saved
under the old names. `get_input_var_names` lists only the new names, so a framework that sets the inputs a component lists must use
them.

## 3.36.0 (Dec 20, 2026; model 1.18)

Power supply scenarios (`est.supply`) close their gas plant's water and energy balances at every percentile and return its fuel, and
hourly grid water no longer goes missing without a word. No model change: `MODEL_VERSION` stays 1.18. The campus's own numbers are
unchanged; found by Northline's optimizer at Copper Ridge (Culpeper, VA, 300 MW).

- waterledger-models. **Joint percentiles** (`runs.Supplied.joint`, `runs.joint_percentiles`): a balance's parts are reported at the
  draws that give its total's p10, p50 and p90 (np.quantile's linear rule: one draw, or the same two draws at the same weight), beside
  each part's own percentiles. The supply scenarios declare two: withdrawn = consumed + returned (to sewer, source and stream) for the
  gas plant's average day, and fuel = net electricity + heat rejected.
- waterledger. **`est.supply` gas water from one set of draws.** `gas_consumed["avg"]` and `gas_returned` are now at the draws of
  `gas_withdrawn["avg"]`'s percentiles, so they add up at p10, p50 and p90. Separate medians missed by up to 11% of the plant's withdrawal
  at Copper Ridge; now within 1e-16 MGD (towers, a 150 MW combined cycle firm at half the load, 40 draws: withdrawn 0.640 = consumed
  0.516 + returned 0.125 MGD at p50). Peak days stay each flow's own 1-in-10-year day.
- waterledger. **`est.supply` fuel.** New `gas_fuel_mw` (MW HHV, average hour), and `gas_served_mw` and `gas_heat_rejected_mw` (condenser,
  stack and other losses, and the plant's own use) at fuel's draws. Copper Ridge, towers: fuel 227.5 MW, electricity 111.5 MW, heat
  115.9 MW at p50 (6,959 Btu/kWh HHV).
- waterledger-data. **EIA-930 builds on first use.** An empty cache (`<cache>/grid930/ba`) builds every BA's file from EIA's six-month
  files for `RUN_YEARS`, 2019-2025, the published runs' years (about 600 MB). A new working folder had none, so `grid_factors` left PJM
  out at Culpeper's cell (38.50, -78.00) and `est.supply` had no grid water there. A cache with files never rebuilds.
- waterledger. **A BA left out is said.** `grid_factors` warns, naming the BA and why (no EIA-930 file, no plant water factors, under a
  year of hours in common); `est.supply` adds a note to a grid-residual scenario with no grid water (`grid_water` None means not
  estimated, not zero).
- waterledger. **Border cells carry both states' BAs.** A cell on a state line has one run file; a cell already run for one state was
  skipped by the other, so the other's BA had no grid factors there. `waterledger era5 run` now reruns such a cell with both states' BAs
  (its other numbers are the same draws and weather). Checked in all 12 states: every BA a state's places use has EIA-930 hours, plant
  water factors and over a year in common with the weather. 41 cells lack a BA in model 1.18's runs, and 130 places take that BA, so
  their `est.grid_water` is None: New York 64 (NYIS, on PJM-only runs along the Pennsylvania line, among them Binghamton, Endicott and
  Vestal), Michigan 25 (MISO; Monroe, Lenawee and Hillsdale county places on PJM-only runs), Illinois 21 (PJM;
  Calumet City, Lansing, South Holland and other south Cook, Will and Kankakee places on MISO-only runs), Indiana 13 (MISO; Rising Sun,
  Greendale and other places along the Ohio line, on PJM-only runs), Wisconsin 7 (MISO; Kenosha, Pleasant Prairie and Bristol on a PJM-only run). Texas's
  4 short cells have no place that takes the missing BA. The 41 cells need a rerun and those five states new snapshots.
- waterledger-models and waterledger. **Dated phases of power supply** (design 0030, part D). A supply plan in dated phases
  (`supply.phases.Phased`, `phases.bridge()`), with the campus's build-out as load multipliers in Basin Ledger's phased-user format,
  gives `est.supply_phases`: each phase's results by calendar year and totals over a horizon of 20 years [A]. The results are local and
  grid water, the gas plant's fuel and stack air by species, and unserved MWh. Every phase runs on the same weather and draws. Assumptions:
  a phase sized at its highest load [A]; a bridge's default plant is engines on radiators in 20 MW units [A]; standby is 100 hours a
  year [A, the federal limit on readiness runs for emergency engines, to verify]. New `Scenario.load_multiplier` and `Gas.standby_hours`;
  at their defaults every existing number is the same to the bit.

### Grid air in the estimate (design 0029, round 6; 0030 Part E)

New outputs; no number already published moves, and `MODEL_VERSION` stays 1.18.

- waterledger. **`est.grid_air` and each supply scenario's `grid_air`**: CO2, NOx (as NO2), SO2, CH4 and N2O at the place's
  balancing authority's plants for the user's own hourly electricity, metric tons a year and kg on the 1-in-10-year peak day,
  average and marginal. Each hour is the grid MWh × that hour's rate, from EIA-930's mix × eGRID2023's rates by fuel class, fit on
  the cell's weather like the grid water (`national.era5.grid_emission_factors`). A supply scenario whose residual isn't the grid
  has zero grid air.
- waterledger-models. `grid.RunAir` and `grid.emission_lookup`; `runs.run_location(air=...)`, passed through the data center and
  battery cell runs.
- waterledger. **Stored cell runs from before 3.36.0 carry no grid air**, so `est.grid_air` is None at their places until
  `waterledger era5 run ST --add-grid-air` reruns them (same draws and weather, so the water is unchanged) and the snapshots are
  rebuilt. `est.supply` and battery cell plants fit at the place and have it now.
- Check: the 53 BAs in `docs/methods/power_air/compare_egrid_2023.csv`, fit on their 2023 hours and applied to their own 2023
  generation, come within 5% of eGRID2023's BA rate for the median BA (CO2 4.46%, NOx 5.00%).

## 3.35.0 (Dec 18, 2026; model 1.18)

`waterledger.scenario` works in every state Water Ledger publishes, so a review can be drafted for any of them from the same files the
page reads, and a place's grid follows the utility that serves it (Houston's power plant water is ERCOT's, was MISO's). No model change:
`MODEL_VERSION` stays 1.18. The campus's own water is unchanged everywhere; the power plant water (`est.grid_water`) changes at the 236
places whose grid moves, and Texas needs a new snapshot (its utility layer) for its 181.

**A place's grid (Dec 18).** HIFLD's territories draw most Texas utilities over whole counties, and a place's first utility is the one with
the most EIA customers, so Entergy Texas (MISO) came first at Houston, over 97% of it on HIFLD's map, though CenterPoint (ERCOT) serves it.
- waterledger-data. **Texas's own utility layer** (design 0011, `layers.tx_utilities`, source `puct_territory`): the Public Utility
  Commission of Texas's certified service areas (investor-owned, cooperative and municipal, 2023), each matched to its EIA-861 utility
  (`energy.puct_utilities`, by a shared name word and the largest overlap with HIFLD's territory), ranked at each place by share of its
  area. A utility's grid (`energy.puct_ba`) is PUCT's ISO where it names one, unless EIA-861 names another RTO (Jasper-Newton's and
  Southwest Arkansas's cooperatives, in MISO); HIFLD's control area where PUCT names none or several (El Paso Electric; cooperatives in
  two grids) [A]. HIFLD's control areas come last because they are older: they have Lubbock in SPP, which joined ERCOT in 2021-2023.
  Every Texas place is covered; a place PUCT's areas miss would keep HIFLD's.
- waterledger. **`place_ba`: a sliver doesn't set the grid.** Where the first utility covers under 10% of the place (`SLIVER`) and every
  other utility covering at least half of it with sales is on one other grid, that grid is the place's: Elkhart, Indiana (NIPSCO on 2.6%
  of it, Indiana Michigan Power on the rest) is PJM, was MISO. Where they disagree the first utility stands [A].
- waterledger. **A cell's runs carry its layer's grids.** `era5.cell_bas` adds the state's own utility layer to energy.json's utilities,
  so a cell's runs cover the grid the estimate takes. Texas's Lubbock and Electra cells were rerun (ERCOT and MISO added); every number
  they had before is the same to the bit.
- Places whose grid changes (old to new), all 12 states: Texas 181 (MISO to ERCOT 110, among them Houston and all of Harris and
  Galveston counties, Katy, Bryan, Lufkin, Nacogdoches; SPP to ERCOT 58, among them Midland, Odessa, Tyler, Wichita Falls and Lubbock;
  El Paso Electric to ERCOT 3, Culberson and Hudspeth counties and Dell City, on Rio Grande Electric Cooperative; SPP to MISO 5, Shelby
  County's Deep East Texas Electric Cooperative and Electra's own utility, which PUCT lists in MISO [A]; ERCOT to SPP 4, King and
  Stonewall counties, Van and Yantis; ERCOT to MISO 1, Timpson). Minnesota 29 (MISO to SPP: townships and counties
  served by Lyon-Lincoln, Sioux Valley and Traverse cooperatives, East River and Basin members). Indiana 12 (MISO to PJM, Indiana
  Michigan Power's). Illinois 9 (PJM to MISO, ComEd slivers in Ameren townships). Pennsylvania 3 (PJM to NYISO, Pike County Light &
  Power). Arizona 2 (Cochise County and Page to WALC). Every other place keeps its grid.
- Citation `puct_territory`.

waterledger. **`waterledger.scenario` in any state.** A place's state comes from its GEOID (`state_of`), and every reader after
`place()` uses that state's files: `data(name, state)` (the local site's `<site>/<st>/data`, else the published file, cached; Michigan's
as before), `find(..., state=)`, `cell`, `septic_rule`, `cooling` and `estimate`. Where the package and the page still differed, the
package now reads what the page reads:
- `lonlat` uses the state's map projection from `map.json`, not Michigan's former builder's constants. Michigan's map points move: Gaines
  Charter Township's from 42.907 N to 42.805 N, inside the township. Plant distances from it change by about 0.1 km (Saline STP from
  Saline Township, 6.6 to 6.7 km).
- `near_system` reads the place's `ns` (the package's nearest sizable system, from the place to the edge of the service area) before the
  older fields; with plants chosen (`pl`) and no `ns`, there is none. Lowell Charter Township's nearest system: 3.4 km, was 4.8 km
  (center to center).
- New `plants_for`, `serves`, `SURVEYED` and `incorporated`, as the page's `plantsFor`, `serves`, `destFor` and `incorporated`:
  `dest_for` takes a plant the survey's sewers reach as reached at any distance, and a site's starting land follows `incorporated`
  (cities, villages, towns and boroughs; not CDPs or New York towns).
- Citation `eia923_2024` drops Michigan's 2024 total, since every state cites it for the method.

waterledger-data. `waters.plant_name` capitalizes as the page does, only at the start of a word: "69th Street Plant", was "69Th".

## 3.34.0 (Dec 16, 2026; model 1.18)

A component for a campus's emergency diesel engines. No model change: `MODEL_VERSION` stays 1.18. Every output of every 3.33.0
component is the same to the bit. No estimate, snapshot or page changes.

waterledger-models. **`EmergencyDieselBmi`** (Dec 15; design 0029, round 5), for the Saline-Raisin study's 14 emergency generators and
diesel fire pump, which nothing could run (`GasPlantBmi`'s engines are natural gas). `waterledger_models.diesel`: the generators
(`units`, `unit_kw`) and fire pumps (`fire_pumps`, `fire_pump_kw`) run for the MW asked each step (`power_plant__electric_power_demand`,
`fire_pump__shaft_power_demand`), set by a coupler from a schedule. It reports electricity and shaft power made and unserved, fuel
(HHV), rejected heat, zero water [A: radiator cooled], `water_user_<species>__emission_rate` for every species `GasPlantBmi` reports,
and `fire_pump_<species>__emission_rate`, the fire pump's part.
- Factors in g per brake kWh: generators at Tier 2 above 560 kW (40 CFR 1039 appendix I, Table 2, through 40 CFR 60.4205(b) and
  60.4202), fire pumps at Table 4 to Subpart IIII; NOx the whole NMHC + NOx standard [A]; VOC and formaldehyde from AP-42 Sec. 3.4 or
  3.3 by size; methane from 40 CFR 98 Table C-2; SO2 from 15 ppm sulfur (40 CFR 1090.305(b)); fuel at AP-42's 7,000 Btu/hp-hr;
  alternators at 0.96 [A]. `emission_factors` and `fire_pump_emission_factors` take a permit's (any species but CO2).
- Engines no carried standard covers (generators of 560 kW or less, fire pumps under 130 kW, model years before the standards') need
  the permit's NOx, CO and PM, and are refused without them.
- Tests: carbon (CO2 the fuel's carbon less CO, VOC and methane) and energy (fuel = electricity + shaft + rejected heat) close every
  step, with defaults, permit factors and other settings; the factors are the cited ones; the fire pump's part is its own; the
  conformance test, the state test and CSDMS bmi-tester (CI) cover it.

## 3.33.0 (Dec 14, 2026; model 1.18)

`CoolingWaterBmi` can report its return by destination, so a campus's condensate, staff water and blowdown can go back to different
places, each at its own temperature. No model change: `MODEL_VERSION` stays 1.18. Without the new `returns` config every output of every
3.32.0 component is the same to the bit. No estimate, snapshot or page changes.

waterledger-models. **`CoolingWaterBmi` reports its return by destination** (Dec 14; Basin Ledger's design 0028, B1), for the
Saline-Raisin study: Andrew's decision that the campus's air-handler condensate goes back through the site's stormwater outlet and its
staff water through the sanitary outfall. A new config, `returns: {kind: destination}`, sends blowdown (or pad bleed), condensate or
staff (staff and maintenance water returned) to `sewer`, `stream`, `ground` or `land`; kinds sent to one destination join. Each
destination named adds `water_user_water__<dest>_return_volume_flux`, `water_user_<dest>_return_water__temperature` (its kinds' flow-mixed
temperature: blowdown at the basin's or sump's, condensate at the indoor dew point limit, staff water at 20 C, as the return's) and
`water_user_<dest>_return_water_<name>__mass_flux` (blowdown's and staff water's dissolved mass; condensate, from the air, carries none).
The rest stays in the return alone, which doesn't change.
- Without `returns` the outputs and the state are as before, to the bit; with it every other output is the same to the bit (a test).
- Tests (dry, towers, hybrid, assist; 1,383 MW; condensate, staff water, a limit and dry mode): with every kind sent somewhere the parts are
  the return's water, heat (flow x temperature), dissolved mass and sensible heat above the intake, each to 1e-12; condensate alone is the
  condensate output exactly; a state carries the parts and restarts to the bit; and a `returns` the component can't send is refused.

## 3.32.0 (Dec 14, 2026; model 1.18)

`CoolingWaterBmi`'s sensible heat to water now covers its whole return, so a campus at a Basin Ledger `[grid]` bus no longer stops on
day 0's heat tie; and upstream gas for on-site gas plants (design 0029). No model change: `MODEL_VERSION` stays 1.18. Every output of
every 3.31.0 component is the same to the bit except where an entry says so: `CoolingWaterBmi`'s sensible heat and heat to air, and
`GasPlantBmi`'s two new outputs. No estimate, snapshot or page changes.

waterledger-models. **`CoolingWaterBmi`'s sensible heat to water is the whole return's** (Dec 14; design 0026). It was the blowdown's
alone ("staff water's heat is not in it"), while `water_user_return_water__temperature` mixes blowdown, condensate and staff water and the
reach receives all their heat. Basin Ledger's grid ties the term to return x 1000 x 4186 x (return temperature - intake temperature), so
every campus at a `[grid]` bus stopped on day 0: a 100 MW dry campus reported 0 MWh against its staff water's 0.07 MWh, and towers fell
short by the same. The heat to air carried that heat too, so a ledger booking both the reach and the air counted it twice.
- `datacenter.physics.heat_accounting(..., staff=0.0)`: sensible = blowdown at its temperature + condensate at the indoor dew point limit
  (`CONDENSATE_C`) + `staff`, the staff water returned (gallons per IT kWh), at 20 C, each above the intake, on 1000 kg m-3 of the
  return's own volume (`RETURN_KG_GAL`, the reach's basis; was 3.78541 kg per gallon, 7e-7 apart, enough to fail a 1e-9 tie on a large
  campus). The condensate's and staff water's heat leaves the air's term, so electricity = latent + sensible + air still closes [A].
- Only `water_user__sensible_heat_to_water_power` and `water_user__heat_to_air_power` move, by equal and opposite amounts of at most
  0.03% of electricity over a year of hourly synthetic weather (five designs, intakes of 8, 15 and 24 C); every other output, water,
  temperature, dissolved mass, electricity, latent, fans and outside air, is unchanged to the bit. No estimate, snapshot or page reads
  either term, so `MODEL_VERSION` stays 1.18; `docs/methods/heat_ledger/campus_tie.txt` is rerun (its figures don't move at their
  precision: condensate leaves at 15 C, the default intake).
- Tests: `test_the_sensible_heat_is_the_whole_returns` (dry, towers, hybrid, assist, outside air; condensate and staff water; intakes of
  4, 15 and 26 C; a limit and dry mode) holds sensible = the return's heat above the intake to 1e-12, with the campus equation; and
  `test_a_dry_campus_returns_its_staff_waters_heat`. Both fail on 3.31.0.

waterledger-models. **Upstream gas (design 0029, decision 11; tier 1, round 4, part 1).** On-site gas no longer starts at the fence.
`waterledger_models.gas.upstream.factors(supply, case)` gives methane lost and water used per MMBtu delivered, by supply basin or
a mix, low, central and high [A]:
- methane: MethaneAIR's 2023 basin loss rates (MacKay et al. 2026, Table 3) plus transmission and storage (Alvarez et al. 2018,
  0.32%), over the methane in Part 98's default gas (16.5 kg per MMBtu);
- water: fracturing water per GJ by play (Raimi 2020, Table 1, from Kondash et al. 2018).

U.S. central: 0.32 kg methane and 16 liters per MMBtu. `GasPlantBmi` reports both (`gas_supply_methane__emission_rate`,
`gas_supply_water__consumption_volume_flux`; config `gas_supply`, `upstream_case`), apart from its stacks and its water balance,
which don't change. `upstream.by_generator` applies them to the gas generators in Basin Ledger's `grid_generators.csv`. No water
number moves, and no estimate, snapshot or page changes.

## 3.31.0 (Dec 9, 2026; model 1.18)

Daily models for the existing water users a basin study carries (design 0028), air from water users (design 0029, tier 1), a
wastewater lagoon (design 0027) and surface weather estimates. No model change: `MODEL_VERSION` stays 1.18, every output of every
component in 3.30.1 is the same to the bit except where an entry says so, and no estimate, snapshot or page changes. One data rule
changes: the order of a place's own sewer plants (below), which can change the plant at a few places in the next snapshots.

waterledger-models. **The water users' frame, `waterledger_models.users` (design 0028, S1).** Every existing user a basin study needs
(a town, homes on their own wells, a user known only by a record or a permit) is a daily BMI component on one frame, so Basin Ledger
reads each through the same roles. New modules; the existing components gain a mode and provenance, and no output changes.

- **Names:** `users.frame` fixes the interface's names (decision 1, Andrew, Dec 6): Basin Ledger's roles where it has them, design
  0028's where it doesn't (marked [A: name] there). New are the returns by destination, inflow from another system, unmet demand, a
  restriction's share, product, each well's head and counts, and mass by species.
- **Three modes** (decision 2): `replay` reports the user's record, `constrained` holds the model to the record's total for each
  period, and `free` is the model alone. `get_mode()` says which.
- **Returns by destination:** `water_user_water__<sewer|stream|ground|land>_return_volume_flux`, summing to the return.
- **Provenance:** each output carries a label, `get_var_provenance(name)` and `get_provenance()`: reported, permit, declared, range,
  ratio, model or input.
- **Records:** `frame.read_record` reads a user's daily, monthly or annual record from a CSV, a dict, a Series or a DataFrame, as given,
  so a daily record replays to the bit; a monthly or annual record is spread over a daily shape.
- **Balances** close every step: withdrawal + inflow + gain = consumption + return + storage change, and each species' mass.
- `users.calendar` (weekdays, holidays, seasons, campaigns, a growing-degree-day shift [A]), `users.energy` (pumping at a fixed lift
  [A], or a declared intensity) and `users.bmi.UserBmi`, a `ScalarPointBmi` whose variables are the ones its configuration declares.
- **Existing components:** every `ScalarPointBmi` reports mode `free` and provenance `model` (`input` for its inputs), and
  `read_config` also takes a `.toml` file. `WastewaterLagoonBmi` takes `mode: free | replay` (free is the permit's rule, replay the
  dated series; constrained is refused) and labels its discharge `reported` in replay and `permit` in free. Its outputs don't change (a
  two-year digest of every output in both discharge modes is unchanged).

waterledger-models. **A declared user, `users.declared.DeclaredUserBmi`** (design 0028, section 4.1): a user known by a rate, a monthly
shape, a calendar or a permitted volume, or by a daily, monthly or annual record (a cleanup well, snowmaking, a reported system whose
model isn't built). It is the one way studies bring in reported users (decision 4); ReportedUser stays in Basin Ledger for its own
tests. A new component; nothing existing changes.

- `replay` reports a daily record to the bit (its day's volume over 86400 s), and under a limit scales every part by the limit over the
  withdrawal, ReportedUser's arithmetic. All 198 of the Rappahannock's ReportedUsers (run t4_allusers_full), replayed by
  `DeclaredUserBmi` through Basin Ledger 0.19.0, match ReportedUser and the run's ledger to the bit over 10,227 days.
- A monthly or annual record is spread over the declared demand's days. `constrained` takes the declared demand times the record's total
  over the demand's for the period. A period with no record runs free and is flagged (`water_user__record_missing_flag`).
- Consumption as a fraction or as product (a bottler); returns by destination.
- Optional, each left out when unknown rather than reported as zero: constituents, the return's temperature, storage drawn under a
  limit, inflow from another system, an outdoor share a restriction cuts, electricity (steady, per m3, or pumping at a fixed lift [A])
  and fuel. Each output has its provenance.

waterledger-data. **The records behind a study's users, `waterledger_data.records`** (design 0028, decision 10). Each reader parses the
agency's file as it is served into a DataFrame with facility names kept, and a `*_record` function gives one user's rows in the form
`DeclaredUserBmi` and `SupplySystemBmi` take. It reads files and fetches nothing. A new module; nothing existing changes.

- ECHO DMRs (`echo_dmr`, `dmr_flow`, `dmr_record`), or a study's reduction of them, to monthly plant flow. On the Little River's and the
  Rappahannock's own files the flows match the studies' reductions exactly.
- SDWIS (`sdwis`); Michigan EGLE's facility file with names (`egle_withdrawals`, `egle_record`); Virginia DEQ's monthly export, wide or
  long (`virginia_deq`, `virginia_record`).
- TWDB's intake reports 16 (municipal) and 17 (industrial) (`twdb_intake`, `twdb_record`): SSRS's textbox columns, reuse given only as a
  year's total, and an error page served in place of the CSV refused.
- **TWDB's years entered in December are read as annual.** Many rows give the year's total in December with every other month 0 (2,832
  source rows in regions G and K since 1999, against 3 to 35 with only one other month). `twdb_intake` marks them `annual_only`
  (`annual_form` "december", the months NaN, the total in `annual_gal`), as it does reuse's zero-month rows, and `twdb_record` gives a
  month of an annual-only row as a gap, not the sum of the rest.

Tests. **One conformance test over every water user component, old and new, in every mode** (`tests/test_users_conformance.py`):
`CoolingWaterBmi`, `LakeCoolingBmi`, `BatteryCellBmi`, `GasPlantBmi`, `CoolingPondBmi`, `TailingsPondBmi`, `WastewaterLagoonBmi`,
`DeclaredUserBmi`, `SupplySystemBmi` and `HomeWellsBmi`.

- Water, the destinations and mass close every step; flows aren't negative; outputs are finite; the limit holds; mode and provenance
  are reported; the state carries to the bit.
- One known exception, noted in the test: `CoolingWaterBmi` takes its staff water whatever the limit.
- `LakeCoolingBmi`'s consumption is its forced evaporation since 3.30.0, so the test maps its consumption role too (a test correction; no
  output changes).

waterledger-models. **Outdoor water and a home's water, `users.outdoor` and `users.residential`** (design 0028, S3), shared by towns and
homes, so a home's water is the same on a town's system or its own well. numpy only. New modules; nothing existing changes.

- **Reference ET:** the run's input where it sets one (gridMET's ETo through Basin Ledger's B0). Otherwise FAO-56 Penman-Monteith for
  the grass reference at a daily step, from the users' five weather inputs, with FAO-56's own fallbacks for humidity, radiation, wind
  and pressure. Tests: FAO-56's examples 17 and 18.
- **The lawn term:** irrigated area x an application ratio (central 0.5 [A]; REU2016) x max(0, Kc ETo - recent rain), with a rain-day
  skip and no soil store. Kc is FAO-56 Table 12's for turf. An FAO-56 root-zone bucket for turf (golf courses, campuses, school fields).
- **A home's water, simple first:** REU2016's 58.6 gallons a person a day indoors, flat through the year, 3% consumed [A]; in the
  watering season lawns, pools (consumed [A]) and the rest [A]. Septic nitrogen (5 kg a person a year, 20% removed in the drainfield;
  the Chesapeake Bay Program's panel) and chloride from diet [A] and softeners [A: the share of homes, no source yet].
- Every default is a literature prior or marked [A]; no place's number is in the code.
- **Fix, `outdoor.lawn_mm`:** a dry day is never skipped, so a rain skip of 0 skips every rain day rather than every day (found by the
  Morris screen). The default skip (2.5 mm) and every skill number are unchanged, and the function is new in this release.

waterledger-models. **A town's water supply system, `users.supply_system.SupplySystemBmi`** (design 0028, section 4.2). A new
component; nothing existing changes.

- **Demand by class, each day:** residential indoor and outdoor (`users.residential`, `users.outdoor`), pools and commercial (a base,
  flat by weekday unless given a shape [A]). Distribution losses (EPA 2013's 16% average; the leaked share to the ground, the rest
  consumed [A]) and a treatment loss to the sewer [A]. Returns to sewer, ground and land with nitrogen and chloride; pumping power at a
  fixed lift [A] or a declared intensity.
- **Split by job** (decision 3): the component owns demand, the restriction response, losses and returns; Basin Ledger's
  `[[utilities]]` chain owns the sources, the routes, the users on the system, reuse and shortfall. Weather comes only through the
  inputs (the study's one forcing).
- A restriction cuts outdoor water (not pools [A]); a limit cuts outdoor, then pools, then commercial, then indoor [A].
- **Modes:** `free`; `replay` (a daily record to the bit, a monthly or annual one spread on the model's daily shape); `constrained`,
  the record's period totals held against the model's own (`model_totals`, from `standalone_totals` on the study's weather).
- **Constrained puts the difference on outdoor water first** (Andrew, Dec 7): indoor use is steady, and a month's departure from the
  model is lawns and weather. With D = record - model in production terms, D < 0 comes off outdoor down to none and the rest off the
  other classes alike (pools among them [A]); D > 0 goes on outdoor up to `outdoor_absorb_max` (1.0 [A]) times the period's modelled
  outdoor, and the rest on every class alike. Each class keeps its daily shape. `model_outdoor_totals` (from
  `standalone_totals(..., part="outdoor")`) is required in constrained; `outdoor_first()` gives the split. Scaling every class alike
  had sent the summer excess down the sewer: Little River's Round Rock sewershed came out 1.35 summer over winter, 1.13 with outdoor
  first, against the plants' 1.00.
- **A campus inside the record** (`customers_in_record`): the users on the system inside its record are set each day as inputs and
  come off the town's classes, their return off indoor and their consumption off outdoor first. Their water is delivered water, so it
  comes off the record in production terms, the town's losses on it included, as Basin Ledger's chain grosses a tap user's water. The
  town's own production plus the customers' is the record every day. (A fix made before release: the town had run over its record by
  the campus's losses, 2,826 m3 at Hutto in August 2025.)
- **For Basin Ledger:** `water_user_outdoor_water__withdrawal_volume_flux`, the outdoor class's share of production each day, which
  B20 sums into `model_outdoor_totals` (its sums equal `standalone_totals(..., part="outdoor")` exactly);
  `water_user_loss_water__volume_flux` is every loss, so the classes plus it are the withdrawal every day (B3). Also each class's water
  and unmet demand, and the day over the last 365 days' mean.
- **Skill** (`docs/methods/users/supply-system/`, the studies' files read only; free unless said):
  - Little River, ten systems against TWDB's months, 1999-2025: mean production -24% to +33% of the record, monthly r 0.55-0.98.
  - Little River's four sewersheds against the plants' DMRs, July-August over January-February: 1.06-1.11 against the plants'
    0.75-1.00 (the gap is inflow and infiltration, Basin Ledger's B18). Constrained with outdoor first, 1.08-1.18.
  - Little River's five campuses inside Round Rock's, Hutto's and Pflugerville's records: own plus campuses is the record to 9e-16.
  - Culpeper, New Baltimore and Bealeton against Virginia DEQ's months, 1999-2025: +6% to +17%, monthly r 0.43-0.77.
  - Cassopolis's 2017 maximum-day ratio on the Dowagiac's gridMET: 1.88, against its asset management plan's 1.98.
  - The default lawn priors run high: a summer outdoor share of 24-28%, against Shaffer (2009)'s 16-20%. A study calibrates the
    irrigated area and application ratio.
- **Morris screen** (840 runs, ten years of the Rappahannock's Culpeper station): a town's amount is set by the commercial base, indoor
  use and the loss fraction; its season and peak by the irrigated area and application ratio; its destinations by the sewered share and
  losses. `outdoor_absorb_max` swept on Little River (0 to no cap): Round Rock's summer over winter 1.36 to 1.08.

waterledger-models. **Homes on their own wells, `users.homes.HomeWellsBmi` and `users.wells`** (design 0028, section 4.3): one component
per group of homes (a HUC-12), each household well an array entry with its own state. A new component; nothing existing changes.

- Demand is a home's water from `users.residential`, the same as a town's homes. Indoor water returns to the ground through septic with
  its nitrogen (less the drainfield's removal) and chloride; outdoor water goes to land or is consumed; pool water is consumed [A].
- Each day the framework sets each well's head as an array (Basin Ledger's B7), and its water's concentrations where the run carries
  them. A well is short with its column within 3 m of its pump [A], and dry at or below it. A dry well draws nothing and its septic
  stops with it until the head recovers [A]; its homes' demand is reported unmet. A well with no head given works [A].
- Nitrate (10 mg/L as N, EPA's MCL) and chloride (250 mg/L, EPA's secondary standard) are counted against each well's water.
  Temperature isn't reported until groundwater heat is coupled.
- **Arrays in the well list's order:** every array (inputs, outputs, `well_summary()`, grid 1) is in the configuration's order, with
  optional ids (`wells.well_ids`, `HomeWellsBmi.well_ids`). The scalar withdrawal and ground (septic) return are exactly the arrays' sums,
  and a restart carries every well's state to the bit.
- Outputs: the short, dry and over-standard counts, and each well's pumping, septic return and water column. It runs `free` only: homes
  have no record.
- **Skill against USGS's 2015 county self-supplied domestic withdrawals** (free, on each study's weather): Cass, Van Buren and Berrien,
  Michigan, 0.93-0.95 of USGS (67-68 gallons a person a day against 72); Culpeper and Fauquier, Virginia, 0.84-0.86 (68-69 against
  80); Williamson, Travis, Milam and Bastrop, Texas, 0.76-0.82 (79-82 against 99-105). USGS's figures are a coefficient times
  population, so this checks scale.
- **Morris screen** (720 runs): septic nitrate is set by indoor use, the drainfield's removal and the load a person; chloride by the
  softener share, which has no source yet [A].
- Short and long methods notes for both components: `docs/methods/users/supply-system/` and `docs/methods/users/home-wells/`.

waterledger-models. **Air emissions from on-site gas plants (design 0029, tier 1, round 1)**, so on-site engines, turbines or fuel
cells are never modeled as a water win with nothing counted against them. A new module, `waterledger_models.air`, and eight new
outputs on `GasPlantBmi`, `water_user_<species>__emission_rate` in kg s-1: carbon dioxide, methane, nitrogen oxides (as NO2), carbon
monoxide, VOC, particulate matter, sulfur dioxide and formaldehyde, from the fuel the plant burns each hour. No water number moves (a
test), and no estimate, snapshot or page changes.

- **Factors** are AP-42's for natural gas (turbines §3.1, by dry low-NOx or water injection; engines §3.2, 4-stroke lean burn [A]), set
  by control, not sampled. A new engine's engine-out NOx is NSPS JJJJ's 82 ppm at 15% O2, the standard it is certified to [A]. SCR
  removes 90% of NOx [A, the top of AP-42's range]; an engine's oxidation catalyst removes 90% of its CO. Fuel cells use the vendor's
  figures per MWh [S]. Settings: `scr` (on for turbines, off for engines by default, the least control that meets the federal standard),
  `oxidation_catalyst`, and `emission_factors`, a permit's own.
- **Carbon closes every hour:** the fuel's carbon (40 CFR 98 Table C-1) less the carbon in CO, VOC and methane is the CO2.
- **Standards are context:** `air.standard()` gives NSPS KKKKa (turbines started after Dec 13, 2024) or JJJJ, converted with Method
  19's F-factor, which reproduces KKKKa's own figures. A turbine on dry low-NOx alone keeps its number, above its standard.
- **States:** a `GasPlantBmi` state saved by 3.30.1 won't load (it has eight more outputs); rerun the warm-up.

waterledger-models, waterledger-data. **The grid's share of a user's air (design 0029, tier 1, round 2).** Without it, on-site gas
is compared with a grid that looks emission-free. No water number moves: the water tables refit to the bit, and no estimate, snapshot
or page changes.

- **Rates:** `waterledger_data.energy.ba_fuel_emissions(ba)` gives CO2, NOx, SO2, CH4 and N2O per MWh by EIA-930 fuel class, from
  eGRID2023's own rates by BA and fuel (a new table, `ba_fuel_emissions_2023.csv`, built by `docs/methods/power_air/`). EIA-930's
  "other" takes eGRID's residual, so the classes add back to eGRID's total for each BA; where EIA-930's "other" is far larger than
  eGRID's, the excess takes the BA's combustion rate [A].
- **Hourly:** `grid930.emission_intensity(ba)` puts the rates on EIA-930's hourly mix, on the water's hours and screen.
  `waterledger_models.grid.fit_emissions` fits an `EmissionTable`, average and marginal, like the water's, and `GridEmissionsBmi`
  applies it to a user's electricity each step (`power_plant_<species>__emission_rate` and `__marginal_emission_rate`, kg s-1).
- **Against eGRID, 2023:** the median BA is within 4.5% (CO2) and 5.0% (NOx) of eGRID's own rate. Where it isn't (DUK, BPAT, CISO,
  PACW), EIA-930 classes or bounds the BA's generation differently (`docs/methods/power_air/README.md`).
- **Shared:** `grid.fit` and `fit_emissions` share one fit (`grid._fit`), and `grid930.intensity` and `emission_intensity` one hour
  screen (`grid930._own_hours`), which now also requires positive generation. That matters only where a BA's median generation is
  negative (HGMA); its water table is unchanged, as are HST's.

waterledger-data. **Emission rates for a study's power network (design 0029, tier 1, round 3: the study path).**
`waterledger_data.grid_rates` writes Basin Ledger's `[grid] emission_rates` (basinledger#85) for a network's generators from a new
table of eGRID2023's combustion units (`egrid_units_2023.csv.gz`, built by `docs/methods/power_air/egrid_units.py`): CO2, NOx,
SO2, CH4 and N2O per MWh of fuel, from the generator's own EIA plant where the network names it, else the units of its technology
at its bus, its BA, the network's region or the U.S. Combined cycle and other gas units are rated apart, a blank eGRID source is
unknown rather than zero, and each row says how it was matched. `python -m waterledger_data.grid_rates <network> <out.csv>` (needs
PyPSA). No water number moves, and no estimate, snapshot or page changes.

Still to come (design 0029): backup diesel, upstream gas, cooling tower drift, and `ThermalPlantBmi`.

waterledger-models. **A wastewater lagoon and surface weather estimates for the ponds** (design 0027). Filed under 3.30.1 by
mistake; both are new in this release.

- **A wastewater stabilization lagoon, `ponds.bmi.WastewaterLagoonBmi`** (design 0027): a town's sewage held in cells in series and
  discharged in Michigan's MIG580000 windows, keeping each cell's volume and dissolved mass and the water's temperature between steps. It
  is a new component; nothing existing changes.
  - The sewage comes in as its own input and is reported as `water_user_water__inflow_volume_flux`. Withdrawal is 0, and the balance reads
    inflow + gain = consumption + return + change in storage.
  - Discharge goes to `stream_return` and seepage to `ground_return`, as the other ponds report them.
  - Permit mode follows MIG580000: the windows Mar 1-May 31 and Oct 1-Dec 31; under 1 ft a day of drawdown; events of at most 10 days, at
    least 7 days apart; at least 2 ft of water in every cell. A daily limit, an outlet capacity and narrower windows are settings.
  - Replay mode discharges a dated series (the DMR flows) and reports what the cells can't supply. A discharge set each step wins in
    either mode.
  - Seepage defaults to the Ten States Standards' 500 gallons an acre a day. Evaporation comes from the cooling pond's energy balance.
    Water above the dike top overflows and is reported on its own.
  - Chloride, nitrate, phosphorus and dissolved solids are carried by volume, each with an optional first-order loss.
  - Water, heat and mass close every day (`tests/test_wastewater_lagoon.py`). `examples/wastewater_lagoon_dmr_check.py` sets it beside
    Decatur's and Marcellus's DMRs, and its evaporation beside NOAA NWS 33's.
- **Surface weather estimates, `weather.surface_weather`**, for components given only air temperature and humidity, as Basin Ledger's
  user forcing gives them:
  - shortwave from the latitude and day of year (FAO-56);
  - longwave from Brutsaert's clear sky, with Crawford and Duchon's cloud;
  - wind at 3 m s-1.
  The lagoon uses them by default. `CoolingPondBmi` and `TailingsPondBmi` use them only with `latitude` and `start_date` in their
  configuration. Without those, their outputs and their saved states are unchanged to the bit (checked against 2199c32).

waterledger-data. **Of a place's own sewer plants not named for it, one under 0.5 MGD design now goes after a larger one**
(`wastewater.rank`, `MIN_OWN_DESIGN` [A], the size the nearest plants are held to). A new ECHO permit, TX0148636 (Tennessee Township WWTP,
0.05 MGD), mails from Austin and sits 0.6 km from downtown, so it had come before Walnut Creek (75 MGD) as Austin's plant; the nightly's
live test caught it. A plant named for the place, a place's only own plant and an own plant of unknown size keep their places. In the
nearest-plant order, without the survey's sewers (`served_by`) ahead of it, 8 of 4,121 places in Texas, Ohio and Virginia change their
first plant, each from a package plant to the town's larger one (Hinckley Township, Ohio: Sewer District #9, 0.01 MGD, to #300, 3.25 MGD).
The site's fallback order (`wq.js`, for data without the package's choice) follows at the next site update.

waterledger-models. **Components say since when their time counts.** `get_time_units()` is "s since <time 0>" where a component has a
calendar, so a framework can hold it to its own clock (Basin Ledger's run clock), and plain "s" otherwise, as before.

- a `start_date`'s midnight (the ponds, the lagoon and the water users: "s since 2021-02-20T00:00:00");
- a forcing file's first hour on the file's clock (`CoolingWaterBmi` with `forcing`; "-06:00" where the file is on one offset all
  year);
- the grid's start in UTC (`GridWaterBmi`, `GridEmissionsBmi`: "+00:00").

`weather.from_open_meteo_json` records a file's offset from UTC (`attrs["utc_offset_h"]`; None for a named time zone), and
`open_meteo_local_standard` writes it (`utc_offset_seconds`). A file saved before is read from its label. No output changes: only
the time units' text, on components with a calendar.

All packages. **The hours are local solar time, not local standard time: the text is corrected.** `round(lon / 15)` is the mean
sun to the nearest hour (NASA POWER's "local solar time"), not the legal zone's standard time that NOAA's records keep. The rule
stays (Andrew, Dec 7: time matters only for the physics), and no number changes. Docstrings, methods notes and the labels written
into new files change: an Open-Meteo file's `timezone` ("local solar time, UTC-6"), a cell run's `time` ("local solar") and the
quantile mapping's bins. The function names (`local_standard_offset`, `to_local_standard`, `open_meteo_local_standard`) stay. Methods
log, Dec 7.

Checks. **The nightly and the reproduction test** (no package code; no number changes).

- The West Michigan reproduction reference is rewritten at model 1.18 (it was last written at 1.10, Nov 8). It now matches what
  waterledger.org's West Michigan cell shows at 1.18: towers, dry and staff water barely move, and hybrid's and assist's average day is
  0.005-0.007 million gallons per 100 MW rather than about 0.05.
- A test that needs no weather fails when the reference isn't at the package's model version, so a model release without a
  rewritten reference fails in CI, not only in the nightly.
- The reproduction weather is cached under its time offset (`west_michigan_utc-6.json`), so a cache in another convention is never
  reused, and the reference records the weather it was made on. The earlier cache was on Detroit's clock, two hours off.
- Live source checks try a 5xx or a timeout twice more, 30 and 60 seconds apart, before failing; a 4xx fails at once. The Dec 7
  nightly failed on one 504 from the USGS watershed boundary service.
- The nightly runs `tests.yml` again on the lock, and the tests on the newest release of every dependency, on Python 3.11 and 3.13; a
  failure of either opens the nightly issue.

## 3.30.1 (Dec 5, 2026; model 1.18)

3.30.0 was tagged but never published: its publish run stopped on `test_site.py`, which compared the estimate's model with
waterledger.org's files (still model 1.17 until the site deploys). The test now compares with the snapshot the estimate read. 3.30.1 is
3.30.0's packages with that test fixed; the twelve 2026-12-05 snapshots were built with that code and name 3.30.0.

waterledger-models. State on the BMI components, and a cooling pond that keeps it (design 0024), for Basin Ledger's request 6, so scenarios
can start from a shared warm-up. No model change: every output of every existing component is the same to the bit, and no estimate moves.
The pond is a BMI component only, not a design in the runs, the snapshots or the site. The last entry, model 1.18 (Dec 4), is the one that
changes numbers: the water at power plants.

- **`get_state()` and `set_state(text)`** on `ScalarPointBmi`, so on every component, after the CSDMS proposal (bmi PR #112). A state is one
  JSON string holding the clock, every input and output, the inputs set since the last update, and anything a component names in `_STATE`.
  Floats are written exactly (`float.hex`). A component initialized as the saver was carries on from it as the saver would, to the bit, and
  pointers from `get_value_ptr` stay live.
- **Refused:** a state from another component, or from one initialized differently (configuration, parameters, time step, or forcing by its
  contents), and a state format version other than 1.
- `waterledger_models.state`: the exact packing and the settings fingerprint, for components built on `ScalarPointBmi`.
- **A cooling pond, `ponds.bmi.CoolingPondBmi`** (design 0024, part 2): a plant's heat (`heat_mw`, a data center's `it_capacity_mw`, or
  `water_user__waste_heat_power` set each step) into a well-mixed pond whose volume, temperature and dissolved mass carry from step to
  step.
  - A surface energy balance (shortwave, longwave, evaporation and conduction on Brady, Graves and Geyer's 1969 wind function), solved
    implicitly, so hourly and daily steps agree.
  - Makeup holds the level; blowdown holds the cycles of concentration; seepage goes to its own ground return; rain is a gain; water above
    the operating volume spills.
  - Consumption is all of the pond's evaporation (Andrew, Nov 26). A shadow pond with no plant heat gives the natural evaporation, and the
    difference is the forced evaporation.
  - Under a withdrawal limit or dry mode, blowdown goes first, then the pond draws down and warms. Below its lowest workable volume the
    plant's heat isn't taken and is reported as heat not removed. A pond above the plant's highest supply temperature counts lost hours.
  - Water, heat and mass close every step (`tests/test_cooling_pond.py`).
- `tools/compare_bmi_outputs.py`: a digest of every component's outputs over a year of hourly steps, to compare two checkouts. On this
  change and `origin/main` (5345cf0), 19 cases are identical.
- **A tailings pond, `ponds.bmi.TailingsPondBmi`** (design 0025): a mine's impoundment and the mill's water around it, keeping the pool's
  volume, temperature and dissolved mass and the tailings' volume between steps. It is a new component; nothing existing changes.
  - The mill's demand follows from its tailings solids (`tailings_t_per_day`, or `water_user_tailings__mass_flux` set each step).
    Reclaim from the pool comes first and makeup (the withdrawal) covers the rest. Under a limit the mill processes only what its water
    allows, and reports the unmet demand and lost hours.
  - The settled tailings lock water in their pores, counted as consumption beside evaporation (Andrew, Nov 26), and fill the impoundment
    over its life.
  - Water above the operating capacity is released to a stream, or with `discharge: zero` held to the crest and reported as freeboard used.
  - Seepage is a ground return. The pool evaporates on the cooling pond's energy balance with no plant heat. Dissolved mass includes what
    the solids release.
  - Water, heat and mass close every step (`tests/test_tailings_pond.py`).

- **A thermal power plant as a water user, `thermal.bmi.ThermalPlantBmi`** (design 0026; round P2 of Basin Ledger's power design). Its
  generation is set from outside (`power_plant__electric_power`, the grid's dispatch). A new component; nothing existing changes.
  - Steam (coal, gas, oil, nuclear), combined cycle, combustion turbine and engine plants, on once-through, tower, pond or dry cooling.
  - Every step it closes an energy balance (fuel heat, HHV = electricity + sensible and latent heat to water + heat to air + stack) and a
    water balance (withdrawal + gain = consumption + return + storage change). Tests tie them every step: latent heat = evaporation x
    density x L(T) at the water's temperature (FAO-56), and sensible heat = the return's (and a pond's storage's) above the intake.
  - The weather sets a tower's split between evaporation and warm air, by an air-side heat and mass balance: more evaporation on hot, dry
    hours.
  - Warm cooling water lowers the steam cycle's efficiency (0.45%/K nuclear, 0.25%/K fossil), so the plant burns more per MWh and rejects
    more heat. At full fuel it makes less; that is reported as derating.
  - Water limits power: a withdrawal or consumption cap, a share of the river, the pumps, a discharge temperature permit or a permitted rise
    caps the heat the water takes. The output is solved on the energy balance, and the shortfall is reported as curtailment, apart from
    derating. `power_plant__available_capacity_fraction` is for the grid's next window.
  - With its efficiency term off, the once-through limit is van Vliet et al. 2012's Eq. 3b exactly (a test). Miara et al. 2017's
    efficiency loss is there for comparison (`physics.miara_efficiency_loss`).
  - It runs on the fleet's 2024 operating heat rates by prime mover and fuel (EIA-923; `docs/methods/heat_ledger/fleet_heat_rates.py`) and
    its sourced physics. Nothing is solved to meet a published factor (Andrew, Dec 3: the balance wins). Its water per MWh at the design
    point is reported beside tier 1's factors for all 24 cases (`physics.tier1_comparison`, `docs/methods/heat_ledger/tier1_comparison.csv`,
    design 0026), and a test holds the table.
  - A pond's volume carries in `get_state`/`set_state`. The CSDMS bmi-tester runs on it in CI (`tests/bmi/thermal.yaml`).
- `docs/methods/heat_ledger/campus_tie.py`: the same latent heat and electricity ties run on the existing campus cooling models (results in
  design 0026).
- **`LakeCoolingBmi` books its forced evaporation once** (Andrew, Dec 3: nothing is ever double counted). The return was the whole withdrawal
  at the full rise with the forced evaporation reported beside it, so a heat ledger reading both counted the evaporated heat twice (136-164%
  of the electricity). Now consumption is the forced evaporation, the return is the withdrawal less it, and
  `data_center_cooling_water__return_temperature_rise` is the rise that leaves the heat less the latent heat. New outputs:
  `data_center_cooling_water__consumption_volume_flux`, `data_center_cooling_water__outfall_temperature_rise` (the exchangers' rise, what a
  permit reads), `water_user__heat_power`, `water_user__sensible_heat_to_water_power` and `water_user__latent_heat_to_water_power` (at
  L(T_lake), FAO-56). A test holds withdrawal = consumption + return and sensible + latent = the campus's heat. The withdrawal and the
  forced evaporation don't change; no Water Ledger estimate reads the component's return.
- `heat_rejection.latent_heat(t)`: L(T) from FAO-56, shared by the heat accounting (the water models keep their constants).
- **The campus's heat equation closes** (Andrew, Dec 3; design 0026). `datacenter.physics.heat_accounting` books each hour as electricity =
  latent + sensible heat to water + heat to air, the air's term carrying the heat rejection fans' heat and less the heat outside air brings in
  (either sign); latent heat is the evaporation at L(T) of its water, so freezing hours tie. `hourly_heat_parts` gives the fans' and outside
  air's heat by name, and `hourly_limited` returns them. `CoolingWaterBmi` adds the five heat outputs and an input for the makeup water's
  temperature (default 15 C [A]). No water number and no electricity number changes (a test holds them to the bit).

- **Model 1.18: tier 1's power plant water on the thermal plant's balance** (Andrew, Dec 4: decision 6 (a) of design 0026; methods log,
  Dec 4, has every state's before and after). Numbers change: national plant consumption −4.1%; the snapshot states' mixes consumed AZ −6%,
  GA −15%, IL +2%, IN −14%, MI +10%, MN −32%, NY +16%, OH −11%, PA −4%, TX −6%, VA +6%, WI +19%, withdrawal under 1%; coal and nuclear
  options −16 to −19% on towers, +48 to +64% once-through. Built, not released.
  - `docs/methods/power_water/states.py`: a `cons>heat` flag on tower and once-through plants that report more consumption than their
    condenser heat can evaporate at their own 2024 heat rate (57 plants), also on the 2022 and 2023 years (`reconcile.py`); `factor()`
    gives the balance's design-point values for coal, gas steam, nuclear and combined cycles on towers, once-through and dry cooling, and
    Macknick et al.'s medians for ponds, biomass and solar thermal. `combine.py` (non-reporters) and `fuels.py` (the options, whose ranges
    widen Macknick's to take in the balance [A]) use it. The package tables `state_power_water_2024.csv`, `state_fuel_water_2024.csv`
    and `ba_fuel_water_2024.csv` are rebuilt; `balance_before_after.py` compares them with any commit's.
  - `thermal.physics`: `heat_limit(p)`, the most consumption a plant's heat can evaporate; `design_water` adds `plant_only`;
    `MACKNICK` (Tables 2 and 3: minimum, median, maximum) and `reference_check()`, the balance beside Macknick's range, like for like.
    `docs/methods/heat_ledger/reference_check.py` writes it with a reason for every value outside the range, and for every state's
    options; tests fail on a value outside with no reason and hold that Macknick's table feeds no number.
  - `MODEL_VERSION` 1.18 (`MODELS`: data center, battery and supply, snapshots rebuilt; `era5.RUN_MODEL`): the cell runs carry each
    balancing authority's grid water from the hourly table.
  - The notes that said "Macknick factors" (the state mix, the coal and nuclear options, Michigan's mix, the briefs) say what fills now,
    and cite USGS 2013 beside Macknick et al.
  - Martin (FL) is listed for a water body review (`cooling_water_bodies.csv`, class `review`, not applied): a cooling pond beside its
    tower.

## 3.29.0 (Nov 26, 2026; model 1.17)

waterledger and waterledger-data. Which plant treats a place's sewage and where its water comes from, from who serves whom (design 0023). No model
change; the sewer plant and the wastewater default change at the places listed in `docs/design/0023-changes.csv`.

- **The survey's sewers first** (`wastewater.served_by`, `wastewater.ranked_for`): a place's collection systems in EPA's CWNS 2022 are those named
  for it within 15 km and those located inside it that are named for no other place, counted together and weighted by the people each serves.
  They are followed through the survey's DISCHARGES to their plants. A county with neither takes its primary-county facilities. A link to a plant
  beyond 80 km is taken as a record error. Then the old rule: own, the water system's town (now its seller's town too), nearest.
- **Every plant says how it was chosen** (`SewerPlant.basis`: "name", "inside", "county", "own", "system" or "nearest"; `served_share`), and
  plants carry their survey id (`cwns`).
- **The wastewater default:** a plant the survey's sewers reach from the place is in reach whatever the distance; the 10 km line applies
  only where the survey says nothing.
- **Who a water system buys from** (`supply.sellers`: EPA SDWIS consecutive connections; `WaterSystem.buys_from`).
- Snapshots carry `served` (`wastewater.json`) and `sellers` (`supply.json`); older snapshots answer as before.
- `rules.septic_line(state, gpd)`: who approves an on-site sewage system, from each state's septic lines, as the page does. Michigan's
  `scenario.septic_rule` now reads Michigan's rules file, so its wording is the file's ("the system falls under", "the system needs").
- Measured in the twelve states on waterledger.org: survey evidence at 9,056 of 19,781 places, the first plant changes at 2,644, the sewer
  comes into reach at 793 and out of reach at none.

## 3.28.0 (Nov 25, 2026; model 1.17)

waterledger and waterledger-data (waterledger-models unchanged, 3.25.0). Every state, Michigan included, is the national base plus its own layers (design 0011). No model change; data changes are listed in the methods log
(Nov 25, 2026), and the differences in Michigan's answers, each with its cause, in `docs/design/0011-differences.md`.

- **Michigan on the base.** `build-state MI` and `snapshot MI` build Michigan as every state, and the national provider answers for it.
  `Context`'s parts read `provider="national"` for Michigan too, with its layers' sources listed (a breaking change for code testing for `"MI"`).
  Michigan's GEOIDs, places and counties are unchanged (`census.PLACE_RULES`).
- **State layers** (`waterledger_data.layers`): a state's own data that adds to or replaces the base, registered by state and category, written
  into the snapshot (`layers.json`, listed in its manifest) and read by the provider wherever present. Michigan's: household wells (Wellogic) and
  trout streams (DNR), which add; EGLE's assessment units placed in their own HUC12s, MPSC's utility territories and its road-salt regions (the
  eastern Upper Peninsula on NOAA division 2's station, Pellston), which replace. County water use (`wateruse.STATE_LAYERS["MI"]`, EGLE's file now
  shipped in `waterledger_data/tables`) and golf (`wateruse.GOLF["MI"]`, every row with its `basis`).
- **Validation rows as data per state** (`waterledger.validation.rows`); Michigan's ten move out of its builder unchanged.
- **Shared citations** (`waterledger.citations`: `SOURCES`, `SHORT`, `PARAM_SOURCES`, `CONTEXT`), moved from Michigan's builder unchanged.
- **For every state:**
  - the EIA-861 county screen on a place's utilities (`energy.mark_counties`, `energy.screened`), guarded against a city's utility outside its city
    and a smaller replacement; `fetch_eia861` keeps the Service Territory file;
  - NOAA's own climate division names (`divisions.division_name`, `tables/climate_division_names.csv`);
  - staff water from the model's 400 draws in snapshots (was 200);
  - a place's water systems are those on 5% of it or more (a system on less isn't listed, compared with or named as its supply);
  - polygons with many rings combined in a balanced tree (`census._polygon`: Michigan's watershed overlay from 7.4 hours to 12 seconds, same
    result), and caches keyed by the places' outlines as well as their GEOIDs;
  - a city Census lists once per county (Lansing) is found by name, as its largest part.

**Deprecated** (kept, with a warning, through 3.x): `waterledger.states.mi.provider` (Michigan is answered by the national provider);
`waterledger.states.mi`'s builder (`waterledger build mi` still writes its former site files); `waterledger.scenario`'s Michigan readers;
`waterledger.states.mi.egle` (now `waterledger_data.egle`). Snapshots from 3.28 carry no `michigan/` folder; packages up to 3.27 read Michigan's
published site files instead, which keep their shape.

## 3.27.0 (Nov 20, 2026; model 1.17)

waterledger only. No estimated number changes; the levels a reader sees change in every state whose rules are now reviewed.

- **Ten more states' rules** (`waterledger/rules/<st>.toml`): Georgia, Virginia, Texas, Wisconsin, Indiana, Minnesota, Pennsylvania, Illinois,
  New York and Arizona, each from a cited review read line by line against its sources on Nov 20, 2026. Every state on waterledger.org now has
  a rules file.
- **Lines limited to a river basin or to counties** (`huc`, `counties`; `levels.applies(..., huc, county)`): the Susquehanna and Delaware basin
  commissions' lines (New York, Pennsylvania), Long Island's well permits and Virginia's groundwater management areas apply only where the place's
  main watershed or county puts it. A place not known to be in one gets no such line. `site_levels` passes the place's watershed and county.
- **A state with no numeric line** (Texas: districts set their own rules) carries its summary, and the reader sees it in place of the
  not-reviewed note (`rules.withdrawals(st)["no_line"]`).
- **Areas that don't follow county lines** (`rules/<st>_areas.json`, built by `tools/rule_areas.py`; `rules.areas`, `rules.place_areas`; a line's
  `areas`): each place's share inside Arizona's Active Management Areas (ADWR's boundaries), Virginia's groundwater management areas (the listed
  counties and cities, the split counties cut along Interstate 95), Texas's groundwater and subsidence districts (TWDB's boundaries) and Pennsylvania's
  Southeastern Ground Water Protected Area (DRBC's boundary), measured in an equal-area projection: in at 95%, part from 5%. A place that straddles
  an area's edge gets both rules: `site_levels` adds `withdrawal_line_outside` and the areas' names. New lines: Arizona's groundwater right or permit in an AMA,
  Texas's district permit, Pennsylvania's protected area; Virginia's management areas now by boundary, not by county list.
- No sentence that a utility's permit covers its customer for Georgia: its statutes and rules don't say so.

## 3.26.0 (Nov 19, 2026; model 1.17)

waterledger only. No estimated number changes; the levels a reader sees change where a state's rules are now reviewed.

- **State rules as data** (`waterledger.rules`, `waterledger/rules/<st>.toml`): each reviewed state's withdrawal lines (threshold, level,
  the card's words, the permit flag) and its discharge, on-site sewage, Lake Erie and large-load lines, every one with its sources and
  the date it was read. Michigan's provider reads its Part 327 lines here (`states/mi/build.CONTEXT`'s keys stay, and are still read, for data written before);
  Ohio's are new (ORC 1521.16, 1521.23, 1522.12, 1522.14). `Jurisdiction.rules` lists them, and `rules` leaves `not_covered` where a
  state has a file; `national.provider.not_covered(state)`.
- **Each line on its own measure and period** (`levels.tested_on`, `levels.applies`): a line is tested on water withdrawn or used up, on the
  peak day for a capacity test or averaged over 30 or 90 days (the highest month for water withdrawn, the highest 90 days for water used
  up), and applies by basin (in or outside the Great Lakes basin) and by source (wells, streams, a Great Lake). `levels.withdrawal` takes
  the water by measure and period, or one number as before; `levels.permit_flag(line, W)` and `levels.flag_note` read the flag from the line.
- **Michigan's Great Lakes intake line corrected**: MCL 324.32723 sets one permit line, 2 MGD (1 MGD in Zone C), for all waters of the state,
  Great Lakes included. waterledger.org's calculator had used 5 MGD for an intake in a Great Lake; the package never carried that line.
- **The Compact's 5 MGD is prior notice** (Section 4.6), not regional review, in the docstrings and words; the number is unchanged.

## 3.25.0 (Nov 19, 2026; model 1.17)

waterledger, waterledger-models and waterledger-data 3.25.0. Model 1.17. Data center, battery cell plant, gas and supply numbers change;
every state's snapshot is rebuilt. Gas numbers change for fuel cells only (design 0019); design 0018's additions leave the ERA5 supply path
as it was (`tests/test_supply_identity.py`).

- **Water-cooled chillers on ASHRAE 90.1's curve** (design 0021; `docs/methods/methods-log.md`, Nov 17): `heat_rejection.chiller_cop`
  takes `min_lift`; water-cooled chillers use `WATER_CHILLER_LOSS` (0.0471, fitted to 90.1's water-cooled centrifugal EIR-FT curve,
  PNNL-26917 Table 81, RMS 0.8%) and `WATER_MIN_LIFT` (12.89 K, the smallest lift the curve covers). `CHILLER_COP_CAP` is gone.
  `carnot_water` becomes 0.828-1.140 (the same rating band), and `carnot_air`'s low end 0.584 (COP 2.96 at the rating point, as design
  0015 meant). The fit is `docs/methods/chillers/fit_chillers.py`, for both chiller types.
- **A fifth data center design, `outside_air`** (design 0022): outside air into the halls, evaporative pads above the operator's
  setting, air-cooled trim chillers. `datacenter.physics.outside_air_hall`, `outside_air_switch`, `hourly_condensate` (none for this
  design); new sampled parameter `pad_full` (0-1); compiled kernel design code 4. `DataCenter(cooling="outside_air")` reads model 1.17
  results and says so on older ones. Not in `scenario.DESIGNS` or `Site.by_design`'s defaults. Cell runs take about 25% longer.
- **The grid's plant water without EIA-930 spikes or missing fuel rows** (design 0008; methods log, Nov 16): `grid930.screen` leaves
  out hours where a fuel class spikes beyond both neighbours (more than 4 times its own 99th-percentile hourly change, for 1-3 hours), a
  thermal fleet drops out for 1-3 hours, or a class has a gap; a class that stops being reported is 0 MW and not differenced across.
  `grid930.intensity` returns `pair_ok`, `screened` and `bounds`. `grid.fit` takes `pair_ok=` and `bounds=`, fits the marginal slope by
  Theil-Sen (`grid.theil_sen`) instead of least squares, and lists any factor outside the BA's fuel-factor range in `meta["outside"]`
  with a warning (never changed). The BA fuel table (`ba_fuel_water_2024.csv`) puts concentrating solar plants' water in solar, and
  gives a class EIA-930 reports but EIA-923 has no generation for the named plants' factor (Four Corners for PNM, Asheville for CPLW),
  else the BA's EIA-930 region, else the U.S.; new `basis` values `plant` and `region` and column `basis_from`. AZPS's grid withdrawal
  falls from about 3,700 to 470 gal/MWh; PJM's marginal withdrawal on the peak day about halves.
- **No plant's generation in two balancing authorities** (design 0008; methods log, Nov 17): `grid930.DOUBLE_COUNTED` lists the
  classes EIA-930 also counts in the BA holding the whole plant (Palo Verde in AZPS until Dec 4, 2019; St. Lucie's municipal shares in
  FMPP; Puget Sound Energy's Colstrip share in PSEI), and `grid930.hourly(ba, raw=False)` leaves them out of those hours (`raw=True`
  gives EIA's values; new `grid930.double_counted`). The BA fuel table loses those three classes' rows. AZPS's average grid water falls
  about 10%, FMPP's withdrawal from about 2,400 to 315 gal/MWh and PSEI's consumption from 90 to 36; no other BA changes. Arizona's
  cells (57 of 83 list AZPS) run on it; no other published state has places in these BAs.
- **Design totals** (design 0020, proposal 1): `Site.by_design(designs=("dry", "assist", "hybrid", "towers"), plants=None,
  reference="towers")`. `DesignTotal` gains the cooling plant, the peak day's campus water, the balancing authority's hourly grid water
  (average and peak day; the main grid number), annual MWh and peak-day MW, and the differences against the reference (% electricity,
  hottest-hour MW, the grid water of the extra electricity and its share of the reference's own water). `DesignComparison` gains
  `reference`, `balancing_authority`, `best_hourly_grid` and `plants`. Pads join the default list. Every addition has a default.
- **Cell runs and snapshots are model 1.17's** (`national.era5.RUN_MODEL`, `MODELS["1.17"]`).
- **Nothing counted twice** (methods log, Nov 17):
  - `runoff.natural_below` adds only the below-ground part of the natural yield under a developed site's pervious share, with a new parameter
    `PARAMS["nutrient_yield"]["natural_surface_mg_l"]` (Clark et al. 2000's flow-weighted medians). Site runoff phosphorus and nitrogen fall under 1%.
  - `WaterUse.blowdown`, new: blowdown and pad bleed without staff water or condensate. `DataCenter.cooling_blowdown` uses it for towers and
    hybrid, so cooling phosphorus is no longer worked on staff wastewater and condensate.
  - The PV and wind fleet checks add curtailment back (`docs/methods/power_supply/curtailment.py`). Their ranges don't change.
- **Solar and wind on a study's own forcing** ([design 0018](docs/design/0018-supply-on-a-study-forcing.md)), so a coupled study keeps one
  weather forcing. For a forcing that gives only global horizontal radiation and the 10 m wind (AORC):
  - `supply.pv.hourly_from_ghi` / `output_from_ghi`: the global split into beam and diffuse by `pv.decompose` (Erbs, PVsyst's default, on
    AORC; DIRINT and DISC as options; each held to pvlib's hour by hour, closing on the global every hour), the sun placed by the forcing's
    own time stamp (`geometry(shift_s=)`; AORC's radiation stands at the middle of its hour, `pv.AORC_SHIFT_S = 0`), the 10 m wind as it is.
  - `pv.RANGES_AORC`: `pv.RANGES` with the resource factor from EIA's 2024 tracking fleet on AORC (944 plants, curtailment added
    back): 0.89 overall, 0.73-1.03 across the states with ten or more plants (ERA5's 0.86, 0.75-0.94).
  - `supply.wind.hourly_from_10m`: the 10 m wind to the hub by an exponent for each month and local solar hour, `wind.shear_table`, set
    from ERA5's own 10 m and 100 m wind at the place (`waterledger_data.era5.fetch_shear`, `era5.shear`); the hours stay the forcing's.
    Not for AORC: AORC's 10 m wind steps down on January 1, 2018 at most places (confirmed by the Cadillac airport anemometer), so a
    study on AORC runs wind on ERA5's 100 m wind (`wind.hourly`) and says so.
  - `supply.scenario.ForcingWeather`: `size` and `Supply` take it in place of ERA5's tuple, so a study on AORC runs the grid,
    grid-plus-gas and islanded scenarios with PV on its forcing (`pv.RANGES_AORC`) and wind on ERA5's 100 m wind.
  - Checks in `docs/methods/power_supply/`: AORC's time stamp (`aorc_timing.py`), the split at three SURFRAD stations (`split_check.py`),
    AORC PV against EIA's fleet (`aorc_check.py`), the ERA5 wind path's hours against EIA-930's MISO wind (`wind_shape_check.py`;
    hourly correlation 0.949), AORC against ERA5 by year (`aorc_drift.py`).
- **Fuel cells are solid oxide on gas** ([design 0019](docs/design/0019-solid-oxide-fuel-cells.md)), as data centers buy them: heat rate
  6,600-7,500 Btu/kWh HHV from EIA-923's plants by age (was 6,300-9,950, all fuel cell types), with `age_years` a setting that narrows it
  (in `gas.plant`, `supply.scenario.Gas` and `GasPlantBmi`); start-up and restart water, 0.01-0.69 gal/MWh, consumed; the 325 kW server as
  the unit (`gas.physics.UNIT_MW`), 24-hour outages, and a reserve share from the servers' availability instead of N + k
  (`gas.physics.units_for`). Check F1 (`fuel_cell_check.py`).

## 3.24.1 (Nov 17, 2026; model 1.16)

waterledger 3.24.1; waterledger-models and waterledger-data unchanged. Released from v3.24.0 with this change alone; 3.25.0 carries it too.

- **Reuse never takes less than staff water** (`scenario.reuse_taken`, used by `cooling_estimate`; `docs/methods/methods-log.md`, Nov 17):
  under full treatment and reuse, water withdrawn on the average and peak day is the larger of what the cooling has to make up
  (evaporated less condensate) and staff (drinking and sanitary) water at the campus's size, `staff_q(..., part="staff")`. Through
  3.24.0 it was floored at zero, so a dry campus, whose condensate can cover what it evaporates, withdrew nothing. Where the floor
  holds, the surplus is returned (a site drain or stormwater [A], not the sewer: `to_sewer` stays zero), so withdrawn + condensate =
  consumed + returned on both days; through 3.24.0 returned was zero under reuse and a dry campus's books did not close. Only dry
  designs under reuse change at Michigan's sizes; the highest month and annual totals follow the average day.

## 3.24.0 (Nov 17, 2026; model 1.16)

waterledger and waterledger-models 3.24.0; waterledger-data stays 3.23.1. Model 1.16. Data center, battery cell plant and supply numbers change; every state's snapshot is rebuilt.

- **Air-cooled chillers respond to the air** (design 0015; `docs/methods/methods-log.md`, Nov 15): `heat_rejection.chiller_cop`
  with a fixed-loss term, `AIR_CHILLER_LOSS` (0.0767), fitted to ASHRAE 90.1's air-cooled screw chiller curve (PNNL-26917,
  Table 80). `carnot_air` becomes 0.571-0.761, keeping the rating band. New sampled parameter `air_cop_cap`, 5-7.6, in place of
  the fixed cap of 5; `CHILLER_COP_CAP` keeps only the water-cooled cap. Water-cooled chillers are unchanged.
- **The operator's switch setting** (design 0016): new sampled operating parameter `switch_setting`, 26.5-32.0 C, for data
  centers and battery plants (`heat_rejection.OPERATING`). Assist and hybrid go wet at the later of the setting and the loop's limit
  plus `switch_margin` (`heat_rejection.switch_point`); through model 1.15 the loop's limit alone, which sat at 21.1 C on the shared
  and chilled plants. Pads' and hybrids' average water falls five- to tenfold, their peak day about half. The derivation is
  `docs/methods/switch-setting/`.
- **Design labels** name how heat leaves the building (`datacenter.cooling.LABELS`, `scenario.DESIGNS`): dry is "Dry coolers or
  air-cooled chillers (no evaporation)", no longer "Closed loop"; new `cooling.CLOSED_LOOP` says every design has a closed loop
  inside. Codes are unchanged.
- **`scenario()` starts from assist** (pads on hot days), not dry, where no cooling is given, as waterledger.org now does: most
  proposals say closed loop, which doesn't rule out water in the hottest weather. Pass `cool="dry"` for the old start.
- **Cell runs and snapshots are model 1.16's** (`national.era5.RUN_MODEL`, `MODELS["1.16"]`): this package reads 1.16
  snapshots once they are published, and the newest earlier ones (model 1.11's) with a note until then.

## 3.23.1 (Nov 16, 2026; model 1.15)

waterledger and waterledger-data 3.23.1, waterledger-models 3.22.1. No model numbers change.

- **Windows.** The tests and the BMI checks run on windows-latest on every push. Every text file is opened as UTF-8, as on Mac
  and Linux (Windows' default is cp1252, which garbles or refuses a name like Cañon City), and a lint step keeps it so
  (ruff's PLW1514). A snapshot published from Windows gets keys with `/`, not `\`. No model numbers change.

## 3.23.0 (Nov 13, 2026; model 1.15)

waterledger and waterledger-data 3.23.0; waterledger-models stays 3.22.0. No model numbers change.

- **New York and Arizona** in `states.toml`, published as checked snapshots (2026-11-12, model 1.11), with known places in the
  national place tests, their ERA5 checks (`docs/methods/era5-checks/ny.md`, `az.md`), the `weather_check` notes Andrew accepted,
  and two-page briefs (`docs/methods/ny.pdf`, `az.pdf`).
- **Which HUC12s a place covers** (`waterledger_data.receiving.keeps`): an overlap also counts when at least half of the HUC12 lies
  inside the place, so very large counties (Apache, Navajo and Yavapai in Arizona) are no longer left with none. The by-place cache
  takes a new name (`_by_place_r2.json`). Estimates do not change; very large places list more HUC12s at their next build
  (`docs/methods/methods-log.md`, Nov 12).

## 3.22.0 (Nov 13, 2026; model 1.15)

waterledger and waterledger-models 3.22.0; waterledger-data stays 3.21.0.

No model numbers change: every estimate in the ten states matches 3.21.0's to the bit (`tests/test_contract_identity.py`).

- **The facility contract** (`waterledger.facilities`, design 0010): `Facility` with `DESIGNS`, `EVAPORATIVE`, `size`, `results`,
  `bmi_config`, `with_design` and the hooks `backup_generator_mw` and `cooling_blowdown`; types registered by `kind` (`register`,
  `REGISTRY`). `Site.facility` takes any registered type; a dict without `kind` is still a data center. `waterledger.facility` keeps its
  names. Comparisons, before and after, runoff loads, `by_design` and `to_bmi_config` read only the roles and hooks.
- **Battery cell plants at a place**: `wl.BatteryCellPlant(capacity_gwh, design="towers", chemistry="nmc", utilization="full",
  settings={})`, run at the place every time (`docs/methods/methods-log.md`, Nov 12).
- **Added fields**: `WaterUse.to_source`, `Electricity.fuel_mw`, `Estimate.extras`; `Electricity.pue` and `peak_pue` may be None (always
  set for a data center). `Site.to_bmi_config(parameters=)`. `comparisons.before_after(gen_mw=)` and `runoff.generators`.
- **Shared rules**: `national.provider.default_source` and `default_wastewater`, taken out of the national estimate unchanged;
  `national.era5.grid_factors_at` for a run at a point.
- **Battery results** gain `blowdown_avg` for towers and hybrid (the towers' blowdown, MGD); no other value changes.
- **README**: the Stability section states the public API and the deprecation rule in place of the beta line (design 0010, decision 8).

## 3.21.0 (Nov 12, 2026; model 1.15)

waterledger and waterledger-data 3.21.0; waterledger-models stays 3.20.0. No model numbers change; the sewer plant a place's
estimates use changes for 144 places (`docs/methods/sewer-plant-check/`).

- **Which sewer plant a place reaches** (`waterledger_data.wastewater.rank`, `named_for`, `system_town`, `main_system`; `nearest` and
  `waters.nearest_plants` take `township` and the place's water system, and `scenario._plants_near` uses the same order). Of a place's own
  plants (its name in the mailing city, within 10 km), the one named for the place comes first: Grand Rapids' own plant, not Sand Lake's
  lagoons, which mail from Grand Rapids; Lansing's, not Delta Township's. Of two named for it, a township's plant for a township. Then, new,
  the plant named for the town whose water system serves half the place or more (EPA service areas): Cascade Township, on Grand Rapids'
  water, reaches the Grand Rapids plant before Lowell's, which is nearer and full. Then the rest, nearest first, as before. 144 of 19,090
  places in the ten states change their first plant (Michigan 7). `SewerPlant.system` marks a plant chosen by its water system.
  `docs/methods/methods-log.md`, Nov 12.
- **Plant names** (`waters.plant_name`): WTW, WTP, WPCF, WPCP, WRF, WRP, WSA, SA (a sewer authority), CS, PFAS and the other plant
  abbreviations stay in capitals: "Cadillac Twp WTW", was "Cadillac Twp Wtw".

## 3.20.0 (Nov 12, 2026; model 1.15)

All three packages 3.20.0. Georgia and Illinois join the published states (snapshots dated 2026-11-12, model 1.11's numbers;
`docs/methods/era5-checks/`, the two-page briefs and known-place tests). No estimate changes.

- **Caches named for what made them**: Census places files by the query that fetched them (`census._features`), and the water
  system, watershed and utility joins by their place list (`census.places_key`, a hash of the sorted GEOIDs), so a file cached before a
  query or a state's place list changed is not read for the new one. A Census places file cached before 3.16.0 had no consolidated city
  balances, and joins built from it lacked those places. Older cache files are ignored, and each state's joins are worked out again on its
  next build.

## 3.19.0 (Nov 11, 2026; model 1.15)

All three packages 3.19.0.

- **Wind against the 2024 fleet, model 1.15** (design 0014, check 5; `docs/methods/power_supply/wind_check.py`): 1,069 onshore plants
  delivered 34.1% and the chain matches at a speed factor of 0.99, so `wind.RANGES["resource"]` is (0.93, 1.05), was (0.95, 1.10). A cell
  averaging under `wind.LOW_WIND_MS` (5.5 m/s at 100 m), where ridge and pass plants run far above the chain, is flagged: `est.supply`'s
  wind scenarios there carry a note in the new `SupplyScenarioEstimate.notes`, and `weather` gives the cell's mean speed.
- **Sewer plants a town's sewer can be** (`waterledger_data.wastewater.public_sewer`, `INSTITUTION`): ECHO's added plants leave out
  state, federal and school district facilities and anything not coded sewerage (drinking water plants), and both sources leave out
  plants named as prisons, U.S. Army posts, naval and Air Force bases, the National Guard, state parks and state hospitals. ECHO's POTW
  flag isn't used: Pennsylvania's municipal authorities are flagged NON-POTW. Pennsylvania 869 to 861 plants.

## 3.18.0 (Nov 11, 2026; model 1.14)

All three packages 3.18.0. Pennsylvania and Minnesota join the published states.

- **Power supply scenarios at a place** ([design 0014](docs/design/0014-power-supply-scenarios.md), step 6): `site.estimate(supply={name:
  Scenario})` adds `est.supply`, a `SupplyScenarioEstimate` per scenario at the site's size: shares of the year's MWh, annual matching,
  unserved hours and MWh, surplus, local water (the gas plant's and panel washing), the gas plant's water by role, the residual's
  `GridWater` at the place's balancing authority, PV and wind capacity factors, and the renewables' land, runoff and construction. It runs
  at the place's ERA5 cell with the snapshots' station correction (`waterledger.supply`), for data centers; other types follow with design
  0010's facility contract.
- **Model 1.14** (methods log, Nov 11): gas plants and supply scenarios only; no data center or place number changes, and it reads model
  1.11's snapshots (`MODELS["1.14"]`).
  - **PV against the 2024 fleet** (design 0014, check 5; `docs/methods/power_supply/pv_check.py`): over 944 tracking plants EIA reports 24.1%
    and the chain on ERA5 gives 28.5%, so `pv.RANGES["resource"]` is (0.76, 0.92), was (0.95, 1.05). It stands for delivered output over
    modeled: ERA5's bias with snow, curtailment, outages and age.
  - **Gas plant outages last days**: `gas.physics.outages` runs each unit up and out with geometric run lengths averaging `OUTAGE_HOURS`
    (48 [A]) at the sampled availability, not a fresh draw each hour; `mean_outage_hours` overrides it. `est.supply` adds
    `unserved_run_max_hours`, the longest run of hours short.
- **Places no utility territory covers** take the nearest served place's utilities within 50 km [A]: `Energy.nearest_place`,
  `nearest_place_km` and `nearest_utilities`, used for the place's grid region by the estimate, `est.supply` and the cell runs
  (`national.era5.cell_bas`). Seven places had none (six in Virginia, Michigan's St. James township).
- **WAPA's grid region by state** (`waterledger_data.energy.WAPA_BY_STATE`): the territory layer labels the Western Area Power
  Administration WALC wherever it draws it; in Minnesota, Iowa, the Dakotas and Nebraska it is SWPP. No estimate used it.
- **Sewer plants from ECHO where the survey is thin** (`waterledger_data.wastewater.echo_only`): ECHO's sewer plant permits that no CWNS
  record covers join the survey's, with ECHO's design flow. Pennsylvania's 2022 survey lists 195 facilities; it now has 869 plants. Every
  state gains some from its next snapshot.

## 3.17.0 (Nov 10, 2026; model 1.13)

waterledger-models and waterledger-data 3.17.0; waterledger is unchanged at 3.16.0.


- **The shared Monte Carlo runner** ([design 0010](docs/design/0010-water-user-types.md), step 2a). `waterledger_models.runs.run_location(model,
  times, temps, rhs, designs=None, grid=None, extra=None)` runs any water user type: it owns the draws loop, the standard loads (the run's, the
  peak day's, full capacity), the daily statistics, water at the power plants, the result names and the p10 / p50 / p90 / central summary. A type
  gives a small model (its designs, its draws, each draw's `runs.Hours`). `cooling.run_location` and `battery.plant.run_location` keep their
  signatures and results and now run through it. `extra(design, p, hours)` is called with every draw's hours, so a caller can work out more from
  each draw's hourly electricity; its results are summarized with the rest.
  - **Numbers.** The runner works every power figure from the hourly MW, one formula for every type, so `power_mw_avg` and `power_mw_peak_1in10`
    (and a cell plant's `power_mw_peak_day_1in10`) differ from the types' own loops in the last bit: at most 4.9e-16 relative. Every other value
    is identical to the bit, held by records of both types' Monte Carlos from before the move (Andrew agreed the last bit).
- **Power supply scenarios, model 1.13** ([design 0014](docs/design/0014-power-supply-scenarios.md); methods log, Nov 10). What
  serves a water user's hourly electricity, and the water that takes; every plant hypothetical. Model 1.13 changes no data
  center or place number and reads model 1.11's snapshots (`MODELS["1.13"]`).
  - **`waterledger_models.gas`**, new gas plants as a water user type: `physics.hourly` (combined cycle on `towers`, `hybrid`,
    `assist`, `dry` or `lake`; simple-cycle turbines with dry low-NOx or water injection and inlet cooling; engines; fuel
    cells; units dispatched hour by hour with derate, heat rate, part load and outages; energy and water close every hour),
    `plant.run_location` on the shared runner, `bmi.GasPlantBmi` (bmi-tester in CI). Wastewater by `discharge` (`sewer`,
    `source`, `stream`, `none`) with `default_discharge` by technology, design and water supply.
  - **`waterledger_models.supply`**: `pv` (the PVWatts chain in numpy, held to pvlib hour by hour in the tests), `wind` (the
    IEA 3.4 MW reference turbine's curve from NREL's turbine-models), `scenario` (`Scenario`, `Gas`, `size`, `Supply`, the
    runner's `extra`), `land` (solar and wind projects' land, runoff and construction water and sediment).
  - **`runs`**: `extra.setup` once per place, the draw's index, and `runs.Supplied`, whose hourly water and grid-served MW get
    the runner's own statistics and `grid.RunWater`.
  - **`waterledger_data.era5`**: `fetch_supply` and `supply` for global and direct radiation and the 100 m wind, into a raw
    cache of their own (`RAW_SUPPLY`), so `raw_path`'s temperature files are untouched.
  - **The `to_stream` return role** for every type: a permitted discharge to surface water other than the source. Gas plants
    and battery plants (`discharge="stream"`) report it; `returned = to_sewer + to_source + to_stream`. Battery results gain
    the `to_stream` statistics, zero by default.
  - `runoff.storm_mg` takes `cn_pervious` (default unchanged).
  - pvlib is a test-only dependency (the dev group); no package depends on it.
  - The place-based supply estimate (`est.supply`) comes with design 0010's facility contract.

## 3.16.0 (Nov 10, 2026; model 1.12)

- **Indiana** is the sixth state published as a checked snapshot (data.waterledger.org/IN/2026-11-10, model 1.11;
  1,661 places, 183 ERA5 cells), with its ERA5 check (`docs/methods/era5-checks/in.md`), its section in the national-tier
  notes and its two-page brief (`docs/methods/in.pdf`). Two fixes it needed:
  - **A consolidated city's balance is a place** (`waterledger_data.census`): Census FUNCSTAT F, such as "Indianapolis city
    (balance)", the land the consolidated government governs outside the cities that keep their own. FUNCSTAT A alone left
    it out. Its base name and kind come from the name. None of the five states published before has one; Louisville,
    Nashville, Augusta, Athens, Butte and Milford will.
  - **A new state's first ERA5 runs get the grid's water** (`national.era5.cell_bas`): before its first snapshot, the
    balancing authorities come from the state's local build through the call the snapshot makes, instead of every cell
    running with none.

- **Battery cell plants** ([design 0009](docs/design/0009-battery-cell-plants.md); methods log, Nov 10), the second water
  user. `waterledger_models.battery`: `physics.hourly`, the plant's heat, electricity, fuel and water hour by hour per
  GWh/yr of cells, for the `dry`, `assist`, `hybrid`, `towers` and `lake` designs; `plant.run_location`, the Monte Carlo at one
  location (full output by default, or `utilization="sampled"`; `settings=` fixes a plant's own values); `bmi.BatteryCellBmi`,
  BMI 2.0 on `ScalarPointBmi`, checked by the CSDMS bmi-tester in CI. Energy and mass close every hour, held by tests.
  - **Returns by destination**: `to_sewer` (tower blowdown, process returns, staff water) and `to_source` (the lake design's
    once-through water less its forced evaporation); `returned` is their sum.
  - **Chemistry**: `chemistry="nmc"` (NMC and NCA, the default) or `"lfp"`, which samples `lfp_factor` 1.2-1.7 [A] on the
    plant energy per kWh (Degen et al. 2023).
  - **As data centers have it** ([design 0010](docs/design/0010-water-user-types.md)'s standard treatment): water at the
    power plants through `grid=` (`grid_<BA>_<kind>_avg` and `_peak_1in10`); `withdrawn_peak_full_capacity` and
    `power_mw_peak_1in10`, the 1-in-10-year highest hour, at full output, so a sampled-utilization run is also worked at
    full output; and the `assist` design, the data centers' adiabatic pads on the plant's dry coolers.
  - **Not yet**, on the shared runner in a coming release: the Monte Carlo loop is still the type's own, and
    `BatteryCellBmi` has no withdrawal limit, dry mode or dissolved mass (design 0006), which need the plant's limited
    physics.
  - `examples/battery_cell_plants_ea_check.py` runs the model at the six U.S. plants with a DOE EA water projection;
    `docs/methods/sensitivity/battery/` holds its Sobol' and Morris analysis.
  - The place-based estimate (`wl.place(...)`) comes with design 0010; waterledger.org is unchanged.
- **Shared by every water user**, moved out of `datacenter` unchanged, the old names still importing:
  `heat_rejection` (towers, hybrid and dry coolers, loops, chillers, pumps and fans, psychrometrics, sampling), `once_through`
  (Great Lake once-through cooling, GLERL temperatures) and `daily` (`groups`, `daily_stats`, `summarize`); assist's pads
  (`heat_rejection.pad_depression`, `coil_air`, `pad_water`, and the `assist_eff` and `assist_bleed` ranges in `EQUIPMENT`);
  and water at the power plants, `grid.RunWater`, which the data center and battery runs both call. Cycles of
  concentration and the hybrid's switch margin are each user's own (`heat_rejection.OPERATING`); data centers keep 3-6.
  Every data center result is identical to the last bit, held by a record of the Monte Carlo from before the moves
  (`tests/data/datacenter_before_runner.json`: every plant and design, compiled and NumPy, with hourly grid water).
- **One model version for every type** (Andrew, Nov 10; design 0010, decision 6). `waterledger_models.MODELS` records,
  from 1.12, the types each version changes and the model of the snapshots it reads, and `snapshot_model()` gives it.
  Model 1.12 changes battery plants only and reads model 1.11's snapshots and cell runs: `national.data.snapshot_for_model`
  and `waterledger latest-json` key on `snapshot_model()`, so a 3.16.0 package reads the 2026-11-09 and 2026-11-10
  snapshots without the other-model note, and a data center estimate names model 1.11. Live builds, Michigan's site data
  and the station runs' cache are labeled with `snapshot_model()` too, so a snapshot rebuilt under 3.16.0 is filed under
  1.11, where 3.16.0 reads. Code that compared a snapshot's `model_version` with `MODEL_VERSION` should compare it with
  `snapshot_model()`.

## 3.15.0 (Nov 9, 2026; model 1.11)

- **The grid's water hour by hour** ([design 0008](docs/design/0008-power-at-the-grid.md), part 1; methods log, Nov 9).
  `Estimate.grid_water` (`GridWater`) is the water at the power plants of the place's balancing authority for the campus's
  own hourly electricity. It covers the average day and the 1-in-10-year peak day, consumed and withdrawn, for the average
  mix and the marginal mix. It is None for lake-source cooling and for data from before model 1.11. The annual power
  options are unchanged.
  - **Data.** `waterledger_data.grid930`: EIA-930 hourly demand and generation by fuel for every balancing authority,
    2019 on, and its plant water by BA, fuel class and month from the 2024 plant reports behind the state table.
  - **Model.** `waterledger_models.grid`: the table, binned by month, hour and the user's temperature, with
    `GridWaterBmi`.
  - **Cell runs.** `cooling.run_location(..., grid=)` and `run_plants(..., grid=)` add `grid_<BA>_<kind>_avg` and
    `_peak_1in10`. `era5.cell_bas` gives each cell its places' BAs; Michigan's cells take MISO and PJM. The table is fit on
    2019-2024, the years the grid's hours and the cells' weather share; that runs about 10-16% above 2024's plant water per
    MWh. The grid adds about 12% to a run. Every other cooling result matches model 1.10.
  - **Gap.** Seven Virginia places have no utility in the snapshot's energy data and have no hourly grid water.
- **A power plant's withdrawal is at least its consumption** [A], in the state table and the BA table. Three plants report
  water consumed and none withdrawn: Stanton, FL; Kings Mountain, NC; Ingleside Cogeneration, TX. Withdrawn L/kWh: Florida
  46.562 to 46.582, North Carolina 33.057 to 33.077. No other state changes.

## 3.14.0 (Nov 8, 2026; model 1.10)

- **The cooling plant inside the building is a choice** ([design 0007](docs/design/0007-cooling-plants.md); methods log, Nov 8).
  `physics.PLANTS`: `shared`, the default (one facility water loop for the air handlers and the liquid racks, supply air
  24-30 C [A]), `warm` (a separate warm liquid loop at 30-42 C [A], liquid share 0.7-1.0 [A]) and `chilled` (a conventional
  chilled-water plant, 7-13 C water, 18-22 C supply air). Through model 1.9 every plant ran the warm-water best case
  (supply air 27-35 C, liquid racks 32-45 C). `DataCenter(plant=)` through both providers, `weather='local'` and the BMI
  (`plant:`); `cooling.run_location(..., plant=)` and `cooling.run_plants`; `scenario.for_plant`. Each ERA5 cell's run covers
  every plant: `per_100mw` holds the default's results, as before, and `per_100mw_plants` the others'. Results from before
  model 1.10 answer only for their own plant. With the default, hybrid and assist water rises 30-40% on the average day and
  about 20% on the peak day against model 1.9, towers' peak day 6-7%, and peak-day power 5-7 MW per 100 MW of IT.
- **The weather correction maps the dew point** (`quantile_mapping` method `qm-3`), not the dew-point depression, so a
  hot-day temperature correction no longer makes peak days humid (model 1.9's Michigan peak days ran 0.72 C of wet bulb
  high). The lapse rate moves temperature only [A]. Station fits are cached by what they fit (`quantile_mapping.FIT`).
- **ERA5 check W7**: corrected cells' mean error in the 1-in-10-year peak day's mean wet bulb, at most 0.5 C [A]. All five
  states pass every criterion on model 1.10 (`docs/methods/era5-checks/`).
- **The dry coolers' glycol** has propylene glycol's heat capacity and density, 30-40% by volume [A] (Dow's DOWFROST data
  sheet), not water's.
- **The cooling runs are compiled** (`datacenter.kernel`, Numba): about 4.5x faster per draw, with the same numbers (a real
  cell matches all 1,512 values to the bit; the tests hold every hourly series to `physics.py`). `run_location(...,
  compiled=False)` runs `physics.py`. `waterledger-models` now requires `numba` (0.60 or later).
- **Sensitivity analysis by plant** (`--plant`). Its model 1.10 results follow this release.

## 3.13.0 (Nov 7, 2026; model 1.9)

- **Peak-day power on the estimate.** `Estimate.electricity.peak_day_mw`, the 1-in-10-year peak day's average power at the
  peak day's load, from the cell results' `power_mw_peak_day_1in10` (model 1.9); `scenario.electricity` returns it as
  `peak_day_mw`. None for lake-source cooling, whose model doesn't report it, and for older data. No number changes.
- **An ECHO record without its permit status no longer stops a build** (`wastewater`): read as a null status is, not
  terminated, as before. ECHO left the field out once (the Nov 7 nightly). No number changes.
- **Sensitivity analysis** (`docs/methods/sensitivity/sensitivity.py`): the peak day's average power is an output.

## 3.12.1 (Nov 7, 2026; model 1.9)

- **The nightly passes again.** `cells.runs` raises `cells.RunsMissing` (a `FileNotFoundError`, so callers are unchanged) when
  cells have no run here, and the snapshot tests skip on it on machines without the runs (GitHub's), checking format 3 where
  they are. The West Michigan reproduction reference is at model 1.9. No number changes.

## 3.12.0 (Nov 7, 2026; model 1.9)

- **The dry coolers' glycol loop** (methods log, Nov 6). Dry, assist and hybrid plants now carry a plate exchanger's
  approach (`hx_approach`) and a glycol loop pump at the tower loop's range and pressure [A], which towers already had.
  Dry heat rejection now costs more electricity than towers, as it should: in West Michigan at central values, PUE goes
  from 1.122 to 1.145 for dry, against 1.118 for towers. Assist's and hybrid's switch point falls by `hx_approach`, so
  they go wet more often and use more water (assist 0.018 to 0.030 gal per IT kWh). Towers are unchanged to the bit.
- **Peak-day power.** `cooling.run_location` reports `power_mw_peak_day_1in10`: the 1-in-10-year peak day's average
  power at the peak-day load, on the same basis as the peak-day water. In West Michigan at 100 MW (central run) a dry plant
  takes 89.5 MW on that day against towers' 83.1.
- **Station correction on land cells** (methods log, Nov 6; `quantile_mapping` method `qm-2`). Land cells (at least 90%
  land) are corrected toward the land stations within 100 km, at most 4, 1/d^2, with the lapse step, as shore cells are
  toward shore stations. Held out across the five states (146 land stations), ERA5's land bias in the design dry-bulb goes
  from -0.31 to -0.05 C and the median error from 0.45 to 0.37 C. `era5.candidates` finds the land stations, `era5_check`
  judges land cells as corrected, and runs go to `runs/era5/model1.9`.
- **A place's own electric utility first** (`energy.ranked` with the place; `is_own`). A utility named for the place, not a
  cooperative, covering at least half of it with at least 100 EIA customers per km2 of what it covers [A], is listed first:
  Madison Gas & Electric in Madison, the town utilities of Bedford and Culpeper. Before, a larger utility drawn over whole
  counties came first. Columbus, Ohio keeps AEP Ohio first. First utilities change in 12 (Virginia) to 79 (Ohio) places a state;
  Michigan's order comes from its own territory data and is unchanged.
- **Station years time out after 60 s** (ISD-Lite, ECCC), not 300, so a year a station never reported can't hold a build for
  15 minutes.

## 3.11.0 (Nov 6, 2026; model 1.8)

No estimate, parameter or snapshot changes: with no limit set, every output is 3.10.0's to the bit.
- **Water limits on the cooling model** ([design 0006](docs/design/0006-water-limits-and-return-loads.md)). `physics.hourly_limited`
  meets a cap on the cooling water hour by hour while the heat still goes. A hybrid's wet mode or assist's pads give up
  evaporative duty to the dry coolers and chillers, at more electricity. A towers plant, with no dry side, sheds the load it
  can't cool. Heat beyond the dry side's capacity is reported as heat not removed. New parameters, not sampled:
  `dry_capacity_margin` (0-20%) and `dry_derate_per_k` (1-2% per K) [A] (`physics.LIMITS`, `central_limits`).
- **Return water.** `physics.dissolved_mass_split` says where the dissolved mass in the water taken for cooling goes (blowdown,
  drift, leaks and scale), and `blowdown_temperature` gives the basin's or sump's temperature.
- **`CoolingWaterBmi`: new inputs.**
  - `water_user_water__withdrawal_volume_flux_limit` (m3 s-1, default infinity).
  - `water_user__dry_mode_flag`.
  - `water_user_intake_water_<name>__mass_concentration` for dissolved_solids, chloride and phosphorus (kg m-3).
- **`CoolingWaterBmi`: new outputs.**
  - `data_center__unremoved_heat_power` (MW) and `data_center__setpoint_lost_time` (h).
  - `water_user_return_water__temperature` (degC).
  - `water_user_return_water_<name>__mass_flux` and `water_user_unreturned_water_<name>__mass_flux` (kg s-1), which add to the intake's mass.
  - The water-user names as aliases: `water_user_water__withdrawal_volume_flux`, `__gain_` (condensate), `__consumption_`,
    `__return_` and `water_user__electric_power`.
- **`physics.hourly_rates`** now sums `_rate_parts`, the flows one by one; its results are unchanged.
- **`waterledger publish ST --dir SNAP`.** Uploads a snapshot written and checked on this machine to data.waterledger.org: the files, then the manifest, then `latest.json`. It stops before sending anything when the manifest has no checks or the date is already published. Model 1.8's snapshots are published this way, since the `build-state` workflow has no cell runs. `r2.from_env(bucket=...)` names the bucket, and `Store.publish` uploads with a content type and no checksum sidecar.
- **One list of states.** `states.toml` holds the states built, with each one's example place and ATTAINS agency. The tests' state markers and the methods briefs read it.

## 3.10.0 (Nov 5, 2026; model 1.8)

Model 1.8 changes the cooling weather and nothing else in the model.
- **Each place's own ERA5 cell.** Every place in every state, Michigan included, takes its cooling weather from its ERA5 grid cell, 1995-2024 ([design 0004](docs/design/0004-era5-weather.md)). The nearest cell that is at least half land is used where the nearest is mostly water.
- **Shore correction.** Cells under 90% land are corrected toward NOAA and ECCC stations near the shore ([design 0005](docs/design/0005-era5-quantile-mapping.md)).
- **Snapshots.** They carry each cell's results as format 3.
- **The same equations.** The cooling equations and parameters are model 1.7's; the golden numbers are unchanged, with only the version label moving to 1.8.

Also seven changes from coupling the BMI components in NOAA's NextGen (the Water Ledger NextGen Michigan example). The station check is in [docs/methods/era5-station-check.md](docs/methods/era5-station-check.md).

- **Texas water use downloads again** (the nightly failure since Nov 4). TWDB's server stopped sending the intermediate certificate that signed its own, so Python couldn't verify it. `wateruse.twdb_tls` adds that public intermediate (shipped in `tables/`) to certifi's roots, still verifying in full; certifi is now a declared dependency.
- **Beta, said plainly.** The README's new Stability section says the packages are beta despite the 3.x number. From here, a breaking change to the public API waits for 4.0. The classifiers say `Development Status :: 4 - Beta`.
- **`MODEL_VERSION` 1.8 and package version 3.10.0.** A 3.10 package reads the newest snapshot filed under model 1.8. Until those are published it reads the newest 1.7 snapshot and says so; 3.9 packages keep reading 1.7.
- **Shore stations near the water kept** (Nov 5, found at Galveston).
  - `climate.isd_sites` gives a spanning station a linked fallback, used only if it fails the 85% rule.
  - Pieces link within 8 km (was 5), and a year no piece lists is read from every piece.
  - A station is judged a shore station by its own nearest cell (`shore_land`), not the land rule's.
  - Stations that qualified before keep their records. 11 more shore stations qualify, and 8 more cells are corrected.
- **Michigan on ERA5 cells.**
  - `waterledger build mi` gives each place its cell (`e`) and writes the site's `data/cells/`, in place of the eight regions' Open-Meteo runs. The regions stay for salt, golf and the map, and the validation checks use each site's own cell.
  - The package's Michigan estimate takes the place's cell. Site data from before 1.8, with no `e`, still reads by region.
  - Michigan's snapshot is format 3.

- **BMI: outputs change on `update()`, not on `set_value`** (behavior change). `CoolingWaterBmi` and `LakeCoolingBmi` store inputs when they are set, and `update()` computes the step from the current time to the next from them, then moves the clock on. Outputs always describe the last step taken and read 0 before the first one, so a framework that sets the next step's inputs before reading this step's outputs gets this step's values. Code that set inputs and read outputs without calling `update()` must now call it in between (NextGen's order, set, update, read, is unchanged). With a forcing file, the outputs read at time t are for the hour from t - 1 h to t; they were for the hour from t. An input set with `set_value` wins over a forcing file for the step it was set for; the file's value returns the next step. With the same inputs, each hour's outputs are identical to 3.9.0's (checked against the 3.9.0 component over 1,440 hours in every design, and in `tests/test_bmi.py`). A hybrid campus without a design dry-bulb now stops at `initialize()`, and `initialize()` starts a component over, its inputs included.
- **BMI: specific humidity and surface pressure.** `CoolingWaterBmi` with `humidity: specific` takes `atmosphere_bottom_air_water_vapor__mass_fraction` (kg kg-1) and `land_surface_air__pressure` (Pa), what NextGen's AORC and NWM forcing carry, and converts them inside (Bolton 1980). `waterledger_models.weather` has `relative_humidity`, `specific_humidity` and `saturation_vapor_pressure`; the round trip is tested and stays within 0-100%.
- **BMI: settings without a file.** `initialize()` takes a dict as well as a YAML path, in both components (`bmi.read_config`).
- **BMI: the components import without pyyaml** (a bug in 3.9.0, found by Basin Ledger). `datacenter.bmi` imported yaml as it loaded, though pyyaml is only in the `[bmi]` extra, so with bmipy alone the components wouldn't import. yaml is now imported only to read a YAML file; a dict configuration needs none, and a file without pyyaml says to install `waterledger-models[bmi]`.
- **BMI: a public base.** `ScalarPointBmi` is the shared base for components at one point, with its contract in the docstring. `_ScalarPointBmi` stays as an alias.
- **BMI: the design dry-bulb.** `waterledger_models.weather.design_dry_bulb` gives a hybrid's 0.4% design dry-bulb from any hourly record (Dataset, DataArray or array), the value a forcing file gives the component, for frameworks that supply the weather. Use a long record: one Michigan year is up to 4.6 C off its 30 years.
- **`hydrology.stream_depletion` takes arrays** (numpy, with `hydrology.erfc` within 1e-13 of `math.erfc`) and gives the scalar form's values; at t = 0 the share is 0. Ten years of hourly well responses are one 6 ms call.
- **The BMI example runs again.** `examples/bmi_coupling.py` gives its hybrid a design dry-bulb (it failed under 3.9.0), and every example now runs in the tests (`tests/test_examples.py`; on synthetic weather offline, downloading under `-m live`).
- **Snapshot format 3** (design 0004, section 5): cooling by ERA5 cell in the state snapshots, national tier.
  - `waterledger snapshot ST` writes `cells/<cell>.json` from the cells' runs, plus `cells/index.json`, each place's cell fields and `weather_corrected`. The manifest gains `cells`, `cell_rule`, `weather` and `correction`, with ERA5's attribution, ISD's citation, and ECCC's licence and attribution where a Canadian station is used. `climate.json`'s divisions keep only their stations.
  - The package reads a place's cell from a format 3 snapshot, fetching the cell's file when needed, and its division from format 2. `Climate` gains `cell`, `cell_km`, `cell_land`, `cell_moved` and `weather_corrected`.
  - `check-snapshot` adds three checks: a cell with results for every place, each cell's central run closing, and each corrected cell's stations in the manifest.
  - `latest-json --dir` files a snapshot under its manifest's model, so model 1.7 packages keep reading format 2. Michigan's snapshot is not yet on cells.
- **`waterledger era5 check ST`**: design 0005's leave-one-station-out check for any state, with a pass or fail against the four states' worst plus a margin (`era5_check.CRITERIA`). It writes `check.json` and `check.md` and exits 1 on a fail. `era5 cells ST --json` says when every cell is done, and a state not yet published takes its local build's places. `docs/add-a-state.md` gives the steps from preflight to publishing.
- **Cooling runs worked 4,096 hours at a time** (`cooling.HOUR_BLOCK`): the same numbers to the bit, and no longer waiting on memory. A cell takes 31 s at ten workers in short tests (74 s at six before) and about 40 s over a long run. `waterledger era5` defaults to the performance cores. Ctrl-C stops a part cleanly, and a restart uploads finished results R2 doesn't have.
- **Model 1.8's ERA5 runs** (design 0004; the four states run from Nov 4, 2026): `waterledger era5 cells|fetch|run ST --part k/n --workers 10`.
  - `waterledger_data.era5`: `cell` is the land rule on ERA5's land-sea mask, shipped for the lower 48. `fetch` reads Open-Meteo's open copy into a raw cache with each cell's request and checksum (`waterledger-data[era5]`). `hourly` gives local standard time.
  - `waterledger.national.era5`: the state's cells and parts, the shore stations for quantile mapping, and the runs, one result file per cell as it finishes.
  - `waterledger_data.r2`: optional saving to the private R2 bucket `waterledger-raw`, through wrangler (`WATERLEDGER_R2=wrangler`) or R2's S3 API with credentials from the environment. Each file is skipped when R2 has it with the same checksum. Before a part starts, what R2 has is pulled, so it can resume on another machine. A failed upload warns and never stops the run. Off unless set up.
- **Quantile mapping** (`waterledger_models.quantile_mapping`, for model 1.8). It corrects an ERA5 cell's hourly temperature and dew-point depression toward the shore stations within 100 km, month by month and by 3-hour block, at the cell's elevation, for cells under 90% land. The dew point never passes the temperature, and each hour keeps its rank. `correct()` returns the corrected series and what it did (`applied`, `reason`, `stations`).
- **Stations across a change of ID.** `climate.isd_sites` links ISD pieces that share a USAF or WBAN within 5 km. `climate.eccc_sites` and `eccc_hourly` read Environment and Climate Change Canada's hourly records (MSC GeoMet, ECCC Data Servers End-use Licence 2.1; `climate.ECCC_ATTRIBUTION`), linked by place and name. Both go through `climate.screened_hourly`, the 85% rule and screens `isd_hourly` applies. `isd_stations` and `isd_hourly` are unchanged.
- **`__version__` matches each package.** 3.9.0 shipped with `__version__` 3.8.1, so every model 1.7 snapshot's manifest records packages 3.8.1 (2026-11-02 in Michigan, Virginia and Texas; 2026-11-02.2 in all four). The dated snapshots stay as they are; a test now holds `__version__` to `pyproject.toml`.

## 3.9.0 (Nov 2, 2026)

Model version 1.7: parity and defensibility for Michigan, Ohio, Virginia and Texas, with no Michigan leftovers in the shared method. Water taken on towers moves about 4% on average and 13% on the peak day. Hybrid moves most, down as much as 40% in hot places. Pollution loads change most of all. Every moved number is on the Water Ledger changelog and in the methods log.

- **`est.before_after` no longer has sediment, phosphorus or nitrogen.** They are in `est.site_loads` (`comparisons.site_loads`), because they cover the change in runoff from the finished site, not the whole project. It also carries phosphorus in construction sediment and in cooling wastewater. A site study can move all of it a lot.
- **`runoff.loads`** drops `roof_share`, and `PARAMS["emc"]` holds one whole-site concentration by pollutant.
- **Phosphorus and nitrogen by land cover.** Developed land and the campus: Simple Method runoff x one whole-site concentration (NSQD 4.02), plus the natural yield on the pervious share [A]. Farmland: USDA CEAP II's loss per acre by production region, surface and below ground, checked against MANAGE (`runoff.nutrient_yield`; `tn_lb["now_surface"]`). Natural land: measured basin yields (Clark et al. 2000).
- **Controls.** Wet ponds from CWP 2007's quartiles, down to an effluent floor, on the surface part only. Infiltration no longer counts total removal on top of volume loss, and the nitrogen it soaks in is reported as gone to groundwater (`to_ground`).
- **The cooling model.** Peak day at average load over a load factor (0.88-0.94), full capacity as its own upper case (`withdrawn_peak_full_capacity`). Cycles 3-6, tower range 7.2-10.8 F, drift from 0.005%. Hybrid fully evaporative at each location's own 0.4% design dry-bulb. Switch points tied to loop temperature. 400 Latin hypercube draws at each location, with linked parameters grouped. `max_90day` kept as a statistic.
- **One rule in every state:** road salt from a station's cold wet days x 0.6; a home's water from USGS 2015 over ACS 2015 households; which sewer plants count and how far they are; the nearest water system; a second system on a quarter of a place; land defaults on `Place.incorporated`; coal, nuclear and fresh and saline water at power plants; Great Lakes features and lake-source cooling in every lake state; weather times from longitude.
- **Levels outside reviewed rules:** no invented lines. The calculator is a what-if: the number stands, and `not_covered` says what isn't reviewed. Michigan's Part 327 is tested on the highest month and the Compact on the highest 90 days.
- **Station records:** a year counts with 85% of its hours, and bad readings are screened unless a nearby station backs them up.
- **Sediment on a yield basis.** Farmland by state from NRI 2022 and woods from EPA, x a delivery ratio [A]; construction from EPA's gross range x delivery, with and without basins.
- **Downloads (`waterledger_data.fetching.save`)** wait out a service that is down and are never left half written. `build-state` keeps its raw downloads across code changes and failed builds; changing sources refresh after a month, and records that don't change stay. ECHO and NOAA's county rainfall ride out long busy spells, and a failed manifest fetch no longer empties the cached copy.
- **Snapshot files** are written with sorted keys, so a file's checksum changes only when its data does.

## 3.8.1 (Nov 1, 2026)

Model version 1.6, from an independent review of model 1.5. Water taken moves by under 1%. Towers use about 1.5% less electricity on average. The wastewater shown moves by up to about 17% and the water evaporated by up to about 7%, because the middle estimate is now worked out differently. `docs/methods/methods-log.md` has the measured differences.

- **The middle estimate keeps wastewater at the model's median, and evaporated is what's left.** Withdrawn and returned are at their medians and consumed is withdrawn + condensate - returned, so the books close. Wastewater was the remainder, which ran 13 to 23% above its own median in the evaporating designs.
- **A tower's fans slow to the air the hour's heat needs**, by the fan laws with a 10% floor, as the dry cooler fans do. They ran at design air flow in every hour with evaporation.
- **Power losses and lighting are heat in the room's air.** Part of them was on the liquid loop.
- **A lake-source campus's peak-day homes count what the lake loses**, like its average day. They counted the water passing through.
- **A septic estimate leaves out condensate.** It is clean water and is assumed to go to a site drain or stormwater [A]. `to_sewer` and the septic rule take the flow without it; it stays in the returned water, so the books close.
- **The water system a place is compared with** is one covering at least half of the place (the largest share if more than one); otherwise the largest by population among those covering at least 5%; otherwise the largest by population [A] (`comparisons.main_system`). It was the largest by population, even at 0.8% overlap: Westerville, Ohio was set against Columbus, not its own system.
- **A very small water system gets no percent.** Where the main system has under 100 connections and covers under half of the place, `comparisons.tiny_system` says so and the comparison's `percent` is None, with the reason in `basis`: 75 places (13 Michigan, 40 Ohio, 6 Virginia, 16 Texas), such as a mobile home park inside a township. A small town's own system keeps its percent. `Comparison.percent` can now be None.
- **Reuse peak day.** Water taken with full reuse could go below zero on the peak day where condensate exceeds it (300 MW, closed loop, in Michigan), with its range inverted. It now stops at zero and the range stays in order.
- **`est.model_version` in Ohio, Virginia and Texas** reports the model of the data read, not the package's, as in Michigan. A package with no snapshot for its own model reads the newest there is and prints a note.
- **`cooling.run_locations` runs one place at a time by default.** `waterledger build-state` and `build` turn on every core; results are the same. A script with no `__main__` guard no longer breaks on macOS.
- **Publishing.** The upload step treats only a real not-found as absent, and reads the old pointer before writing anything.
- **Downloads are whole or they fail.** A map service's error body, or an answer cut off by its record limit, now stops the build (`places.checked`); every paged download goes on past a limit smaller than its page. Michigan's sewer plant download reads every page, and ECHO giving fewer plants than it counted is an error. Before this a Michigan trial lost household wells in 50 counties with no failure. Michigan's snapshot check also fails if household wells look short. Service limits and ECHO's Michigan count (479 plants) were checked: no published data was cut off by the paging.
- **A utility peak below its average load counts as missing**, in every state (`waterledger_data.power.usable_peak`). EIA's file has Duke Energy Ohio at a 914 MW summer peak against 2,252 MW on average.
- **`est.water.withdrawn_peak_full_capacity`**: the peak day with every computer at capacity all day, as an upper case. The main peak day stays at the run's average utilization.
- **A reach's `assessed`** on `ctx.receiving.downstream` says whether the state assessed that watershed, in every state, so no listing and not assessed can be told apart.
- **Published snapshots never change.** A second build on one day is `YYYY-MM-DD.2`, and the upload refuses a name in use. `latest.json` has `by_model`, and a package reads the newest snapshot for its own model, so a new model's numbers don't reach an older package. Packages before 3.8.1 stay on model 1.5's snapshots.
- **Michigan's snapshot job runs the statewide checks** and records them in its manifest, like the other states.
- **BMI: a condensate output**, `data_center_cooling_water__condensate_volume_flux`, and the descriptions of withdrawal, consumption and return now say what those hold.
- **Tests with values worked by hand**, including a lake case, catch a wrong constant that the balance tests can't; the water balance test now runs on weather that condenses.
- **Faster builds.** Each draw's heat balance runs once for its water and PUE, a state's places run at once, one process each, and `build-state` keeps NOAA's records for the month. The numbers don't change (Virginia, byte for byte in every data file but one, whose only difference is key order).

## 3.8.0 (Nov 1, 2026)

Model version 1.5: the cooling model's energy and mass now close, hour by hour, in every design. Tests in `tests/test_balances.py` hold them to it. Water and electricity estimates change by a few percent; `docs/methods/methods-log.md` has the measured differences.

- **Every kW is accounted for.** Facility power + the heat outside air brings = heat through the water or coil + the heat rejection fans. Pump heat now counts.
- **Outside air joins the balance** (`physics.OUTSIDE`, `hourly_outside_air_heat`, `hourly_water_with_air`), in place of Lei and Masanet's sensible heat ratio: its heat and moisture each hour, a coil's condensate above the indoor dew point limit, and humidifiers below it. **Withdrawn + condensate = consumed + returned**, with `est.water.condensate`. `hourly_rates` and `hourly_heat_power` take the hour's relative humidity as `rh`.
- **A hybrid's chiller rejects heat through the same split as everything else**: to evaporating water in the wet share and to air in the rest. It was water-cooled even in hours with no evaporation.
- **Drift follows the water through the wet part of a hybrid**, not all the heat.
- **Blowdown comes from the dissolved solids balance**: blowdown + drift = evaporation / (cycles - 1). It left drift out, which counted that water twice.
- **A tower's air flow is capped by what air can carry**, so its fans are not undercounted at high water-to-air ratios.
- **Lake-source cooling has its own electricity and heat from one balance.** The heat factor is its PUE, 1.05-1.17 (was 1.03-1.25), and cooling towers no longer stand in for its electricity.
- **Power plants generate the campus's electricity plus line losses** (`comparisons.LINE_LOSS`, 5%, EIA). Plant water factors are per MWh generated.
- **Farmland sediment keeps the small paved part of the land**, and lake and reuse annual totals use 365.25 days a year like the others.
- **Utilities tied on customers keep one order between builds** (`energy.ranked`): the larger share, then the name. Their order had depended on how the source returned them.

## 3.7.1 (Oct 31, 2026)

- **A state built live answers the same as one from a snapshot.** 3.7.0 added rainfall sources, salt events, residential electricity and state sales to snapshots only, so an estimate in a state without a published snapshot failed. Its power options now list only the state's grid regions, as a snapshot's do. A test holds the two data classes to the same methods.

## 3.7.0 (Oct 31, 2026)

Model version 1.4 stays. No water or power estimate changes. Everything here is at full value; waterledger.org works its comparisons from the rounded water it shows, so its figures can differ by that rounding.

- **`est.equivalents`**: the estimate in homes, golf courses and homes' electricity, the share of the state's home customers, and the share of water that evaporates. Full values; a display rounds them. `waterledger.comparisons` has the functions (`water_homes`, `golf_courses`, `electricity_homes`, `share_of_customers`, `plant_water`, `evaporated_share`).
- **`est.comparisons` covers the county's water, the sewer plant and its spare room, the utilities and the state**, and **`est.before_after`** gives the place's before-and-after as numbers. A utility reporting no sales is left out of the comparison.
- **`site.by_design()`**: the same campus with each cooling design, its totals at the campus and at power plants, which evaporates least, and what closed loop trades against cooling towers. `comparisons.it_mw_from_contract` turns a utility contract into computing capacity.
- **`comparisons.default_power` and `offered_power`** choose and list a site's power options; **`runoff.listed`** is the filter for impairments a site's runoff can add to; **`est.household_wells`** summarizes well records.
- **`waterledger.levels`**: the public levels and verdicts on waterledger.org, with their bands, and `est.levels`. `levels.compare` words a reported figure against an estimate.
- **`est.power_plants`**: water at power plants for each of the state's power options, consumed, withdrawn and returned. `Site(power=...)` chooses one and `est.site.power` names it.
- **`waterledger.national.power.options`**: a state's power options, moved here from Northline's site builder, with the same values. `energy.NEW_GAS`, `energy.wind_solar` and one conversion, `energy.L_KWH_TO_GAL_MWH`, are shared with Michigan.
- **An independent city NOAA has no record for takes its surrounding county's rainfall** (`Climate.rain_from` says which). Lexington, Virginia is the only one in the four published states: Rockbridge County, 44.79 inches. It had the state's median.
- **A county with no rainfall record is now an error.** Only NOAA's "no such record" leaves an area out for that step; any other failure stops the build.
- **Snapshots carry the state's residential electricity** and retail sales, and road salt events (additive). On a snapshot from before 3.7.0, electricity homes and the state comparison are left out and Michigan's salt assumption stands in.

## 3.6.2 (Oct 31, 2026)

Model version 1.4 stays. No estimate of water use changes.

- **Independent cities get rainfall and design storms.** The national tier asked NOAA only for rows at county level, so Virginia's 38 independent cities (Richmond, Virginia Beach, Norfolk and the rest) had none. `national.climate.climate_areas` adds them, for any state that has them. Cooling stations stay on counties.
- **The statewide check now covers rainfall and design storms**, so a gap like that fails the build.
- **NOAA's rate limit no longer loses a county.** `divisions.cag_json` waits and asks again on a 429; a county still refused fails the build instead of being skipped.
- **TWDB's report address is read from its report list** (`wateruse.twdb_report_url`). TWDB now issues new tokens, so the stored address stopped working.

## 3.6.1 (Oct 31, 2026)

- **One rule in every state for a place's own sewer plant** (`wastewater.is_own`): a plant carrying the place's name, within 10 km, comes first; otherwise the nearest plant. Michigan had put a name match first at any distance, and the national tier never did. `SewerPlant.own` says which.

## 3.6.0 (Oct 31, 2026)

Model version 1.4 stays. Estimates carry full values: a middle value that read 1.6 now reads 1.576.

- **Constants the site carried now come from the package**, through its data files: unit factors (`runoff.PARAMS["units"]`), curve numbers, `rain_median_in`, `home_customers` (Michigan's 2025 count), golf season days, withdrawal levels, and proposal sizes (`size_examples`). `national.climate.salt_events` moved here from the site's builder; `runoff.salt` takes `events`.
- **`runoff.storm_mg`**: one storm's runoff by curve number, the method waterledger.org now uses for storms.
- **`site.estimate(weather="local")`**: the model run at the place's nearest ERA5 grid cell instead of its region's stored results; `est.weather` says which. The default is unchanged and matches waterledger.org.
- **`physics.SOURCES`**: where each parameter's range comes from, by name (`physics.SOURCES["hybrid_on"]`), beside the tables; a test fails if a parameter has none.
- **`est.comparisons`**: the campus against what is already there, with what each comparison measures. First, the water system: water on an average day and on a peak day as homes (300 gallons a day, EPA WaterSense), as a percent of the connections of the largest system mapped in the place, the calculation waterledger.org makes on its water cards. `comparisons.HOUSEHOLD_GPD` is the one place for the 300.
- **The packages no longer round results.** `est.water` middle values were rounded to two significant figures for display (a Gaines hybrid peak day read 1.6 MGD; the model's value is 1.576). They are now full values, and returned is still withdrawn less consumed on the middle estimate. Distances to sewer plants and water systems, county water use and utility average load in `place.context()` are also full values. Displays round what they show. Place coordinates stay at 4 decimals.

## 3.5.0 (Oct 31, 2026)

Model version 1.4 stays; no estimate changes.

- **`waterledger build-state MI`** downloads Michigan's sources (`states/mi/fetch.py`) before it builds, skipping what is cached, so Michigan builds from an empty cache on GitHub like any other state, and its snapshot no longer waits for a site deploy. `waterledger build mi` stays, and builds from a cache.
- **EGLE's water-use file** ships in the package (`states/mi/inputs/`) with facility names removed; `python -m waterledger.states.mi.egle` reduces each year's download. `egle_use_file()` now returns this CSV, not the xlsx.
- **A place's main watershed** no longer depends on the order the service returns (`places._watersheds`).

## 3.4.0 (Oct 30, 2026)

Model version 1.4.

- **Electricity from hourly weather:** `physics.hourly_heat_power`, after Lei and Masanet (2022): the facility's power each hour, by design and weather, including how much of the campus is liquid-cooled. New outputs: `pue_avg`, `power_mw_avg`, `pue_peak_1in10` and `power_mw_peak_1in10` in `cooling.run_location` and `ensemble.run_ensemble`, `data_center__electric_power` in the BMI component, and `Estimate.electricity`.
- **Water from the same heat:** evaporation follows the heat rejected, which replaces the heat factor. `hf_econ`, `hf_chiller`, `wb_econ` and `wb_chiller` are gone from `physics.RANGES`, and new ones are in `physics.POWER`.
- **Rounding:** `scenario` middle values use one rule: withdrawn to two significant figures, consumed to the same place, returned the difference.
- `scenario.electricity` and `scenario.pue_by_design`; `states.mi.build.PUE_DESIGN` is gone.

## 3.3.0 (Oct 30, 2026)

- **`waterledger build-state MI`** runs Michigan's own build, not the national tier, so every state builds with the same command. `waterledger build mi` stays, and still builds one part at a time. No change to any number.
- **README** states model version 1.3 and snapshot format 2, and describes the assist design as dry coolers with adiabatic pre-cooling. It is now updated before every release, and a test checks the versions it states.
- **Releases:** every tag gets a GitHub release, its notes from this file.

## 3.2.1 (Oct 30, 2026)

- **State builds on a machine with no cache**: `power.utility_rtos` downloads EIA-861 when none is cached, as `utility_loads` does; in 3.2.0 `waterledger build-state` stopped at the energy stage with `FileNotFoundError`. No change to any number.

## 3.2.0 (Oct 30, 2026)

Model version 1.3: parameters checked against primary sources for publication (`docs/methods/methods-log.md`, Oct 30,
2026), and county water use. Snapshots move to format 2.

- **Utilization** (average IT draw / IT capacity) 0.60-0.90 to 0.50-0.80, cited to EPRI 2026 and IEA 2025 (LBNL 2024
  and its 2025 update for the method). Cooling-tower and hybrid water, electricity and power-plant water fall about 13%
  at the median.
- **Staff water**: gallons per person per calendar day 15-30 (no source) to 10-30 (EPA 2002 Table 3-4; Michigan septic
  design criteria; Gilroy); people per MW now cited to announced campuses; consumed share cited to USGS SIR 2007-5197
  Table 9. About 9% less staff water at 300 MW.
- **Power plants (Michigan build)**: consumption range 0.68-1.31 to 0.6-1.2 L/kWh and withdrawal range 50-61 L/kWh,
  both checked against EIA-923 2024 plant data and EGLE; the 57 L/kWh withdrawal re-cited to Michigan sources (it had
  been MISO's value in the Siddik et al. dataset); `power_supply` options gain withdrawal factors (`wd_gal_mwh`,
  `wd_lo`, `wd_hi`, Macknick et al. 2012 Table 3); nuclear weighted by 2024 generation (396 gal/MWh, was 403); wind and
  solar weighted by Michigan's generation (0.2, was 1).
- **Homes (Michigan build)**: 634.9 kWh/month (EIA-861 2025), was 618.2 (EIA Table 5A 2024).
- **Maintenance and other non-cooling water**: a campus base (0-2,000 gal/day) plus 2-20 gal/day per MW, 3-15% used
  up, bracketed by applicant projections; staff runs carry three more columns (runs of four read as no maintenance);
  `cooling.staff_q(runs, mw, part=None)` gives either part.
- **Cooling physics** traced or derived: hf_econ 1.03-1.10, wb_econ 5-12 and wb_chiller 14-22 °C, er_adj -0.10 to
  +0.05, range_f 7-15 °F, drift 0.0005-0.02%, fill 2,000-12,000 gal/MW, assist_on 27-32 °C, hybrid_on 21-28 °C. Towers
  about 16% and hybrid about 28% less water than 1.2 at the median.
- **Power-plant water for every state** (`waterledger_data`): `tables/state_power_water_2024.csv` and
  `energy.state_power_water(state)`, from 2024 plant data blended for imports, with ranges
  (`docs/methods/power_water/`); `Context.energy.power_plant_water` (`PowerPlantWater`) in every state; Michigan's mix
  reads the same table (0.94 L/kWh consumed, 58.7 withdrawn). `wind_solar(pv_share)` builds the wind-and-solar option
  from a state's own mix.
- **Fix**: utilities the territory layer lists with no control area get their balancing authority from EIA-861 Utility
  Data (`power.utility_rtos`); 475 Texas places had none (Oncor, CenterPoint, AEP Texas Central, TNMP).
  `fetch_eia861` also unpacks Utility_Data.
- Tests: golden file, lake reference and staff draws regenerated for 1.3; the West Michigan per-100 MW reference is
  refreshed from the published estimates at release.

- **`waterledger_data.wateruse`**: water use by county and category for any state, each layer with a basis block
  (source, year, reported or estimate, withdrawals or use, threshold, what each category holds, caveats):
  - `usgs_2015(state=None)`: USGS's revised 2015 county estimates (Sleckman, Ross and Cook 2026, doi:10.5066/P14Q6AVK),
    fresh plus saline, ground and surface, and public supply delivered to homes; labeled an estimate.
  - `ohio(year=None)`: ODNR Water Withdrawal Facility Registration, facility reports totaled by county and primary use
    (latest complete year, 2024; years since 2015 cached).
  - `texas(year=None, path=None)`: TWDB Water Use Survey historical estimates by county (report 7), downloaded through
    TWDB's report viewer into dated copies (`fetch_twdb`); a clear error says what to do if the viewer changes.
  - `virginia(year=2024)`: DEQ's locality totals (Annual Water Resources Report, Table 21; excluding power), read from
    the report PDF; totals only.
  - Categories are a fixed set: public_supply, domestic, commercial, industrial, irrigation, golf, livestock,
    aquaculture, mining, thermoelectric, other, total. Each source's own categories are kept in `source_values`.
  - `pypdf` becomes a dependency of `waterledger-data` (pure Python, no dependencies of its own).
- **`place.context().supply`** gains `county_water_use` (the state's own figures where Water Ledger has them, else
  USGS's) and `county_water_use_usgs` (USGS's 2015 estimates, with deliveries to homes), as `CountyWaterUse` records;
  the national tier also fills `county_use_mgd`. Michigan's `county_water_use` is EGLE's reported withdrawals (the
  figures waterledger.org/mi shows, in the shared categories); its `county_use_mgd` is unchanged.
- **Snapshot format 2:** a `wateruse.json` (format 1 of that file: `national` and `state` layers) and the downloaded
  inputs behind it under `inputs/wateruse/`, listed in the manifest's `inputs` with checksums (not downloaded by the
  package); the manifest records the water-use sources and `water_use_years`. Snapshots in format 1 read as having no
  county water use. `waterledger build-state` gains a `wateruse` stage, and the statewide checks a `county_water_use`
  coverage minimum.
- **Assist design** (`design="assist"`, not on the pages) is now dry coolers with adiabatic pre-cooling, calculated from pad effectiveness,
  wet-bulb depression, coil air rise and fan slowing: `assist_share` is replaced by `assist_eff`, `assist_on` is 20-30 °C, and
  `assist_dt_air` and `assist_bleed` are new (`physics.ADIABATIC`, their own random stream). No drift. It now overlaps hybrid. Other designs'
  draws are unchanged.
- Citations: Lei and Masanet's values cite the preprint they were read from; UPS range corrected to 90-99%; no numbers change.
- `tables/state_power_water_2024.csv`: central values and ranges now combine 2024 plant data (with a fill for non-reporting steam and combined-cycle plants) and 2022 reports and Siddik et al. on the same basis, by a lognormal update (`docs/methods/power_water/reconciliation.md`). Median change +6% consumed, +1% withdrawn; raw Siddik values leave the range.

## 3.1.0 (Oct 30, 2026)

Model version 1.2; no numbers change.

- `waterledger_data.power.state_retail_mwh(state, year=None)`: all retail electricity sold in any state in a year
  (EIA-861 Parts A, B and D, as EIA sums them for a state). `michigan_retail_mwh` now uses it and gives the same answer.
- `waterledger_data.power.residential(state, year=None)`: a state's residential customers and average monthly use per
  home, from the same EIA-861 file.
- `waterledger_data.power.latest_eia861()`: the newest EIA-861 year on disk, or the newest year EIA has posted.
- Methods briefs (`docs/methods/`): an overall method shared by every state, then what is specific to each state.

## 3.0.0 (Oct 29, 2026)

Water Ledger for any state. Model version 1.2; Michigan's numbers unchanged.

- **Breaking:** `waterledger.states.mi.build_moratoria` and the `moratoria` part of `waterledger build mi` are removed.
  Proposal and moratorium trackers are maintained with waterledger.org, not in the packages.
- **The national tier** ([design 0002](docs/design/0002-national-tier.md)): `wl.place()`, `place.context()` and
  `site.estimate()` in any state, from national datasets: Census places, EPA water systems, CWNS and ECHO sewer plants,
  USGS watersheds with EPA ATTAINS impairments, NOAA ISD weather by climate division with Atlas 14 design storms, and
  HIFLD and EIA-861 electric utilities with power-plant water per kWh by grid region. `wl.place(lat=, lon=)` returns the
  most local government at a point. Utilities gain `balancing_authority` and `power_plant_water_l_per_kwh`.
- **State snapshots** ([design 0003](docs/design/0003-data-releases.md)): each state's data is a dated, checksummed
  snapshot at data.waterledger.org, downloaded and cached on first use; offline, the newest cached snapshot is used. With
  no snapshot, `WATERLEDGER_FALLBACK` decides whether to ask, build locally or fail. `WATERLEDGER_DATA=live` and
  `WATERLEDGER_DATA_DATE` select live data or a pinned snapshot. Michigan, Ohio, Virginia and Texas are published;
  Michigan's snapshot carries its site files, so its answers are identical either way.
- **Commands:** `waterledger build-state ST` builds any state stage by stage with progress bars, resuming where it
  stopped, and runs statewide checks (layer coverage minimums; 50 random places through every step and design).
  `waterledger snapshot ST --out DIR` and `waterledger check-snapshot ST --dir DIR` write and check a snapshot.
- **`waterledger_data`:** new `census`, `supply`, `wastewater`, `receiving`, `divisions` and `energy` modules for any state;
  the watershed tracer (formerly the separate attains-trace package) as `waterledger_data.trace`, with the
  `waterledger-trace` command; geopandas, shapely, pyarrow and tqdm become dependencies; matplotlib is dropped.
- **`waterledger_models.hydrology`:** SCS curve-number runoff, Theis drawdown and Glover stream depletion.
- A cause counts as having a TMDL when any assessment unit listing it is in category 4A, on every path.
- Methods: a page per state at [waterledger.org/methods](https://waterledger.org/methods/) and a two-page brief per state
  in [docs/methods](docs/methods/).

## 2.0.0 (Oct 29, 2026)

The 2.0 API, per [design 0001](docs/design/0001-schema-and-api.md). Model version 1.2; numbers unchanged.

- **New front door** in `waterledger`: `wl.place()`, `Place`, `Context` (jurisdiction, supply, wastewater, receiving,
  climate, energy), `DataCenter`, `Site`, `site.estimate()` returning an `Estimate`, and `site.to_bmi_config()`. All are
  validated pydantic models that round-trip through JSON. Michigan is available; other states come through the national
  tier in 2.x.
- **States as folders** (`waterledger.states.<st>`), each with a builder and a provider; Michigan's builder moved to
  `states/mi/build.py`, and existing imports still work.
- **Published data:** without a local site, Michigan's published data files are downloaded and cached.
- **Models** (`waterledger-models`): one physics module; xarray ensembles with dask; lake-source ensembles; CSDMS BMI 2.0
  components checked by `bmi-tester` in CI; STAC publishing; an Open-Meteo weather loader. Optional installs:
  `[ensemble]`, `[bmi]`, `[stac]`, `[all]`.
- **Versions decoupled:** package versions follow semver; `MODEL_VERSION` tracks the numbers.

## 0.1.x and 1.2.x (Oct 29, 2026)

First releases: the models, public data ingest and Michigan builder moved out of Northline's engine.
