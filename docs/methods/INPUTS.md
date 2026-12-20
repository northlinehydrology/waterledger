# The methods scripts' inputs

The scripts here read files that are not Water Ledger's packages' own (a published dataset, a study's weather, a study's
records) by name, through `waterledger_data.methods`, never from a path on one machine:

```python
from waterledger_data import methods
methods.path("siddik2024/water_impact_consumption_2022_v1.1.csv")             # the public set
methods.path("data/users/chain/fit.csv", study="little-river")                # a study's own set
```

Each call gives a local copy, downloaded once into the cache (`CACHE/methods/<set>/<date>/`) and checked against its set's
`manifest.json` every time it is used. The manifest gives each file's bytes and sha256 and where it came from: its source,
URL, fetch date (or, for a study's file, the date it was written and the study's script that wrote it), licence and
citation, and the scripts that read it.

| Set | Where | Who can read it | Holds |
|---|---|---|---|
| public | `waterledger-data`, `methods/<date>/`, at https://data.waterledger.org/methods/<date>/ | anyone | raw public files: gridMET clips, Siddik et al. (2024) v1.1, NASS Quick Stats, TWDB intake reports, Virginia DEQ withdrawals |
| `little-river` | `waterledger-study-little-river`, `methods/<date>/` | private [A] | the study's SWAT+ station weather and its users' tables, at their paths in the study |
| `rappahannock` | `waterledger-study-rappahannock`, `methods/<date>/` | private [A] | the study's SWAT+ station weather |

A study's set is private until Andrew says otherwise [A]: both studies' repositories are private. Reading one needs R2
credentials that can read its bucket, as `waterledger_data.r2` takes them: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID` and
`R2_SECRET_ACCESS_KEY`, or `WATERLEDGER_R2=wrangler` with a wrangler login.

The date the scripts read is `waterledger_data.methods.DATE`, the set the methods notes' numbers came from (2026-12-07).
`WATERLEDGER_METHODS_DATE` reads another; a set, once uploaded, is not changed: new or changed files make a new date.

**A file still to come.** A file marked `pending` in the spec is in its set's manifest, with its bytes and sha256, but
is not uploaded; the reader says so by name rather than failing on a missing URL (a copy already in the cache still
reads). When it goes up, under the same name and checksum, the mark comes off the spec and the manifest is rebuilt; no
file changes. In the public set of 2026-12-07 one file is pending: `nass/qs.animals_products_20261121.txt.gz` (464 MB,
over the 300 MiB that wrangler can put; it goes up through R2's S3 API). Until it is up,
`users/herds/skill_lovelace_usgs_2015.py --extract` can't run from R2; without `--extract` the script reads the
`census_counts.csv` committed beside it.

**Adding a file.** List it in `tools/methods_inputs.toml` with its source, URL, fetch date, licence and citation (a raw
public file goes to the public set only if its licence allows copying it; a study's file goes to its study's set), then:

```bash
uv run waterledger methods-inputs                    # what would go where, with sizes; uploads nothing
uv run waterledger methods-inputs --stage DIR        # a local copy laid out as R2 would hold it
```

and check the scripts on the staged copy before anything is uploaded:

```bash
WATERLEDGER_DATA_URL=file://DIR/waterledger-data WATERLEDGER_R2=dir:DIR uv run python docs/methods/...
```

`--upload` uploads each file and then each set's manifest; it is run only on Andrew's word.

**Not yet in a set.** The EIA work folder behind `power_water/` and `power_supply/` (`$WL_POWER_WORK`, by default
`power_water_work` in the cache) is rebuilt from EIA's public files (`power_water/fetch_eia.py`, methods-log); `reconcile.py`
also needs EIA-930's 2022 and 2024 BALANCE and INTERCHANGE files there.
