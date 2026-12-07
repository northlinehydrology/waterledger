# 0027: A wastewater stabilization lagoon

Status: **built Dec 5, 2026** on branch `wastewater-lagoon`. It was requested for the Dowagiac River basin study, which models every
existing water user in its domain (Andrew's standing rule, Dec 5, 2026). The domain has three municipal lagoons: Decatur WWSL (MIG580314),
Marcellus WWSL (MIG580105) and Eau Claire WWSL (MI0058687). This is a new BMI component on the cooling pond's surface energy balance and
the state functions from design 0024. No existing estimate changes, and no other component is touched. The coupling is Basin Ledger's
(session `lagoon-route`), which sends a town's sewer to the lagoon, its discharge to the outfall's stream and its seepage to `ground:<name>`.
Under Andrew's rule the user's physics lives here and Basin Ledger stays a coupler.

## What it is

Most small Michigan towns treat their sewage in facultative lagoons. The sewage goes to two or three earthen cells in series, which hold it
for about half a year. The cells are discharged only in two seasons allowed by EGLE's general permit MIG580000: spring (March 1 to May 31)
and fall (October 1 to December 31). Each discharge runs at most 10 days in any 14, at less than a foot a day of drawdown. The water held
all summer is the point for a basin study: a lagoon town's sewage reaches its stream in spring and fall, not in the summer low flow. In
between, it evaporates and seeps through the cell bottoms to the aquifer.

The lagoon keeps state, as the cooling and tailings ponds do: each cell's volume and dissolved mass, the water's temperature, and where it
stands in the permit's discharge rules.

## Choices (made here, for Andrew to confirm)

1. **Inflow is received, not withdrawn.** A lagoon draws on no source, so its withdrawal role is 0. The sewage comes in as its own input,
   and is reported as `water_user_water__inflow_volume_flux`. The balance gains a term: inflow + withdrawal + gain = consumption + return +
   change in storage. A framework must not draw the inflow from a source; it routes it from the utility's sewer.
2. **The returns split as the other ponds' do.** Discharge and any overflow go to `stream_return`. Seepage goes to `ground_return`.
   CoolingPondBmi and TailingsPondBmi already report both names, so one route in Basin Ledger serves all three ponds.
3. **The operator's rule is the permit's, at its limits.** Discharge starts on the first day of a window and runs at MIG580000's most:
   1 ft a day of drawdown on the last cell, 10 days an event, 7 days between events. It stops for the window once every cell is at its
   2 ft minimum. Anything else is a calibration or a replay:
   - narrower windows (`windows`, as a certificate of coverage can set);
   - a slower drawdown (`drawdown_m_day`) or the outlet's capacity (`outlet_max_m3_s`);
   - a limit set each day (`water_user_water__discharge_volume_flux_limit`, for the District's stream-flow judgment);
   - the DMR's own dates and flows (`discharge: replay`).
4. **Seepage at the Ten States Standards' design allowance:** under 500 gallons an acre a day (0.47 mm a day), 93.422. That is the design
   ceiling for a sound seal. Michigan states no seepage rate (R 323.2237 sets a liner instead). Older lagoons may leak several times more:
   Minnesota's leaky ponds reached about 3,000 gallons an acre a day. Seepage is a calibration parameter, reported as its own output.
5. **Constituents by volume, now.** Chloride, nitrate, phosphorus and dissolved solids are mixed through each cell, and evaporation leaves
   them behind. Nitrogen in a facultative lagoon isn't conservative, so each constituent can take a first-order loss (`loss_per_day`,
   default 0), reported as transformed mass. A lagoon nitrogen model (ammonia, nitrification, algal uptake, sludge) is a later step.

## As built

`waterledger_models.ponds`: `lagoon.step` is the step, as plain functions; `bmi.WastewaterLagoonBmi` is the component. Its variables are in
its docstring. `physics.surface`, `_solve` and `wind_at_2m` come from the cooling pond, imported and not copied.

**Cells:** one or more in series, each given by its surface area at its highest operating depth. The shape is a square basin with 3:1
inner slopes [A]. The operating range is MIG580000's 2 ft minimum to Ten States' 6 ft maximum, with a 3 ft freeboard to the dike top
(Ten States 93.415; the permit keeps 2 ft). A cell can carry its own depths.

Each daily step:
- **Inflow** goes to the first cell. **Precipitation** falls on every cell's surface.
- **Evaporation** comes from the surface energy balance with no plant heat. It is solved implicitly in the water's new temperature over all
  the cells (one temperature [A]) and shared by area. Sewage comes in at its own temperature (an input, default the air's [A]). Ice is
  held at 0 C, as in the other ponds.
- **Seepage** is the rate times each cell's surface area.
- **Between the cells:** water above a cell's highest depth passes to the next cell. A cell below its lowest depth is topped up from the
  cell before when that one can spare it [A].
- **Discharge, permit mode:** inside a window, at the rates in choice 3. What the last cell can't supply comes down the series, the nearest
  cell first [A].
- **Discharge, replay mode:** a dated series (CSV, `date,discharge_m3_day` or `discharge_mgd`; or a dict) is discharged on its dates, in or
  out of a window. What the cells can't supply above their minimum depths is reported as `unmet_discharge`. A discharge set from outside
  (`water_user_discharge_water__volume_flux_schedule`) wins in either mode, so Basin Ledger's replay can drive it day by day.
- **Overflow:** water above the last cell's dike top overflows. It is not permitted and is reported on its own.
- **A cell running dry** stops the run with a message, as the other ponds do. It means the seepage is too high for the inflow.

**Weather a framework doesn't set.** Basin Ledger's user forcing gives air temperature and humidity only (Dec 5, 2026). The estimates
are shared code in `waterledger_models.weather` (`surface_weather` and the functions under it), used by all three ponds. The lagoon uses
them by default. The cooling and tailings ponds use them only when their configuration gives `latitude` and `start_date`; without
those, their outputs and their saved states' fingerprints are what they were, to the bit (checked against main, 2199c32). When an input
is NaN, which is the lagoon's default, it falls back [A]:
- shortwave: half the extraterrestrial at the configured `latitude` (FAO-56 eq. 21 and Angstrom's 0.25 + 0.50 n/N at half the sunshine
  hours). Without a latitude, an unset shortwave is refused.
- longwave: Brutsaert's clear sky from the air's temperature and humidity, raised for the cloud the day's shortwave implies (Crawford and
  Duchon 1999).
- wind: 3 m s-1.
- precipitation: 0, so no rain falls unless a study sets it.

A test year of Michigan-like weather on temperature and humidity alone evaporates 500-1000 mm. On the DMR check's lagoons, with NASA
POWER's temperature, humidity and rain, the estimates give 826-835 mm a year against NOAA NWS 33's 838 mm (research note, section 5).

Andrew (Dec 5, 2026), on whether these belong in the packages: "especially if we depend a lot on evap". So the estimates are shared. The
real fix for rain, solar and wind is Basin Ledger passing SWAT+'s weather to water users, asked of `lagoon-route` the same day.

**Wind over the cells.** `wind_factor` (default 1) scales the wind given before it is taken to 2 m. It is for a sheltered pond, or a
grid cell's open-country wind, and is a calibration handle on evaporation [A]. On NASA POWER's full weather the model is about 13% above
the atlas, and 0.7 brings it within 3%.

Water roles, holding inflow + withdrawal + gain = consumption + return + change in storage every step:
- inflow: the sewage;
- withdrawal: 0;
- gain: precipitation on the cells;
- consumption: evaporation;
- returns: discharge and overflow (`stream_return`), seepage (`ground_return`);
- storage: all the cells.

Defaults [A], each a parameter, with sources in `docs/research/wastewater-lagoon-evidence.md`:

| Parameter | Default | Source |
|---|---|---|
| `min_depth_m` | 0.61 (2 ft) | MIG580000 I.A.2.c.3; Ten States 93.416 |
| `max_depth_m` | 1.83 (6 ft) | Ten States 93.416(a) |
| `freeboard_m` | 0.91 (3 ft) | Ten States 93.415 |
| `side_slope` | 3 | common practice, unchecked |
| `seepage_mm_day` | 0.468 (500 gal/acre/day) | Ten States 93.422 |
| `drawdown_m_day` | 0.305 (1 ft) | MIG580000 I.A.2.c.1, "less than" |
| `event_days` | 10 | MIG580000 I.A.1.e.4 |
| `rest_days` | 7 | MIG580000 I.A.1.e.4 |
| `outlet_max_m3_s` | none | |
| `wind_factor` | 1 | calibration [A] |
| windows | Mar 1-May 31, Oct 1-Dec 31 | MIG580000 I.A.1.c |

The cells' areas and the start date are required: there is no default lagoon.

## Not modelled

- The permit's other conditions: isolating the cell 2 weeks before discharge, the District's approval, no discharge under significant ice
  cover on the receiving water, and effluent quality. A study narrows the windows, or replays, where these matter.
- Separate cell temperatures, ice cover's effect on evaporation, and sludge filling the bottom 2 ft.
- Eau Claire is on an individual permit (MI0058687), not MIG580000. Its windows and rates are its permit's, set through the same settings.

## Tests

`tests/test_wastewater_lagoon.py`:
- water, heat and each constituent's mass close every day for three years, on three cells, with wet-weather inflow, a discharge limit, a
  discharge set from outside and a nitrate loss;
- the cells' geometry inverts and integrates;
- permit mode discharges only in the windows, from the first day, in events of at most 10 days at least 7 apart, down to the minimum depth;
- the drawdown, the outlet and the limit cap the rate;
- cells never go below their minimum depth, and water comes from the nearest cell first;
- a window over the new year works;
- replay from a CSV in MGD or a dict, with unmet discharge reported, and the outside schedule winning;
- seepage at its rate, carrying the cell's concentration;
- overflow above the dike top, after the freeboard is used;
- chloride concentrates and nitrate decays at its rate;
- the inflow set each step holds, and NaN goes back to the configured flow;
- bad configurations are refused, and a dry cell stops the run.

Its state carries to the bit in `tests/test_bmi_state.py`, through a window, a limit and a set discharge. The CSDMS bmi-tester runs on it
in CI (`tests/bmi/lagoon.yaml`).

## Check against the DMRs

`examples/wastewater_lagoon_dmr_check.py` runs Decatur and Marcellus for 2015-2025 and compares the result with their ECHO flow DMRs:
- the cells' areas come from USGS NHD (FCode 43612);
- the weather is NASA POWER's;
- the population is SDWIS's, at 100 or 70 gallons a person a day [A].

Its evaporation is set beside NOAA NWS 33's free water surface evaporation. Nothing is tuned. Results are in the research note's "Check"
section.
