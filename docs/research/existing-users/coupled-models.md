# How coupled and allocation models represent water users: what a daily user component can borrow

Research for the Water Ledger user-models plan (daily BMI user components coupled to SWAT+ and MODFLOW 6 through
Basin Ledger). Public sources only. Searched and read December 5, 2026.

Conventions:
- Each claim carries a source: author, year, title, then URL or DOI.
- **[A]** marks my own inference or design suggestion, not a claim from a source.
- **[UNVERIFIED]** marks something I could not confirm from a primary source in this session. Many pubs.usgs.gov
  pages returned HTTP 403 to the fetcher. Where that happened I used the usgs.gov publication pages, USGS
  ModelMuse/MODFLOW online guides, and official input docs.

---

## 1. MODFLOW One-Water Hydrologic Flow Model (MF-OWHM) and the Farm Process (FMP)

### Sources
- Boyce, S.E., Hanson, R.T., Ferguson, I., Schmid, W., Henson, W., Reimann, T., Mehl, S.M., and Earll, M.M., 2020,
  *One-Water Hydrologic Flow Model: A MODFLOW based conjunctive-use simulation software*: USGS Techniques and Methods
  6-A60. https://doi.org/10.3133/tm6A60 (I could not open the PDF, which returned 403. The facts below come from
  the publication record, the USGS software page and the online FMP guides.) The software page says FMP4 input
  "is not backward compatible" with earlier FMP versions and that v2.2.0 (Boyce, 2022) enhanced FMP:
  https://www.usgs.gov/software/modflow-one-water-hydrologic-flow-model-mf-owhm
- Hanson, R.T., Boyce, S.E., Schmid, W., Hughes, J.D., Mehl, S.M., Leake, S.A., Maddock, T., III, and Niswonger,
  R.G., 2014, *One-Water Hydrologic Flow Model (MODFLOW-OWHM)*: USGS TM 6-A51. https://pubs.usgs.gov/tm/06/a51.
  It describes the model as linking groundwater, surface water and imported water used by irrigated agriculture,
  "but also of water used in urban areas and by natural systems".
- Schmid, W., and Hanson, R.T., 2009, *The Farm Process Version 2 (FMP2) for MODFLOW-2005: Modifications and
  upgrades to FMP1*: USGS TM 6-A32. Online guide:
  https://water.usgs.gov/nrp/gwsoftware/mf2005_fmp/Guide/farm_process.htm
- Schmid, W., Hanson, R.T., Maddock, T., III, and Leake, S.A., 2006, *User guide for the Farm Process (FMP1)*: USGS
  TM 6-A17. https://pubs.usgs.gov/tm/2006/tm6A17/
- ModelMuse help, FMP v4 pane: https://water.usgs.gov/nrp/gwsoftware/ModelMuse/Help/fmp-farm-process-v4.html, and
  ADDED_DEMAND: https://water.usgs.gov/nrp/gwsoftware/ModelMuse/Help/added-demand-in-land_use-farm-.html

### How it represents users
- **Accounting unit.** The unit is the "water-balance subregion" (WBS), historically called a "farm". It is an
  array of cells (Farm-ID) that can change over time (FMP4: "Location ... transient uses a MODFLOW Feature
  object"). Crop or land-use IDs and soil IDs sit inside it (FMP2 guide; ModelMuse FMP4 help).
- **Demand.** Crop consumptive use comes from ETc-pot = Kc × ETref or from a direct crop ET flux. It is split into
  transpiration and evaporation fractions. The crop irrigation requirement (CIR) is divided by on-farm efficiency
  (OFE; FMP4 defines OFE = CIR/DEMAND, 0–1) to give the total farm delivery requirement (TFDR) (FMP2 guide;
  ModelMuse FMP4).
- **Head-dependent demand.** Root uptake from groundwater (concepts tied to anoxia and wilting, capillary fringe,
  optional UZF link) lowers the irrigation requirement where the water table is shallow. "IEBFL" sets whether
  efficiency and delivery respond to groundwater levels (FMP2 guide).
- **Supply sources.** Non-routed deliveries are imports not simulated in the stream network. Each has a rank and a
  use flag: use only what is needed, or use all and send the surplus back to the head-gate reach, or use all and
  inject the surplus into farm wells. Semi-routed deliveries come from a named SFR point of diversion. Fully routed
  deliveries come from reaches inside the farm. Farm wells come last (FMP2 guide, items 22 and 33; ModelMuse
  "surface water flags").
- **Groundwater as the residual.** The groundwater share is the "supplemental groundwater necessary to extract
  from 'farm' wells when the TFDR is not met by surface water". Each well is capped at a maximum capacity:
  `QMAXfact × PARVAL = QMAX` (FMP2 guide; usgs.gov FMP pages). With `NOCIRNOQ`, pumping goes only to wells under
  cells that currently have an irrigation requirement (FMP2 guide).
- **When wells cannot supply.** Farm wells can link to MNW wells through a negative Farm-Well-ID. `QCLOSE` is the
  "Criterion for actual MNW pumping rate to converge to FMP pumping requirement", and HPCT and RPCT are the head
  and residual criteria. So MNW can deliver less than FMP asked for when heads limit the well, and FMP iterates
  toward agreement. ModelMuse marks these closure settings "not recommended" in FMP4. FMP4 has `MNW_PUMP_SPREAD`
  for linked wells. **[UNVERIFIED]** I could not read the exact rule for how a shortfall at one well is
  redistributed to other wells, or how it is booked, because the TM 6-A60 text was not reachable.
- **Deficiency policy** (FMP2 `IDEFFL`; FMP4 `DEFICIENCY_SCENARIO`):
  - The "zero scenario" always satisfies crop use and brings any shortfall in "from other imported sources",
    meaning external water.
  - Deficit irrigation cuts crop use to the available supply. It is the FMP4 default. The shortfall is prorated
    `ByDEMAND` (recommended) or `ByAVERAGE`.
  - Acreage optimization, with or without a water-conservation pool, and water stacking are also available.
  - FMP4 `EFFICIENCY_IMPROVEMENT` lets OFE rise toward 1 under shortfall.
- **Surface-water rights.** `IALLOT` offers equal appropriation (an allotment height), prior appropriation with
  calls (a call per farm each stress period), or prior appropriation without calls (FMP2 guide). FMP4 has an
  ALLOTMENTS block (ModelMuse).
- **Return flows.** Inefficiency losses split between surface runoff, returned to SFR as semi-routed or fully routed
  return flow, and deep percolation, which becomes recharge. `ADDED_DEMAND_RUNOFF_SPLIT` (default 0.1) splits
  added demand between runoff and deep percolation (FMP2 guide; ModelMuse FMP4).
- **Urban and municipal water.** OWHM aims to cover urban water (TM 6-A51 abstract). FMP4 has `ADDED_DEMAND`,
  `ADDED_CROP_DEMAND FLUX` and `ADDED_CROP_DEMAND RATE`, which can add a non-crop volume to a WBS. ModelMuse says
  ADDED_DEMAND "only applies to irrigated crops", though. **[UNVERIFIED]** I found no primary text describing a
  separate municipal demand object in OWHM. **[A]** In practice, OWHM-family models seem to handle municipal
  pumping as specified MNW or WEL pumping, and urban outdoor irrigation as an urban land-use "crop" inside a WBS.
  Confirm this against the report before relying on it.

### What to borrow [A]
1. **Requested, delivered and short, by source.** Use FMP's demand → ordered supply → groundwater-residual → policy
   chain. Each daily user posts a request. The coupler books delivered and short volumes per source each day.
2. **Name external water.** The "zero scenario" makes unmodeled imported water an explicit ledger line rather than
   hiding it. A daily user should never fill a shortfall silently. It either books "external supply" or books
   "shortage".
3. **Ranked sources with surplus rules.** Non-routed delivery ranks and use flags (need-only, all-with-surplus-back,
   all-into-wells) map onto user-to-source routes with a priority and an overflow destination.
4. **Losses go somewhere real.** Split inefficiency or system losses explicitly between runoff to a channel and
   percolation to a cell. Never just drop them.
5. **A head-dependent cap that agrees with MODFLOW.** QCLOSE-style convergence between the requested and actual
   well rate is the pattern for a daily user whose well can go dry. In MF6 this is done by AUTO_FLOW_REDUCE or MAW
   RATE_SCALING (section 2), with the actual rate read back.

---

## 2. MODFLOW 6: MVR, MAW, WEL auto flow reduce, LAK, and the API

### Water Mover (MVR)
- Morway, E.D., Langevin, C.D., and Hughes, J.D., 2021, *Use of the MODFLOW 6 water mover package to represent
  natural and managed hydrologic connections*: Groundwater 59(6), 913–924. https://doi.org/10.1111/gwat.13117.
  MVR moves water between any combination of simulated features (wells, streams, drains, lakes, UZF), one-to-many
  and many-to-one, including irrigation.
- Input docs: https://modflow6.readthedocs.io/en/6.6.3/_mf6io/gwf-mvr.html
  - Provider and receiver packages must both declare `MOVER`. Receivers include SFR reaches, LAK lakes, MAW wells
    and UZF cells.
  - `mvrtype` is FACTOR, EXCESS, THRESHOLD or UPTO. These mirror SFR `cprior`, and FACTOR equals FRACTION.
  - For FACTOR, `value` is α. For the others, `value` is the specified rate Q_S.
  - `MODELNAMES` is needed for movers across a GWF–GWF exchange.
- The SFR `cprior` definitions give the semantics of the four rules
  (https://modflow6.readthedocs.io/en/latest/_mf6io/gwf-sfr.html):
  - **FRACTION:** a fraction of the provider's outflow.
  - **EXCESS:** move only the excess above DIVFLOW, so the provider keeps DIVFLOW.
  - **THRESHOLD:** move nothing if available is below DIVFLOW. Otherwise move DIVFLOW.
  - **UPTO:** move DIVFLOW, or all that is available if less.
- MAW, WEL and LAK all have a `MOVER` option. When it is on, "additional memory is allocated ... to store the
  available, provided, and received water" (gwf-maw and gwf-lak docs).

### MAW (multi-aquifer well) rate reduction
Docs: https://modflow6.readthedocs.io/en/6.6.2/_mf6io/gwf-maw.html, and ModelMuse MAW help
https://water.usgs.gov/nrp/gwsoftware/ModelMuse/Help/maw_multi_aquifer_well_package.html
- **`RATE_SCALING pump_elevation scaling_length`.** An extraction well starts losing rate when the well head falls
  below pump_elevation + scaling_length, and pumps zero below pump_elevation. The docs recommend RATE_SCALING over
  the legacy `HEAD_LIMIT`. ModelMuse notes that by default pump elevation is the bottom of the lowest connected
  cell.
- **`HEAD_LIMIT`.** The legacy option. It caps the rate so the well cannot draw its own level below the limit.
- **`SHUT_OFF minrate maxrate`.** Hysteresis thresholds that shut a well off and turn it back on within a stress
  period. `SHUTDOWN_THETA` and `SHUTDOWN_KAPPA` damp oscillation.
- **`MAW_FLOW_REDUCE_CSV`.** Writes a record "for each multi-aquifer well and for each time step" in which the rate
  was reduced, and only then.
- Well-head and aquifer coupling uses CONDEQN (SPECIFIED, THIEM, SKIN, CUMULATIVE or MEAN), and a `FLOWING_WELL`
  option is available.

### WEL auto flow reduce
Docs: https://modflow6.readthedocs.io/en/latest/_mf6io/gwf-wel.html
- **`AUTO_FLOW_REDUCE`** is a fraction of cell thickness used as an interval for smoothly reducing negative pumping
  to 0 as head nears the cell bottom. By default, negative pumping rates are not reduced.
- **`FLOW_REDUCTION_LENGTH`** makes that value a length rather than a fraction.
- **`AUTO_FLOW_REDUCE_CSV`** logs reductions only when and where they occur.
- Reduction applies only to convertible cells (`ICELLTYPE ≠ 0`).

### LAK (lakes: pit lakes, augmented lakes)
Docs: https://modflow6.readthedocs.io/en/latest/_mf6io/gwf-lak.html
- **Period settings:**
  - `STATUS` is ACTIVE, INACTIVE or CONSTANT. CONSTANT uses `STAGE`.
  - `RAINFALL` and `EVAPORATION` are rates (L/T).
  - `RUNOFF` and `INFLOW` are volumetric (L³/T, ≥0).
  - `WITHDRAWAL` is a maximum withdrawal rate (L³/T).
- **Outlets** are SPECIFIED, MANNING or WEIR.
- **Connections** are VERTICAL, HORIZONTAL, or EMBEDDEDH/EMBEDDEDV (a lake inside one cell, which needs a stage,
  volume and area table).
- **Stage, volume and area tables** are given in the `TABLES` block.
- `MOVER` lets LAK provide or receive MVR water.
- [A] An augmentation well maps naturally onto a MAW provider → MVR (UPTO) → LAK receiver, or onto an API-set LAK
  `INFLOW` paired with WEL or MAW pumping. A pit lake maps onto a LAK lake connected to the cells around the pit,
  with TABLES for the pit geometry and API-set `WITHDRAWAL` (dewatering or reclaim) and `INFLOW` (makeup or
  release).

### The MODFLOW API (XMI, modflowapi)
- Hughes, J.D., Russcher, M.J., Langevin, C.D., Morway, E.D., and McDonald, R.R., 2022, *The MODFLOW Application
  Programming Interface for simulation control and software interoperability*: Environmental Modelling & Software
  (vol. 148 per most indexes). https://doi.org/10.1016/j.envsoft.2021.105257.
  - The API is built on BMI.
  - It adds XMI, because many MODFLOW couplings need to change inputs within a time step (outer iterations),
    which BMI alone does not support.
  - It allows custom packages without changing MODFLOW source.
- modflowapi (USGS and Deltares): https://github.com/MODFLOW-USGS/modflowapi. It extends `xmipy`. The current
  README needs Python 3.12+.
- Quickstart: https://modflowapi.readthedocs.io/en/latest/examples/notebooks/Quickstart.html
  - `modflowapi.run_simulation(dll, sim_ws, callback)` calls the callback at `initialize`, `stress_period_start`,
    `timestep_start`, `iteration_start`, `iteration_end`, `timestep_end` and `finalize`.
  - The example edits the WEL `stress_period_data` "q" values inside the callback.
  - The pymf6 example edits river conductance in `iteration_start`:
    https://pymf6.readthedocs.io/en/latest/examples/river_condutance/RiverConductanceAPI.html
  - One open GitHub issue reports a possible problem in the extensions runner's solution loop (MODFLOW-ORG/modflowapi
    issue 72). **[UNVERIFIED]** I did not check its status.
- Larsen, J., Langevin, C.D., Hughes, J.D., and Niswonger, R.G., 2024 (online 2023), *An agricultural package for
  MODFLOW 6 using the Application Programming Interface*: Groundwater. https://doi.org/10.1111/gwat.13367.
  - API-Ag rebuilds the NWT/GSFLOW AG demand logic outside MF6 through the API.
  - It adds deficit and over-irrigation handling.
  - It supports MAW and LAK as irrigation providers, and DIS, DISV and DISU grids.
  - Simulated irrigation volumes closely match the MODFLOW-NWT AG package.
  - This is the closest published precedent for a "user component that sets MF6 rates each step".

### What to borrow [A]
1. **Let MF6 enforce the physical limit; read back the actual rate.** The user sets the requested rate at
   `timestep_start`. MF6 reduces it implicitly within the solve, through AUTO_FLOW_REDUCE or MAW RATE_SCALING.
   After the step, the coupler reads the simulated well flow from the budget (or the FLOW_REDUCE CSV) and posts
   requested − actual as a "well-limited shortfall" on the user's ledger. This avoids a user-side head check that
   lags a day.
2. **Use the MVR rule vocabulary for routes.** FACTOR, EXCESS, THRESHOLD and UPTO are a tested, small, unambiguous
   rule set for "how much moves from provider to receiver given what is available". Basin Ledger routes can adopt
   these names and meanings.
3. **Use iteration callbacks only where needed.** A daily, explicit (lagged-by-one-step) user is fine for most
   demand. Use `iteration_start` only for head-dependent rules that must agree within a step, such as level-triggered
   augmentation near the threshold or pit dewatering to a target. API-Ag and Hughes et al. (2022) show this works,
   but it costs run time.
4. **Use MAW for supply wells with multiple screens or dry-well risk.** MAW gives per-well reduction logging and a
   well-bore head. Use WEL for small distributed users such as home wells.

---

## 3. GSFLOW and the AG package

- Markstrom, S.L., Niswonger, R.G., Regan, R.S., Prudic, D.E., and Barlow, P.M., 2008, *GSFLOW—Coupled ground-water
  and surface-water flow model based on the integration of PRMS and MODFLOW-2005*: USGS TM 6-D1.
  https://doi.org/10.3133/tm6D1. HRU-to-cell routing. The USGS software page says it runs at a daily time step
  (https://www.usgs.gov/software/gsflow-coupled-groundwater-and-surface-water-flow-model).
- Niswonger, R.G., 2020, *An agricultural water use package for MODFLOW and GSFLOW*: Environmental Modelling &
  Software 125, 104617. https://doi.org/10.1016/j.envsoft.2019.104617 (abstract at
  https://www.usgs.gov/publications/agricultural-water-use-package-modflow-and-gsflow):
  - Demand-driven and supply-constrained irrigation.
  - Three demand modes: specified demand; a trigger on the ratio of actual to potential ET; or minimizing the gap
    between potential and actual ET (ETDEMAND).
  - SW diversions go through SFR canals to fields. Groundwater supplies or supplements them.
- Input guide: https://water.usgs.gov/ogw/modflow-nwt/MODFLOW-NWT-Guide/agricultural_water_use_ag_pack.html
  - `IRRIGATION_DIVERSION`, `IRRIGATION_WELL` and `SUPPLEMENTAL_WELL` are the options. Supplemental pumping is
    "the difference between the irrigation demand and the surface water diversion", scaled by `FRACSUPMAX`.
  - `TRIGGER` with `IRRPERIODSEG`/`IRRPERIODWELL` sets event length. `ETDEMAND` is the alternative.
  - `PHIRAMP` smooths pumping to zero as a cell dewaters (Newton solver only).
  - `EFF_FACT` is efficiency. `FIELD_FACT` spreads water among cells and sums to 1.
  - `ACCEL` "controls the maximum change in the irrigation diversion or pumped amount between iterations".
- Morway, E.D., Niswonger, R.G., and Triana, E., 2016, *Toward improved simulation of river operations through
  integration with a hydrologic model*: Environmental Modelling & Software 82, 255–274.
  https://doi.org/10.1016/j.envsoft.2016.04.018. MODSIM coupled to MODFLOW with a Picard iteration, implicit and
  mass-conservative. The USGS says information moves between the codes "several times within each time step".

### What to borrow [A]
- **Trigger and event length for small irrigation users.** A small irrigation user (below the reporting
  threshold) can use AG's trigger: irrigate when ETa/ETp from SWAT+ falls below a threshold, for N days. This beats
  a flat monthly rate and needs no extra data.
- **Groundwater fills the gap.** Supplemental pumping = demand − surface delivery is the same groundwater-residual
  rule as FMP. Use one implementation.
- **Damp the feedback.** If a user's demand depends on heads or flows, cap the day-to-day change in its request,
  the way `ACCEL` does across iterations. This avoids oscillation in the lagged daily coupling.

---

## 4. SWAT+ water allocation, decision tables and point sources

### Sources
- Arnold, J.G., Bieger, K., White, M.J., Srinivasan, R., Dunbar, J.A., and Allen, P.M., 2018, *Use of decision
  tables to simulate management in SWAT+*: Water 10(6), 713. https://doi.org/10.3390/w10060713.
  - Decision tables are used for auto-irrigation, with a plant water-stress trigger, and for reservoir releases.
    Grapevine Reservoir releases scored a daily NSE of 0.52 and PBIAS of −1.1%.
- Sánchez-Gómez, A., Arnold, J.G., Bieger, K., Čerkasova, N., Sammons, N.B., Martínez-Pérez, S., and
  Molina-Navarro, E., 2025, *Modelling water management using SWAT+: Application of reservoirs release tables and
  the new water allocation module in a highly managed river basin*: Water Resources Management 39(5), 2357–2399.
  https://doi.org/10.1007/s11269-024-04071-9 (abstract via
  https://ideas.repec.org/a/spr/waterr/v39y2025i5d10.1007_s11269-024-04071-9.html).
  - It is the first published application of the allocation module.
  - Sources met about 73% of irrigation demand and 90% of transfer demand.
  - Adding management cut PBIAS at the outlet by more than 50%.
  - The EGU24-19765 abstract reports 282 irrigation demand objects mapped to 118 sources, and covers transfers and
    wastewater discharges (https://meetingorganizer.copernicus.org/EGU24/EGU24-19765.html).
- Bailey, R.T., Abbas, S., Arnold, J.G., and White, M.J., 2025, *SWAT+MODFLOW: a new hydrologic model for simulating
  surface-subsurface flow in managed watersheds*: Geoscientific Model Development 18, 5681–5697.
  https://doi.org/10.5194/gmd-18-5681-2025.
  - The allocation module moves water among channels, reservoirs, aquifers and "unlimited" sources.
  - With an aquifer source, MODFLOW pumps, from one cell or from all cells connected to the field. Withdrawals are
    limited by what the cell holds.
  - A demand can draw on several sources with an order and a fraction.
  - Canal diversions are negative point sources.
  - The San Joaquin case also had 8 mm/yr of rural and municipal pumping.
- SWAT+ docs (community GitBook built from source):
  - The older layout, `water_allocation.wro`, has a header of `name rule_typ src_obs dmd_obs`.
  - Demand rows are `ob_typ ob_num withdr amount right treat_typ rcv_ob ...`, plus source rows with `frac` and
    `comp` (compensation).
  - Amount is m³/day for muni and mm for HRU. Receiver `lost` means out of basin.
  - Demand can be "irrigation demand from an hru, municipal demand, or demand to transfer to another source object".
  - Pages: https://swatplus.gitbook.io/io-docs/introduction-1/water-allocation/water_allocation.wro (now 404) and
    search snippets of https://swatplus.gitbook.io/docs/user/editor/inputs/water_rights (which now redirects).
  - One doc page called the module "work in progress and not fully functional" in that revision.
- SWAT+ docs, current source (`6f515368`):
  - Allocation is restructured as places of use (POU) with points of diversion (POD) and points of return (POR).
    https://swatplus.gitbook.io/io-docs/introduction-1/water-allocation/place_of_use.wro.md
  - POU types are `irr, cha, res, aqu, wtp, use, wtow, can, orcv`. Each POU has `dtbl_mx` and `rate_max` (the daily
    right or duty) and decision tables for the daily POD and POR fractions.
  - Each POD carries a conveyance (`pipe` or `pump`), `dtbl_min` and `const_min` (minimum level or threshold for
    withdrawal), `dtbl_wdraw`, `ann_max`, `frac` (its share of the POU duty) and `comp` (compensate if duty is unmet).
  - Each POR carries a receiving type (including `hru` and `aqu`), conveyance, a maximum and `frac`.
  - Supporting `.wal` files: `water_treat.wal`, `water_use.wal` (`stor_mx`, `lag_days`, `loss_fr`, effluent
    constituents), `water_tower.wal`, `water_pipe.wal`, `water_canal.wal`, `outside_src.wal`, `outside_rcv.wal` and
    `water_hru_irr.wal` (https://swatplus.gitbook.io/io-docs/introduction-1/water-allocation).
  - The doc warns about reader quirks: a loop exits after the first record in `water_use_read.f90`, and POD and POR
    field positions overwrite each other.
- Point sources and recall:
  - `recall.rec` lists recall objects. `rec_typ` 1 is daily, 2 monthly, 3 yearly. Each object has its own data file.
    https://swatplus.gitbook.io/docs/user/editor/inputs/connections/recall and
    https://docs.swat.tamu.edu/input-reference/recall/
  - Users report that recent builds crash on daily recall after changes to `recall_read.f90` (swatplus Google
    Group, 2026, https://groups.google.com/g/swatplus/c/Fgqs2hHIMcU), and another case where point-source inflow
    loaded but was never used (https://groups.google.com/g/swatplus/c/z7RxhtXawkc).

### Caveats
- **[UNVERIFIED / version drift]** The allocation file format has changed between SWAT+ revisions
  (`water_allocation.wro` versus `place_of_use.wro` and `point_of_diver.wro`). The docs I could read are partly
  community-written from source and flag reader bugs. Pin the SWAT+ revision before mapping Basin Ledger users onto
  it.

### What to borrow [A]
1. **Users outside SWAT+.** Keep municipal and industrial users outside SWAT+'s allocation module, as BMI users.
   Use SWAT+ only as a source and receiver (channel, reservoir, aquifer) through Basin Ledger routes. This avoids
   the module's format churn and reader quirks. Basin Ledger plays the role of the allocation module.
2. **The POU/POD/POR pattern is the right shape:**
   - A user (POU) has a daily duty or right.
   - Several withdrawal points each take a share and carry a minimum-level threshold. That threshold is the same
     idea as MVR THRESHOLD and MAW pump elevation.
   - A compensate flag lets other points cover a shortfall.
   - Several return points each take a fraction, including aquifer and out-of-basin (`orcv` or `lost`).
   - Mirror these fields in the user component's configuration.
3. **`water_use.wal` fields** (`loss_fr`, `lag_days`, `stor_mx`) are a compact daily municipal or industrial user
   model: consumption fraction, return lag and on-site storage. The daily user component should carry the same
   three.
4. **Recall as a fixed-series fallback.** Reported DMR discharges can enter SWAT+ as daily recall point sources
   when a user is "reported, not modeled". Given the reported daily-recall bugs, test the recall path on the pinned
   build, or inject the discharge through Basin Ledger instead.

---

## 5. Allocation models: WEAP, MODSIM, RiverWare, CalSim

### WEAP
- Yates, D., Sieber, J., Purkey, D., and Huber-Lee, A., 2005, *WEAP21—A demand-, priority-, and preference-driven
  water planning model. Part 1: Model characteristics*: Water International 30(4), 487–500. Demand priorities and
  supply preferences are solved by a linear-programming heuristic, step by step.
- WEAP help: https://weap.sei.org/WebHelp/
  - **Annual demand** is Σ (total activity level × water use rate) over the bottom-level branches. **Monthly
    demand** is monthly variation fraction × adjusted annual demand.
  - **Monthly supply requirement** = MonthlyDemand × (1 − ReuseRate) × (1 − DSMSavings) / (1 − LossRate)
    (Demand_Calculations.htm).
  - **Consumption** is demand-site inflow × consumption fraction (Demand_Site_Flows.htm). WEAP's default is 100%
    consumption. A forum answer calls this unrealistic for cities, "as though your city does not produce any
    sewage". A Kenya case used 25% for domestic and 100% for agriculture
    (https://weap21.org/index.asp?action=9&fID=30&read=3338; https://www.weap21.org/downloads/kitui.pdf).
  - **Return flow routing** applies percentages to outflow, meaning supply minus consumption minus reuse, not to
    inflow. The percentages must sum to 100%. Destinations include rivers, groundwater and wastewater treatment
    plants. Release notes record that the convention changed from fraction of inflow to fraction of outflow
    (Return_Flow_Routing.htm; WEAP User Guide).
  - **Allocation.** Priority 1 is allocated before priority 2. Under shortage, WEAP tries to give all demands at
    the same priority the same percentage of their demand. Among equally preferred sources the split is arbitrary
    (Supply_Priority,_Demand_Preferences_and_Allocation_Order.htm).
- WEAP–MODFLOW link (https://weap.sei.org/WebHelp/Linking_to_MODFLOW_Details.htm):
  - Each WEAP step, WEAP writes WEL (demand-site pumping), RCH (return flows and catchment infiltration) and RIV
    (stage), runs MODFLOW for one stress period, and reads heads and cell-by-cell flows. Heads become the next
    step's initial heads.
  - Cells link to demand sites through a shapefile. The "Guess Demand Site Linkages" button picks the nearest
    active cell.
  - A site cannot pump from dry cells. If only some cells are dry, it pumps from the rest.
  - In the step a cell goes dry, WEAP assumes full pumping while MODFLOW assumes none, and the page says both are
    "probably wrong".
  - A setting chooses between "Reapportion pumping" (ignore MODFLOW's PHIRAMP reductions) and "Do not reapportion"
    (pump less, and book unmet demand).
  - There is no iteration within a step.

### MODSIM
- Labadie, J.W., 2007, *MODSIM vs. 8.1: Generalized River Basin Management Decision Support System* (TAMU
  Hydrologic Modeling Inventory form): https://hydrologicmodels.tamu.edu/wp-content/uploads/sites/103/2018/09/MODSIM.pdf
  - It is a minimum-cost network-flow optimization that allocates by water rights, storage contracts and compacts.
  - Nodes include demand nodes ("instream flow (flow-through) demands" and "consumptive demands", each with
    priorities) and groundwater storage nodes.
  - Links carry priority dates, capacities, channel-loss coefficients and "designation of return nodes for channel
    losses".
  - Stream–aquifer interaction uses the Glover model or USGS stream-depletion factors, covering "streamflow depletion
    from pumping and return flows from excess irrigation".
  - Time steps are daily, 5-day, weekly, 10-day or monthly.
- Morway et al. (2016), section 3: the MODSIM–MODFLOW Picard coupling.

### RiverWare
- RiverWare Help 9.3, *Water User object, Diversion and Depletion Request methods*:
  https://riverware.org/HelpSystem/9.3-Help/Objects/waterUser.29.08.html
  - Slots: Diversion Requested and Depletion Requested, Minimum Diversion Request, Maximum Flow Capacity, and
    Minimum and Maximum Efficiency (depletion/diversion).
  - Methods: Input Requests, Input Diversion Requests, Input Depletion Requests, Irrigation Requests (± soil
    moisture), "Population and Regional Requests", Periodic Diversion Request and Reservoir Level Lookup, and
    Specify Scheduled Requests.
  - Rules: diversion is capped at Maximum Flow Capacity. If depletion/diversion exceeds Maximum Efficiency,
    depletion is reset.
  - Shortage is booked as Depletion Shortage and Depletion Schedule Shortage.
  - Return flows "can be split and/or routed". **[UNVERIFIED]** I did not read the separate return-flow section.
  - Users group under Aggregate Diversion Sites (lumped or sequential).

### CalSim 3
- California DWR and USBR CalSim 3 (https://water.ca.gov/Library/Modeling-and-Analysis/Central-Valley-models-and-tools/CalSim-3;
  the page returned 403, and I relied on search snippets and FlowWest's summary at
  https://flowwest.github.io/streamFlowExplorer/articles/calsim_template.html).
  - Users are grouped into "demand units" with similar rights, contracts, sources, soils, land use and
    efficiencies. There are agricultural, urban and refuge units.
  - Self-supplied domestic and industrial groundwater users are lumped into a single demand unit.
  - Return-flow nodes approximate diffuse drain networks.
  - It is written in WRESL/WRESL+.
- **[UNVERIFIED]** I could not confirm CalSim 3's urban return-flow fractions, indoor/outdoor handling, or its
  groundwater coupling details. My understanding is that it runs monthly with a linear-programming solve.

### Municipal indoor and outdoor
- None of the four frameworks has a native indoor/outdoor split that I could verify.
  - WEAP gets one through branches (activity × rate per sub-use) and per-branch consumption.
  - RiverWare has "Population and Regional Requests".
  - **[A]** The data-driven split now available nationally is domestic versus commercial, industrial and
    institutional (CII) deliveries, with daily per-capita estimates (Larsen et al., 2025, section 6).
- **[A]** A Michigan municipal user should model:
  - indoor as a near-constant per-capita base that mostly returns via the WWTP (or septic), and
  - outdoor as the summer excess over the winter base, mostly consumed, with some returning as lawn recharge.
  - The winter-base method is a common practice in the literature. I did not verify a source for it in this
    session.

### What to borrow [A]
1. **Demand.** Use WEAP's demand algebra (activity × rate × monthly or daily shape, then the loss, reuse and DSM
   adjustment to a supply requirement). It is a clear, auditable municipal demand model.
2. **Consumption and returns.** Consumption is a fraction of delivered inflow. Returns are routed as fractions of
   outflow that sum to 1. Carry these per user, and have the coupler check that they sum to 1.
3. **Diversion versus depletion.** RiverWare's distinction (withdrawal versus consumptive use, bounded by
   efficiency) and capacity cap are the minimum a user must report each day.
4. **Shortage under equal priority.** Use WEAP's equal-percentage rule under shortage as the default within one
   priority level, and MODSIM's priority dates where Michigan riparian or permit order matters (rarely).
5. **Dry cells.** WEAP's two choices (reapportion versus pump less and book unmet) should be an explicit,
   documented per-user setting in Basin Ledger, not an accident of which package reduces flow.
6. **A step-lagged link is a known accepted design.** The WEAP–MODFLOW link runs once per step with no iteration.
   Its own docs state the error in the step a cell goes dry. A daily step shrinks that error relative to WEAP's
   usual monthly coupling.

---

## 6. National water-use models (USGS) and national hydrologic models

### USGS Water Mission Area models (2023–2025)
- **Public supply withdrawals.** Alzraiee, A.H., Niswonger, R.G., Luukkonen, C.L., Larsen, J., Martin, D., Herbert,
  D.M., Buchwald, C.A., Dieter, C.A., Miller, L.D., Stewart, J.S., Houston, N., Paulinski, S.R., and Valseth, K.,
  2024, *Next generation public supply water withdrawal estimation for the conterminous United States using machine
  learning and operational frameworks*: Water Resources Research 60, e2023WR036632.
  https://doi.org/10.1029/2023WR036632
  - Machine-learning estimates at water-service-area resolution, monthly and annual, 2000–2020.
  - Per-capita withdrawal ranges about 30–650 gpcd, lognormal and seasonal.
  - Data release ver. 2.0 (Aug 2024): HUC12 and WSA, monthly total, groundwater and surface water in Mgal/d
    (https://www.usgs.gov/data/public-supply-water-use-reanalysis-2000-2020-period-huc12-month-and-year-conterminous-united).
  - Some HUC12s show zero because no WSA was modeled there.
  - The task brief said "Luukkonen et al."; the lead author is Alzraiee and Luukkonen is third author.
- **Public supply deliveries.** Larsen, J., Alzraiee, A.H., Niswonger, R.G., Martin, D., Buchwald, C.A., Dieter,
  C.A., Luukkonen, C.L., Stewart, J.S., Paulinski, S., Miller, L.D., and Houston, N., 2025, *Public supply water
  delivery analysis and estimation for the conterminous United States*: Water Resources Research.
  https://doi.org/10.1029/2024WR039271
  - Delivery data for 2,744 WSAs.
  - Annual deliveries 2010–2020: total, domestic and CII.
  - Daily domestic and CII per-capita estimates for about 18,800 WSAs.
- **Irrigation.** Martin, D.J., Regan, R.S., and others, 2023 (ver. 2.0, Sept 2024), *Irrigation water use
  reanalysis for the 2000–20 period by HUC12, month, and year for the conterminous United States*: USGS data
  release. https://doi.org/10.5066/P9YWR0OJ
  - Consumptive use from SSEBop ET (in OpenET), LANID irrigated lands, and NHM consumptive use, disaggregated to
    HUC12 by area weighting.
  - The companion withdrawals release adds irrigation efficiencies and groundwater/surface-water source fractions
    (https://www.usgs.gov/data/monthly-crop-irrigation-withdrawals-and-efficiencies-huc12-watershed-years-2000-2020-within).
  - The authors caution that withdrawals "may under-estimate" where non-consumptive treatments are significant.
  - Authorship of that release differs between the USGS water-use page (Haynes et al.) and the catalog (Chan and
    Martin). **[UNVERIFIED]** I did not resolve which is correct.
- **Thermoelectric.** Galanter, A.E., and others, 2023, *Thermoelectric-power water use reanalysis for the 2008–2020
  period by power plant, month, and year for the conterminous United States*: USGS data release.
  https://doi.org/10.5066/P9ZE2FVM. Related: Gorman Sanisaca, L.E., and others, 2023, condenser duty estimates,
  https://doi.org/10.5066/P9XG876W. Method paper: Harris, M.A., and others, 2025, *Automating physics-based models to
  estimate thermoelectric-power water use*: Environmental Modelling & Software,
  https://doi.org/10.1016/j.envsoft.2024.106265.
  - Covers 1,360 plants with linked heat and water budgets.
  - Condenser duty is fuel heat not converted to electricity.
  - Evaporation is driven by air temperature, wind, and intake water temperature simulated by the NHM.
  - Withdrawal is what passes through the condenser. Consumption is what evaporates.
  - Monthly, summed to HUC12.
  - Model README: https://water.usgs.gov/nwaa-data/data/water-use/wu-thermoelectric/wu-thermoelectric_README.html
- **Integration (NWAA).** Medalie, L., and others, 2025, *Water use across the conterminous United States, water
  years 2010–20*: USGS Professional Paper 1894-D, https://doi.org/10.3133/pp1894D. Stets, E., and others, 2025,
  *Integrated water availability ... 2010–20*: PP 1894-F, https://doi.org/10.3133/pp1894F. Miller, O.L., and others,
  2024, water-budget results, https://doi.org/10.5066/P1CFYEHO.
  - Consumptive use (public supply, thermoelectric and crop irrigation) is accumulated "upstream plus within" each
    HUC12, monthly, and set against supply from "two physically based hydrologic models"
    (https://water.usgs.gov/nwaa-data/data/integrated-water-availability/iwa-assessment-outputs-conus-2025/consum/consum_iwa-assessment-outputs-conus-2025_README.html).
  - [A] The integration appears to be post-processing: consumptive use is netted against simulated supply rather
    than fed back into the hydrologic model. That means no groundwater depletion timing and no return-flow location.
    **[UNVERIFIED]** The PP 1894-F text returned 403.
- **National Water Model.** Putman, A.L., Longley, P.C., McDonnell, M.C., Reddy, J., Katoski, M., Miller, O.L., and
  Brooks, J.R., 2024, *Isotopic evaluation of the National Water Model reveals missing agricultural irrigation
  contributions to streamflow across the western United States*: HESS 28, 2895–2918.
  https://doi.org/10.5194/hess-28-2895-2024.
  - The NWM "does not include all relevant water fluxes to rivers".
  - Its introduction notes that the NWM does not explicitly remove surface water for irrigation, and does not
    represent irrigation return flows or active reservoir operation.
  - **[UNVERIFIED]** I found nothing on a NextGen water-management module.

### What to borrow [A]
1. **Priors and checks, not daily drivers.** Use these products as priors and checks for users below the reporting
   threshold, never as daily drivers.
   - Downscale monthly HUC12 or WSA public supply to daily with a temperature or ET shape.
   - Use the Larsen et al. (2025) domestic/CII split to separate indoor-like and CII returns.
   - Check the sum of modeled daily users against the monthly HUC12 product.
2. **Thermoelectric method mirrors the cooling user.** The USGS model (heat budget → condenser duty → evaporation
   from meteorology and intake temperature) is the same structure as a `CoolingWaterBmi` user. Its published
   equations (Harris et al., 2025) are a citable basis, and its plant-month estimates are a calibration check for
   any thermoelectric or data-center cooling user in the basin.
3. **Daily coupling fills the national gap.** The national integration nets consumption against supply without
   feedback. A daily coupled user (pumping feeding MF6, returns placed in channels and cells) is the explicit
   improvement, and the plan should say so.

---

## 7. Lake-level augmentation wells in Michigan and Part 307 legal levels

### Law
- MCL 324.30701(i), as amended by 2024 PA 112, effective April 2, 2025
  (https://legislature.mi.gov/documents/mcl/pdf/mcl-324-30701.pdf):
  - "Normal level" means "the target level or levels of the water of an inland lake, around which actual levels
    may fluctuate". It is measured as geodetic elevation(s) "including ranges based on tolerance, operational or
    weather conditions, seasonality".
  - A lake counts as at its normal level while a county or its delegated authority "operates lake level
    infrastructure in a manner ... reasonably intended to maintain a normal level".
  - "Delegated authority" means the county drain commissioner or another designee.
- MCL 324.30708(3) (https://codes.findlaw.com/mi/chapter-324-natural-resources-and-environmental-protection/mi-comp-laws-324-30708/):
  "For the purpose of maintaining the normal level, a delegated authority may drill wells or pump water from another
  source to supply an inland lake with additional water, may lower the level of the lake by pumping water from the
  lake and may purchase power to operate pumps, wells, or other devices installed as part of a normal level project."
  This is the statutory basis for augmentation wells.
- Process: a county board petitions circuit court, the court sets the level (it may vary seasonally) and confirms a
  special assessment district, and the delegated authority maintains the level and assesses costs (MSU Extension,
  *Establishing a legal lake level on your inland lake, Part 2*,
  https://www.canr.msu.edu/news/establishing_a_legal_lake_level_on_your_inland_lake_part_2; Allegan County Drain
  Office, https://allegancounty.org/departments/drain-office/lake-levels-improvements).
- Permitting:
  - MSU Extension (*Lake augmentation – a solution to low inland lake levels?* Parts 1 and 2, ca. 2013–2014;
    https://www.canr.msu.edu/news/lake_augmentation_a_solution_to_low_inland_lake_levels_part_1) quotes the state
    definition: augmentation supplements a lake by pumping from another surface source or groundwater, via a well or
    series of wells.
  - Ecological effects fall under Part 301. Most projects are large-quantity withdrawals and so go through the Water
    Withdrawal Assessment Process under Part 327.
  - I could not open the MSU pages directly; this comes from search snippets.
  - A local news report says DEQ once decided to stop requiring permits for augmentation wells that hold "ordinary"
    levels (https://lakeorionreview.com/?p=16240, now 404). **[UNVERIFIED]**

### A SW Michigan example
- MDEQ Water Resources Division, 2019, Permit WRP015489 v.1, issued to Charter Township of Texas, Kalamazoo County,
  March 29, 2019
  (https://www.texastownship.org/DocumentCenter/View/263/MDEQ-Permit-Corrected-05-16-2019-PDF):
  - Eagle Lake and Crooked Lake have **augmentation wells**. During the 2019 high water, the permit required that
    "the permittee shall not operate the augmentation wells on Eagle and Crooked lakes while this permit is valid"
    (except for maintenance discharges).
  - It also authorized flood-relief pumping out of the lakes:
    - up to 1,000 gpm for the first week, then up to 2,000 gpm;
    - target drawdown elevations of 899.80 ft (Eagle) and 895.00 ft (Crooked), with pumping only to hold the target
      once within 0.10 ft;
    - cessation triggers on downstream culvert stages and on USGS gauges 04106500 (Portage Creek, 200 cfs) and
      04106000 (Kalamazoo River at Comstock, 3,100 cfs);
    - a 2-day rest after 13 consecutive pumping days;
    - daily logs of lake stage, pump rate, start and stop times, and rainfall.
  - [A] This is exactly a level-triggered, rule-constrained daily user with on/off hysteresis, downstream-flow
    constraints and a daily log. It is a strong template for a lake-level user component.

### How augmentation operates and its groundwater effect
- **[UNVERIFIED]** I found no Michigan-specific study quantifying augmentation-well effects on groundwater, nearby
  wells or lake leakage. MSU Extension notes concerns but gives no numbers.
- USGS Upper Midwest work classifies lake susceptibility to groundwater withdrawals. It notes that documenting
  pumping impacts is hard because paired lake and groundwater data are rare (USGS Powell Center, *Assessing the
  susceptibility of lakes to groundwater withdrawals in the Upper Midwest*,
  https://www.usgs.gov/centers/john-wesley-powell-center-for-analysis-and-synthesis/science/assessing-susceptibility-lakes).
- The best-studied analog is in Florida:
  - Metz, P.A., and Sacks, L.A., 2002, *Comparison of the hydrogeology and water quality of a ground-water augmented
    lake with two non-augmented lakes in northwest Hillsborough County, Florida*: USGS WRIR 02-4032.
    https://doi.org/10.3133/wri024032
    - Round Lake was augmented for 30+ years, which held it about 2–3 ft above the adjacent water table.
    - Isotopes showed the augmentation well's water was **59–73% recirculated lake water**, and nearby wells held up
      to 100% lake leakage.
    - Groundwater outflow was more than 10× that of the non-augmented lakes.
  - Yager, R.M., and Metz, P.A., 2004, *Simulated effects of ground-water augmentation on the hydrology of Round and
    Halfmoon Lakes*: USGS WRIR 03-4322. https://doi.org/10.3133/wri034322
    - MODFLOW plus UCODE, with daily LEACHM recharge aggregated monthly.
    - The augmentation needed to hold the guidance stage was about 33,850 ft³/d (about 26 in./month over the lake)
      at Round Lake, against 1,330–10,000 ft³/d at Halfmoon Lake.
    - Lake leakage plumes reached 250–400 ft into the surficial aquifer.
- [A] Operation: the statute frames augmentation as pumping "for the purpose of maintaining the normal level", and
  the permit example uses stage-triggered on/off control. So the component should model pumping as on when stage is
  below the lower band and off when above the upper band, limited by pump capacity, season and permit conditions.
  Most of the pumped water may leak back to the aquifer, which is the recirculation the Florida isotopes showed.
  Only coupled simulation (MAW or WEL plus LAK in MF6) captures that loop. A fixed reported withdrawal does not.

### What to borrow [A]
- **Model a legal-level lake as a user.** Give it:
  - a target band (normal level ± tolerance, seasonal),
  - a source (MAW well, or a surface source),
  - a receiver (LAK `INFLOW` or MVR to LAK),
  - an on/off rule with hysteresis (like MAW `SHUT_OFF min/max`), a capacity, and permit constraints (seasonal
    limits, downstream-flow vetoes, maximum consecutive days),
  - a daily log of stage, rate and run hours.
- **Inventory the lakes.** Find every lake in a study basin with a Part 307 normal level and every augmentation well
  (county drain office lists; EGLE Part 327 registrations) as part of the "all existing users" inventory.

---

## 8. Value of daily coupled user feedbacks versus fixed reported pumping

### Sources
- Barlow, P.M., and Leake, S.A., 2012, *Streamflow depletion by wells—Understanding and managing the effects of
  groundwater pumping on streamflow*: USGS Circular 1376, 84 p. https://doi.org/10.3133/cir1376
  - Timing depends on geology, dimensions and properties. Depletion can show within days for wells near streams and
    take decades for distant wells.
  - "Time to depletion-dominated supply" is when 50% of pumping comes from depletion.
  - Numerical models are "the most robust approach for determining the rates, locations, and timing of streamflow
    depletion".
  - The table of contents includes "Variable and cyclic pumping effects" and "Depletion after pumping stops".
  - **[UNVERIFIED in this session]** My recollection is that the cyclic-pumping section shows the seasonal swing in
    depletion is damped and lagged with distance from the stream, and that depletion continues after pumping stops.
    The PDF was too large to fetch and the USGS host returned 403. Confirm the page numbers before citing.
- Zipper, S., Farmer, W.H., Brookfield, A.E., Ajami, H., Reeves, H.W., Wardropper, C., Hammond, J.C., Gleeson, T.,
  and Deines, J.M., 2022, *Quantifying streamflow depletion from groundwater pumping: A practical review of past and
  emerging approaches for water management*: JAWRA. https://doi.org/10.1111/1752-1688.12998. It compares analytical,
  numerical and statistical methods, and names numerical models as the most widely used and most process-complete.
- Zipper, S., and 15 others, 2024, *Streamflow depletion caused by groundwater pumping: Fundamental research
  priorities for management-relevant science*: Water Resources Research.
  https://doi.org/10.1029/2023WR035727
  - Notes "lags between when pumping occurs and when streamflow is affected".
  - Depletion must be measured against a counterfactual.
  - Calls for coupled model development and tying depletion to effects on water users.
- Condon, L.E., and Maxwell, R.M., 2014, *Feedbacks between managed irrigation and water availability: Diagnosing
  temporal and spatial patterns using an integrated hydrologic model*: Water Resources Research 50(3), 2600–2616.
  https://doi.org/10.1002/2013WR014868
  - Soil-moisture-driven, groundwater-fed irrigation shows feedbacks between demand and water-table depth within a
    critical depth range.
  - A related search snippet says groundwater-fed irrigation "amplifies the annual streamflow cycle while dampening
    longer-term cyclical behavior". **[UNVERIFIED]** That snippet's attribution, whether to this paper or to a
    companion paper, was not confirmed.
- Morway et al., 2016 (section 3). Coupling river operations with groundwater improves GW–SW interaction in
  conjunctive-use operations.
- Sánchez-Gómez et al., 2025 (section 4). Adding management (demands, transfers, reservoir rules) to SWAT+ cut
  outlet PBIAS by more than 50%.
- Larsen et al., 2024 (API-Ag) and Niswonger, 2020 (AG). Demand-driven, supply-constrained pumping responds to
  simulated ET and availability rather than fixed schedules.
- WEAP MODFLOW-link docs (section 5) show a concrete feedback that fixed pumping misses. When a cell dries, the
  specified rate is either physically impossible or must be re-booked as unmet demand.
- Bastani, M., and Harter, T., 2020, *Effects of upscaling temporal resolution of groundwater flow and transport
  boundary conditions on the performance of a nitrate-transport model at the regional management scale*:
  Hydrogeology Journal. https://doi.org/10.1007/s10040-020-02133-x. Annual-averaged stresses were an acceptable
  substitute for monthly stresses for regional nitrate. This is a counterpoint: temporal detail does not always
  matter for slow, regional answers.

### Gap
- **[UNVERIFIED / not found]** I found no study that directly compares daily-coupled demand-responsive pumping
  against fixed reported pumping (annual or monthly) for simulated streamflow-depletion timing in a
  humid-Midwest basin. The case for daily coupling rests on:
  - first principles and Barlow and Leake's timing results,
  - the integrated-model feedback papers (Condon and Maxwell, 2014; Niswonger, 2020; Larsen et al., 2024),
  - management-inclusion improvements (Sánchez-Gómez et al., 2025),
  - not on a head-to-head benchmark.
- [A] The plan could produce that benchmark itself: run each basin with (a) reported annual or monthly pumping
  spread evenly, (b) reported pumping with a daily shape, and (c) the daily coupled users. Then compare low-flow
  depletion at the gauges.

### Where daily feedback should matter most [A]
1. Wells near streams or lakes, where depletion lag is days to weeks. Seasonal irrigation and summer municipal
   peaks there hit late-summer baseflow directly.
2. Users whose behavior responds to state:
   - augmentation wells (stage-triggered),
   - irrigation (ET or soil-moisture triggered),
   - wells that lose yield as heads fall,
   - users curtailed by low-flow rules.
3. Return-flow placement and timing: WWTP outfalls in channels versus septic returns to cells, and lagged lawn
   recharge.
4. Shortage accounting: a fixed reported rate cannot reveal that a source would have run short in a drought
   scenario.
5. Where wells are far from streams and the question is long-term, monthly or annual pumping is probably
   adequate. Bastani and Harter (2020) is the analog.

---

## Cross-cutting design checklist for a daily user component [A]
Drawn from all of the above:
1. **Request.** Post demand as a requested withdrawal, by source, per day: activity × rate × daily shape, divided by
   (1 − loss), as in WEAP; or ET-driven, as in FMP and AG.
2. **Sources.** List ordered sources, each with a share and a threshold. Use MVR rule semantics (FACTOR, EXCESS,
   THRESHOLD, UPTO) and SWAT+ POD `frac`, `const_min` and `comp`. Groundwater is the residual (FMP, AG).
3. **Physical limit.** MF6 enforces it (AUTO_FLOW_REDUCE or MAW RATE_SCALING, logged to CSV). The user reads back
   the actual rate and books the shortfall.
4. **Shortage policy.** Make it explicit per user: external supply ("zero scenario"), deficit, equal-percentage
   within priority, or curtail by rule.
5. **Consumption.** Book it as a fraction of delivered water (WEAP; RiverWare efficiency bounds; SWAT+ `loss_fr`).
6. **Returns.** Route them as fractions of outflow summing to 1 (WEAP; SWAT+ POR), each to a real channel, cell, lake
   or out-of-basin sink. Include an optional lag (SWAT+ `lag_days`).
7. **Daily log.** Record requested, delivered by source, shortfall, consumed, and returned by destination. Basin
   Ledger checks the balance.
8. **Lake-level users** use a stage band with hysteresis, capacity, season and downstream vetoes (the Texas Township
   permit; MCL 324.30708(3)).
9. **Damping.** Limit day-to-day request changes for state-responsive users (AG `ACCEL`).
10. **Within-step iteration.** Reserve it (XMI `iteration_start`) for the few users that need it.
