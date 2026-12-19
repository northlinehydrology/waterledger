"""waterledger.scenario in any state: a place carries its state from its GEOID, and every reader after place() uses that state's files.
The files here are small stand-ins put in the module's cache, so nothing is downloaded."""
import pytest

from waterledger import citations, scenario as sc
from waterledger_data.waters import plant_name


@pytest.fixture
def files():
    saved = dict(sc._cache)
    yield sc._cache
    sc._cache.clear()
    sc._cache.update(saved)


def test_state_from_geoid():
    assert sc.state_of("2608131240") == "MI"
    assert sc.state_of("4835000") == "TX"
    assert sc.state_of("51107") == "VA"


def test_place_and_find_read_the_states_file(files):
    files["tx/places"] = {"places": [{"g": "4835000", "n": "Houston city", "b": "Houston", "k": "city", "c": "Harris", "x": 0, "y": 0},
                                     {"g": "4835012", "n": "South Houston city", "b": "South Houston", "k": "city", "c": "Harris", "x": 0, "y": 0}]}
    p = sc.place("4835000")
    assert (p["st"], p["base"]) == ("TX", "Houston")
    assert sc.find("houston city", state="tx") == "4835000"
    assert sc.find("houston city", county="Harris County", state="TX") == "4835000"
    with pytest.raises(KeyError, match="Texas"):
        sc.place("4899999")


def test_lonlat_uses_the_states_projection(files):
    files["tx/map"] = {"projection": {"kx": 0.88, "scale": 10.0, "lon0": -106.6, "lat1": 36.5}}
    lon, lat = sc.lonlat({"x": 88.0, "y": 70.0, "st": "TX"})
    assert lon == pytest.approx(-96.6) and lat == pytest.approx(29.5)


def test_nearest_system_as_the_page_reads_it():
    n = sc.near_system({"g": "1", "ns": ["TX1010013", "CITY OF HOUSTON", 2200000, 500000, 3.4]})
    assert n == {"w": {"pwsid": "TX1010013", "name": "CITY OF HOUSTON", "pop": 2200000, "connections": 500000}, "place": None, "km": 3.4}
    assert sc.near_system({"g": "1", "ns": None}) is None
    assert sc.near_system({"g": "1", "pl": [[0, 2.0, 1, 0, None]]}) is None, "a file that chooses plants and has no `ns` has no sizable system near"


@pytest.mark.parametrize("p,inc", [
    ({"k": "city", "lv": "place"}, True), ({"k": "cdp", "lv": "place"}, False), ({"k": "town", "lv": "cousub"}, False),
    ({"k": "borough"}, True), ({"k": "charter township"}, False), ({"k": "county", "lv": "county"}, False)])
def test_incorporated_as_the_page(p, inc):
    assert sc.incorporated(p) is inc
    assert sc.land_default(inc) == ((50, "built") if inc else (200, "farm"))


@pytest.mark.parametrize("raw,name", [
    ("69TH STREET PLANT", "69th Street Plant"), ("YCUA REGIONAL WWTP", "YCUA Regional WWTP"), ("ST. MARY'S CO WWTP", "St. Mary's County WWTP"),
    ("KENT CO-WYOMING STP", "Kent County-Wyoming STP"), ("GRAND RAPIDS WRRF (CSO)", "Grand Rapids WRRF (CSO)"), ("CADILLAC TWP WTW", "Cadillac Twp WTW")])
def test_plant_names_as_the_page_writes_them(raw, name):
    assert plant_name(raw) == name


def test_shared_citation_names_no_state():
    """eia923_2024 is cited in every state for the method; a state's own figures go in its own sources."""
    assert "Michigan" not in citations.SOURCES["eia923_2024"][0]
