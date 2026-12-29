# 0029: Air from water users: emissions on every user, dispersion stepped with aermod-bmi, deposition into the basin

Status: **proposed Dec 8, 2026, for Andrew's review; amended the same day with his two points (stepped in the run; tier 1b, air limits as operating limits); amended Dec 9 for aermod-bmi 0.1.0 (tier 3 now proposed: AERMOD stepped hour by hour, concentrations as a control signal, deposition into the basin, and how the air balance closes); no code in this repo.** It picks up what 0008 (decision 3) and 0014 left open: "an air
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
| Gas turbines | factor by control (`dln`, `water injection`, `scr`) | AP-42 §3.1; NSPS KKKKa limits as context |
| Gas engines | factor by type (2-stroke lean, 4-stroke lean, 4-stroke rich) and control (`none`, `scr`, `oxcat`, `nscr`) | AP-42 §3.2; NSPS JJJJ (engine-out NOx as the build spec) |
| Backup diesel | factor by EPA tier, on 0008's run hours | AP-42 §3.4; NSPS IIII |
| Fuel cells | the vendor's datasheet figures, labeled vendor | 0019's datasheet |
| Grid share | each hour: the user's electricity × the BA's mix × emission rates by fuel [A] | EIA-930 (mix); eGRID (rates by fuel and BA) |
| Cooling tower drift PM | drift volume × circulating dissolved solids; PM10 and PM2.5 shares from a droplet size range [A] | AP-42 §13.4 (counts all drift solids as PM10, an upper bound); Reisman and Frisbie (2002) |

- **Balances (held by tests):** the carbon in the fuel equals the carbon in CO2 + CO + VOC
  every hour. Drift PM never exceeds the dissolved mass the drift carries, so 0006's split still closes.
- **Settings, not samples, for control:** the control technology comes from the permit or proposal when known, and is stated
  [A] when not. Factors are set by control class, each with its source, and overridable (the Nov 9 rule: set, not sampled).
- **Context lines, never verdicts:** a user's tons a year sit beside the Title V major-source line (100 tpy, 40 CFR 70.2) and
  PSD's (250 tpy, 100 for listed categories). Those lines are lower in ozone nonattainment areas (as low as 25 tpy NOx in a
  severe area) [to verify the current Texas classifications]. They are context, not compliance findings.
- **Which version changes:** with no air limit set (tier 1b), these are new outputs only and no water number moves, so this is a
  package release, not a model version step. This is 0006's rule: with no limit set, nothing changes.
- **Stepped in the run, not computed afterward** (Andrew, Dec 8). Emissions are an output, but their inputs come out of the
  coupled feedback. On a hot, still day, a water limit cuts the towers, chillers draw more electricity, and engines or the
  grid's peakers run harder, so the NOx lands on the days that make ozone. A component stepped in the run sees those hours as
  the run makes them. Computing it afterward gives the same answer only if every input was stored at every step.

Scale, for a sense of it only (all [A]): 2.6 GW of engines at a 70% capacity factor is about 16 TWh a year. With SCR at
about 0.1 lb NOx/MWh, that's about 800 short tons of NOx a year. At JJJJ's 1.0 g/hp-hr without SCR (about 3 lb/MWh), it's
about 24,000. At about 8,500 Btu/kWh, CO2 is about 7 Mt a year. A fuel cell plant of the same size would emit under 80 tons
of NOx and about 5.5 Mt of CO2.

### Tier 1b: air limits as operating limits, the feedback that runs through operations

Andrew (Dec 8): the link back need not be physical. An estimate of the pollution can change how the plant runs, and that is
the feedback loop. Design 0006 already works this way for water: a limit changes operation, and what the limit costs is
reported (heat not removed). Air permits set limits of the same kind, and several of them land on water:

| Limit | What it changes | Where it lands |
|---|---|---|
| Annual or rolling 12-month tons (NOx, CO, formaldehyde) on on-site generation | engines throttle back as the running total nears the cap | more grid draw (power plant water) or load shed |
| Hourly lb/hr | caps output in the hours it is wanted most | the same, on peak hours |
| Emergency engine hours (NSPS IIII and JJJJ, NESHAP ZZZZ: 100 hours a year for maintenance and testing, to verify) and testing restrictions on ozone action days | when generators can run, and how many hot-day assist hours (0008 part 4) are allowed | grid draw on hot days |
| NOx control by water injection (0014's water-to-fuel ratio) | NOx traded for water, by choice | campus withdrawal and demineralization reject |
| A cap on dissolved solids in circulating tower water, to limit drift PM | caps cycles of concentration | more blowdown and withdrawal, lower blowdown concentration (0006) |

- **State, honestly kept.** A rolling 12-month total is state: it is carried from step to step and through a restart, unlike
  0019's fuel cell age (a setting). It goes through `get_state`/`set_state` (0024).
- **The operator's rule is a setting [A]:** throttle on-site output evenly as the cap nears, or run until the cap and stop.
  The two give different summers, and the permit doesn't say which.
- **With no limit set, nothing changes.**

### Tier 2: deposition into the basin (Basin Ledger), the physical link back to water

This is the part in Andrew's field, and the physical path by which air comes back into the water models. NOx becomes nitrate
deposition, and SWAT+ already takes atmospheric nitrogen as an input (wet and dry NO3 and NH4). Ammonia slip from SCR adds NH3
[A]. Drift solids land within a few hundred metres of the towers [A].

1. **Bound it first, in every study that has an on-site gas scenario:** compare the campus's NOx-N a year to the basin's
   present total N deposition, from NADP's TDep grids, which are public and national. If the campus is a few percent or less
   of what already lands on the basin, the study says so and stops.
2. **Only if the bound says it matters:** an `air:` link in Basin Ledger, like the `heat:` ledger. It takes the users' NOx-N
   and NH3-N each day and adds what lands in the basin to SWAT+'s atmospheric inputs in the run's copy. What lands comes
   from tier 3's deposition where AERMOD is run, or from a near-field deposition fraction [A, a range] where it is not.
   This needs swatplus-bmi to take deposition as a settable input. Checked Dec 9: it can't today. Its settable weather is
   the six daily variables (precipitation, maximum and minimum temperature, radiation, humidity, wind); SWAT+ reads
   atmospheric deposition from `atmo.cli`, and the exchange would need a setter for it. Every link conserves: what is not
   deposited in the basin is reported as exported, not dropped.

### Tier 3: dispersion, stepped in the run with aermod-bmi (proposed Dec 9)

On Dec 8 this tier was not proposed, for three reasons: concentrations don't feed back, dispersion is outside Andrew's field,
and the applicant's permit modeling is public. Two things changed:

- **Concentrations are a control signal** (Andrew, Dec 8). Operating choices at the campus (engines or the grid or batteries,
  cooling mode, load shifting, when generators are tested) can be made on modeled and ambient air, hour by hour. That is
  feedback through operations, as in tier 1b, and it needs hourly concentrations at receptors, which only dispersion gives.
- **The tool exists.** aermod-bmi 0.1.0 (github.com/northlinehydrology/aermod-bmi, Dec 9) runs EPA's AERMOD 26135 one hour
  at a time through BMI: each source's emission rate and each stack's exit temperature and velocity in, the hour's
  concentration and dry and wet deposition at every receptor out. Stepped through it, AERMOD writes output identical to
  stock AERMOD's on all 46 of EPA's test cases that can be stepped. A paused run can be branched, so the hours before a
  decision run once and each scenario goes on from there. Branching needs Linux or macOS.

The third reason still holds for what is published: concentrations used inside a run are fine; concentrations, contours
and anything that reads as a health or compliance finding stay off public pages (`northline/docs/design/what-reaches-you.md`).
The applicant's permit modeling becomes the check on our setup, not a replacement for it.

**How it couples.** One `AermodBmi` per study area, stepped hourly in Basin Ledger's run:

| From | To | Variable |
|---|---|---|
| tier 1 emissions (`water_user__nox_emission_mass_flux` etc., kg s-1) | AERMOD sources | `source_pollutant__emission_rate` (g s-1), each hour |
| the engine or turbine's load | stacks | `source_exit_flue-gas__temperature`, `source_exit_flue-gas_flow__speed`: plume rise follows load |
| AERMOD receptors at the fence line and in town | operating rules (tier 1b) | `atmosphere_air_pollutant__mass_concentration:<group>`, the hour's value |
| AERMOD receptors on a grid over the basin | the `air:` link (tier 2) | `land_surface_pollutant__one-hour_time_integral_of_dry_deposition_mass_flux:<group>`, `..._wet_...`, by HRU, summed to the day |

AERMOD steps by the hour and SWAT+ by the day, so the `air:` link sums 24 hours of deposition before it hands a day to
SWAT+. The control signal runs one hour behind: a rule that reads hour h's NO2 sets hour h+1's dispatch, as an operator
reading a monitor would. Basin Ledger steps by the day, but its grid slot (0.33.0, round P3) already works in hours inside the day: the
demand users' hourly electricity goes to pypsa-bmi's 24-hour window, and the plants step their day on the hourly
dispatch. AERMOD would take its 24 hours inside the same day, after the dispatch, from the plants' hourly fuel and
emissions; a rule on its concentrations would act on the next day's window, not the next hour, unless the slot moves
to hourly windows [to decide].

**What AERMOD does not do, and what stands in:**

- **No chemistry from NOx to nitric acid or nitrate.** Nitrate deposition comes from a second pollutant group, HNO3, at an
  assumed conversion fraction [A, a range] with its own gas deposition parameters. That needs AERMOD's `ALPHA` flag.
- **NO2 from NOx needs hourly ozone** (OLM, PVMRM or GRSM). AERMOD reads it from `OZONEFIL`, `O3VALUES` or `OZONEVAL`, and
  GRSM also reads NOx background (`NOX_FILE`, `NOX_VALS`). These are not yet settable through the BMI (aermod-bmi's next
  step), so for now the ozone record is fixed when the run starts. Source: the nearest AQS monitor's hourly ozone [A, its
  distance stated].
- **Range.** Appendix W applies AERMOD out to 50 km. A basin that reaches farther gets AERMOD's deposition inside 50 km of the
  sources and the bound (tier 2, step 1) beyond it.
- **One weather.** AERMOD reads AERMET's surface and profile files, not the study's forcing. To keep to one forcing per study,
  AERMET's onsite path takes the study's wind, temperature, humidity, pressure, radiation and precipitation, with upper air
  from the nearest radiosonde [to build and check]. Otherwise the study states that the air runs on a different weather
  record.

**How the air balance closes.** Per pollutant (as N for NOx) every step: emitted = deposited in the basin + leaving the basin.
AERMOD keeps no mass ledger, so this is not a check AERMOD can fail by itself:

- deposited in the basin is the receptor grid's deposition integrated over the basin's area (receptor cells weighted by
  area, then by HRU);
- leaving is the difference, emitted minus deposited, so it can't be negative and the balance closes by construction;
- what can be tested is that the integrated deposition never exceeds what was emitted, hour by hour and in total, and that
  it settles as the receptor grid is refined (a convergence check per study, its spacing stated).

AERMOD's dry and wet plume depletion is standard whenever deposition is computed (`coset.f`: `NODRYDPLT` and `NOWETDPLT`
turn it off), so the plume loses what it deposits. Area-source depletion (`AREADPLT`) is non-default and off. Tests state
this rather than claim a conservation AERMOD doesn't make.

**Compute.** AERMOD's cost grows with sources × receptors. Timed Dec 9 on the Mac (Apple silicon) through aermod-bmi: about
12 µs per source-receptor-hour for concentration alone (EPA's aertest: 144 receptors, 96 hours), and up to about 200 µs with
gas deposition (testgas: 46 receptors, only 6 hours, so start-up is in that figure). So 3,000 receptors and one stack group
with concentration only is minutes a year, but 3,000 receptors and 10 groups with gas deposition is about 6 s an hour, about
15 hours a year: as much as a calibration iteration's budget. Hundreds of engines go in as a few representative stacks [A],
the basin grid is coarse away from the sources, and AERMOD runs once per scenario (branched at the decision hour), never
inside calibration, where its deposition is a fixed input.

### Gas supply: no free lunch for on-site power (Andrew, Dec 9)

The point of this design is that putting gas engines, turbines or fuel cells on site is never modeled as a water win
with nothing counted against it. The emitting unit is the on-site plant (and the backup diesels); the campus sets its
load. Three things keep the comparison honest:

- **The grid alternative carries its share.** Basin Ledger's grid slot already books fuel by carrier and CO2 where
  the carrier has an emission factor; NOx and the other species are what tier 1 adds. In studies with pypsa-bmi, the NOx and CO2 charged to grid power come
  from the plants the dispatch actually runs more or less because of the campus (marginal, plant by plant, at each
  plant's eGRID rates [A]), not from a balancing-authority average. Plain Water Ledger runs, with no dispatch, use the
  hourly EIA-930 mix × eGRID rates by fuel [A] as the fallback.
- **On-site gas competes for gas.** The on-site plant is a generator in the power layer at the campus's bus (the Dec 5
  three-layer decision), burning from the same supply as the grid's gas plants: PyPSA-USA's state-level gas carrier,
  for supply limits [to check what PyPSA-USA's gas sector carries, and what pypsa-bmi exposes]. When supply binds on
  a cold day, what is curtailed or redispatched instead, and its water and air, is the campus's externality.
- **Upstream is counted.** Methane leakage and the water to produce the gas, per MMBtu by supply basin, as ranges [A],
  on top of what leaves the stacks.

## What it's for

- **0014 comparisons:** on-site engines, turbines and fuel cells against the grid, each with water, fuel, CO2 and NOx, so the
  costs show where they move.
- **The Little River study (Texas):** an on-site gas scenario for a Central Texas campus is now realistic, not hypothetical.
- **Water Ledger:** tons beside the major-source lines, as context, if Andrew agrees (decision 5). Never a health claim.

### Tier 1 as built: round 1, the on-site gas plant (Dec 9)

`waterledger_models.air` and new outputs on `GasPlantBmi`; no water number moves. Factors are per MMBtu of fuel (HHV),
on the fuel the plant reports each hour.

- **Carbon closes by construction.** The fuel's carbon is 40 CFR 98 Table C-1's 53.06 kg CO2/MMBtu as carbon. CO, VOC
  (as propane) and methane take their carbon from it, and CO2 is what's left, so the carbon out equals the carbon in
  every hour (a test).
- **Turbines (`ct`, `cc`):** AP-42 Tables 3.1-1, 3.1-2a and 3.1-3, natural gas. NOx and CO by control: `dln` (lean
  premix), `water` (water-steam injection), `scr` (lean premix with SCR at 90% NOx removal, the top of AP-42's 65-90%
  for SCR in good order, p. 3.1-6 [A]). SO2 3.4E-03 lb/MMBtu (note h's default).
- **Engines:** 4-stroke lean-burn, AP-42 Table 3.2-2 (the type of the large gas gensets now proposed [A]), at 90-105%
  load. Engine-out NOx at JJJJ's 82 ppm at 15% O2 (≥500 hp, after July 1, 2010), as above. Controls `none` and `scr`
  (90%, "as high as 90 percent", p. 3.2-5 [A]). An oxidation catalyst cuts CO by 90% for 4-stroke lean burn (AP-42,
  p. 3.2-5). AP-42 gives no formaldehyde reduction for it, so formaldehyde is left uncontrolled, an upper bound.
  Methane slip (1.25 lb/MMBtu) is reported, because it is part of the free lunch.
- **Fuel cells:** the vendor's data sheet figures per MWh (NOx < 0.01, CO < 0.10, VOC < 0.02 lb/MWh), labeled vendor [S]; 0019
  cites the sheet for heat rate, not emissions, so these are still to check against it.
- **ppm at 15% O2 to lb/MMBtu:** EPA Method 19's F-factor for natural gas (Fd 8,710 dscf/MMBtu, 40 CFR 60 App. A-7).
  It reproduces KKKKa's own conversions (5 ppm = 0.018 lb/MMBtu), which a test checks.
- **Standards as context:** each output's standard (KKKKa by size and utilization, JJJJ) is reported beside it as
  `air.standard(...)`, never applied.

### Tier 1 as built: round 2, the grid's share (Dec 9)

`GridEmissionsBmi`, beside `GridWaterBmi`: CO2, NOx, SO2, CH4 and N2O at the plants supplying a user's electricity, average and
marginal, from EIA-930's hourly mix and eGRID2023's rates by BA and fuel class. EIA-930's "other" takes eGRID's residual, so the
rates add back to eGRID's total for each BA. In 2023 the median BA comes within 5% of eGRID's own rate, and the gaps are mix
differences (`docs/methods/power_air/README.md`). This is the plain Water Ledger path in decision 2. In studies, pypsa-bmi's
dispatch, plant by plant, is the next step: Basin Ledger's grid slot already books CO2 by carrier.

- **Later rounds:** backup diesel (AP-42 §3.4, NSPS IIII) on 0008's hours; NOx by carrier in Basin Ledger's grid slot (decision 2's
  study path); upstream gas (decision 11); cooling tower drift PM; `ThermalPlantBmi`.

### Tier 1 as built: round 3, the study path (Dec 9)

Basin Ledger's grid slot books each generator's air by species (`[grid] emission_rates`, kg per MWh of fuel by generator or
carrier, or a plant user's own; basinledger#85). `waterledger_data.grid_rates` writes that table for a study's network from
eGRID2023's combustion units (`egrid_units_2023.csv.gz`: each unit's unadjusted heat input, NOx, SO2 and CO2, with CH4 and N2O
from its plant). A generator takes its own plant's units where the network names the EIA plant; otherwise the units of its
technology at its bus (a clustered network's generators stand for their bus's plants), then its BA, the network's region, the U.S.
Combined cycle and the other gas units are rated apart: their 2023 NOx is 0.04 against 0.29 kg per MWh of fuel nationally. Fuel
cells are out (eGRID gives them no emissions). `python -m waterledger_data.grid_rates <network> <out.csv>` runs it on a PyPSA
network.

### Tier 1 as built: round 4, upstream gas, part 1 (Dec 9)

Decision 11's sources, chosen in this round. `waterledger_models.gas.upstream` gives the methane lost and the water used before gas
arrives, per MMBtu delivered (higher heating value), by supply basin or a mix of basins, as low, central and high cases [A]:

- **Methane in the supply basin:** MacKay et al. 2026, Table 3. This is MethaneAIR's oil and gas methane over gross gas production
  in 12 basins, flown June to October 2023:
  - Appalachian and Haynesville 0.9%, Permian 2.4%, Uinta 7.7%, Piceance 7.9%; the 12 basins together 1.6%.
  - Low and high are each basin's rate less and plus the table's uncertainty on its oil and gas emissions.
  - It is newer and covers more basins than Sherwin et al. 2024 (six regions, 2020 data). Its oil and gas methane is about five
    times EPA's inventory for the same areas; Alvarez et al. 2018 put the 2015 supply chain 63% above the inventory.
- **Methane in long-haul transmission and storage:** Alvarez et al. 2018, Table 1: 1.8 (+0.35/-0.22) Tg of the supply chain's
  13 Tg, so 0.32% (0.28-0.38%) of gross production. Local distribution is left out, since a plant takes gas from a transmission
  line [A].
- **Methane per MMBtu delivered:** L / (1 - L) of the gas's methane. The methane is 16.5 kg per MMBtu, from a gas of methane,
  ethane and inerts that has 40 CFR 98 Table C-1's heating value and carbon (88% methane, 7.7% ethane), so it closes on the same
  carbon the stacks burn.
  - U.S. central: 0.32 kg per MMBtu (1.9% loss); Appalachian 0.20; Permian 0.46; Uinta 1.4.
  - That is about 80 times a turbine's own stack methane. At a 100-year GWP near 30 it adds about a fifth to its stack CO2.
- **Water:** Raimi 2020, Table 1. These are liters of fracturing water per GJ of new-well oil and gas production, by play, 2012-2016,
  from Kondash et al. 2018's water volumes and EIA's production.
  - Central is 2016: Marcellus 6.1, Haynesville 9.7, Permian 22.9, the six plays together 15.3. Low and high are the least and
    most of 2012-2016.
  - A basin without a play takes the six together.
  - It is the year's new production, so it overstates water over a well's life [A: an upper bound].
  - About 6 to 24 liters per MMBtu, small beside a plant's cooling water but used in another basin.

`GasPlantBmi` reports both as its own (`gas_supply_methane__emission_rate`, kg s-1; `gas_supply_water__consumption_volume_flux`,
m3 s-1; config `gas_supply` and `upstream_case`), apart from its stacks and its water balance, which they don't change.
`upstream.by_generator` applies them to each gas generator's fuel in Basin Ledger's `grid_generators.csv`, so the grid's gas carries
its upstream as on-site gas does.

- **Part 2:** gas competition through PyPSA (decision 11's externality): what a campus's on-site gas pushes off the grid when supply
  binds. It starts with what PyPSA-USA's gas sector carries and pypsa-bmi exposes.
- **Not in part 1:**
  - Water Ledger's plain grid share (`GridEmissionsBmi`), which has no gas fuel to apply this to yet. The water side now has its
    grid gas (Dec 28, 2026; design 0014, decision 11 as revised): `grid.fit_fuel` and `GridGasSupplyBmi` give the gas burned at the
    BA's plants for a user's electricity, and the same `upstream` factor gives its water. The grid's upstream methane on that gas is
    still to come.
  - Upstream CO2 (flaring, compressor fuel).
  - Water to process gas and to test pipelines.

### Tier 1 as built: round 5, emergency diesel engines (Dec 15)

For the Saline-Raisin study's campus (Round 4, AERMOD in scope), whose only in-basin air source is its 14 emergency diesel generators and
one diesel fire pump (EGLE PTI0000135). `GasPlantBmi`'s engines burn natural gas under NSPS JJJJ, so nothing could run a diesel.
`waterledger_models.diesel.bmi.EmergencyDieselBmi` does: `units` and `unit_kw` (electrical) for the generators, `fire_pump_kw` (brake)
for the fire pump. Each step it takes the generators' MW and the fire pump's shaft MW asked, which a coupler sets from a schedule,
since emergency engines never run on price. It reports what they made and couldn't, fuel, rejected heat, the water roles (0: radiator
cooled [A]), every species as the gas plant reports them, and the fire pump's part of each for its own stack.

- **Factors per brake kWh, the standards' basis.** Generators: Tier 2 for kW > 560, 40 CFR 1039 appendix I, Table 2 (6.4 NMHC + NOx,
  3.5 CO, 0.20 PM g/kW-hr), through 40 CFR 60.4205(b) and 60.4202(a)(2), (b)(2). Fire pump: Table 4 to Subpart IIII (4.0 or 6.4 NMHC +
  NOx by size, 3.5 CO, 0.20 PM). NOx is the whole NMHC + NOx standard [A: an upper bound, as permits take it]. VOC and formaldehyde
  from AP-42 Sec. 3.4 (over 600 hp) or Sec. 3.3 (up to 600 hp); methane from 40 CFR 98 Table C-2; SO2 from 15 ppm sulfur (40 CFR
  60.4207(b), 1090.305(b)); fuel from AP-42's 7,000 Btu/hp-hr. A permit's factors override any species but CO2.
- **Carbon and energy close every step:** CO2 is 40 CFR 98 Table C-1's diesel carbon (73.96 kg CO2/MMBtu) less the carbon in CO, VOC
  and methane; fuel = electricity + shaft power + rejected heat. Held by tests, with the conformance and state tests every user runs.
- **Not here:** part-load heat rates (tests often run light, burning more per kWh) [A]; Table 1 to Subpart IIII (2007-2010 engines
  above 2,237 kW) and Tier 2 rows of 560 kW or less, which take a permit's factors; stack temperature and flow by load (aermod slot
  request). The 100 hours a year of 40 CFR 60.4211(f) is context, never a cap.

### Tier 1 as built: round 6, grid air in the estimate (Dec 20)

Design 0030's Part E, decided by Andrew on Dec 20 and moved here as built. Round 2 built the grid's air as a component
(`GridEmissionsBmi`), but `Site.estimate` and `est.supply` never called it. So every grid plan in Northline's optimizer
showed zero air beside on-site gas. This round wires the same fit into the estimate, beside the grid water, for every
user type with electricity. It is decision 2's plain Water Ledger path.

- **Hourly rates:** `waterledger.national.era5.grid_emission_factors(cid, times, temps, bas)` (with `_at` and `_offset`, as
  `grid_factors` has them). It gives lb/MWh for each run hour, for CO2, NOx (as NO2), SO2, CH4 and N2O, average and
  marginal.
  - Each BA's `EmissionTable` is fit (`waterledger_models.grid.fit_emissions`) on `waterledger_data.grid930.emission_intensity`:
    EIA-930's hourly mix times eGRID2023's rates by fuel class.
  - The hours are paired with the cell's corrected temperature in the same UTC hours.
  - `grid_factors` and `grid_emission_factors` share one fit loop (`_fit_bas`). So the air has the water's screened hours
    and hour pairs, and its fallbacks. A BA with no EIA-930 file or eGRID rates is left out with a warning, as is one with
    under a year of hours in common with the weather. A month-hour-bin the fit left empty takes the BA's mean.
  - It inherits the PJM fix from PR #73, since it reads the same EIA-930 cache.
- **A user's grid air:** each hour, the user's grid MWh × the hour's rate.
  - `waterledger_models.grid.RunAir` does this in the shared Monte Carlo runner (`runs.run_location(air=...)`), beside
    `RunWater`.
  - It reports metric tons a year (the average day × 365.25) and kg on the 1-in-10-year highest day at the peak day's load.
  - A supply scenario's residual grid MWh go through the same `RunAir`, under the scenario's prefix. So a share plan's
    air falls with its grid share hour by hour.
- **Outputs:** `Estimate.grid_air` and `SupplyScenarioEstimate.grid_air`, a `GridAir`.
  - It has `annual_t`, `peak_day_kg`, `marginal_annual_t` and `marginal_peak_day_kg`. Each is an `AirMass` with a range
    for each of `co2`, `nox`, `so2`, `ch4` and `n2o`.
  - A supply scenario whose residual isn't the grid (`gas`, `none`) has zero grid air, exactly (`GridAir.zero`).
  - A marginal rate is the fit's statistical slope (Siler-Evans et al. 2012) and can be negative. It is reported as fit.
- **Same treatment:** data centers get it in stored cell runs and in `est.supply`. Battery cell plants get it in their
  local run (`grid_emission_factors_at`). The gas plant's own electricity is the stated exception: it is not drawn from
  the grid. Lake-source cooling has no grid air, as it has no grid water.
- **Stored runs:** new cell runs store `grid_<BA>_air_<kind>_annual_t` and `_peak_1in10_kg` per 100 MW beside the grid
  water, and the record's `grid.air` says so.
  - Runs from before 3.36.0 have none, so `est.grid_air` is None at their places until the cells are run again.
  - `waterledger era5 run ST --add-grid-air` reruns them. The draws and weather are the same, so the water and
    electricity come out the same. The new snapshots then carry the air.
  - Model 1.18's 3,059 cells in 12 states took 28.8 hours on Andrew's Mac (Dec 4-5, `model1.18-run.log`, at the lowest
    priority). A rerun takes about as long, plus about 2 s a BA a cell for the air fit (PJM at Culpeper's cell, Dec 20).
  - `est.supply` and battery cell plants fit at the place on every call, so they need no rerun.
- **Version:** new outputs, no number moves. A package release (3.36.0), no model version step.

**Tests** (`tests/test_grid_air.py`; `tests/test_place_supply.py`; `tests/test_era5.py`):
- Hourly closure: `RunAir` on varying rates and electricity equals the sum over hours of MWh × lb/MWh × 0.45359237. The
  BMI stepped through the same hours gives the same kg. In the cell runs, tons a year are the average MW × 8,766 h × the
  rate, every draw.
- Grid air leaves every other result of a run unchanged.
- In `est.supply`, the grid air and grid water close on the same grid MWh at p10, p50 and p90.
- Zero grid air at zero grid share, both where gas covers every hour with the grid as residual and where the residual
  isn't the grid. A firm gas plant at about half the load sits between the ends, in proportion to its grid share.
- Every one of the 62 BAs in the EIA-930 cache with hourly grid water has hourly grid air on the same hours and pairs.
  AEC, EEI, GLHB, NSB and SIKE have neither.
- Each of the 53 BAs in `docs/methods/power_air/compare_egrid_2023.csv` was fit on its 2023 hours and applied to its own
  2023 generation. That gives the file's hourly figure. The median BA is within 5% of eGRID2023's BA rate: 4.46% for CO2
  and 5.00% for NOx (0.04998).
- `--add-grid-air` reruns only the cells without air.

**At Culpeper** (Town of Culpeper, VA, PJM; 300 MW IT [A], towers, 100 draws, `est.supply`, Dec 20). The p50, with p10-p90
for the average mix:

| Plan | Grid share | CO2, t/yr | NOx, t/yr | NOx, marginal t/yr | SO2, t/yr | NOx, kg on the peak day |
|---|---|---|---|---|---|---|
| All grid | 1.00 | 688,600 (557,800-820,200) | 277 (224-330) | 345 | 364 | 1,121 |
| 150 MW combined cycle, firm [A] | 0.33 | 225,100 | 91 (38-144) | 113 | 119 | 548 |
| All on-site gas, islanded | 0 | 0 | 0 | 0 | 0 | 0 |

- The all-grid plan's CO2 is 688,600 t on PJM's fitted average of about 780 lb/MWh at the cell [A: the fit spans
  2019-2025, above eGRID2023's 716 for PJM].
- The grid's NOx for the all-grid plan, 277 t a year (345 marginal), is several times the 58 t a year the optimizer
  shows for all gas on site (0030, "Why"). The grid plans' air is now in the comparison.
- The stored estimate at this place has `grid_air` None: Virginia's cells were run before 3.36.0.


**Not built here:**
- On-site gas air in `est.supply`. The scenarios return the gas plant's fuel (`gas_fuel_mw`), which the optimizer turns
  into on-site air with round 1's factors. So the test of on-site plus grid air between the two ends is left to that.
- The rerun of the stored cells, and the snapshots after it.

## Decisions for Andrew

1. **Tier 1: settled Dec 9 (Andrew: "settle now and keep going"), with one change.** Species, factors by technology and
   control, control as a setting. The change: the NSPS limits are **context beside the number, not a ceiling on it**,
   by the Nov 1 rule that a limit never changes a number. A unit set to a control that can't meet its standard (a new
   turbine on dry low-NOx alone, under KKKKa) keeps its AP-42 number, and the standard sits beside it as a line it
   passes. One place a standard does set a number, as a build spec and not a limit: a new gas engine's engine-out NOx,
   because engines are certified and tuned to JJJJ and AP-42's 4-stroke lean-burn factor (4.08 lb/MMBtu at full load)
   describes a pre-2000 fleet that couldn't be sold today [A]. Factors are set, not sampled (Nov 9 rule), each with its
   source and overridable. The turbine standard is **KKKKa** (91 FR 43568, July 16, 2026), for turbines started after
   Dec 13, 2024, not KKKK. The tier 1 build is below, under "Tier 1 as built".
2. **Grid emissions: settled Dec 9.** CO2 and NOx, from pypsa-bmi's dispatch plant by plant in studies, and from the
   hourly mix × eGRID rates by fuel [A] in plain Water Ledger runs. Built after the on-site plant (its own round).
3. **Tier 2:** bound with TDep first, and build the deposition link only if the bound says it matters.
4. **Tier 3:** AERMOD stepped in the run through aermod-bmi, for concentrations as a control signal and deposition into the
   basin, built only for studies with an on-site combustion scenario or a large existing combustion user. Concentrations
   stay inside runs and private reports, never on public pages.
5. **Public pages:** emission tons beside the major-source lines, as context (also open in
   `northline/docs/design/water-ledger-tradeoffs.md`, item 5).
6. **Fuel cells:** no more work past 0019; their row in tier 1 is the datasheet's.
7. **Tier 1b:** which limits to build first. Proposed: the annual or rolling cap on on-site generation, and the circulating
   dissolved solids cap on cycles, because both move water. Also, the operator's default rule as the cap nears.
8. **The first control rule on concentrations:** proposed, on-site engines throttled to grid or batteries when the hour's
   NO2 at the fence line passes a share of the 1-hour standard (100 ppb, 40 CFR 50.11) [A, the share], with the cost
   reported as extra grid draw and its power plant water.
9. **HNO3 conversion and receptor grid:** a conversion range for nitrate deposition [A], and the receptor spacing set by each
   study's convergence check.
10. **One weather for AERMOD:** AERMET's onsite path fed from the study's forcing, or AERMOD on the nearest airport's record
    with the difference stated.
11. **Upstream gas: settled Dec 9.** Count methane leakage and production water per MMBtu as [A] ranges, plus the gas
    consumption externality through PyPSA (Andrew). Which sources set the ranges is chosen in that round, from the
    primary literature, and recorded there.

## Sources

- U.S. EPA. AP-42, Fifth Edition: §3.1 Stationary Gas Turbines (2000); §3.2 Natural Gas-fired Reciprocating Engines (2000);
  §3.4 Large Stationary Diesel Engines (1996); §13.4 Wet Cooling Towers (1995).
- 40 CFR 60 Subparts IIII, JJJJ, KKKK and KKKKa (91 FR 43568, July 16, 2026); 40 CFR 60 Appendix A-7, Method 19; 40 CFR 70.2; 40 CFR 52.21; 40 CFR 98 Table C-1; 40 CFR 51 Appendix W.
- U.S. EPA. eGRID (Emissions & Generation Resource Integrated Database). U.S. EIA. Form EIA-930.
- MacKay, K., Benmergui, J., Williams, J. P., et al. (2026). Assessment of methane emissions from US onshore oil and gas
  production using MethaneAIR measurements. Atmospheric Chemistry and Physics 26, 1179-1192. doi:10.5194/acp-26-1179-2026.
- Alvarez, R. A., Zavala-Araiza, D., Lyon, D. R., et al. (2018). Assessment of methane emissions from the U.S. oil and gas supply
  chain. Science 361, 186-188. doi:10.1126/science.aar7204.
- Kondash, A. J., Lauer, N. E., and Vengosh, A. (2018). The intensification of the water footprint of hydraulic fracturing.
  Science Advances 4, eaar5982. Raimi, D. (2020). Comment on "The intensification of the water footprint of hydraulic
  fracturing". Science Advances 6, eaav2110.
- GPA Midstream. GPA 2145, Table of Physical Properties for Hydrocarbons (methane and ethane gross heating values, 60 F).
- NADP. Total Deposition (TDep) grids.
- U.S. EPA (2004). AERMOD: Description of Model Formulation. EPA-454/R-03-004. U.S. EPA. User's Guide for the AMS/EPA
  Regulatory Model (AERMOD), version 26135. 40 CFR 50.11 (NO2 standard).
- aermod-bmi 0.1.0 (Dec 2026). github.com/northlinehydrology/aermod-bmi.
- Reisman, J., and Frisbie, G. (2002). Calculating realistic PM10 emissions from cooling towers. Environmental Progress 21(2).
- Cleanview (Dec 2026). Texas clears the way for OpenAI's 2.6 GW on-site gas power plant.
  https://newsletter.cleanview.co/p/texas-clears-the-way-for-openais [S]
- Bloom Energy. Energy Server 6.5 datasheet (Feb 2026), as cited in 0019.
