# 0030: What the optimizer's plans need from the packages: river and inland-lake water, reclaimed water, reuse, grid air, dated phases

Status: **proposed Dec 20, 2026; decided the same day (Andrew agreed decisions 1-7 as proposed). Part D built Dec 20 (branch `supply-phases`, as built under Part D).** Every number cites a source or is marked [A]. Regulatory
citations marked [to verify] are read against the rule text before anything is built, as the state rules were (Nov 20).

## Why

Northline's optimizer (northline `engine/modules/optimizer.py`, note `docs/design/optimizer.md`, PR #107) lists every plan for a data
center site across cooling × water source × used water × power. At Copper Ridge (Town of Culpeper, Virginia, 300 MW IT [A]), 212
of its 300 plans can't be expressed in waterledger 3.35.0. Three of the optimizer's nine gaps are being fixed in the session
`wl-supply-fixes`: grid factors for PJM at Culpeper's ERA5 cell, the gas plant's flows as one balanced set, and fuel burned as an
output of `est.supply`. This note takes the other six:

| # | Gap | Plans at Copper Ridge | Where it goes |
|---|---|---|---|
| 5 | Air at grid power plants, in `Site.estimate` and `est.supply` | 88 | **0029, round 6** (most of it is built) |
| 6 | Dated phases in `est.supply` (a gas bridge, then grid) | 16 | here, part D; extends 0014 |
| 4 | Reuse of the gas plant's wastewater on site | 80 | here, part C; one reuse piece for every user |
| 3 | Reclaimed water (sewer plant effluent) as a source | 75 | here, part B |
| 2 | A river or inland-lake intake as the source | 60 | here, part A |
| 1 | Once-through cooling, or once-through with helper towers, on a river or inland lake | 57 | here, part A |

The plan counts overlap: a plan can need more than one.

Grid air comes first. Without it every grid plan shows zero air beside on-site gas, so the optimizer's "least grid dependence" and
"balanced" plans are judged on a comparison that flatters the grid. At Copper Ridge the grid plans evaporate about 1.6 MGD at
PJM's plants and show no NOx, while all gas on site shows 58 t of NOx a year (optimizer note). The emissions at the plants that
supply the campus are missing from that comparison. That is 0029's own reason for existing ("the grid alternative carries its
share").

## What the packages already have

| Needed | Already there |
|---|---|
| Grid air, hour by hour | `GridEmissionsBmi` (0029 round 2): CO2, NOx, SO2, CH4, N2O at the BA's average and marginal mix; `waterledger_data.grid930.emission_intensity(ba)` (EIA-930 mix × eGRID2023 rates); `waterledger_models.grid.fit_emissions`, the same fit as the grid water table |
| Once-through physics | `waterledger_models.once_through`: withdrawal = heat / (ρ c ΔT); forced evaporation by Diehl et al. (2013)'s heat balance. Only the natural water temperature (NOAA GLERL) and the `site.place` 5 km Great Lake test are Great Lakes specific |
| A water body's temperature as an input | `lake_water_surface__temperature` on the lake BMI and on `GasPlantBmi`'s `lake` design; a daily temperature CSV on `Site` runs |
| Intake chemistry | 0006: `water_user_intake_water_<name>__mass_concentration`; blowdown concentration = intake × cycles; return loads |
| Withdrawal limits | 0006: `water_user_water__withdrawal_volume_flux_limit`, with dry coolers and chillers taking what the limit removes |
| Where a gas plant's water comes from and goes | `Gas.supply` (`surface`, `ground`, `utility`), `Gas.discharge` (`sewer`, `source`, `stream`, `none`) |
| Reuse on the campus | `Site.wastewater = "reuse"`: `scenario.reuse_taken` cuts withdrawal to consumption less condensate, with staff water as a floor |
| Sewer plants near a place | `waterledger_data.wastewater` (nearest, rank, the place's own plant first) |
| Dated phases | Basin Ledger's schedules (dated phases and scale multipliers), used for existing campuses (0028 §4.11) |
| State through a restart | 0024's `get_state`/`set_state` |

So none of the six needs new physics except the river's temperature and the mixing below an outfall. The rest is wiring, sources
and settings on pieces every user already shares.

## Rules this note holds to

- **Same treatment for every user type.** A source, a cooling design, a reuse train or a dated phase is a shared piece. The data
  center, the battery cell plant, the gas plant and any later type take it the same way. Exceptions are written down with a reason
  (0010, item 1).
- **Estimates true to physics.** A rule never changes a number (Nov 1 rule). A physical limit does: a river can't give more water
  than it carries, and a sewer plant can't deliver more effluent than it treats. Rules such as 316(b), a state's temperature
  standard or a withdrawal permit are reported beside the number as flagged notes. They can be set as operating limits through
  0006's limit input, as 0029's tier 1b does for air.
- **Every balance closes, held by tests:** water, energy, dissolved mass and carbon, every step, for every user and the run as a
  whole.
- **Nothing double counted.** Reclaimed water is effluent that no longer reaches its stream. A gas plant's reused wastewater is not
  also counted as returned.
- **Michigan's Great Lakes handling doesn't move.** Every Great Lakes result stays the same to the last bit, held by the existing
  lake tests (`tests/test_lake.py`) plus a test per new path.
- **One MODEL_VERSION.** New outputs with nothing else changed are a package release. A change to a number already published is a
  model version step (1.18 to 1.19) with every state's cells rerun.

---

## Part E (first): grid air in `Site.estimate` and `est.supply`, as 0029's round 6

**What it computes.** For every user, beside `grid_water`, a `grid_air` block: tons a year and kg on the peak day for CO2, NOx (as
NO2), SO2, CH4 and N2O at the BA's plants. Average and marginal, as grid water has them. `est.supply` gives the same for each
scenario's residual grid hours, so a share plan's grid air falls with its grid share hour by hour instead of being scaled from the
year's figure.

| Piece | How | Source |
|---|---|---|
| Hourly rates | `national.era5.grid_factors` gains an emissions sibling, `grid_emission_factors(cid, times, temps, bas)`: `fit_emissions` on each BA's `emission_intensity` hours, paired with the cell's temperature in the same UTC hours, the same screening and fallbacks as `grid_factors` | EIA-930 (hourly mix); eGRID2023 (rates by BA and fuel class, with EIA-930's "other" taking eGRID's residual) |
| A user's grid air | each hour, the user's grid MWh × the hour's rate, average and marginal | as above |
| Stored runs | the cell runs store the hourly grid air per 100 MW, as they store grid water | |

**How it fits.** Nothing new: `GridEmissionsBmi` already pairs with `GridWaterBmi` in Basin Ledger. This puts the same pair behind
`Site.estimate`. Every user type with electricity takes it (0010 item 4, grid water for the user's own hourly electricity, gains
its air). The gas plant's stated exception stands: its own electricity isn't drawn from the grid.

**Balance and tests.**
- Each hour, grid air = grid MWh × rate, for each species; a year's total is the sum of its hours (a test).
- A plan with no grid hours has zero grid air; on-site air + grid air at a 50% share sits between the two ends (a test on the
  optimizer's three share steps).
- Each BA's average rates, weighted by its 2023 generation, return eGRID's BA total within 5% for the median BA, as round 2 found
  (`docs/methods/power_air/README.md`). That check becomes a test across every BA with a table.
- The emission fit uses the same EIA-930 hours as the water fit, so it inherits `wl-supply-fixes`' PJM fix. A test that every BA
  with a grid water table also has an emission table.

**Version.** New outputs only, no water number moves: a package release, no model version step (0029's rule).

**Cost.** Small: one function beside `grid_factors`, the fields on `Estimate` and `SupplyScenarioEstimate`, tests, and a rerun of
the stored cells to add the hourly air. About one working session, after `wl-supply-fixes` lands. Northline's optimizer then
replaces its "Air is on-site only" caveat with a grid NOx and CO2 column.

**Which rate the optimizer ranks on** is decision 2.

---

## Part D: dated phases in `est.supply` (a gas bridge, then the grid)

**What it computes.** A scenario with phases: an ordered list of (start date, scenario), each phase a 0014 scenario. A bridge is
two phases: on-site gas islanded or firm, then the grid from the connection date, with the gas plant removed, kept on standby
(0008 part 4's backup hours) or kept firm (a setting). The campus's own build-out can be phases too, as load multipliers by date,
in the same schedule Basin Ledger already reads for existing campuses (0028 §4.11). One format, read in both places.

Reported for each phase: the same results a scenario gives now, by year. Reported for the whole: the dated timeline, and totals
over a stated horizon (water in acre-feet or million gallons, fuel, each species, unserved MWh).

**How it fits.** Phases don't change physics. Each phase runs on the same weather draws (common random numbers, as 0007 compares
plants), so the difference between phases is the plan and not the weather. Within a phase nothing changes from 0014. Basin Ledger's
dated phases are the reference: a phase list from `est.supply` should replay in Basin Ledger to the same annual numbers on the same
weather (a cross-check, not a dependency).

**Bridge plant [A].** Bridge gas at data centers built so far has mostly been engines or simple-cycle turbines (0023, PR #37). The
default bridge plant is engines on radiators, a setting, with the phase's air from `waterledger_models.air` on its own hourly fuel.

**Balance and tests.**
- Each hour of each phase: gas + grid + unserved = load (0014's balance, unchanged).
- The phases tile the horizon: no gap, no overlap; the hours sum to the horizon's hours (a test).
- Horizon totals = Σ phase annual results × phase years, exactly, with a part year pro rata (a test).
- A one-phase scenario gives today's `est.supply` results to the bit (a test).

**Version.** New capability, no published number moves: a package release.

**Cost.** Small to medium: a schedule type shared with Basin Ledger's, an aggregation in `estimate_supply`, the results type, tests.
About one session. The optimizer then judges a bridge on its years instead of on the worse of its two phases.

### Part D as built (Dec 20, 2026, branch `supply-phases`)

- **The plan** (`waterledger_models.supply.phases`). `Phased(phases, load=None, horizon_years=20)`: `phases` is an ordered list of
  (start date, 0014 `Scenario`); `load` is the campus's build-out in Basin Ledger's phased-user format (`basinledger.phases`:
  `[{from, mw, multiplier}]`, the campus off before its first phase; `config` is refused, since an estimate has one design). `mw` becomes a
  multiplier of mw over the site's IT MW [A: the campus's electricity scales with its IT capacity].
- **Segments.** `segments()` cuts the horizon wherever a phase or a load step starts. Each segment has one scenario and one load
  multiplier. The horizon starts at the first phase and runs 20 years of 365.25 days [A, decision 7], the runs' 8,766-hour year.
- **Sizing.** Each phase is sized once (0014 decision 6) at the highest load multiplier it sees [A: a plant is built for the largest
  load it carries in that phase]. A phase's gas plant with no units of its own, and the same technology, design and unit size as the
  previous phase's, is that plant kept as built and takes its units.
- **Two additions to the 0014 scenario.** `Scenario.load_multiplier` scales the hourly load for sizing and dispatch; 1.0 multiplies by
  one, so today's numbers stay the same to the bit. `Gas.standby_hours` runs a plant only in that many hours a year, spread evenly [A],
  serving the load up to its units, with the grid residual taking the rest.
- **The bridge** (`bridge(start, connection, gas=None, after="removed", ...)`). The bridge phase is on-site gas, islanded by default.
  The default plant is engines on radiators in 20 MW units [A: the unit size of the research note's overbuild arithmetic,
  docs/research/power-supply-water.md; `gas.physics` has no engine unit size of its own]. From the connection the grid serves the
  campus, with the plant handled by `after`:
  - `removed`: the plant is gone;
  - `standby`: the plant runs 100 hours a year [A: the federal limit on maintenance and readiness runs for emergency engines, 40 CFR
    60.4211(f)(2) and 60.4243(d)(2), to verify; 0008 part 4's testing hours]. A place's grid outage hours (EIA-861 SAIDI) can be added
    through `standby_hours`;
  - `firm`: the plant carries the load up to its units every hour, or `firm_mw`.
- **Common random numbers.** Every distinct (phase, load) runs as a 0014 scenario in one `est.supply` call. All phases share the
  place's hours, the campus's draws and the supply's own draws by index.
- **Results** (`est.supply_phases[name]`, `waterledger.supply_phases`). `segments` holds each segment's 0014 results and a year's
  values:
  - local water and the grid's water on the average and marginal mix, million gallons;
  - the gas plant's fuel (MMBtu HHV) and net MWh;
  - its stack air by species, metric tons (`waterledger_models.air` on its fuel, at the technology's default controls);
  - unserved MWh.
- **Rolling up.** `by_year` takes each segment's share of a calendar year (days / 365.25), so part years count pro rata. `phases` gives
  each phase's rows and totals. `totals` is the sum of annual values times years, so it equals the sum of `by_year`. A percentile of a
  total is the sum of the segments' percentiles [A: the draws are paired, so this is close to, not exactly, the percentile of the sum].
  A key unknown in any segment (a grid residual with no hourly grid table) is left out of the totals, with a note.
- **Not yet in a segment's year.** Air at the grid's plants joins with Part E. The cross-check against Basin Ledger's dated phases on
  the same weather is not built.
- **Tests** (`tests/test_supply_phases.py`):
  - gas + grid + unserved = load every hour in each phase of a bridge, for each `after`;
  - segments tile the horizon with no gap or overlap, and their hours are the horizon's;
  - totals equal the segments' annual values times years exactly, and the by-year and per-phase sums within 1e-12;
  - a one-phase plan gives `est.supply`'s results to the bit, sizing included;
  - a bridge's plant is kept as built after the connection.
- **Copper Ridge** (Town of Culpeper, VA, 300 MW IT on towers [A], 40 draws, p50 over 20 years from 2027 [A]; one run, Dec 20). The
  bridge is 21 engines (N+1) islanded until Jan 1, 2030 [A], then PJM:

  | Plan | Fuel, million MMBtu | Grid water consumed, average mix, MG | NOx at the plant, t |
  |---|---|---|---|
  | all grid | 0 | 11,341 | 0 |
  | bridge, plant removed | 54.0 | 9,639 | 7,405 |
  | bridge, plant on standby | 57.5 | 9,529 | 7,884 |
  | bridge, plant kept firm | 360.2 | 0 | 49,357 |
  | all gas, islanded | 360.2 | 0 | 49,357 |

  Kept firm with no `firm_mw`, the 21 engines carry every hour, so the plan reads as all gas. The engines are radiator cooled, so the
  plant's own water is zero in every row.
- **Version.** New outputs; no published number moves. `MODEL_VERSION` stays 1.18.

---

## Part C: reuse of wastewater on site, one piece for every user

**The finding behind it.** The campus's reuse today (`scenario.reuse_taken`) cuts withdrawal to consumption less condensate. That
is full recovery with no brine. A treatment train that concentrates tower blowdown makes a reject stream that has to go somewhere:
to the sewer, to evaporation ponds or a crystallizer (consumed), or hauled. With no brine the campus's reuse is slightly better
than physics allows. The gas plant has no reuse at all (`Gas.discharge`: sewer, source, stream, none), so the optimizer can't
express "the gas plant's wastewater reused on the campus" and the same idea is treated two ways. One piece fixes both.

**What it computes.** A shared `reuse` piece in `waterledger_models` (beside `heat_rejection` and `once_through`), taken by any
user's wastewater: blowdown, demineralizer reject, pad bleed.

| Setting or parameter | Range or value | Source |
|---|---|---|
| Recovery (product over feed), RO on blowdown | 0.70-0.85 [A] | 0014's demineralization recovery 0.70-0.80 [A]; source to find (EPRI or DOE NETL on blowdown recovery) |
| Where the brine goes | `sewer`, `evaporated` (ponds or a crystallizer: consumed), `hauled` (leaves the basin, reported) | a setting |
| Where the product goes | the user's own makeup, or another user on the site (the campus's towers taking the gas plant's product) | a setting |
| Treatment energy | kWh per m3 of feed for RO; a brine concentrator's kWh per m3 if `evaporated` | [A], sources to find; it is electricity like any other, so it carries grid water and grid air |

Mass: the product carries a share of the dissolved mass (RO salt passage [A]); the brine carries the rest. The cycles a tower can
run on product water are the user's own setting, unchanged.

**How it fits.** The user's waste stream becomes the reuse train's feed. The product is a source to the receiving user (Part B's
source types include "on site"), and the brine is a return by destination (0028's returns by destination, B1). A gas plant's
`discharge` gains `reuse`; the campus's `wastewater = "reuse"` moves onto the same piece. A gas plant's product going to the
campus's towers is a transfer between two users on one site, booked once: the gas plant's returned water falls by the product, and
the campus's withdrawal falls by the same amount.

**Balance and tests.**
- Water, per user, every hour: withdrawn + product received + condensate = consumed + returned + product sent + brine by destination.
- The site as a whole: transfers net to zero (a test that no water is counted twice).
- Dissolved mass: mass in = mass in brine + mass in product + drift, every hour.
- Energy: treatment electricity appears in the user's electricity, and so in its grid water and grid air.

**Version.** Moving the campus's reuse onto this piece adds a brine stream, so the campus's reuse withdrawal rises a little and its
electricity rises a little: a published number moves, and that's a model version step (1.19). The direction is predictable
(withdrawal up, never down), and a test holds it. Gas plant reuse alone would be new capability only. Decision 4.

**Cost.** Medium: the piece, its sources (recovery, salt passage, treatment energy need primary sources), the transfer between users
on one site, tests, and with decision 4 a rerun of every state's reuse figures. About two sessions.

---

## Part B: reclaimed water as a source

**What it computes.** `Site.source = "reclaimed"` (and the same for `Gas.supply` and every other user): the user takes treated
effluent from a named sewer plant. The plant's flow limits the supply, and its effluent quality sets the intake chemistry and so the
cycles a tower can run.

| Piece | How | Source |
|---|---|---|
| The supplier | the nearest sewer plant by `waterledger_data.wastewater`'s rule, or one named | EPA ECHO, ICIS-NPDES |
| What it can give, each month | its effluent flow (DMR monthly averages) less effluent already committed to reuse [A where not public] | ECHO DMRs |
| Intake chemistry | TDS, total P, ammonia N, chloride from the plant's DMRs where reported; else ranges for secondary or tertiary effluent [A] | ECHO DMRs; EPA (2012) Guidelines for Water Reuse, EPA/600/R-12/618 |
| Cycles of concentration on reclaimed water | lower than on potable water [A]: phosphate, ammonia and TDS limit them | Li et al. (2011), on treated municipal wastewater as cooling makeup [to verify]; a utility's own reuse agreement where public |
| Extra treatment at the user (ammonia, phosphate) | a setting, its electricity counted | [A] |

Examples, for context on the methods page, not as parameters: Palo Verde Generating Station runs on Phoenix-area effluent; Loudoun
Water supplies reclaimed water to data centers in Loudoun County, Virginia.

**How it fits.** A source is a shared piece with four kinds today and five after this: public system, wells, surface water (Part A),
reclaimed water, and on site (Part C's product). The source sets three things for any user: where the withdrawal is booked, the
intake chemistry (0006's inputs), and the physical supply limit (0006's limit input, set from the supplier's flow). The user's model
is unchanged. Where the plant's effluent runs short the user's limit binds, and 0006 moves the heat to dry coolers and chillers,
which is the honest answer for a towers plant on reclaimed water in a dry month.

**Balance and tests.**
- Water: the user's balance is unchanged. The supplier's effluent to its stream falls by what the user takes (Basin Ledger's chain,
  0028 B3 and B4; in a plain Water Ledger run, reported as "effluent no longer reaching" the named stream).
- If the user's blowdown goes back to the same sewer plant, the loop is booked once: what returns raises the plant's influent, not
  its supply to the user in the same step (a one-step lag, stated) (a test that the loop neither creates nor loses water over a year).
- Dissolved mass: 0006's balance with the reclaimed intake concentration.
- Withdrawal never exceeds the supplier's flow in any month (a test).

**Version.** New choice; no published number moves: a package release.

**Cost.** Medium: the source piece (shared with Part A), the DMR pull for a plant's flow and chemistry (ECHO is already read), the
reclaimed cycles range from primary sources, tests. About two sessions.

---

## Part A: river and inland-lake water, as a source and for once-through cooling

### A1. The water body

**What it computes.** For a site, the nearest river or inland lake within a stated distance [A, a setting; Michigan's Great Lake
test uses about 5 km], and for it:

| Quantity | How | Source |
|---|---|---|
| The water body | nearest flowline or waterbody by size class | NHDPlus HR (USGS) |
| Flow: mean annual, monthly, 7Q10 | a USGS gage on the reach, scaled by drainage area where it's upstream or downstream [A]; else NHDPlus's EROM estimates | USGS NWIS; StreamStats; NHDPlus V2 EROM |
| Daily flow for a run | the gage's record in the run's years, drainage-area scaled [A] | USGS NWIS |
| Natural water temperature, daily | a gage's water temperature (NWIS parameter 00010) where it has a record; else a logistic air-to-stream regression fit at the nearest gages with records, driven by the cell's own air temperature [A] | USGS NWIS; Mohseni, Stefan and Erickson (1998) |
| Inland lake temperature | surface temperature from a nearby record; else the regression [A] | as above; a lake model only if a study needs stratification (0024's pond is the starting point) |

**The Great Lakes stay as they are.** A Great Lake within about 5 km keeps GLERL temperatures and today's results to the bit.
`"lake"` in `Site.source` and in cooling keeps meaning a Great Lake. River and inland lake are new values (`"surface"` for the
source; decision 3 for the cooling name).

### A2. A river or inland-lake intake as the source

**What it computes.** The user withdraws from the water body. The physical limit is the flow: each day the withdrawal is at most a
stated share of the day's flow [A, a setting, default 100%: a river can't give what it doesn't carry]. Rules are reported, not
applied: the state's withdrawal permit thresholds (Virginia's VWP surface water withdrawal permits, 9VAC25-210 [to verify]; Michigan's
Part 327 already in `levels`), and for a cooling intake the 316(b) lines below.

**How it fits.** It is the source piece of Part B with kind `surface`. The source sets the withdrawal's booking (the water body),
the intake chemistry (from a gage's water quality record or [A] ranges), and the limit (0006's input, from the day's flow).
`Gas.supply = "surface"` already exists and now means the same water body.

**Balance and tests.** The user's balance is unchanged. The river's: flow below the intake = flow above − withdrawal + returns to
the same reach. Withdrawal never exceeds the set share of the day's flow (a test on a dry year).

### A3. Once-through on a river or inland lake, and once-through with helper towers

**What it computes.** The once-through module unchanged, with the water body's natural temperature and flow in place of GLERL's:

- withdrawal = heat / (ρ c ΔT), with ΔT the design rise [A, `once_through.RANGES`, 6-10 K];
- forced evaporation by the same heat balance (Diehl et al. 2013) at the day's water temperature; the river's wind function and
  error range are a setting [A]: Diehl et al. treat rivers in the same framework [to verify which wind function they used for
  rivers], and the spread is carried in `evap_error` as it is for the lakes;
- **new, the mixing below the outfall:** the fully mixed temperature rise of the river, heat returned / (ρ c × river flow), daily.
  Fully mixed is the lower bound on the rise near the outfall; a plume model is out of scope [A].

**Helper towers (the "hybrid" of once-through).** Power plants on rivers run helper towers in summer to cool the discharge before it
returns. Here the operator's rule is a setting [A]: the towers take whatever heat keeps the river's mixed rise under a target, or
the discharge under a temperature. What they take goes to `heat_rejection`'s towers on the hour's weather, exactly as a gas plant's
condenser heat does. This is the same split 0006 uses under a limit, with towers in place of dry coolers.

**Rules reported, never applied** [all to verify]:
- 316(b), new facilities (40 CFR 125.80-125.89): a design intake flow over 2 MGD with at least 25% for cooling falls under it
  (125.81). For 10 MGD or more, Track I holds the intake to about what closed-cycle cooling would take, through-screen velocity to
  0.5 ft/s, and for a freshwater river the intake to 5% of the mean annual flow (125.84(b)). For a new campus at Copper Ridge's size
  this makes river once-through unpermittable under Track I in most cases; the package says so beside the number (decision 5).
- 316(a) and the state's temperature standard: in Virginia, the maximum temperature by water class (9VAC25-260-50), a rise of
  3 C over natural (9VAC25-260-60), and an hourly change of 2 C (9VAC25-260-70). Reported as hours and days over each line, from
  the mixed rise.
- These go in each state's rules file (`waterledger.rules`), so Virginia's rules appear only for Virginia sites, as Michigan's
  appear only for Michigan's.

**How it fits.** One once-through module for every user and every water body. The data center's lake path, the battery plant's and
`GasPlantBmi`'s `lake` design all take a water body instead of a Great Lake name. Helper towers reuse `heat_rejection`.

**Balance and tests.**
- Water: withdrawn = forced evaporation + returned to source, every day (unchanged); with helper towers, + tower evaporation, drift
  and blowdown.
- Heat: plant heat = heat to the river + heat to the towers, every hour. Heat to the river = ρ c Q ΔT (a test).
- The river: heat added = mixed rise × ρ c × river flow (a test); withdrawal ≤ the day's flow (A2's test).
- Great Lakes: every published lake result unchanged to the bit (`tests/test_lake.py`, plus a test that the Great Lake provider is
  the one chosen within about 5 km of a Great Lake).

**Version.** New choices, Great Lakes unchanged: a package release. Hourly river temperature by regression is a new data path, so
its check (regression against held-out gages) goes in `docs/methods/` before release.

**Cost.** The largest of the six. A1 (NHDPlus HR, NWIS flow and temperature, the regression and its check) about two sessions; A2
one, on Part B's source piece; A3 one to two (mixing, helper towers, the state rules for Virginia and Michigan first, then the rest
under the fix-all-states rule). About five sessions in all, after Part B.

---

## Recommended order

| Order | Part | Why here | Version | Cost [A] |
|---|---|---|---|---|
| 1 | E: grid air in the estimate (0029 round 6) | without it the optimizer flatters grid plans | release | ~1 session, after `wl-supply-fixes` |
| 2 | D: dated phases | small; makes the bridge honest; one schedule format with Basin Ledger | release | ~1 session |
| 3 | C: one reuse piece, with brine | fixes a physics gap in the campus's reuse; the gas plant's reuse falls out | 1.19 if the campus moves onto it | ~2 sessions |
| 4 | B: reclaimed water as a source | builds the shared source piece A needs | release | ~2 sessions |
| 5 | A: river and inland lake, source then once-through | the most data and checking; most likely to be ruled out by 316(b) anyway | release | ~5 sessions |

E and D can run in parallel; neither touches the other's files. C and B both touch the source piece, so B waits for C's interface.

## How this folds into 0023 and 0029

- **0029.** Part E is 0029's round 6, the plain Water Ledger path of its decision 2 ("from the hourly mix × eGRID rates by fuel in
  plain Water Ledger runs"), which round 2 built as a component but never wired into the estimate. If agreed, Part E moves into
  0029 under "Tier 1 as built" when it ships, and this note keeps a pointer.
- **0023 (PR #37, on-site gas choices).** Its proposal 3 (air) is overtaken by 0029's decided tier 1 (AP-42 by control, with NSPS
  as context), so that part can close. Its proposals 1 and 2 (plant and cooling as choices, shortfall) stand, and Parts C and D here
  extend the same gas plant: `discharge = "reuse"` and a bridge phase. PR #37's file collides with `0023-served-by.md` on main and
  needs a new number when it lands (decision 1).

## Not in this note

- Gas supply competition through PyPSA (0029 decision 11, part 2).
- Per-draw flows from `est.supply` and fuel as an output: `wl-supply-fixes`.
- Plume models below an outfall; lake stratification beyond 0024's well-mixed pond.
- Groundwater for wells (a dossier row in Northline, not a package gap).

## Decisions (Andrew, Dec 20, 2026: all seven as proposed)

1. **Shape.** One note (this one) for the six; Part E moves into 0029 as its round 6 when built; PR #37's air proposal closes in
   favor of 0029 and the PR is renumbered. Decided: yes.
2. **Which grid rate the optimizer ranks on.** Marginal (the plants that follow added load), with the average beside it, since the
   comparison is a new campus against not building it. This matches 0029's study path (pypsa-bmi's dispatch, marginal plant by
   plant). Decided: marginal.
3. **Names.** `Site.source`: `muni`, `wells`, `lake` (Great Lake, unchanged), `surface` (river or inland lake), `reclaimed`, `onsite`.
   Cooling: keep `lake` for the Great Lakes and add `once_through` with a water body, or rename `lake` to `once_through` everywhere
   with `lake` kept as an alias. Decided: add `once_through`, keep `lake`.
4. **Brine on the campus's reuse.** Move `Site.wastewater = "reuse"` onto the shared piece with a brine stream (model 1.19, campus
   reuse withdrawal rises a little), or leave the campus as is and build reuse for the gas plant only. Decided: move it (model 1.19); same
   treatment and true to physics.
5. **River once-through and 316(b).** Build it true to physics with 316(b) Track I reported beside it (decided), rather than
   only once-through with helper towers. Either way the optimizer's screen, not the package, drops what a rule rules out.
6. **Stream temperature where no gage has a record.** The air-to-stream regression [A] (decided), rather than require a gage within a stated
   distance and otherwise leave once-through out at that site.
7. **Horizon for dated phases.** Results per phase plus totals over a stated horizon, default the campus's 20-year life [A]
   (decided), not per phase only.

## Sources

- U.S. EPA. eGRID2023. U.S. EIA. Form EIA-930, Hourly Electric Grid Monitor.
- Diehl, T. H., Harris, M. A., Murphy, J. C., Hutson, S. S., and Ladd, D. E. (2013). Methods for estimating water consumption for
  thermoelectric power plants in the United States. USGS SIR 2013-5188.
- Mohseni, O., Stefan, H. G., and Erickson, T. R. (1998). A nonlinear regression model for weekly stream temperatures. Water
  Resources Research 34(10), 2685-2692.
- USGS. NHDPlus High Resolution; NHDPlus V2 (EROM flow estimates); National Water Information System; StreamStats.
- U.S. EPA (2012). Guidelines for Water Reuse. EPA/600/R-12/618.
- Li, H., Chien, S.-H., Hsieh, M.-K., Dzombak, D. A., and Vidic, R. D. (2011). Escalating water demand for energy production and
  the potential for use of treated municipal wastewater. Environmental Science & Technology 45, 4195-4200 [to verify].
- U.S. EPA. ECHO, ICIS-NPDES discharge monitoring reports.
- 40 CFR 125.80-125.89 (316(b), new facilities); 9VAC25-260-50, -60, -70 (Virginia temperature standards); 9VAC25-210 (Virginia
  Water Protection permits) [all to verify].
- Design notes 0006, 0008, 0010, 0014, 0023 (PR #37), 0024, 0028, 0029. Northline `docs/design/optimizer.md` (PR #107).
