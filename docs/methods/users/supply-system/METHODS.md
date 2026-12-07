# SupplySystemBmi: a town's water, the long note

Design 0028, section 4.2, session S3, Dec 6, 2026. Code: `waterledger_models.users.supply_system`, built on the shared
pieces `users.residential` and `users.outdoor`. The short note is [README.md](README.md). Assumptions are marked [A].

## 1. What it is, and what it is not

A component for a town's public water system on a daily step: the demand of each customer class from people and
weather, the system's losses, and the returns by destination with their mass. Andrew's split of the job (decision 3,
Dec 6):

- **This component** owns the demand, outdoor water, the response to a restriction or a limit, losses and leaks, the
  treatment loss, the returns by destination with mass, and pumping energy.
- **Basin Ledger's `[[utilities]]` chain** owns the sources and their split, the users on the system (a campus on the
  town's tap), reuse, the overnight hold, shortfall and the routes (B3). The component never chooses a route; the chain
  never models demand.

It carries no place's numbers. People, homes, shares, records and campuses come from the configuration (Andrew, Dec 6:
components stay general). Weather comes only through its input variables (the one-forcing rule): in a study, Basin
Ledger sets the study's station weather on every user (B0); standalone, a script sets it the same way
(`drive_day`). Never Water Ledger's published layers or its 30-year weather.

## 2. The day

1. **Classes, delivered water.**
   - *Residential indoor:* people x `indoor_gpcd`, flat through the year (REU2016's 58.6 gallons a person a day;
     DeOreo et al. 2016, Water Research Foundation 4309, Figure 5). Range 36.7 (the efficient-fixture potential, same
     report) to 69.3 (REU1999).
   - *Residential outdoor* (`residential.summer_m3`), in the watering season only:
     - lawns: households x irrigated area x application ratio x max(0, Kc ETo - the last 7 days' mean rain), none on
       a day with at least 2.5 mm of rain [A]. Kc is FAO-56 Table 12's turf (cool 0.95, warm 0.85). The ratio sits
       below 1 because REU2016 found 72% of homes putting on less than 70% of the lawn's theoretical need; 0.5 [A].
       No soil store: the root-zone bucket (`outdoor.Bucket`, FAO-56 chapter 8) is kept for turf, not used here.
     - pools: a share of homes [A: 0.05; about 8% of U.S. households have one, PHTA's 10.4 million over ACS's 128
       million, lower in the North] x a 30% refill of 75.7 m3 spread over May 15 to Jun 15 [A], plus top-ups at
       1.05 x ETo less rain on 37 m2 [A] through Sep 15.
     - the rest (gardens, washing, filling): 2 gallons a person a day in season [A].
   - *Commercial, institutional and industrial:* a base in m3 a day by year, or gallons a person a day; flat by weekday
     unless a shape is given [A]. A study sets it from its winter production less residential indoor (the design's
     winter base).
2. **Production** is delivered water over k = (1 - loss)(1 - treatment loss). Losses default to EPA's average 16% of
   what leaves the plant (EPA 2013, Water Audits and Water Loss Control, EPA 816-F-13-002), range 5-30% [A]; the
   treatment loss (backwash) to 1% [A].
3. **The mode's target** (decision 2):
   - `free`: the model's production.
   - `constrained`: each record period's total is held. The period's difference from the model goes on outdoor water
     first (Andrew, Dec 7). The rule, in production terms, with D = record - model total for the period:
     - D < 0 (the model over the record): off outdoor first, down to no outdoor water; anything left comes off the other
       classes alike (indoor, commercial and pools [A: pools with the others]).
     - D > 0 (the record over the model): on outdoor up to `outdoor_absorb_max` x the period's modelled outdoor
       (default 1.0, so outdoor at most doubles [A]); anything left goes on every class alike. A winter month with
       little outdoor water puts its excess mostly on indoor and commercial; a summer excess goes on lawns, not the
       sewer.
     - Within the period the outdoor change is spread over the days in proportion to each day's modelled outdoor, so
       the weather's shape stays; a scaled class keeps its own daily shape (`outdoor_first` gives the two factors).

     Why: indoor use is steady through the year (REU2016's flat indoor use a person); a month's departure of a
     system's record from a weather-driven model is lawns and weather, so it belongs on outdoor water, which goes to land
     or is consumed, not to the sewer. Scaling every class alike, the rule before Dec 7, sent the summer's excess down
     the sewer: Round Rock's sewershed came out at 1.35 summer over winter against the plants' 1.00 (section 3).

     The model's totals come from its standalone run on the study's weather (`standalone_totals`): `model_totals` (the
     production) and `model_outdoor_totals` (the outdoor class in production terms, `part="outdoor"`, the period sums
     of the output `water_user_outdoor_water__withdrawal_volume_flux`). The study writes both at build; later Basin
     Ledger's B20 sums the two outputs at start-up. A period with no record runs free and is flagged.
   - `replay`: a daily record's day exactly (to the bit with no customer, limit or restriction acting); a monthly or
     annual record spread over the model's daily shape, every class scaled alike (only constrained was decided).
4. **Customers inside the record** (`customers_in_record`, a campus on city water). Each day the chain sets the
   customers' withdrawal and return as inputs. Their water is delivered water: their consumption comes off outdoor
   and pool first, spilling to indoor, and their return off indoor and commercial [A: which classes]. At the plant
   their water is their withdrawal over k, the town's losses on it included, the same grossing Basin Ledger's chain
   applies to a tap user (the loss share, `water_user_loss_water__volume_flux` over the withdrawal, is 1 - k). So the
   town's own production plus the customers' withdrawal over k is the record every day, and nothing is counted twice
   (Andrew's standing rule for campuses inside a utility's total). What could not be covered is reported. (Until
   f4526f7 the campus's delivered water came off the record without its losses, so the town ran over the record by
   them: 2,826 m3 at Hutto in August 2025, found by Little River on Basin Ledger 28e8fad.)
5. **A restriction** (input fraction) cuts outdoor only; pools are kept [A]. **A limit** on production cuts outdoor,
   then pools, then commercial, then indoor [A], each cut reported as that class's unmet demand (in delivered water;
   the total unmet in production is the classes' over k).
6. **Destinations.**
   - Treatment loss to the sewer (the backwash goes down the drain) [A].
   - Distribution losses: the real share (leaks, 0.6 [A]: half to two-thirds are real) to the ground; the apparent
     share (meter error, unbilled use) consumed.
   - Indoor and commercial: 3% consumed [A: 2-5%]; the rest to the sewer at `sewered_share`, the remainder to septic
     (ground). Commercial may set its own sewered share.
   - Outdoor and the rest: a land return on the urban land (decision 8) or consumed (`outdoor_to`). Pool water is
     consumed [A].
7. **Mass.** Each species enters at the intake's concentration. The people's loads are added to indoor water:
   nitrogen 5 kg a person a year (the Chesapeake Bay Program's onsite panel, Tetra Tech 2012), chloride from diet
   (1.9 kg a person a year [A: CDC's sodium intake as NaCl]) and softeners (83 kg Cl a softening home a year [A:
   Minnesota DNR's 300 lb salt], at a 0.5 share [A]). Indoor solutes all go to the returns [A]. On septic, 20% of
   nitrogen is removed in the drainfield (same panel) and reported as transformed. A limit's indoor cut scales the
   loads.
8. **Energy:** pumping at a fixed lift and efficiency [A], or a declared kWh a cubic metre. A source head from the
   aquifer is B10's, later.

Every day closes: withdrawal = consumption + returns, and returns = sewer + ground + land. For Basin Ledger's B3 the
four classes plus `water_user_loss_water__volume_flux` (every loss, the treatment loss inside it) equal the
withdrawal every day. The conformance test (`tests/test_users_conformance.py`) checks water, destinations and mass every
step in all three modes, flows non-negative, the limit held, and state carried to the bit.

## 3. Checks against real figures (all `free` unless said)

Scripts and their output CSVs are beside this note. The studies' files are read only, through `waterledger_data.methods` (the
public set and each study's own set on R2; `docs/methods/INPUTS.md`).

**Little River, Texas, 1999-2025** (`skill_little_river.py`). Ten systems; people from TWDB's population by year;
commercial from each year's January-February production less residential indoor; sewered shares from the study's
stand-in fit (`data/users/chain/fit.csv`); warm-season turf watered March to November [A]; each system on the
study's gridMET SWAT+ station nearest its place's centre [A].

| System | Bias | Monthly r | Jul-Aug over Jan-Feb, model / TWDB |
|---|---|---|---|
| Round Rock | -0.13 | 0.55 | 1.55 / 2.01 |
| Cedar Park | -0.09 | 0.82 | 1.53 / 1.82 |
| Leander | -0.06 | 0.95 | 1.87 / 2.16 |
| Brushy Creek MUD | -0.12 | 0.89 | 1.68 / 2.19 |
| Fern Bluff MUD | -0.24 | 0.80 | 1.82 / 2.98 |
| Hutto | +0.33 | 0.94 | 2.02 / 1.71 |
| Manville | -0.09 | 0.95 | 1.51 / 1.84 |
| Jonah | +0.02 | 0.98 | 1.75 / 1.78 |
| Taylor | +0.07 | 0.76 | 1.63 / 1.60 |
| Thorndale | +0.08 | 0.81 | 1.78 / 1.77 |

The default priors under-water the larger Austin-area suburbs' summers. That is what a study's calibration of the
irrigated area and application ratio is for (section 5).

Sewer returns (and the campuses') by sewershed against the plants' DMRs:

| Sewershed | Bias | Monthly r | Jul-Aug over Jan-Feb, model / plants |
|---|---|---|---|
| Round Rock | -0.16 | 0.90 | 1.07 / 1.00 |
| Hutto | -0.07 | 0.93 | 1.11 / 0.92 |
| Taylor | -0.16 | 0.06 | 1.06 / 0.84 |
| Thorndale | -0.13 | -0.17 | 1.06 / 0.75 |

The model's season ratio, 1.06-1.11, matches the stand-in chain's 1.06-1.10. The plants' winter excess, and so the
poor monthly r at Taylor and Thorndale, is inflow and infiltration, which no demand model gives. That is Basin Ledger's
B18 (infiltration by month), then B5. The bias is partly the stand-in's sewered shares, fitted on production rather than
delivered water [A].

The same sewersheds in `constrained`, each system held to its own TWDB months (to round-off), the campuses' returns
added. Outdoor first is Andrew's Dec 7 rule. "All classes" is the rule before it: the free month x record over model,
which is exact, since the day is linear in the classes when nothing else acts.

| Sewershed | Plants | Free | Outdoor first | All classes |
|---|---|---|---|---|
| Round Rock | 1.00 | 1.07 (r 0.90) | 1.13 (r 0.71) | 1.35 (r 0.61) |
| Hutto | 0.92 | 1.11 (r 0.93) | 1.18 (r 0.93) | 1.18 (r 0.91) |
| Taylor | 0.84 | 1.06 (r 0.06) | 1.08 (r -0.05) | 1.05 (r -0.12) |
| Thorndale | 0.75 | 1.06 (r -0.17) | 1.08 (r -0.17) | 1.06 (r -0.16) |

The first number in each cell is Jul-Aug over Jan-Feb; r is the monthly correlation with the plants. The bias, outdoor
first, is -0.12, -0.08, -0.16 and -0.14.

Reading:

- At Round Rock, where the summer records run well over the model (TWDB's 1.8-2.2 Jul-Aug over Jan-Feb, the model's
  1.5-1.9), outdoor first takes most of the summer excess off the sewer: 1.13 against 1.35.
- It is still above free (1.07) and the plants (1.00), for two reasons:
  - a summer excess past the cap goes on every class;
  - a winter excess (D > 0 with little outdoor) goes on indoor and commercial.
- The monthly r falls from free's 0.90 because the record's month-to-month noise reaches the sewer through the
  non-outdoor part. A study that holds TWDB's months takes that noise with them.
- At Hutto's sewershed the two rules land together (1.18) by different routes (`little_river_systems.csv`):
  - Hutto's own system runs over its record all year (free bias +0.33). Outdoor first takes the winter cut off indoor,
    so its winter sewer falls and its ratio rises to 1.26, where all classes gives 0.94.
  - Manville, the larger system, goes the other way: 1.16 against 1.34.
- Taylor and Thorndale have little to move: the record and the model agree in season. Their poor r is inflow and
  infiltration, as in free.
- The cap's effect is in `absorb_sweep.csv` (`absorb_sweep.py`, one at a time). The Morris screen runs `free`, where
  the cap doesn't act. Round Rock's sewershed by `outdoor_absorb_max`, Jul-Aug over Jan-Feb (monthly r):

  | Cap | 0 | 0.5 | 1 (default) | 2 | none |
  |---|---|---|---|---|---|
  | Round Rock | 1.36 (0.63) | 1.21 (0.68) | 1.13 (0.71) | 1.09 (0.76) | 1.08 (0.87) |

  Hutto runs 1.28 to 1.16 over the same caps. Taylor and Thorndale stay at 1.06-1.14. At the default, Round Rock's
  summer excess often passes the cap: the record's summer outdoor is more than twice the model's on the default lawn
  priors, which under-water these suburbs (section 3). Calibrating the irrigated area and application ratio is the
  better fix. Raising the cap hides the model's error in the outdoor class. With no cap, Round Rock's sewershed comes
  back to free's season and r.

**Little River's five campuses inside their cities' records** (`constrained`, 324 months). Switch and Sabey on Round
Rock, Skybox Hutto 2 on Hutto, Skybox Austin I and 19025 N Heatherwilde on Pflugerville. The town's own production plus
the campuses' production (their delivered water grossed by the town's loss share, as the chain asks it) equals TWDB's
record to 8.9e-16, 6.7e-16 and 7.8e-16 (relative, worst month). The campuses are 0.27%, 1.9% and 0.96% of 2025's
production; 0.22%, 1.6% and 0.80% as delivered water. Pflugerville's sewered share is the median of the fitted ones,
0.6158 [A].

**Rappahannock, Virginia, 1999-2025** (`skill_virginia_michigan.py`). DEQ's monthly withdrawals; SDWIS's people; the
study's AORC forcing stations. New Baltimore Regional replaces Warrenton Service Area, whose DEQ record (234 m3 a day)
is not the town's.

| System | People | Bias | Monthly r | Jul-Aug over Jan-Feb, model / DEQ | Summer outdoor share |
|---|---|---|---|---|---|
| Culpeper | 21,184 | +0.06 | 0.77 | 1.38 / 1.24 | 0.24 |
| New Baltimore | 8,818 | +0.17 | 0.43 | 1.46 / 1.43 | 0.28 |
| Bealeton | 4,250 | +0.13 | 0.68 | 1.38 / 1.12 | 0.24 |

**Winter against summer (Shaffer 2009).** Shaffer's summer outdoor share for the Midwest and East is 16-20% of
summer use. On the default priors the model runs higher: 24-28% in Virginia, 24% at Cassopolis, 31% on the test town.
The irrigated area and application ratio are the priors to bring down where a study's records say so.

**Cassopolis, Michigan, 2017** (the Dowagiac's gridMET pack: tmmx, tmmn, pr and gridMET's ETo). SDWIS's 1,815 people
and 842 connections (as households [A]); commercial set so the year's average meets the asset management plan's
218,000 gallons a day [A]. Maximum-day ratio 1.88 against the plan's 1.98 (2.24 with no commercial base). The maximum
day is Jun 10. Summer outdoor share 0.24.

**The Dowagiac systems' EGLE volumes** are not checked: there are no per-system EGLE files in this checkout, and
michigan.gov refuses scripted requests. Left open.

## 4. Sensitivity (Morris)

Script: [../sensitivity.py](../sensitivity.py). Output: `morris.csv` (mu, mu*, sigma for each prior and output) and
`../run_info.json`. Method: Morris elementary effects (Morris 1991; mu*, Campolongo et al. 2007), with the data center
analysis's functions unchanged. r = 60 trajectories on a 4-level grid, 840 runs, seed 20261206.

Setup: a hypothetical town of 10,000 people, `free`, over 2010-2019 on the Rappahannock study's Culpeper station
(sta070), weather through the inputs. Each prior is an independent uniform over its range:

- the packages' own ranges: indoor 36.7-69.3 gpcd, irrigated area 50-500 m2 a home, application ratio 0.2-1.0, pool
  share 0-0.15, the rest 0-5 gpcd, the loss fraction 0.05-0.30;
- turf Kc 0.80-0.95 (FAO-56 Table 12, warm-season low to cool-season high);
- [A]: persons a household 2.2-3.1, rain skip 0-10 mm, commercial 10-60 gpcd, the real loss share 0.5-0.67, the
  treatment loss 0-0.03, the sewered share 0.6-1.0.

The three priors with the largest mu* for each output (the output's mean over all runs in brackets):

| Output | First | Second | Third |
|---|---|---|---|
| Production, gpcd (127) | commercial 60 | indoor 40 | loss fraction 39 |
| Jul-Aug over Jan-Feb (1.49) | irrigated area 0.61 | application ratio 0.44 | commercial 0.28 |
| Maximum day over the ten years' mean (2.10) | irrigated area 1.48 | application ratio 1.06 | commercial 0.53 |
| Consumed share (0.095) | loss fraction 0.095 | real loss share 0.027 | pool share 0.015 |
| Ground share (0.21) | sewered share 0.27 | loss fraction 0.11 | real loss share 0.027 |
| Sewer share (0.58) | sewered share 0.27 | loss fraction 0.17 | irrigated area 0.11 |

Reading:

- **The amount** is the commercial base, indoor use and the loss fraction. A study sets the base from its winter
  records, so with a record the loss fraction and indoor use are what's left to calibrate.
- **The season and the peak** are the lawn: the irrigated area, then the application ratio. These two are a study's
  first calibration targets against its summer months. Kc and the rain skip move them much less.
- **Where the water goes** is the sewered share and the loss fraction, then the real share of losses. A study with
  plant DMRs fits the sewered share; the real share (0.5-0.67 [A]) has no local source anywhere checked.
- Pools, the rest and the treatment loss rank low everywhere: their defaults can stand.

The rain skip at 0 mm used to turn every day into a skipped day. The screen found it, and `outdoor.lawn_mm` was
fixed (b30b4da): a dry day is never skipped.

## 5. For a study

- Set people (by year), households, the sewered share, the commercial base and the season from the study's own records;
  calibrate the irrigated area, application ratio and loss fraction against the system's months. Run `constrained` or
  `replay` where a record exists.
- Put a campus inside its city's record with `customers_in_record`, never in the town's totals.
- Write `model_totals` and `model_outdoor_totals` at build with `standalone_totals(config, weather)` and
  `standalone_totals(config, weather, part="outdoor")` on the study's weather (until Basin Ledger's B20 does it).
- Holding a record in `constrained` brings the record's month-to-month noise with it. Where the record is the question
  (a system's production), hold it; where the sewer is, compare free as well.

## 6. Left open

- The Dowagiac systems' EGLE volumes (no files; michigan.gov refuses scripts).
- The Rappahannock's campuses on Culpeper: their builders live in a study scratchpad, so not checked here.
- A source head for pumping power (B10): only a fixed lift for now.
- The summer outdoor share runs above Shaffer's 16-20% on the default priors.
- Sewershed season and bias: inflow and infiltration (B18, then B5).
- In Basin Ledger, transport and replays with a town component are refused for now (B3's open item).
