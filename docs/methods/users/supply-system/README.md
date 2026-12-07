# SupplySystemBmi: a town's water, the short note

Design 0028, section 4.2. Code: `waterledger_models.users.supply_system`. The long note is [METHODS.md](METHODS.md).

**What it does.** Each day, a town's water by customer class:
- residential indoor: people x 58.6 gallons a day (REU2016), flat through the year;
- outdoor in the watering season: lawns from Kc x reference ET less recent rain (FAO-56), pools, and the rest;
- commercial: a base from the study's winter records.

It then adds distribution losses (EPA 2013's 16% average) and a treatment loss. Returns go by destination (sewer,
septic to ground, leaks to ground, land), with nitrogen and chloride. It reports pumping power.

Basin Ledger's chain owns the sources, routes and users on the system. This component owns the demand.

**Modes.**
- `free`: the model.
- `constrained`: scaled to the record's month or year totals.
- `replay`: a daily record to the bit.

A campus inside the city's record comes off the town's classes, so nothing is counted twice. A restriction cuts
outdoor water; a limit cuts outdoor, then pools, then commercial, then indoor.

**Weather** comes only through the inputs (the one-forcing rule). No place's numbers are in the code.

**Skill, `free`.**

| Check | Result |
|---|---|
| Little River, ten systems against TWDB's months, 1999-2025 | bias -0.24 to +0.33, monthly r 0.55-0.98 |
| Little River's sewersheds against the plants' DMRs, Jul-Aug over Jan-Feb | 1.06-1.11, against plants 0.75-1.00 (the gap is inflow and infiltration, B18) |
| Little River's five campuses inside their cities' records (`constrained`) | own + campuses = record to 9e-16 |
| Culpeper, New Baltimore, Bealeton against DEQ's months, 1999-2025 | bias +0.06 to +0.17, monthly r 0.43-0.77 |
| Cassopolis's 2017 maximum-day ratio | 1.88, against the asset management plan's 1.98 |
| Summer outdoor share against Shaffer (2009)'s 16-20% | 24-28%: the default lawn priors run high |
| The Dowagiac systems' EGLE volumes | not checked (no files) |

**What to calibrate (Morris).**
- Amount: the commercial base, indoor use, the loss fraction.
- Season and peak: the irrigated area, then the application ratio.
- Destinations: the sewered share, then the loss fraction.

Pools, the rest and the treatment loss hardly matter.
