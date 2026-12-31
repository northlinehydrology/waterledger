"""The cooling-reservoir basis rule (docs/methods/power_water/pond_basis.py): a pond plant's report is read as forced-only or total against
its modeled forced and natural evaporation, and every plant ends on forced + the natural evaporation counted for it, which is counted only
where the reservoir was built to cool the plant (Dec 29, 2026)."""
import importlib.util
import math
import os

import pandas as pd
import pytest

HERE = os.path.dirname(__file__)
PW = os.path.join(HERE, "..", "docs", "methods", "power_water")


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(PW, f"{name}.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


PB = _load("pond_basis")


def test_forced_reporter_gets_the_counted_natural_evaporation():
    assert PB.classify(r=100.0, f=100.0, n_full=200.0, n_counted=150.0, gen=1e6) == ("forced", 100.0, 150.0)


def test_total_reporter_keeps_its_report_when_the_whole_area_counts():
    basis, forced, natural = PB.classify(r=300.0, f=100.0, n_full=200.0, n_counted=200.0, gen=1e6)
    assert basis == "total" and forced + natural == pytest.approx(300.0) and natural == 200.0


def test_total_reporter_on_a_large_reservoir_drops_the_uncounted_area():
    basis, forced, natural = PB.classify(r=300.0, f=100.0, n_full=200.0, n_counted=50.0, gen=1e6)
    assert basis == "total" and (forced, natural) == pytest.approx((100.0, 50.0))


def test_between_the_bases_is_kept_as_reported_and_split():
    """A report kept as reported is forced up to the model's forced evaporation and natural for the rest, up to the counted [A]."""
    r = math.sqrt(100.0 * 300.0)            # halfway on the log scale
    assert PB.classify(r=r, f=100.0, n_full=200.0, n_counted=200.0, gen=1e6) == pytest.approx(("unclear", 100.0, r - 100.0))
    assert PB.classify(r=r, f=100.0, n_full=200.0, n_counted=0.0, gen=1e6) == ("unclear", r, 0.0)


def test_too_close_to_tell_is_kept():
    assert PB.classify(r=105.0, f=100.0, n_full=10.0, n_counted=10.0, gen=1e6) == pytest.approx(("close", 100.0, 5.0))
    assert PB.classify(r=95.0, f=100.0, n_full=10.0, n_counted=10.0, gen=1e6) == ("close", 95.0, 0.0)


def test_none_reported_or_too_much_takes_the_balance():
    assert PB.classify(r=0.0, f=100.0, n_full=200.0, n_counted=150.0, gen=1e6) == ("filled", 100.0, 150.0)
    assert PB.classify(r=1000.0, f=100.0, n_full=200.0, n_counted=150.0, gen=1e6) == ("filled", 100.0, 150.0)


def test_idle_plant_is_kept():
    assert PB.classify(r=5.0, f=0.0, n_full=200.0, n_counted=150.0, gen=0.0) == ("idle", 5.0, 0.0)


def test_a_lake_not_built_for_cooling_charges_forced_only():
    """Natural evaporation is counted only where the reservoir was built to cool the plant (Andrew, Dec 29, 2026): on a city, Corps or hydro
    lake the counted natural evaporation is zero, so a forced-only reporter keeps its report and a fill is the plant's forced evaporation."""
    assert PB.classify(r=100.0, f=100.0, n_full=5000.0, n_counted=0.0, gen=1e6) == ("forced", 100.0, 0.0)
    assert PB.classify(r=0.0, f=100.0, n_full=5000.0, n_counted=0.0, gen=1e6) == ("filled", 100.0, 0.0)


def test_thresholds_split_the_log_distance():
    f, n = 100.0, 300.0
    at = lambda x: f * ((f + n) / f) ** x          # noqa: E731
    assert PB.classify(at(PB.X_FORCED - 0.01), f, n, n, 1e6)[0] == "forced"
    assert PB.classify(at(PB.X_TOTAL + 0.01), f, n, n, 1e6)[0] == "total"
    assert PB.classify(at(0.5), f, n, n, 1e6)[0] == "unclear"


def test_condenser_heat_closes_on_the_plant_energy_split():
    # fuel = gross + stack + condenser, per MWh net, at the fleet's heat rates
    from waterledger_models.thermal import physics as TP
    for tech, (t, fuel) in (("coal", ("steam", "coal")), ("nuclear", ("steam", "nuclear")), ("ngcc", ("cc", "gas"))):
        q, hr = PB.condenser_heat(tech, float("nan"))
        e = TP.energy({"technology": t, "heat_rate": hr, "part_load_half": 0.0, "stack_share": TP.STACK_SHARE["cc" if t == "cc" else fuel],
                       "aux_share": TP.AUX_SHARE[(t, fuel)]}, 1.0, 1.0, 1.0, 1.0)
        assert q == pytest.approx(e["cooling"], rel=1e-9)


def test_table_rows_are_on_the_basis():
    """The committed table: every forced or total plant's adjusted value is its report plus the counted natural evaporation, less the whole
    area's for a total reporter; every plant's counted natural evaporation is at most its whole area's."""
    t = pd.read_csv(os.path.join(PW, "pond_basis_2024.csv"))
    t = t[t.basis != "no area"]
    assert (t.natural_counted_mg <= t.natural_mg + 0.11).all()
    fr = t[t.basis == "forced"]
    assert ((fr.adjusted_cons_mg - (fr.reported_cons_mg + fr.natural_counted_mg)).abs() <= 0.2).all()
    to = t[t.basis == "total"]
    assert ((to.adjusted_cons_mg - ((to.reported_cons_mg - to.natural_mg).clip(lower=0) + to.natural_counted_mg)).abs() <= 0.2).all()
    kept = t[t.basis.isin(["unclear", "close", "idle"])]
    assert ((kept.adjusted_cons_mg - kept.reported_cons_mg).abs() <= 0.11).all()
    assert (kept.adjusted_natural_mg <= kept.natural_counted_mg + 0.11).all()
    fi = t[t.basis == "filled"]
    assert ((fi.adjusted_cons_mg - (fi.forced_mg + fi.natural_counted_mg)).abs() <= 0.2).all()


def test_table_forced_plus_natural_is_the_total():
    t = pd.read_csv(os.path.join(PW, "pond_basis_2024.csv"))
    assert ((t.adjusted_forced_mg + t.adjusted_natural_mg - t.adjusted_cons_mg).abs() <= 1e-6).all()
    assert (t.adjusted_natural_mg >= 0).all() and (t.adjusted_forced_mg >= 0).all()


def test_every_reservoir_has_a_purpose_and_a_source():
    t = pd.read_csv(os.path.join(PW, "pond_basis_2024.csv"))
    r = pd.read_csv(PB.PURPOSE).set_index("reservoir")
    assert set(t.reservoir) <= set(r.index)
    assert r.source.notna().all() and r.built_by.notna().all() and r.purpose.notna().all()
    assert r.built_for_cooling.isin([True, False]).all()


def test_natural_evaporation_only_where_the_reservoir_was_built_for_cooling():
    """The lakes a city, a water district, the Corps or a hydro authority built, or a natural lake, carry no natural evaporation (Dec 29, 2026)."""
    t = pd.read_csv(os.path.join(PW, "pond_basis_2024.csv")).set_index("plant")
    r = pd.read_csv(PB.PURPOSE).set_index("reservoir")
    other = t[~t.reservoir.map(r.built_for_cooling)]
    assert (other.adjusted_natural_mg == 0).all() and (other.natural_counted_mg == 0).all()
    assert {"Lake Hubbard", "Handley", "Graham", "Ray Olinger", "Lieberman", "Thomas C Ferguson"} <= set(other.index)
    for plant in ("Comanche Peak", "Martin Lake", "W A Parish", "South Texas Project", "North Anna"):
        assert t.loc[plant, "adjusted_natural_mg"] > 0, plant
    # Lewis Creek's 1,000 acres are its own Lewis Creek Reservoir (TWDB), whose makeup comes from Lake Conroe
    assert r.loc["TX:lake conroe", "built_for_cooling"] and r.loc["TX:lake conroe", "water_body"] == "Lewis Creek Reservoir"


def test_mountain_creek_lake_at_its_own_area():
    """EIA-860 gives Mountain Creek Lake no area; it was run as a 155-acre pond (the counted area). TWDB: 2,710 acres, 22,840 acre-feet."""
    t = pd.read_csv(os.path.join(PW, "pond_basis_2024.csv")).set_index("plant")
    assert t.loc["Mountain Creek", "area_acres"] == 2710.0 and t.loc["Mountain Creek", "volume_acre_ft"] == 22840
    assert t.loc["Mountain Creek", "counted_acres"] < 2710.0
