# 0029: Air from water users: emissions on every user, deposition into the basin, no dispersion yet

Status: **proposed Dec 8, 2026, for Andrew's review; no code.** It picks up what 0008 (decision 3) and 0014 left open: "an air
quality model coupled through BMI may come later". Every number cites a source or is marked [A]; [S] is a secondary source
not yet checked against the primary record.

## Why now

- **On-site gas at gigawatt scale is being approved.** Texas cleared a 2.6 GW on-site gas plant, about 620 engines from
  VoltaGrid, for OpenAI's Stargate Frontier campus in Shackelford County (Cleanview, Dec 2026 [S]; to check against the TCEQ
  permit record). In the same weeks SpaceX filed with TCEQ for about 4.3 GW of solid oxide fuel cells at Starbase (Bloomberg,
  filed Nov 13, as reported [S]). That is a filing, not an approval.
- **The water comparison is lopsided without air.** Design 0014 compares on-site gas with the grid, and a dry engine plant
  looks like a water win. Andrew (Dec 4): that kind of option looks good "until gas production, air and the rest are
  counted". The Dec 4 decision lifted "no air emissions for now" wherever air changes a comparison.
- **Where the local air actually comes from.** Andrew (Dec 8): fuel cells are a dead end for us for now, because the
  externality they drive is mainly local air. One correction to that reasoning: a solid oxide plant burns nothing, and its
  NOx is very small (vendor datasheet, under 0.01 lb/MWh [S, to verify]). What fuel cells move is CO2 and the gas supply
  chain. Local air comes from **engines, turbines and backup diesel**, and that is what the Stargate Frontier approval is.
  I agree fuel cells need no more work: 0019 stays as built.

## What the packages already have

| Needed for air | Already there |
|---|---|
| Fuel burned, hour by hour, by technology | `GasPlantBmi`: `water_user__fuel_power` (MW HHV); technologies `cc`, `ct`, `engine`, `fuel_cell` (0014, 0019) |
| Grid plants by fuel, hour by hour | the grid component's EIA-930 mix by balancing authority (0008 part 1) |
| Existing thermal plants as users | `ThermalPlantBmi` (0026): steam, combined cycle, turbine, engine |
| Backup generator hours | 0008 part 4: testing, outages, hot-day assist |
| Drift and its dissolved solids | the cooling models' `drift` volume and the dissolved-mass split (0006): circulating concentration = intake × cycles |

So tier 1 below needs factors and outputs, not new physics.

## Proposal: three tiers, two built

### Tier 1: emissions on every user (package, `waterledger-models`)

One module, `waterledger_models.air`, holds the factor tables with their sources. Each existing component gains outputs; there is
no new component. The outputs follow 0006's pattern:

`water_user__<species>_emission_mass_flux`, kg s-1, for `co2`, `nox`, `co`, `voc`, `pm` (filterable plus condensable), `so2`,
and `formaldehyde` for engines. That last one is the hazardous air pollutant engine permits turn on.

| Source | How | Sources |
|---|---|---|
| CO2, any gas burner | fuel (HHV) × 53.06 kg/MMBtu, from the fuel's carbon. Exact, not a factor | 40 CFR 98 Table C-1 |
| Gas turbines | factor by control (`dln`, `water injection`, `scr`) | AP-42 §3.1; NSPS KKKK limits as the ceiling |
| Gas engines | factor by type (2-stroke lean, 4-stroke lean, 4-stroke rich) and control (`none`, `scr`, `oxcat`, `nscr`) | AP-42 §3.2; NSPS JJJJ limits as the ceiling |
| Backup diesel | factor by EPA tier, on 0008's run hours | AP-42 §3.4; NSPS IIII |
| Fuel cells | the vendor's datasheet figures, labeled vendor | 0019's datasheet |
| Grid share | each hour: the user's electricity × the BA's mix × emission rates by fuel [A] | EIA-930 (mix); eGRID (rates by fuel and BA) |
| Cooling tower drift PM | drift volume × circulating dissolved solids; PM10 and PM2.5 shares from a droplet size range [A] | AP-42 §13.4 (counts all drift solids as PM10, an upper bound); Reisman and Frisbie (2002) |

- **Balances (held by tests):** the carbon in the fuel equals the carbon in CO2 + CO + VOC
  every hour. Drift PM never exceeds the dissolved mass the drift carries, so 0006's split still closes.
- **Settings, not samples, for control:** the control technology comes from the permit or proposal when known, and is stated
  [A] when not. Factors within a control class are sampled between AP-42's value and the NSPS limit [A].
- **Context lines, never verdicts:** a user's tons a year sit beside the Title V major-source line (100 tpy, 40 CFR 70.2) and
  PSD's (250 tpy, 100 for listed categories). Those lines are lower in ozone nonattainment areas (as low as 25 tpy NOx in a
  severe area) [to verify the current Texas classifications]. They are context, not compliance findings.
- **Which version changes:** new outputs only. No water number moves, so this is a package release, not a model version step.

Scale, for a sense of it only (all [A]): 2.6 GW of engines at a 70% capacity factor is about 16 TWh a year. With SCR at
about 0.1 lb NOx/MWh, that's about 800 short tons of NOx a year. At JJJJ's 1.0 g/hp-hr without SCR (about 3 lb/MWh), it's
about 24,000. At about 8,500 Btu/kWh, CO2 is about 7 Mt a year. A fuel cell plant of the same size would emit under 80 tons
of NOx and about 5.5 Mt of CO2.

### Tier 2: deposition into the basin (Basin Ledger), the link that comes back to water

This is the part in Andrew's field, and the only path by which air comes back into the water models. NOx becomes nitrate
deposition, and SWAT+ already takes atmospheric nitrogen as an input (wet and dry NO3 and NH4). Ammonia slip from SCR adds NH3
[A]. Drift solids land within a few hundred metres of the towers [A].

1. **Bound it first, in every study that has an on-site gas scenario:** compare the campus's NOx-N a year to the basin's
   present total N deposition, from NADP's TDep grids, which are public and national. If the campus is a few percent or less
   of what already lands on the basin, the study says so and stops.
2. **Only if the bound says it matters:** an `air:` link in Basin Ledger, like the `heat:` ledger. It sums the users' NOx-N and
   NH3-N each day, and a near-field deposition fraction [A, a range] adds them to SWAT+'s atmospheric inputs in the run's copy.
   This needs swatplus-bmi to take deposition as a settable input [to check: not confirmed that
   it can today]. Every link conserves: what is not deposited in the basin is
   reported as exported, not dropped.

### Tier 3: dispersion: not proposed

AERMOD is EPA's preferred model for this (40 CFR 51 Appendix W). It could be wrapped as a BMI component, but it would buy
little:
- concentrations don't feed back into the water, so the coupling would be one-way;
- regulatory dispersion is outside Andrew's field, and a wrong contour would hurt the water numbers
  (`northline/docs/design/what-reaches-you.md`, "Air is permit facts only");
- TCEQ's new source review already requires the applicant's own dispersion modeling, which is public in the permit file.

If a study needs concentrations: run AERMOD one-way on tier 1's hourly emissions with an air quality collaborator, or read the
permit's modeling. Regional ozone (CAMx, TCEQ's SIP model) is out of scope.

## What it's for

- **0014 comparisons:** on-site engines, turbines and fuel cells against the grid, each with water, fuel, CO2 and NOx, so the
  costs show where they move.
- **The Little River study (Texas):** an on-site gas scenario for a Central Texas campus is now realistic, not hypothetical.
- **Water Ledger:** tons beside the major-source lines, as context, if Andrew agrees (decision 5). Never a health claim.

## Decisions for Andrew

1. **Tier 1 as proposed:** the species list, AP-42 factors with the NSPS limits as ceilings, and control as a setting.
2. **Grid emissions:** CO2 and NOx from the hourly mix × eGRID rates by fuel [A], or CO2 only.
3. **Tier 2:** bound with TDep first, and build the deposition link only if the bound says it matters.
4. **Tier 3:** no dispersion modeling; AERMOD one-way, with a collaborator, only if a study needs it.
5. **Public pages:** emission tons beside the major-source lines, as context (also open in
   `northline/docs/design/water-ledger-tradeoffs.md`, item 5).
6. **Fuel cells:** no more work past 0019; their row in tier 1 is the datasheet's.

## Sources

- U.S. EPA. AP-42, Fifth Edition: §3.1 Stationary Gas Turbines (2000); §3.2 Natural Gas-fired Reciprocating Engines (2000);
  §3.4 Large Stationary Diesel Engines (1996); §13.4 Wet Cooling Towers (1995).
- 40 CFR 60 Subparts IIII, JJJJ, KKKK; 40 CFR 70.2; 40 CFR 52.21; 40 CFR 98 Table C-1; 40 CFR 51 Appendix W.
- U.S. EPA. eGRID (Emissions & Generation Resource Integrated Database). U.S. EIA. Form EIA-930.
- NADP. Total Deposition (TDep) grids.
- Reisman, J., and Frisbie, G. (2002). Calculating realistic PM10 emissions from cooling towers. Environmental Progress 21(2).
- Cleanview (Dec 2026). Texas clears the way for OpenAI's 2.6 GW on-site gas power plant.
  https://newsletter.cleanview.co/p/texas-clears-the-way-for-openais [S]
- Bloom Energy. Energy Server 6.5 datasheet (Feb 2026), as cited in 0019.
