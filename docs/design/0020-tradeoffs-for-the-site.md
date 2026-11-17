# 0020: Water and power trade-offs for the site: design totals, stored supply scenarios, fuel, storage

Status: **proposed Nov 16, 2026, for Andrew's decisions. Proposal 1 decided by Andrew on Nov 16, 2026 (decisions 1a and 1b as proposed), built for 3.25.0 (model 1.17) on branch `model-1.17-totals`; the rest is not built.** It comes from a review of how waterledger.org
shows the trade-off between a campus's own water and the water and power it needs off site (Northline repo,
`docs/design/water-ledger-tradeoffs.md`, with a prototype). Builds on 0008 (power at the grid), 0014 (power supply
scenarios), 0010 (the standard treatment) and the dry-cooling evidence note (branch `cooling-power-evidence`,
`docs/research/cooling-power-evidence.md`). 0012 and 0013 are reserved; 0015-0019 are taken; so this is 0020.

## Why

Andrew (Nov 16, 2026) wants the calculator to show the on-site and off-site trade-off more plainly, to say more about
power, and to cover on-site power and going off grid, including how hard that is. Most of the numbers already exist in
the packages. Four things don't, and the site can't show them until the packages do:

1. **One object for the design trade-off.** `Site.by_design()` returns `DesignTotal`s with water at the campus and at
   power plants, average MW and the hottest hour. It leaves out pads (`assist`, the default since Nov 15), the peak day,
   the cooling plant, and the balancing authority's hourly water (0008), and it uses the state's annual mix. The site
   works the same table out in `wq.js` from the cells.
2. **Supply scenarios at the site's places.** `est.supply` (0014) runs at a place and is not stored (decision 9). The
   site is static and can't run it.
3. **What makes on-site gas hard.** The runner already computes `gas_fuel_mw_avg`, but `SupplyScenarioEstimate` drops
   it. Nothing estimates air emissions, which decide the permits.
4. **Storage.** Without batteries an islanded solar and wind campus is short for thousands of hours a year (Gaines
   Charter Township, 300 MW, solar and wind each sized to the year's MWh: about 3,200 hours, longest run 66 hours;
   waterledger 3.23.1, 100 draws). That is true and worth showing, but it is not the case anyone would build.

## What the packages already give (no change needed)

| Output | Where | Notes |
|---|---|---|
| Campus water by design and plant, average and 1-in-10 peak day | cell runs, `per_100mw` and `per_100mw_plants` | the site reads these |
| Average MW, peak-day MW, hottest-hour MW, PUE | the same | the site shows the hottest hour on both pages, the peak day on the detailed page |
| Grid water at the balancing authority, average and marginal mix, average and peak day | `grid_<BA>_*` in the cells; `est.grid_water` | the site does not use these; it uses the state's annual mix (`power_supply.state_mix`, 268 gal/MWh in Michigan) |
| Supply scenarios: shares, unserved hours, longest run, local water by role, residual grid water, PV and wind land, runoff, construction water | `est.supply` | runs in under a minute at 100 draws |

## Proposals

### 1. A design totals object with the peak day, the plant and hourly grid water

**Decided (Andrew, Nov 16, 2026): as proposed, with decisions 1a and 1b as proposed.**

`Site.by_design(designs=("dry", "assist", "hybrid", "towers"), plants=None)` returns, for each design and plant:

- water evaporated at the campus, average day and peak day (`consumed_avg`, `consumed_peak_1in10`, with staff water as
  `est.water` counts it);
- water evaporated at power plants on two bases: the balancing authority's hourly mix (0008, average and peak day) and
  the state's annual mix, the site's power-source buttons;
- average MW, annual MWh, peak-day MW, hottest-hour MW;
- the differences against a reference design (towers by default), in the units the site shows.

`DesignTotal` gains the new fields with defaults, so 3.x code keeps working (memory: hold to 3.x maturity).
`comparisons.compare_designs` and `wq.compareDesigns` move together, and `engine.check_parity` covers the new fields.

**Decision 1a (decided as proposed):** which grid water is the site's main number. Proposed: the balancing authority's hourly average mix
(`est.grid_water.consumed`), with the state mix kept for the power-source buttons. It is hourly, it has a peak day, and
it is what the evidence note's section 7 uses. At Gaines Charter Township, 300 MW, pads (model 1.16), the hourly MISO mix gives
1.72 MGD and the state's annual mix 1.55 MGD, about 10% apart.

**Decision 1b (decided as proposed):** whether pads join the default design list. Proposed: yes; it is the starting design.

**Effort:** small. No rerun; the cells carry everything.

### 2. Stored supply scenarios for the site

Decision 9 of 0014 kept supply out of the snapshots. To show on-site power on the site, store a small fixed set per
**climate region cell** (Michigan's eight, and each state's region cells), not per place:

| Name | Resources | Residual |
|---|---|---|
| `grid` | none | grid |
| `gas_cc_towers` | combined cycle, towers, 150 MW units, N+1 | grid (backup) |
| `gas_cc_dry` | combined cycle, air-cooled condenser, 150 MW units, N+1 | grid |
| `engines_off_grid` | engines on radiators, 18 MW units, N+1 | none |
| `turbines_off_grid` | simple cycle, 50 MW units, N+1 | none |
| `fuel_cells_off_grid` | solid oxide (0019, on branch `supply-on-aorc`), units by its reserve share | none |
| `solar_grid` | PV, tracking, 100% of the year's MWh | grid |
| `solar_storage_engines_off_grid` | PV 50%, storage (proposal 4), engines N+1 | none |
| `solar_wind_off_grid` | PV and wind, each 100% of the year's MWh, no storage | none |

- **Sizes.** Supply doesn't scale linearly: units come in whole numbers. Store each set at the site's three example
  sizes (100, 300 and 1,000 MW). The site shows the nearest stored size's units and unserved hours, and scales water,
  shares and land per MW between them, saying so.
- **Cooling design.** Store on the starting design (pads) only. The supply results move little with the design (the
  load changes by a few percent).
- **Cost.** At Gaines, eight scenarios at 100 draws took 43 seconds with the campus's run. At 400 draws, about 3 minutes
  a cell and size: Michigan's 8 regions × 3 sizes is about 70 minutes, and all 12 states' region cells in one
  overnight run (memory: compute stays local).
- **Where it goes.** A `supply` block in the snapshot's region records, dated with the snapshot and immutable with it
  (memory: snapshots stay immutable). Places read their region's block. The place's own `est.supply` stays as it is.

**Decision 2a:** store per region cell at three sizes, as above, or per cell (all ~270 Michigan cells: about 13 hours at
400 draws, three sizes about 40). Proposed: region cells. The supply results depend on the place's sun, wind and design
dry-bulb, which change slowly across a region.

**Decision 2b:** the scenario list above, or a shorter one for a first release (`grid`, `gas_cc_towers`,
`engines_off_grid`, `solar_grid`).

**Effort:** medium. A runner job, a snapshot block, `check-snapshot` checks, the methods note.

### 3. Fuel and air emissions in `SupplyScenarioEstimate`

- **Fuel:** expose `gas_fuel_mw_avg` as fuel burned, MMBtu a day and billion cubic feet a year (HHV, the heat rates
  already used). Pipeline capacity is what limits on-site gas in practice, and the number is already computed.
- **Emissions:** annual tons of NOx, CO and CO2 from published factors by technology and control (EPA AP-42 Chapter 3.1
  for turbines and 3.2 for engines, the EPA CHP Catalog for fuel cells), sampled across their ranges, times the fuel.
  Reported beside the Clean Air Act's major-source lines (100 and 250 tons a year) as context, never as a limit on the
  number (memory: estimates true to physics).
- Air quality (dispersion, concentrations) stays out, as Andrew decided for 0007 ("no air emissions for now; an air
  quality model via BMI maybe later"). This proposal only multiplies fuel by factors.

**Decision 3:** fuel only, or fuel and emission tons. Proposed: both. The tons are simple, cited arithmetic, and the
permit question is the main reason on-site gas takes years. If Andrew prefers to keep the earlier line, fuel alone
still helps.

**Effort:** small for fuel, small to medium for emissions (factors table with sources, a check against EIA/EPA aggregate
emission rates by technology, the methods note).

### 4. Storage as a scenario resource

- `Storage(mw, hours, round_trip=(0.82, 0.88) [A], min_soc=0.1 [A])`, dispatched hour by hour after PV and wind and
  before gas: charge from surplus, discharge to the load, never from the grid in an islanded scenario.
- Water: none in operation; construction water and land by size from the same sources as PV (research needed).
- The balance closes every hour: energy in = energy out + losses + change in state of charge (test, memory: mass and
  energy balance).
- 0014 kept grid storage in the grid component. This is storage serving one campus, which an islanded scenario needs.

**Decision 4:** add storage now, or later. Proposed: with proposal 2, because the off-grid solar scenario without it
reads as a straw man.

**Effort:** medium.

### 4b. Grid-connected plants, standby and outages

Research: Northline `docs/research/grid-standby-onsite-plants.md` (Nov 16; [V] read in the document, [S] snippet only).

**What the current scenario is.** The plant is sized N+1 for the 1-in-10 hottest hour and runs first, so the grid
serves only when units are out: 0.4% of the year's MWh at 100 MW, 0.03% at 300 MW, 0 at 1,000 MW (Gaines, 100 draws).
That is utility **standby service**, the arrangement standby tariffs are written for (Michigan: DTE Rider 3; Consumers
Rate GSG-2, Case U-21870). It is coherent, but it is not what announced grid-connected data center plants mostly do. They
bridge until the grid connection arrives and then back it up, or supplement a limited connection. One PJM study had
grid-first campus units running about 40-70 hours a year. No grid-connected data center was found that runs its own
plant first every hour. Industrial CHP averaged a 57% capacity factor in 2011 (EIA).

**Proposed:**

- **Keep the scenario and name it standby.** The site now says "grid on standby".
- **Split availability into forced and planned outages.** Today it is a lumped 0.90-0.97 at random hours, which puts
  some maintenance in July.
  - Forced outage rate, sampled by technology [V for CC and turbines]: combined cycle 0.03-0.06 (NERC GADS 2020-2024:
    4.9%; PJM 3.9%; MISO summer 5.3%); turbines 50 MW and up 0.05-0.10 (GADS 9.0%; PJM 5.2%; MISO 4.7%); aeroderivatives
    0.08-0.12 (GADS 9.3%); engines 0.01-0.05 (thin data).
  - Planned outages: 3-8% of the year, placed in spring and fall.
  - Keep the 48-hour mean forced outage. GADS medians are 21 h (combined cycle) and 31 h (simple cycle), with long tails.
- **Say plainly that outages are independent, or add a common-mode term.** A gas supply interruption or extreme cold or
  heat can take several units at once, in the hours the grid is stressed. The 0.03-0.4% grid share is a floor under
  independence.
- **Add a test** that reports hours with two or more units out beside the grid share. Arithmetic: with 16 units at 5%
  unavailability, two or more are out about 19% of hours. The small grid share holds only because the load sits more
  than one unit below the hot design hour in nearly all of them.
- **Two more grid-connected variants for later:**
  - grid first, the plant only for outages and curtailment hours (tens of hours a year);
  - a limited grid connection, with the plant covering the rest. This uses `Gas.firm_mw`.
- **Capacity wording for the site.** The utility keeps its wires and the standby contract sized for the whole load, and
  the campus pays monthly for standby whether it is used or not. MISO plans generating capacity for how often the
  plant could be short at the system peak (MISO models on-site thermal units as generators with their own forced
  outage rates; Michigan's zone 7 has 1,073 MW of it), which N+1 makes small unless one failure can take the whole
  plant down. FERC's June 18, 2026 orders tell MISO to define terms for co-located and on-site generation.

**Decision 4b:** forced and planned outages split as above (yes or no), and which grid-connected variants to store.
Proposed: the split, the current standby scenario, and the limited-connection variant.

### 6. Land, runoff and construction for every on-site plant

Solar and wind have land, runoff and construction through `supply.land.footprint` (0014). A gas plant, fuel cells, storage,
a substation and a gas lateral have none, so a supply scenario with gas shows its water but not its site. Research:
Northline `docs/research/onsite-power-land.md` (Nov 16).

- **A plant's site doesn't scale with MW alone.** EIA's consultant (Sargent & Lundy, AEO 2020 and 2025) gives every
  simple-cycle plant 20 acres and every combined cycle 30 or 60 acres, whatever the size. Proposed form:
  acres = max(minimum site, acres per MW × installed MW), sampled.

  | Technology | Acres per MW [low, high] | Minimum site | Sources |
  |---|---|---|---|
  | Combined cycle, towers | 0.025-0.14 | about 30 acres | EIA/S&L AEO 2020, 2025; NETL 2023 [V] |
  | Combined cycle, air-cooled condenser | add 0.002-0.005 | | CEC 2018 [V] |
  | Simple cycle, aeroderivative | 0.09-0.19 | about 20 acres | EIA/S&L [V] |
  | Simple cycle, frame | 0.05-0.09 | about 20 acres | EIA/S&L [V] |
  | Reciprocating engines | 0.28-0.47 at 21-36 MW; 0.1-0.3 above 100 MW [A] | about 10 acres | EIA/S&L 2020 [V] |
  | Fuel cells (solid oxide) | 0.009-0.2 (units alone to a land allowance) | about 2 acres | maker datasheets; EIA/S&L 2020 [V] |
  | Battery storage, 4 hours | 0.024-0.1 per MW | | EIA/S&L 2024; U-M Graham Institute 2024 [V] |
  | Substation, 345 kV | 8.5-16.5 acres each | | ComEd land guideline 2026 [V] |
  | Gas lateral | 6.1 acres a mile permanent (revegetated); 9.1-12.1 a mile in construction | | FERC Upland Plan 2013 [V] |

- **Built share:** no source gives it. Proposed [A]: 0.6-0.8 for gas plant sites and 0.8-1.0 for fuel cell and storage
  yards, with gravel counted as impervious, as several states count it.
- **Runoff and construction** go through the shared `waterledger_models.runoff`, as for the campus: annual loads today,
  with ponds and with no controls, and a year of construction on the whole site.
- **A lateral's length** is not knowable for a hypothetical site. Report land per mile, with no total.
- **The prototype** (Northline `prototypes/tradeoffs/detail.html`) shows this now as a marked [A] estimate, using the
  central values in the site's own runoff functions.

**Decision 6:** the form and ranges above, and whether storage and the substation are added now or with proposal 4.

**Effort:** small to medium. A table of ranges with sources, a function beside `land.footprint`, tests that the areas and
balances close, and the methods note.

### 7. Levels for electricity in `waterledger.levels`

The site's cards take their water levels from `waterledger.levels` (the water system's share on the peak day, the sewer
plant's spare room, the withdrawal lines). Electricity has no level, so the card is always information, even for a
campus that would be a large share of its utility's summer peak. Andrew (Nov 16) asked for the card to flag added load.

Proposed, on the hottest hour's MW (the 1-in-10 hottest hour at full load):

| Level | When | Basis |
|---|---|---|
| small | under 100 MW and under 1% of the utility's summer peak | [A] |
| mid | 100 MW or more, or 1% or more of the summer peak | 100 MW is Michigan's large-load line (Consumers Rate GPD Large Load Customer Provision, MPSC Case U-21859, Nov 6, 2025; DTE's U-22061 pending) [V]; 1% [A] |
| large | 5% or more of the utility's summer peak | [A]: a large part of the margin utilities keep for hot days; a planning reserve figure (MISO's PRM) would be the better basis and should replace it once read |

- **With an on-site plant on grid standby:** the same level, since the utility keeps its wires and standby service
  sized for the whole load.
- **Off the grid:** information only.
- **States other than Michigan:** a state's large-load line where its tariffs set one, otherwise the shares alone, with
  "rules not reviewed" as for water.
- **The levels never change the estimate** (memory: estimates true to physics).
- **The prototype** (Northline `prototypes/tradeoffs/page.html`) uses these values now.

**Decision 7:** the thresholds, and whether to base the large level on MISO's planning reserve margin.

### 5. Later, listed here so they are not lost

- **A firm non-gas resource (nuclear).** A generic small reactor as a scenario, with towers or dry cooling, reusing
  `heat_rejection` with all of its waste heat to the condenser at its thermal efficiency [A]. Water per MWh would be
  checked against Macknick et al. 2012 (nuclear on towers, about 670 gal/MWh consumed). Its timeline (licensing,
  first units around 2030 or later) belongs in the copy. No named project.
- **Flexible load.** A facility option that sheds a share of IT load in the grid's tightest hours (a proxy from the
  balancing authority's EIA-930 load, or the campus's own hottest hours), reporting the new hottest-hour MW and the MWh
  given up. The Duke Nicholas Institute study (Norris et al. 2025) is the evidence for the size of the effect.
- **Backup diesel.** Hours and fuel as 0007's power track planned, with the federal limit on non-emergency hours as
  context.

## Checks

1. Design totals equal the cell records and `est.water` / `est.electricity` for every design and plant
   (`engine.check_parity` in the Northline repo).
2. Stored supply scenarios at a region cell equal `est.supply` at a place on that cell, same draws and seed.
3. Fuel: heat rate × MWh within rounding; annual Bcf against EIA's reported fuel per MWh for the technology, in
   aggregate (0014's scope rule 2).
4. Emissions: tons per MWh by technology against EPA's eGRID or CAMD aggregate rates for recent units of that
   technology, in aggregate.
5. Storage: hourly energy balance closes; with storage sized to zero the scenario equals the same scenario without it.

## Not in this note

The site's display (Northline's design doc and prototype). Ordinance or permit language. Any real plant, pipeline,
line or substation (0014's scope rule).

## Order of work, each step its own commit, after Andrew agrees

1. Proposal 1 and its parity checks.
2. Proposal 3 (fuel, then emissions).
3. Proposal 4 (storage).
4. Proposal 2's runner job and snapshot block; one overnight run.
5. Methods log entries, short and long (memory: methods notes, short and long).
