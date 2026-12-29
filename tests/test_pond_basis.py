"""The cooling-reservoir basis rule (docs/methods/power_water/pond_basis.py): a pond plant's report is read as forced-only or total against
its modeled forced and natural evaporation, and every plant ends on forced + the natural evaporation counted for it."""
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
    basis, adj = PB.classify(r=100.0, f=100.0, n_full=200.0, n_counted=150.0, gen=1e6)
    assert basis == "forced" and adj == pytest.approx(250.0)


def test_total_reporter_keeps_its_report_when_the_whole_area_counts():
    basis, adj = PB.classify(r=300.0, f=100.0, n_full=200.0, n_counted=200.0, gen=1e6)
    assert basis == "total" and adj == pytest.approx(300.0)


def test_total_reporter_on_a_large_reservoir_drops_the_uncounted_area():
    basis, adj = PB.classify(r=300.0, f=100.0, n_full=200.0, n_counted=50.0, gen=1e6)
    assert basis == "total" and adj == pytest.approx(150.0)


def test_between_the_bases_is_kept_as_reported():
    r = math.sqrt(100.0 * 300.0)            # halfway on the log scale
    assert PB.classify(r=r, f=100.0, n_full=200.0, n_counted=200.0, gen=1e6) == ("unclear", r)


def test_too_close_to_tell_is_kept():
    assert PB.classify(r=105.0, f=100.0, n_full=10.0, n_counted=10.0, gen=1e6) == ("close", 105.0)


def test_none_reported_or_too_much_takes_the_balance():
    assert PB.classify(r=0.0, f=100.0, n_full=200.0, n_counted=150.0, gen=1e6) == ("filled", 250.0)
    assert PB.classify(r=1000.0, f=100.0, n_full=200.0, n_counted=150.0, gen=1e6) == ("filled", 250.0)


def test_idle_plant_is_kept():
    assert PB.classify(r=5.0, f=0.0, n_full=200.0, n_counted=150.0, gen=0.0) == ("idle", 5.0)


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
    fi = t[t.basis == "filled"]
    assert ((fi.adjusted_cons_mg - (fi.forced_mg + fi.natural_counted_mg)).abs() <= 0.2).all()
