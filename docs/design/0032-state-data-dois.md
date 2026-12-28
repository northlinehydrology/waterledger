# 0032: A DOI for each state's data

Status: **proposed, Dec 27, 2026.** Andrew decided on Dec 26 that every state's data gets its own DOI, so a result can cite
the data at a fixed version, and said to go ahead on Dec 27. The step is built (`waterledger doi`) and has run only as a
dry run and against Zenodo's sandbox. No real deposit is made until Andrew says so in chat. It builds on
[0003](0003-data-releases.md).

## The problem

The software has a DOI: Zenodo's GitHub integration deposits each release, under the concept DOI 10.5281/zenodo.23982423.
The data has none. A state's snapshot at data.waterledger.org is dated and never changes (0003), but a URL is not a
citation: a journal asks for a persistent identifier, and a URL says nothing about who made the files or under what terms.
A study that used Michigan's 2026-12-26 snapshot can name the date, and nothing more durable.

A Zenodo deposit is hard to take back. Its owner can delete a published record for 30 days, and a tombstone page with the
citation stays. After that Zenodo deletes only for a justified case such as copyright infringement, and only its support can
change the files ([managing records](https://help.zenodo.org/docs/deposit/manage-records)). So every deposit is a deliberate step that a person runs, after the snapshot is published and checked, never a side effect of a build.

## Decisions

1. **One Zenodo record per state.**
   - The state's concept DOI cites all its versions. It is the DOI to give for "Water Ledger's Michigan data".
   - Each published snapshot is a new version of that record, with its own DOI. It is the DOI to give for a result.
   - The first deposit for a state starts its record. Every later one is made with Zenodo's new-version action on the
     latest version, so the versions stay linked.
   - Not every snapshot has to be deposited. A snapshot that results are cited from should be: at least each state's
     current snapshot for each model version (the dates in `latest.json`'s `by_model`).
2. **One file per version: a zip of the snapshot exactly as published.**
   - Zenodo caps the files in a record (100), and a state's snapshot has a few hundred (one per ERA5 cell).
   - The zip holds `<ST>/<date>/manifest.json` and every file the manifest lists (its files, cells and inputs), under the
     same paths as on data.waterledger.org, and nothing else.
   - The step downloads the snapshot from data.waterledger.org, not from a local folder, and checks every file's bytes
     and sha256 against the manifest. A mismatch stops it: only what readers actually get is deposited.
   - The zip is reproducible: entries in path order, each dated the snapshot's date. The same snapshot always gives the
     same zip, so a rerun can be compared byte for byte. Michigan's 2026-12-26 snapshot is 52.9 MB in 285 files and zips to 15.8 MB.
3. **Metadata.**

   | Field | Value |
   |---|---|
   | `title` | Water Ledger *State* data, snapshot *date* |
   | `upload_type` | dataset |
   | `creators` | from CITATION.cff: Sommerlot, Andrew (Northline Hydrology). A test holds the two together. |
   | `license` | cc-by-4.0 ([data-licenses.md](../methods/data-licenses.md)) |
   | `version` | the snapshot date (`2026-12-26`, or `2026-11-02.2` for a second build that day) |
   | `publication_date` | the snapshot date's day |
   | `description` | built from the manifest: what the snapshot is, what each file holds, the packages and model that built it, its checks, its sources and the state's own layers, and the ERA5 attribution sentence |
   | `keywords` | the software's keywords, the state's code and a few for the data |
   | `related_identifiers` | `isSupplementTo` the software's concept DOI (10.5281/zenodo.23982423); `isIdenticalTo` the snapshot at its manifest URL; `isDerivedFrom` every source DOI the manifest names (ERA5 10.24381/cds.adbb2d47, USGS 2015 water use 10.5066/P14Q6AVK) |
   | `notes` | the model version and snapshot format |

   - The software is not a creator of the data and the data is not a version of the software: they are separate records,
     linked both ways once the software's next release names the state records.
4. **DOIs are kept in a `dois.json` per state, beside `latest.json`.**

       data.waterledger.org/MI/dois.json
       {"state": "MI", "concept_doi": "10.5281/zenodo.N", "concept_record": "N", "url": "https://doi.org/10.5281/zenodo.N",
        "latest": "2026-12-26",
        "versions": {"2026-12-26": {"doi": "...", "record": "...", "url": "https://zenodo.org/records/...",
                                    "file": "waterledger-mi-2026-12-26.zip", "bytes": ..., "md5": "...", "sha256": "...",
                                    "deposited": "2026-12-27"}}}

   - The package and waterledger.org's methods pages read it to show a "cite this" line for the snapshot in use.
   - It changes as versions are added, so it is not part of any snapshot, and is served with a short cache like `latest.json`.
5. **The step: `waterledger doi ST --date D [--sandbox] [--dry-run] [--write-r2]`.**
   - Run by a person after `waterledger publish`, never from the `build-state` workflow.
   - `--dry-run` downloads, checks and zips the snapshot and prints the metadata. It needs no token and sends nothing.
   - `--sandbox` deposits on sandbox.zenodo.org, whose DOIs are not registered. Every change to the step runs there first.
   - Without either, it deposits on zenodo.org and prints the version's DOI, its record URL and the concept DOI.
   - **It refuses a date already deposited**, from three places: the state's `dois.json` on data.waterledger.org, the copy
     kept on this machine (`<cache>/zenodo/<zenodo|sandbox>/<ST>/dois.json`), and the account's own depositions on Zenodo,
     matched by title. The last catches a deposit whose `dois.json` was lost. It also refuses to start a second record for
     a state that already has one, and stops on an unpublished draft left by a failed run, naming it.
   - If R2's `dois.json` and the copy here disagree, it stops: which record is the state's is settled by a person.
6. **The token never passes through the code's output or through anyone but Andrew.**
   - It is read from the macOS keychain: service `waterledger-zenodo-sandbox` with `--sandbox`, else `waterledger-zenodo`
     (`security find-generic-password -s <service> -w`). The environment's `ZENODO_TOKEN` is the fallback, for another
     machine.
   - It goes only in the Authorization header to the Zenodo host named. Errors name the call and Zenodo's message, never
     the request. It is never printed, logged or written, and a test checks every file the step writes.
   - Andrew makes the token (scopes `deposit:write` and `deposit:actions`) and stores it himself. Neither the step nor an
     assistant asks for it.
7. **`dois.json` goes to R2 only with `--write-r2`, on Andrew's word.**
   - The deposit itself always keeps `dois.json` on this machine. `--write-r2` alone sends that copy later, after checking
     that it only adds to what R2 has.
   - Sandbox records never go to R2; the step refuses `--sandbox --write-r2`.
8. **License: CC BY 4.0 for the snapshots** (proposed). The reasoning, source by source, is in
   [docs/methods/data-licenses.md](../methods/data-licenses.md). ERA5 through Open-Meteo's copy and the two HydroShare sets
   are CC BY 4.0 themselves, ECCC's end-use licence asks for attribution only, and the federal sources are public domain.
   - The files under `inputs/` are copies of agency tables and stay under their sources' terms; the description says so.
   - The description carries every attribution line the sources ask for.
   - **Texas is held** (`doi.HOLD`): the PUCT service areas behind its utilities layer state a licence limited to Platts
     subscribers. The step refuses Texas's real deposit until Andrew decides; its dry run and sandbox run still work.

## Order

1. License table and this note (Dec 27).
2. The step, with tests on a stand-in for Zenodo's API (Dec 27).
3. A dry run on Michigan's 2026-12-26 snapshot (Dec 27), then a sandbox deposit of it once the sandbox token is stored.
4. On Andrew's word: real deposits of each state's current snapshot, one state at a time, Michigan first, Texas after the PUCT
   decision; then `--write-r2`.
5. The "cite this" box on waterledger.org's methods pages (northline repo), reading `dois.json`.
6. The next software release's CITATION.cff and README list the state records.

## Open

- Whether to deposit the older snapshots (model 1.6 to 1.17) too. Results published before Dec 2026 cite them by date.
  The step can deposit any published date. Zenodo versions are listed by deposit order, so an older date deposited later
  shows as a newer version: deposit oldest first if they are wanted.
- A Zenodo community for Water Ledger, which would group the states' records. Not needed for DOIs.
