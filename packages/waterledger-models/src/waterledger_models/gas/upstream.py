"""What gas costs before it arrives: the methane lost along its supply chain and the water used to produce it, per MMBtu
delivered (design 0029, decision 11; tier 1, round 4: upstream gas, part 1).

On-site gas is never a free lunch (Andrew, Dec 9, 2026): a campus's turbines, engines or fuel cells, and the grid's gas
plants, burn gas whose production and transport leak methane and use water in another basin. This module gives both per
MMBtu of gas delivered (higher heating value), by supply basin, as low, central and high cases [A]: set, not sampled.

Methane. The loss from production, gathering and processing in the supply basin, as a share of its gross gas production
(``LOSS``), plus long-haul transmission and storage (``TRANSMISSION``); local distribution is left out (a power plant or
campus plant takes gas from a transmission line) [A].
  basin     MacKay et al. 2026, Table 3: oil and gas methane over gross gas production in 12 basins, from MethaneAIR flights
            in June to October 2023. Central is the table's loss rate; low and high are it less and plus the table's
            uncertainty on the basin's oil and gas emissions [A: the production is taken as known]. "us" is the 12 basins
            together (1.6%, 70% of onshore U.S. oil and gas production in 2023).
  transmission  Alvarez et al. 2018, Table 1: transmission and storage 1.8 (+0.35/-0.22) Tg of the U.S. supply chain's 13 Tg in
            2015, which was 2.3% of gross gas production: 0.32% (0.28-0.38%) [A: 2015's, added to 2023's basins; MethaneAIR's
            areas hold some transmission compressors, so a little may count twice].
  Leaked methane per MMBtu delivered is L / (1 - L) of the delivered gas's methane [A: all methane not lost is delivered,
  lease fuel and flaring aside], and that methane is ``CH4_KG_PER_MMBTU``: the methane in pipeline gas whose heating
  value and carbon are 40 CFR 98 Table C-1's (1.026 MMBtu per Mcf, 53.06 kg CO2 per MMBtu), taken as methane, ethane and
  inerts [A], so this closes on the same carbon the stacks do (waterledger_models.air).

Water. The water used to hydraulically fracture new wells per unit of the energy they produce (``WATER``, liters per GJ of
oil and gas), by play: Raimi 2020, Table 1, from Kondash et al. 2018's water volumes and EIA's new-well production, 2012
to 2016. Central is 2016; low and high the least and most of 2012-2016 (Bakken's from 2011). A basin without a play takes
the six plays together ("cumulative"). The intensity is over new wells' production in the year, so it overstates the water
over a well's life, which keeps producing [A: an upper bound on that]. Water to process gas and test pipelines is left out.
The water is used in the supply basin, not the campus's.
"""
from __future__ import annotations

import csv

MMBTU_GJ = 1.055056
MMBTU_PER_MWH = 3.412142
CASES = ("low", "central", "high")

# MacKay et al. 2026, Table 3: gas-normalized oil and gas methane loss (%), and the uncertainty of the basin's oil and gas
# methane emissions (+/- %)
LOSS_TABLE = {"anadarko": (1.4, 46), "appalachian": (0.9, 47), "arkoma_fayetteville": (3.1, 57), "bakken": (2.1, 78),
              "barnett": (1.6, 60), "denver_julesburg": (1.3, 40), "eagle_ford": (2.0, 36), "greater_green_river": (5.2, 27),
              "haynesville": (0.9, 28), "permian": (2.4, 34), "piceance": (7.9, 44), "uinta": (7.7, 50), "us": (1.6, 16)}
LOSS = {b: (c * (1 - u / 100) / 100, c / 100, c * (1 + u / 100) / 100) for b, (c, u) in LOSS_TABLE.items()}
BASINS = tuple(LOSS)
# Alvarez et al. 2018, Table 1: transmission and storage, Tg CH4 in 2015, of 13 Tg at 2.3% of gross production
TRANSMISSION = tuple(0.023 * tg / 13.0 for tg in (1.8 - 0.22, 1.8, 1.8 + 0.35))

# Raimi 2020, Table 1: water per GJ of new-well oil and gas production, liters (2011 Bakken only)
_RAIMI = {"haynesville": (8.0, 9.4, 8.7, 10.7, 9.7), "marcellus": (23.3, 16.7, 10.4, 10.5, 6.1),
          "permian": (2.4, 3.2, 4.5, 15.2, 22.9), "niobrara": (11.7, 7.8, 15.0, 17.4, 20.5),
          "eagle_ford": (16.7, 14.8, 12.4, 14.2, 13.5), "bakken": (9.1, 9.3, 9.5, 11.3, 12.9, 16.3),
          "cumulative": (12.8, 11.5, 10.2, 13.5, 15.3)}
WATER = {p: (min(v), v[-1], max(v)) for p, v in _RAIMI.items()}
PLAY = {"appalachian": "marcellus", "haynesville": "haynesville", "permian": "permian", "denver_julesburg": "niobrara",
        "eagle_ford": "eagle_ford", "bakken": "bakken"}


def _ch4_per_mmbtu() -> float:
    """kg of methane in an MMBtu of pipeline gas with 40 CFR 98 Table C-1's heating value and carbon, as methane, ethane and
    inerts: carbon per mole (from the CO2) and heating value per mole (GPA 2145: 1010.0 and 1769.7 Btu/scf, 60 F) fix the
    methane and ethane fractions."""
    hhv = 1026.0                          # Btu per scf (Table C-1: 1.026e-3 MMBtu/scf)
    mol_scf = 453.59237 / 379.48          # mol per scf at 60 F and 14.696 psia (Part 98's standard conditions)
    carbon = 53.06e-3 * hhv / 44.0095 / mol_scf    # mol C per mol gas: g CO2 per scf (53.06 kg/MMBtu x Btu/scf), per mol
    # x + 2y = carbon; 1010.0 x + 1769.7 y = hhv
    y = (hhv - 1010.0 * carbon) / (1769.7 - 2 * 1010.0)
    x = carbon - 2 * y
    return x * mol_scf * 16.0425 / 1000.0 / (hhv / 1e6)


CH4_KG_PER_MMBTU = _ch4_per_mmbtu()


def _mix(supply) -> dict[str, float]:
    mix = {supply: 1.0} if isinstance(supply, str) else {str(k): float(v) for k, v in dict(supply).items()}
    bad = sorted(set(mix) - set(BASINS))
    if bad:
        raise ValueError(f"unknown gas supply basins {bad}: one of {', '.join(BASINS)}")
    if any(v < 0 for v in mix.values()) or abs(sum(mix.values()) - 1.0) > 1e-9:
        raise ValueError(f"gas supply shares are 0 or more and add to 1; got {mix}")
    return mix


def factors(supply="us", case: str = "central") -> dict:
    """Upstream methane (kg) and water (m3) per MMBtu of gas delivered, from a supply basin or a mix of them
    ({basin: share}), for one case: low, central or high (methane and water together)."""
    if case not in CASES:
        raise ValueError(f"case is one of {CASES}, not {case!r}")
    i = CASES.index(case)
    mix = _mix(supply)
    loss = sum(s * LOSS[b][i] for b, s in mix.items()) + TRANSMISSION[i]
    water = sum(s * WATER[PLAY.get(b, "cumulative")][i] for b, s in mix.items())
    return {"loss_fraction": loss, "methane_kg_per_mmbtu": loss / (1.0 - loss) * CH4_KG_PER_MMBTU,
            "water_m3_per_mmbtu": water * MMBTU_GJ / 1000.0}


def supply_water(mmbtu, supply="us", case: str = "central"):
    """m3 of water used to produce `mmbtu` of gas delivered (HHV), from a supply basin or a mix, for one case: the same factor for a campus's own gas
    plant and the grid's gas plants (design 0014, decision 11 as revised Dec 28, 2026). The water is used in the supply basin, not the user's."""
    return mmbtu * factors(supply, case)["water_m3_per_mmbtu"]


GAS_CARRIERS = ("gas", "CCGT", "OCGT")


def by_generator(path, supply="us", case: str = "central", carriers=GAS_CARRIERS, supplies: dict | None = None) -> list[dict]:
    """Each gas generator's upstream methane (t) and water (m3) by day, from Basin Ledger's ``grid_generators.csv`` (its
    ``fuel_mmbtu``): ``supply`` for every generator, or ``supplies`` {generator: basin or mix} for some."""
    rows = []
    cache = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["carrier"] not in carriers:
                continue
            s = (supplies or {}).get(r["generator"], supply)
            key = repr(s)
            if key not in cache:
                cache[key] = factors(s, case)
            k = cache[key]
            mmbtu = float(r["fuel_mmbtu"])
            rows.append({"day": int(r["day"]), "date": r["date"], "generator": r["generator"], "carrier": r["carrier"],
                         "fuel_mmbtu": mmbtu, "upstream_methane_t": mmbtu * k["methane_kg_per_mmbtu"] / 1000.0,
                         "upstream_water_m3": mmbtu * k["water_m3_per_mmbtu"]})
    return rows
