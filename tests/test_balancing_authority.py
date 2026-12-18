"""A place's grid (balancing authority): the national rule (national.provider.place_ba), Texas's own territory layer from PUCT's service areas
(layers.tx_utilities, energy.puct_ba), and the places it was wrong at before Dec 18, 2026. HIFLD draws most Texas utilities over whole counties,
and the base ranks a place's utilities by EIA customers, so Houston took Entergy Texas's grid (MISO) from a territory drawn over all of Harris
County, though CenterPoint (ERCOT) serves it."""
import pytest

from waterledger import context as cx
from waterledger.national.provider import SLIVER, place_ba
from waterledger_data import energy, layers


def _ctx(*rows, near=()):
    U = lambda name, ba, share, mw: cx.Utility(name=name, type="Investor Owned", share_of_place=share, avg_mw=mw, balancing_authority=ba)
    E = cx.Energy(provider="national", sources=[], utilities=[U(*r) for r in rows], nearest_utilities=[U(*r) for r in near])
    return type("Ctx", (), {"energy": E})()


def test_first_utility_sets_the_grid():
    assert place_ba(_ctx(("Entergy Texas", "MISO", 0.97, 2500.0), ("CenterPoint", "ERCO", 1.0, None))) == "MISO"      # the rule, not the data
    assert place_ba(_ctx(("Detroit Edison", "MISO", 0.6, 5000.0), ("Indiana Michigan Power", "PJM", 0.4, 600.0))) == "MISO"


def test_a_sliver_does_not_set_the_grid():
    """Elkhart, Indiana: NIPSCO ranks first on customers with 2.6% of the city; Indiana Michigan Power and a cooperative, both PJM, cover it."""
    elkhart = _ctx(("Northern Indiana Pub Serv", "MISO", 0.026, 1900.0), ("Indiana Michigan Power", "PJM", 0.974, 2600.0),
                   ("Midwest Energy Cooperative", "PJM", 1.0, 40.0))
    assert place_ba(elkhart) == "PJM"
    assert SLIVER == 0.1


def test_a_sliver_stands_when_the_rest_disagree_or_sell_nothing():
    """Clay County, Minnesota's townships: Moorhead's utility (SPP) and two MISO cooperatives each drawn over most of them: no one other grid."""
    clay = _ctx(("Northern States Power", "MISO", 0.075, 5000.0), ("City of Moorhead", "SWPP", 0.99, 60.0), ("Red River Valley Coop", "MISO", 0.93, 20.0))
    assert place_ba(clay) == "MISO"
    no_sales = _ctx(("Northern States Power", "MISO", 0.05, 5000.0), ("City of St Paul - (NE)", "SWPP", 1.0, None))      # Nebraska's, misplaced
    assert place_ba(no_sales) == "MISO"


def test_nearest_served_place_when_no_territory_covers_it():
    assert place_ba(_ctx(near=[("Old Dominion Power", "LGEE", 1.0, 100.0)])) == "LGEE"
    assert place_ba(_ctx()) is None


def test_puct_ba():
    """PUCT's ISO where it names one, unless EIA-861 names another RTO; HIFLD's control area where PUCT names none or several."""
    assert energy.puct_ba("ERCOT", None, "MISO") == "ERCO"           # CenterPoint, Lubbock (HIFLD's older areas have it in SPP)
    assert energy.puct_ba("ERCOT", "MISO", "MISO") == "MISO"          # Jasper-Newton Electric Cooperative: EIA-861 is the utility's own report
    assert energy.puct_ba("MISO", "MISO", None) == "MISO"
    assert energy.puct_ba("WECC", None, "EPE") == "EPE"              # an interconnection, not a balancing authority
    assert energy.puct_ba("ERCOT,SPP", "ERCO", "SWPP") == "SWPP"      # a cooperative in two grids: the base's rule
    assert energy.puct_ba("ERCOT,SPP", "ERCO", None) == "ERCO"
    assert energy.puct_ba("", None, None) is None


def test_texas_has_its_own_utility_layer():
    got = {L.category: L for L in layers.for_state("TX")}
    assert set(got) == {"utilities"} and got["utilities"].mode == "replaces" and got["utilities"].sources == ("puct_territory",)
    from waterledger.citations import SOURCES, SHORT
    assert "puct_territory" in SOURCES and SHORT["puct_territory"] == "PUCT"


# Places whose grid is known from the utility that serves them, in Texas on both sides of every boundary, and elsewhere where the base's rule
# was wrong or easy to get wrong.
TEXAS = {"Houston city": "ERCO", "Katy city": "ERCO", "League City city": "ERCO", "Baytown city": "ERCO", "Midland city": "ERCO", "Odessa city": "ERCO",
         "Tyler city": "ERCO", "Lufkin city": "ERCO", "Wichita Falls city": "ERCO", "Lubbock city": "ERCO", "Dallas city": "ERCO", "Austin city": "ERCO",
         "San Antonio city": "ERCO", "Bryan city": "ERCO",
         "Conroe city": "MISO", "Huntsville city": "MISO", "Beaumont city": "MISO", "Cleveland city": "MISO", "Dayton city": "MISO",
         "Amarillo city": "SWPP", "Longview city": "SWPP", "Texarkana city": "SWPP", "Mount Pleasant city": "SWPP", "El Paso city": "EPE"}


@pytest.mark.live
def test_texas_places_on_the_right_grid():
    """Built from PUCT's service areas (cached, or fetched once), the first utility at each place is on the grid that serves it."""
    from waterledger.national.data import LiveData
    pl = LiveData("TX").places()
    lay = layers.tx_utilities(pl)
    g = dict(zip(pl.name, pl.geoid))
    got = {n: lay[g[n]][0]["balancing_authority"] for n in TEXAS}
    assert got == TEXAS
    assert lay[g["Houston city"]][0]["name"].startswith("CenterPoint") and lay[g["Conroe city"]][0]["name"].startswith("Entergy Texas")
    assert len(lay) == len(pl)                       # every place, PUCT's or the base's


ELSEWHERE = {"Elkhart city, IN": "PJM", "Fort Wayne city, IN": "PJM", "Indianapolis city (balance), IN": "MISO", "Chicago city, IL": "PJM",
             "Decatur city, IL": "MISO", "Grand Rapids city, MI": "MISO", "Minneapolis city, MN": "MISO", "Blue Ridge city, GA": "TVA",
             "Milford borough, PA": "NYIS", "Leesburg town, VA": "PJM", "Tempe city, AZ": "SRP"}


@pytest.mark.live
@pytest.mark.parametrize("query", sorted(ELSEWHERE))
def test_places_elsewhere_on_the_right_grid(query):
    import waterledger as wl
    assert place_ba(wl.place(query).context()) == ELSEWHERE[query]


@pytest.mark.live
def test_houston_estimate_on_ercot():
    """The estimate's power-plant water is ERCOT's at Houston (it was MISO's before the Texas layer). Needs a Texas snapshot with layers.json."""
    import waterledger as wl
    from waterledger.national.provider import state_data
    if state_data("TX").layer("utilities") is None:
        pytest.skip("the Texas snapshot predates its utility layer")
    est = wl.Site(place=wl.place("Houston city, TX"), facility=wl.DataCenter(it_mw=100, cooling="towers")).estimate()
    assert est.grid_water.balancing_authority == "ERCO"
