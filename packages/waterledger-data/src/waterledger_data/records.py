"""Readers for the public records that drive and check a basin study's existing water users (design 0028, decision 10):
EPA ECHO's discharge monitoring reports (DMRs), SDWIS water systems, and each state's withdrawal reports (Michigan EGLE,
Virginia DEQ, Texas TWDB). Every study and Basinworks' packs call them; a component never fetches.

Each reader parses the agency's file as it is served (or a study's reduction of it, where noted) into a tidy DataFrame
with facility names kept: a study needs them, unlike the site's layers (waterledger_data.egle drops them). The
`*_record` functions turn one user's rows into the form waterledger_models.users.frame.read_record takes (a period
column, date, month or year, and withdrawal_m3 or return_m3), so a DeclaredUserBmi replays or is held to it:

    rec = records.twdb_record(records.twdb_intake("intake_municipal_G.csv"), "0270001")
    DeclaredUserBmi().initialize({"start_date": "2010-01-01", "mode": "constrained", "record": rec, ...})

Volumes: 1 US gallon = 3.785411784 L (exact); one million gallons a day = 3785.411784 m3 a day.
Sources:
    ECHO DMRs     https://echodata.epa.gov/echo/eff_rest_services.download_effluent_chart?p_id=<permit> (one row per DMR value)
    SDWIS         https://echodata.epa.gov/echo/sdw_rest_services (get_systems, then get_download)
    EGLE          Michigan's annual water use data, facility files (https://www.michigan.gov/egle/, Water Use Reporting)
    Virginia DEQ  the statewide monthly withdrawal export (million gallons by month and measuring point)
    TWDB          SARA reports 16 (municipal intake by public water system) and 17 (industrial), monthly gallons
                  (https://www3.twdb.texas.gov/apps/SARA/reports/list)
"""
from __future__ import annotations

import calendar
import re
from pathlib import Path

import numpy as np
import pandas as pd

GAL_M3 = 3.785411784e-3
MGD_M3_DAY = 3785.411784
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _paths(paths):
    if isinstance(paths, (str, Path)):
        p = Path(paths)
        return sorted(p.glob("*.csv")) if p.is_dir() else [p]
    return [Path(p) for p in paths]


def _not_html(path):
    head = Path(path).read_bytes()[:512].lstrip(b"\xef\xbb\xbf").lstrip().lower()
    if head.startswith(b"<html") or head.startswith(b"<!doctype"):
        raise ValueError(f"{path} is a web page, not the report's CSV (an error or a redirect the export returned): fetch it again")


def _num(s):
    """Numbers as the agencies write them: thousands commas, blanks as NaN."""
    return pd.to_numeric(s.astype(str).str.replace(",", "", regex=False).str.strip().replace({"": None, "nan": None}), errors="coerce")


def _days_in_month(month):
    y, m = (int(x) for x in str(month)[:7].split("-"))
    return calendar.monthrange(y, m)[1]


# ---------------------------------------------------------------------------------------------------------------------
# ECHO discharge monitoring reports
ECHO_DMR = "https://echodata.epa.gov/echo/eff_rest_services.download_effluent_chart"
FLOW = "50050"                             # Flow, in conduit or thru treatment plant
FLOW_STATS = ("DAILY AV", "MO AVG", "MO AV")   # a month's mean daily flow, in the order taken when a permit reports several
NO_DISCHARGE = "C"                         # NODI C: no discharge in the period


def echo_dmr(paths):
    """ECHO's DMR downloads (one CSV per permit or per permit and years; a directory of them) as one row per value:
    permit, outfall, location, parameter_code, parameter, statistic, period_end (date), value (in the standard unit),
    unit, nodi, limit. Duplicates across overlapping downloads are dropped.

    A study's reduction with columns permit, outfall, month, mgd and stat or statistic (the Little River's
    dmr_monthly.csv, the Rappahannock's discharge_flows.csv) is read too, as flow (50050) at the effluent."""
    rows = []
    for p in _paths(paths):
        _not_html(p)
        d = pd.read_csv(p, dtype=str)
        if d.empty:
            continue
        if "npdes_id" in d.columns:
            rows.append(pd.DataFrame({
                "permit": d.npdes_id.str.strip(), "outfall": d.perm_feature_nmbr.str.strip(),
                "location": d.monitoring_location_desc.fillna(""), "parameter_code": d.parameter_code.str.strip(),
                "parameter": d.parameter_desc, "statistic": d.statistical_base_short_desc.fillna(""),
                "period_end": pd.to_datetime(d.monitoring_period_end_date, format="%m/%d/%Y"),
                "value": _num(d.dmr_value_standard_units), "unit": d.standard_unit_desc.fillna(""), "nodi": d.nodi_code.fillna(""),
                "limit": _num(d.limit_value_standard_units)}))
        elif {"permit", "month", "mgd"} <= set(d.columns):
            stat = d["stat"] if "stat" in d.columns else d.get("statistic", pd.Series("MO AVG", index=d.index))
            month = pd.to_datetime(d.month.str[:7] + "-01")
            rows.append(pd.DataFrame({
                "permit": d.permit.str.strip(), "outfall": d.get("outfall", pd.Series("", index=d.index)).fillna("").str.zfill(3),
                "location": "Effluent Gross", "parameter_code": FLOW, "parameter": "Flow", "statistic": stat.fillna(""),
                "period_end": month + pd.offsets.MonthEnd(0), "value": _num(d.mgd), "unit": "MGD",
                "nodi": d.get("nodi", pd.Series("", index=d.index)).fillna(""), "limit": np.nan}))
        else:
            raise ValueError(f"{p}: not an ECHO DMR download (npdes_id, ...) nor a reduction (permit, month, mgd)")
    if not rows:
        return pd.DataFrame(columns=["permit", "outfall", "location", "parameter_code", "parameter", "statistic", "period_end",
                                     "value", "unit", "nodi", "limit"])
    out = pd.concat(rows, ignore_index=True)
    return out.drop_duplicates().reset_index(drop=True)


def dmr_flow(dmr, permits=None, outfalls=None, statistics=FLOW_STATS):
    """Each permit's monthly mean effluent flow from echo_dmr's rows: flow (50050) at the effluent's gross monitoring
    location (not a supplementary one), the month's mean daily flow (DAILY AV, else MO AVG), summed over the permit's
    outfalls. NODI C (no discharge) is a zero; other NODI codes and missing months are gaps (NaN), and a month with any
    outfall's gap is a gap, so a gap stays a gap. Returns permit, month (YYYY-MM), mgd, m3_day, outfalls."""
    d = dmr[(dmr.parameter_code == FLOW) & dmr.location.str.startswith("Effluent Gross")
            & ~dmr.location.str.contains("Supplementary") & dmr.statistic.isin(statistics)].copy()
    if permits is not None:
        d = d[d.permit.isin([permits] if isinstance(permits, str) else permits)]
    if outfalls is not None:
        d = d[d.outfall.isin(outfalls)]
    bad = set(d.unit) - {"MGD", ""}
    if bad:
        raise ValueError(f"DMR flow in {sorted(bad)}, not MGD")
    d.loc[d.value.isna() & (d.nodi == NO_DISCHARGE), "value"] = 0.0
    d["month"] = d.period_end.dt.strftime("%Y-%m")
    d["rank"] = d.statistic.map({s: i for i, s in enumerate(statistics)})
    d = d.sort_values("rank").drop_duplicates(["permit", "outfall", "month"])
    g = d.groupby(["permit", "month"])
    out = g.value.agg(lambda s: s.sum() if s.notna().all() else np.nan).rename("mgd").reset_index()
    out["outfalls"] = g.outfall.nunique().to_numpy()
    out["m3_day"] = out.mgd * MGD_M3_DAY
    return out[["permit", "month", "mgd", "m3_day", "outfalls"]].sort_values(["permit", "month"]).reset_index(drop=True)


def dmr_record(flow, permit, part="return"):
    """One permit's monthly flow as a record (month, <part>_m3_day): a plant's or a discharger's DMRs, to replay a user's
    return or to check one (part "return"), or a discharge replayed as withdrawal (part "withdrawal": a groundwater
    cleanup pumping what it discharges)."""
    f = flow[flow.permit == permit]
    if f.empty:
        raise ValueError(f"no DMR flow for {permit}")
    return pd.DataFrame({"month": f.month.to_numpy(), f"{part}_m3_day": f.m3_day.to_numpy()})


# ---------------------------------------------------------------------------------------------------------------------
# SDWIS water systems
SDWIS_COLUMNS = {   # ours: (ECHO's SDW download, SDWIS/Fed's Water System Summary)
    "pwsid": ("PWSId", "PWS ID"), "name": ("PWSName", "PWS Name"), "type": ("PWSTypeDesc", "PWS Type"),
    "source": ("PrimarySourceDesc", "Primary Source"), "population": ("PopulationServedCount", "Population Served Count"),
    "activity": ("PWSActivityDesc", "Activity Status"), "owner": ("OwnerDesc", "Owner Type"), "gw_sw": ("GwSwCode", "GW/SW Code"),
    "counties": ("CountiesServed", "Counties Served"), "cities": ("CitiesServed", "Cities Served"),
    "connections": ("ServiceConnectionsCount", "Service Connections Count"),
}


def sdwis(paths):
    """Public water systems from ECHO's SDW download (sdw_rest_services get_download) or SDWIS/Fed's Water System
    Summary export: pwsid, name, type, source, population, activity, owner, gw_sw, counties, cities, connections (where
    the file has them). One row per system; a system in several files (one per county) once."""
    frames = []
    for p in _paths(paths):
        _not_html(p)
        d = pd.read_csv(p, dtype=str, encoding="utf-8-sig")
        cols = {}
        for ours, names in SDWIS_COLUMNS.items():
            hit = next((n for n in names if n in d.columns), None)
            if hit is not None:
                cols[ours] = d[hit]
        if "pwsid" not in cols:
            raise ValueError(f"{p}: not an SDWIS export (no PWSId)")
        f = pd.DataFrame(cols)
        for k in ("population", "connections"):
            if k in f:
                f[k] = _num(f[k])
        frames.append(f)
    out = pd.concat(frames, ignore_index=True)
    return out.drop_duplicates("pwsid").reset_index(drop=True)


# ---------------------------------------------------------------------------------------------------------------------
# Michigan EGLE: annual water use by facility
EGLE_COLUMNS = {"Facility": "facility", "SubFacility": "subfacility", "Purpose": "purpose", "County": "county",
                "Gallons from Great Lakes": "great_lakes_gal", "Gallons from Inland Surface Water": "inland_surface_gal",
                "Gallons from Groundwater": "groundwater_gal", "Total Gallons": "total_gal", "Year": "year"}


def egle_withdrawals(path):
    """EGLE's yearly facility water use file (xlsx as downloaded: every sheet; rows a sheet repeats from another are read
    once), names kept: facility, subfacility, purpose, county, great_lakes_gal, inland_surface_gal,
    groundwater_gal, total_gal, year. Volumes are annual US gallons, as EGLE reports them."""
    sheets = pd.read_excel(path, sheet_name=None)
    frames = []
    for name, d in sheets.items():
        if "Facility" not in d.columns or "Total Gallons" not in d.columns:
            continue
        frames.append(d[[c for c in EGLE_COLUMNS if c in d.columns]].rename(columns=EGLE_COLUMNS))
    if not frames:
        raise ValueError(f"{path}: no sheet with EGLE's facility columns (Facility, ..., Total Gallons)")
    # a row's count is its most in any one sheet: the 2025 file's Sheet1 has nearly every row and its cws and ag sheets
    # repeat parts of it (ag adds 7 livestock rows Sheet1 lacks), while older files split purposes across sheets; two
    # identical rows in one sheet (farms' names are withheld, "farm") stay two
    keyed = [f.assign(_n=f.groupby(list(f.columns), dropna=False).cumcount()) for f in frames]
    out = pd.concat(keyed, ignore_index=True).drop_duplicates().drop(columns="_n").reset_index(drop=True)
    for c in ("great_lakes_gal", "inland_surface_gal", "groundwater_gal", "total_gal"):
        if c in out:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    out["year"] = pd.to_numeric(out["year"], errors="coerce").astype("Int64")
    return out


def egle_record(egle, facility, subfacility=None, source="total"):
    """One facility's annual volumes as a record (year, withdrawal_m3): `source` total, groundwater, inland_surface or
    great_lakes; a facility with several subfacilities is summed unless one is named. Several years' files are
    concatenated first (pd.concat of egle_withdrawals)."""
    d = egle[egle.facility == facility]
    if subfacility is not None:
        d = d[d.subfacility == subfacility]
    if d.empty:
        raise ValueError(f"no EGLE rows for {facility!r}")
    col = "total_gal" if source == "total" else f"{source}_gal"
    y = d.groupby("year")[col].sum(min_count=1)
    return pd.DataFrame({"year": [str(int(k)) for k in y.index], "withdrawal_m3": (y * GAL_M3).to_numpy()})


# ---------------------------------------------------------------------------------------------------------------------
# Virginia DEQ: monthly withdrawals by measuring point
VA_ID = {"Source Type": "source_type", "MP Name": "mp_name", "CEDS Facility Id": "facility_id", "Facility": "facility",
         "Use Type": "use_type", "Locality": "locality", "Drought Region": "drought_region", "HUC12": "huc12",
         "Permit Number": "permit", "Permit Classification": "permit_class", "GW Frac": "gw_frac"}


def virginia_deq(path):
    """Virginia DEQ's monthly withdrawals by measuring point, one row per point and month: facility, mp_name,
    source_type, use_type, locality, huc12, permit, month (YYYY-MM), mg (million gallons in the month), mgd.

    Reads DEQ's statewide export (one column per month, "Jan 1982" ..., in million gallons) or a study's long form of it
    (Facility, MP Name, Source Type, ..., month, mg, mgd: the Rappahannock's withdrawals_monthly.csv)."""
    _not_html(path)
    d = pd.read_csv(path, dtype=str, encoding="utf-8-sig", low_memory=False)
    months = [c for c in d.columns if re.fullmatch(r"[A-Z][a-z]{2} \d{4}", c)]
    ids = [c for c in VA_ID if c in d.columns]
    if months:
        long = d.melt(id_vars=ids, value_vars=months, var_name="m", value_name="mg")
        long["month"] = pd.to_datetime(long.m, format="%b %Y").dt.strftime("%Y-%m")
        long["mg"] = _num(long.mg)
        long = long.drop(columns="m").dropna(subset=["mg"])
    elif {"Facility", "month", "mg"} <= set(d.columns):
        long = d[ids + ["month", "mg"]].copy()
        long["month"] = long.month.str[:7]
        long["mg"] = _num(long.mg)
    else:
        raise ValueError(f"{path}: not DEQ's monthly withdrawal export (Mon YYYY columns) nor its long form (Facility, month, mg)")
    long = long.rename(columns=VA_ID)
    long["mgd"] = long.mg / long.month.map(_days_in_month)
    return long.sort_values(["facility", "mp_name", "month"]).reset_index(drop=True)


def virginia_record(deq, facility, mp_names=None, groundwater=None):
    """A facility's (or some of its measuring points') monthly withdrawals as a record (month, withdrawal_m3), summed
    over its points; `groundwater` True or False keeps one source type."""
    d = deq[deq.facility == facility]
    if mp_names is not None:
        d = d[d.mp_name.isin(mp_names)]
    if groundwater is not None:
        d = d[d.source_type.str.startswith("Ground") == groundwater]
    if d.empty:
        raise ValueError(f"no DEQ rows for {facility!r}")
    m = d.groupby("month").mg.sum(min_count=1)
    return pd.DataFrame({"month": m.index.to_numpy(), "withdrawal_m3": (m * 1e6 * GAL_M3).to_numpy()})


# ---------------------------------------------------------------------------------------------------------------------
# Texas TWDB: monthly intake by public water system (report 16) and industrial facility (report 17)
TWDB_COLUMNS = {   # ours: the names in reports 16 and 17 (they differ between the two)
    "year": ("Year",), "survey_no": ("TWDB_Survey_No",), "organization": ("Organization",), "population": ("Population_Served",),
    "water_type": ("Water_Type",), "supply": ("Purchasd___Self_Supplied", "Purchased___Self_Supplied"),
    "region": ("Region_Used",), "county_used": ("County_Used",), "basin_used": ("Basin_Used",),
    "source_county": ("Source_County", "County_Source"), "source_basin": ("Source_Basin", "Basin_Source"),
    "aquifer": ("Aquifer_Source",), "surface_source": ("Surface_Water_Source",), "seller": ("Seller_Name",),
    "wells": ("Active_Wells",), "naics": ("NAICS",), "estimated": ("TWDB_Estimated_Volume", "TWDB_Estimation"),
    "total_gal": ("Total_Intake__Gallons_", "Total_Intake_Gallons"),
}
# SSRS names two of report 17's month columns after its text boxes; they are April and May, in place
TWDB_MONTH_ALIASES = {"textbox63": "Apr", "textbox64": "May"}


def twdb_intake(paths):
    """TWDB's intake reports (SARA report 16, municipal, or 17, industrial; CSV as exported, one file per region),
    one row per system, year, source and month: year, survey_no, organization, population (municipal), water_type
    (Ground Water, Surface Water, Reuse), supply (SS self-supplied, Pur purchased), region, county_used, basin_used,
    source_county, source_basin, aquifer, surface_source, seller, wells, naics (industrial), estimated, month (YYYY-MM),
    gallons, m3, annual_gal (the row's year), annual_only, annual_form. A row's months are checked against its total (to 10
    gallons or a millionth). A row TWDB gives only as a year's total has its months NaN, annual_only True and annual_form
    saying which form: "zero months" (reuse, every month 0) or "december" (the year's total entered in December, every
    other month 0). An export that returned a web page (an SSRS error) is refused."""
    frames = []
    for p in _paths(paths):
        _not_html(p)
        d = pd.read_csv(p, dtype=str, encoding="utf-8-sig").rename(columns=TWDB_MONTH_ALIASES)
        if "TWDB_Survey_No" not in d.columns or not all(m in d.columns for m in MONTHS):
            raise ValueError(f"{p}: not a TWDB intake report (TWDB_Survey_No and Jan-Dec)")
        cols = {}
        for ours, names in TWDB_COLUMNS.items():
            hit = next((n for n in names if n in d.columns), None)
            if hit is not None:
                cols[ours] = d[hit].str.strip() if ours not in ("population", "wells", "total_gal") else _num(d[hit])
        wide = pd.DataFrame(cols)
        gal = pd.DataFrame({m: _num(d[m]) for m in MONTHS})
        wide["annual_only"] = False
        wide["annual_form"] = None
        if "total_gal" in wide:
            # TWDB reports reuse as a year's total with every month 0 (272 of report 16's region G rows, all Reuse), and
            # enters many other years as the year's total in December with every other month 0 (2,832 source-rows of
            # regions G and K since 1999, most in 1999-2002 and 2008, against 3 to 35 rows with only one other month):
            # those months are unknown, not zero, so they are NaN and the year's total is kept in annual_gal. A source
            # truly used only in December reads the same way [A].
            g0 = gal.fillna(0)
            zero = (g0.sum(axis=1) == 0) & (wide.total_gal > 0)
            dec = (g0.drop(columns="Dec").sum(axis=1) == 0) & (g0["Dec"] > 0) & \
                ((g0["Dec"] - wide.total_gal).abs() <= np.maximum(10.0, 1e-6 * wide.total_gal.abs()))
            annual = zero | dec
            gal.loc[annual] = np.nan
            wide["annual_only"] = annual
            wide.loc[zero, "annual_form"] = "zero months"
            wide.loc[dec, "annual_form"] = "december"
            off = (gal.sum(axis=1, min_count=1) - wide.total_gal).abs().where(~annual, 0.0)
            if (off > np.maximum(10.0, 1e-6 * wide.total_gal.abs())).any():      # TWDB's own rounding: 2 gallons in two 2011 rows
                i = off.idxmax()
                raise ValueError(f"{p}: row {i} ({wide.organization[i]} {wide.year[i]}): months don't sum to its total")
        wide["file"] = p.name
        for i, m in enumerate(MONTHS):
            f = wide.copy()
            f["month"] = f.year + "-" + f"{i + 1:02d}"
            f["gallons"] = gal[m].to_numpy()
            frames.append(f)
    out = pd.concat(frames, ignore_index=True)
    out["m3"] = out.gallons * GAL_M3
    keys = ["survey_no", "year", "month", "water_type", "supply", "source_county", "aquifer", "surface_source", "seller", "gallons"]
    out = out.drop_duplicates([k for k in keys if k in out.columns])
    out = out.rename(columns={"total_gal": "annual_gal"})
    return out.sort_values(["survey_no", "month"]).reset_index(drop=True)


def twdb_record(intake, survey_no, supply=("SS",), water_types=("Ground Water", "Surface Water"), first=None, last=None):
    """A system's monthly intake as a record (month, withdrawal_m3): by default what it withdraws itself (self-supplied
    ground and surface water), not what it buys from another system or reuses, which another user withdrew; summed over
    its sources. `supply` ("SS", "Pur") and `water_types` (with "Reuse") widen it. A month where any of its rows is given
    only as a year's total (annual_only) is NaN, a gap, rather than the sum of the rest."""
    d = intake[(intake.survey_no == str(survey_no)) & intake.supply.isin(supply) & intake.water_type.isin(water_types)]
    if first is not None:
        d = d[d.month >= first]
    if last is not None:
        d = d[d.month <= last]
    if d.empty:
        raise ValueError(f"no TWDB intake for {survey_no} ({supply}, {water_types})")
    m = d.groupby("month").m3.sum(min_count=1)
    m[d.groupby("month").annual_only.any()] = np.nan
    return pd.DataFrame({"month": m.index.to_numpy(), "withdrawal_m3": m.to_numpy()})
