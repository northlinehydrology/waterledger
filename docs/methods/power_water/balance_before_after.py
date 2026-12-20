"""Water Ledger's power-plant water in every state, before and after tier 1 took the thermal plant's balance (Dec 3, 2026; design 0026):
the power options each state's snapshot offers that read the changed tables (the state's mix, its coal plants, its nuclear plants) and the
hourly grid table's annual average for the state's main balancing authority. The grid region averages (Siddik et al.), new gas plants and wind
and solar don't read them and don't move.

    uv run python docs/methods/power_water/balance_before_after.py [BEFORE_COMMIT]

BEFORE_COMMIT is the commit whose package tables are "before" (default 514b46b, the last before the change). Writes balance_before_after.csv
here and prints the table. gal/MWh as the power options round them (waterledger.national.power).
"""
import csv, io, os, subprocess, sys

H = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(H, '..', '..', '..'))
TABLES = 'packages/waterledger-data/src/waterledger_data/tables'
L_KWH_TO_GAL_MWH = 1000 / 3.785411784
# states with a published snapshot (their methods briefs are in docs/methods)
SNAPSHOTS = ('AZ', 'GA', 'IL', 'IN', 'MI', 'MN', 'NY', 'OH', 'PA', 'TX', 'VA', 'WI')


def rows(name, commit=None):
    path = f'{TABLES}/{name}'
    text = (subprocess.run(['git', 'show', f'{commit}:{path}'], cwd=ROOT, capture_output=True, text=True, check=True).stdout if commit
            else open(os.path.join(ROOT, path), encoding='utf-8').read())
    return list(csv.DictReader(io.StringIO(text)))


def options(commit=None):
    """{state: {column: gal/MWh}} for the options that read the changed tables."""
    out = {}
    for r in rows('state_power_water_2024.csv', commit):
        if not r['consumed_l_per_kwh']:
            continue
        g = lambda k: round(float(r[k]) * L_KWH_TO_GAL_MWH)       # noqa: E731
        out.setdefault(r['state'], {}).update({'main_ba': r['main_ba'], 'mix_c': g('consumed_l_per_kwh'), 'mix_c_lo': g('consumed_lo'),
                                               'mix_c_hi': g('consumed_hi'), 'mix_w': g('withdrawn_l_per_kwh'), 'mix_w_lo': g('withdrawn_lo'),
                                               'mix_w_hi': g('withdrawn_hi')})
    for r in rows('state_fuel_water_2024.csv', commit):
        f = r['fuel']
        out.setdefault(r['state'], {}).update({f'{f}_c': round(float(r['consumed_gal_mwh'])), f'{f}_w': round(float(r['withdrawn_gal_mwh']))})
    # the hourly grid table: each BA's thermal water over all its generation in 2024, the annual average its hours give
    ba = {}
    for r in rows('ba_fuel_water_2024.csv', commit):
        if r['ba'] == 'US' or not r['consumed_gal_mwh']:
            continue
        g = float(r['gen_mwh'] or 0)
        a = ba.setdefault(r['ba'], [0.0, 0.0, 0.0])
        a[0] += g
        a[1] += g * float(r['consumed_gal_mwh'])
        a[2] += g * float(r['withdrawn_gal_mwh'])
    for st, o in out.items():
        a = ba.get(o.get('main_ba'))
        if a and a[0] > 0:
            o['ba_c'], o['ba_w'] = round(a[1] / a[0]), round(a[2] / a[0])
    return out


def main():
    before_commit = sys.argv[1] if len(sys.argv) > 1 else '514b46b'
    b, a = options(before_commit), options()
    cols = ['mix_c', 'mix_c_lo', 'mix_c_hi', 'mix_w', 'mix_w_lo', 'mix_w_hi', 'coal_c', 'coal_w', 'nuclear_c', 'nuclear_w', 'ba_c', 'ba_w']
    order = sorted(set(a) | set(b), key=lambda s: (s not in SNAPSHOTS, s))
    with open(os.path.join(H, 'balance_before_after.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['state', 'snapshot', 'main_ba'] + [f'{c}_{x}' for c in cols for x in ('before', 'after')])
        for st in order:
            w.writerow([st, st in SNAPSHOTS, a.get(st, b.get(st, {})).get('main_ba', '')]
                       + [v for c in cols for v in (b.get(st, {}).get(c, ''), a.get(st, {}).get(c, ''))])
    pct = lambda x, y: f'{100 * (y / x - 1):+.0f}%' if x and y != '' and x != '' else ''       # noqa: E731
    cell = lambda st, c: (f"{b.get(st, {}).get(c, '')} → {a.get(st, {}).get(c, '')} ({pct(b.get(st, {}).get(c), a.get(st, {}).get(c, ''))})"  # noqa: E731
                          if b.get(st, {}).get(c, '') != a.get(st, {}).get(c, '') else str(a.get(st, {}).get(c, '')))
    print('| State | Mix consumed | Mix withdrawn | Coal plants (c / w) | Nuclear plants (c / w) | Main BA hourly table (c / w) |')
    print('|---|---|---|---|---|---|')
    for st in order:
        print(f"| {st}{' *' if st in SNAPSHOTS else ''} | {cell(st, 'mix_c')} | {cell(st, 'mix_w')} | {cell(st, 'coal_c')} / {cell(st, 'coal_w')} | "
              f"{cell(st, 'nuclear_c')} / {cell(st, 'nuclear_w')} | {a.get(st, {}).get('main_ba', '')}: {cell(st, 'ba_c')} / {cell(st, 'ba_w')} |")


if __name__ == '__main__':
    main()
