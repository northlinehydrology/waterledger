# waterledger-models

The models behind [Water Ledger](https://waterledger.org): the water large new users take, use up and send back,
starting with data centers and battery cell plants, and the power that serves them.

```bash
pip install waterledger-models          # numpy and numba
pip install "waterledger-models[all]"   # with xarray ensembles, BMI components and STAC publishing
```

- `datacenter.physics`: the cooling equations and parameter ranges, vectorized (Rutberg evaporative ratio as in USGS
  SIR 2013-5188, DOE FEMP water balance, Stull wet bulb), for each cooling plant inside the building (`PLANTS`: a shared
  facility loop, the default; a separate warm liquid loop; conventional chilled water; design 0007).
- `datacenter.kernel`: the Monte Carlo's hourly heat balance and water compiled with Numba, one pass per hour; it
  agrees with `physics` to the last bit or two and is tested against it for every design and plant.
- `datacenter.cooling`: the per-run Monte Carlo over decades of hourly weather for towers, hybrid, and dry coolers or
  air-cooled chillers with or without evaporative pads (each with a closed loop inside the building), for one plant (`run_location`) or each (`run_plants`); staff water at the campus's size.
- `battery`: battery cell plants (design 0009): `physics`, the plant's heat, electricity, fuel and water hour by hour per
  GWh/yr of cells for NMC or LFP cells, with returns to the sewer, the source or (with a permit of its own) a stream; `plant.run_location`, the Monte Carlo at
  one location, with the data centers' designs, full-capacity peak and water at the power plants; `bmi.BatteryCellBmi` (`[bmi]`).
- `gas`: new gas plants (design 0014): `physics`, output, fuel, heat and water hour by hour for the demand served, by
  technology (combined cycle, simple-cycle turbine, engine, solid oxide fuel cell, design 0019) and cooling design, where the wastewater goes;
  `plant.run_location`, the Monte Carlo on the shared runner; `bmi.GasPlantBmi` (`[bmi]`), which also reports what the stacks emit.
- `diesel`: a campus's emergency generators and diesel fire pumps (design 0029, round 5): `physics`, fuel and emissions per
  brake kWh at the federal standards (40 CFR 60 Subpart IIII, Tier 2 above 560 kW) or a permit's own; `bmi.EmergencyDieselBmi`
  (`[bmi]`), run for the MW a coupler's schedule asks, its carbon and energy closed every step.
- `air`: air emissions from water users (design 0029, tier 1): factors by technology and control (AP-42; a new engine's NOx at NSPS
  JJJJ), CO2 as the fuel's carbon left over so carbon closes every hour, and `standard()`, the federal standard a new unit faces (NSPS
  KKKKa, JJJJ), as context beside the number, never applied to it. `gas.upstream`: the methane lost and water used per MMBtu of gas
  delivered, by supply basin, low, central and high (MethaneAIR 2023, Alvarez et al. 2018, Raimi 2020); `by_generator` applies it
  to Basin Ledger's grid generators.
- `supply`: power supply scenarios (design 0014): `pv` (PVWatts, tested against pvlib) and `wind` (the IEA 3.4 MW reference
  curve) from ERA5 radiation and 100 m wind; on a study's own forcing (design 0018), `pv.hourly_from_ghi` from global horizontal
  radiation alone (`pv.decompose`, `pv.RANGES_AORC`) and `wind.hourly_from_10m` with a month-by-hour shear table, and `scenario.ForcingWeather` to run scenarios on it; `scenario`, resources and a residual rule as the shared runner's `extra=`, with
  sizing; `land`, solar and wind projects' land, runoff and construction water; `phases`, a plan in dated phases (design 0030,
  part D): an ordered list of (start date, scenario), the campus's build-out as load multipliers in Basin Ledger's phased-user format,
  segments that tile a horizon of 20 years [A], and `bridge()`, on-site gas until the grid connection with the plant then removed, on
  standby or kept firm.
- `heat_rejection`: cooling towers, hybrid and dry coolers, assist's adiabatic pads, the loops' chillers, pumps and fans, their equipment ranges,
  psychrometrics and Latin hypercube sampling, shared by every water user; each user keeps its own operating settings
  (`OPERATING`: cycles of concentration, the operator's switch setting and the switch margin above the loop's limit).
- `once_through`: once-through cooling from a Great Lake, shared by every water user: withdrawal from the heat and the rise,
  forced evaporation (Diehl et al. 2013), the lake's ranges and NOAA GLERL temperatures.
- `runs`: the Monte Carlo at one location for any water user type (design 0010): the draws, the standard loads, daily statistics,
  water at the power plants and the result names; a type supplies its designs, draws and each draw's hours. `extra=` sees every draw's
  hourly electricity.
- `daily`: daily totals and their statistics (average, 1-in-10-year peak day, months, worst year), shared by every water user.
- `grid`: water at the power plants supplying any user's hourly electricity, at grid level (design 0008): a balancing
  authority's table by month, UTC hour and the user's temperature, average and marginal, with `GridWaterBmi` (`[bmi]`);
  `RunWater`, the plant water in any user's Monte Carlo, which the data center and battery runs both call. The same for the
  plants' air (design 0029): `fit_emissions`, an `EmissionTable` of CO2, NOx, SO2, CH4 and N2O per MWh from EIA-930's mix and
  eGRID's rates, `emission_lookup`, `GridEmissionsBmi`, and `RunAir`, the plants' air in any user's Monte Carlo (`air=` on
  `runs.run_location`, the data center and battery runs; round 6): metric tons a year and kg on the 1-in-10-year peak day. And the
  gas burned there (design 0014, decision 11 as revised Dec 28, 2026): `fit_fuel`, a `FuelTable` of MMBtu per MWh, `fuel_lookup`,
  `GridGasSupplyBmi` and `RunFuel` (`fuel=`), with `gas.upstream.supply_water` for the water used to produce it.
- `datacenter.lake`: lake-source (once-through) cooling for a campus, on `once_through`.
- `datacenter.ensemble`: vectorized ensembles as xarray, dask across locations (`[ensemble]`).
- `datacenter.bmi`: `CoolingWaterBmi` and `LakeCoolingBmi`, CSDMS BMI 2.0 with CSDMS Standard Names (`[bmi]`), on the public
  `ScalarPointBmi` base for components built on them.
  `CoolingWaterBmi` takes a withdrawal limit, dry mode and intake concentrations, and reports heat not removed, the return's
  temperature and the dissolved mass in it (design 0006); with no limit its outputs are unchanged.
- `ponds`: a cooling pond that keeps its volume, temperature and dissolved mass between steps, `ponds.bmi.CoolingPondBmi`
  (`[bmi]`, design 0024), a tailings pond with the mill's water around it, `ponds.bmi.TailingsPondBmi` (design 0025), and a
  wastewater stabilization lagoon, `ponds.bmi.WastewaterLagoonBmi` (design 0027).
- `thermal`: a thermal power plant as a water user (design 0026): steam, combined cycle, turbine and engine plants on once-through,
  tower, pond or dry cooling, their generation set from outside. Each step closes an energy and a water balance, tied by latent and
  sensible heat; the weather sets a tower's split, warm water costs efficiency, and water limits power (curtailment apart from
  derating). `thermal.bmi.ThermalPlantBmi` (`[bmi]`).
- `users`: the existing water users a basin study carries, daily (design 0028). `frame`, the shared names, the three modes (`replay`
  a record, `constrained` to its totals, `free`), returns by destination (sewer, stream, ground, land), provenance on every output and
  the balances; `outdoor` (FAO-56 Penman-Monteith reference ET, the lawn term, a turf root-zone bucket), `residential` (a home's
  water: indoor per person plus the summer extra, septic nitrogen and softener chloride) and `wells` (each well's column, short or
  dry, against EPA's standards), numpy only. Components (`[bmi]`): `declared.DeclaredUserBmi`, a user known by a rate, a permit
  or a record; `supply_system.SupplySystemBmi`, a town's demand by class, losses and returns, with a campus inside its record; and
  `homes.HomeWellsBmi`, a group of homes on their own wells and septic, each well an array entry.
- `state`: every BMI component's `get_state()`/`set_state(text)`, exact JSON with a fingerprint of the settings (design 0024).
- `datacenter.stac`: ensemble results as zarr with a STAC catalog (`[stac]`).
- `hydrology`: screening hydrology: SCS curve-number runoff, Theis drawdown and Glover stream depletion (on arrays).
- `runoff`: runoff, sediment, nutrients, road salt and fuel from a developed site.
- `quantile_mapping`: an ERA5 cell's hourly temperature and dew point corrected toward the stations within 100 km: shore
  stations for cells under 90% land, land stations for the rest (design 0005; land cells from model 1.9); temperature and dew
  point are each mapped on their own quantiles (from model 1.10), and the dew point never passes the temperature.
- `weather`: hourly weather from the Open-Meteo archive, its best match (ERA5, ERA5-Land and, from 2017, IFS HRES); humidity
  conversions (Bolton 1980) and a record's design dry-bulb.

`MODEL_VERSION` is Water Ledger's model version (1.18), which changes when the numbers do; the package version (semver)
changes with the code. They are independent. One model version covers every water user type; `MODELS` says which types a
version changes and which model's snapshots it reads (`snapshot_model()`): model 1.12 adds battery cell plants and reads 1.11's.
