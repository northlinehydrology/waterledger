"""Run the wastewater lagoon (design 0027) for two Michigan lagoons under MIG580000 and set its discharge beside their discharge monitoring
reports (DMRs) from EPA ECHO: which months discharge, at what rate, and how much a year. A check, not a fit: nothing is tuned to the DMRs.

Inputs, all public, downloaded on first run and cached in .cache/lagoon/:
- ECHO's effluent chart download for each permit (flow, "Effluent Gross", monthly average and daily maximum, MGD), 2014-2025;
- NASA POWER's daily weather at each lagoon (temperature, humidity, wind at 10 m, downward shortwave and longwave, precipitation, pressure);
- the cells' areas from USGS NHD (waterbodies of FCode 43612, sewage treatment ponds, at each lagoon; measured once, Dec 5, 2026);
- the sewered population as the town's water system's (SDWIS: PWSID MI0001750 Decatur, MI0004070 Marcellus) [A], at 100 gallons a person a day
  with infiltration, the usual design figure (source not checked here) [A]; the DMRs report no influent flow, so 70 is run beside it.

The flow DMRs mix units, so they are cleaned first (clean_flows): a value of 1,000 or more is gallons a day entered as MGD (divided by a
million); a value above 10 MGD that isn't is no lagoon outlet's rate and is dropped; a monthly average above the same month's daily maximum is
not an average (likely the month's total, in MG) and is dropped, keeping the maximum.

Runs: the defaults; no seepage; 70 gallons a person a day; a what-if that takes a number from the DMRs, the outlet capped at their
median daily maximum (the permit sets only the drawdown's ceiling; operators run below it); and a what-if with the wind over the cells
at 0.7 of NASA POWER's grid-cell wind. Evaporation is set beside NOAA NWS 33's free water surface evaporation for a shallow lake there.

Run: uv run python examples/wastewater_lagoon_dmr_check.py
"""
import csv
import datetime as dt
import io
import json
import math
import pathlib
import statistics
import urllib.request

import numpy as np

from waterledger_models.ponds import lagoon
from waterledger_models.ponds.bmi import INFLOW, LW, PRESSURE, RAIN, RH, SW, TEMP, WIND, WastewaterLagoonBmi

CACHE = pathlib.Path(".cache/lagoon")
FIRST, LAST = "2014-01-01", "2025-12-31"           # 2014 is the warm-up; the check is 2015-2025
GPCD = 100.0                                        # gallons a person a day, with infiltration [A]
GALLON = 0.003785411784
# Free water surface (shallow lake) evaporation at the two lagoons, 1956-1970, read between the isolines of NOAA Technical Report NWS 33
# (Farnsworth, Thompson and Peck 1982): Map 3, annual, between 32 and 34 inches; Map 2, May-October, between 24 and 26 inches.
FWS_ANNUAL_IN, FWS_MAY_OCT_IN = 33.0, 25.0
# permit: (name, lat, lon of the cells, the cells' areas from NHD in m2, SDWIS population)
LAGOONS = {
    "MIG580314": ("Decatur WWSL", 42.0973, -85.9806, [35000.0, 36000.0], 1838),
    "MIG580105": ("Marcellus WWSL", 42.0175, -85.7993, [21000.0, 21000.0], 1198),
}


def _get(url, path):
    path = CACHE / path
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=300) as r:
            path.write_bytes(r.read())
    return path.read_bytes()


def dmr_flows(permit):
    """ECHO's effluent chart rows for flow at the outfall, as dicts."""
    url = (f"https://echodata.epa.gov/echo/eff_rest_services.download_effluent_chart?p_id={permit}"
           f"&start_date=01/01/{FIRST[:4]}&end_date=12/31/{LAST[:4]}")
    text = _get(url, f"echo_{permit}.csv").decode("latin-1")
    return [r for r in csv.DictReader(io.StringIO(text))
            if r["parameter_desc"].startswith("Flow") and r["monitoring_location_desc"] == "Effluent Gross"]


def clean_flows(rows):
    """{YYYY-MM: {"avg": MGD or None, "max": MGD or None, "discharged": bool, "notes": [...]}}, the units cleaned (module docstring)."""
    months = {}
    for r in rows:
        d = dt.datetime.strptime(r["monitoring_period_end_date"], "%m/%d/%Y")
        m = months.setdefault(f"{d:%Y-%m}", {"avg": None, "max": None, "discharged": None, "notes": []})
        stat = "max" if "MX" in r["statistical_base_short_desc"] else "avg"
        if r["nodi_desc"] == "No Discharge":
            m["discharged"] = False
            continue
        if not r["dmr_value_nmbr"].strip():
            continue
        x = float(r["dmr_value_nmbr"])
        if x >= 1000:
            m["notes"].append(f"{stat} {x:g} read as gallons a day")
            x /= 1e6
        elif x > 10:
            m["notes"].append(f"{stat} {x:g} MGD dropped")
            continue
        m[stat] = x
        m["discharged"] = True
    for m in months.values():
        if m["avg"] is not None and m["max"] is not None and m["avg"] > m["max"] * 1.05:
            m["notes"].append(f"avg {m['avg']:g} above max {m['max']:g}, dropped")
            m["avg"] = None
    return months


def weather(lat, lon):
    """NASA POWER daily weather, {name: array}, from FIRST to LAST."""
    params = "T2M,RH2M,WS10M,ALLSKY_SFC_SW_DWN,ALLSKY_SFC_LW_DWN,PRECTOTCORR,PS"
    url = (f"https://power.larc.nasa.gov/api/temporal/daily/point?parameters={params}&community=AG&longitude={lon}&latitude={lat}"
           f"&start={FIRST.replace('-', '')}&end={LAST.replace('-', '')}&format=JSON")
    p = json.loads(_get(url, f"power_{lat}_{lon}.json"))["properties"]["parameter"]
    days = sorted(p["T2M"])
    get = lambda k: np.array([p[k][d] for d in days], dtype=float)         # noqa: E731
    w = {"date": [f"{d[:4]}-{d[4:6]}-{d[6:]}" for d in days], TEMP: get("T2M"), RH: get("RH2M"), WIND: get("WS10M"),
         SW: get("ALLSKY_SFC_SW_DWN") * 1e6 / 86400, LW: get("ALLSKY_SFC_LW_DWN") * 1e6 / 86400,
         RAIN: get("PRECTOTCORR") / 86400, PRESSURE: get("PS") * 1000}
    for k in (TEMP, RH, WIND, SW, LW, RAIN, PRESSURE):                     # POWER marks a missing day -999: carry the day before
        bad = w[k] < -900
        for i in np.flatnonzero(bad):
            w[k][i] = w[k][i - 1]
    return w


def run(cells, population, w, gpcd=GPCD, given=(TEMP, RH, WIND, SW, LW, RAIN, PRESSURE), latitude=None, **parameters):
    """The lagoon over the weather's days, setting only the inputs in `given` (the rest on the component's estimates)."""
    m = WastewaterLagoonBmi()
    m.initialize({"cells": cells, "start_date": FIRST, "inflow_m3_day": population * gpcd * GALLON, "end_time": 1e10,
                  "initial_depth_m": 1.2, "parameters": parameters, **({"latitude": latitude} if latitude is not None else {})})
    keys = ("water_user_water__discharge_volume_flux", "water_user_water__overflow_volume_flux", "water_user_water__evaporation_volume_flux",
            "water_user_water__ground_return_volume_flux", "water_user_water__gain_volume_flux", "water_user_water__inflow_volume_flux")
    out, area = {k: [] for k in keys}, []
    for i in range(len(w["date"])):
        for k in given:
            m.set_value(k, np.array([w[k][i]]))
        m.set_value(INFLOW, np.array([math.nan]))
        m.update()
        for k in keys:
            out[k].append(m.get_value(k, np.empty(1))[0] * 86400)            # m3 a day
        area.append(m.get_value("pond_water_surface__area", np.empty(1))[0])
    return {name: np.array(out[k]) for name, k in zip(("discharge", "overflow", "evaporation", "seepage", "rain", "inflow"), keys)} | {
        "area": np.array(area)}


def by_month(dates, x):
    months = {}
    for d, v in zip(dates, x):
        months.setdefault(d[:7], []).append(v)
    return months


def compare(permit, months, w, r, label):
    name = LAGOONS[permit][0]
    q = by_month(w["date"], r["discharge"])
    years = [str(y) for y in range(2015, int(LAST[:4]) + 1)]
    model_on = {m for m, v in q.items() if m[:4] in years and max(v) > 0}
    dmr_on = {m for m, v in months.items() if m[:4] in years and v["discharged"]}
    dmr_off = {m for m, v in months.items() if m[:4] in years and v["discharged"] is False}
    print(f"\n{name} ({permit}), {label}")
    print(f"  months discharging: DMR {len(dmr_on)}, model {len(model_on)}; both {len(model_on & dmr_on)}; "
          f"model only {len(model_on - dmr_on)} (of which DMR says none: {len(model_on & dmr_off)}); DMR only {len(dmr_on - model_on)}")
    print(f"  DMR months outside the permit windows: {sorted(m for m in dmr_on if not lagoon.in_window(m[5:] + '-15', lagoon.PERMIT_WINDOWS))}")
    rate = [x / GALLON / 1e6 for x in r["discharge"] if x > 0]
    avg = [v["avg"] for v in months.values() if v["avg"] is not None and v["discharged"]]
    mx = [v["max"] for v in months.values() if v["max"] is not None and v["discharged"]]
    print(f"  rate on discharge days, MGD: model median {statistics.median(rate):.2f} (range {min(rate):.2f}-{max(rate):.2f}); "
          f"DMR monthly average median {statistics.median(avg):.2f}, daily maximum median {statistics.median(mx):.2f} ({min(mx):.2f}-{max(mx):.2f})")
    on = [i for i, d in enumerate(w["date"]) if d[:4] in years]
    tot = {k: sum(r[k][i] for i in on) / len(years) / GALLON / 1e6 for k in ("inflow", "rain", "evaporation", "seepage", "discharge", "overflow")}
    print("  a year, MG: " + ", ".join(f"{k} {v:.1f}" for k, v in tot.items()))
    depth = [r["evaporation"][i] / r["area"][i] * 1000 for i in on]
    may_oct = sum(x for i, x in zip(on, depth) if "05" <= w["date"][i][5:7] <= "10")
    print(f"  evaporation, mm a year: {sum(depth) / len(years):.0f}, May-Oct {may_oct / len(years):.0f} "
          f"({may_oct / sum(depth):.0%}); NOAA NWS 33 for a shallow lake here, 1956-1970: about {FWS_ANNUAL_IN * 25.4:.0f}, "
          f"May-Oct {FWS_MAY_OCT_IN * 25.4:.0f} ({FWS_MAY_OCT_IN / FWS_ANNUAL_IN:.0%})")
    days = sum(1 for i in on if r["discharge"][i] > 0) / len(years)
    print(f"  model discharge days a year {days:.0f}; at the DMR's median daily maximum the model's discharge takes "
          f"{tot['discharge'] / statistics.median(mx):.0f} days a year")


if __name__ == "__main__":
    for permit, (name, lat, lon, cells, pop) in LAGOONS.items():
        months = clean_flows(dmr_flows(permit))
        notes = {m: v["notes"] for m, v in months.items() if v["notes"]}
        print(f"\n{name}: DMR flow cleaning: {notes or 'nothing to clean'}")
        w = weather(lat, lon)
        compare(permit, months, w, run(cells, pop, w), "defaults (seepage at the design allowance)")
        compare(permit, months, w, run(cells, pop, w, seepage_mm_day=0.0), "no seepage")
        compare(permit, months, w, run(cells, pop, w, gpcd=70.0), "70 gallons a person a day")
        mx = statistics.median(v["max"] for v in months.values() if v["max"] is not None and v["discharged"])
        compare(permit, months, w, run(cells, pop, w, outlet_max_m3_s=mx * 1e6 * GALLON / 86400),     # a what-if, not a fit
                f"what-if: the outlet at the DMRs' median daily maximum, {mx:.2f} MGD")
        compare(permit, months, w, run(cells, pop, w, wind_factor=0.7), "what-if: wind over the cells at 0.7 of POWER's")
        compare(permit, months, w, run(cells, pop, w, given=(TEMP, RH, RAIN), latitude=lat),
                "temperature, humidity and rain only: shortwave, longwave and wind on the component's estimates")
