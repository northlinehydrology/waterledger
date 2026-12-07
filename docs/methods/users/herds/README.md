# HerdBmi: livestock water, the short note

Design 0028, section 4.6, session S5. Code: `waterledger_models.users.herds`. The long note is
[METHODS.md](METHODS.md).

**What it does.** One component for each herd or flock: a CAFO from its permit, or a HUC-12's pasture herds from
county head counts.

- Head by kind: a constant, a Census of Agriculture series by year (linear between), or a permit's dated phases.
- Drinking water by kind is OMAFRA 23-023's typical figure, moved each day by the air temperature: milking cows
  0.54 L a degree of the day's mean (NASEM 2021), or 1.20 L a degree of the minimum (Murphy et al. 1983); dry cows
  NASEM's curve; other cattle 2.7% a degree [A]; poultry 1.5 times above 30 degC. Hogs, horses, sheep and goats have no
  temperature term [A].
- Service water: the parlor (6.3 gallons a milking cow), sprinklers on days over 80 F for the share of a herd under
  them, flush water, and spillage at hogs' drinkers (25% [A]).
- 83% is consumed (Shaffer and Runkle 2007). The rest is the manure's water, a return to land (or shared among
  destinations). Milk's water is reported as product.
- A limit cuts service water first, then drinking water, and the cut is reported unmet.
- The manure's nitrogen and phosphorus stay in SWAT+'s management (decision 9). Which source the water comes from is
  Basin Ledger's routes.

It runs `free` normally, since permits give head, not water. `constrained` and `replay` take a farm's reported
withdrawals where there are any. Weather comes only through the inputs: the day's maximum, minimum and mean
temperature.

**Skill, `free`: 14 counties in 2015, each study's own weather.** Head from the 2012 and 2017 Censuses, linear to
2015. Model over each reference:

| Counties | Model / Lovelace median | Model / USGS 2015 | Lovelace / USGS |
|---|---|---|---|
| Cass, Van Buren, Berrien, St. Joseph, Michigan | 0.66-0.86 | 0.85-1.11 | 1.12-1.36 |
| Culpeper, Fauquier, Madison, Orange, Rappahannock, Virginia | 0.93-1.00 | 0.84-1.03 | 0.86-1.04 |
| Williamson, Milam, Bell, Travis, Bastrop, Texas | 1.07-1.24 | 0.56-1.07 | 0.45-0.91 |

By kind, a head a day over 2015 against Lovelace's median (and 25th to 75th percentile): dairy cows 33-34 gallons
against 35 (20-35); beef and other cattle 9.7 in Michigan, 12.0 in Virginia and 14.8 in Texas against 12 (10-12);
hogs 2.2 against 3.5 (2.6-4.5); laying hens 0.07-0.08 against 0.06 (0.05-0.09).

- Michigan's gap to Lovelace is its hogs: Cass's 142,000 at 2.2 gallons, not 3.5.
- In Milam and Bell, USGS is 1.5 to 2.2 times Lovelace's coefficients for the same head. The gap is in USGS's
  Texas coefficients, not the weather.

**What to calibrate (Morris).**
- The water: head times each kind's drinking figure. Hogs' figure (a five-fold range) and their spillage lead.
- The season: the cattle's temperature term and the share of cows under sprinklers.
- The return to land: the consumption fraction (0.80-0.90).
