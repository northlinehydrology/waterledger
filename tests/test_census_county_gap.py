"""A place whose internal point falls between the generalized county outlines takes the county it overlaps most
(Queen Anne town, Maryland, Dec 31, 2026)."""
from waterledger_data import census


def _feat(geoid, name, base, lat, lon, ring):
    return {"a": {"GEOID": geoid, "NAME": name, "BASENAME": base, "INTPTLAT": str(lat), "INTPTLON": str(lon)}, "rings": [ring]}


def test_point_in_a_gap_takes_the_county_it_overlaps_most(monkeypatch):
    west = [[-76.10, 38.90], [-76.00, 38.90], [-76.00, 39.00], [-76.10, 39.00], [-76.10, 38.90]]
    east = [[-75.99, 38.90], [-75.90, 38.90], [-75.90, 39.00], [-75.99, 39.00], [-75.99, 38.90]]     # a 0.01 degree gap between them
    town = [[-76.03, 38.94], [-75.995, 38.94], [-75.995, 38.96], [-76.03, 38.96], [-76.03, 38.94]]   # mostly in the west county
    feats = {"place": [_feat("2464500", "Queen Anne town", "Queen Anne", 38.95, -75.995, town)],
             "cousub": [],
             "county": [_feat("24035", "Queen Anne's County", "Queen Anne's", 38.95, -76.05, west),
                        _feat("24041", "Talbot County", "Talbot", 38.95, -75.95, east)]}
    monkeypatch.setattr(census, "_features", lambda kind, st: feats[kind])
    g = census.places("24").set_index("geoid")
    assert g.at["2464500", "county"] == "Queen Anne's" and g.at["2464500", "county_fips"] == "24035"
    assert g.at["24041", "county"] == "Talbot"
