# Power-plant water per kWh, by state (2024)

Builds `packages/waterledger-data/src/waterledger_data/tables/state_power_water_2024.csv`, the water consumed and
withdrawn at power plants per kWh of electricity used in each state, from plant-reported data. Method and decisions:
[../methods-log.md](../methods-log.md) (Oct 30, 2026, model 1.3).

Inputs, in a work folder (`$WL_POWER_WORK`, default `./work`, not committed):

| File | Source |
|---|---|
| `eia_cooling_detail_2024.xlsx` (or `$WL_EIA_COOLING_DETAIL`) | EIA, Thermoelectric cooling water data, 2024 detail file (EIA-923 Schedule 8D with EIA-860 cooling types): https://www.eia.gov/electricity/data/water/ |
| `dl/api/state_gen_2024.json`, `facility_gen_2024.json`, `generators_2024_12.json` | EIA API v2 (`fetch_eia.py`; public data, DEMO_KEY) |
| `dl/eia860/x/2___Plant_Y2024.xlsx` | EIA-860 2024, plant file (balancing authority of each plant): https://www.eia.gov/electricity/data/eia860/ |
| `dl/sep/sep_<ST>.xlsx` | EIA State Electricity Profiles, Table 10, supply and disposition: https://www.eia.gov/electricity/state/xls/SEP%20Tables%20for%20<ST>.xlsx |
| `dl/f923/EIA923_Schedules_2_3_4_5_M_12_2024_Final.xlsx` | EIA-923 2024, Page 1, monthly net generation by plant and fuel with each plant's balancing authority: https://www.eia.gov/electricity/data/eia923/ (`f923_2024.zip`) |

Order: `fetch_eia.py`, `states.py` (state totals, plant flags, the adjusted case filled by `states.factor`, bottom-up), `pond_basis.py` and
`states.py` again (pond plants on one basis, below), `ba_compare.py`
(the same by balancing authority), `imports.py` (net imports, blend with the main balancing authority, ranges).
`combine.py` writes the package's state table, and `fuels.py` the coal and nuclear table (`tables/state_fuel_water_2024.csv`).
`verify_table.py` checks `grid_water_2022.csv` against the Siddik et al. dataset. `ba_fuels.py`, after `states.py`,
writes `tables/ba_fuel_water_2024.csv`: the same plant water by balancing authority, EIA-930 fuel class and month, for
the hourly grid water of design 0008. It reads the EIA-930 cache (`waterledger_data.grid930.build()`) for the classes each
BA reports and their regions. From model 1.17, a concentrating solar plant's water is in solar. A class EIA-930 reports
in a BA, with no EIA-923 generation there, takes the plants that can be named (`ATTRIBUTED`), then the BA's EIA-930
region, then the U.S. [A]. Column `basis` says which (`plant`, `region`, `us`), and `basis_from` gives the plant ids or the
region. Generation EIA-930 counts in two BAs (`grid930.DOUBLE_COUNTED`: Palo Verde in AZPS until Dec 4, 2019, St. Lucie's
shares in FMPP, Colstrip's share in PSEI) is out of the copy's hours, so it has no row there.

Rules, the same for every state:
- A fresh-water plant that draws from and returns to a built reservoir is pond class, whatever its EIA code, unless it sits on a river main stem the plant is small against.
  `cooling_water_bodies.csv` is the review, with each plant's reason and evidence; rows outside Michigan, Ohio, Virginia and Texas rest on EIA-860's fields.
- Saline withdrawal is EIA's Saline and Brackish water types; the table splits withdrawn into fresh and saline, adding back to it.
- Plant water is summed over unique (plant, cooling system, month) rows; cooled generation over unique (plant,
  generator, month), falling back to the plant's 2024 net generation.
- A plant is flagged when its reported consumption exceeds its withdrawal or 1,500 gal/MWh, when a once-through or
  pond plant reports zero consumption, or when a tower or pond plant reports more than 25,000 gal/MWh withdrawn
  (circulation through a cooling reservoir reported as withdrawal). From Dec 4, 2026 (design 0026) a coal, gas steam,
  nuclear or combined cycle plant on towers or once-through is also flagged (`cons>heat`) when it reports more consumption
  than all of its condenser heat could evaporate at its own 2024 operating heat rate (`thermal.physics.heat_limit`); ponds
  aren't checked, since their consumption counts natural evaporation. Flagged values are replaced by the factor for the
  plant's technology and cooling (`states.factor`): the thermal plant's energy balance at its design point on the fleet's
  2024 operating heat rate for towers, once-through and dry cooling, and Macknick et al. (2012) medians (Table 2
  consumption, Table 3 withdrawal) for ponds, biomass and solar thermal, which the balance doesn't give. Until Dec 4 every
  factor was Macknick's. Macknick is kept as a reference check on the balance, never fitted to
  (`docs/methods/heat_ledger/reference_check.py`).
- From Dec 28, 2026 a pond plant's consumption is its forced evaporation plus its reservoir's natural evaporation over the area its
  heat needs (design 0024's "count all", up to 2.84 acres per MW of average load [A]). `pond_basis.py` runs each reservoir's 2024 on the
  cooling pond balance (`waterledger_models.ponds`, ERA5 weather at the plant), reads each report as forced-only or total, and writes
  `pond_basis_2024.csv`: area, heat, forced and natural evaporation, basis and adjusted consumption for every pond plant. `states.py`
  takes its consumption; the 1,500 gal/MWh and zero-consumption flags don't apply to those plants, and one whose consumption moves is
  flagged `pond basis: <basis>`. Method and checks: [../methods-log.md](../methods-log.md) (Dec 28, 2026). Inputs beyond the above:
  EIA-860 2024's plant, generator and 6_2 Cooling files in `dl/eia860/x/`, and ERA5 2024 for each plant's cell, fetched into
  `era5_pond_2024/` on first use.
- From Dec 29, 2026 (Andrew) natural evaporation is counted only where the reservoir was built to cool the plant:
  `pond_reservoirs.csv` gives each pond plant's water body, who built it and for what, its source, and `built_for_cooling`, with
  [A] on the judgement calls. A plant on a city, water district, Corps, hydro or natural lake is charged its forced evaporation
  only. Every table keeps the natural part apart, and the parts add back to the total: `pond_basis_2024.csv`
  (`adjusted_forced_mg`, `adjusted_natural_mg`), states.py's plants (`cons_natural_adj`, and `wd_natural_adj`, the part of the
  withdrawal floor it lifts), the state table (`consumed_forced_l_per_kwh`, `consumed_natural_l_per_kwh`), the balancing-authority
  table (`consumed_forced_gal_mwh`, `consumed_natural_gal_mwh`, `withdrawn_forced_gal_mwh`, `withdrawn_natural_gal_mwh`) and the fuel
  table (`reported_consumed_natural_gal_mwh`). The grid's marginal water uses the forced factors, since a reservoir's natural evaporation
  doesn't change with the plant's output.
- A `review` row in `cooling_water_bodies.csv` is a plant flagged for a water body review and not applied: Martin (FL),
  which reports a cooling pond beside its tower.
- A plant's withdrawal is at least its consumption [A]. A few plants report water consumed with none withdrawn (2024:
  Stanton, FL; Kings Mountain, NC; Ingleside Cogeneration, TX), most likely reclaimed or utility water that EIA's
  withdrawal leaves out; they are flagged, and their withdrawal is set to their consumption.
- State intensity = plant totals / the state's 2024 net generation, all sources (EIA).
- Central value = (1 - s) x state + s x main balancing authority (plant-based, same method), s = net interstate imports
  / in-state consumption (EIA Table 10; 0 for net exporters).
- Range = min and max over: state as reported (only where no plant is flagged), state adjusted, bottom-up (the factors),
  the blend, and the Siddik et al. (2024) balancing-authority value for 2022 (excluding hydropower).

`flagged_plants_2024.csv` lists every flagged plant with its reported and adjusted values.

## Reconciliation with Siddik et al. (proposal)

`reconcile.py` rebuilds Siddik et al.'s 2022 values from EIA data and splits the gap to ours into steps (`recon_ba_2022_2024.csv`).
`combine.py` then writes `state_power_water_combined_2024.csv`, the 2024 plant data updated with 2022 evidence on the same basis. Write-up:
[reconciliation.md](reconciliation.md). Extra inputs in the work folder: `dl2022/`, `dl2023/` and `dl2024/` (cooling detail, EIA-923 under `x923/`,
and EIA-930 six-month files for 2022 and 2024).
