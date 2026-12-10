"""TurfIrrigationBmi (design 0028, S5, section 4.7): a root-zone bucket over the irrigated area with a turf Kc, a watering
season, days and rule, a restriction input, applied on land or consumed, in the three modes. Weather is synthetic and
set through the inputs, as Basin Ledger's B0 does."""
import datetime as dt
import math

import numpy as np
import pytest

from waterledger_models.users import frame, outdoor
from waterledger_models.users.supply_system import drive_day, standalone_totals
from waterledger_models.users.turf import ACRE_M2, DEPLETION, TURF_ET, TURF_PERC, TurfIrrigationBmi, settle, turf_day

DAY = 86400.0
START = dt.date(2021, 1, 1)
N = 365
COURSE = {"start_date": START.isoformat(), "irrigated_acres": 47, "latitude": 42.0, "end_time": N * DAY}


def weather(start=START, n=N, seed=5):
    """A humid-continental year with gridMET-like ETo given, rain one day in three [synthetic]."""
    rng = np.random.default_rng(seed)
    days = {}
    for i in range(n):
        d = start + dt.timedelta(days=i)
        doy = d.timetuple().tm_yday
        t = 10.0 - 14.0 * math.cos(2 * math.pi * (doy - 15) / 365.0)
        wet = rng.random() < 0.3
        days[d] = {"tmax": t + 6, "tmin": t - 6, "pcp": float(rng.gamma(1.2, 7.0)) if wet else 0.0,
                   "eto": max(0.3, 3.0 - 2.6 * math.cos(2 * math.pi * (doy - 15) / 365.0)) * (0.6 if wet else 1.0)}
    return outdoor.Weather(days)


W = weather()


def run(cfg, n=N, each=None, w=W):
    m = TurfIrrigationBmi()
    m.initialize(dict(cfg))
    out = {k: [] for k in m.get_output_var_names()}
    for i in range(n):
        drive_day(m, w.get(START + dt.timedelta(days=i)))
        if each:
            each(m, i)
        m.update()
        for k in out:
            out[k].append(float(m.get_value_ptr(k)[0]))
    return {k: np.array(v) for k, v in out.items()}


def test_turf_day_is_outdoors_bucket():
    b = outdoor.Bucket(taw_mm=39.0, p=0.4, kc=0.95, ratio=0.8, trigger=1.0)
    rng = np.random.default_rng(1)
    dr = 0.0
    for _ in range(200):
        rain, eto = float(rng.gamma(0.5, 6.0)), float(rng.uniform(0.5, 6.0))
        want_dr, irr, et, dp = b.step(dr, rain, eto)
        d1, et1, want = turf_day(dr, rain, eto, 39.0, 0.4, 0.95, True, 1.0, 0.8)
        d2, et2, dp2 = settle(d1, want, et1, 39.0)
        assert (d2, want, et2, dp2) == pytest.approx((want_dr, irr, et, dp), abs=1e-12)
        dr = d2


def test_free_year_season_days_and_land():
    out = run({**COURSE, "watering_days": [1, 0, 1, 0, 1, 0, 1]})
    w = out[frame.WITHDRAWAL]
    days = [START + dt.timedelta(days=i) for i in range(N)]
    assert all(w[i] == 0 for i, d in enumerate(days) if not ("04-15" <= d.isoformat()[5:] <= "10-15") or d.weekday() in (1, 3, 5))
    assert w.sum() > 0 and np.allclose(out[frame.RETURN_TO.format("land")], w) and out[frame.CONSUMPTION].max() == 0
    assert out[DEPLETION].max() <= 1000 * 0.13 * 0.3 / 1000 + 1e-12 and out[TURF_ET].min() >= 0 and out[TURF_PERC].max() > 0
    # a season's depth on the order of GCSAA's North Central median (0.77 acre-feet an irrigated acre) [synthetic weather]
    af_ac = w.sum() * DAY / 1233.48183754752 / 47
    assert 0.3 < af_ac < 2.0
    cons = run({**COURSE, "outdoor_to": "consumed"})
    assert np.allclose(cons[frame.CONSUMPTION], 0.9 * cons[frame.WITHDRAWAL])
    assert np.allclose(cons[frame.RETURN_TO.format("ground")], 0.1 * cons[frame.WITHDRAWAL])
    assert np.allclose(cons[frame.WITHDRAWAL], run(COURSE)[frame.WITHDRAWAL])


def test_area_kc_eto_and_settings():
    a = run({**COURSE, "end_time": 200 * DAY}, n=200)
    b = run({**{k: v for k, v in COURSE.items() if k != "irrigated_acres"}, "irrigated_m2": 47 * ACRE_M2}, n=200)
    assert np.allclose(a[frame.WITHDRAWAL], b[frame.WITHDRAWAL], rtol=1e-12)
    warm = run({**COURSE, "turf": "warm"})
    assert warm[frame.WITHDRAWAL].sum() < run(COURSE)[frame.WITHDRAWAL].sum()        # Kc 0.85 and p 0.5
    for bad in ({"irrigated_m2": 1.0}, {"taw_mm": 30.0, "awc": 0.1}, {"turf": "fescue"}, {"ratio": 0.0}):
        with pytest.raises(ValueError):
            TurfIrrigationBmi().initialize({**COURSE, **bad})
    with pytest.raises(ValueError):
        TurfIrrigationBmi().initialize({"start_date": "2021-01-01"})


def test_restriction_leaves_the_turf_drier_and_the_limit_is_unmet():
    free = run(COURSE)
    i = int(np.argmax(free[frame.WITHDRAWAL][150:250])) + 150

    def restrict(m, k):
        m.set_value(frame.RESTRICTION, np.array([0.5 if k == i else 0.0]))
    r = run(COURSE, each=restrict)
    assert r[frame.WITHDRAWAL][i] == pytest.approx(0.5 * free[frame.WITHDRAWAL][i]) and r[frame.UNMET][i] == 0.0
    assert r[DEPLETION][i] > free[DEPLETION][i]                                       # drier, so it asks again sooner
    nxt = i + 1 + int(np.argmax(r[frame.WITHDRAWAL][i + 1:] > 0))
    assert nxt <= i + 1 + int(np.argmax(free[frame.WITHDRAWAL][i + 1:] > 0))

    def limit(m, k):
        m.set_value(frame.LIMIT, np.array([0.25 * free[frame.WITHDRAWAL][i] if k == i else np.inf]))
    lim = run(COURSE, each=limit)
    assert lim[frame.WITHDRAWAL][i] == pytest.approx(0.25 * free[frame.WITHDRAWAL][i])
    assert lim[frame.UNMET][i] == pytest.approx(0.75 * free[frame.WITHDRAWAL][i])


def test_constrained_holds_an_annual_record_on_the_free_bucket():
    totals = standalone_totals(COURSE, W, granularity="year", cls=TurfIrrigationBmi)
    rec = {"2021": 0.8 * totals["2021"]}                                              # EGLE's yearly volume, say
    out = run({**COURSE, "mode": "constrained", "record": rec, "model_totals": totals})
    free = run(COURSE)
    assert out[frame.WITHDRAWAL].sum() * DAY == pytest.approx(rec["2021"], rel=1e-12)
    assert np.allclose(out[frame.WITHDRAWAL], 0.8 * free[frame.WITHDRAWAL], rtol=1e-12)
    assert np.array_equal(out[DEPLETION], free[DEPLETION])                            # the bucket runs on the model's water
    assert np.all(out[frame.RECORD_FACTOR] == pytest.approx(0.8)) and out[frame.FREE_FLAG].max() == 0
    with pytest.raises(ValueError):
        TurfIrrigationBmi().initialize({**COURSE, "mode": "constrained", "record": rec})


def test_replay_daily_gives_the_record_back():
    days = {(START + dt.timedelta(days=i)).isoformat(): 400.0 + i for i in range(120, 280) if i % 6}
    out = run({**COURSE, "mode": "replay", "record": days, "missing": "zero"})
    for i in range(N):
        k = (START + dt.timedelta(days=i)).isoformat()
        assert out[frame.WITHDRAWAL][i] == (days[k] / DAY if k in days else 0.0)
