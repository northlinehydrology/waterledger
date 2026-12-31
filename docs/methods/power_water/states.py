"""Statewide power-plant water per MWh of each state's 2024 net generation, from EIA's 2024 thermoelectric cooling
water data (EIA-923 Schedule 8D, detail file), with plant flags and a Macknick-filled adjusted case.

Inputs (read-only):
  eia_cooling_detail_2024.xlsx ($WL_EIA_COOLING_DETAIL, or <work>/; cached as <work>/detail_all.pkl)
  <work>/dl/api/state_gen_2024.json     EIA API v2 electric-power-operational-data, all sectors, annual 2024
  <work>/dl/api/facility_gen_2024.json  EIA API v2 facility-fuel, fuel ALL, prime mover ALL, annual 2024
Outputs: <work>/out/states_2024.csv, <work>/out/plants_2024.csv

Method
  water per plant  = sum over unique (plant, cooling ID, month) rows (the detail file repeats cooling-system water on every
                     generator row, and repeats plant-level 'PLANT' water across generators)
  cooled gen       = sum over unique (plant, generator ID, month) of steam + single-shaft CC + CC gas turbine net generation;
                     if zero while water is reported, the plant's total 2024 net generation (facility-fuel API) is used
  cooling class    = cooling type carrying most of the plant's withdrawal (ON/OC -> once-through, RC -> pond,
                     RI/RN/RF -> tower, DC -> dry, HRI -> hybrid); then by water body: a fresh-water plant that draws from and returns to
                     a built reservoir is pond class whatever its EIA code (cooling_water_bodies.csv, the same rule in every state)
  salinity         = EIA water type by cooling system; Saline and Brackish count as saline, everything else as fresh
  flags            = cons > withdrawal; cons > 1,500 gal/MWh; cons == 0 for once-through or pond with withdrawal > 0;
                     withdrawal > 25,000 gal/MWh for tower or pond (recirculation reported as withdrawal);
                     water reported with no generation anywhere;
                     cons > heat (Dec 3, 2026; design 0026): a coal, gas steam, nuclear or combined cycle plant on towers or
                     once-through reporting more consumption than all of its condenser heat could evaporate (thermal.physics
                     .heat_limit at the plant's own 2024 operating heat rate from EIA-923, or the fleet's where it has none,
                     is combined heat and power, or is outside 0.7-2.5 times the fleet's [A]). Ponds aren't checked: their
                     consumption counts the pond's natural evaporation too (design 0024, Andrew Nov 26)
  ponds            = from Dec 28, 2026, a pond plant in pond_basis_2024.csv (pond_basis.py, run after a first pass of this script)
                     takes that table's consumption: its report put on one basis, the plant's forced evaporation plus the
                     reservoir's natural evaporation over the area counted for it, or the pond balance's where it reported none or
                     more than its heat and reservoir could evaporate. The 1,500 gal/MWh and zero-consumption flags don't apply to
                     those plants, a plant whose consumption moves is flagged 'pond basis: <basis>', and its withdrawal is at least
                     its consumption, the consumption uncut by it [A: a reservoir's evaporation is replaced by its inflow].
                     From Dec 29, 2026 the natural part (counted only where the reservoir was built to cool the plant) is kept
                     apart: cons_natural_adj, and wd_natural_adj, the part of the withdrawal the natural evaporation lifts it by
  adjusted         = flagged consumption (and flagged recirculating withdrawal) replaced by the factor for the plant's
                     technology and cooling class x cooled gen (factor(), below);
                     withdrawal at least consumption [A] (a plant reporting consumption with no withdrawal took at least
                     that much; most likely reclaimed or utility water that EIA's withdrawal leaves out)
  factors          = the thermal plant's balance at its design point on the fleet's 2024 operating heat rate (BALANCED; design
                     0026, Andrew Dec 3: the balance wins over published factors) for coal, gas steam, nuclear and combined
                     cycles on towers, once-through and dry cooling; Macknick et al. 2012 medians (Table 2 consumption, Table 3
                     withdrawal) for ponds, whose factors count natural evaporation as Water Ledger's ponds do, and for biomass
                     and solar thermal, which the balance doesn't model. Until Dec 3 every fill was Macknick's
  bottom-up        = the factor for every reporting plant's technology/cooling x its cooled gen
  intensity        = state totals / state 2024 net generation (all sources, EIA)
"""
import functools, json, os
import numpy as np
import pandas as pd
from waterledger_models.thermal import physics as TP

H = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get('WL_POWER_WORK', os.path.join(H, 'work'))
L_PER_GAL = 3.78541
POND_BASIS = os.path.join(H, 'pond_basis_2024.csv')
W, C = 'Water Withdrawal Volume (Million Gallons)', 'Water Consumption Volume (Million Gallons)'
GEN = ['Net Generation from Steam Turbines (MWh)', 'Net Generation Associated with Single Shaft Combined Cycle Units (MWh)',
       'Net Generation Associated with Combined Cycle Gas Turbines (MWh)']

# Macknick et al. 2012 medians, gal/MWh: (consumption Table 2/1, withdrawal Table 3). [A] marks a stand-in.
MK = {
    ('nuclear', 'once'): (269, 44350), ('nuclear', 'tower'): (672, 1101), ('nuclear', 'pond'): (610, 7050),
    ('coal', 'once'): (250, 36350), ('coal', 'tower'): (687, 1005), ('coal', 'pond'): (545, 12225),
    ('ngcc', 'once'): (100, 11380), ('ngcc', 'tower'): (205, 255), ('ngcc', 'pond'): (240, 5950), ('ngcc', 'dry'): (2, 2),
    ('gas_steam', 'once'): (240, 35000), ('gas_steam', 'tower'): (826, 1203), ('gas_steam', 'pond'): (545, 12225),  # pond [A] coal pond
    ('bio', 'once'): (300, 35000), ('bio', 'tower'): (553, 878), ('bio', 'pond'): (390, 450), ('bio', 'dry'): (35, 35),  # dry [A]: Macknick's 35 is biogas, not steam biopower
    ('coal', 'dry'): (2, 2), ('gas_steam', 'dry'): (2, 2), ('nuclear', 'dry'): (2, 2),   # [A] dry ~ NGCC dry
}
TECH = {'Natural Gas Fired Combined Cycle': 'ngcc', 'Conventional Steam Coal': 'coal', 'Natural Gas Steam Turbine': 'gas_steam',
        'Wood/Wood Waste Biomass': 'bio', 'Nuclear': 'nuclear', 'Petroleum Liquids': 'gas_steam', 'Other Gases': 'gas_steam',
        'Other Waste Biomass': 'bio', 'Petroleum Coke': 'coal', 'Municipal Solid Waste': 'bio',
        'Coal Integrated Gasification Combined Cycle': 'coal', 'Natural Gas Fired Combustion Turbine': 'ngcc', 'All Other': 'gas_steam',
        'Solar Thermal without Energy Storage': 'csp', 'Solar Thermal with Energy Storage': 'csp'}
# Macknick et al. 2012, Table 2 consumption and Table 3 withdrawal, (min, max) gal/MWh, for the coal and nuclear options
MK_RANGE = {
    ('nuclear', 'once'): ((100, 400), (25000, 60000)), ('nuclear', 'tower'): ((581, 845), (800, 2600)), ('nuclear', 'pond'): ((560, 720), (500, 13000)),
    ('coal', 'once'): ((100, 317), (20000, 50000)), ('coal', 'tower'): ((480, 1100), (500, 1200)), ('coal', 'pond'): ((300, 700), (300, 24000)),
    ('coal', 'dry'): ((2, 2), (2, 2)), ('nuclear', 'dry'): ((2, 2), (2, 2)),
}
COOL = {'ON': 'once', 'OC': 'once', 'RC': 'pond', 'RI': 'tower', 'RN': 'tower', 'RF': 'tower', 'DC': 'dry', 'HR': 'tower', 'OT': 'tower'}


def pond_basis():
    """pond_basis.py's table, {plant code: (basis, adjusted consumption, its natural evaporation part, MG)}: empty before it has been
    written."""
    if not os.path.exists(POND_BASIS):
        return {}
    t = pd.read_csv(POND_BASIS)
    t = t[t.basis != 'no area']
    nat = t.adjusted_natural_mg if 'adjusted_natural_mg' in t else pd.Series(0.0, index=t.index)
    return {int(k): (b, float(a), float(n)) for k, b, a, n in zip(t.plant_code, t.basis, t.adjusted_cons_mg, nat)}


def water_bodies():
    return pd.read_csv(os.path.join(H, 'cooling_water_bodies.csv'))


def by_water_body(codes, cool):
    """A plant's cooling class after the review of its water body: built reservoirs it draws from and returns to count as pond."""
    w = water_bodies()
    built = set(w[w['class'] == 'reservoir'].plant_code)
    return [('pond' if c in built else k) for c, k in zip(codes, cool)]


# The thermal plant (waterledger_models.thermal) for each technology here, and its cooling for each class; ponds keep Macknick's (module docstring)
THERMAL = {'coal': ('steam', 'coal'), 'gas_steam': ('steam', 'gas'), 'nuclear': ('steam', 'nuclear'), 'ngcc': ('cc', 'gas')}
BALANCED_COOL = {'once': 'once_through', 'tower': 'tower', 'dry': 'dry'}
HR_RANGE = (0.7, 2.5)       # a plant's own operating heat rate is used for its heat limit within this multiple of the fleet's [A]


@functools.lru_cache(maxsize=None)
def _plant(tech, cool, heat_rate=None):
    t, f = THERMAL[tech]
    return TP.parameters(t, f, BALANCED_COOL[cool], 500.0, {'heat_rate': heat_rate} if heat_rate else None)


@functools.lru_cache(maxsize=None)
def balanced(tech, cool):
    """(consumed, withdrawn) gal/MWh: the thermal plant's balance at its design point on the fleet's heat rate, or None where it has no row."""
    if tech not in THERMAL or cool not in BALANCED_COOL:
        return None
    d = TP.design_water(_plant(tech, cool))
    return (round(d['consumed'], 1), round(d['withdrawn'], 1))


def heat_limit(tech, cool, heat_rate=None):
    """gal/MWh: the most consumption a plant's condenser heat can evaporate (thermal.physics.heat_limit), at heat_rate (Btu/kWh) or the fleet's;
    None where it isn't checked (ponds, dry, biomass, solar thermal)."""
    if tech not in THERMAL or cool not in ('once', 'tower'):
        return None
    fleet = TP.HEAT_RATE[THERMAL[tech]]
    hr = heat_rate if heat_rate == heat_rate and heat_rate and HR_RANGE[0] <= heat_rate / fleet <= HR_RANGE[1] else None
    return TP.heat_limit(_plant(tech, cool, round(hr, -1) if hr else None))


def plant_heat_rates(page1):
    """Each plant's operating heat rate, Btu/kWh, over its steam and combined cycle units (EIA-923 Page 1: fuel for electricity over net
    generation), NaN for combined heat and power plants and plants with no such generation. page1: the Page 1 sheet, columns as EIA names them
    (any whitespace)."""
    x = page1.copy()
    x.columns = [' '.join(str(c).split()) for c in x.columns]
    x = x[x['Reported Prime Mover'].isin(['ST', 'CA', 'CT', 'CS']) & (x['Plant Id'] != 99999)]
    num_ = lambda c: pd.to_numeric(x[c], errors='coerce').fillna(0.0)       # noqa: E731
    g = pd.DataFrame({'plant': x['Plant Id'], 'mmbtu': num_('Elec Fuel Consumption MMBtu'), 'mwh': num_('Net Generation (Megawatthours)'),
                      'chp': x['Combined Heat And Power Plant'].astype(str).str.upper().eq('Y')}).groupby('plant').agg(
        mmbtu=('mmbtu', 'sum'), mwh=('mwh', 'sum'), chp=('chp', 'any'))
    return (g.mmbtu * 1000 / g.mwh).where((g.mwh > 0) & (g.mmbtu > 0) & ~g.chp)


def heat_flag(tech, cool, c_gpm, heat_rate):
    """'cons>heat' where a plant reports more consumption than its heat can evaporate, else None."""
    lim = heat_limit(tech, cool, heat_rate)
    return 'cons>heat' if lim is not None and c_gpm == c_gpm and c_gpm > lim else None


def factor(tech, cool):
    """(consumed, withdrawn) gal/MWh for a technology and cooling class: the balance's where the thermal plant has the row (Andrew, Dec 4, 2026:
    balance values everywhere, Macknick kept as a reference check, never as a source and never fitted to; reference_check.py), else Macknick's."""
    if tech == 'csp':
        return (906, 906) if cool != 'dry' else (78, 78)        # Macknick Table 1, trough tower / dry
    b = balanced(tech, cool)
    return b if b is not None else MK.get((tech, cool), MK.get(('ngcc' if tech == 'ngcc' else tech, 'tower'), (205, 255)))


def page1_2024():
    """EIA-923 2024 Page 1 (dl/f923, as ba_fuels.py reads it), cached as <work>/page1_2024.pkl."""
    pkl = os.path.join(D, 'page1_2024.pkl')
    if not os.path.exists(pkl):
        x = pd.read_excel(os.path.join(D, 'dl', 'f923', 'EIA923_Schedules_2_3_4_5_M_12_2024_Final.xlsx'),
                          sheet_name='Page 1 Generation and Fuel Data', header=5)
        x.to_pickle(pkl)
    return pd.read_pickle(pkl)


def num(s):
    return pd.to_numeric(s, errors='coerce').fillna(0.0)


def main():
    pkl = os.path.join(D, 'detail_all.pkl')
    if not os.path.exists(pkl):     # EIA's thermoelectric cooling water data, 2024 detail file (https://www.eia.gov/electricity/data/water/)
        x = pd.read_excel(os.environ.get('WL_EIA_COOLING_DETAIL', os.path.join(D, 'eia_cooling_detail_2024.xlsx')), header=2)
        x.columns = [str(c).strip() for c in x.columns]
        os.makedirs(D, exist_ok=True)
        x.to_pickle(pkl)
    d = pd.read_pickle(pkl)
    d['Month'] = d['Month'].astype(str)
    for c in [W, C] + GEN:
        d[c] = num(d[c])
    d['code'] = d['860 Cooling Type 1'].astype(str).str.extract(r'\((\w+)\)')[0].str[:2]
    d['cool'] = d['code'].map(COOL)
    d['tech'] = d['Generator Primary Technology'].map(TECH)
    d['net'] = d[GEN].sum(axis=1)

    wtr = d.drop_duplicates(['Plant Code', 'Cooling ID', 'Month'])
    gen = d.drop_duplicates(['Plant Code', 'Generator ID', 'Month'])
    wt = d[d['Water Type'].notna()].drop_duplicates('Plant Code').set_index('Plant Code')['Water Type']
    wtr = wtr.assign(**{'Water Type': wtr['Water Type'].fillna(wtr['Plant Code'].map(wt))})
    w_saline = set(water_bodies().query("salinity == 'saline'").plant_code)
    wtr = wtr.assign(wd_saline=np.where(wtr['Water Type'].astype(str).isin(['Saline', 'Brackish']) | wtr['Plant Code'].isin(w_saline), wtr[W], 0.0))
    wtr = wtr.assign(wd_fresh=np.where(wtr['Water Type'].astype(str).eq('Fresh'), wtr[W], 0.0),
                     cons_fresh=np.where(wtr['Water Type'].astype(str).eq('Fresh'), wtr[C], 0.0))
    pw = wtr.groupby(['State', 'Plant Code', 'Plant Name']).agg(wd=(W, 'sum'), cons=(C, 'sum'), wd_fresh=('wd_fresh', 'sum'), wd_saline=('wd_saline', 'sum'),
                                                                cons_fresh=('cons_fresh', 'sum'),
                                                                water_type=('Water Type', lambda v: '/'.join(sorted(set(map(str, v)))))).reset_index()
    pg = gen.groupby('Plant Code').agg(cooled_gen=('net', 'sum')).reset_index()
    # cooling class: by withdrawal per cooling type where known, else most common among rows
    ct = d[d.cool.notna()].groupby(['Plant Code', 'cool']).agg(w=(W, 'sum'), n=('cool', 'size')).reset_index()
    ct = ct.sort_values(['Plant Code', 'w', 'n'], ascending=[True, False, False]).drop_duplicates('Plant Code')[['Plant Code', 'cool']]
    tg = gen.groupby(['Plant Code', 'tech']).agg(g=('net', 'sum'), n=('tech', 'size')).reset_index()
    tg = tg.sort_values(['Plant Code', 'g', 'n'], ascending=[True, False, False]).drop_duplicates('Plant Code')[['Plant Code', 'tech']]
    p = pw.merge(pg, on='Plant Code', how='left').merge(ct, on='Plant Code', how='left').merge(tg, on='Plant Code', how='left')

    p['cool'] = by_water_body(p['Plant Code'], p['cool'])

    fac = pd.DataFrame(json.load(open(os.path.join(D, 'dl', 'api', 'facility_gen_2024.json'), encoding='utf-8')))
    fac['generation'] = pd.to_numeric(fac['generation'], errors='coerce')
    fac = fac.groupby('plantCode').generation.sum()
    p['plant_gen'] = p['Plant Code'].astype(str).map(fac).fillna(0.0)
    p['gen_basis'] = np.where(p.cooled_gen > 0, p.cooled_gen, p.plant_gen)
    p = p[(p.wd > 0) | (p.cons > 0) | (p.gen_basis > 0)].copy()
    p['wd_gpm'] = np.where(p.gen_basis > 0, p.wd * 1e6 / p.gen_basis, np.nan)
    p['c_gpm'] = np.where(p.gen_basis > 0, p.cons * 1e6 / p.gen_basis, np.nan)
    p['heat_rate'] = p['Plant Code'].map(plant_heat_rates(page1_2024()))
    p['heat_limit'] = [heat_limit(t, c, h) for t, c, h in zip(p.tech, p.cool, p.heat_rate)]

    ponds = pond_basis()
    flags, cons_adj, wd_adj, cons_bu, wd_bu, cons_nat, wd_nat = [], [], [], [], [], [], []
    for r in p.itertuples():
        f = []
        mc, mw = factor(r.tech, r.cool)
        g = max(r.gen_basis, 0.0)
        pb = ponds.get(int(r[2])) if r.cool == 'pond' else None
        if r.cons > r.wd * 1.001 and r.wd > 0:
            f.append('cons>withdrawal')
        if r.cons > 0 and r.wd == 0:
            f.append('no withdrawal, cons reported')
        if r.c_gpm == r.c_gpm and r.c_gpm > 1500 and pb is None:
            f.append('cons>1500gal/MWh')
        if r.cons == 0 and r.wd > 0 and r.cool in ('once', 'pond') and pb is None:
            f.append(f'zero cons ({r.cool})')
        if pb is not None and abs(pb[1] - r.cons) > 1e-6 * max(r.cons, 1.0):
            f.append(f'pond basis: {pb[0]}')
        if r.wd_gpm == r.wd_gpm and r.cool in ('tower', 'pond') and r.wd_gpm > 25000:
            f.append(f'withdrawal>{25000} gal/MWh ({r.cool})')
        if g == 0 and (r.wd > 0 or r.cons > 0):
            f.append('water, no generation')
        h = heat_flag(r.tech, r.cool, r.c_gpm, r.heat_rate)
        if h and not any(x.startswith('cons>') for x in f):
            f.append(h)
        flags.append('; '.join(f))
        bad_c = any(x.startswith(('cons>', 'zero cons')) for x in f)
        bad_w = any(x.startswith('withdrawal>') for x in f)
        ca = mc * g / 1e6 if bad_c else r.cons
        wa = mw * g / 1e6 if bad_w else r.wd
        nat = 0.0
        if pb is not None:
            ca, nat = pb[1], pb[2]
        elif wa > 0:
            ca = min(ca, wa)
        cons_adj.append(ca)
        wd_adj.append(max(wa, ca))      # [A] a plant reporting consumption with no withdrawal took at least that much
        cons_nat.append(nat)
        wd_nat.append(max(wa, ca) - max(wa, ca - nat))       # the part of the withdrawal floor that is natural evaporation
        cons_bu.append(mc * g / 1e6)
        wd_bu.append(mw * g / 1e6)
    p['flag'], p['cons_adj'], p['wd_adj'], p['cons_bu'], p['wd_bu'] = flags, cons_adj, wd_adj, cons_bu, wd_bu
    p['cons_natural_adj'], p['wd_natural_adj'] = cons_nat, wd_nat
    p['saline_share'] = np.where(p.wd > 0, p.wd_saline / p.wd.where(p.wd > 0), 0.0)
    p['wd_saline_adj'] = p.wd_adj * p.saline_share
    p['wd_saline_bu'] = p.wd_bu * p.saline_share

    sg = pd.DataFrame(json.load(open(os.path.join(D, 'dl', 'api', 'state_gen_2024.json'), encoding='utf-8')))
    sg['generation'] = pd.to_numeric(sg['generation'], errors='coerce') * 1000.0     # thousand MWh -> MWh
    piv = sg.pivot_table(index='location', columns='fueltypeid', values='generation', aggfunc='sum')
    rows = []
    for st, g in p.groupby('State'):
        if st not in piv.index:
            continue
        tot = piv.loc[st, 'ALL']
        gpm = lambda mg: mg * 1e6 / tot
        lk = lambda mg: mg * 1e6 / tot * L_PER_GAL / 1000
        wind = piv.loc[st].get('WND', np.nan); sun = piv.loc[st].get('SUN', np.nan); dpv = piv.loc[st].get('DPV', np.nan)
        fl = g[g['flag'] != '']
        rows.append({
            'state': st, 'net_gen_mwh_2024': round(tot), 'cooled_gen_reporting_mwh': round(g.gen_basis.sum()),
            'wind_mwh': round(np.nan_to_num(wind)), 'solar_utility_mwh': round(np.nan_to_num(sun)), 'solar_small_est_mwh': round(np.nan_to_num(dpv)),
            'wind_share': round(np.nan_to_num(wind) / tot, 4), 'solar_share': round(np.nan_to_num(sun) / tot, 4),
            'pv_share_of_wind_plus_solar': round(np.nan_to_num(sun) / (np.nan_to_num(wind) + np.nan_to_num(sun)), 4) if (np.nan_to_num(wind) + np.nan_to_num(sun)) > 0 else np.nan,
            'wd_mg': round(g.wd.sum()), 'cons_mg': round(g.cons.sum()),
            'wd_gal_mwh_rep': round(gpm(g.wd.sum())), 'cons_gal_mwh_rep': round(gpm(g.cons.sum()), 1),
            'wd_l_kwh_rep': round(lk(g.wd.sum()), 2), 'cons_l_kwh_rep': round(lk(g.cons.sum()), 3),
            'wd_fresh_l_kwh_rep': round(lk(g.wd_fresh.sum()), 2), 'cons_fresh_l_kwh_rep': round(lk(g.cons_fresh.sum()), 3),
            'wd_saline_l_kwh_adj': round(lk(g.wd_saline_adj.sum()), 3),
            'wd_l_kwh_adj': round(lk(g.wd_adj.sum()), 2), 'cons_l_kwh_adj': round(lk(g.cons_adj.sum()), 3),
            'cons_natural_l_kwh_adj': round(lk(g.cons_natural_adj.sum()), 3), 'wd_natural_l_kwh_adj': round(lk(g.wd_natural_adj.sum()), 3),
            'wd_l_kwh_macknick_bu': round(lk(g.wd_bu.sum()), 2), 'cons_l_kwh_macknick_bu': round(lk(g.cons_bu.sum()), 3),
            'consumed_frac_adj': round(g.cons_adj.sum() / g.wd_adj.sum(), 4) if g.wd_adj.sum() > 0 else np.nan,
            'n_plants': len(g), 'n_flagged': len(fl),
            'flagged': ' | '.join(f"{r['Plant Name']} ({r['Plant Code']}): {r['flag']}; wd {r.wd:.0f} MG, cons {r.cons:.0f} MG, gen {r.gen_basis/1e6:.2f} TWh"
                                  for _, r in fl.sort_values('wd', ascending=False).iterrows()),
        })
    out = pd.DataFrame(rows)
    for st in sorted(set(piv.index) - set(out.state) - {'US'}):      # states with no reporting thermoelectric plant
        if len(st) != 2:
            continue
        tot = piv.loc[st, 'ALL']; wind = np.nan_to_num(piv.loc[st].get('WND', 0)); sun = np.nan_to_num(piv.loc[st].get('SUN', 0))
        out.loc[len(out)] = {'state': st, 'net_gen_mwh_2024': round(tot), 'wind_mwh': round(wind), 'solar_utility_mwh': round(sun),
                             'solar_small_est_mwh': round(np.nan_to_num(piv.loc[st].get('DPV', 0))), 'wind_share': round(wind / tot, 4),
                             'solar_share': round(sun / tot, 4), 'pv_share_of_wind_plus_solar': round(sun / (wind + sun), 4) if wind + sun else np.nan,
                             'n_plants': 0, 'n_flagged': 0, 'flagged': 'no plants in EIA 2024 cooling data'}
    out = out.sort_values('state')
    os.makedirs(os.path.join(D, 'out'), exist_ok=True)
    out.to_csv(os.path.join(D, 'out', 'states_2024.csv'), index=False)
    p.to_csv(os.path.join(D, 'out', 'plants_2024.csv'), index=False)
    p[p.flag != ''].to_csv(os.path.join(H, 'flagged_plants_2024.csv'), index=False)
    pd.set_option('display.width', 250, 'display.max_rows', 80)
    print(out.drop(columns=['flagged']).to_string())


if __name__ == '__main__':
    main()
