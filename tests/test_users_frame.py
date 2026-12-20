"""The users' frame (design 0028, section 3): its names, records and their spread, the day's split, the calendar and energy."""
import datetime as dt

import numpy as np
import pytest

from waterledger_models.users import calendar, energy, frame


def test_names_are_decision_1s():
    # every name Andrew fixed on Dec 6, under Basin Ledger's role names where it has them
    assert frame.WITHDRAWAL == "water_user_water__withdrawal_volume_flux"
    assert frame.INFLOW == "water_user_water__inflow_volume_flux" and frame.INFLOW_IN == "water_user_inflow_water__volume_flux"
    assert [frame.RETURN_TO.format(d) for d in frame.DESTINATIONS] == [
        "water_user_water__sewer_return_volume_flux", "water_user_water__stream_return_volume_flux",
        "water_user_water__ground_return_volume_flux", "water_user_water__land_return_volume_flux"]
    assert frame.RETURN_MASS_TO.format("ground", "chloride") == "water_user_ground_return_water_chloride__mass_flux"
    for n in ("UNMET", "DELIVERED", "RESTRICTION", "PRODUCT", "FUEL", "SOURCE_HEAD", "WELL_HEAD", "WELL_CONC", "WELL_T",
              "WELLS_SHORT", "WELLS_DRY", "WELLS_OVER"):
        assert getattr(frame, n).startswith("water_user")
    assert frame.MODES == ("replay", "constrained", "free")
    assert {"reported", "permit", "declared", "range", "ratio", "model"} <= set(frame.PROVENANCE)
    with pytest.raises(ValueError):
        frame.check_mode("history")


def test_records_read_every_form(tmp_path):
    p = tmp_path / "r.csv"
    p.write_text("date,withdrawal_m3,consumption_m3,return_m3,source\n2020-01-01,100.5,10.25,90.25,reported\n2020-01-03,7,0,7,reported\n")
    r = frame.read_record(p)
    assert r.granularity == "day" and r.provenance == "reported" and r.first == "2020-01-01"
    assert r.get("2020-01-01") == {"withdrawal": 100.5, "consumption": 10.25, "return": 90.25}
    assert r.get("2020-01-02") is None and r.inside("2020-01-02")
    m = frame.read_record({"2020-01": {"withdrawal_mgd": 1.0}, "2020-02": {"withdrawal_mgd": 1.0}})
    assert m.granularity == "month"
    assert m.get("2020-02")["withdrawal"] == pytest.approx(29 * frame.MGD_M3_DAY)       # a mean rate over the month's days
    y = frame.read_record({"2021": {"volume_gal": 1e6}}, provenance="permit")
    assert y.granularity == "year" and y.provenance == "permit" and y.get("2021")["withdrawal"] == pytest.approx(3785.411784)
    bad = tmp_path / "bad.csv"
    bad.write_text("date,withdrawal_m3,consumption_m3,return_m3\n2020-01-01,100,10,80\n")
    with pytest.raises(ValueError, match="consumption"):
        frame.read_record(bad)
    with pytest.raises(ValueError, match="mixes"):
        frame.read_record({"2020-01": 1.0, "2020-01-02": 1.0})
    pd = pytest.importorskip("pandas")
    s = pd.Series([1.0, 2.0], index=pd.to_datetime(["2020-03-01", "2020-04-01"]))
    assert frame.read_record(s, granularity="month").values == {"2020-03": {"withdrawal": 1.0}, "2020-04": {"withdrawal": 2.0}}


def test_spread_and_split_close():
    assert frame.spread(31.0, [0, 0, 0]).tolist() == pytest.approx([31 / 3] * 3)
    assert frame.spread(10.0, [1, 3]).tolist() == [2.5, 7.5]
    c, rets, p = frame.check_split(None, {"sewer": 0.7, "ground": 0.2}, 0.05)
    assert c == pytest.approx(0.1) and p == 0.05
    cons, out, prod = frame.split(123.456, rets, p)
    assert cons + sum(out.values()) == 123.456 and prod == pytest.approx(123.456 * 0.05)
    with pytest.raises(ValueError):
        frame.check_split(0.5, {"sewer": 0.7})
    with pytest.raises(ValueError):
        frame.check_split(None, {"river": 1.0})
    with pytest.raises(ValueError, match="product"):
        frame.check_split(0.1, {"stream": 0.9}, 0.2)


def test_constrained_factors_hold_the_record():
    rec = frame.read_record({"2020-01": 3100.0, "2020-02": 0.0})
    shape = np.ones(60) * 50.0
    f = frame.constrained_factors(rec, shape, dt.date(2020, 1, 1))
    assert f["2020-01"] == pytest.approx(2.0) and f["2020-02"] == 0.0


def test_calendar():
    assert calendar.monthly_factors([1] * 12, 2021).tolist() == [1.0] * 12
    f = calendar.monthly_factors([0] * 5 + [1] * 3 + [0] * 4, 2020)              # June-August only
    days = [30, 31, 31]
    assert sum(f[5:8] * days) == pytest.approx(366)
    assert calendar.weekday_factors([1, 1, 1, 1, 1, 0, 0]).sum() == pytest.approx(7)
    hol = calendar.us_federal_holidays(2026)
    assert dt.date(2026, 7, 3) in hol and dt.date(2026, 11, 26) in hol and dt.date(2026, 6, 19) in hol    # July 4 on a Saturday
    c = calendar.Calendar(weekday=[1, 1, 1, 1, 1, 0.5, 0.5], holiday=0.2, seasons=[["06-01", "08-31", 1.0]], off_season=0.1)
    assert c.factor(dt.date(2026, 7, 3)) == pytest.approx(0.2 * 7 / 6)
    assert c.factor(dt.date(2026, 1, 6)) == pytest.approx(0.1 * 7 / 6)
    assert calendar.in_window("12-15", "11-01", "02-28") and not calendar.in_window("06-15", "11-01", "02-28")
    gdd = calendar.growing_degree_days([35, 20, 5], [15, 5, 0])
    assert gdd.tolist() == [12.5, 5.0, 0.0]
    assert calendar.gdd_date(dt.date(2026, 5, 1), [10] * 30, 95) == dt.date(2026, 5, 10)


def test_energy():
    # 1 m3/s lifted 100 m at 65%: 1000 x 9.80665 x 100 / 0.65 W
    assert energy.pumping_power_mw(1.0, 100.0) == pytest.approx(1.50871538)
    assert energy.intensity_power_mw(1.0, 1.0) == pytest.approx(3.6)
    assert [round(energy.psi_to_m(p), 1) for p in energy.CASSOPOLIS_PSI] == [33.0, 36.6]
    with pytest.raises(ValueError):
        energy.pumping_power_mw(1.0, 10.0, 0.0)
