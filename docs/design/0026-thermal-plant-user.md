# 0026: A thermal power plant as a water user, with its heat and water tied

Status: **built Dec 3, 2026, on branch `thermal-plant-user`; not pushed, not released.** Andrew's follow-ups the same day: the balance wins over published factors (done), the lake's double count (fixed), the campus heat equation (closed). Dec 4: tier 1 takes the balance's values (decision 6, (a)), with Macknick et al. as a reference check that never changes a number; model 1.18's cell runs carry the new grid figures. This is round P2 of Basin Ledger's power design
(`basinledger/docs/power-and-grid.md`, sections "2. A thermal plant water user", "The heat ledger" and "Rounds"; branch `power-grid-design`,
88b78ee). P2 doesn't depend on P1 (`pypsa-bmi`), so it goes first. Every number cites a source or is marked [A].

Decisions for Andrew are at the end.

## Why

Basin Ledger's grid slot (P3) needs a water user whose generation is set from outside, by the grid's dispatch. That user withdraws,
consumes and returns water with its heat. In return, the water decides how much the user can generate in the next window.

On Dec 3 the power design gained a `heat:` ledger tying grid electricity, rejected heat and evaporation together. So this plant has to close
an energy balance and a water balance every step, and tests have to hold the two together.

Andrew's points (Dec 3) say the two balances are connected both ways:
- the weather sets a tower's split between evaporation and warm air;
- warm cooling water costs efficiency;
- water limits power.

## What it is

`waterledger_models.thermal`:
- `physics`: one step, as plain functions;
- `bmi.ThermalPlantBmi`: the component, BMI 2.0 with `get_state`/`set_state`.

| | |
|---|---|
| Technologies | steam (coal, gas, oil, nuclear), combined cycle, combustion turbine, engine (gas or oil) |
| Cooling | once-through, tower, pond, dry. A combustion turbine has none; an engine's jacket water goes to radiators or a tower |
| In | `power_plant__electric_power` (the dispatch, MW), the intake's flow and temperature, air temperature and humidity, wind; limits on withdrawal and consumption, and a discharge temperature permit |
| Out | withdrawal, consumption, evaporation, return, return temperature, the outfall's temperature, the pond's volume; output, **curtailment** and **derating** as separate outputs; `power_plant__available_capacity_fraction` and the same before water limits; fuel heat, and heat to water (sensible and latent), to air and up the stack |

The variables and their units are in the component's docstring. Names not used by an earlier component are [A: name].

## The two balances, every step

    energy   fuel heat (HHV) = electricity + sensible heat to water + latent heat to water + heat to air + stack and other losses
    water    withdrawal + gain = consumption + return + change in storage
    power    dispatch = output + curtailed + derated

- Electricity is net output, which is what the grid books. The auxiliary load ends as heat in the plant and is booked to air [A].
- Non-cooling consumption (scrubbers, boiler makeup) is evaporated by the flue gas, so its heat is inside the stack term.
- Storage is a pond's volume. The other coolings carry no storage.

**The ties** are held by tests every step, on every plant, over varied hours with limits binding:

    latent heat    = evaporation x 1000 kg m-3 x L(T_water),  L(T) = 2.501 - 2.361e-3 T MJ kg-1 (FAO-56 Annex 3 Eq. 3-1)
    sensible heat  = 1000 x 4186 x (return x (T_return - T_intake) + storage change x (T_pond - T_intake))

ρ and c_p are Basin Ledger's (`temperature.RHO_C`) and `once_through`'s, so the sensible heat is the same heat the reach heat balance
receives. T_water is:
- the tower fill's mean water temperature (wet-bulb + approach + range/2) [A];
- the natural water's temperature for once-through, where USGS linearizes;
- the pond's temperature for a pond.

## Each step

1. **Air side.** Turbines, combined cycles and engines lose capacity and efficiency as the air warms. These are `gas.physics`' relations
   from design 0014 (EPA CHP Catalog; Sathaye et al. 2011; Meng and Sanders 2019). Steam boilers don't [A].
2. **Warm cooling water costs efficiency.** Efficiency falls by β (relative) per K that the condenser's cooling medium is above its design
   temperature. The medium depends on the cooling:
   - once-through: the intake;
   - pond: the pond;
   - tower: the cold water (wet-bulb + approach);
   - dry: the air.

   Below design, the gain stops 10 K down, where the last stage chokes [A].
   - β = 0.45% per K for nuclear (Durmayaz and Sogut 2006; Attia 2015: 0.444% of output per C at fixed reactor heat, 15-30 C).
   - β = 0.25% per K for fossil steam [A, within Henry and Pratson 2016's measured 0.05-0.11 percentage points per C on once-through units,
     as Meng and Sanders 2019 report it].

   β applies to the steam share of output:
   - all of a steam plant's output;
   - the bottoming cycle of a combined cycle on once-through or pond cooling (263 of 740 MW, NETL B31A).

   A combined cycle on a tower or dry cooling gets no second term: its condenser follows the air, and Sathaye's wet and dry derates already
   carry that.

   One term has both effects. At part load the plant burns more fuel per MWh and rejects more heat. At full fuel it makes less.
3. **Fuel and heat.**
   - fuel = net × heat rate / the efficiency factor. Heat rates are the fleet's 2024 operating rates by prime mover and fuel (EIA-923;
     "The balance against tier 1's factors" below).
   - Stack and other losses are a share of fuel:
     - steam: 1 − boiler efficiency + 2% equipment loss (USGS SIR 2013-5188 Table 3 and Eq. 2): coal 0.13, gas 0.16, oil 0.128, nuclear 0.02;
     - combined cycle: NETL B31A's 0.166.
   - Auxiliary load is a share of gross: coal 5.45% (NETL B11A), combined cycle 1.84% (B31A), the rest [A].
   - The condenser gets what remains.
4. **Cooling.**
   - **Tower.** The weather sets the latent share (below), and evaporation follows from it. Blowdown holds the cycles of concentration,
     drift is a share of the circulating flow, and blowdown returns at the cold water's temperature.
   - **Once-through.**
     - The pumps hold the design rise as far as they and the river allow. Past that the rise grows, up to the permit or 1.5 times the
       design rise [A].
     - A share of the heat evaporates downstream, by the linearized surface balance USGS uses (SIR 2013-5188 Eqs. 10-20; Ward's wind
       function, as `once_through`). It is booked at the plant, as tier 1 and USGS book it, and the return carries the rest.
     - The outfall's temperature is reported apart. It is what a permit reads.
   - **Pond.**
     - The pond sits above its natural temperature (the intake's [A]) by heat / (surface coefficient × area), with the same linearized
       balance.
     - Makeup replaces evaporation and blowdown and refills the pond.
     - Under a limit, blowdown gives way first, then the pond draws down to 30% of its volume (design 0024's order and default).
     - Only the plant's forced evaporation is booked. See decision 3.
   - **Dry.**
     - All the heat goes to air.
     - At the turbine's back-pressure alarm (7.0 inHgA, about 63.7 C; EPRI 1007688 pp. 3-3, 3-4), the condenser rejects only
       (63.7 − dry-bulb) / 25 K of its design heat. The 25 K design ITD is from Maulbetsch and DiFilippo 2006, p. 14.
   - Non-cooling water is 66.7 gal/MWh for coal: FGD 57.5 and boiler makeup 9.2 (NETL Baseline Rev. 4a, Exhibit 4-24, B11A). It is 0
     for the others.
5. **Water limits power.**
   - The limits are:
     - a cap on withdrawal or on consumption;
     - a share of the river's flow;
     - the circulating pumps;
     - a discharge temperature permit [A];
     - a permitted rise.
   - Together they cap the heat the water can take.
   - The output that heat allows is found on the energy balance itself, by bisection on output. It is not a separate fudge.
   - Dispatch above it is **curtailment**, reported apart from **derating**. Derating is dispatch above what the air, the efficiency term
     and dry cooling's back pressure allow.
   - `available_capacity_fraction` is what the plant could make this step with every limit in. It is the input the grid's next window
     needs.

### The weather sets a tower's split

- The air enters at the dry-bulb and humidity and leaves saturated. This is Merkel's assumption, and the Leung and Moore balance USGS uses
  (SIR 2013-5188 Eq. 8).
- Its enthalpy rises by L/G × c_p,w × range, with L/G 1.2 and range 10 K [A].
- The latent share is (w_out − w_in) × h_fg / (h_out − h_in). Evaporation is that share of the heat over ρ L(T_water).
- Hot, dry air leaves more of the heat to evaporate, and humid air less.
- In hot, very dry air the share passes 1: the air is cooled, gives heat to the water, and heat to air is negative. The energy balance
  still closes.
- At 60% RH, where Rutberg's dry-bulb relation was fitted (the one the package's other towers use; USGS SIR 2013-5188 Eq. 9), the share runs
  0.03-0.08 below Rutberg's from 10 to 35 C. Rutberg's fit was for 40 C water coming in (Rutberg 2012 thesis, Fig. 13a). A test holds the
  gap.

## Predictions and results

Predictions were written before building, in the shared notes, `p2-predictions.md`.

| Piece | Predicted | Result |
|---|---|---|
| Weather sets the split | hotter or drier: more evaporation, less heat to air; humid: the reverse; share past 1 in hot dry air | **As predicted.** Nuclear tower (numbers since Dec 3's fleet heat rates, nothing solved): 0.74 at 15 C/60%, 0.87 at 30 C/60%, 0.80 at 30 C/90%, 0.95 at 30 C/30%, and 1.07 at 38 C/20%; past 1 the air gives heat to the water (a test at 40 C/15%). Consumption runs 408-888 gal/MWh from 0 C/80% to 38 C/20%. Against Rutberg the scratch estimate was "within 0.05"; the built relation runs 0.03-0.08 below it (the exit air's latent heat at its temperature; Rutberg's hot inlet water). |
| Warm water costs efficiency | lower efficiency, more fuel and heat per MWh, less capacity; small against a tower's split | **Direction as predicted; size not.** Nuclear once-through from 15 to 25 C intake: efficiency 0.955, heat to water per MWh 1.96 → 2.10, capacity 1000 → 955 MW, booked as derating. On a nuclear tower at 450 MW from 15 to 30 C at 60% RH, the split adds 108 gal/MWh and the efficiency term 67 more (567 → 675 → 742). The efficiency term isn't small: it is about 60% of the split's effect (decision 2). |
| Water limits power | river, caps and permit cut capacity; once-through falls to zero at the permit; a tower cap binds harder on hot dry hours | **As predicted.** Half the river flow at the bound rise gives half the output. Capacity reaches 0 at the permit temperature. Under a consumption cap a tower makes less on a hot dry hour than a mild one. A pond draws down to 30% under a limit, then curtails. |
| The two compound | capacity falls faster than either alone | **As predicted.** Nuclear once-through under a 32 C permit: 653 MW at 25 C and 365 at 28 C, against 700 and 400 with the efficiency held. |
| van Vliet's curve | reproduced with the efficiency term off; lower with it on | **As predicted, exactly.** With β = 0, unlimited pumps and the design rise out of the way, available capacity equals van Vliet et al.'s Eq. 3b to 1e-9. With β on, it is lower. |
| Factor parity | holds; coal towers may need non-cooling water the heat can't drive | **Held by construction at first, with 15 of 24 tier-1 cases needing a term outside its plausible range.** Andrew decided the balance wins (Dec 3): parity is now a reported comparison. See "The balance against tier 1's factors". |
| Campus models | latent tie within 1%; electricity ≠ heat by the outside air; the lake counted twice | **As predicted, with one more**: in freezing hours, towers are 3% off. See "Across the models". |

## How the derating curves relate, so nothing is counted twice

Design 0008 part 3 named two curves, van Vliet et al. 2012 and Miara et al. 2017. Both are the water-limit term plus, in Miara's case, an
efficiency term. Here they are explicit, and separate.

- **van Vliet et al. 2012** (SI Eqs. 3a-4b, after Koch and Vögele 2009). Usable capacity for once-through is
  `min(γQ, q) ρ c_p D / [(1−η)/η (1−α)]`, with D = min(T_max − T_w, ΔT_max). That is item 5's once-through limit with the efficiency
  fixed. `physics.van_vliet_once_through` implements it, and a test holds that the plant gives the same capacity with β = 0.
  - Their tower form multiplies in (1−β) (heat to air), ω (a weather correction) and EZ (blowdown). Here those are the explicit air-side
    split, the weather, and the cycles of concentration. None of their parameters is used beside them.
  - They hold the efficiency fixed, apart from a step to λ = 0.9 below half capacity (2016 SI). This model has the efficiency term instead.
    No value of α, β, ω, EZ or γ is printed in the supplements read, so none is borrowed.
- **Miara et al. 2017** (TP2M, SI). Their efficiency loss is quadratic in the condenser inlet temperature, applied above 20 C:
  X1 = 0.0165, X2 = 0.1604, T_A = 10 C, in percent as read. Their inlet is the river, the wet-bulb + 5.55 C, or the air + 12 C ITD.
  - It is steeper than β: 5.5% at 24 C against 4.1% (nuclear) and 2.3% (fossil) from a 15 C design here, and 11.5% at 32 C against
    7.7% and 4.3%.
  - `physics.miara_efficiency_loss` is there for comparison, and the tower approach here is theirs. It is not stacked on β: the plant
    uses one efficiency term.
  - Their once-through permit (Q_a) and the 70% withdrawal cap are item 5's limits. `max_river_share` is 1 by default [A] and can be
    set to their 0.7.
- **Derating vs curtailment.** Derating is what the air and the efficiency take. Curtailment is what a water limit takes. Each is its own
  output, and the dispatch is their sum with the output. The available capacity for the next window has both in. The capacity before
  water limits is reported beside it, so a reader can split them.

## The balance against tier 1's factors (Andrew, Dec 3: the balance wins)

Built first with one term per role solved to meet tier 1's factor at the design point, 15 of 24 cases needed a term outside its plausible
range. Andrew decided (Dec 3) that the balance wins over the published factors. So nothing is solved: the plant runs on the fleet's real
efficiency and its sourced physics, and its water per MWh at the design point is reported beside the factor, with the gap and its likely
reason. `physics.tier1_comparison()` gives the table, `docs/methods/heat_ledger/tier1_comparison.py` writes it to `tier1_comparison.csv` with
the reasons in full, and a test holds the plant to it.

**Fleet efficiency.** Heat rates are the fleet's 2024 average operating rates by prime mover and fuel: fuel for electricity over net
generation, EIA-923 Page 1, utilities and independent producers without combined heat and power, which is the basis of EIA's Electric Power
Annual Table 8.1 (`docs/methods/heat_ledger/fleet_heat_rates.py`). By fuel they come within 2% of Table 8.1's 2023 values (coal 10,777 against
10,745; gas 7,754 against 7,721; nuclear 10,445 against 10,452). EIA publishes no operating rate by prime mover, so this is computed. The
rate is the fleet's as run, part load included, and the plant takes it as its full-load rate [A].

| Btu/kWh | Steam coal | Steam gas | Steam oil | Nuclear | CC gas | CC oil | CT gas | CT oil | Engine gas | Engine oil |
|---|---|---|---|---|---|---|---|---|---|---|
| Fleet, operating, 2024 (now) | 10,775 | 11,103 | 11,421 | 10,445 | 7,168 | 8,638 | 11,352 | 13,544 | 9,394 | 10,227 |
| Tested, EPA Table 8.2, 2023 (before) | 10,020 | 10,285 | 10,314 | 10,452 | 7,549 | 9,696 | 11,010 | 13,088 | 8,900 | 10,506 |

The combined cycle on oil rests on 1.4 TWh. Coal's non-cooling water (66.7 gal/MWh, NETL B11A) now goes with every coal plant, dry ones too:
it was left off dry cooling only so the dry term could be solved.

**Predicted, then run** (shared notes, `p2b-predictions.md`):
- Heat rates: coal up 5-8% (**+7.5%**), gas steam up 10-25% (**+8%**), oil steam up 20-40% (**+11%**), combustion turbine up 3-8% (**+3%**),
  nuclear unchanged (**−0.1%**). Combined cycle up 1-3%: **wrong direction, −5%**. The tested average weights every unit's capacity; the
  operating rate weights generation, which the newest, most efficient units carry. Engines "about the same": **+6%**.
- Water per MWh moves with the condenser heat: coal **+11%** (predicted +11%), gas steam **+13%** (predicted +20-40%), nuclear **0**, combined
  cycle **−11%** (predicted +3%).
- Towers: the gap to tier 1 shrinks for coal (500 → 556 against 687) and gas steam (435 → 493 against 826), as predicted. The combined cycle
  tower now agrees (240 → 213 against 205); predicted to stay above.
- Once-through: the balance's consumption was already above tier 1's, and the gap grows for coal and gas steam, as predicted.

At the design point (ISO air, 15 C / 60%; intake 15 C; 10 mph; full load), gal/MWh:

| Plant | Cooling | Consumed: balance / factor (gap) | Withdrawn: balance / factor (gap) | Likely reason |
|---|---|---|---|---|
| coal steam | once-through | 411 / 250 (+64%) | 38,454 / 36,350 (+6%) | downstream evaporation left out of reports |
| coal steam | tower | 556 / 687 (-19%) | 690 / 1,005 (-31%) | within the heat (share 0.94 meets it); above Macknick's own subcritical and supercritical rows |
| coal steam | pond | 413 / 545 (-24%) | 529 / 12,225 (-96%); circulation 38,388 | natural evaporation in the factor; withdrawal mixes makeup and circulation |
| coal steam | dry | 67 / 2 (+3235%) | 67 / 2 (+3235%) | NGCC's dry row copied [A]; coal's scrubber water in the balance |
| gas steam | once-through | 347 / 240 (+45%) | 38,677 / 35,000 (+10%) | downstream evaporation left out of reports |
| gas steam | tower | 493 / 826 (-40%) | 628 / 1,203 (-48%) | **beyond the heat**: needs a latent share of 1.24 |
| gas steam | pond | 349 / 545 (-36%) | 466 / 12,225 (-96%); circulation 38,677 | natural evaporation in the factor; withdrawal mixes makeup and circulation |
| gas steam | dry | 0 / 2 (-100%) | 0 / 2 (-100%) | NGCC's dry row copied [A] |
| oil steam | once-through | 385 / 240 (+60%) | 42,889 / 35,000 (+22%) | downstream evaporation left out of reports |
| oil steam | tower | 547 / 826 (-34%) | 696 / 1,203 (-42%) | **beyond the heat** (gas steam's row) |
| oil steam | pond | 388 / 545 (-29%) | 517 / 12,225 (-96%); circulation 42,889 | natural evaporation in the factor; withdrawal mixes makeup and circulation |
| oil steam | dry | 0 / 2 (-100%) | 0 / 2 (-100%) | NGCC's dry row copied [A] |
| nuclear | once-through | 399 / 269 (+48%) | 44,489 / 44,350 (+0%) | downstream evaporation left out of reports |
| nuclear | tower | 567 / 672 (-16%) | 722 / 1,101 (-34%) | within the heat (share 0.88): warmer, drier sites than ISO |
| nuclear | pond | 402 / 610 (-34%) | 536 / 7,050 (-92%); circulation 44,489 | natural evaporation in the factor; withdrawal mixes makeup and circulation |
| nuclear | dry | 0 / 2 (-100%) | 0 / 2 (-100%) | NGCC's dry row copied [A] |
| combined cycle, gas | once-through | 150 / 100 (+50%) | 16,681 / 11,380 (+47%) | downstream evaporation left out of reports; withdrawal implies a 15 K rise |
| combined cycle, gas | tower | 213 / 205 (+4%) | 271 / 255 (+6%) | agrees |
| combined cycle, gas | pond | 150 / 240 (-37%) | 200 / 5,950 (-97%); circulation 16,681 | natural evaporation in the factor; withdrawal mixes makeup and circulation |
| combined cycle, gas | dry | 0 / 2 (-100%) | 0 / 2 (-100%) | NGCC's dry row copied [A] |
| combined cycle, oil | once-through | 223 / 100 (+123%) | 24,849 / 11,380 (+118%) | downstream evaporation left out of reports |
| combined cycle, oil | tower | 317 / 205 (+55%) | 403 / 255 (+58%) | oil CC on the gas row; 1.4 TWh heat rate |
| combined cycle, oil | pond | 224 / 240 (-7%) | 299 / 5,950 (-95%); circulation 24,849 | natural evaporation in the factor; withdrawal mixes makeup and circulation |
| combined cycle, oil | dry | 0 / 2 (-100%) | 0 / 2 (-100%) | NGCC's dry row copied [A] |

What this says:
- **One published factor breaks the energy balance**: the gas steam tower (and oil steam, which tier 1 maps to it). 826 gal/MWh needs a latent
  share of 1.24 at ISO: more evaporation than the condenser heat at the fleet's heat rate drives. The coal tower factor no longer breaks it
  at the fleet heat rate (share 0.94 against 1.06 at the tested rate), though it still sits well above Macknick's own subcritical (479) and
  supercritical (493) rows.
- **The others are inside the heat**, and differ for reasons of accounting: ponds' factors count natural evaporation; once-through factors
  come from reports that often leave out downstream evaporation; tower withdrawals reflect lower cycles than 4.5.
- Tier 1 itself uses these factors only where a plant's report is flagged or missing, and for the bottom-up range and the coal and nuclear
  options (`states.py`, `fuels.py`). Step 2 (below) checks tier 1's own numbers against the balance.

## Tier 1 against the balance (Andrew's step 2, Dec 3; decided Dec 4: the balance's values)

Andrew asked whether tier 1's grid component (design 0008) breaks the energy balance at fleet heat rates, and if so for a fix that makes
tier 1 and tier 2 agree. **It does.** Andrew chose (a) on Dec 4: the balance's values everywhere the balance has the row, with Macknick et
al. kept as a reference check (next section), never as a source and never fitted to.

- **Where it broke.** 102 of 1,944 balancing authority × fuel × month factors in `ba_fuel_water_2024.csv` were above the most the fuel's
  condenser heat can evaporate (a latent share of 1 at ISO, the fleet's heat rate). Under them are plant reports: 57 tower and once-through
  plants report more consumption than all their condenser heat could evaporate at their own 2024 operating heat rate, 154 billion gallons
  against about 67 billion possible. Once-through reports of 3-4% of withdrawal are meter differences, not evaporation. Of the published
  factors, only the gas steam tower (826) is beyond the heat.
- **The fix.** A flag, `cons>heat`, on those plants (`thermal.physics.heat_limit`; ponds aren't checked, since their consumption counts
  natural evaporation, Nov 26), filled as the other flags are, in 2024 and in the 2022 and 2023 years the update uses. The limit has
  headroom: the hottest, driest U.S. annual climate gives a tower share of 0.88.
- **What fills (`docs/methods/power_water/states.py` `factor`).** The balance's design-point values for coal, gas steam, nuclear and combined
  cycle plants on towers, once-through and dry cooling: every flagged report, the non-reporters' fill and the coal and nuclear options.
  Ponds, biomass and solar thermal keep Macknick's medians: the balance has no row for biomass or solar thermal, and a pond's full value
  counts its natural evaporation, which needs each pond's own area (EIA-860 reports it; not built). National plant consumption −4.1%.
  State mix consumed, snapshot states: AZ −6%, GA −15%, IL +2%, IN −14%, MI +10%, MN −32%, NY +16%, OH −11%, PA −4%, TX −6%, VA +6%,
  WI +19%; withdrawal moves under 1%. The coal and nuclear options move −16 to −19% on towers (withdrawal −29 to −34%, from the balance's
  assumed 4.5 cycles) and +48 to +64% once-through (zero-consumption plants filled at USGS forced evaporation, 15 C and 10 mph [A], instead
  of Macknick's 250-269). Every state's before and after is in the methods log (Dec 4) and `docs/methods/power_water/balance_before_after.csv`.
  The other variant, (b) Macknick's except where the median is beyond the heat, was −8.6% nationally and is not built.
- About 50 factors stay above the ISO limit: outage months (the monthly split), hot dry summers where a share above 1 is physical (Palo
  Verde, Columbia), and ponds. They aren't capped.
- Martin (FL) reports a 6,600-acre cooling pond beside its tower; it is heat-flagged and filled as a tower, and listed for a water body
  review (`cooling_water_bodies.csv`, class `review`, not applied). `new_gas` stays Macknick's NGCC tower row: it is inside the balance,
  and a new plant's heat rate (NETL B31A, 6,363 Btu/kWh) isn't the fleet's.
- Model 1.18: the cell runs carry each balancing authority's grid water from the hourly table, so they are rerun; the snapshots read the
  state tables and are rebuilt with them at release.

## Macknick et al. as a reference check (Andrew, Dec 4)

`thermal.physics.reference_check()` sets the balance's water per MWh at the design point beside Macknick et al. 2012's minimum, median and
maximum for the same row (`MACKNICK`, Tables 2 and 3 as printed). `docs/methods/heat_ledger/reference_check.py` writes it with a reason for
every value outside the range (`reference_check.csv`) and does the same for every state's coal and nuclear option against the same mix of
Macknick's rows (`reference_check_options.csv`). A test fails if a value outside the range has no stated reason, and another holds that
Macknick's table feeds no number.

**Like for like.** Once-through plants and ponds differ from Macknick's sources in what is counted. A once-through plant's full value
includes the downstream evaporation its return's heat drives (USGS); its plant-only part leaves that out and is the plant's non-cooling
water (coal's scrubber and boiler water, 66.7 gal/MWh; 0 otherwise). A pond's balance value is its forced evaporation, which is already
the plant-only part; the full value tier 1 uses is Macknick's median, which counts natural evaporation. The plant-only part is what is
compared; the full value is reported beside it.

| Plant | Cooling | Consumed: full / plant-only | Macknick min–median–max | | Withdrawn | Macknick min–median–max | |
|---|---|---|---|---|---|---|---|
| Coal steam | tower | 556 | 480–687–1,100 | inside | 690 | 500–1,005–1,200 | inside |
| | once-through | 411 / 67 | 100–250–317 | below | 38,454 | 20,000–36,350–50,000 | inside |
| | pond | 413 | 300–545–700 | inside | 529 | 300–12,225–24,000 | inside |
| | dry | 67 | 0–2–4 (NGCC dry [A]) | above | 67 | 0–2–4 | above |
| Gas steam | tower | 493 | 662–826–1,170 | below | 628 | 950–1,203–1,460 | below |
| | once-through | 347 / 0 | 95–240–291 | below | 38,677 | 10,000–35,000–60,000 | inside |
| | pond | 349 | 300–545–700 (coal [A]) | inside | 466 | 300–12,225–24,000 | inside |
| Oil steam | tower | 547 | 662–826–1,170 (gas steam [A]) | below | 696 | 950–1,203–1,460 | below |
| | once-through | 385 / 0 | 95–240–291 | below | 42,889 | 10,000–35,000–60,000 | inside |
| | pond | 388 | 300–545–700 | inside | 517 | 300–12,225–24,000 | inside |
| Nuclear | tower | 567 | 581–672–845 | below (−2%) | 722 | 800–1,101–2,600 | below |
| | once-through | 399 / 0 | 100–269–400 | below | 44,489 | 25,000–44,350–60,000 | inside |
| | pond | 402 | 560–610–720 | below | 536 | 500–7,050–13,000 | inside |
| Gas combined cycle | tower | 213 | 130–205–300 | inside | 271 | 150–255–283 | inside |
| | once-through | 150 / 0 | 20–100–100 | below | 16,681 | 7,500–11,380–20,000 | inside |
| | pond | 150 | 240 (one source) | below | 200 | 5,950 (one source) | below |
| | dry | 0 | 0–2–4 | inside | 0 | 0–2–4 | inside |
| Oil combined cycle | tower | 317 | 130–205–300 (NGCC [A]) | above | 403 | 150–255–283 | above |
| | once-through | 223 / 0 | 20–100–100 | below | 24,849 | 7,500–11,380–20,000 | above |
| | pond | 224 | 240 | below | 299 | 5,950 | below |

Steam plants on dry cooling other than coal (0) are inside. 22 of the 48 values are outside; the reasons, in brief:
- **Once-through consumption, all below** like for like: the plant evaporates nothing of its cooling water itself; Macknick's sources count
  part of the downstream evaporation, at less than USGS's. The full values are above Macknick's maximum (nuclear's 399 just inside).
- **Gas and oil steam towers below:** Macknick's four gas steam sources are older units; at the fleet's 2024 heat rate (11,103) all of the
  condenser heat evaporates 665, about Macknick's minimum, and the median is beyond the heat.
- **Nuclear tower 2% below:** ISO air is cooler and wetter than the fleet's towers' weather.
- **Tower withdrawal below** (gas, oil, nuclear): 4.5 cycles of concentration [A] against about 2.6-3.2 implied by Macknick's medians; not
  energy-limited, so this gap rests on the assumption.
- **Oil combined cycles above:** 8,638 Btu/kWh (on 1.4 TWh) against gas's 7,168; Macknick has only gas combined cycles.
- **Pond consumption below:** natural evaporation (Macknick counts it; the plant-only part doesn't). **NGCC pond withdrawal below:** the
  single source reports circulation through the pond.
- **Coal on dry cooling above:** its scrubber and boiler water; Macknick has no coal dry row.

Of the 132 state options (66 coal and nuclear options × consumed and withdrawn), 39 are outside the mixed range, every one through the rows
above: 28 nuclear options below on consumption (their once-through and pond shares, or all towers: Arizona, Georgia, Missouri,
Mississippi, Ohio, Washington), 7 nuclear options below on withdrawal (their towers), and 4 coal options below on consumption (Michigan,
Missouri, New Hampshire, Tennessee: their once-through plants). The full values the options use are the balance's.

## Across the models: the same ties on the campus cooling models

`docs/methods/heat_ledger/campus_tie.py` runs the ties on the campus models. Its output is in `campus_tie.txt`: a year of synthetic hourly
weather, central parameters, 100 MW of IT. The table is what the first run found, with no model changed. Andrew's answers (Dec 3) follow it:
the lake books its forced evaporation once, and the campus equation gains its missing terms with L(T). No water number changed in either.

| Model | Electricity in = heat rejected | Evaporation × ρ L(T) = latent heat | Sensible heat |
|---|---|---|---|
| data center towers | **No, by design:** heat rejected runs −2.7% to +1.7% of electricity (annual −1.2%). Fan heat goes straight to exhaust air, and outside air brings heat in or takes it out (−2.6% to +2.2%). The model closes its own balance with both. | **Passes within 1.1% in warm hours**, up to **+3.3% in freezing hours**; evaporation-weighted mean +0.9%. The model's constant 1,050 Btu/lb × 8.34 lb/gal (2.44 MJ/kg) against L at the fill's mean water temperature, −8 to 37 C. | Blowdown's sensible heat above a 15 C intake is −0.7% to +0.9% of electricity. It is not in the model's heat balance. |
| hybrid | same | −1.1% to −0.1% (weighted −0.66%) | up to 0.9% |
| assist (pads) | same | −0.4% to +0.6% (weighted +0.1%) | up to 0.3% |
| outside air | heat rejected −0.6% to 0% of electricity | −0.8% to +0.3% (weighted −0.3%), on 2,450 kJ/kg | up to 0.1% |
| dry | same as towers | no evaporation | none |
| lake (`LakeCoolingBmi`) | passes: the return carries all the heat at the rise (ratio 1.000000) | forced evaporation's latent heat is 36-64% of electricity, and its 2.45 MJ/kg is −1.9% to +0.2% off L(T) | **Was counted twice if a ledger booked both; fixed Dec 3 (Andrew: nothing is ever double counted).** The return equaled the withdrawal at the full rise, with the forced evaporation beside it: sensible + latent came to 136-164% of electricity. Now the component books it once, as the gas plant's lake design and this plant do: consumption = forced evaporation, return = withdrawal − it, and the return's rise leaves the heat less the latent heat (new outputs: consumption, the outfall's rise, heat, sensible and latent heat). Sensible + latent = electricity to 1e-9, held by a test. Withdrawal and forced evaporation don't change, and no Water Ledger number reads the component's return. |
| cooling pond (`CoolingPondBmi`) | the pond's surface sheds the campus's heat with the sun's and the air's | its 2.45 MJ/kg is −0.5% to +0.6% off L(T_pond) | Consumption is all the pond's evaporation (Nov 26); forced evaporation is 21% of it over 120 summer days. The natural part isn't the campus's electricity, so a `heat:` ledger needs it outside the campus's equation. |

What the ledger needed, and what was done (Andrew, Dec 3):
- **The campus equation closes.** `physics.heat_accounting` books each hour as electricity = latent + sensible heat to water + heat to air,
  where heat to air is the tower's or coil's heat to air, plus the heat rejection fans' heat (straight to the exhaust), less the heat the
  outside air brought in (either sign). Under it is the model's own energy balance, power + the outside air's heat = heat removed + the
  fans' heat, which now carries both terms by name (`physics.hourly_heat_parts`; `hourly_limited` returns `fans` and `outside_air`).
  `CoolingWaterBmi` reports the five terms (`water_user__latent_heat_to_water_power`, `__sensible_`, `water_user__heat_to_air_power`,
  `data_center__fan_heat_power`, `data_center__outside_air_heat_power`) and takes the makeup water's temperature as an input (15 C [A] by
  default). The equation closes to 6e-16 of electricity every hour in every design; tests hold it, with water limits binding.
- **Latent heat at L(T).** The latent term is the evaporation × ρ × L at the water's temperature where it evaporates (the fill's mean for
  towers and hybrid, the pads' for assist and outside air; `heat_rejection.latent_heat`, FAO-56), so freezing hours tie as warm ones do:
  the tie is exact every hour, −8 to 37 C. The evaporation itself still comes from the models' constants (1,050 Btu/lb, 2,450 kJ/kg), so
  **no campus water number moves**: a test holds water and electricity equal to the bit. What L(T) does is move heat between the latent and
  air terms by up to 3.2% of the latent heat in freezing hours.
- **The lake** books its forced evaporation once (above).
- Blowdown's sensible heat above the makeup's temperature is now a term of its own; it was outside the model's heat balance.
- **The whole return's sensible heat** (Dec 14; found by the Saline-Raisin study's first linked run, where Basin Ledger's grid stopped on
  day 0). The sensible term was the blowdown's alone, while the return water mixes blowdown, condensate and staff water and carries all
  their heat to the reach; Basin Ledger ties the term to return × ρc_p × (return temperature − intake temperature). A dry campus reported
  no sensible heat while its staff water warmed the reach, and its heat to air carried that heat too, so a ledger booking both the reach
  and the air counted it twice. Now sensible heat to water is every returned stream above the intake: blowdown at the basin's or sump's
  temperature, condensate at the indoor dew point limit, staff water at 20 C [A], on 1000 kg m⁻³ of the return's own volume (the reach's
  basis). The condensate's and staff water's heat comes out of the air's term: the coil drains the one, and the building's heat that warms
  the other would otherwise leave through the cooling (either sign; an intake above 20 C gives heat to the building) [A]. Electricity and
  every water number are unchanged; the tie is exact to 1e-12 in every design, under limits and in dry mode, at intakes of 4, 15 and 26 C.

## Not in this round

- The grid slot, the `grid:` and `heat:` accounts and their daily ties (P3).
- Derating from reach temperature with a one-day lag (P4).
- Plants outside the basin at tier-1 factors (`offsite:`).
- Part-load heat rate for steam plants [A: flat]. Unit commitment.
- A cooling pond's natural evaporation, its heat storage and its rain. Those are `CoolingPondBmi`'s; see decision 3.
- The plant isn't a design in the Monte Carlo runs, the snapshots or the site.

## Decisions for Andrew

1. **Parity against Macknick's generic medians. Decided (Andrew, Dec 3): the balance wins.** Nothing is solved to meet a published factor;
   the plant runs on the fleet's operating heat rates, and the comparison is reported (above). Tier 1's own factors are checked against the
   balance in step 2.
2. **The efficiency term.** β 0.45%/K (nuclear) and 0.25%/K (fossil), linear, on the medium above design. Miara's TP2M is steeper.
   Henry and Pratson measured almost no wet-bulb effect on recirculating fossil units (−0.06 to +0.04 points per C). Should towers carry a
   smaller β?
3. **Ponds.** The plant books only its forced evaporation, so that its latent heat comes from its fuel. `CoolingPondBmi` books all of it
   (Nov 26). For a pond plant in a coupled run, should Basin Ledger feed this plant's condenser heat to a `CoolingPondBmi` (all the
   evaporation, storage, heat, rain), and keep this pond for screening?
4. **Once-through consumption. Booked once (Andrew, Dec 4); where in a coupled run is open, with P4.** In the calculator (tier 1 and this
   plant) the downstream forced evaporation is booked at the plant, and the return carries the rest of the heat, as USGS books it. In Basin
   Ledger it is booked at whichever of the plant or the reach heat balance the P4 design picks, never both: today the reach balance removes
   no water, so the plant is the only place it is counted. Basin Ledger's power design records the same (`docs/power-and-grid.md`,
   "Decisions for Andrew", open).
5. **The campus ties. Decided (Andrew, Dec 3):** the campus equation gains the fans' and the outside air's heat and takes latent heat at
   L(T); the lake books its forced evaporation once. Done, with no water number changed (above).
6. **Tier 1's fills against the balance. Decided (Andrew, Dec 4): (a), the balance's values everywhere, with Macknick kept as a reference
   check, never a source and never fitted to.** Built with the heat flag, the reference check and its test (above). Ponds, biomass and
   solar thermal still take Macknick's medians, since the balance has no full value for them; a pond's full value from the balance would
   need its natural evaporation from EIA-860's pond areas and each pond's weather. Open: build that?
