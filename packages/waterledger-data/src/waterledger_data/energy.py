"""Electric utilities in any state (national tier): retail service territories (HIFLD, Oak Ridge National Laboratory; the
live copy is PNNL's, since HIFLD Open closed on Aug 26, 2025), joined to places by area; each utility's balancing
authority; and the water used at power plants per kWh there (Siddik et al. 2024, tables/grid_water_2022.csv). Sales,
customers and peaks come from EIA-861 by state (power.utility_loads). Cached under <cache>/energy/."""
import csv, json, os, re

import geopandas as gpd
import shapely

from waterledger_data.config import CACHE
from waterledger_data.places import _get

RAW = os.path.join(CACHE, "energy")
TERRITORIES = "https://eedgis.pnnl.gov/arcgis/rest/services/Hosted/Electric_Service_Territories/FeatureServer/0/query"
ALBERS = 5070
TABLE = os.path.join(os.path.dirname(__file__), "tables", "grid_water_2022.csv")
STATE_TABLE = os.path.join(os.path.dirname(__file__), "tables", "state_power_water_2024.csv")
FUEL_TABLE = os.path.join(os.path.dirname(__file__), "tables", "state_fuel_water_2024.csv")

# HIFLD control area names -> EIA-930 balancing authority codes (as in the grid water table). Areas without a code in
# the table (New Brunswick, Hawaii, Alaska, OVEC, Electric Energy Inc., PowerSouth, New Smyrna Beach) map to None.
BALANCING_AUTHORITIES = {
    "MIDCONTINENT INDEPENDENT TRANSMISSION SYSTEM OPERATOR, INC..": "MISO", "SOUTHWEST POWER POOL": "SWPP",
    "PJM INTERCONNECTION, LLC": "PJM", "TENNESSEE VALLEY AUTHORITY": "TVA", "SOUTHERN COMPANY SERVICES, INC. - TRANS": "SOCO",
    "ELECTRIC RELIABILITY COUNCIL OF TEXAS, INC.": "ERCO", "BONNEVILLE POWER ADMINISTRATION": "BPAT", "ISO NEW ENGLAND INC.": "ISNE",
    "ASSOCIATED ELECTRIC COOPERATIVE, INC.": "AECI", "WESTERN AREA POWER ADMINISTRATION - ROCKY MOUNTAIN REGION": "WACM",
    "NEW YORK INDEPENDENT SYSTEM OPERATOR": "NYIS", "DUKE ENERGY PROGRESS EAST": "CPLE", "DUKE ENERGY CAROLINAS": "DUK",
    "PACIFICORP - EAST": "PACE", "CALIFORNIA INDEPENDENT SYSTEM OPERATOR": "CISO",
    "WESTERN AREA POWER ADMINISTRATION - DESERT SOUTHWEST REGION": "WALC", "PUBLIC SERVICE COMPANY OF COLORADO": "PSCO",
    "SOUTH CAROLINA PUBLIC SERVICE AUTHORITY": "SC", "PUBLIC SERVICE COMPANY OF NEW MEXICO": "PNM",
    "LOUISVILLE GAS AND ELECTRIC COMPANY AND KENTUCKY UTILITIES": "LGEE", "DUKE ENERGY FLORIDA INC": "FPC",
    "ARIZONA PUBLIC SERVICE COMPANY": "AZPS", "NEVADA POWER COMPANY": "NEVP", "NORTHWESTERN ENERGY (NWMT)": "NWMT",
    "FLORIDA MUNICIPAL POWER POOL": "FMPP", "AVISTA CORPORATION": "AVA", "SEMINOLE ELECTRIC COOPERATIVE": "SEC",
    "WESTERN AREA POWER ADMINISTRATION UGP WEST": "WAUW", "SOUTHWESTERN POWER ADMINISTRATION": "SPA",
    "BALANCING AUTHORITY OF NORTHERN CALIFORNIA": "BANC", "FLORIDA POWER & LIGHT COMPANY": "FPL",
    "SOUTH CAROLINA ELECTRIC & GAS COMPANY": "SCEG", "PUGET SOUND ENERGY": "PSEI", "LOS ANGELES DEPARTMENT OF WATER AND POWER": "LDWP",
    "PACIFICORP - WEST": "PACW", "IDAHO POWER COMPANY": "IPCO", "TAMPA ELECTRIC COMPANY": "TEC", "PUD NO. 1 OF DOUGLAS COUNTY": "DOPD",
    "CITY OF TACOMA, DEPARTMENT OF PUBLIC UTILITIES, LIGHT DIVISION": "TPWR", "PORTLAND GENERAL ELECTRIC COMPANY": "PGE",
    "SALT RIVER PROJECT": "SRP", "TUCSON ELECTRIC POWER COMPANY": "TEPC", "JEA": "JEA", "SOUTHEASTERN POWER ADMINISTRATION": "SEPA",
    "IMPERIAL IRRIGATION DISTRICT": "IID", "PUBLIC UTILITY DISTRICT NO. 2 OF GRANT COUNTY, WASHINGTON": "GCPD", "CITY OF HOMESTEAD": "HST",
    "TURLOCK IRRIGATION DISTRICT": "TIDC", "SEATTLE CITY LIGHT": "SCL", "PUBLIC UTILITY DISTRICT NO. 1 OF CHELAN COUNTY": "CHPD",
    "GAINESVILLE REGIONAL UTILITIES": "GVL", "CITY OF TALLAHASSEE": "TAL", "EL PASO ELECTRIC COMPANY": "EPE",
}


def grid_water():
    """{balancing authority: {"consumed_excl_hydro", "consumed_incl_hydro", "withdrawn_excl_hydro"} in L/kWh, 2022}."""
    return {r["ba"]: {"consumed_excl_hydro": float(r["consumed_l_per_kwh_excl_hydro"]), "consumed_incl_hydro": float(r["consumed_l_per_kwh_incl_hydro"]),
                      "withdrawn_excl_hydro": float(r["withdrawn_l_per_kwh_excl_hydro"])} for r in csv.DictReader(open(TABLE, encoding="utf-8"))}


L_KWH_TO_GAL_MWH = 1000 / 3.785411784
# Natural gas combined cycle with cooling towers: Macknick et al. 2012, Table 2 consumption, Table 3 withdrawal; a technology, not a state's mix
NEW_GAS = {"label": "Gas plants", "gal_mwh": 205, "lo": 130, "hi": 300, "wd_gal_mwh": 255, "wd_lo": 150, "wd_hi": 283, "sources": ["macknick2012"],
           "note": "Natural gas combined cycle with cooling towers"}


def pv_share(state=None):
    """PV's share of wind and solar generation in 2024: a state's own, from EIA, for any state in the table with either. A state with neither has no mix of
    its own, and takes the U.S. share, the only figure that favors no state (None asks for it directly)."""
    rows = list(csv.DictReader(open(STATE_TABLE, encoding="utf-8")))
    for r in rows:
        if r["state"] == state and r["pv_share_of_wind_solar"]:
            return float(r["pv_share_of_wind_solar"])
    solar = sum(float(r["solar_share"] or 0) * float(r["net_gen_mwh"]) for r in rows)
    wind = sum(float(r["wind_share"] or 0) * float(r["net_gen_mwh"]) for r in rows)
    return solar / (solar + wind)


def wind_solar(pv_share):
    """The 'wind and solar' option weighted by a state's own 2024 wind and solar generation (pv_share = PV's share of the two):
    Macknick et al. 2012, wind 0 and PV 1 (0 to 5) gal/MWh, withdrawal equal to consumption."""
    g = lambda v: round(pv_share * v, 2)
    return {"label": "Wind and solar", "gal_mwh": g(1), "lo": 0, "hi": g(5), "wd_gal_mwh": g(1), "wd_lo": 0, "wd_hi": g(5),
            "sources": ["macknick2012", "eia_sep2024"], "note": f"Wind 0 and utility solar about 1 (0 to 5) for panel washing, weighted by the state's 2024 wind and solar generation (PV {round(100 * pv_share)}%)"}


def withdrawal_split(wd_gal_mwh, saline_gal_mwh):
    """A power option's withdrawal split into whole gallons of fresh and saline water that add back to it."""
    saline = min(round(saline_gal_mwh), wd_gal_mwh)
    return {"wd_fresh_gal_mwh": wd_gal_mwh - saline, "wd_saline_gal_mwh": saline}


COOLING_WORDS = (("once", "once-through"), ("tower", "towers"), ("pond", "cooling reservoirs"), ("dry", "dry"))


def fuel_options(state, name):
    """A state's coal and nuclear plants as power options, for each it has: factors for how they are cooled (EIA-860, by water body), weighted by
    their 2024 generation (docs/methods/power_water/fuels.py). From Dec 4, 2026 the factors are the thermal plant's energy balance on the fleet's
    2024 heat rates for towers, once-through and dry cooling, and Macknick et al. 2012 medians for cooling reservoirs (design 0026); the ranges
    are Macknick's, widened to take in the balance [A]. Macknick et al. was the source for all of them before. {"coal": factors, "nuclear": factors}, without a fuel the state did not generate with in 2024."""
    out = {}
    for r in csv.DictReader(open(FUEL_TABLE, encoding="utf-8")):
        if r["state"] != state:
            continue
        g, fuel = lambda k: round(float(r[k])), r["fuel"]
        wd = g("withdrawn_gal_mwh")
        how = ", ".join(f"{round(100 * float(r['share_' + k]))}% {w}" for k, w in COOLING_WORDS if round(100 * float(r["share_" + k])))
        out[r["fuel"]] = {"label": f"{name}'s {fuel} plants", "gal_mwh": g("consumed_gal_mwh"), "lo": g("consumed_lo"), "hi": g("consumed_hi"),
                          "wd_gal_mwh": wd, "wd_lo": g("withdrawn_lo"), "wd_hi": g("withdrawn_hi"), **withdrawal_split(wd, wd * float(r["saline_share"])),
                          "sources": ["eia923_2024", "usgs2013", "macknick2012"],
                          "note": f"A plant energy balance on the fleet's 2024 heat rates (Macknick factors for cooling reservoirs) for how {name}'s "
                                  f"{fuel} plants are cooled, weighted by 2024 generation: {how}"}
    return out


BA_FUEL_TABLE = os.path.join(os.path.dirname(__file__), "tables", "ba_fuel_water_2024.csv")


def ba_fuel_water(ba):
    """Water at power plants per MWh by EIA-930 fuel class and month in a balancing authority, 2024 (design 0008; built by
    docs/methods/power_water/ba_fuels.py): {fuel: {"consumed", "withdrawn", "withdrawn_saline"}} of 12 monthly gal/MWh
    arrays, January first. A class EIA-930 reports in the BA with no EIA-923 generation there has the table's fallback row
    (the plants EIA-930 counts in the BA, its region, or the U.S.; model 1.17) [A]; a class with no row takes the U.S.
    factor. Hydro, wind and storage are zero, and solar is zero except where the BA has a concentrating solar plant
    reporting water. None for a BA not in the table (Alaska and Hawaii have none in EIA-930)."""
    import numpy as np
    rows = list(csv.DictReader(open(BA_FUEL_TABLE, encoding="utf-8")))
    us = {r["fuel"]: r for r in rows if r["ba"] == "US"}
    mine = [r for r in rows if r["ba"] == ba]
    if not mine:
        return None
    zero = {"consumed_gal_mwh": "0", "withdrawn_gal_mwh": "0", "withdrawn_saline_gal_mwh": "0"}
    out = {}
    for fuel in ("coal", "gas", "nuclear", "oil", "hydro", "solar", "wind", "geothermal", "storage", "other", "unknown"):
        by_m = {int(r["month"]): r for r in mine if r["fuel"] == fuel and r["consumed_gal_mwh"] != ""}
        src = [by_m.get(m) or us.get("other" if fuel == "unknown" else fuel) or zero for m in range(1, 13)]
        out[fuel] = {k: np.array([float(s[f"{k}_gal_mwh"]) for s in src]) for k in ("consumed", "withdrawn", "withdrawn_saline")}
    return out


BA_EMISSIONS_TABLE = os.path.join(os.path.dirname(__file__), "tables", "ba_fuel_emissions_2023.csv")
EMISSION_SPECIES = ("co2", "nox", "so2", "ch4", "n2o")


def ba_fuel_emissions(ba):
    """Grid emissions per MWh by EIA-930 fuel class in a balancing authority: eGRID2023's annual output emission rates (design 0029,
    tier 1, round 2; built by docs/methods/power_air/ba_fuel_emissions.py): {fuel: {species: lb/MWh}} for CO2, NOx, SO2, CH4 and
    N2O. Coal, gas and oil are eGRID's rates for the class in the BA (the U.S. rate where the BA has none) [A], "other" the BA's
    combustion rate and "unknown" its total rate [A], and the classes that burn nothing zero. The rates are annual. None for a BA
    not in eGRID."""
    with open(BA_EMISSIONS_TABLE, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["ba"] == ba]
    if not rows:
        return None
    return {r["fuel"]: {k: float(r[f"{k}_lb_mwh"]) for k in EMISSION_SPECIES} for r in rows}


# 40 CFR 98 Subpart C, Table C-1: pipeline natural gas, 53.06 kg CO2 per MMBtu (HHV), the factor waterledger_models.gas.upstream and air close on
GAS_CO2_LB_PER_MMBTU = 53.06 * 2.2046226218


GAS_HEAT_RATE_RANGE = (6.0, 15.0)      # MMBtu/MWh (HHV): the best combined cycles to the oldest steam units and peakers [A]


def ba_gas_heat_rate(ba):
    """MMBtu of gas burned (HHV) per MWh of a balancing authority's gas generation: eGRID2023's gas output CO2 rate in the BA (ba_fuel_emissions,
    BAGCO2RT) over Table C-1's 53.06 kg CO2 per MMBtu, so the fuel closes on the same carbon the grid's air does [A: all of the class's CO2 from
    pipeline gas; eGRID's CHP adjustment carries into the rate]. ERCOT 7.42, MISO 7.38, SPP 9.20, the U.S. 7.69 MMBtu/MWh. A BA whose rate is outside
    GAS_HEAT_RATE_RANGE takes the U.S. rate [A]: eGRID gives a zero where it has no gas generation in the BA though EIA-930 may count some (YAD,
    CPLW, TPWR and others), a negative one where the gas units' net generation is negative (HST), and 26 MMBtu/MWh at SCL. For the gas production
    water at the grid's gas plants (grid930.gas_fuel_intensity; design 0014, decision 11 as revised Dec 28, 2026). None for a BA not in eGRID."""
    rates = ba_fuel_emissions(ba)
    if rates is None:
        return None
    us = ba_fuel_emissions("US")["gas"]["co2"] / GAS_CO2_LB_PER_MMBTU
    if "gas" not in rates:
        return us
    hr = rates["gas"]["co2"] / GAS_CO2_LB_PER_MMBTU
    return hr if GAS_HEAT_RATE_RANGE[0] <= hr <= GAS_HEAT_RATE_RANGE[1] else us


def state_power_water(state):
    """Water at power plants per kWh of electricity used in a state, 2024, from plant-reported data (EIA-923 cooling water and
    EIA-860, flagged reports replaced by the factor for the plant's technology and cooling (from Dec 4, 2026 the thermal plant's energy balance
    on the fleet's 2024 heat rates, design 0026; Macknick et al. 2012 medians for cooling reservoirs and biomass, and for every factor before), blended with the main balancing authority by the state's
    net import share, then updated with the 2022 plant reports and Siddik et al. 2024 on the same basis; docs/methods/power_water): {"consumed", "consumed_lo", "consumed_hi", "withdrawn", "withdrawn_lo",
    "withdrawn_hi" (L/kWh), "withdrawn_fresh", "withdrawn_saline" (L/kWh, adding to "withdrawn"; saline includes brackish), "main_ba", "import_share", "wind_share", "solar_share", "pv_share_of_wind_solar", "year"}, or None."""
    num = lambda v: float(v) if v not in ("", None) else None
    for r in csv.DictReader(open(STATE_TABLE, encoding="utf-8")):
        if r["state"] == state and r["consumed_l_per_kwh"]:
            return {"consumed": num(r["consumed_l_per_kwh"]), "consumed_lo": num(r["consumed_lo"]), "consumed_hi": num(r["consumed_hi"]),
                    "withdrawn": num(r["withdrawn_l_per_kwh"]), "withdrawn_lo": num(r["withdrawn_lo"]), "withdrawn_hi": num(r["withdrawn_hi"]),
                    "withdrawn_fresh": num(r["withdrawn_fresh_l_per_kwh"]), "withdrawn_saline": num(r["withdrawn_saline_l_per_kwh"]),
                    "main_ba": r["main_ba"], "import_share": num(r["import_share"]), "wind_share": num(r["wind_share"]),
                    "solar_share": num(r["solar_share"]), "pv_share_of_wind_solar": num(r["pv_share_of_wind_solar"]), "year": 2024}
    return None


def territories(state, bounds):
    """Retail service territories intersecting a state's bounding box (minx, miny, maxx, maxy), as a GeoDataFrame:
    eia_id, name, type, balancing_authority, geometry (WGS84)."""
    path = os.path.join(RAW, f"{state}_territories.json")
    if not os.path.exists(path):
        x0, y0, x1, y1 = bounds
        out, offset = [], 0
        while True:
            d = _get(TERRITORIES, {"where": "1=1", "geometry": f"{x0},{y0},{x1},{y1}", "geometryType": "esriGeometryEnvelope", "inSR": 4326,
                                   "spatialRel": "esriSpatialRelIntersects", "outFields": "id,name,type,cntrl_area,customers,year",
                                   "returnGeometry": "true", "outSR": 4326, "maxAllowableOffset": 0.001, "geometryPrecision": 5,
                                   "resultOffset": offset, "resultRecordCount": 200, "orderByFields": "objectid", "f": "json"}, post=True)
            feats = d.get("features", [])
            out += [{"a": f["attributes"], "rings": f["geometry"]["rings"]} for f in feats if f.get("geometry")]
            if len(feats) < 200 and not d.get("exceededTransferLimit"):
                break
            offset += len(feats)
        os.makedirs(RAW, exist_ok=True)
        json.dump(out, open(path, "w", encoding="utf-8"))
    from waterledger_data.census import _polygon
    from waterledger_data.power import utility_rtos
    rto = utility_rtos()

    def ba(a):
        # the territory layer's control area; where it gives none (Texas delivery companies are listed as NOT AVAILABLE), the one RTO
        # EIA-861 lists the utility in
        uid = int(a["id"]) if str(a["id"]).isdigit() else None
        return BALANCING_AUTHORITIES.get(a["cntrl_area"]) or rto.get(uid)

    rows = [{"eia_id": int(f["a"]["id"]) if str(f["a"]["id"]).isdigit() else None, "name": f["a"]["name"], "type": f["a"]["type"],
             "balancing_authority": ba(f["a"]), "geometry": _polygon(f["rings"])} for f in json.load(open(path, encoding="utf-8"))]
    g = gpd.GeoDataFrame(rows, geometry="geometry", crs=4326)
    return g[g.geometry.notna() & ~g.geometry.is_empty].reset_index(drop=True)


# The Public Utility Commission of Texas's certified electric service areas (its unofficial GIS layers, 2023; the official boundaries are its
# county maps): investor-owned, cooperative and municipal utilities, each with the ISO or RTO it is in. HIFLD draws most Texas utilities over whole
# counties, so in a county two grids share (Harris and Montgomery: CenterPoint in ERCOT, Entergy Texas in MISO) its shares can't tell them apart.
PUCT = "https://services6.arcgis.com/N6Lzvtb46cpxThhu/arcgis/rest/services"
PUCT_LAYERS = {"IOU": (300, "Investor Owned"), "COOP_DIST": (310, "Cooperative"), "MUNI": (320, "Municipal")}
PUCT_ISO = {"ERCOT": "ERCO", "SPP": "SWPP", "MISO": "MISO"}     # WECC is an interconnection, not a balancing authority: El Paso Electric's is EIA's
# PUCT's names that share no word with the utility's EIA name
PUCT_ALIASES = {"CPS Energy": "City of San Antonio", "CoServ Electric Cooperative, Inc.": "Denton County Electric Coop",
                "BTU Rural Electric Division": "City of Bryan"}
_NAME_WORDS = {"inc", "llc", "the", "of", "company", "co", "corp", "corporation", "association", "assn", "and", "system", "systems", "dept",
               "department", "electric", "elec", "cooperative", "coop", "power", "light", "lt", "utilities", "utility", "energy", "municipal",
               "city", "town", "tx", "texas", "public", "works", "service", "services", "board", "commission", "water", "membership", "rural"}


def _name_key(s):
    """The words that tell utilities apart: lower case, without words every utility's name has ("Electric", "Coop", "City of")."""
    s = re.sub(r"\(.*?\)", " ", (s or "").lower()).replace("&", " and ")
    return {t for t in re.findall(r"[a-z0-9]+", s) if t not in _NAME_WORDS}


def puct_territories():
    """PUCT's certified service areas as a GeoDataFrame (WGS84): name, type, iso (PUCT's ISO/RTO field, e.g. "ERCOT" or "ERCOT,SPP"), ccn,
    geometry. Cached under <cache>/energy/tx_puct_<layer>.json."""
    out = []
    for layer, (lid, kind) in PUCT_LAYERS.items():
        path = os.path.join(RAW, f"tx_puct_{layer.lower()}.json")
        if not os.path.exists(path):
            d = _get(f"{PUCT}/{layer}/FeatureServer/{lid}/query", {"where": "1=1", "outFields": "COMPANY_NAME,INDEPENDENT_SYSTEM_OPERATOR_REGIONAL_TRANSMISSION_ORGANIZATION,CCN_NO",
                                                                   "returnGeometry": "true", "outSR": 4326, "maxAllowableOffset": 0.001, "geometryPrecision": 5,
                                                                   "resultRecordCount": 2000, "f": "json"}, post=True)
            feats = [{"a": f["attributes"], "rings": f["geometry"]["rings"]} for f in d.get("features", []) if f.get("geometry")]
            if not feats:
                raise RuntimeError(f"PUCT's {layer} layer returned no service areas")
            os.makedirs(RAW, exist_ok=True)
            json.dump(feats, open(path, "w", encoding="utf-8"))
        from waterledger_data.census import _polygon
        for f in json.load(open(path, encoding="utf-8")):
            a = f["a"]
            out.append({"name": a["COMPANY_NAME"].strip(), "type": kind, "iso": a.get("INDEPENDENT_SYSTEM_OPERATOR_REGIONAL_TRANSMISSION_ORGANIZATION") or "",
                        "ccn": a.get("CCN_NO"), "geometry": _polygon(f["rings"])})
    g = gpd.GeoDataFrame(out, geometry="geometry", crs=4326)
    return g[g.geometry.notna() & ~g.geometry.is_empty].reset_index(drop=True)


def puct_ba(iso, eia_rto=None, hifld=None):
    """A PUCT service area's balancing authority (puct_utilities): PUCT's ISO field (`iso`, "ERCOT" or "ERCOT,SPP") where it names one of ERCOT,
    SPP and MISO, unless the utility's EIA-861 report names another RTO (`eia_rto`); where it names none or several, HIFLD's control area
    (`hifld`), else EIA-861's."""
    isos = [x.strip().upper() for x in (iso or "").split(",") if x.strip()]
    puct = PUCT_ISO.get(isos[0]) if len(isos) == 1 else None
    if puct:
        return puct if eia_rto in (None, puct) else eia_rto
    return hifld or eia_rto


def puct_utilities(hifld):
    """PUCT's service areas joined to EIA: each area's EIA utility number, the HIFLD territory (`hifld`, territories("TX", ...)) whose name shares a
    word with it and overlaps it most (Southwestern Electric Power and Southwestern Public Service share a word, not ground; with no overlap, the
    nearest), and its balancing authority. That is PUCT's ISO where it names one of ERCOT, SPP and MISO and the utility's own EIA-861 report names
    no other RTO (EIA-861 has Jasper-Newton's and Southwest Arkansas's cooperatives in MISO, PUCT in ERCOT and SPP), and the RTO EIA-861 names
    where it differs. HIFLD's control areas are older (they still have Lubbock in SPP, which moved into ERCOT in 2021-2023), so they decide only
    where PUCT names no one grid: El Paso Electric (WECC) and the cooperatives PUCT lists in two or three, where the base's rule stands (HIFLD's
    control area, else EIA-861's RTO, which can't name WECC) [A]. GeoDataFrame in ALBERS: eia_id, name, type, balancing_authority, iso, geometry."""
    t = puct_territories().to_crs(ALBERS)
    t["geometry"] = shapely.make_valid(t.geometry.values)
    h = hifld.to_crs(ALBERS)
    h["geometry"] = shapely.make_valid(h.geometry.values)
    keys = [_name_key(n) for n in h.name]
    from waterledger_data.power import utility_rtos
    rto = utility_rtos()
    ids, bas = [], []
    for r in t.itertuples():
        k = _name_key(PUCT_ALIASES.get(r.name, r.name))
        cand = [i for i, hk in enumerate(keys) if k & hk]
        best = max(cand, key=lambda i: (shapely.area(shapely.intersection(r.geometry, h.geometry.iloc[i])), len(k & keys[i]),
                                        -shapely.distance(r.geometry, h.geometry.iloc[i])), default=None)
        eid = None if best is None or h.eia_id.iloc[best] != h.eia_id.iloc[best] else int(h.eia_id.iloc[best])
        hifld = h.balancing_authority.iloc[best] if best is not None else None
        bas.append(puct_ba(r.iso, rto.get(eid), hifld if isinstance(hifld, str) else None))
        ids.append(eid)
    t["eia_id"], t["balancing_authority"] = ids, bas
    return t


def in_order(utilities):
    """A place's utilities, the largest share first; a tie goes to the lower EIA id, then the name, so a snapshot's checksum changes only when its data does. Shares tie often (1.0 where territories overlap)."""
    return sorted(utilities, key=lambda u: (-(u.get("share") or 0), u.get("eia_id") is None, u.get("eia_id") or 0, u.get("name") or ""))


# The territory layer gives the Western Area Power Administration one control area wherever it draws it (WALC, the Desert
# Southwest's). In the upper Great Plains its region joined the Southwest Power Pool's integrated system in 2015, so there it is SWPP.
WAPA_BY_STATE = {"MN": "SWPP", "IA": "SWPP", "ND": "SWPP", "SD": "SWPP", "NE": "SWPP"}


def _wapa(state, out):
    ba = WAPA_BY_STATE.get(state.upper())
    if ba:
        for us in out.values():
            for u in us:
                if (u.get("name") or "").upper().startswith("WAPA"):
                    u["balancing_authority"] = ba
    return out


def utilities_by_place(state, places):
    """For each place, the utilities whose territory covers part of it, the largest share first:
    {geoid: [{eia_id, name, type, balancing_authority, share}]}; shares of at least 1% (territories overlap where utilities share
    ground, so shares can add to more than 1)."""
    from waterledger_data.census import places_key
    path = os.path.join(RAW, f"{state}_{places_key(places)}_by_place.json")      # keyed by the places, so a changed place list is worked out afresh
    if os.path.exists(path):
        out = json.load(open(path, encoding="utf-8"))
        missing = [u for us in out.values() for u in us if not u["balancing_authority"]]
        if missing:                         # caches written before the EIA-861 fallback (territories) have none for these
            from waterledger_data.power import utility_rtos
            rto = utility_rtos()
            for u in missing:
                u["balancing_authority"] = rto.get(u["eia_id"])
        return {g: in_order(us) for g, us in _wapa(state, out).items()}
    t = territories(state, tuple(places.total_bounds)).to_crs(ALBERS)
    t["geometry"] = shapely.make_valid(t.geometry.values)
    pl = places[["geoid", "geometry"]].to_crs(ALBERS)
    pl["geometry"] = shapely.make_valid(pl.geometry.values)
    pairs = gpd.sjoin(pl, t, how="inner", predicate="intersects")
    gp = pl.set_index("geoid").geometry
    inter = shapely.intersection(gp.loc[pairs.geoid].values, t.geometry.values[pairs.index_right.values])
    pairs["share"] = shapely.area(inter) / shapely.area(gp.loc[pairs.geoid].values)
    out = {}
    for r in pairs[pairs.share >= 0.01].itertuples():
        ba = r.balancing_authority if isinstance(r.balancing_authority, str) else None      # pandas turns None into NaN
        out.setdefault(r.geoid, []).append({"eia_id": None if r.eia_id != r.eia_id else int(r.eia_id), "name": r.name, "type": r.type,
                                            "balancing_authority": ba, "share": round(float(r.share), 3)})
    out = {g: in_order(us) for g, us in _wapa(state, out).items()}
    os.makedirs(RAW, exist_ok=True)
    json.dump(out, open(path, "w", encoding="utf-8"))
    return out


def loads(state):
    """EIA-861 sales, customers and peaks by utility for a state ({eia_id: {...}}, power.utility_loads), downloading the newest
    year EIA has posted if none is cached."""
    from waterledger_data import power
    year = power.latest_eia861()
    if year is None:
        return {}
    return power.utility_loads(year, state)


OWN_MIN_SHARE = 0.5            # a place's own utility covers at least half of it in the territory layer
OWN_MIN_DENSITY = 100.0        # and has at least this many EIA customers per km2 of the place it covers [A]: Columbus, Ohio's own utility
                               # (about 30) serves a part of the city, the towns' and small cities' own utilities 150 or more


def _words(s):
    return re.findall(r"[a-z]+", (s or "").lower())


def is_own(u, place, loads_):
    """Whether `u` is the place's own utility: a municipal or investor-owned utility named for it (Madison Gas & Electric in Madison, the City of
    Coldwater's in Coldwater; cooperatives are named for counties and regions, so never), covering at least OWN_MIN_SHARE of the place, with at
    least OWN_MIN_DENSITY customers per km2 of what it covers. `place`: {"base": its name without its kind, "km2": its area}."""
    b, w = _words(place["base"]), _words(u.get("name"))
    if not b or (u.get("type") or "").upper() == "COOPERATIVE" or (u.get("share") or 0) < OWN_MIN_SHARE:
        return False
    if not any(w[i:i + len(b)] == b for i in range(len(w) - len(b) + 1)):
        return False
    cust = (loads_.get(u["eia_id"]) or {}).get("customers") or 0
    return cust >= OWN_MIN_DENSITY * place["km2"] * u["share"]


def _county_key(name):
    """A county name as EIA's Service Territory file and Census both reduce to: lower case, letters only, without "County" or "Parish"."""
    c = str(name).lower().replace("saint ", "st ").replace("st. ", "st ").replace("ste. ", "ste ")
    c = re.sub(r"\b(county|parish)\b", "", c)
    return re.sub(r"[^a-z]", "", c)


def county_lists(state, year=None):
    """{EIA utility number: {county keys}} for the utilities EIA-861's Service Territory file lists in `state` (each utility reports the counties it
    serves), from the newest year on disk. Empty if the file isn't there (EIA-861 fetched before 3.28 kept only four of its files)."""
    import glob
    import pandas as pd
    from waterledger_data import power
    year = year or power.latest_eia861()
    files = sorted(glob.glob(os.path.join(power.RAW, f"eia861_{year}", "Service_Territory_*.xlsx"))) if year else []
    if not files:
        return {}
    t = pd.read_excel(files[-1], sheet_name="Counties_States")
    out = {}
    for r in t[t["State"] == state.upper()].itertuples(index=False):
        out.setdefault(int(r[1]), set()).add(_county_key(r[5]))
    return out


def place_county_key(state, county, county_fips):
    """The county key for a place's county; Virginia's independent cities (county FIPS 510 and up) are "<name> City" in EIA's file."""
    k = _county_key(county)
    return k + "city" if state.upper() == "VA" and int(str(county_fips)[-3:]) >= 510 else k


def mark_counties(state, by_place, places, lists=None):
    """Mark each place's utilities with `county_listed`: True where EIA-861 lists the utility in the place's county, False where EIA lists it in the
    state but not that county, None where EIA doesn't list it in the state at all (a number since retired: FirstEnergy's Pennsylvania companies,
    merged in 2024, are unknown, not ruled out). ranked() screens on it (design 0011). Returns by_place, marked."""
    lists = county_lists(state) if lists is None else lists
    if not lists:
        return by_place
    P = places.set_index("geoid")
    for g, us in by_place.items():
        if g not in P.index or not isinstance(P.county.get(g), str):
            continue
        key = place_county_key(state, P.county[g], P.county_fips[g])
        for u in us:
            eid = u.get("eia_id")
            u["county_listed"] = None if eid is None or eid not in lists else key in lists[eid]
    return by_place


def ranked(utilities, loads_, place=None):
    """A place's utilities in the order to show them: by EIA customers in the state (AEP Ohio before the City of Columbus's
    own small utility; Austin Energy before the cooperatives around it). HIFLD draws many territories as whole counties, so
    area shares overstate small utilities and are kept as "may serve", not as the share served. Ties (delivery-only utilities report no customers) go to the larger share, then the name,
    so a rebuild keeps the same order. With `place` ({"base", "km2"}; model 1.9), the place's own utility (is_own) comes first: a large utility
    drawn over whole counties otherwise outranks the city's own (Wisconsin Power & Light in Madison, Consumers Energy in Coldwater)."""
    cust = lambda u: (loads_.get(u["eia_id"]) or {}).get("customers") or 0
    own = (lambda u: is_own(u, place, loads_)) if place else (lambda u: False)
    r = sorted(utilities, key=lambda u: (not own(u), -cust(u), -(u.get("share") or 0), u.get("name") or ""))
    return screened(r, loads_, place)


def screened(r, loads_, place=None):
    """The county screen (design 0011, measured Nov 25, 2026): where the first utility is one EIA-861 lists in the state but not in the place's
    county (`county_listed` False, from mark_counties), the next one it doesn't rule out comes first instead, unless that one is a municipal
    utility not named for the place, or covers less of the place than the one it would replace. EIA's list has errors of its own (Georgia Power
    lists 155 counties but not Chatham, where it serves Savannah; a city's own utility lists its whole county), which the two guards catch.
    Judged in Michigan against MPSC's territories: 837 of 1,540 places agreed unscreened, 1,073 screened. Utilities without the mark (snapshots
    before 3.28) are not screened."""
    if not r or r[0].get("county_listed") is not False:
        return r
    muni = lambda u: (u.get("type") or "").upper() == "MUNICIPAL" and not (place and is_own(u, place, loads_))
    for u in r[1:]:
        if u.get("county_listed") is False or muni(u):
            continue
        if (u.get("share") or 0) < (r[0].get("share") or 0):
            return r
        return [u] + [x for x in r if x is not u]
    return r
