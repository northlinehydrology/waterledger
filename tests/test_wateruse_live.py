"""County water use from the public sources, against the values in docs/methods/water-use-sources.md (nightly; pytest -m live).
Texas downloads TWDB's report through its SSRS viewer, and Virginia reads DEQ's report PDF (about 80 MB, cached)."""
import pytest

from waterledger_data import wateruse as wu

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def usgs():
    return wu.usgs_2015()["counties"]


# Loudoun's total is 11.62 with commercial (0.05); the methods note's 11.57 left commercial out.
@pytest.mark.parametrize("fips, public, total, delivered", [("39049", 155.82, 188.31, 63.89), ("48453", 122.10, 134.11, 82.06),
                                                             ("51107", 6.86, 11.62, 27.08), ("26081", 9.01, 27.76, 31.78)])
def test_usgs_2015(usgs, fips, public, total, delivered):
    r = usgs[fips]
    assert r["mgd"]["public_supply"] == pytest.approx(public, abs=0.005) and r["mgd"]["total"] == pytest.approx(total, abs=0.005)
    assert r["delivered_to_homes_mgd"] == pytest.approx(delivered, abs=0.005)


def test_usgs_covers_every_county(usgs):
    assert len(usgs) > 3200 and usgs["26081"]["mgd"]["golf"] == 1.91 and usgs["51107"]["mgd"]["commercial"] == 0.05
    assert sum(1 for f in usgs if f.startswith("39")) == 88 and sum(1 for f in usgs if f.startswith("48")) == 254


# ODNR's service keeps taking late reports for past years. Hayden Heights Park's 2024 well (public, 4.48 MG) is one. The methods note's values
# were read Oct 29, 2026. The nightly first saw the well on Dec 13. So the live totals are held to the note within 0.1% (63 MG of
# Franklin's public total). test_wateruse.py::test_ohio_totals_by_county_and_use holds the arithmetic exactly.
def test_ohio_franklin_2024():
    o = wu.ohio(2024)
    sv = o["counties"]["39049"]["source_values"]
    assert sv["Public"]["total"] == pytest.approx(63017, rel=1e-3) and sum(v["total"] for v in sv.values()) == pytest.approx(92441, rel=1e-3)
    assert sv["Mineral Extraction"]["total"] == pytest.approx(28094, rel=1e-3)
    assert o["counties"]["39049"]["mgd"]["public_supply"] == pytest.approx(172.18, rel=1e-3)
    assert len(o["counties"]) == 88 and wu.ohio()["basis"]["year"] >= 2024


def test_texas_travis_2024():
    t = wu.texas(2024)
    sv = t["counties"]["48453"]["source_values"]
    assert sv["Municipal"]["total"] == 209045 and sv["Total"]["total"] == 228721
    assert sv["Municipal"]["ground"] + sv["Municipal"]["surface"] + sv["Municipal"]["reuse"] == 209045
    assert len(t["counties"]) == 254


def test_virginia_loudoun_2024():
    v = wu.virginia(2024)
    assert v["counties"]["51107"]["mgd"]["total"] == 17.19 and v["counties"]["51107"]["ground_mgd"]["total"] == 1.59
    assert len(v["counties"]) == 133                       # 95 counties and 38 independent cities
