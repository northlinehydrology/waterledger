# Grid emissions by balancing authority (design 0029, tier 1, round 2)

The grid's share of a water user's air: what the power plants supplying its electricity emit, hour by hour, so on-site gas
is compared with a grid that carries its own emissions (Andrew, Dec 9, 2026: no free lunch either way).

- `ba_fuel_emissions.py` builds `packages/waterledger-data/src/waterledger_data/tables/ba_fuel_emissions_2023.csv`: CO2,
  NOx, SO2, CH4 and N2O per MWh by BA and EIA-930 fuel class, from eGRID2023 rev. 2 (U.S. EPA, June 2025). Coal, gas and
  oil are eGRID's own output rates for the class in the BA. EIA-930's "other" takes the residual, so the classes add back
  to eGRID's total for the BA. Where EIA-930's "other" is far larger than eGRID's biomass and other generation (FPL,
  NYIS), the excess takes the BA's combustion rate [A]. The classes that burn nothing are zero.
- `waterledger_data.grid930.emission_intensity(ba)` puts the rates on EIA-930's hourly mix, on the same hours and screen
  as the water (`grid930.intensity`). `waterledger_models.grid.fit_emissions` fits a table like the water's, average by
  month, UTC hour and temperature bin and marginal by month and bin. `GridEmissionsBmi` applies it to a user's
  electricity each step.
- `egrid_units.py` builds `packages/waterledger-data/src/waterledger_data/tables/egrid_units_2023.csv.gz` (round 3, the
  study path): every combustion unit in eGRID2023 with its unadjusted heat input, NOx, SO2 and CO2, its plant's CH4 and
  N2O by heat input [A], its prime mover, fuel, BA and location, and where each figure comes from (measured, estimated, or
  none given). 11,785 units at 3,490 plants; they add up to the plants' own totals within 0.2% (heat input +0.16%, NOx
  -0.11%, SO2 and CO2 0.00%). `waterledger_data.grid_rates` turns it into Basin Ledger's `[grid] emission_rates` for a
  study's network, generator by generator (plant, then bus, BA, region, U.S.).
- `compare_egrid.py` writes `compare_egrid_2023.csv`: each BA's 2023 hourly result against eGRID's own BA rate.

## How close it comes

The rates add back to eGRID's totals by construction, so a gap between the hourly result and eGRID is the mix: EIA-930
and eGRID class or bound the BA's generation differently. In 2023, over 53 BAs:

- **CO2:** median gap 4.5%; BAs with 85% of the generation within 10%.
- **NOx:** median gap 5.0%; BAs with 82% of the generation within 10%.

| BA | CO2 | NOx | Why |
|---|---|---|---|
| ERCO, PJM, MISO, TVA, ISNE, SWPP | within 5% | within 7% | the mixes agree |
| DUK | +17% | +53% | EIA-930 has 19% coal against eGRID's 8% |
| BPAT | -57% | -65% | EIA-930 has less gas and coal than eGRID (8% gas against 13%, no coal against 4%) |
| CISO | +13% | +12% | EIA-930 has 48% gas against eGRID's 41% |
| PACW | -100% | -42% | EIA-930 reports no gas against eGRID's 35%: the BA is bounded differently |

The water side has the same issue (`tests/test_grid_intensity.py` leaves out PSCO and BPAT). A study in a BA with a large
gap states it, and uses the hourly result or eGRID's annual rate by the question it asks.

## Limits

- **Rates are annual (eGRID2023):** the hourly variation comes from the mix alone. A unit's own hour-to-hour NOx (start-ups,
  low load) is not in it.
- **Imports are not counted:** the BA's own plants only, as for the water.
- **The marginal is statistical:** the slope of the BA's emissions on its generation (Siler-Evans et al. 2012), not a
  dispatch. In studies, pypsa-bmi's dispatch plant by plant replaces it (design 0029, decision 2; Basin Ledger's grid slot).
- **eGRID2023 against 2024 water:** a year apart [A].
