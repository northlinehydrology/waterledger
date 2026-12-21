# waterledger

Public estimates of what large new water users mean for local water and streams, state by state. The front door to the
Water Ledger packages; [waterledger.org](https://waterledger.org) is powered by them.

```bash
pip install waterledger
```

```python
import waterledger as wl

place = wl.place("Columbus city, OH")            # Michigan, Ohio, Virginia and Texas; or wl.place(lat=..., lon=...)
est = wl.Site(place=place, facility=wl.DataCenter(it_mw=300, cooling="hybrid")).estimate()
est.water.withdrawn.avg          # Range(p10, p50, p90), million gallons a day
est.grid_air.annual_t.nox       # the grid's share of the air: NOx (as NO2) at the balancing authority's plants, metric tons a year
place.context().receiving.downstream     # the path the water takes, with impaired waters
```

`est.grid_water` and `est.grid_air` are the water and air at the power plants of the place's balancing authority for the
site's own hourly electricity (designs 0008 and 0029). `est.grid_air` is None for results run before 3.36.0, until their
cells are run again. Power supply scenarios (`site.estimate(supply=...)`) carry both for each scenario's residual grid
hours.

Each state's data comes from a checked, dated snapshot at [data.waterledger.org](https://data.waterledger.org), cached on
first use; without one, the package can build the state from the public sources (`WATERLEDGER_FALLBACK=build`).

Commands: `waterledger build-state ST` (build any state from the public sources), `waterledger snapshot ST --out DIR`,
`waterledger check-snapshot ST --dir DIR`, and `waterledger build mi` (Water Ledger Michigan's site data).

Methods for each state: [waterledger.org/methods](https://waterledger.org/methods/). See the
[repository](https://github.com/northlinehydrology/waterledger) for the models, BMI components and design notes.
