"""Power supply plans in dated phases at a place (design 0030, part D): est.supply_phases, such as a gas bridge until the grid connection, judged
on its years rather than on the worse of its phases.

A plan (waterledger_models.supply.phases.Phased, or phases.bridge()) is cut into segments with one supply phase and one load multiplier each
(phases.segments). Each phase is sized once at the highest load it carries, a plant kept after a bridge keeps its units, and every distinct
(phase, load) runs as a 0014 scenario in one est.supply call, so every phase is on the same weather and draws. A one-phase plan at the site's
own load is today's est.supply to the bit (tests/test_supply_phases.py).

What each segment's year carries (UNITS): the water of the supply (the gas plant's and the panels' on the campus's own source or system,
`local_`; the grid's at the place's balancing authority on its average and marginal mix, `grid_`), the gas plant's fuel and net electricity,
unserved MWh, and the gas plant's stack emissions by species (waterledger_models.air on its fuel, at its technology's default controls and
its NOx combustion setting), and the water used to produce the gas burned, at the gas plant and at the grid's plants (`gas_supply_water_mg`,
`grid_gas_supply_water_mg` and `grid_marginal_gas_supply_water_mg`: in the supply basin, not the site's; design 0014, decision 11 as revised Dec 28,
2026). Emissions are linear in fuel (or, for fuel cells, in output), so each percentile's tons are the fuel's percentile
draw's. Air at the grid's plants is not in a segment's year yet: it joins with design 0030, part E.
"""
from waterledger.estimate import PhasedSupplyEstimate, Range, SupplyPhase, SupplySegment, SupplyYear

DAYS_A_YEAR = 365.25
HOURS_A_YEAR = 8766.0
MMBTU_PER_MWH = 3.412142
UNITS = {"local_withdrawn_mg": "million gallons", "local_consumed_mg": "million gallons",
         "grid_withdrawn_mg": "million gallons", "grid_consumed_mg": "million gallons",
         "grid_marginal_withdrawn_mg": "million gallons", "grid_marginal_consumed_mg": "million gallons",
         "gas_fuel_mmbtu": "MMBtu (HHV)", "gas_served_mwh": "MWh", "unserved_mwh": "MWh",
         "gas_supply_water_mg": "million gallons", "grid_gas_supply_water_mg": "million gallons",
         "grid_marginal_gas_supply_water_mg": "million gallons"}
GRID_KEYS = {"grid_withdrawn_mg": "withdrawn", "grid_consumed_mg": "consumed", "grid_marginal_withdrawn_mg": "marginal_withdrawn",
             "grid_marginal_consumed_mg": "marginal_consumed"}
ZERO = Range(p10=0.0, p50=0.0, p90=0.0)
Q = ("p10", "p50", "p90")


def _scale(r, x):
    return Range(p10=r.p10 * x, p50=r.p50 * x, p90=r.p90 * x)


def _add(a, b):
    return Range(p10=a.p10 + b.p10, p50=a.p50 + b.p50, p90=a.p90 + b.p90)


def _air(gas, fuel, served):
    """Tons (metric) a year of each species from the gas plant's average fuel and output, MW, at each percentile (supply.gas_air_t)."""
    from waterledger.supply import gas_air_t
    return {f"gas_{k}_t": v for k, v in gas_air_t(gas, fuel, served).items()}


def annual(sse, species):
    """A segment's year from its 0014 results: ({key: Range}, keys unknown there). Grid water is unknown where the residual is the grid and the
    balancing authority has no hourly table (est.supply's note); zero where the grid serves nothing."""
    out, unknown = {}, set()
    out["local_withdrawn_mg"] = _scale(sse.local_withdrawn, DAYS_A_YEAR)
    out["local_consumed_mg"] = _scale(sse.local_consumed, DAYS_A_YEAR)
    g = sse.grid_water
    for key, attr in GRID_KEYS.items():
        if g is not None:
            out[key] = _scale(getattr(g, attr), DAYS_A_YEAR)
        elif sse.residual == "grid":
            unknown.add(key)
        else:
            out[key] = ZERO
    if sse.gas and sse.gas_fuel_mw is not None:
        out["gas_fuel_mmbtu"] = _scale(sse.gas_fuel_mw, HOURS_A_YEAR * MMBTU_PER_MWH)
        out["gas_served_mwh"] = _scale(sse.gas_served_mw, HOURS_A_YEAR)
        out.update(_air(sse.gas, sse.gas_fuel_mw, sse.gas_served_mw))
    else:
        out["gas_fuel_mmbtu"] = out["gas_served_mwh"] = ZERO
        out.update({f"gas_{k}_t": ZERO for k in species})
    out["gas_supply_water_mg"] = sse.gas_supply_water.consumed_annual_mg if sse.gas_supply_water is not None else ZERO
    gg = sse.grid_gas_supply_water
    for key, part in (("grid_gas_supply_water_mg", "average"), ("grid_marginal_gas_supply_water_mg", "marginal")):
        if gg is not None:
            out[key] = getattr(gg, part).consumed_annual_mg
        elif sse.residual == "grid":
            unknown.add(key)
        else:
            out[key] = ZERO
    out["unserved_mwh"] = sse.unserved_mwh_annual
    return out, unknown


def _sum(parts, keys):
    """Σ annual x years over parts [(annual, unknown, years)], in order, for the keys known in every part."""
    bad = set().union(*(u for _, u, _ in parts)) if parts else set()
    out = {}
    for k in keys:
        if k in bad:
            continue
        tot = ZERO
        for a, _, yrs in parts:
            tot = _add(tot, _scale(a[k], yrs))
        out[k] = tot
    return out


def estimate_phased_supply(est, plan, n=400, seed=7, storm_years=None):
    """PhasedSupplyEstimate for an estimate's site and a phased plan (waterledger_models.supply.phases.Phased)."""
    from waterledger import supply as SP
    from waterledger_models import air
    from waterledger_models.datacenter import cooling
    from waterledger_models.supply import phases as P
    from waterledger_models.supply import scenario as S
    site, f = est.site, est.site.facility
    if f.kind != "data_center":
        raise NotImplementedError("supply scenarios at a place run for data centers so far; other facility types are still to come")
    if f.cooling == "lake":
        raise ValueError("Lake-source cooling does not depend on air weather; supply scenarios at a place need it")
    segs = P.segments(plan, f.it_mw)
    to_size, carries = P.sizing_scenarios(plan, segs)
    sized = {}
    if to_size:
        _, times, t, rh, wx, _ = SP.place_weather(site.place)
        model = cooling._CoolingRuns(n, seed, f.it_mw, cooling.HOUR_BLOCK, f.plant, True)
        got = S.size(model, times, t, rh, {str(k): sc for k, sc in to_size.items()}, f.cooling, wx, site.place.lat, site.place.lon)
        sized = {k: got[str(k)] for k in to_size}
        for k, root in carries.items():                  # the same plant, kept as built
            if k in sized and root in sized:
                sized[k].gas.units = sized[root].gas.units
                sized[k].gas.unit_mw = sized[root].gas.unit_mw
    runs, key_of = {}, {}
    for i, s in enumerate(segs):
        if s.multiplier > 0:
            key = (s.phase, s.multiplier)
            if key not in key_of:
                key_of[key] = f"p{s.phase + 1}_x{len(key_of)}"
                runs[key_of[key]] = P.fixed(sized[s.phase], s.multiplier)
    res = SP.estimate_supply(est, runs, n=n, seed=seed, storm_years=storm_years) if runs else {}
    species = air.SPECIES if any(sc.gas is not None for _, sc in plan.phases) else ()
    keys = list(UNITS) + [f"gas_{k}_t" for k in species]
    names = plan.names
    per, out_segs, notes = [], [], []
    for s in segs:
        sse = res[key_of[(s.phase, s.multiplier)]] if s.multiplier > 0 else None
        if sse is None:
            a, u = {k: ZERO for k in keys}, set()
        else:
            a, u = annual(sse, species)
            notes += [x for x in sse.notes if x not in notes]
        per.append((a, u, s.years))
        out_segs.append(SupplySegment(phase=names[s.phase], start=s.start.isoformat(), end=s.end.isoformat(), years=s.years,
                                      load_multiplier=s.multiplier, annual={k: a[k] for k in keys if k in a}, scenario=sse))
    unknown = sorted(set().union(*(u for _, u, _ in per)))
    if unknown:
        notes.append(f"Not in the totals: {', '.join(unknown)}, unknown in a segment with the grid as its residual and no hourly grid water.")

    def year_rows(only=None):
        rows = []
        for year, parts in P.by_year(segs):
            parts = [(i, y) for i, y in parts if only is None or segs[i].phase == only]
            if not parts:
                continue
            got = _sum([(per[i][0], per[i][1], y) for i, y in parts], keys)
            ph = list(dict.fromkeys(names[segs[i].phase] for i, _ in parts))
            rows.append(SupplyYear(year=year, years=sum(y for _, y in parts), phases=ph, values=got))
        return rows

    phases_out = []
    for k, (start, sc) in enumerate(plan.phases):
        mine = [i for i, s in enumerate(segs) if s.phase == k]
        if not mine:
            notes.append(f"{names[k]} starts {start.isoformat()}, after the horizon's end ({plan.end.isoformat()}): not counted.")
            continue
        src = sized.get(k, sc)
        desc = {"residual": src.residual, "pv_mw": src.pv_mw, "wind_mw": src.wind_mw, "gas": dict(vars(src.gas)) if src.gas else None,
                "sized_at_load_multiplier": src.load_multiplier if k in sized else None}
        phases_out.append(SupplyPhase(name=names[k], start=segs[mine[0]].start.isoformat(), end=segs[mine[-1]].end.isoformat(),
                                      years=sum(segs[i].years for i in mine), plan=desc, by_year=year_rows(k),
                                      totals=_sum([per[i] for i in mine], keys)))
    units = {**UNITS, **{f"gas_{k}_t": "metric tons" for k in species}}
    return PhasedSupplyEstimate(start=plan.start.isoformat(), end=plan.end.isoformat(), horizon_years=plan.horizon_years, phases=phases_out,
                                segments=out_segs, by_year=year_rows(), totals=_sum(per, keys), units=units, notes=notes)
