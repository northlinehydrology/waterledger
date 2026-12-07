# TurfIrrigationBmi: irrigated turf, the long note

Design 0028, section 4.7, session S5, Dec 7, 2026. Code: `waterledger_models.users.turf`, on `outdoor` (reference
ET, the season) and the shared `frame` (modes, destinations, balances). The short note is [README.md](README.md).
Assumptions are marked [A].

## 1. What it is

One component for each irrigated turf: a golf course, a campus's lawns, a school's fields. Irrigation is the whole
user: water from ET and rain each day. So it sits at level 3 of the evidence ladder, a root zone that keeps its water
from day to day (FAO-56 chapter 8).

Its water is applied through Basin Ledger's `land:` route onto the course's HRUs (decision 7). A course large
enough to be its own SWAT+ HRU may use a decision table instead, the study's choice.

No place's numbers are in the component. Weather comes only through its inputs: B0's daily weather and the
reference ET where the run sets it (the one-forcing rule). Never Water Ledger's published 30-year layers.

## 2. The day

1. **Reference ET** (`outdoor.day_eto`): the input where set (gridMET's grass reference ETo through B0, as the
   Dowagiac's pack carries it), else FAO-56 Penman-Monteith from the inputs with FAO-56's fallbacks.
2. **The root zone** (`turf_day`, `settle`; FAO-56 eqs. 82-86):
   - total available water TAW = 1000 (theta_fc - theta_wp) Zr: 0.13 m3 m-3, the middle of FAO-56 Table 19's sandy
     loam (0.11-0.15), over 0.3 m [A: managed turf roots are far shallower than Table 22's 0.5-1.0 m maximum; a USGA
     green's root zone is 0.3 m], so 39 mm;
   - readily available RAW = p TAW, p 0.40 cool season, 0.50 warm (Table 22);
   - ET = Ks Kc ETo, with Kc 0.95 cool season and 0.85 warm (Table 12, turf grass mid-season). Design 0028 gives
     cool-season turf 0.90-0.95 against Penman-Monteith: Smeal et al. (2003)'s 0.85 was against FAO-24 Penman, and
     their site's Penman-Monteith was 0.785 of it. Ks falls linearly below RAW (eq. 84);
   - rain and irrigation enter whole (no runoff [A]); water past field capacity percolates.
3. **The rule.** In the season (April 15 to October 15 [A], residential's) and on a watering day (`watering_days`),
   it irrigates when the depletion passes `trigger` x RAW (1.0: FAO-56's management allowed depletion), `ratio` of the
   depletion (1.0: back to field capacity).
   - Gross is net over the application efficiency: 0.75 for sprinklers (Brouwer et al. 1989, FAO Irrigation Water
     Management Training Manual 4).
   - Gross is held to `max_mm_day` where the system's capacity is known.
4. **Restriction and limit.** `water_user_outdoor_water__restriction_fraction` cuts the day's water by its share. The
   limit cuts what is left, and that cut is reported unmet. The root zone gets the share applied, so a cut turf is
   drier and asks again sooner. That is its answer to a drought rule.
5. **The modes** (`frame.record_day`).
   - `free`: the model.
   - `constrained`: the record's period total over the standalone run's (model_totals from
     `standalone_totals(config, weather, cls=TurfIrrigationBmi)` on the study's weather), each day's water times that
     factor. Turf's water is all outdoor, so SupplySystemBmi's outdoor-first rule is this factor. The root zone runs on
     the model's own water (the record's over the factor, less any restriction's or limit's cut) [A]: the factor says
     the course's area or practice differs from the settings, not that the turf got wetter. So a constrained run's
     root zone is the free run's to the bit (a unit test).
   - `replay`: a daily record's day exactly; a monthly or annual one spread over the model's days.
   - A period with no record runs free and is flagged.
6. **Where it goes** (`outdoor_to`).
   - `land` (default; decisions 7 and 8): every drop is a land return. SWAT+ evaporates and percolates it on the
     course's HRUs, about 90% consumed there by Shaffer and Runkle (2007)'s irrigation median.
   - `consumed`: 90% consumed here (Table 9: irrigation, Great Lakes Basin median; 90-96 its quartiles), the rest to
     the ground as deep percolation (over sandy outwash, recharge to MODFLOW 6).
   - The bucket's own ET and percolation are reported as diagnostics, not the ledger.
7. **Mass.** Species are carried at the intake's concentration, all of it with the return: to land, or down with the
   percolating water when consumed [A: evaporation leaves the salts behind].
8. **Energy:** pumping at a fixed lift or a declared intensity [A]. A course's irrigation pressure (often 80-100 psi
   at the heads) goes in the lift.

Every day closes in water and mass. The conformance test runs four cases: `free` on land, `free` consumed with a
system capacity, `constrained` on an annual record, and `replay` on a monthly record with a gap; each has a growing
area and watering days. The unit tests check the bucket against `outdoor.Bucket`, the season and days, the area units
and Kc, the restriction's and limit's effects on the root zone, constrained on the free bucket, and replay to the
bit.

## 3. Check against GCSAA and EGLE

`skill_gcsaa_egle.py`, outputs `gcsaa_cells_years.csv`, `egle_2025_courses.csv`, `summary.csv`, `sweep.csv`.

- **Weather:** the Dowagiac's Basinworks gridMET pack: tmmx, tmmn, pr and gridMET's ETo, which the component takes as
  its reference ET input. The cell nearest each of Cass, Van Buren, Berrien and St. Joseph Counties' centres [A],
  each year from January 1. The pack's 2025 ends September 30. In 2009-2024 a median 3.5% of a season's water came
  after that.
- **The course:** GCSAA's North Central median irrigated area, 47 acres, cool season, every other setting default.
- **References:**
  - GCSAA, 2022, *Golf Course Environmental Profile, Phase III, Vol. I* (2020 data), North Central region: a median
    0.77 acre-feet an irrigated acre, 47 irrigated acres and 40.5 acre-feet a facility
    (`wateruse.GCSAA_REGION_ACRE_FEET`);
  - EGLE's Michigan median course, 43,500 gallons a day (`wateruse.GOLF["MI"]`: 2025, 453 courses reporting);
  - EGLE's 2025 file (`wateruse.egle_use_file()`, names removed): each course's yearly gallons by county. **EGLE's
    course volumes are reachable.** S3 found the Dowagiac systems' volumes unreachable, but golf courses are flagged
    in the file. Without names, a course's irrigated area is not known.

| Measure | Model | Reference |
|---|---|---|
| Acre-feet an irrigated acre, median of 4 cells x 16 years | 1.94 | GCSAA 2020, 0.77 |
| the same, 10th-90th percentile | 1.59-2.32 | |
| the same, 2020 (GCSAA's year), median of 4 cells | 2.11 | 0.77 |
| Acre-feet a 47-acre facility, median | 91 | GCSAA's median facility, 40.5 |
| Gallons a day a 47-acre course, median | 81,400 | EGLE's Michigan median, 43,500 |
| Gallons a day, 2025 to Sep 30 (over 365 days), median of 4 cells | 86,600 | EGLE 2025's 37 courses in Cass (3), Van Buren (4), Berrien (14) and Kalamazoo (16, on Van Buren's cell [A]): median 40,100 |
| Irrigated acres EGLE's 2025 volumes imply at the model's 2025 depth, median (25th-75th) | 23 (7-41) | GCSAA's median, 47 |
| `constrained` on the median course's 2025 volume, 47 acres at Cass's cell: the factor | 0.49 | the record held to round-off |

Season medians, 2009-2024 (April 15 to October 15): ETo 792 mm, rain 601 mm, 24 watering days, 23 inches applied.

Reading:

- **The defaults apply about 2.4 times what North Central courses report.** Kc ETo over the season is about 750 mm
  and the rain about 600. A 39 mm store refilled to field capacity loses most rain to percolation, so the model
  irrigates for nearly all of the ET. Courses apply about 9 inches, as if most of the rain counted: deeper effective
  roots than a green's, deficit irrigation of fairways, and watering ahead of forecast rain [A].
- **EGLE agrees with GCSAA.** The 37 southwest Michigan courses' median, 40,100 gallons a day, is GCSAA's 40.5
  acre-feet a facility (36,100 gallons a day) within 11%, and below EGLE's statewide 43,500. At the model's depth they
  imply 23 irrigated acres, half of GCSAA's 47: the same factor of two, seen from the course's side.
- **Their sources:** a median 35% from groundwater; at least a quarter of the courses take all their water from wells,
  and at least a quarter all from surface water. Basin Ledger's routes take the split.
- **What moves the depth** (`sweep.csv`, Cass's cell, 2009-2024, defaults 1.85):

  | Settings | Acre-feet an acre | Over GCSAA |
  |---|---|---|
  | Kc 0.85 (FAO-56's managed deficit, less 0.10) | 1.55 | 2.0 |
  | efficiency 1.0 | 1.39 | 1.8 |
  | refill ratio 0.5 | 1.59 | 2.1 |
  | trigger 1.5 RAW | 1.53 | 2.0 |
  | root depth 0.5 m | 1.66 | 2.2 |
  | TAW 120 mm | 1.22 | 1.6 |
  | season May 1 to Sep 30 | 1.63 | 2.1 |
  | TAW 120 mm, Kc 0.85 | 1.09 | 1.4 |
  | TAW 120 mm, ratio 0.5 | 1.00 | 1.3 |
  | TAW 120 mm, Kc 0.85, ratio 0.5, efficiency 0.85 | 0.67 | 0.87 |

  No one literature value closes the gap. The store (how much rain counts) is the largest single lever. Nothing in
  the package is tuned: a study fits these to its region (below).
- gridMET's ETo at Cass's cell is 9% above the component's own Penman-Monteith from temperatures alone (Hargreaves'
  radiation, the minimum as dew point, 2 m s-1 wind). The pack's ETo is the input, as the one-forcing rule asks, and
  that 9% is in the depth.

## 4. Sensitivity (Morris)

Script: [../sensitivity_herds_turf.py](../sensitivity_herds_turf.py). Output: `morris.csv` and
`../run_info_herds_turf.json`. Morris elementary effects, r = 60 on a 4-level grid, 480 runs, seed 20261207.

Setup: the 47-acre course, `free`, 2009-2024 at the Dowagiac's cell nearest Cass County's centre. Seven priors,
each uniform:
- Kc 0.80-0.95 (FAO-56 Table 12: cool season, less its 0.10 for managed deficit, to warm season);
- p 0.3-0.6 [A, around Table 22's 0.4 and 0.5];
- AWC 0.06-0.18 (Table 19: loamy sand's low to loam's high);
- root depth 0.15-0.5 m [A];
- trigger 0.5-1.5 [A];
- refill ratio 0.3-1.0 [A];
- efficiency 0.65-0.85 [A, around Brouwer's 0.75].

The priors with the largest mu* for each output (the output's mean over all runs in brackets):

| Output | First | Second | Third |
|---|---|---|---|
| Acre-feet an acre (1.38) | trigger 0.69 (down) | root depth 0.44 (down) | refill ratio 0.44 (up) |
| Watering days a year (45) | trigger 46 | root depth 45 | AWC 43 (all down) |
| Largest day over the mean watered day (1.77) | trigger 1.29 | p 0.60 | root depth 0.42 |
| July and August's share of the year (0.41) | p 0.04 | trigger 0.03 | root depth 0.03 |

Reading:

- **The depth has no single lever.** All seven priors move it by 0.37 to 0.69 acre-feet an acre over their ranges:
  the trigger, the store (root depth and AWC), the refill, p, Kc and the efficiency. A study fits the store and the
  refill first, since they set how much rain counts. Kc and the efficiency have the narrowest literature ranges.
- **The watering days are the store:** a deeper store and a later trigger water less often, in larger doses.
- **The season's shape is the weather's.** July and August take about 40% of the year whatever the settings.

## 5. Exceptions to the standard treatment

As design 0028, section 3, for existing users: no designs, no shared Monte Carlo runner, no standard loads, no stored
runs, no `Facility`. Grid water comes through the grid component, from the pumping electricity.

## 6. For a study

- Every course, campus and school field in or out (CLAUDE.md's standing rule): EGLE's reporting courses where the
  state reports them; the rest from imagery or GCSAA's regional median area.
- The irrigated area from imagery (greens, tees and fairways; roughs often not watered), else GCSAA's regional median.
- A course with an EGLE volume runs `constrained` in history and `free` in scenarios. Its standalone fit (B8)
  sets the store, Kc and the refill so `free` reproduces its volumes.
- A course without a record runs `free` with those settings fitted to GCSAA's regional median depth, or to the
  county's reporting courses' median, on the study's weather. Not the package's defaults: at the defaults it would be
  about twice its neighbors.
- Its water on the course's HRUs through `land:` (B14's HRU helper), so SWAT+ sees the irrigation.

## 7. Left open

- The defaults' depth is about twice the reported. Decided (Andrew, Dec 7; design 0028, 4.7): the package carries no
  regional fit and keeps FAO-56's defaults; each study fits the store, Kc, refill and efficiency to its courses'
  reported volumes (or GCSAA's regional median where it has none), and runs a course with a reported volume in
  `constrained`.
- No course-level record with its irrigated area: EGLE's file has no names, and GCSAA has no courses. A study's own
  courses (name, area from imagery, EGLE volume) are the first real check of the daily shape.
- Rain forecast skipping (superintendents water ahead of rain) is not modelled [A].
- gridMET's ETo against the stations' (9% above the component's temperature-only Penman-Monteith here) is the
  study's forcing check (design 0028, section 3), not this component's.
