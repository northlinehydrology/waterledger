# 0020: Water and power trade-offs for the site: design totals, stored supply scenarios, fuel, storage

Status: **proposed Nov 16, 2026, for Andrew's decisions. Nothing is built.** It comes from a review of how waterledger.org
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

`Site.by_design(designs=("dry", "assist", "hybrid", "towers"), plants=None)` returns, for each design and plant:

- water evaporated at the campus, average day and peak day (`consumed_avg`, `consumed_peak_1in10`, with staff water as
  `est.water` counts it);
- water evaporated at power plants on two bases: the balancing authority's hourly mix (0008, average and peak day) and
  the state's annual mix, the site's power-source buttons;
- average MW, annual MWh, peak-day MW, hottest-hour MW;
- the differences against a reference design (towers by default), in the units the site shows.

`DesignTotal` gains the new fields with defaults, so 3.x code keeps working (memory: hold to 3.x maturity).
`comparisons.compare_designs` and `wq.compareDesigns` move together, and `engine.check_parity` covers the new fields.

**Decision 1a:** which grid water is the site's main number. Proposed: the balancing authority's hourly average mix
(`est.grid_water.consumed`), with the state mix kept for the power-source buttons. It is hourly, it has a peak day, and
it is what the evidence note's section 7 uses. At Gaines Charter Township, 300 MW, pads (model 1.16), the hourly MISO mix gives
1.72 MGD and the state's annual mix 1.55 MGD, about 10% apart.

**Decision 1b:** whether pads join the default design list. Proposed: yes; it is the starting design.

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

### 4b. A grid-connected plant that doesn't carry everything

The grid-connected gas scenario today sizes the plant N+1 for the 1-in-10 hottest hour and runs it first every hour,
so the grid serves only when two units are out. At Gaines the grid's share comes out 0.4% of the year's MWh at 100 MW,
0.03% at 300 MW and 0 at 1,000 MW (100 draws). That is one arrangement, not the usual one. Proposed, with the same
residual rule:

- **A fixed share:** the plant carries a firm MW (the campus's average load, say), and the grid takes the rest and the
  peaks. `Gas.firm_mw` already does this; it needs only a stored scenario.
- **Bridge power:** the plant until a grid connection date, then grid first with the plant as backup. Needs a switch
  date in the scenario (a year index in the run).
- **Buying grid power when it's cheaper:** an economic rule (run the plant only in hours above a price or load
  threshold from EIA-930) [A]. Harder to defend without prices; listed, not proposed for now.
- **Availability:** unit availability is sampled at 0.90-0.97 [A], with NERC GADS not read. Check it against GADS
  equivalent availability for combined cycle, turbines and engines before any of these go on the site.
- **What the site says either way:** the utility may still have to hold capacity for the whole load in case the plant
  trips, unless the contract makes the campus interruptible. The grid's energy share and its capacity obligation are
  different numbers.

**Decision 4b:** which grid-connected variants to store. Proposed: the current one and the fixed share at the average
load.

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
