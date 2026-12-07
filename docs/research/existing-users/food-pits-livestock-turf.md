# Daily water-user models for the Dowagiac basin: food processors, aggregate pits, livestock, golf turf

Research notes for BMI user components (daily step, coupled to SWAT+ and MODFLOW 6). Public sources only.
Every number carries its source. My own inferences, conversions and design suggestions are marked **[A]**.
Items I could not verify are marked **[UNVERIFIED]**.

Research date: 2026-12-05. The PDFs read were not kept.

---

## 0. Cross-cutting: USGS consumptive-use coefficients (Great Lakes Basin)

Source: Shaffer, K.H., and Runkle, D.L., 2007, *Consumptive Water-Use Coefficients for the Great Lakes Basin and
Climatically Similar Areas*: USGS SIR 2007-5197. https://pubs.usgs.gov/sir/2007/5197/ (read the full low-res PDF).

Table 9 (Great Lakes Basin medians, percent of withdrawal consumed; 25th-75th percentile in brackets):

| Category | GLB median | GLB 25th-75th | GLB + climatically similar median |
|---|---|---|---|
| Industrial | 10 | 7-14 | 10 |
| Irrigation | 90 | 90-96 | 91 |
| Livestock | 83 | 80-90 | 90 |
| Mining | 10 | 7-25 | 13 |
| Commercial | 10 | 8-15 | 10 |

Food and beverage detail (same report):
- Food and kindred products (SIC 20), compiled across 22 references: min 5, median 12, max 45 percent (Table 26).
- Environment Canada (2004): food 11 percent, beverages 23 percent; U.S. Census (1986): food 13, beverages 23.
- 1983 Census of Manufactures (appendix table 2-5, from U.S. Bureau of the Census 1986): all food SIC 20 = 15 percent;
  SIC 203 preserved fruits and vegetables = 11; SIC 2033 canned fruits and vegetables = 14; SIC 2037 frozen fruits and
  vegetables = 3; SIC 2032 canned specialties = 23; SIC 208 beverages = 23; SIC 2086 bottled and canned soft drinks = 45.
- Bottled water: omitted from both Census and Environment Canada tables; the report cites Glennon (via Fahrenthold
  2006) that bottled water is 100 percent consumptive, and the Canadian Bottled Water Association that more than
  97 percent of bottling-industry water is intended for human consumption.

Mining detail (same report, annotated bibliography):
- Kaufman and Nadler (1966): sand and gravel 5 percent consumed (217,601 withdrawn vs 11,365 consumed, Mgal/yr basis);
  crushed stone 7 percent.
- Quan (1988, table C-7): construction sand and gravel 33 percent (100,500 withdrawn vs 32,780 consumed, thousand m3),
  industrial sand and gravel 68 percent; crushed stone 30 percent.
- van der Leeden (1975), Belgium: quarries 5 percent.
- The report notes some mining references show discharge greater than withdrawal because of dewatering, so no
  coefficient can be computed for those sites.

**[A]** For the ledger, these coefficients are fallbacks only. Each BMI should compute consumption from its own
mass balance (product water exported, evaporation, ET on spray fields, moisture in product) and the USGS ranges are a
plausibility check.

---

## 1. Food processing plants

### 1.1 Effluent guidelines: 40 CFR Part 407 and the EPA development documents

Regulation structure (eCFR, 40 CFR 407: https://www.ecfr.gov/current/title-40/chapter-I/subchapter-N/part-407):
Subpart A apple juice, B apple products, C citrus, D frozen potato, E dehydrated potato (final rule 39 FR 10862,
21 March 1974); F canned and preserved fruits, G vegetables, H miscellaneous specialties (41 FR 16272, 16 April 1976).
Limits are mass per mass (kg BOD5 and TSS per kkg raw material), not flows. A "large" plant processes more than
9,080 kkg (10,000 tons) per year of raw material.

**[A]** Part 407 applies to direct dischargers. A plant that land-applies its wastewater (common in Michigan) is
governed by the state groundwater discharge permit, not by Part 407 flow figures, but the development documents remain
the best public source of water use per ton.

**Apple, citrus, potato segment.** EPA, March 1974, *Development Document for Effluent Limitations Guidelines ...
Apple, Citrus and Potato Processing Segment*, EPA 440/1-74/027a.
https://www.epa.gov/system/files/documents/2025-04/canned-preserved-fruit-veg-category_apple-citrus-potato-segment_dd_1974.pdf
(Table 5 and Section V, read in full text):

| Product | Flow, gal/short ton raw (L/kkg) average (range) | BOD lb/ton |
|---|---|---|
| Apple juice | 690 (450-850) [2,880 (1,880-3,540) L/kkg] | 4.1 |
| Apple products except juice | 1,290 (330-3,550) [5,360 L/kkg] | 12.8 |
| All apple plants (12 plants) | 875 average (285-3,550) [3,660 L/kkg] | 10.0 |
| Citrus, all products | 2,425 (170-5,980) | 6.4 |
| Frozen potato products | 2,710 (975-3,725) | 45.8 |
| Dehydrated potato products | 2,100 (1,565-2,880) | 22.1 |

Seasonality (same document): the apple processing season "begins with the harvest of apples" but controlled-atmosphere
storage lets most large processors run "over a seven to eight month period"; at the fall peak many plants run two or
three shifts, five days a week, then drop to one processing shift plus a clean-up shift. Typical large plants:
450 kkg/day (500 ton/day) apple juice; 900 kkg/day (1,000 ton/day) other apple products.

**Fruits, vegetables and specialties segment.** EPA, October 1975, *Development Document for Interim Final and Proposed
Effluent Limitations ... Canned and Preserved Fruits and Vegetables, Fruits, Vegetables and Specialties Segment*,
EPA 440/1-75/046.
https://www.epa.gov/system/files/documents/2025-03/canned-preserved-fruit-veg-category_fruits-veg-specialties-segment_dd_1975_0.pdf
(OCR text; values cross-checked between Table 18 summary and the individual commodity tables).

Table 7, segment averages: fruits 2,586 gal/ton (10.86 m3/kkg), vegetables 5,454 gal/ton (22.91 m3/kkg),
specialties 3,612 gal/ton (15.17 m3/kkg).

Commodity raw waste loads ("1977" = current-practice log mean; arithmetic mean in brackets):

| Commodity | Plants | Flow gal/ton log mean [arith.] | m3/kkg | BOD5 lb/ton (log mean) |
|---|---|---|---|---|
| Grape juice, pressing | 4 | 373.9 [440.8] | 1.56 [1.84] | 3.81 |
| Grape juice, canning | 2 | 1,732 [2,059] | 7.22 [8.59] | 21.4 |
| Sour (tart) cherries | 3 | 2,883 [3,165] | 12.0 [13.2] | 34.3 |
| Sweet cherries | 3 | 1,863 [2,484] | 7.77 [10.36] | 19.3 |
| Brined cherries | - | 4,783 | - | 43.5 |
| White potatoes | - | 1,992 | - | 54.6 |

Grape juice process notes (same document, p. 55): grapes are flumed, heated to activate enzymes, pressed, chilled to
28-30 F and stored; the principal waste load in pressing is clean-up; in packing, "can and bottle cooling water
(non-product contact) contributes a significant volume to the waste stream"; flume water is typically recirculated and
can-cooling water passed through a cooling tower and reused. **[A]** This is why pressing (about 400 gal/ton) and
canning/bottling (about 1,700-2,000 gal/ton) differ by a factor of four to five: the bottling line, not the press,
dominates water use.

Land treatment (same document, Section VII, pp. 274-277):
- Land treatment is "particularly well suited for this industry because of the seasonality of high organic strength"
  wastewater; spray irrigation is the most widely used method.
- Applied food-processing wastewaters: BOD5 200-4,000 mg/L, COD 300-10,000, SS 200-3,000, total N 10-400 mg/L,
  pH 4.0-12.0 (Table 83).
- Organic loading rules of thumb: 200 lb BOD/acre/day (224 kg/ha/d) suggested as safe for pulp and paper wastes, higher
  for sugary food wastes; more than 600 lb/acre/day short-term seasonal for infiltration-percolation; 40-100 lb/acre/day
  for overland flow.
- Rotation example: irrigate 8 hours then rest 40 hours. Minimum 5 ft of soil above groundwater preferred.
- At one tile-drained system, drain-tile volume "equalled approximately half of the applied volume", the remainder
  "presumably being lost to evapo-transpiration".
- Winter problems: nozzles and piping freeze.

### 1.2 Michigan rules for land application of process wastewater (Part 31 / Part 22)

EGLE Groundwater Discharge Program regulates discharges to groundwater under Part 31 of NREPA and the Part 22
Groundwater Quality Rules (R 323.2201 et seq.).
https://www.michigan.gov/egle/about/organization/water-resources/groundwater-discharge/program-overview

**Guidesheet II** (EGLE Groundwater Permits Unit, *Guidance for the Development of a Discharge Management Plan
(Management of Wastewater Land Application)*, Rev. 9/2022).
https://www.michigan.gov/documents/deq/wrd-groundwater-p22-discharge_564951_7.pdf (read in full text):
- Land treatment to meet R 323.2222 standards must use slow rate or overland flow (R 323.2234-2235); rapid infiltration
  only for wastewater already meeting R 323.2222 (R 323.2236).
- Winter: "Year-round discharges in Michigan are generally not acceptable where there is reliance on biological
  treatment of wastewater within the soil matrix." Winter discharge is allowed only when treatment is physical-chemical
  only, R 323.2222 is met, conductivity prevents ponding, and an unsaturated zone is maintained.
- Hydraulic loading (R 323.2233): application rate not to exceed 7 percent of the permeability of the most restrictive
  layer in the solum (lab Ksat on undisturbed cores), or 12 percent with the basin infiltration method, or 3 percent
  with cylinder infiltration or air-entry permeameter. Sample language: rate = (in/hr x 24 hr x 0.07). Solum = surface
  to 60 inches (R 323.2203(d)). Use the minimum of a published range.
- Discharge plus the 10-year, 24-hour storm must not overflow the discharge area.
- Only routinely wetted acreage counts.
- Permits set "___ inches per day and ___ inches per week" limits, and a sub-field rotation (one sub-site per day,
  rested for a set number of days).
- Seasonal systems: sample O&M text "Discharge is seasonal, by November 1, begin preparation for winter shut down";
  overland flow sample: "Land application ... is seasonal and covers the period ___ to ___. During the remainder of
  the year effluent is stored. The storage lagoon was designed to hold ___ days of effluent during cold weather."
- BOD: Part 22 sets no BOD limit, but EGLE "recommends limiting the concentration of BOD in effluents to 30 mg/l prior
  to discharge to land" because high-BOD wastewater creates reducing conditions that mobilize Fe, Mn, As and Pb.
- Nitrogen: permits set lb TIN/acre/year, computed as mg/L x Mgal x 8.34 / acres.
- Phosphorus: Bray P1 150 mg/kg (300 lb P/acre) may trigger site P-adsorption testing (100 mg/kg for granular soils).
- Soil pH in the plow layer 6.0-7.5. Crop harvest and removal is part of treatment.

**EGLE, January 2022, *High-Strength Wastewater in Michigan* (infographic)**:
https://www.michigan.gov/egle/-/media/Project/Websites/egle/Documents/Programs/WRD/Groundwater-Discharge/High-Strength-Wastewater.pdf
Describes spray irrigation of food wastewater (sugar, food particles, fats, sanitizers) to crop fields; overloading
leads to anaerobic soil, leaching of naturally occurring arsenic, iron and manganese, and nitrate; groundwater then
vents to streams.

**A Michigan fruit-processor example: Burnette Foods, Elk Rapids (Antrim County).**
*Grand Traverse Band of Ottawa and Chippewa Indians et al. v. Burnette Foods, Inc.*, No. 1:23-cv-589 (W.D. Mich.),
Opinion and Order, ECF No. 133, filed 12 Nov 2025.
https://turtletalk.blog/wp-content/uploads/2025/11/ecf-no.-133-opinion-order.pdf
- Groundwater Discharge Permit GW1810211, issued 1 June 2017 (expired 1 June 2020, administratively continued).
- Maximum 425,000 gal/day and 15,000,000 gal/year of process wastewater by spray irrigation.
- Spray fields total up to 48.7 acres in four fields (8, 3 x 10, 6.7 and 4 acres).
- "Cherry processing in July and August generates relatively more wastewater than other operations."
- Daily field monitoring to prevent pooling, ponding and runoff; monthly DMRs with application flow and rate.
- DMRs Jan 2018 to Jul 2024 show more than 100 violations of daily and weekly application-depth limits, and the annual
  15 Mgal limit was exceeded in 2019, 2020, 2021 and 2022. EGLE called it "high strength wastewater".
- **[A]** 15 Mgal over 48.7 acres is about 11.3 inches/year; the daily maximum on one 10-acre field would be about
  1.6 inches. A useful template for the spray-field state in a BMI: daily and weekly depth caps per field, an annual
  volume cap, and a season.

### 1.3 Seasonality of Michigan campaigns

- Tart cherries: processing peaks in July and August (Burnette opinion above). **[UNVERIFIED]** I did not find an MSU
  page with harvest start and end dates; early July to early August is my expectation [A].
- Concord grapes, southwest Michigan: MSU Extension grape scouting reports put Concord harvest start at the end of
  September to early October (2020: begun by 30 Sept; 2021: expected the week after 22 Sept; 2025: National Grape
  Cooperative estimate about 28 Sept, later "slated to begin Oct. 9"; southwest Michigan vineyards "nearly a month into
  harvest" by late Sept 2025 for earlier varieties).
  https://www.canr.msu.edu/news/michigan-grape-scouting-report-sept-30-2020 ;
  https://www.canr.msu.edu/news/michigan-grape-scouting-report-september-24-2025 ;
  https://www.canr.msu.edu/news/michigan-grape-scouting-report-october-1-2025
  End date not found **[UNVERIFIED]**; late October is my expectation [A].
- Apples: the 1974 EPA document says CA storage stretches apple processing to 7-8 months after harvest (above).
  **[UNVERIFIED]** Michigan apple harvest window (Aug-Nov) not checked against a Michigan source.

### 1.4 Welch's, Lawton (Van Buren County)

- Welch's says Lawton is its second-largest plant; employees "process grapes during harvest season" and the plant makes
  about 2.5 million cases a year of Sparkling Juice Cocktails. https://welchs.com/careers/where-we-work
- Plant established 1919 (Welch's company history, via search results).
- $26.2 million expansion announced January 2022, up to 57 jobs.
  https://secondwavemedia.com/26-million-welch-foods-expansion-creating-up-to-57-jobs-in-southwest-michigan-s-van-bu-012022/
- EGLE air inspection records (SRN N1461, 400 Walker Street) describe it as "a beverage bottling facility".
  https://www.deq.state.mi.us/aps/downloads/SRN/N1461/N1461_SAR_20220712.pdf
- MSU: long-term Michigan juice-grape yield about 5.5 tons/acre (via search snippet, MSU Ag Innovation Day 2018).
- **Not found**: Lawton's water source (own wells vs Village of Lawton), withdrawal volume, wastewater route (village
  POTW vs land application), or grape tonnage. These must come from EGLE water-use reporting (Part 327) and the
  NPDES/groundwater permit record. **[A]** Also check whether Lawton is inside the Dowagiac River watershed at all; it
  sits near the Paw Paw / Dowagiac divide and may be outside the basin.
- **[A]** Two water streams to model separately: (1) harvest-season pressing (about 400 gal/ton raw grapes, EPA 1975),
  where most "product water" is grape juice rather than withdrawn water; (2) year-round bottling of juice drinks from
  stored juice or concentrate (about 1,700-2,000 gal/ton equivalent for grape-juice canning in 1975, today likely lower),
  where reconstitution water is withdrawn and leaves the basin in the product.

### 1.5 Cooling, boilers and cleaning in food plants

- EPA *Lean & Water Toolkit*, ch. 2: cleaning process equipment can be 50-70 percent of total water use in many food,
  beverage and pharmaceutical plants. https://19january2021snapshot.epa.gov/sustainability/lean-water-toolkit-chapter-2_.html
- A food-science review (Oxford Academic, Food Science & Technology 34(4)) reports 66 percent of non-product water used in
  clean-in-place and heat exchangers including cooling towers (search snippet only) **[UNVERIFIED]**.
  https://academic.oup.com/fst/article/34/4/58/7818771
- DOE PWPEx sample audit: about 37 percent of source water to process and 45 percent to a cooling tower (one
  illustrative plant). https://www.energy.gov/sites/prod/files/2020/04/f73/Results_PWPEx%20v1.0%20Tool%2012-12-2019%20%28With%20Sample%20Data%29.pdf
- **[A]** For a BMI: split withdrawal into process/cleaning (mostly returned as wastewater), cooling-tower makeup
  (evaporation consumed, blowdown returned) and product incorporation (exported). Cooling-tower evaporation scales with
  heat load and wet-bulb temperature, which gives a weather term; the common engineering rule (about 1 percent of
  circulation evaporated per 10 F of range) is not sourced here **[UNVERIFIED]**.

### 1.6 Bottled water and beverage plants (the "extractor" type)

- Nestlé Waters North America, White Pine Springs well near Evart (Osceola Township): EGLE approved on 2 April 2018 an
  increase from 250 to 400 gpm (576,000 gal/day), fee $200/yr; applied July 2016.
  https://cbsaustin.com/news/nation-world/michigan-deq-allows-nestl-to-pump-400-gallons-waterminute-despite-opposition-to-permit ;
  https://www.michigan.gov/egle/about/featured/nestle-waters-north-america
- On 28-29 Sept 2021 the company reduced the registered capacity to 288 gpm, below the Section 17 permit trigger, and the
  Section 17 permit was cancelled (EGLE featured page, via search snippet).
- Michigan Safe Drinking Water Act Section 17 (MCL 325.1017): new or increased withdrawal of more than 200,000 gal/day for
  bottled water needs a Section 17 permit on top of Part 327 registration.
  https://www.michigan.gov/documents/deq/What_is_a_Section_17_Permit_557541_7.pdf
- Water use ratios: IBWA benchmarking (2024 executive summary, 2022 data) spring-water plants 1.25 L water per L product,
  other-water plants 1.46 L/L. https://bottledwater.org/wp-content/uploads/2024/08/IBWA-Benchmarking-Executive-Summary_May-2024.pdf
  BIER 2012: bottled water about 1.47 L/L, the lowest of beverage categories tracked.
  https://bottledwater.org/wp-content/uploads/2021/02/2012WaterUseEfficiencyBenchmarking.pdf
- **[A]** Extractor BMI: withdrawal W = product P x ratio r (1.25-1.5); consumption = P (exported, about 67-80 percent of
  W) + any evaporative losses; return = W - P - losses (rinse, backwash, to sewer). Shaffer and Runkle's 97-100 percent
  applies to the product water only.

---

## 2. Sand and gravel pits in glacial terrain

### 2.1 Process water use per ton

**EPA 1975, *Development Document ... Mineral Mining and Processing Point Source Category*, vol. 1** (construction sand
and gravel, SIC 1442). https://www.epa.gov/sites/default/files/2015-10/documents/mineral-mining_dd-vol_1_1975.pdf
- Three extraction types: dry pit (above water table), wet pit (dragline or dredge, above and below water table),
  dredging of public waterways.
- **Dry process**: "No water is used in the dry processing of sand and gravel." Dust suppression 3.8-6.6 gal/ton
  product, absorbed on product and evaporated; non-contact cooling 1.2 gal/ton at one plant; pit pumpout at one site
  150 gal/ton.
- **Wet process**: process water 180 to 2,250 gal/ton product across eight facilities (600, 2,250, 820, 340, 350, 180,
  1,800, 480 gal/ton); the two highest are hydraulic suction dredges. Pit pumpout at one facility averaged 500 gpm,
  about 50 gal/ton product (0-1,200 gal/ton depending on rainfall).
- Treatment: dewatering screws, cyclones, settling ponds (2-35 acres listed); worked-out pits used as settling basins.
  "Half the facilities visited are presently recirculating their process water resulting in no discharge." Dredge
  operations return settling-basin decant "to the wet pit to maintain a constant water level for the dredge".
- Raw waste (fines) 50-480 kg per 1,000 kg raw material at listed plants; deposits 5-30 percent clay.

**USGS (Lovelace, J.K., 2009, *Methods for Estimating Water Withdrawals for Mining in the United States, 2005*, SIR
2009-5053)**. https://pubs.usgs.gov/sir/2009/5053/
- Withdrawals estimated as mine production x coefficient; SIC 14 (nonmetallic minerals except fuels) coefficients range
  30-997 gal per short ton of crude ore. Per-commodity values withheld for confidentiality.
- Since 1995, mine dewatering is not counted as a withdrawal unless used beneficially (e.g., dust control).

**Ontario Stone, Sand & Gravel Association, *Pits & Quarries in Ontario, Module 1: Water Management Basics*** (industry
training deck, not peer reviewed). https://ossga.com/multimedia/27/water_module_1-water_management_basics.pdf
- Wash plants: water recirculated; "Less than 10% of the water is lost due to evaporation and moisture retention in the
  aggregate"; makeup from groundwater or surface water.

**[A]** Daily BMI for a wash plant: circulating volume = tons washed x (180-2,250 gal/ton); makeup = losses (moisture in
product plus pond evaporation plus seepage from settling ponds), roughly 10 percent of circulation by OSSGA's figure;
consumption = product moisture + pond evaporation; seepage from unlined settling ponds returns to groundwater (MF6
recharge). Operates only in the non-freezing season.

### 2.2 Pit ponds as windows to the water table

**Evaporation exceeds the ET of the land replaced.**
- Mollema, P.N., and Antonellini, M., 2016, Water and (bio)chemical cycling in gravel pit lakes: a review and outlook:
  *Earth-Science Reviews* 159, 247-270, doi:10.1016/j.earscirev.2016.05.006.
  https://cris.unibo.it/bitstream/11585/566462/6/Mollema_Antonellini_2016_ESR_final.pdf
  "Water budget calculations confirm that gravel pit lakes cause freshwater loss in temperate and Mediterranean climates
  where surface water evaporation is larger than the actual evapotranspiration of vegetated land"; groundwater-fed pit
  lakes are especially climate-sensitive. Fig. 3 gives pit-lake types (water-table window, flow-through, terminal,
  in-stream, drained basin).
- OSSGA Module 1 (above), Ontario illustrative balance with 900 mm precipitation: natural land ET 500 mm, runoff 50,
  infiltration 350; above-water pit infiltration 900 mm (+550); below-water pond evaporation 700 mm (+200 over ET),
  infiltration 200 (-150). Hot, dry, windy day: 13 mm/day on a 25 ha pond = 3,250 m3/day.
- Dredging removes saturated solids that groundwater replaces: 1,800 t/day x 70 percent solids / 1.8 t/m3 = about
  700 m3/day equivalent withdrawal (OSSGA example).
- Minnesota mine-pit evaporation (LCCMR 2006 project, appendix D, via search snippet): in-pit pan evaporation about
  600 mm per open-water season vs about 450 mm from published regional lake values; in-pit to on-land pan ratio 0.6 in
  May to 1.7 in October. https://www.lccmr.mn.gov/projects/2006/finals/2006_07_appx-d_lake_evaporation.pdf
  **[UNVERIFIED]** (snippet only; I did not open the appendix).
- Little Rock Lake, north-central Wisconsin: annual lake evaporation 495-648 mm, water years 1984-90 (USGS, via search
  snippet) **[UNVERIFIED]**.
- **[A]** Net added loss per hectare of pond = (E_open water - AET_replaced land), roughly 150-250 mm/yr in this climate,
  i.e. about 1,500-2,500 m3/ha/yr. A 10 ha pond adds about 15,000-25,000 m3/yr (about 11,000-18,000 gal/day averaged),
  concentrated in summer and fall. Seasonal ice cover stops evaporation in winter.

**Field evidence on groundwater effects.**
Green, J.A., Pavlish, J.A., Merritt, R.G., and Leete, J.L., 2005, *Hydraulic Impacts of Quarries and Gravel Pits*:
Minnesota DNR Division of Waters for the Legislative Commission on Minnesota Resources.
https://www.lrl.mn.gov/docs/2006/Mandated/060010.pdf (read in full text)
- Two alluvial pits on the Zumbro River mined wet without dewatering (Donovan pit pond 500 x 400 x 30 ft, dredged):
  "no significant impact on ground-water levels from mining"; such pits "will not affect the quantity of water
  available to shallow domestic wells".
- Felton pit, glacial lake beach ridge (Clay County), dragline below the water table, not dewatered: altered flow
  direction and affected a calcareous fen; "as much as a 15-foot water level decline" near and downgradient of the mine,
  attributed to "redirection of ground-water flow to the pond and then to the ditch system and ... evaporation from the
  pond surface".
- Limestone quarry dewatering at LeRoy: seasonal 250-800 gpm; dewatering at one site draws water from a nearby river.
- **[A]** The Felton case (glacial outwash/beach deposits, pond connected to a ditch) is the closer analogue for
  Dowagiac outwash than the alluvial pits.

**Ontario regulatory framing.** Under Ontario Reg. 244/97 (Aggregate Resources Act), extraction is "below the water
table" if within 1.5 m of the maximum predicted water table for pits (2.0 m for quarries); below-water operations need a
Water Report on effects on the water regime (Category 10 for below-water pits). Ontario MNR Aggregate Resources
Provincial Standards and water-report policy:
https://files.ontario.ca/environment-and-energy/aggregates/provincial-standards/mnr_e000035.pdf ;
https://ero.ontario.ca/public/2026-06/Appendix%20B-1-mnr-water-report-aggregates-policy-en-2026-01-28-v2.pdf
(via search snippets; I did not read the full standards).

### 2.3 Representing pit lakes in MODFLOW 6

- MODFLOW 6 Lake (LAK) package: lake stage solved from a water budget (precipitation, evaporation, runoff, inflows,
  withdrawals, groundwater exchange through lakebed conductance). Langevin, C.D., Hughes, J.D., Banta, E.R., Niswonger,
  R.G., Panday, S., and Provost, A.M., 2017, *Documentation for the MODFLOW 6 Groundwater Flow Model*: USGS TM 6-A55,
  doi:10.3133/tm6A55 (cited from my knowledge, not re-read here).
- Predecessor LAK3: Merritt, M.L., and Konikow, L.F., 2000, USGS WRIR 00-4167 (cited by Anderson et al. 2002).
- High-K cells alternative: Anderson, M.P., Hunt, R.J., Krohelski, J.T., and Chung, K., 2002, Using high hydraulic
  conductivity nodes to simulate seepage lakes: *Ground Water* 40(2), 117-122, doi:10.1111/j.1745-6584.2002.tb02496.x.
  https://pubs.usgs.gov/publication/70157406 . A K contrast of three orders of magnitude gave lake-head errors of about
  0.005 m (four orders: 0.001 m) at a regional gradient near 1e-3; larger contrasts need tighter solver tolerance;
  results compared favorably with the LAK package at Pretty Lake, Wisconsin; drawback is clumsier post-processing and
  longer runs.
- Hunt, R.J., Haitjema, H.M., Krohelski, J.T., and Feinstein, D.T., 2003, Simulating ground water-lake interactions:
  approaches and insights: *Ground Water* 41(2), 227-237. https://pubs.usgs.gov/publication/70025879 (title only).
- **[A]** Design suggestion: the pit BMI owns pond area A(t) (grows with excavation, dated phases) and computes daily
  open-water evaporation from SWAT+ weather (Penman or a lake-evaporation method), minus the AET the replaced land would
  have had. Pass to MF6 either (a) as LAK evaporation/withdrawal on a LAK lake whose footprint is updated at phase
  changes, or (b) for small ponds, as high-K cells (K about 1,000x aquifer) with an EVT or WEL sink equal to net
  evaporation. Dredged-volume replacement (tons/day x solids fraction / density) is a separate groundwater sink while
  mining is active. SWAT+ must drop the excavated area from its HRU land (no double counting of ET).

### 2.4 Michigan specifics

- Part 327 (NREPA) large quantity withdrawal: capacity of more than 100,000 gal/day averaged over a 30-day period
  (about 70 gpm), combining all pumps on the property; register through the Water Withdrawal Assessment Tool before
  operating; registration lapses if capacity is not built within 18 months; a Part 327 permit above 2,000,000 gal/day.
  https://www.michigan.gov/egle/faqs/water-resources-protection/water-withdrawals ;
  https://www.michigan.gov/documents/deq/Water_Withdrawal_Process_557542_7.pdf
- Annual water-use reporting since 1995: agricultural users to MDARD, all others to EGLE (so pits report to EGLE).
  https://www.michigan.gov/egle/about/organization/geologic-resources-management/water-use/reporting
- MCL 324.32706b contains a provision on new or increased large quantity withdrawals "for the purpose of dewatering a
  mine that has a permit under part 31"; Part 327 also has a reporting category for a quarry or mine with a Part 31
  discharge authorization. **[UNVERIFIED]** I could not open the statute text (certificate error); terms not confirmed.
- **[UNVERIFIED]** Whether Michigan has an NPDES general permit specifically for sand and gravel wash water (search
  results pointed to EGLE general permit MIG490000 but the PDF returned 403).
- **[A]** In practice a wet pit that dredges and recirculates wash water may have no pump above 70 gpm and so never
  appear in Part 327 reporting, while its pond evaporation is still a real consumptive use. This is exactly the
  below-threshold user class the ledger rule requires us to place from land cover (open water polygons in active or
  reclaimed pits, from aerial imagery and Michigan mine permit/local zoning records).

---

## 3. Livestock and CAFOs

### 3.1 Drinking water per head

**OMAFRA Factsheet 23-023 (Feb 2023), *Water Requirements of Livestock*, D. Ward and K. McKague** (replaces Factsheet
07-023 of the same name, 2007). https://files.ontario.ca/omafra-water-requirements-livestock-23-023-en-2023-04-25.pdf
(read in full; "typical" = annual-average daily use under Ontario conditions):

| Animal | Requirement range (L/day) | Typical (L/day) |
|---|---|---|
| Dairy calves 1-4 mo | 4.9-13.2 | 9 |
| Dairy heifers 5-24 mo | 14.4-36.3 | 25 |
| Milking cow at 13.6 / 22.7 / 36.3 / 45.5 kg milk/day | 68-83 / 87-102 / 114-136 / 132-155 | 115 |
| Dry cow | 34-49 | 41 |
| Beef feedlot 181-364 kg | 15-40 | 25 |
| Beef feedlot 364-636 kg | 27-55 | 41 |
| Beef cow with calf | 43-67 | 55 |
| Dry cows, bred heifers, bulls | 22-54 | 38 |
| Weaner pig 7-22 kg | 1.0-3.2 | 2.0 |
| Feeder pig 23-36 / 36-70 / 70-110 kg | 3.2-4.5 / 4.5-7.3 / 7.3-10 | 4.5 / - / 9 |
| Gestating sow/boar | 13.6-17.2 | 15 |
| Lactating sow (with piglets) | 18.1-22.7 | 20 |
| Horse 500 / 1,000 / 1,500 lb | 13-20 / 26-39 / 39-59 | 16.5 / 32.5 / 49 |
| Feeder lamb | 3.6-5.2 | 4.4 |
| Laying hens (per 1,000) | 180-320 | 250 |
| Broilers (per 1,000), winter/fall/spring vs summer | - | 280 vs 450 |
| Turkey toms (per 1,000), F/W/S vs summer | - | 513 vs 723 |

Temperature notes in the same factsheet: poultry water use can rise 50 percent above normal once air temperature
exceeds 30 C; broilers 5-8 weeks 345-470 L/1,000/day at 21 C vs 550-770 at 32 C; rabbits drink twice as much at 30 C as
at 10 C; pre-1990 hog barns lost about 50 percent of supplied water as spillage. Dairy rows cite Adams et al. 1995
(NRAES-63) and McFarland 1998 (NRAES-116); beef cites NRC 2000.

**Ohio State / Linn (1991) temperature table** (M. Eastridge, *Buckeye Dairy News* vol. 8 no. 1, citing Linn,
Four-State Dairy Nutrition Conference 1991). https://dairy.osu.edu/newsletter/buckeye-dairy-news/volume-8-issue-1/water-usage-dairy-farms
Total intake gal/animal/day at 40 F vs 80 F: dry cow 1,400 lb 9.7 vs 16.2; lactating cow maintenance (1,400 lb) 7.0 vs
10.7, plus 0.25 vs 0.35 gal per lb of 4% FCM; about 80 percent of intake is drinking, 20 percent from feed.

### 3.2 Dairy intake equations (temperature gives a weather feedback)

- Murphy, M.R., Davis, C.L., and McCoy, G.C., 1983, Factors affecting water consumption by Holstein cows in early
  lactation: *J. Dairy Sci.* 66, 35-38. Free water intake (kg/d) = 15.99 + 1.58 x DMI (kg/d) + 0.90 x milk (kg/d)
  + 0.05 x Na intake (g/d) + 1.20 x minimum daily temperature (C). Recommended by NRC (2001). (Equation via
  https://aab.copernicus.org/articles/61/17/2018/aab-61-17-2018-t06.pdf and
  https://docs.ufpr.br/~freitasjaf/artigos/nrc2001/agua.pdf , search snippets.)
- Appuhamy, J.A.D.R.N., Judy, J.V., Kebreab, E., and Kononoff, P.J., 2016, Prediction of drinking water intake by dairy
  cows: *J. Dairy Sci.* 99(9), 7191-7205. Best lactating-cow model uses DMI, dietary DM%, CP%, Na+K, and daily mean
  ambient temperature; explained 76 percent of variation in treatment means; RMSPE 14.4 percent of mean on independent
  data (abstract, via search).
- NASEM 2021, *Nutrient Requirements of Dairy Cattle*, 8th rev. ed., doi:10.17226/25806, adopted these forms
  (reproduced in the Merck Veterinary Manual table "Free Water Intake Equations for Dairy Cows",
  https://www.merckvetmanual.com/multimedia/table/free-water-intake-equations-for-dairy-cows):
  - Lactating, with DMI: FWI (L/d) = -91.1 + 2.93 DMI + 0.61 DM% + 0.062 NaK + 2.49 CP% + 0.76 Temp
  - Lactating, without DMI: FWI (L/d) = -60.2 + 1.58 Milk + 0.064 NaK + 0.83 DM% + 0.54 Temp + 0.08 DIM
  - Dry cows: FWI (L/d) = 1.16 DMI + 0.23 DM% + 0.44 Temp + 0.061 (Temp - 16.4)^2
  - Temp = mean ambient temperature (C); NaK = dietary Na+K (mEq/kg DM); DIM = days in milk.
- **[A]** Temperature sensitivity: 0.5-1.2 L per cow per day per degree C, i.e. a cow drinks roughly 15-30 L/day more on
  a 25 C day than at 0 C. Worked example with Murphy: DMI 25 kg, milk 35 kg, Na 50 g, Tmin 15 C gives about 107 kg/day
  (28 gal). Use the NASEM no-DMI equation with typical Michigan diet constants (DM% about 50, NaK about 350 mEq/kg) and
  daily SWAT+ air temperature for the BMI.

### 3.3 Service water at dairies and swine barns

- USGS coefficients (Lovelace, J.K., 2009, *Method for Estimating Water Withdrawals for Livestock in the United
  States, 2005*: USGS SIR 2009-5041, Table 1, gal/animal/day, min / 25th / median / 75th / max; these include drinking,
  cooling, sanitation and waste disposal): dairy cows 18 / 20 / 35 / 35 / 65; beef and other cattle 6.6 / 10 / 12 / 12
  / 16; hogs 2.0 / 2.6 / 3.5 / 4.5 / 8.1; laying hens 0.03 / 0.05 / 0.06 / 0.09 / 0.12; broilers 0.02 / 0.04 / 0.06 /
  0.07 / 0.10; turkeys 0.05 / 0.08 / 0.10 / 0.12 / 0.22; sheep 0.7 / 1.5 / 2.0 / 2.0 / 3.3; goats 1.0 / 2.0 / 2.0 / 2.0
  / 4.0; horses 8.5 / 12 / 12 / 12 / 15. Withdrawals = Census of Agriculture county inventory x coefficient; state
  values not published. https://pubs.usgs.gov/sir/2009/5041/
- Penn State Extension, *Water System Planning: Estimating Water Needs* (via search snippet): milking cows 35 gal/day;
  clean-in-place 12-20 gal per milking unit per wash; automatic cow prep 1-4.5 gal/cow/milking (manual 0.25-0.5);
  parlor floor hosing 50-100 gal per wash; parlor-only flushing 20-30 gal/cow.
  https://extension.psu.edu/water-system-planning-estimating-water-needs
- Ohio State: parlor, holding pen and equipment "possibly up to 17 gal/cow/day" (Eastridge, above). A metered Ohio farm
  (reported by MSU Extension) used 29.9 gal/cow/day total, 6.3 gal/day of it cleaning; plate-cooler flow cut from 42 to
  16 gpm without loss of cooling. Literature commonly cites 40-50 gal/cow/day total.
  https://www.canr.msu.edu/news/water_use_on_dairy_farms (site blocked automated fetch; figures from search snippet)
- Sprinkler heat abatement (MSU Extension, *Water use for heat abatement*, via search snippet): a 1989 Kentucky study
  used 83 gal/cow/day sprinkling 30 s every 5 min above 80 F; a Kansas commercial dairy averaged 17 gal/cow/day (3 min
  on, 12 off); Harner (2013 Western Dairy Management Conference) recommends planning 15-20 gal/cow/day in summer.
  https://www.canr.msu.edu/news/water_use_for_heat_abatement
- Flush systems (UF/IFAS EDIS, via search snippet): hose-only parlor cleaning as little as 2 gal/cow/milking; flush tanks
  about 30 gal/cow/day for a 300-cow, 3x herd; free-stall alley flushing example 60 gal/cow/day.
  https://journals.flvc.org/edis/article/download/117276/115389 **[UNVERIFIED]** (403 on fetch).
- **[A]** Dairy BMI: withdrawal = herd x [drinking(T) + parlor/CIP (constant) + sprinklers when Tmax > about 24-27 C
  (15-20 gal/cow/day) + flush (farm-specific, often recycled lagoon water)]. Plate-cooler water is commonly reused as
  drinking water, so do not add it twice. Michigan Lower Peninsula dairies mostly use scrape plus storage rather than
  flush **[UNVERIFIED]**.

### 3.4 Consumptive use and manure

- Livestock consumptive coefficient, Great Lakes Basin median 83 percent (Shaffer and Runkle 2007, Table 9).
- Manure storage (Michigan CAFO NPDES general permit MIG010000, 2015 version, read in full:
  https://www.michigan.gov/documents/deq/wrd-npdes-cafo-GP_2015_488595_7.pdf):
  - Operational volume for all CAFO waste over six months or more, "including normal precipitation and runoff in the
    production area"; plus the 25-year, 24-hour storm runoff volume for cattle, horses and sheep (and pre-2009 swine,
    poultry, veal); plus 12 inches of freeboard (6 inches if not exposed to precipitation). New swine, poultry and veal
    facilities must be fully enclosed.
  - Surface application without incorporation on frozen or snow-covered ground only with a field-by-field
    demonstration under EGLE's 2005 technical standard, limited to one crop-year of P per winter.
  - 100-ft setback from ditches that are conduits to surface water.
- 2020 general permit (MIG010000, 2020): added stricter land-application conditions (phosphorus limits, 35-ft vegetated
  buffer along surface waters, winter restrictions). Michigan Supreme Court, 31 July 2024 (5-2), ruled for EGLE that
  general-permit conditions are not rules and are challengeable only by contested case; the ALJ must judge whether
  discretionary conditions are needed. https://www.michigan.gov/ag/news/press-releases/2024/08/01/ag-nessel-on-michigan-supreme-court-opinion ;
  https://bridgemi.com/michigan-environment-watch/court-sides-michigan-regulators-poop-dispute-big-farms/
  **[UNVERIFIED]** final status of the 2020 permit's winter (Jan-Mar) application terms after remand; the 2020 PDF would
  not download.
- NRCS lagoon and storage design: size for normal precipitation minus evaporation on the storage surface over the
  storage period (NRCS Conservation Practice Standard 359; Agricultural Waste Management Field Handbook ch. 10,
  appendix C "Runoff from Feedlots and Evaporation"). https://www.nrcs.usda.gov/sites/default/files/2025-06/359-nhcp-cps-waste-treatment-lagoon-proposed.pdf
  (search snippet; tables not read).
- **[A]** Ledger treatment: drinking water is mostly "consumed" by the animal (respired and in milk) but much leaves as
  urine and manure water; the manure liquid sits in storage (open-surface evaporation, a weather term) and returns to
  fields in spring and fall application events (a dated recharge or runoff source for SWAT+). That is closer to a
  delayed partial return than a pure consumption. Manure storage evaporation over a pit of area A is E_open x A; in
  Michigan precipitation on an open pit roughly offsets evaporation on an annual basis [A].

### 3.5 County head counts

- 2022 Census of Agriculture, Cass County profile (via search snippet): cattle and calves 2,325; hogs and pigs 77,976;
  broilers 843; goats 378 (inventory 31 Dec 2022); milk sales withheld (D).
  https://nass.usda.gov/Publications/AgCensus/2022/Online_Resources/County_Profiles/Michigan/cp26027.pdf
- Van Buren County: not confirmed (profile headers missing in snippet; NASS PDFs blocked automated download).
  **[UNVERIFIED]** Pull both counties from NASS Quick Stats (county inventory by species) at build time.
- **[A]** Cass County's hog inventory (about 78,000 head) is large relative to its cattle; at 3.5 gal/head/day (USGS
  median) that is about 0.27 Mgal/day, likely from a handful of confinement operations, some of which may be permitted
  CAFOs with their own wells. Check the EGLE CAFO permittee list for Cass and Van Buren and place those as individual
  users; spread the remainder over pasture and farmsteads.

---

## 4. Golf course and turf irrigation

### 4.1 Irrigation depths (GCSAA Golf Course Environmental Profile, Phase III)

GCSAA, 2022, *Golf Course Environmental Profile, Phase III, Volume I: Water Use and Management Practices on U.S. Golf
Courses* (2020 data). https://www.gcsaa.org/docs/default-source/environment/phase-3-water-survey-full-report.pdf
(read in full text). North Central region:
- Median applied water per acre: 0.94 acre-ft/acre (2005), 0.78 (2013), 0.77 (2020), i.e. about 9.2 inches/yr in 2020
  [conversion A].
- Median applied water per facility: 52.0 acre-ft (2005), 35.7 (2013), 40.5 (2020).
- Median irrigated acres 41.4 (2005) to 47.1 (2020); regional projected irrigated acres 213,282 (2020).
- Projected regional applied water 183,867 acre-ft in 2020 (31 percent below 2005).
- Sources, 2020: 42 percent of projected applied water from wells, 40 percent from lakes and ponds; recycled water
  1 percent (0.8 percent of facilities).
- 66 percent of facilities had groundwater wells; 93 percent had surface water on site.
- National 2020 median: 66.3 acre-ft per facility, 1.01 acre-ft/acre.
- **[UNVERIFIED]** that Michigan is inside GCSAA's North Central agronomic region (the region map is a figure; I did not
  confirm the state list in text). It is the expected assignment [A].

### 4.2 ET-based scheduling and crop coefficients

- FAO-56 (Allen, R.G., Pereira, L.S., Raes, D., and Smith, M., 1998, *Crop Evapotranspiration*, FAO Irrigation and
  Drainage Paper 56, Table 12): turf grass cool season Kc_ini 0.90, Kc_mid 0.95, Kc_end 0.95 (bluegrass, ryegrass,
  fescue, 0.06-0.08 m mowing height); warm season 0.80 / 0.85 / 0.85. "Where careful water management is practiced and
  rapid growth is not required, Kc's for turf can be reduced by 0.10." https://www.fao.org/4/x0490e/x0490e0b.htm
- Smeal, D., Sammis, T.W., O'Neill, M.O., and Arnold, R.N., 2003, Climate-based irrigation scheduling for warm season
  and cool season turfgrasses (Irrigation Association technical paper, New Mexico State University):
  seasonal Kc vs modified Penman ETo averaged 0.8 for cool-season grasses (0.6 warm); their own cool-season Kc rose from
  0.3 to 0.9 between 300 and 1,200 growing degree-days and averaged about 0.85 from early June to mid September;
  PM ETo = 0.785 x FAO-24 Penman ETo at their site, so a Kc of 0.8-0.85 against FAO-24 Penman corresponds to about
  1.0-1.08 against Penman-Monteith.
  https://www.irrigation.org/IA/FileUploads/IA/Resources/TechnicalPapers/2003/Climate-BasedIrrigationSchedulingForWarmSeasonAndCoolSeasonTurfgrasses.pdf
- Romero and Dukes review (UF): cool-season monthly Kc estimates range 0.05-1.05 (via search snippet).
  https://abe.ufl.edu/faculty/mdukes/pdf/publications/NRES/nres11180_review-of-evapotranspiration-crop-coeff.pdf
- USGA Green Section Record (vol. 63, issue 17): variable rather than fixed Kc reduced annual irrigation about
  10 percent for cool-season grasses (via search snippet).
- **[A]** The "0.8 of ETo" rule depends on which ETo it was fitted to. Against ASCE/FAO-56 Penman-Monteith grass ETo
  (what SWAT+ computes), use about 0.85-0.95 for fairways and greens kept green, minus 0.10 for managed deficit (FAO-56),
  which lands back near 0.8. Daily irrigation demand = max(0, Kc x ETo - effective rain - soil storage draw), with a
  management allowed depletion trigger, applied only on irrigated acres (greens, tees, fairways; roughs often not).
  Calibrate the annual total to about 0.77 acre-ft/acre (9 in) per irrigated acre from GCSAA.

### 4.3 Michigan reporting and sources

- Golf courses with capacity above 100,000 gal/day (70 gpm) are Part 327 large quantity withdrawals and report to EGLE
  (non-agricultural); EGLE states a $200 annual fee for withdrawals over 1,500,000 gal/yr (via search snippet).
  https://www.michigan.gov/egle/about/organization/geologic-resources-management/water-use/reporting
- Michigan Office of the Auditor General (2024 report r761015323): EGLE wrote off $47,600 of unpaid water-use fees from
  93 registrants, "the majority of which were golf and country clubs" (via search snippet).
  https://audgen.michigan.gov/wp-content/uploads/2024/05/r761015323-7178.pdf
- **[A]** Many courses pump wells into irrigation ponds and irrigate from the pond. The ledger should record the
  withdrawal at the well (groundwater) while the pond adds open-water evaporation; reported withdrawals may be pond
  intake or well pumpage depending on where the meter is. Irrigation consumptive fraction about 90 percent (Shaffer and
  Runkle Table 9); the rest is deep percolation over sandy outwash that returns to MF6 as recharge.

---

## 5. Gaps and items to send to Andrew before calibration

1. Welch's Lawton: water source, withdrawal and wastewater route not public in what I found; confirm whether the site is
   inside the Dowagiac watershed.
2. Michigan land-applying food processors in Cass/Van Buren: need the EGLE groundwater discharge permit list
   (MiEnviro) to find each permittee's daily/annual caps, spray acres and season.
3. Sand and gravel: Part 327 mine-dewatering provision (MCL 324.32706b) and any NPDES general permit for wash water not
   verified; active pit inventory and pond areas must come from imagery and local permits.
4. Van Buren County livestock inventory and the CAFO permittee list not retrieved.
5. Status of the 2020 CAFO general permit's winter application terms after the 2024 Supreme Court remand.
6. Tart cherry and apple harvest windows for Michigan not confirmed from an MSU page.
7. GCSAA North Central state list not confirmed in text.
