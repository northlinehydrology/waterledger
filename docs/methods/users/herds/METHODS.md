# HerdBmi: livestock water, the long note

Design 0028, section 4.6, session S5, Dec 7, 2026. Code: `waterledger_models.users.herds`, on the shared `frame`
(modes, destinations, balances) and `supply_system.by_year`. The short note is [README.md](README.md). Assumptions are
marked [A].

## 1. What it is

One component for each herd or flock: a CAFO placed from its permit, or the pasture herds and farmsteads of a HUC-12
from county head counts. Its water each day is head by kind times drinking water by air temperature, plus service
water. That is level 2 of the evidence ladder: per head, with a temperature term. Storage (level 3) comes only with
manure storage and the nitrate stage (tier 3, Q9).

It runs `free` in every run by default: permits give head counts, not water (design 0028, 4.6). A large farm that
reports its withdrawals (Michigan's Part 327 reporters include livestock) can run `constrained` or `replay` on them,
and the component passes the conformance test in all three modes.

No place's numbers are in the component. Weather comes only through its inputs (the one-forcing rule). The source
split between wells and ponds is Basin Ledger's routes, not the component's choice: the Rappahannock's gap list asked
for the county layer's ground and surface shares, and those go on the routes (`usgs_ground_share` in the skill table
gives them for each county).

## 2. The day

1. **Head** by kind on the day (`head_series`): a number; `{year: head}`, linear between years and flat outside (the
   Census of Agriculture's counts); or `{YYYY-MM-DD: head}`, each value held from its date and none before the first
   (a permit's phases, as an expanding CAFO).
2. **Drinking water** a head (`drinking_l`), OMAFRA's typical figure (Ward and McKague 2023, Factsheet 23-023: the
   annual-average daily use under Ontario conditions), moved by the day's temperature:

   | Kind | Typical, L a day (range) | Temperature term |
   |---|---|---|
   | dairy_milking | 115 (68-155) | + 0.54 L per degC of the day's mean (NASEM 2021, the lactating cow's equation without dry matter intake, after Appuhamy et al. 2016; 0.76 with it). Option: + 1.20 L per degC of the day's minimum (Murphy et al. 1983, as NRC 2001 recommends) |
   | dairy_dry | 41 (34-49) | NASEM 2021's dry cow: 0.44 T + 0.061 (T - 16.4)^2, as a change from the reference |
   | dairy_heifer, dairy_calf | 25, 9 | + 2.7% of the typical a degC [A] |
   | beef_cow, beef_feeder, cattle_other, bulls | 55, 33 [A], 25 [A], 38 | + 2.7% a degC [A] |
   | hogs (an inventory's mix) [A], hogs_finishing, hogs_nursery, sows [A] | 6.5, 9, 2.0, 16 | none [A] |
   | layers, broilers, turkeys (a bird) | 0.25, 0.28, 0.513 | x 1.5 on a day whose maximum passes 30 degC |
   | horses, sheep [A], goats [A] | 32.5, 4.4, 7.6 | none [A] |

   - The cattle's 2.7% is Linn (1991)'s dry cow: 9.7 gallons at 40 F and 16.2 at 80 F (Eastridge, *Buckeye Dairy
     News* 8(1)), 1.11 L a degC, over OMAFRA's 41 L dry cow [A: applied to every non-lactating animal].
   - Poultry's 1.5: OMAFRA 23-023, use "can rise 50 percent" above 30 C, taken on the day's maximum [A: barns are
     ventilated with outside air].
   - The reference is 8 degC on the mean (3 on the minimum) [A: OMAFRA's typical is Ontario's annual average;
     southern Ontario's annual mean is about 6.5-9 degC from Ottawa to Toronto]. Below 0 degC the temperature is held
     at 0 [A: waterers are heated and animals housed, so intake stops falling].
   - NASEM's dry cow curve has its least at 12.8 degC and rises on both sides. Below 12.8 degC it is kept as
     published, down to the 0 degC floor [A]: at 0 degC a dry cow drinks 8.6 L more than at the reference.
   - The `hogs` kind is a Census inventory's mix [A]: a tenth breeding (sows 15-20 L), the rest market hogs over
     OMAFRA's weaner, feeder and finisher classes (2.0, 4.5, 5.9, 9 L).
   - Goats have no OMAFRA figure in the evidence. Lovelace's goat median, 2.0 gallons whole-farm, stands in [A].
   - Any kind takes its own settings (`kinds:`), and a kind not in the table takes its own `drinking_l`.
3. **Service water** a head:
   - milking cows' parlor and cleaning, 6.3 gallons: a metered Ohio farm's (MSU Extension). The range runs to 17
     gallons, Ohio State's "possibly up to" (Eastridge).
   - sprinklers, 17.5 gallons a cow on a day whose maximum passes 80 F (26.7 degC): Harner (2013)'s 15-20 gallon
     planning figure, and the Kentucky study's switch (MSU Extension, *Water use for heat abatement*). Only for the
     share of the herd under them (`sprinkler_share`, default 0 [A]: farm by farm).
   - flush water, farm by farm (default 0; often recycled lagoon water, which is not a withdrawal).
   - drinkers' spillage, a share of drinking water: hogs 25% [A: half of the pre-1990 barns' 50%, OMAFRA 23-023].
   - Plate-cooler water reused as drinking water is not added twice.
4. **The modes** (`frame.record_day`). `free`: the day's water. `constrained`: the record's period total over the
   standalone run's (model_totals, from `standalone_totals(config, weather, cls=HerdBmi)` on the study's weather), the
   day's classes scaled alike; a gap runs free and is flagged. `replay`: a daily record's day exactly (to the bit with
   no limit acting); a monthly or annual one spread over the model's days.
5. **A limit** cuts service water first (sprinklers, parlor, flush and spillage alike), then drinking water [A]. The
   cut is reported unmet, by class.
6. **Where it goes.** 83% consumed: Shaffer and Runkle (2007), USGS SIR 2007-5197, Table 9, the Great Lakes Basin's
   livestock median (80-90 its quartiles). The rest is the manure's water: a return to `land` by default (it is spread
   on fields), or shared among destinations (`return_to`).
   - Milk's water is product, inside consumption: 33 kg of milk a milking cow a day [A: USDA NASS's 22,393 lb a cow
     in 2015, 27.8 kg a day over every milk cow, over the 84% milking], 88.1% water (USDA FoodData Central, whole
     milk).
   - The manure's nitrogen and phosphorus are not routed: manure stays in SWAT+'s management (decision 9) until the
     nitrate stage, when SWAT+'s operations on those fields are removed so nothing is applied twice.
7. **Mass.** Species are carried at the intake's concentration: the return carries its share, the rest is
   unreturned. No loads are added.
8. **Energy:** pumping at a fixed lift or a declared intensity [A]. A dairy's milking and milk-cooling electricity a
   cow is not built: no source yet.

Every day closes in water and mass. The conformance test runs three cases: `free` with a dated phase, a series by
year, sprinklers and returns to land and stream; `constrained` on a monthly record with a gap; and a daily `replay`
with gaps taken as zero. The unit tests check each kind's temperature term against its source, service water, head
series, the year's split and product, a limit's order, the modes, the Census mapping and the inputs.

## 3. Head counts for a study

`census_herd(counts)` turns a county's (or a HUC-12's share of a county's) Census inventory into kinds [A: the
mapping]:
- milk cows: 84% milking and 16% dry (a 305-day lactation and a 60-day dry period);
- beef cows; cattle on feed as feeders;
- other cattle: cattle excluding cows, less those on feed;
- hogs; layers and pullets; broilers; turkeys; horses with mules, burros and donkeys; sheep; goats.

A study gives each herd its Census counts by year, so the herd follows the Censuses between 1997 and 2022. A CAFO's
permit gives its own kinds and dated phases. The rest of the county's head is spread over its pasture and farmsteads
by HUC-12 [A: by pasture and hay area].

`lovelace_gpd(counts)` gives Lovelace (2009)'s estimate for the same counts, the check below.

## 4. Check against Lovelace (2009) and USGS 2015

`skill_lovelace_usgs_2015.py`, outputs `census_counts.csv`, `usgs_2015_livestock.csv` and `lovelace_kinds.csv`.
Sources:
- Head: USDA NASS Quick Stats' bulk file of animals and products (`qs.animals_products_20261121.txt.gz`, the public
  download of the Census's county tables): inventory, 2012 and 2017. Linear to 2015, as the component takes a series
  by year. A withheld value (D) is held at the other Census's count [A].
- Lovelace, J.K., 2009, *Method for Estimating Water Withdrawals for Livestock in the United States, 2005*: USGS SIR
  2009-5041, Table 1. The same 2015 head times its coefficients (gallons a head a day: drinking, cooling, sanitation
  and waste disposal).
- USGS 2015: `waterledger_data.wateruse.usgs_2015` (Sleckman, Ross and Cook 2026, doi:10.5066/P14Q6AVK), LI-WGWFr +
  LI-WSWFr.
- Weather: each study's own, 2015, the station or cell nearest the county's centre [A]: Little River's gridMET SWAT+
  stations, the Dowagiac's Basinworks gridMET pack, the Rappahannock's SWAT+ stations. Only the temperatures are used.

The component runs with every default: no sprinklers, hogs' 25% spillage.

| County | Model, Mgal/d | Lovelace median (25th-75th) | USGS 2015 | Model / Lovelace | Model / USGS | Lovelace / USGS | Jul / Jan | Items withheld |
|---|---|---|---|---|---|---|---|---|
| Cass, MI | 0.40 | 0.60 (0.45-0.75) | 0.45 | 0.66 | 0.88 | 1.34 | 1.06 | 1 |
| Van Buren, MI | 0.28 | 0.32 (0.21-0.33) | 0.25 | 0.86 | 1.11 | 1.29 | 1.17 | 1 |
| Berrien, MI | 0.12 | 0.16 (0.12-0.18) | 0.14 | 0.76 | 0.85 | 1.12 | 1.15 | 0 |
| St. Joseph, MI | 0.42 | 0.52 (0.37-0.57) | 0.38 | 0.81 | 1.10 | 1.36 | 1.16 | 0 |
| Culpeper, VA | 0.34 | 0.35 (0.28-0.35) | 0.41 | 0.98 | 0.84 | 0.86 | 1.49 | 1 |
| Fauquier, VA | 0.67 | 0.72 (0.58-0.72) | 0.76 | 0.93 | 0.88 | 0.95 | 1.52 | 1 |
| Madison, VA | 0.36 | 0.37 (0.30-0.37) | 0.39 | 0.97 | 0.91 | 0.94 | 1.62 | 3 |
| Orange, VA | 0.34 | 0.34 (0.28-0.35) | 0.33 | 1.00 | 1.03 | 1.04 | 1.56 | 1 |
| Rappahannock, VA | 0.16 | 0.17 (0.14-0.17) | 0.16 | 0.99 | 1.02 | 1.03 | 1.67 | 0 |
| Williamson, TX | 1.05 | 0.98 (0.83-0.98) | 1.21 | 1.07 | 0.86 | 0.81 | 1.56 | 1 |
| Milam, TX | 1.27 | 1.02 (0.85-1.05) | 2.28 | 1.24 | 0.56 | 0.45 | 1.54 | 4 |
| Bell, TX | 0.61 | 0.52 (0.44-0.52) | 0.77 | 1.18 | 0.79 | 0.67 | 1.51 | 4 |
| Travis, TX | 0.32 | 0.27 (0.23-0.28) | 0.36 | 1.19 | 0.90 | 0.76 | 1.48 | 1 |
| Bastrop, TX | 1.01 | 0.86 (0.72-0.86) | 0.94 | 1.17 | 1.07 | 0.91 | 1.57 | 0 |

By Lovelace's kinds, the model's gallons a head a day over 2015 (`lovelace_kinds.csv`), against Lovelace's median
(25th-75th; minimum-maximum):

| Kind | Michigan | Virginia | Texas | Lovelace |
|---|---|---|---|---|
| Dairy (milk cows, milking and dry) | 33.0 | 33.2 | 34.1 | 35 (20-35; 18-65) |
| Beef and other cattle | 9.7 | 12.0 | 14.8 | 12 (10-12; 6.6-16) |
| Hogs | 2.15 | 2.15 | 2.15 | 3.5 (2.6-4.5; 2.0-8.1) |
| Laying hens | 0.07 | 0.07 | 0.08 | 0.06 (0.05-0.09; 0.03-0.12) |
| Broilers | 0.08 | 0.08 | 0.09 | 0.06 (0.04-0.07; 0.02-0.10) |
| Turkeys | 0.14 | 0.14 | 0.16 | 0.10 (0.08-0.12; 0.05-0.22) |
| Horses | 8.6 | 8.6 | 8.6 | 12 (12-12; 8.5-15) |
| Sheep | 1.16 | 1.16 | 1.16 | 2.0 (1.5-2.0; 0.7-3.3) |
| Goats | 2.0 | 2.0 | 2.0 | 2.0 (2.0-2.0; 1.0-4.0) |

Reading:

- **Dairy and beef sit on Lovelace's coefficients.** The weather moves beef from 9.7 gallons in Michigan to 14.8 in
  Texas, either side of Lovelace's 12. Dairy, with parlor water, is within 6% of Lovelace's 35.
- **Hogs are low:** 2.15 gallons against a 3.5 median, below the 25th percentile (2.6). OMAFRA's drinking figures and
  25% spillage leave out washing between groups and pit flushing, which Lovelace's coefficients carry. There's no
  source for them in the evidence yet. Cass's 142,000 hogs make it 0.66 of Lovelace's estimate.
- **Horses and sheep are at Lovelace's minimum,** on OMAFRA's drinking figures alone. Both are small in every county
  here.
- **Poultry are above Lovelace's medians,** within its ranges: OMAFRA's per-bird figures and the hot days.
- **Against USGS:** 0.85-1.11 in Michigan and 0.84-1.03 in Virginia. In Texas, 0.86-1.07 except Milam (0.56) and
  Bell (0.79). There USGS is 1.5 to 2.2 times Lovelace's coefficients for the same head, so the gap is USGS's Texas
  coefficients (TWDB's estimates [A: to confirm]), not the temperature term. Four Census items are withheld in each of
  Milam and Bell, among them 2017's beef and milk cows.
- **Season:** July over January is 1.06-1.17 in Michigan (hog-heavy, no temperature term for hogs) and 1.5-1.7 in
  Virginia and Texas (cattle on pasture).
- USGS's county figures are themselves coefficients times head, so this checks scale and the temperature term's
  size, not skill in time. No farm's metered record was found in the public sources. The MSU-reported Ohio dairy
  (29.9 gallons a cow a day whole-farm) is one farm.

## 5. Sensitivity (Morris)

Script: [../sensitivity_herds_turf.py](../sensitivity_herds_turf.py). Output: `morris.csv` and
`../run_info_herds_turf.json`. Method: Morris elementary effects (Morris 1991; mu*, Campolongo et al. 2007), with the
data center analysis's functions unchanged. r = 60 trajectories on a 4-level grid, 780 runs, seed 20261207.

Setup: one hypothetical mixed herd, `free`, 2010-2019 on the Rappahannock study's Culpeper station (sta070, S3's
screen's weather): 500 milking cows, 95 dry cows, 400 heifers, 1,000 beef cows, 20,000 hogs and 50,000 laying hens.
Twelve priors, each uniform over its range: OMAFRA's drinking ranges (milking cows, beef cows, hogs, hens); the
milking cows' slope over NASEM's two equations (0.54-0.76 L a degC); parlor water 6.3-17 gallons; the sprinkler share
0-1 [A]; the beef slope 0.5 to 1.5 times Linn's [A]; hogs' spillage 0-0.5 [A]; the reference 6.5-9 degC [A]; the
floor -5 to 4.4 degC [A]; consumption 0.80-0.90 (Shaffer and Runkle's quartiles).

The priors with the largest mu* for each output (the output's mean over all runs in brackets):

| Output | First | Second | Third |
|---|---|---|---|
| Withdrawal, m3 a day (333) | hogs' drinking 203 | hogs' spillage 60 | milking cows' drinking 44 |
| Jul-Aug over Jan-Feb (1.27) | hogs' drinking 0.15 (down) | beef slope 0.11 | sprinkler share 0.11 |
| Maximum day over the mean (1.17) | hogs' drinking 0.10 (down) | beef slope 0.07 | sprinkler share 0.07 |
| Land return, m3 a day (48) | consumption fraction 33 | hogs' drinking 29 | hogs' spillage 9 |

Reading:

- **The water is head times each kind's drinking figure.** In this herd the hogs' (2-10 L, a five-fold range) leads,
  and their spillage second. A study with hogs should take its farms' own figures, or Lovelace's state coefficient as
  a check.
- **The season is the cattle's temperature term and the sprinklers.** More hog water (no temperature term) flattens
  it. The milking cows' slope (NASEM's 0.54 or 0.76) and the reference and floor matter little.
- **The return to land is the consumption fraction,** 0.80-0.90: the manure's water is a small difference of two
  large numbers. The nitrate stage will want it from the manure plans instead.

## 6. Exceptions to the standard treatment

As design 0028, section 3, for existing users: no designs (a herd is what it is; a scenario changes its head or its
sprinklers), no shared Monte Carlo runner (the study's calibration ensemble carries the uncertainty), no standard
loads, no stored runs, no `Facility`. Grid water comes through the grid component from the herd's electricity, which
is pumping only for now.

## 7. For a study

- Every herd class in or out, from what source (CLAUDE.md's standing rule): CAFOs from EGLE's (or the state's) permit
  list with their kinds and phases; the rest of each county's Census head by HUC-12.
- The source split from USGS's county ground and surface shares, on Basin Ledger's routes.
- `free` in history and scenarios, unless a farm reports its withdrawals.
- Calibrate with the hydrology only if the herds matter for flow (rarely; Cass's 0.4 Mgal/d is 0.02 m3/s). Their
  weight is in the nitrate stage.

## 8. Left open

- Hogs' washing and flushing water: no source yet. Hogs run below Lovelace's 25th percentile.
- No temperature term for hogs, horses, sheep and goats: no figure in the evidence.
- A dairy's milking and milk-cooling electricity a cow: no source yet.
- A metered farm's daily or monthly record, to check the temperature term in time rather than in scale.
- CAFO manure storage and land application, with N and P: tier 3, with the nitrate stage.
