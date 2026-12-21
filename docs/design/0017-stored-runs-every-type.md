# 0017: Stored runs for every water user type

Status: **proposed Nov 15, 2026, for Andrew's review; still proposed. Code for steps 1 and 2 was written Nov 15 on an
unpushed branch and never merged. Main's `runs.py` and `era5.py` have since moved on, so it was dropped Dec 21, 2026, and
this note was kept as the record (last commit c95ae77).** This designs item 7 of 0010's standard treatment: "runs on
every state's ERA5 cells and stored results in the snapshots ... one cell runner over any registered type". Battery cell
plants are the first type after data centers. Every type added later is expected to get the same.

## Why

Andrew (Nov 15): Water Ledger grows type by type. Each water user model gets runs on every state's cells and a tracker in
every state, worked toward over the coming weeks alongside the rest. The models' main use is in Basin Ledger studies, on a
study's own weather. Stored results are a second use, and a good one: a place's answer for any type in seconds, from the
package with no setup, and what waterledger.org shows.

Today only data centers have stored results, and the path assumes them:

| Where | What is data-center-only |
|---|---|
| `national.era5.run_part` | calls `datacenter.cooling.run_plants`, at `MW = 100` |
| `era5.RUN_MODEL`, `RUNS`, `R2_RUNS` | one run model and one folder for all stored runs |
| `era5._record`, `by_plant` | `per_100mw`, `per_100mw_plants`, the data center's design dry-bulb |
| `national.cells` | `per_100mw` in every cell file; `closes()` checks the data center's balance |
| `MODELS[v]["snapshots"]` | one rebuild for every type |
| `national.provider` | reads `per_100mw` and the staff runs |

A battery cell plant has no stored results. It runs at the place every time, on Open-Meteo's best match without the
station correction, so every estimate downloads the place's weather once and runs the whole Monte Carlo.

Copying the data center path for battery plants would give two paths, and a third with the next type. And with one
rebuild for every type, a battery fix would rerun the data centers (about 19 hours at model 1.16) and a data center fix
would rerun the battery plants. The cost of a release would grow with every type added.

## Decisions to agree

### 1. One cell runner over every type that declares stored runs

Each type's model module declares `CELL_RUNS`, a `waterledger_models.runs.CellRuns`:

```python
CELL_RUNS = CellRuns(kind="battery", size=("gwh", 10.0), designs=("dry", "assist", "hybrid", "towers"),
                     variants={"chemistry": ("nmc", "lfp"), "utilization": ("full", "sampled")},
                     draws=400, run=run_location)
```

- **Data centers:** `size=("mw", 100.0)`, `variants={"plant": PLANTS}`, with the staff runs stored apart as now.
- **What the runner gives every type:**
  - the same weather (the cell's ERA5, corrected toward stations under 0005) and the same seed;
  - grid water for the balancing authorities of the cell's places, from the type's own hourly electricity;
  - the cell record's common fields;
  - parts, workers, resume after a stop, and R2.
- **A type with no stored runs** declares `CELL_RUNS = None` and says why. The ghost user's figures are declared, not run.
  Gas plants and new solar and wind as supply scenarios keep running at the place inside a user's estimate (0014) until
  storing them is decided.
- **Results are stored per unit of size only where they scale with size.** The conformance test runs every declaring type at
  two sizes and holds the ratio to within rounding (1e-12 relative). Anything that doesn't scale is stored apart, as a
  stated exception. Data centers' staff water is the one so far, since staff grow slowly with size. A battery plant's staff
  follow its GWh (`staff_per_gwh`), so it scales.

### 2. Run models kept by type

There is still one `MODEL_VERSION` (0010, decision 6). `MODELS[v]` gains `"runs": {kind: model}`, the model version of each
type's stored runs. Model 1.16 is `{"datacenter": "1.16"}`.

- **A version that changes one type's numbers reruns that type's cells only.** The other types' runs are reused as they are.
  `runs_model(kind)` replaces `era5.RUN_MODEL`, which becomes the data center's entry.
- **Cache:** a new type writes `CACHE/era5/runs/<kind>/model<v>/<cell>.json` (`runs/era5/<kind>/model<v>/` in R2). Data centers
  keep `runs/model<v>` and `runs/era5/model<v>`, so nothing already run moves.
- **`MODELS[v]["snapshots"]` keeps its meaning,** the snapshots a version reads. A version that reruns any stored type gets new
  snapshots; one that changes no stored type skips them, as model 1.12 did.

### 3. Snapshots: a folder per type, unchanged types copied forward

- **Layout:**
  - `cells/<cell>.json` stays the data center's, unchanged;
  - a new type writes `cells/<kind>/<cell>.json`;
  - `cells/index.json` lists each type's files and their checksums;
  - the manifest records each type's run model.
- **A snapshot that reruns only battery plants** copies the data center cell files byte for byte from the last snapshot,
  checked by sha256. Data center numbers can't move in a battery release, and every snapshot stays immutable under a new date.
- **The format stays 3.** The change only adds files, and an older package never reads the new snapshots, since each package
  reads the snapshot filed under its own model (0003). If Andrew would rather mark the change, it is format 4 at no other cost.
- **`check-snapshot` checks each type:** every place's cell has results for every declared type and variant, and each type's
  balance closes. `closes()` works from the roles, not from data center names.

### 4. A place reads a type's stored results through its facility

`Facility.results(site, weather="region")` reads its own type's cell record (`provider.cell(place, kind)`), scales it to the
size and adds what is stored apart. `weather="local"` runs at the place as now. Nothing after the facility changes (0010's
contract).

- **For battery plants this changes numbers.** `"region"` moves from an uncorrected run on Open-Meteo's best match to the
  place's ERA5 cell corrected toward stations, the weather data centers use at the same place. It takes a model version and a
  methods log entry, with before and after at a few places.
- **The lake design** is stored by Great Lake in the snapshot, for each type, as data centers' lake-source results already are
  (`climate.json`, `lake_source`). It depends on the lake's temperatures, not the cell's weather.

### 5. Battery cell plants first

- **Recommended:** both chemistries, full output and sampled utilization, 400 draws as for data centers, and the four designs on
  the cells, with the lake design by Great Lake.
- **If Arizona's 83 cells take more than about 1.5 times the data centers' time per cell,** store full output only and
  leave sampled utilization at the place.

## Michigan

Michigan's snapshot carries cells too (`states/mi/snapshot.py`), so every type other than data centers reads Michigan through
the same cell path as every other state. Michigan's site files stay data-center-only until 0011.

## What it costs

- **A full rebuild of one type:** about 3,100 cells in the twelve published states. Data centers at model 1.16: about 22 s a
  cell at ten workers, about 19 hours.
- **Battery plants:** to be measured on Arizona. Sixteen design runs a cell (four designs, two chemistries, two utilizations)
  against the data centers' twelve (four designs, three plants), so the same order.
- **No weather downloads:** the raw ERA5 for every published state's cells is cached (3,175 cells).
- **A release that changes one type** costs that type's rebuild only.

## Order of work, each step its own commit with the identity tests green

1. `runs.CellRuns`; data centers declare it; the runner works over the declarations. Data center cell results must match model
   1.16's run files to the bit for a sample of cells: shore and land, corrected and not, one and several balancing authorities.
2. Run models by type in `MODELS`, with the cache layout, R2 keys and tests.
3. Snapshot folders by type, copied forward by checksum; `check-snapshot` by type. A test holds that a battery-only snapshot
   leaves every data center byte unchanged.
4. Battery plants declare `CELL_RUNS`, with the conformance test that results scale with size. Time Arizona, then settle 5.
5. `BatteryCellPlant.results` reads stored results for `weather="region"`. A model version, the methods log in long and short
   form, the CHANGELOG, and before and after at a few places.
6. Overnights: battery runs on every state's cells (two or three nights), then the snapshots and Andrew's checks; publish on his
   word.
7. `docs/add-a-state.md` and Northline's add-a-state runner: the cooling-runs step for each type.
8. The site: 0013.

## Not in this note

- The site's pages for any new type (0013).
- Trackers for new types (Northline's tracker agent).
- Stored runs for supply scenarios (gas plants, solar, wind), or on any grid other than ERA5 cells.
- Making a type's run faster with its own compiled hourly function. The runner doesn't change for that (0010).
