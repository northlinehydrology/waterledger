"""The thermal plant's balance at its design point beside the published factors tier 1 has used (design 0026; Andrew, Dec 3: the balance wins
over the published factors, so nothing is solved to meet them and the comparison is reported instead).

Output: tier1_comparison.csv here, and the table printed. A test (tests/test_thermal_plant.py) holds the plant to the CSV, so any change on
either side shows.

The balance: thermal.physics at its design point (ISO air, 15 C / 60%; intake water 15 C; wind 10 mph; full load), on the fleet's 2024
operating heat rates (fleet_heat_rates.py) and the sourced physics with no term solved. The factor: Macknick et al. 2012's median for the
technology and cooling (docs/methods/power_water/states.py, MK). Gap = balance / factor - 1.
"""
import csv
import os

from waterledger_models.thermal import physics as tp

H = os.path.dirname(os.path.abspath(__file__))

# The likely reason for each gap, by cooling and the factor's row (design 0026 has the evidence)
REASON = {
    ("tower", "coal"): "Factor within the heat (a latent share of 0.94 would meet it) but above Macknick's own subcritical (479) and supercritical "
                       "(493) rows; the generic row mixes sources that count FGD and other water inconsistently (Macknick p. 4). Withdrawal: "
                       "the fleet runs lower cycles than 4.5",
    ("tower", "gas_steam"): "Factor beyond the heat: 826 needs a latent share of 1.24 at ISO, more evaporation than the condenser heat drives "
                            "at the fleet heat rate; a small sample of old units in Macknick's sources. Withdrawal: lower cycles",
    ("tower", "nuclear"): "Within the heat: the factor needs a latent share of 0.88, warmer or drier than ISO (the fleet's summer-weighted, "
                          "southern towers); inside Macknick's range 581-845. Withdrawal: lower cycles",
    ("tower", "ngcc"): "Agrees within 10%",
    ("once", "any"): "Balance above: USGS's forced evaporation downstream at 15 C and 10 mph; plant reports, the factor's source, often leave out "
                     "or underestimate downstream evaporation (Macknick's range 100-400). Withdrawal: a 10 K design rise [A]",
    ("pond", "any"): "Balance below: the plant books only the evaporation its heat drives; the factor counts the pond's natural evaporation too "
                     "(design 0024, Andrew Nov 26). Withdrawal: the balance's is makeup; the factor mixes plants reporting makeup with plants "
                     "reporting circulation through the pond (Macknick's range 300-24,000)",
    ("dry", "any"): "The factor's 2 gal/MWh is Macknick's NGCC dry row, which tier 1 copies to steam [A]; the balance carries no cooling water, "
                    "and coal's 66.7 gal/MWh of scrubber and boiler water (NETL B11A)",
}
OIL_CC = "; oil combined cycles take the gas row in tier 1, and the balance's oil heat rate (8,638) rests on 1.4 TWh"


def reason(t, f, c):
    key = tp.tier1_key(t, f, c)
    kind = key[0]
    r = REASON.get((key[1], kind)) or REASON[(key[1], "any")]
    return r + (OIL_CC if (t, f) == ("cc", "oil") else "")


def main():
    rows = tp.tier1_comparison()
    cols = ["technology", "fuel", "cooling", "consumed", "tier1_consumed", "consumed_gap", "withdrawn", "tier1_withdrawn", "withdrawn_gap",
            "circulation", "share", "reason"]
    with open(os.path.join(H, "tier1_comparison.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        for r in rows:
            w.writerow({**{k: r[k] for k in ("technology", "fuel", "cooling")},
                        **{k: round(r[k]) for k in ("consumed", "tier1_consumed", "withdrawn", "tier1_withdrawn", "circulation")},
                        "consumed_gap": round(r["consumed_gap"], 3), "withdrawn_gap": round(r["withdrawn_gap"], 3), "share": round(r["share"], 3),
                        "reason": reason(r["technology"], r["fuel"], r["cooling"])})
            print(f"{r['technology']:6s} {r['fuel']:8s} {r['cooling']:13s} {r['consumed']:6.0f} {r['tier1_consumed']:6.0f} {r['consumed_gap']:+6.0%}"
                  f"   {r['withdrawn']:7.0f} {r['tier1_withdrawn']:7.0f} {r['withdrawn_gap']:+6.0%}")


if __name__ == "__main__":
    main()
