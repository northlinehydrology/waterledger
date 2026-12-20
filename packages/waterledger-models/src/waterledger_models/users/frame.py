"""The shared frame of every water user (design 0028, section 3): the interface's names, the three modes, returns by
destination, provenance labels, a user's record and its spread over a daily shape, the day's split of water among its
uses, and the water and mass ledgers every step must close. numpy only.

Each user type is this frame plus its own demand: the declared user (DeclaredUserBmi) declares it; later types compute
it from people, weather or tonnage. Basin Ledger reads every user through the same roles (its users.py), so the names
below are Basin Ledger's where it has them, and design 0028's (decision 1, Andrew, Dec 6: all fixed now) where it
doesn't. A name no built component used before 0028 is marked [A: name] in that design.

The balance every step closes (0010, 0027):
    withdrawal + inflow + gain = consumption + return + storage change rate
    return = the sum of the returns by destination, where a component reports them
and every constituent's mass:
    intake mass + inflow mass + added = returned + unreturned + in tailings + transformed + stored mass's change rate
with intake mass the intake concentration times withdrawal and inflow mass the inflow's concentration times inflow.
"""
from __future__ import annotations

import calendar as _calendar
import csv
import datetime as dt
import math
import re
from dataclasses import dataclass, field

import numpy as np

DAY = 86400.0
MGD_M3_DAY = 3785.411784          # m3 a day in one million US gallons a day (1 US gallon = 3.785411784 L, exact by definition)
GAL_M3 = 3.785411784e-3           # m3 in one US gallon

# ---------------------------------------------------------------------------------------------------------------------
# Names (decision 1). Roles first: Basin Ledger's COMMON names (basinledger.users).
WITHDRAWAL = "water_user_water__withdrawal_volume_flux"         # m3 s-1  taken from a source
GAIN = "water_user_water__gain_volume_flux"                     # m3 s-1  entering by other ways (rain on a pond, condensate)
CONSUMPTION = "water_user_water__consumption_volume_flux"       # m3 s-1  evaporated, or leaving in product or waste
RETURN = "water_user_water__return_volume_flux"                 # m3 s-1  every return together (the sum of the destinations)
STORAGE = "water_user_water__volume"                            # m3      water held on site
STORAGE_CHANGE = "water_user_water__volume_change_rate"         # m3 s-1  its change over the step
RETURN_T = "water_user_return_water__temperature"               # degC
POWER = "water_user__electric_power"                            # MW
FUEL = "water_user__fuel_power"                                 # MW      fuel burned on site (0010's fuel_mw; gas and battery report it)
INFLOW = "water_user_water__inflow_volume_flux"                 # m3 s-1  output: received from another system, not withdrawn (0027)
INFLOW_IN = "water_user_inflow_water__volume_flux"              # m3 s-1  input: what the other system sends
INFLOW_CONC = "water_user_inflow_water_{}__mass_concentration"  # kg m-3  input, by species
INFLOW_T = "water_user_inflow_water__temperature"               # degC    input
# Returns by destination: sewer (to another system's plant), stream (a direct discharge; 0010's to_source is the stream
# route back to the source's channel), ground (drainfields, leaks, seepage), land (fields, spray irrigation, lawns).
DESTINATIONS = ("sewer", "stream", "ground", "land")
RETURN_TO = "water_user_water__{}_return_volume_flux"           # m3 s-1  by destination; stream and ground built in the ponds
SOURCE_RETURN = "water_user_water__source_return_volume_flux"   # m3 s-1  gas and battery plants' once-through return (0010), a stream return
# Mass: as concentrations in (kg m-3) and fluxes out (kg s-1), one name per species.
INTAKE = "water_user_intake_water_{}__mass_concentration"       # kg m-3  input: in what is withdrawn (CoolingWaterBmi's name)
INTAKE_T = "water_user_intake_water__temperature"               # degC    input: what is withdrawn (the ponds' name)
RETURN_MASS = "water_user_return_water_{}__mass_flux"           # kg s-1  in every return together
RETURN_MASS_TO = "water_user_{}_return_water_{}__mass_flux"     # kg s-1  by destination and species (the ponds' pattern)
UNRETURNED_MASS = "water_user_unreturned_water_{}__mass_flux"   # kg s-1  left in consumption, product or waste (CoolingWaterBmi's)
ADDED_MASS = "water_user_added_water_{}__mass_flux"             # kg s-1  a user's own load added to its water; negative removes [A: name]
STORED_MASS = "water_user_stored_water_{}__mass"                # kg      in what it stores (the ponds')
TRANSFORMED_MASS = "water_user_transformed_water_{}__mass_flux"  # kg s-1  lost in storage by a first-order loss (the lagoon's)
TAILINGS_MASS = "water_user_tailings_water_{}__mass_flux"       # kg s-1  leaving in tailings pores (the tailings pond's)
# Demand, limits and rules.
UNMET = "water_user_water__unmet_demand_volume_flux"            # m3 s-1  demand neither the source nor storage met (the tailings pond's)
LIMIT = "water_user_water__withdrawal_volume_flux_limit"        # m3 s-1  input: the most withdrawal this step; infinity is none
DRY_MODE = "water_user__dry_mode_flag"                          # 1       input: a dry design's switch, where one exists
DELIVERED = "water_user_water__delivered_volume_flux"           # m3 s-1  input: what the source delivered last step (B4); NaN is all of it [A: name]
UNDELIVERED = "water_user_water__undelivered_volume"            # m3      output: last step's withdrawal the source didn't deliver, taken off storage this step [A: name]
RESTRICTION = "water_user_outdoor_water__restriction_fraction"  # 1       input: the share of outdoor use a restriction stage cuts, 0-1 [A: name]
PRODUCT = "water_user_water__product_volume_flux"               # m3 s-1  the part of consumption leaving in product (bottles, cans, milk) [A: name]
# The source and each well (array inputs, one entry per well, for users that hold wells; built with `wells`, S3).
SOURCE_HEAD = "water_user_source_water__head"                   # m       input: yesterday's head in the well's cells or the intake's stage (B10) [A: name]
WELL_HEAD = "water_user_well_water__head"                       # m       input, an array: each well's cell head [A: name]
WELL_CONC = INTAKE                                              # kg m-3  input, an array per species: each well's water
WELL_T = INTAKE_T                                               # degC    input, an array: each well's water
WELLS_SHORT = "water_user_wells__short_count"                   # 1       output: wells with the water column below the margin [A: name]
WELLS_DRY = "water_user_wells__dry_count"                       # 1       output: wells with the head below the pump [A: name]
WELLS_OVER = "water_user_wells__over_standard_count"            # 1       output: wells over a drinking water standard, named in the metadata [A: name]
# The modes' own outputs.
RECORD_FACTOR = "water_user_water__record_factor"               # 1       constrained: the record over the model for the step's period [A: name]
FREE_FLAG = "water_user__record_missing_flag"                   # 1       1 on a step the record has no value for, run free [A: name]

NAMES = {k: v for k, v in globals().items() if k.isupper() and isinstance(v, str) and v.startswith("water_user")}

# ---------------------------------------------------------------------------------------------------------------------
# Modes (decision 2, Andrew, Dec 6). History: replay where the record is daily, constrained where it is monthly or
# annual, free where there is none. Scenarios: free for every user the scenario changes. A scenario and its base run each
# user in the same mode (Basin Ledger checks it, B11).
MODES = ("replay", "constrained", "free")
# Provenance, one label per output in the component's metadata (Basin Ledger's ideas note, item 6, and 0028 section 3):
#   reported   a record: a state's withdrawal report, a DMR, a utility's pumping
#   permit     a permit's volume, rate or limit
#   declared   what is known otherwise: a stated rate, a share, a concentration
#   range      a declared range's central value
#   ratio      per person, per head or per ton, with a weather term where one is known
#   model      a balance or process the component computes
#   input      set on the component from outside (another system's water, a coupled model's state) [A: label]
PROVENANCE = ("reported", "permit", "declared", "range", "ratio", "model", "input")


def check_mode(mode, allowed=MODES):
    mode = str(mode)
    if mode not in allowed:
        raise ValueError(f"mode must be one of {allowed}" + ("" if allowed == MODES else f" for this component (of {MODES})"))
    return mode


def check_provenance(label):
    label = str(label)
    if label not in PROVENANCE:
        raise ValueError(f"provenance must be one of {PROVENANCE}")
    return label


# ---------------------------------------------------------------------------------------------------------------------
# Records: a user's volumes by period, and their spread over the model's daily shape.
PARTS = ("withdrawal", "consumption", "return", "product") + tuple(f"{d}_return" for d in DESTINATIONS)
GRANULARITY = {10: "day", 7: "month", 4: "year"}


def period_key(date, granularity):
    """The record's key for a date: YYYY-MM-DD, YYYY-MM or YYYY."""
    return date.isoformat()[:{"day": 10, "month": 7, "year": 4}[granularity]]


def period_days(key):
    """The dates in a record period."""
    if len(key) == 10:
        return [dt.date.fromisoformat(key)]
    if len(key) == 7:
        y, m = int(key[:4]), int(key[5:])
        return [dt.date(y, m, d) for d in range(1, _calendar.monthrange(y, m)[1] + 1)]
    y = int(key)
    first = dt.date(y, 1, 1)
    return [first + dt.timedelta(days=i) for i in range(366 if _calendar.isleap(y) else 365)]


def _period(text):
    """A period key from a record's date field: YYYY-MM-DD, YYYY-MM (or YYYY-MM-01 marked monthly by the caller), YYYY."""
    text = str(text).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        dt.date.fromisoformat(text)
        return text
    if re.fullmatch(r"\d{4}-\d{2}", text):
        dt.date.fromisoformat(text + "-01")
        return text
    if re.fullmatch(r"\d{4}", text):
        return text
    raise ValueError(f"a record's period is YYYY-MM-DD, YYYY-MM or YYYY, not {text!r}")


@dataclass
class Record:
    """A user's record: volumes in m3 by period (a day, a month or a year), each period a dict of parts.

    Parts: withdrawal (required), and where the record has them consumption, return, product and the returns by
    destination (sewer_return, ...). A period missing from `values`, or with withdrawal NaN, is a gap. `provenance` is
    the record's label (reported by default); `sources` the labels its rows gave (ReportedUser's `source` column)."""

    granularity: str
    values: dict
    provenance: str = "reported"
    sources: tuple = ()
    first: str = field(init=False, default="")
    last: str = field(init=False, default="")

    def __post_init__(self):
        if self.granularity not in ("day", "month", "year"):
            raise ValueError("a record is by day, month or year")
        check_provenance(self.provenance)
        n = {"day": 10, "month": 7, "year": 4}[self.granularity]
        for k, parts in self.values.items():
            if len(k) != n:
                raise ValueError(f"a {self.granularity} record has a period {k!r}")
            unknown = set(parts) - set(PARTS)
            if unknown or "withdrawal" not in parts:
                raise ValueError(f"{k}: a record's parts are {PARTS}, withdrawal among them")
            check_parts(k, parts)
        self.values = dict(sorted(self.values.items()))
        keys = list(self.values)
        self.first, self.last = (keys[0], keys[-1]) if keys else ("", "")

    def key(self, date):
        return period_key(date, self.granularity)

    def get(self, key):
        """A period's parts, or None for a gap (not in the record, or withdrawal NaN)."""
        p = self.values.get(key)
        return None if p is None or math.isnan(p["withdrawal"]) else p

    def inside(self, key):
        return bool(self.values) and self.first <= key <= self.last


def check_parts(key, parts, rtol=1e-9):
    """A period's parts must close: withdrawal = consumption + return where both are given (ReportedUser's test), the
    product inside consumption, and the destinations summing to the return."""
    w = parts["withdrawal"]
    for k, x in parts.items():
        if not (x >= 0 or math.isnan(x)):
            raise ValueError(f"{key}: {k} is negative")
    if math.isnan(w):
        return
    c, r = parts.get("consumption"), parts.get("return")
    if c is not None and r is not None and abs(w - c - r) > rtol * max(w, 1.0):
        raise ValueError(f"{key}: withdrawal != consumption + return")
    if parts.get("product") is not None and c is not None and parts["product"] > c * (1 + rtol):
        raise ValueError(f"{key}: product is more than consumption")
    dests = [parts[f"{d}_return"] for d in DESTINATIONS if f"{d}_return" in parts]
    if dests and r is not None and abs(sum(dests) - r) > rtol * max(r, 1.0):
        raise ValueError(f"{key}: the returns by destination don't sum to the return")


_UNITS = {"m3": 1.0, "gal": GAL_M3, "mg": 1e6 * GAL_M3}               # totals over the period
_RATES = {"m3_day": 1.0, "mgd": MGD_M3_DAY, "m3_s": DAY}               # mean daily rates over the period


def _column(name):
    """(part, unit) for a record column such as withdrawal_m3, return_mgd or sewer_return_gal; None for others."""
    for part in sorted(PARTS + ("volume",), key=len, reverse=True):
        if name.startswith(part + "_"):
            unit = name[len(part) + 1:]
            if unit in _UNITS or unit in _RATES:
                return ("withdrawal" if part == "volume" else part), unit
    return None


def _to_m3(x, unit, key):
    if unit in _UNITS:
        return x * _UNITS[unit]
    return x * _RATES[unit] * len(period_days(key))


def read_record(src, provenance=None, granularity=None):
    """A user's record from a Record, a CSV, a dict, or a pandas Series or DataFrame.

    A CSV has a period column (date, month or year: YYYY-MM-DD, YYYY-MM, YYYY) and volume columns named
    <part>_<unit>: parts withdrawal (or volume), consumption, return, product, sewer_return, stream_return,
    ground_return, land_return; units m3, gal and mg (totals over the period) or m3_day, mgd and m3_s (the period's
    mean rate). An empty cell is a gap. A `source` column gives each row's provenance (ReportedUser's series are read
    as they are). A dict is {period: m3 withdrawn} or {period: {part_unit: x}}; a Series is m3 withdrawn by period
    (dates as index; `granularity` says which when the index is dates). The waterledger_data.records readers return
    DataFrames in this form. Values are read with float() as given, so a record replays to the bit."""
    if isinstance(src, Record):
        return src
    rows = []                  # (period, {column: value})
    sources = []
    if isinstance(src, dict):
        for k, v in src.items():
            rows.append((str(k), dict(v) if isinstance(v, dict) else {"withdrawal_m3": v}))
    elif hasattr(src, "to_dict") and hasattr(src, "index") and not hasattr(src, "columns"):    # a pandas Series
        for k, v in src.items():
            rows.append((_index_key(k, granularity), {"withdrawal_m3": v}))
    elif hasattr(src, "columns"):                                                                # a pandas DataFrame
        cols = list(src.columns)
        pcol = next((c for c in ("date", "month", "year", "period") if c in cols), None)
        for idx, r in zip(src.index, src.itertuples(index=False)):
            r = dict(zip(cols, r))
            k = _index_key(r.pop(pcol), granularity) if pcol else _index_key(idx, granularity)
            if "source" in r:
                sources.append(str(r.pop("source")))
            rows.append((k, r))
    else:
        with open(src, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                pcol = next((c for c in ("date", "month", "year", "period") if c in r), None)
                if pcol is None:
                    raise ValueError(f"{src}: a record needs a date, month or year column")
                k = r.pop(pcol)
                if granularity == "month" and len(str(k)) == 10:
                    k = str(k)[:7]
                if "source" in r:
                    sources.append(r.pop("source") or "")
                rows.append((_period(k), r))
    values = {}
    for k, r in rows:
        k = _period(k)
        parts = {}
        for name, x in r.items():
            pu = _column(str(name))
            if pu is None:
                continue
            x = float("nan") if x is None or (isinstance(x, str) and not x.strip()) else float(x)
            parts[pu[0]] = _to_m3(x, pu[1], k) if pu[1] != "m3" else x          # m3 is taken as given: no multiply
        if "withdrawal" not in parts:
            raise ValueError(f"record period {k}: no withdrawal (or volume) column")
        if k in values:
            raise ValueError(f"record period {k} appears twice")
        values[k] = parts
    lens = {len(k) for k in values}
    if len(lens) > 1:
        raise ValueError("a record mixes days, months and years")
    gran = GRANULARITY[lens.pop()] if lens else (granularity or "day")
    labels = tuple(sorted({s for s in sources if s}))
    if provenance is None:
        provenance = labels[0] if len(labels) == 1 and labels[0] in PROVENANCE else "reported"
    return Record(gran, values, check_provenance(provenance), labels)


def _index_key(k, granularity):
    if isinstance(k, (dt.date, np.datetime64)) or hasattr(k, "to_pydatetime"):
        d = (k.to_pydatetime() if hasattr(k, "to_pydatetime") else k)
        d = d.date() if isinstance(d, dt.datetime) else d
        if isinstance(d, np.datetime64):
            d = dt.date.fromisoformat(str(d)[:10])
        return period_key(d, granularity or "day")
    k = str(k)
    if granularity == "month" and len(k) >= 7:
        return k[:7]
    if granularity == "year" and len(k) >= 4:
        return k[:4]
    return k


def spread(total, weights):
    """A period's total over its days in proportion to the model's daily shape; evenly where the shape is all zero."""
    w = np.asarray(weights, dtype=float)
    s = float(w.sum())
    if not s > 0:
        return np.full(w.size, total / w.size)
    return total * w / s


# ---------------------------------------------------------------------------------------------------------------------
# A day's water among its uses.
def check_split(consumption_fraction, returns, product_fraction=0.0):
    """Declared fractions of the water used: consumption plus the returns by destination is 1, the product inside
    consumption. `returns` is {destination: fraction}; a destination of None is an undeclared return (one return role,
    no destination). Returns (consumption_fraction, returns, product_fraction), consumption filled in as 1 less the
    returns when it is None."""
    returns = {d: float(x) for d, x in (returns or {}).items()}
    for d, x in returns.items():
        if d is not None and d not in DESTINATIONS:
            raise ValueError(f"a return's destination is one of {DESTINATIONS}")
        if not 0 <= x <= 1:
            raise ValueError("return fractions are 0 to 1")
    if consumption_fraction is None:
        consumption_fraction = 1.0 - sum(returns.values())
    c = float(consumption_fraction)
    if not -1e-12 <= c <= 1 + 1e-12 or abs(c + sum(returns.values()) - 1.0) > 1e-9:
        raise ValueError("consumption_fraction and the return fractions must sum to 1")
    p = float(product_fraction or 0.0)
    if not 0 <= p <= c + 1e-12:
        raise ValueError("product_fraction is 0 to consumption_fraction: product water is consumed")
    return max(c, 0.0), returns, p


def split(use, returns, product_fraction=0.0):
    """Water used, split into returns by destination at their fractions and consumption as the rest, so the parts sum to
    `use` exactly. Returns (consumption, {destination: return}, product)."""
    out = {d: use * x for d, x in returns.items()}
    c = use - sum(out.values())
    if c < 0:                                     # rounding only: fractions sum to 1
        c = 0.0
    return c, out, use * product_fraction


# ---------------------------------------------------------------------------------------------------------------------
# The balances (used by the components' own checks and the conformance test).
def water_residual(get):
    """withdrawal + inflow + gain - consumption - return - storage change rate (m3 s-1), from a function of a name that
    gives 0 for names a component doesn't report."""
    return get(WITHDRAWAL) + get(INFLOW) + get(GAIN) - get(CONSUMPTION) - get(RETURN) - get(STORAGE_CHANGE)


def destination_residual(get, outputs):
    """return - the returns by destination (m3 s-1), or None where a component reports no destination."""
    names = [RETURN_TO.format(d) for d in DESTINATIONS] + [SOURCE_RETURN]
    have = [n for n in names if n in outputs]
    if not have:
        return None
    return get(RETURN) - sum(get(n) for n in have)


def mass_residual(get, species, stored_change_rate=0.0):
    """A constituent's mass balance residual (kg s-1): intake and inflow mass plus what the user adds, less what it
    returns, leaves unreturned, sends with tailings, transforms or stores."""
    inn = get(INTAKE.format(species)) * get(WITHDRAWAL) + get(INFLOW_CONC.format(species)) * get(INFLOW) + get(ADDED_MASS.format(species))
    out = (get(RETURN_MASS.format(species)) + get(UNRETURNED_MASS.format(species)) + get(TAILINGS_MASS.format(species))
           + get(TRANSFORMED_MASS.format(species)))
    return inn - out - stored_change_rate


def species_of(outputs):
    """The constituents a component reports mass for: the <name> of water_user_return_water_<name>__mass_flux."""
    pre, post = "water_user_return_water_", "__mass_flux"
    return tuple(n[len(pre):-len(post)] for n in outputs if n.startswith(pre) and n.endswith(post))


# ---------------------------------------------------------------------------------------------------------------------
# The constrained mode's factors: a record's totals over a standalone run's.
def constrained_factors(record, model_daily, start):
    """For each record period, the record's withdrawal over the model's: {period: factor}; a period the model gives
    nothing in, or the record has no value for, is left out (the component runs free there and flags it).
    `model_daily` is the model's daily withdrawal (m3) from `start` (a date) on: a standalone run of the component on the
    study's weather (design 0028, section 2), or the declared shape."""
    totals = {}
    for i, x in enumerate(np.asarray(model_daily, dtype=float)):
        k = record.key(start + dt.timedelta(days=i))
        totals[k] = totals.get(k, 0.0) + x
    out = {}
    for k, m in totals.items():
        p = record.get(k)
        if p is not None and m > 0:
            out[k] = p["withdrawal"] / m
    return out


def record_day(record, mode, missing, totals, date, model_day):
    """A day's withdrawal as the mode sets it, for a component whose model gives one total a day (m3) and whose
    standalone run on the study's weather gave `totals` ({period: m3}, the model_totals of constrained and of a spread
    replay). Returns (target, factor, free):
        target   the day's withdrawal the record asks (m3), or None where the model runs alone
        factor   the record over the model's period total (NaN where none applies: free, or a daily replay)
        free     1.0 on a day the record has no value for (a gap, or a period the model gives nothing in), run free
    free: (None, NaN, 0). replay: a daily record's day exactly; a monthly or annual one spread over the model's daily
    shape (the day's model times the period's factor); a gap runs free and is flagged, or takes nothing with
    missing="zero". constrained: the day's model times the period's factor; a gap runs free and is flagged."""
    if mode == "free":
        return None, math.nan, 0.0
    key = record.key(date)
    p = record.get(key)
    if p is None:
        if mode == "replay" and missing == "zero":
            return 0.0, math.nan, 0.0
        return None, 1.0, 1.0
    if mode == "replay" and record.granularity == "day":
        return p["withdrawal"], math.nan, 0.0
    m = (totals or {}).get(key, 0.0)
    if m > 0:
        f = p["withdrawal"] / m
        return model_day * f, f, 0.0
    return None, 1.0, 1.0                    # the model gives nothing in a period the record has water in [A]
