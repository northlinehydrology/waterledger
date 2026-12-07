"""The record readers (design 0028, decision 10): ECHO DMRs, SDWIS, EGLE, Virginia DEQ and TWDB, each parsed as served, and their
records taken by DeclaredUserBmi. Fixtures: tests/data/records (excerpts of the agencies' files)."""
import os

import numpy as np
import pandas as pd
import pytest

from waterledger_data import records as R
from waterledger_models.users import frame
from waterledger_models.users.declared import DeclaredUserBmi

HERE = os.path.join(os.path.dirname(__file__), "data", "records")


def path(name):
    return os.path.join(HERE, name)


def test_twdb_intake_reports_16_and_17():
    mun = R.twdb_intake(path("twdb_municipal.csv"))
    hutto = mun[mun.organization == "CITY OF HUTTO"]
    assert set(hutto.supply) <= {"SS", "Pur"} and len(hutto) % 12 == 0
    one = hutto[hutto.month.str.startswith(hutto.year.iloc[0])]
    raw = pd.read_csv(path("twdb_municipal.csv"), dtype=str, encoding="utf-8-sig")
    total = raw[raw.Organization == "CITY OF HUTTO"]
    assert hutto.gallons.sum() == pytest.approx(R._num(total["Total_Intake__Gallons_"]).sum())
    assert one.population.iloc[0] > 0 and (hutto.m3 == hutto.gallons * R.GAL_M3).all()
    reuse = mun[mun.water_type == "Reuse"]
    assert reuse.annual_only.all() and reuse.gallons.isna().all() and reuse.annual_gal.iloc[0] > 0    # a year's total, months unknown
    ind = R.twdb_intake(path("twdb_industrial.csv"))                   # its April and May are SSRS's textbox63 and textbox64
    assert {"naics", "month", "gallons"} <= set(ind.columns) and ind.month.str[5:].nunique() == 12
    with pytest.raises(ValueError, match="web page"):
        R.twdb_intake(path("twdb_error_page.csv"))


def test_twdb_year_entered_in_december_is_annual():
    """Round Rock's 1999 (report 16, region G): each source's year entered in December, every other month 0."""
    d = R.twdb_intake(path("twdb_municipal_december.csv"))
    assert d.annual_only.all() and (d.annual_form == "december").all() and d.gallons.isna().all()
    assert d.groupby("water_type").annual_gal.first().to_dict() == {"Ground Water": 1_676_355_000, "Surface Water": 3_386_037_000}
    rec = R.twdb_record(d, "0746600", supply=("SS", "Pur"))
    assert len(rec) == 12 and rec.withdrawal_m3.isna().all()          # gaps, not eleven empty months and a year in December
    mun = R.twdb_intake(path("twdb_municipal.csv"))                    # monthly rows are untouched
    assert not mun[mun.water_type != "Reuse"].annual_only.any()
    assert (mun[mun.water_type == "Reuse"].annual_form == "zero months").all()


def test_twdb_record_replays_in_a_declared_user():
    mun = R.twdb_intake(path("twdb_municipal.csv"))
    sid = mun[mun.organization == "CITY OF HUTTO"].survey_no.iloc[0]
    rec = R.twdb_record(mun, sid)
    year = rec.month.str[:4].min()
    rec = rec[rec.month.str.startswith(year)]
    m = DeclaredUserBmi()
    m.initialize({"start_date": f"{year}-01-01", "mode": "replay", "record": rec, "returns": {"sewer": 0.8}, "consumption_fraction": 0.2})
    days = int(m.get_end_time() / 86400)
    w = sum(m.update() or m.get_value_ptr(frame.WITHDRAWAL)[0] * 86400 for _ in range(days))
    assert days in (365, 366) and w == pytest.approx(rec.withdrawal_m3.sum(), rel=1e-12)
    assert m.get_var_provenance(frame.WITHDRAWAL) == "reported"


def test_echo_dmr_flow_and_record(tmp_path):
    dmr = R.echo_dmr(path("echo_dmr.csv"))
    assert set(dmr.permit) == {"TX0020249"} and (dmr.parameter_code == R.FLOW).all()
    flow = R.dmr_flow(dmr)
    raw = pd.read_csv(path("echo_dmr.csv"), dtype=str)
    av = raw[raw.statistical_base_short_desc == "DAILY AV"].groupby(raw.monitoring_period_end_date.str[6:] + "-" + raw.monitoring_period_end_date.str[:2]) \
        .dmr_value_standard_units.apply(lambda s: pd.to_numeric(s).sum())
    assert dict(zip(flow.month, flow.mgd)) == pytest.approx(av.to_dict())         # the daily averages, outfalls summed
    rec = R.dmr_record(flow, "TX0020249")
    m = DeclaredUserBmi()
    m.initialize({"start_date": rec.month.iloc[0] + "-01", "record": rec.rename(columns={"return_m3_day": "withdrawal_m3_day"}),
                  "returns": {"stream": 1.0}, "consumption_fraction": 0.0})
    m.update()
    assert m.get_value_ptr(frame.RETURN_TO.format("stream"))[0] * 86400 == pytest.approx(flow.m3_day.iloc[0])
    # a study's reduction (permit, outfall, month, mgd, stat) is read too, with NODI C a zero and other gaps kept
    red = pd.DataFrame({"permit": ["X1"] * 3, "outfall": ["001"] * 3, "month": ["2020-01", "2020-02", "2020-03"],
                        "mgd": [1.0, None, None], "stat": ["DAILY AV"] * 3, "nodi": ["", "C", "9"]})
    p = tmp_path / "dmr_reduced.csv"
    red.to_csv(p, index=False)
    f = R.dmr_flow(R.echo_dmr(p))
    assert f.mgd.tolist()[:2] == [1.0, 0.0] and np.isnan(f.mgd.iloc[2])


def test_sdwis():
    s = R.sdwis(path("sdwis.csv"))
    assert {"pwsid", "name", "type", "population", "gw_sw"} <= set(s.columns) and s.pwsid.is_unique
    assert s.population.dtype.kind in "fi"


def test_virginia_deq_wide_and_record():
    d = R.virginia_deq(path("deq_wide.csv"))
    assert set(d.month) == {f"2020-{m:02d}" for m in range(1, 13)}
    jan = d[(d.month == "2020-01") & (d.source_type == "Surface Water")]
    assert jan.mg.iloc[0] == 2.08 and jan.mgd.iloc[0] == pytest.approx(2.08 / 31)
    rec = R.virginia_record(d, jan.facility.iloc[0], groundwater=False)
    assert rec.withdrawal_m3.iloc[0] == pytest.approx(2.08e6 * R.GAL_M3)


def test_egle(tmp_path):
    p = tmp_path / "egle.xlsx"
    rows = pd.DataFrame({"Facility": ["DOWAGIAC", "farm", "farm"], "SubFacility": [None, None, None],
                         "Purpose": ["Community Water Supply", "Irrigation", "Irrigation"], "County": ["Cass", "Cass", "Cass"],
                         "Gallons from Great Lakes": [0, 0, 0], "Gallons from Inland Surface Water": [0, 0, 0],
                         "Gallons from Groundwater": [216580000, 5, 5], "Total Gallons": [216580000, 5, 5], "Year": [2025] * 3})
    with pd.ExcelWriter(p) as x:
        rows.to_excel(x, sheet_name="Sheet1", index=False)
        rows.iloc[:1].to_excel(x, sheet_name="cws", index=False)                  # a sheet repeating part of Sheet1
    e = R.egle_withdrawals(p)
    assert len(e) == 3                                                           # the two identical farms stay two; cws adds nothing
    rec = R.egle_record(e, "DOWAGIAC")
    assert rec.year.tolist() == ["2025"] and rec.withdrawal_m3.iloc[0] == pytest.approx(216.58e6 * R.GAL_M3)   # 0.59 MGD (design 0028, 4.2)
