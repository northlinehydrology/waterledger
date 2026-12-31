# Methods log

A dated record of method decisions: what was decided, why, what else was considered, and what is still open. It is the
long form. The short forms are the two-page briefs (`docs/methods/<st>.pdf`) and the methods pages on waterledger.org
(`/methods/`, `/methods/<st>/`, Michigan's `/mi/methods.html`), and they are kept in step with this log.

Layer-by-layer notes for the national tier (places, water supply, wastewater, receiving waters, climate, energy) are in
[national-tier-notes.md](national-tier-notes.md); county water use sources are in [water-use-sources.md](water-use-sources.md).
This log covers decisions that cut across layers, and points there for detail.

## Dec 29, 2026: natural evaporation only for reservoirs built for cooling, and never as marginal (built, not released)

**What it is.** Andrew, Dec 29, on the Dec 28 build: count a reservoir's natural evaporation only where the reservoir was built to cool
the plant, and keep it out of the marginal grid water. A city or water district's supply lake, a Corps lake, a hydro lake or a natural
lake would evaporate without the plant. A reservoir's natural evaporation doesn't change with the plant's output either, so it isn't
marginal.

**Predicted before building.** The 8 plants on lakes not built for cooling are all old gas steam units in Texas and Louisiana, so
ERCOT's gas factor falls back toward 3.38.1's and its coal and nuclear factors don't move. Texas's state consumption falls a little
from the first build. ERCOT's marginal falls the most, because natural evaporation is about half of its pond plants' water. Built:
as predicted.

**How.**
- **Purpose.** `docs/methods/power_water/pond_reservoirs.csv` has one row per pond plant's water body (74): who built it and for what,
  a source (TWDB reservoir pages, NRC licensing records, EIA-860 6_2 Cooling, TPWD surveys, owner records), and `built_for_cooling`,
  with [A] on the judgement calls.
  - Counted [A]: lakes the plant's owner built for its cooling beside hydro or pumped storage (Lake Norman, Lake Keowee, Monticello).
    A water district lake whose only water right is industrial and whose user is the plant also counts (Lake Striker).
  - Not counted:
    - Lake Ray Hubbard (Dallas), Lake Arlington, Lake Graham and Lake Palo Pinto [A] (city and water district supply lakes);
    - Lavon Lake (Corps) and Lake LBJ (LCRA hydro);
    - Lake Cherokee [A] (a water company's supply lake that sells Knox Lee its cooling water);
    - Caddo Lake (natural).
- **Lewis Creek.** EIA-860 names Lake Conroe as its source. The 1,000 acres it reports are Entergy's own Lewis Creek Reservoir (TWDB,
  1,010 acres), filled from Lake Conroe, so it counts.
- **Big Stone and Gerald Gentleman.** The areas they report are their own ponds, filled from Big Stone Lake and the Sutherland canal
  [A].
- **Mountain Creek Lake.** EIA-860 gives no area for it, and it was run as a 155-acre pond, the counted area. It now takes TWDB's 2,710
  acres and 22,840 acre-feet, and the counted area stays 155. Eight more reservoirs have no EIA-860 area and still take the counted area
  (Sangchris, Lake Norman, Belews, Thomas Hill, Lake Keowee, Lake Palo Pinto, Lake LBJ, Lake Anna). That is open.
- **Split.**
  - Each pond plant's adjusted consumption is forced plus natural (`adjusted_forced_mg`, `adjusted_natural_mg`).
  - A report kept as reported (unclear, close) is forced up to the model's forced evaporation and natural for the rest, up to the
    counted natural evaporation [A].
  - The natural part runs through `states.py` (`cons_natural_adj`, and `wd_natural_adj`, the part of the withdrawal floor it lifts:
    722 million gallons in all), the state table (`consumed_forced_l_per_kwh` and `consumed_natural_l_per_kwh`, by the natural share of
    E1), the balancing-authority table (forced and natural consumed and withdrawn, gal/MWh) and the fuel table. Forced plus natural
    equals the total everywhere, and tests hold it.
- **Marginal.** `grid930.intensity` returns the hours on the forced factors too. `grid.fit` fits the marginal slope on them where they
  are given, and checks it against the forced factors' range. The average stays the total, so the table still gives back the fit hours'
  water. `national.era5.grid_factors` passes them.

**Result.**
- Plants: 70 keep natural evaporation and 8 lose it: Lake Hubbard 881 to 346 gal/MWh, Handley 1,019 to 461, Graham 1,132 to 524, Knox
  Lee 823 to 344, Lieberman 786 to 314, Ray Olinger 856 to 319, Thomas C Ferguson 702 to 144 and R W Miller 1,143 to 549. Mountain
  Creek goes from 1,032 to 1,008.
- Pond plants' consumption is 293,798 million gallons (213,050 in 3.38.1, 298,349 in the first build), and natural evaporation is
  146,452 of it. All U.S. plants: 1,045,434 (964,686, 1,049,984). Texas pond plants: 85,956, of which natural is 45,292.
- ERCOT, generation-weighted for 2024, average (forced): coal 696 (378), gas 196 (165), nuclear 778 (358). In 3.38.1 they were 485, 176
  and 672, and in the first build 696, 213 and 778.
- Comanche Peak 612 (326 forced plus 286 natural), STP 951 (392 plus 559), Martin Lake 835 (359 plus 476), W A Parish 611 (291 plus
  320). These plants are unchanged from the first build.
- State consumption on 3.38.1: TX +21% (+25% in the first build) and LA +6% (+6%). KS +50%, NC +39%, FL +23%, SC +21%, WI -12% and SD
  are unchanged from the first build.
- At 300 MW of flat load on all EIA-930 hours, a proxy for a campus and not a site's p50 (ERCOT, gal/MWh):

  | | Average | Marginal |
  |---|---|---|
  | 3.38.1 | 221 | 209 |
  | First build | 281 | 270 |
  | Now | 274 | 182 |

  MISO goes from 298 and 278 to 301 and 251.

**Open (Andrew).** The eight reservoirs still without an area, the joint-purpose calls (Lake Norman, Lake Keowee, Monticello, Lake
Striker, Lake Cherokee), and the Dec 28 items still open (the counted-area rule, the five unclear plants, the shadow pond's wind function).

## Dec 28, 2026: cooling-reservoir plants on one basis, forced plus natural evaporation (built, not released)

**What it is.** Power plants that cool on a pond or reservoir report their 2024 consumption to EIA on two bases. Some report only the
evaporation their heat adds (Comanche Peak, 326 gal/MWh), others the reservoir's whole evaporation (South Texas Project, 1,031). The
state and balancing-authority tables (`docs/methods/power_water/states.py`, `ba_fuels.py`) kept each report, and the heat check skips
ponds, so a state's pond water mixed the two. Design 0024 (Andrew, Nov 26) counts a pond's consumption as all of its evaporation, natural
included. `docs/methods/power_water/pond_basis.py` now puts every pond-class plant in every state on that basis. Its per-plant table is
`pond_basis_2024.csv`, which `states.py` reads.

**Predicted before building.** Forced-only reporters on reservoirs built for them (Comanche Peak, the Texas coal reservoirs) rise by
their reservoir's natural evaporation, and total reporters don't move. So ERCOT's coal and nuclear consumption factors rise, its gas
factor rises a little (old gas steam units on ponds are a small share of its gas generation), withdrawal doesn't move, and Texas's state
consumption rises. Built: coal and nuclear rose as predicted, and gas rose more than "a little" (+22%).

**How.**
- **Reservoir.** Plants are grouped by the water body they cool on: EIA-860's cooling water source, normalized, within a state, with
  the water-body review's corrections (Thomas C Ferguson is on Lake LBJ). Area and volume come from EIA-860 2024 (6_2, Cooling), the
  largest a reservoir's plants report, since the same reservoir is listed once per cooling system [A]. 67 of the 78 plants report an
  area. The rest take the counted area below, at the median depth of the ponds that report both (4.2 m) [A].
- **Heat.** Condenser heat per MWh net, from thermal.physics' stack and auxiliary shares at the plant's own 2024 heat rate (within
  0.7-2.5 times the fleet's) or the fleet's. Monthly cooled generation is spread evenly over the month's hours [A]. All of it goes to
  the reservoir, also at the four plants that report a tower beside the pond [A].
- **Weather.** ERA5 2024, hourly, at the plant's cell (`waterledger_data.era5.cell`), from Open-Meteo's open copy: temperature, dew
  point, shortwave, 10 m wind, precipitation, sea-level pressure (stored in Pa) taken to the cell's elevation, and cloud cover. No hour is
  missing. The copy has no longwave down, so it is the air's: Brutsaert's (1975) clear-sky emissivity, raised with cloud as Crawford
  and Duchon (1999) do [A].
- **Pond.** `waterledger_models.ponds.physics.step`, hourly, 2024 run twice with the second pass kept [A]. Its shadow pond (no plant
  heat) gives the natural evaporation, and forced is the difference. Median forced evaporation is 423 gal/MWh for nuclear, 389 for coal,
  411 for gas steam and 180 for combined cycles. Natural evaporation runs 42-69 inches a year (median 54).
- **Counted area.** The pond's natural evaporation is counted over the area its plants' heat needs: 2.84 acres per MW of their average
  2024 load, up to the reservoir's area. 2.84 is the upper quartile of acres per nameplate MW over the 22 reservoirs whose plants ran at a
  capacity factor of at least 0.5, the design case [A]. A pond built for a baseload plant is counted whole, as 0024 has it. A city
  reservoir, a Corps lake, a hydro lake or a natural lake that a plant also cools on is counted only up to that area. So is a pond
  around a steam plant that rarely runs: Lake Hubbard on Lake Ray Hubbard (22,745 acres, capacity factor 0.21), Lieberman on Caddo Lake
  (26,800 acres).
- **Basis.** A plant's report R is placed between the model's forced F and total F + N (N is the natural evaporation of the whole
  reservoir, the plant's share by heat) on a log scale, x = ln(R/F) / ln((F+N)/F):
  - forced-only (x ≤ 0.35) adds the counted natural evaporation;
  - total (x ≥ 0.65) swaps the whole area's natural evaporation for the counted area's;
  - unclear (between) and close ((F+N)/F < 1.25) are kept as reported;
  - filled covers a plant that reported none, or more than 1.5 (F + N), and takes the balance, F plus the counted natural evaporation, in
    place of Macknick et al.'s pond medians (as design 0026 has the balance win for towers);
  - idle (no cooled generation) is kept.

  The tolerances are [A]. A pond plant's withdrawal is at least its consumption, the consumption uncut by it, because rain and inflow
  replace a reservoir's evaporation [A].

**Result (78 plants, 447 TWh).**
- Bases: 28 forced-only, 12 total, 30 filled, 5 unclear (Sanford, Marion, Lee, Wilkes, Fayette Power Project), 3 close (Braidwood,
  LaSalle, Gerald Gentleman).
- Pond plants' consumption rises from 213,050 to 298,349 million gallons (+40%), and all U.S. plants' from 964,686 to 1,049,984 (+8.8%).
  Texas's pond plants rise from 63,295 to 90,420.
- ERCOT, generation-weighted for 2024: coal 485 to 696 gal/MWh (+43%), gas 176 to 214 (+22%), nuclear 672 to 778 (+16%).
- Comanche Peak goes from 326 to 612, STP from 1,031 to 951 (its whole 7,000 acres isn't counted), Martin Lake from 359 to 835, W A
  Parish from 291 to 611.
- State consumption moves more than 3% in 16 states. The largest are KS +50%, NC +39%, TX +25%, FL +23%, SC +21% and WI -12%
  (Columbia reports 1,077 gal/MWh, more than 1.5 times its forced plus natural 488, and takes the balance). SD's tiny factor rises
  from 0.017 to 0.19 L/kWh because Big Stone's consumption is no longer cut to its reported withdrawal.
- Withdrawal doesn't move outside SD and OK.

**Considered.**
- *Counting natural evaporation by nameplate* (2.35 acres per MW, the upper quartile of all reservoirs): pond plants +64%, and Texas gas
  steam from 10,446 to 33,822 million gallons, because idle steam units on city lakes carry whole lakes. Rejected for the average-load
  rule.
- *Forced evaporation only* (USGS's measure, Diehl and Harris 2014): consistent and smaller, but against decision 1 of 0024.
- *Macknick et al.'s pond medians as the fill*: kept as the reference check only.

**Checks.**
- TWDB's gross lake evaporation for 2024 (quadrangle monthly data, waterdatafortexas.org) at the 24 Texas reservoirs: the shadow pond is
  a median 1.19 times TWDB's (0.97-1.38). Brady, Graves and Geyer's wind function was fit on heated ponds, so it likely runs high on an
  unheated surface. The number is reported, not fitted to.
- Forced evaporation against USGS's pond estimates (Diehl and Harris 2014) is still to do.

**Open (Andrew).**
- Whether a reservoir's natural evaporation belongs in the marginal grid factor. It doesn't scale with MWh, but `ba_fuel_water` carries
  one consumption factor per fuel, so the hourly fit treats it as marginal. (Settled Dec 29: it doesn't, and natural evaporation counts
  only for reservoirs built for cooling.)
- The counted-area rule and its 2.84 acres per MW.
- The five unclear plants, kept as reported.
- Whether the shadow pond should take a lake wind function for natural evaporation.

## Dec 7, 2026: the hours are on the sun's clock (a correction to Nov 1's "local standard time")

**What it is.** Since Nov 1 every hourly record (ERA5 cells, ISD stations, Open-Meteo points) is fetched in UTC and its hours labelled
`round(lon / 15)` hours from UTC, and trimmed to whole days. The Nov 1 entry, the code and the design notes called that "local standard
time", "the rule the station records already use". It is not: NOAA's Local Climatological Data keep the legal zone's standard time
(Eastern for Grand Rapids, UTC-5), and `round(lon / 15)` is NASA POWER's "local solar time", the 15-degree band centred on the longitude:
the mean sun to the nearest hour (within 30 minutes, plus the equation of time's quarter hour). The text now says local solar time.

**Decided** (Andrew, Dec 7). Time matters only to get the physical world right: the weather, the sun, the atmosphere. Daylight time and
legal zones don't enter. So the rule stays: the hours are real instants (the sun's position, ERA5's hour-mean radiation and the grid's
EIA-930 hours are all worked on UTC), and the label only sets where hours are added up into days, near solar midnight. No number changes.

**How much the day's cut matters.** West Michigan, 400 draws, the same weather at UTC-6 and UTC-5: average days, months and years
identical; daily peaks under 1% (assist's record day -0.6%, hybrid's 1-in-10 day -0.4%, dry +0.3%, towers 0.04%). Midnight falls at
night, when cooling water is low however the day is cut.

**Coupled runs** (Basin Ledger 0.34, "The run's clock"). There a day is the calibration observations' day: USGS daily values are kept
on the gage's local standard time, so a Michigan run's days are UTC-5. The components say since when they count: `get_time_units()` is
"s since <date>T00:00:00" for one with a start_date, "s since <first hour><offset>" for the cooling component on its own forcing file
(its clock from the file: UTC, or local solar time), and "s since <start>+00:00" for the grid component, so a framework can hold each
to its own clock. A saved Open-Meteo file now records its offset (`utc_offset_seconds`), and one saved before reads it from its label.

## Dec 4, 2026: tier 1's power plant water on the thermal plant's balance, with Macknick et al. as a reference check (model 1.18; built, not released)

**Decided** (Andrew, Dec 3-4). The mass and energy balance wins over published power plant water factors. Tier 1's grid component (design
0008) and the states' power options take the thermal plant's balance (design 0026, `waterledger_models.thermal`) everywhere it has the
row: Andrew's choice (a) of decision 6. Macknick et al. (2012) stay as a reference check, never a source and never fitted to.

**What changed** (`docs/methods/power_water/states.py`, `reconcile.py`, `combine.py`, `fuels.py`; `thermal.physics.heat_limit`):
- **A heat flag.** A coal, gas steam, nuclear or combined cycle plant on towers or once-through is flagged `cons>heat` when it reports more
  consumption than all of its condenser heat could evaporate (a latent share of 1 at ISO air) at its own 2024 operating heat rate
  (EIA-923; the fleet's where it is combined heat and power, has none, or is outside 0.7-2.5 times the fleet's [A]). 57 plants in 2024:
  154 billion gallons reported against about 67 billion physically possible. Among them are once-through nuclear and coal plants whose
  reports run 3-4% of withdrawal, a meter difference rather than evaporation (Sequoyah, Prairie Island), and a combined cycle reporting
  1,442 gal/MWh. The same flag
  runs on the 2022 and 2023 plant years the update uses. Ponds aren't checked: their consumption counts natural evaporation (Nov 26). The
  limit has headroom: the hottest, driest U.S. annual climate (about Phoenix's) gives a tower share of 0.88.
- **What fills.** Flagged and missing reports, the non-reporters and each state's coal and nuclear options take the balance's design-point
  values (ISO air, 15 C water, 10 mph, full load) on the fleet's 2024 operating heat rates for towers, once-through and dry cooling. Coal
  tower 556 consumed / 690 withdrawn gal/MWh (Macknick's median was 687 / 1,005), nuclear tower 567 / 722 (672 / 1,101), coal
  once-through 411 / 38,454 (250 / 36,350), nuclear once-through 399 / 44,489 (269 / 44,350), gas combined cycle tower 213 / 271
  (205 / 255), gas steam tower 493 / 628 (826 / 1,203). Ponds, biomass and solar thermal keep Macknick's medians: the balance has no row for
  biomass or solar thermal, and a pond's full value counts its natural evaporation, which needs each pond's own area. New gas plants stay on
  Macknick's NGCC tower row: a new plant's heat rate isn't the fleet's, and the row is inside the balance.
- **Ranges.** The coal and nuclear options keep Macknick's minimum and maximum, widened to take in the balance's value where it is outside
  them [A]. The state mixes' ranges are worked out as before.

**What it does to the numbers.** National plant consumption falls 4.1%; withdrawal moves under 1% almost everywhere. Once-through plants that
reported zero consumption (Cook, Point Beach, Ginna, FitzPatrick, Millstone, Seabrook, St. Lucie and others) were filled at Macknick's
250-269 and are now filled at the balance's downstream forced evaporation (USGS SIR 2013-5188, at 15 C and 10 mph [A]), so once-through
options rise 48-64%. Heat-flagged plants fall. Tower options fall 16-19% consumed and 29-34% withdrawn; the withdrawal part rests on the
balance's assumed 4.5 cycles of concentration [A], since tower withdrawal isn't energy-limited. The hourly grid table's main balancing
authority averages move: TVA −21%, FPL −7%, SOCO −9%, MISO −4%, ERCO −5%, PJM +2%, NYIS +20%, ISNE +30%.

Every state, before (model 1.17's tables) and after, gal/MWh as the power options round them: the state's mix consumed and withdrawn, its
coal and nuclear plants (consumed / withdrawn), and its main balancing authority's 2024 average from the hourly grid table. Snapshot states
first (*). `docs/methods/power_water/balance_before_after.csv` has the ranges too.

| State | Mix consumed | Mix withdrawn | Coal plants (c / w) | Nuclear plants (c / w) | Main BA hourly table (c / w) |
|---|---|---|---|---|---|
| AZ * | 391 → 366 (-6%) | 420 → 414 (-1%) | 687 → 556 (-19%) / 1005 → 690 (-31%) | 672 → 567 (-16%) / 1101 → 722 (-34%) | SRP: 477 → 464 (-3%) / 490 |
| GA * | 402 → 340 (-15%) | 1229 → 1226 (-0%) | 686 → 556 (-19%) / 1069 → 758 (-29%) | 672 → 567 (-16%) / 1101 → 722 (-34%) | SOCO: 316 → 289 (-9%) / 3768 |
| IL * | 371 → 380 (+2%) | 7687 → 7685 (-0%) | 612 → 550 (-10%) / 6972 → 6824 (-2%) | 516 → 536 (+4%) / 17444 → 17412 (-0%) | PJM: 261 → 265 (+2%) / 8972 |
| IN * | 316 → 271 (-14%) | 14134 → 14126 (-0%) | 434 → 485 (+12%) / 21352 → 22267 (+4%) |  /  | MISO: 281 → 270 (-4%) / 10959 |
| MI * | 268 → 295 (+10%) | 15476 → 15474 (-0%) | 250 → 411 (+64%) / 36350 → 38454 (+6%) | 396 → 452 (+14%) / 30764 → 30740 (-0%) | MISO: 281 → 270 (-4%) / 10959 |
| MN * | 282 → 193 (-32%) | 8254 → 8250 (-0%) | 666 → 549 (-18%) / 2718 → 2521 (-7%) | 269 → 399 (+48%) / 44350 → 44489 (+0%) | MISO: 281 → 270 (-4%) / 10959 |
| NY * | 127 → 147 (+16%) | 10151 → 10149 (-0%) |  /  | 269 → 399 (+48%) / 44350 → 44489 (+0%) | NYIS: 102 → 122 (+20%) / 9740 |
| OH * | 280 → 248 (-11%) | 6261 → 6257 (-0%) | 395 → 459 (+16%) / 24626 → 25928 (+5%) | 672 → 567 (-16%) / 1101 → 722 (-34%) | PJM: 261 → 265 (+2%) / 8972 |
| PA * | 302 → 290 (-4%) | 4659 → 4655 (-0%) | 687 → 556 (-19%) / 1005 → 690 (-31%) | 555 → 519 (-6%) / 13627 → 13398 (-2%) | PJM: 261 → 265 (+2%) / 8972 |
| TX * | 206 → 194 (-6%) | 3446 → 3444 (-0%) | 578 → 548 (-5%) / 9624 → 9551 (-1%) | 610 / 7050 | ERCO: 207 → 196 (-5%) / 3076 |
| VA * | 218 → 230 (+6%) | 8148 → 8145 (-0%) | 316 → 291 (-8%) / 465 → 356 (-23%) | 458 → 516 (+13%) / 23701 → 23763 (+0%) | PJM: 261 → 265 (+2%) / 8972 |
| WI * | 255 → 304 (+19%) | 18069 → 18066 (-0%) | 395 → 467 (+18%) / 24573 → 25772 (+5%) | 269 → 399 (+48%) / 44350 → 44489 (+0%) | MISO: 281 → 270 (-4%) / 10959 |
| AL | 223 → 214 (-4%) | 12386 → 12384 (-0%) | 616 → 533 (-13%) / 6739 → 6816 (+1%) | 406 → 456 (+12%) / 29686 → 29650 (-0%) | SOCO: 316 → 289 (-9%) / 3768 |
| AR | 277 | 7129 | 666 → 554 (-17%) / 2692 → 2425 (-10%) | 269 → 399 (+48%) / 44350 → 44489 (+0%) | MISO: 281 → 270 (-4%) / 10959 |
| CA | 91 → 100 (+10%) | 5361 |  /  | 269 → 399 (+48%) / 44350 → 44489 (+0%) | CISO: 66 → 79 (+20%) / 5351 |
| CO | 190 → 189 (-1%) | 436 → 434 (-0%) | 677 → 555 (-18%) / 1791 → 1498 (-16%) |  /  | PSCO: 152 / 487 |
| CT | 148 → 200 (+35%) | 16840 |  /  | 269 → 399 (+48%) / 44350 → 44489 (+0%) | ISNE: 114 → 148 (+30%) / 9556 |
| DC | 276 → 279 (+1%) | 9015 → 9011 (-0%) |  /  |  /  | PJM: 261 → 265 (+2%) / 8972 |
| DE | 222 → 226 (+2%) | 17117 → 17115 (-0%) | 687 → 556 (-19%) / 1005 → 690 (-31%) |  /  | PJM: 261 → 265 (+2%) / 8972 |
| FL | 267 → 213 (-20%) | 12306 → 12305 (-0%) | 687 → 556 (-19%) / 1005 → 690 (-31%) | 472 → 524 (+11%) / 22205 → 22261 (+0%) | FPL: 200 → 185 (-7%) / 12412 |
| HI | 194 → 228 (+18%) | 36951 → 36936 (-0%) |  /  |  /  | HECO: 0 / 0 |
| IA | 81 → 84 (+4%) | 5676 → 5673 (-0%) | 434 → 472 (+9%) / 21429 → 22512 (+5%) |  /  | MISO: 281 → 270 (-4%) / 10959 |
| ID | 34 → 32 (-6%) | 229 → 227 (-1%) |  /  |  /  | IPCO: 24 / 24 |
| KS | 230 → 212 (-8%) | 5292 → 5290 (-0%) | 632 → 552 (-13%) / 5314 → 5120 (-4%) | 610 / 7050 | SWPP: 200 → 190 (-5%) / 5389 |
| KY | 291 → 290 (-0%) | 2177 | 559 → 514 (-8%) / 11360 → 11754 (+3%) |  /  | LGEE: 368 / 2916 |
| LA | 264 → 263 (-0%) | 10907 → 10898 (-0%) | 498 → 510 (+2%) / 16211 → 16731 (+3%) | 502 → 497 (-1%) / 19291 → 19130 (-1%) | MISO: 281 → 270 (-4%) / 10959 |
| MA | 125 → 145 (+16%) | 5982 → 5981 (-0%) |  /  |  /  | ISNE: 114 → 148 (+30%) / 9556 |
| MD | 236 → 268 (+14%) | 24326 → 24324 (-0%) | 687 → 556 (-19%) / 1018 → 704 (-31%) | 269 → 399 (+48%) / 44350 → 44489 (+0%) | PJM: 261 → 265 (+2%) / 8972 |
| ME | 170 → 168 (-1%) | 371 → 368 (-1%) |  /  |  /  | ISNE: 114 → 148 (+30%) / 9556 |
| MO | 287 → 324 (+13%) | 19034 → 19032 (-0%) | 332 → 444 (+34%) / 29686 → 31271 (+5%) | 672 → 567 (-16%) / 1101 → 722 (-34%) | MISO: 281 → 270 (-4%) / 10959 |
| MS | 300 → 217 (-28%) | 2303 → 2301 (-0%) | 687 → 556 (-19%) / 1005 → 690 (-31%) | 672 → 567 (-16%) / 1101 → 722 (-34%) | TVA: 205 → 162 (-21%) / 18096 |
| MT | 210 → 197 (-6%) | 224 → 212 (-5%) | 687 → 556 (-19%) / 1005 → 690 (-31%) |  /  | NWMT: 306 → 293 (-4%) / 306 |
| NC | 289 → 296 (+2%) | 8738 → 8737 (-0%) | 580 → 547 (-6%) / 9438 → 9375 (-1%) | 498 → 526 (+6%) / 19440 → 19423 (-0%) | DUK: 391 / 6218 |
| ND | 268 → 279 (+4%) | 3757 → 3755 (-0%) | 602 → 535 (-11%) / 7842 → 7910 (+1%) |  /  | MISO: 281 → 270 (-4%) / 10959 |
| NE | 176 → 202 (+15%) | 17362 → 17359 (-0%) | 427 → 484 (+13%) / 21928 → 22864 (+4%) | 269 → 399 (+48%) / 44350 → 44489 (+0%) | SWPP: 200 → 190 (-5%) / 5389 |
| NH | 228 → 302 (+32%) | 12880 | 250 → 411 (+64%) / 36350 → 38454 (+6%) | 269 → 399 (+48%) / 44350 → 44489 (+0%) | ISNE: 114 → 148 (+30%) / 9556 |
| NJ | 242 → 273 (+13%) | 14261 → 14259 (-0%) |  /  | 400 → 454 (+14%) / 30339 → 30310 (-0%) | PJM: 261 → 265 (+2%) / 8972 |
| NM | 221 → 203 (-8%) | 235 | 545 / 12225 |  /  | PNM: 57 / 61 |
| NV | 29 | 176 → 177 (+1%) | 687 → 556 (-19%) / 1005 → 690 (-31%) |  /  | NEVP: 24 / 174 |
| OK | 189 → 165 (-13%) | 781 → 780 (-0%) | 654 → 554 (-15%) / 3570 → 3327 (-7%) |  /  | SWPP: 200 → 190 (-5%) / 5389 |
| OR | 77 | 97 → 96 (-1%) |  /  |  /  | BPAT: 118 → 105 (-11%) / 153 |
| RI | 132 → 140 (+6%) | 6116 → 6119 (+0%) |  /  |  /  | ISNE: 114 → 148 (+30%) / 9556 |
| SC | 472 → 469 (-1%) | 5130 | 599 → 535 (-11%) / 8050 → 8118 (+1%) | 631 → 595 (-6%) / 5007 → 4877 (-3%) | DUK: 391 / 6218 |
| SD | 5 → 4 (-20%) | 6 → 5 (-17%) | 545 / 12225 |  /  | SWPP: 200 → 190 (-5%) / 5389 |
| TN | 260 → 222 (-15%) | 24044 → 24043 (-0%) | 250 → 411 (+64%) / 36350 → 38454 (+6%) | 504 → 497 (-1%) / 19144 → 18981 (-1%) | TVA: 205 → 162 (-21%) / 18096 |
| UT | 307 → 306 (-0%) | 383 → 380 (-1%) | 687 → 556 (-19%) / 1005 → 690 (-31%) |  /  | PACE: 281 / 1218 |
| VT | 148 → 181 (+22%) | 9636 |  /  |  /  | ISNE: 114 → 148 (+30%) / 9556 |
| WA | 127 → 113 (-11%) | 169 → 168 (-1%) | 687 → 556 (-19%) / 1005 → 690 (-31%) | 672 → 567 (-16%) / 1101 → 722 (-34%) | BPAT: 118 → 105 (-11%) / 153 |
| WV | 338 | 1427 → 1422 (-0%) | 673 → 555 (-18%) / 2098 → 1813 (-14%) |  /  | PJM: 261 → 265 (+2%) / 8972 |
| WY | 323 → 312 (-3%) | 1652 → 1634 (-1%) | 487 → 437 (-10%) / 5918 → 6030 (+2%) |  /  | PACE: 281 / 1218 |

**The reference check** (`docs/methods/heat_ledger/reference_check.py`; design 0026 has the table). The balance at its design point beside
Macknick et al.'s minimum, median and maximum for the same row (Tables 2 and 3 as printed), like for like: a once-through plant's
plant-only part leaves out the downstream evaporation its return's heat drives (USGS counts it, Macknick's plant reports mostly don't),
and a pond's balance value is its forced evaporation only. 22 of 48 values are outside the range, each with a stated reason; a test fails
if one has none, and another holds that Macknick's table feeds no number.
- Once-through consumption is below like for like (the plant's own water is 0, or coal's 66.7 gal/MWh of scrubber and boiler water); the
  full values tier 1 uses are above Macknick's maximum except nuclear's (399 of 400).
- Gas and oil steam towers are below (493 and 547 against 662-1,170): at the fleet's 2024 heat rate all of the condenser heat evaporates
  665, about Macknick's minimum. Macknick's four sources are older units.
- The nuclear tower is 2% below (567 against 581): ISO air is cooler and wetter than the weather the fleet's towers run in.
- Tower withdrawal is below for gas, oil and nuclear: 4.5 cycles [A] against the 2.6-3.2 Macknick's medians imply.
- Oil combined cycles are above (317 against 300 at most): they burn 8,638 Btu/kWh against gas's 7,168, and Macknick has only gas.
- Pond consumption is below for nuclear and combined cycles (natural evaporation); NGCC pond withdrawal is below (Macknick's one source
  reports circulation).
- Coal on dry cooling is above (its scrubber and boiler water; Macknick has no coal dry row).
Of 132 state options (coal and nuclear × consumed and withdrawn), 39 are outside the same mix of Macknick's rows, all through those rows:
28 nuclear options' consumption, 7 nuclear options' withdrawal, 4 coal options' consumption (Michigan, Missouri, New Hampshire, Tennessee).

**Considered.** (b): Macknick's medians except where a median is beyond the heat (gas steam towers). National −8.6%, and the coal and nuclear
options unchanged; not built. Capping the 49-50 balancing authority × month factors still above the ISO limit: they are outage months
(water reported against little generation), hot dry summers where a share above 1 is physical (Palo Verde, Columbia) and ponds, so they
aren't capped.

**Open.** A pond's full value from the balance (natural evaporation from EIA-860's pond areas and each pond's weather), which would retire
Macknick's pond medians. Martin (FL) reports a 6,600-acre cooling pond beside its tower: it is heat-flagged and filled as a tower, and
listed for a water body review (`cooling_water_bodies.csv`, class `review`, not applied). In Basin Ledger's coupled runs, once-through
downstream evaporation is booked once, at the plant or in the reach heat balance (with P4); the calculator books it at the plant.

**Model 1.18.** The cell runs carry each balancing authority's grid water from the hourly table, so they are rerun as model 1.18; the
states' snapshots read the state tables and are rebuilt with them at release.

**Short form** (methods pages): Power plant water now rests on an energy balance. Where a plant's report is missing or more than its fuel's
heat could evaporate, and for each state's coal and nuclear plants, the factor is a plant energy balance on the fleet's 2024 heat rates
(EIA-923) instead of Macknick et al.'s published medians; cooling reservoirs keep Macknick's, which count the reservoir's natural
evaporation. Macknick et al. remain a check: every value outside their published range has a stated reason. Across the country plant
consumption falls about 4%; states move from −32% (Minnesota) to +19% (Wisconsin), and withdrawal barely moves.

## Nov 25, 2026 (later): which plant treats a place's sewage, from who serves whom (3.29.0, design 0023)

- **Decision.** A place's sewer plant comes from the survey's own record of how sewers connect, before any rule of distance or name.
  EPA's Clean Watersheds Needs Survey 2022 lists collection systems as facilities, with where each discharges. Every plant now says how
  it was chosen.
- **Why.** The guess by distance named plants that don't serve the place:
  - Ada Township: Lowell, not Grand Rapids.
  - Plymouth Township: Hamburg Township's plant, not GLWA.
  - North Muskegon: a university's own plant.
  - Loudoun County: Purcellville, not Loudoun Water's Broad Run.

  Andrew (Nov 25): a wrong plant "looks pretty stupid" on a report.
- **Rule.**
  - A place's collection systems are those named for it (its name followed by a sewer or plant word, within 15 km) and those inside it
    that are named for no other place. They are counted together, weighted by the people each serves, and followed to their plants.
  - Counties take their primary-county facilities.
  - A link beyond 80 km is taken as a record error [A].
  - Then the old rule, with the water system's seller's town (EPA SDWIS consecutive connections) beside its own.
  - A plant the survey reaches is in reach for the wastewater default whatever the distance.
- **Measured.** Survey evidence at 9,056 of 19,781 places in the twelve states. The first plant changes at 2,644, the sewer comes into
  reach at 793 and leaves at none (`docs/design/0023-changes.csv`). Spot checks:
  - Ada to Grand Rapids; Ypsilanti Township to YCUA; Plymouth Township to GLWA; Allen Park to Wyandotte (Downriver); Loudoun County to
    Broad Run (82% of its surveyed flow); Friendswood (Texas) to Blackhawk Regional.
  - Gaines Township: 81% to Wyoming through Cutlerville's system, 19% to Grand Rapids through its own, agreeing with Northline's site
    record.
- **Considered.**
  - **Names before locations.** Gaines's own small system would have sent it to Grand Rapids alone.
  - **Locations without the "named for another place" guard.** Williamstown Township took Meridian's system.
  - **No distance limit.** Two survey records sent places 228 and 424 km away.
- **Open.**
  - The water source keeps its 5% and 10 km lines: there is no survey of water service to match the sewer survey's.
  - A place whose survey systems all fail the 80 km check falls back to the old rule; the cover says so through its basis.

## Nov 25, 2026: Michigan on the base, with its own layers (3.28.0, design 0011)

- **Decision.** Michigan is built and answered like every other state: the national base, plus layers of its own that add to the base
  or replace it where they measure better. Its former builder and provider are kept, deprecated, through 3.x.
- **Why.** Michigan came first, and the national tier was built around it rather than under it. Two paths meant every method change
  was made twice and could drift (Andrew, Nov 9: "the base state plus more, not a separate process, and no better estimate lost").
- **What each of Michigan's sources became** (measured Nov 25 on Michigan's 2026-11-17 snapshot; scripts in the design note):
  - **Utilities: MPSC replaces HIFLD.** MPSC's top utility lists the place's county in EIA-861 at 1,540 of 1,540 places. HIFLD's
    agrees with MPSC at 837, and at 1,073 with the county screen.
  - **Impairments: EGLE's assessment units, each in its own HUC12, replace EPA's table.** EPA's table (ATTAINS layer 7) links a unit to
    every HUC12 its catchments touch, so a reach picks up its neighbours' streams and every shore HUC12 the whole Great Lake. The base
    matched Michigan on 74% of reaches.
  - **Road-salt regions: Michigan's regions replace NOAA's divisions.** The regions are closer at 274 places, the divisions at 137. The
    eastern Upper Peninsula (NOAA division 2, 68 places) is split off on Pellston's 93 days. Pellston misses the held-out stations there
    by 12.0 days; Sault Ste. Marie by 24.5; the old Upper Peninsula region (Hancock, 119 days) by 28.0.
  - **Golf: EGLE's reported median (43,500 gal/day) replaces the survey's (36,200).**
  - **County water use: EGLE's reported withdrawals replace USGS 2015**, as Ohio's, Texas's and Virginia's records do.
  - **Household wells (Wellogic) and trout streams (DNR) are added.**
  - **The base for everything else.** Water systems agree at the 5% line at 1,522 of 1,541 places; the rest sit within a point of 5%.
    The main watershed agrees at 1,523. Places, plants and distances move from map coordinates (about 200 m) to true positions.
- **Changed for every state:**
  - **The EIA-861 county screen.** EIA's own list has errors: Georgia Power omits Chatham County, and a city's utility lists its whole
    county. So the screen moves a utility out of first place only if its replacement isn't a city's utility outside its city and covers
    at least as much of the place. It changes the top utility at 174 places outside Michigan and the balancing authority at 43
    (Dallas-area cities from MISO to ERCOT; Henry County, Illinois, from PJM to MISO).
  - **NOAA's own division names.**
  - **Staff water from 400 draws (was 200).**
  - **A place's water systems are those on 5% of it or more.** A system on less is taken not to be there, as the defaults already
    assumed, so it is no longer listed, compared with or named as the supply.
- **Michigan's numbers.** 11,112 answers were compared before and after; 281 fields differ, each with a cause
  (`docs/design/0011-differences.md`). Cooling water is unchanged, apart from lake-source figures in the sixth significant figure and
  three places that move to a neighbouring ERA5 cell by their true position. Twelve places' default water source or wastewater flips
  at the 10 km or 5% line. MISO's withdrawal is the Siddik et al. table's 54.8 L/kWh, not the 57.1 that had been typed into Michigan's
  builder.
- **Considered.**
  - **Keeping Michigan's builder and adding layers to the national one.** That would have been two processes still.
  - **NOAA's divisions in place of Michigan's regions.** Closer on average in the Upper Peninsula, but not interchangeable place by
    place.
  - **A blind county screen.** It sends Savannah to Canoochee EMC.
- **Open (health queue).**
  - The base's ATTAINS placement leaks in every state.
  - Texas's delivery-only utilities rank last in ERCOT's open areas.
  - FirstEnergy Pennsylvania's retired EIA numbers have no customers.
  - Houghton runs about 36 salt days high in the western Upper Peninsula.
  - Which plant and water system serve a place is now design 0023 (proposed).

## Oct 30, 2026: Michigan builds on GitHub like the other states

`waterledger build-state MI` now downloads Michigan's sources and builds from an empty cache, so its snapshot no longer waits for
a site deploy. EGLE's water-use file, which EGLE will not serve to scripts, ships in the package (`states/mi/inputs/`) with facility names
removed. `waterledger build mi` stays for building from a cache.

Checked against the published files, from an empty cache on GitHub (run 41169694682): `waters` and `power` match apart from the build
date. `estimates` differs in 175 values, all by less than one part in a billion (floating point between macOS and Linux). `places` differs
in three: two water system shares by 0.01 (Bangor, Cedar Springs), and Rogers City's main watershed, Lone Lake-Ocqueoc instead of Lake
Huron. Its center lies in Lone Lake-Ocqueoc in the current boundaries, so the published value was out of date. No water or power estimate
changed. Where a place's center falls in two HUC8s (only Cheboygan), the lowest code is now taken, so the result does not depend on
the order the service returns.

## Oct 29, 2026: one method, many states (3.0.0)

- **Decision.** The method that produced Water Ledger Michigan (model 1.2) is applied to any U.S. state from national
  datasets (design 0002). Michigan keeps its state layers and its ERA5 weather; national-tier states use NOAA ISD
  station records by climate division.
- **Why.** Most of Michigan's inputs have national equivalents (Census places, EPA water systems, CWNS and ECHO plants,
  USGS WBD, EPA ATTAINS, NOAA Atlas 14, HIFLD and EIA-861). A state-by-state build would not scale.
- **Alternatives considered.** ERA5 for every state, as in Michigan: more uniform weather, but larger downloads per state
  and a dependence on a reanalysis service; deferred until the station-distance check (below) is done.
- **Consequence.** Hybrid and evaporative-assist estimates are sensitive to the weather source (station records gave
  4-50% higher values than ERA5 in southern Michigan, 2-5 times at Traverse City and Alpena; cooling towers within 1%),
  so Michigan's and other states' hybrid numbers are not strictly comparable. Every methods page says so.

## Oct 29-30, 2026: data releases and versions

- **Decision.** Each state's inputs are published as a dated, checksummed snapshot at data.waterledger.org (design 0003).
  Code (package semver), numbers (`MODEL_VERSION`) and data (snapshot date) are versioned separately. A manifest records
  the package versions that built a snapshot, its sources and its statewide checks.
- **Oct 30 rebuild.** The Oct 29 snapshots were built before the package version number was raised to 3.0.0, so their
  manifests recorded 2.0.0. All four states were rebuilt with the released 3.0.0 and published as 2026-10-30. Every data
  file has the same content as 2026-10-29 (checked file by file); one file per state (`receiving.json`) differs only in
  the order of its entries. The Oct 29 snapshots were left in place as the record of what 2.0.0 built.
- **Open.** Snapshot files should be written in a fixed order so a rebuild of the same inputs is byte-identical.

## Oct 30, 2026: how the methods are presented

- **Decision.** Each state's brief and methods page has two parts: the overall method, the same text in every state,
  then what is specific to the state (its weather stations, its place types, the agency whose water quality report is
  used, its own layers, and the layers not yet added). States are not described by comparison with Michigan.
- **Why.** A state's methods should stand on their own for readers in that state; the overall method is the reference
  each state departs from. The all-states page keeps one note on Michigan's weather, because that is where readers
  compare states.
- **Detail.** EPA ATTAINS organization codes are shown as agency names (21MICH: Michigan EGLE; 21OHIO: Ohio EPA;
  21VASWCB: Virginia DEQ; TCEQMAIN: TCEQ). Coverage near 100% is shown to one decimal (99.7%, not 100%).

## Oct 30, 2026: state electricity totals and homes (3.1.0)

- **Decision.** `waterledger_data.power.state_retail_mwh` gives all retail electricity sold in a state (EIA-861 Sales to
  Ultimate Customers, Parts A, B and D, as EIA totals a state; Part C, delivery only, is left out because that energy is
  counted by its seller). `residential` gives residential customers and average monthly use per home from the same file.
- **Use.** The pages compare a campus's electricity with the state's retail total and express it in homes at the state's
  average use. 2025 averages: Michigan 635 kWh a month, Ohio 874, Virginia 1,067, Texas 1,113.
- **Open.** Michigan's page uses 618.2 kWh (EIA Table 5A, 2024), not the EIA-861 2025 figure. Moving Michigan to the
  shared format should also move it to this function, which is a number change to record in the methods changelog.

## Oct 30, 2026: page data for national-tier states

The pages for Ohio, Virginia and Texas read the same five files as Michigan's (estimates, places, map, waters, power),
written from each state's snapshot by Northline's `engine/products/state_data.py` (website code stays out of the
packages). Decisions that affect what readers see:

- **Map projection.** Equirectangular, x scaled by the cosine of the state's mid-latitude, with each map scaled to the
  same width as Michigan's. The file records km per map unit (Ohio 1.09, Virginia 2.23, Texas 3.73; Michigan 1.852), so
  distances drawn from map units are right at any latitude. Checked: Columbus to Cleveland within 2% of the great-circle
  distance; page distances to sewer plants within 1.5 km of the package's.
- **Counties.** County outlines from the snapshot's Census boundaries, simplified (Douglas-Peucker), with slivers under
  0.5 square map units dropped. Virginia's independent cities are drawn as county equivalents. Census county boundaries
  include water, so Ohio's lake counties extend into Lake Erie.
- **Downstream.** The next HUC12 downstream is rebuilt from consecutive entries of the snapshot's downstream paths (no
  conflicts in Ohio, Virginia or Texas). Whether a HUC12 was assessed is not in the snapshot and is not shown.
- **Regions.** Climate divisions are named "Division N" with their station; NOAA's division names are not yet in the
  data.
- **Electricity choices.** The grid regions serving the state, by the names readers know (ERCOT, SPP, PJM, MISO, LG&E and
  KU, TVA), each at its 2022 consumption intensity (Siddik et al. 2024), plus generic gas and wind and solar factors
  (Macknick et al. 2012). There is no state fuel mix. The starting choice is the grid region of the utility serving most
  of the place.
- **Delivery-only utilities.** Texas transmission and distribution utilities (Oncor, TNMP) report no EIA retail sales;
  the page names them and says why there is no load comparison.
- **Stand-ins.** The runoff and water quality calculations use Michigan's post-construction standard and parameter
  sources for every state, labeled [A] as a stand-in. Michigan's own rules (Part 327, WWAT, Part 22 septic tiers, Rule 57,
  Rule 60, Rule 75, Part 5) are not cited for other states; their pages say state rules are not yet reviewed.
- **Size and site buttons.** Michigan's buttons use Michigan project examples; other states use round sizes, labeled
  [A].
- **Layers not yet available** are listed in the data (`state.layers`) and the pages say so in one line instead of
  showing an empty card: county water use (until the layer below), household wells, coldwater streams, lake-source
  cooling, state rules, golf.

## Oct 30, 2026: county water use

- **Decision.** A national floor for every state, USGS's revised 2015 county estimates (Sleckman, Ross and Cook 2026,
  doi:10.5066/P14Q6AVK), labeled as estimates; each state's own figures replace it where Water Ledger reads them: Ohio
  ODNR facility registration (reported withdrawals, 2024), Texas TWDB Water Use Survey (TWDB's "use", 2024), Virginia
  DEQ locality totals (reported withdrawals, excluding power, 2024). Michigan keeps EGLE.
- **Why.** A county comparison is one of the most useful numbers on the page and in a Water Review, and readers trust
  the figures their own state publishes; but those differ in basis, so every figure carries its source, year and basis.
- **Caveats recorded.** Withdrawals are counted where water is taken, not where it is used (Loudoun withdraws about 7-17
  Mgal/d but its homes receive about 27 from public supply), so pages should show both. Data centers are not a category
  in any state's reporting; they sit inside public supply or municipal use. "Use" differs: Ohio and Virginia report
  gross withdrawals; Texas reports intake minus sales and counts power plants as consumption only.
- Sources, structure and test values: [water-use-sources.md](water-use-sources.md).

## Oct 30, 2026: assumptions checked against primary sources for publication (model 1.3)

Every parameter behind the electricity figures, the power-plant water and the staff water was traced to a primary
source, read at the cited table or page, and either confirmed, re-cited or changed. Where no single source settles a
value, the range spans the published figures and central values come from weighted averages (weights stated). Model
1.3 lowers cooling-tower and hybrid water and electricity by about 13% at the median and staff water by about 9% at
300 MW (stored two-year test weather, 40 runs); closed-loop top-ups are unchanged.

**Utilization: average IT draw / IT capacity, 0.60-0.90 to 0.50-0.80.**
- The old range cited LBNL 2024, which does not give it. Three ratios are easy to confuse: (a) average over a site's
  own peak (load factor); (b) average over interconnection or nameplate capacity; (c) average IT draw over IT capacity,
  which is what the model needs, since announced MW are usually IT ("nominal") capacity.
- EPRI (2026), *Powering Intelligence 2026*, p. 14: measured hourly load shapes; average annual load 75% of nameplate
  for a large hyperscale facility and 57% across co-location facilities (b); 94% and 88% of each site's own peak (a).
  Nameplate there is nominal IT capacity times PUE, so the 75% is close to (c).
- IEA (2025), *Energy and AI*, Annex Table A.1 (world): hyperscale load factor 53-56% in 2020-2024, 50-52% in 2030
  (166 TWh / (36 GW x 8,760 h) = 0.53, i.e. average over installed capacity).
- LBNL 2024, p. 6: "an average capacity utilization rate of 50%" to turn energy into power (b); pp. 20-27 server
  parameters: AI servers draw about 70% of rated power when operating (60-80%), idle 20%; operating time 80% for
  training and 40% for inference; hyperscale conventional servers 45-50%. These give about 0.6 (training) and 0.4
  (inference) of rated power. LBNL 2025 Update (LBNL-2001758), pp. 9-10: interconnection utilization "estimated to be
  around 50%"; inference falls to about 20% by 2030.
- Tariff minimum-demand floors (AEP Ohio 85%, Dominion GS-5 60-85%, Consumers Energy 80%, MPSC U-21859) bill against
  contract capacity; they bound expectations from above and are not measurements.
- **Decision:** 0.50-0.80, uniform, central 0.65: the low end from IEA and LBNL's mixed AI fleet, the high end from
  EPRI's measured hyperscale site. It describes a campus at full build-out; EPRI's ramp (20% of capacity in the first
  year, plus 20% a year) means early years run lower. 0.90 is a load-over-peak figure and was dropped.
- **Rule recorded:** when the announced MW is utility or interconnection capacity, divide by the design's PUE first
  (the calculator already does this for utility contracts) or apply 0.45-0.75 to facility power directly; never
  utilization times PUE on interconnection MW.

**PUE by cooling design: confirmed, re-described.** Values are read from LBNL 2024 Fig. 4.4 (p. 46), large-scale
facilities, simulated annual PUE over U.S. climates (figure-read, about +/-0.01): liquid-cooled IT with dry coolers
about 1.10 (whiskers 1.04-1.16); dry cooler with adiabatic assist and air-cooled chiller about 1.20 (1.06-1.34);
airside economizer with adiabatic cooling and water-cooled chiller about 1.14 (1.02-1.27); waterside economizer with
water-cooled chiller (cooling towers) about 1.12 (1.03-1.22). Closed loop (1.07-1.24, central 1.15) spans the first
two; LBNL has no large-scale waterless row for air-cooled IT, so the upper bound uses the adiabatic-assist row, which
uses a little water. Independent checks: IEA 2025 Table A.1 hyperscale PUE 1.14 (2024), 1.10 (2030); Google's
measured fleet-wide trailing-twelve-month PUE 1.09 in 2025, 1.08-1.11 at its cool-climate sites; Microsoft (2024)
describes its zero-water design's energy cost as "a nominal increase in our annual energy usage". The common
expectation that evaporative cooling saves much electricity holds for mid-size chiller plants in LBNL's figure
(air-cooled chiller about 1.8, water-cooled chiller about 1.5) but not for large economizer-based campuses.

**Power plant water for Michigan's mix: values confirmed, sources corrected, withdrawals added per supply.**
- Michigan net generation 2024: 124.2 TWh (EIA Michigan Electricity Profile 2024, Table 5): natural gas 44.9%, nuclear
  21.2%, coal 20.7%, wind 7.9%, solar 1.5%; 2025 (preliminary) 128.5 TWh, similar shares.
- Consumption. Macknick et al. (2012) medians (Table 2, p. 6) weighted by the 2024 and 2025 mixes give 239 gal/MWh
  (0.90 L/kWh). EIA-923 Schedule 8D 2024 plant reports (deduplicated by plant, cooling system and month; divided by all
  Michigan net generation) give 0.60 L/kWh after setting aside Midland Cogeneration Venture (reported 25,542 Mgal
  consumed of 28,055 withdrawn, about 2,370 gal/MWh; EGLE shows 586 Mgal withdrawn), with Cook, Campbell, Belle River,
  Dearborn and Greenwood reporting zero consumption; filling those with Macknick's once-through medians gives 0.96, and
  applying Monroe's own reported consumed share (1.49% of withdrawal) to all once-through plants gives 1.19. Measured
  tower-cooled combined-cycle plants (Blue Water, Covert, Zeeland, Jackson) consumed about 189 gal/MWh, inside
  Macknick's 130-300. **Decision:** 0.9 L/kWh (238 gal/MWh), range 0.6-1.2 (was 0.68-1.31). Peer et al. (2019) give
  consumption by eGRID region including upstream fuel water (RFCM 1.3 m3/MWh), a different boundary; dropped as a
  source of this range.
- Withdrawal. EIA-923 2024: 2,001,748 Mgal, 61.0 L/kWh, about 1% consumed. EGLE 2025 power-generation withdrawals
  (1,904.6 billion gal) over EIA's 2025 generation: 56.1 L/kWh. Macknick Table 3 medians weighted by the mix: 54.9
  (2024) and 58.0 (2025). **Decision:** 57 L/kWh (15,060 gal/MWh), range 50-61, 98-99% returned. The earlier citation
  was wrong: 57 is MISO's 2022 load-weighted value in the Siddik et al. (2024) dataset (57.07; Water Resources Research
  60(12), e2024WR038350; HydroShare v1.1), which now serves only as a cross-check and for the "MISO average" option.
- Plant cooling (EIA-860, 2024): once-through: Cook (Lake Michigan), Monroe (Raisin River), Campbell, Belle River (St.
  Clair River), Dearborn Industrial; natural-draft towers: Fermi 2; induced-draft towers: Blue Water, New Covert,
  Zeeland, Jackson; dry: Indeck Niles; ponds: Midland Cogeneration, Greenwood. Cook, Covert and Indeck Niles are in
  PJM, not MISO.
- Per supply (gal/MWh, consumed / withdrawn, Macknick Tables 2 and 3): gas combined cycle with towers 205 (130-300) /
  255 (150-283); Michigan coal, once-through 250 (100-317) / 36,350 (20,000-50,000); Michigan nuclear weighted by 2024
  generation (Cook 68.6% once-through, Fermi 31.4% towers; was two-thirds and one-third) 396 (251-540) / 30,770
  (17,400-41,980); wind and solar weighted by Michigan's 2024 generation (wind 7.9%, solar 1.5%; wind 0, PV 1 with
  0-5; withdrawal equals consumption for both, Macknick p. 6) 0.2 (0-0.8). Was 1 (0-5), which treated the mix as all
  solar.

**Staff water: gallons per person now cited; people per MW re-cited.**
- Basis: people = permanent headcount (employees and on-site contractors), gallons per person per calendar day. The
  sources count headcount, not people on site at once, and give water per workday or shift.
- Gallons per person: 15-30 (no source) to 10-30. U.S. EPA (2002) Onsite Wastewater Treatment Systems Manual,
  EPA/625/R-00/008, Table 3-4, p. 3-7 (from Crites and Tchobanoglous 1998): office or industrial building, 7-16 gal
  per employee per day, 13 typical (with EPAct 1994 fixtures), about 9 per calendar day for a five-day week. Michigan
  Department of Public Health (1994) Criteria for Subsurface Sewage Disposal, App. C, Table 1: factories 35 gal per
  person per shift (a design value with margin), about 25 per calendar day. Gilroy Data Center (City of Gilroy, NOP
  2022 and project fact sheet): 1,800 gal/day domestic for about 50 full-time employees, about 30-36. Gleick et al.
  (2003, Pacific Institute, App. E, Table E-2) model office restroom plus kitchen use at about 15 per employee-day.
  The range runs from typical measured use to applicant and design values.
- People: core 20-60 kept; JLARC (2024) Report 598, p. 13, a typical 250,000 sq ft data center "may have approximately
  50 full-time workers", about half contractors; Gilroy about 50 full-time plus up to 74 contractors as needed. MCL
  205.54ee(10)(e)(v)'s 30-job minimum is an incentive condition and is no longer cited as evidence. Per MW 0.1-0.5
  kept, now cited to announced campuses (permanent jobs / announced capacity): Meta Richland Parish, more than 500
  operational jobs at 5 GW (0.1; 0.25 at the earlier 2 GW); Meta El Paso, more than 300 at 1 GW (0.3); Saline
  Township Stargate, 450+ onsite at about 1.4 GW (0.32); Gilroy, 50 at 98 MW (0.5). JLARC gives no per-MW figure; its
  statewide average (more than 8,000 jobs over about 5,050 MW, about 1.6 per MW) covers older, smaller buildings.
  Microsoft Mount Pleasant (about 800 jobs at about 900 MW, secondary reports) is above the range.
- Share used up: 0.05-0.15 kept; Shaffer and Runkle (2007), USGS SIR 2007-5197, Table 9, p. 16: commercial, Great Lakes
  Basin (n = 29), median 10%, quartiles 8-15%, range 4-26%.
- Applicant figures (Lowell, about 2.2 million gal/yr excluding cooling; Crusoe, about 2 million gal/yr for a 200 MW
  building) are well above sanitary rates per person; they include maintenance and washdown. That belongs in its own
  term, not in gallons per person (open).

**Homes.** Michigan's average residential use moves from 618.2 kWh/month (EIA Table 5A, 2024) to 634.9 (EIA-861 2025,
Parts A, B and D; 4,538,056 customers), the function the other states use; about 3% fewer homes per MW.

**Every state: power-plant water from plant data (supersedes the Michigan values above).** Andrew's rule (Oct 30): an
error found in one state is checked and fixed in every state, to the same standard; values may differ by state.
- The national tier used Siddik et al.'s 2022 balancing-authority values (`grid_water_2022.csv`; every row reproduces
  the dataset, load-weighted, to four decimals: consumed_excl_hydro = WCI_NH, withdrawn_excl_hydro = WWI_NH, Siddik
  Table 3, p. 8). Against 2024 plant data aggregated by balancing authority, they run high in most large eastern
  regions (consumed, L/kWh: PJM 1.30 vs 0.95, MISO 1.57 vs 1.04, SOCO 1.52 vs 1.20, NYIS 0.63 vs 0.39, ISNE 0.63 vs
  0.43) and agree for ERCOT (0.73 vs 0.77); 2022's larger coal share, imports and fuel-type defaults for non-reporting
  plants are candidate causes, not resolved.
- **Decision.** Every state uses one method (`docs/methods/power_water/`, table `state_power_water_2024.csv`): EIA's 2024
  cooling water data by plant over the state's 2024 net generation; flagged reports (consumption above withdrawal or
  1,500 gal/MWh; zero consumption at once-through or pond plants; cooling-reservoir circulation reported as withdrawal,
  over 25,000 gal/MWh at tower or pond plants) replaced by Macknick et al. medians, 181 plants nationally, each listed;
  blended with the main balancing authority's plant-based value by the state's net interstate import share (EIA State
  Electricity Profiles 2024, Table 10; 0 for net exporters); range = min and max over reported (where no plant is
  flagged), adjusted, Macknick bottom-up, blended and Siddik's 2022 value. Results (consumed; withdrawn, L/kWh):
  Michigan 0.94 (0.76-1.57); 58.7 (54.8-58.8). Ohio 1.03 (0.96-1.30); 24.6 (21.2-52.3), 13% imported. Virginia 0.59
  (0.42-1.30); 51.2 (48.4-56.3), 31% imported, with North Anna, Surry and Chesterfield reporting zero consumption.
  Texas 0.78 (0.73-0.78); 19.1 (13.2-55.0). Michigan's earlier 0.9 and 57 are replaced by its table values so every
  state follows the same rules.
- **Texas withdrawal.** EIA's reported 49 L/kWh counts circulation through cooling reservoirs (Comanche Peak's Squaw
  Creek, South Texas Project's main cooling reservoir, Martin Lake and others) as withdrawal; the adjusted 19 replaces
  those plants with Macknick's pond medians (makeup water). The range keeps Siddik's 55. The same rule applies to pond
  plants in every state.
- **Not included.** International imports (Vermont from Quebec, about 108% of its use; Michigan 1.0 TWh net from
  Ontario); Alaska and Puerto Rico (no main balancing authority; no figure).
- **Wind and solar** is weighted by each state's own 2024 wind and solar generation (`wind_solar(pv_share)`; Ohio 59%
  PV, Virginia 99%, Texas 25%, Michigan 16%), no longer Michigan's for every state.
- **Texas places with no grid region (bug).** The service-territory layer lists Oncor, CenterPoint, AEP Texas Central,
  TNMP and Sam Rayburn Municipal Power Agency under control area NOT AVAILABLE, so 475 of 1,481 Texas places had no
  power-plant water; East Kentucky Power Cooperative had the same gap in Ohio and Virginia. Fixed with each utility's
  one RTO in EIA-861 Utility Data 2025 ("Operating in these RTOs"): the four Texas delivery companies to ERCOT, Sam
  Rayburn to MISO, East Kentucky to PJM. Every territory in Texas, Ohio and Virginia now has a region.

**Maintenance and other non-cooling water (new term).**
- Applicant non-cooling figures run well above sanitary use per person. A campus base of 0-2,000 gal/day plus 2-20
  gal/day per MW, 3-15% used up, kept apart from staff water and cooling. No metered figure is published; the range is
  bracketed by applicant projections: Hermantown, MN (Google; city slides Oct 20, 2025 and Aug 17, 2026): loop
  maintenance about 2,000 gal per building a month (low end); Crusoe's 200 MW building, about 2 million gal/yr for
  "employee restrooms, kitchens, routine maintenance, and equipment washdowns", less its staff water, about 23 gal/day
  per MW (high end). Checked, staff plus maintenance at middle values: Crusoe 5,500 gpd vs about 5,200; Saline Township
  (about 1.4 GW; 20,000 gpd projected; 450 jobs in three shifts of 150) vs about 22,000; Microsoft at Tyrone, GA
  (letter to the mayor, Mar 17, 2026: 2,000 gpd per building, "domestic uses only") within range; Gilroy (ESA water
  supply assessment, Aug 2023, Table 3-3: 1,800 gpd domestic and 2,700 gpd irrigation) fits without irrigation.
  Hermantown's 30,000-50,000 gpd campus figure (cafeterias, laundry, showers, irrigation) is above the model and is
  treated as an amenity-heavy upper bound, not a calibration point.
- Corrections: the "2,000 gallons a day per building" figure attributed to Microsoft at Gaines is from its Tyrone
  letter; Lowell's 2.2 million gal/yr has no primary source yet.
- Landscape irrigation is left out: it is site- and climate-specific (Gilroy's is California's estimated-water-use
  method). Used up share for irrigation would be about 90% (Shaffer and Runkle, Table 9).
- At 300 MW the median non-cooling water (staff plus maintenance) is about 7,000-7,500 gal/day, about 9% used up.

**Cooling physics.** The parameters marked estimates were traced (`physics.py` comments give each source):
- Derived from sourced inputs (no published value exists): heat factor with economizer 1.03-1.10 (was 1.08 top), from
  Lei and Masanet's Table 3 component losses (UPS 90-99%, distribution 0-2%, fans 1.4-9.2% of IT; see the source check below), with the top set by measured large-campus overhead; economizer and
  chiller wet-bulb limits 5-12 and 14-22 °C (were 8-12 and 16-20), from chilled-water supply 12.8-18 °C (FEMP Data
  Center Design guide, 2024, p. 17) less tower and heat-exchanger approaches (Lei Table 3), split at their midpoints
  so each draw ramps upward; FEMP (p. 19): economizers suit climates below 55 °F wet-bulb for 3,000+ hours a year.
- Re-sourced and changed: evaporative ratio adjustment -0.10 to +0.05 (was +/-0.05), asymmetric because Rutberg et
  al.'s (2011) cubic was fitted to Poppe-model runs at 40 °C inlet water and 60% RH (footnote 7, p. 7) and is applied
  here hourly to cooler tower water and cold hours, where it likely runs high (USGS SIR 2013-5188: +/-5-15%, p. 24;
  +/-18% overall, pp. 28-29); tower range 7-15 °F (Lei Table 3: 4-6 °C); drift 0.0005-0.02% of circulating flow (EPA
  WaterSense at Work 2012, section 6.3: modern eliminators under 0.005%; AP-42 13.4, Table 13.4-1: induced draft
  0.020%); closed-loop volume 2,000-12,000 gal per MW (Crusoe 2026: 1.7 million gal for a 200 MW building; Vantage
  Port Washington: about 11.8 million gal for about 1 GW); hybrid wet-mode start 21-28 °C (US Patent 12,426,214 B1, 2025: 70-95 °F,
  example 82 °F).
- Kept and re-cited: chiller heat factor 1.15-1.25 (FEMP: compressor heat "up to 20%" of heat rejected; COP 5-8 gives
  1.13-1.20); cycles of concentration 3-7 (FEMP BMP #10); loop top-ups 1-5% a year (NIH 2023; the 1% floor is an
  assumption, and poorly kept loops can lose 25% a month).
- Still an assumption [A], to calibrate: hybrid fully evaporative at 30-33 °C. The assist share is replaced (below).
- Method notes for the paper: LBNL and Lei count all tower heat as evaporation (Lei Eq. 5); this model's evaporative
  ratio below 1 gives towers about 10-25% less water than that method. Drift is applied in hybrid hours; the assist design has none (below).
- Effect on the stored test weather, model 1.2 to 1.3 at the median: cooling towers about 16% less water, hybrid about
  28% less, closed-loop top-ups about 60 gal/day per 100 MW (was 30); the non-cooling term adds about 4,500 gal/day at
  300 MW.

**Lei and Masanet: source check (Oct 30).** The published article (Resources, Conservation and Recycling 182: 106323) is closed
access and could not be read: ScienceDirect refuses automated reads, and OpenAlex and Semantic Scholar list no open copy. Values were
checked against its preprint on Research Square (Lei and Masanet 2021, doi:10.21203/rs.3.rs-769999/v1, CC-BY 4.0), which is not on
arXiv; the 2020 Energy paper and arXiv 2006.06819 are other works. Preprint Table 3, large-scale cases: distribution 0-2%, tower
approach 2.8-6.7 °C, heat exchanger approach 1.7-2.8 °C and tower range 4-6 °C match what was cited; fans 1.4-9.2% of IT reproduces from
its CRAH pressure (300-1000 Pa), fan efficiency (65-90%) and air temperature (13.9-19.4 °C) ranges. **UPS 97-99% was wrong:** the table says
90-99% (LBNL 2024 Table 4.3 also 90-99%), and no source for 97-99% turned up. With every term at one end the sum is 1.02-1.22, so the
component sum alone does not give the old top of 1.10. The top stays 1.10 for a different reason, stated now: heat through the water
loop cannot exceed the facility's overhead, and large campuses measure 1.09 (Google 2025) to 1.14 (IEA 2025) with cooling included (LBNL
2024, about 1.12 with towers). No numbers change. To check with library access: the published Table 3 and its numbering (the method
became "hybrid physical-statistical" and 16 climate zones became 15, so renumbering is plausible). Until then these values cite the
preprint.

**Assist design: relabelled and re-sourced (Oct 30).** Microsoft's 85 °F is, in its own words, for "direct evaporative cooling", air
side, not a closed loop with assist, so the design took its start from a different system and its share (0.10-0.30) had no source. It is
now dry coolers with adiabatic pre-cooling (the taxonomy of Masanet 2026, arXiv 2610.04735, Table 2), a physical calculation:
- Evaporated share of the heat = d / (on + rise - T + d), with d = effectiveness x wet-bulb depression, capped at 1. The air flow is what
  carries the heat with the air leaving the coil where it did at the switch point, since fans slow in wet mode (Mokkapati and Das 2026,
  a preprint, describe this operation). At full air flow the share can pass 1 and overstates water.
- Effectiveness 0.70-0.80: EVAPCO (2018, p. 2) measured 72-78% at 400-700 fpm over 10 pads, and none reached 90% in the normal range, against
  supplier claims of 65-97% and ASHRAE's (2016, ch. 41) 70 to over 95% for rigid media. Spray pre-coolers (SCE ET13SCE1020, 20-80%) are
  not modeled.
- Switch point 20-30 °C [A]: no maker publishes one, because it is set when a unit is selected and tuned by its controls (EVAPCO, p. 2; BAC;
  Guentner): roughly the air temperature at which the dry coil alone can no longer hold the leaving fluid temperature. The bottom is Uptime
  Institute's reported 20 °C. The top is our assumption, chosen because a higher switch point means a warmer fluid loop than most
  large sites run; Vertiv's energy-first example, 8 °C, is left out as outside what a water-conscious site would choose. The sensitivity
  analysis shows how much this choice matters.
- Coil air rise 9-13 K [estimate]: read from makers' selection sheets (Thermokey 11.2 K, Kelvion 12.8 K), whose energy balances close, and
  an unverified Guentner sheet at 9 K. Manufacturer selection data is the right kind of source for a design value like this; the copies
  used are on used-equipment listings, so the citation says so.
- Bleed 0-0.5 of evaporation: none for once-through pads (Guentner; Spinazzola 2021), 10-50% for recirculating (SCE, p. 29); ASHRAE's
  5-100% is wider, for water hardness. No drift: pads have no tower drift. A new random stream keeps every other design's draws unchanged.
- Result on the stored test weather: about 0.06 L/kWh used up (0.015-0.14), about the same as hybrid (0.05), so the two overlap rather than
  rank, which makes sense since they are close to the same technology; the test no longer requires assist below hybrid. Mokkapati and Das
  give about 0.05-0.25 L/kWh for arid western cities (my conversion), so a cool climate at the low end is plausible. No operator
  has published water use for an adiabatic dry cooler site. The main calculator does not offer this design; the detailed calculator does.

**Power-plant water: plant data and Siddik et al. combined (Oct 30; `docs/methods/power_water/reconciliation.md`; supersedes the central values and ranges above).**
The two are not independent: both rest on EIA-923 Schedule 8D plant reports, so their gap is mostly data treatment, and averaging the published
values would mix definitions and count those reports twice. Rebuilding Siddik's values from public EIA data reproduces them (consumption r = 0.98,
4.4% weighted error; withdrawal r = 0.93, 8.1%), which assumes rules their paper does not state: non-reporting plants, and plants reporting zero
consumption, take a national fuel-wide average. How much of the load-weighted gap (0.24 L/kWh consumed; 14.5 withdrawn) each cause explains:
screening and zero reports 84% and 56%, Siddik's fill of non-reporters 28% and 24%, year -1% and 20%, imports 4% and -3%, generation data -1% and 4%, residual -14% and -1%. So
the year is not the reason for consumption. Withdrawal's gap in ERCOT is reservoir circulation.
Decision, at Andrew's direction that similar estimates may be combined once they are on the same basis: a lognormal Bayesian update. E1 is the 2024
value plus a new fill of non-reporting steam and combined-cycle generation with Macknick tower medians (about 148 TWh, 3.4% of U.S.; combustion
turbines stay at zero). E2, the prior, is each plant's screened 2022 intensity at 2024 generation, times the ratio of Siddik's published value to our
rebuild of it for the region. Variances come from plant-by-plant differences between years, with 2023 data separating noise from real
change (45% of the two-year difference for consumption, 60% for withdrawal). Weight on 2022 is at most 0.275 for consumption and 0.20 for
withdrawal, and falls to almost nothing where the rebuild does not reproduce Siddik. Range: the 95% interval with shared reporting error (Diehl and Harris's 8% and
24% as a scale [A]), E1, E2 and a Macknick bottom-up; raw Siddik values leave the range, since they measure something else. Results (consumed; withdrawn, L/kWh): Michigan 1.01
(0.74-1.38); 58.5 (38.2-89.6). Ohio 1.06 (0.89-1.25); 24.3 (15.9-37.2). Virginia 0.67 (0.48-0.95); 51.9 (33.9-79.4). Texas 0.77 (0.62-0.94); 19.2 (11.8-31.2). Median change across states
+6.1% and +0.6%, mostly the fill. Assumed constants [A]: error scales 0.35 and 0.5, floor 0.02.
Open: Siddik's HydroShare notebook would confirm the inferred rules; residuals in ISNE, NEVP, DUK and PNM are unexplained; screening
gaps left in place (low tower reports, 15 plants; Sequoyah 2024; Big Stone, South Dakota); Hawaii is weak; Peer and Sanders and Diehl and Harris figures to check against the papers' full text.

**Sensitivity analysis (Oct 30; `docs/methods/sensitivity/`).** Sobol indices (N = 8,192 per design; Saltelli and Jansen estimators, bootstrap
intervals) and Morris screening of every parameter over the stored West Michigan weather, per 100 MW; the non-cooling term at 300 MW.
Repeatable: fixed seed, and a second full run gave byte-identical results files (only the commit and runtime in `run_info.json` differ). Results,
total-order: cooling towers are led by utilization (0.82 on water used up) and the evaporative ratio adjustment; hybrid by its switch
temperature (about 0.85 annually) and assist by its own (0.93), both operator settings, better taken from an applicant or shown as scenarios
than treated as physical uncertainty. The derived heat factors and wet-bulb limits sum to about 0.01 for annual tower water, so they need no
further work. Non-cooling water is led by maintenance per MW (0.62), bracketed only by applicants, so metered use at an operating campus is
the most useful single figure. Limits: one climate, two years of weather (so the 1-in-10 peak is close to the hotter year's record).

**Short form (methods pages, briefs).** Electricity: the computers are taken to draw 50 to 80% of their capacity on
average (EPRI 2026 measurements; IEA 2025), plus cooling and power losses by design (LBNL 2024; checked against
Google's and IEA's reported PUE). Power plants: each state's figure comes from its plants' 2024 reports to EIA (with
Macknick et al. 2012 factors where a report is implausible or missing), weighted for power the state imports and updated with 2022 reports and Siddik et al. (2024) on the same basis; Michigan's plants use
up about 1.0 L of water per kWh and draw about 59 L, about 98% returned warmer. People: 20 to 60 plus 0.1 to 0.5 per MW
(JLARC 2024; announced campuses), each using 10 to 30 gallons a day (EPA 2002; Michigan's septic design criteria),
about 10% used up (USGS). Maintenance and cleaning: up to 2,000 gallons a day plus 2 to 20 per MW, bracketed by
applicants' projections, mostly to the sewer. Cooling: heat factors and economizer limits derived from published
component losses and setpoints (Lei and Masanet 2022; DOE FEMP); evaporation from Rutberg et al. (2011) with an
uncertainty that leans low in cold weather (USGS 2013); drift, cycles, loop volume and top-ups from EPA, DOE FEMP,
operators and NIH.

## Oct 30, 2026: 3.2.1 and the Ohio, Virginia and Texas snapshots

3.2.1 fixes a crash in state builds on a machine with no cached EIA-861 (`power.utility_rtos`) and changes no number. The
Ohio, Virginia and Texas snapshots of this date were built from `main` at 888f4d5, which has the fix but is still numbered
3.2.0, so their manifests record 3.2.0. Model version 1.3 in both.

## Oct 30, 2026: electricity from an hourly heat balance (model 1.4)

**Problem.** Through model 1.3, electricity was computing load x utilization x one PUE per cooling design, read from LBNL 2024 Fig. 4.4. Each
value traced to its source, and the source check confirmed them, but the structure was wrong: PUE had no climate term, so Texas had
Michigan's PUE while water came from hourly local weather. Closed loop's 1.15 was the midpoint of two different computer cooling
arrangements, which produced a 3% gap to cooling towers everywhere. The page's explanation compared liquid-cooled closed loop (about 1.10)
with air-cooled towers (about 1.12), not like with like; LBNL's own rows, as read from the figure (about +/-0.02), are towers 1.12 against dry
coolers with assist 1.20 with air-cooled computers, and towers 1.14 against dry coolers 1.10 with liquid-cooled computers. The peak was the top of a
range of annual averages, not a hot-hour estimate. Andrew caught this from the results; checking parameters against sources could not.

**Decision.** Electricity is an hourly output of the cooling model, for every design and state (`physics.hourly_heat_power`, the BMI output
`data_center__electric_power`, `cooling.run_location`, `ensemble.run_ensemble`, `Estimate.electricity`). Scope: the campus's power and the water behind
it; power plant water stays grid-level, a factor per power source. Hourly grid mix and specific plants are out of scope.

**Method.** After Lei and Masanet (2022, Resources, Conservation and Recycling 182:106323; preprint doi:10.21203/rs.3.rs-769999/v1, Eqs. 2-4, Table 3 case 2; the published
paper is closed and the values cite the preprint). The equations are implemented from the paper; their repository
(github.com/nuoaleon/Data-Center-Water-footprint) has no license, so none of its code or fitted chiller curves are used. Per kW of IT:

    q = 1 + (1/UPS - 1) + (1/(1 - dist) - 1) + light
    air = (1 - liquid_share) + liquid_share x liquid_air_share
    crah = fan(q x air / (cp_air x air_rise), crah_pa, fan_eff)                     fan(m, P, e) = m / rho_air x P / e / 1000
    load = (q + crah) / SHR
    air loop supply water = supply_air + air_rise - air_rise / coil_eff             (Lei and Masanet's coil relation)
    liquid loop supply water = liquid_water
    for each loop, carrying its share of the load, with return = supply + water_rise:
        outside = wet x (T_wb + tower_approach + hx_approach) + (1 - wet) x (T_coil + dc_approach)
        free = clip((return - outside) / (return - supply), 0, 1)                   (their waterside economizer)
        chiller = load x (1 - free) / COP
        COP = min(carnot x (T_evap + 273.15) / (T_cond - T_evap), cap)              T_evap = supply - 2
            towers, hybrid: T_cond = T_wb + tower_approach + range + 2, cap 8
            dry, assist:    T_cond = T_coil + 12, cap 5 (an air-cooled chiller's rated COP includes its condenser fans)
        pumps = pump(load x free / (cp_w x water_rise), econ) + pump(load x (1 - free) / (cp_w x water_rise), chilled)
        tower = pump(m, tower) + fan(m / L/G, tower_fan_pa, fan_eff)                m = (load + chiller) x wet / (cp_w x range)
        dry fans = fan(load / (cp_air x air_rise_dc), dc_fan_pa, fan_eff) x clip(flow / design flow, 0.1, 1)^3
    facility power = q + crah + sum of chiller, pumps, tower and dry fans           hourly PUE
    heat rejected = load + sum of chiller                                           drives evaporation, drift and blowdown

wet is 1 for towers, 0 for dry and assist, and the existing dry-bulb ramp for hybrid. T_coil is the dry-bulb, lowered by pad effectiveness x wet-bulb depression
above the switch point for assist. Reported: annual PUE; average MW (at the run's utilization); PUE and MW in the 1-in-10-year hottest hour (90th percentile of each
year's hottest hour), with every computer at capacity.

**Departures from Lei and Masanet, stated.** Air handler fan heat is counted in the load, so the energy balance closes (their Eq. 2 leaves it out). Dry coolers and
liquid cooling are added; their cases do not have them. The chiller is a Carnot fraction, not their Gaussian process regression. Humidification is not modeled, as before.

**Water changes too.** Lei and Masanet's point is that PUE and WUE must come from the same heat balance, so evaporation now follows the heat rejected above, which
replaces the heat factor `hf_econ`, `hf_chiller` and the wet-bulb limits `wb_econ`, `wb_chiller` (removed; the lake-source range keeps 1.03-1.25 as a stated estimate).

**Inputs and where they stand.**
- Lei and Masanet Table 3, case 2 (large-scale): UPS 90-99%, distribution 0-2%, lighting 0-0.2%, SHR 95-99%, supply air 27-35 C, air rise 13.9-19.4 C, coil effectiveness 0.7-0.9, water rise 5-10 C,
  CRAH 300-700 Pa, fan efficiency 65-90%, tower fan 100-400 Pa, L/G 0.2-4, tower approach 2.8-6.7 C, heat exchanger approach 1.7-2.8 C, pumps 114.9-172.4 and 166.9-250.4 kPa at 60-80%.
  Their CRAH pressure was also read as 300-1000 for case 1; case 2 is used because cooling towers are its design.
- Chillers: water-cooled 0.62-0.78 of Carnot. Code minimums for large plant (WAC 51-11C-403323, a stated replica of ASHRAE 90.1 Table 6.8.1-3, edition not stated): 0.560 kW/ton is COP 6.28; with
  rating conditions 44 F, 85 F (reported in summaries, AHRI 550/590 not read) and a 9.3 F rise, eta is 0.72; 0.585 kW/ton gives 0.69. C403.3.2.4's part-load adjustment gives 0.67-0.73. EnergyPlus Chillers.idf, 39 chillers of 2,100 kW or more:
  median 0.66, 5-95% 0.53-0.75. Range: 0.70 +/-11% (Lei and Masanet's COP error). Air-cooled 0.45-0.55: EER 10.1 is COP 2.96, eta 0.45 at condensing 47 C; the top is an assumption. The offsets (2 K, 2 K, 12 K) and the caps are assumptions [A], and eta is fitted with them: at 16.7 K, 90.1's air-cooled condenser rating, the floor is 0.50.
- Dry coolers [A]: no standard or peer-reviewed design values were found; selection data are proprietary. Approach 5-10 K (ThermoKey catalogue point 10 K; a vendor preprint, Mokkapati and Das 2026, 2.8-5.3 K at El Paso, not adopted), pressure 100-250 Pa, fan efficiency by analogy, cube law (the preprint: roughly cubic, flattening at deep part load). The prototype's specific fan power, 7.4-36.8 W per kW, compares with 90.1's air-cooled condenser minimum of about 14.5 W/kW at a wider difference, an analog. That preprint also implies a peak gap of about 3 MW per 10 MW between dry and adiabatic, far above this model; unverified and not adopted.
- Liquid: facility water 32-45 C, ASHRAE TC 9.9 classes W32-W45 (LBNL 2024 Table 4.3: W45; classes are upper limits). Air share 10-30%: HPE GB200 NVL72 12.9% (summary only), Schneider WP210 20% (an illustration), ASME InterPACK2022 25.1-38.6% (through a Vertiv blog; the paper was not read). Liquid share 0-1 [A]: no fleet figure is published. Air-side heat goes to a separate, cooler loop, since 45 C water cannot supply 27-35 C air (found in review of the first prototype).

**Checks.** Cooling towers, air-cooled computers, 300 draws, station weather 2005-2024, 5-95% against Lei and Masanet's case 2 for the climate zone: Houston 1.107-1.246 (1.099-1.250), McAllen 1.113-1.263 (same zone), Fort Worth 1.098-1.230 (1.087-1.215), Lubbock 1.088-1.202 (1.080-1.192), Richmond 1.096-1.213 (1.084-1.202), Dulles 1.093-1.208, Columbus 1.089-1.203 (1.083-1.196), Cleveland 1.089-1.201, Las Vegas 1.086-1.197, Phoenix 1.093-1.209 (2B, 1.084-1.201). About 0.01 high at the low end. Closed loop over towers, air-cooled computers, medians: Cleveland +1.2%, Columbus +1.7%, Dulles +1.9%, Richmond +2.4%, Lubbock +4.0%, Houston +4.3%, Fort Worth +5.1%, McAllen +5.9%, Las Vegas +7.2%, Phoenix +8.4%; Han et al. (arXiv 2603.02705, a preprint) report 6.4-10.2% in Nevada for one operator; Karimi et al. (2022, RCR 181:106194, abstract only) nearly 13% at two Phoenix colocation sites, different facilities. LBNL (read by eye): liquid dry about 1.09-1.10, this model 1.10-1.15; liquid towers about 1.13-1.14, this model about 1.11, low, unexplained. No peer-reviewed comparison of liquid-cooled dry against towers by climate was found, so closed loop below towers in cool climates is a modeled result.

**Results, state averages.** Median annual PUE, closed loop / towers, liquid share sampled: Michigan 1.122 / 1.129, Ohio 1.131 / 1.130, Virginia 1.137 / 1.132, Texas 1.172 / 1.141. Hottest hour: 1.289 / 1.201, 1.299 / 1.211, 1.306 / 1.204, 1.331 / 1.209. West Michigan, 300 MW, model 1.3 to 1.4, medians: average MW closed loop 222 to 216, assist 222 to 214, hybrid 220 to 213, towers 216 to 217; peak MW 372 to 387, 372 to 373, 351 to 361, 348 to 360. Water used up: towers -0.4%, hybrid +8.3%, assist -0.7%.

**Open.** The liquid share is the largest structural assumption, and a user-settable share is not on the pages. Part-load behavior is proportional to the IT load. Lake-source cooling is not in the hourly model; the towers stand in. The Michigan ERA5 and station weather difference still applies. Sensitivity (`sensitivity/`, 38 parameters, West Michigan): UPS efficiency leads annual PUE in every design (ST 0.65-0.73), so its 90-99% range is the first to narrow; the liquid share leads the hottest hour (0.41-0.55) and is unsourced; dry cooler assumptions matter little (at most 0.07). Water hardly responds to the heat balance terms.

## Oct 30, 2026: one rounding rule on the pages

Withdrawn to two significant figures, evaporated to the same place, wastewater the difference, in `scenario.cooling_estimate` and `WQ.split`, so what is shown adds up (before, the middle values were rounded separately and a tile could read 74,000 beside a table's 73,600). The ranges stay the model's own. `Estimate` middle values carry this rounding.

## Oct 30, 2026: a typical golf course in every state

One basis: the median facility, gallons a day averaged over the year, reported data where the state reports it. `waterledger_data.wateruse.GOLF`.
- Michigan: EGLE 2025, median of 453 facilities, 43,500 (name-matched; unchanged).
- Ohio: ODNR Water Withdrawal Facility Registration, facilities with use type Golf Course and more than 0 reported: medians 32,500 (2022, n=280), 33,300 (2023, n=272), 43,100 (2024, n=265); the middle, 33,300, is used because 2024 stands well above the other two. Only facilities able to withdraw 100,000 gal/day register, so it may run high. The 2024 sum, 15.4 Mgal/d, is close to USGS's 16.2.
- Virginia: GCSAA (2022), Golf Course Environmental Profile, Phase III, Vol. I (2020 data; Shaddox and Unruh), Table 2, p. 7: Transition region, median 38.5 acre-feet a facility, 34,400 gal/day at 325,851 gallons an acre-foot. DEQ's "commercial" (13.41 Mgal/d in 2024) includes resorts and universities, so golf is not separable; facility rows are only in its dashboard.
- Texas: GCSAA by region, Southeast 111.1 acre-feet (99,200 gal/day) and Southwest 375.7 (335,400). One state number would hide a 3.4-fold difference. The report's Figure 1 (p. 3) is a map with no county list, so climate divisions are assigned by reading it [A]: High Plains, Low Rolling Plains, Trans-Pecos, Edwards Plateau, Southern and Lower Valley to the Southwest (Phase II puts San Antonio there), the rest to the Southeast. Cabrera et al. (2013), about 364 acre-feet a course (325,000 gal/day), is potential use, acres x rate, not metered, and is near the Southwest figure.
- Rejected: USGS 2015 county golf (IG): no course counts, and zero in every Texas county.
- Check: GCSAA's North Central figure (40.5 acre-feet, 36,200 gal/day) is within about 20% of the reported Michigan and Ohio medians, which supports it where no reports exist. Limits: a survey, and 9-hole facilities pull medians down.

## Oct 30, 2026: starting cooling design

**Question.** Should hot states start at hybrid or cooling towers? **Finding.** Heat does not predict the stated design. Named projects with a stated design, nearly all developer claims and not a sample (counts are floors; the state lists are unreviewed): Michigan 5 closed or air, 1 mixed; Texas 5 closed or air (Crusoe Abilene, Google Wilbarger, Skybox read; Vantage Frontier and Google Panhandle from summaries), 1 towers (Meta El Paso); Ohio 3-4, weak, 0 water-based; Virginia 0-1 closed, 1 water (Google Botetourt). ICPRB: about 40% of Potomac facilities air-only, many hybrid. JLARC 598 gives no design counts. Evaporative designs tend to stay silent, so closed loop is probably overcounted. LBNL 2024 Fig. 4.2 (chart reading) models the 2023 hyperscale fleet as about 85% airside economizer with adiabatic cooling: the fleet looks hybrid while announcements look closed, though that is national and older than the proposals.
**Decision.** Closed loop as the start everywhere, stated as an assumption with each state's own note, and every design shown beside the first number ("Water Used by Cooling Design"), so no reader leaves with only the lowest figure. Alternatives: hybrid everywhere, the case from LBNL's fleet; by climate, not supported.

## Oct 30, 2026: road salt by climate, and what is not counted

**Road salt.** The 20-60 events a winter were Michigan's assumption applied everywhere, so Texas pages showed tons of salt. Outside Michigan, events are now each climate division's median winter days with precipitation at 1 C or below (NOAA ISD-Lite, 2005-2024) x 0.6, +/-50%; below 2 days a winter there is no salt, and the row is left off. The 0.6 brings Grand Rapids (72 days) and Detroit (59) to Michigan's assumed 40, so it is a calibration to an assumption [A], not a measurement of salting. Examples, middle events: Cleveland 37, Columbus 27, Dulles 11, Richmond 5, Lubbock 5, Fort Worth 2, Houston and McAllen none. Michigan keeps 20-60. This is computed in Northline's `engine/products/state_data.py` for now and should move to the packages.

**Not counted.** The calculator covers the campus's water, electricity and runoff on the site. It does not count new water or sewer connections, power lines, access roads or other construction beyond the site. Stated on the calculators and methods pages.

## Oct 30, 2026: starting assumptions by state

Pages no longer use another state's evidence. Each state's data carries its starting cooling design and a note (`state.defaults.cool`, `cool_note`). Only Michigan's proposals have been reviewed for cooling design; the others state what was found and that closed loop is assumed. The runoff standard is described as a typical post-construction standard on other states' pages; the source list still cites the Michigan permit it comes from.

## Oct 31, 2026: the packages as the standard; storms by curve number

Decision (Andrew): the packages are the standard, and waterledger.org is built on them. Where the two disagree, the package wins.

- **Rounding.** Estimates and context carry full values. A middle value rounded to two significant figures sat beside unrounded p10 and p90, so a Gaines
  hybrid peak day read 1.6 MGD against the model's 1.576. On the middle estimate, returned is withdrawn less consumed.
- **Comparisons.** `est.comparisons` holds the water system comparison the site made: water as homes at 300 gallons a day (EPA WaterSense) as a percent of
  the connections of the largest system mapped in the place, average and peak day. It is not a percent of the system's water use: connections include
  businesses, and the system's own gallons are not in the public data.
- **Single storms.** One storm's runoff uses curve numbers (NRCS TR-55; `runoff.storm_mg`; hydrologic soil group B [estimate]), with pavement and lawn computed
  separately. The Simple Method (Schueler 1987) stays for the year. The page had scaled a Simple Method inch in proportion to the storm. On 200 acres half
  impervious: 1 inch 2.1 MG (was 2.7); 2.57 inches 7.2 MG (was 7.0). Runoff rises faster than rain, which proportional scaling cannot show.
- **A place's own sewer plant: one rule.** Michigan sorted a name-matched plant first at any distance; the national tier used it only as a flag, because the survey's
  city is a mailing city. Measured in the four states, name matches within 10 km are nearly always right (median 1.5-2.8 km). Beyond it many are coincidence (Sandusky County and
  Sandusky city's plant, 37 km; Butler Township, Knox County, 32 km; Ohio has 39 Jackson Townships). So [A]: a plant with the place's name comes first if it is within 10 km, otherwise the
  nearest plant, in every state. Andrew's judgment, Oct 31: pick reality and reason; that Michigan's rule came first gives it no standing. Known cost: a city whose own plant is truly
  far (Mesquite, Texas, 27 km) or far only on the map (Brown City, Michigan, 30 km) gets its nearest plant instead.
- **Local weather.** `site.estimate(weather="local")` runs the model at the place's ERA5 cell. For Gaines, 14 km from the West Michigan point, hybrid's peak-day median is
  1.50 MGD against 1.58, small against the parameter range of 1.16 to 2.09. It is reanalysis, not on-site weather.
- **Residential customers.** Michigan 4,538,056 (EIA-861 2025), replacing 4,516,367 (2024) that the pages carried alongside a 2025 kWh figure.

## Open

- UPS efficiency is the first input to tighten: it leads annual PUE (ST 0.65-0.73). Kept at 90-99% (Lei and Masanet Table 3, LBNL 2024 Table 4.3) on Oct 30, 2026, since nothing independent and measured for large campuses was found. ENERGY STAR's guidance page says new efficient units are generally 92-95% and older ones can be under 90% (an older page); FEMP's purchasing example runs 97.3-99.3% (only part of the table was read, and the size may be smaller than a campus); vendors and trade press give about 97% for the best double conversion and 98-99% in eco mode. A low end of 92% would lower average electricity about 0.5%, and 95-99% about 2.5%, without changing how the designs compare. A question for an electrical or data center expert.
- Sensitivity analysis: repeat with a hotter climate's weather (West Michigan only so far); the repo has no other hourly weather.
- Check Lei and Masanet's published Table 3 (Resources, Conservation and Recycling 182: 106323) against the preprint
  used here, with library access; metered water at an adiabatic site.
- Landscape irrigation as an optional, climate-specific term.
- Station distance: how far places are from their division's station, and how much a nearer station changes the
  estimates ([station-distance-check.md](station-distance-check.md), Oct 29; rerun on model 1.7 with ERA5 at each place's cell,
  [era5-station-check.md](era5-station-check.md), Nov 3). Superseded by the ERA5 decision below once it is built.
- NOAA climate division names in the data.
- Virginia's withdrawals by use type (published only in DEQ's dashboard; a bulk export to request).
- The share of homes a utility serves, shown for Michigan, needs a national source.
- Michigan's move to the shared format (design 0003, decision 8). Done for the package: Michigan's snapshot is in the shared
  format and `waterledger build-state MI` runs Michigan's own build (`waterledger build mi` stays). Still open: the pages
  reading the shared files, and with that Michigan's home electricity figure.
- Byte-identical snapshot rebuilds.
- Sewer plant coordinates: some sit far from the place they are named for (Brown City, Vermontville and Cedar Springs, Michigan, 20-30 km). Check against the permits.

## Oct 31, 2026: independent cities in the national tier's rainfall and storms

Found while checking whether rate limiting had lost counties in the Oct 31 builds. It had not, but Virginia's published
snapshot had rainfall for 95 of 133 county equivalents. The 38 missing are its independent cities, so 38 of its 322
places had no rainfall or design storms, Richmond and Virginia Beach among them. `national.climate.counties` kept only
rows at county level, and `census.places` lists independent cities as places, so they were never asked for. The statewide
check passed because it did not look at rainfall or storms. NOAA does publish them: Climate at a Glance has Richmond as
VA-760, and Atlas 14 answers at the city's point (24-hour 2-year 3.35 in, 100-year 8.43 in).

Decision: `climate_areas` asks for counties plus any place whose county code has no county row, at the place's own point.
Cooling stations stay on `counties`, because a division's station is chosen from the center of its counties and moving
it would change cooling results for a reason unrelated to this error. No water use estimate changes; rainfall and storm
figures appear where they were blank. The statewide check now requires 99% of places to have each, the standard of its
other layers. A state outside Atlas 14 will fail that check until it has a storm source, which is the intended result.

A rate-limited county used to be skipped silently (`except Exception: continue`). It now waits, up to 6 tries, and fails
the build if still refused. A county NOAA does not publish is still left out, and the check reports the shortfall.

## Oct 31, 2026: homes, golf courses, plant water and evaporated share in the package; Lexington's rainfall

These were computed on the website, with no equivalent in the packages. They move to `waterledger.comparisons`, return on
`est.equivalents` and `est.power_plants` at full value, and the pages mirror them with a parity check in all four states.

Package and page differ on what comparisons start from. The package works from full values, as its rule says. The pages show water rounded to two significant figures
and work out homes, golf courses, shares and levels from those shown figures, so a reader can reproduce each result from the numbers on the page. This was Andrew's decision (Oct 31,
2026), after full values were tried on the pages and compared. The cost is rounding twice. In Southeast Michigan weather at 1,000 MW of hybrid cooling, 0.2818 and 0.2096 MGD round to 0.28 and
0.21, which read as 8 of every 10 gallons evaporating, where the full values give 74%, or 7 of 10. Over every weather region and 7 sizes in the four states, with each cooling design (952
cases), the page's homes figure differs from one made from full values in 30% of average-day and 27% of peak-day cases, by at most a few units in the second significant figure, and golf
courses in 9%. For the evaporated share, closed loop's percent differs in 136 of 238 cases, by up to 2 points, and "of every 10 gallons" for the other designs in 51 of 714, by one. So `est.equivalents`
and the page can read differently by that much. The parity check applies the page's rounding rule to the package's values, then the package's functions, and compares with the page.

Power plant factors stay in whole gallons per MWh. The rule that the package does not round concerns results. These are
factors quoted as written (Michigan's mix: 268, range 197 to 364), and at most 0.5 gallon in about 178 (0.3%), far inside
their ranges. The two conversions in use (3.78541 for Michigan, 3.785411784 elsewhere) are now one, the exact value; no
rounded factor changes.

Lake-source comparisons count what the lake loses, not what runs through, since nearly all of it returns. The pages did
this; the private screening text counted the water run through, and now follows the package.

Lexington. NOAA Climate at a Glance answers 404 for VA-678. Lexington lies inside Rockbridge County, whose 1991-2020 mean is
44.79 inches; neighboring Buena Vista city reads 44.89. It took Virginia's median before. The alternatives were the nearest
city with a record, or the median. A surrounding county is measured at the same scale and covers the land around the city, while
a median stands for the whole state and another city's record for somewhere else. The surrounding county is the one covering most of a 1 km ring
around the city, in CONUS Albers. `Climate.rain_from` and the snapshot's `rain_from` name the county, so the substitution is visible. Of the
independent cities in the published states and Baltimore, St. Louis and Carson City, only Lexington lacks a record.

A county with no record now stops the build; the earlier code skipped it, and any other failure, without saying.

## Oct 31, 2026: the other comparisons and the before-and-after table in the package

`waterledger.comparisons` now holds the campus against the county's water, the sewer plant and its spare room, the utilities and the state,
and the place's before-and-after as numbers. Words stay with each display; the private engine and the page word the same numbers,
and a check compares both in all four states.

As with homes, the package's shares use full values and the pages' use the rounded water they show (the decision above): a county percent to one decimal differs between them in 5,005 of 8,344 cases checked, and a sewer percent of flow in 6,730 of 9,520. A utility reporting zero sales (Southwestern Electric Coop in Texas, Bayfield Electric in Michigan) was treated as a load of zero, so the page divided by it; it now counts
like one reporting nothing. The county figure falls back on all reported withdrawals where a county's table has no public water figure, as the
pages did. The before-and-after table's water row still uses only the public figure, because a label saying public water would misdescribe the total.

Land defaults for `est.before_after` follow the page: cities 50 acres already built, others 200 acres of farmland [A]. Snapshots now carry road salt events by
division, so the national tier does not need NOAA's station files at estimate time.

## Oct 31, 2026: design totals, closed loop's trade and contract size in the package

`site.by_design()` compares a campus across cooling designs, on one power option, as `comparisons.compare_designs`: water at the campus and at power plants, which evaporates least, the thirstiest power option other than wind and solar and the state's starting mix, and what closed loop trades against cooling towers. The pages' on-site water is rounded for display, and the package's is not; which design evaporates least comes out the same either way in all 1,610 region, size and power cases checked, so the pages use the shared comparison for that answer. The simple page compares closed loop, hybrid and towers, and the detailed page adds air-assisted in its table; that choice of rows is the page's, and is left alone. `it_mw_from_contract` is contract power over the design's hottest-hour PUE, and the page rounds it to 10 MW.

## Oct 31, 2026: starting power, the impairment filter and well summaries in the package

`comparisons.default_power` and `offered_power` are the page's rules for a site's power option: a state with its own mix starts on it and keeps grid averages for comparison only; otherwise a site starts on the grid region of the utility serving most of the place. All four published states have their own mix, so this changes nothing there today. `runoff.listed` is the filter for impairments a site's runoff can add to; it leaves out bacteria and mercury in fish, as the pages and the engine did with separate lists. `comparisons.wells_summary` says which aquifer most household wells draw from, with too few under 10 wells [A]. Michigan is the only state with well records. No number moves.

## Oct 31, 2026: public levels and verdicts in the package

`waterledger.levels` holds the bands behind what waterledger.org shows a reader (a water system's 2% and 10%, a plant's spare room at 10% and 50%, a small system, a plant near its design size, when a peak is worth saying, when sediment is "about as much") and the verdict comparing a reported figure with an estimate. These are this project's readings, marked [A]; only the withdrawal and Compact lines come from rules. They are published in `context.levels` so the pages read them. Northline's paid review keeps its own ratings and text.

`est.levels` uses full values and the pages rate the figures they show, so a figure rounded across a line can read differently: 9 of 952 well withdrawal levels and 94 of 9,520 spare-room levels checked, and none of the Compact levels or the verdicts on the 6 proposals with a reported figure. Wording stays with each page: the simple and detailed pages say "with the state" and "with EGLE" for the same line, which is left alone as a choice of words. The single-storm method was settled earlier (curve numbers, `runoff.storm_mg`); the private review's yearly and first-inch figures remain its own.

## Oct 31, 2026: a stable order for utilities tied on customers

`energy.ranked` orders a place's utilities by EIA customers in the state. Utilities reporting the same number, usually delivery-only ones reporting none, kept whatever order the territory data arrived in, and two builds a day apart swapped them at 158 places in Texas and one in Virginia, with the same utilities and shares. Ties now go to the larger share of the place, then the name. Share is the better first tie-break because it is the only other measure of how much of the place a utility covers, though HIFLD's whole-county territories overstate it; the name only makes the order repeatable.


## Nov 1, 2026: model 1.5, mass and energy balances

Working one hybrid hour by hand from the written equations matched the code, and showed the code's own books did not always balance. Andrew asked that the calculations follow a mass and energy balance, so each flow of water, heat and dissolved solids was audited, then held to closure by tests (`tests/test_balances.py`), for every design, at 100 parameter draws, from -25 to 40 C.

**Energy.** Before, heat rejected was load / SHR + chillers and facility power also counted pumps and fans, so the two could not be reconciled. Now, per kW of IT:

    facility power + outside air heat = heat rejected + heat rejection fans          whose heat goes straight to the exhaust air
    heat rejected = q + air handler fans + outside air heat + chillers + pumps       through the water or coil
    air loop load = q x air + air handler fans + outside air, sensible; liquid loop load = q x (1 - air); a third loop at 9 C carries the latent part [A]
    chiller = load x (1 - free) x (wet / COP_water + (1 - wet) / COP_air)
    tower flow m: m x cp x range = wet x (load + chiller + pumps + m x dP / eff)
    L/G <= (h_sat(hot water) - h_sat(wet-bulb)) / (cp x range), hot water = max(wet-bulb + approach + range, return - heat exchanger approach)

A balance does not by itself say all electricity becomes heat. Physics does: a data center stores almost nothing, so its electricity ends up as heat, and the balance asks where every kW comes from and goes. Electricity is also not the only energy crossing the boundary, which is why outside air is in the equation.

**Outside air, in place of the sensible heat ratio.** Lei and Masanet's Eq. 2 divides the load by a sensible heat ratio, 0.95-0.99, which adds 1-5% to the heat as the latent load of condensing moisture. Latent heat is real where moisture enters the building, but the ratio had no source for it. At 300 MW and 65% utilization, a ratio of 0.97 means about 56,000 gallons of condensate a day, every day, against about 79,000 for a hybrid's whole average-day water. Matching 0.97 on average would take about 34,000 cfm of outside air per MW in West Michigan, 7,200 in Austin and 4,800 in Houston, 16 to 110 times the 300 cfm/MW below. The air loop's water is also 18.7 C or warmer in every draw, above the 15 C indoor dew point limit, so those coils run dry.

The ratio is replaced by the air's own balance. Flow: 100-1,500 cfm per MW of IT capacity [A]. ASHRAE 62.1's area rate for computer rooms, 0.06 cfm/ft2 (2007 table, quoted secondhand at leeduser.buildinggreen.com/forum/data-center-outside-air-requirement), at about 5,000 ft2 per MW [A] gives 300; the ends are a bracket; no published flow for large campuses was found. The air leaves at the supply air temperature with humidity held between dew points of -9 and 15 C (ASHRAE TC 9.9's recommended range as secondary sources give it, not read directly: hvacengineering.ca/guides/ashrae-tc-9-9-thermal-guidelines-for-data-centers/). Above the limit a coil at 9 C [A] condenses the extra, and it goes back with the wastewater. Below it, humidifiers make up a share sampled from none to all [A], since some facilities no longer humidify (hvac.best/ashrae-tc-9-9/); they are taken as adiabatic [A], and their water is consumed. Heat = air flow x (enthalpy outside - enthalpy leaving). The sensible part is usually larger than the latent part and usually cools: about -1,050 kW against +57 kW at 300 MW and 300 cfm/MW in West Michigan, on a 30 C indoor assumption.

Water therefore closes as withdrawn + condensate = consumed + returned. Condensate comes from the air, not a water system. With reuse, it offsets water taken. Direct outside-air designs would use far more air and are not modeled. Moisture comes from the hour's relative humidity, passed through as `rh`: worked back from Stull's wet-bulb it is off by several times in cold, dry air, where humidifiers run.

Heat through walls and roofs is not counted. Roughly, 5,000 ft2 of roof per MW at U = 0.3 W/m2K and a 40 K sol-air difference [A] is about 0.6% of IT load in the sun, and less otherwise, and it runs the other way in winter.

The ratio's slot in the random stream is still drawn, so the other parameters keep their draws. Outside air has its own stream. Pump heat is added: pump work ends up in the water (about 2% of IT load at a tower in full use). The air handler fans' heat all goes to the air loop. CP_WATER is 4.1868 kJ/kg/K, the 1 BTU/lb/F the water terms use, so tower flow is one quantity in both equations.

The L/G cap comes from the air side of the tower's energy balance. Lei and Masanet's Table 3 gives L/G 0.2-4, but at hot, humid hours the air could not carry the tower's heat at the top of that range, leaving hotter than saturated at the hot water. The cap sets air flow where the sampled ratio is impossible. Only fan power changes. In cool weather the tower's water is held near the loop's return, not at the wet-bulb plus approach, so the cap does not bind there.

**Hybrid chillers.** They were always water-cooled, with the water's condenser temperature and COP, even at a wet share of zero, where the model evaporates nothing. About 1,340 hours a year in West Michigan (central parameters) ran a chiller that way. They now split by wet share. At a wet share of 0 a hybrid's heat and chiller are those of a dry design; at 1, those of towers.

**Water.** Three changes:

    drift = heat x wet / (8.34 x range) x drift share                               was all the heat in any hour with wet > 0
    blowdown + drift = evaporation / (cycles - 1)                                   solids in = solids out; was blowdown = evaporation / (cycles - 1), with drift on top

DOE FEMP's blowdown relation neglects drift. With it, makeup x solids = (blowdown + drift) x cycles x solids, so drift comes off blowdown, and withdrawn is evaporation x cycles / (cycles - 1) plus top-ups. Assist pads are unchanged: their evaporation already follows the air's energy balance and their bleed is a share of it.

**Lake-source.** Heat factor 1.05-1.17 (was 1.03-1.25, an estimate carried from model 1.3). It is IT, losses, lighting, air handler fans and pumps from the POWER ranges (5th to 95th percentile about 1.06-1.16), with no chillers or heat rejection fans because the lake water is colder than the loops [A]. All the electricity leaves in the water, so PUE equals the heat factor, and the estimates now report that instead of the region's cooling towers. Withdrawn equals returned at the pipe; the forced evaporation happens on the lake afterward, so the control volume for that balance is the lake. A lake-source campus's staff water comes from a water system, not the lake, and is not in the lake's withdrawal.

**Power plants.** Plant water factors are plant water over net generation (`power_water/README.md`). The plants generate what the campus uses plus what the lines lose, so water at power plants is now electricity / (1 - 0.05) x factor. EIA FAQ 105: U.S. T&D losses "averaged about 5%", 2018-2022. A campus on the transmission system may lose less [A]; the national figure is used because no campus-level one is published. A campus's share of a utility's load stays on sales, which are delivered electricity.

**Smaller.** Farmland sediment replaced the whole site's runoff load with field erosion, dropping the paved 2%. It now keeps that part. Reuse and lake annual totals used 365 days a year and the rest 365.25.

**Checked, nothing to change.** Staff water closes. Assist evaporation is the air-side energy balance. Lake flow x rho x cp x rise = heat. Runoff is a part of the rain, and the unit constants (0.226, 27,154 gal/ac-in, 8.34) agree. Chloride is 35.45/58.44 of salt. Blowdown solids are makeup x cycles.

**Measured** (per 100 MW of IT, 200 runs, 30 years of ERA5, p50 of cooling water, staff water excluded, 1.4 to 1.5):

| | West Michigan | Austin, TX | Houston, TX |
|---|---|---|---|
| Hybrid withdrawn, average day | 0.0240 to 0.0238 (-0.5%) | 0.1655 to 0.1643 (-0.8%) | 0.1500 to 0.1476 (-1.6%) |
| Hybrid withdrawn, peak day | 0.5120 to 0.5068 (-1.0%) | 0.7562 to 0.7436 (-1.7%) | 0.6577 to 0.6522 (-0.8%) |
| Hybrid annual PUE | 1.1148 to 1.1220 (+0.6%) | 1.1412 to 1.1498 (+0.7%) | 1.1438 to 1.1565 (+1.1%) |
| Towers withdrawn, average day | 0.6466 to 0.6275 (-3.0%) | 0.7146 to 0.6974 (-2.4%) | 0.7167 to 0.7034 (-1.9%) |
| Towers returned, average day | 0.1205 to 0.1119 (-7.1%) | 0.1316 to 0.1253 (-4.8%) | 0.1324 to 0.1273 (-3.9%) |
| Assist withdrawn, peak day | 0.3594 to 0.3525 (-1.9%) | 0.6989 to 0.6832 (-2.2%) | 0.5830 to 0.5752 (-1.3%) |
| Closed loop withdrawn, average day | 0.00004 to 0.00008 | 0.00004 to 0.00005 | 0.00004 to 0.00004 |
| Closed loop withdrawn, peak day | 0.00004 to 0.00057 | 0.00004 to 0.00036 | 0.00004 to 0.00026 |
| Condensate, average day | 0.00045 | 0.0022 | 0.0033 |
| Condensate, peak day | 0.0079 | 0.0085 | 0.0101 |

Staff and maintenance water is added to these, about 0.007 MGD at 300 MW, so closed loop's full estimate moves far less than these ratios. Southeast Michigan follows West Michigan. Midland, in dry West Texas, has condensate of 0.00037 on average, closer to Michigan than to Houston.

Water at power plants rises 5.3% from line losses, on top of any change in electricity.

**Still open, not balance errors.** Outside air's flow is a bracket until a campus figure is found. Peak-hour electricity reads the outside air per kW at average utilization. The peak-day water is at the run's average utilization while the hottest-hour electricity is at full capacity, so the two peaks describe different conditions. Farmland phosphorus adds soil-attached phosphorus to a runoff concentration that may already include some, which could double count. Reuse takes all blowdown back, with no brine stream for the dissolved solids. The ranges of an estimate add the model's and staff water's ends together, so p10 and p90 of withdrawn, consumed and returned do not add up, though each run does.

## Nov 1, 2026: model 1.6, from an independent review of model 1.5

An independent read of the 1.5 code found errors the balance tests could not see, because they close either way. Andrew approved all the fixes. His rule for the judgment calls: "when in doubt reasonable, accurate, reality based."

**The middle estimate.** Returned's middle was withdrawn p50 + condensate p50 - consumed p50. Medians do not add, and blowdown's skew from the cycles range makes that remainder 13% (towers, assist) to 23% (hybrid) above returned's own median. Withdrawn and returned now stay at their medians, and consumed is the remainder, `max(0, w + condensate - r)`, so the books close on the middle estimate. Consumed's middle now sits up to about 3% above its own median for towers. Its range is the model's own. Andrew chose which flow takes the remainder.

**Tower fans.** They ran at design L/G in every hour with evaporation, which overstated towers against closed loop. Now:

    design water = load / (cp x range); design potential = h_sat(25.6 C + approach + range) - h_sat(25.6 C)
    design air = design water / min(L/G, design potential / (cp x range))
    air share = (tower water / design water) x design potential / (h_sat(hot water) - h_sat(wet-bulb))
    tower fan = fan power at design air x clip(air share, 0.1, 1)^3 x (wet > 0)

The design point is the 78 F wet-bulb of the standard tower rating, 95/85/78 F [A]; a site's own differs by a few degrees. The air needed goes with the water's heat over Merkel's driving potential, saturated air at the hot water less saturated air at the wet-bulb, holding the design point's effectiveness. Fans follow the affinity law with a 10% floor, like the dry cooler fans. The hot water stays near the loop's return in cool weather, not at the wet-bulb. The review's trial, saturated air at the hot water, was an upper bound on the saving; this one takes the same air flow form with the effectiveness kept. Peak-hour power hardly moves, since a tower's fans are near design then.

**Losses to room air.** `q x (1 - air)` put a share of UPS, distribution and lighting losses on the liquid loop. That heat reaches the room's air whatever cools the computers: room = q - (1 - air), air load = room + air handler fans + outside air, liquid load = 1 - air. In rare bitter hours outside air can cool more than the air loop carries, and the rest comes off the liquid loop. Energy closes as before.

**Lake-source homes on the peak day** came from withdrawn, the water passing through. They now come from what the lake loses, like the average day.

**Septic.** Michigan's rules (Part 22: R 323.2210, 2211, 2216) are for sanitary sewage, and from model 1.5 the rule received condensate. That moved the rule's wording at 250, 400 and 500 MW for clean water that would not reasonably go to a drainfield. A septic estimate's flow now leaves it out, and it is assumed to go to a site drain or stormwater [A]. It stays in returned, so the books close. Closed loop to septic, Michigan's 8 regions, gallons a day as the page rounds them:

| MW | 1.4 | 1.5 | 1.6 |
|---|---|---|---|
| 25 | 2,000 | 2,200 | 2,000 |
| 50 | 2,400 | 2,500-2,700 | 2,400-2,500 |
| 100 | 3,200 | 3,500-3,800 | 3,200-3,300 |
| 200 | 4,700 | 5,300-5,900 | 4,700-4,800 |
| 250 | 5,500 | 6,200-6,900 | 5,500-5,600 |
| 300 | 6,200 | 7,100-7,900 | 6,200-6,300 |
| 400 | 7,800 | 8,900-10,000 | 7,700-7,800 |
| 500 | 9,000 | 11,000-13,000 | 9,000-10,000 |
| 600 | 11,000 | 13,000-14,000 | 10,000-11,000 |
| 1,000 | 17,000 | 20,000-24,000 | 17,000-18,000 |
| 1,500 | 25,000 | 29,000-33,000 | 25,000-26,000 |

The rule thresholds, 6,000 and 10,000 gallons a day, fall where they did in 1.4, except that one region reaches the permit at 500 MW after rounding.

**Upper case on the peak day.** The peak day is at each run's average utilization, 50-80% [A]. Hottest-hour electricity is at full capacity, so the two peaks describe different conditions. Andrew kept average utilization as the main number. The upper case, every computer at capacity all day, is `est.water.withdrawn_peak_full_capacity`: West Michigan, 300 MW, towers 2.36 to 3.60 MGD (+53%), hybrid 1.53 to 2.38 (+56%), assist 1.07 to 1.65 (+54%), closed loop unchanged. No page layout changes.

**Assessed or not assessed.** "No listing" read the same for a clean water and one the state never assessed. The snapshot's downstream path and site data now carry `a`, and `Reach.assessed` reaches the package, in every state.

**The water system a place is compared with.** The largest by population won at any overlap: Westerville, Ohio (its own system at 99.7% of the place) was set against Columbus at 0.8%. New rule [A]: a system covering at least half of the place (largest share if more than one); otherwise the largest by population among those covering at least 5%; otherwise the largest by population. Plain largest share was tested and rejected: it picks Four Way SUD over Lufkin for Angelina County, Texas, and small systems in many places. `comparisons.main_system` and `WQ.mainSystem` are held together by `engine.check_parity`, which compares the system chosen in every place in every state. Known limits: shares come from mapped boundaries, which overlap. Holland, Michigan goes to Holland Township Consolidated at 52% over Holland Board of Public Works at 44%, and Miami Township, Ohio to Cleves at 51% over Cincinnati at 46%. In sparsely served counties a small system over 5% can beat a city system under it: Wilbarger County, Texas goes to RRA Lockett over Vernon, and Greene County, Virginia to Mountain Lakes over the county's own system.

**Utility peaks.** EIA-861 has Duke Energy Ohio at a 914 MW summer peak against 2,252 MW of average load from its sales, which is impossible. A peak below the average load now counts as missing, in every state, and that comparison is left out (`waterledger_data.power.usable_peak`).

**Stated, not changed.**

- Assist control. The model runs pads at full effectiveness above the switch temperature. Holding the air only at the switch temperature would evaporate, on central parameters over ERA5 1995-2024: West Michigan 41% less on average and 8% less on the peak day; Columbus 33 and 4; Ashburn 26 and 2; Austin 13 and 4; Houston 12 and 3. The review's trial gave 42 and 19. The average agrees and the peak does not; its peak-day figure was not reproduced here. Controls are not published, so the higher estimate stands [A].
- Cycles of concentration, 3-7, against DOE FEMP BMP #10's two to four typical and six or more possible. No figure for large campuses is published. Withdrawn is evaporation x cycles / (cycles - 1), so at the middle of each range FEMP's typical range would take 1.5 / 1.25 = 20% more water, all of it blowdown. It is the second driver of tower water in the sensitivity analysis.
- Line losses at EIA's national 5% in every state. A campus on the transmission system may lose less [A].

**Checks rerun on 1.6.** Cooling towers, air-cooled computers, 300 draws, station weather 2005-2024, 5-95% PUE against Lei and Masanet's case 2: Houston 1.108-1.243 (1.099-1.250), McAllen 1.112-1.260, Fort Worth 1.099-1.224 (1.087-1.215), Lubbock 1.086-1.198 (1.080-1.192), Richmond 1.092-1.209 (1.084-1.202), Dulles 1.089-1.202, Columbus 1.087-1.198 (1.083-1.196), Cleveland 1.086-1.196, Las Vegas 1.082-1.192, Phoenix 1.089-1.204 (2B, 1.084-1.201). Closed loop over towers, medians: Cleveland +1.6%, Columbus +1.9%, Dulles +2.2%, Richmond +2.6%, Lubbock +4.1%, Houston +4.5%, Fort Worth +4.7%, McAllen +6.0%, Las Vegas +7.2%, Phoenix +8.4%. The methods pages' statements stand.

**Tests.** `tests/test_hand_values.py` has values worked by hand with their numbers written out, including a lake case. HFG halved, LATENT_KJ halved, KG_GAL = 1, the evaporative ratio coefficient x10, outside air flow x10 and lake latent heat /10 had passed everything but the golden files, and now fail. `test_water_balance` passed only because its weather was January, with no condensate, and now runs on weather that condenses.

**Data release.** 2026-11-01 was published twice, first with model 1.4 and then 1.5, against design 0003's rule. Snapshots now never change: see the design note. Packages before 3.8.1 read `latest`, frozen on model 1.5. A run of 3.7.1 on the 1.5 data reports model 1.5, with its wastewater middle leaving out condensate while its range includes it (Houston closed loop 0.0062 MGD, range 0.0062-0.0244); it still closes on what it reports. Michigan's manifest had `checks: null` because its writer hard-coded it: its three tests ran and passed, while the statewide `check-snapshot` never ran for Michigan. It now does.

## Nov 1, 2026: toward model 1.7, the cooling model's parameters and peak day

From the parameter audit of model 1.6 (Northline's `docs/research/parameter-ledger-cooling.md`) and the decisions Andrew approved for 3.9 (his rule: reasonable, accurate, reality based). The version moves when the groups are integrated. Measured below at 300 MW with staff water, 1995-2024 weather, 200 draws, seed 7, medians in MGD: West Michigan's Gaines cell on the Open-Meteo record; Cleveland, Dulles, Houston and Lubbock on stations. Each change was run on the one before it, in the order given here.

**Sampling.** Independent uniform draws are replaced by a Latin hypercube, seeded, with one sampler (`physics.sample_parameters`) behind the per-run loop, the ensembles and, with its own ranges, the lake. Lei and Masanet used 50 Latin hypercube samples. Each parameter has its own random stream keyed by name, so adding one leaves the rest alone, which is what made the later comparisons here paired. The old streams, kept so that earlier draws would not change, are gone.

Parameters describing one plant now move together: a well-built plant (UPS, distribution, fans, pumps, pressure drops, approaches, coil and chiller quality); one temperature design (supply air, air rise, water rise, tower range, which a plate exchanger ties together); and AI campuses (utilization, load factor, liquid share, liquid water temperature). Cycles of concentration is left out because it follows source water, a matter of place. Each group has a shared score; a member's rank order follows shared score + its own score with equal weights, which gives two members a rank correlation of about 0.5, and every parameter keeps one draw in each stratum (rank reordering, after Iman and Conover 1982). No published correlation exists, so 0.5 is an assumption [A], midway between independence and the comonotone bound the audit ran.

Staff water stays on its own uniform draws, as before.

Effect, almost entirely on bands and on noise from the old draws: towers withdrawn +0.5 to +1.6%; towers consumed +2.5%; returned +6%; annual PUE -0.1 to -1.0%, its band wider (Houston towers 1.088-1.196 to 1.073-1.228).

Convergence at n = 200, on the final parameters, 12 seeds, Gaines and Houston, cooling water alone at 300 MW; 95% half-width of each percentile as 2 standard deviations across seeds, Latin hypercube against independent draws of the same ranges:

| Output | p10 | p50 | p90 |
|---|---|---|---|
| Towers withdrawn, average | 1.7-2.8% (3.3-3.6%) | 1.9-2.1% (2.5-2.8%) | 2.3-2.6% (2.6-2.8%) |
| Towers withdrawn, peak day | 2.7-2.9% (3.8-4.1%) | 1.9-2.1% (2.8-2.9%) | 2.3-2.7% (3.3-3.6%) |
| Annual PUE, all three wet designs | 0.2-0.5% (0.6-0.8%) | 0.4-0.7% (0.6-1.1%) | 0.4-0.7% (0.7-1.2%) |
| Hybrid withdrawn, average | 21-60% (32-57%) | 5.8-11% (12-18%) | 3.8-4.6% (6.4-6.9%) |
| Hybrid withdrawn, peak day | 2.2-16% (9.9-18%) | 1.7-3.1% (5.0-5.5%) | 3.2% (4.1-5.2%) |
| Assist withdrawn, average | 25-66% (32-64%) | 7.7-16% (9.4-18%) | 6.5% (6.6-7.6%) |
| Assist withdrawn, peak day | 10-19% (13-24%) | 3.0-8.2% (5.8-7.9%) | 5.1-6.6% (5.7-6.6%) |

Towers and PUE have converged. Medians and upper ends of hybrid and assist are usable, at the widths shown. The low end of hybrid and assist averages has not converged: those are small numbers from a long tail of plants that hardly go wet, and the mean of 12 seeds sits +8% (hybrid) and +17% (assist) above a single 1,000-draw run in Gaines, against -3% and +3% in Houston. In Gaines they amount to about 0.01 MGD at 300 MW. The hypercube gains little there, since one tail is set by a few interacting parameters. It should be read as "near zero", or the published builds should use more draws. The count stays at 200 here; run time scales with it.

**Peak day (decision 1).** The headline peak day and the record day now run at average load / load factor, with the load factor 0.88-0.94 from EPRI (2026): 94% at a large hyperscale site, 88% at co-location sites. EPRI's pairs give 0.75 / 0.94 = 0.80 and 0.57 / 0.88 = 0.65 of capacity, against its measured peak utilization of 62-80%. Load factor is linked to utilization for that reason. The upper case stays: every computer at capacity all day, `withdrawn_peak_full_capacity`, now in the ensembles as well as the loop. Averages, months and years stay at average load. Loop top-ups and outside air go with capacity, so closed loop does not move. Hottest-hour electricity stays at full capacity, so the water and electricity peaks still describe different conditions, as stated in model 1.6. The lake has no peak day; its highest 30 days stay at average load. Effect on the peak day: towers +9.5 to +10.1%, hybrid +9.3 to +10.4%, assist +8.4 to +11.4%. Han et al.'s measured tower ratio of peak day to average, 2.21 at one zone, is still about 1.6 times the model's roughly 1.3-1.4. The model's towers remain flatter day to day than that zone.

**Cycles of concentration (decision 2).** 3-6, was 3-7. Lei and Masanet's Table 3, case 2, allows 3-15. The consumptive ratios in Han et al. (2026, Table 2), 0.72-0.91, are about 3.6-11 cycles, median about 4.5; ICPRB's 75% is 4. DOE FEMP BMP #10, cited for 3-7 until now, says two to four is typical and six or more possible, so it is lower than this range and is stated as such. Nothing is published for large campuses. The real limit is source water, which a later site input could carry. Effect: towers withdrawn +2.6 to +2.9%, returned +15%, consumed unchanged; hybrid withdrawn about +2.5%.

**Hybrid full-evaporation point.** Was 30-33 C in every state, which is West Michigan's design temperature, though its comment said the site's. Now each location's 0.4% design dry-bulb from its own hourly record, whatever that record is (`physics.design_dry_bulb`, so a station or a grid cell), +/-1.5 K [A]. The source patent has no such point, so the top of the ramp remains an assumption, tied now to something that differs by place: Gaines 31.0 C, Cleveland 32.2, Dulles 33.9, Houston 36.7, Lubbock 37.8. A run with a location's design temperature at or below its switch point still ramps over 1 K above the switch [A]. The value cannot be defaulted: hybrid raises an error without it, because a fixed default is how this error came about. Models that receive weather one hour at a time set `design_db`. Effect on hybrid withdrawn: Gaines +2.5%, Cleveland -9%, Dulles -22%, Houston -34%, Lubbock -36%; peak day +3.7%, -4.6%, -11%, -24%, -22%.

**Switch points (decision 3).** When a dry cooler goes wet is an operator's setting, not a property of the equipment: the patent has a controller threshold, and EVAPCO calls it a selection and control output. Drawn on its own, a site with 45 C liquid water could go wet at 21 C while one with 19 C air-loop water stayed dry to 28 C, running air-cooled chillers. So the setting is now tied to the loop:

    loop limit = air share x air loop water + (1 - air share) x liquid water - dry cooler approach
    air loop water = supply air + air rise - air rise / coil effectiveness
    switch point = loop limit + margin (-2 to +2 K [A]), held within 21.1-35.1 C

The limit is the dry-bulb where the dry coil can no longer hold loop supply. The margin covers operators who go wet early or trim with chillers longer. The bounds are the 70-95 F the patent gives for customer settings; applying them to assist is by analogy [A]. Assist and hybrid share one setting. The Uptime Institute 20 C citation is dropped: the audit could not find it in anything readable. A site can fix the setting with `switch_on`. Across the draws the limit runs 18.5 / 24.2 / 30.4 C (p10, p50, p90), the setting 21.1 / 24.2 / 30.6, with a quarter of draws at the 21.1 floor and under 1% at the top. Balances close as before, and the assist's air-side balance uses the new setting. Effect on withdrawn: hybrid +2 to +9%, assist +3 to +25% (largest in the coolest climates); peak day within -4.7 to +5.2%. Bands widen a lot: Gaines hybrid average 0.040-0.150 to 0.013-0.170, since a warm liquid loop may hardly go wet in Michigan and a cold air loop goes wet often.

**Hybrid peak by place.** With the two changes above a hybrid's median peak day is about the same everywhere, 1.7-1.8 MGD at 300 MW, because each location reaches full evaporation near its own hottest weather. That follows from the assumption that plants are sized to their climate. It should be stated when peak days are compared between climates.

**Evaporative ratio (decision 4).** Kept. LBNL (2024) and Lei and Masanet evaporate all the heat (Lei Eq. 5); this model uses the Rutberg et al. (2011) ratio as USGS SIR 2013-5188 does, so a share of the heat leaves as sensible heat in the air. Towers come out below those two sources: makeup, median, 1.58 L per IT kWh in Gaines, 1.60 Cleveland, 1.63 Dulles, 1.76 Houston, 1.67 Lubbock, against about 2.2 (Lei case 2, read off a figure, about +/-0.1; LBNL Fig. 4.4), which is 20-28% lower. Reasons: the air's own heat balance says not all the heat goes to evaporation, except in hot dry hours; USGS uses the same relation as an upper limit in cool months and models towers with evaporative ratios below 1; and no disclosed fleet reaches 2.2 (Han Table 2, 2024: consumed 1.13-1.36 against the model's 1.25-1.38 for all-tower sites, and those fleets are mixed). That is an argument, not a measurement: no site-level metered tower check exists. A known limit in the other direction: Rutberg has no humidity term and the ratio is capped at 1, so west Texas towers may run about 6% low annually and 10-14% low in hot dry hours, from a simple air-side bracket.

**Citations corrected.**

- Tower evaporative ratio: USGS's 5-15% (p. 24, Leung and Moore) and 15% added to the tower suite (p. 28). Its +/-18% for towers is consumption with heat error included (p. 29), and its 18% for the ratio itself is for water surfaces. The range, -0.10 to +0.05, stands.
- Loop volume: Vantage's 11.8 million gallons is out. It came from a TV tour of Sterling, Virginia, not Port Washington, and no capacity was given. Crusoe's text gives about 1.7 million gal for a typical system, without tying it to 200 MW in the text. The top of 12,000 gal/MW is marked [A]. A search found a Lake County, Illinois document said to give 3.2 million gal of flush and fill for a 200 MW building, about 16,000 gal/MW, but it refused automated reads, so it is not used and is worth reading by hand. No numbers change.
- EVAPCO's pad test is dated as presented, CTI, Feb 2019, and is a maker's own.
- Open-Meteo: the request sets no `models`, so best match applies, which combines IFS HRES (from 2017), ERA5 and ERA5-Land. It is now described that way in the models package. The source itself changes in the next release. The default time zone is the point's own rather than Detroit.

**Lake source.** The heat balance uses Ward's wind function, which USGS prints as an example (Eq. 14). USGS's own lake estimates used Webster and Sherman (1995), and it did not use functions that reach zero at no wind (p. 27). This is now stated as a departure. It is kept because winds are sampled at 5-15 mph, where USGS puts the spread between wind functions at about 12% (p. 28, at 4.5 mph). Webster and Sherman's coefficients are not in the USGS report and were not read. USGS's error for this ratio is now carried: 21% on the Great Lakes (p. 29), `evap_error` 0.79-1.21, so 1.0 at the center. Effect at 100 MW on Lake Michigan: forced evaporation 0.232 / 0.293 / 0.359 to 0.229 / 0.294 / 0.375 MGD, withdrawal 38.2 / 48.4 / 63.7 to 37.6 / 48.7 / 65.3 (the Latin hypercube only).

**Smaller.** Tower range 7.2-10.8 F, was 7-15, whose top had no source. Drift 0.005-0.02% of flow, was 0.0005-0.02%, whose low end was ten times under its citation. Together: towers withdrawn +0.2 to +0.3%, consumed +0.5 to +0.9%, returned -2.2%, annual PUE up to +0.3%, since a narrower range means more tower flow and warmer chiller condensers.

**UPS, not changed.** The narrowing to 95-99% was considered and not made. Lei and Masanet and LBNL both give 90-99%, ENERGY STAR's page gives 92-95% for new efficient units, and no measured campus figure was found. Fleet PUEs of 1.08-1.16 argue against 90% (it alone would give 1.11), which supports raising the floor, but nothing supports 95% as the number. It would lower annual PUE about 3% (Dulles towers 1.128 to 1.096) and take towers below LBNL's 1.12. It stays in Open, as a question for someone with measured data.

**Total effect, model 1.6 to this group's changes.** Medians, MGD at 300 MW, with staff water.

| Place | Design | Withdrawn | Consumed | Returned | Peak day | Annual PUE |
|---|---|---|---|---|---|---|
| MI Gaines | closed loop | 0.007 to 0.007 | 0.001 to 0.001 | 0.008 to 0.008 | 0.009 to 0.009 | 1.126 to 1.117 |
| | assist | 0.077 to 0.086 | 0.060 to 0.066 | 0.018 to 0.018 | 1.07 to 1.22 | 1.121 to 1.114 |
| | hybrid | 0.078 to 0.086 | 0.056 to 0.062 | 0.020 to 0.024 | 1.56 to 1.79 | 1.123 to 1.115 |
| | towers | 1.89 to 1.98 | 1.51 to 1.56 | 0.342 to 0.413 | 2.36 to 2.69 | 1.124 to 1.117 |
| OH Cleveland | closed loop | 0.007 to 0.007 | 0.001 to 0.001 | 0.008 to 0.008 | 0.009 to 0.009 | 1.130 to 1.120 |
| | assist | 0.100 to 0.111 | 0.079 to 0.085 | 0.022 to 0.023 | 1.19 to 1.37 | 1.126 to 1.118 |
| | hybrid | 0.105 to 0.102 | 0.078 to 0.075 | 0.025 to 0.027 | 1.62 to 1.72 | 1.128 to 1.118 |
| | towers | 1.92 to 2.00 | 1.53 to 1.58 | 0.347 to 0.418 | 2.38 to 2.71 | 1.125 to 1.118 |
| VA Dulles | closed loop | 0.007 to 0.007 | 0.001 to 0.001 | 0.009 to 0.009 | 0.008 to 0.008 | 1.139 to 1.128 |
| | assist | 0.163 to 0.175 | 0.130 to 0.137 | 0.033 to 0.033 | 1.56 to 1.72 | 1.130 to 1.124 |
| | hybrid | 0.183 to 0.155 | 0.141 to 0.120 | 0.042 to 0.038 | 1.85 to 1.84 | 1.131 to 1.124 |
| | towers | 1.96 to 2.04 | 1.56 to 1.61 | 0.356 to 0.427 | 2.44 to 2.78 | 1.127 to 1.120 |
| TX Houston | closed loop | 0.007 to 0.007 | 0.001 to 0.001 | 0.016 to 0.016 | 0.008 to 0.008 | 1.177 to 1.167 |
| | assist | 0.373 to 0.400 | 0.304 to 0.315 | 0.081 to 0.076 | 1.73 to 1.91 | 1.164 to 1.156 |
| | hybrid | 0.505 to 0.358 | 0.403 to 0.284 | 0.107 to 0.082 | 2.08 to 1.81 | 1.159 to 1.159 |
| | towers | 2.13 to 2.20 | 1.69 to 1.74 | 0.389 to 0.466 | 2.50 to 2.84 | 1.148 to 1.141 |
| TX Lubbock | closed loop | 0.007 to 0.007 | 0.001 to 0.001 | 0.007 to 0.007 | 0.008 to 0.008 | 1.152 to 1.144 |
| | assist | 0.352 to 0.362 | 0.287 to 0.296 | 0.067 to 0.065 | 2.01 to 2.19 | 1.133 to 1.128 |
| | hybrid | 0.352 to 0.239 | 0.276 to 0.187 | 0.071 to 0.053 | 2.05 to 1.81 | 1.132 to 1.132 |
| | towers | 2.00 to 2.08 | 1.59 to 1.65 | 0.362 to 0.434 | 2.42 to 2.75 | 1.125 to 1.118 |

**Against disclosed values.** Hybrid consumed, L per IT kWh, median (p10-p90): Dulles 0.093 (0.019-0.167) against Microsoft Virginia's projected 0.14 and Meta's fleet 0.19. Houston 0.219 (0.059-0.367) and Lubbock 0.147 (0.053-0.231) against Microsoft Texas's 0.25, where model 1.6 stood above it. Gaines 0.050 (0.005-0.104) against LBNL's 0.05-0.55. The medians now sit below the operators' figures rather than above them in Texas. Those disclosures are in the bands except Meta's fleet and, narrowly, Microsoft Texas at Lubbock. They are fleet or state figures with unknown design mixes, so this does not contradict the change, but it suggests the assumption of a plant sized to its climate may be on the low side. A metered hybrid or adiabatic site would settle it.

**Tests.** `tests/test_hand_values.py` adds the peak utilization, design dry-bulb, ramp, switch point with its bounds, assist water at a switch point and the lake's error, with numbers written out. `test_physics_properties.py` holds one draw per stratum, reproducibility and the linked rank correlations. Balance tests hold. The ensembles and the loop agree, the upper case included.
## Nov 1, 2026: power plants by water body, fresh and saline, coal and nuclear in every state (for model 1.7)

**The inputs were rebuilt.** The work folder behind `power_water/` isn't kept anywhere, and the audit could not rerun it. It was rebuilt from EIA's public files (2022-2024 cooling detail, EIA-860 2024, EIA-923 2022-2024, State Electricity Profiles, API plant and state generation), and `states.py`, `ba_compare.py`, `imports.py` and `combine.py` before any change reproduced the table exactly, including phi 0.45 and 0.60 and the import shares. `verify_table.py` matches every intensity in `grid_water_2022.csv`. EIA-930 was not fetched and `reconcile.py` was not rerun: its r values compare Siddik et al. with raw reports, which the cooling class does not touch, so r stands. The O and C columns in `recon_ba_2022_2024.csv` and the tables in `reconciliation.md` are from before this change.

**Decision (Andrew, Nov 1): classify plants by water body in every state.** EIA's code says how water moves through a plant, not where it comes from. A plant that draws from a built reservoir and returns the water to it is circulating the reservoir, and the reservoir is its cooling pond. That water isn't taken from a river, and counting it as once-through put North Anna's circulation in Virginia's withdrawn figure.

Rule, the same everywhere (`cooling_water_bodies.csv`): fresh water; a built reservoir; drawn from and returned to the same one; and not a river main stem, where the river passing through far exceeds the plant's flow (Sequoyah, Peach Bottom, Arkansas Nuclear One stay once-through). That last test is a reading of where the reservoir sits, not a computed flow ratio [A]. Such a plant takes pond class whatever its EIA code. The existing rule then applies: over 25,000 gal/MWh is circulation, replaced by Macknick et al. (2012) pond medians, and zero consumption is replaced likewise. Natural lakes and the Great Lakes stay once-through. Every once-through plant on a source named as a lake, reservoir, pond or canal, or with EIA code OC or a pond area, was reviewed: 69 plants, 27 of them reservoirs.

Checked against sources:
- North Anna. EIA-860 6_2 Cooling codes it ON, source and discharge Lake Anna, fresh. NRC NUREG-1437 Supplement 7 (2002), ch. 2: the lake was made in 1971 by damming the North Anna River as the plant's cooling source, and about 1.9 million gpm passes through the condensers to the Waste Heat Treatment Facility, a diked part of the lake. That flow is about 2,700 MGD; EIA's 871,586 Mgal in 2024 is about 2,380 MGD. So the audit's note holds, and the report is real circulation, not an error.
- Surry. EIA-860: ON, James River, brackish. NRC's subsequent license renewal review: once-through from the James River and back to it, about 3% of tidal flow, and the river brackish enough that the station uses wells for fresh water. It stays once-through, all saline.
- Michigan: none. Cook, Campbell, Monroe, Belle River and Dearborn draw on the Great Lakes and connecting waters; Greenwood and Midland were already pond class.
- Ohio: none. Ohio River and Lake Erie.
- Virginia: North Anna only.
- Texas: Parish, Sim Gideon, Lost Pines, Handley, Knox Lee, Miller, Mountain Creek, Olinger, Dansby and Ferguson join the pond plants (TWDB reservoir pages, cited row by row). TWDB's pages for Lake Arlington, Palo Pinto and Lavon don't mention cooling; those rest on EIA-860's source and discharge. EIA-860 names Lake Fayette for Ferguson, while LCRA and TWDB place it on Lake LBJ; the class is the same. Barney Davis and Cedar Bayou have EIA code OC and ponds, but draw saline bay water and stay once-through, saline.
- The other states' 16 reservoirs are by EIA-860 fields and name only. They are not published states; check them before those states are.

**Consumption moved more than expected, for a good reason.** Reservoir plants reporting zero consumption now take the pond median instead of the once-through one, which is the rule's plain result. North Anna goes from 269 to 610 gal/MWh and Virginia's state figure rises 23%. The energy balance supports it: a reactor at 33% efficiency rejects 2.03 MWh of heat per MWh sent out, 7.3 GJ. If three quarters leaves as evaporation, at 2.45 MJ/kg, that is 2,240 kg or 591 gallons. Once-through medians are lower because the heat goes to a much larger body of water, where the evaporation it causes is harder to attribute; they are left as they are.

**Fresh and saline.** The table now carries `withdrawn_fresh_l_per_kwh` and `withdrawn_saline_l_per_kwh`, which add to withdrawn. EIA water type by cooling system, Saline and Brackish together; Reclaimed and Other count as fresh, apart from Haynes and Scattergood (Pacific Ocean, typed Other). The split is the plant-based share in the state and its main balancing authority, weighted by imports, applied to the central value; there are no separate ranges. Reported saline plants stay saline; plants filled at tower medians count as fresh [A]. `PlantWater` and `PowerPlantWater` report both where the plants are known. Grid averages and new gas have no split, and grid averages stay as Siddik et al. published them, circulation included.

**A wider withdrawal range.** The shared error on Macknick-filled withdrawal used nuclear once-through consumption's spread, 0.35. Those plants are now nearly all reservoirs, and Table 3's nuclear pond range is 500-13,000 gal/MWh, so ln(13000/500)/4 = 0.81 [A]. Texas's range, 4.6-37.3 L/kWh, is wide because Texas's central value rests largely on those medians. Before, it looked narrower than the evidence is.

**Coal and nuclear options in every state** (`fuels.py`, `tables/state_fuel_water_2024.csv`, `energy.fuel_options`). Macknick Tables 2 and 3 for how the state's plants are cooled, medians and ends, weighted by 2024 generation: Michigan's existing method, now everyone's, with Michigan's values unchanged within a tenth of a percent. Medians rather than plant reports because a single report can swing a small state's option (Clover, in Virginia, reports 57 gal/MWh consumed through towers); the screened reports sit in the table as a check. A state without a fuel in 2024 has no option for it. Nuclear is the thirstiest option in all four states, so `thirstiest_power` now answers alike. The options' notes name no plant or water body, Michigan's included.

**Smaller items.**
- New gas note: the clause on Michigan's combined-cycle plants is gone; it was true only of Michigan and appeared everywhere.
- Wind and solar weight for a place with no plant-based figure: its own 2024 generation from EIA (Alaska 0.0593, Puerto Rico 0.6293), not Michigan's. A state with no generation record takes the U.S. share over the table, 0.327, the only value that favors no state. The factor is at most 5 gal/MWh, so this is about being right rather than about size.
- Michigan's utilities now carry a balancing authority and grid water, as other states' do. The snapshot's rule put everyone but Indiana Michigan Power in MISO; the service territory layer and EIA-861 also put Dowagiac, Midwest Energy Cooperative, Niles, Paw Paw, South Haven and Sturgis in PJM.
- Line losses stay at 5%: EIA FAQ 105 says what it was cited for. The biopower dry factor, 35 gal/MWh, is Macknick's biogas value, now marked [A]; it touches a negligible share.

**Measured.** Withdrawn and consumed at power plants, state mix, gal/MWh, and for a 300 MW campus on towers (217-221 MW average, losses included), MGD:

| State | Consumed gal/MWh | Withdrawn gal/MWh | Consumed MGD | Withdrawn MGD | Fresh / saline MGD |
|---|---|---|---|---|---|
| MI | 268 to 268 | 15,459 to 15,476 | 1.469 to 1.469 | 84.9 to 84.9 | 84.9 / 0 |
| OH | 279 to 280 | 6,425 to 6,261 | 1.531 to 1.537 | 35.3 to 34.4 | 32.3 / 2.0 |
| VA | 178 to 218 | 13,704 to 8,148 | 0.976 to 1.198 | 75.3 to 44.8 | 17.4 / 27.4 |
| TX | 202 to 206 | 5,074 to 3,446 | 1.129 to 1.150 | 28.4 to 19.3 | 12.2 / 7.0 |

Elsewhere, 17 states' withdrawn moves over 2%, led by West Virginia (-80%), South Carolina (-62%), North Carolina (-59%) and North Dakota (-36%); North Carolina's consumption rises most, 30%. The median state's consumption doesn't move.
## Nov 1, 2026: runoff, comparisons and defaults, for model 1.7

Measured at 300 MW, cooling towers, on the published snapshots; the rebuild at integration moves water and power on top of this. Sample places: Gaines charter township MI, Jerome Township OH, Loudoun County VA and Hays County TX (200 acres of farmland, as a township or county starts), and Grand Rapids, Columbus, Leesburg and Abilene (50 acres, built).

| 200 acres of farmland | MI | OH | VA | TX |
|---|---|---|---|---|
| Runoff today, million gallons a year | 12.4 to 39.3 | 13.1 to 41.4 | 14.1 to 44.6 | 11.7 to 36.9 |
| Runoff after | 91.3 to 105 | 96.2 to 111 | 104 to 119 | 85.9 to 98.8 |
| Sediment today, tons a year | 99 to 16.5 | 99 to 17.4 | 99 to 18.8 | 99 to 15.5 |
| Sediment after, typical wet ponds | 10.8 to 15.2 | 11.4 to 16.0 | 12.3 to 17.3 | 10.2 to 14.3 |
| Sediment after, no controls (new) | 47.5 | 50.1 | 54.0 | 44.7 |
| Sediment during construction | 20,000 to 228 | 20,000 to 240 | 20,000 to 259 | 20,000 to 214 |
| Phosphorus today, pounds a year | 107 to 168 | 108 to 177 | 110 to 191 | 105 to 158 |
| Phosphorus after, typical wet ponds | 70 to 168 | 74 to 177 | 80 to 191 | 66 to 158 |
| Phosphorus after, no controls (new) | 297 | 313 | 338 | 279 |
| Home, gallons a day | 300 to 173 | 300 to 158 | 300 to 216 | 300 to 240 |
| Homes, the campus's water | 6,298 to 10,922 | 6,443 to 12,221 | 6,513 to 9,053 | 7,109 to 8,885 |

**Runoff coefficients.** A pervious coefficient of 0.05 on every surface was the intercept of Schueler's site-scale regression, used as if it were a land cover's value. The Runoff Reduction technical memo (Hirschman, Collins and Schueler 2008, Table 4, the basis of Virginia's method) gives turf 0.15, 0.20, 0.22 and 0.25 on soil groups A to D and forest 0.02-0.05, and impervious 0.95. Decision: turf 0.20 and forest 0.03 (group B), by soil group later. Cropland isn't in the table. It keeps 0.20 [A], not a lawn value by accident but because row crops on group B have curve numbers of 78-81 against lawn's 61-69 (TR-55 Table 2-2), so they shed at least what a lawn does; tile drains take some of what would run off, which pulls the other way. Woods take forest's value, including where a reader means meadow (curve number 58). Built land's pervious part is turf. After against today falls from 7.4 to 2.7 times on farmland. The finished site's coefficient is 0.575 at half impervious, where Schueler's regression gives 0.50. Separately, the row crop curve number was 72, labeled row crops or meadow; TR-55 has 78 for straight row in good condition on group B, 81 poor, and 58 for meadow. It is now 78. Only Northline's engine reads it.

**Sediment on one basis.** Replaced the same day; see "sediment on a yield basis" below. Today's farmland was an assumed delivered soil loss of 0.5 tons an acre, which implied 2,730 mg/L in the old runoff, against the model's own 100 mg/L. The construction row was gross erosion, 100 tons an acre. Set side by side they gave 200 times, where EPA Fact Sheet 2.6 says 10 to 20. Today is now runoff x concentration for sediment and phosphorus alike, and the soil's phosphorus is no longer added on top of a concentration that already contains it. Construction needed the same basis, and the model has no construction concentration. It is farmland's times EPA's ratio, end for end: 50 x 10, 100 x 15 and 160 x 20, or 500, 1,500 and 3,200 mg/L, on bare ground at turf's coefficient [A]. So the ratio is used rather than checked; the independent check is the concentration itself. The Minnesota Stormwater Manual's TSS page is reported to put construction runoff above 1,000 mg/L; we read that only as a search excerpt, because the page refused automated requests, so it needs a reader's confirmation before it is cited. Gross erosion stays as its own row, `soil_moved`, 30, 100 and 200 tons an acre (EPA MM8 Table 8.1), with no today beside it.

What this does not settle. Farmland at 100 mg/L gives 0.08 tons an acre a year. The old assumption was 0.5, and U.S. cropland's sheet and rill erosion averages 2.67 before any delivery (NRI 2017, through secondary reports). Field-edge runoff is, in our judgment and without a citation here, often above MPCA's 50-160, so today's farmland sediment is probably low, which makes the campus look worse by comparison on sediment than a field-edge figure would. Construction at 1.1 tons an acre is 90 times below gross erosion. Both follow from the decision to use the model's own concentrations. A state-specific delivered rate (NRI Table 14, or RUSLE's R) would be the next step.

**Stormwater, both cases.** Every output now has the load with no controls and with typical wet ponds: rows `mud`, `mud_no_controls`, `p`, `p_no_controls`, each with `controls`. No state's rule is assumed to apply. 80% TSS is what wet ponds typically do, from the Center for Watershed Protection's national database (2000), as printed in SEMCOG 2008 Table 9.5, which also gives TP 51 and TN 33. It happens to be Michigan's standard too; that text stays in `controls.standard` for Michigan's pages. The BMP Database citation for 0.51 was wrong. Nitrogen was 0.26, cited to a BMP Database report nobody could open; it is now 0.33 from the same table as the other two, so all three removals have one source. No row reads nitrogen.

**Means for loads.** A load is concentration x water, so it needs the mean, and most of what was here were geometric means. For a lognormal, mean = median x sqrt(1 + COV^2). NSQD 1.1 (Maestre and Pitt 2005, Table 3) gives medians and COVs by land use across U.S. municipalities. Choices:

- Pavement has no NSQD category, since NSQD samples outfalls. Commercial, industrial and freeway outfalls are low, middle and high: TSS 96, 153 and 276; TP 0.34, 0.43 and 0.51; TN 2.9, 3.0 and 3.9. Marquette's parking lots are not used, which settles the 138 that included data USGS flags as unreliable. Their clean 110, as a mean at industrial's COV, is 208, inside the range. MPCA's commercial 75 falls below it.
- Roofs have no national source. Marquette's commercial roofs (24, 0.09, TKN 1.7 + NO 0.57) as means at NSQD commercial's COVs: 54, 0.14, 3.1. Low end MPCA's.
- Turf: MPCA's open space low, NSQD open space middle, mixed open space or open space's own COV high. TSS 21, 87, 147; TP 0.19, 0.46, 1.13; TN 1.5, 1.79, 2.38. Open space's TP COV, 3.5 on 68 events, reflects a few extreme values, so its middle uses mixed open space's 1.1 [A]. Marquette's lawns (TSS 262, TP 2.33) and Madison's (TP 2.67) are not used: source-area samples from residential lawns [A]. A campus with fertilized turf could run above this.
- Farmland: no national mean. TP's middle moves from STEPL's 0.3 to MPCA's review median 0.533, the value we could actually read, with 0.75 as a mean at COV 1 [A] for the high end. TSS stays MPCA's 50-160, which MPCA recommends no value from; 100 is its middle [A]. Woods stay MPCA's. TN stays STEPL's, unread.
- Built land's roofs and paving are the campus's mix, at the same roof share.

Check against what they were not fitted to, as a whole: the finished site with no controls runs 108 mg/L of TSS, between NSQD commercial's mean of 96 and industrial's 153, with 0.23 tons of sediment and 1.4 pounds of phosphorus an acre a year.

**A home's water.** EPA WaterSense's "more than 300 gallons" is an average family's, stated as such; it was being used as a home. A home is now the state's USGS 2015 water delivered to homes plus self-supplied domestic water, summed over counties, over the state's households in the same year (ACS 2015 1-year, table B11001): MI 173, OH 158, VA 216, TX 240. All 50 states and D.C. are in `waterledger_data.wateruse.HOUSEHOLDS_2015`, and any state's snapshot already carries the USGS layer, so a new state needs nothing else. It is indoors and outdoors, as USGS counts it, and for a state's average, not a place's. As a check, USGS's national domestic use is 77 gallons a person a day (Circular 1441), or about 190 a household. The Census API now needs a key, so the table was read from the Census Bureau's summary files; the table is in the package and nothing is fetched at run time. A percent of a system's connections moves with it, by the same ratio: Columbus 2.3 to 4.3%. Without a USGS layer, the figure falls back to EPA's and the comparison's basis says so.

**Michigan's rules on their own periods.** Part 327 defines a large quantity withdrawal over 30 days, and it was tested on the peak day. It is now tested on the highest month's average day, which the model already kept, with the peak-day reading beside it (`withdrawal_line_peak_day`, `withdrawal_period`). The permit line for hybrid cooling in West Michigan moves from 395 to 773 MW, and for towers from 256 to 273. The Compact's period is 90 days and it was tested on the annual average. No 90-day figure existed, so the models gained a statistic, `max_90day`, kept for water withdrawn and consumed; it needs the rebuild to appear in snapshots, and until then the Compact test stays on the average and says so (`great_lakes_period`). On the stored two years of West Michigan weather, the 90-day figure is 1.08 times the average for towers and 3.4 times for hybrid. Lake-source uses its highest month, which is no lower than any 90 days. With reuse on site, the highest month takes the share reuse saves on an average day [A].

A caution for the reader of the rule: EGLE's pages describe the thresholds by the capacity to withdraw, not what is used, and wells are sized for the peak. So the peak-day reading may well be the one a real application meets. The two are shown together for that reason.

**Withdrawal levels elsewhere.** Bands at 0.5 and 5 MGD were tried here and replaced the same day; see "The calculator is a what-if" below.

**Road salt, one method.** Michigan had 20-60 events by assumption, and elsewhere a multiplier of 0.6 fitted to bring Michigan's stations to that assumption. Michigan now uses the same method as the others: `runoff.salt_events`, the median winter's days with precipitation at 1 C or below, x 0.6, +/-50%, none below 2 days. The method is written to work on an ERA5 cell's hours too. The 0.6 has its own evidence now. A salting event is taken to be a day with measurable snow [A], and NOAA's 1991-2020 normal days with 0.1 in or more of snow over those days has a median of 0.62 across the 17 stations with normals in the four states (0.39-0.74), and 0.60 without Michigan's. That supports the ratio of days. It is not a measurement of what any parking lot's operator does, for which we found no national source; private lots may salt more often, including for frost, and freezing rain counts in neither figure. Michigan's regions: Ann Arbor 59 days, Kalamazoo 64, Grand Rapids 72, Lansing 71, Saginaw 64, Traverse City 89, Alpena 88, Hancock 119, or 35 to 71 events against 40. Marquette's airports report no precipitation in ISD-Lite, so Hancock, the nearest that does, stands for the Upper Peninsula. A July-June year now counts only with precipitation reported on half its days. Without this such a station read as no salt. A station reporting none is now an error. The sampled medians elsewhere did not move.

**Land default.** `kind == "city"` left out Ohio's villages and Virginia's and Texas's towns, so Leesburg, Virginia, started as 200 acres of farmland. Incorporated places now start at 50 acres built: Census's places layer other than census-designated places, through `Place.level` and `Place.incorporated`. New England's and New York's towns are county subdivisions and mostly rural, so they don't count. In the four snapshots, the places layer holds only cities, towns and villages. Michigan's kinds are unchanged. A very small incorporated town in West Texas now starts built, which is an assumption a reader can change.

**"Likely range" is the range across assumptions.** p10 and p90 of draws across parameter ranges we set are not a probability that the real value lies inside. Wording only.

## Nov 1, 2026: sediment on a yield basis

This replaces the concentration basis tried earlier today. Runoff x concentration gave farmland 0.08 tons an acre a year and construction 1.1. Those fail a reality test, because a concentration in runoff doesn't capture soil scoured off the ground: EPA's and USGS's measured construction yields are tens of tons an acre.

**Two bases, on purpose.** Today on soil (farmland, woods) and the construction years are yields: gross erosion x a delivery ratio. The finished site is runoff x concentration, because roofs, paving and established lawn aren't scouring. Built land today is also runoff x concentration, for the same reason. A comparison of today with the finished site therefore crosses bases, and it should be read as an order of magnitude. These are screening estimates: a study with site soils, slopes and sediment modeling would do better.

| 200 acres, 300 MW, sediment in tons a year | MI | OH | VA | TX |
|---|---|---|---|---|
| Today, original | 99 | 99 | 99 | 99 |
| Today, concentration basis (earlier today) | 16.5 | 17.4 | 18.8 | 15.5 |
| Today, yield | 106 | 141 | 156 | 130 |
| Finished, typical wet ponds | 15.2 | 16.0 | 17.3 | 14.3 |
| Finished, no controls | 47.5 | 50.1 | 54.0 | 44.7 |
| Construction year, no controls | 4,000 (600-13,200) | same | same | same |
| Construction year, sediment basins | 1,200 (36-7,656) | same | same | same |
| Soil moved, gross | 20,000 (6,000-40,000) | same | same | same |

**Farmland.** USDA NRCS's 2022 National Resources Inventory Summary Report, Table 15, gives sheet and rill erosion on cropland by state. Low is total cropland's median, middle its mean, high cultivated cropland's mean, because a load needs the mean: MI 0.58, 1.62, 1.88; OH 1.14, 2.16, 2.30; VA 1.10, 2.38, 3.56; TX 1.50, 1.99, 2.11; national 1.26, 2.67, 3.01. All 49 states in the table are in `runoff.CROPLAND_EROSION`, and a state not in it (Alaska, D.C.) takes the national row, not Michigan's. Wind erosion is not counted, which matters in West Texas. NRI's is one statewide rate, so a Texas place on the Blacklands and one on the High Plains read alike. Delivery is 0.2, 0.33 and 0.5 [A]: of what moves on a field, about a third leaves a site of a few hundred acres, the rest settling at field edges and in swales. The basis is area-based delivery tables: a USDA table (Stewart et al. 1978) has 0.33 at half a square mile, and an extension publication reports an agricultural figure of 25%, +/-15%. We read those only as a search excerpt of that publication, not the original. Michigan's middle comes to 0.53 tons an acre, close to the 0.5 assumed before, now with a source for the erosion and a stated ratio for the rest. Farmland phosphorus stays runoff x concentration, which holds its particulate part. The two aren't forced to agree: 0.53 tons at 0.04% phosphorus would carry 0.43 pounds an acre, against 0.77 from the concentration.

**Woods.** A yield as well, so it is on the same basis as farmland: EPA MM8 Table 8.1 gives natural rates from forests of 0.01-1.0 tons an acre (Washington), and under 0.5 in Franklin County, Florida. Its geometric middle of 0.1 [A] x the same delivery gives 0.002, 0.033 and 0.5. Runoff x concentration would have given 0.008, at the bottom of that range. The 0.5 high end is wide, and is left wide.

**Construction.** Gross erosion stays EPA MM8 Table 8.1's Wisconsin range, 30, 100 and 200 tons an acre a year, kept as `soil_moved`. Delivery for one year of disturbance is 0.1, 0.2 and 0.33 [A], giving 3, 20 and 66 tons an acre, or 600, 4,000 and 13,200 tons on 200 acres. The middle is below a field's delivery because a site isn't all bare all year, and it was set against measured yields, so it is partly a fit:

- Helsel 1985 (USGS WRI 84-4336, abstract read): 9,580-15,700 tons a square mile a year from an active highway construction area in Columbus, or 15.0-24.5 an acre. The middle is inside.
- Lee and Ziegler 2010 (USGS SIR 2010-5128, abstract read): 14.5 and 19.1 tons an acre with extensive controls, on erodible, steep ground; historic sites without controls 3.6-219. Our range is inside that except its low end, 3, just below 3.6. Our 6 tons an acre with basins runs below their measured 14.5-19, so the with-basin figure may be low.
- EPA MM8 Table 8.1: Franklin County, Florida, 30 tons an acre construction against 1.4 tilled and under 0.5 forest; Washington, D.C., 35-45; Anacostia 7.2-100.8. All read.
- Daniel et al. 1979 (about 8.6 an acre, Wisconsin) and USGS 1978's 60-80% reduction by controls were read only as search excerpts and are not relied on.

Against EPA's 10-20 times farmland: 37 in Michigan, 28 Ohio, 25 Virginia, 30 Texas, 23 on national rates; 21 in Franklin County's own figures. So the middle is above EPA's ratio. We did not force it. Bringing it inside would take 5-11 tons an acre in Michigan, under most readable measurements. EPA's ratio is from 1991 and compares with cropland erosion that was then higher than NRI's now (national 3.89 in 1982, 2.67 in 2022), and it is stated for gross erosion, where we get 37-62. The construction figure is the same in every state and doesn't follow rainfall, which is a limit of a single range from Wisconsin. A later version could scale by RUSLE's R.

**Sediment basins.** EPA MM8 Table 8.5 gives an average of 70% TSS removal, range 42-100%. We use 42, 70 and 94 (the table's perforated risers), since 100% is not a planning value [A], and take the whole site as draining to basins [A]. The row is `build_basin`.

**Removed.** The construction concentration, its bare-ground coefficient and the ratio-to-farmland setting.

## Nov 1, 2026: the calculator is a what-if

Estimates stay true to the physics, limits never change a number, and context tells people what to look out for. `tests/test_runoff_by_hand.py` runs Michigan and Ohio with every line and band pushed to both extremes and finds every estimated value unchanged.

**Where a state's rules aren't reviewed.** Michigan's lines were first used under other names, then neutral bands at 0.5 and 5 MGD. Both were lines we made up, and a reader takes "high" as a finding. Now there is no level for well pumping. `est.levels` gives the number (`withdrawal_mgd`, `withdrawal_peak_day_mgd`), the public supply of about how many people (`withdrawal_people`, at 138 gallons a person a day: USGS Circular 1441, 39,000 Mgal/d to 283 million people, which includes businesses and losses in the public supply), and `withdrawal_note`. At 300 MW of towers on wells, Jerome Township's 1.93 MGD reads as about 14,000 people. The national figure is used in every state; it is a comparison, not a rule.

**Where rules are reviewed (Michigan).** The legal lines stay. `withdrawal_flag` and `withdrawal_flag_peak_day` hold "permit", "zone_c" or nothing, on the rule's own period and on the peak day, with `withdrawal_flag_note` saying the estimated need exceeds the line and what follows. Zone C's line applies only in a Zone C area, and the package doesn't know a site's zone, so the note says so. EGLE's wording of those lines was read through search excerpts of its pages; the statute's Zone C clause was not found in the excerpt of MCL 324.32723 we read, and needs checking.

**Thresholds with no source, listed and not changed.** In `levels.py`: a water system's 2% and 10%; a plant's spare room at 10% and 50%; a small system at 5,000 connections or a quarter of them at peak; a plant near its size at 85%; a peak worth saying at 1.15; sediment "about as much" within 0.8-1.25; the verdict's "about the same" within 1.15. In `comparisons.py`: the main water system at 50% and 5% of the place; household wells at 10 before saying anything; the 50-acre built and 200-acre farmland starts. Elsewhere, affecting a default choice and so which numbers are shown: `SEWER_KM`, 10 km; a plant's 40 km and 0.5 MGD; and the rule that sends blowdown away from a plant whose spare room it exceeds. All are marked [A], and none alters the physics. The levels read as findings the way the withdrawal bands did, so the same question applies to them. The defaults are starting choices a reader can change, and they do change `to_sewer`.
## Nov 1, 2026: parity data, for model 1.7

Michigan came first, so several rules were written for it and others grew up separately in the national tier. Each is now one rule in every state, Michigan included. All measured against the published snapshots; nothing here moves until the states are rebuilt.

**Station records.** Two screens, the same everywhere (`waterledger_data.climate`).

A year counts only with 85% of its hours observed, the share the whole record already had to reach [A]. Years below it were being filled from the station's own means, which adds years of nothing but average weather and lowers the 1-in-10 peak's sample. Left out: Fort Worth NAS 1998-2006 and 2022 (10 years), Cotulla 1995-2000 and 2002 (7), Kimble County 1996-1999, 2001 and 2002 (6; 1997 is 2% observed), McAllen 1996 (1). Every station keeps at least 20 years.

An hour's temperature is suspect more than 10 C above the 99th percentile or 12 C below the 1st percentile of its month and hour, or more than 8 C from both hours beside it the same way [A]. It is removed unless one of the three nearest long-record stations within 150 km reported within 8 C in that hour or those beside it. The check against neighbors is what keeps real records. Margins alone would have removed Portland and Seattle in June 2021, more than 12 C past their 99th percentiles; with it, Portland keeps 46.1 C, Seattle 41.7 C and Phoenix 48.9 C. Reinstating tentative flags from neighbors follows HadISD (Dunn et al. 2012, Climate of the Past 8, tests 9 and 10), though HadISD's thresholds come from each station's distribution, not fixed margins. Removed: Abilene 5 hours (50.0 C at midnight in April 2022), Dayton 2, Kimble 2 (48.3 C in May 2024), Winkler 2, Dulles 1, Tri-State 1 (40.6 C in April 2002), McAllen 1 (-33.9 C), Victoria 1. Fort Worth's 53.9 C goes with its year. Cotulla's 46.7 C in June 2023 stays. Cotulla's 3.9 C on April 7, 2007, a likely real front, stays because its neighbors agree. A reading can still pass that is wrong and not extreme: Cleveland's 38.3 C on September 26, 2017 is one we suspect.

Dew point goes with the temperature where a report is removed, and on its own more than 20 C below its 1st percentile or as a one-hour spike [A]. Its low margin is wide because real dry air runs far from normal (Lubbock and Abilene, June 9, 2020). 1 to 7 hours a station.

Effect, same draws (40) before and after, at each station on its own: towers' water within 0.5%. Fort Worth hybrid +1.9% and assist +2.1% on average; Kimble +2.4% and +2.7%; Cotulla +0.6% and +1.1%, its hybrid peak day +4.6%; McAllen under 0.3%. Stations losing only hours move under 0.15%. Michigan's weather is ERA5, which has neither gaps nor sensor faults; the screens apply to NOAA station records wherever they are used. Each division's `screen` records what was removed.

**Local standard time.** ERA5 weather was asked for in Detroit's time zone at any place. Now UTC, moved to local standard time by longitude, the rule the station records already use, and trimmed to whole local days: `round(lon / 15)`. So Michigan's regions move from UTC-5 to UTC-6, and day boundaries move an hour. At West Michigan, 12 draws: averages within 0.01%; peak day towers -0.02%, closed loop -0.3%, assist +0.3%, hybrid -1.4%. Cached weather files are not reused, as their times differ, so a rebuild downloads Michigan's eight regions again.

**Great Lakes.** `waterledger_data.greatlakes`: the nearest Great Lake or Lake St. Clair within 5 km of a place's boundary, by distance between polygons, in every state (Census boundaries; Natural Earth 1:50m). Michigan measured between the vertices of the two outlines, which missed places on the shore: Sanilac township, 0 km, was not counted. Places on a lake: OH 85, WI 130, IN 29, IL 32, NY 90, PA 13, MN 19; MI 312 to 325 (13 gain, none lose, 7 change lake where two meet: Sault Ste. Marie from Superior to Huron, both at 0 km by this outline, tie to the first by name). TX, VA and AZ none, as expected. These states get `great_lake`, the Compact's level as far as `levels.py` applies it, and lake-source cooling (`national.climate.lake_source`, `lake.run_lake` on GLERL's daily long-term temperatures). GLERL has all five lakes. Lake Ontario is new to the model. Lake St. Clair still uses Erie's temperatures. Lake water and lake-source cooling are refused away from a shore by one rule everywhere (`scenario.check_lake`).

`Receiving.great_lakes_basin` is new: the main watershed is in HUC region 04. The Compact covers the basin, not the shore (Akron is in it, Columbus is not), and `levels.py` tests only the shore. Left for that file's owners.

**Nearest water system.** From the place's point to the edge of the sizable system's service area, in every state (`supply.nearest_sizable`). Michigan measured to the middle of a neighboring place a quarter or more covered by the system, which depends on how large that place is and ignores where the pipes stop. We use the place's point because the campus's place within it isn't known. Michigan, of 1,071 places with no system mapped: 312 change system, median distance -3.4 km, 152 gain the 10 km reach, none lose it (221 to 373). Closed loop's starting source moves to the public system at those 152. EPA's boundaries bring oddities: Armada township now finds Center Line at 0.8 km, which reads as a mapped fragment of a service area.

A system on under 5% of a place was enough in the national tier to count as there, and Michigan's data starts at 5%. Now 5% everywhere (`supply.SERVES_SHARE`) [A]. Such a system stays listed, but the place counts as having none. Starting source for towers and hybrid moves to wells at OH 433, VA 57, TX 55 places; closed loop at OH 112, VA 20, TX 25; sewer no longer assumed at OH 160, VA 32, TX 24. Michigan's shares come from 24 sampled points and the others' from areas, which is left as is.

**Sewer plants.** A plant in EPA's 2022 survey stays unless there is positive evidence it isn't a running plant, in every state (`wastewater.plants`, now Michigan's too). A terminated or missing permit is not that evidence: permits get renumbered and moved between general and individual permits. Otsego, Michigan has MI0023744 terminated and MI0060260 effective; Au Gres, Dryden, Homer, Elk Rapids and others are the same, found by ECHO's records within about 1.5 miles of the plant. Such a live permit now takes over, with its flow.

Left out [A]: records naming themselves a capital project or only a collection system (Austin's "5 Year CIP", 152 MGD; East China and Hartland Township, Michigan, "CS", whose permits are MS4 stormwater); and plants of 0.5 MGD or more whose permits are all terminated or gone from ECHO, with no live sewer permit nearby, and a live plant at least as large in the survey's city to have taken the flow (Austin's Govalle; Chesapeake-Elizabeth, Virginia Beach). The survey's city is a mailing city, so smaller plants and those naming their own township aren't asked this: Sand Lake mails from Grand Rapids, and Hamburg Township from Whitmore Lake. A record with no permit stays, as Kalkaska's and White Cloud's do. So some unbuilt or closed plants will remain, mostly in Texas, where 193 survey records have no permit. ECHO's "Expired" is not closed (Cincinnati's Mill Creek, 221 MGD).

The earlier national rule kept only plants with a live NPDES permit on ECHO's list of public plants. OH 664 to 839 plants (first plant changes at 234 places, 10 km reach at 104), VA 217 to 238 (14, 7), TX 1,059 to 1,456 (343, 229; 125 change whether a plant is within 40 km), MI 393 to 392 (26, 9, with the distance below). Michigan's distance was map units fixed at cos 45, about 5% short east to west at 42 N. Now great circle, which alone moves the first plant at 10 places and the reach at 8. At most ten plants listed everywhere.

**Option names.** The state's own power mix is `state_mix` everywhere. `mi_mix` still works in `Site(power=...)` and `est.power_plants[...]`.

**Land and golf.** National estimates fill in acres and land before as Michigan's do (`scenario.land_default`; the numbers don't change, as `comparisons.py` used the same defaults). A state with no golf figure takes GCSAA's 2020 median for its agronomic region, labeled, from the Phase III report: North Central 40.5 acre-feet a year, Northeast 29.0, Pacific 68.4, Southeast 111.1, Southwest 375.7, Transition 38.5, Upper West/Mountain 163.2; national 66.3 for Alaska and Hawaii. 325,851 gallons an acre-foot, over 365 days. The regions cross state lines, so each state takes the one holding most of it, read from the report's map [A].

**Michigan's gaps.** Downstream paths continue past the state line through the tracer: 43 reaches added, 35 with listings; 480 of 1,541 places get a longer path (Saint Joseph River through Indiana and Ohio, Lake Erie to the Niagara). USGS's county water use sits beside EGLE's. Michigan's snapshot reaches carry assessed flags.

**Labeled.** `not_covered` on a context category names what Water Ledger has no data for yet: household wells and coldwater streams outside Michigan, and state rules everywhere, as `Jurisdiction.rules` is empty in Michigan too.

**Snapshots.** JSON files are written with sorted keys. The cause of Virginia's two receiving.json files with different hashes was `_downstream` building `reaches` through a set of strings, whose order differs between Python runs.

**Tests.** `tests/test_state_end_to_end.py` runs any state from `WATERLEDGER_TEST_STATE` with nothing hand-listed and no other state's data, and build-state's check step now runs it. On the published OH, MI and TX snapshots it takes seconds.

## Nov 1, 2026: 400 draws

Each location now runs 400 Latin hypercube draws, up from 200 (`physics.DRAWS`), set by Andrew. At 200, with 12 seeds, the 95% half-width was 2-3% on towers and under 1% on PUE, but 6-16% on the hybrid and assist average medians, and 21-66% on their low ends, which are about 0.01 MGD. Error falls with the square root of the draws, so 400 should cut that noise by about 30%. It doubles the cooling compute on every build. The convergence check is to be rerun at 400 and reported here.
**Very small water systems.** The main system (`main_system`) is sometimes a very small one that covers a small part of the place, such as a mobile home park inside a township: Riverboat Bend Trailer Park at Kenefick, Texas (40 connections, 15% of the town), or a single-connection system at 0.7% of a township in Ohio. A campus as a percent of those connections reads as thousands of percent and says nothing about supply. Where the main system has under 100 connections and covers under half of the place [A], the comparison now gives no percent and says a campus would need a larger supply (`comparisons.tiny_system`). Both limits are judgment. 100 connections is roughly 300 people, inside EPA's very small class (25 to 500 people), and half is the share that already makes a system the place's main one. This applies at 75 places: 13 in Michigan, 40 in Ohio, 6 in Virginia, 16 in Texas. In 69 of them every mapped system is that small. In the other 6 a larger system is mapped at a small share of the place (Martin County, Texas: Midland at 0.9%), and the text says so, because "the only mapped systems" would be false there. A small town's own system keeps its percent, with the existing wording: Dodson, Texas has 48 connections covering 99.8% of the town. Which system is main is unchanged. A rule using connections among systems covering at least 25% was tested on all four states; it fixed Holland, Michigan and Miami Township, Ohio, but broke Kentwood, Michigan, Boones Mill and New Castle, Virginia, and Live Oak, Texas, because EPA's service areas overlap. The page names the system it uses, so a reader can see the choice.

## Nov 2, 2026: integrating model 1.7

Finishing the merged groups' work. Numbers are at 300 MW where they move at all.

**Michigan's parameter sources.** `PARAM_SOURCES` in `states/mi/build.py` now has one entry per parameter in `physics` and no others, which a test holds. Cycles cite Lei and Masanet's preprint and Han et al., with FEMP's lower typical range, two to four, stated in FEMP's citation. Loop volume cites Crusoe's post, whose text gives about 1,700,000 gallons for a typical fill; Lowell's report was cited there by mistake and stays only as a validation check. Drift adds EPA AP-42 13.4, read through secondary copies because EPA's site refuses automated requests. Load factor, the switch margin, the hybrid's offset and the maintenance terms are added; `assist_on`, `hybrid_on` and `hybrid_full` are gone. Hermantown's slides and Trane's DC-WPR004A are named in `physics.SOURCES` but have no source entry: no address for either was found, and Trane's paper was not located when we looked again today, so it rests on the audit's reading. The Uptime Institute, 2017 NRI and BMP Database entries are removed, as nothing cites them now. EVAPCO is dated as presented. USGS's county use, cited for a home's water, had no entry and has one.

**A patent citation corrected.** The switch point's comments and the section above say US 12,426,214 B1 has the customer set the threshold. The patent's text, read in full today, does not use the word customer. It describes a controller that goes to wet mode above a second threshold, in embodiments 70-95 F, for example 82 F. So it supports the bounds and the example; it doesn't say who sets them. That a setting is the operator's rests on EVAPCO and on the audit's reading of Trane. No number changes.

**Validation wording.** The towers check said the model was within LBNL's published range. At model 1.7 West Michigan's makeup is 1.42-1.81 L per IT kWh, median 1.59, against LBNL's roughly 1.75-2.75, so most of the band is below it. The reading now says so and gives the reason (decision 4). "Likely" gives way to the range across assumptions (decision 12). The home's figure has one definition in the file; EPA's 300 gallons appears only as `epa_family_gpd`, a noted comparison.

**Sensitivity script.** `docs/methods/sensitivity/sensitivity.py` raised an error on hybrid, which has no default design dry-bulb. Runs now go through `physics.for_location`. Its peak day is the package's, average load over the load factor (decision 1), with every computer at capacity as a separate output, `withdrawn_peak_full_capacity`. Its check against `cooling.daily_stats` covers both. Inputs stay independent, while the package links some parameters: Sobol' indices need independent inputs, so the indices read as each parameter's own effect. The stored CSVs are model 1.6 until the full run at release; a `--quick` run was used to check the script.

**Land default.** `scenario.land_default` is now the only copy, and it takes whether the place is incorporated. The merge had left two: `comparisons` tested `Place.incorporated`, while the national provider called `land_default(place.kind)`, which tested for `"city"`, and filled in the site before `comparisons` saw it. So the fix recorded on Nov 1 did not reach national estimates: Leesburg, Virginia, still started on 200 acres of farmland, and it now starts on 50 built, like Ohio's villages and Texas's towns. Michigan's starts don't move, since its incorporated places are all cities.

**The Compact follows the basin.** `levels.site_levels` read the Compact's 5 MGD only for a place within 5 km of a lake. The Compact covers the basin, so it now reads for a place on a lake or with `great_lakes_basin` (main watershed in HUC region 04; Akron yes, Columbus no), and `great_lakes_where` says which. The main watershed stands for the place, and it says nothing about where a water supplier's water comes from. The line is the Compact's own; no threshold is added, and no estimate moves (decision 13).

**What the weather is called.** Nov 1 corrected the models package. The same label stood in the data package, `site.estimate`, Michigan's source list and snapshot manifest, the READMEs and the briefs' script: "ERA5" for a request that names no model, so that Open-Meteo's best match applies. Its documentation says that combines ERA5, ERA5-Land and, from 2017, IFS HRES. These now say that. `weather="local"` is described as the nearest point on that record: Gaines's request answers at 42.85 N, 85.47 W. The source's id stays `era5` so links to it keep working. Dated notes (design 0001 and 0002, `national-tier-notes.md`, `station-distance-check.md`, older entries here, the changelog's past releases) stay as written, and should be read this way. ERA5 proper is the next release.

**Stable utility order.** A place's utilities in `energy.json` came from `sort_values("share")`, whose order among ties isn't stable, and ties are common: territories overlap, so several utilities can cover all of a place. A tie now goes to the lower EIA id, then the name (`energy.in_order`), in every state, cached or fresh. The order shown to a reader was already fixed by `energy.ranked`. Snapshot files keep their sorted keys through the one `_write`, which Michigan's writer shares; both are tested. No number moves.

**A second water system.** Where another system covers at least a quarter of the place, the comparison names it (`second_system`, `second_system_share`; `comparisons.second_system`). A quarter is judgment [A]; it is the share at which a campus's site is reasonably likely to fall in that system's area. The rule for the main system is unchanged, and the percent is still the main system's. Because EPA's areas overlap, two systems can cover the same ground, and the field says only that the system is mapped there. It is a way to show a reader the choice that the main-system rule makes, as with Kentwood and Holland above.

**Blowdown's cycles.** `runoff.PARAMS["blowdown"]` still had 3, 5 and 7 cycles when the cooling model went to 3-6 (decision 2). It now has 3, 4.5 and 6, held to the cooling model by a test. On lake makeup, dissolved solids go from 510 / 850 / 1,190 mg/L to 510 / 765 / 1,020; on groundwater, from 1,200 / 2,000 / 2,800 to 1,200 / 1,800 / 2,400. Makeup's 170 and 400 mg/L have no source and are now marked [A]. Only Northline's screen and Michigan's pages read this; no state's estimate does.

**Michigan leftovers, searched.** We searched the packages for Michigan, MI, Detroit, EGLE, Part 327, America/, mi_mix, Great Lakes and the state's place names, then read each hit in shared code. No Michigan value was found reaching another state's number. Stated now: the Michigan rule values in `runoff.PARAMS` (construction permits, Rule 57's chloride, the coldwater limit, Rule 60's phosphorus limit) are marked as Michigan's, and no calculation reads them. Staff and maintenance water's share lost comes from a coefficient for the Great Lakes Basin and climatically similar areas; using it in Texas is an assumption [A], and at 300 MW all of that water is about 7,000 gallons a day, of which about 900 is lost. Left on purpose: `levels.PERMIT_NOTES` and `scenario.septic_rule` are Michigan's and read only where rules are reviewed or by Northline's text; `POWER_ALIASES` keeps `mi_mix` working because the published Michigan data and the site still use that name; `waterledger_data.power`, `waters` and `places` are Michigan's builders, with national callers using only their state-neutral helpers. Shared comments that name Michigan as history or as an example stay.

**Convergence at 400.** The check from Nov 1, at `physics.DRAWS`: 12 seeds, Gaines and Houston, cooling water alone at 300 MW; 95% half-width of each percentile as 2 standard deviations across seeds, Gaines then Houston.

| Output | p10 | p50 | p90 |
|---|---|---|---|
| Towers withdrawn, average | 1.9, 2.4% | 1.1, 1.3% | 1.9, 2.0% |
| Towers consumed, average | 1.6, 1.8% | 1.1, 1.3% | 1.4, 1.6% |
| Towers withdrawn, peak day | 2.6, 2.8% | 1.3, 1.2% | 1.7, 1.5% |
| Annual PUE, all designs | 0.2-0.5% | 0.4-0.5% | 0.5-0.9% |
| Hybrid withdrawn, average | 42, 16% | 10, 5.7% | 4.3, 4.5% |
| Hybrid consumed, average | 43, 18% | 8.4, 6.4% | 2.7, 3.3% |
| Hybrid withdrawn, peak day | 9.6, 3.9% | 2.1, 1.5% | 3.5, 3.6% |
| Assist withdrawn, average | 42, 18% | 9.1, 5.1% | 6.6, 5.3% |
| Assist consumed, average | 40, 17% | 12, 5.2% | 5.6, 5.6% |
| Assist withdrawn, peak day | 11, 5.6% | 3.8, 2.4% | 4.4, 4.2% |
| Closed loop, cooling water, average | 8.3, 6.9% | 5.5, 4.1% | 3.1, 4.0% |

Towers and PUE meet 1-2% at the median and upper end, with towers' low end a little over on the peak day. Hybrid and assist do not: their average day medians are good to 5-12%, their upper ends and peak-day medians to 2-7%, and their low ends not at all in a cool climate. Against one run of 1,000 draws, the mean of the 12 seeds runs +15% (hybrid) and +22% (assist) at Gaines's low end, about 0.01 MGD, and within 1.5% at the medians. So those low ends should read as near zero, and more draws won't soon change that: going from 200 to 400 moved Gaines's hybrid median from about 11% to 10%. A few interacting parameters set that tail.

Closed loop's headline is nearly all staff water, and that is the weaker number here. Staff water stays on plain uniform draws, which are not a hypercube: 8.5, 4.8 and 3.9% at p10, p50 and p90 across 12 seeds. Seed 13's median at 400 is 6,646 gallons a day against 6,888 over 100,000, 3.5% low, so 300 MW of closed loop reads 6,900 where about 7,150 is the long-run figure. Moving staff water to the same sampler would likely close most of this. It changes published numbers and needs a decision, so it hasn't been done. DRAWS stays at 400.

**The wider withdrawal error, checked.** Nov 1 raised the shared error on Macknick-filled withdrawal from 0.35 to 0.81. `reconcile.py` could not be rerun, as it needs EIA-930's files, which aren't in the work folder; its r values compare Siddik et al. with raw reports, as noted then. The effect was worked from `state_power_water_combined_2024.csv`, undoing the term. L per kWh, statistical range with 0.81, then with 0.35: Texas (13.0, 60% of its water filled) 4.6-37.3, 7.2-23.7; Virginia (30.8, 12%) 19.3-49.2, 19.9-47.7; Ohio and Michigan (1%) unchanged. So this is a Texas matter. Before the water body review, Texas stood at 19.2, 11.8-31.2.

The wider range is the more honest one, for three reasons. The filled plants' reports are mostly circulation, median 54,000 gal/MWh over the 25,000 line, and Macknick's medians of 5,950-12,225 sit between that and the 500-700 of make-up alone, so the error is one of definition and is shared across plants. Treating plants as independent would give 0.14 for Texas against 0.49 as shared, and that would hide it. The value isn't high for the plants in question either: Macknick's coal pond range, 300-24,000, gives 1.11, and coal and gas steam are 43% of Texas's water against nuclear's 14%. A test of the ends, from Texas's plants: with the filled plants at what they consume, Texas is 5.5, and 4.6 falls a little below that, a limit of a symmetric lognormal. With those plants as reported, circulation included, it is 49, near Siddik et al.'s 55 for ERCOT, and that lies above the range on purpose (decision 9).

**Which reservoirs count.** All 69 rows of `cooling_water_bodies.csv` were read. In the four states the classes hold: Texas's are off-channel or built cooling lakes, North Anna is the only one in Virginia, and Sabine, Cedar Bayou and Barney Davis stay once-through and saline. The main-stem exclusions (Sequoyah, Peach Bottom, Arkansas Nuclear One, Cooper) are plants small against large rivers. Two readings outside the four states are weaker: G G Allen on Lake Wylie is once-through as small against the Catawba, while McGuire and Marshall just upstream on Lake Norman are reservoirs, and the test is still a reading, not a computed flow ratio [A]; Coughlin's Bayou Cocodrie is called a built reservoir on EIA's fields alone. Both should be checked before those states are published.

**Sewer plants added, checked.** Texas's 1,059 to 1,456 and Ohio's 664 to 839 are from the sewer plant rule, not the power work. Of what is now listed but not on ECHO's live list of public plants (321 in Texas, 137 in Ohio; that list's count differs a little from the earlier rule's): most are small, 249 of Texas's under 0.5 MGD and 124 of Ohio's, and they hold 5.2% and 1.1% of design flow. The largest are running plants as far as we can tell from their names, not from a check of each: Midland's, San Angelo's sewer farm, Fort Bliss's Fred Hervey, Summit County's Fish Creek. Eleven in Texas and two in Ohio sit within 300 m of another record, a few of which look like one plant twice or a bad coordinate. In Texas 298 of the 321 have no reported flow, so there's no spare room to compare with.

**Staff water on the Latin hypercube (Nov 2, 2026).** Staff and maintenance parameters were the one set still on plain uniform draws, and they are nearly all of closed loop's headline. At 400 draws and the fixed seed the 300 MW median read 6,646 gal/day against a long-run 6,897 (3.5% low); 40 seeds gave 2 SD half-widths of about 8.5, 4.8 and 3.9% at p10, p50 and p90. `physics.sample_staff` now uses `latin_hypercube` on its own stream, and `cooling.staff_runs` reads the same draws. At 400 draws: 4.7, 2.1 and 3.0%, with the fixed seed at 6,900. Ranges are unchanged. Draws are no longer nested: 50 draws are not the first 50 of 200.

**Gaines per-building figure (Nov 2, 2026).** The source linked for Microsoft's "about 2,000 gallons a day per building" was a WOOD TV article on the noise study, which doesn't contain the figure. Our earlier notes disagree on its origin: this log said Microsoft's Tyrone letter, and Northline's records say Jonah Mills of Microsoft per Sun and News, Apr 25, 2026. A search on Nov 2 did not find the article. The link is removed and the citation says it is not re-verified. The validation row stays, labeled, until a primary copy is read.


## Nov 2, 2026: nitrogen in the before and after

Nitrogen joins sediment and phosphorus in `before_after`: rows `n` and `n_no_controls`, typical wet ponds and no controls, read from `runoff.loads` as the others are. The loads aren't new, only the rows. Farmland's nitrogen today counts surface runoff only (TN 1.9 mg/L, STEPL, unread), with tile-drain nitrate left out, so a campus's change against farmland reads too high until the method by land cover is settled. The pages say so.

Pollution loads rest on general national and state values, not on a site's soils, slopes, drainage or practices, so a site study can move them a lot. The pages say that beside the loads.

## Nov 2, 2026: phosphorus and nitrogen by land cover

Short: each land cover reports what leaves an acre in a year. Developed land and the campus are Simple Method runoff x one whole-site concentration (NSQD 4.02), plus the natural yield on the pervious share [A]. Farm fields are USDA CEAP II's loss per acre by production region. Natural land is Clark et al. 2000's measured basin yield. Ponds treat the surface part down to an effluent floor. A site study can move all of this a lot, and the pages say so.

Why. Runoff x concentration on every cover gave farmland and the campus with ponds the same phosphorus in every state, from fixed constants. Natural land carried about 0.9 in of runoff and half its load came from its 1% impervious share, while its nutrients travel mostly as baseflow. Pavement took outfall concentrations, which already hold roofs and landscaping, with turf added separately.

Rejected, on purpose. Ecoregion yields by place (Smith, Alexander and Schwarz 2003, Fig. 3): the values only exist off a log-axis chart here, its supplement was unreadable, and natural land is so small against the others that it moves "about 20 times" to "about 15 times", not an answer. CEAP regions by place: CEAP publishes no boundaries, and digitizing Fig. 2 adds error we couldn't defend. Rain-zone concentrations: real, but thin and not monotone across zones (non-residential TP means from the data file: RZ1 0.26, RZ2 0.34, RZ5 0.43; 16-23 sites in several). A simple method with stated limits holds up better than a detailed one with holes.

Whole-site concentrations. Means from NSQD 4.02's brief (Pitt, Maestre and Clary 2018): institutional, commercial and industrial as low, middle, high [A]: TP 0.20, 0.31, 0.40; TN 1.9, 2.7, 3.1. Reproduced from the data file with non-detects at half the limit, within 4%: TP 0.198, 0.320, 0.412; TN 1.73, 2.81, 2.83. TSS from the file: commercial 118, institutional 144 (13 sites), industrial 152; 118 is the middle, with v1.1's commercial 96 low. Concentration does not fall with imperviousness in the file (site means, r = -0.25 for TP), so one value at 50% is fair; sites near 50% are few. Built land takes the same values, so a campus on built land changes by impervious share, not a choice of class [A]. Against the old flow-weighted campus (TP 0.34, TN 2.82) the middle moves little.

Farmland. CEAP II, Conservation Practices on Cultivated Cropland (2022), tons in Tables A-17 to A-20 over acres in A-1: modeled (APEX) area means at the field's edge, 2013-16 practices, surface and below ground. Low: the mean on acres meeting CEAP's thresholds. High: the mean on acres over the dominant pathway's threshold plus the other pathway's mean. Low and high show the spread between fields [A], and the high runs well above measured quartiles. A state takes the region holding most of its cropland, read from Fig. 2 [A]: MI and OH North Central, VA East Central, TX Southern and Central Plains; other states the national row until each is added. Virginia's Coastal Plain (2.21 lb TP) and Texas's Gulf Coast (2.69) differ from these, inside the ranges.

Check against measurement, MANAGE v5 (2018), our selection of row crops, excluding grass, pasture, hay, silage, citrus, potato, sugar and vegetables, lb/ac/yr. Below-ground nitrogen, tile drains, NCM states (MI, OH, IN, IL, WI, MN, IA, MO), n = 850: median 20.5, mean 24.5, against CEAP's 24.6, though MANAGE's sites are all drained and CEAP's acres aren't. Surface phosphorus, same states, n = 35: median 0.98, mean 2.82; drain phosphorus, n = 127: median 0.04, mean 0.15; CEAP's 2.07 total sits between the summed median and mean. Texas surface phosphorus, n = 38: median 0.89, mean 1.35, against the Southern and Central Plains' 0.99. Surface nitrogen in Texas, n = 31: mean 9.9, CEAP's total 16.3, surface 6.4. Virginia has no MANAGE records, and the East has almost none; Chesapeake Phase 6 adopts 38.2 TN and 1.87 TP against East Central's 44.7 and 3.86, so Virginia's phosphorus may run high. Experiments favor erosive, fertilized plots, so measured means may run high too.

Natural land. Clark, Mueller and Mast 2000, Table 1, 63 undeveloped basins: median basin yield 8.5 kg/km2 TP and 86 TN, quartiles as lb/ac 0.043, 0.076, 0.107 and 0.40, 0.77, 1.96. MANAGE's forest controls: TP median 0.07 (n = 10), TN 1.18 (n = 14). Chesapeake true forest: 0.08, 1.68. Keeps Rv 0.03 for the runoff row only. Weakness: a basin yield has in-stream loss, and the Southern Plains and Corn Belt are poorly represented; dry West Texas runs lower (Welder Refuge TN 0.21 lb/ac).

Below the campus. The natural yield on the pervious share stands in for what passes below lawn and landscaping [A]. No campus has been measured. Fertilized turf would run higher: Region 1's developed pervious is 0.12 lb TP and 1.2 TN on soil group B, Chesapeake's turf 0.83 and 11.2.

Controls. Wet ponds: CWP 2007 Table 2, TP 0.39, 0.52, 0.76, TN 0.16, 0.31, 0.41 (quartiles and median), replacing SEMCOG's 0.51 and 0.33; sediment stays 80%. Floors from median effluent in the 2012 BMP Database summary, Table 11: TP 0.13, TN 1.1 (TKN alone, as that report has no pond TN). Pulling the 2020 summary is open. Infiltration: the old code took 70% and 51% total removal on top of a 50% volume loss, reaching 85% and 75.5%. Now runoff reduction and removal are apart (Runoff Reduction memo Tables 2-3, 7): volume 0.5, 0.7, 0.9 ([A] for the middle), removal 25% and 15%, sediment 80%, about SEMCOG's 95% in all. Nitrogen soaked in is reported as gone to groundwater (`to_ground`), so the balance closes.

Comparison across covers. Field edge, outfall and basin are different scales; below-ground nitrogen on farmland includes deep percolation, some of which never reaches a stream. Against a campus, Lansing's farm nitrogen is 1,145 lb surface and 6,060 in all, on either side of the campus's 2,370, so the package keeps surface apart (`now_surface`) and the detailed page gives both.

Open. Phosphorus carried by construction sediment isn't counted: 4,000 tons at 0.04-0.08% is about 3,200-6,400 lb a year, and it needs a sourced soil fraction. CEAP's Rv implied in the Great Lakes (about 0.15) against farm 0.20 [A], which drives the runoff row only now.

## Nov 2, 2026: pollution out of the before and after

Sediment, phosphorus and nitrogen leave `before_after` for `est.site_loads`. They cover the change in runoff from the finished site, which is not the change the project makes, and a "less" beside water and electricity reads as "less pollution". On farmland, with working ponds, runoff nutrients probably do fall: fertilizer stops. But construction, cooling water and stream bank erosion can outweigh that, and a site study can move all of it.

`site_loads` also has what can be numbered. Phosphorus in construction sediment: `construction_p`, sediment x 0.04, 0.06, 0.08% by weight [A]. The high end is what CEAP implies for sediment leaving North Central fields (1.49 lb on 0.96 tons an acre), fertilized and enriched by sorting, so probably high for graded subsoil. USGS's soil surveys (Shacklette and Boerngen 1984; Smith et al. 2014) should replace the low end; neither could be read yet. Phosphorus in cooling wastewater: `cooling_p`, flow x 0, 3, 6.5 mg/L of inhibitor phosphorus, and what a plant at 1 mg/L passes. Stream bank erosion has no number: one simple figure would be worse than saying it isn't counted.

## Nov 2, 2026: citations checked for 3.9.0

Corrected: `usgs_wu2015` to the revised release the code loads (Sleckman, Ross and Cook 2026, doi:10.5066/P14Q6AVK), not Dieter et al.'s; the Clark et al. DOI; CEAP's and CWP's links; the BMP Database report's title, with its Table 11 values named as retention ponds outside the Chesapeake. AP-42 was read directly at EPA's copy: Table 13.4-1, induced draft 0.020%, rated D. Hermantown's slides were read; its Oct 2025 slides are credited on the city's page to Mortenson and Minnesota Power, not Google. Crusoe's chart was read: about 2 million gallons a year at 200 MW, called illustrative, so about 19-20 gal/day per MW directly against the 23 this log worked out, with the range's top of 20 holding; the phrase "equipment washdowns" quoted above isn't in the post's text. Trane's DC-WPR004A could not be opened and is removed; the patent and EVAPCO carry the switch margin. The Gaines figure, Sun and News, still can't be located and stays labeled as not re-verified.

## Nov 3, 2026: ERA5 at every place's nearest cell (decided Nov 1; model 1.8, not built)

**Decision (Andrew, Nov 1, 2026).** Every place in every published state takes its cooling weather from its nearest ERA5 grid
cell, 1995-2024. This replaces Michigan's eight regions (Open-Meteo's best match at a hand-picked point each) and the
national tier's one NOAA ISD station per climate division. Cells are not grouped; each has its own results, in a file the
page loads for its place. Distribution correction (quantile mapping of ERA5 to nearby stations) is a later, separate model
version, with Andrew leading the method. The plan is [design 0004](../design/0004-era5-weather.md).

**Why.** One source and one rule for every state, at about 10 km instead of the 58-115 km median distance to a division
station (Ohio, Virginia, Texas) or 59 km to a Michigan region point ([station-distance-check.md](station-distance-check.md)).
On Oct 29 the single-station design added scatter without a consistent direction, and Texas had 42% of people more than
100 km from their station.

**What was checked (Nov 3).**
- **Source.** ERA5 has been CC-BY 4.0 since July 2, 2025, so commercial use with attribution is allowed (ECMWF, "CC-BY
  licence to replace Licence to use Copernicus Products on 02 July 2025",
  https://forum.ecmwf.int/t/cc-by-licence-to-replace-licence-to-use-copernicus-products-on-02-july-2025/13464).
- **The build's source:** the Copernicus CDS `reanalysis-era5-single-levels-timeseries`, one request per cell. It needs a
  free key and ECMWF labels it experimental.
- **The no-key path:** Open-Meteo's open-data copy of ERA5 on AWS, anonymous, CC-BY 4.0.
- **Not used:** Open-Meteo's API, whose free tier is non-commercial only (https://open-meteo.com/en/terms) and whose
  historical data needs a paid plan.
- **Cells.** 1,294 for the four states (Michigan 313, Ohio 211, Virginia 157, Texas 619), against an estimate of about 1,700.
  Every place is within 18 km of its cell's center.
- **Water cells.** 189 places have a nearest cell that ERA5's land-sea mask puts mostly over water: Michigan 116, Ohio 35,
  Virginia 23, Texas 15.
- **Run time.** Model 1.7 takes 362 s per cell alone on an M3 Max, against about 116 s on model 1.6. The machine tops out
  at 77 s per cell with six runs at once: twelve are no faster. The four states take about 28 hours of runs.
- **Against stations** ([era5-station-check.md](era5-station-check.md)), at the 21 places of the Oct 29 check:
  - Towers are within 3% of the nearest qualifying station.
  - On land cells, hybrid and assist are mostly within 9%, and ERA5 removes the far-station errors (Austin, Amarillo, El
    Paso).
  - On cells that are part lake or sea, hybrid and assist averages run 6-52% below the shore airports.

**Alternatives considered.**
- The nearest qualifying station per place, with ISD records linked by WBAN: options A and D of the Oct 29 check, cheap and
  traceable to a named record. Not chosen, so that every state uses one source.
- Stations interpolated by distance (option B): it blends across coasts and ridges.
- ERA5-Land at 0.1 degree: 3,751 cells and no values over the sea.
- Grouping cells into regions: decided against, so a place's numbers are its own cell's.

**Open.**
- **The rule for water cells:** decided Nov 3, the nearest cell that is at least half land (next entry).
- **Quantile mapping:** its stations, its method and whether it applies by season.
- **The CDS time-series dataset's queue in practice**, and its experimental status.
- **Valley and ridge cells**, such as Roanoke's, where ERA5's cell averages unlike terrain.

**References.**
- Hersbach, H., Bell, B., Berrisford, P., et al. (2020). The ERA5 global reanalysis. Quarterly Journal of the Royal
  Meteorological Society 146(730): 1999-2049. doi:10.1002/qj.3803.
- Hersbach, H., et al. (2023). ERA5 hourly data on single levels from 1940 to present. Copernicus Climate Change Service (C3S)
  Climate Data Store. doi:10.24381/cds.adbb2d47.
- Bolton, D. (1980). The computation of equivalent potential temperature. Monthly Weather Review 108(7): 1046-1053 (the BMI
  components' humidity conversion, released with this change).
- Alduchov, O. A. and Eskridge, R. E. (1996). Improved Magnus form approximation of saturation vapor pressure. Journal of
  Applied Meteorology 35(4): 601-609 (relative humidity from dew point, for stations and ERA5 alike).

## Nov 3, 2026: the nearest land cell where a place's nearest ERA5 cell is mostly water (model 1.8, not built)

**Decision (Andrew, Nov 3, 2026: "use b nearest land cell").** A place whose nearest ERA5 cell has a land-sea mask under
0.5 takes the nearest cell, by great-circle distance from its Census internal point, whose mask is at least 0.5. Every
place records the cell it uses, that cell's distance and land fraction, and whether the rule moved it; a moved place also
records its nearest cell. Design 0004, decision 3; prototype `era5-check/land_rule.py`, every place in
`era5-check/cell_assignment.csv`.

**Why.** A cell that is mostly lake or sea carries air moderated by the water: cooler summer afternoons and a lower design
dry-bulb than the land a data center would stand on. On the station check, the one such place (Lorain, 0.40) ran 10% below
Cleveland-Hopkins for the hybrid average and 39% below for assist, and 26% above on the hybrid peak day.

**What it does.**
- **189 places move** (Michigan 116, Ohio 35, Virginia 23, Texas 15), a median 17.8 km; 165 move 30 km or less. Cells for
  the four states fall from 1,294 to 1,233, and run time from about 28 to about 26 hours at six workers.
- **Virginia's Eastern Shore** moves farthest and not all one way. Cape Charles, Cheriton, Eastville and Northampton County
  (43-52 km) and Nassawadox (57 km) cross the Chesapeake to western-shore cells by Yorktown and on the Middle Peninsula. Exmore,
  Belle Haven, Painter, Wachapreague, Keller, Melfa, Onley, Onancock, Accomac, Parksley, Accomack County and Tangier go up
  the peninsula to 38.00, -75.75 at the Maryland line (25-53 km), and Bloxom and Chincoteague to 38.00, -75.50 (14-22 km).
  The plan's first draft said "50-63 km, across the bay"; it measured in grid steps, and most of the shore goes north.
- **Michigan's island townships**: Isle Royale (Houghton and Eagle Harbor townships) to the Ontario shore, 55-60 km; Beaver
  Island, North Manitou (Leland township), Drummond Island and the Garden Peninsula's tip, 37-44 km.
- **On the station check** (model 1.7, 400 draws, seed 7) only Lorain moves, to a cell 0.59 land 16 km east: hybrid average
  -10% to -8% against the station, assist -39% to -35%, hybrid peak day +26% to +18%. Virginia Beach (0.51), Cleveland
  (0.65), Port Huron (0.75) and Toledo (0.78) are at least half land and don't change.

**Alternatives considered.**
- (a) The nearest cell for every place, with its land fraction shown. Recommended in the plan's draft, not chosen.
- A stricter threshold. Run only as a sensitivity: on the nearest cell at least 90% land (17-52 km away), Lorain's and
  Virginia Beach's hybrid averages come within 2% of their stations, Cleveland's and Toledo's within 6%; Port Huron's,
  against a station 80 km away, stays 31% low. It would move far more places (777 more sit on cells 50-90% land) and
  further from their own shore.
- Blending the nearest cells by land fraction: not considered further, since cells are not grouped (Nov 1 decision).

**Open.**
- The 777 places on cells 50-90% land keep the shore bias the check shows (Cleveland, Port Huron, Toledo, Virginia Beach).
  Andrew asked for quantile mapping now (Nov 3) and decided it on Nov 4: cells under 90% land are corrected toward shore
  stations, in model 1.8 ([design 0005](../design/0005-era5-quantile-mapping.md); entry of Nov 4 below).
- Island places whose land cell is in another country (Isle Royale to Ontario) are kept by the rule as decided.

**References.**
- Hersbach, H., Bell, B., Berrisford, P., et al. (2020). The ERA5 global reanalysis. Quarterly Journal of the Royal
  Meteorological Society 146(730): 1999-2049. doi:10.1002/qj.3803 (the land-sea mask is ERA5's invariant field `lsm`).
- Hersbach, H., et al. (2023). ERA5 hourly data on single levels from 1940 to present. C3S Climate Data Store.
  doi:10.24381/cds.adbb2d47. Land-sea mask read from Google's ARCO-ERA5 copy (gs://gcp-public-data-arco-era5); hourly
  series from Open-Meteo's open-data copy (s3://openmeteo/data/copernicus_era5), CC-BY 4.0.
- U.S. Census Bureau, TIGERweb internal points (INTPTLAT, INTPTLON), as carried in the 2026-11-02.2 snapshots' places.

## Nov 4, 2026: quantile mapping of ERA5 to shore stations (model 1.8, not built)

**Decision (Andrew, Nov 4, 2026: "Yes to all three").** Model 1.8 corrects the hourly temperature and dew point of every
ERA5 cell under 90% land toward the shore stations within 100 km, and leaves cells at least 90% land as ERA5 gives them.

- **Shore stations only.** A shore station is one whose own cell, the land rule's cell at the station, is under 90% land.
  A shore cell with no shore station within 100 km stays uncorrected and is flagged.
- **More stations.** ISD records split across a change of station ID are linked and held to the snapshots' 85% rule as
  one site. Environment and Climate Change Canada's hourly stations are added under the same rule and screens.

The method was proposed and prototyped the same day. It is design 0005
([0005-era5-quantile-mapping.md](../design/0005-era5-quantile-mapping.md)), and the code is
`waterledger_models.quantile_mapping`, `climate.isd_sites`, `climate.eccc_sites` and `climate.eccc_hourly`. The scripts
and results are in `qm-check/`.

**Why.** After the land rule (Nov 3), 777 places still sit on cells 50-90% land. At the station check's five shoreline
places those cells run 15% low on the hybrid average day and 34% low on assist, with design dry-bulbs 2-3 C low. Held-out
stations show ERA5 inland to be as close as any correction, so only shore cells are corrected.

The proposal corrected shore cells from any station. Where the only near stations are inland it overshot: Lorain +18%
and Cleveland +10% on the hybrid average day, from Akron-Canton; Palacios +3.0 C and Muskegon +1.4 C on the design
dry-bulb. Requiring a shore station removes that. Linking and Canadian stations bring back some of the cells the
requirement leaves without a station.

**Method.**
- **What is corrected.** T and the dew-point depression D = T - Td, each by an additive delta at the hour's own quantile.
  D is kept at or above 0, so Td never passes T and RH stays at or below 100%.
- **Bins.** Empirical quantiles (99 per bin) by calendar month (fitted on it and the months either side) and 3-hour block
  of local standard time.
- **Carrying it.** The shore stations' quantiles are averaged with 1/d^2 weights (d at least 5 km, at most 4 stations),
  their temperature moved to the cell's ERA5 elevation at 6.5 C per km, and the cell is mapped onto them.
- **Period.** The pairs are fitted on 1995-2024, each station's on its own kept hours and its cell's on the same hours.
  ERA5's sequence and trend are kept.
- **Stations.** 106 of 207 candidates qualify: 88 ISD under one ID, 13 linked ISD sites (of 66) and 5 ECCC sites (of 9).
  27 of them are shore stations.
- **Linking ISD.** Pieces sharing a USAF or a WBAN within 5 km, together covering 85% of the days, with a WBAN among them;
  an hour both report is the newer piece's.
- **Linking ECCC.** Pieces within 5 km sharing the first word of their names. A value flagged "M" is left out.
- **Sarnia (Port Huron's neighbor) fails at 79.8% of hours**: Sarnia Airport reported 43% of hours in 1995-2004.

**What it does.**
- **Coverage.** 94 of the 126 shore cells and 619 of their 777 places are corrected: Michigan 353 of 462, Ohio 172 of
  172, Virginia 56 of 56, Texas 38 of 87. 158 places in 32 cells stay uncorrected: Lake Michigan's southwest shore, the
  Thumb's Saginaw Bay side, the Upper Peninsula's shores, Galveston Bay, and the Gulf shore from Freeport to South Padre.
- **What each change does.** Requiring a shore station alone would leave 176 uncorrected. Linking adds no cells but
  supplies Lorain County Regional, Lorain's and Cleveland's anchor once Cleveland-Hopkins is held out. ECCC adds 4 cells
  (18 places): the Thumb's Lake Huron shore from Goderich and Isle Royale from Thunder Bay. The proposal (any station)
  would have corrected 711.
- **Weather, held out at 106 stations.** At the 16 shore stations the rule corrects, the design dry-bulb error is 0.23 C
  (median absolute; mean -0.04 C), against 1.18 C (mean -1.34 C) uncorrected and 0.28 C (+0.05 C) under the proposal. The
  mean dew point is 0.16 C against 0.42 C. The 0.4% wet bulb is 0.28 C against 0.22 C: it rises about 0.3 C on average.
  On cells at least 90% land no correction beats ERA5 (design dry-bulb 0.42 C uncorrected, 0.45 C with lapse).
- **The five shoreline places, through the cooling model** (model 1.7, 400 draws, seed 7, each place's reference
  station held out), mean difference from the station:
  - hybrid average day -15% to -4%;
  - assist -34% to -8%;
  - hybrid peak +5% to +1%, assist peak -19% to -3%;
  - towers 2% or less.
- **The five, place by place:**
  - Lorain: hybrid average -8% to +4%, assist -35% to -4%, from Lorain County Regional at 23 km.
  - Cleveland: hybrid average -11% to -0%, assist -27% to -7%, from the same station at 40 km.
  - Port Huron: hybrid average -39% to -21%, assist -52% to -25%, design dry-bulb -2.0 to -0.4 C, from Windsor A at
    88 km. Its reference, Detroit City, is 80 km away.
  - Virginia Beach: hybrid average +5%, assist +2%.
  - Toledo: hybrid average -7%, assist -9%.
- **Physical.** No corrected hour has Td above T, and RH is at most 100%. The model's mass and energy balance tests pass
  unchanged, since the correction is outside the model.

**Alternatives considered.**
- **Any station within 100 km** (the proposal). Overshoots where only inland stations are near.
- **Weighting stations by how alike their cells' land fractions are.** Softer than a cutoff, but it still lets an
  inland station anchor a shore cell when it is the only one.
- **Distance from the shoreline as the shore-station test.** It needs a shoreline dataset and a second threshold. The
  cell test is the one the cells already get.
- **"bias"** (carrying ERA5's own error from station cells) and **"target"** without elevation. Both did worse on the
  held-out stations (0005, prototype).
- **Parametric quantiles, seasons, hourly bins, and T with RH or the wet bulb as the corrected pair.** See 0005,
  section 1-2.
- **Detrending or quantile delta mapping.** Not needed for a historical period corrected against itself.

**Open.**
- The 0.4% wet bulb rises about 0.3 C where cells are corrected: the margins are matched, not their joint distribution.
  A joint correction is the next refinement. Towers barely move.
- Sarnia fails the 85% rule on its 1995-2004 record and is whole over 2006-2024.
- The cell test counts inland-lake stations as shore stations (Roscommon County, Detroit City, Detroit Metro: 0.88-0.89),
  and misses stations on the water in mostly-land cells (Corpus Christi NAS, 0.96).
- Goderich corrects the Thumb's Lake Huron shore from 83-88 km across the lake.
- 158 shore places stay uncorrected. Single-ID ISD sites that start after 1995, which the span test excludes, are the
  likeliest source of more stations.

**References.**
- Cannon, A. J., Sobie, S. R. and Murdock, T. Q. (2015). Bias correction of GCM precipitation by quantile mapping: how
  well do methods preserve changes in quantiles and extremes? Journal of Climate 28(17): 6938-6959.
  doi:10.1175/JCLI-D-14-00754.1.
- Maraun, D. (2016). Bias correcting climate change simulations: a critical review. Current Climate Change Reports 2(4):
  211-220. doi:10.1007/s40641-016-0050-x.
- Themeßl, M. J., Gobiet, A. and Leuprecht, A. (2011). Empirical-statistical downscaling and error correction of daily
  precipitation from regional climate models. International Journal of Climatology 31(10): 1530-1544. doi:10.1002/joc.2168.
- Hersbach, H., et al. (2020). The ERA5 global reanalysis. QJRMS 146(730): 1999-2049. doi:10.1002/qj.3803.
- NOAA NCEI, Integrated Surface Database, ISD-Lite and isd-history.csv, fetched Oct 29 and Nov 4, 2026.
- Environment and Climate Change Canada, Historical Climate Data, hourly observations via MSC GeoMet-OGC-API
  (api.weather.gc.ca, collection climate-hourly) and the Station Inventory (Sep 30, 2026), fetched Nov 4, 2026. Licence:
  ECCC Data Servers End-use Licence, version 2.1 (https://eccc-msc.github.io/open-data/licence/readme_en/). "Contains
  information licenced under the Data Server End-use Licence of Environment and Climate Change Canada."
- Alduchov, O. A. and Eskridge, R. E. (1996). Improved Magnus form approximation of saturation vapor pressure. Journal of
  Applied Meteorology 35(4): 601-609.
- Dunn, R. J. H., Willett, K. M., Thorne, P. W., et al. (2012). HadISD: a quality-controlled global synoptic report
  database for selected variables at long-term stations from 1973-2011. Climate of the Past 8: 1649-1679 (the neighbor
  check the screens follow).

## Nov 4, 2026: the cooling runs worked in blocks of hours (model 1.8's runs; the numbers unchanged)

**Decision.** `cooling.run_location` works each draw's hourly heat balance 4,096 hours at a time (`HOUR_BLOCK`) rather than
over all 262,992 hours of a 30-year record at once, and takes the statistics over the whole series as before. Andrew asked on
Nov 4 for the in-between arrays to stop going out to memory, in 64-bit and with the same numbers ("this is the best middle
ground ... It stays in 64-bit"). The ERA5 runs use ten workers, the Mac's performance cores. No model parameter or equation
changes, so the model version doesn't either.

**Why.** On Nov 3 a cell took 362 s alone, 77 s per cell at six at once and no better at twelve (0004, section 3). That
pattern points to memory. The working idea was that each step wrote a 400-draw x 263,000-hour array (about 840 MB), but the
code doesn't: `run_location` loops over the draws one at a time. Each step of one draw's heat balance writes a 263,000-hour
array, 2.1 MB, and a draw has a few hundred such steps, three times over (the average load, the peak day's load, and every
computer at capacity). A profile on five years and 20 draws put 70% of the time in the heat balance (`physics._loop` alone,
60%). Over 30 years those 2.1 MB arrays outrun each core's share of the cache, so with several runs at once the steps wait
on memory. Blocking the draws, as first suggested, would have made the arrays larger, not smaller, so the hours are blocked.

**The test of the idea, before the change** (one process, 30 years, 4 draws, Nov 4, with Michigan part 1's six workers
loading memory): 7.5 s whole, 4.1 s by blocks. By block size: 1,024 hours 5.95 s (Python's cost per operation shows), 2,048
4.57 s, **4,096 3.97 s**, 8,192 4.28 s, 16,384 4.29 s, 32,768 4.62 s.

**Same numbers, to the bit.**
- **Why they can't move.** Every step of the heat balance is the same calculation on each hour, so working the hours in
  blocks changes no value. The statistics (daily totals by `bincount`, means, quantiles, years' maxima) are taken over the
  full hourly series assembled from the blocks, in the same order as before. `daily_stats` now takes the years' and months'
  runs of days as slices: the same values in the same order as the masks it used.
- **Tests.** `tests/test_cooling_blocks.py` checks whole runs (default blocks, and 1,000-hour blocks that don't divide the
  record), every hourly series, and the grouped statistics, all bitwise.
- **Real cells.** Both reference cells from Michigan part 1, rerun in full (400 draws, 1995-2024), match all 480 stored
  values exactly: 41.75_-83.50 (78% land, corrected toward Detroit Metro, Windsor A and Detroit City) and 42.00_-85.00
  (98% land). Ten cells, old code (1b60ae0) against new, match all 480 values in every run.
- **Unchanged.** The golden test and the mass and energy balance tests pass unchanged.

**Timings** (Andrew's Mac, Apple M3 Max, 10 performance and 4 efficiency cores, 96 GB; full cells, 400 draws, the same
cells for old and new; Nov 4):

| Cells at once | Old: each cell | Old: throughput | New: each cell | New: throughput |
|---|---|---|---|---|
| 1 | 325-392 s | 358 s per cell | 280-281 s | 281 s per cell |
| 6 | 438-441 s | 74 s per cell | 287-288 s | 48 s per cell |
| 8 | 541-544 s | 68 s per cell | 292-294 s | 37 s per cell |
| 10 | 654-662 s | 67 s per cell | 307-310 s | 31 s per cell |

- **The runs no longer wait on memory.** The old code's cells slow as more run at once (358 to 660 s). The new ones hardly
  slow at all (281 to 309 s at ten).
- **Ten workers is the setting,** the Mac's performance cores, and `waterledger era5` defaults to the performance cores
  where macOS reports them.
- **More than ten was not measured.** A first figure for twelve (58 s a cell) is left out: that run overlapped Michigan
  part 1, restarted at 10:07 on the new code with ten workers, so 22 runs shared the machine.
- **The timings are short tests,** one batch each. Over a long run the rate is slower: Michigan part 1, on the new code at
  ten workers with nothing else running, went from 68 to 98 cells between 10:30 and 10:50, about 40 s a cell. The cause
  was not measured. The likely parts are the Mac slowing as it heats over hours, and the main process's work between cells
  (each cell's weather and correction, and R2 uploads through wrangler).
- **The four states.** About 13 to 14 hours of runs at the long-run rate (1,233 cells x 38-40 s; 10.6 hours at the short
  tests' 31 s), against about 26 hours before. The seven parts take about 1.4 to 2.3 hours each.

**Alternatives considered.**
- **Numba**, fusing a draw's hours into one compiled loop. It would remove the in-between arrays and Python's cost per
  operation altogether, and likely run several times faster again. But its exp, arctan and powers are LLVM's rather than
  NumPy's, so results would agree to about 1e-15 per hour rather than to the bit, and it adds a compiled dependency. Not
  needed: blocking took memory out of the way.
- **float32.** Ruled out by Andrew ("It stays in 64-bit").
- **Blocking the draws.** Larger arrays, the wrong way (above).

**Open.** None for the numbers. Michigan part 1's 38 cells finished on the old code are identical to what the new code
gives, so a part can restart on the new code and keep them.

## Nov 4, 2026: snapshot format 3, cooling by ERA5 cell in the state snapshots (model 1.8; built, not yet written for a state)

**Decision (Andrew, Nov 4, 2026: "yes").** Model 1.8's cell results go into the state snapshots as snapshot format 3 (design
0004, section 5), and the package reads them. A place's cooling estimate takes its ERA5 cell's results per 100 MW, the cell
its places.json entry names. Rainfall, road salt and golf stay with the climate divisions' stations.

**What a format 3 snapshot carries** (`waterledger.national.cells`, `national.snapshot.write`):
- **`cells/<cell>.json`** for every cell the state's places use, from the cell's run (`CACHE/era5/runs/model1.8`). It has:
  - `per_100mw`, in the structure the divisions and regions carry;
  - the cell's center, land fraction and ERA5 elevation;
  - the 0.4% design dry-bulb, period (1995-2024), hours, draws and seed;
  - the weather's source (Open-Meteo's open copy, fetch date, checksum), its citation, licence and attribution;
  - design 0005's correction block: method qm-1, whether it was applied and why, the stations (id, name, source, km,
    weight, elevation), and the change to the design dry-bulb, summer afternoon and mean dew point.
- **`cells/index.json`**: every cell's center, land fraction, places, the places the land rule moved there, whether it
  was corrected, and its file's checksum.
- **`places.json`**: each place gains `cell`, `cell_km`, `cell_land`, `cell_moved` (with `nearest_cell`, `nearest_km` and
  `nearest_land` when moved) and `weather_corrected`.
- **`manifest.json`**:
  - `format: 3` and `model_version` 1.8 (the runs', not the writing package's);
  - `cells`, every cell file's size and checksum;
  - `cell_rule`, land at least 0.5;
  - `weather`: ERA5's dataset, DOI, citation, CC-BY 4.0 licence, attribution, copy, period and first and last fetch dates;
  - `correction`: method, rule, the stations used, with source, ISD parts, share observed and the first and last dates
    their files were downloaded, and ISD's citation. Where a Canadian station is used it also has ECCC's licence (Data
    Servers End-use Licence 2.1) and attribution ("Contains information licenced under the Data Server End-use Licence of
    Environment and Climate Change Canada.").
- **`climate.json`**: its divisions keep their stations (name, station, id, share observed, screens) but no cooling results
  (`climate.division_stations`).

**Reading it.**
- **Cell files are fetched on demand.** Each is fetched the first time a place needs it and checked against the manifest's
  checksum; a mismatch is refused. A snapshot download stays the size it was, and the page, likewise, loads one cell file
  per place.
- **The estimate.** It reads the place's cell in a format 3 snapshot and its division in format 2 (`provider._cooling`).
  `Climate` gains `cell`, `cell_km`, `cell_land`, `cell_moved` and `weather_corrected`, and lists `era5` among its
  sources.
- **Tested.** An estimate from a format 3 snapshot equals the one computed straight from the cell's run file, for every
  design. The test uses Michigan part 1's real runs, read and not rerun: 41.75_-83.50, corrected; 42.00_-85.00, land;
  43.50_-83.50, where the land rule moved Akron township from 43.75_-83.50.

**Checking it** (check-snapshot, `build.checks`, besides format 2's checks):
- every place on a cell with results (`era5_cell`, 100%);
- each cell's central run closing on the average day and over the year: withdrawn + condensate = consumed + returned, to
  1e-9 (measured: within 2e-16);
- each corrected cell naming its stations, and every one of them in the manifest's stations.

The peak day isn't held to closing, since each flow's 1-in-10-year peak is taken on its own days (up to 1% apart on
41.75_-83.50, assist). `scenario.cooling_estimate` closes the estimate's middle peak by taking consumed as what is left, as
before.

**Model versions kept apart.** A format 3 manifest says model 1.8, and `waterledger latest-json --dir` files the snapshot
under the model its manifest gives (the `build-state` workflow passes `--dir`). Before this, latest-json filed a snapshot
under the writing package's `MODEL_VERSION`, so a format 3 snapshot written by a package still at 1.7 would have reached
model 1.7 packages, which can't read it. `MODEL_VERSION` itself moves to 1.8 with the release.

**Across state lines.** A cell shared by two states is in both snapshots, copied from its one run file, so both states'
places in it get the same numbers.

**Not built.** Michigan: its estimate reads its site files' eight regions (`estimates.json`), and the package matches
waterledger.org/mi exactly, so Michigan moves to cells with the site's own change.

**Alternatives considered.**
- Cell files listed in the manifest's `files`, so a download takes all of them: up to 616 files for Texas for one place.
  Not chosen.
- Every cell in one file per state: simpler, but 3-9 MB for the page to load for one place.

## Nov 4, 2026: Michigan on ERA5 cells, and model 1.8 (release 3.10.0, not yet published)

**Decision (Andrew, Nov 4, 2026: "lets finish the current update").** Model 1.8 is every state's cooling on its places' ERA5
cells, Michigan included, with the shore correction. `MODEL_VERSION` moves to 1.8 and the packages to 3.10.0. The cooling
equations and parameters are model 1.7's: the golden test's numbers are unchanged, and only its version label moves.

**Michigan.**
- **Each place's cell.** Michigan's page data comes from the package (`waterledger build mi`). Each place now carries its
  cell (`e`), the cell of the point Michigan's snapshot carries for it: its page position turned back into degrees and
  rounded to five places. That is the point `waterledger era5 run MI` assigned the cell from, so no place can land on a
  cell without a run. All 1,541 places fall on the 272 cells that were run.
- **The cells' results.** They go in the site's `data/cells/<cell>.json`, the same records as a format 3 snapshot's
  `cells/`.
- **The regions.** The eight regions' Open-Meteo runs (best match at a hand-picked point each) are gone. The regions keep
  their names and points, for road salt, golf and the map.
- **The page.** It loads a place's cell file into its regions under the cell's id and reads cooling from there. The
  package's estimate does the same (`scenario.cooling`), so the two stay identical. A place with no `e` (site data from
  before 1.8) still reads its region.
- **Validation.** The checks that read the West and Southeast regions now read each site's own cell. Grand Rapids stands
  for West Michigan; Van Buren, Saline, Lowell and Gaines each have their own.
- **Design PUE.** It is averaged over the state's cells.
- **Source.** The `era5` source cites ERA5 itself (Hersbach et al. 2023, the open copy, the shore correction, ECCC's
  attribution).
- **Michigan's snapshot.** It is format 3 like the others. It refuses site files from before model 1.8, or whose cells
  don't match their points.

**Versions kept apart.** A 3.10 package reads the newest snapshot filed under model 1.8. Until those are published it reads
the newest one of any model, and says so. A 3.9 package keeps reading model 1.7's. Format 3 snapshots are filed under 1.8
(`latest-json --dir`).

**Open.** The site's Ohio, Virginia and Texas pages must read cells (Northline's `engine/products/state_data.py` and the
pages' scripts), and Michigan's page must load its place's cell. Both are Northline changes, made with this release.

## Nov 5, 2026: shore stations near the water kept, for model 1.8 (Galveston)

**Decision (Andrew, Nov 5, 2026: "Fix it now and we will do it in the 1.8 release").** Two fixes to design 0005's stations,
made before 1.8 shipped.

**Why.** The local check found Galveston city's cell (29.25_-95.25, 89% land) uncorrected, "no shore station within 100 km",
though Galveston's airport, Scholes Field (KGLS), is on the island. Two causes:
- **KGLS failed the 85% rule through a gap in the linking.**
  - 722420-12923 spans 1995-2024 under one ID but has 82.3% of hours: 2000-2003 are missing, and 1995-96 are at 65-69%.
  - Those years are under 722420-99999, Galveston, 1973-2003.
  - Linking left alone any station whose one ID spans the period, and isd-history lists the old piece 7 km away (its
    position rounded to 0.1 degree), past the 5 km link.
  - The land rule wasn't the cause: KGLS's land-rule cell is 67% land.
- **The shore test used the land rule's cell.** For a station on the water the land rule moves it inland: Corpus Christi
  NAS's nearest cell is under 90% land, its land-rule cell isn't. It was the only one lost that way.
- **Hobby isn't the answer here, but shows the same gap.** Houston Hobby was never a candidate: isd-history lists 722435-12918
  to 1997 and 722440-12918 from 2005, but 722435's files run to 2010. It is inland (its cell is 99% land) and not a shore
  station either way.

**What changed** (`climate.isd_sites`, `climate._isd_frame`, `quantile_mapping.is_shore_station`, `national.era5.candidates`):
- **A linked fallback for spanning stations.** A station whose one ID spans the period also gets a linked fallback
  (`+linked`), used only if the station alone fails the 85% rule. Every station that qualified before keeps its record:
  checked, none changed.
- **LINK_KM 5 to 8 km.** Austin's Camp Mabry and Bergstrom, sharing a USAF 17 km apart, stay separate.
- **A looser first screen.** A site is tried when its pieces cover half the period by isd-history's dates (was 85%). A year
  no piece lists is read from every piece. The 85% of hours still decides.
- **The nearest-cell shore test.** A station is a shore station by its own nearest cell (`shore_land`), and keeps its
  land-rule cell for comparison with ERA5.

**What it does.**
- **Stations.** 11 more shore stations qualify: KGLS, Corpus Christi NAS, Aransas County, Burke Lakefront (Cleveland),
  Selfridge, Tulip City (Holland), Southwest Michigan Regional (Benton Harbor), Langley, Andrews, Salisbury and Sussex
  County.
- **Cells.** 58 shore cells take new stations: 8 newly corrected, 50 corrected from a changed set, none uncorrected that was
  corrected. The 8 are Michigan 3, on the southwest Lake Michigan shore, and Texas 5: Galveston, Freeport, Clear Lake and
  Corpus Christi Bay.
- **Totals.** Corrected cells: Michigan 58, Ohio 11, Virginia 16, Texas 18. Uncorrected shore cells: Michigan 17, Texas 7.
- **The rerun.** The 58 cells were rerun at three workers (another job had the machine). The earlier results are kept in
  `CACHE/era5/runs/model1.8-before-nov5`, and the four snapshots were rebuilt.

**Not redone.** The prototype's leave-one-out figures in 0005 are from before the fixes; `waterledger era5 check ST` gives
them on the current rules.

## Nov 5, 2026: water limits, dry mode and return water on the cooling model (design 0006; built, not released)

**Decision** (Andrew, Nov 4). A rule that caps a campus's water doesn't cap its heat: the computers' heat has to go. So a
limit takes evaporative duty away and the plant's dry side carries the rest, at the electricity that takes; heat the dry side
can't carry is reported as heat not removed, never dropped. Dry mode is a limit of zero. Return loads follow from the mass
balance. Off by default: with no limit, every output of `physics` and `CoolingWaterBmi` is 3.10.0's to the bit (checked over a
synthetic year in all four designs, and held by `tests/test_water_limits.py`). Basin Ledger asked for it (its requests 2-5).
Water Ledger's estimates don't use a limit, and no snapshot or estimate changes.

**How each design meets a limit** (`physics.hourly_limited`).
- **Hybrid.** The limit scales the wet mode's share of the heat, and the hour's heat balance (`hourly_heat_power`) is solved
  again at that share. The dry coolers take the rest, with air-cooled chillers above the loop's limit, as the model does in
  dry hours. The share is found by a fixed point on withdrawal, which is close to proportional to the wet duty; 12 iterations
  meet the limit to better than one part in a billion.
- **Assist.** The pads' evaporation is cut in proportion, and the air reaches the coil that much warmer. Scaling only the
  pads' cooling would not have cut the water: above the switch point plus the coil's air rise, the model's pads evaporate the
  whole heat at any depression.
- **Towers.** A towers plant has nothing but evaporation, and its water-cooled chillers reject through the towers, so neither
  dry coolers nor chillers can take the heat. The load the limit can't cool is shed and reported as heat not removed.
- **Dry.** It evaporates nothing, so a limit takes nothing from it.
- **Shedding** scales the hour's cooling water and power by the share of the load cooled. Loop top-ups, humidifier water and
  condensate don't follow the load within the hour and stay. Top-ups, humidifiers and staff water come off a limit first; a
  limit below them can't be met and isn't.

At central values, 300 MW, 34 C and 40% RH: a hybrid held to half its water goes from a PUE of 1.17 to 1.23, and in dry mode to
1.27, the dry design's own (the tests hold a dry-mode hybrid or assist plant to the dry design's electricity, hour by hour). An
assist plant at half its water goes from 1.23 to 1.25. A towers plant at half its water sheds half its load.

**Dry capacity [A].** The dry coolers and chillers of a hybrid or assist plant are sized for every computer at capacity (the
hour's heat per IT kW over the run's utilization), all dry, at the location's 0.4% design dry-bulb, times 1 +
`dry_capacity_margin` (0-20%, central 10%). Above the design dry-bulb they lose `dry_derate_per_k` per K (1-2%, central 1.5%), a
straight line for air-cooled equipment's derating. No published sizing margin for large campuses was found, and makers'
derating tables are still to be read for the range. Sized at nameplate, a hybrid in dry mode sheds nothing at central values
until about 55 C. That is the design's claim (it has a dry design's dry side), not a finding about real hybrids, which may
carry less. Neither parameter is sampled in the Monte Carlo: a limit is a scenario.

**Dissolved mass** (`physics.dissolved_mass_split`). Evaporation takes only water, so the mass in the water taken for cooling
leaves as liquid: blowdown to the sewer, drift to the air (Lei and Masanet, preprint rs-769999/v1, Eq. 7; DOE FEMP BMP #10).
Top-ups leave through leaks and humidifier water through the air, so their mass stays behind as leakage and scale, as does
the mass in pads without bleed. Staff water's mass splits as its water does: the returned share to the sewer, the rest not
returned [A]. The BMI reports the return's mass and the rest, which add to the intake's every step.

**A correction to design 0006: drift's share is a few percent, not 0.1%.** Drift is 0.005-0.02% of the water circulating
through the tower, but blowdown is small beside that flow. Drift's share of the liquid leaving is drift x circulation x
(cycles - 1) / evaporation: about 1% to 16% across the ranges (drift 0.005% at 3 cycles and a 6 C range, to 0.02% at 6 cycles
and a 4 C range), and 3-6% at central values. The return load is intake concentration x withdrawal for cooling x (1 - drift's
share), so the share matters for loads. Basin Ledger's requests.md said 0.1% and is corrected.

**Return temperature, hourly in the BMI only.** Blowdown leaves the cold-water basin at the wet-bulb plus the tower's approach
(`tower_approach`, 2.8-6.7 K, Lei and Masanet, Table 3), and assist's pad bleed at the sump's temperature, about the wet-bulb.
Condensate leaves the dehumidifying coil at about the indoor dew point limit, 15 C (ASHRAE TC 9.9's recommended limit, as
quoted secondhand) [A], and staff water at 20 C [A]. The return's temperature is these mixed by flow. The towers and evaporative
chapters of the ASHRAE Handbook (HVAC Systems and Equipment) and Kroger (2004) are still to be read and cited by page. Nothing
on the site or in a snapshot carries a return temperature, so nothing is rerun; publishing one is a method decision still open.

**Not built:** the limit in the per-run builders (`cooling.py`) and the ensemble.

## Nov 6, 2026: water limits, Andrew's three decisions (design 0006)

- **Dry capacity, kept [A].** Air-cooled chillers' published ambient corrections lose about 1.2-1.4% of capacity per K above
  their rating (Parker GSFE; Titan IPC), inside the 1-2% range. Dry coolers alone lose capacity with their initial temperature
  difference, about 7-10% per K at a 10-15 K difference (Liebert's drycooler selection), so a plant whose dry side is mostly dry
  coolers sheds heat in dry mode within a few K above its design dry-bulb, not near 55 C. Real hybrids may carry less dry
  capacity than the model gives them, and the docs say so.
- **Return temperature stays in the BMI**, for the coupled studies, and is not shown on waterledger.org.
- **Towers under a limit shed load** and report the heat not removed, as built.

## Nov 6, 2026: Wisconsin's ERA5 check, and station correction for land cells (decided; a coming release)

**Wisconsin's check.** `waterledger era5 check WI` (29 stations, 22 on land cells; [era5-checks/wi.md](era5-checks/wi.md))
fails two of its eleven criteria:

- **W3.** On land cells the mean error in the 0.4% design dry-bulb is -0.60 C, against a limit of 0.50. The four
  published states ran 0.07-0.33. The median |error| is 0.70 C, inside its 0.75 limit. ERA5 runs cool at most inland
  stations: La Crosse -1.95 C, Wausau and Rhinelander -1.30, Fond du Lac -0.92. Green Bay and Dubuque run warm (+0.60).
- **P3.** Through the cooling model, the mean difference in hybrid cooling's average day is 6.8% (limit 6.0; four states
  0.6-4.9). The median is 5.9%, inside its limit of 8.0. Most of the twelve places run low on the cell: Campbell town
  (La Crosse) and Schofield (Wausau) -18%, Somers -18%, Fond du Lac County -15%. Assist runs further off, up to -30%.
- **Towers are not affected:** median 0.10% (limit 2.0), since they run on the wet bulb, which is off by 0.19 C.
- **Shore cells correct well:** six corrected shore cells go from 1.80 to 0.41 C, as in the other states. Duluth has no
  shore station within 100 km and stays uncorrected (-1.00 C).

**Decision (Andrew, Nov 6).** Wisconsin goes on the site on the method as it is, with this result stated on its methods
page (no preliminary label: its tracker research is done, so it stands with Ohio, Virginia and Texas): inland design temperatures about 0.6 C cool, hybrid and assist average days about 7% low,
towers unaffected.

**Decided for a coming release: station correction for land cells.** Andrew wanted this when only shore cells were
corrected. Land cells near a qualifying station get the same quantile mapping as shore cells. It changes numbers in every
state, so it is a new model version, with new snapshots for all five states, the parity checks and a package release.

What it has to show. 0005's leave-one-station-out check found that no correction beat ERA5 as it is on land cells across
the four states (106 stations; 0005, "On land cells no correction beats ERA5 as it is"). Their land errors were small, and
Wisconsin's are not. So the release has to show, on held-out stations in all five states, that the correction lowers the
land-cell errors (W2-W4) and does not raise the 0.4% wet bulb the way shore correction does (about +0.3 C where corrected).
Settle these first:

- which stations train a land cell (nearest only, or within a distance, as on the shore);
- whether elevation needs a lapse-rate step first;
- what a land cell with no station within the distance does.

## Nov 6, 2026: the dry coolers' glycol loop, its exchanger and its pump (model 1.9; built, not released)

**What was wrong.** Andrew asked why towers and closed loop come out with nearly the same electricity, and so nearly the
same power-plant water. A Basin Ledger screening (CoolingWaterBmi 3.11 on the Clam's weather) had dry, assist and hybrid
taking slightly *less* electricity than towers. Two terms in `_loop` were missing for the dry side:

- **No pump.** The tower loop's pump (`pump_tower_kpa`, 167-250 kPa) was charged on the wet share only. The dry coolers'
  own circuit had none, so towers paid for a pump the dry plant didn't.
- **No exchanger.** The wet path carried the plate exchanger's approach (`hx_approach`, 1.7-2.8 K) and the dry path did
  not. A closed dry cooler in a freezing climate runs glycol behind a plate exchanger, so its water reaches the facility
  that much warmer, and the economizer runs out sooner.

**The change.**

- Every design's heat rejection sits behind a plate exchanger: `outside = wet x (twb + tower approach + hx) + (1 - wet) x
  (coil air + dc approach + hx)`. `loop_limit`, and with it assist's and hybrid's switch point, moves down by `hx_approach`;
  the dry coolers' air rise is taken from the glycol's temperature, the return less `hx_approach`.
- The glycol loop carries the economizer's heat and the economizer pump's (an air-cooled chiller rejects through its own
  condenser, whose fans its rated COP includes), with its own pump's heat included, as the tower loop does:

      m x cp x range = (1 - wet) x (economizer heat + economizer pump + m x dP / eff)

  at the tower loop's range and pressure, by analogy [A]. Glycol is taken with water's properties [A]: 30% propylene glycol
  has about 8% less heat capacity and a higher viscosity, so this understates the pump a little.
- Glycol everywhere [A]. Every lower-48 state records freezing hours, so a closed dry cooler is protected in all of them.
  The few frost-free places (south Florida, the far south Texas coast) are charged an exchanger they might not have, about
  2 K of economizer.
- Towers are unchanged, to the bit: their wet share is 1, so neither new term touches them.

Energy still closes (`test_every_kw_is_accounted_for`); `test_the_glycol_loop_carries_the_heat_its_pump_adds` checks the
loop's own balance in a cold hour.

**What it does.** Central parameters, the tests' West Michigan year (2023-24), facility power over IT power, and on-site
water consumed in gallons per IT kWh:

| design | model 1.8 | model 1.9 | consumed, 1.8 | consumed, 1.9 |
|---|---|---|---|---|
| towers | 1.118 | 1.118 | 0.331 | 0.331 |
| dry | 1.122 | 1.145 | 0 | 0 |
| assist | 1.114 | 1.136 | 0.018 | 0.030 |
| hybrid | 1.117 | 1.136 | 0.016 | 0.024 |

- A dry plant now takes about 2.4% more electricity than towers in West Michigan, where it took 0.4% more, and assist and
  hybrid about 1.6% more, where they took less. In freezing hours the two are within 0.1%; above them the dry plant takes
  more, and several percent more once its economizer runs out.
- Assist and hybrid use more water: their switch point falls from 24.0 to 21.75 C, so they go wet more often.
- With every computer air-cooled at a 27 C supply (the bottom of the sampled range), dry takes 1.200 against towers' 1.145,
  4.8% more.

**The peak, where the trade-off is largest.** A new output, `power_mw_peak_day_1in10`, is the 1-in-10-year peak day's
average power at the peak-day load, the same basis as the peak-day water (the 1-in-10-year hottest hour at capacity,
`power_mw_peak_1in10`, stays). Same year, 100 MW of IT, central run, MW:

| design | average | peak day | hottest hour at capacity |
|---|---|---|---|
| towers | 72.7 | 83.1 | 121.0 |
| dry | 74.4 | 89.5 | 129.5 |
| assist | 73.8 | 87.8 | 125.5 |
| hybrid | 73.9 | 86.2 | 122.6 |

A dry plant takes 2.4% more than towers on average, 7.8% more on the peak day and 7.0% more in the hottest hour; in model
1.8 the hottest hour was 5.0% more. The p10 and p90 above are each design's own spread across the draws; the draws are the
same for every design, so a paired difference could be reported, but it isn't yet.

**Still open: the loops' temperatures.** Basin Ledger's third finding is that the sampled loops are warm. Supply air is
27-35 C (Lei and Masanet's case 2; ASHRAE's recommended inlet tops out at 27 C), and the liquid-cooled share is 0-1 uniform
at W32-W45 water. At central values the air loop's water is 26.8 C out and 34.3 C back, and the economizer carries all of
the air loop below about 17 C dry-bulb for a dry plant (now with the exchanger) and 20 C wet-bulb for towers. That is most of Michigan's year, so the cooling plant is a few percent of facility power and the
designs have little to differ on. Both ranges are sourced, so changing them, or making the loop temperature and liquid
share scenario inputs, is a method decision for Andrew, not part of this fix. Andrew (Nov 7): kept for model 1.9. The ranges are cited,
which is better than a guess, and the runs sample across them; the loops may run warm, so they get a closer look before
the next full rerun.

## Nov 6, 2026: station correction on land cells (model 1.9; built, not released)

**Why.** Model 1.8 corrected only shore cells (under 90% land), because design 0005's check on the first four states found
no land correction that beat ERA5 as it is (60 land stations). Wisconsin's check (Nov 6, above) failed W3: inland, ERA5's
design dry-bulb ran 0.60 C cool on average. Andrew decided that land cells should be corrected too, if held-out stations
show it helps.

**The check.** [qm-check/land/land_cv.py](qm-check/land/land_cv.py), on every qualifying station on a land cell in the
five states, or within 100 km of one of their places (146 distinct stations). Each is held out in turn, with any other
within 5 km. Its cell is corrected from the stations left, then compared with it on its own hours, as in design 0005.
The ways tried:

| way | stations | radius |
|---|---|---|
| any_100 | any | 100 km, at most 4, 1/d^2, lapse to the cell's elevation |
| any_50 | any | 50 km |
| nearest_100 | the nearest only | 100 km |
| land_100 | land stations only (own nearest cell at least 90% land) | 100 km |
| land_50 | land stations only | 50 km |
| land_100_nolapse | land stations only, without the lapse step | 100 km |

The results are each state's ([qm-check/land/](qm-check/land/), one file a state). Median absolute error (mean error), C:

| state (land stations) | way | design dry-bulb | 0.4% wet bulb | summer afternoon | mean dew point |
|---|---|---|---|---|---|
| Michigan (18) | none | 0.40 (-0.34) | 0.10 (-0.13) | 0.30 (-0.30) | 0.20 (+0.05) |
| | land_100 | 0.27 (-0.03) | 0.22 (+0.02) | 0.25 (+0.05) | 0.19 (+0.02) |
| Ohio (33) | none | 0.30 (-0.30) | 0.16 (-0.03) | 0.22 (-0.16) | 0.19 (+0.11) |
| | land_100 | 0.26 (+0.04) | 0.10 (+0.09) | 0.25 (+0.13) | 0.16 (-0.02) |
| Virginia (22) | none | 0.73 (-0.07) | 0.25 (-0.17) | 0.46 (-0.10) | 0.22 (+0.17) |
| | land_100 | 0.43 (-0.16) | 0.18 (-0.10) | 0.46 (-0.13) | 0.27 (-0.04) |
| Texas (63) | none | 0.40 (-0.32) | 0.18 (-0.06) | 0.34 (-0.14) | 0.22 (+0.04) |
| | land_100 | 0.45 (-0.02) | 0.17 (-0.01) | 0.30 (+0.05) | 0.24 (-0.04) |
| Wisconsin (22) | none | 0.70 (-0.60) | 0.19 (-0.21) | 0.38 (-0.39) | 0.21 (+0.10) |
| | land_100 | 0.40 (-0.18) | 0.11 (+0.01) | 0.26 (-0.06) | 0.29 (-0.06) |
| **all five (146)** | none | 0.45 (-0.31) | 0.18 (-0.09) | 0.34 (-0.18) | 0.22 (+0.08) |
| | any_100 | 0.37 (-0.13) | 0.16 (-0.01) | 0.30 (-0.06) | 0.25 (-0.01) |
| | any_50 | 0.40 (-0.19) | 0.16 (-0.05) | 0.28 (-0.10) | 0.20 (+0.02) |
| | nearest_100 | 0.42 (-0.10) | 0.18 (+0.01) | 0.30 (-0.04) | 0.32 (-0.02) |
| | **land_100 (built)** | **0.37 (-0.05)** | **0.16 (-0.00)** | **0.28 (+0.02)** | 0.25 (-0.04) |
| | land_50 | 0.40 (-0.16) | 0.16 (-0.05) | 0.27 (-0.08) | 0.21 (+0.01) |
| | land_100_nolapse | 0.40 (+0.00) | 0.20 (+0.05) | 0.32 (+0.07) | 0.27 (+0.01) |

- **ERA5 runs cool on land in every state,** by 0.30-0.60 C in the design dry-bulb on average, and the correction takes
  that out: -0.31 C becomes -0.05 C across the five, and the wet bulb's -0.09 C becomes 0.00. The design dry-bulb's
  median error falls from 0.45 to 0.37 C, the summer afternoon's from 0.34 to 0.28.
- **Land stations only** does as well as any station on the dry-bulb and better on the bias and the summer afternoon. It
  is also the shore rule's mirror: shore cells from shore stations, land cells from land stations. A shore station can
  run cooler in summer than the land around it, so it isn't used for a land cell.
- **Not every measure improves in every state.** Michigan's wet bulb median goes from 0.10 to 0.22 C (its mean from -0.13
  to +0.02). Texas's design dry-bulb median goes from 0.40 to 0.45 C, while its bias goes from -0.32 to -0.02. Virginia's
  bias goes from -0.07 to -0.16 C, while its median falls from 0.73 to 0.43. Every state stays inside the check's limits
  (W2 0.75, W3 0.5, W4 0.4), and Wisconsin, which failed W3 at 0.60, passes at 0.18. The dew point's median rises a
  little (0.22 to 0.25 C).
- **The lapse step stays.** Without it Virginia does better (0.28 C), as cold air pools in its valleys, but the other
  four do worse, and the wet bulb runs warm (+0.05).
- **Not yet run: the places check** through the cooling model (design 0005's P criteria), which takes about half an hour
  a state. It runs after the model 1.9 cells, from the snapshots' runs.

**Built.** `quantile_mapping.correct` corrects a land cell from the land stations within 100 km (at most 4, 1/d^2, lapse),
`LAND_FROM_LAND`; a land cell with none that near is left as it is ("no land station within 100 km"). The method is
`qm-2`. `era5.candidates` takes the land stations near land cells as well, and `era5_check` judges W2-W4 on the land
cells as corrected.

**Decided (Claude for the overnight run; Andrew confirmed Nov 7).** Andrew's bar was that the correction lower land-cell
errors in all five states without raising the wet bulb. It does on the pooled stations and on the bias in every state but
Virginia, and not on every median. The bias is what moves every place's numbers the same way, so the run uses it. Andrew
(Nov 7): the gains at individual places outweigh the pooled summary statistics, so the correction stays.

## Nov 7, 2026: a place's own electric utility first (model 1.9; built, not released)

**What was wrong.** Outside Michigan a place's utilities come from the national territory layer, ranked by customers. A
large utility drawn over whole counties came ahead of the one that serves the place: Alliant ahead of Madison Gas &
Electric in Madison, Dominion ahead of the town utilities of Bedford and Culpeper.

**Rule.** `energy.is_own`: a utility comes first when it is named for the place (its name's words contain the place's name
without its kind), is not a cooperative, covers at least half of the place in the territory layer, and has at least 100 EIA
customers per km2 of the place it covers [A]. The density test keeps Columbus, Ohio on AEP Ohio: the City of Columbus's
utility covers 92% of the city in the territory layer but has about 19,000 EIA customers, 35 per km2 of what it covers;
AEP Ohio has 1.5 million. The threshold is set from that case, not from a published figure.

**Effect.** The first utility changes in 12 Virginia, 45 Texas, 75 Wisconsin and 79 Ohio places. Michigan's order comes from
its own territory data and is unchanged.

**Decided.** Andrew (Nov 7): kept for now. A more direct source for which utility serves a place (state commission
service-area records) may replace the name and density test later.

## Nov 7, 2026: model 1.9's ERA5 checks pass in all five states

Model 1.9's cell runs finished Nov 7 (1,507 cells, about 13 hours on one machine), and `waterledger era5 check` passes in
Michigan, Ohio, Virginia, Texas and Wisconsin ([era5-checks/](era5-checks/)). Wisconsin, which failed W3 and P3 on model 1.8,
now passes: the inland design dry-bulb's mean error is 0.18 C (was 0.60) and the hybrid average day's mean difference 4.4%
(was 6.8%).

| | W2 dry-bulb median | W3 dry-bulb mean | W4 wet bulb median | P2 hybrid avg | P3 hybrid avg mean | P4 hybrid peak | P5 towers avg |
|---|---|---|---|---|---|---|---|
| Limit | 0.75 C | 0.50 C | 0.40 C | 8% | 6% | 6% | 2% |
| Michigan | 0.27 | 0.03 | 0.22 | 5.4 | 0.1 | 5.3 | 0.2 |
| Ohio | 0.26 | 0.04 | 0.10 | 1.9 | 1.5 | 5.9 | 0.1 |
| Virginia | 0.43 | 0.16 | 0.18 | 3.2 | 1.0 | 4.6 | 0.2 |
| Texas | 0.45 | 0.02 | 0.17 | 5.0 | 1.6 | 4.0 | 0.3 |
| Wisconsin | 0.40 | 0.18 | 0.11 | 6.5 | 4.4 | 4.6 | 0.2 |

P4, the hybrid peak day, sits near its limit in every state (Ohio 5.9 of 6), where the first four states on model 1.7 were
0.5-3.2%. Not a weather bias: towers move 0.1-0.3% and the mean differences are small. The likely cause, not yet
tested, is that the glycol loop moved the hybrid's dry-to-wet switch, so the same small temperature difference between a
place's cell and its station moves more water. The limits were set from the earlier model and are not changed here.

## Nov 8, 2026: the cooling plant inside the building, the dew point mapping and the glycol (model 1.10)

The decisions and how they are built are in [design 0007](../design/0007-cooling-plants.md). This entry holds the evidence
behind them, the checks and what they do to the numbers.

**Decision (Andrew, Nov 8, 2026).**
- The cooling plant inside the building is a choice of three, with each plant's ranges sampled within it: `shared` (the
  default), `warm` and `chilled`.
- The dew point is mapped on its own quantiles (qm-3).
- The ERA5 check gains W7.
- The dry coolers' glycol takes propylene glycol's properties.
- One model version and one rerun cover all four.

On the chilled plant: "If it's a legitimate option shouldn't we do it?"

### Why the loops changed

Through model 1.9 every campus ran supply air at 27-35 C and its liquid-cooled racks on their own loop at 32-45 C. Both
ranges were cited, but neither is an operating point:

- **Supply air.** 27-35 C is the upper bound of the band supply air floats in at Lei and Masanet's large sites (2022,
  Table 3). Their lower bound is 10-18 C.
- **Liquid loop.** ASHRAE's W classes are capability ceilings. Each runs from 2 C up to its number, and the equipment must
  perform "over the entire environmental range" (ASHRAE TC 9.9, *Emergence and Expansion of Liquid Cooling in Mainstream
  Data Centers*, 2021, p. 8). Sampling 32-45 C treats two ceilings as a range of setpoints. No source does that.
- **What the model's liquid water is.** It is facility water, the water at the coolant unit's inlet (OCP, *30 C Coolant: A
  Durable Roadmap for the Future*, Rev 1.0, Oct 2024, p. 18). NVIDIA's 45 C for Vera Rubin is the rack's own liquid inlet,
  and facility water runs 3-8 K below it through the coolant unit (OCP 2024, p. 21: "around 4-8 C", 6 K in its study).

At model 1.9, the liquid-cooled share and the liquid loop's temperature were the two largest drivers of hybrid and assist
water in the sensitivity analysis (West Michigan, N = 8,192). Their total-order indices for hybrid's average day were 0.48
and 0.22. So the warm-water assumption carried the headline number.

### What the sources say about plants

| | What it shows | Source |
|---|---|---|
| One facility loop for air units and coolant units | At 30 C rack coolant: facility water 24/34 C, supply air 30 C, return 42 C; 80% liquid | OCP 2024, Fig. 10, p. 22 |
| | One heat rejection loop serving both the coolant units and the air handlers | Vertiv 360AI reference designs 006 and 007 (GB200; 2024-2025) |
| | Operators "commonly" run 18-24 C at the coolant units, because one loop also carries the air loads | Uptime Intelligence Update 373, Jun 10, 2025, p. 2 |
| A separate warm liquid loop | Fluid coolers at 37.2/47.2 C (adiabatic assist above 32 C), and a separate chilled water loop at 22.8/32.8 C for 27.8 C supply air | Schneider Electric Reference Design 109, Rev 11 (7.4 MW, GB200), pp. 1, 3-4, 7 (a third-party copy; Schneider's own PDF refused the download) |
| | Rack liquid inlet 45 C | NVIDIA Technical Blog, Aug 24, 2026 (Vera Rubin NVL72) |
| A conventional chilled-water plant | Recommended air for the H1 class 18-22 C | ASHRAE TC 9.9 2021, p. 14 |
| | Mechanical load basis: 11 K air rise to 29 C return air, so about 18 C supply | ASHRAE 90.4-2022 Addendum g (Jan 31, 2024), p. 6, note 4 |
| | Zone 5A worked example: air handler supply 18-19 C, chilled water 6.7/13.3 C | ASHRAE 90.4 supplemental file (Albany, NY; Sep 3, 2020), pp. 6-7 |
| | 22% of operators use direct liquid cooling | Uptime Institute Cooling Survey 2024 (n = 964) |
| Supply air in designs | Schneider 27.8 C; OCP 30 C; Meta's reference band 18.3-29.4 C; ASHRAE's recommended upper limit 27 C | Schneider RD109; OCP 2024; OCP/Meta liquid cooling deck (2021), p. 7; ASHRAE TC 9.9 2021, p. 15 |

**Where the sources disagree.**
- **Typical facility water.**
  - Uptime, in practice, 2025: 18-24 C.
  - Uptime, 2024: "converging around 32 C".
  - Schneider's dedicated loop: 37 C.
  - LBNL's 2024 report assumes W45 for liquid-cooled AI (Shehabi et al., Table 4.3, p. 43).
- **Direction.** ASHRAE (2021, pp. 17, 20) expects facility water to fall. NVIDIA (2026) designs for higher.

The plant choice is how the model takes that disagreement in, rather than settling it. The shared loop is the default
because it is the most common documented plant, and it is conservative for water and power where a community needs it to
be [judgment]. A warm loop stays available to an applicant who documents one.

The plants' ranges and their sources are in design 0007's table. These are assumptions [A]:
- the shared and warm plants' 24 C supply-air floor;
- the warm plant's 30-42 C liquid loop (42 = NVIDIA's 45 C rack inlet less about 3 K) and its 0.7-1.0 liquid share;
- the chilled plant's 0-0.2 liquid share.

An air-cooled hall is the shared plant with a liquid share near 0, not a plant of its own. At West Michigan on Nov 7, an
air-cooled range (0-0.2) gave hybrid water within 1% of the shared loop's.

### The dew point mapping (qm-3) and W7

**What was wrong.** qm-1 and qm-2 mapped temperature and the dew-point depression, each on its own quantiles. On a hot day
the temperature correction raised the dew point with it. The diagnosis (Nov 7) put model 1.9's corrected peak days at
model 1.9's checked places at +0.72 C of wet bulb in Michigan and +0.35 C in Ohio, against their stations. That is about
37 more hours a year above a 22 C wet bulb.

**The fix.** qm-3 maps the dew point on its own quantiles, kept at or below the temperature. The lapse rate moves
temperature only [A].

**W7.** The check now asks that corrected cells' mean error in the 1-in-10-year peak day's mean wet bulb be at most
0.5 C [A]. qm-2's Michigan cells would fail it.

**The check on model 1.10** (Nov 8, all five states; reports in [era5-checks/](era5-checks/)). Every state passes every
criterion. The dry-bulb criteria (W2, W3, W5, W6) are unchanged from model 1.9, as they should be. These moved:

| | W7 peak-day wet bulb | W4 0.4% wet bulb, 1.9 to 1.10 | P2 hybrid avg, % | P4 hybrid peak day, % |
|---|---|---|---|---|
| Limit | 0.5 C | 0.4 C | 8 | 6 |
| Michigan | 0.17 | 0.22 to 0.10 | 5.4 to 4.3 | 5.3 to 4.1 |
| Ohio | 0.16 | 0.10 to 0.13 | 1.9 to 2.5 | 5.9 to 5.1 |
| Virginia | 0.02 | 0.18 to 0.20 | 3.2 to 3.1 | 4.6 to 3.9 |
| Texas | 0.06 | 0.17 to 0.13 | 5.0 to 4.5 | 4.0 to 3.8 |
| Wisconsin | 0.02 | 0.11 to 0.21 | 6.5 to 6.0 | 4.6 to 3.7 |

**The trade-off.** Peak days are closer to the stations in every state, and so is hybrid's peak-day water. The 0.4% design
wet bulb is a little looser in Ohio, Virginia and Wisconsin; Wisconsin's median doubled, to about half its limit. Mapping
the dew point fits the hot humid days and gives some of that back at the design wet-bulb percentile. Peak-day water is
what the pages report, so the trade is taken.

The check's places were drawn from the Nov 7 snapshots, since no 1.10 snapshot existed yet. The weather, correction and
model were 1.10's.

**Still open.** Hybrid's peak day still runs 4-5% above the stations' own records in most states. The Nov 7 diagnosis
found that half of it is in raw ERA5 and that the dew point accounts for little of it. A lead not yet tested: corrected hot
days keep about 0.5 C less daily range, so their nights are warmer.

### The glycol

- **Through model 1.9.** The dry coolers' glycol loop took water's heat capacity and density [A].
- **Now.** Propylene glycol at 30-40% by volume [A], between Dow's 30% and 40% tables at 20 C: 3.870 and 3.701 kJ/kg/K,
  1,025.2 and 1,036.9 kg/m3 (DOWFROST Technical Data Sheet, Form No. 180-01314-1019).
- **Why 30-40%.** That is the span from burst to freeze protection in a Great Lakes winter: Dow's freezing points are -12.7
  and -21.1 C.
- **Not counted.** Glycol's higher viscosity would also add pump pressure [A].
- **Effect.** The pump moves a little more fluid in the dry plant's economizer hours. A dry plant takes 0.07-0.2% more
  electricity than towers in freezing hours, where it took about the same.

### What it does to the numbers

The ERA5 cell runs, model 1.9 against model 1.10. The figures are each state's median across its cells of the p50, per
100 MW of IT. Water is in MGD and power in MW. All five states' runs are complete (1,507 cells; Nov 8, about 7 hours on
one machine on the compiled loop).

**The default (shared loop) against model 1.9:**

| | Hybrid avg day | Hybrid peak day | Towers avg day | Towers peak day | Hybrid power, avg | Hybrid power, peak day |
|---|---|---|---|---|---|---|
| Michigan | 0.033 to 0.046 (+39%) | 0.62 to 0.74 (+19%) | 0.65 to 0.66 (+1%) | 0.89 to 0.95 (+7%) | 74.2 to 76.2 | 86.3 to 92.9 |
| Ohio | 0.050 to 0.068 (+36%) | 0.59 to 0.71 (+20%) | 0.66 to 0.68 (+2%) | 0.90 to 0.95 (+6%) | 74.6 to 77.3 | 86.5 to 93.2 |
| Virginia | 0.063 to 0.085 (+34%) | 0.60 to 0.71 (+19%) | 0.68 to 0.69 (+3%) | 0.91 to 0.96 (+7%) | 75.1 to 78.1 | 86.6 to 93.3 |
| Texas | 0.117 to 0.153 (+30%) | 0.63 to 0.74 (+16%) | 0.71 to 0.74 (+4%) | 0.93 to 0.99 (+6%) | 76.1 to 80.2 | 87.2 to 93.7 |
| Wisconsin | 0.034 to 0.047 (+38%) | 0.63 to 0.75 (+19%) | 0.65 to 0.65 (+1%) | 0.90 to 0.96 (+6%) | 74.2 to 76.2 | 86.3 to 93.0 |

**What changes in the three plants (Michigan, model 1.10):**

| Plant | Hybrid avg day | Hybrid peak day | Towers avg day | Towers peak day | Hybrid power, avg | Hybrid power, peak day |
|---|---|---|---|---|---|---|
| warm | 0.033 | 0.61 | 0.65 | 0.88 | 73.8 | 84.9 |
| shared (default) | 0.046 | 0.74 | 0.66 | 0.95 | 76.2 | 92.9 |
| chilled | 0.048 | 0.78 | 0.71 | 1.00 | 82.4 | 97.1 |

**What happens.**
- **Hybrid and assist go wet more.** The shared loop's water is colder, so hybrid and assist reach their switch point
  sooner. Average-day water rises by 30-40%, and peak-day water by about a fifth (Texas, already wetter, by less).
- **Towers withdraw a little more.** The chillers run more hours, and their compressors' heat goes out through the towers.
- **Every design takes more electricity.** On the peak day the default takes about 5-7 MW more per 100 MW of IT.
- **Dry plants' water** (staff use and loop top-ups only) doesn't move.
- **The plants span a wide range.** The chilled plant takes about 6 MW more than the shared loop on average.

The warm plant comes out within 2% of model 1.9's hybrid water in every state. It isn't model 1.9's plant: its liquid
share is 0.7-1.0 and its supply air 24-30 C. So this doesn't separate the weather and glycol changes from the plant's.

The spread between plants is larger than the spread within one, as the Nov 7 study expected. So the default carries the
headline number. That is why the cooling systems page describes the plants and the detailed calculator lets the reader
pick one.

**Not done for this release.** The sensitivity analysis at model 1.10 (Andrew, Nov 8: the calculations go out first). It
ranks what drives the numbers and changes none of them. The detailed calculator's sensitivity section waits for it.

## Nov 8, 2026: the cooling runs' hours compiled (model 1.10's runs; the numbers unchanged)

**Decision (Andrew, Nov 8, 2026: "Yes start 1 and 2").** The Monte Carlo's hourly heat balance and water run through a compiled
kernel (`waterledger_models.datacenter.kernel`, Numba), and the weather's own terms are worked out once per location instead of
once per draw. `physics.py` stays the model and the reference; the kernel follows it step by step. No model parameter or
equation changes, so the model version doesn't either.

**Why.** Model 1.10 runs three cooling plants per cell, so a cell is 4,812 runs of the heat balance (3 plants x 4 designs x
401 draws) over 263,000 hours, each hour three times (the run's load, the peak day's, every computer at capacity). On the
Nov 4 code that came to about 92 s a cell at twelve workers, about 40 hours for the five states. A profile of one cell (30
years, Nov 8, with the rerun loading the machine) put 64% of the time in `physics._loop` and 18% in psychrometric functions,
mostly Python's cost for each of about sixty NumPy steps per block, and terms of the weather recomputed for every draw.

**What changed.**
- **One pass per hour.** Each hour's heat balance, water and outside-air moisture are worked in one compiled function, in the
  order `physics.py` works them, with no in-between arrays.
- **Weather terms once per location** (`kernel.weather_terms`): saturation pressure at the dry-bulb, saturated enthalpy at the
  wet-bulb and the evaporative ratio's curve, with `physics.py`'s own NumPy functions.
- **Terms shared by the three loads.** The loads differ only in utilization, so the economizer share, the chillers' COPs,
  the tower's enthalpy difference and the dry coil's air rise are worked out once per hour for all three. The kernel refuses
  loads that differ in anything else.
- **The dehumidifying loop is skipped in hours it carries no heat**, where it gives exact zeros.
- **Division** follows NumPy's rules (`error_model="numpy"`).
- **The fan affinity law's cube is `x * x * x`**, where NumPy calls `pow(x, 3)`. This is the one step that can differ, by a
  unit or two in the last place (at most 3.6e-16 of a value in the tests). Everything else is the same to the bit.

**Same numbers.**
- **Hourly.** `tests/test_kernel.py` holds every hourly series, for every design in every plant, over the West Michigan test
  weather and over an extreme set (-35 to 45 C, 5-99% humidity, the switch points), to 1e-12 of `physics.py`. A change to the
  physics there that isn't made in the kernel fails it.
- **Through a location's Monte Carlo.** The same test compares `run_location` both ways for every plant.
- **A real cell.** Michigan 42.75_-85.50, rerun in full (three plants, 401 draws, ERA5 1995-2024 with its station
  correction) on the kernel, matches all 1,512 numbers of the rerun's stored result to the bit.
- **Unchanged.** The golden test and the mass and energy balance tests pass unchanged.

**Timings** (Apple M3 Max, one process, with the 12-worker rerun on the same machine; 30 years of hours):

| | Per draw and design | Speed |
|---|---|---|
| NumPy (Nov 4 blocks) | 228 ms | 1 |
| Compiled, same to the bit (division rule, loop skipped) | 127 ms | 1.8x |
| Compiled, the cube as `x * x * x` | 84 ms | 2.7x |
| Compiled, terms shared by the three loads | 51 ms | 4.5x |

The full cell above took 236 s on one worker, against about 1,100 s per worker-cell on the Nov 4 code (4.7x). What remains
is the kernel (about 60%) and the daily statistics (about 30%).

**Alternatives considered.**
- **A GPU on the Mac.** Apple's GPUs have no 64-bit arithmetic, and the model stays in 64-bit (Andrew, Nov 4).
- **A data-center GPU** (A100, H100), with every draw and hour its own thread: likely a second or so per cell. The kernel's
  hour is a plain function of scalars, which Numba can also compile for NVIDIA GPUs, so this stays open. Not needed now.
- **More draws at once on the CPU.** The workers already keep every core busy; on Nov 4, wider arrays across draws were slower.
- **Keeping `pow` for the cube** keeps every hourly value to the bit, at 127 ms instead of 84. The difference is far below
  any digit Water Ledger shows, and the real cell's results matched to the bit either way.

**Dependency.** `waterledger-models` now requires `numba` (0.60 or later) with `numpy`.

## Nov 8, 2026: a power plant's withdrawal is at least its consumption (next release; built, not released)

**What.** Three plants in EIA's 2024 cooling data report water consumed and none withdrawn: Stanton Energy Center, FL
(1,270 MG consumed; EIA water type "Reclaimed"), Kings Mountain Energy Center, NC (631 MG) and Ingleside Cogeneration, TX
(622 MG). A plant can't consume water it didn't take in, so their withdrawal is now set to their consumption [A], and they
are flagged. The likely cause is water that EIA's withdrawal leaves out, reclaimed or bought from a utility; Stanton's
water type says so for that plant, and the other two are not confirmed. Plants that report a withdrawal keep their
treatment (flagged consumption above withdrawal is still held to the withdrawal). The rule is the same in every state
and every year the build reads (2022-2024).

**Why.** The balancing-authority table for hourly grid water (design 0008) needed it to close, and Andrew decided (Nov 8)
that both tables follow one rule.

**Effect.** Withdrawn power plant water per kWh: Florida 46.562 to 46.582 L/kWh, North Carolina 33.057 to 33.077; Texas
moves under the table's rounding. The added water is fresh. Consumption, the coal and nuclear options, and every other
state are unchanged. The build before the change reproduces the published tables exactly from the same inputs.

## Nov 9, 2026: the grid's water hour by hour in the cell runs (model 1.11)

The design is [0008](../design/0008-power-at-the-grid.md), part 1. This entry holds the run, its checks and what it gives.

**What.** Every ERA5 cell run now gives the campus's water at the power plants of each balancing authority (BA) serving
the cell's places, for its own hourly electricity. Each draw is reported on the average day and the 1-in-10-year peak day
(at the peak load), as consumed and withdrawn, with the average mix and the marginal mix.
- **The BAs.** A cell takes the BAs of the utilities on its places, from the snapshot's energy data. Michigan's cells take
  MISO and PJM by Michigan's own rule.
- **The fit.** Each BA's table is fit on its EIA-930 hours, binned by month, hour and the cell's own corrected
  temperature, then applied to the run's 30 weather years.
- **The hours.** The run's local standard time is shifted to UTC by round(lon / 15) hours to meet EIA-930's.
- **What it leaves out.** Imports are not counted: each BA's own generation stands for the power it delivers.
- **What doesn't change.** The annual power options (the state table) are unchanged.

**Which years (Andrew, Nov 9).** The table is fit on every hour the grid data and the cell's weather share, 2019-2024.
The ERA5 files end Jan 1, 2025. Plant water per MWh fell over those years as coal retired. Generation-weighted, from the
EIA-930 hours (gal/MWh consumed / withdrawn):

| BA | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|
| MISO | 344 / 13,779 | 320 / 12,504 | 329 / 13,364 | 305 / 12,217 | 292 / 11,341 | 283 / 10,832 | 286 / 11,183 |
| PJM | 298 / 10,479 | 288 / 10,138 | 289 / 10,056 | 280 / 9,775 | 269 / 9,467 | 263 / 9,288 | 264 / 9,350 |
| ERCOT | 269 / 4,139 | 254 / 3,846 | 249 / 3,814 | 234 / 3,553 | 222 / 3,313 | 206 / 3,070 | 204 / 3,045 |

The six-year fit runs about 10-16% above 2024 for consumption. Scaling each BA to its latest year was considered. Andrew
kept the six years: the number is for the years a campus runs, and the last few years are a fair stand-in for the next
few [judgment]. The trend has fallen every year to 2024, so the six-year figure is likely a little high for the coming
years. 2025 held level with 2024, and coal retirements are being deferred for new load. The 2024 plant table behind the
annual power options and these hours differ in basis. That will be stated where the two appear together.

**Checks.**
- **Closure.** A test holds each draw's plant water to the campus's electricity times a constant factor, on the average
  day and the peak day, to 1e-12.
- **Cooling results.** Every cooling result outside the grid matches model 1.10 in all 1,507 cells. Sixteen values differ
  in the last bit (at most 4e-16, relative), from summation order.
- **Run time.** The grid adds about 12% to a run.
- **ERA5 checks** (Nov 9, all five states; reports in [era5-checks/](era5-checks/)). Every state passes, with every
  criterion's value the same as model 1.10's, since the weather and cooling are unchanged.
- **Snapshots.** The 2026-11-09 snapshots pass their checks, with the same coverage as 2026-11-08's. Virginia's utility
  coverage is 0.978: the seven places below.

**Coverage.** Every place in Michigan, Ohio, Texas and Wisconsin has a BA. Seven of Virginia's 322 places have no utility
in the snapshot's energy data, including Appalachia, Norton and Waynesboro, so two cells (37.00, -82.75 and 38.00,
-79.00) have no grid water. Those places' estimates have no hourly grid water; the rest of their numbers are unaffected.
This is a gap in the service-territory data, left for the utility service-area work.

**What it gives.** Medians across each state's cells of the p50, per 100 MW of IT, shared loop. The gal/MWh column is plant
water over the campus's own electricity, hybrid cooling.

| State | BA (cells) | gal/MWh consumed / withdrawn / marginal consumed | Hybrid consumed, avg / peak day (MGD) | Hybrid withdrawn, avg (MGD) | Towers consumed, avg / peak day (MGD) |
|---|---|---|---|---|---|
| Michigan | MISO (272) | 313 / 12,379 / 277 | 0.573 / 0.776 | 22.65 | 0.557 / 0.739 |
| | PJM (272) | 283 / 9,951 / 177 | 0.517 / 0.699 | 18.21 | 0.503 / 0.672 |
| Ohio | PJM (203) | 283 / 9,964 / 177 | 0.525 / 0.702 | 18.48 | 0.506 / 0.673 |
| Virginia | PJM (144) | 283 / 9,967 / 176 | 0.530 / 0.704 | 18.68 | 0.509 / 0.674 |
| Texas | ERCOT (523) | 238 / 3,609 / 237 | 0.458 / 0.623 | 6.95 | 0.436 / 0.590 |
| | SPP (184) | 229 / 6,774 / 275 | 0.435 / 0.638 | 12.88 | 0.413 / 0.600 |
| | MISO (99) | 313 / 12,389 / 278 | 0.608 / 0.787 | 24.02 | 0.579 / 0.761 |
| Wisconsin | MISO (283) | 313 / 12,365 / 277 | 0.573 / 0.771 | 22.63 | 0.557 / 0.734 |

Smaller BAs: Ohio has MISO (8 cells) and LGEE (2). Virginia has TVA (5), DUK (1) and CPLE (1). Texas has EPE (8) and
PNM (5). Wisconsin has PJM (10) and SPP (1).

**What it means.**
- **Against hybrid cooling.** A hybrid campus's water at the power plants is about ten times its own average-day cooling
  water (0.046 MGD at Michigan's median, model 1.10). It is close to what a tower campus uses on site (0.66 MGD).
- **Withdrawal.** MISO's and PJM's withdrawal is large, from once-through coal and nuclear. It is returned to its source,
  not used up.
- **Dry plants.** A dry plant draws more power, so it takes slightly more water at the power plants than hybrid (Michigan
  MISO 0.576 MGD).
- **The marginal mix.** It sits below the average in PJM (177 against 283) and about level in MISO and ERCOT.

## Nov 10, 2026: battery cell plants, and one model version for every water user type (model 1.12)

The design is [0009](../design/0009-battery-cell-plants.md); the evidence is in
[battery-plant-water.md](../research/battery-plant-water.md) and [battery-cell-parameters.md](../research/battery-cell-parameters.md).
This entry is the long form of what model 1.12 adds. No data center or place number changes.

**What.** `waterledger_models.battery` estimates a battery cell plant's heat, electricity, fuel and water hour by hour,
per GWh/yr of cell capacity, at full output by default (0009, decision 2) or over a sampled utilization.
- **Water follows heat.** Making a kWh of cells takes 23-42 kWh of electricity and fuel [A] (Kuki et al. 2025, Table 1;
  UKBIC 2022; Degen et al. 2023; Dai et al. 2019), nearly all in electrode drying, dry rooms and formation. A share of
  it (0.40-0.66 [A]) reaches the cooling water, part on chilled water and part on a warmer process loop. The dry rooms'
  make-up air adds a load that follows the outdoor enthalpy. The towers, hybrid and dry coolers, loops, chillers, pumps
  and fans are the data centers' (`heat_rejection`), and the lake design is the data centers' once-through cooling
  (`once_through`, Diehl et al. 2013). The cycles of concentration are the data centers' 3-6 (Andrew, Nov 9), since the
  plants' own documents don't support another range.
- **Process and staff water**: purified water for anode slurry (evaporated in the dryers), water leaving in recovered
  NMP, other purified water, the purification's reject, boiler make-up and blowdown; staff water follows the people on
  site. Coil condensate is not counted [A] (under 1% of the plant's water).
- **Returns by destination.** Tower blowdown, process returns and staff water go to the sewer, as every EA with a
  discharge sends them (Lansing's 0.56 MGD to the sanitary sewer, DOE/EA-2189-S1, p. 19; BlueOval SK's to the Megasite
  and Hardin County plants, DOE/EA-2201, pp. 22 and 36; DOE/EA-1690, Table 2-5). A plant with its own permit may
  discharge blowdown directly [A]. The lake design's once-through water, less the evaporation its heat drives, goes back
  to the source.
- **Balances.** Energy closes every hour (electricity, fuel and the outdoor air's heat against the heat rejected, the
  exhaust, flue and envelope losses and the fans' heat). Mass closes: withdrawn = consumed + returned, returned =
  to_sewer + to_source. Both are held by tests.
- **Coupling.** `BatteryCellBmi` (BMI 2.0) reports Basin Ledger's water user roles, the two returns, electricity and fuel;
  each step matches the hourly physics to 1e-12. Water limits and dissolved mass wait for the plant's limited physics.

**Chemistry (Andrew agreed, Nov 10).** 0009 first had chemistry recorded with no effect, because the EAs show no
difference. Every EA plant with a water figure makes nickel cells, so the EAs cannot show one. Degen et al. (2023) find
the same energy per m2 of electrode for every chemistry (5.2 kWh/m2) and LFP needing about 1.67 times the area per kWh
(37.5 kWh/kWh against 22.4 for NMC811). Thicker LFP electrodes in large prismatic cells narrow that, so an LFP plant
samples a factor of 1.2-1.7 [A] on its energy per kWh; its heat and cooling water follow. The anode slurry water stays as
NMC's [A], about 1% of the plant's water. At West Michigan weather, a 43.75 GWh/yr towers plant's median withdrawal goes
from 1.05 to 1.46 MGD. Considered: chemistry recorded only, which would give an LFP plant (Ford's Marshall plant, in
Michigan) an NMC plant's water. Open: no LFP plant has a public water figure to check the factor against.

**Checked, not fit** (Nov 10). Each plant with a projection in a DOE environmental assessment, at its own location
(Open-Meteo hourly weather, 2015-2024) and size, towers, NMC, full output, 200 draws, p10-p90 (median) in MGD
(`examples/battery_cell_plants_ea_check.py`). Every EA figure is a projection made before the plant ran.

| Plant | GWh/yr | Withdrawn | Consumed | To sewer |
|---|---|---|---|---|
| BlueOval SK, Stanton, TN | 45 | 0.89-1.56 (1.20); EA 1.2 | 0.65-1.13 (0.87); EA 0.87 | 0.22-0.44 (0.30); EA 0.33 |
| BlueOval SK, Glendale, KY | 82 | 1.59-2.73 (2.11); EA 2.4 | 1.14-1.99 (1.54); EA 1.74 | 0.39-0.78 (0.54); EA 0.66 |
| Ultium, Spring Hill, TN | 50 [A] | 0.98-1.70 (1.31); EA 1.4 | | |
| Ultium, Spring Hill, peak day | 50 [A] | 1.23-2.22 (1.66); EA 1.85 | | |
| StarPlus, Kokomo, IN, maximum against the peak day | 67 | 1.65-3.00 (2.23); EA 2.59 | | |
| KORE Power, Buckeye, AZ | 12 | 0.25-0.43 (0.33); EA 0.45 | | |
| Ultium, Delta Twp (Lansing), MI | 43.75 | 0.80-1.38 (1.06); EA 1.5-1.7 | 0.58-1.01 (0.78); EA 0.94-1.14 | 0.20-0.40 (0.27); EA 0.56 |

- Four of six inside the 80% range, and Stanton's three figures on the medians. Buckeye is just above, Lansing well above.
- Lansing projects the most water per GWh/yr of any plant (34,300-38,900 gal/day against Stanton's 26,700 and Glendale's
  29,300). The "consumption about 20% low" read from Lansing on Nov 9 was about Lansing's projection, not a bias: at
  Stanton and Glendale the consumed share matches. The evaporative ratio below 1 (Rutberg et al. 2011) stays a stated
  departure for every user.
- Spring Hill's size is not in its EA; at GM's 50 GWh/yr (unverified) its median is 6% below. Its peak-to-average, 1.32,
  against the model's 1.27-1.37 across these plants, is the one check of the peak day.
- Buckeye's "closed-loop chiller water" describes the chilled loop, not how the heat leaves, so it is no check of the dry
  design (which gives 0.05 MGD there). There is no public check of the dry design.
- Kokomo's 2.59 MGD is a maximum, and its EA's own figures disagree (3,300 gpm is 4.75 MGD).

**Sensitivity** (Nov 10; `docs/methods/sensitivity/battery/`). Sobol' (Saltelli et al. 2010, Jansen 1999) and Morris
indices at full output, NMC, West Michigan weather, N = 4096, with the data center analysis's functions unchanged.
- **Towers**: the plant energy per kWh (ST 0.50) and its share to the cooling water (0.35) carry about 85% of the
  withdrawal's variance. Cycles carry the sewer flow (0.56) but little of the withdrawal (0.07). The outdoor air share
  moves only the peak day (0.10-0.13).
- **Dry and hybrid**: process water leads, boiler make-up first (withdrawal ST 0.27 dry, 0.19 hybrid).
- **Electricity**: the plant energy and its electricity share, about 0.5 each.
- The one warning is the lake design's withdrawal, whose S1 sum to 1.03-1.05: sampling error.
- So the parameters to source next are the plant energy per kWh (a measured figure, when any plant reports one) and
  boiler make-up. None has a single sourced value, so none moves from sampled to set (0009, decision 7).

**One model version (Andrew, Nov 10).** Design 0010 had each water user type carry its own model version. Andrew set
that aside: most number changes are to shared pieces (the heat rejection, the grid, the weather correction, the places'
water and power), which would raise several versions at once, and the place data would need its own. So
`MODEL_VERSION` stays one number for every type, raised by a minor step when any number changes, and
`waterledger_models.MODELS` records from 1.12 the types each version changes and the model of the snapshots it reads.
Model 1.12 changes battery plants only, so it skips the snapshots and reads model 1.11's snapshots and cell runs
(`snapshot_model()`). Nothing is rebuilt to the same numbers, and a data center estimate under 1.12 names model 1.11,
the model of the data it read. The golden cooling data is identical apart from its label.

**What doesn't change.** Every data center result matches model 1.11 to the last bit (the heat rejection, once-through
cooling and daily statistics moved out of `datacenter` unchanged, held by tests against values from before the moves).
waterledger.org is unchanged, and battery plants don't go on it until Andrew decides (0009, decision 5). The plant's
place-based estimate comes with 0010's water user types.

## Nov 10, 2026: battery cell plants under the standard treatment (model 1.12)

**Decision (Andrew, Nov 10).** Every water user type gets what data centers get, from shared code, unless its physics has
no counterpart, and the exception is stated ([0010](../design/0010-water-user-types.md), "The standard treatment"). Checked
against that list, battery cell plants lacked three things data centers have: the assist design, water at the power plants,
and a full-capacity peak when utilization is sampled. Each is closed through a shared piece, not inside the battery model,
so the next type gets it the same way. The shared Monte Carlo runner itself comes in the next release, with the power
supply types. No data center or place number changes.

**Assist.** The data centers' adiabatic pads (model 1.3) move to `heat_rejection` unchanged: the pads cool the air ahead of
the dry coils by their effectiveness times the wet-bulb depression above the switch point, evaporating in proportion to the
heat, with a bleed of 0-0.5 of their evaporation [A] (EVAPCO 2019; ASHRAE 2016, ch. 41; SCE ET13SCE1020, 2015). A battery
plant's switch point is its own (its process loop's limit plus the margin). Below it, assist is the dry design hour for
hour; above it the cooler air takes chiller power off. At central values on the West Michigan test weather, a battery plant
on assist consumes more than dry and about 10% more than hybrid, both going wet from the same switch point; data centers'
assist and hybrid are about equal too (model 1.10). The 0009 note had left assist out as "the data centers' own"; that
reason fell with the standard.

**Water at the power plants.** `grid.RunWater` is the one function that turns a run's hourly electricity at its own and its
peak-day load into each balancing authority's plant water, average day and 1-in-10-year peak day (design 0008). The data
center run now calls it, and the battery run does too (`grid=`). A cell plant has no load factor, so its peak day is at
the run's own output. A test holds it to closure: with a constant factor, every run's plant water is its electricity times
the factor. As an estimate of the size (not a run with the fitted table): a 43.75 GWh/yr towers plant's 94 MW at full
output, at the 313 gal/MWh consumed and 12,379 withdrawn of Michigan's MISO cells (model 1.11, methods log Nov 9), is about
0.70 MGD consumed and 28 MGD withdrawn at the power plants. That is close to the plant's own 0.78 MGD consumed.

**Full capacity.** `withdrawn_peak_full_capacity` and the 1-in-10-year highest hour of electricity are worked at full
output, as data centers work theirs with every computer at capacity. At full output (the headline) they are the run's own;
with `utilization="sampled"`, each run is also worked at full output.

**The data centers' numbers.** Before the moves, the data center Monte Carlo was recorded on the West Michigan test weather,
every cooling plant and design, 12 draws, compiled and NumPy, with two balancing authorities whose water per MWh changes
hour by hour (`tests/data/datacenter_before_runner.json`). After the moves all 2,496 values match it to the bit on macOS.
The test holds it to 1e-12, since CI's Linux NumPy differs from macOS in the last bit of some values; the heat rejection
move's own record (Nov 9) is held the same way for the same reason.

**Sensitivity, with assist** (`docs/methods/sensitivity/battery/`, N = 4096, no warnings). Assist's withdrawal is led by
the plant energy per kWh (ST 0.16) and boiler make-up (0.15), then the share to the water (0.11); its sewer flow by the pads'
bleed (0.23), which also moves its peak day (0.16) with the coil's air rise (0.12). The other designs' indices moved by
sampling noise only (at most 0.034), since two shared parameters changed the sample.

**Still open, stated in 3.16.0.** The battery Monte Carlo loop is still the type's own until the shared runner. The BMI
component has the roles but no withdrawal limit, dry mode or dissolved mass, which need the plant's limited physics
(design 0006). Battery plants are not on waterledger.org, so no short-form page changes.

## Nov 10, 2026: the shared Monte Carlo runner (model 1.13)

The design is [0010](../design/0010-water-user-types.md), step 2a, under its standard treatment. `waterledger_models.runs` owns
the Monte Carlo at a location for every water user type: the draws loop, the standard loads (the run's, the peak day's, full
capacity), the daily statistics, water at the power plants (`grid.RunWater`), the result names and the summary. A type gives
its designs, its draws and each draw's hours. Data centers keep their compiled kernel. Both types were recorded before the
move, every design, plant or chemistry, with hourly grid water (`tests/data/datacenter_before_runner.json`,
`battery_before_runner.json`); after it, every value matches to the bit except the power figures, which the runner works from
the hourly MW with one formula for every type (data centers' `power_mw_avg` and `power_mw_peak_1in10` within 4.1e-16 relative,
cell plants' three within 4.9e-16). Keeping each type's own order of multiplication would have meant a scale per statistic in
the contract; Andrew agreed it was not worth it. No number changes in any sense that matters, and the golden data moves only
in those bits.

## Nov 10, 2026: power supply scenarios: new gas, solar and wind (model 1.13)

The design is [0014](../design/0014-power-supply-scenarios.md), decided by Andrew on Nov 10 with his notes; the evidence is the
research note [power-supply-water.md](../research/power-supply-water.md). Andrew widened the scope the same day: hypothetical
new supply is modeled from public data, while real plants, lines and substations are never profiled.

**What.** A scenario is resources (new PV, new wind, a new gas plant) and a residual rule: the grid by default, since most
campuses with their own power stay connected, or islanded, which is planned at some sites. For each Monte Carlo draw, hour by
hour at the run's load and the peak day's: renewables serve first and their surplus is exported with no water credit; a gas
plant serves a firm MW or the rest; what remains goes to the grid or is unserved, and unserved hours are always reported. Plants
are sized once from the user's central draw: renewables by share of annual MWh, gas at N+1 for the 1-in-10-year highest hour at
full capacity at the place's 0.4% design dry-bulb. The balance closes every hour, held by tests.

**The gas plant** is a water user type on the shared cooling physics. Each hour: unit capacity derates above 15 C (combustion
turbines 0.9-1.0%/K, EPA CHP Catalog p. 3-10; combined cycle 0.3-0.5%/K wet and about 0.7% dry, Sathaye et al. 2011); heat rate
from new plants' ISO values (combined cycle 6,200-6,450 Btu/kWh HHV, EIA AEO2023 Table 1, NETL Rev. 4a) rising with temperature
and part load; condenser heat a share of the losses (NETL B31A: 391 of 628 MW, sampled 0.55-0.65 [A]) through the shared towers,
hybrid, assist, dry coolers or lake; NOx injection water at a water-to-fuel ratio of 0.5-1.0 (AP-42 sec. 3.1.4.1) and inlet
cooling water from the air flow (NETL B31A) and the rise in humidity ratio. Cooling fans and pumps are in the auxiliary share,
not worked from `heat_rejection.loop`, which models a facility loop with chillers; that departure from the design is stated.
Outages are drawn hour by hour, independently [A]: real forced outages last days, so long runs of unserved hours are understated.

**Where its wastewater goes** (decision 10, research note sec. 8, agreed). Of 108 combined cycle plants on towers in service since
2005 (EIA-860 in aggregate), 42 discharge to the water they draw from, 18 to a sewer, 14 to a different water body and 11 nothing.
Defaults: a combined cycle on wet cooling drawing surface water returns to its source; on wells or a utility's water it follows
the sewer rule; dry combined cycle, turbines, engines and fuel cells send their small flows to the sewer [A]. The different-water
case, 13% of plants, became a new optional return role for every type, `to_stream`; zero liquid discharge counts the wastewater
as consumed.

**Checks, nothing tuned.**
- **Derate:** a combustion turbine at 100 F gives 78% of its rating, against the CHP Catalog's 80%.
- **NETL at ISO weather:** a combined cycle on towers, 15 C, 60%, 4 cycles, NETL B31A's heat rate: 158 and 206 gal/MWh consumed
  and withdrawn against NETL's 186 and 240, about 15% low. The gas sensitivity analysis puts the shared evaporative ratio first
  (ST 0.52), 0.77 at 15 C, then the condenser share (0.37).
- **EIA's fleet, 2024, in aggregate** (`docs/methods/power_supply/eia_check.py`; region-months of 35-45 plants): Great Lakes 195 /
  242 gal/MWh reported against 155 / 196 at a new plant's heat rate and 218 / 275 at the fleet's own (7,507 Btu/kWh); Texas 203 /
  241 against 170 / 215 and 286 / 362 (8,342, likely raised by cogeneration plants exporting steam). The level is mostly the heat
  rate: the fleet is older than the new plants scenarios build. The model's summer-to-winter swing is smaller (1.16 against 1.34
  in the Great Lakes): its heat rate rises little with temperature and the fleet runs duct burners and part load in summer. Open.
- **A year of West Michigan weather** lands inside the published ranges (Macknick et al. 2012; Meldrum et al. 2013; USGS): towers
  139-170 consumed and 178-220 withdrawn, the low side; lake 72-101 and 12,600-18,700; dry 0; hybrid and assist 2-15; a turbine
  with water injection 29-50.
- **N+1 sizing** carries the peak hour at the design dry-bulb; its overbuild follows the unit size (21% over the peak with 20 MW
  engines, about 90% with 50 MW turbines), against the IEA's 30-70%, so it is reported beside the result rather than asserted.

**Solar and wind.** PV follows the PVWatts chain (Dobos 2014) in numpy and matches pvlib's hour by hour within 0.04% of the AC
rating over a test year; wind uses the IEA 3.4 MW reference turbine's curve (NREL turbine-models, commit e9e4ccc). Both read ERA5
radiation and 100 m wind from the same open copy and cells as the user's weather: at West Michigan (42.75, -85.50, 1995-2024, no
hour missing), tracking PV 22.3%, fixed 19.2%, wind 27.9% at central values, inside Michigan's brackets (about 15-22% and
27-31%, research note sec. 5). Resource factors are sampled until ERA5 is checked against output at the cells (0014, check 5).

**Land, runoff and construction** (decision 2's note, research note sec. 9, agreed). PV arrays take 5.5 acres per MW AC tracking
and 3.6 fixed (LBNL 2019), fenced area the array over 0.7, roads and pads 4% [A], the array's effective impervious share 0.10-0.45
by row orientation and 0.60 on gravel (Mile High Flood District 2023), curve number 69 under the panels; wind 34.5 ha per MW in
the project and 0.3 permanent (Denholm et al. 2009). Construction water and sediment are one-time totals. **Open:** on former
cropland the two runoff methods disagree in direction for PV: the annual Simple Method gives more runoff (it treats the ground as
turf plus 11% impervious), while the storm curve numbers give less (grass under panels, CN 69, against row crops, CN 78). No
measured runoff from solar sites was found, and the studies split the same way; both are reported, and the result depends on the
land before.

**Example** (a 300 MW hybrid campus at West Michigan, 30 years, 40 draws, medians; grid water at Michigan MISO's medians as flat
factors, illustrative). Grid only: 1.74 MGD consumed at the grid's plants. Islanded on four 150 MW combined cycle units on
towers: 1.02 MGD consumed locally, seven times the campus's own cooling, with 14 unserved hours a year from outages; on engines
with radiators, none. PV sized for the year (1,029 MW) serves 41% of the hours' load, the grid 59%; with wind (618 and 495 MW),
71%. Construction for that PV build: 8,085 fenced acres and about 168 MG of dust control water.

## Nov 10, 2026: power supply scenarios at a place (est.supply)

Design 0014's step 6, for data centers. `site.estimate(supply=...)` runs the campus's Monte Carlo at the place's ERA5 cell, with the same
station correction the snapshots' cell runs use, the scenarios as the shared runner's extra, the residual's grid water at the place's
balancing authority fit on the cell's own hours, and renewables' land and runoff at the place's rain. Nothing is stored (decision 9). No
method or number changes: it is the model 1.13 scenarios, run at a place. Check: at Gaines Charter Township, 300 MW hybrid, 100 draws, the
grid-only scenario's grid water is 1.727 MGD consumed against the estimate's stored 1.729 (400 draws), so the place run and the cell runs
agree within sampling.

## Nov 11, 2026: PV against the 2024 fleet, outages that last days, and places no utility territory covers (model 1.14)

Three findings from an overnight check of `est.supply` at 60 places, ten in each published state (300 MW hybrid, 100 draws, four
scenarios), each fixed in every state.

**PV against EIA's reported fleet (design 0014, check 5).** The PV chain on ERA5's 2024 weather against what tracking PV plants reported
generating in 2024. Script `docs/methods/power_supply/pv_check.py`; results in `pv_check.csv` and `pv_check_monthly.csv`. Aggregates only:
a state is shown with five plants or more, and no plant is named or written out. A plant is in when every PV generator it has is operating,
single-axis tracking and nothing else, online before January 2024, none retired, at least 5 MW AC (LBNL's utility-scale floor), with 2024
PV net generation above zero in EIA-923 (Page 1). That is 944 plants and 56,172 MW AC in 17 states; all but two report their own DC/AC
ratio in EIA-860 (capacity-weighted mean 1.30). The model ran at RANGES' midpoints with the resource factor at 1.0 and each plant's own
DC/AC ratio, on its ERA5 cell's 2024 hours; nothing was tuned.

| State | Plants | MW AC | Observed | Modeled | Ratio |
|---|---|---|---|---|---|
| MI | 23 | 846 | 21.7% | 24.2% | 0.90 |
| IN | 25 | 1,031 | 21.3% | 23.6% | 0.90 |
| IL | 9 | 901 | 22.7% | 24.8% | 0.92 |
| OH | 12 | 1,624 | 18.6% | 24.3% | 0.76 |
| WI | 27 | 1,548 | 18.1% | 23.8% | 0.76 |
| MN | 26 | 270 | 20.6% | 24.9% | 0.83 |
| NY | 52 | 323 | 17.1% | 22.8% | 0.75 |
| PA | 9 | 495 | 14.7% | 22.1% | 0.67 |
| VA | 76 | 3,424 | 20.1% | 23.9% | 0.84 |
| NC | 126 | 2,672 | 20.9% | 25.6% | 0.82 |
| GA | 34 | 3,050 | 24.1% | 26.4% | 0.91 |
| FL | 68 | 4,392 | 22.1% | 25.3% | 0.87 |
| TX | 88 | 12,993 | 23.2% | 28.4% | 0.82 |
| CO | 30 | 1,867 | 26.3% | 29.9% | 0.88 |
| AZ | 52 | 3,072 | 26.6% | 32.4% | 0.82 |
| NV | 32 | 2,771 | 29.6% | 31.7% | 0.94 |
| CA | 255 | 14,894 | 27.2% | 32.0% | 0.85 |
| All | 944 | 56,172 | 24.1% | 28.5% | 0.85 |

The model is about 15% high, and it is not a few plants: plant ratios have quartiles of 0.76, 0.84 and 0.92, and dropping the 40 outside
0.5-1.2 [A: the bounds] leaves the fleet at 0.85. Pennsylvania's nine plants are the exception, one of them taking the state from 0.80 to
0.67. EIA-923's net generation is what plants delivered, so the ratio carries curtailment, outages beyond the 3% in PVWatts' 14.08% losses,
snow (0% in PVWatts' defaults; Dobos 2014, Table 3), age (the fleet's capacity-weighted online year is 2020) and plants capped below
nameplate, as well as ERA5's radiation bias; bifacial gain, which the model leaves out, works the other way. The months show which: in
the Great Lakes states the ratio falls to 0.59 in January and rises to 0.83-0.90 in summer (snow, perhaps ERA5's winter cloud); in Texas
and the Southwest it dips to 0.70-0.77 in March and April, when solar runs ahead of load (curtailment); in the Southeast (VA, NC, GA, FL)
it is flat at 0.83-0.89 all year. Even there the model is 11-17% high, which this check cannot split between ERA5 and losses beyond
PVWatts' defaults; ground radiation at the cells (SURFRAD, NSRDB) would. The ratio rises only weakly with the modeled capacity factor
across states (Pearson r 0.41), and the lowest states hold their capacity in a few large plants, so one factor serves every state.

**Decision.** `pv.RANGES["resource"]` goes from (0.95, 1.05) [A] to (0.76, 0.92): 0.84 is the capacity-weighted factor that matches over all
plants, and the range spans the states with ten or more plants (Ohio and Wisconsin 0.76, Nevada 0.93, Georgia 0.91; New York 0.75). The
key keeps its name, since 3.17.0 published it, but it now stands for delivered output over modeled, not radiation alone. A behind-the-meter
scenario partly double counts curtailment, since its dispatch already sends surplus out with no credit; the Southeast's flat 0.85 sits near
the center, so the effect is small. At Michigan's overnight places, tracking PV's p50 of 22-23% comes to about 19-20%, near the 2024 Great
Lakes fleet's 19.5% and a little under LBNL's MISO and PJM values near 21% (research note sec. 5). 2024 is one year. Wind's resource factor
is not yet checked against its fleet.

**Gas plant outages last days.** Outages were a fresh draw each hour, so every outage lasted an hour. A unit now alternates up and out with
geometric run lengths (a two-state Markov chain, the standard model of forced outages): outages average 48 hours [A: set, not sampled;
large units are typically back in a day to a few days], and the time up is set so the unit keeps the sampled availability. The share of
hours lost is unchanged, so unserved hours a year are about the same (Waynesboro, Virginia, 300 MW hybrid on four 150 MW combined cycle
units, islanded: 13.5 at the median, 2.5-90 p10-p90), and they now come in runs: `unserved_run_max_hours`, new, has a median of 58 hours
(28-103). The same median unserved hours at most of the 60 places is not a fault: the outage draws do not depend on the place, the same
draws are used at every place so places compare, and only heat moves the result (Texas, 13.6-15.9).

**Places no utility territory covers.** Seven of 9,245 places had no utility, so no grid water: Virginia's Waynesboro city, Norton city,
Appalachia, Big Stone Gap, Coeburn and Wise towns and Tangier town, and Michigan's St. James township (Beaver Island). The national
territory layer leaves them out. Such a place now takes the utilities of the nearest place a territory covers, edge to edge, within 50 km
[A] (`Energy.nearest_place`, `nearest_place_km`, `nearest_utilities`), as a place with no water system takes the nearest one: Waynesboro
takes Dominion (PJM) from Augusta County, Tangier the A&N Electric Cooperative (PJM) from Accomack County, the five southwest Virginia
towns Appalachian Power (PJM) from Wise County, and St. James township Great Lakes Energy (MISO) from Peaine township, the rest of the
island, by Michigan's own rule. Whether the southwest Virginia towns are served by Old Dominion Power (Kentucky Utilities, LGEE), whose
Virginia territory the layer may lack, is not checked. The cell runs take the same rule (`cell_bas`), so Virginia's five affected cells
carry PJM grid water from its next snapshot; until then those places' estimates have no grid water, and `est.supply` works for them now.
Pennsylvania and Minnesota have a territory over every place.

**WAPA's grid region.** The territory layer gives the Western Area Power Administration one control area wherever it draws it, the
Desert Southwest's (WALC), so Minnesota's 392 places that list WAPA among their utilities showed an Arizona grid region, and its
snapshot of 2026-11-11 lists WALC among the state's grid regions. No place's estimate took it, since each place's own utility comes
first (379 MISO, 13 SPP). In Minnesota, Iowa, the Dakotas and Nebraska WAPA's upper Great Plains region has been in the Southwest Power
Pool since 2015, so WAPA is SWPP there (`energy.WAPA_BY_STATE`); Minnesota's next snapshot carries it.

**Sewer plants where the survey is thin.** Pennsylvania's hand check found Erie's own plant (68.6 MGD design) and Harrisburg's (37.7 MGD)
missing, so Erie's nearest plant was 25 km away. EPA's 2022 Clean Watersheds Needs Survey lists 195 Pennsylvania wastewater facilities
(173 with a design flow and a location), against 995 sewer plant permits in ECHO, so Pennsylvania's survey is far from complete. ECHO's
plants that no survey record covers now join the survey's (`wastewater.echo_only`), with ECHO's design flow and last year's average flow
(kept only within 0.1-1.3 of design, as for survey plants): an active permit with a location and a design flow above zero, not a
project, stormwater or animal permit, and not within 1.5 miles of a survey plant of about its size (a design flow within a factor of
two), which would be the same plant under a state permit number. The size test keeps Harrisburg's plant, 1.5 km from Lower Allen
Township's 6 MGD plant across the river. Pennsylvania goes from 173 plants to 869. The rule holds for every state, so each gains the
plants its survey left out from its next snapshot: Minnesota 558 to 654, Indiana 510 to 543, Wisconsin 601 to 620. Pairs of plants under 0.5 km apart were read in Pennsylvania, Ohio and Texas: different plants on one site or at a
town's coordinates, not twins.

Model 1.14 changes gas plants and supply scenarios only; no data center or place number changes, so it reads model 1.11's snapshots
(`MODELS["1.14"]`), except St. James township, whose grid water now shows from Michigan's existing cells.

## Nov 11, 2026 (evening): sewer plants a town's sewer can be

Rebuilding the other states' snapshots with 3.18.0's ECHO fill-in showed it let in plants no town connects to: Chillicothe, Ohio's
nearest plant became the Chillicothe Correctional Institution's, and Wisconsin and Indiana places took Fort McCoy's and the Crane naval
base's. ECHO types each permit: state facilities (STF, mostly prisons), federal (FDF) and school districts (SDT) serve their own site and
are now left out, as is any permit not coded sewerage (SIC 4952) where it has a code, which drops drinking water plants such as
Bethlehem's. Corporations (COR) and privately owned facilities (POF) stay: Pennsylvania lists its municipal authorities (York, McKeesport,
Beaver Falls) as non-POTW corporations, and private utilities serve whole towns, so ECHO's POTW flag is not used. Plants named as prisons,
U.S. Army posts, naval or Air Force bases, the National Guard, state parks or state hospitals are left out of both sources, the survey's
too; the names caught were read in every state (29 in Ohio, 17 Texas, 16 Virginia, 15 Indiana, 5 Wisconsin, 1 Pennsylvania, none in
Minnesota or Michigan), all institutions' own plants. ARMY alone is not a mark: Norfolk's Army Base plant is the Hampton Roads Sanitation
District's. Plant counts against the published snapshots: Ohio 839 to 861, Texas 1,456 to 1,779, Wisconsin 601 to 616, Indiana 510 to 522,
Virginia 238 to 309; Pennsylvania's published 869 becomes 861, and three of its places (Columbia, Mountville, West Hempfield) lose a
drinking water plant as their nearest.

## Nov 12, 2026: which sewer plant a place reaches

**Why.** A Water Review draft for Cascade Township (Kent County, Michigan) sent the township's wastewater to the Lowell plant: the
nearest of 0.5 MGD or more (12.9 km), already averaging its design flow, so evaporative designs went to their own discharge. Cascade is
on Grand Rapids' water (EPA's service areas put the Grand Rapids system on 59% of the township), so the Grand Rapids plant (18.3 km, 61.1 MGD
design) is the likelier one (to confirm with the township). Reading Michigan's other places found a second fault: a place's own plant is a plant in its mailing
city within 10 km (Oct 31), and when a city has more than one, the nearest won, so Grand Rapids took Sand Lake's lagoons (0.05 MGD; the
village mails from Grand Rapids), Lansing took Delta Township's plant, and Marquette a PFAS treatment unit.

**The rule [A], in every state** (`wastewater.rank`):

1. The place's own plants (unchanged: its name in the survey's city, within 10 km). Of these, a plant whose name starts with the
   place's name comes first ("St. Clair STP", "City of Alto WWTP"; never one named for a county, "Defiance Co Belden's Subdivision
   WWTP"); of two named for it, a township's plant for a township and the other for a city (Saginaw Township and Saginaw); otherwise
   nearest first, as before.
2. New: the plant named for the town whose water system serves half the place or more (EPA service areas, `share_of_place`), if it is
   0.5 MGD or more and within 40 km. Named means the town's name followed by a plant word (WWTP, STP, Metro, Main, Twp, City...), so
   the Clinton River plant is not Clinton Township's and the Huron Valley plant not Huron Township's. The town is read from the system's
   name ("BAY CITY, CITY OF" is Bay City; "CITY OF BETHLEHEM" is Bethlehem).
3. Every other plant of 0.5 MGD or more within 40 km, nearest first, as before.

Water and sewer service often come from the same city but not always, so step 2 is an assumption, used only where a single system
serves most of the place. Bangor Township (Bay County) is on Bay City's water over 38% of it, under the threshold, and keeps its nearest,
the West Bay County Regional plant.

**Measured** against the published snapshots and Michigan's site data (`docs/methods/sewer-plant-check/`): 144 of 19,090 places change their first plant (Michigan 7 of
1,541, Ohio 24, Virginia 4, Texas 44, Wisconsin 8, Indiana 3, Pennsylvania 24, Minnesota 5, Georgia 12, Illinois 13). Every change was
read. Most replace a subdivision, mobile home park, school, resort, Hutterite colony, prison or drinking water plant that shares the
town's mailing city with the town's own plant: Akron (90 MGD, was a 4 MGD county plant), Dayton, Springfield and Mansfield, Ohio;
Lancaster and Reading, Pennsylvania; Pflugerville and Conroe, Texas; West Chicago, Illinois (was a drive-in theater's plant). By the
water system: Cascade (Grand Rapids), Exeter Township (Monroe Metro), Manheim Township (Lancaster), Fountain Hill (Bethlehem),
Mundelein, Illinois (its own plant, which the survey lists under another mailing city). The rest choose between two of a town's own plants (East Peoria, Woodstock,
Illinois). In Michigan, Cascade's hybrid and tower designs now go to the Grand Rapids sewer, not their own discharge, and Exeter's
towers to Monroe Metro's.

Tried and dropped: the largest of a place's own plants first. It fixed Pittsburgh (ALCOSAN, 250 MGD, over McCandless Township's 0.4 MGD
plant, which mails from Pittsburgh) but took Rock Island's 1.5 MGD plant over its 8 MGD main plant by name, and the plant serving a site
depends on where it is, not on size. Demoting any township-named plant for a borough or city, not only among plants named for the place,
sent Perkasie, Pennsylvania to a 0.06 MGD farm plant.

**Known limits.** Pittsburgh still gets McCandless Township's plant; ALCOSAN's name doesn't carry the city's. Harbor Springs, Michigan
now gets its own plant by its water system, but the survey puts it 39.9 km away (a location to check). Which plant serves a site is
for the utility to confirm; the review and the page say so.

## Nov 11, 2026: wind against the 2024 fleet (design 0014, check 5; model 1.15)

The wind half of check 5, as PV's was done the same day. Script `docs/methods/power_supply/wind_check.py`, results in `wind_check.csv` and
`wind_check_monthly.csv`; aggregates only, a state shown with five plants or more, no plant named. Plants: every generator onshore wind,
operating, online before 2024, none retired, at least 5 MW, 2024 net generation above zero in EIA-923; 1,069 plants, 144.7 GW, all with a
hub height in EIA-860 (mean 83.5 m). They delivered 34.1% in 2024. The chain ran at RANGES' midpoints with the speed factor at 1.0 on each
plant's ERA5 cell, 2024 hours, at the reference turbine's 110 m hub (what a new project in `est.supply` uses) and, separately, at each
plant's own hub. Nothing was tuned.

**Result.** Over all plants the speed factor that brings the model to the fleet is 0.99 at 110 m (1.03 at each plant's own hub). By
region at 110 m: Great Lakes 0.99, Central Plains 0.97, Texas 0.93, the West 1.11, the Northeast and South 1.11. Across states the ratio
falls as the cell's mean 100 m speed rises (Pearson r -0.81), and there are two regimes:
- Calm cells, under 5.5 m/s mean at 100 m (249 plants: California, Washington, Oregon, Idaho and the ridges of the Northeast and West
  Virginia): the fleet delivers 1.54 times the model at 110 m, and California's median plant 2.4 times. These are passes and ridgetops a
  0.25-degree cell smooths into lowland wind; no single factor fits them.
- The interior (Great Lakes, Central Plains, Texas; 737 plants, 78% of the MW): 0.96 at 110 m, 1.00 at the plants' own hubs, with a weak
  pattern by state (r -0.47). Over flat ground there is no sign in aggregate that ERA5 runs low.

The months, read from monthly respondents only (EIA-923 imputes annual respondents' months), suggest what the interior ratio mixes, read
here and not checked against curtailment or weather records: Texas drops to 0.89 of the model in April (spring curtailment), the Central
Plains to 0.93 in January (icing, cold stops), and the West rises in July and August (gap winds the cells miss). Turbine age is the
largest of the rest: interior plants online before 2010 deliver 0.78 of the chain at their own hub, those online 2019-2023 1.05; EIA-860
has no rotor diameter, so turbine models can't be separated from their age. The check keeps plants whose ratio falls outside 0.5-1.5 [A]
and reports the trimmed figures beside them.

**Decision (Andrew, Nov 11).** `wind.RANGES["resource"]` goes from (0.95, 1.10) [A] to (0.93, 1.05): 0.99 is the fleet's matching factor at
110 m; the range spans the windy, curtailed fleets (Texas, Oklahoma, Wyoming 0.93) to Illinois and the interior's newest plants (1.05), the
closest to a new project. Michigan matches at 0.99 (30.3% observed, 32.4% modeled). A place whose cell averages under 5.5 m/s at 100 m
(`wind.LOW_WIND_MS`) is flagged, not scaled: its supply scenarios with wind carry a note (`SupplyScenarioEstimate.notes`) that the wind
figures are likely low there, and the cell's mean speed is in `weather`. Pennsylvania's and Virginia's ridges are where this comes up in
the published states. As with PV, the factor is delivered output over modeled, not wind speed alone. 2024 is one year. Model 1.15 changes
supply scenarios only and reads model 1.11's snapshots (`MODELS["1.15"]`).

## Nov 12, 2026: battery cell plants at a place (design 0010, the facility contract)

`wl.Site(place, facility=wl.BatteryCellPlant(capacity_gwh=..., design=...)).estimate()` gives a cell plant the estimate a data center
gets: the water roles, electricity, power plant and grid water, comparisons, before and after, runoff loads and levels. No number in
any existing estimate changes; the record of 3.21.0's estimates in all ten states (`tests/data/estimates_before_contract.json`) is held
to the bit. Andrew chose (Nov 12) to build this before 0011, Michigan's move onto the base path, which leaves the providers as they are
for now. The method decisions:

- **Run at the place, every time.** A cell plant has no stored results, so its model (design 0009, model 1.12 onward) runs at the place's
  point on Open-Meteo's best match, 1995-2024, 400 draws, as a data center's `weather="local"` does. Stored results by ERA5 cell, as data
  centers have, wait for the site decision (0010, decision 6).
- **Grid water** comes from the place's balancing authority, its EIA-930 hours fit to the place's own temperatures in the same UTC hours,
  as each data center cell is fit (`national.era5.grid_factors_at`).
- **Default design: towers [A].** Most plants in DOE's environmental assessments use wet cooling towers (`docs/research/battery-plant-water.md`).
- **Source and wastewater** follow the rules every type shares, fed by the design (`national.provider.default_source`,
  `default_wastewater`; towers and hybrid are evaporative). Where no sewer is in reach, a cell plant's process and boiler wastewater goes
  to its own treatment and discharge, never a septic system, and septic or reuse given by hand are refused [A]: the model has no basis for
  either. With `wastewater="water"` the volume is the same as to the sewer; only where it goes changes.
- **The books close** on the middle estimate: consumed is withdrawn less returned, its range widened only if that falls outside the
  model's own, as for data centers.
- **Blowdown phosphorus** in runoff loads uses the towers' own blowdown (`blowdown_avg`, new in the battery results, about 65% of what
  goes to the sewer at Gaines on towers), not the whole return, which also carries process and staff water. A data center's return on
  towers is nearly all blowdown, so it keeps using the return.
- **Backup generators:** none until a source sizes them for a cell plant [A], so before and after has no fuel row.
- **PUE** is a data center's own measure: `Electricity.pue` is None for a cell plant, which reports `fuel_mw` (ovens and boilers) and its
  own measures in `Estimate.extras`.

At Gaines Charter Township, a 40 GWh/yr NMC plant on towers: about 0.96 MGD withdrawn (33 L per kWh of cells; the EA plants' central
figure is about 41), 0.71 MGD consumed, 84 MW of electricity and 68 MW of fuel on an average day, and about 0.63 MGD consumed at MISO's
power plants. Not yet: power supply scenarios at the place for a cell plant, cathode materials plants (0012), and the site (0013).

## Nov 12, 2026: which HUC12s a place covers (next release)

`waterledger_data.receiving.watersheds_by_place` lists the HUC12s each place covers, largest share first. It used to drop any
overlap under 1% of the place, to leave out slivers where boundaries merely touch. In Arizona that left Apache (about 29,000 km2),
Navajo and Yavapai counties with no HUC12 at all, since an 80 km2 HUC12 wholly inside Apache County is 0.3% of it, and the AZ
snapshot failed its watershed coverage (0.972 against 0.99). An overlap now also counts when at least half of the HUC12 lies inside
the place (`receiving.keeps`; `tests/test_watershed_keeps.py`). Every published snapshot already had full coverage. Their very large
counties will list more HUC12s at their next build. No estimate changes: the list is context, and its first HUC12 starts the
downstream path. The by-place cache takes a new name, so each state works it out afresh.

## Nov 13, 2026: New York's ERA5 check, accepted with a note

`waterledger era5 check NY` (model 1.11; 68 stations, 40 on land cells, 27 on corrected shore cells;
[era5-checks/ny.md](era5-checks/ny.md)) failed four criteria. As for every state, each station and any within 5 km are left out of
the correction of the cell they are tested on, so the check measures a place with no station nearby. About half of New York's
places have none within 40 km of their cell (30% within 25 km, 75% within 60 km).

- W5, shore: corrected shore cells run 0.81 C off in the design dry-bulb against a limit of 0.50 (1.00 C uncorrected). The
  largest differences are on Lake Ontario, where the stations left for the correction are across the lake in Ontario: Watertown
  -2.83 C, Niagara Falls -2.27 C, Trenton (Ont.) -3.08 C, Point Petre +2.29 C.
- P2 to P4, places: for 12 places within 8 km of a station, the cooling model on the cell's weather against the model on the
  station's own hours (400 draws, seed 7, per 100 MW). The hybrid average day differs by a median 13.3% (limit 8%) with a mean of
  -9.1% (limit 6%); the hybrid peak day by a median 7.6% (limit 6%). Cooling towers, which follow the wet bulb, differ by a median
  0.5%.
- Why the hybrid average day: hybrid cooling uses water only above a dry-bulb switch point, so its average day is small (0.04 to
  0.08 MGD per 100 MW in New York, against about 0.66 for towers) and moves with a few hot hours. Upstate cells run 0.5 to 2 C cool
  in the design dry-bulb where the station is left out, so North Syracuse (-31%), Niagara (-33%), Gates (-28%) and Big Flats (-22%)
  run low; Rye Brook runs 22% high. The largest difference, Niagara, is about 0.025 MGD per 100 MW.
- On the site, a place near a station has it in its correction (Colonie's cell is 99% Albany's airport, Big Flats's 92% Elmira's),
  so the check describes the places away from stations.

Andrew accepted it on Nov 13, 2026 ("we can go with it with a methods note"). The note is `weather_check` in states.toml and on
New York's methods page. The station correction for land cells decided on Nov 6 is the method change that would address it.

## Nov 13, 2026: Arizona's ERA5 check, accepted with a note

`waterledger era5 check AZ` (model 1.11; 17 stations, all on land cells, including Needles, Blythe and Imperial in California,
Cedar City in Utah and Gallup in New Mexico; [era5-checks/az.md](era5-checks/az.md)) failed four criteria, each narrowly. As for
every state, each station and any within 5 km are left out of the correction of the cell they are tested on. Ten of the 17 cells
were corrected toward another station; seven have no other land station within 100 km and are left as ERA5 gives them. 44% of
Arizona's places are within 40 km of one of the 17 stations (31% within 25 km, 61% within 60 km).

- W2 to W4, land cells: the design dry-bulb is off by a median 0.82 C (limit 0.75) and runs cool on average, 0.57 C (limit 0.50);
  the 0.4% wet bulb is off by a median 0.41 C (limit 0.40). The largest differences are at stations with no neighbor: Safford
  -3.15 C, Grand Canyon +3.20 C, Cedar City -2.30 C, Needles -2.48 C.
- P2, places: for 12 places within 9 km of a station, the cooling model on the cell's weather against the model on the station's
  own hours (400 draws, seed 7, per 100 MW). The hybrid average day differs by a median 11.6% (limit 8%) with a mean of +4.4%
  (limit 6%, passes). The peak day (5.7%) and towers (1.5%) pass.
- Why: Arizona's elevation changes faster than ERA5's 0.25-degree grid. Desert places in a cell with cooler ground away from the
  station run low (Tucson -17%, Safford -17%, Somerton -11%); high-country places in a cell with lower, warmer ground run high
  (Prescott +35%, Tusayan +40%, Winslow +13%). Arizona's hybrid average day is 0.09 to 0.23 MGD per 100 MW (towers about 0.7), so
  the largest differences are about 0.03 MGD per 100 MW.

Andrew accepted it on Nov 13, 2026 ("Except weather with a methods note", agreeing to the check with a note). The note is
`weather_check` in states.toml and on Arizona's methods page. The station correction for land cells decided on Nov 6 is the method
change that would address it; elevation is the part a station correction alone may not fix.

## Nov 15, 2026: air-cooled chillers that respond to the air (design 0015; model 1.16)

**What was wrong.** Through model 1.15 an air-cooled chiller's COP was carnot_air (0.45-0.55) x T_evap / (T_coil + 12 - T_evap),
capped at 5 [A]. On the shared and warm loops the chilled water is warm, so the lift is small and the Carnot term runs well above 5:
the cap held at every air temperature a Great Lakes summer has. A dry plant drew the same chiller power at 25 C as at 33 C, and pads,
which cool the air ahead of the coil, bought back nothing. Found in the Clam River study's closed-loop set (Nov 15): dry and pads
both 85.9 MW on the 1-in-10-year peak day, and unchanged at the low end of carnot_air. On the stored West Michigan weather (shared
loop, 100 MW, 40 draws) the two differed by 0.1 MW on the peak day and not at all in the hottest hour.

**Evidence.** ASHRAE 90.1's default performance curves for air-cooled chillers (COMNET 2017, as given in Rosenberg et al. 2017,
PNNL-26917, the Standard 90.1-2016 Performance Rating Method Reference Manual, Table 80: EIR-FT, a biquadratic in chilled water
supply and outdoor dry-bulb, F, valid 40-54 F water and 40-115 F air) give COP falling 2.0-2.7% per K of air at the rating point
(scroll 2.7, screw 2.5, reciprocating 2.0; 1.8-2.1% at 25 C). The Carnot term gives 2.4% there, so the form was sound and the cap was
what removed the response. Within their range the curves flatten in cool air: at 15 C and 6.7 C water, EIR is 0.66 of rated, COP 1.5
times rated. EnergyPlus's Chillers.idf has no air-cooled chillers (all 162 are water-cooled), so it was not used.

**Method.** 1/COP = loss + lift / (carnot_air x T_evap), lift = T_coil + 12 - T_evap, T_evap = supply - 2, then capped. Fitted by least
squares on relative error to the screw curve over its water range (4.4-12.2 C) and the air in which chillers run (15-46 C), normalized
to the rating point (6.7 C water, 35 C air) at COP 2.96, EER 10.1, 90.1's Path A full-load minimum: loss 0.0767, carnot 0.571, RMS
error 4.6%, largest 14% (scroll: 0.068, 0.550, 5.3%, 18%; reciprocating: 0.089, 0.605, 2.1%, 7.5%). Screw is used because large
air-cooled plants are screw or centrifugal and the manual gives no air-cooled centrifugal curve. carnot_air becomes 0.571-0.761,
which keeps the rating band of model 1.15 (COP 2.96-3.61 at the rating point). The form is extrapolated above 12.2 C water through the
lift, which is the physical part; the biquadratics are not used directly, since they are not valid on warm water [A].

**The cap.** Sampled 5-7.6 (`air_cop_cap`, with the well-built-plant group), Andrew's choice on Nov 15 after a search of makers' data
found no single value:
- fitted over the curve's whole range (air 4.4-46 C) the loss is 0.132 and carnot 0.761, a ceiling of 7.6 (screw; scroll 7.2,
  reciprocating 9.1), for minimum-efficiency machines on cold water;
- Mitsubishi Electric's MECH-iC page: COP 3.95 and 3.88 at full load, 42 C air, 18.9/27.8 C water (capacity AHRI 550/590 certified);
  for the 500 ton model, 0.559 kW/ton at 75% load and 30 C air (COP 6.3), 0.407 at 50% and 20 C (COP 8.6), 0.426 at 25% and 12.8 C
  (COP 8.3), NPLV 0.46, stated as illustrative and with no water temperature given for the part-load points;
- Daikin Applied's Pathfinder (catalogue 640): IPLV over 22 EER (COP 6.4), on 6.7 C water;
- Trane's TCA sheet (TCA-SLB001-EN, May 2026): 60-85 F leaving water, -20 to 130 F air, no efficiency;
- 5, the value through model 1.15 [A].
The makers' figures above 7.6 are part-load values, which the model has no term for.

**Check.** Mitsubishi's full-load point (42 C air, 18.9 C water): the new form gives 3.33-4.08 over carnot_air's range, against 3.88-3.95
published. Model 1.15 gave 3.5-4.3 there, below its cap, so the hot end barely moves.

**Effect** (stored West Michigan weather 2023-2024, 100 MW of IT, 40 draws, medians, 1.15 to 1.16). Shared loop: dry peak day 94.75 to
93.66 MW, hottest hour 133.4 to 134.4, annual PUE 1.192 to 1.186; pads 94.65 to 92.74, 133.4 to 131.7, 1.189 to 1.179; hybrid 93.64 to
92.25, 132.2 to 129.4. What pads buy back over dry: 0.1 to 0.9 MW on the peak day, 0 to 2.7 MW in the hottest hour. Warm loop: dry 88.22
to 87.35 on the peak day, 127.8 to 125.3 in the hottest hour. Chilled-water plant: its cold water keeps the chillers below 5 on hot
days, so dry rises 99.85 to 101.18 on the peak day and 144.4 to 145.6 in the hottest hour. Towers are unchanged. Pad and hybrid water
fall 1-3% on average (less chiller power, less heat to reject). Battery cell plants share the equipment, so their dry and assist numbers
move too.

**Not changed.** Water-cooled chillers keep no loss and the cap of 8. The same fit to 90.1's water-cooled curves (Table 81, 60-85 F
condenser water) gives a Carnot fraction above 1 with this model's offsets: the curves are flatter than a Carnot fraction, about
1.3-1.5% per K. That needs its own form and is open. The 12 K condenser offset stays an assumption [A].

**Short form** (methods pages): Air-cooled chillers now lose efficiency as the air warms, following ASHRAE 90.1's reference curve,
up to a highest COP of 5-7.6. Before, they ran at a COP of 5 whenever the loop water was warm, whatever the weather, so a dry plant's
hot hours cost no more than its mild ones and adiabatic pads saved no electricity. Pads now save about 1 MW per 100 MW on the peak
day and up to about 3 MW in the hottest hour; a dry plant's annual PUE falls slightly. (With the switch setting of the same
release, below, pads run fewer hours and save about 0.25 MW over the peak day; the hottest hour is unchanged.)

## Nov 15, 2026: the operator's switch setting (design 0016; model 1.16)

**What was wrong.** Assist and hybrid go wet at a switch point. Through model 1.15 it was the loop's limit (the dry-bulb where a dry
coil can no longer hold the loop's supply) plus -2 to 2 K, within 21.1-35.1 C (70-95 F, US 12,426,214 B1). On the shared and chilled
plants the limit is about 13 C and below 0 C, so every draw sat at 21.1 C. Northline's checks against operators' stated time on water
(Nov 15) found the model's hours on water 3 to 20 times theirs: Wisconsin 16% of hours against under 5%, Sidney 22% against 3%,
Virginia 28% against about 10%.

**Evidence.** Stated settings: Microsoft's direct-air fleet and its Wisconsin campus, water above 85 F (29.4 C) (Microsoft, Jun 24,
2026; Microsoft Wisconsin materials); Meta El Paso, no cooling water below about 86 F (30 C) (El Paso Water's chief executive, El Paso
Matters, Oct 24, 2025). Stated time on water: Microsoft, Northern Virginia about 10% of the year and Phoenix up to 40% (Jun 24, 2026),
Wisconsin under 5%, metro Atlanta the hottest ~55 days (Microsoft local, about Jan 2026); AWS, Sidney about 3% of the year (city FAQ),
Falls Township outside air about 94% of the year (LevittownNow, Jul 28, 2026), New Carlisle about 7 days a year (TheStatehouseFile,
AWS statement). These are fleets of outside air with pads; no operator states a setting for dry coolers with pads or for hybrid
fluid coolers.

**Method.** The setting each statement implies: the dry-bulb exceeded for the stated share of the year's hours, or for a number of
days the daily maximum exceeded on that many days, from Open-Meteo's archive (ERA5-based) hourly 2 m temperature at the site's point,
2015-2024 (`docs/methods/switch-setting/implied_switch.py`, `implied.md`): Virginia 26.5 C, Falls Township 28.0, Sidney 28.2, Atlanta
30.5, New Carlisle 32.0; Phoenix at least 27.4 and Wisconsin at least 25.2 (upper bounds on the share). `switch_setting` is sampled
26.5-32.0 C, uniform, the lowest and highest point figures; the stated 29.4 and 30 C sit at its middle (29.25). The switch is the later
of the setting and the loop's limit plus the margin, still within 21.1-35.1 C: below the limit the dry coil holds the loop, between the
limit and the setting chillers carry the rest, above both the plant uses water. Assist and hybrid are taken to be run as the operators'
outside-air fleets are [A]. The battery plant takes the same range [A] (no battery plant states one); the gas plant's `switch_on`
(20-30 C), a condenser setting with no chillers behind it, is unchanged. Reading a share of the year as a share of hours, and ERA5's
grid cell for the site's own air, are part of the spread [A].

**Effect** (stored West Michigan weather 2023-2024, 100 MW of IT, 40 draws, medians, with design 0015 in both). Shared loop: pads average
0.070 to 0.0066 MGD, 1-in-10 peak day 0.57 to 0.23, peak-day power 92.74 to 93.41 MW; hybrid 0.059 to 0.0085, 0.58 to 0.33, 92.25 to
93.26. Warm loop: pads 0.053 to 0.0060, 0.45 to 0.21; hybrid 0.039 to 0.0080, 0.42 to 0.31. Chilled-water plant: pads 0.077 to 0.0072,
0.62 to 0.25; hybrid 0.062 to 0.0090, 0.62 to 0.36. Annual PUE rises about 0.004-0.006. What pads buy back over dry on the peak day
falls from 0.9 to about 0.25 MW (shared); in the hottest hour it stays about 2.7 MW. Dry and towers are unchanged.

**Check.** Pads' peak day over average day is now about 35 (shared loop), against about 31 (Mount Pleasant: about 468,000 gpd on the
hottest days against about 15,000 average, WPR from Wisconsin DNR, May 2026) and 30 (Racine Water Utility records, phase 1, Wisconsin
Examiner, Sep 2025), both with domestic water in the average; model 1.15 gave 8.

**Short form** (methods pages): Pads and hybrids now use water only above the operator's switch setting, sampled 26.5-32 °C (80-90 °F),
around the 85-86 °F that Microsoft and Meta state and what AWS's and Microsoft's stated time on water implies at their sites. Below it,
chillers do the work. Before, the model went wet at 70 °F on most plants, three to twenty times the hours operators report. Average water
for pads and hybrids falls five- to tenfold, the peak day about half, and electricity rises slightly.

## Nov 15, 2026: the starting design is pads on hot days

**Decision** (Andrew). Where a proposal publishes no cooling design, and for a place with no proposal, the calculator starts from
assist (dry coolers with pads on hot days), no longer dry. Most tracked proposals that state a design say closed loop, and closed loop
describes the building's inside loop, not how heat leaves it: campuses that claim it have dry coolers, pads on the hottest days or towers
(Northline's cooling review, Nov 15). A claim of closed loop that names no dry equipment and doesn't say it uses no water for cooling
loads assist on the trackers too; one that does loads dry. With the switch setting of design 0016, assist's average water is small and
its peak day is where the difference shows. `scenario()` starts the same way.

**Short form** (methods pages): Where the cooling design isn't published, the calculator starts from dry coolers with pads on the
hottest days, since most proposals say closed loop and closed loop doesn't rule out water in the hottest weather.

## Nov 16, 2026: the ERA5 check judges hybrid and pads against towers' water (model 1.16)

- **Decision.** In the ERA5 check (`waterledger era5 check ST`), the places' hybrid and pads (assist) differences are measured as a
  share of towers' water at the same place, not of their own water. P2 to P4 are redefined that way, and pads gets its own
  criteria (P6 average day, P7 peak day), since pads is now the starting design wherever none is published. Towers (P5) and the
  weather criteria (W1 to W7) are unchanged. Andrew, Nov 16, 2026 ("Change the test is better").
- **Why.** At model 1.16 a hybrid or pads plant evaporates only above the operator's switch setting (26.5-32 C, design 0016). On an
  average day that is about 1% of towers' water in Michigan and 7% in Texas (it was about 8% in Michigan at 1.11). A percent of so small
  a number mostly measures how many of the hottest hours cross the switch, so a small difference in those hours between the
  cell and the station moves it a lot. Michigan's rebuild check at 1.16 had the same weather results as before, all passing, and towers
  within 0.3%, but hybrid's average day differed by a median 15.0% of its own water (limit 8%) and the peak day by 7.9% (limit 6%). In
  water that is about 0.2% of towers' average day, about 0.001 MGD per 100 MW. The mean difference was 1%, so there is no bias.
- **Considered.** Re-accepting each state's check with a note. That would leave a test that every state fails and that no longer says
  whether the weather is good enough.
- **Limits.** Set as before, from the four states the first limits came from (Michigan, Ohio, Virginia, Texas), now at model 1.16 with 12
  places each, worst result plus a margin about as wide as the first limits':

  | | Test (as % of towers' water at the place) | Limit | Four states at 1.16 |
  |---|---|---|---|
  | P2 | hybrid average day, median absolute difference | 1% | 0.10-0.53 (Texas) |
  | P3 | hybrid average day, absolute mean difference | 0.75% | 0.04-0.29 (Texas) |
  | P4 | hybrid peak day, median absolute difference | 6% | 1.5-4.0 (Ohio) |
  | P6 | pads average day, median absolute difference | 1% | 0.17-0.54 (Texas) |
  | P7 | pads peak day, median absolute difference | 6% | 1.3-3.8 (Texas) |

  On the peak day a hybrid runs wet, about half of towers' water in all four states, so the peak-day limits stay near the first ones.
  In their own terms the four states' hybrid average days differ by a median 6.2-15.0% (Michigan) and pads by 7.4-17.9%.
- **Records.** Each place row in check.json now also carries the p50s from the cell and the station (`p50`) and the differences as a share
  of towers (`of_towers_pct`), so a later change to the criteria can be judged again without running the places.
- **Open.** Pennsylvania, New York and Arizona were accepted with notes on Nov 13; their weather failures (W2-W5) don't depend on this
  change, and their notes' hybrid figures are updated after their 1.16 checks.


## Nov 16, 2026: the grid's plant water without EIA-930 spikes or missing fuel rows (design 0008; model 1.17)

**What was wrong.** Found in Arizona: on the 1-in-10-year peak day, AZPS's marginal plant water was 5.6-7.4 MGD per 100 MW of a
campus's electricity, about 2,500-3,000 gal/MWh. The fuel factors it is built from run 0-1,143. AZPS's average withdrawal was about
3,700 gal/MWh. Four causes, each checked in every BA:

1. **Single-hour spikes and gaps in EIA-930's adjusted columns** (EIA's own anomaly screening misses some). Examples in AZPS:
   - "other" at 6,137 MW on 2019-05-30T23 and 5,652 MW on 2024-03-07T16-17, against a usual 31;
   - gas at 5,905 MW on 2021-09-01T18 (1,093 the hour before);
   - coal at 7,044 MW on 2025-02-13T23;
   - nuclear NaN from 2019-12-04T08, which `intensity()` read as 0 MW.

   The marginal slope was an ordinary least-squares fit of the hour-to-hour change in plant water against the change in
   generation, by month and temperature bin. One such hour among about 900 pairs moved it by thousands of gal/MWh, and the
   peak-day statistic takes each field's worst day. Removing four hours brought AZPS's March and May back to 360-525.
2. **A fuel class EIA-923 has no row for.** EIA-930 counted Palo Verde (about 4 GW) in AZPS until Dec 4, 2019. EIA-923 files it
   under SRP (operator Arizona Public Service). AZPS's nuclear took the U.S. factor, 17,236 gal/MWh withdrawn, which reflects the
   once-through fleet. Palo Verde's own factor is about 700: cooling towers on reclaimed water. Nineteen other BA classes had the
   same gap (`ba_fuels.py` prints them).
3. **Concentrating solar in "other".** Solana (AZPS) reported 806.6 MG of brackish water in 2024 on 828 GWh, which is 974 gal/MWh
   of its own output. It has no thermal generation in EIA-923 (fuel SUN), so its water fell to the "other" class and was
   divided by AZPS's other generation, 184 GWh of biomass and landfill gas: 1,600-5,700 gal/MWh against 50 for the U.S. "other".
   Mojave Solar (CISO, 474 MG) and Crescent Dunes (NEVP, 28 MG) did the same.
4. **The least-squares slope itself** is carried by heavy tails even after the spikes are gone (PJM below).

**Decisions.**

- **Screen the hours** (`waterledger_data.grid930.screen`). An hour is left out of the averages and of every pair it touches in
  three cases:
  - a class runs beyond both neighbouring hours, for 1-3 hours, by more than k times its own 99th-percentile hourly change in
    the BA (its 1-in-100-hour ramp) and by more than 1% of the BA's median generation;
  - a coal, gas, nuclear, oil or geothermal fleet falls to a tenth of both neighbours. Whole fleets can't stop and restart that
    fast. The rule is not applied to "other", which held batteries before July 2024, nor to hydro, solar, wind or storage,
    whose dawn and pumping swings are real;
  - a class is NaN in a run with the class generating (over 1% of median) on both sides, a gap.

  A NaN run without generation on both sides is a class not reported (AZPS nuclear after Dec 2019) and is 0 MW. The hour where
  a class starts or stops being reported is not paired with the hour before, since its change is a reporting change.
- **k = 4, from the data.** Every series in all 67 BAs, 2019-2025, was scored by its reversals (how far 1-3 hours sit beyond
  both neighbours) in units of its own ramp, keeping those above the 1% floor. The pooled tail falls as about k^-3.5 to 8-9
  ramps and as about k^-1.5 beyond, which is the artifact population. There is no clean gap. In the large fleets (MISO, SWPP,
  ERCOT, PJM, SOCO, TVA coal, gas, wind and solar), the largest natural reversal is 0.9-3.4 ramps. Artifacts confirmed by eye
  sit at 4.9 (PJM gas at 21 MW for an hour, against about 25 GW) and 6.4 (AZPS gas, above). k = 4 sits above the first group
  and below the second. At k = 8, the tail break alone, the AZPS gas hour is kept.
- **What the screen leaves out:** 18,411 of 3.85 million BA-hours (0.48%). MISO and SWPP lose none; AZPS 35, PJM 11, ERCOT 36.
  Most are gaps: CISO 7,918 (hydro missing Oct 2019-Aug 2020, 1.3-1.9 GW on both sides; read as 0 MW it raised CISO's
  intensity for 11 months), IPCO 1,344 (geothermal, Nov-Dec 2024), TEPC 1,145 (coal and wind, Feb-Mar 2021). NYIS loses 727,
  mostly oil dropping to 0 for an hour.
- **Theil-Sen slope** (Theil 1950; Sen 1968): the median of the pairwise slopes of the change in water against the change in
  generation, by month and bin, on pairs that both pass the screen. Its breakdown point is 29%. Above 500,000 pairs it uses a
  fixed random sample (not reached with five bins). On screened data, Theil-Sen and a least-squares fit trimmed at 4 MADs
  (iterated 3 times) agree within about 5% in PJM. Plain least squares runs typically 10-25% and up to 70% above both. The
  cause is that 3-11% of PJM's pairs fall beyond 4 MADs: nuclear and once-through coal steps that don't follow load, and
  EIA-930's day-boundary hours at 04-05 UTC. Theil-Sen was preferred to trimming because it needs no cut-off.
- **Missing fuel rows** (`docs/methods/power_water/ba_fuels.py`) [A]. A class that EIA-930 reports in a BA (2019-2025, over
  0.1% of its generation) with no EIA-923 generation there takes the first of these that has a factor:
  1. **The named plants** EIA-930 counts in the BA but EIA-923 files elsewhere, from their own water and generation by month,
     checked against EIA-923 2024's operator and BA code:
     - Palo Verde (6008) for AZPS nuclear;
     - Four Corners (2442, filed under AZPS) for PNM coal, PNM's share (San Juan closed in 2022);
     - Colstrip (6076, NWMT) for PSEI coal;
     - St. Lucie (6045, FPL) for FMPP nuclear (unit 2 shares of FMPA and Orlando);
     - Asheville (2706, CPLE) for CPLW gas and oil.
  2. **The BA's EIA-930 region**, all its BAs' water over their generation: CPLW coal and other (CAR), FPL coal and HST
     gas and oil (FLA), GRID, IPCO and PACW coal (NW), IID coal (CAL), SPA other (CENT), SRP other (SW).
  3. **The U.S.** NYIS coal: New York's region is NYIS alone, with no coal since 2020.

  A test holds that no class EIA-930 reports falls to the U.S. where a plant or region exists. HST gas and oil take Florida's
  region, which includes FPL's once-through steam plants: 12,855 and 60,258 gal/MWh withdrawn. That may be high for Homestead's
  small plant, but there is no better source in the data.
- **CSP water in solar.** A plant with no thermal generation has its water split by its own EIA-923 generation, so a CSP plant's
  water goes to solar, where EIA-930 counts its output. AZPS solar becomes 168-380 gal/MWh (Solana's water over all of AZPS's
  solar), CISO 3-12 and NEVP 0-1. AZPS "other" becomes 0 (its biomass and landfill gas report no water). The U.S. "other"
  falls from 69 to 50.
- **Range check, reported, never clipped.** Every average and marginal factor is checked against the range of the fuel factors
  the BA generates with that month. A factor outside it is listed in the table's `meta["outside"]` with a warning and left as
  fit. Over the 61 BAs with a table and a year of hours (fit on a fixed synthetic temperature for the check), 26 of 7,320
  marginal factors fall outside, by at most 1.24% of the month's range, and no average does:
  - BPAT in July-September and AVRN in February run slightly under 0, as hydro rises with load and gas falls;
  - AECI in August runs 1.3 gal/MWh over its top factor.

  A test holds every BA within 2% of its range. Making it impossible would need a constrained estimator (the marginal as a
  non-negative mix of the fuels' factors). That changes what the marginal means, from the BA's water response to the fuels
  that respond, and was not done.

**Before and after**, one cell each, a flat 100 MW, ERA5 2019-2024 uncorrected at the cell (in memory, nothing written), gal/MWh:

| BA (cell) | kind | basis | average day, before | after | peak day, before | after |
|---|---|---|---|---|---|---|
| AZPS (33.50, -112.00) | consumed | average | 491 | 505 | 699 | 723 |
| | | marginal | 553 | 313 | 3,333 | 397 |
| | withdrawn | average | 3,702 | 517 | 8,912 | 742 |
| | | marginal | 666 | 316 | 7,526 | 400 |
| SRP (33.50, -112.00) | consumed | average | 508 | 507 | 593 | 593 |
| | | marginal | 285 | 278 | 354 | 338 |
| | withdrawn | average | 521 | 519 | 609 | 607 |
| | | marginal | 361 | 304 | 531 | 361 |
| MISO (42.75, -85.50) | consumed | average | 312 | 312 | 352 | 352 |
| | | marginal | 277 | 278 | 343 | 336 |
| | withdrawn | average | 12,338 | 12,338 | 14,326 | 14,326 |
| | | marginal | 12,604 | 12,618 | 16,516 | 16,430 |
| PJM (39.00, -77.50) | consumed | average | 282 | 282 | 318 | 318 |
| | | marginal | 176 | 162 | 214 | 201 |
| | withdrawn | average | 9,962 | 9,962 | 10,819 | 10,819 |
| | | marginal | 4,160 | 3,452 | 9,188 | 4,673 |
| ERCO (30.25, -97.75) | consumed | average | 238 | 238 | 284 | 284 |
| | | marginal | 238 | 239 | 321 | 295 |
| | withdrawn | average | 3,612 | 3,612 | 4,316 | 4,316 |
| | | marginal | 3,973 | 3,939 | 5,650 | 5,129 |

The average-day factor is the average-day MGD x 10^6 / 2,400 MWh. The peak day is RunWater's 1-in-10-year day.

**The state table and `grid_water`, checked for the same mismatch.**
- **The state mix** (`energy.state_power_water`) has none. Its own-plants part is bounded by the state, not a BA. Its main-BA part
  is EIA-923 water over EIA-923 generation, both under EIA-923's attribution, so Palo Verde is SRP's on both sides. Arizona and New
  Mexico import nothing, so their main BA isn't blended in.
- **The per-BA `grid_water`** in each snapshot's `energy.json` is Siddik et al. (2024) for 2022, and it doesn't carry the AZPS fault:
  EIA-930 shows no AZPS nuclear after May 2021. The other classes EIA-923 had no row for in 2022 (FMPP nuclear, CPLW gas) get no
  water in our reconstruction of their method (`reconcile.py`), which matches their published values within the residuals in
  `reconciliation.md`. FMPP's published value runs below ours (r_w 0.75), so if anything those BAs are understated there, not
  inflated.
- Nothing is changed in either. The published values stay as cited. Moving the "<BA> grid average" power options from the 2022
  table to this hourly table is a separate decision (hand-over note).

**Short form (methods pages):** From model 1.17 the grid's plant water leaves out EIA-930 hours with single-hour spikes, dropouts or
gaps (0.5% of hours), fits the marginal slope as a median (Theil-Sen) rather than by least squares, puts a fuel EIA-923 has no
row for at the plant EIA-930 counts (Palo Verde for Arizona Public Service) or its region, and counts concentrating solar plants'
water as solar: Arizona Public Service's grid water falls from about 3,700 to 520 gal/MWh withdrawn. (Nov 17: Palo Verde, St. Lucie
and Colstrip turned out to be counted twice in AZPS, FMPP and PSEI and are now out of those BAs' hours; see that entry. The pages'
line becomes: "... puts a fuel EIA-923 has no row for at the plant EIA-930 moves there (Four Corners for PNM) or its region, and
counts concentrating solar plants' water as solar: Arizona Public Service's grid water falls from about 3,700 to 470 gal/MWh
withdrawn.")

**References.** Sen, P. K. (1968). Estimates of the regression coefficient based on Kendall's tau. Journal of the American Statistical
Association 63, 1379-1389. Theil, H. (1950). A rank-invariant method of linear and polynomial regression analysis. Proceedings of the
Royal Netherlands Academy of Sciences 53. Siler-Evans, K., Azevedo, I. L., and Morgan, M. G. (2012). Marginal emissions factors for
the U.S. electricity system. Environmental Science & Technology 46, 4742-4748. Siddik, M. A. B., et al. (2024), as cited above.
U.S. EIA: Forms EIA-923 (2024) and EIA-930 (2019-2025).

## Nov 16, 2026: the base overhead against operators' disclosures (decision; no numbers change)

**Finding.** The check of dry cooling's electricity against published evidence (`docs/research/cooling-power-evidence.md`, branch
`cooling-power-evidence`, sections 5e and 8, P4) found that the base overhead every design carries puts towers at a year-average PUE
of 1.137 (Grand Rapids) to 1.176 (Dallas) on the shared loop at model 1.16 (p50).

**What the base is.** 1.092 at central parameters, made up of:
- IT;
- UPS losses (`ups` efficiency 0.90-0.99: Lei and Masanet 2022, Table 3, case 2; LBNL 2024, Table 4.3, uses the same 90-99% for
  hyperscale);
- distribution losses, 0-2%;
- lighting, 0-0.2%;
- the air handlers' fans.

**What operators and surveys report.**
- Disclosed evaporative fleets run lower:
  - Google about 1.09 fleet-wide, 1.08-1.12 by evaporative campus (2025 Environmental Report; datacenters.google/efficiency);
  - Meta 1.08 for its fleet in 2024 (2025 Environmental Data Index);
  - AWS 1.12-1.15 by region (regional fact sheets, 2023-2025);
  - LBNL 2024, Fig. 4.4 [F]: large evaporative archetypes at about 1.12-1.14.
- Surveys and new campuses run higher:
  - Uptime's 2025 Global Data Center Survey (Fig. 2, p. 7; trade survey): 1.54 on average, 1.48 for facilities built since about
    2020, 1.44 for sites of 20 MW or more;
  - Crusoe's Abilene design: 1.2-1.4 annualized (company disclosure).
- The model sits between the two groups.

**Options.**
- (a) Keep the range and say so on the methods pages.
- (b) Narrow `ups` to 0.95-0.99 for large campuses [A], citing the fleets. That would take about 0.03 off every PUE, about 3 MW off
  the average and 4 MW off the hottest hour per 100 MW, and about 3% off the power plant water. The gaps between designs would not
  change.

**Decision (Andrew, Nov 16, 2026): (a).**
- Water Ledger estimates a campus whose operator and equipment aren't known.
- Hyperscale fleet averages are the best of the industry. Published campus designs (Crusoe) and the survey averages (Uptime) sit
  above the model.
- The range moves every design's PUE together and leaves the dry-towers gap where it is. In Loudoun County at central parameters,
  UPS 0.99 gives dry 1.134 and towers 1.093, against 1.188 and 1.145 at the middle: +3.8% either way.

**Where it is stated:**
- waterledger.org's Michigan methods page, under Parameters;
- the shared method's "Electricity use" item on every state's methods page;
- the cooling-systems page, under "What is uncertain".

Northline branch `claude/zealous-mclean-10341d`. No parameter, number or snapshot changes, so there is no changelog entry.

**Short form** (methods pages): The base overhead (UPS 0.90-0.99, Lei and Masanet; LBNL 2024) puts towers at a yearly PUE of about
1.14-1.18. That is above the hyperscale fleets (Google about 1.09, Meta 1.08) and below Uptime's 2025 survey average for sites of 20 MW
or more (1.44). It is kept as a planning estimate [A]. It moves every design together and leaves the gap between designs unchanged
(Andrew, Nov 16, 2026).

## Nov 16, 2026: power plant water is thermoelectric cooling water, said with reservoirs beside it (decision; no numbers change)

**Finding.** The evidence note's section 7 (P5) found that the comparison depends on how reservoirs are counted.
- Every power plant water factor here is cooling water at thermoelectric plants: EIA-923 for the state table and the hourly grid
  (design 0008), and Siddik et al. for the grid regions. Evaporation from hydropower reservoirs is left out.
- On that basis, dry cooling's extra electricity costs 3-14% of the towers' own water at the places checked.
- With hydro-inclusive factors, a Western grid can reverse the comparison. At Phoenix, WRI's AZNM factor gives 34%, and Torcellini's
  7.85 gal/kWh gives about twice the towers' own water.

**Decision (Andrew, Nov 16, 2026).**
- Keep design 0008's basis.
- Say on every state's methods page that reservoirs are not counted, with that state's balancing authorities both ways (`energy.json`
  `grid_water`, `consumed_excl_hydro` and `consumed_incl_hydro`).
- Say on the cooling-systems page that the comparison can reverse in the West.

Northline branch `claude/zealous-mclean-10341d`.

**Short form** (methods pages): Power plant water here is cooling water at thermoelectric plants (EIA-923). Evaporation from
hydropower reservoirs is not counted; where it is, as in Arizona, the power plant water for dry cooling's extra electricity can exceed
what towers would use on site. Each state's grid regions are given both ways.

## Nov 17, 2026: water-cooled chillers on ASHRAE 90.1's curve (design 0021; model 1.17)

**What was wrong.** Through model 1.16 a water-cooled chiller's COP was carnot_water (0.62-0.78) x T_evap / lift, with no loss and a cap of 8
(FEMP's 5-8 [A]). On the shared and warm loops the lift is small (about 15 K in the hottest hours) and the Carnot term runs well above 8, so the
cap held in nearly every hour a towers or hybrid plant's chillers ran. A towers plant's hottest-hour PUE was then the same at every place
(the evidence note `docs/research/cooling-power-evidence.md`, branch `cooling-power-evidence`, P2), and 90.1's own code-minimum
machine runs above 8 (10.8) at the smallest lift its curve covers.

**Evidence.** ASHRAE 90.1-2016's default EIR-FT curve for water-cooled centrifugal chillers (COMNET 2017, as given in Goel, Rosenberg and
Eley 2017, PNNL-26917, Table 81), a biquadratic in leaving chilled water (40-54 F) and entering condenser water (60-85 F); at full
available load COP = rated COP / EIR-FT. It gains about 1.3% of COP per K of lift, where Carnot gains about 3%: the reason design 0015 found
"a Carnot fraction above 1" when it fitted the old form.

**Method.** The air-cooled form of design 0015: 1/COP = WATER_CHILLER_LOSS + lift / (carnot_water x T_evap), lift = entering condenser
water + range + 2 - T_evap, T_evap = supply - 2. Fitted by least squares on relative error over the curve's whole range with AHRI's 10 F
range: loss 0.0471, RMS error 0.8%, largest 2.6% (screw 0.065, scroll 0.068, reciprocating 0.054; the centrifugal is the large-plant
machine). carnot_water becomes 0.828-1.140, which keeps the rating band of every model before (COP 5.33-6.70 at AHRI's 44 F / 85 F,
code minimum 6.28 +/-11%, Lei and Masanet). The coefficient now passes 1, and with the loss the COP stays below Carnot's at every lift
(largest ratio 0.92; test). Below 90.1's smallest lift (12.89 K: 54 F water, 60 F condenser water) the COP holds at its value there
(WATER_MIN_LIFT [A], replacing the cap): no published full-load curve goes lower, makers' figures below it are part-load values the
model has no term for, and field measurements run under catalogue ones (GSA GPG-031, 2017). The fit is `docs/methods/chillers/fit_chillers.py`
(both chiller types, 0015's included, which was never committed), tested in `tests/test_chillers.py`.

**Correction.** Design 0015's carnot_air low end, 0.571, was the joint fit's own value and gives COP 2.91 at the air-cooled rating
point, not the 2.96 (EER 10.1) 0015 set the band to; 0.584 gives 2.96. The range becomes 0.584-0.761.

**Effect** (model 1.16 cell records against the chiller change alone, in memory, same draws and station correction, 100 MW of IT, p50;
`docs/methods/chillers/effect.md`). Towers' annual PUE falls 0.003-0.013 (most in Dallas) and their hottest hour about 1.2 MW on the
shared and warm plants; the chilled plant's hottest hour doesn't move (its lift stays above 90.1's range). Dry and pads move by 0.001-0.004
through the carnot_air correction. Dry's annual gap over towers on the shared plant: Grand Rapids 3.3 to 3.6%, Loudoun County 3.7 to 4.4%,
Dallas 4.9 to 6.0%, Phoenix 9.2 to 9.9%. Towers' hottest-hour PUE is still about 1.256 at all four places: the four 1-in-10-year
hottest-hour wet-bulbs are within about 2 K and the curve is flat, so it is now physics, not the cap, that keeps it close.

**Short form** (methods pages): Water-cooled chillers now follow ASHRAE 90.1's reference curve (fitted within 3%), gaining efficiency as
the condenser water cools down to the smallest lift the curve covers. Before, they ran at a COP of 8 almost every hour on the warmer loops.
Towers' electricity falls slightly (0.3-1.3% a year); dry cooling's yearly gap over towers is 3.6-9.9% at the places checked.

## Nov 17, 2026: outside air into the halls, a fifth design (design 0022; model 1.17)

**What was missing.** Every design ran its halls through a facility water loop. The design Meta, Amazon and Microsoft describe for most of
their fleets is outside air straight into the halls, cooled by wetted media on hot days, and most public dry-against-evaporative comparisons
are against it (evidence note, P3).

**Method.** The halls' air flow is the room's heat over the computers' air rise; fans at the air handlers' pressure [A]. Below the supply air
floor outside air is mixed with return air (outside share = rise / (return - outside)); up to the operator's setting (switch_setting,
design 0016) the supply floats with the weather; above it the pads (assist's media) cool the air, by the adiabatic balance (sensible
cooling = evaporation x latent heat), from just reaching the setting to the media's full effect down to the floor (pad_full, 0-1 [A]: no
operator publishes which); air-cooled trim chillers carry what the pads can't. Humidifiers make up their sampled share of the outside air's
shortfall below the low dew point. No dehumidification [A] (the fleets accept humid supply air). Liquid racks reject through the dry
design's loop on the plant's water. Water limits cut the pads' evaporation and move it to the trim chillers. Mixing, the adiabatic balance,
the setting and floor, the books and a hot hour by hand are tested (`tests/test_outside_air.py`); the compiled kernel agrees with physics.py
to 1e-12.

**Physics kept.** In hours hotter than the halls' return air at the supply floor, pads cooling all the outside air can take more water than
towers would for the heat (in the test grid: above about 43 C at 5% humidity on the shared plant, 33 C on the chilled plant, whose floor is
18-22 C). Liquid racks cost this design power in warm hours, where they save it in every other design.

**Check** (four cells, 400 draws, shared plant, all air-cooled halls, p50; `docs/methods/outside-air-check/check.md`). Hours on the pads:
Grand Rapids 1%, Loudoun County 4%, Dallas 15%, Phoenix 32% (26-39%), against Microsoft's Arizona "less than 40% of the year" and Amazon's
"about 90% of the time" without water. PUE 1.107 everywhere (hottest hour 1.11-1.12), between Meta's fleet 1.08 and AWS's regions 1.12-1.18.
Water withdrawn per IT kWh: Phoenix 0.25 L (0.17-0.38), between AWS's fleet 0.12 and Northern California 0.39 and near LBNL 2024's modeled
0.4; the other three near zero, as AWS's Ohio and Virginia 0.06. Microsoft's unverified Arizona WUE (1.63 and 2.24, from snippets and
sheets now gone) is six to nine times the model's: not resolved.

**Not on the site.** The design is in the packages and cell runs; waterledger.org's buttons wait for Andrew's local check (Nov 16).

**Short form** (methods pages): A fifth design, outside air into the halls with evaporative pads on hot days, as Meta, Amazon and Microsoft
run most of their fleets. With air-cooled halls it uses about 1.11 PUE in every climate checked, takes water 1-32% of the hours, and
withdraws 0.01-0.25 L per IT kWh, close to what those operators report.

## Nov 17, 2026: reuse never takes less than staff water (model 1.17)

- **Decision.** Under full treatment and reuse, water withdrawn is the larger of (evaporated less condensate) and staff water at the
  campus's size, on the average day and the peak day, at each end of the range. Andrew, Nov 2026: staff (drinking and sanitary) water
  still has to come from a supply, so the page never shows 0 gallons withdrawn.
- **Why.** Through 3.24.0, withdrawn under reuse was evaporated less condensate, floored at zero. A dry campus evaporates only its staff
  and maintenance losses, and the condensate from outside air can cover that. At Gaines Charter Township (model 1.16 cell, middle
  estimate) a 300 MW dry campus evaporates about 840 gpd and collects about 1,390 gpd of condensate, so it withdrew 0. Its staff
  water is about 2,410 gpd. On the peak day the gap is wider (humid summer air), and withdrawn was 0 there too.
- **Balance.** Where the floor holds, the campus takes more than the cooling needs. The surplus, withdrawn + condensate - evaporated,
  is returned: it leaves by a site drain or stormwater [A], as a septic site's condensate does, not by the sewer (to_sewer stays 0).
  At Gaines, 300 MW dry: 2,410 + 1,390 = 840 + 2,960 gpd. Through 3.24.0 returned was 0 under reuse, so a dry campus's books did
  not close; the existing test checked towers only. `tests/test_balances.py` now checks both days for a dry campus at 50, 300 and
  1,400 MW.
- **Which staff water.** Staff water only (`staff_q(..., part="staff")`, people times gallons a person a day), not the loop
  top-ups counted with it as non-cooling water since model 1.3: top-ups can be made from the treated water [A].
- **What changes.** Dry designs under reuse: at Gaines, withdrawn goes from about 70 gpd at 50 MW and 0 at 300 and 1,400 MW to
  about 1,060, 2,410 and 8,350 gpd. Pads, hybrid and towers evaporate more than their staff water at every size, so they are unchanged. The highest month
  follows the average day by the share reuse saves, and the annual total is the average day times 365.25, as before.

## Nov 17, 2026: model 1.17's open choices, accepted as built (decision; no numbers change)

The design notes and the grid fix left four choices that would change model 1.17's numbers. Andrew accepted the first three as
built ("Accept all four as built"). For the fourth he then said "I don't want anything double counted":

1. **`carnot_water` keeps its name** (design 0021). It now runs 0.828-1.140, the lift term's coefficient with a fitted loss, and
   the COP stays below Carnot's (test). A rename would reseed its draws and move every towers and hybrid number.
2. **`pad_full` stays sampled, 0-1** (design 0022). No operator publishes how far the pads run past the setting, and either end
   halves or doubles the outside air design's water.
3. **The outside air design's trim chillers stay air-cooled** (design 0022). Heat leaves by air, and there is no tower water in
   the hottest hours.
4. **Palo Verde's double count in EIA-930's 2019 hours is taken out** (design 0008). Those hours count Palo Verde in both AZPS and
   SRP. Every balancing authority is checked for the same fault. The fix goes into model 1.17 before Arizona's cells are rerun, and
   any other state whose balancing authorities change is rerun for it.

The design notes' other choices (the outside air label, the floating supply, humid supply air accepted) are accepted with them.

**Short form:** none for the first three; no number or method on the pages changes. The double count's fix records its own.

## Nov 17, 2026: nothing counted twice (model 1.17)

Andrew, Nov 17, 2026: "I don't want anything double counted." The packages were searched for any flow, MWh or load added twice into one total.

**What was searched.** Water, the cooling energy balance, grid water, supply scenarios, battery plants, site loads and range middles. Each was found to
close: withdrawn + condensate = consumed + returned with each flow once; staff water added once at the campus's size; condensate in returned only; one
balancing authority per campus; each supply MWh in one bucket; the state mix an average, not a sum. Two cases counted something twice, and a third put
a load on too much water.

**1. Curtailment in the PV and wind resource factors (design 0014, check 5).**
- *The fault.* The factors were fitted to EIA-923's delivered output, which has the grid's curtailment taken out. A supply scenario's dispatch then
  takes curtailment out again: PV and wind serve the campus first, and their surplus is exported with no credit. The Nov 11 entry already noted that
  "a behind-the-meter scenario partly double counts curtailment".
- *The fix.* The checks add each plant's balancing authority's 2024 curtailment back before fitting (`docs/methods/power_supply/curtailment.py`).
  - Solar, from Berkeley Lab's U.S. Utility-Scale Solar 2025 Data Update: ERCOT 7.1%, CAISO 3.7%, SPP 2.8% [V]. Other ISOs report none, so 0 [A].
  - Wind, from Berkeley Lab's Land-Based Wind Energy Technology Update 2025, figure file p. 47: SPP 10.5% [V]; ERCOT 4.6%, MISO 3.4%, NYISO 1.1%,
    CAISO 0.7%, ISO-NE 0.65% [F]; PJM 0 [A].
  - This adds 2.85% to the PV fleet's output and 4.91% to wind's.
- *The result.* The fleet factors rise: PV 0.84 to 0.86, wind at 110 m 0.99 to 1.01.
  - The sampled ranges stand, PV 0.76-0.92 and wind 0.93-1.05, because their ends are states that report no curtailment: PV Ohio, Wisconsin, Nevada
    and Georgia; wind Minnesota, Wyoming and Illinois.
  - Wind's low end had been explained by curtailed Texas and Oklahoma. Added back, they are 0.95 and 0.99.
  - No supply number changes.
- *Also fixed.* The checks had read the range midpoint where they meant 1.0. They now pin 1.0.

**2. The natural yield below a developed site's pervious share (runoff.loads).**
- *The fault.* Developed land is the whole site's Simple Method runoff x one concentration, which already carries the pervious share's surface runoff.
  The natural yield added below that share (Clark, Mueller and Mast 2000) is a whole-basin yield, surface runoff included. That surface part was
  counted twice, about 0.5-1% of a site's phosphorus and nitrogen.
- *The fix.* Below the pervious share only `runoff.natural_below` is added: the yield less natural land's own surface runoff (woods Rv) x the same
  basins' median flow-weighted concentrations, TP 0.022 and TN 0.26 mg/L [A: surface runoff carries the basin's flow-weighted concentration]. At 32 in
  of rain that is 6-7% less of the natural yield. The same applies to built land today.
- The site's runoff loads move by under 1%.

**3. Cooling phosphorus on blowdown alone (not a double count, a load on too much water).**
- *The fault.* A towers campus's inhibitor phosphorus was worked on all its returned water, which includes staff and maintenance wastewater and
  condensate, none of which is dosed.
- *The fix.* `WaterUse.blowdown` (3.25.0) is the model's returned water less condensate, with no staff water. `DataCenter.cooling_blowdown` uses it
  for towers and hybrid, both of which dose their recirculating water; through 3.24 only towers had a figure. Battery plants already used their own
  blowdown.

**Tests.** `tests/test_double_count.py`:
- the natural yield is split, not added;
- a developed site adds only the below-ground part;
- returned = blowdown + condensate + staff, each once;
- cooling phosphorus uses blowdown only;
- the fleet checks' ranges sit inside the curtailment-free fits.

**Other findings, not double counts.**
- Hourly grid water has no line-loss gross-up while the power options' factors do: an undercount of about 5%.
- Lake-source estimates leave staff water and condensate out of withdrawn and consumed: an omission.
- Both are left for their own fixes.

**Short form** (methods pages): Nothing is counted twice. Wind and solar output was fitted to what plants delivered after curtailment, and the
scenarios then curtailed again; curtailment is now added back first (the ranges don't change). Natural land's yield below a built site no longer
repeats the surface runoff the site's runoff already counts (under 1% of its phosphorus and nitrogen). Cooling-water phosphorus is worked on
blowdown alone, not on staff wastewater and condensate.

## Nov 17, 2026: no plant's generation in two balancing authorities (design 0008; model 1.17)

**What was wrong.** EIA-930 reported Palo Verde (plant 6008, about 4 GW) in both AZPS and SRP, hour for hour, until Dec 4, 2019, when
it moved the plant to SRP alone. The copy was 29.2 TWh of the 50.3 TWh EIA-930 put in AZPS in 2019, and it lifted AZPS's 2019 peak
hour from 8.2 to 12.2 GW. Summed over BAs, the lower 48's 2019 nuclear was 840.2 TWh against EIA-923's 809.4 (3.8% over). The Nov 16
entry gave AZPS's nuclear Palo Verde's own factor, so the copy no longer inflated AZPS's water, but it still made AZPS's 2019 hours
nuclear-heavy (Andrew, Nov 17: nothing double counted).

**How every BA was checked** (all 67 BAs, 2019-2025; EIA-923 2019-2024, final releases):
- **Copies.** For every pair of BAs and every class, the hours in which both report over 50 MW, agree within 0.5%, and step by
  the same MW (within 1) from a step over 5 MW. AZPS and SRP nuclear do that in 13% of their shared hours. The next pair is ISNE
  and NYIS nuclear, two fleets of about 3.3 GW, in 0.15%, scattered across the years: chance.
- **Steps.** For every pair and each of coal, gas, nuclear and oil, the share of one BA's largest hourly steps (its top 0.5%)
  that the other repeats in the same hour, in the same direction and at least 0.8 times as large, against the same share a week
  apart (chance). Three pairs stand out: AZPS nuclear in SRP (84%, chance 0), PSEI coal in NWMT (91%, chance 16%) and PACW coal
  in PACE (70%, chance 34%).
- **Balances.** Each BA's EIA-930 generation by class, month and year against EIA-923's plants filed under that BA. Where a BA
  reports more than EIA-923 gives it, the plant filed elsewhere whose monthly generation best explains the excess (correlation
  of month-to-month changes) was found, and the host BA's own residual was regressed on the same plant. A host whose residual
  falls with the plant has given the plant (or the share) up: a move. A host whose residual doesn't move has kept the whole
  plant: a double count. The step test alone can't tell the two apart (PacifiCorp dispatches PACE and PACW together); the balance
  decides.

**What was found.**
- **Three double counts.**
  - **Palo Verde in AZPS** until 2019-12-04T07 (SRP holds the plant; EIA-923 files it under SRP).
  - **St. Lucie in FMPP**, every year: FMPP reports the Florida Municipal Power Agency's and Orlando Utilities' shares of unit 2,
    about 1 TWh a year. FPL's EIA-930 nuclear equals EIA-923's whole FPL fleet, St. Lucie included, within 0.7% in 2019-2021,
    2023 and 2024, and within 17 GWh in 33 of the 34 months from Mar 2022 to Dec 2024. FMPP's monthly excess follows St. Lucie
    (r = 0.99) and FPL's residual doesn't move with it (slope 0.01). Florida's nuclear summed over BAs ran 3.4% above EIA-923's
    in 2023 and 2024.
  - **Colstrip in PSEI**, 2019 and 2020: PSEI reported Puget Sound Energy's share (4.5 TWh in 2019, 2.2 in 2020, none from
    Jan 1, 2021) while NWMT's EIA-930 coal ran 2.7-3.3% above EIA-923's, Colstrip included. 92-94% of PSEI's largest coal
    steps are repeated in NWMT at least as large (9-14% a week apart).
- **Moves, not double counts** (the host gives the plant up): Four Corners shares in PNM and SRP (AZPS's coal falls short of
  EIA-923's by about what PNM and SRP report); Centralia in GRID (BPAT's EIA-930 coal is 0, GRID's equals the plant's within
  1%); Comanche (filed under WACM) in PSCO; Jim Bridger in PACW (PACE gives up more than PACW reports); Asheville in CPLW (CPLW
  equals the plant month by month; CPLE's residual falls with it, slope -1.06, and CPLE takes in a Duke Energy Carolinas plant
  DUK gives up, slope -0.98; DUK, CPLE and CPLW together are 2.3% under EIA-923, the usual shortfall); FPC and TEC plants in FMPP
  and SEC gas; SRP gas plants in AZPS; NEVP plants in LDWP. JEA's EIA-930 coal above EIA-923's is a class difference (Northside
  burns petroleum coke, which EIA-923 calls petroleum), not Scherer. Other excesses by class are dual-fuel plants EIA-930 files
  under another fuel (Duke's coal units burning gas: DUK coal +13 TWh and gas -19 TWh a year); the BA's thermal total shows no
  excess.
- **Weak matches** (correlation 0.5-0.6 of monthly changes with a plant in another region: ERCO coal with an Oklahoma plant, CISO
  gas with a Florida plant, PNM coal with a PJM plant) are chance among the thousands of plants tried, and were not acted on.

**Decision** [A]. Generation EIA-930 counts in two BAs is left out of the BA that holds the copy or the share, and stays in the BA
holding the whole plant, the one EIA-923 files it under, so each MWh is counted once (`waterledger_data.grid930.DOUBLE_COUNTED`,
applied by `grid930.hourly`; `raw=True` gives EIA's values). The class is NaN in those hours, which `intensity` reads as not
reported (0 MW). Why the holder and not the share: the holder's EIA-930 series is the whole plant, as EIA-923 has it, and the
plant's water goes with it; splitting by ownership would need each plant's share and each BA's series rebuilt, and EIA-930 doesn't
do that elsewhere either (a share EIA-930 moves to another BA stays there). The BA fuel table (`ba_fuel_water_2024.csv`) loses the
fallback rows these three classes had (36 rows); nothing else in it changes. With the three out, the lower 48's nuclear summed over
BAs is within 0.7% of EIA-923's every year 2019-2024 (809.4, 789.9, 779.6, 771.5, 774.9 and 781.9 TWh).

**What changes**, one cell each, a flat 100 MW, ERA5 2019-2024 uncorrected at the cell, in memory, gal/MWh. Before is model 1.17's
grid as of the Nov 16 entry (EIA-930 as reported); the Orlando and Seattle cells are outside the published states:

| BA (cell) | kind | basis | average day, before | after | peak day, before | after |
|---|---|---|---|---|---|---|
| AZPS (33.50, -112.00) | consumed | average | 505 | 453 | 723 | 699 |
| | | marginal | 313 | 313 | 397 | 397 |
| | withdrawn | average | 517 | 468 | 742 | 725 |
| | | marginal | 316 | 316 | 400 | 400 |
| FMPP (28.50, -81.50) | consumed | average | 273 | 273 | 290 | 287 |
| | | marginal | 276 | 276 | 293 | 293 |
| | withdrawn | average | 2,385 | 315 | 3,046 | 340 |
| | | marginal | 314 | 317 | 331 | 334 |
| PSEI (47.50, -122.25) | consumed | average | 90 | 36 | 136 | 59 |
| | | marginal | 17 | 14 | 47 | 43 |
| | withdrawn | average | 103 | 51 | 153 | 81 |
| | | marginal | 24 | 19 | 64 | 59 |

AZPS's marginal doesn't change: Palo Verde ran flat, so it adds little to the hour-to-hour changes the median slope is fit on. Its
average falls about 10%: its 2019 hours lose a fleet at about 704 gal/MWh consumed (Palo Verde's towers), above the mix of
AZPS's own coal (about 736), gas (about 293) and solar. FMPP's
withdrawal falls by 87%: St. Lucie is cooled once-through by seawater (33,515 gal/MWh withdrawn), and that water belongs to FPL's
hours, which hold the plant. No other BA changes: SRP, FPL and NWMT keep their series, and the other BAs' series and table rows are
as they were.

**Which states.** Of the 12 published states, only Arizona has places served by these BAs: 57 of its 83 cells list AZPS (always
with another BA). No published state has places in FMPP or PSEI. Arizona's cells must run on this change.

**Short form (methods pages):** From model 1.17 no plant's generation is counted in two balancing authorities: EIA-930 reported Palo
Verde in both Arizona Public Service and Salt River Project until December 2019, and two utilities' shares of St. Lucie and
Colstrip as well as the whole plants, so those copies are left out and each plant counts once, in the area that holds it. Arizona
Public Service's average grid water falls about 10%.

**References.** U.S. EIA: Form EIA-930 (2019-2025), Hourly Electric Grid Monitor six-month balance files; Form EIA-923 (2019-2023
final revisions, 2024 final), Schedules 2-5, Page 1, https://www.eia.gov/electricity/data/eia923/.

## Nov 16, 2026: solar and wind on a study's own forcing, and solid oxide fuel cells (designs 0018 and 0019; branch `supply-on-aorc`)

**Why.** In a coupled study every model runs on the study's one weather forcing (Andrew, Nov 14-15); the Clam River study runs on AORC,
which gives global horizontal radiation and the 10 m wind, not ERA5's beam and 100 m wind. Scripts and results in
`docs/methods/power_supply/` (its README's table); the design is [0018](../design/0018-supply-on-a-study-forcing.md).

**PV.** `pv.hourly_from_ghi` splits the global into beam and diffuse and runs the same PVWatts chain. The split is Erbs's (PVsyst's
default): on AORC's global at three SURFRAD stations it scattered least of Erbs, DISC and DIRINT (DIRINT was best on the stations' own
measured global; Andrew chose the industry norm, Nov 16). AORC's radiation is centred on its stamp (check A1). Against EIA's 2024 tracking
fleet (944 plants), the chain on AORC needs 0.89 overall and 0.73-1.03 across the 15 states with ten or more plants, with curtailment added
back as for ERA5 (Nov 17), wider than ERA5's 0.75-0.94 because AORC's own radiation scatters more against stations (A2: daily 26-31% against
20-22%). `pv.RANGES_AORC` carries it.

**Wind.** AORC's 10 m wind steps down against ERA5's on January 1, 2018 at five of six points tested (20-60%; not on the Texas plains),
and the Clam River study's Cadillac airport anemometer dates the step to the day while its own wind holds. No factor fixes a step that
differs by place. **Decision (Andrew, Nov 16): a study on AORC runs wind on ERA5's 100 m wind and states the exception.**
`wind.hourly_from_10m`, with a month-by-hour shear table from ERA5's 10 m and 100 m wind, stays for a forcing whose 10 m wind is
homogeneous. The ERA5 wind path's hours against EIA-930's MISO wind (250 plants, 31 GW): hourly correlation 0.949, the night 4-9% strong
against midday by season; accepted.

**Fuel cells** ([0019](../design/0019-solid-oxide-fuel-cells.md)). Solid oxide servers on gas, as data centers buy them: heat rate
6,600-7,500 Btu/kWh HHV from EIA-923's gas fuel cell plants (fleet 7,496; by the year online, about 6,650 for the newest to 7,400 for the
oldest), with the fleet's age a setting (`age_years`), sampled when not given and stated when it is; the model holds no state between
runs (Andrew: "sample it or assume it and state"). Start-up and restart water 0.01-0.69 gal/MWh, consumed. The 325 kW server is the
unit, outages last 24 hours, and the count carries a reserve from the servers' availability (binomial: a 1-in-10,000 chance of too few up in an hour) in place
of N + k. Air permits stay in the study's notes.

**Numbers.** The ERA5 supply path is unchanged to the bit (`tests/test_supply_identity.py`, against main f370fcc). Fuel cells' numbers
change, so the release that carries this needs a model step. **Decision 4 (Andrew, Nov 16):** `scenario.Supply` and `size` take a study's
forcing (`scenario.ForcingWeather`: PV on the forcing, wind on ERA5), so a study's grid, grid-plus-gas and islanded cases come from the same
tested runner rather than a copy of it.
