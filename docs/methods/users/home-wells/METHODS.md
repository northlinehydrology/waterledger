# HomeWellsBmi: homes on their own wells and septic, the long note

Design 0028, section 4.3, session S3, Dec 6, 2026. Code: `waterledger_models.users.homes`, built on the shared pieces
`users.residential`, `users.outdoor` and `users.wells`. The short note is [README.md](README.md). Assumptions are marked
[A].

## 1. What it is

One component for each group of homes on their own wells and septic, usually a HUC-12. Each household well is an
array entry with its own state; there is no component per well (section 6). Andrew, Dec 6: residential is modelled at
the industrial users' fidelity. Each well draws little, but together the aquifer acts on them: a well's draw can
change, its water can fall below the pump, and its water can be polluted. So a well's column, its short or dry state
and its water against the drinking water standards are outputs.

The home's water is the same as a town's homes (`residential`), so a home is computed alike on a town's system or its
own well. Homes have no record: the component runs `free` in every run. USGS's county self-supply is itself a
coefficient times population, so it is the check, not a target.

No place's numbers are in the component; weather comes only through its inputs (the one-forcing rule).

## 2. The day

1. **Demand** (`residential`):
   - indoor: people x 58.6 gallons a day (REU2016; DeOreo et al. 2016), flat;
   - the summer extra: lawns (households x irrigated area x application ratio x max(0, Kc ETo - recent rain), skipped
     on a rain day of 2.5 mm or more [A]), pools and the rest. Sources and [A] marks as in the supply system's long
     note, section 2.
2. **Wells** (`wells.step`). Each day the framework sets each well's head (Basin Ledger's B7). For each well:
   - column = head - pump elevation;
   - dry: the column at or below 0, or below `recover_m` once dry [A: 0 m];
   - short: not dry and the column below a 3 m margin [A: a cell's head is not the well's pumping level; drawdown and
     well loss add a few feet];
   - a head not given (NaN) leaves the well working with an unknown column [A].
3. **Homes on the wells.** The group's homes are spread over the wells by weight [A]. A dry well's homes draw nothing,
   their septic return stops with it, and their demand is reported as unmet. So the group's pumping falls by its dry
   wells' share: the household's answer to the aquifer.
4. **Returns.**
   - Indoor to the ground through septic, less 3% consumed [A].
   - Outdoor and the rest to land or consumed (`outdoor_to`, decision 8); pool water consumed [A].
   - Each well's withdrawal and septic return are arrays, for placing on its cell.
5. **Mass.** Each well's water carries its own concentrations (an array input). Loads are added to the septic water:
   nitrogen 5 kg a person a year leaving the tank, 20% removed in the drainfield and reported as transformed (the
   Chesapeake Bay Program's onsite panel, Tetra Tech 2012); chloride from diet and softeners [A].
6. **Standards.** A well is over a standard when its water passes nitrate 10 mg/L as N (EPA's MCL, 40 CFR 141.62) or
   chloride 250 mg/L (EPA's secondary standard, 40 CFR 143.3), or a standard the configuration gives. Counts of short,
   dry and over-standard wells are outputs. `well_summary()` gives each well's days short, dry and over, and its
   smallest column. Counts by area are public; a single well's record is never published with its place.
7. **Energy:** a fixed lift, or each well's lift from its head to the land surface plus the pressure tank's setting
   [A].

Temperature is not reported until groundwater heat is coupled (MODFLOW 6's GWE, B15): no made-up number.

Every day closes in water and mass. The conformance test runs two cases (land and consumed outdoor water, a recover
depth, wells going short and dry under a moving head). The unit tests check a dry well's stop and its septic's, the
counts and the summary, the mass and the grid.

## 3. Check against USGS's 2015 county self-supply

`skill_usgs_2015.py`, output `usgs_2015_counties.csv`. Source: `waterledger_data.wateruse.usgs_2015` (Sleckman, Ross and
Cook 2026, doi:10.5066/P14Q6AVK). People are USGS's self-supplied population: TP-TotPop less PS-TOPop, or less
PS-GWPop + PS-SWPop where only the parts are given (Virginia). The withdrawal is DO-WGWFr + DO-WSWFr. One group per
county over 2015, on each study's own weather at the station or cell nearest the county's centre [A]. Texas uses
warm-season turf watered March to November [A]. No heads are set, so no well goes dry: this checks the water.

| County | Self-supplied people | USGS gpcd | Model gpcd | Model / USGS | Outdoor share of the year |
|---|---|---|---|---|---|
| Williamson, TX | 8,035 | 105 | 82 | 0.79 | 0.29 |
| Travis, TX | 52,440 | 104 | 79 | 0.76 | 0.26 |
| Milam, TX | 4,481 | 105 | 81 | 0.78 | 0.28 |
| Bastrop, TX | 807 | 99 | 81 | 0.82 | 0.28 |
| Cass, MI | 38,815 | 72 | 68 | 0.95 | 0.14 |
| Van Buren, MI | 48,682 | 72 | 67 | 0.93 | 0.13 |
| Berrien, MI | 45,599 | 72 | 68 | 0.95 | 0.14 |
| Culpeper, VA | 26,406 | 80 | 69 | 0.86 | 0.15 |
| Fauquier, VA | 31,328 | 80 | 68 | 0.84 | 0.13 |

Reading:

- **Michigan, 0.93-0.95.** USGS uses a flat 72 gpcd for the state; the model gives 67-68 on the default priors.
- **Virginia, 0.84-0.86.**
- **Texas, 0.76-0.82.** USGS's coefficient is near 100 gpcd; the model gives about 80 with the default irrigated area.
  A study sets its own area and ratio.
- Bastrop's centre is south of the Little River stations, so the nearest station is used.

USGS's figures are coefficients, not measurements, so this is a check of scale, not of skill in time.

## 4. Sensitivity (Morris)

Script: [../sensitivity.py](../sensitivity.py). Output: `morris.csv` and `../run_info.json`. Method: Morris elementary
effects (Morris 1991; mu*, Campolongo et al. 2007), with the data center analysis's functions unchanged. r = 60
trajectories on a 4-level grid, 720 runs, seed 20261206.

Setup: 1,000 people on five wells with no heads, `free`, over 2010-2019 on the Rappahannock study's Culpeper station
(sta070). The same residential priors as the supply system's screen, plus:

- nitrogen 4.1-5.6 kg a person a year (`residential.N_RANGE`: EPA 1992 to Wisconsin's single-family figure);
- the softener share 0.2-0.8 [A];
- the drainfield's nitrogen removal 0.1-0.4 [A, around the panel's 0.2].

The three priors with the largest mu* for each output (the output's mean over all runs in brackets):

| Output | First | Second | Third |
|---|---|---|---|
| Withdrawal, gpcd (68) | indoor 33 | irrigated area 22 | application ratio 17 |
| Jul-Aug over Jan-Feb (1.73) | irrigated area 1.10 | application ratio 0.87 | indoor 0.50 |
| Maximum day over the ten years' mean (2.56) | irrigated area 2.16 | application ratio 1.59 | indoor 0.74 |
| Consumed share (0.038) | pool share 0.024 | irrigated area 0.012 | application ratio 0.009 |
| Ground (septic) share (0.78) | irrigated area 0.23 | application ratio 0.17 | indoor 0.09 |
| Septic return's nitrate, mg/L as N (54) | indoor 34 | drainfield removal 22 | nitrogen a person 18 |
| Septic return's chloride, mg/L (242) | softener share 281 | indoor 155 | persons a household 70 |

Reading:

- **The water** is indoor use, then the lawn's two priors (irrigated area and application ratio), as in towns. The
  lawn's priors carry the season and the peak, which is what the wells feel in a dry summer.
- **The septic water's quality** is about dilution as much as load. Indoor use, which dilutes the people's loads,
  moves nitrate more than either nitrogen prior does.
- **Chloride is the softener share**, which has no source [A]. A study near a chloride problem should find one: a
  county or state survey of softener use, or the well water's hardness as a proxy.
- The mean septic return's 54 mg/L nitrate as N is arithmetic: 4 kg N a person a year in 57 gallons a day (indoor
  less the 3% consumed) is 51 mg/L at the defaults. It is the water leaving the drainfield, before any dilution in the
  aquifer.

## 5. For a study

- People outside public water service by year, from Census blocks outside service areas, in each HUC-12.
- Wells from the state's records where they exist (pump elevation, or land surface and pump depth), and placed for the
  homes without a record [A], weighted by the homes each serves.
- Heads from the groundwater model each day (B7) and, where transport runs, each well's water.
- Calibrate the irrigated area and application ratio with the towns'. The septic loads go with the nitrate and
  chloride priors.

## 6. Left open

- No study yet sets heads on the wells, so the short and dry counts have only the unit and conformance tests behind
  them; the Rappahannock's calibration is where they get their first check.
- Temperature (B15).
- Placing wells without a record is the study's builder's job, not the component's.
