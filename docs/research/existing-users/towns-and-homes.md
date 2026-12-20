# Daily water-user models for towns and homes: literature and methods (Dowagiac basin)

Research for the plan to build daily BMI water-user components (public supply towns, sewers, private wells with septic)
coupled to SWAT+ and MODFLOW 6, for the Dowagiac River basin (Cass, Van Buren, Berrien counties, Michigan).
Public sources only. Researched Dec 5, 2026.

Conventions:
- Every number carries its source. `[A]` marks my own inference or arithmetic. `[unverified]` marks a number I could
  not read in the primary source (secondary citation only, or source blocked).
- pubs.usgs.gov, waterdata.usgs.gov, ScienceBase and michigan.gov water-use pages refused automated fetches (HTTP 403)
  during this research, so several USGS numbers come from usgs.gov landing pages, search snippets, or the USGS 2015
  county release already shipped inside Water Ledger (see 3.1).

---

## 0. Basin-local numbers found (use these first)

| Item | Value | Source |
|---|---|---|
| Self-supplied domestic coefficient, Michigan 2015 | **72 gpcd**, applied uniformly statewide (county values 71.9–72.1; median of 83 counties 72.0) | USGS revised 2015 county estimates, Sleckman, Ross & Cook (2026), doi:10.5066/P14Q6AVK, as shipped in `waterledger_data/tables/usgs_2015_revised_county.parquet` (DO-WGWFr ÷ (TP-TotPop − PS-TOPop)) `[A: division mine]` |
| Self-supplied population, 2015 | Cass 38,815; Van Buren 48,682; Berrien 45,599 (whole counties) | same file `[A]` |
| Self-supplied domestic withdrawals, 2015 | Cass 2.79, Van Buren 3.51, Berrien 3.28 Mgal/d, all groundwater | same file |
| Public supply withdrawals per person served, 2015 | Cass 89.5, Van Buren 134.5, Berrien 113.9 gpcd; Michigan 140.7 gpcd | same file `[A]` |
| Public-supply domestic deliveries per person served, 2015 | Cass 68.5, Van Buren 57.2, Berrien 56.9 gpcd; Michigan 65.6 gpcd | same file `[A]` |
| Michigan private household supply | 187 Mgal/d total, 18.7 Mgal/d consumptive (10%) | EGLE water use data table (via search snippet; page 403 to fetch). 187.01 Mgal/d equals the USGS 2015 Michigan self-supplied domestic total, so EGLE appears to carry the USGS estimate forward `[A]`. https://www.michigan.gov/egle/about/organization/geologic-resources-management/groundwater/water-use/reporting/water-use-data `[unverified table read]` |
| Michigan public supply | 885.4 Mgal/d total, 110.7 Mgal/d consumptive (12.5% `[A]`) | same EGLE page `[unverified table read]` |
| Village of Cassopolis (in basin) | 2 wells (Well 4 with VFD, Well 5), 750 gpm each, total 1,500 gpm, firm 750 gpm (1.08 MGD); 400,000 gal elevated tank; pressure 47–52 psi at tank base; 833 accounts; 22 mi of 2–16 in. main; **2017 average day 218,000 gpd, max day 431,000 gpd (ratio 1.98 `[A]`)**; planning trigger: max day > 80% of firm capacity; level-of-service goal "water loss below 17%"; one recorded day of 870,000 gal (Mar 12, 2017) judged a meter/record error | Wightman (2019), *Village of Cassopolis Water System Asset Management Plan* (updated per EGLE, Nov 15, 2019). https://cms1files.revize.com/cassopolismi/Document_Center/Services/Water%20&%20Sewer/Water%20Quality%20Reports/2019.11.15%20Cassopolis%20Water%20AMP%20Report%20(updated%20per%20EGLE)%20-%20online%20version%20reduced.pdf |
| City of Dowagiac | community groundwater system, ~6,350 served (directory listing) | https://reference.geoconnex.us/collections/pws/items/MI0001860 and directory sites `[unverified against SDWIS]` |

Implication `[A]`: Michigan 2015 self-supplied domestic use is a flat 72 gpcd × population, not a measured or weather-driven
number. A daily model should keep 72 gpcd as the annual-mean anchor (so the total matches the state's reported figure) and
add the daily shape (indoor flat, outdoor weather-driven) underneath it.

Other EGLE Asset Management Plans (required for systems serving ≥1,000) and Water Reliability Studies (required
elements: existing, 5-yr and 20-yr average-day, max-day and peak-hour demand, supply and storage capacity) are the
best per-town source for the 32 basin systems; examples: Flint 2013 (Rowe), Traverse City 2021 (HRC), Ypsilanti master
plan. https://www.michigan.gov/documents/snyder/Rowe_2013_Reliablity_Study_compressed_515343_7.pdf ;
https://cms3.revize.com/revize/ypsilantiwater/Documents/About/Document%20&%20Reports/Water%20System%20Master%20Plan/Water%20Master%20Plan%20Report.pdf

---

## 1. Municipal (public supply) demand at a daily step

### 1.1 USGS national public-supply models (2020s)

- **Alzraiee, A.H., et al. (2024)**, "Next generation public supply water withdrawal estimation for the conterminous
  United States using machine learning and operational frameworks," *Water Resources Research* 60(7),
  doi:10.1029/2023WR036632. Gradient-boosted ML on reported withdrawals; monthly and annual estimates by water service
  area (WSA) and HUC12, 2000–2020. Per-capita withdrawals range ~30–650 gpcd; national annual mean fell 0.58 gpcd/yr
  2000–2020; key predictors: population, warm-season precipitation, counts of large buildings and houses,
  urban/commercial land. https://www.usgs.gov/publications/next-generation-public-supply-water-withdrawal-estimation-conterminous-united-states
- **Luukkonen, C.L., Alzraiee, A.H., et al. (2023, v2.0 Aug 2024)**, data release "Public supply water use reanalysis
  for the 2000–2020 period by HUC12, month, and year," doi:10.5066/P9FUL880. Model inputs, Python code, outputs; v2.0
  added a child item "R code used to estimate public supply consumptive water use" which uses an *assumed fraction of
  deliveries for outdoor irrigation and estimates of evaporative demand*; monthly consumptive use by HUC12/WSA, 2009–2020.
  https://www.usgs.gov/data/public-supply-water-use-reanalysis-2000-2020-period-huc12-month-and-year-conterminous-united
  (The outdoor fraction values were not visible; read the R code before reuse `[unverified]`.)
- **Luukkonen, C.L., et al. (2025)**, JAWRA, harmonized withdrawal training data: annual data for 81% of PS WSAs,
  monthly for 47% (≥1 yr, 2000–2020). https://pubs.usgs.gov/publication/70273350
- **Larsen, J., Alzraiee, A.H., Niswonger, R.G., et al. (2025)**, "Public supply water delivery analysis and estimation
  for the conterminous United States," *WRR* 61(6) e2024WR039271, doi:10.1029/2024WR039271. Deliveries for 2,744 WSAs,
  annual 2010–2020; daily domestic and CII per-capita estimates for ~18,800 WSAs; three gradient-boosted ensembles;
  **domestic delivery per capita is lowest in the Midwest**.
  https://www.usgs.gov/publications/public-supply-water-delivery-analysis-and-estimation-conterminous-united-states
- **Buchwald, C.A., et al. (2022)**, public water service area boundaries, JAWRA, doi:10.1111/1752-1688.13210; dataset
  doi:10.5066/P9I22Z24. Use for "inside vs outside public water service" placement (3.4).
- USGS PS page (2020 CONUS): 35,823 Mgal/d; consumptive ~12% (4,241 Mgal/d); July 43,697 vs January 29,971 Mgal/d
  (July/Jan 1.46, July/annual-mean 1.22 `[A]`); 83% of population on public supply.
  https://www.usgs.gov/mission-areas/water-resources/science/public-supply-water-use?page=1
- USGS status: monthly PS use and consumptive use through 2025 under development (same page).
- **Medalie, L., et al. (2025)**, USGS Professional Paper 1894-D, "Water use across the conterminous United States,
  water years 2010–20" (National Water Availability Assessment). Michigan is among top 3 states (with PA, NY) in
  self-supplied domestic withdrawals. https://pubs.usgs.gov/publication/pp1894D (full text 403 to fetch; per-capita
  tables not read `[unverified]`).

### 1.2 Daily public-supply models (regression) — the closest template

- **Shourds, J.L., and Scott, M.H. (2025)**, *Estimating Daily Public Supply Water Use by Drinking Water Service Area in
  New Jersey*, USGS SIR 2024-5061. Daily data 2016–2020 from 15 NJ American Water systems; one regression per system;
  **daily temperature, daily precipitation, day of week, and season** were all important; two transfer equations
  (seasonal and non-seasonal systems) applied to all 589 NJ systems; seasonal systems fit better; seasonal behaviour
  more likely in systems >1,970 people, coastal, or high property value; method to disaggregate monthly to daily.
  https://pubs.usgs.gov/publication/sir20245061 (equations not read; site 403 `[unverified coefficients]`)
- **House-Peters, L.A., and Chang, H. (2011)**, "Urban water demand modeling: Review of concepts, methods, and
  organizing principles," *WRR* 47, W05401, doi:10.1029/2010WR009624. Review of econometric, time-series, spatial,
  and system-dynamics demand models.
- **Adamowski (2008)** (Canada, peak daily summer demand): best predictors were prior-day demand and max temperature on
  current and prior day; ANN beat MLR and time series (via search summary of McGill IWRM reference list
  https://www.mcgill.ca/iwrm/files/iwrm/27_reference.pdf `[unverified detail]`).
- **Bougadis et al. (2005)**: summer potential ET and sprinkling demand as regressors (same source).
- Rain effect is a threshold, not linear: residents skip watering on rainy days regardless of depth (Ottawa paper in the
  same reference set `[unverified]`).
- Day-of-week: effect exists but its sign differs across systems (weekday > weekend in some, weekend morning peaks
  higher in others); holiday effects generally small (Sydney: Australia Day and Christmas not significant; Shanghai:
  minimal) — search summaries of IWA *Water Supply* and RSC *Environ. Sci.: Water Res. Technol.* papers
  (https://pubs.rsc.org/en/content/getauthorversionpdf/D0EW00724B) `[unverified magnitudes]`.
  `[A]` For a small Michigan town, carry day-of-week as an optional multiplicative factor fit per system (default 1.0)
  rather than a fixed literature value.

### 1.3 Indoor demand: REU2016 (WRF)

DeOreo, W.B., Mayer, P., Dziegielewski, B., and Kiefer, J. (2016), *Residential End Uses of Water, Version 2*, Water
Research Foundation project 4309 (Executive Report read directly:
https://www.circleofblue.org/wp-content/uploads/2016/04/WRF_REU2016.pdf).

- 23 study sites (including **Region of Waterloo, Ontario**), 23,749 homes (billing, mostly 2010), ~1,000 accounts/site.
- **Indoor per capita fell 15%, 69.3 gpcd (REU1999) → 58.6 gpcd (REU2016)**; household size 2.77 → 2.65.
- Indoor per household 138 gphd (REU1999: 177 gphd; −22%).
- End uses per household (gphd, share): toilet 32.6 (24%), faucet 27.0 (20%), shower 26.9 (20%), clothes washer 22.0
  (16%), leak 17.8 (13%), bath 4.4 (3%), other 4.0 (3%), dishwasher 2.2 (2%). "Other" includes water softening,
  humidification, evaporative cooling.
- End uses per capita (gpcd, 2016 vs 1999): toilet 14.2 (18.5), clothes washer 9.6 (15.0), shower 11.1 (11.6),
  faucet 11.1 (10.9), leak 7.9 (9.5), other 1.6 (2.5), bath 1.5 (1.2), dishwasher 0.7 (1.0) (Figure 5 of the Executive
  Report; the bath/other/dishwasher assignment read from chart labels `[A]`).
- Leaks: 32% of homes had higher leakage, up to 600 gphd.
- Efficient-fixture potential: 138 → 110 gphd; 58.6 → 36.7 gpcd.
- Annual use across sites 44,000–175,000 gal/household/yr; mean 88,000, median 83,000.
- Outdoor (Landscape Group, 838 homes): annual use 101,000 gphy, 50% outdoor (50,500 gphy). **72% of homes applied
  < 70% of the theoretical irrigation requirement (TIR), 16% applied 70–130%, 13% applied > 130%**. Eliminating excess
  irrigation would cut outdoor use 16%.
- Site outdoor range 13,000 gphy (Waterloo, ON) to 120,400 gphy (Scottsdale, AZ) (via Wikipedia summary of REU2016,
  https://en.wikipedia.org/wiki/Residential_water_use_in_the_U.S._and_Canada `[unverified in primary]`).
  `[A]` Waterloo is the closest climate analogue to SW Michigan: 13,000 gphy outdoor vs ~50,000 gphy indoor
  (138 gphd × 365) → outdoor ≈ 20% of annual single-family use.
- California IRWUS Appendix J (State Water Board, 2021) restates REU2016: households leak 17 gal/day on average; retrofit
  homes 37 gpcd; with leaks cut, 34 gpcd. https://water.waterboards.ca.gov/conservation/regs/docs/irwus-appendix-j.pdf
- **Mayer, P.W., DeOreo, W.B., et al. (1999)**, *Residential End Uses of Water*, AWWARF: outdoor averaged 58% of
  single-family use, range 22–67%, lowest at cooler, wetter sites.
  https://www.waterrf.org/serve-file/resource/RFR90781_1999_241A.pdf (via search summary `[unverified]`)

### 1.4 Outdoor (weather-driven) demand — modeling approach

- Physical basis: outdoor demand ∝ irrigated area × max(0, Kc·ET0 − effective P) × compliance/deficit factor. REU2016's
  finding that most homes under-irrigate (72% below 70% of TIR) argues for an application ratio well below 1
  (calibrated) rather than full ET replacement.
- Humid-climate caution: temperature-based ET0 (e.g., Hargreaves) overestimates summer ET in humid climates (UF/IFAS
  AE436 summary, https://ask.ifas.ufl.edu/publication/AE436 `[unverified]`). `[A]` Prefer the SWAT+ Penman-Monteith
  or the same ET0 the linked hydrology uses, so both sides see the same weather.
- USGS consumptive-use R code (1.1) uses the same idea at monthly step: outdoor fraction of deliveries × evaporative
  demand.
- Winter-base-rate idea (Shaffer 2009, 1.6): winter (Dec–Feb) per-day use ≈ indoor + leakage base; summer excess over
  winter base ≈ outdoor. `[A]` This gives a direct per-town calibration: base = winter mean daily pumping; outdoor =
  daily pumping − base, regressed on ET0 − P, temperature, and dry-day run length.

### 1.5 Peaking factors (max-day / average-day)

- Cassopolis 2017: 431,000 / 218,000 = **1.98** (basin, measured) (Wightman 2019, above).
- Temperate climates: typical max-day/avg-day 1.5, range 1.3–2.0; warm-dry 2.5 (2.0–4.0) (table in a 2017 *Water*
  journal article, via search; https://www.scribd.com/document/496216235/water-09-00096-v2 `[unverified primary]`).
- Rhode Island utility filing: calculated max-day factors ~1.7–2.3 across recent years
  (https://ripuc.ri.gov/sites/g/files/xkgbur841/files/eventsactions/docket/1-3_-AvgMaxDayMaxHr-Response.pdf `[unverified]`).
- Monthly peaking at state scale (Shaffer 2009): July/annual ≈ 1.10 Ohio, 1.15 Indiana, 1.15 Wisconsin `[A: from the
  monthly ranges below]`; national 2020 July/annual-mean 1.22 `[A]`.
- Canadian cities: summer use can be 2–3× winter in the driest cities (Finley & Basu 2020 press coverage).
- Ten State Standards (Recommended Standards for Water Works) peaking guidance not read `[unverified]`.

### 1.6 Non-revenue water and leakage

- **EPA (2013)**, *Water Audits and Water Loss Control for Public Water Systems*, EPA 816-F-13-002 (read directly):
  "Average water loss in systems is 16 percent – up to 75 percent of that is recoverable," citing Thornton, Sturm &
  Kunkel (2008) *Water Loss Control Manual*, 2nd ed. Defines the AWWA/IWA water balance: real (physical) losses,
  apparent (commercial) losses, unbilled authorized consumption, non-revenue water.
  https://19january2021snapshot.epa.gov/sites/static/files/2015-04/documents/epa816f13002.pdf
- AWWA M36 (*Water Audits and Loss Control Programs*, 4th ed. 2016) defines real loss in gallons/service connection/day
  and the Infrastructure Leakage Index (ILI = CARL/UARL). Not read directly `[unverified details]`.
- WRF review of (mostly unvalidated) audits: real losses median 40, mean 52 gal/connection/day (search summary of PA
  PUC/DRBC documents `[unverified primary]`).
- Great Lakes: average drinking-water system loss ~16% (State of the Great Lakes, via search `[unverified]`); MSU
  Extension cites 10–20% leakage as normal (EPA 2009) (https://www.canr.msu.edu/resources/water_withdrawals_and_water_use_in_michigan_wq62 `[unverified]`).
- Illinois Lake Michigan permittees: ~21% of 195 exceeded IDNR's 8% annual loss standard (CMAP/CNT 2014,
  https://cnt.org/sites/default/files/publications/CMAP_CNT_WaterLossLakeMichigan.pdf).
- Cassopolis target "below 17%" (Wightman 2019).
- `[A]` Default for basin towns: NRW 10–20% of production, of which real loss ~half to two-thirds; carry as a
  parameter calibrated to each town's production vs billed (EGLE reporting vs utility billing where available).

### 1.7 Where leaks go (return to groundwater)

- **Lerner, D.N. (1990)**, urban recharge (IAHS): mains leakage, sewer leakage, septic tanks and garden irrigation are
  urban recharge pathways. **Yang, Y., Lerner, D.N., et al. (1999)**, *Environmental Geology*, Nottingham UK: urban
  recharge 211 mm/yr, of which mains leakage 138 mm/yr (±40%) and sewer leakage 10 mm/yr (±100%).
  https://link.springer.com/article/10.1007/s002540050414
- Australian National Water Accounts (BoM): Adelaide assumes all background mains leakage reaches groundwater
  (±30–50%); Sydney 2012–13 leakage to groundwater 44,899 ML from an 11% system loss.
  https://www.bom.gov.au/water/nwa/2012/adelaide/statement/notes_s19_3.shtml ;
  https://www.bom.gov.au/water/nwa/2013/sydney/statement/notes_s19_3.shtml
- `[A]` Model real losses as distributed recharge over the service-area footprint (MODFLOW RCH/UZF or a WEL injection
  spread over cells under mains), sourced from the same aquifer the wells pump. Apparent losses are consumption, not
  return.

### 1.8 Consumed vs returned (humid Midwest)

- **Shaffer, K.H., and Runkle, D.L. (2007)**, *Consumptive Water-Use Coefficients for the Great Lakes Basin and
  Climatically Similar Areas*, USGS SIR 2007-5197. Domestic and public supply (combined category), Great Lakes Basin:
  25th pct 10%, **median 12%**, 75th pct 15%, max 74% (n=161); climatically similar areas median 15%. Combined because
  most PS deliveries go to households. https://pubs.usgs.gov/publication/sir20075197 (table via USGS fact sheet and
  MSU WQ62 reprint).
- **Shaffer, K.H. (2009)**, *Variations in Withdrawal, Return Flow, and Consumptive Use of Water in Ohio and Indiana,
  with Selected Data from Wisconsin, 1999–2004*, USGS SIR 2009-5096. Winter-base-rate (WBR) method for public supply:
  **annual consumptive coefficient 6–8%; summer 16–20%**. Monthly PS withdrawals: Ohio 1,380 (Nov)–1,620 (Jul) Mgal/d;
  Indiana 621 (Dec)–816 (Jul); Wisconsin 515 (Dec)–694 (Jul).
  https://www.usgs.gov/publications/variations-withdrawal-return-flow-and-consumptive-use-water-ohio-and-indiana-selected
- USGS 2020 national PS consumptive ~12% (1.1).
- EGLE Michigan public supply 110.7 / 885.4 = 12.5% `[A]`.
- Circular 1200 ch. 11D: largest domestic consumptive use is probably lawn watering, since it is mostly evaporated or
  transpired. https://pubs.usgs.gov/chapter11/chapter11D.html
- `[A]` In a daily model, do not apply a fixed coefficient: consumption = outdoor demand (mostly ET) + small indoor
  loss (~2–5%); return = indoor − indoor loss + real leakage. The annual ratio should then land near 6–12% for a sewered
  town; check it against Shaffer (2009) as a validation target rather than an input.

---

## 2. Operations that feed back on the linked hydrology

### 2.1 Well fields, storage, pumping limits

- Cassopolis (basin): two identical 750 gpm wells (one VFD), shared SCADA in Well House 5 controls both wells and reads
  the elevated tank level; firm capacity is "largest unit out" (Wightman 2019). `[A]` Typical small-town control:
  lead/lag wells start/stop on tank level bands; daily pumping ≈ daily demand ± tank volume change (400,000 gal tank
  ≈ 1.8 days of average demand in Cassopolis), so at a daily step the tank can be modelled as a carry-over buffer with a
  minimum fire reserve.
- EGLE planning rule cited in the Cassopolis AMP: start planning more capacity when max-day demand > 80% of firm
  capacity.
- MODFLOW 6 feedback options (https://modflow6.readthedocs.io/en/6.6.2/_mf6io/gwf-maw.html; ModelMuse MAW help
  https://water.usgs.gov/nrp/gwsoftware/ModelMuse/Help/maw_multiaquifer_well_package.htm):
  - MAW rate scaling: pump elevation + scaling length; rate reduced when well head falls within scaling length of the
    pump; recommended over legacy head-limit; MAW_FLOW_REDUCE_CSV records each well-step whose rate was cut;
    SHUTDOWN_THETA (0.7) and SHUTDOWN_KAPPA (1e-4) apply only to head-limit mode.
  - WEL package AUTO_FLOW_REDUCE (and its CSV) gives the same behaviour for simple wells `[unverified keyword
    details in this research; from my knowledge of MF6 docs]`.
  - `[A]` Coupling design: the town model allocates daily demand among its wells (priority order or capacity share),
    MODFLOW returns achieved rates via the flow-reduce output, and the town model reallocates the shortfall to other
    wells next step (or same step with an iteration), then triggers restrictions if total capacity binds.
- Legacy concept: MNW drawdown-limited wells (USGS OFR 02-293).

### 2.2 Outdoor watering restrictions

- Michigan practice: odd/even address restrictions, typically seasonal (e.g., Lowell, Jun 5–Sep 30, 2023, to "level the
  demand" pending plant expansion, https://www.lowellmi.gov/news_detail_T6_R417.php; Macomb Twp May 15–Oct 15,
  https://macomb-mi.gov/266/Odd-Even-Water-Restriction; Novi, https://cityofnovi.org/water/lawn-watering/). Mostly
  capacity/pressure-driven, not drought-declared. No Michigan ordinance with a well-capacity numeric trigger was found.
  Nebraska example: stage triggered when demand = 60% of capacity, and when use exceeds 80% of well pumping capacity
  for >3 consecutive days (search summary of Holdrege NE code `[unverified]`).
- Effect size:
  - **Finley, S.L., and Basu, N.B. (2020)**, "Curbing the summer surge: Permanent outdoor water use restrictions in
    humid and semiarid cities," *WRR* 56(8), doi:10.1029/2019WR026466: 15 Canadian cities; permanent restrictions
    (6–42 h/week allowed) had little effect on mean summer use but reduced variability and peaks during hot dry spells.
  - AWE/drought.gov: voluntary conservation not statistically significant; mandatory measures in CA/TX cut annual
    demand 18–30% and peak-month demand 20–42%; Colorado twice-weekly schedule ~30%; Austin 1984–85 one-in-five-days
    3–5%. https://www.drought.gov/news/new-research-conservation-during-drought
  - Econometric: restrictions ~10% (or ~3%) aggregate reduction (NBER w20362 / w20466 summaries `[unverified]`).
  - `[A]` Model restriction as a cap on the outdoor term (multiply outdoor by 0.6–0.9 on restricted days, or limit to
    allowed days), triggered by a utility rule (capacity or tank-level), not as a cut to indoor use.

### 2.3 Michigan Water Withdrawal Assessment context

- Large Quantity Withdrawal: ≥100,000 gpd averaged over 30 days; registration/reporting by Apr 1; agriculture to MDARD,
  others to EGLE (EGLE 2024 Water Management Program Report to the Compact Regional Body,
  https://glslregionalbody.org/media/imuncl5l/mi-2024-water-management-program-report.pdf; MCL 324.32701 et seq.).
- WWAT screens new/increased withdrawals against an Adverse Resource Impact (ARI) defined as the allowed reduction of
  index flow (summer median low flow) by stream temperature-size class; index flows from regressions on 147 gages with
  ≥10 yr of record. **Hamilton, D.A., and Seelbach, P.W. (2011)**, *Michigan's Water Withdrawal Assessment Process and
  Internet Screening Tool*, MDNR Fisheries Special Report 55,
  https://www2.dnr.state.mi.us/publications/pdfs/ifr/ifrlibra/special/reports/SR55.pdf. Groundwater component (Hunt
  streamflow-depletion solution): **Reeves, H.W., et al. (2009)**, USGS SIR 2009-5003,
  https://pubs.usgs.gov/publication/sir20095003. Zones A–D (D = ARI) not read in the primary text `[unverified]`.
- Compact: regional notice when a consumptive use exceeds 5 MGD (EGLE 2024 report).
- `[A]` Cassopolis averages 218,000 gpd, so it is an LQW, and most basin villages of a few hundred accounts or more
  will be too; the smallest systems may fall below 100,000 gpd and be unreported. The EGLE annual reports give annual
  (sometimes monthly) volumes for calibration.

### 2.4 Sewers: inflow and infiltration (I/I)

- Definitions/regulatory thresholds (40 CFR 35.2120; EPA I/I guidance): infiltration non-excessive if treatment-plant
  flow < **120 gpcd** (7–14 day average during seasonal high groundwater); inflow non-excessive if wet-weather flow
  < **275 gpcd**. States use 100–150 gpcd (EPA Region 1 quick guide).
  https://www.ecfr.gov/current/title-40/chapter-I/subchapter-B/part-35/subpart-I/section-35.2120 ;
  https://webarchive.library.unt.edu/web/20170106234258/https:/www3.epa.gov/region1/sso/pdfs/QuickGuide4EstimatingInfiltrationInflow.pdf
- Design allowances: 200 (MN), 250–500 (RI), 300 (NH) gal/day/inch-diameter-mile; investigate > 4,000 gpd/idm (MA);
  SE Wisconsin regional infiltration average 84 gpcd (SEWRPC) (same search set `[unverified primary for each]`).
- Magnitudes, recent synthesis: **Pangle, L.A., Diem, J.E., Milligan, R., Adams, E., and Murray, A. (2022)**,
  "Contextualizing inflow and infiltration within the streamflow regime of urban watersheds," *WRR* 58,
  e2021WR030406, doi:10.1029/2021WR030406 (read directly): I&I commonly 20–40% of sanitary pipe flow, 25–55% in wet
  season; I&I diverted 24–36% of fresh water that would otherwise be streamflow; removing it could raise urban low flows
  6–36%. Literature in the paper: I&I ~45% of dry-weather flow (Prague, Bares 2009); 30–>50% (Switzerland, Kracht &
  Gujer 2005, Kracht et al. 2007); ≥50% of DWF in 108 of 194 Flemish catchments (Dirckx 2009); up to 85% (Dresden,
  Karpf & Krebs 2011); 1–14% of precipitation routed to sewers (Sydney, Deen 1992); ~5% typical (Mein & Apostolidis
  1992). Infiltration persists after rain because the water table recedes slowly.
- Great Lakes example: Waukesha WI returned 105% (2023) and 105.4% (2025) of diverted Lake Michigan water, the excess
  attributed to I/I (WDNR annual diversion reports,
  https://dnr.wisconsin.gov/sites/default/files/topic/WaterUse/Waukesha/2025DNRReportWaukeshaDiversion.pdf).
- Methods:
  - **EPA SSOAP Toolbox / RTK** (EPA/600/R-07/111, 2007; EPA/600/R-08/010, 2008; EPA/600/R-12/690, 2012): RDII as sum
    of three triangular unit hydrographs (R = fraction of rain volume, T = time to peak, K = recession/T); high R1 =
    inflow-dominated, more in R2/R3 = infiltration-dominated; DWF hydrographs (weekday/weekend) plus groundwater
    infiltration (GWI) baseline subtracted first; GWI often needs seasonal adjustment. SSOAP is no longer maintained.
    https://epa.gov/water-research/sanitary-sewer-overflow-analysis-and-planning-ssoap-toolbox. EPA 2008 found no
    single best RDII method.
  - Water-table-driven GWI: infiltration occurs when the unconfined water table rises to/above pipe depth; Darcy/orifice
    defect models (Fung et al. 2020, *Water* 12(7):1934, https://mdpi.com/2073-4441/12/7/1934) find GW head and soil K
    most sensitive; GWIP screening compares water-table elevation with sewer elevation (Dirckx et al. 2016); Karpf &
    Krebs (2013) *Urban Water Journal* 10(4):221–229, "Modelling of groundwater infiltration into sewer systems."
  - SWMM–MODFLOW 6 coupling (HydroShare project): daily exchange through the MODFLOW API; head-based leakage into
    sanitary pipes applied through WEL; Long Island tight coupling calibrated infiltration/exfiltration coefficients
    per node (https://www.hydroshare.org/resource/967c100072ac412589ccfd26e57b7975/;
    https://proceedings.uibk.ac.at/InnOP/article/view/48).
  - `[A]` For MODFLOW 6 directly: represent sewer trunks as DRN cells at pipe invert with conductance calibrated to
    dry-weather GWI (DRN removes water only when head > invert, exactly the infiltration condition); route DRN outflow
    to the WWTP user as influent. RDII from rain: RTK on SWAT+ precipitation (or on SWAT+ percolation for the slow
    component). Exfiltration (pipe above water table) is usually small (Nottingham sewer leakage 10 mm/yr vs mains
    138 mm/yr).

### 2.5 WWTP effluent vs influent

- `[A]` Daily effluent ≈ influent (sanitary base + GWI + RDII) − in-plant losses (evaporation in lagoons; sludge
  water) ± storage (lagoon systems hold and discharge seasonally; many small Michigan villages use controlled-discharge
  lagoons with spring/fall discharge windows `[unverified for basin plants]`). DMR monthly flows (EPA ECHO) calibrate the
  sum. Influent > water sold is normal where GWI is large (Waukesha 105%).

---

## 3. Domestic self-supply (private wells) and septic return

### 3.1 Per-capita rates

- **Michigan 2015: 72 gpcd** (uniform statewide coefficient; see section 0). National 2015 self-supplied: 3.26 Bgal/d,
  42.5 million people, 77 gpcd (USGS OFR 2017-1131 / Circular 1441, Dieter et al. 2018, table 6 via search;
  https://pubs.usgs.gov/publication/cir1441). Coefficients are typically "extrapolated from reported data or carried
  over from previous estimates" (Luukkonen et al. 2021, via search `[unverified]`).
- USGS domestic self-supplied 2020 (CONUS): ~4,740 Mgal/d; **indoor ~4,073, outdoor ~667 Mgal/d (outdoor 14% `[A]`)**;
  ~17% of households self-supplied; Northeast region 20.2% (959 Mgal/d); method: ML model of self-supplied household
  counts/locations, then regional water-use factors from domestic public-supply rates plus outdoor factors from earlier
  USGS studies. **Larsen et al. (2025)** and data release **Ely, Niswonger, Dieter, Ransom, McCarthy & Larsen (2025)**,
  "Domestic self-supplied household locations, counts, and withdrawal estimates in the conterminous United States: model
  and dataset for decadal year 2020," doi:10.5066/P13BILQT (rasters of monthly indoor and outdoor use).
  https://www.usgs.gov/mission-areas/water-resources/science/domestic-self-supplied-water-use ;
  https://www.usgs.gov/data/domestic-self-supplied-household-locations-counts-and-withdrawal-estimates-conterminous-united
  `[A]` This raster is the best available placement + monthly indoor/outdoor split for basin homes; Michigan values not
  extracted (site blocked).
- Rhode Island domestic self-supply 2014–21 (USGS SIR 2024-5109) is a recent state method example
  (https://pubs.usgs.gov/publication/sir20245109) `[not read]`.
- Indoor for rural homes `[A]`: REU2016 58.6 gpcd indoor (incl. 7.9 gpcd leaks) is consistent with 72 gpcd total if
  outdoor ≈ 13 gpcd annual mean (≈18%), close to USGS's 14% national outdoor share and Waterloo's ~20%.

### 3.2 Septic return to groundwater

- Great Lakes domestic + PS consumptive median 12% (IQR 10–15%) (Shaffer & Runkle 2007). Michigan private household
  consumptive 10% (EGLE table, 18.7/187 `[A]`). USGS 1995 national: ~26% of household water consumptively used (USGS
  FAQ archive, https://webarchive.library.unt.edu/eot2008/20090507172354/http:/www.usgs.gov/faq/list_faq_by_category/get_answer.asp?id=67).
- Mechanism: septic effluent leaves the tank to the drainfield, percolates and recharges groundwater (EPA septic
  pages); drainfield ET is small where fields are below the root zone `[A]`.
- `[A]` Daily model: septic return = indoor use × (1 − ~0.02–0.05 indoor loss), applied as recharge at the home's
  location (same cell or nearby as the well, often shallower layer). Outdoor watering: mostly ET, a small fraction to
  recharge on over-watered days. Annual consumptive fraction should land near 10–15%.
- Michigan context: >1.3 million septic systems, serving roughly a third to half of residents; EGLE estimates ≥20% failing;
  Michigan is the only state without a statewide septic code (EGLE SepticSmart releases 2025–2026,
  https://www.michigan.gov/egle/newsroom/mi-environment/2025/09/15/septicsmart-week; MSU 2026,
  https://msutoday.msu.edu/news/2026/06/septic-code). Septic density drives baseflow human-fecal markers in 64 Lower
  Peninsula rivers; watersheds with >1,621 septic systems had significantly higher *B. thetaiotaomicron*
  (**Verhougstraete, M.P., et al. 2015, PNAS**, https://pmc.ncbi.nlm.nih.gov/articles/PMC4547304).

### 3.3 Septic nitrogen and chloride

- Nitrogen:
  - Chesapeake Bay expert panel (Tetra Tech 2012): conventional system discharges **5 kg TN/person/yr** (60 mg/L × 60
    gpcd); 20% drainfield attenuation → **4 kg TN/person/yr to groundwater** (UF/IFAS SS550 summary,
    https://edis.ifas.ufl.edu/publication/SS550).
  - Wisconsin field study: 5.6 kg/person/yr single-family, 4.5 multi-family (UW digital collection,
    https://search.library.wisc.edu/digital/AXBOT2FBZ4ABBL8D/text/AZBF4QEVHG67DD8K).
  - US EPA (1992): 11.2 g TN/person/day (≈4.1 kg/yr `[A]`) (UF/IFAS).
  - USGS Wisconsin groundwater-nitrate DST input: **4.13 kg/person/yr leached nitrate** × septic-population fraction
    (county scale pre-1990, block group 1990–2010) (USGS data release, via search,
    https://data.usgs.gov/datacatalog/data/USGS:6734c572d34e6fbce7b5c09a `[unverified page read]`).
  - USGS "Estimated nitrogen from septic for the conterminous United States, 2010 (SepN_CONUS_bg_2010)": 1990 census
    septic ratio applied to 2010 block-group population; N rate from Chesapeake Bay Program Phase 5.3 model docs.
    https://www.usgs.gov/data/estimated-nitrogen-septic-conterminous-united-states-2010-sepnconusbg2010
- Chloride (water softeners):
  - Minnesota: average softening household uses ~25 lb salt/month (~300 lb/yr ≈ 136 kg NaCl ≈ 83 kg Cl/yr `[A]`)
    (MN DNR *Conservation Volunteer* Jan–Feb 2020, https://dnr.state.mn.us/mcvmagazine/issues/2020/jan-feb/chloride.html).
  - Household + commercial softening ≈ 65% of Minnesota WWTP chloride discharge (Overbo & Heger, U of M, via MPCA
    sources `[unverified primary]`).
  - Sewered-house study: 0.255 kg Cl/day/house before softener upgrades (≈93 kg/yr `[A]`) (WaterWorld case study,
    https://www.waterworld.com/residential-commercial/article/14307324 `[location unclear]`).
  - Softeners regenerate 1–3×/week, 40–150 gal brine/week (RI DEM, https://web.uri.edu/wp-content/uploads/sites/9/DEM.WaterSoftener.pdf).
  - Chloride passes the drainfield untreated to groundwater (U of M WRC, https://wrc.umn.edu/residentialsoftening).
    EGLE: residential septic systems are not designed for softener backwash
    (https://www.michigan.gov/egle/faq/drinking-water/septic-systems).
  - `[A]` Not all rural homes soften; SW Michigan glacial-drift groundwater is hard, so a softener-use fraction (perhaps
    50–80%, no source found) × ~80–90 kg Cl/household/yr is a placeholder pending a Michigan source.

### 3.4 Placing homes

- USGS 2020 self-supplied household ML raster (Ely et al. 2025) — preferred.
- Public water service area polygons (Buchwald et al. 2022, doi:10.5066/P9I22Z24) to mask out served population; census
  block (or block group) population outside polygons = self-supplied (the standard USGS approach: population not served
  × per-capita coefficient, https://www.usgs.gov/mission-areas/water-resources/science/domestic-self-supplied-water-use).
- USGS residential septic density by HUC12, NHDPlusV2 catchment and 2020 block group (2025): thresholds from 1990
  census sewage-disposal answers and 1990s land use, applied to 2020 census and NLCD 2019; parcel locations withheld.
  https://www.usgs.gov/data/estimated-densities-residential-septic-tanks-across-conterminous-united-states-huc12-nhdv2
- `[A]` In the Dowagiac basin, "self-supplied water" and "on septic" are nearly the same set outside village sewer
  areas, but not identical: some villages have public water without sewer (or the reverse). The build should mask water
  and sewer service separately (sewer service from the WWTP DMR service-area or county GIS).

---

## 4. Suggested daily model structure (synthesis) `[A]`

Town (public supply) user, per system, per day:
1. Population served (Census + SDWIS) × indoor gpcd (REU2016-type 50–60; calibrated so winter pumping matches) =
   residential indoor; plus CII base from Larsen et al. (2025) delivery shares or winter pumping residual.
2. Outdoor = irrigated area × application ratio (≤1, REU2016 shows most under-irrigate) × max(0, Kc·ET0 − Pe), with a
   rain-day skip rule and optional day-of-week factor; capped by restrictions when triggered.
3. Real losses = NRW fraction (10–20%) × production, split real/apparent; real → recharge over service footprint.
4. Production = demand + losses; allocated to wells (priority/capacity), passed to MODFLOW (MAW/WEL with flow reduce);
   shortfall → tank drawdown → restriction trigger → reallocation.
5. Sewer: indoor return × (1 − small loss) + GWI (MODFLOW DRN at pipe invert) + RDII (RTK on rainfall) → WWTP →
   effluent to the receiving SWAT+ channel (or lagoon storage with discharge windows).
6. Validation targets: annual consumptive 6–12% (Shaffer 2009; Shaffer & Runkle 2007), max-day/avg-day ~1.5–2.0
   (Cassopolis 1.98), EGLE annual reported volumes, DMR effluent.

Home (self-supplied) user, per cell or block group per day:
1. Population (USGS 2020 raster or census outside service polygons) × indoor ~58 gpcd (REU2016) + outdoor from the same
   ET-driven term with a smaller irrigated area; annual mean held to Michigan's 72 gpcd.
2. Withdrawal from the domestic-well aquifer layer; septic return (indoor × ~0.97) as recharge at the same location;
   outdoor mostly ET.
3. Loads: TN 4–5 kg/person/yr (4 to groundwater after drainfield), Cl from softeners as a placeholder.

---

## 5. Gaps and unverified items

- Michigan 2015 USGS self-supplied coefficient (72 gpcd) and county values computed from the Water Ledger-shipped USGS
  revised 2015 file, not read from Circular 1441's table (pubs.usgs.gov returned 403).
- EGLE statewide category table (885.4/110.7; 187/18.7 Mgal/d) seen only in a search snippet; page 403.
- Shourds & Scott (2025) NJ daily regression coefficients, Medalie et al. (2025) per-capita tables, and the USGS PS
  consumptive-use R code's outdoor fraction were not readable here.
- No Michigan-specific day-of-week, holiday, or max-day/avg-day survey found beyond Cassopolis; other basin towns need
  their AMPs/reliability studies or EGLE monthly reports.
- No Michigan per-household softener chloride figure; Minnesota values used.
- WWAT zone definitions (A–D) and percent thresholds not read from the primary report.
- Typical RTK R values: only Deen (1–14% of rain) and Mein & Apostolidis (~5%) via Pangle et al. (2022).
- MF6 WEL AUTO_FLOW_REDUCE stated from memory of MF6 docs, not re-read in this research.
- Basin WWTP type (lagoon vs mechanical) and sewer service areas not researched.
