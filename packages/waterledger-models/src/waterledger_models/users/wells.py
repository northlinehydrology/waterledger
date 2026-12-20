"""A user's wells as arrays, one entry per well, each with its own state (design 0028, section 3, `wells`; Andrew,
Dec 6: homes at the industrial users' fidelity, the aquifer acting on each well). Shared by HomeWellsBmi and, later,
a town's or a plant's wells. numpy only.

Each day a framework sets each well's head (the head in its cell and layer; Basin Ledger's B7) and, when the run carries
them, its water's concentrations. From them each well has:
    its water column     head - the pump's elevation, m
    short                the column below a margin above the pump [A: 3 m, the cell's head is not the well's pumping
                         level: a well's own drawdown and well loss add a few feet]
    dry                  the head at or below the pump: the well can't draw until the head is back `recover_m` above it
    over a standard      a species' concentration over its drinking water standard: nitrate 10 mg/L as N (EPA's maximum
                         contaminant level, 40 CFR 141.62), chloride 250 mg/L (EPA's secondary standard, 40 CFR 143.3)
Temperature is not reported until groundwater heat is coupled (MODFLOW 6's GWE, Basin Ledger's B15): a well reports no
temperature rather than a made-up one.

A head that isn't given (NaN) leaves a well working with an unknown column [A], so a run without heads draws as demand
asks. The limits are the design's: a cell's head is not a well's pumping level; record locations, depths and pump
settings are approximate; a 100-250 m cell averages over many wells.
"""
from __future__ import annotations

import csv
import math

import numpy as np

MARGIN_M = 3.0          # [A] a few feet of drawdown and well loss below the cell's head, and a margin
RECOVER_M = 0.0         # [A] a dry well draws again once the head is back at its pump
# Drinking water standards by species name, mg/L (EPA): nitrate as N 10 (MCL), chloride 250 (secondary)
STANDARDS = {"nitrate": 10.0, "nitrogen": 10.0, "chloride": 250.0}


def standard_of(species):
    """The default drinking water standard (mg/L) for a species by name [A: nitrate and nitrogen take nitrate's], or None."""
    s = species.lower()
    for k, x in STANDARDS.items():
        if k in s:
            return x
    return None


def read_wells(src):
    """Wells from a dict of lists or a CSV (one row a well): pump_elevation_m, or land_surface_m and pump_depth_m;
    optional weight (homes on the well, relative; default 1), x, y and id. Returns a dict of float arrays, in the
    source's order (a framework's well list, Basin Ledger's B7 points, follows it), and well_ids(src) the ids."""
    if isinstance(src, dict):
        cols = {k: list(v) for k, v in src.items()}
    elif hasattr(src, "columns"):
        cols = {c: list(src[c]) for c in src.columns}
    else:
        with open(src, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        cols = {k: [r[k] for r in rows] for k in (rows[0] if rows else {})}
    known = {"pump_elevation_m", "land_surface_m", "pump_depth_m", "weight", "x", "y", "id"}
    unknown = set(cols) - known
    if unknown:
        raise ValueError(f"unknown well columns: {sorted(unknown)}")
    out = {k: np.asarray([float(x) if x not in (None, "") else math.nan for x in v], dtype=float) for k, v in cols.items() if k != "id"}
    if "pump_elevation_m" not in out:
        if not {"land_surface_m", "pump_depth_m"} <= set(out):
            raise ValueError("each well needs pump_elevation_m, or land_surface_m and pump_depth_m")
        out["pump_elevation_m"] = out["land_surface_m"] - out["pump_depth_m"]
    n = out["pump_elevation_m"].size
    if n == 0:
        raise ValueError("a user's wells need at least one well")
    if np.isnan(out["pump_elevation_m"]).any():
        raise ValueError("every well needs its pump's elevation")
    w = out.get("weight", np.ones(n))
    if (np.isnan(w) | (w < 0)).any() or not w.sum() > 0:
        raise ValueError("well weights are non-negative numbers, not all zero")
    out["weight"] = w
    if any(v.size != n for v in out.values()):
        raise ValueError("every well column has one value a well")
    return out


def well_ids(src):
    """Each well's id in read_wells's order: the source's `id` column as text, else the well's position "0", "1", ..."""
    if isinstance(src, dict):
        ids = src.get("id")
    elif hasattr(src, "columns"):
        ids = list(src["id"]) if "id" in src.columns else None
    else:
        with open(src, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        ids = [r["id"] for r in rows] if rows and "id" in rows[0] else None
    n = read_wells(src)["pump_elevation_m"].size
    if ids is None:
        return tuple(str(i) for i in range(n))
    ids = tuple(str(x) for x in ids)
    if len(ids) != n or len(set(ids)) != n:
        raise ValueError("well ids are one a well and unique")
    return ids


def step(head, pump, dry_before, margin=MARGIN_M, recover=RECOVER_M):
    """One day of the wells' state. Returns (column, short, dry): column = head - pump (NaN where no head); a well
    already dry stays dry until the head is `recover` above its pump."""
    head = np.asarray(head, dtype=float)
    column = head - pump
    known = ~np.isnan(column)
    threshold = np.where(dry_before, max(recover, 0.0), 0.0)
    dry = known & (np.where(known, column, np.inf) <= threshold)
    short = known & ~dry & (np.where(known, column, np.inf) < margin)
    return column, short, dry


def over_standard(conc_kg_m3, standard_mg_l):
    """Wells whose water is over a standard (concentration in kg m-3 is g/L; mg/L = 1000 kg m-3); NaN is not over."""
    c = np.asarray(conc_kg_m3, dtype=float) * 1000.0
    return np.where(np.isnan(c), False, c > standard_mg_l)
