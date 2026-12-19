"""HerdBmi (design 0028, S5, section 4.6): head by kind x drinking water by temperature, service water, about 83%
consumed and the rest to land, head as constants or a dated series, the three modes. Herds and weather are synthetic and
the weather is set through the inputs, as Basin Ledger's B0 does."""
import datetime as dt
import math

import numpy as np
import pytest

from waterledger_models.users import frame, outdoor
from waterledger_models.users.herds import (KINDS, LOVELACE, MILK_WATER, MILKING_SHARE, HerdBmi, census_herd, drinking_l,
                                            head_series, lovelace_gpd, service_l)
from waterledger_models.users.supply_system import CLASS_FLOW, CLASS_UNMET, drive_day, standalone_totals

DAY = 86400.0
START = dt.date(2021, 1, 1)
N = 365
DAIRY = {"start_date": START.isoformat(), "herd": {"dairy_milking": 400, "dairy_dry": 80, "dairy_heifer": 300},
         "kinds": {"dairy_milking": {"sprinkler_share": 1.0}}, "end_time": N * DAY}


def weather(start=START, n=N):
    """A humid-continental year: a seasonal cycle with a 12 degC daily range [synthetic]."""
    days = {}
    for i in range(n):
        d = start + dt.timedelta(days=i)
        t = 10.0 - 15.0 * math.cos(2 * math.pi * (d.timetuple().tm_yday - 15) / 365.0)
        days[d] = {"tmax": t + 6, "tmin": t - 6}
    return outdoor.Weather(days)


W = weather()


def run(cfg, n=N, each=None, w=W):
    m = HerdBmi()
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


def test_drinking_by_temperature():
    milk, dry, beef, hog, hen = (KINDS[k] for k in ("dairy_milking", "dairy_dry", "beef_cow", "hogs", "layers"))
    # milking cows: NASEM's 0.54 L a degC of the day's mean from the 8 degC reference, held below 0 degC
    assert drinking_l(milk, 8.0, 2.0, 14.0) == pytest.approx(115.0)
    assert drinking_l(milk, 28.0, 20.0, 34.0) - drinking_l(milk, 18.0, 10.0, 24.0) == pytest.approx(5.4)
    assert drinking_l(milk, -15.0, -20.0, -10.0) == drinking_l(milk, 0.0, -5.0, 5.0) == pytest.approx(115.0 - 0.54 * 8)
    # Murphy et al. (1983): 1.20 L a degC of the day's minimum, from 3 degC
    murphy = KINDS["dairy_milking"].__class__(**{**milk.__dict__, "slope_l_per_c": 1.20, "temperature": "min"})
    assert drinking_l(murphy, 30.0, 13.0, 36.0) == pytest.approx(115.0 + 1.2 * 10.0)
    # dry cows: NASEM's quadratic, as a change from the reference
    assert drinking_l(dry, 8.0, 2.0, 14.0) == pytest.approx(41.0)
    assert drinking_l(dry, 25.0, 19.0, 31.0) == pytest.approx(41.0 + 0.44 * 17 + 0.061 * ((25 - 16.4) ** 2 - (8 - 16.4) ** 2))
    # other cattle: 2.7% of the typical a degC (Linn's dry cow)
    assert drinking_l(beef, 18.0, 12.0, 24.0) == pytest.approx(55.0 * (1 + 10 * 1.11 / 41.0))
    # poultry: 1.5 above 30 degC; hogs flat; no temperature given: the reference
    assert drinking_l(hen, 25.0, 19.0, 31.0) == pytest.approx(0.375) and drinking_l(hen, 25.0, 19.0, 29.0) == pytest.approx(0.25)
    assert drinking_l(hog, -5.0, -9.0, 0.0) == drinking_l(hog, 30.0, 22.0, 38.0) == 6.5
    assert drinking_l(milk, math.nan, math.nan, math.nan) == pytest.approx(115.0)


def test_service_water_parlor_sprinklers_wastage():
    milk = KINDS["dairy_milking"]
    assert service_l(milk, 115.0, 30.0) == pytest.approx(6.3 * 3.785411784)              # no sprinklers by default
    on = milk.__class__(**{**milk.__dict__, "sprinkler_share": 0.5})
    assert service_l(on, 115.0, 30.0) - service_l(on, 115.0, 25.0) == pytest.approx(0.5 * 17.5 * 3.785411784)
    assert service_l(KINDS["hogs"], 6.5, 20.0) == pytest.approx(0.25 * 6.5)


def test_head_by_year_and_by_date():
    census = head_series({2012: 1000, 2017: 1500}, "hogs")
    assert census(dt.date(2010, 6, 1)) == 1000 and census(dt.date(2020, 6, 1)) == 1500
    assert 1000 < census(dt.date(2015, 1, 1)) < 1500
    permit = head_series({"2019-06-01": 2400, "2021-03-15": 4800}, "dairy_milking")
    assert permit(dt.date(2019, 5, 31)) == 0 and permit(dt.date(2019, 6, 1)) == 2400 and permit(dt.date(2021, 3, 15)) == 4800
    out = run({**DAIRY, "herd": {"dairy_milking": {"2021-07-01": 400}}})
    assert out[frame.WITHDRAWAL][:181].max() == 0 and out[frame.WITHDRAWAL][181:].min() > 0


def test_free_year_consumption_return_product_and_summer():
    out = run(DAIRY)
    w = out[frame.WITHDRAWAL]
    assert np.allclose(out[frame.CONSUMPTION], 0.83 * w) and np.allclose(out[frame.RETURN_TO.format("land")], 0.17 * w)
    assert np.allclose(out[frame.RETURN], out[frame.RETURN_TO.format("land")])
    assert np.allclose(out[CLASS_FLOW.format("drinking")] + out[CLASS_FLOW.format("service")], w)
    # milk's water: 33 kg a milking cow at 88.1%
    assert out[frame.PRODUCT][10] * DAY == pytest.approx(400 * 33.0 * MILK_WATER / 1000.0)
    jul, jan = w[181:212].mean(), w[0:31].mean()
    assert jul > jan * 1.1                                                                # heat and sprinklers
    # a cow's whole-farm water inside Lovelace's range for dairy (18-65 gallons a head a day)
    cows = (400 + 80) * 3.785411784e-3
    per = (w * DAY).mean() / cows - 300 * KINDS["dairy_heifer"].drinking_l * 1.05 / 1000 / cows
    assert LOVELACE["dairy"][0] < per < LOVELACE["dairy"][4]


def test_return_shares_and_constituents():
    out = run({**DAIRY, "return_to": {"land": 0.7, "stream": 0.3}, "constituents": {"chloride": {}}, "consumption_fraction": 0.9},
              each=lambda m, i: m.set_value(frame.INTAKE.format("chloride"), np.array([0.03])))
    w = out[frame.WITHDRAWAL]
    assert np.allclose(out[frame.RETURN_TO.format("stream")], 0.03 * w) and np.allclose(out[frame.RETURN_TO.format("land")], 0.07 * w)
    assert np.allclose(out[frame.RETURN_MASS.format("chloride")] + out[frame.UNRETURNED_MASS.format("chloride")], 0.03 * w)
    assert np.allclose(out[frame.RETURN_MASS_TO.format("stream", "chloride")], 0.03 * 0.03 * w)
    with pytest.raises(ValueError):
        HerdBmi().initialize({**DAIRY, "return_to": {"land": 0.5}})
    with pytest.raises(ValueError):
        HerdBmi().initialize({**DAIRY, "herd": {"bison": 30}})
    m = HerdBmi()
    m.initialize({**DAIRY, "herd": {"bison": 30}, "kinds": {"bison": {"drinking_l": 40.0}}})     # a kind of the study's own
    drive_day(m, outdoor.Day(tmax=30.0, tmin=15.0))
    m.update()
    assert m.get_value_ptr(frame.WITHDRAWAL)[0] * DAY == pytest.approx(30 * 40.0 / 1000.0)


def test_limit_cuts_service_then_drinking():
    free = run(DAIRY, n=200)
    i = 195
    service, drinking = free[CLASS_FLOW.format("service")][i], free[CLASS_FLOW.format("drinking")][i]

    def lim(frac):
        def each(m, k):
            m.set_value(frame.LIMIT, np.array([frac * (service + drinking) if k == i else np.inf]))
        return run(DAIRY, n=200, each=each)
    a = lim(1.0 - 0.5 * service / (service + drinking))          # half the service water
    assert a[CLASS_FLOW.format("drinking")][i] == pytest.approx(drinking) and a[CLASS_UNMET.format("service")][i] == pytest.approx(0.5 * service)
    b = lim(0.5 * drinking / (service + drinking))                # no service water, half the drinking
    assert b[CLASS_FLOW.format("service")][i] == pytest.approx(0.0, abs=1e-15)
    assert b[CLASS_UNMET.format("drinking")][i] == pytest.approx(0.5 * drinking)
    assert b[frame.UNMET][i] == pytest.approx(service + 0.5 * drinking)


def test_constrained_holds_the_record_months_and_replay_gives_it_back():
    totals = standalone_totals(DAIRY, W, granularity="month", cls=HerdBmi)
    rec = {k: 1.2 * x for k, x in totals.items()}
    rec["2021-05"] = float("nan")
    out = run({**DAIRY, "mode": "constrained", "record": rec, "model_totals": totals})
    got = {}
    for i, x in enumerate(out[frame.WITHDRAWAL]):
        k = (START + dt.timedelta(days=i)).isoformat()[:7]
        got[k] = got.get(k, 0.0) + x * DAY
    for k, x in rec.items():
        if k == "2021-05":
            assert got[k] == pytest.approx(totals[k], rel=1e-12)                          # a gap runs free, flagged
        else:
            assert got[k] == pytest.approx(x, rel=1e-12)
    assert out[frame.FREE_FLAG][120:151].min() == 1.0 and out[frame.RECORD_FACTOR][0] == pytest.approx(1.2)
    days = {(START + dt.timedelta(days=i)).isoformat(): 30.0 + i % 9 for i in range(N) if i % 11}
    rp = run({**DAIRY, "mode": "replay", "record": days})
    for i in range(N):
        k = (START + dt.timedelta(days=i)).isoformat()
        if k in days:
            assert rp[frame.WITHDRAWAL][i] == days[k] / DAY                               # to the bit
    with pytest.raises(ValueError):
        HerdBmi().initialize({**DAIRY, "mode": "constrained", "record": rec})              # needs model_totals


def test_census_herd_and_lovelace():
    counts = {"milk_cows": 734, "beef_cows": 1845, "cattle_on_feed": 523, "other_cattle": 2127, "hogs": 142046,
              "layers": 6219, "pullets": 3935, "broilers": 19502, "turkeys": 419, "horses": 732, "mules": 38,
              "sheep": 1522, "goats": 414}
    h = census_herd(counts)
    assert h["dairy_milking"] == pytest.approx(734 * MILKING_SHARE) and h["dairy_dry"] + h["dairy_milking"] == pytest.approx(734)
    assert h["layers"] == 6219 + 3935 and h["horses"] == 732 + 38
    assert census_herd({"hogs": float("nan"), "sheep": 10}) == {"sheep": 10.0}
    gpd = lovelace_gpd(counts)
    assert gpd == pytest.approx(734 * 35 + (1845 + 523 + 2127) * 12 + 142046 * 3.5 + (6219 + 3935) * 0.06 + 19502 * 0.06
                                + 419 * 0.10 + (732 + 38) * 12 + 1522 * 2.0 + 414 * 2.0)
    with pytest.raises(ValueError):
        census_herd({"llamas": 9})


def test_temperatures_from_the_inputs():
    m = HerdBmi()
    m.initialize(DAIRY)
    assert set(m.get_input_var_names()) == {outdoor.TMAX, outdoor.TMIN, outdoor.TEMP, frame.LIMIT}
    drive_day(m, outdoor.Day(tmax=30.0, tmin=10.0, tmean=12.0))
    assert m.temperatures() == (20.0, 10.0, 30.0)                                         # the mean from max and min
    drive_day(m, outdoor.Day(tmean=12.0))
    assert m.temperatures() == (12.0, 12.0, 12.0)
