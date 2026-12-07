# 0028: Daily models for the existing water users a basin study needs

Status: **plan, Dec 5, 2026; Andrew took the four day-1 decisions and set homes at the industrial users' fidelity on
Dec 6 (section 9); third pass Dec 5, made directed (Andrew: "a very directed update that serves
both our immediate study needs and sets us up longer term"). For review by Andrew and the Dowagiac session before
anything is built.** S1 (the frame and declared user) is built, Dec 6, on branch `claude/s1-declared-user-5e1491`:
`waterledger_models.users` (frame, calendar, energy, `UserBmi`, `DeclaredUserBmi`), the conformance test, the lagoon's
mode and provenance, and `waterledger_data.records`; its done-when is met (section 8). Nothing else here is built.

The update in brief comes first. The sections after it are the reasoning and the detail:
- what was already decided (1);
- Andrew's second-pass principles (2);
- the interface (3);
- each user type (4);
- what the combined system answers (5);
- homes with numbers (6);
- Basin Ledger's part (7);
- the build (8);
- the decisions to confirm (9).

Every number cites a source or is marked [A]. The sources are in three evidence notes, gathered by web research on
Dec 5 and not yet checked line by line. Items their authors couldn't open are flagged there.
- `docs/research/existing-users/towns-and-homes.md`
- `docs/research/existing-users/food-pits-livestock-turf.md`
- `docs/research/existing-users/coupled-models.md`

## The update in brief

**The goal.** By Dec 10, every running study carries its existing water users as daily components, on one interface
that every later user type and study builds on. Three studies need it now, and they need the same core:

| Study | What it has | What it lacks | What this update gives it |
|---|---|---|---|
| Dowagiac (MI, groundwater) | the campus (`CoolingWaterBmi`), farm irrigation (SWAT+), the lagoon (built, unreleased) | 32 town systems, about 90,000 people on their own wells, food plants, pits, CAFOs, turf, augmentation wells | all of them: core, then its own types |
| Rappahannock (VA, surface water) | built by Dec 5, evening (`calibration/gw_fit_review_2026-12-03.md`, "All existing users"; forward runs t4, not yet adopted): 38 DEQ and ECHO `ReportedUser`s (`coupled/existing_users.py`, outdoor by the winter-base-rate method); 74 home-well users, one per HUC-12, at USGS's county use a person, consumed 15% Oct-Apr and 30% May-Sep [A], returned to the ground (`base/unreported_users.py`); 45 livestock and irrigation users, all consumed; three campuses on `CoolingWaterBmi`, subtracted offline from Culpeper's demand (`base/dc_users.py`) | users that answer to weather and rules (its homes' and towns' outdoor use is a fixed share, its systems a monthly record); the campuses on Culpeper's system rather than subtracted by hand; a Basin Ledger fast enough for 35,000 well cells (`set_well` rewrites the whole WEL array for each entry, so minutes a day) | its reported users as declared users that `replay` the same numbers; `SupplySystemBmi` for its systems (`constrained` to DEQ's months); `HomeWellsBmi` for its homes (`free`, outdoor from weather, each well's state); the campuses as customers on the chain (B3); one-call well setting (B12) |
| Little River (TX, Brushy Creek) | the campuses (`CoolingWaterBmi`), the grid | "municipal utilities ... none yet: the declared user"; below-threshold users; water-right diversions (its STUDY_DESIGN.md, Dec 5) | the declared user and `SupplySystemBmi`, with reuse through Basin Ledger's chain |

**What gets built, in three tiers.**
1. **The core, for all three studies (days 1-3):**
   - the shared frame, with the interface additions and the three modes (`replay`, `constrained`, `free`);
   - `DeclaredUserBmi`;
   - `HomeWellsBmi` (homes on their own wells and septic, and small systems): the same fidelity as industrial users,
     with the aquifer acting on each household well (Andrew, Dec 6);
   - `SupplySystemBmi` (towns), on the same residential and outdoor pieces, and a shared `wells` piece for every user's
     wells;
   - the conformance test;
   - the lagoon (design 0027, merged into this branch Dec 6), with provenance and the frame's `mode` added;
   - in Basin Ledger:
     - the users' weather from the same stations SWAT+ runs on (B0: release afbdb5b; reference ET as an optional
       input);
     - returns by destination (B1);
     - the `user:` route (B2);
     - a utility from a component (B3);
     - delivered water back (B4);
     - user parameters in calibration (B8);
     - modes in a run's identity (B11);
     - setting a package's well entries in one call (B12; the Rappahannock's finding);
     - a consumed-only user with no return route (B13).
2. **The Dowagiac's own types (days 3-5):**
   - `FoodPlantBmi` with wastewater storage and land application;
   - `HerdBmi`;
   - `TurfIrrigationBmi`;
   - in Basin Ledger: lake stage and soil state for rules and users (B6), a transfer from a well with a `lake_level`
     rule (B9).
3. **Later, each with the trigger that brings it forward:**
   - groundwater into sewers (B5): when a town's plant flow shows the gap, as Dowagiac's does;
   - pumping lift from the head (B10) and the plants' and dairies' energy ratios: when a study's power question
     needs them;
   - `AggregatePlantBmi`: if a pit's plant matters beside its lake;
   - stored runs, a `Facility`, the site: if Water Ledger shows existing users.

**How we'll know it works (acceptance, per study):**
- **Rappahannock, the first real study** (its session's answers, Dec 5, late).
  - *The identity check:* its reported users, replayed as `DeclaredUserBmi` from the same series, give its ledger to
    the bit. That is the 38 DEQ systems and the 119 below-threshold users.
    - The target run is `t4_allusers_full` (WY1998-2025, from the 1997-10-01 restart; running Dec 5).
    - The check must rebuild "base 3", which is not a config but `base_run.py`'s patches: stage 3 IES run 29's
      parameters with the three `awc` set to 0, the obs3sy MODFLOW 6 builder, the wetland-seepage SWAT+ project, the
      daily strips at a 0.35 riparian share, and Motts Run.
    - Today the configs, the series and two of the three builders (`base/unreported_users.py`, `base/dc_users.py`)
      live in a session scratchpad a reboot can clear. They need a durable home before the check (the study's call).
  - *Its homes* as `HomeWellsBmi`, with the outdoor share from weather in place of 15%/30% [A], against its 6.36
    mgd (USGS 6.49) for WY2012-2023. People and the septic share come by year from the Census, in place of 1990's
    share held for every year.
  - *Its systems* as `SupplySystemBmi`: `constrained` to DEQ's months less the campuses on them (below), and
    reported in `free` as the model's skill.
  - *Its campuses* on Culpeper's system through the chain (B3), in place of the offline subtraction.
- **Dowagiac:** the 32 systems against EGLE's volumes. Cassopolis's maximum-day ratio (1.98). The homes against
  USGS's county figures. Decatur's lagoon against its DMRs (done in 0027). The food plants against EGLE and Burnette's
  permit.
- **Little River:** its utilities and diversions run as users, not inputs. Its sewer plants' DMRs check the returns.
- **Everywhere:** every component closes water and mass every step in every mode, and Basin Ledger's ledger pairs
  close.

**What sets us up for the longer term.**
- **One interface,** Basin Ledger's roles plus the additions in section 3. It becomes public API under the 3.x
  promise when it is released. Each later user type is the frame plus its own demand: a fab, a hydrogen plant,
  a mine.
- **Reported and modeled users on equal footing.** A study starts every user at the level its record supports and
  moves it up when the evidence does, without changing its links.
- **Each tool to its purpose** (section 2's table). Basin Ledger stays a coupler; the physics stays in the models.
  Records and coefficients stay in the data packages. Basinworks and the scenario builder place any user by kind,
  through Basin Ledger's placement, with no new code per type.
- **What ties a user to the other systems:** water by destination with its mass, and electricity and fuel. Water,
  land, power and gas can then be weighed together (section 5).

**What is not in this update.**
- Farm irrigation: SWAT+'s decision tables already do it.
- Sewer plants as models.
- Each household well as its own user (section 6: grouped, with each well a reporting point).
- Grid water inside users: the grid component does it from their electricity.

## Why

Andrew, Dec 5, 2026: every basin study models all the existing water users it can, through Water Ledger, before
calibration. In the Rappahannock the below-threshold use that was missing was about half the observed drought low
flow at Fredericksburg. For the Dowagiac he wants each user to be a waterledger model stepped daily in the linkage:
"the model is what I want to use not the standing estimates". The daily feedbacks between users, streams and
groundwater are one of the study's main points. On the first draft he added that modeled and reported users both have
a place, and that not every user needs an energy balance (section 2). So reported data (EGLE, DMRs, SDWIS, Census)
drive a user where they are the best record, hold a model's totals in history, and check it everywhere.

waterledger-models has components for data centers, battery cell plants, gas plants, the grid, cooling and tailings
ponds, and (built, not released) the wastewater lagoon. Basin Ledger 0.32.0 has utilities with customers, sewer,
septic and leaks; wells and returns over many cells; a reported-data user; land application; and transfers. What
is missing is the physics of the ordinary users: a town's demand on a hot week, a home's well and drainfield, a
cannery's season, a pit, a herd.

## 1. What is already decided

The notes were written before a real basin was in front of them, so they are a starting point, not the final word.

**Design 0010 (Nov 9-12): one contract for every water user.**
- One set of roles at every level, and they are Basin Ledger's:
  - withdrawal, gain, consumption, return, storage;
  - return temperature, constituents as mass fluxes, power;
  - a withdrawal limit as input.
- The balance closes every step: withdrawn + gain = consumed + returned + change in storage.
- Return by destination: `to_sewer`, `to_source`, `to_stream`.
- A type is three pieces: a model (numpy only, with a BMI component), a facility in `waterledger`, and tests,
  including a shared conformance test.
- Downstream reads only roles and declared hooks. Never a branch on type.
- One `MODEL_VERSION`, raised when any number changes. `MODELS` records what each version changes.
- **"Later, the declared user."** A type with no process model: withdrawal, return fraction and destination,
  concentrations and power, as declared ranges. It is the test that the contract isn't shaped by cooling.

**Design 0010's standard treatment (Nov 10).** Every type gets what data centers get, from shared code, unless its
physics has no counterpart, and each exception is written down. There are twelve items:
- designs;
- the shared Monte Carlo runner;
- standard loads;
- grid water;
- balances;
- a BMI component with limit, dry mode and dissolved mass;
- stored cell runs;
- a place-based estimate;
- sourced parameter ranges;
- a check against real figures with nothing tuned;
- sensitivity;
- methods notes.

The site standard is reserved as note 0013. Section 3 says which items apply to existing users.

**Designs 0024, 0025 and 0027: users that keep state.**
- `get_state`/`set_state` on `ScalarPointBmi`, exact to the bit, so scenarios start from a shared warm-up.
- The cooling pond's surface energy balance is reused by the tailings pond and the lagoon.
- Returns split into `stream_return` and `ground_return`, each with its own mass. One Basin Ledger route serves all
  three ponds.
- The lagoon (0027) added two things. An **inflow** role: water received from another system, not withdrawn, so
  inflow + withdrawal + gain = consumption + return + change in storage. And shared surface-weather estimates in
  `waterledger_models.weather` for frameworks that set only temperature and humidity.

**Design 0026: a thermal plant's heat and water tied.** Every step closes two balances, energy and water, and tests
hold them together. Same principle here: where a user's water follows from something physical (a herd's heat load, a
lawn's ET, a plant's tonnage), the model keeps that tie.

**Basin Ledger's ideas note, item 6: the generic ("ghost") user.**
- It is defined only by what is known: a rate, a permitted volume, a seasonal pattern or a reported series; the
  source; consumption as a fraction range; where and when water returns; quality as concentrations, loads or permit
  limits. An unknown constituent is left blank, not guessed.
- Each output is labeled with its provenance: declared, permit, reported or range.
- Uses: existing users from reported data; proposals with almost no detail; scaling up at a point until a reach
  breaks.
- Evidence levels: 1 generic, 2 ratio-based, 3 process model. A user moves up a level only when the evidence
  supports it.
- Its home was left open; `waterledger-models` was named as one possibility. The same note lists food and meat
  processing, large livestock, irrigation wells and bottled water as users under discussion. Andrew finds bottled
  water interesting.

**Memory and standing rules.**
- *Water users come together* (Nov 4) and *Basin Ledger stays a coupler* (Dec 5): a user's physics lives in
  waterledger-models. Basin Ledger keeps maps, step order, routes, rules and balance checks. The rule is a default,
  with nuance: physics can sit in Basin Ledger when it needs several models' state at once, when a faithful wrapper
  can't add it, or when it is the simplest honest bookkeeping. Then it stays small, is marked [A] and is replaceable
  by a component.
- *Same treatment for every type* (Nov 10): fix a gap by building the shared piece, never by patching one type.
- *Existing users through Water Ledger* (Dec 5): every study lists every user class at its build (in or out, how,
  from what source). A gap goes to Andrew before calibration. Existing campuses are Water Ledger users, subtracted
  from a utility's total so nothing is counted twice.
- *Users run daily as models* (Dec 5): don't default to ReportedUser or flat per-capita constants. A user is worth a
  model when it has a per-step feedback with the linked models, or an operation that changes with information in
  them. The precomputed 30-year runs are a fallback only.
- *Basin Ledger's purpose* (Nov 25): the existing use system is modeled at a meaningful level, including towns with
  customers, sewer and septic, leaks, pumped storage, quarries, irrigation and domestic wells. "Holding off on any of
  these would have been a mistake."
- *Every impact has options* (Nov 19) is a calculator rule. Here it means each user's outputs should show what would
  lower its effect (a restriction stage, a return moved, storage), not only the effect.

**Andrew's notes on this plan (Dec 5, through the Michigan study session).**
1. Homes on their own wells: he hadn't planned to put residential self-supply in Water Ledger, but it is fine if
   the study needs it. He asks whether each well would be modeled, what that costs in compute here and in later
   studies, and what it is worth. Answered in section 6.
2. Towns: "the municipal supply is more of a industrial thing and should fit in more naturally to what we have
   already done." A town's system is treated like the industrial users (intake or wells, demand, losses, plant,
   outfall), and its relation to the generic extractor is stated. Section 4.
3. The lagoon (waterledger `wastewater-lagoon`, Basin Ledger `utility-outfall-to-user`) is held to be folded into the
   same release as this work. Section 8.

## 2. Reality first, and each tool to its purpose (second pass)

Andrew, on the first draft (Dec 5): "let's focus on modeling reality well, having a good balance of modeling needs met
and keeping our tools to their purposes. I understand the tension between modeled and reported users, but being able
to do both is reasonable and important not every source will need an and energy balance model. But a big selling
point on this ecosystem is our ability to combine the human and natural systems, users, surface, ground water, urban,
rural systems, electricity, gas, all to draw important conclusions and recommendations from our modeled systems."

What changed from the first draft:
- **Reported and modeled are both first-class.** A good record is the most real thing a study has for its history.
  A model is what responds to weather, rules and scenarios. Every component can run either way, and in between
  (the three modes below).
- **Each user enters at the evidence level its data and its question support.** Energy and storage balances are kept
  for where the physics is the answer. Ratios with a weather term, or a declared record, serve everywhere else.
- **Each user reports what ties it to the other systems:** water by destination with its mass, and electricity and
  fuel where they can be known. The conclusions come from the combination (section 5).
- **Each tool keeps its purpose.** Records and coefficients belong to the data packages; user physics to
  waterledger-models; the land, streams and aquifer to SWAT+, SWMM and MODFLOW 6; coupling and reporting to Basin
  Ledger; electricity to the grid component.

### Each tool to its purpose

| Tool | Holds | Doesn't hold |
|---|---|---|
| SWAT+ (swatplus-bmi) | land, soils, crops; farm irrigation by decision tables; fertilizer and manure as management; urban land's runoff; channels and on-stream lakes | any user's process |
| MODFLOW 6 | the aquifer; a well's physical limit (`AUTO_FLOW_REDUCE`, MAW's rate scaling); lakes (LAK), pit lakes, kettles; groundwater into sewers as drains at the pipes' depth | demand |
| EPA SWMM (Basin Ledger's nested sites) | a campus's or a town core's drainage, where a study needs it | |
| waterledger-models | every user's physics and its reported form: demand, process, storage, returns by destination, mass, electricity and fuel; the three modes | routes, maps, the grid's dispatch |
| waterledger-data and the study's data packs | the records and coefficients: USGS county use, EGLE volumes, ECHO DMRs, SDWIS, CWNS; loaders that hand a component its record | models |
| Basin Ledger | maps, step order, routes, rules, the ledger and its balance checks; handing each user its wells' conditions; per-user attribution | user physics |
| The grid (waterledger `grid`, pypsa-bmi) | electricity: dispatch, power plants' water, the grid's water for a user's electricity | |
| Gas | an on-site gas plant is a user (waterledger-models `gas`); fuel-supply intensities are data (waterledger-data) | |

### The evidence ladder

The levels are Basin Ledger's ideas note's: a user moves up only when the evidence supports it.
1. **Reported or declared:** the record, or what's known (a permit, a rate, a share).
2. **Ratio:** use per person, per head or per ton, with a weather term where one is known (a herd's water per °C,
   a lawn's ET).
3. **Process:** a balance that keeps state: a pond's or lagoon's heat and water, a storage that carries water
   across seasons, a root zone.

Each type in section 4 states its default level and when a study would move it.

### Three modes for any user

Every component built on the frame (section 3) takes `mode` [A: name]:
- **`replay`:** the record, day by day.
  - Where the record is monthly or annual, the month's or year's total is spread over the model's daily shape.
  - Destinations, mass, electricity and fuel come from the type's ratios.
  - Limits and rules still act: a replayed user under curtailment takes less, and reports the unmet part.
- **`constrained`:** the model runs day by day, and its totals are held to the record over the record's period.
  - The factor for each period comes from a standalone run of the component on the study's weather before the
    coupled run [A]. That run is cheap: a year of a daily user is milliseconds.
  - The factor is reported each day, so a factor far from 1 flags a model or a record to look at.
  - **For a town, the difference goes on outdoor water first** (Andrew, Dec 7). A model over the record comes off
    outdoor down to zero; a record over the model goes on outdoor up to `outdoor_absorb_max` times the period's
    modelled outdoor (1.0 [A]); any rest scales the classes alike, so a winter excess lands on indoor. Indoor use is
    steady, and a month's departure is lawns and weather. Scaling every class alike put Round Rock's summer into the
    sewer: its shed's July-August over January-February came out 1.33, against the plants' 1.00 (Little River, study
    5d859f1).
  - Under a binding limit the coupled run takes less than the record, and says so.
- **`free`:** the model alone. For scenarios, future climate, years with no record, and any user a scenario changes.

**Which mode, when** (decided by Andrew, Dec 6, Q2):
- *History runs (warm-up, calibration, validation):*
  - `replay` where the record is daily (DMRs, a lagoon's discharges);
  - `constrained` where it is monthly or annual (EGLE's volumes, a town's monthly pumping);
  - `free` where there is none (homes, pasture herds, small turf).

  So the calibrated hydrology sees real volumes with realistic daily timing, and each user still answers to limits
  and rules every day. That keeps Andrew's Dec 5 point that users run as models in calibration too.
- *Scenarios:* `free` for every user the scenario changes or whose behavior answers to it (climate, a drought rule,
  a new neighbor's drawdown).
- *A scenario and its base always run each user in the same mode,* so a difference is never a change of mode
  (Basin Ledger checks it, B11).
- *The model's skill:* `free` against the record in a history run is each type's check (standard treatment item 10).

**The 30-year precomputed runs** stay a fallback, not used for existing users [A]. A daily user's step is cheap, and
the study's weather is the linkage's.

**Calibrating a user.** A user's own settings are fit to its own record standalone first (`free` against the record,
on the study's weather), outside the joint calibration. The joint PEST++ run then takes the few settings that touch
the hydrology (indoor use, outdoor application ratio, seepage, leaks) as parameters with priors from that fit (B8).
Nothing in the package is tuned.

## 3. The common water-user interface, and what of the standard treatment applies

### Roles and the additions this plan needs

The roles stay design 0010's and Basin Ledger's. Existing users need five things the current names don't fully give.
Names not used by a built component are [A: name].

| What | Name | Who needs it | Status |
|---|---|---|---|
| Water received, not withdrawn | `water_user_water__inflow_volume_flux` (+ `water_user_inflow_water_<sp>__mass_concentration` in) | lagoon; a plant fed by a town's sewer; a town's plant fed by another's | built in 0027 |
| Returns by destination | `..._stream_return_...`, `..._ground_return_...` (built in the ponds), plus `water_user_water__land_return_volume_flux` and `water_user_water__sewer_return_volume_flux` [A: name]; `return` is their sum; mass per destination as the ponds do (`water_user_<dest>_return_water_<sp>__mass_flux`) | every type | half built |
| Demand not met | `water_user_water__unmet_demand_volume_flux` | every type with a demand | built in the tailings pond |
| What the source delivered, given back | `water_user_water__delivered_volume_flux` [A: name], an input for the next step | stateful users on wells or intakes | new (section 7, B4) |
| A restriction stage, by use | `water_user_outdoor_water__restriction_fraction` [A: name], 0-1, the share of outdoor use cut | towns, homes, turf | new |
| Electricity and fuel | `water_user__electric_power` (a role now); `water_user__fuel_power` [A: name] for 0010's `fuel_mw` | every type, at its level: a town's pumping and treatment, a plant's process and boilers, a dairy's milking and cooling | power built, fuel new |
| The source's head or stage, in | `water_user_source_water__head` [A: name], m, yesterday's head in the well's cell or the intake's stage | towns and plants on wells, for the pumping lift (B10) | new |
| Provenance | a label per output in the component's metadata: reported, permit, ratio, model; and the mode | every type | new |
| Each well's conditions, in (arrays, one entry per well) | `water_user_well_water__head` [A: name], m; `water_user_intake_water_<sp>__mass_concentration` (`CoolingWaterBmi`'s name) and `water_user_intake_water__temperature` (the ponds' name), given per well | `HomeWellsBmi`; any user through `wells` | new as arrays; the concentration and temperature names exist |
| The wells' state, out | `water_user_wells__short_count`, `__dry_count`, `__over_standard_count` [A: names], with the standard named in the metadata | `HomeWellsBmi`; any user through `wells` | new |

Destinations: `sewer` (to another system's plant), `stream` (a direct discharge), `ground` (drainfields, leaks,
seepage), `land` (fields, spray irrigation, lawns' runoff and percolation through SWAT+). 0010's `to_source`
(once-through water) is the `stream` route back to the source's channel. Water that leaves the basin in product
(bottles, cans, milk) is consumption, reported on its own as `water_user_water__product_volume_flux` [A: name] so a
study can see it.

**Weather in: the same weather the hydrology runs on.** Every user reads the weather SWAT+'s stations give its
place, so users, land and streams see the same days.
- **What the studies have.** The Dowagiac's SWAT+ runs on 227 gridMET stations, one per 4 km cell, WY2009-2025.
  Each has precipitation, maximum and minimum temperature, solar radiation, humidity (from specific humidity) and
  wind at 10 m (`scripts/gridmet_extra.py`, `scripts/swatplus_weather.py`). Its Basinworks pack also carries
  gridMET's reference ET. Basin Ledger can instead drive SWAT+ from AORC (hourly, about 1 km, with pressure and
  longwave) or take a NextGen run's forcing.
- **What reaches the users.**
  - Basin Ledger 0.32.0 passes temperature (an hourly curve between SWAT+'s daily minimum and maximum) and humidity.
  - The lagoon-route branch (afbdb5b, unreleased) adds precipitation, solar radiation and wind from the same station
    files, each the day's mean rate all day.
  - With it, a user sees all five of SWAT+'s variables. Its release is part of the core (B0).
- **Reference ET.** Lawns, turf and herds work from reference ET. Two ways to get it:
  - computed in the component from the five variables (FAO-56 Penman-Monteith, the ASCE grass reference gridMET
    uses);
  - set from outside, as `atmosphere_bottom_air__reference_evapotranspiration_volume_flux` [A: name] (m s-1): the
    pack's gridMET ETo through B0, or SWAT+'s own PET if swatplus-bmi passes it.

  When it is set, the input wins. The check: the computed and the pack's ETo agree within a few percent at the
  stations [A], so either way users and SWAT+ see one atmosphere.
- **Not passed, with the fallbacks.**
  - Pressure: gridMET has none. The components use the elevation's standard pressure [A], better than sea level in
    upland basins. AORC's pressure passes where a study uses AORC.
  - Longwave: estimated from temperature, humidity and the cloud the day's shortwave implies (0027's shared
    estimates). AORC's passes where a study uses it.
  - A station whose variable SWAT+ generates itself (`sim`) has no series. The component uses the 0027 estimates and
    says so in its provenance. Not the case in the Dowagiac, where every station is measured.

### The standard treatment for existing users

| Item | For existing users | Why |
|---|---|---|
| 1 Designs | no | an existing user's design is what it is; scenario designs (a town's reuse, a plant's dry cooling) come from the type's own settings |
| 2 Shared Monte Carlo runner | no, for now | no stored runs (item 7); the study's calibration ensemble carries the uncertainty |
| 3 Standard loads | no | the load is the day's demand from weather and calendar |
| 4 Grid water | **through the grid component**, not the user | each user reports its electricity and fuel (above); the grid's water for that electricity is the grid's job, summed by utility territory when a study asks |
| 5 Balances every step | **yes** | the conformance test runs over every new component |
| 6 BMI with limit, dry mode, dissolved mass | **yes**, with the inflow and destination additions | limits and rules are the feedbacks; dry mode only where a dry design exists |
| 7 Stored cell runs | no | the daily step replaces them; revisit if Water Ledger's site ever shows existing users |
| 8 Place-based estimate (`Facility`) | not now | Basin Ledger studies don't need a facility; the declared user is 0010's test of the contract and gets one when the site wants it |
| 9 Parameters with ranges and sources | **yes** | they become the priors in each study's PEST++ calibration |
| 10 A check against real figures | **yes** | EGLE volumes, DMRs, permits, SDWIS; nothing tuned in the package |
| 11 Sensitivity | **yes**, light | Morris on each type's parameters, so a study knows which to calibrate |
| 12 Methods notes | **yes** | short and long, per type |

Each "no" is written into the type's design note as its exception, with this reason.

### Shared pieces (one place, every type)

`waterledger_models.users` [A: name], numpy only:
- **`frame`:** one day of any user.
  - Demand by use (what the type computes) and the limit's shortage policy (which use is cut first; unmet demand
    reported).
  - Production = demand / (1 - losses), as WEAP writes it (Yates et al. 2005). Water then goes to its uses, to
    consumption and to the returns by destination.
  - The balance check, and a mass ledger per destination.
  - The three modes (section 2): a record's reader, its spread over the daily shape, the constrained factor and its
    standalone run.
  - The declared user is the frame with a declared demand. Every other type is the frame with a modeled demand.
- **`energy`:** electricity and fuel at the ratio level.
  - Pumping: ρ g Q H / η, with H the lift from the source's head (B10) to the delivery pressure. Cassopolis holds
    47-52 psi at its tank's base (Wightman 2019); η 0.6-0.7 [A].
  - Treatment and sewage: kWh per m3 by process. EPRI and WRF (2013) is the source to read; not yet in the evidence.
  - Process power and boiler fuel per unit of product: each type's own ratios.
- **Start simple (Andrew, Dec 6).** A home's demand begins as simple indoor use plus more water in summer: lawn
  watering, pool filling and the like. Detail is added only when a check against a record asks for it.
- **`residential`:** a home's water, simple first.
  - **Indoor:** people × a use a person, flat through the year. REU2016's 58.6 gal a person a day is the prior (down
    from 69.3 in 1999; DeOreo et al. 2016), anchored to the state's figure where it is flat, as Michigan's 72 gpcd is
    for self-supply. No end-use breakdown and no day-of-week shape at first.
  - **Summer extra:** the warm-season water on top of indoor, from three simple terms:
    - *lawns:* in the watering season, an irrigated area × an application ratio below 1 × the day's reference ET
      less recent rain. A rain-day skip, and no soil store. REU2016 found 72% of homes put on less than 70% of the
      lawn's theoretical need;
    - *pools:* a share of homes with pools [A: to source] × a fill at the season's start (late May [A]), plus
      top-ups at the open water's evaporation (reference ET) through the season;
    - *the rest* (gardens, car washing, filling): a small summer share per person [A].
  - **Check:** the summer extra against Shaffer (2009)'s winter-base-rate share (16-20% of public supply in summer,
    6-8% for the year), and the Rappahannock's systems' own winter-base-rate shares (Culpeper 12-16% in
    June-August).
  - **Loads:** septic nitrogen of about 5 kg a person a year leaving the tank and about 4 reaching groundwater (the
    Chesapeake Bay Program's panel; USGS's Wisconsin model uses 4.13); softener chloride as a share of homes [A].
  - Shared by `HomeWellsBmi` and `SupplySystemBmi`'s residential class.
- **`outdoor`:** reference ET and the watering terms.
  - Reference ET: the input where it is set (B0), else FAO-56 Penman-Monteith from the five variables.
  - The simple lawn term above is the default for homes and towns.
  - A root-zone bucket with a crop coefficient is for turf, where irrigation is the whole user (golf courses,
    campuses, school fields). Cool-season turf is 0.90-0.95 against Penman-Monteith; older "0.8 of ET" figures were
    fitted to other ET methods (Smeal et al. 2003).
- **`calendar`:** weekdays, holidays, seasonal occupancy (campgrounds, schools), production campaigns, and a
  growing-degree-day shift of a harvest campaign [A].
- **`storage`:** the lagoon's cell physics (0027), reused for a food plant's wastewater pond and a farm's manure
  storage: evaporation, rain on the surface, seepage, and windows for release.
- **`land_application`:** when, and how much, a stored wastewater can go on fields.
  - Michigan's rate cap is 7% of the most restrictive layer's saturated conductivity, 12% or 3% with other tests
    (EGLE Groundwater Discharge Guidesheet II, rev. 9/2022).
  - Plus a season, a stop on frozen or saturated ground [A: from soil temperature and water], and an annual nitrogen
    cap.
- **From earlier work:** `heat_rejection` for on-site cooling towers, `weather.surface_weather`, `ponds.physics` and
  `state`.

The components are scalar (one site or one group a component) on `ScalarPointBmi`, as every component is now. Basin
Ledger's per-user cost is about 12 µs a user-day (section 6), so a study's few hundred user components cost nothing
measurable. Arrays of groups in one component are not needed at this scale [A].

### What Water Ledger already has, reused (checked against the packages, Dec 5)

Nothing in this plan rebuilds a piece the packages have. What exists, and where the plan uses it:

| Need | Already in the packages | Used for |
|---|---|---|
| BMI plumbing, state, restarts | `ScalarPointBmi`, `get_state`/`set_state`, `state.fingerprint` (0024) | every new component |
| Ponds' surface energy balance, storage cells | `ponds.physics`, `WastewaterLagoonBmi`'s cells (0027) | `storage` (food plant wastewater, CAFO manure) |
| Weather estimates where a framework passes little | `weather.surface_weather` (lagoon branch) | the fallbacks in section 3 |
| Towers | `heat_rejection` | a food plant's large tower, only if documented |
| A campus | `CoolingWaterBmi` with limit, dry mode, return mass and temperature | existing data centers (as now in the Rappahannock and Little River) |
| Gas and the grid | `gas` plant user; `grid.RunWater`, `GridWaterBmi` | the power and gas side of section 5 |
| County water use by category | `waterledger_data.wateruse.usgs_2015` (USGS 2015 revised, every county: public supply, deliveries to homes, domestic, livestock, irrigation, golf, mining, industrial) | priors and checks for homes, herds, turf; the Rappahannock's home wells already read it |
| A home's water by state | `wateruse.home_gpd` (USGS 2015 over ACS households) | the homes' annual anchor where a state isn't flat like Michigan's 72 gpcd |
| Golf | `wateruse.GOLF` (EGLE's median, 43,500 gal/day; GCSAA's regional) | `TurfIrrigationBmi`'s check |
| State withdrawal reports | `waterledger_data.egle` (EGLE's yearly file, names removed for the site), Ohio's ODNR reader | the start of the record readers (Q10): a study needs facility names, the site doesn't |
| Water systems | `waterledger_data.supply`: EPA's Community Water System Service Area Boundaries with SDWIS population and connections, sellers and nearest systems | a town's service area, people and connections; homes are the people outside them |
| Sewer plants and who they serve | `waterledger_data.wastewater` (EPA CWNS 2022 with ECHO's flows) and served-by (0023) | each town's plant and outfall; which places are sewered |
| Receiving waters | `waterledger_data.waters` (ATTAINS listings, HUC-12 downstream links) | context for returns |
| Staff (indoor, non-residential) water | `datacenter.physics.STAFF` (EPA 2002 onsite: 7-16 gal an employee a workday; Michigan's septic criteria; 10% lost, Shaffer and Runkle 2007) | the commercial and institutional classes' prior |
| Septic rules by state | `waterledger.rules` (`septic_line`) | context only |
| Screening groundwater | `hydrology.theis_drawdown`, `stream_depletion` (Glover and Balmer) | a sanity check on the wells' states, a user's quick capture estimate |
| Facility contract | `waterledger.facilities` (0010) | not used now (section 3) |

**What is not in the packages and is new here:**
- reference ET: no Penman-Monteith anywhere yet. It goes in `outdoor`, and `weather` if other types want it;
- a residential end-use model;
- a per-ton or per-head water model;
- land application rules;
- the modes;
- returns by destination beyond the ponds' stream and ground.

## 4. The types

Summary first, then each type.

| Type | Default level | History mode | What makes it more than a record | Dowagiac users | Piece in waterledger-models | Basin Ledger needs |
|---|---|---|---|---|---|---|
| Declared user (generic, "ghost", extractor) | 1 | `replay` | nothing: limits and rules act on it | groundwater cleanups (Sundstrand GWCU to 2017), Swiss Valley ski area, any plant whose process isn't public | `DeclaredUserBmi` | none new; replaces ReportedUser in studies (decided, Q4) |
| Town supply system | 2-3 (indoor per person; outdoor root zone) | `constrained` to EGLE's annual (monthly where reported) | outdoor demand by weather; restriction stages; wells short in drawdown; pumping energy by lift; sewer infiltration by water table; lagoon storage | 32 community systems; Dowagiac WWTP; three lagoons | `SupplySystemBmi` on `residential`, `outdoor`, `energy`; its sewer to a plant or a lagoon | B1, B2, B3, B4, B5, B8, B10 |
| Homes on their own wells | 2 for the water; the wells' state from the coupled models | `free` (no record; county totals check it) | the aquifer acting on each well: water column, dry or short, nitrate and chloride, temperature; a dry well stops drawing; outdoor demand by weather; the deep-to-shallow move and septic mass | about 90,000 people, 22,300 recorded household wells | `HomeWellsBmi`, one per HUC-12, its wells as arrays, on `residential`, `outdoor` and `wells` | B1, B7, B10; B15 for temperature |
| Small non-community systems | 2 | `free` | as homes, with occupancy | 341 systems, 446 wells | `HomeWellsBmi` classes (school, campground, business) | as homes |
| Food plants and bottlers | 2 (water per ton), 3 only for wastewater storage | `constrained` to EGLE's annual; `replay` for a permit's land application reports | campaign by harvest; storage and land application windows; product water leaving the basin | Refresco Paw Paw, Burnette Hartford, Honee Bear, Knouse, Coloma Frozen, Welch Lawton (if inside) | `FoodPlantBmi` on `calendar`, `storage`, `land_application`, `energy` | B1, B6 |
| Sand and gravel pits | 1-2 for the plant; the pit lake is MODFLOW 6's and SWAT+'s | `constrained` to EGLE's annual | the dredge's sand replaced by groundwater; season | Moose Lake Aggregates, Meyer Material / Holcim Edwardsburg | `AggregatePlantBmi`, light; or the declared user | B1 |
| Livestock and CAFOs | 2 (per head, with a temperature term); 3 for manure storage | `free` (permits give head counts, not water) | drinking water by air temperature; sprinklers on hot days; manure storage and application windows | Churchill Finishers (hogs) in the basin; dairies and hog CAFOs at the edge; pasture herds | `HerdBmi`; manure on `storage` and `land_application` with the nitrate stage (tier 3) | B1, B6 |
| Golf courses, campuses, school fields | 2-3 (root zone) | `constrained` to EGLE's annual where reported, else `free` | irrigation from ET and rain | Dowagiac Elks, Hampshire CC, Southwestern Michigan College, Four Lakes, Indian Lake Hills and others | `TurfIrrigationBmi` on `outdoor` (or a SWAT+ HRU with a decision table, Q7) | `land:` route (built) |
| Lake augmentation wells | no user model: a rule and a transfer | the rule, checked against EGLE's annual | the lake's level | Twin Lakes (in the basin), Barron Lake (ring) | none | B6, B9 |
| Farm irrigation | SWAT+'s | SWAT+'s decision tables, checked against county totals | soil water | 2,208 fields, 1,833 wells | none | built (`[irrigation]`) |
| Wastewater lagoons | 3 (built) | `replay` of the DMRs' discharges in history; `permit` rule in scenarios | windows, evaporation, seepage | Decatur, Marcellus, Eau Claire | `WastewaterLagoonBmi` (0027) | lagoon-route (built, unpushed) |
| Mechanical sewer plants | none of its own | the DMRs check the town's sewer plus infiltration | its inflow is the town's | Dowagiac WWTP and seven outside the basin | none; the town's sewer return goes to its outfall | B2, B5 |
| Existing data center | 3 (built) | its own phases; inside the city's total | weather, limits, dry mode | the Dowagiac campus (air-cooled today, on city water) | `CoolingWaterBmi` | built (`utility:` user, phases) |

### 4.1 The declared user (generic, "ghost", extractor)

**What it is.** The frame with a declared demand:
- a rate, a monthly shape, a permitted volume or a reported daily or monthly series;
- consumption as a fraction, or as product leaving;
- returns by destination as fractions;
- constituents as concentrations or permit limits, each optional and left blank when unknown;
- optional storage.

A limit cuts it, and how it meets a cut is declared: run short, or draw from its storage. Every output carries its
provenance (declared, permit, reported, range) as a label in the component's metadata [A].

With the three modes in the frame, every type can replay its record. The declared user is for the users that have
only a record or a permit, with no ratio or process behind it. It is a first-class user, not a placeholder: a
groundwater cleanup pumping at a permitted rate is modeled well by its record.

**Why it is built first.**
- It is the frame every other type uses, so the interface additions are settled once, on the simplest case.
- It is 0010's test that the contract isn't shaped by cooling.
- It is the stand-in wherever a process model would need assumptions the study can't support.
- It gives the "how much can this reach take" scenario: scale it at a point until a threshold breaks.

**The extractor.** A bottler is a declared user whose consumption is product (USGS's Great Lakes coefficient for
bottled water is about 97-100% consumed; Shaffer and Runkle 2007). Nestlé's Evart well, at 400 gpm under a 2018
permit, is the Michigan reference. Refresco Paw Paw is a beverage bottler, so it goes in as a food plant (4.4) with
product water, which the extractor is a case of.

**Town, extractor, plant: one skeleton.** A town's supply system has the same shape as an industrial user:
- a source (wells or an intake);
- a demand;
- losses;
- a plant;
- returns (sewer, ground, stream).

The difference is where the demand comes from. The extractor declares it, the food plant computes it from tonnage,
and the town computes it from people and weather. All three are the frame. This is how a town fits "more naturally
to what we have already done" (Andrew), without a separate machinery.

**Check:** nothing to check beyond its record. It is the record.

**Dowagiac.**
- The Sundstrand groundwater cleanup (MI0003069) pumped to Pine Lake Creek until 2017, from ECHO's DMRs: the user
  ends on a dated phase.
- Swiss Valley's snowmaking, from EGLE's volume, cold months [A].
- Any of the food plants until its own model is built.

### 4.2 Town supply systems

**Why a model.**
- **Weather.** Outdoor watering peaks on the hot, dry weeks, which are the study's low-flow weeks. Cassopolis's
  2017 maximum day was 431,000 gallons against a 218,000 average, a ratio of 1.98 (Wightman 2019, the village's
  asset management plan). Shaffer (2009) puts Great Lakes public supply consumption at 6-8% of the year's water and
  16-20% of summer's. That summer share is the outdoor use, and it lands in the low-flow weeks.
- **Rules.** Restriction stages (Michigan towns mostly use odd/even days) cut the hot-dry peaks more than the summer
  mean (Finley and Basu 2020, doi:10.1029/2019WR026466). Basin Ledger's `restriction` rule already acts on a
  utility's classes.
- **The aquifer.**
  - A well field shifts when a well can't deliver.
  - Leaks recharge the shallow aquifer under the town. EPA (2013) puts average loss at 16%. Cassopolis's goal is
    below 17%.
  - Groundwater infiltration into sewers rises with the water table. Pangle et al. (2022, doi:10.1029/2021WR030406)
    find inflow and infiltration commonly 20-40% of pipe flow.
- **A Dowagiac clue.** The city pumped 216.6 million gallons in 2025, 0.59 MGD (EGLE). Its plant discharged mostly
  1.0-2.0 MGD over 2009-2025, with daily maxima near 5.8 MGD (ECHO). The sewer also serves Pokagon and Wayne
  townships, but a plant flow two to three times the city's pumping points at infiltration. A fixed demand series
  can't carry that; a town with its sewer in the water table can.

**What it is.** `SupplySystemBmi`: the frame, with each customer class's demand computed each day.
- **Residential:**
  - people served (SDWIS, Census) × indoor use (REU2016's 58.6 gal a person a day as the prior, calibrated so
    winter pumping matches);
  - plus outdoor from `outdoor` over the class's irrigated area [A: from parcels or a share of residential land];
  - cut by the restriction fraction.
- **Commercial, institutional and industrial:** a base from the winter pumping left after residential, flat by
  weekday [A]. Larsen et al. (2025, doi:10.1029/2024WR039271) give domestic and other shares of delivery for a prior.
- **Losses:** a share of production. The leaked part is a ground return over the service area; the rest is
  unaccounted and consumed.
- **The plant:** a treatment loss (iron removal backwash, small) [A] to the sewer.
- **Where the classes' water goes:**
  - sewered water as `sewer` return, to the town's plant or its lagoon;
  - septic water as `ground` return;
  - outdoor water as a `land` return onto SWAT+'s urban HRUs, or as consumption where a study chooses (Q8);
  - each class carries its nitrogen and chloride.
- **Storage:** none. A tank's day-to-day swing is small against a day's production [A]; the tank matters for the
  planning trigger, not the water budget.
- **Electricity:** pumping by the lift from the well's head (B10) plus treatment, through `energy`. Drawdown from a
  new neighbor then shows as the town's power bill as well as its water. The sewer plant's electricity goes on its
  own line, by its process.
- **Level and modes:**
  - level 2 for indoor use (per person) and 3 for outdoor (a root zone);
  - `constrained` to EGLE's annual volume in history, or to monthly pumping where a town reports it;
  - `free` in scenarios.
- **What it doesn't do:**
  - Split production among wells. That is Basin Ledger's `[[utilities]]` sources (shares or priority with
    capacity).
  - Compute the groundwater infiltration. That is MODFLOW 6's, as drains at the pipes' depth (B5).
  - Model the sewer plant. Its effluent is the sewer return passed on (B2).

**Inputs on the interface:** weather; the restriction fraction; the withdrawal limit; delivered water (B4); a
customer's added demand (a campus on city water) through Basin Ledger's chain.

**Outputs:**
- withdrawal (production);
- consumption (outdoor, unaccounted);
- returns: sewer, ground (leaks and septic), land;
- unmet demand by class;
- nitrogen and chloride in the returns;
- the day's maximum-day ratio as a diagnostic.

**The evidence to check it against (nothing tuned):**
- each town's EGLE annual volume (the 32 systems' 1,690 million gallons in 2025);
- monthly pumping where a town reports it;
- the maximum day against average where an asset management plan or reliability study gives it (Cassopolis 1.98);
- winter against summer (Shaffer 2009);
- the plant's DMR flow against the sewer return plus infiltration.

**Data a study needs:**
- SDWIS population and connections, and the service area (Buchwald 2022's polygons, or the town's);
- the wells (Wellogic by WSSN, with depth and layer);
- EGLE volumes, and any asset management plan;
- sewered and septic shares (the sewer service area);
- the plant and its outfall, or the lagoon;
- irrigated lawn area [A].

**Basin Ledger:** B1, B2, B3, B4, B5, B8, B10.

**How it sits with `[[utilities]]`.** Basin Ledger's chain is accounting: it splits production among sources, adds
users on the system to its demand, holds returns overnight, and books every link. The chain's customer splits
(sewered, septic, consumed, losses, leaks) are settings today, not computed. Decided by Andrew, Dec 6 (Q3):
- the component owns the physics and the splits;
- the chain keeps the routes and the ties between users (the campus as a customer, reuse from a plant, source shares
  and priorities, shortfall);
- `[[utilities]] component = ...` takes the demand and the splits from the component;
- a utility without one works as today.

The alternative is a town as a plain `[[users]]` entry with its sources routed directly. It is simpler, but loses
the chain's ties to other users. The campus on city water is the case the Dowagiac needs.

**A campus inside a town's reported total** (the Rappahannock's case: Equinix and SWIFT are inside Culpeper's DEQ
months). The study had to work it out by hand, offline, and found where it breaks:
- **The rule:** `constrained` holds the town's own customers to the record less the campuses' daily water. The chain
  then adds the campuses on top, so the total is the record and nothing is counted twice.
- **What the campus's water comes off:** its sewered return comes off the indoor class. Its consumption comes off
  outdoor first, then indoor.
- **When outdoor is short:** the winter-base-rate method leaves winter outdoor at zero, which happened on 22-41% of
  Culpeper's days. The component takes the shortfall from indoor and reports it.
- **When the record is missing** (Culpeper's December 1997 is zero), the component goes `free` for those days and
  says so, rather than subtracting from nothing.

### 4.3 Homes on their own wells

**Why a model.** Little of the water is lost. USGS and EGLE put Michigan's self-supplied domestic consumption at
about 10%, and Shaffer and Runkle (2007) put the Great Lakes' domestic and public supply at a median 12%. So it is
not a water budget story. What matters, and only a coupled model resolves:
- **Size.** About 90,000 people in option C at 72 gallons a person a day is about 0.28 m3/s pumped. That is more than
  the town systems' 0.20 m3/s (USERS.md, from EGLE 2025). 72 is USGS's 2015 coefficient, flat across Michigan
  (Cass, Van Buren and Berrien all 71.9-72.1; the revised county file, doi:10.5066/P14Q6AVK).
- **Depth.** Water moves from the wells' depth (a median 20-30 m) to the water table at the drainfields, often by
  lakes and streams.
- **Timing.** The outdoor part (USGS 2020: about 14% of self-supply nationally) comes in the dry weeks.
- **Mass.** At about 4 kg N a person a year to groundwater, 90,000 people put about 360 t N a year into the shallow
  aquifer [A: arithmetic], on lakeshores and town edges rather than over the fields. Softener chloride adds to it.

**Andrew's direction (Dec 6).** Residential is modeled with the same potential fidelity as industrial users, as a
modeling and a professional standard, even where the daily step gains little yet. Each well draws little, but in
aggregate a home's well can find its draw changed, its depth to water fallen, its water polluted or warmed. So the
aquifer acting on the wells is where a study investigates first.

**What it is.** `HomeWellsBmi` [A: name], a component of its own at the industrial users' standard:
- the standard treatment's checked items (section 3);
- sourced parameter ranges, a check against real figures, a sensitivity run and methods notes;
- built on the same `residential` and `outdoor` pieces as a town's homes, so a home's indoor and outdoor water is
  computed the same way whether it is on a town's system or its own well.

Per group (a HUC-12):
- **The demand:**
  - simple first (Andrew, Dec 6): people by year × a flat indoor use, plus the summer extra (lawns, pools, the rest)
    from `residential`;
  - the annual mean anchored near USGS's 72 gallons a person a day as a prior, with the daily shape underneath;
  - small non-community systems (schools, campgrounds, churches, businesses; 341 in option C) as classes with
    their own use a person and occupancy calendar.
- **The returns:** indoor water to septic, a `ground` return less a few percent in the tank [A], with N, P and
  chloride from `residential`. Outdoor water is a `land` return or consumed (Q8).
- **The wells: the aquifer acting on the homes.** The group holds its wells as arrays, one entry per recorded
  household well. Each has its cell and layer, its depth, and a pump setting [A: a stated height above the bottom,
  where Wellogic gives none].
  - Each day Basin Ledger sets, as array inputs, each well's head and, when the run carries them, its water's
    concentration and temperature (B7).
  - The new shared piece `wells` works out each well's state, the same piece a town's or a plant's wells use:
    - the water column above the pump;
    - whether the well is short (column below a margin) or dry (head below the pump);
    - nitrate against the 10 mg/L drinking water standard, chloride against 250 mg/L (EPA's secondary standard);
    - the water's temperature.
  - **Two-way:** a dry well stops drawing, and its household's septic return stops with it, until the head
    recovers or the study's rule deepens it [A]. So the group's pumping falls by its dry wells' share. That is the
    household's answer to the aquifer, and so the user's physics.
  - **Outputs:** counts of wells short, dry and over a standard, by day and by group; and per well, at the run's end,
    the days in each state and the smallest margin. Counts by area are public; a single well's record is never
    published with its place.
  - Homes with no well record (about 40%, section 6) get wells placed by Census block in the layer their neighbors'
    records use [A].
- **Level and modes:** level 2 for the water, `free` in every run (homes have no record; USGS's county figure is
  itself 72 × population, so it is the check). The wells' states come from the coupled models' heads,
  concentrations and temperatures, not from a ratio.
- **Electricity:** each home's pump at the ratio level, by its lift (B10).
- **Placement:** wells and drainfields spread over their cells through Basin Ledger's cell lists, weighted by
  household wells and by homes. The cost is in section 6.

**What each state needs from the coupled models:**
- the head: MODFLOW 6, every run;
- concentration: Basin Ledger's transport (`[transport]`, MODFLOW 6's GWT), which already gives a well over several
  cells each cell's concentration;
- temperature: groundwater heat transport (MODFLOW 6's GWE), which Basin Ledger doesn't couple yet. It takes the
  ground's temperature as one value. Until GWE is coupled (B15, tier 3), the wells report no temperature rather than
  a made-up one.

**The limits, stated in every output:**
- The cell's head is not the well's pumping level: the well's own drawdown and well loss add a few feet [A].
- Wellogic's locations, depths and static levels are approximate. Pump settings are mostly unknown [A].
- A 100-250 m cell averages over many wells.
- Part 317, Michigan's aquifer protection and dispute resolution law, is where a failed small well meets a
  high-capacity neighbor [to verify]. The outputs are built to speak to it, not to settle a dispute.

**Evidence:**
- the people served by community systems against SDWIS;
- the homes' total against USGS's county self-supply (Cass 2.79 Mgal a day in 2015, Van Buren 3.51, Berrien 3.28,
  whole counties);
- sewered areas against the plants' flows;
- once constituents run, the nitrate by lake and stream reach.

**Data:**
- Census 2020 blocks outside community service areas, or USGS's 2020 household rasters (Ely et al. 2025,
  doi:10.5066/P13BILQT);
- Wellogic's household wells (layer weights and the reporting points);
- USGS's septic density layer;
- people on their own wells and septic by year: the decennial Census and ACS. The Rappahannock holds 1990's on-site
  share for every year, which runs high in later years.

**Layers.** Wells draw from the layer of their depth, and drainfields return to the top active layer, as separate
cell lists. The Rappahannock put both in one list in layer index 1, so the aquifer saw only the net. That is fine at
200 m, but it hides the move from bedrock to the water table that matters here.

**Mass.** Septic returns carry nitrogen, phosphorus and chloride on the `ground` route, from `residential`. A study
that already puts septic loads on the land (the Rappahannock's chloride by HRU, `monitoring/chloride_septic.py`) drops
that land source when the homes carry their own, so nothing counts twice.

**Basin Ledger:** B1, B7, B10; B15 for temperature.

### 4.4 Food plants and bottlers

**Why a model.**
- **Campaigns.** Michigan's packs follow harvests. Concord grapes run from late September into October; tart cherries
  are in July. Burnette's spray-field permit names cherry season (July-August) as its peak.
- **Wastewater operations.** A plant that land-applies stores its water through the winter: a year-round spray field
  is "generally not acceptable" where the soil does the treating (EGLE Guidesheet II). So when water reaches the
  ground depends on soil conditions and the season.
- **Size.** Refresco Paw Paw withdrew 237 million gallons in 2025 (EGLE), 0.028 m3/s, more than the City of
  Dowagiac. As a soft drink plant it consumes perhaps 45% (USGS Great Lakes coefficient for soft drinks; Shaffer and
  Runkle 2007), and most of that leaves the basin in product.
- **Energy.** Food plants burn gas in boilers and run cooling. That ties them to the gas and power sides of the
  study, at the ratio level.

**What it is.** `FoodPlantBmi`: the frame with a process demand, at level 2. No energy balance: a plant's water
follows its tonnage and its products, and the public record doesn't support more. Cooling is a share of the water
[A] unless a plant's documents show a tower large enough to matter. Then that tower is `heat_rejection`'s, as for
the other types. Its wastewater storage is level 3 because the storage changes when water reaches the ground.
- **Production:** a calendar of campaigns (tons a day by product, a ramp and a season), with an optional degree-day
  shift by year [A]. Or a year-round line for a bottler.
- **Water per ton** by product, from EPA's development documents for canned and preserved fruits and vegetables
  (EPA 440/1-74/027a and 440/1-75/046):
  - grape juice pressing about 374 gallons a ton; canning or bottling about 1,732;
  - tart cherries about 2,883; apple juice 690 (450-850);
  - segment averages 2,586 for fruits, 5,454 for vegetables.
- **Uses:**
  - product water, which leaves the basin;
  - cleaning and fluming;
  - blanching;
  - can and bottle cooling;
  - cooling and boiler makeup, as shares [A].
- **Energy:** boiler fuel and process electricity per ton, through `energy`. The ratios are still to source (DOE's
  food processing energy footprints are the first place to look).
- **Modes:**
  - `constrained` to EGLE's annual volume in history;
  - `replay` of the land application volumes where a groundwater permit's reports give them;
  - `free` in scenarios (a drought year's harvest, a plant that moves its wastewater from the land to the sewer).
- **Wastewater:**
  - to the town's sewer (a `sewer` return);
  - or to a stream under NPDES (Part 407's limits are on BOD per ton, not flow);
  - or to storage and spray fields through `storage` and `land_application`, as a `land` return.
- **Mass:** nitrogen and BOD in the return, by product [A, from the development documents].

**Evidence:**
- EGLE annual withdrawals (Refresco 237, Burnette 181, Honee Bear 65 million gallons in 2025; Knouse 30 in 2021);
- groundwater discharge permits and their reports. Burnette Foods' GW1810211 allows 425,000 gallons a day and 15
  million a year on 48.7 acres; the plant exceeded the annual cap in 2019-2022 (the court record);
- ECHO DMRs for any NPDES discharge;
- consumption against USGS's coefficients (food 12%, canned fruits and vegetables 14%, frozen 3%, beverages 23%,
  soft drinks 45%).

**Data:** products and seasons (company pages, USDA NASS); the wastewater route (permits); spray field locations and
soils; tonnage where public, otherwise backed out of the withdrawal [A].

**Basin Ledger:** B1 (land, sewer and stream returns), B6 (soil water and temperature for the application windows).

**Not known yet:** Welch's Lawton's source, volume and wastewater route, and whether Lawton is inside option C (it
sits near the Paw Paw divide). If its process can't be supported, it is a declared user at its EGLE volume.

### 4.5 Sand and gravel pits

**Why it is mostly not a user model.** A pit's main effect is the pit lake: open water on the water table,
evaporating more than the land it replaced. The OSSGA balance gives about 700 mm of pond evaporation against 500 mm of
land ET; Mollema and Antonellini (2016) confirm pond evaporation exceeds the replaced land's ET. That belongs to the
models:
- the lake in MODFLOW 6 as LAK or as high-K cells (Anderson et al. 2002: a contrast of three orders of magnitude
  gives lake heads within about 5 mm);
- its surface as water in SWAT+'s land use, by the year it was mined [A: from imagery];
- its growth as dated phases of land use.

The Minnesota DNR's studies (Green et al. 2005) found no groundwater effect at wet river-bottom pits, but up to 15
ft of decline downgradient of a glacial beach-ridge pit at Felton. That pit is the closer analogue to outwash.

**What the user model is.** `AggregatePlantBmi`, light:
- **Wet dredging** removes sand that groundwater replaces. The OSSGA figure is 1,800 t a day of sand to about 700 m3
  a day of water. That is a withdrawal from the lake, booked as consumption in product (the void).
- **The wash plant:**
  - 180-2,250 gallons a ton of product for wet plants; half the plants visited fully recirculate (EPA 1975, mineral
    mining development document);
  - makeup from the pit lake;
  - settling ponds on `storage` (evaporation and seepage back);
  - product moisture leaving.
- A season with no winter production [A], and tons a day from the operator's figures or backed out of EGLE's volume
  [A].

**Evidence:**
- EGLE's volumes for Moose Lake and Meyer/Holcim (mostly reported as surface water: their own ponds);
- consumption of 5-33% of the water used for sand and gravel (Kaufman and Nadler 1966; Quan 1988);
- OSSGA's under 10% of wash water lost (industry training material).

**Data:** pit outlines and pond areas by year (imagery, NAIP and Landsat); production [A]; EGLE volumes. A wet pit
that dredges and recirculates may never cross the 100,000 gallons a day reporting line, so pits are placed from land
cover, not only from reports.

**Basin Ledger:** B1. The pit lake is the study's MODFLOW 6 and SWAT+ build, not Basin Ledger's.

**Level and modes.** The plant is level 1-2, `constrained` to EGLE's volume. Until `AggregatePlantBmi` exists it is
a declared user at its EGLE volume, on a season, with the dredge's void as consumption. That models it honestly. The
pit lake is where the physics is, and it is in the natural models already.

**Priority:** last. The study gets most of a pit's effect from the lake in MODFLOW 6. The plant is small beside it.

### 4.6 Livestock and CAFOs

**Why a model.**
- **Weather.** Drinking water rises with air temperature. For dairy cows, NASEM (2021), after Appuhamy et al.
  (2016), gives about 0.54-0.76 L a day per °C. Murphy et al. (1983) give 1.20 L per °C of the day's minimum.
  Poultry drink about 50% more above 30 °C. Sprinkler cooling adds 15-20 gallons a cow a day in summer.
- **Manure storage.** Michigan's CAFO permit requires six months of storage plus the 25-year 24-hour storm and 12 in
  of freeboard. Winter surface application needs a field-by-field demonstration. So a herd's nitrogen and phosphorus
  reach the fields in spring and fall windows, through storage that rain fills and the sun dries.

**What it is.**
- `HerdBmi`:
  - head by kind × drinking water by temperature (OMAFRA 23-023: milking cow 115 L a day, 68-155 with milk yield;
    dry cow 41; finishing hog 9; sow 15-20);
  - plus service water (parlor, flush, sprinklers);
  - consumption at about 83% for livestock (Great Lakes median; Shaffer and Runkle 2007);
  - the rest to manure.
- A CAFO adds manure storage on `storage` and application on `land_application`, as a `land` return carrying N and P.
  This comes with the nitrate stage (tier 3, Q9). Until then, manure stays in SWAT+'s management.
- Pasture herds by HUC-12 from county head counts: water only, no storage.
- Level 2 (per head, with a temperature term), and 3 only for manure storage. `free` in every run: permits give head
  counts, not water. A dairy's milking and milk cooling electricity per cow at the ratio level [A: to source].

**How big.** Cass County's 77,976 hogs at USGS's median 3.5 gallons a head a day, service water included (Lovelace
2009), is about 0.27 MGD (0.012 m3/s) county-wide [A: arithmetic; the head count is from a search result, to
confirm]. Small for flow; the manure is the nitrate stage's.

**Evidence:** USGS's county livestock water (2015); permit head counts and manure plans; NASS head counts. A dairy
metered near 30 gallons a cow a day whole-farm, against the 40-50 often cited.

**Data:** the CAFO list (EGLE MiEnviro) with head and storage; county head counts (NASS, Van Buren still to get);
application fields [A from the manure plans].

**Basin Ledger:** B1, B6. SWAT+'s own manure operations must not apply the same manure twice (Q9).

**Priority:** after towns and food plants. Its weight is in the nitrate stage, not the flow calibration.

### 4.7 Golf courses, campuses and school fields

**Why a model.** It is irrigation: water from ET and rain each day.
- GCSAA's 2020 survey (Phase III), North Central region: a median 0.77 acre-feet an irrigated acre (about 9.2 in a
  year), 47 irrigated acres and 40.5 acre-feet a facility; 42% of the water from wells and 40% from ponds.
- EGLE's Michigan median is 43,500 gallons a day a course (Water Ledger's `wateruse.GOLF`, design 0011).

**What it is.** `TurfIrrigationBmi`: the `outdoor` bucket over the irrigated area, with a source and a watering
window, about 90% consumed (the evidence note). It is applied through Basin Ledger's `land:` route onto the course's
HRUs, as the land-application design already tests with a golf course on an intake.

**Alternative (Q7).** Give a large course its own turf HRU in SWAT+ with a decision table, as the farms have. That is
better physics where the course is mapped as its own HRU, which at Dowagiac's HRU size most aren't [A].

**The fit is each study's (Andrew, Dec 7).** S5's defaults (FAO-56's sandy loam over a 0.3 m root zone, cool-season
Kc 0.95, a full refill, 0.75 efficiency) put on about 2.4 times what courses report: 1.94 acre-feet an irrigated acre
against GCSAA's North Central median 0.77, mostly rain a 39 mm store can't hold. The package keeps FAO-56's defaults
and carries no regional fit. A study fits the store, Kc, refill and efficiency (B8) to its courses' reported volumes,
or to GCSAA's regional median where it has none, and runs a course with a reported volume in `constrained`.

**Evidence:** EGLE's reported volumes (the courses and Dowagiac Union Schools' 1.5 million gallons); GCSAA's regional
medians.

**Data:** irrigated area (imagery, or GCSAA's median); source (Wellogic irrigation well, pond).

**Dowagiac.** The Elks course is 1.4 km from the campus, beside Dowagiac Creek; its source is unknown.

### 4.8 Lake augmentation wells: a rule and a transfer, not a model

**What it is.** A drain commissioner's well pumping groundwater into a lake to hold its legal level. MCL
324.30708(3) allows wells to supply an inland lake; 2024 PA 112 lets a normal level be a range or seasonal.
- EGLE permit WRP015489 (Texas Township, 2019) shows the operation:
  - stage targets with a tolerance;
  - pump limits;
  - stops on downstream gages;
  - rest days;
  - a daily log.
- The physics is the lake's and the aquifer's. In Florida's studied case, 59-73% of the augmentation well's water
  was lake water coming back round, and the augmented lake lost more than ten times the groundwater of its neighbors
  (Metz and Sacks 2002; Yager and Metz 2004). Only a coupled lake and well capture that loop.

**Why no model.** There is no user physics: water goes from a well to a lake when the lake is low. That is coupling,
so it is Basin Ledger's:
- a `[[transfers]]` entry from `well:` to the lake (B9);
- a `lake_level` rule with a band, hysteresis, a season, a capacity and downstream vetoes (B6).

**Evidence:** EGLE's annual volumes (Twin Lakes 59.7, Barron Lake 65.0 million gallons in 2025; 0.0072 and 0.0078
m3/s as annual means); the drain commissioner's pump logs if they can be had.

**Dowagiac.** Twin Lakes is in the basin; Barron Lake is in the ring. Is Twin Lakes one of SWAT+'s 30 lakes, a LAK
lake, or a kettle? That decides the route (study side).

### 4.9 Farm irrigation: no new model

SWAT+'s decision tables set each day's water from soil water, and Basin Ledger's `[irrigation]` pumps it from the
fields' wells (built; 2,208 fields and 1,833 wells in option C). That already has the daily feedback. The "irrigation
plan" of the earlier notes is met there.

### 4.10 Wastewater lagoons and sewer plants

- **Lagoons are built, and the lagoon is now part of this branch.** `WastewaterLagoonBmi` (design 0027) was merged
  into `user-models-plan` on Dec 6 (e9ca60c, from `wastewater-lagoon` at 1392ad5). Its 61 tests (lagoon, pond
  weather, saved state) pass here. Basin Ledger's route stays on `utility-outfall-to-user` (afbdb5b), the base of
  session S2. Decatur's discharge months matched its record (41 against 43, 30 shared) with the outlet capped near
  its DMRs' median daily maximum.
- **How it fits this update** (judged Dec 6): it is the first user built the way this plan asks, and needs no
  redesign.
  - *Names (decision 1):* it already reports the inflow role, `stream_return` and `ground_return` with their mass,
    and an unmet output (`unmet_discharge`), in the same pattern as the plan's names. Nothing renames.
  - *Modes (decision 2):* its `discharge: permit | replay` is the frame's `free` and `replay` for its discharges.
    `constrained` doesn't apply: a lagoon's record is its discharges, not a total to hold. S1 has the frame accept
    `mode`, with `discharge` kept as the lagoon's own name for it. No number changes.
  - *Weather:* its `weather.surface_weather` estimates are the plan's fallbacks (section 3). B0 hands it the five
    station variables.
  - *Shared pieces:* its cells become the plan's `storage` piece in S4, for food plant ponds and manure storage. The
    lagoon's outputs are held to the bit by its tests and `tools/compare_bmi_outputs.py`.
  - *Standard treatment, still open:*
    - ~~provenance labels on its outputs (S1)~~: done in S1 (503e005), with `mode` (free = permit, replay = replay;
      constrained refused) and no number changes;
    - a sensitivity run (seepage, wind factor, windows and outlet cap);
    - the short and long methods notes;
    - Andrew's confirmation of 0027's five choices: inflow received, returns split, the permit's rule at its limits,
      Ten States' seepage, constituents by volume.
- With `SupplySystemBmi`, a lagoon town's sewer return goes to the lagoon by `user:` route (B2). Its discharge goes
  to the stream and its seepage to the ground.
- A mechanical plant has no model. Its effluent is the sewer return plus infiltration, held overnight (Basin
  Ledger's chain does this now), at a stated monthly temperature.

### 4.11 The existing data center

`CoolingWaterBmi` as a customer on the city's system (`utility:dowagiac`), with Basin Ledger's dated phases. It is
air-cooled today and doesn't appear in EGLE's files for 2021-2025. Its water is held inside the city's total and
subtracted from the residential and commercial classes so nothing counts twice (the standing rule).

### 4.12 What the Rappahannock raised, and where each goes

The Rappahannock's session listed what its users still lack (Dec 5). Each item, and where it goes:

| Gap | Where it goes |
|---|---|
| Homes: outdoor share fixed at 15%/30% [A]; water a person held at 2015; septic share held at 1990 | `HomeWellsBmi`: outdoor from weather; people and septic share by year; each well's state (4.3) |
| Livestock at a constant USGS 2015 rate, all from surface water | `HerdBmi` with the Census of Agriculture's head counts by year, a temperature term, and the source split from the county layer's groundwater and surface shares |
| Small irrigation on a fixed May-September shape [A], consumed at the source | the root-zone bucket of `outdoor` on `land:` routes (B14's HRU helper), like turf |
| Turf and golf consumed at the source | `TurfIrrigationBmi` on `land:` |
| Septic returns with no N, P or chloride | `residential`'s loads on the `ground` route; the land source dropped (4.3) |
| Reservoirs run as fixed-stage lakes or fill rules (Lake Pelham, Mountain Run, Motts Run, Hunting Run, Lake Mooney) | not a user model: SWAT+'s reservoirs with Basin Ledger's rules and transfers (`release`, `pumped_storage`). An operated-reservoir rule set is Basin Ledger work, outside this update |
| The Remington combustion turbine as a reported well user, with no power | design 0026's `ThermalPlantBmi` (branch `thermal-plant-user`, unreleased) as the plant, with its reported water as the `constrained` record |
| Campus designs and sizes uncertain (Equinix's and SWIFT's sewer service, SWIFT's 6 MW [A]) | the study's records and scenarios; `CoolingWaterBmi` as is |

## 5. What the combined system lets a study conclude

The users are worth building because of what they do together with the land, the streams, the aquifer and the power
and gas systems. Each type is built so a study can answer questions like these. The examples are the Dowagiac's.
- **Who takes the summer low flow, reach by reach.**
  - The campus, irrigation, the towns, the homes and the food plants are each switched off in turn, on the same
    realization and weather. The difference splits each reach's lost flow by user.
  - So the WWAT's debit-by-segment accounting can be set beside the coupled answer (CONCEPT.md, question 2).
- **Where the nitrate in each lake and reach comes from:** fields (SWAT+), septic belts (homes), lagoons' spring and
  fall discharges, CAFO manure on its windows, the spray fields of the food plants. Each enters with its own timing and
  place, so the shares differ by reach and season.
- **What a drought rule does, and to whom.** A town's restriction stage cuts outdoor use. A campus is curtailed on a
  gage trigger. An augmentation well keeps pumping groundwater into its lake, out of the aquifer that feeds the
  streams. A lagoon holds its water until fall. Who is at the margin when the allowance runs out is then a model
  result, not an order of registration.
- **Urban and rural together.**
  - A town's leaks and lawns recharge the aquifer under it, and its sewers drain the same aquifer to the plant.
  - The homes outside move deep water to the water table by the lakes.
  - The farms pump and leach over the outwash.
  - A new user's drawdown reaches all three. `HomeWellsBmi` counts the household wells it leaves short, dry or over a standard.
- **Water and power together.**
  - A water-cooled campus on city wells raises the town's pumping and, through the lift, its electricity.
  - On-site gas (the `gas` plant user) adds water and a fuel draw.
  - The grid's water for each user's electricity comes from the grid component.
  - The food plants' boilers and the dairies' cooling join the same power and gas lines.

**Each user's levers, for the recommendations** (scenarios change these on top of the calibrated system):

| User | Levers a study can test |
|---|---|
| Towns | restriction triggers and stages; leak repair; a new well's place and depth; reuse of plant effluent; where the plant discharges |
| Homes | none at the household; well depth guidance, and setbacks and spacing for a new user (from the wells' states); septic to sewer in a lake belt |
| Food plants | wastewater storage and its land application windows; sewer against land; water per ton |
| CAFOs | storage and application timing; fields |
| Lagoons | discharge windows and rates |
| Augmentation wells | the level band, season and a low-flow veto |
| Turf | the watering rule; source (pond or well) |
| The campus | cooling design, source, return, power supply (CONCEPT.md's scenarios) |

## 6. Homes: each well, or groups? (Andrew's question, with numbers)

**What it would take to model each well.** Option C has about 22,300 household wells in Wellogic. Census 2020
counts 90,400 people outside its cities and villages, about 37,700 households at 2.4 a home [A]. So roughly 40% of
homes have no well record (older wells). A model of each well would have to invent about 15,000 well locations
anyway.

**Measured cost** (`docs/research/existing-users/timing/`, Dec 5, on the laptop; a few minutes to rerun):

| Piece | Each well and drainfield on its own | Grouped by HUC-12 and layer |
|---|---|---|
| MODFLOW 6: WEL entries in a synthetic model of option C's size (3 layers, 28,900 cells a layer, 365 daily steps through modflowapi, rates set each day) | 80,300 entries (22,300 wells + 58,000 drainfields): 0.070 s a day against 0.067 with none, **+5%**; setting the rates 0.5 ms a day | the same cells, fewer entries: no measurable cost |
| Basin Ledger: a component per home (WaterUser.advance_day on a daily synthetic user, Basin Ledger 0.10.1's class, without routes, ledger or transport) | 12 µs a user-day: **0.26 s a day for 22,300, 0.67 s for 58,000**. Against the Dowagiac's estimated 0.39-0.67 s a simulated day for the whole coupled run (flow only), that is **+40% to +170%** a run | about 30 HUC-12s × 1-2 layers: 60 components, under 1 ms a day |
| The ledger: requested and delivered per route per day, WY2009-2025 (6,209 days) | about 1.0 billion numbers, about 8 GB a run before any constituent, × 60 runs an iteration | about 750,000 numbers |

So MODFLOW 6 doesn't care how the wells are split. Basin Ledger's per-user loop and ledger would.

**And Basin Ledger's well setting today.** The +5% holds when the rates are set in one call, as the test did through
modflowapi's pointer. Basin Ledger 0.32.0's `set_well` rewrites the whole WEL array for every entry, so its cost grows
as the square of the entries. The Rappahannock found 35,000 cells ran at minutes a day (Dec 5). Until that is fixed
(B12, in the core), even grouped homes over many cells are slow in a large domain, and individual wells are out of
the question. In later studies
the cost grows with the number of homes, and a larger domain with 100,000 homes would be several times slower than
its hydrology.

**What each well would be worth.** For the water: nothing a group misses. A domestic well's pumping is a few hundred
liters a day, and its effect on the cell's head is the cell's sum, which the group places by weight. The one thing a
single well adds is whether that well still works, and that needs no component.

**Recommended (Andrew, Dec 6: every well, at the industrial users' fidelity, without paying a component per well).**
- **One `HomeWellsBmi` per HUC-12, holding its wells as arrays.** Every recorded well has its own state: column,
  dry or short, quality, temperature. Homes with no record are placed by Census block.
- **The cost:**
  - Basin Ledger sets each group's per-well heads (and concentrations) as one array a day. Reading 22,300 heads from
    MODFLOW 6's array is a numpy index, microseconds a day.
  - The component works the wells as vectors: about 30 components, not 22,300.
  - The ledger books per group, about 750,000 numbers a run, not 1 billion.
  - Per-well results are a summary at the run's end, with daily counts by group.
- **The pumping and the drainfields** go to MODFLOW 6 over the group's cells by weight, in one call per package a day
  (B12). A dry well's share comes off its cell's weight that day.
- **Homes need waterledger, as a component of their own.** They share `residential` and `outdoor` with the towns'
  homes, and `wells` with every user on wells. Andrew's call (Dec 6) is the same fidelity as industrial users, not a
  setting of the town component.
- **Not recommended:** a precomputed daily series per HUC-12. It loses the wells' state, the dry-well feedback and
  the delivered water.

## 7. What Basin Ledger needs (it stays a coupler)

**What is already built, on the lagoon route (judged Dec 6).** Basin Ledger's branch `utility-outfall-to-user`
(afbdb5b, five commits on 0.32.0, unpushed) was made with the lagoon, and it fits this plan as built.
- **Moved, Dec 6:** it now continues as branch `user-models` in the worktree
  /Users/andrew/repos/basinledger/.claude/worktrees/user-models, made from afbdb5b. That is S2's base, so the lagoon
  thread could be archived.
- **Tested there with the real lagoon:** `tests/test_lagoon.py`, `test_weather.py` and `test_run_forcing.py` pass, 63
  tests. The test on the real `WastewaterLagoonBmi`, from this branch's waterledger-models, runs 400 coupled days
  rather than skipping.
- **The environment** is a fresh `uv sync` with `SWATPLUS_EXCHANGE` set to swatplus-bmi 0.21.0's build and the
  swmm-toolkit libraries re-signed, as the recharge-delay note says. Without the re-signing, pytest is killed.
- **B0, done** but for reference ET: a user on a SWAT+ station gets precipitation, solar radiation and wind beside
  temperature and humidity.
- **The inflow role,** with the same names as decision 1: `water_user_water__inflow_volume_flux` and the plant's
  concentrations in.
- **B2, done for towns:** `outfall = "user:<name>"` hands a system's plant outflow to a user's inflow, booked
  `utility:<s>:outfall` = `user:<n>:inflow` = `user:<n>:inflow_taken`, with its mass, and carried by a restart.
  Under decision 3 a town's sewer goes through the chain's plant, so this is the town-to-lagoon path. A user on a
  system already returns to its sewer (`utility:`).
- **B1, started:** a user's second return, `ground_return = "ground:<name>"`, with its mass. Still to add: the
  `sewer` and `land` destinations, and lifting three refusals:
  - a ground return on a user whose return is held overnight. Every Rappahannock intake user's is, so this one
    matters first;
  - `[salt]` on a point source with a ground return;
  - replays with a fed user.
- **A stand-in lagoon** (`basinledger.testing:StubLagoon`) and `examples/synthetic/lagoon_town.toml`. The real
  `WastewaterLagoonBmi` ran 400 coupled days on that example with every ledger pair closed (lagoon-model's note).
  S2 adds a test on the real component once waterledger-models releases it.

| | Need | Why | Coupling or physics? |
|---|---|---|---|
| B0 | **The users' weather from SWAT+'s stations,** all five variables (release lagoon-route's afbdb5b), plus reference ET where the study has it (gridMET's ETo from the pack, or SWAT+'s PET) as an optional input; AORC's pressure and longwave where a study runs on AORC | every type that reads weather | coupling |
| B1 | **Returns by destination.** Each destination role (`sewer`, `stream`, `ground`, `land`) mapped to its own route, with its mass. Today a user has one return route, plus `ground_return` on the lagoon branch | every type | coupling |
| B2 | **A `user:` route.** A user's return into another user's inflow (a town's sewer into its lagoon, a plant's sewer into a town's plant), generalizing lagoon-route's `outfall = "user:"` | towns, lagoons, food plants on town sewer | coupling |
| B3 | **`[[utilities]] component`.** The chain takes a customer class's demand and splits from a component, and keeps its routes and ties | towns (Q3) | coupling |
| B4 | **Delivered water back to the user.** A well with MODFLOW 6's `AUTO_FLOW_REDUCE` or MAW's rate scaling delivers less. Basin Ledger reads the actual rate and sets it on the component for the next step, so a stateful user (storage, a deficit) carries the right state. Intakes already scale the day after the fact | towns, plants with storage, CAFOs | coupling |
| B5 | **Groundwater into sewers.** A MODFLOW 6 drain package at the sewers' depth under the sewered area, its outflow routed into the system's sewer (`drain:<package>` as a source of sewer water). The head-dependent physics is MODFLOW 6's; Basin Ledger routes it. The conductance is calibrated against the plant's DMRs | towns with plants | coupling (the physics is in MODFLOW 6) |
| B6 | **More in the rules' state and the users' forcing.** Lake stage (LAK and SWAT+ reservoirs) for a `lake_level` rule; HRU soil water and soil temperature, either for a land application rule or passed to the component as inputs | lake augmentation, food plants, CAFOs | coupling |
| B7 | **Each well's conditions to its user.** For a user that holds wells as arrays (`HomeWellsBmi`; a town's or a plant's wells through `wells`), set each day the head in each well's cell and layer, and, when the run carries them, its water's concentration (transport) and temperature (B15), as array inputs | homes, town wells, scenarios | reporting |
| B8 | **User parameters in calibration.** Model `user`, target `<user or class>:<setting>`, a multiplier; Basin Ledger's calibration says "water users' parameters aren't built" | every type: indoor use, outdoor application ratio, seepage, losses | coupling |
| B9 | **A transfer from a well.** `[[transfers]]` takes only a SWAT+ intake today; the augmentation well pumps from `well:` into a lake (LAK `WITHDRAWAL`/`INFLOW` or a reservoir point source) | lake augmentation | coupling |
| B10 | **The source's head to the user.** Yesterday's head in a well's cells (weighted as its withdrawal) or an intake's stage, set on the component as an input, for the pumping lift | towns, plants on wells | coupling |
| B13 | **A user with no return needs no route.** A consumed-only user (livestock, a reported irrigator) now needs a dummy `outfall:<name>_none` | small users | coupling |
| B14 | **Small users spread over the channels they draw on,** not all on a HUC-12's outlet. The Rappahannock's 45 farm users share the outlets through 44 new places of use, so headwater streams feel none of it. A user's intake over several channels by weight, as wells over several cells already work; and a helper that builds a `land:` route's HRU list from a HUC-12 and a land use | livestock, small irrigation, turf | coupling |
| B15 | **Groundwater heat (MODFLOW 6's GWE)**, so a well's water has a temperature, and returns' heat reaches the aquifer. Basin Ledger now takes the ground's temperature as one value. Tier 3; its trigger is a study asking about warming wells or cold-water reaches fed by warmed groundwater | homes' and towns' wells; cold-water streams | coupling (the physics is MODFLOW 6's) |
| B12 | **Set a package's well entries in one call.** `set_well` rewrites the whole WEL array for each entry, so the cost goes as the square of the entries; the Rappahannock's 35,000 cells ran at minutes a day (Dec 5). One write per package per day, as modflowapi's pointer allows | every study with homes or many wells | coupling (speed) |
| B11 | **Modes in a run's identity.** Each user's mode is recorded with the run; a scenario compared with a base that runs a user in another mode is refused | every type | bookkeeping |
| B16 | **Wholesale between systems.** A source of `utility:<seller>`: the buyer's day asks the seller's tap, the seller produces it, and the sale is booked at both ends. Refused today ("a source can't be another utility"); only a plant's effluent can be (`effluent:<system>`). Little River: Round Rock sells to Brushy Creek MUD and Fern Bluff. Until B16 the study takes sales off the seller's record and buys from `offsite:`, so nothing is counted twice, but the seller's in-basin wells under-pump by its sales (study 013c785) | towns that buy and sell | coupling |
| B17 | **A system's sewer split across plants by share.** `outfalls = [{route, share}, ...]` (a constant, 12 monthly values or dated shares, as sources take), each plant its own effluent. Several systems into one plant already sum on the plant's route (shown on Little River: Manville and Jonah into Hutto's Central plant). Little River: five systems into four plants on one sewershed, and Hutto's four plants; until B17 each sewershed goes to its largest plant, which puts 20% of the Round Rock shed's effluent and 47% of Hutto's at the wrong outfall, the totals right (study 013c785) | shared sewersheds | coupling |
| B18 | **Infiltration and outside inflow by month or by day.** `infiltration` is one constant today; take 12 monthly values or a dated CSV, each a stated source [A], until B5 gives it from MODFLOW 6. Little River: plant flow runs lower in summer than winter at Hutto, Taylor and Thorndale (Jul-Aug over Jan-Feb 0.75-0.91), and Hutto's plants take 1,700-2,550 m3 a day beyond its own sewage. Confirmed on the chain (study 013c785): Taylor's and Thorndale's plants don't follow water use (monthly r 0.04 and -0.15) and run 16-25% lower in summer, wet-weather inflow and infiltration; a constant inflow fitted beside a flat indoor class is collinear with it (it took 93% of Taylor's plant flow), so B18 takes a series, not a fitted constant. The process version, for Andrew to weigh when B5 comes: groundwater infiltration from MODFLOW 6 drains (B5) and rain-derived inflow from a lumped SWMM sewershed (RTK unit hydrographs), both coupled, not computed in Basin Ledger | towns with plants | coupling |
| B19 | **A user's own weather beside a surface model.** A user in a SWAT+ run reads a SWAT+ station (B0); `[forcing]` places serve only runs without a surface model. Let a user name a `[forcing]` place (AORC, hourly) in any run, for a campus or town whose study's stations aren't AORC. Tier 3, on a study's ask: Little River's users take their gridMET cells' SWAT+ stations, the study's one forcing, through B0 (its session, Dec 6) | campuses, towns | coupling |

None of these puts a user's physics into Basin Ledger. B5 is the closest: the physics is a MODFLOW 6 drain, and Basin
Ledger only sends its water to the sewer.

**What a study can use on Basin Ledger 0.32.0 without waiting (checked Dec 6 against Little River's needs).** The
`[[utilities]]` chain already takes customer classes with 12 monthly values or a daily CSV, splits each class into
sewered, septic (to a `ground:` route) and consumed, sends the plant's outflow to a SWAT+ point source or off the area
(`offsite:` or `outfall:`), takes effluent from a DMR CSV, dated source shares, sources outside the model (`offsite:`),
reuse (`effluent:<system>`), leaks, and restriction cuts by class; a campus draws from a system's tap
(`utility:<name>`) and returns to its sewer. So a study's towns go on the chain now, with stand-in demand, and S3's
component replaces the demand later (B3) without rewiring. Two classes per town, indoor (the winter months' demand,
sewered) and outdoor (the summer excess, consumed), bring the plants' summer-over-winter ratio from the fixed share's
1.6-2.0 to 1.02-1.03 on Little River's four sewersheds (1999-2025, median of years; plants 0.76-0.99). Little River then ran its 14 systems this way on 0.32.0 (study 013c785, 1999-2025): the ledger closed every day, production gave back each record plus its campuses to 6e-16, and with each shed's sewered share fitted to its DMRs (0.48-0.79) the season came out 1.06-1.10 against plants 0.75-1.00, monthly r 0.89 and 0.94 at Round Rock and Hutto. The rest of the
gap is winter inflow (B18, then B5). Not built: B16, B17, B18 (B19 waits; Little River's users take its stations through B0), and a campus held inside its city's record (S3;
until then the study takes the campus's share out of the record offline).

## 8. Build order and sessions

Andrew has an agent budget to use before Dec 10. The core goes first because every study and every type stands on
it. Each session writes only its own files. Nothing is pushed, tagged or released without Andrew's word.

**Tier 1, the core (Dec 6-8).**

| Session | Repository | Builds | Done when |
|---|---|---|---|
| S1. Frame and declared user (Dec 6, first) | waterledger | `waterledger_models.users`: `frame` with the modes, destinations, provenance and the mass ledger; `calendar`; `energy` at a fixed lift [A]; `DeclaredUserBmi`; the conformance test over every component, old and new; the merged lagoon given provenance and `mode` (no number changes); the record readers (Q10) | the conformance test passes in every mode; `replay` gives back its record; the Rappahannock's 38 reported users, replayed from the same series, give its ledger to the bit. **Built Dec 6 (a0bbf19, eb86497, 503e005, cb23f43, 63c95f0); all three met.** The conformance test passes in every mode (15 cases). A daily replay gives its record back to the bit. All 198 of t4_allusers_full's ReportedUsers (79 reported and estimated, 119 unreported homes; more than the 38 counted here), replayed by `DeclaredUserBmi` through Basin Ledger 0.19.0's `WaterUser` for 10,227 days, match ReportedUser and the run's `ledger.csv` (withdrawal, consumption, return, gain) to the bit. Open: CoolingWaterBmi's staff water above a limit; DELIVERED for B4; decision 11's versions and changelog |
| S2. Basin Ledger (Dec 6-9) | basinledger | on branch `user-models` (from afbdb5b: B0's weather, the inflow role, the plant's outfall into a user, the ground return), then reference ET as an input; then, in the Rappahannock's order (homes and campuses first), B12, B3, B1, B13, B2, B11, B4, B8; then Little River's B16, B17 and B18; then B14 and tier 2's B6, B9, B7. Before any of it, `user-models` rebased onto 0.33.0 (it conflicts in config.py, driver.py, testing.py and the changelog) | each with tests on the synthetic examples, every ledger pair closed; a town from S3 on the chain with a campus as its customer. **Built Dec 6-7 on `user-models` (8b1196c to a53f4b1, 18 commits; B0 4aa2bd8 and 68c6ea0, B16 1674903, B17 8a26bd4, B18 c9ac40f, B12 ca4f347, B3 3e6e683 and f89bb2c, B1 6083890, B7 bd9ba16 with a test on the real HomeWellsBmi, B13 d274ca5, B2 2055a46, B11 cfee8a8, B4 a65ddab, B8 206c107, B14 0e7b7ff, B6 2cbbdfe, B9 e018f95, B20 a53f4b1).** Full suite 1,284 passed, 12 skipped; synthetic examples only. Open: B3 with transport and in replays; SWAT+'s PET to users; per-well delivered arrays (B4); spread intakes and well transfers carrying mass; a reservoir's stage without LAK; B20 for a replay spread over a period. Tier 3 not built: B5, B10, B15, B19 |
| S3. Homes, then towns (Dec 7-8, after S1's frame) | waterledger | `residential`, `outdoor`, `wells`; `HomeWellsBmi` first (the Rappahannock's calibration waits on it), at the industrial standard with its sensitivity and methods notes; then `SupplySystemBmi` with a campus inside its record | in `free`: Cassopolis's 1.98 maximum-day ratio, winter against summer (Shaffer 2009), the Dowagiac systems' EGLE volumes and three Rappahannock systems' DEQ months reported as skill; Little River's sewer returns against its plants' DMRs by sewershed (Jul-Aug over Jan-Feb: 1.003 Round Rock, 0.917 Hutto, 0.841 Taylor, 0.749 Thorndale), with TWDB's months held in `constrained`; a campus inside its city's record (Little River's five; the Rappahannock's); homes against USGS's county self-supply. **Built Dec 6-7 on `s3-towns-homes` (f37f5ac to 47e8093), towns first for Little River.** Skill in `free`: Little River's 10 systems against TWDB months, bias -0.24 to +0.33, monthly r 0.55-0.98; its sewersheds' Jul-Aug over Jan-Feb 1.07 / 1.11 / 1.06 / 1.06 against plants 1.00 / 0.92 / 0.84 / 0.75 (Taylor's and Thorndale's gap is inflow, B18 then B5); its five campuses inside their records to 9e-16 (`constrained`); Culpeper, New Baltimore and Bealeton against DEQ months, bias +0.06 to +0.17, r 0.43-0.77; Cassopolis's maximum-day ratio 1.88 against 1.98; summer outdoor share 24-28% against Shaffer's 16-20% (irrigated area and application ratio to calibrate); homes against USGS 2015 at 0.93-0.95 (Michigan), 0.84-0.86 (Virginia), 0.76-0.82 (Texas). Morris screens and methods notes in `docs/methods/users/`. Open: the Dowagiac systems' EGLE volumes and a campus inside Culpeper's record (no data reachable), the softener share (no source), real heads on the wells (the Rappahannock's calibration is the first check), B10, B15 |

**Tier 2, the Dowagiac's types (Dec 8-9).**

| Session | Repository | Builds | Done when |
|---|---|---|---|
| S4. Food plants | waterledger | `storage` (from the lagoon's cells), `land_application`, `FoodPlantBmi` with the bottler case | EGLE volumes for Refresco, Burnette and Honee Bear in `constrained` and reported in `free`; Burnette's spray field inside its permit's volumes; consumption against USGS's coefficients |
| S5. Herds and turf (after S3's `outdoor`) | waterledger | `HerdBmi` (water: per head, with a temperature term; manure stays in SWAT+'s management, Q9) and `TurfIrrigationBmi` | Lovelace's coefficients; GCSAA's North Central medians; EGLE's course volumes |

**The studies, alongside (in their own repositories, by their own sessions):**
- the Dowagiac's user list, every class in or out, with each user's record in the readers' form;
- the Rappahannock's swap from ReportedUser to the declared user (the identity check), then its homes;
- Little River's utilities and diversions as users.

**Dec 10: release candidates.**
- READMEs, the CHANGELOG, the methods notes (short and long, per type).
- One waterledger-models release with the lagoon, the core and tier 2.
- One Basin Ledger release with the lagoon route and B0-B4, B6-B9 and B11-B14.
- Both wait for Andrew's word.

**Tier 3 (after Dec 10, each when its trigger comes):**
- B5, groundwater into sewers: when a town's plant flow shows the gap (Dowagiac's 1-2 MGD against 0.59 pumped).
- B10 and the energy ratios: when a study's power question needs them.
- CAFO manure storage and the land route: when the nitrate stage starts.
- `AggregatePlantBmi`: if a pit's plant matters beside its lake.
- Stored runs, a `Facility`, the site: if Water Ledger shows existing users.

## 9. Decisions to confirm

**Before day 1 (these shape the interface and S1). All four decided by Andrew, Dec 6:**
1. **The interface additions. Decided by Andrew, Dec 6: all now.** Every name in section 3's table is fixed before
   day 1, in one review, the ones tier 2 and 3 use first included (product water, fuel). They are:
   - inflow;
   - returns by destination (sewer, stream, ground, land);
   - unmet demand;
   - delivered water given back;
   - a restriction fraction;
   - product water;
   - fuel;
   - the source's head, and each well's head, concentration and temperature as array inputs;
   - the wells' state counts;
   - provenance and mode.
2. **The three modes** (`replay`, `constrained`, `free`), and the rule for which runs use which. **Decided by Andrew,
   Dec 6: as recommended.**
   - history: `replay` with daily records, `constrained` with monthly or annual ones, `free` with none;
   - scenarios: `free` for what changes;
   - a scenario and its base use the same mode for each user.
3. **Towns and Basin Ledger's chain. Decided by Andrew, Dec 6: split by job, as recommended.**
   - The component owns demand, outdoor, the restriction response, losses and leaks, the treatment loss, returns by
     destination with mass, and pumping energy.
   - The chain keeps the sources and their split, the users on the system, reuse, the overnight hold, shortfall and
     the routes (`[[utilities]] component`, B3).
   - A utility without a component works as today.
4. **The declared user and ReportedUser. Decided by Andrew, Dec 6: as recommended.** `DeclaredUserBmi` in
   waterledger-models is the one way studies bring in reported users. ReportedUser stays in Basin Ledger for its own
   tests and examples. The Rappahannock switches once its identity check reproduces `t4_allusers_full`'s ledger to
   the bit.

**Defaults, taken unless Andrew changes them:**

5. **Homes (decided by Andrew, Dec 6):** residential at the same fidelity as industrial users. `HomeWellsBmi` per
   HUC-12 holds every well as an array entry with its own state; the aquifer acting on the wells comes first. Counts
   by area are public; a single well's record never with its place.
6. **The standard treatment for existing users** (section 3): no designs, runner, stored runs or facility for now.
   Grid water comes through the grid component, from each user's electricity.
7. **Golf courses:** a turf component on `land:`. A course large enough to be its own SWAT+ HRU may use a decision
   table instead, the study's choice. Its watering depth is fitted by each study, not by the package (Andrew, Dec 7; 4.7).
8. **Lawns:** water on SWAT+'s urban HRUs by `land:`, so the town's urban land and its users meet. Counting it as
   consumed stays as a setting.
9. **Manure:** stays in SWAT+'s management in this update. `HerdBmi` carries the herd's water. The CAFO manure route
   comes with the nitrate stage (tier 3), and SWAT+'s operations on those fields are removed then, so nothing is
   applied twice.
10. **Records:** the readers for public records (ECHO's DMR series, SDWIS, each state's withdrawal reports: EGLE,
    Virginia DEQ, TWDB) go in waterledger-data, beside its EGLE, USGS and CWNS readers. Every study and Basinworks'
    packs call them. A component never fetches.
11. **Model version:** raised one step, with `MODELS` recording the new types and that no snapshot is rebuilt, as
    for battery plants (1.12).
12. **Pits:** the pit lake is the study's MODFLOW 6 and SWAT+ build. The plant is a declared user at its EGLE volume
    until a model is worth it (tier 3).
