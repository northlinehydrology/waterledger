"""SupplySystemBmi (design 0028, S3): a town's demand by class from people and weather, its modes, a campus inside its
record, restriction and limit. Weather is synthetic and set through the
inputs, as Basin Ledger's B0 does (the one-forcing rule)."""
import datetime as dt
import math

import numpy as np
import pytest

from waterledger_models.users import frame, outdoor
from waterledger_models.users.supply_system import (CLASS_FLOW, CUSTOMER_FROM_INDOOR, CUSTOMER_R, CUSTOMER_UNCOVERED,
                                                    CUSTOMER_W, LOSS, SupplySystemBmi, drive_day, standalone_totals)

DAY = 86400.0
START = dt.date(2019, 1, 1)
N = 730


def synthetic_weather(start=START, n=N, seed=3):
    """Two years of a humid-continental day: a seasonal cycle, rain one day in four [synthetic]."""
    rng = np.random.default_rng(seed)
    days = {}
    for i in range(n):
        d = start + dt.timedelta(days=i)
        t = 10.0 - 14.0 * math.cos(2 * math.pi * (d.timetuple().tm_yday - 15) / 365.0)
        wet = rng.random() < 0.25
        days[d] = {"tmax": t + 6, "tmin": t - 6, "rh": 80.0 if wet else 60.0, "pcp": float(rng.gamma(1.2, 8.0)) if wet else 0.0,
                   "srad": 4.0 + 22.0 * max(math.sin(math.pi * (d.timetuple().tm_yday - 1) / 365.0), 0.0) * (0.5 if wet else 1.0),
                   "wind": 3.0}
    return outdoor.Weather(days)


W = synthetic_weather()
TOWN = {"start_date": START.isoformat(), "people": 6000, "sewered_share": 0.85, "latitude": 42.0, "end_time": N * DAY,
        "commercial": {"m3_day": 400.0}}


def run(cfg, weather=W, n=N, each=None):
    m = SupplySystemBmi()
    m.initialize(dict(cfg))
    out = {k: [] for k in m.get_output_var_names()}
    for i in range(n):
        d = START + dt.timedelta(days=i)
        drive_day(m, weather.get(d))
        if each:
            each(m, i)
        m.update()
        for k in out:
            out[k].append(float(m.get_value_ptr(k)[0]))
    return {k: np.array(v) for k, v in out.items()}


def monthly(x, start=START):
    tot = {}
    for i, v in enumerate(x):
        k = (start + dt.timedelta(days=i)).isoformat()[:7]
        tot[k] = tot.get(k, 0.0) + v * DAY
    return tot


# --- the town ---------------------------------------------------------------------------------------------------------
def test_free_indoor_flat_outdoor_in_season_and_closes():
    o = run(TOWN)
    k = (1 - 0.16) * (1 - 0.01)
    indoor = 6000 * 58.6 * 3.785411784e-3
    winter = [i for i in range(N) if (START + dt.timedelta(days=i)).month in (1, 2)]
    assert np.allclose(o[CLASS_FLOW.format("outdoor")][winter], 0.0)
    assert np.allclose(o[frame.WITHDRAWAL][winter] * DAY, (indoor + 400.0) / k)
    summer = [i for i in range(N) if (START + dt.timedelta(days=i)).month in (7, 8)]
    assert o[CLASS_FLOW.format("outdoor")][summer].mean() > 0
    res = o[frame.WITHDRAWAL] - o[frame.CONSUMPTION] - o[frame.RETURN]
    assert np.abs(res).max() < 1e-15
    assert np.allclose(o[frame.RETURN], o[frame.RETURN_TO.format("sewer")] + o[frame.RETURN_TO.format("ground")]
                       + o[frame.RETURN_TO.format("land")], rtol=1e-12)


def test_constrained_holds_the_record_months():
    totals = standalone_totals(TOWN, W)
    rec = {k: v * 1.3 for k, v in totals.items()}
    rec["2019-06"] = float("nan")
    o = run({**TOWN, "mode": "constrained", "record": rec, "model_totals": totals})
    got = monthly(o[frame.WITHDRAWAL])
    for k, v in rec.items():
        if math.isnan(v):
            assert got[k] == pytest.approx(totals[k], rel=1e-12)          # a gap runs free, flagged
        else:
            assert got[k] == pytest.approx(v, rel=1e-12)
    june = [i for i in range(N) if (START + dt.timedelta(days=i)).isoformat()[:7] == "2019-06"]
    assert o[frame.FREE_FLAG][june].min() == 1.0 and o[frame.FREE_FLAG].sum() == len(june)
    assert np.nanmax(np.abs(o[frame.RECORD_FACTOR][o[frame.FREE_FLAG] == 0] - 1.3)) < 1e-12


def test_constrained_needs_model_totals_and_no_weather_setting():
    with pytest.raises(ValueError, match="model_totals"):
        SupplySystemBmi().initialize({**TOWN, "mode": "constrained", "record": {"2019-01": 1.0}})
    with pytest.raises(ValueError, match="unknown"):
        SupplySystemBmi().initialize({**TOWN, "weather": "station.csv"})         # weather only through the inputs


def test_campus_inside_the_record_is_not_counted_twice():
    totals = standalone_totals(TOWN, W)
    rec = {k: v * 1.1 for k, v in totals.items()}
    rng = np.random.default_rng(5)
    cw = 250.0 + 150.0 * rng.random(N)
    cr = 0.3 * cw

    def campus(m, i):
        m.set_value(CUSTOMER_W, np.array([cw[i] / DAY]))
        m.set_value(CUSTOMER_R, np.array([cr[i] / DAY]))
    o = run({**TOWN, "mode": "constrained", "record": rec, "model_totals": totals, "customers_in_record": True}, each=campus)
    # the campus's water at the plant is its delivered water grossed by the town's loss share (LOSS over the withdrawal),
    # as Basin Ledger's chain asks it: town production plus the campus's production is the record, every day
    share = o[LOSS] / o[frame.WITHDRAWAL]
    assert np.allclose(share, 1 - (1 - 0.16) * (1 - 0.01), rtol=1e-12)
    camp_prod = cw / DAY / (1 - share)
    plain = run({**TOWN, "mode": "constrained", "record": rec, "model_totals": totals})[frame.WITHDRAWAL]
    assert np.allclose(o[frame.WITHDRAWAL] + camp_prod, plain, rtol=1e-12, atol=0)
    own = monthly(o[frame.WITHDRAWAL])
    camp = monthly(camp_prod)
    for k in rec:
        assert own[k] + camp[k] == pytest.approx(rec[k], rel=1e-12)
    # the town's production is less than the record less the campus's delivered water: their losses are taken off too
    assert monthly(o[frame.WITHDRAWAL] + cw / DAY)["2019-08"] < rec["2019-08"] * (1 - 1e-3)
    # in winter outdoor is empty, so the campus's consumption comes off indoor, and is reported
    assert o[CUSTOMER_FROM_INDOOR][:59].min() > 0
    assert o[CUSTOMER_UNCOVERED].max() == 0.0
    # in free mode the campus is on top: the town's own water doesn't change
    f = run({**TOWN, "customers_in_record": True}, each=campus)
    assert np.array_equal(f[frame.WITHDRAWAL], run(TOWN)[frame.WITHDRAWAL])


def test_replay_daily_gives_the_record_back_to_the_bit():
    rng = np.random.default_rng(9)
    rec = {(START + dt.timedelta(days=i)).isoformat(): float(x) for i, x in enumerate(rng.gamma(4.0, 600.0, 200)) if i % 11}
    o = run({**TOWN, "mode": "replay", "record": rec, "missing": "zero"}, n=200)
    for i in range(200):
        key = (START + dt.timedelta(days=i)).isoformat()
        assert o[frame.WITHDRAWAL][i] == (rec[key] / DAY if key in rec else 0.0)


def test_restriction_cuts_outdoor_and_limit_cuts_outdoor_first():
    july = [i for i in range(N) if (START + dt.timedelta(days=i)).month == 7]
    base = run(TOWN)
    r = run(TOWN, each=lambda m, i: m.set_value(frame.RESTRICTION, np.array([0.5])))
    out = CLASS_FLOW.format("outdoor")
    assert np.allclose(r[out][july], 0.5 * base[out][july], rtol=1e-12)
    assert np.allclose(r[CLASS_FLOW.format("indoor")], base[CLASS_FLOW.format("indoor")], rtol=1e-12)
    cap = np.percentile(base[frame.WITHDRAWAL][july], 30)
    lim = run(TOWN, each=lambda m, i: m.set_value(frame.LIMIT, np.array([cap])))
    assert lim[frame.WITHDRAWAL].max() <= cap * (1 + 1e-12)
    cut = lim[frame.UNMET] > 0
    assert cut.any()
    # indoor isn't cut while outdoor and pools have water
    still = cut & (lim[out] > 1e-12)
    assert np.allclose(lim[CLASS_FLOW.format("indoor")][still], base[CLASS_FLOW.format("indoor")][still], rtol=1e-12)


def test_summer_extra_is_in_shaffers_range_for_a_cool_humid_town():
    """The default priors on a cool, humid synthetic year: the summer outdoor share against Shaffer (2009)'s winter-base-
    rate 16-20% of summer public supply. Wide bounds: the priors are checked against the real towns' records in the skill
    runs (docs/methods/users)."""
    o = run(TOWN)
    summer = [i for i in range(N) if (START + dt.timedelta(days=i)).month in (6, 7, 8)]
    share = (o[CLASS_FLOW.format("outdoor")] + o[CLASS_FLOW.format("pool")])[summer].sum() / \
        sum(o[CLASS_FLOW.format(c)][summer].sum() for c in ("indoor", "outdoor", "pool", "commercial"))
    assert 0.03 < share < 0.45


def test_basin_ledger_b3_identities_every_day_of_a_free_year():
    """Basin Ledger's B3 refuses a day unless return = sewer + ground + land, and the classes plus the losses (treatment
    and distribution) are the withdrawal. Over a free year, with a restriction and a limit acting part of it."""
    def act(m, i):
        if 150 <= i < 200:
            m.set_value(frame.RESTRICTION, np.array([0.4]))
        if 200 <= i < 230:
            m.set_value(frame.LIMIT, np.array([0.02]))
    o = run(TOWN, n=365, each=act)
    ret = o[frame.RETURN_TO.format("sewer")] + o[frame.RETURN_TO.format("ground")] + o[frame.RETURN_TO.format("land")]
    assert np.abs(o[frame.RETURN] - ret).max() <= 1e-12 * o[frame.WITHDRAWAL].max()
    classes = sum(o[CLASS_FLOW.format(c)] for c in ("indoor", "outdoor", "pool", "commercial"))
    assert np.abs(classes + o["water_user_loss_water__volume_flux"] - o[frame.WITHDRAWAL]).max() <= 1e-12 * o[frame.WITHDRAWAL].max()
    assert (o["water_user_loss_water__volume_flux"] >= 0).all()
    assert o[frame.UNMET][200:230].min() > 0
