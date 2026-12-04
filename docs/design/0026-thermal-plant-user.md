# 0026: A thermal power plant as a water user, with its heat and water tied

Status: **built Dec 3, 2026, on branch `thermal-plant-user`; not pushed, not released.** This is round P2 of Basin Ledger's power design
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
   - fuel = net × heat rate / the efficiency factor. Heat rates are EIA Electric Power Annual 2023 Table 8.2, tested by prime mover and fuel.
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
| Weather sets the split | hotter or drier: more evaporation, less heat to air; humid: the reverse; share past 1 in hot dry air | **As predicted.** Nuclear tower with physics factors at 15 C/60%: 0.74. With tier 1's scale it is 0.876 at 15 C/60%, 0.95 at 30 C/90%, 1.12 at 30 C/30% (heat to air −109 MW of 500), and 1.26 at 38 C/20%. Consumption runs 517-976 gal/MWh from 0 C/80% to 38 C/20%. Against Rutberg the scratch estimate was "within 0.05"; the built relation runs 0.03-0.08 below it (the exit air's latent heat at its temperature; Rutberg's hot inlet water). |
| Warm water costs efficiency | lower efficiency, more fuel and heat per MWh, less capacity; small against a tower's split | **Direction as predicted; size not.** Nuclear once-through from 15 to 25 C intake: efficiency 0.955, heat to water per MWh 1.96 → 2.10, capacity 1000 → 955 MW, booked as derating. On a nuclear tower at 450 MW from 15 to 30 C at 60% RH, the split adds 128 gal/MWh and the efficiency term 79 more (672 → 800 → 879). The efficiency term isn't small: it is about 60% of the split's effect (decision 2). |
| Water limits power | river, caps and permit cut capacity; once-through falls to zero at the permit; a tower cap binds harder on hot dry hours | **As predicted.** Half the river flow at the bound rise gives half the output. Capacity reaches 0 at the permit temperature. Under a consumption cap a tower makes less on a hot dry hour than a mild one. A pond draws down to 30% under a limit, then curtails. |
| The two compound | capacity falls faster than either alone | **As predicted.** Nuclear once-through under a 32 C permit: 650 MW at 25 C and 364 at 28 C, against 697 and 398 with the efficiency held. |
| van Vliet's curve | reproduced with the efficiency term off; lower with it on | **As predicted, exactly.** With β = 0, unlimited pumps and the design rise out of the way, available capacity equals van Vliet et al.'s Eq. 3b to 1e-9. With β on, it is lower. |
| Factor parity | holds; coal towers may need non-cooling water the heat can't drive | **Holds by construction, and the coal tower was the tip of it.** See the next section: 15 of 24 tier-1 cases need a term outside its plausible range. |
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

## Factor parity: what tier 1 asks of the physics

At the design point the plant's water per MWh equals tier 1's factor for its technology and cooling. Tier 1 fills and checks with the
Macknick et al. 2012 medians (`docs/methods/power_water/states.py`, `MK`). `thermal.physics.TIER1` copies them, and a test holds the two
equal.

The design point is ISO air (15 C, 60% RH; NETL's and `gas.physics`' reference), intake water at 15 C [A], 10 mph wind and full load.
One term per role is solved for the factor, and nothing else moves:

| Role | Solved term | Plausible range |
|---|---|---|
| consumption, tower | scale on the latent share | the share × scale between 0.5 and 1 at the design point [A] |
| consumption, once-through and pond | scale on the evaporative share | 0.79-1.21 (USGS's error, SIR 2013-5188 p. 29) |
| withdrawal, tower | cycles of concentration | 2-10 (Miara et al. 2017 SI) |
| withdrawal, once-through | design rise | 5-15 K [A] |
| consumption, dry | non-cooling water | none |

A test holds parity for every tier-1 case. It holds the pond's on consumption only: tier 1's pond withdrawal counts the water drawn through
the condenser from the pond, which here is `circulation`, while the withdrawal is the makeup (decision 3). Another test holds the exact list
of solved terms outside their ranges, so any change on either side shows. `factors: physics` keeps the defaults instead, and the plant then
runs on its sourced physics alone.

What the physics gives against tier 1 at the design point (gal/MWh consumed / withdrawn), and the solved terms (outside their range in bold):

| Plant | Tier 1 | Physics | Solved |
|---|---|---|---|
| coal steam, tower | 687 / 1,005 | 500 / 619 | **share 1.06**, cycles 2.91 |
| gas steam, tower | 826 / 1,203 | 435 / 554 | **share 1.41**, cycles 3.16 |
| nuclear, tower | 672 / 1,101 | 568 / 723 | share 0.88, cycles 2.53 |
| combined cycle, tower | 205 / 255 | 240 / 305 | share 0.63, cycles 4.87 |
| coal steam, once-through | 250 / 36,350 | 372 / 34,081 | **scale 0.60**, rise 9.4 K |
| gas steam, once-through | 240 / 35,000 | 306 / 34,102 | **scale 0.78**, rise 9.7 K |
| nuclear, once-through | 269 / 44,350 | 400 / 44,535 | **scale 0.67**, rise 10.0 K |
| combined cycle, once-through | 100 / 11,380 | 169 / 18,798 | **scale 0.59**, **rise 16.5 K** |
| coal steam, pond | 545 / 12,225 | 374 / 476 | **scale 1.56** |
| gas steam, pond | 545 / 12,225 | 308 / 410 | **scale 1.77** |
| nuclear, pond | 610 / 7,050 | 402 / 537 | **scale 1.52** |
| combined cycle, pond | 240 / 5,950 | 169 / 226 | **scale 1.42** |
| any, dry | 2 / 2 | 0 / 0 | non-cooling water 2 |

Oil steam takes the gas steam row, and oil combined cycles the gas one's, as tier 1 maps them. Those cases are also outside their ranges
(steam: the same terms; combined cycle on a tower at share 0.38, and on once-through at scale 0.36 and rise 27 K).

What this says:
- **Towers.**
  - Coal and gas steam towers in tier 1 evaporate more water than their condenser heat can drive at ISO. Coal needs a latent share of
    1.06 even after NETL's 66.7 gal/MWh of scrubber and boiler water. Gas steam needs 1.41.
  - Macknick's own subcritical and supercritical coal rows (479 and 493 consumed) sit near this physics. The generic row tier 1 uses (687)
    does not, and Macknick et al. note their sources include FGD water inconsistently (p. 4).
  - The nuclear and combined cycle towers fit.
- **Once-through.** Tier 1 consumes less than USGS's forced evaporation gives at 15 C and 10 mph: scales 0.59-0.78, below USGS's 0.79
  floor. The combined cycle's withdrawal also implies a 16.5 K rise.
- **Ponds.** Tier 1 consumes 1.4-1.8 times the plant's forced evaporation. That fits tier 1 counting all of a pond's evaporation,
  natural and forced, as Andrew decided for `CoolingPondBmi` (Nov 26). Here the plant books only what its heat drives (decision 3).
- **The scaled share is fixed, then moves with the weather.** A nuclear tower at tier 1's factor passes a share of 1 on warm hours (1.03
  at 30 C/60%). With `factors: physics` it is 0.87 there.

## Across the models: the same ties on the campus cooling models

`docs/methods/heat_ledger/campus_tie.py` reads the existing models and changes nothing. Its output is in `campus_tie.txt`: a year of
synthetic hourly weather, central parameters, 100 MW of IT. **None of these models was changed.** Each result is a question for Andrew.

| Model | Electricity in = heat rejected | Evaporation × ρ L(T) = latent heat | Sensible heat |
|---|---|---|---|
| data center towers | **No, by design:** heat rejected runs −2.7% to +1.7% of electricity (annual −1.2%). Fan heat goes straight to exhaust air, and outside air brings heat in or takes it out (−2.6% to +2.2%). The model closes its own balance with both. | **Passes within 1.1% in warm hours**, up to **+3.3% in freezing hours**; evaporation-weighted mean +0.9%. The model's constant 1,050 Btu/lb × 8.34 lb/gal (2.44 MJ/kg) against L at the fill's mean water temperature, −8 to 37 C. | Blowdown's sensible heat above a 15 C intake is −0.7% to +0.9% of electricity. It is not in the model's heat balance. |
| hybrid | same | −1.1% to −0.1% (weighted −0.66%) | up to 0.9% |
| assist (pads) | same | −0.4% to +0.6% (weighted +0.1%) | up to 0.3% |
| outside air | heat rejected −0.6% to 0% of electricity | −0.8% to +0.3% (weighted −0.3%), on 2,450 kJ/kg | up to 0.1% |
| dry | same as towers | no evaporation | none |
| lake (`LakeCoolingBmi`) | passes: the return carries all the heat at the rise (ratio 1.000000) | forced evaporation's latent heat is 36-64% of electricity, and its 2.45 MJ/kg is −1.9% to +0.2% off L(T) | **Counted twice if a ledger books both.** The return equals the withdrawal at the full rise, and the forced evaporation is reported beside it. Sensible + latent comes to 136-164% of electricity. The gas plant's lake design and this plant instead subtract the evaporation from the return. |
| cooling pond (`CoolingPondBmi`) | the pond's surface sheds the campus's heat with the sun's and the air's | its 2.45 MJ/kg is −0.5% to +0.6% off L(T_pond) | Consumption is all the pond's evaporation (Nov 26); forced evaporation is 21% of it over 120 summer days. The natural part isn't the campus's electricity, so a `heat:` ledger needs it outside the campus's equation. |

What the ledger needs from this:
- The campus equation `electricity in = sensible + latent + air` needs a term for the outside air's heat (both signs), or the heat to air
  must be defined to include it.
- The constant latent heats are within about 1% except in freezing hours. Making them L(T) would change the evaporation slightly, which
  changes estimates, so it is Andrew's call.
- The lake component's return and forced evaporation need one treatment before a ledger reads both.

## Not in this round

- The grid slot, the `grid:` and `heat:` accounts and their daily ties (P3).
- Derating from reach temperature with a one-day lag (P4).
- Plants outside the basin at tier-1 factors (`offsite:`).
- Part-load heat rate for steam plants [A: flat]. Unit commitment.
- A cooling pond's natural evaporation, its heat storage and its rain. Those are `CoolingPondBmi`'s; see decision 3.
- The plant isn't a design in the Monte Carlo runs, the snapshots or the site.

## Decisions for Andrew

1. **Parity against Macknick's generic medians.** Parity holds by construction, but 15 of 24 tier-1 cases need a solved term outside its
   range. The most telling is the coal tower, which needs a latent share above 1 at ISO. Options:
   - (a) keep parity on tier 1's table as is (built);
   - (b) move tier 1's coal tower fill to Macknick's subcritical or supercritical rows (479/587, 493/634). That is a change to tier 1's
     tables and its estimates;
   - (c) define the design point at the cooling system's rating conditions (warmer), where the tower cases come closer: nuclear 675
     consumed against 672 at 30 C/60%.
2. **The efficiency term.** β 0.45%/K (nuclear) and 0.25%/K (fossil), linear, on the medium above design. Miara's TP2M is steeper.
   Henry and Pratson measured almost no wet-bulb effect on recirculating fossil units (−0.06 to +0.04 points per C). Should towers carry a
   smaller β?
3. **Ponds.** The plant books only its forced evaporation, so that its latent heat comes from its fuel. `CoolingPondBmi` books all of it
   (Nov 26). For a pond plant in a coupled run, should Basin Ledger feed this plant's condenser heat to a `CoolingPondBmi` (all the
   evaporation, storage, heat, rain), and keep this pond for parity and screening? And should pond withdrawal parity be held on
   circulation, as tier 1's pond withdrawal appears to be?
4. **Once-through consumption.** Downstream forced evaporation is booked at the plant, and the return carries the rest of the heat, as tier 1
   and USGS book it. The alternative is to leave it to the reach heat balance. Basin Ledger's reach balance doesn't remove water today, so
   booking it here is the only place it is counted.
5. **The campus ties** (above): the outside air's term in the campus equation, L(T) in the campus models, and the lake component's double
   count. Nothing was changed.
