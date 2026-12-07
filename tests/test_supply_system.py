"""SupplySystemBmi (design 0028, S3): a town's demand by class from people and weather, its modes, a campus inside its
record, restriction and limit. Weather is synthetic and set through the
inputs, as Basin Ledger's B0 does (the one-forcing rule)."""
import datetime as dt
import math

import numpy as np
import pytest

from waterledger_models.users import frame, outdoor
from waterledger_models.users.supply_system import (CLASS_FLOW, CUSTOMER_FROM_INDOOR, CUSTOMER_R, CUSTOMER_UNCOVERED,
                                                    CUSTOMER_W, LOSS, CLASSES, OUTDOOR_W, SupplySystemBmi, drive_day, outdoor_first,
                                                    standalone_totals)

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


def constrained(cfg, rec, weather=W):
    """cfg in constrained mode on `rec`, with both totals from the standalone run (as a study writes them at build)."""
    return {**cfg, "mode": "constrained", "record": rec, "model_totals": standalone_totals(cfg, weather),
            "model_outdoor_totals": standalone_totals(cfg, weather, part="outdoor")}


def test_constrained_holds_the_record_months():
    totals = standalone_totals(TOWN, W)
    rec = {k: v * 1.3 for k, v in totals.items()}
    rec["2019-06"] = float("nan")
    o = run(constrained(TOWN, rec))
    got = monthly(o[frame.WITHDRAWAL])
    for k, v in rec.items():
        if math.isnan(v):
            assert got[k] == pytest.approx(totals[k], rel=1e-12)          # a gap runs free, flagged
        else:
            assert got[k] == pytest.approx(v, rel=1e-12)
    june = [i for i in range(N) if (START + dt.timedelta(days=i)).isoformat()[:7] == "2019-06"]
    assert o[frame.FREE_FLAG][june].min() == 1.0 and o[frame.FREE_FLAG].sum() == len(june)
    assert np.nanmax(np.abs(o[frame.RECORD_FACTOR][o[frame.FREE_FLAG] == 0] - 1.3)) < 1e-12


def month_days(key):
    return [i for i in range(N) if (START + dt.timedelta(days=i)).isoformat()[:7] == key]


def test_constrained_puts_the_difference_on_outdoor_first():
    """Andrew, Dec 7: a period's difference from the record goes on outdoor water first. D < 0 off outdoor down to none,
    then the others alike; D > 0 on outdoor up to outdoor_absorb_max x its own, then every class alike. Each class keeps
    its daily shape, and the months are the record."""
    tot = standalone_totals(TOWN, W)
    out = standalone_totals(TOWN, W, part="outdoor")
    assert out["2019-01"] == 0.0 and out["2019-07"] > 0.2 * tot["2019-07"]
    rec = dict(tot)
    rec["2019-01"] = 1.2 * tot["2019-01"]                                    # winter, no outdoor: every class 1.2
    rec["2019-02"] = 0.8 * tot["2019-02"]                                    # winter, no outdoor: the others 0.8
    rec["2019-06"] = tot["2019-06"] + 0.5 * out["2019-06"]                  # outdoor x 1.5, the others as modelled
    rec["2019-07"] = tot["2019-07"] - 0.5 * out["2019-07"]                  # outdoor x 0.5, the others as modelled
    rest8 = tot["2019-08"] - out["2019-08"]
    rec["2019-08"] = out["2019-08"] * 0 + 0.9 * rest8                       # outdoor gone, the others 0.9
    rec["2019-09"] = tot["2019-09"] + out["2019-09"] + 0.1 * (tot["2019-09"] + out["2019-09"])   # past the cap
    free = run(TOWN)
    o = run(constrained(TOWN, rec))
    got = monthly(o[frame.WITHDRAWAL])
    for key, v in rec.items():
        assert got[key] == pytest.approx(v, rel=1e-12), key
    g9 = 1.1                                                                  # (M + D) / (M + O) in September
    expect = {"2019-01": (1.0, 1.2), "2019-02": (1.0, 0.8), "2019-06": (1.5, 1.0), "2019-07": (0.5, 1.0), "2019-08": (0.0, 0.9),
              "2019-09": (2.0 * g9, g9), "2019-10": (1.0, 1.0)}
    for key, (f_out, f_rest) in expect.items():
        days = month_days(key)
        for c in CLASSES:
            a, b = o[CLASS_FLOW.format(c)][days], free[CLASS_FLOW.format(c)][days]
            f = f_out if c == "outdoor" else f_rest
            assert np.allclose(a, f * b, rtol=1e-12, atol=1e-18), (key, c)    # the daily shape kept
    # the cap is a setting: at 0.5 the outdoor takes half its own and the rest goes on every class
    o2 = run(constrained({**TOWN, "outdoor_absorb_max": 0.5}, rec))
    days, m, x = month_days("2019-06"), tot["2019-06"], out["2019-06"]
    g = (m + 0.5 * x) / (m + 0.5 * x)
    assert np.allclose(o2[CLASS_FLOW.format("outdoor")][days], 1.5 * g * free[CLASS_FLOW.format("outdoor")][days], rtol=1e-12)
    days = month_days("2019-09")
    m, x = tot["2019-09"], out["2019-09"]
    g = (m + (rec["2019-09"] - m)) / (m + 0.5 * x)
    assert np.allclose(o2[CLASS_FLOW.format("outdoor")][days], 1.5 * g * free[CLASS_FLOW.format("outdoor")][days], rtol=1e-12)
    assert np.allclose(o2[CLASS_FLOW.format("indoor")][days], g * free[CLASS_FLOW.format("indoor")][days], rtol=1e-12)
    assert monthly(o2[frame.WITHDRAWAL])["2019-09"] == pytest.approx(rec["2019-09"], rel=1e-12)
    assert outdoor_first(100.0, 80.0, 0.0) == (1.25, 1.25) and outdoor_first(60.0, 80.0, 30.0) == (pytest.approx(1 / 3), 1.0)


def test_outdoor_withdrawal_output_sums_to_the_outdoor_totals():
    """B20 sums water_user_outdoor_water__withdrawal_volume_flux into model_outdoor_totals: its period sums are
    standalone_totals(..., part="outdoor") exactly, and it is outdoor's share of production every day."""
    o = run(TOWN)
    assert monthly(o[OUTDOOR_W]) == standalone_totals(TOWN, W, part="outdoor")
    assert monthly(o[frame.WITHDRAWAL]) == standalone_totals(TOWN, W)
    flows = sum(o[CLASS_FLOW.format(c)] for c in CLASSES)
    assert np.allclose(o[OUTDOOR_W], o[frame.WITHDRAWAL] * o[CLASS_FLOW.format("outdoor")] / flows, rtol=1e-12)
    assert o[OUTDOOR_W][:59].max() == 0.0 and o[OUTDOOR_W][181:243].min() > 0


def test_constrained_needs_model_totals_and_no_weather_setting():
    with pytest.raises(ValueError, match="model_totals"):
        SupplySystemBmi().initialize({**TOWN, "mode": "constrained", "record": {"2019-01": 1.0}})
    with pytest.raises(ValueError, match="model_outdoor_totals"):
        SupplySystemBmi().initialize({**TOWN, "mode": "constrained", "record": {"2019-01": 1.0}, "model_totals": {"2019-01": 1.0}})
    with pytest.raises(ValueError, match="unknown"):
        SupplySystemBmi().initialize({**TOWN, "weather": "station.csv"})         # weather only through the inputs


def test_campus_inside_the_record_is_not_counted_twice():
    totals = standalone_totals(TOWN, W)
    rec = {k: v * (1.1 if int(k[5:]) % 2 else 0.85) for k, v in totals.items()}     # the record over and under the model
    rng = np.random.default_rng(5)
    cw = 250.0 + 150.0 * rng.random(N)
    cr = 0.3 * cw

    def campus(m, i):
        m.set_value(CUSTOMER_W, np.array([cw[i] / DAY]))
        m.set_value(CUSTOMER_R, np.array([cr[i] / DAY]))
    o = run({**constrained(TOWN, rec), "customers_in_record": True}, each=campus)
    # the campus's water at the plant is its delivered water grossed by the town's loss share (LOSS over the withdrawal),
    # as Basin Ledger's chain asks it: town production plus the campus's production is the record, every day
    share = o[LOSS] / o[frame.WITHDRAWAL]
    assert np.allclose(share, 1 - (1 - 0.16) * (1 - 0.01), rtol=1e-12)
    camp_prod = cw / DAY / (1 - share)
    plain = run(constrained(TOWN, rec))[frame.WITHDRAWAL]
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
