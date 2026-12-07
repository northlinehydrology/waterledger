# HomeWellsBmi: homes on their own wells and septic, the short note

Design 0028, section 4.3. Code: `waterledger_models.users.homes` and `users.wells`. The long note is
[METHODS.md](METHODS.md).

**What it does.** One component for each group of homes, such as a HUC-12. Each household well is an array entry, in
the configuration's order.

- Demand is the same as a town's homes: 58.6 gallons a person a day indoors (REU2016), plus lawns, pools and the rest
  in the watering season.
- Each day the groundwater model sets each well's head. A well is short within 3 m of its pump [A] and dry at or below
  it.
- A dry well's homes draw nothing; their septic stops too, and their demand is reported unmet.
- Septic returns go to the ground with nitrogen (5 kg a person a year, 20% removed in the drainfield; Chesapeake Bay
  panel) and chloride (diet and softeners [A]). Lawn water goes to land, or is consumed.
- Each well's water is counted against EPA's standards: nitrate 10 mg/L as N, chloride 250 mg/L.
- Outputs: counts of short, dry and over-standard wells, and each well's pumping, septic return and water column as
  arrays. The scalars are exactly the arrays' sums.

It runs `free` only: homes have no record. Weather comes only through the inputs. Restarts carry every well's state to
the bit.

**Skill, `free`: USGS's 2015 county self-supplied domestic withdrawals.** Model over USGS:

| Counties | Model over USGS | Model gpcd / USGS gpcd |
|---|---|---|
| Cass, Van Buren and Berrien, Michigan | 0.93-0.95 | 67-68 / 72 |
| Culpeper and Fauquier, Virginia | 0.84-0.86 | 68-69 / 80 |
| Williamson, Travis, Milam and Bastrop, Texas | 0.76-0.82 | 79-82 / 99-105 |

USGS's figures are a coefficient times population, so this checks scale. No study has set heads on the wells yet, so
the short and dry counts are tested only in unit and conformance tests.

**What to calibrate (Morris).**
- Water, season and peak: indoor use, the irrigated area, the application ratio.
- Septic nitrate: indoor use (dilution), the drainfield removal, the load a person.
- Septic chloride: the softener share, which has no source yet [A].
