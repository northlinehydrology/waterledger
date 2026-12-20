# waterledger-data

Public U.S. water data for any place, fetched once and cached, as used by [Water Ledger](https://waterledger.org).

```bash
pip install waterledger-data
```

| Module | What it fetches |
|---|---|
| `census` | places in any state: incorporated places, county subdivisions that are governments, counties (Census TIGERweb) |
| `supply` | community water system service areas, with SDWIS population and connections, and who buys water from whom (EPA) |
| `wastewater` | sewer plants: CWNS 2022 design flows matched to ECHO recent flows and receiving waters, active permits only, and which plant each place's sewers reach (EPA) |
| `receiving` | each place's HUC-12 watersheds, impairments and TMDLs by watershed (USGS WBD, EPA ATTAINS) |
| `trace` | the watershed tracer: follows a HUC-12 upstream or downstream across state lines with the impaired waters on the way (also the `waterledger-trace` command) |
| `divisions` | NOAA climate divisions, one long-record ISD station for each, county rainfall and Atlas 14 design storms |
| `climate` | hourly Open-Meteo best match (ERA5, ERA5-Land, IFS HRES), NOAA ISD weather (with sites linked across a change of station ID, `isd_sites`) and Environment and Climate Change Canada hourly station records (`eccc_sites`, `eccc_hourly`), Atlas 14 depths |
| `era5` | ERA5 hourly temperature and dew point at a place's 0.25-degree cell (the nearest at least half land), from Open-Meteo's open copy on AWS (`[era5]`), with a raw cache |
| `r2` | optional saving to a private Cloudflare R2 bucket, through wrangler or the S3 API (`[r2]`), skipped by checksum |
| `energy` | electric utility territories (HIFLD), EIA-861 sales and peaks, power-plant water per kWh by grid region (Siddik et al. 2024), eGRID2023's emission rates by BA and fuel (`ba_fuel_emissions`, design 0029) |
| `grid_rates` | emission rates per MWh of fuel for a power network's generators (a PyPSA network's, for Basin Ledger's `[grid] emission_rates`), from eGRID2023's combustion units: by plant where the network names it, else by bus, BA, region (design 0029) |
| `grid930` | EIA-930 hourly demand and generation by fuel for every balancing authority, 2019 on, and the BA's power plant water by fuel class and month from EIA's 2024 plant reports, so its plant water hour by hour (design 0008), and its plants' emissions hour by hour (`emission_intensity`, design 0029) |
| `power` | EIA-861 retail sales and residential use for any state (`state_retail_mwh`, `residential`); Michigan's MPSC territories |
| `wateruse` | water use by county and category: USGS's revised 2015 estimates for every state (`usgs_2015`), and the states' own figures for Ohio (ODNR registration, `ohio`), Texas (TWDB Water Use Survey, `texas`) and Virginia (DEQ locality totals, `virginia`), each with its basis (year, reported or estimate, withdrawals or use) |
| `records` | a study's water user records as the agencies serve them, read from files (it fetches nothing): ECHO DMRs to monthly plant flow, SDWIS, Michigan EGLE's facility file, Virginia DEQ's monthly export, TWDB's intake reports 16 and 17 (a year entered in December read as annual), each with a `*_record` function giving one user's record for `waterledger_models.users` (design 0028) |
| `layers` | each state's own layers on the base (Michigan: wells, trout streams, EGLE's assessment units, MPSC territories, road-salt regions) |
| `places`, `waters` | Michigan's sources behind its layers (cities and townships, EGLE assessment units, wells, trout streams) |

Downloads are cached under `WATERLEDGER_CACHE` (default `~/.cache/waterledger`) or the `cache` path in a
`waterledger.toml`. A build that stops part way resumes from the cache.
