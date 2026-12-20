# Evidence for design 0028: existing water users

Web research of Dec 5, 2026, for the plan in `docs/design/0028-existing-water-users.md`. Each number carries its source
(author, year, title, URL or DOI). [A] marks an inference; [UNVERIFIED] marks what couldn't be read from a primary source
(several USGS and EGLE pages refused automated requests). Not yet checked line by line: a type's build session checks the
numbers it uses before relying on them.

- `towns-and-homes.md`: public supply demand (indoor, outdoor, peaking, losses, consumption), operations, sewer inflow and
  infiltration, domestic self-supply and septic.
- `food-pits-livestock-turf.md`: food processing and bottling, sand and gravel, livestock and CAFOs, golf turf.
- `coupled-models.md`: how OWHM/FMP, MODFLOW 6, GSFLOW, SWAT+, WEAP, MODSIM, RiverWare and USGS's national models represent
  users; Michigan lake augmentation; the value of daily feedback.
- `timing/`: the two scripts behind design 0028's section 5 (MODFLOW 6 with every household well as its own WEL entry,
  through modflowapi; Basin Ledger's per-user cost). Run with Basin Ledger's environment (flopy, modflowapi, mf6 from
  flopy's `get-modflow`).
