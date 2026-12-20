"""Emission rates for a network's generators from eGRID's units (waterledger_data.grid_rates; design 0029, round 3)."""
import csv
import gzip
from types import SimpleNamespace

import pytest

from waterledger_data import grid_rates as G

COLS = ("orispl", "unit", "state", "ba", "lat", "lon", "prime_mover", "fuel", "fuel_class", "heat_mmbtu", "nox_kg", "so2_kg",
        "co2_kg", "ch4_kg", "n2o_kg", "nox_source", "so2_source", "co2_source", "ch4_source", "nox_control")


def unit(orispl, ba, lon, lat, pm="CT", fuel="NG", cls="gas", heat=1000.0, nox=1.0, src="measured", **kw):
    u = dict(orispl=orispl, unit=str(kw.pop("unit", 1)), state=kw.pop("state", "TX"), ba=ba, lat=lat, lon=lon, prime_mover=pm,
             fuel=fuel, fuel_class=cls, heat_mmbtu=heat, nox_kg=nox, so2_kg=0.0, co2_kg=53.06 * heat, ch4_kg=0.001 * heat,
             n2o_kg=0.0001 * heat, nox_source=src, so2_source="estimated", co2_source="measured", ch4_source="estimated",
             nox_control="")
    u.update(kw)
    return u


# two buses in BA "A", one in BA "B"; plants beside each
BUSES = {"west": (-100.0, 31.0), "east": (-96.0, 31.0), "far": (-90.0, 31.0)}
TABLE = [unit(1, "A", -100.1, 31.0, heat=1000.0, nox=10.0), unit(1, "A", -100.1, 31.0, unit=2, heat=3000.0, nox=50.0),
         unit(2, "A", -96.1, 31.0, pm="GT", heat=2000.0, nox=100.0),
         unit(3, "A", -95.9, 31.0, pm="ST", fuel="LIG", cls="coal", heat=5000.0, nox=400.0),
         unit(4, "B", -90.1, 31.0, pm="GT", heat=1000.0, nox=999.0),
         unit(5, "C", -80.0, 40.0, pm="CA", heat=1000.0, nox=7.0, state="PA"),
         unit(6, "A", -96.0, 31.1, pm="FC", heat=500.0, nox=0.0, src="", co2_kg=0.0, co2_source="")]


def nox(rows, gen):
    return {r["species"]: r for r in rows if r["generator"] == gen}["nox"]


def test_a_rate_is_the_pools_emissions_over_its_fuel():
    r = G.rates(TABLE[:2])
    assert r["nox"] == pytest.approx(60.0 / (4000.0 / G.MMBTU_PER_MWH))
    assert r["co2"] == pytest.approx(53.06 * G.MMBTU_PER_MWH)


def test_a_blank_source_is_unknown_not_zero():
    pool = [unit(1, "A", 0, 0, heat=1000.0, nox=10.0), unit(2, "A", 0, 0, heat=9000.0, nox=0.0, src="")]
    assert G.rates(pool)["nox"] == pytest.approx(10.0 / (1000.0 / G.MMBTU_PER_MWH))
    assert "nox" not in G.rates([pool[1]])


def test_each_generator_takes_the_most_specific_pool():
    gens = [{"name": "W CCGT", "carrier": "CCGT", "bus": "west"},
            {"name": "E OCGT", "carrier": "OCGT", "bus": "east"},
            {"name": "E CCGT", "carrier": "CCGT", "bus": "east"},                  # no CC at east: the BA's (plant 1)
            {"name": "W coal", "carrier": "coal", "bus": "west"},                  # none at west: the BA's lignite
            {"name": "Plant 2", "carrier": "OCGT", "bus": "west", "plant_id": 2},  # named: its own plant
            {"name": "W wind", "carrier": "onwind", "bus": "west"}]
    rows, info = G.network_rates(gens, {k: v for k, v in BUSES.items() if k != "far"}, table=TABLE)
    assert info["region"] == ["A"]
    basis = {r["generator"]: r["basis"] for r in rows}
    assert basis == {"W CCGT": "bus", "E OCGT": "bus", "E CCGT": "ba", "W coal": "ba", "Plant 2": "plant"}
    assert nox(rows, "W CCGT")["kg_per_mwh_fuel"] == pytest.approx(60.0 / (4000.0 / G.MMBTU_PER_MWH))
    assert nox(rows, "E OCGT")["kg_per_mwh_fuel"] == pytest.approx(100.0 / (2000.0 / G.MMBTU_PER_MWH))
    assert nox(rows, "W coal")["units"] == 1 and nox(rows, "W CCGT")["plants"] == 1
    assert nox(rows, "W CCGT")["nox_measured_share"] == 1.0


def test_the_region_keeps_a_neighbours_plants_out():
    """BA B's plant is nearer the east bus than its own BA's would be without a region, but stays out of A's network."""
    gens = [{"name": "E OCGT", "carrier": "OCGT", "bus": "east"}]
    rows, _ = G.network_rates(gens, {"west": BUSES["west"], "east": BUSES["east"]}, table=TABLE)
    assert nox(rows, "E OCGT")["units"] == 1
    rows, info = G.network_rates(gens, BUSES, table=TABLE)
    assert info["region"] == ["A", "B"] and nox(rows, "E OCGT")["units"] == 1   # B's plant is at "far", not "east"
    rows, _ = G.network_rates([{"name": "F CCGT", "carrier": "CCGT", "bus": "far"}], BUSES, region=["B"], table=TABLE)
    assert nox(rows, "F CCGT")["basis"] == "us"   # no CC in B: the U.S. (plants 1 and 5)
    assert nox(rows, "F CCGT")["plants"] == 2


def test_fuel_cells_and_lignite():
    assert not [u for u in TABLE if G._of(u, G.CARRIERS["OCGT"]) and u["prime_mover"] == "FC"]
    assert [u["orispl"] for u in TABLE if G._of(u, G.CARRIERS["lignite"])] == [3]
    assert "fuel_cell" not in G.CARRIERS


def test_the_written_table_is_basin_ledgers(tmp_path):
    rows, _ = G.network_rates([{"name": "W, CCGT", "carrier": "CCGT", "bus": "west"}], BUSES, table=TABLE)
    G.write(rows, tmp_path / "rates.csv")
    with open(tmp_path / "rates.csv", newline="", encoding="utf-8") as f:
        back = list(csv.DictReader(f))
    assert {r["generator"] for r in back} == {"W, CCGT"} and {r["carrier"] for r in back} == {""}
    assert sorted(r["species"] for r in back) == sorted(G.SPECIES)
    assert all(float(r["kg_per_mwh_fuel"]) >= 0 for r in back)


def test_a_pypsa_networks_generators_and_plant_ids():
    pd = pytest.importorskip("pandas")
    n = SimpleNamespace(
        generators=pd.DataFrame({"carrier": ["CCGT", "solar"], "bus": ["west", "east"], "plant_id_eia": [1, None]},
                                index=["g1", "g2"]),
        buses=pd.DataFrame({"x": [-100.0, -96.0], "y": [31.0, 31.0]}, index=["west", "east"]))
    gens, buses = G.from_network(n)
    assert gens[0] == {"name": "g1", "carrier": "CCGT", "bus": "west", "plant_id": 1}
    assert buses == {"west": (-100.0, 31.0), "east": (-96.0, 31.0)}
    rows, _ = G.network_rates(gens, buses, table=TABLE)
    assert {r["basis"] for r in rows} == {"plant"}


# ---------- eGRID2023's units, as shipped ----------
def test_the_shipped_table_reads_and_closes_on_carbon():
    us = G.units()
    assert len(us) > 10000
    gas = G.rates([u for u in us if G._of(u, G.CARRIERS["gas"])])
    assert gas["co2"] == pytest.approx(53.06 * G.MMBTU_PER_MWH, rel=0.01)   # 40 CFR 98 Table C-1, natural gas
    cc, ocgt = (G.rates([u for u in us if G._of(u, G.CARRIERS[c])])["nox"] for c in ("CCGT", "OCGT"))
    assert cc < ocgt / 3
    with gzip.open(G.UNITS_TABLE, "rt", encoding="utf-8") as f:
        assert tuple(next(csv.reader(f))) == COLS


def test_a_named_plant_in_ercot():
    """Fayette Power Project (ORISPL 6179, coal, ERCOT) matched by its plant ID; Austin's gas by its bus."""
    gens = [{"name": "Fayette", "carrier": "coal", "bus": "Austin", "plant_id": 6179},
            {"name": "Austin CCGT", "carrier": "CCGT", "bus": "Austin"}]
    rows, info = G.network_rates(gens, {"Austin": (-97.74, 30.27), "Dallas": (-96.80, 32.78)})
    assert info["region"] == ["ERCO"]
    assert nox(rows, "Fayette")["basis"] == "plant" and nox(rows, "Fayette")["plants"] == 1
    assert nox(rows, "Austin CCGT")["basis"] == "bus"
