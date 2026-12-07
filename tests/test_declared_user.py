"""The declared user (design 0028, section 4.1): its record replayed exactly, its modes, limits, storage, inflow and mass."""
import csv
import datetime as dt
import math

import numpy as np
import pytest

from waterledger_models.users import frame
from waterledger_models.users.declared import DeclaredUserBmi

DAY = 86400.0


def run(m, days, inputs=None):
    """Step a component day by day; inputs: {name: function of the day} set before each step. Returns {name: array}."""
    out = {n: [] for n in m.get_output_var_names()}
    for d in range(days):
        for n, f in (inputs or {}).items():
            m.set_value(n, np.array([f(d)], dtype=float))
        m.update()
        for n in out:
            out[n].append(float(m.get_value_ptr(n)[0]))
        g = lambda n: float(m.get_value_ptr(n)[0]) if n in m.get_output_var_names() or n in m.get_input_var_names() else 0.0
        assert abs(frame.water_residual(g)) <= 1e-12 * max(1.0, g(frame.WITHDRAWAL) + g(frame.INFLOW)), d
    return {n: np.array(v) for n, v in out.items()}


def reported_user_day(row, limit):
    """Basin Ledger's ReportedUser.update for one day (basinledger/generic.py, 0.32.0), its arithmetic as written."""
    w, c, r = row
    cap = limit * DAY
    if w > cap:
        c, r, w = c * cap / w, r * cap / w, cap
    return w / DAY, c / DAY, r / DAY


def write_series(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        x = csv.writer(f)
        x.writerow(["date", "withdrawal_m3", "consumption_m3", "return_m3", "source"])
        for d, (w, c) in rows.items():
            x.writerow([d, repr(float(w)), repr(float(c)), repr(float(w) - float(c)), "reported"])


def test_replay_is_reported_users_series_to_the_bit(tmp_path):
    rng = np.random.default_rng(7)
    start = dt.date(1997, 10, 1)
    rows = {}
    for i in range(400):
        if i % 37 == 5:
            continue                                         # a day not in the series: nothing withdrawn
        w = float(rng.gamma(2.0, 400.0))
        rows[(start + dt.timedelta(days=i)).isoformat()] = (w, w * float(rng.uniform(0, 0.4)))
    write_series(tmp_path / "s.csv", rows)
    (tmp_path / "u.toml").write_text(f'record = "s.csv"\nstart_date = "{start}"\n')     # a TOML config, paths beside it
    m = DeclaredUserBmi()
    m.initialize(str(tmp_path / "u.toml"))
    assert m.get_mode() == "replay" and m.get_end_time() == 400 * DAY
    assert set(m.get_output_var_names()) == {frame.WITHDRAWAL, frame.GAIN, frame.CONSUMPTION, frame.RETURN, frame.UNMET, frame.FREE_FLAG}
    assert m.get_var_provenance(frame.WITHDRAWAL) == "reported" and m.get_var_provenance(frame.RETURN) == "reported"
    limit = lambda d: 300.0 / DAY if 100 <= d < 160 else math.inf         # a curtailment: every part scaled
    out = run(m, 400, {frame.LIMIT: limit})
    with open(tmp_path / "s.csv", newline="", encoding="utf-8") as f:
        series = {r["date"]: (float(r["withdrawal_m3"]), float(r["consumption_m3"]), float(r["return_m3"])) for r in csv.DictReader(f)}
    for d in range(400):
        want = reported_user_day(series.get((start + dt.timedelta(days=d)).isoformat(), (0.0, 0.0, 0.0)), limit(d))
        got = (out[frame.WITHDRAWAL][d], out[frame.CONSUMPTION][d], out[frame.RETURN][d])
        assert got == want, d                                # bit for bit
    assert out[frame.UNMET][100:160].sum() > 0 and out[frame.UNMET][:100].sum() == 0


def test_monthly_record_spread_over_the_declared_shape_and_constrained():
    rec = {"2021-01": 3100.0, "2021-02": 2800.0, "2021-03": 0.0}
    base = {"start_date": "2021-01-01", "record": rec, "rate_m3_day": 50.0, "calendar": {"weekday": [1, 1, 1, 1, 1, 0, 0]},
            "consumption_fraction": 0.2, "returns": {"stream": 0.8}, "end_time": 90 * DAY}
    for mode in ("replay", "constrained"):
        m = DeclaredUserBmi()
        m.initialize({**base, "mode": mode})
        out = run(m, 90)
        w = out[frame.WITHDRAWAL] * DAY
        assert w[:31].sum() == pytest.approx(3100.0, rel=1e-12) and w[31:59].sum() == pytest.approx(2800.0, rel=1e-12)
        assert w[59:].sum() == 0.0
        assert (w[[1, 2]] == 0).all()                         # Jan 2-3, 2021: a weekend, no use on the declared shape
        assert out[frame.RETURN_TO.format("stream")].sum() * DAY == pytest.approx(0.8 * 5900)
    assert out[frame.RECORD_FACTOR][0] == pytest.approx(3100.0 / (50 * 7 / 5 * 21))       # 21 weekdays in January 2021
    assert m.get_var_provenance(frame.WITHDRAWAL) == "reported" and m.get_var_provenance(frame.CONSUMPTION) == "declared"


def test_constrained_runs_free_where_the_record_has_nothing():
    m = DeclaredUserBmi()
    m.initialize({"start_date": "2021-01-01", "mode": "constrained", "record": {"2021-01": 3100.0, "2021-03": float("nan")},
                  "rate_m3_day": 10.0, "consumption_fraction": 1.0, "end_time": 90 * DAY})
    out = run(m, 90)
    assert (out[frame.FREE_FLAG][:31] == 0).all() and (out[frame.FREE_FLAG][31:] == 1).all()
    assert out[frame.WITHDRAWAL][40] * DAY == pytest.approx(10.0)          # February, not in the record: the declared rate
    assert out[frame.RETURN].sum() == 0.0                                  # all consumed


def test_free_permit_volume_over_a_year():
    m = DeclaredUserBmi()
    m.initialize({"start_date": "2020-01-01", "permit_mg_year": 10.0, "monthly_shape": [3, 3, 3, 0, 0, 0, 0, 0, 0, 0, 3, 3],
                  "consumption_fraction": 0.1, "returns": {"land": 0.9}, "end_time": 366 * DAY})     # snowmaking, cold months
    out = run(m, 366)
    assert out[frame.WITHDRAWAL].sum() * DAY == pytest.approx(10e6 * frame.GAL_M3, rel=1e-12)
    assert out[frame.WITHDRAWAL][100] == 0.0 and m.get_var_provenance(frame.WITHDRAWAL) == "permit"


def test_bottler_consumption_is_product():
    m = DeclaredUserBmi()
    m.initialize({"start_date": "2020-01-01", "rate_gpm": 400, "consumption_fraction": 0.99, "product_fraction": 0.97,
                  "returns": {"sewer": 0.01}, "power": {"kwh_per_m3": 1.0}, "provenance": {"power": "range"}})
    out = run(m, 3)
    q = 400 * frame.GAL_M3 / 60
    assert out[frame.WITHDRAWAL][0] == pytest.approx(q) and out[frame.PRODUCT][0] == pytest.approx(0.97 * q)
    assert out[frame.POWER][0] == pytest.approx(3.6 * q) and m.get_var_provenance(frame.POWER) == "range"


def test_storage_meets_a_cut_and_refills_within_the_limit():
    cfg = {"start_date": "2020-01-01", "rate_m3_day": 1000.0, "consumption_fraction": 0.1, "returns": {"ground": 0.9},
           "shortage": "draw_storage", "storage": {"capacity_m3": 1500.0, "refill_m3_day": 400.0},
           "constituents": {"chloride": {}, "nitrate": {"return_mg_l": {"ground": 10.0}}}}
    m = DeclaredUserBmi()
    m.initialize(cfg)
    limit = lambda d: 600.0 / DAY if 5 <= d < 10 else 1200.0 / DAY
    out = run(m, 20, {frame.LIMIT: limit, frame.INTAKE.format("chloride"): lambda d: 0.02, frame.INTAKE.format("nitrate"): lambda d: 0.001})
    w = out[frame.WITHDRAWAL] * DAY
    assert (w[5:10] == 600.0).all()
    v = out[frame.STORAGE]
    assert v[5] == 1100.0 and v[6] == 700.0 and v[8] == 0.0                # 400 a day drawn until it's empty
    assert out[frame.UNMET][8] * DAY == pytest.approx(100.0) and out[frame.UNMET][9] * DAY == pytest.approx(400.0)   # then it runs short
    assert w[10] == pytest.approx(1200.0) and v[10] == pytest.approx(200.0)   # refilled within the limit: 200 of room under 1200
    for sp in ("chloride", "nitrate"):
        stored = np.concatenate([[0.0], out[frame.STORED_MASS.format(sp)]])
        g = lambda n, d: out[n][d] if n in out else 0.0
        for d in range(20):
            c_in = 0.02 if sp == "chloride" else 0.001
            res = c_in * out[frame.WITHDRAWAL][d] + g(frame.ADDED_MASS.format(sp), d) - out[frame.RETURN_MASS.format(sp)][d] \
                - out[frame.UNRETURNED_MASS.format(sp)][d] - (stored[d + 1] - stored[d]) / DAY
            assert abs(res) < 1e-15, (sp, d, res)
    assert out[frame.RETURN_MASS.format("nitrate")][0] == pytest.approx(0.9 * 1000 * 0.01 / DAY)
    s = m.get_state()
    m2 = DeclaredUserBmi()
    m2.initialize(cfg)
    m2.set_state(s)
    a, b = run(m, 5, {frame.LIMIT: lambda d: 500 / DAY}), run(m2, 5, {frame.LIMIT: lambda d: 500 / DAY})
    assert all((a[n] == b[n]).all() for n in a)


def test_delivered_water_comes_off_storage():
    m = DeclaredUserBmi()
    m.initialize({"start_date": "2020-01-01", "rate_m3_day": 1000.0, "consumption_fraction": 1.0,
                  "shortage": "draw_storage", "storage": {"capacity_m3": 1500.0}})
    m.update()
    m.set_value(frame.DELIVERED, np.array([700.0 / DAY]))
    m.update()
    assert m.get_value_ptr(frame.UNDELIVERED)[0] == pytest.approx(300.0)
    assert m.get_value_ptr(frame.WITHDRAWAL)[0] * DAY == pytest.approx(1300.0)     # refills what it lost
    m.update()                                                                     # delivered not set again: nothing taken
    assert m.get_value_ptr(frame.UNDELIVERED)[0] == 0.0


def test_inflow_and_restriction():
    m = DeclaredUserBmi()
    m.initialize({"start_date": "2020-06-01", "rate_m3_day": 100.0, "receives_inflow": True, "inflow_m3_day": 50.0,
                  "consumption_fraction": 0.5, "returns": {"land": 0.5}, "outdoor_share": 0.4,
                  "constituents": {"phosphorus": {}}})
    out = run(m, 3, {frame.RESTRICTION: lambda d: [0.0, 1.0, 0.5][d], frame.INFLOW_CONC.format("phosphorus"): lambda d: 0.004})
    assert out[frame.INFLOW][0] * DAY == pytest.approx(50.0)
    assert (out[frame.WITHDRAWAL] * DAY).tolist() == pytest.approx([100.0, 60.0, 80.0])
    assert out[frame.RETURN_MASS.format("phosphorus")][0] * DAY == pytest.approx(0.5 * 50 * 0.004 * 50 / 150 * 3)   # carried by volume


def test_refusals():
    with pytest.raises(ValueError, match="start_date"):
        DeclaredUserBmi().initialize({"rate_m3_day": 1})
    with pytest.raises(ValueError, match="needs a record"):
        DeclaredUserBmi().initialize({"start_date": "2020-01-01", "mode": "replay", "rate_m3_day": 1, "consumption_fraction": 1})
    with pytest.raises(ValueError, match="declared demand"):
        DeclaredUserBmi().initialize({"start_date": "2020-01-01", "mode": "constrained", "record": {"2020": 1.0}, "consumption_fraction": 1})
    with pytest.raises(ValueError, match="where the water goes"):
        DeclaredUserBmi().initialize({"start_date": "2020-01-01", "rate_m3_day": 1})
    with pytest.raises(ValueError, match="draw_storage"):
        DeclaredUserBmi().initialize({"start_date": "2020-01-01", "rate_m3_day": 1, "consumption_fraction": 1, "storage": {"capacity_m3": 1}})
    with pytest.raises(ValueError, match="unknown"):
        DeclaredUserBmi().initialize({"start_date": "2020-01-01", "rate_m3_day": 1, "consumption_fraction": 1, "series": "x.csv"})
