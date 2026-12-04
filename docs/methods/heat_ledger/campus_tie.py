"""The heat ledger's ties (design 0026; Basin Ledger's power design, Dec 3, 2026) run on the existing campus cooling models, which this
script reads and does not change:

  1. electricity in = heat rejected (the heat ledger takes all of a campus's electricity to leave as heat [A]);
  2. evaporation x latent heat of vaporization at the water's temperature = the latent heat the model sends to evaporation;
  3. sensible heat to water: what the returns carry above the intake.

Models: the data center cooling water model (CoolingWaterBmi's physics) in each design; the lake (LakeCoolingBmi); the cooling pond with a data
center's heat (CoolingPondBmi). A year of hourly synthetic weather (tools/compare_bmi_outputs.weather), central parameters, 100 MW of IT.

    uv run python docs/methods/heat_ledger/campus_tie.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
from compare_bmi_outputs import weather  # noqa: E402

from waterledger_models import heat_rejection as hr  # noqa: E402
from waterledger_models.datacenter.bmi import LakeCoolingBmi  # noqa: E402
from waterledger_models.datacenter import physics as model  # noqa: E402
from waterledger_models.ponds.bmi import CoolingPondBmi  # noqa: E402
from waterledger_models.thermal.physics import latent_heat  # noqa: E402

INTAKE_C = 15.0          # the campus's water as it arrives, for the sensible term [A]: the models have no intake temperature


def rng(x, weights=None):
    x = np.asarray(x, dtype=float)
    mean = np.average(x, weights=weights)
    return f"{100 * np.min(x):+.2f}% to {100 * np.max(x):+.2f}% ({'evaporation-weighted ' if weights is not None else ''}mean {100 * mean:+.2f}%)"


def datacenter(design, tdb, rh):
    twb = hr.wet_bulb(tdb, rh)
    p = {**model.with_plant(model.central_parameters()), "design_db": hr.design_dry_bulb(tdb)}
    power, heat = model.hourly_heat_power(tdb, twb, design, p, rh)
    s = model._rate_parts(tdb, twb, design, p, rh, heat)
    out_s, out_l = model.hourly_outside_air_heat(tdb, twb, p, rh)
    lines = [f"{design}:"]
    lines.append(f"  heat rejected over electricity - 1: {rng(heat / power - 1)}; annual {100 * (heat.sum() / power.sum() - 1):+.2f}%")
    lines.append(f"  outside air's heat over electricity (sensible + latent at the coil): {rng((out_s + out_l) / power)}")
    evap = np.asarray(s["evap"]) * np.ones_like(tdb)
    wet = evap > 0
    if wet.any():
        # the model's latent heat per gallon evaporated, against rho x L(T) at the water's temperature
        if design in ("towers", "hybrid"):
            per_gal = hr.HFG * hr.LB_GAL / hr.KWH_BTU * 3.6e6                       # J: 1050 Btu/lb x 8.34 lb/gal
            t_w = twb + p["tower_approach"] + 0.5 * p["range_f"] / 1.8             # the fill's mean water temperature
        elif design == "assist":
            per_gal = hr.HFG * hr.LB_GAL / hr.KWH_BTU * 3.6e6
            t_w = twb                                                              # the pads' water, about the wet-bulb
        else:
            per_gal = hr.LATENT_KJ * 1000.0 * hr.KG_GAL                            # 2,450 kJ/kg x 3.785 kg/gal
            t_w = twb
        ratio = per_gal / (hr.KG_GAL * latent_heat(t_w))
        lines.append(f"  evaporation x rho x L(T_water) against the model's latent heat: evaporation is {rng(1 / ratio[wet] - 1, evap[wet])} off "
                     f"what its latent heat drives (model latent per gallon {per_gal / 1e6:.4f} MJ, at T_water {t_w[wet].min():.1f}-{t_w[wet].max():.1f} C)")
        latent_share = evap * per_gal / 3.6e6 / heat
        lines.append(f"  latent heat over heat rejected: {rng(latent_share[wet])} of hours wet; never above 1: {bool(np.all(latent_share <= 1 + 1e-12))}")
        blow = np.asarray(s["blow"]) * np.ones_like(tdb)
        t_blow = model.blowdown_temperature(twb, design, p)
        sens = blow * hr.KG_GAL * 4186.0 * (t_blow - INTAKE_C) / 3.6e6 / power
        lines.append(f"  blowdown's sensible heat above a {INTAKE_C:.0f} C intake over electricity: {rng(sens)}; it is not in the model's heat balance")
    else:
        lines.append("  no evaporation")
    return lines


def lake_case():
    m = LakeCoolingBmi()
    m.initialize({"it_capacity_mw": 100})
    rows = []
    for t in np.linspace(2, 24, 365):
        m.set_value("lake_water_surface__temperature", np.array([t]))
        m.update()
        rows.append({k: m.get_value(k, np.empty(1))[0] for k in m.get_output_var_names()})
    g = lambda k: np.array([r[k] for r in rows])      # noqa: E731
    heat = g("water_user__heat_power")
    w, c, r = g("data_center_cooling_water__withdrawal_volume_flux"), g("data_center_cooling_water__consumption_volume_flux"), g(
        "data_center_cooling_water__return_volume_flux")
    sensible = r * 1000.0 * 4186.0 * g("data_center_cooling_water__return_temperature_rise") / 1e6
    latent = g("lake_water__forced_evaporation_volume_flux") * 1000.0 * latent_heat(np.linspace(2, 24, 365)) / 1e6
    return ["lake (LakeCoolingBmi), booked once since Dec 3 (the return less the forced evaporation, at the rise that leaves its heat):",
            f"  withdrawal - consumption - return: {np.abs(w - c - r).max():.2e} m3/s at most",
            f"  sensible (return x rho cp x return rise) + latent (forced evaporation x rho x L(T_lake)) over electricity: {rng((sensible + latent) / heat - 1)}",
            f"  latent over electricity: {rng(latent / heat)}"]


def pond_case(tdb, rh, days=120):
    m = CoolingPondBmi()
    m.initialize({"area_m2": 2e6, "depth_m": 4.0, "it_capacity_mw": 100, "time_step": 3600, "end_time": days * 86400, "initial_temperature": 15})
    o = np.empty(1)
    rows = []
    for i in range(days * 24):
        h = 4000 + i
        for k, v in {"atmosphere_bottom_air__temperature": tdb[h], "atmosphere_bottom_air_water_vapor__relative_saturation": rh[h],
                     "atmosphere_bottom_air_flow__speed": 3.0, "land_surface_radiation~incoming~shortwave__energy_flux": max(0.0, 600 * np.sin(np.pi * ((h % 24) - 6) / 12)),
                     "land_surface_radiation~incoming~longwave__energy_flux": 330.0}.items():
            m.set_value(k, np.array([v]))
        m.update()
        g = {k: m.get_value(k, o)[0] for k in ("water_user_water__consumption_volume_flux", "water_user_water__forced_evaporation_volume_flux",
                                               "water_user_return_water__temperature")}
        rows.append(g)
    heat = m._heat_w / 1e6
    ev = np.array([r["water_user_water__consumption_volume_flux"] for r in rows])
    fe = np.array([r["water_user_water__forced_evaporation_volume_flux"] for r in rows])
    tp_ = np.array([r["water_user_return_water__temperature"] for r in rows])
    lv_off = 2.45e6 / latent_heat(tp_) - 1
    lines = ["cooling pond (CoolingPondBmi, a data center's heat):",
             f"  its 2.45 MJ/kg against L(T_pond): evaporation is {rng(-lv_off / (1 + lv_off))} off what its latent heat drives "
             f"(pond {tp_.min():.1f}-{tp_.max():.1f} C)",
             f"  consumption is all the pond's evaporation (Andrew, Nov 26): forced evaporation is {100 * fe.sum() / ev.sum():.0f}% of it over these days; "
             "the natural part is driven by the sun and the air, not the campus's electricity"]
    lines.append(f"  forced latent heat (forced evaporation x rho x L(T)) over the campus's heat: {rng(fe * 1000 * latent_heat(tp_) / 1e6 / heat)}")
    return lines


def main():
    tdb, rh = weather()
    out = []
    for design in model.DESIGNS:
        out += datacenter(design, tdb, rh)
    out += lake_case()
    out += pond_case(tdb, rh)
    print("\n".join(out))


if __name__ == "__main__":
    main()
