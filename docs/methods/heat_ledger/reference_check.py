"""Macknick et al. 2012 as a reference check on the thermal plant's balance (Andrew, Dec 4, 2026: tier 1 takes the balance's values everywhere
the balance has the row; Macknick is kept as a reference, never as a source and never fitted to; design 0026).

Outputs here: reference_check.csv (each plant with a tier-1 row, consumed and withdrawn) and reference_check_options.csv (each state's coal and
nuclear plants as a power option), and the tables printed. tests/test_thermal_plant.py holds both: a value outside Macknick's range must carry a
stated reason, or the test fails. Nothing here changes a number.

Like for like. Once-through plants and ponds differ from Macknick's sources in what is counted:
  - once-through: the balance's full value includes the downstream evaporation the return's heat drives (USGS SIR 2013-5188, at 15 C and
    10 mph); the plant-only part leaves it out and is the plant's non-cooling water. Macknick's sources are plant reports and engineering
    estimates of the plant's own use.
  - ponds: the balance books the forced evaporation its heat drives; the pond's natural evaporation needs the pond's own area, so tier 1
    keeps Macknick's median for ponds (which counts natural evaporation, as Water Ledger's ponds do: design 0024, Andrew Nov 26). The
    balance's forced evaporation is the plant-only part.
The plant-only part is compared with Macknick's range; the full value (what tier 1 uses, Macknick's median for ponds) is reported beside it.

Options: each state's coal and nuclear option (packages/waterledger-data/.../state_fuel_water_2024.csv, docs/methods/power_water/fuels.py) is
its plants' generation-weighted mix of the cooling rows. Macknick's range for it is the same mix of Macknick's rows. A mix can only fall
outside where one of its rows does, so an option outside carries the reasons of the rows that put it there.

    uv run python docs/methods/heat_ledger/reference_check.py
"""
import csv
import os

from waterledger_models.thermal import physics as tp

H = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(H, '..', '..', '..'))
OPTIONS = os.path.join(ROOT, 'packages', 'waterledger-data', 'src', 'waterledger_data', 'tables', 'state_fuel_water_2024.csv')

_ONCE = ("Plant-only is the plant's non-cooling water alone ({p}): a once-through plant evaporates its cooling water downstream, on the return's "
         "heat. Macknick's once-through rows are plant reports and engineering estimates that count part of that downstream evaporation, at "
         "less than USGS's forced evaporation (15 C, 10 mph): so like for like the plant sits below the range, and the full value (what tier 1 "
         "uses){full}")
_POND = ("Plant-only is the forced evaporation the plant's heat drives. Macknick's pond rows count the pond's natural evaporation too ({n}), "
         "as Water Ledger's ponds do (design 0024, Andrew Nov 26); tier 1 keeps Macknick's median for ponds, since the natural part needs each "
         "pond's own area")
_TOWER_GAS = ("Macknick's {n} gas steam tower sources are older units; at the fleet's 2024 operating heat rate ({hr:,} Btu/kWh) the condenser "
              "heat evaporates {v:.0f} at ISO air, and all of it ({lim:.0f}) is about Macknick's minimum; the median ({med:.0f}) is beyond the heat "
              "(design 0026). The fleet's summer-weighted weather raises the balance's annual value toward the range")
_TOWER_W = ("Tower withdrawal is evaporation, drift and blowdown at 4.5 cycles of concentration [A]: not energy-limited, so this gap rests on the "
            "assumed cycles. Macknick's medians imply about {coc:.1f} cycles; with the lower consumption above, the balance withdraws less")

# One reason for each (technology, fuel, cooling, quantity) whose balance value is outside Macknick's range. Keys are explicit: a value that
# moves outside with no reason here leaves the CSV's reason empty, and the test fails.
REASON = {
    ("steam", "coal", "once_through", "consumed"): _ONCE.format(p="scrubber and boiler water, 66.7 gal/MWh, NETL B11A",
                                                                full=", 411, is above it"),
    ("steam", "gas", "once_through", "consumed"): _ONCE.format(p="none", full=", 347, is above it"),
    ("steam", "oil", "once_through", "consumed"): _ONCE.format(p="none", full=", 385, is above it; oil steam takes Macknick's gas steam row [A]"),
    ("steam", "nuclear", "once_through", "consumed"): _ONCE.format(p="none", full=", 399, is just inside it"),
    ("cc", "gas", "once_through", "consumed"): _ONCE.format(p="none", full=", 150, is above it (Macknick's three sources top out at 100)"),
    ("cc", "oil", "once_through", "consumed"): _ONCE.format(p="none", full=", 223, is above it; oil combined cycles take Macknick's NGCC row [A] "
                                                                          "and burn 20% more per MWh (8,638 Btu/kWh, on 1.4 TWh)"),
    ("cc", "oil", "once_through", "withdrawn"): ("Withdrawal at a 10 K design rise [A] carries the condenser heat; oil combined cycles burn 8,638 "
                                                 "Btu/kWh (on 1.4 TWh) against gas's 7,168, so their condenser heat is about half again gas's. "
                                                 "Macknick has only natural gas combined cycles, which tier 1 applies to oil [A]"),
    ("steam", "gas", "tower", "consumed"): None,      # filled below (numbers from the plant)
    ("steam", "oil", "tower", "consumed"): None,
    ("steam", "gas", "tower", "withdrawn"): _TOWER_W.format(coc=3.2),
    ("steam", "oil", "tower", "withdrawn"): _TOWER_W.format(coc=3.2) + "; oil steam takes Macknick's gas steam row [A]",
    ("steam", "nuclear", "tower", "consumed"): ("2% below Macknick's minimum: ISO air (15 C, 60%) is cooler and wetter than the weather the fleet's "
                                                "towers run in (summer-weighted, more of them in the South); the median needs a latent share of "
                                                "0.88, the hottest, driest U.S. annual climate's"),
    ("steam", "nuclear", "tower", "withdrawn"): _TOWER_W.format(coc=2.6),
    ("cc", "oil", "tower", "consumed"): ("Oil combined cycles burn 8,638 Btu/kWh (on 1.4 TWh), 20% above gas's 7,168, so more condenser heat; "
                                         "Macknick has only natural gas combined cycles, which tier 1 applies to oil [A]. Gas combined cycles "
                                         "(213) are inside"),
    ("cc", "oil", "tower", "withdrawn"): ("As for consumption, at 4.5 cycles of concentration [A]; Macknick has only natural gas combined cycles. "
                                          "Gas combined cycles (271) are inside"),
    ("steam", "nuclear", "pond", "consumed"): _POND.format(n="two sources"),
    ("cc", "gas", "pond", "consumed"): _POND.format(n="one source"),
    ("cc", "oil", "pond", "consumed"): _POND.format(n="one source, natural gas; tier 1 applies it to oil [A]"),
    ("cc", "gas", "pond", "withdrawn"): ("The balance's pond withdrawal is makeup (evaporation and blowdown); Macknick's single NGCC pond source "
                                         "reports the circulation through the pond (design 0026). Tier 1 keeps Macknick's median for ponds"),
    ("cc", "oil", "pond", "withdrawn"): ("The balance's pond withdrawal is makeup (evaporation and blowdown); Macknick's single NGCC pond source "
                                         "reports the circulation through the pond (design 0026); tier 1 applies it to oil [A]"),
    ("steam", "coal", "dry", "consumed"): ("Macknick has no dry row for coal; tier 1 copies the NGCC dry row [A]. The balance's 66.7 is the coal "
                                           "plant's scrubber and boiler water (NETL B11A), which a dry-cooled coal plant still uses"),
    ("steam", "coal", "dry", "withdrawn"): ("Macknick has no dry row for coal; tier 1 copies the NGCC dry row [A]. The balance's 66.7 is the coal "
                                            "plant's scrubber and boiler water (NETL B11A), withdrawn as it is consumed"),
}


def _tower_gas(fuel):
    p = tp.parameters("steam", fuel, "tower", 500.0)
    lo, med, _ = tp.MACKNICK[("gas_steam", "tower")][0]
    r = _TOWER_GAS.format(n=4, hr=int(tp.HEAT_RATE[("steam", fuel)]), v=tp.design_water(p)["consumed"], lim=tp.heat_limit(p), med=med)
    return r + ("" if fuel == "gas" else "; oil steam takes Macknick's gas steam row [A]")


REASON[("steam", "gas", "tower", "consumed")] = _tower_gas("gas")
REASON[("steam", "oil", "tower", "consumed")] = _tower_gas("oil")

COOL = {"once": "once_through", "tower": "tower", "pond": "pond", "dry": "dry"}


def reason(r):
    if r["position"] == "inside" and (r["full_position"] == "inside" or r["cooling"] == "pond"):
        return ""
    return REASON.get((r["technology"], r["fuel"], r["cooling"], r["quantity"])) or ""


def plants():
    out = []
    for r in tp.reference_check():
        out.append({**r, "reason": reason(r)})
    return out


def options(rows):
    """Each state's coal and nuclear option against the same mix of Macknick's rows."""
    by = {(r["fuel"], r["cooling"], r["quantity"]): r for r in rows if r["technology"] == "steam"}
    out = []
    for o in csv.DictReader(open(OPTIONS, encoding="utf-8")):
        share = {c: float(o[f"share_{c}"]) for c in COOL}
        for q in ("consumed", "withdrawn"):
            parts = {c: by[(o["fuel"], COOL[c], q)] for c, s in share.items() if s > 0}
            mix = lambda k: sum(share[c] * parts[c][k] for c in parts)     # noqa: E731
            only, lo, med, hi = mix("plant_only"), mix("mk_min"), mix("mk_median"), mix("mk_max")
            pos = tp._position(only, lo, hi)
            causes = [c for c in parts if parts[c]["position"] != "inside"]
            why = "" if pos == "inside" else "; ".join(f"{c} ({share[c]:.0%} of generation): {parts[c]['position']}, {parts[c]['reason']}"
                                                         for c in causes if parts[c]["reason"])
            out.append({"state": o["state"], "fuel": o["fuel"], "quantity": q, **{f"share_{c}": share[c] for c in COOL},
                        "tier1": float(o[f"{q}_gal_mwh"]), "plant_only": only, "mk_min": lo, "mk_median": med, "mk_max": hi, "position": pos,
                        "gap": only / med - 1.0 if med else 0.0, "reason": why})
    return out


PLANT_COLS = ["technology", "fuel", "cooling", "macknick_row", "quantity", "full", "plant_only", "tier1", "mk_min", "mk_median", "mk_max",
              "position", "full_position", "gap", "reason"]
OPTION_COLS = ["state", "fuel", "quantity", "share_once", "share_tower", "share_pond", "share_dry", "tier1", "plant_only", "mk_min", "mk_median",
               "mk_max", "position", "gap", "reason"]


def _write(name, cols, rows):
    with open(os.path.join(H, name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(r[k], 3) if k == "gap" else round(r[k], 1) if isinstance(r[k], float) else r[k]) for k in cols})


def main():
    p = plants()
    o = options(p)
    _write("reference_check.csv", PLANT_COLS, p)
    _write("reference_check_options.csv", OPTION_COLS, o)
    for r in p:
        print(f"{r['technology']:5s} {r['fuel']:8s} {r['cooling']:13s} {r['quantity']:9s} full {r['full']:8.0f} plant-only {r['plant_only']:8.0f}"
              f"  Macknick {r['mk_min']:.0f}-{r['mk_median']:.0f}-{r['mk_max']:.0f}  {r['position']:6s} {r['gap']:+.0%}"
              f"{'  NO REASON' if r['position'] != 'inside' and not r['reason'] else ''}")
    out = [r for r in o if r["position"] != "inside"]
    print(f"\noptions outside Macknick's mixed range: {len(out)} of {len(o)}")
    for r in out:
        print(f"  {r['state']} {r['fuel']:8s} {r['quantity']:9s} plant-only {r['plant_only']:7.0f}  Macknick {r['mk_min']:.0f}-{r['mk_max']:.0f}  "
              f"{r['position']}{'  NO REASON' if not r['reason'] else ''}")


if __name__ == "__main__":
    main()
