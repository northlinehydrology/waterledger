# TurfIrrigationBmi: irrigated turf, the short note

Design 0028, section 4.7, session S5. Code: `waterledger_models.users.turf`, on `outdoor`'s FAO-56 bucket. The long
note is [METHODS.md](METHODS.md).

**What it does.** One component for each golf course, campus lawn or school field.

- A root zone keeps its water over the irrigated area (FAO-56 chapter 8). The defaults are a 0.3 m root zone [A] in
  sandy loam (39 mm available), and cool-season turf with Kc 0.95 against Penman-Monteith reference ET (FAO-56
  Table 12).
- Reference ET is the run's input where it is set (gridMET's, through B0). Otherwise the component computes
  Penman-Monteith from its weather inputs.
- In the watering season (April 15 to October 15 [A]) and on watering days, it irrigates when the root zone has lost
  its readily available water, back to field capacity, at a 0.75 sprinkler efficiency (Brouwer et al. 1989).
- A restriction cuts the day's water, and a limit cuts what is left, reported unmet. The root zone gets what was
  applied, so a cut turf asks again sooner.
- Where the water goes:
  - default, decision 7: every drop is a land return for Basin Ledger's `land:` route onto the course's HRUs, where
    SWAT+ evaporates and percolates it;
  - or `consumed`: 90% consumed here (Shaffer and Runkle 2007) and the rest to the ground.

`free` where there's no record. `constrained` to an annual reported volume where there is one, such as EGLE's for
courses able to withdraw 100,000 gallons a day. The root zone then runs on the model's own water and the factor says
how far the course is from its settings. `replay` takes a daily record.

**Skill, `free`: a 47-acre course with every default,** on the Dowagiac's gridMET cells for four southwest Michigan
counties, 2009-2024:

| Measure | Model | Reference |
|---|---|---|
| Acre-feet an irrigated acre | 1.94 (1.59-2.32, 10th-90th); 2.11 in 2020 | GCSAA 2020 North Central median, 0.77 |
| Acre-feet a facility | 91 | GCSAA North Central median facility, 40.5 |
| Gallons a day a course | 81,400 | EGLE's Michigan median, 43,500 |
| Gallons a day, 2025 (to Sep 30) | 86,600 | EGLE's 37 reporting courses in Cass, Van Buren, Berrien, Kalamazoo: 40,100 |
| Irrigated acres EGLE's 2025 volumes imply at the model's depth | 23 (7-41) | GCSAA's median, 47 |

**The defaults put on about 2.4 times what North Central courses report.** Kc times ETo over the season is about
750 mm, and the season brings about 600 mm of rain. A 39 mm store refilled to field capacity can't hold most of that
rain, so the model irrigates for nearly all of the ET.

Courses apply about 9 inches, as if most of the rain counted. In practice: deeper effective roots, deficit
irrigation, and watering ahead of forecast rain.

A study fits the store, Kc and the refill to GCSAA's regional median (or to its courses' EGLE volumes) before using
`free`. A 120 mm store with Kc 0.85, a half refill and 0.85 efficiency gives 0.67 (`sweep.csv`). Nothing in the
package is tuned.

**What to calibrate (Morris).** The depth moves with the trigger, the root zone (depth and AWC), the refill ratio, p,
Kc and the efficiency, each mu* 0.37-0.69 acre-feet an acre. No one dominates, so fit the store and the refill first:
they set how much rain counts.
