"""Emission rates for a power network's generators, from eGRID's units (design 0029, tier 1, round 3).

Basin Ledger books each generator's air as its fuel times a rate per MWh of fuel (``[grid] emission_rates``). This
module writes that table for a network, PyPSA-USA's or any other with located buses, from eGRID2023's combustion units
(``tables/egrid_units_2023.csv.gz``; docs/methods/power_air/egrid_units.py): what the units of the generator's
technology burned and emitted in 2023, summed, over their fuel. Each generator's rows say how it was matched
(``basis``), from the most to the least specific:

  plant     the generator names its EIA plant (a ``plant_id_eia`` column or like it): that plant's units of its technology
  bus       the units of its technology whose nearest bus is the generator's (a clustered network's generators stand for
            the plants of their bus) [A: nearest bus, not the network's own clustering regions]
  ba        the units of its technology in the bus's balancing authority (the BA of the plant nearest the bus) [A]
  region    the units of its technology anywhere in the network's region
  us        the units of its technology anywhere in the U.S.

A carrier is a fuel class, for gas a technology, and for lignite a fuel (``CARRIERS``: PyPSA-USA's and PyPSA-Eur's names
by default; a network with both coal and lignite passes its own, its coal without LIG). A carrier that burns nothing gets
no rows, and nor do fuel cells: eGRID gives them no emissions (waterledger-models' ``air.FUEL_CELL_LB_PER_MWH`` has
vendor figures). Each species' rate is over the units eGRID gives a figure for (a blank source is unknown, not zero).
OCGT is every gas unit not in a combined cycle: simple cycle turbines, engines and steam boilers [A]. Rates are annual means, per MWh of the fuel's
higher heating value (eGRID's heat input) [A: a network whose efficiencies are on a lower heating value burns more fuel per
MWh than its rate assumes]. CO2 is included, so the table's CO2 is the plants' own over the carrier's factor.
"""
from __future__ import annotations

import csv
import gzip
import os
from collections import defaultdict

UNITS_TABLE = os.path.join(os.path.dirname(__file__), "tables", "egrid_units_2023.csv.gz")
SPECIES = ("co2", "nox", "so2", "ch4", "n2o")
MMBTU_PER_MWH = 3.412142
CC = frozenset({"CA", "CT", "CS", "CC"})   # eGRID's combined cycle prime movers
# a network's carrier -> (eGRID fuel class, gas technology: "cc", "other" (simple cycle, engines, boilers) or None for
# all but fuel cells, and eGRID fuel codes or None for all of the class)
CARRIERS = {"CCGT": ("gas", "cc", None), "OCGT": ("gas", "other", None), "gas": ("gas", None, None),
            "coal": ("coal", None, None), "lignite": ("coal", None, frozenset({"LIG"})), "oil": ("oil", None, None),
            "biomass": ("biomass", None, None), "waste": ("waste", None, None)}
PLANT_ID = ("plant_id_eia", "eia_plant_id", "orispl", "plant_id")
FIELDS = ("generator", "carrier", "species", "kg_per_mwh_fuel", "basis", "units", "plants", "heat_mmbtu", "nox_measured_share")

_units = None


def units(path: str = UNITS_TABLE) -> list[dict]:
    """eGRID2023's combustion units (heat input in MMBtu, emissions in kg), one dict each."""
    global _units
    if path == UNITS_TABLE and _units is not None:
        return _units
    with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
        out = []
        for r in csv.DictReader(f):
            for k in ("lat", "lon", "heat_mmbtu", *(f"{s}_kg" for s in SPECIES)):
                r[k] = float(r[k])
            r["orispl"] = int(r["orispl"])
            out.append(r)
    if path == UNITS_TABLE:
        _units = out
    return out


def _of(u: dict, cls: tuple) -> bool:
    fuel, tech, codes = cls
    if u["fuel_class"] != fuel or (codes is not None and u["fuel"] not in codes):
        return False
    pm = u["prime_mover"]
    return pm != "FC" and (tech is None or (tech == "cc") == (pm in CC))


def _src(s: str) -> str:
    return "ch4_source" if s == "n2o" else f"{s}_source"


def rates(pool: list[dict]) -> dict[str, float]:
    """kg per MWh of fuel for each species: the emissions of the pool's units with a figure for it over their fuel (so
    larger units weigh more). A species no unit has a figure for is left out."""
    out = {}
    for s in SPECIES:
        known = [u for u in pool if u[_src(s)]]
        heat = sum(u["heat_mmbtu"] for u in known)
        if heat > 0:
            out[s] = sum(u[f"{s}_kg"] for u in known) / (heat / MMBTU_PER_MWH)
    return out


def _nearest(points: list[tuple[float, float]], places: list[tuple[float, float]]) -> list[int]:
    """For each (lon, lat) point, the index of the nearest place, by great-circle distance."""
    import numpy as np
    q = np.radians(np.asarray(places, float).reshape(-1, 2))
    out = []
    for x, y in np.radians(np.asarray(points, float).reshape(-1, 2)):
        h = np.sin((q[:, 1] - y) / 2) ** 2 + np.cos(y) * np.cos(q[:, 1]) * np.sin((q[:, 0] - x) / 2) ** 2
        out.append(int(np.argmin(h)))
    return out


def _plant_id(v) -> int | None:
    """An EIA plant ID as an int, from an int, a whole float (a pandas column with gaps) or a string; else None."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(f) if f == f and f == int(f) and f > 0 else None


def network_rates(generators: list[dict], buses: dict[str, tuple[float, float]], region: list[str] | None = None,
                  carriers: dict = CARRIERS, table: list[dict] | None = None) -> tuple[list[dict], dict]:
    """Rows of ``[grid] emission_rates`` for each generator that burns fuel, and what was inferred.

    generators: dicts with ``name``, ``carrier``, ``bus`` and optionally ``plant_id`` (EIA's ORISPL).
    buses: {bus: (lon, lat)}. region: the network's balancing authorities (eGRID's BA codes) or states; by default, the
    BAs of the plants nearest the buses [A]. Units outside it are left out, so a regional network's edge buses don't
    take its neighbours' plants."""
    table = units() if table is None else table
    plants = {}
    for u in table:
        plants.setdefault(u["orispl"], ((u["lon"], u["lat"]), u["ba"]))
    ids, names = list(plants), list(buses)
    bus_ba = {b: plants[ids[i]][1] for b, i in zip(names, _nearest([buses[b] for b in names], [plants[o][0] for o in ids]))}
    if region is None:
        region = sorted(set(bus_ba.values()))
    keep = set(region)
    inside = [u for u in table if u["ba"] in keep or u["state"] in keep]
    held = sorted({u["orispl"] for u in inside})
    near = dict(zip(held, (names[i] for i in _nearest([plants[o][0] for o in held], [buses[b] for b in names]))))
    at_bus, in_ba, of_plant = defaultdict(list), defaultdict(list), defaultdict(list)
    for u in inside:
        at_bus[near[u["orispl"]]].append(u)
        in_ba[u["ba"]].append(u)
    for u in table:
        of_plant[u["orispl"]].append(u)
    rows = []
    for g in generators:
        cls = carriers.get(g["carrier"])
        if cls is None:
            continue
        pid = _plant_id(g.get("plant_id"))
        tries = (("plant", of_plant.get(pid, [])),
                 ("bus", at_bus.get(g["bus"], [])),
                 ("ba", in_ba.get(bus_ba.get(g["bus"]), [])),
                 ("region", inside), ("us", table))
        for basis, pool in tries:
            pool = [u for u in pool if _of(u, cls) and u["heat_mmbtu"] > 0]
            if pool:
                break
        else:
            raise ValueError(f"no eGRID unit burns {cls[0]} as {g['carrier']!r} does")
        heat = sum(u["heat_mmbtu"] for u in pool)
        measured = sum(u["heat_mmbtu"] for u in pool if u["nox_source"] == "measured") / heat
        for s, v in rates(pool).items():
            rows.append({"generator": g["name"], "carrier": "", "species": s, "kg_per_mwh_fuel": v, "basis": basis,
                         "units": len(pool), "plants": len({u["orispl"] for u in pool}), "heat_mmbtu": heat,
                         "nox_measured_share": measured})
    return rows, {"region": list(region), "bus_ba": bus_ba}


def from_network(n) -> tuple[list[dict], dict]:
    """A PyPSA network's generators (name, carrier, bus, the EIA plant where a column gives it) and buses' (x, y)."""
    g = n.generators
    col = next((c for c in g.columns if c.lower() in PLANT_ID), None)
    gens = [{"name": name, "carrier": r["carrier"], "bus": r["bus"], "plant_id": r[col] if col else None}
            for name, r in g.iterrows()]
    buses = {b: (float(r["x"]), float(r["y"])) for b, r in n.buses.iterrows()}
    return gens, buses


def write(rows: list[dict], path) -> None:
    """The table Basin Ledger reads (``generator``, ``carrier``, ``species``, ``kg_per_mwh_fuel``), with how each row was
    made beside it (Basin Ledger reads only its own columns)."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})


def main(argv=None) -> None:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m waterledger_data.grid_rates",
                                 description="Basin Ledger's [grid] emission_rates for a PyPSA network, from eGRID2023's units")
    ap.add_argument("network", help="a PyPSA network file (netCDF or HDF5)")
    ap.add_argument("out", help="the CSV to write")
    ap.add_argument("--region", nargs="*", help="the network's BAs or states (eGRID codes); by default, inferred from its buses")
    a = ap.parse_args(argv)
    import pypsa
    gens, buses = from_network(pypsa.Network(a.network))
    rows, info = network_rates(gens, buses, region=a.region)
    write(rows, a.out)
    by = defaultdict(set)
    for r in rows:
        by[r["basis"]].add(r["generator"])
    print(f"{len({r['generator'] for r in rows})} generators that burn fuel -> {a.out}; region {', '.join(info['region'])}")
    for b in ("plant", "bus", "ba", "region", "us"):
        if by[b]:
            print(f"  {b}: {len(by[b])}")


if __name__ == "__main__":
    main()
