"""Cooling-reservoir plants' consumption on one basis: the plant's forced evaporation plus, where the reservoir was built to cool the plant,
its natural evaporation, as design 0024 counts a pond (Andrew, Nov 26, 2026: "Count all"; Dec 29, 2026: natural evaporation only for
reservoirs built for cooling, and never as marginal), in every state.

Why. EIA-923's pond plants don't report on one basis. Some report only the evaporation their heat adds (Comanche Peak, 326 gal/MWh in 2024),
others the reservoir's whole evaporation (South Texas Project, 1,031). states.py kept each plant's report and doesn't check ponds against
their heat, so a state's pond water mixed the two.

    WL_POWER_WORK=<work> uv run python docs/methods/power_water/pond_basis.py        # after states.py; then states.py again, and the rest

Inputs (read-only, in $WL_POWER_WORK as for states.py):
  out/plants_2024.csv          states.py's plants: reported 2024 water, cooled generation, technology, cooling class, operating heat rate
  detail_all.pkl               EIA's 2024 cooling water detail (states.py caches it): each plant's cooled generation by month
  dl/eia860/x/2___Plant_Y2024.xlsx            each plant's latitude and longitude (EIA-860 2024)
  dl/eia860/x/3_1_Generator_Y2024.xlsx        nameplate capacity by generator (EIA-860 2024, Operable)
  dl/eia860/x/6_2_EnviroEquip_Y2024.xlsx      Cooling: pond surface area (acres) and volume (acre-feet) by cooling system (EIA-860 2024)
  era5_pond_2024/<cell>.npz    fetched here on first use: ERA5 hourly weather for 2024 at each plant's cell, from Open-Meteo's open copy
                               (waterledger_data.era5's source and cell rule; CC-BY 4.0; era5.CITATION and era5.ATTRIBUTION)
  pond_reservoirs.csv          beside this script: each reservoir's water body, who built it and for what, and whether it was built to cool the
                               plant (built_for_cooling), with a source per row and [A] on the judgement calls
Output: pond_basis_2024.csv beside this script, one row per pond-class plant; states.py reads it.

Method, the same in every state ([A] marks an assumption)
  reservoir   plants are grouped by the water body they cool on (EIA-860's cooling water source, normalized, within a state; RESERVOIR
              overrides where the review in cooling_water_bodies.csv found otherwise). Its area is the largest pond area any of its
              plants reports to EIA-860 [A: the same reservoir is listed once per cooling system, so areas aren't summed]; its volume the
              largest volume. A reservoir with no reported area takes the counted area below, and a volume at the median depth of the
              ponds that report both [A]. A reservoir in AREA takes its area and volume from the source named there instead
  heat        each plant's condenser heat = net x (heat rate x (1 - stack share) / Btu per kWh - 1 / (1 - auxiliary share)), MWh per MWh,
              from thermal.physics' stack and auxiliary shares for its technology and the plant's own 2024 operating heat rate where it is
              within 0.7-2.5 times the fleet's (states.HR_RANGE), else the fleet's (thermal.physics.HEAT_RATE). Net is its cooled
              generation by month (EIA's detail file), spread evenly over the month's hours [A]. All of it goes into the reservoir, also
              at the few plants that report a tower beside the pond (types RC,RI or OC,RI) [A]
  weather     ERA5 2024, hourly, at the cell waterledger_data.era5.cell picks for the plant (the first plant's, for a shared reservoir):
              2 m temperature and dew point, shortwave down, 10 m wind, precipitation, mean sea level pressure taken to the cell's
              elevation (the copy stores it in Pa), and total cloud cover. ERA5's longwave down is not in the open copy, so it is the air's: Brutsaert's (1975)
              clear-sky emissivity, 1.24 (e/T)^(1/7), raised with cloud as Crawford and Duchon (1999) do, c + (1 - c) x clear [A]
  pond        waterledger_models.ponds.physics.step, hourly, on the reservoir's area and volume with the plants' heat; its shadow pond
              (no plant heat, the same weather and size) gives the natural evaporation. 2024 is run twice and the second pass kept, so
              the pond starts the year warm [A]. Forced = total - natural; both are split among a reservoir's plants by their heat
  purpose     natural evaporation is counted only where the reservoir was built to cool the plant (pond_reservoirs.csv, built_for_cooling;
              Andrew, Dec 29, 2026). A city or water district's supply lake, a Corps lake, a river authority's hydro lake or a natural lake that
              a plant also cools on would evaporate without the plant, so the plant is charged its forced evaporation only. A lake its owner
              built for the plant's cooling beside hydro or pumped storage (Lake Norman, Lake Keowee, Monticello) is counted [A]
  counted     where it is counted, the natural evaporation of the reservoir's area up to the area its plants' heat needs: k acres per MW of their average 2024
              load (cooled generation over the year's hours), k the upper quartile of acres per nameplate MW over the reservoirs whose
              plants ran at a capacity factor of at least 0.5 (operable steam and combined cycle nameplate, EIA-860), the design case
              [A]. A pond built for a baseload plant counts all of its evaporation (0024); a pond around a steam plant that rarely runs
              counts only the area its heat needs. NAMEPLATE=1 counts by nameplate instead, for comparison
  basis       reported consumption R against the model's forced F and total F + N (N the natural evaporation of the reservoir's whole
              area, the plant's share, which is what a plant reporting its total would report), on a log scale:
                x = ln(R / F) / ln((F + N) / F)
              forced    x <= 0.35: forced R, natural the counted natural evaporation
              total     x >= 0.65: forced R - N, natural the counted (R where the whole area is counted)
              unclear   between: R as reported [A: kept, since it may be either; listed for review]
              close     (F + N) / F < 1.25, too close to tell [A]: R as reported
              filled    no consumption reported, or R above 1.5 x (F + N) [A]: the model's F, natural the counted (the balance, as
                        design 0026 has it for towers, in place of Macknick et al.'s pond medians)
              idle      no cooled generation in 2024: R as reported, all forced
              A report kept as reported (unclear, close) is split as forced up to the model's F and natural for the rest, up to the
              counted natural evaporation [A], so its natural part is what can't be the plant's heat
  columns     adjusted_forced_mg + adjusted_natural_mg = adjusted_cons_mg. states.py carries the natural part through, and the grid's
              marginal water leaves it out (it doesn't scale with MWh)
  tolerance   0.35 and 0.65 [A] split the log distance between the two bases in thirds-ish, so a plant within about a third of either is
              taken as reporting it
"""
import math
import os
import re

import numpy as np
import pandas as pd

from waterledger_data import era5
from waterledger_models.ponds import physics as PP
from waterledger_models.thermal import physics as TP

H = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get('WL_POWER_WORK', os.path.join(H, 'work'))
X860 = os.path.join(D, 'dl', 'eia860', 'x')
OUT = os.path.join(H, 'pond_basis_2024.csv')
WEATHER = os.path.join(D, 'era5_pond_2024')
YEAR = 2024
KWH_BTU = TP.KWH_BTU                    # thermal.physics' Btu per kWh
ACRE_M2, ACRE_FT_M3, M3_GAL = 4046.8564224, 1233.48183754752, 264.172052
VARIABLES = ('temperature_2m', 'dew_point_2m', 'shortwave_radiation', 'wind_u_component_10m', 'wind_v_component_10m', 'precipitation',
             'pressure_msl', 'cloud_cover')
THERMAL = {'coal': ('steam', 'coal'), 'gas_steam': ('steam', 'gas'), 'nuclear': ('steam', 'nuclear'), 'ngcc': ('cc', 'gas'),
           'bio': ('steam', 'coal')}             # [A] a biomass steam plant takes coal steam's shares
STEAM_CC = {'Conventional Steam Coal', 'Natural Gas Steam Turbine', 'Natural Gas Fired Combined Cycle', 'Nuclear', 'Petroleum Coke',
            'Wood/Wood Waste Biomass', 'Other Waste Biomass', 'Municipal Solid Waste', 'Coal Integrated Gasification Combined Cycle',
            'Other Gases', 'All Other', 'Petroleum Liquids'}
X_FORCED, X_TOTAL, CLOSE, ABOVE = 0.35, 0.65, 1.25, 1.5          # [A] the basis rule's tolerances (module docstring)
NAMEPLATE = os.environ.get('NAMEPLATE') == '1'                     # count by nameplate rather than average load (comparison only)
# The review in cooling_water_bodies.csv: Thomas C Ferguson's water body is Lake LBJ, not Lake Fayette as EIA-860 names it
RESERVOIR = {4937: 'lake lbj'}
PURPOSE = os.path.join(H, 'pond_reservoirs.csv')
# A reservoir EIA-860 gives no area for, whose area and volume are on record (acres, acre-feet, source): the counted area stood in before,
# which made Mountain Creek Lake a 155-acre pond
AREA = {'TX:mountain creek lake': (2710.0, 22840.0, 'TWDB reservoir page, conservation pool')}
GEN = ['Net Generation from Steam Turbines (MWh)', 'Net Generation Associated with Single Shaft Combined Cycle Units (MWh)',
       'Net Generation Associated with Combined Cycle Gas Turbines (MWh)']


def water_body(name):
    s = re.sub(r'\(.*?\)', ' ', str(name).lower())
    s = re.sub(r'[^a-z ]', ' ', s)
    s = re.sub(r'\b(reservoir|res|cooling|the)\b', ' ', s)
    return ' '.join(s.split())


def condenser_heat(tech, heat_rate):
    """MWh of condenser heat per MWh net, and the heat rate used (Btu/kWh)."""
    t, f = THERMAL[tech]
    fleet = TP.HEAT_RATE[(t, f)]
    hr = heat_rate if heat_rate == heat_rate and heat_rate and 0.7 <= heat_rate / fleet <= 2.5 else fleet
    stack = TP.STACK_SHARE['cc' if t == 'cc' else f]
    return hr / KWH_BTU * (1.0 - stack) - 1.0 / (1.0 - TP.AUX_SHARE[(t, f)]), hr


def fetch(cells, workers=16):
    """ERA5 2024 hourly at each cell into WEATHER/<cell>.npz (UTC from 2024-01-01T00), once."""
    import fsspec
    from concurrent.futures import ThreadPoolExecutor
    os.makedirs(WEATHER, exist_ok=True)
    todo = sorted(c for c in set(cells) if not os.path.exists(os.path.join(WEATHER, f'{c}.npz')))
    if not todo:
        return
    s = int(np.datetime64(f'{YEAR}-01-01T00', 'h').astype(np.int64))
    e = int(np.datetime64(f'{YEAR + 1}-01-01T00', 'h').astype(np.int64))
    files = [(k, key, t0) for k, key, t0 in era5._files() if k == 'chunk' and t0 < e and t0 + 504 > s]
    fs = fsspec.filesystem('s3', anon=True)
    jobs = [(v, k, key, t0) for v in VARIABLES for k, key, t0 in files]
    print(f'ERA5 {YEAR}: {len(todo)} cells, {len(jobs)} file reads', flush=True)
    with ThreadPoolExecutor(workers) as pool:
        got = list(pool.map(lambda j: (j[0], j[3], era5._read(fs, j[0], j[1], j[2], todo)), jobs))
    for c in todo:
        series = {}
        for var in VARIABLES:
            x = np.full(e - s, np.nan, dtype=np.float32)
            for v, t0, vals in got:
                if v == var:
                    lo, hi = max(t0, s), min(t0 + len(vals[c]), e)
                    if hi > lo:
                        x[lo - s:hi - s] = vals[c][lo - t0:hi - t0]
            series[var] = x
        np.savez_compressed(os.path.join(WEATHER, f'{c}.npz'), start_utc=f'{YEAR}-01-01T00', source=f's3://{era5.OPEN_COPY}',
                            citation=era5.CITATION, attribution=era5.ATTRIBUTION, **series)


def weather(cid):
    """The pond's hourly weather at a cell: dict of arrays (air C, ea hPa, pressure_hpa, sw and lw W m-2, u2 m s-1, rain mm s-1), and the
    hour's month (1-12, UTC)."""
    z = np.load(os.path.join(WEATHER, f'{cid}.npz'))
    v = {k: z[k].astype(float) for k in VARIABLES}
    for k, a in v.items():                       # a missing hour takes the one before it [A]; the open copy has none in 2024 as fetched
        if np.isnan(a).any():
            v[k] = pd.Series(a).ffill().bfill().to_numpy()
    air, td = v['temperature_2m'], v['dew_point_2m']
    ea = 6.112 * np.exp(17.62 * td / (243.12 + td))          # once_through._es, hPa
    tk = air + 273.15
    clear = 1.24 * (ea / tk) ** (1.0 / 7.0)                   # Brutsaert (1975), e in hPa
    c = np.clip(v['cloud_cover'] / 100.0, 0.0, 1.0)
    lw = (c + (1.0 - c) * clear) * PP.SIGMA * tk ** 4         # Crawford and Duchon (1999)
    z_m = max(era5.elevation(cid), 0.0)
    msl = v['pressure_msl'] / 100.0 if np.nanmedian(v['pressure_msl']) > 2000.0 else v['pressure_msl']      # the open copy stores Pa
    pressure = msl * (1.0 - 0.0065 * z_m / 288.15) ** 5.255
    u10 = np.hypot(v['wind_u_component_10m'], v['wind_v_component_10m'])
    hours = np.arange(len(air)).astype('timedelta64[h]') + np.datetime64(f'{YEAR}-01-01T00', 'h')
    month = hours.astype('datetime64[M]').astype(int) % 12 + 1
    return {'air': air, 'ea': ea, 'pressure_hpa': pressure, 'sw': np.maximum(v['shortwave_radiation'], 0.0), 'lw': lw,
            'u2': PP.wind_at_2m(u10, 10.0), 'rain': np.maximum(v['precipitation'], 0.0) / 3600.0}, month


def run_pond(w, month, heat_mw_by_month, area_m2, volume_m3):
    """Hourly pond over the year, twice (the second pass kept): (total evaporation, natural evaporation) in million gallons, and the
    pond's mean and highest temperature (C)."""
    p = dict(PP.POND_PARAMETERS, area_m2=area_m2, volume_m3=volume_m3)
    s = {'volume': volume_m3, 'temperature': float(np.mean(w['air'][:24 * 30])), 'mass': {}}
    n = len(w['air'])
    heat = np.array([heat_mw_by_month.get(int(m), 0.0) for m in range(1, 13)]) * 1e6
    for keep in (False, True):
        ev = nat = 0.0
        temps = []
        for i in range(n):
            wi = {'air': w['air'][i], 'ea': w['ea'][i], 'pressure_hpa': w['pressure_hpa'][i], 'sw': w['sw'][i], 'lw': w['lw'][i],
                  'u2': w['u2'][i], 'rain': w['rain'][i], 'makeup_c': w['air'][i], 'conc': {}}
            s, f = PP.step(s, wi, heat[month[i] - 1], math.inf, 3600.0, p)
            ev += f['evaporation'] * 3600.0
            nat += f['natural_evaporation'] * 3600.0
            if keep:
                temps.append(f['temperature'])
    return ev * M3_GAL / 1e6, nat * M3_GAL / 1e6, float(np.mean(temps)), float(np.max(temps))


def built_for_cooling():
    """{reservoir: True where it was built to cool the plant} from pond_reservoirs.csv."""
    t = pd.read_csv(PURPOSE)
    return {r: bool(b) for r, b in zip(t.reservoir, t.built_for_cooling)}


def classify(r, f, n_full, n_counted, gen):
    """(basis, adjusted forced MG, adjusted natural MG) for reported r, modeled forced f and natural n_full (whole area) and n_counted
    (counted area: 0 where the reservoir wasn't built for cooling), all MG."""
    def kept(basis):
        nat = min(n_counted, max(r - f, 0.0))
        return basis, r - nat, nat
    if gen <= 0:
        return 'idle', r, 0.0
    if r <= 0 or r > ABOVE * (f + n_full):
        return 'filled', f, n_counted
    if f <= 0 or (f + n_full) / f < CLOSE:
        return kept('close')
    x = math.log(r / f) / math.log((f + n_full) / f)
    if x <= X_FORCED:
        return 'forced', r, n_counted
    if x >= X_TOTAL:
        return 'total', max(r - n_full, 0.0), n_counted
    return kept('unclear')


def main():
    plants = pd.read_csv(os.path.join(D, 'out', 'plants_2024.csv'))
    pond = plants[plants.cool == 'pond'].copy()
    loc = pd.read_excel(os.path.join(X860, '2___Plant_Y2024.xlsx'), header=1).set_index('Plant Code')[['Latitude', 'Longitude']]
    g = pd.read_excel(os.path.join(X860, '3_1_Generator_Y2024.xlsx'), sheet_name='Operable', header=1)
    g = g[g['Technology'].isin(STEAM_CC) & g['Status'].isin(['OP', 'SB'])]
    mw = g.groupby('Plant Code')['Nameplate Capacity (MW)'].sum()
    c = pd.read_excel(os.path.join(X860, '6_2_EnviroEquip_Y2024.xlsx'), sheet_name='Cooling', header=1)
    c['area'] = pd.to_numeric(c['Pond Surface Area (Acres)'], errors='coerce')
    c['vol'] = pd.to_numeric(c['Pond Volume (Acre Feet)'], errors='coerce')
    cc = c.groupby('Plant Code').agg(area=('area', 'max'), vol=('vol', 'max'), source=('Cooling Water Source', 'first'))
    pond = pond.join(cc, on='Plant Code').join(loc, on='Plant Code')
    pond['mw'] = pond['Plant Code'].map(mw).fillna(0.0)
    pond['reservoir'] = [RESERVOIR.get(k, f'{st}:{water_body(s)}') for k, st, s in zip(pond['Plant Code'], pond.State, pond.source)]
    pond['reservoir'] = [RESERVOIR.get(k) and f'{st}:{RESERVOIR[k]}' or v for k, st, v in zip(pond['Plant Code'], pond.State, pond.reservoir)]

    d = pd.read_pickle(os.path.join(D, 'detail_all.pkl'))
    for col in GEN:
        d[col] = pd.to_numeric(d[col], errors='coerce').fillna(0.0)
    gm = d.drop_duplicates(['Plant Code', 'Generator ID', 'Month']).assign(net=lambda x: x[GEN].sum(axis=1))
    gm = gm[gm['Plant Code'].isin(pond['Plant Code'])].groupby(['Plant Code', 'Month']).net.sum()

    # the counted area per MW: the upper quartile of acres per nameplate MW over reservoirs whose plants ran at a capacity factor >= 0.5 [A]
    res = pond.groupby('reservoir').agg(area=('area', 'max'), vol=('vol', 'max'), mw=('mw', 'sum'), gen=('gen_basis', 'sum'))
    hours_year = 24 * (366 if YEAR % 4 == 0 else 365)
    cf = res.gen / (res.mw * hours_year)
    per_mw = (res.area / res.mw)[(res.mw > 0) & res.area.notna() & (cf >= 0.5)]
    counted_per_mw = float(per_mw.quantile(0.75))
    depth = float((res.vol * ACRE_FT_M3 / (res.area * ACRE_M2)).dropna().median())
    print(f'counted acres per MW (upper quartile of {len(per_mw)} baseload reservoirs): {counted_per_mw:.2f}; median depth {depth:.1f} m', flush=True)

    pond['cell'] = [era5.cell(la, lo)['id'] for la, lo in zip(pond.Latitude, pond.Longitude)]
    first = pond.groupby('reservoir').cell.first()
    fetch(first.values)
    cooling = built_for_cooling()
    missing = sorted(set(pond.reservoir) - set(cooling))
    if missing:
        raise SystemExit(f'pond_reservoirs.csv has no row for {missing}: add who built each and for what')

    rows = []
    for rid, grp in pond.groupby('reservoir'):
        heat, hrs, q = {}, {}, {}
        for r in grp.itertuples():
            qm, hr = condenser_heat(r.tech, r.heat_rate) if r.tech in THERMAL else condenser_heat('coal', np.nan)
            q[r[2]] = qm
            hrs[r[2]] = hr
            months = gm.loc[r[2]] if r[2] in gm.index.get_level_values(0) else pd.Series(dtype=float)
            tot = months.sum()
            scale = r.gen_basis / tot if tot > 0 else 0.0                 # the month split of the plant's cooled generation (gen_basis)
            for m in range(1, 13):
                net = months.get(m, 0.0) * scale if tot > 0 else r.gen_basis / 12.0
                hours = pd.Period(f'{YEAR}-{m:02d}').days_in_month * 24
                heat[m] = heat.get(m, 0.0) + max(net, 0.0) / hours * qm
        mw_res = grp.mw.sum()
        load_mw = grp.gen_basis.clip(lower=0).sum() / hours_year
        counted_acres = counted_per_mw * (mw_res if NAMEPLATE else load_mw) if (mw_res if NAMEPLATE else load_mw) > 0 else np.nan
        area = grp.area.max()
        reported_area = area == area
        vol = grp.vol.max()
        if not reported_area and rid in AREA:
            area, vol = AREA[rid][0], AREA[rid][1]
        elif not reported_area:
            area = counted_acres
        if not vol == vol or (not reported_area and rid not in AREA):
            vol = area * ACRE_M2 * depth / ACRE_FT_M3
        if not area == area or area <= 0:
            for r in grp.itertuples():
                rows.append({'plant_code': r[2], 'state': r.State, 'plant': r[3], 'reservoir': rid, 'basis': 'no area', 'adjusted_forced_mg': r.cons,
                             'adjusted_natural_mg': 0.0, 'adjusted_cons_mg': r.cons})
            continue
        w, month = weather(first[rid])
        total, natural, t_mean, t_max = run_pond(w, month, heat, area * ACRE_M2, vol * ACRE_FT_M3)
        forced = max(total - natural, 0.0)
        share_counted = min(1.0, counted_acres / area) if counted_acres == counted_acres else 1.0
        if not cooling[rid]:
            share_counted = 0.0
        heat_by_plant = {k: q[k] * max(gen, 0.0) for k, gen in zip(grp['Plant Code'], grp.gen_basis)}
        heat_sum = sum(heat_by_plant.values())
        for r in grp.itertuples():
            k = r[2]
            hs = heat_by_plant[k] / heat_sum if heat_sum > 0 else 1.0 / len(grp)
            f, n_full = forced * hs, natural * hs
            n_counted = n_full * share_counted
            basis, adj_f, adj_n = classify(r.cons, f, n_full, n_counted, r.gen_basis)
            adj = adj_f + adj_n
            gpm = lambda mg: round(mg * 1e6 / r.gen_basis, 1) if r.gen_basis > 0 else np.nan      # noqa: E731
            rows.append({'plant_code': k, 'state': r.State, 'plant': r[3], 'tech': r.tech, 'reservoir': rid, 'cell': first[rid],
                         'built_for_cooling': cooling[rid], 'area_acres': round(area, 1),
                         'area_reported': bool(reported_area), 'area_source': 'EIA-860' if reported_area else AREA.get(rid, (0, 0, 'counted'))[2], 'volume_acre_ft': round(vol),
                         'nameplate_mw': round(r.mw, 1), 'counted_acres': round(area * share_counted * hs, 1),
                         'gen_mwh': round(r.gen_basis), 'heat_rate': round(hrs[k]), 'condenser_mwh_per_mwh': round(q[k], 3),
                         'pond_mean_c': round(t_mean, 1), 'pond_max_c': round(t_max, 1),
                         'natural_in_yr': round(natural / (area * ACRE_M2) * 1e6 / M3_GAL / 0.0254, 1),
                         'reported_cons_mg': round(r.cons, 1), 'forced_mg': round(f, 1), 'natural_mg': round(n_full, 1),
                         'natural_counted_mg': round(n_counted, 1), 'reported_gal_mwh': gpm(r.cons), 'forced_gal_mwh': gpm(f),
                         'total_gal_mwh': gpm(f + n_full), 'basis': basis, 'adjusted_forced_mg': round(adj_f, 1),
                         'adjusted_natural_mg': round(round(adj, 1) - round(adj_f, 1), 1), 'adjusted_cons_mg': round(adj, 1),
                         'adjusted_forced_gal_mwh': gpm(adj_f), 'adjusted_natural_gal_mwh': gpm(adj_n), 'adjusted_gal_mwh': gpm(adj)})
        print(f'{rid}: {len(grp)} plant(s), {area:.0f} ac, natural {rows[-1]["natural_in_yr"]} in/yr, forced {forced:.0f} MG, '
              f'natural {natural:.0f} MG ({share_counted:.2f} counted)', flush=True)
    out = pd.DataFrame(rows).sort_values(['state', 'plant_code'])
    out.to_csv(OUT if not NAMEPLATE else OUT.replace('.csv', '_nameplate.csv'), index=False, lineterminator='\n')
    print(out.basis.value_counts().to_string())
    print(f'counted acres per MW {counted_per_mw:.3f}; wrote {OUT}')


if __name__ == '__main__':
    main()
