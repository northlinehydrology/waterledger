"""A water user's electricity and fuel at the ratio level (design 0028, section 3). numpy only.

S1 has pumping at a fixed lift [A]: the lift is declared, not yet the source's head (B10, tier 3) to the delivery
pressure. Treatment and sewage energy by process (EPRI and WRF 2013) and each type's process ratios come with the types
that need them; until then a declared intensity (kWh per m3) or a declared power stands in.
"""
from __future__ import annotations

RHO = 1000.0          # kg m-3, fresh water [A: 998-1000 from 4 to 20 C, within 0.2%]
G = 9.80665           # m s-2, standard gravity (3rd CGPM, 1901)
EFFICIENCY = 0.65     # wire-to-water efficiency of a pump and motor, central of 0.6-0.7 [A] (design 0028, section 3)
EFFICIENCY_RANGE = (0.6, 0.7)
PSI_PA = 6894.757293168   # Pa in one psi (NIST SP 811)
# A town's delivery pressure: Cassopolis holds 47-52 psi at its tank's base (Wightman 2019, the village's asset
# management plan), 33-37 m of head.
CASSOPOLIS_PSI = (47.0, 52.0)


def psi_to_m(psi):
    """Pressure (psi) as head of water (m)."""
    return psi * PSI_PA / (RHO * G)


def pumping_power_mw(flow_m3_s, lift_m, efficiency=EFFICIENCY):
    """Electricity to lift water: rho g Q H / efficiency, MW. The lift is the source's water level to the delivery
    head; at S1 a fixed declared lift [A]."""
    if not 0 < efficiency <= 1:
        raise ValueError("a pump's efficiency is in (0, 1]")
    if lift_m < 0:
        raise ValueError("a lift can't be negative")
    return RHO * G * flow_m3_s * lift_m / efficiency / 1e6


def intensity_power_mw(flow_m3_s, kwh_per_m3):
    """Electricity at a declared energy intensity: kWh per m3 times m3 s-1 is 3.6 MW per (kWh m-3)(m3 s-1)."""
    if kwh_per_m3 < 0:
        raise ValueError("an energy intensity can't be negative")
    return flow_m3_s * kwh_per_m3 * 3.6
