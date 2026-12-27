# Data licenses: the sources behind the state snapshots

Checked Dec 27, 2026, for the Zenodo deposits of [design 0032](../design/0032-state-data-dois.md). Each source's terms were read
on its publisher's own page or in the publisher's service metadata, except where a row says otherwise. The sources are the ones
the 12 published states' current manifests name (`data.waterledger.org/<ST>/<date>/manifest.json`: MI 2026-12-26, TX 2026-12-18,
the others 2026-12-05). This is a working reading of published terms, not legal advice. Four sources need a decision (the last
section).

## Proposal

**CC BY 4.0 for the snapshots, with two limits:**
- **The files under `inputs/` keep their sources' own terms.** They are copies of agency tables, kept as the build read them:
  every state's USGS county file, and Michigan's EGLE, Ohio's ODNR, Virginia's DEQ and Texas's TWDB tables. The deposit's
  description says so. The rest of each snapshot is Water Ledger's own derived work, which CC BY can cover.
- **Texas waits for a decision on the PUCT layer** (below).

CC BY fits the sources. The two that carry a license of their own, ERA5 through Open-Meteo and the HydroShare sets, are CC BY 4.0,
and ECCC's end-use licence allows the same uses with attribution. The federal sources are U.S. public domain. CC0 would claim
more than the CC BY sources allow, since they require attribution; a non-commercial or share-alike license would add limits no
source imposes. Every deposit's description carries the attribution lines these sources ask for (`waterledger.national.doi.attribution`).

## The sources

| Source | In | Terms | Derived files under CC BY 4.0 | Attribution |
|---|---|---|---|---|
| Copernicus ERA5 (C3S Climate Data Store), doi:10.24381/cds.adbb2d47 | all (cells) | CC BY 4.0: the dataset now carries the CDS "CC-BY licence (rev. 1)", no longer the Licence to use Copernicus Products ([licence](https://cds.climate.copernicus.eu/licences/cc-by), [dataset](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels?tab=overview)) | yes, with attribution | cite the DOI; the manifest's "Generated using Copernicus Climate Change Service information 2026 ..." sentence. The CC-BY page gives no sentence of its own, so the older licence's wording is kept |
| Open-Meteo's open-data copy of ERA5 (s3://openmeteo) | all (cells) | CC BY 4.0 ([registry](https://registry.opendata.aws/open-meteo/), [licence](https://open-meteo.com/en/licence), [repository](https://github.com/open-meteo/open-data)) | yes, with attribution | "Weather data by Open-Meteo.com", and that it was changed |
| ECCC hourly station records, through MSC GeoMet (api.weather.gc.ca, climate-hourly) | MI, OH, MN, NY (shore corrections) | ECCC Data Servers End-use Licence, version 2.1.1 (Aug 2026): copying, changes, redistribution and commercial use allowed, with attribution ([licence](https://eccc-msc.github.io/open-data/en/licence/)). The address the manifests name (`.../open-data/licence/readme_en/`) now returns 404; new manifests name the current page | yes, with attribution | "Data source: Environment and Climate Change Canada", or the manifest's "Contains information licenced under the Data Server End-use Licence ..." sentence. Name GeoMet, not climate.weather.gc.ca: that site's Limited Use licence passes redistribution limits on to recipients |
| NOAA NCEI ISD (ISD-Lite), climate divisions, Climate at a Glance; NWS Atlas 14; NOAA GLERL | all | U.S. government work (17 U.S.C. 105); NWS: "public domain, unless specifically noted otherwise" ([NWS](https://www.weather.gov/disclaimer)); Atlas 14 "can be freely used" ([HDSC FAQ](https://www.weather.gov/owp/hdsc_faqs)). NCEI has no license page of its own. GLERL's notice page could not be reached | yes | ISD: NOAA NCEI (2001), Global Surface Hourly; nClimDiv: Vose et al. 2014, doi:10.7289/V5M32STR; Atlas 14: its volume |
| U.S. Census Bureau TIGERweb | all | no copyright (17 U.S.C. 105); "cite the Census Bureau as the source" (TIGER/Line technical documentation, sec. 1.2, [PDF](https://www2.census.gov/geo/pdfs/maps-data/data/tiger/tgrshp2024/TGRSHP2024_TechDoc.pdf)); no TIGERweb page of its own | yes | U.S. Census Bureau |
| U.S. EPA: CWS service area boundaries, SDWIS, ECHO, ATTAINS | all | EPA Standard Open Data License: public domain by default ([license](https://edg.epa.gov/EPA_Data_License.html)) | yes | requested, not required. The service areas are modeled estimates, which the snapshots already say |
| EPA CWNS 2022, through Hodson et al. 2026 (HydroShare) | all | CC BY 4.0 ([resource](https://www.hydroshare.org/resource/3dab07fd628a4af2ba812f038b1af89f/)) | yes, with attribution | Hodson et al. (2026), Clean Watersheds Needs Surveys (1984-2022), HydroShare |
| USGS Watershed Boundary Dataset; USGS 2015 county water use, revised, doi:10.5066/P14Q6AVK | all | U.S. public domain ([USGS](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits)); the data release is CC0 1.0 | yes (the county file under `inputs/` too) | U.S. Geological Survey; Sleckman, Ross and Cook (2026), doi:10.5066/P14Q6AVK |
| Natural Earth 1:50m lakes | all | public domain ([terms](https://www.naturalearthdata.com/about/terms-of-use/)) | yes | optional: "Made with Natural Earth" |
| HIFLD Electric Retail Service Territories (Oak Ridge National Laboratory; PNNL's copy) | all | HIFLD Open closed Aug 26, 2025. PNNL's live copy states no terms. HIFLD's own metadata, read through Penn State's copy, says "None (Public Domain Information)" ([metadata copy](https://www.datacommons.psu.edu/metadata/Electric%20Retail%20Service%20Territories-metadata.html); archive doi:10.3886/E239091V1) | yes (U.S. government work) | requested: ORNL / HIFLD (2024), PNNL's copy |
| U.S. EIA (EIA-861) | all | public domain ([EIA](https://www.eia.gov/about/copyrights_reuse.php)) | yes | "Source: U.S. Energy Information Administration" |
| LBNL Water IMPACT (Siddik, Shehabi, Rao and Marston; HydroShare), after Siddik et al. 2024, doi:10.1029/2024WR038350 | all (power plant water) | CC BY 4.0 ([resource](https://www.hydroshare.org/resource/2f54448714554f83b9655da108f0fd3f/)). It has no DOI and can change, so its file and access date are kept | yes, with attribution | the HydroShare resource and the paper |
| Michigan EGLE Wellogic | MI | ArcGIS item licence field: "there are no restrictions on the use, reproduction, or distribution" ([item](https://www.arcgis.com/home/item.html?id=58c98df11b6a411c97b8aeb839a695ad)) | yes | requested: Michigan EGLE, Wellogic. The State's "as is" disclaimer applies |
| Michigan DNR trout streams | MI | ArcGIS item: a public record with "no restrictions on the use, reproduction, or distribution" ([item](https://www.arcgis.com/home/item.html?id=cb3a0e7672244bb5ace8dd7c176d0a0f)) | yes | Michigan DNR, Institute for Fisheries Research, NHD |
| MPSC Electric Utility Service Areas | MI | ArcGIS item: "Access Constraints: None", no restrictions on use, reproduction or distribution; "Dataset Credit: State of Michigan" ([item](https://www.arcgis.com/home/item.html?id=0e5d879b789d496f96d7dba37259b9bd)) | yes, with credit | State of Michigan |
| EGLE's 2026 Integrated Report through EPA ATTAINS | MI | EPA's open data license, as above | yes | Michigan EGLE through U.S. EPA ATTAINS |
| Michigan EGLE Water Use Data, 2025 | MI (`inputs/`, county table with facility names removed) | **no stated terms read.** The EGLE page refuses automated reading. Michigan.gov's site-wide policy, seen only in search snippets ([policies](https://www.michigan.gov/policies)), says commercial "duplication or use of any content" is prohibited | **unclear** | requested: Michigan EGLE, Water Use Reporting Program |
| Ohio DNR Water Withdrawal Facility Registration | OH (`inputs/`, the facility list) | ArcGIS item licence field: "general information only", "not intended for resale", ODNR "reserves the publication rights"; "if these data are used in the compilation of other data sets or maps for distribution or publication, this source must be referenced" ([item](https://www.arcgis.com/home/item.html?id=c99af8cc65bf4f0ca8398efa8eea0d37)) | **unclear** for the copy; derived county totals with the reference are what its terms foresee | required: Ohio DNR, Division of Water Resources |
| Virginia DEQ Annual Water Resources Report, Appendix 2, Table 21 | VA (`inputs/`, the table) | **no stated terms found**: none in the report ([PDF](https://rga.lis.virginia.gov/Published/2025/RD1017/PDF)) or on its host; DEQ's own pages refuse automated reading. Virginia FOIA gives access, not a reuse license | **unclear** for the copy; low practical risk (factual figures in a report to the General Assembly) | Virginia DEQ, Annual Water Resources Report |
| Texas Water Development Board, Historical Water Use Estimates | TX (`inputs/`, the county table) | TWDB "freely grants permission to copy and distribute its materials" ([policies](https://www.twdb.texas.gov/policies/site/index.asp)) | yes | requested: Texas Water Development Board |
| PUCT certified electric service areas (unofficial GIS layers) | TX (`layers.json` utilities: which utilities serve each place, with shares; no geometry) | each layer's licence field: "Use is limited to the individuals identified in a Master Service Agreement with Platts"; described as unofficial, "original data source Platts" ([IOU](https://www.arcgis.com/home/item.html?id=f7edde48d50140fe93a6fd4797693a9c), [COOP_DIST](https://www.arcgis.com/home/item.html?id=8bd7d46e88354017a8cbb6af96c65d0c), [MUNI](https://www.arcgis.com/home/item.html?id=60fe2d79f2fc45caa6b2701c182c71fc)) | **no, as stated** | n/a |

Sources a state's files cite as model parameters (the cooling literature, ASHRAE, maker sheets) are cited, not redistributed, and
are outside this table.

## Each state

| State | Sources beyond the shared set | Under CC BY |
|---|---|---|
| MI | ECCC; EGLE water use (`inputs/`), Wellogic, DNR trout streams, MPSC territories, EGLE's 2026 ATTAINS units | yes, `inputs/` excepted |
| OH | ECCC; ODNR facility registration (`inputs/`) | yes, `inputs/` excepted |
| VA | DEQ Table 21 (`inputs/`) | yes, `inputs/` excepted |
| TX | TWDB county use (`inputs/`); PUCT service areas (layers.json) | **waits on the PUCT decision** |
| MN, NY | ECCC | yes |
| AZ, GA, IL, IN, PA, WI | none | yes |

## Decisions for Andrew

1. **Texas: the PUCT service areas.** Texas's `layers.json` holds, for each place, the utilities whose PUCT certified areas reach
   it, with shares. It holds facts derived by overlay, not the layers' geometry, but the only stated term on the layers limits
   their use to Platts subscribers. The term may be boilerplate left from Platts's original metadata on layers PUCT has since
   edited, but it is the only one stated. Options:
   - hold Texas's deposit and ask PUCT in writing whether the layers may be used and their derived assignments published
     (recommended);
   - deposit Texas as it is, as factual assignments that carry no geometry;
   - rebuild Texas's utilities from HIFLD alone, which changes its numbers and undoes a measured improvement (no).

   The same file is already public at data.waterledger.org, so the question stands whether or not Texas is deposited.
2. **The `inputs/` copies.** Keeping them in the zip but outside the CC BY grant is proposed, since the deposit is the snapshot
   exactly as published. The other choice is to ask EGLE, ODNR and Virginia DEQ for written permission and drop the exception.
3. **Michigan.gov's terms** need a person to read them: michigan.gov refuses automated reading, so its no-commercial-use clause
   was seen only in search snippets. It bears only on the EGLE table under `inputs/`, which the proposal already keeps out of the
   CC BY grant.

Not decisions, but worth knowing: NOAA GLERL's notice page could not be reached (its data are a federal work), HIFLD's
public-domain statement survives only in copies of its metadata, and the HydroShare Water IMPACT resource can change. Record
access dates where the terms depend on them.
