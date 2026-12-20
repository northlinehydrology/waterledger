"""Fleet average operating heat rates by prime mover and fuel, 2024, from EIA-923 (design 0026, Andrew Dec 3: the balance runs on real fleet
efficiency, not tested full-load rates).

Input (read-only): EIA-923 2024 Schedules 2-5, Page 1 Generation and Fuel Data ($WL_POWER_WORK/dl/f923/, as docs/methods/power_water/ba_fuels.py;
https://www.eia.gov/electricity/data/eia923/, f923_2024.zip).
Output: fleet_heat_rates.csv here, and the table printed. thermal.physics.HEAT_RATE copies the rates; a test holds the two equal.

Method
  heat rate = sum of "Elec Fuel Consumption MMBtu" / sum of "Net Generation (Megawatthours)" x 1000, Btu/kWh (HHV, EIA's basis)
  plants    = EIA sectors 1 and 2 (electric utilities and independent power producers, not combined heat and power), the basis of EIA's
              Electric Power Annual Table 8.1 (average operating heat rate by fuel); the state fuel totals here check against it
  prime     = ST steam; CA + CT + CS combined cycle (the steam part reports generation with no fuel, the turbines the fuel); GT combustion
              turbine; IC internal combustion engine
  fuel      = coal: BIT SUB LIG ANT RC WC SGC SC; gas: NG; oil: DFO RFO JF KER WO; nuclear: NUC. Petroleum coke (PC) is left out (19 plants)
  State fuel (EIA's 99999 rows) is left out.
"""
import os

import pandas as pd

H = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get('WL_POWER_WORK', os.path.join(H, '..', 'power_water', 'work'))
FUEL = {**dict.fromkeys(['BIT', 'SUB', 'LIG', 'ANT', 'RC', 'WC', 'SGC', 'SC'], 'coal'), 'NG': 'gas',
        **dict.fromkeys(['DFO', 'RFO', 'JF', 'KER', 'WO'], 'oil'), 'NUC': 'nuclear'}
PRIME = {'ST': 'steam', 'CA': 'cc', 'CT': 'cc', 'CS': 'cc', 'GT': 'ct', 'IC': 'engine'}
KEEP = {('steam', 'coal'), ('steam', 'gas'), ('steam', 'oil'), ('steam', 'nuclear'), ('cc', 'gas'), ('cc', 'oil'), ('ct', 'gas'), ('ct', 'oil'),
        ('engine', 'gas'), ('engine', 'oil')}
# EIA Electric Power Annual 2023, Table 8.1 (operating, by fuel) and Table 8.2 (tested, by prime mover), 2023, for the comparison
EPA_81 = {'coal': 10745, 'oil': 11465, 'gas': 7721, 'nuclear': 10452}
EPA_82 = {('steam', 'coal'): 10020, ('steam', 'gas'): 10285, ('steam', 'oil'): 10314, ('steam', 'nuclear'): 10452, ('cc', 'gas'): 7549,
          ('cc', 'oil'): 9696, ('ct', 'gas'): 11010, ('ct', 'oil'): 13088, ('engine', 'gas'): 8900, ('engine', 'oil'): 10506}


def main():
    x = pd.read_excel(os.path.join(D, 'dl', 'f923', 'EIA923_Schedules_2_3_4_5_M_12_2024_Final.xlsx'),
                      sheet_name='Page 1 Generation and Fuel Data', header=5)
    x.columns = [' '.join(str(c).split()) for c in x.columns]
    x = x[(x['Plant Id'] != 99999) & x['EIA Sector Number'].isin([1, 2])].copy()
    x['fuel'] = x['Reported Fuel Type Code'].map(FUEL)
    x['technology'] = x['Reported Prime Mover'].map(PRIME)
    for c in ('Elec Fuel Consumption MMBtu', 'Net Generation (Megawatthours)'):
        x[c] = pd.to_numeric(x[c], errors='coerce').fillna(0.0)
    x = x[x.fuel.notna() & x.technology.notna()]
    by_fuel = x.groupby('fuel')[['Elec Fuel Consumption MMBtu', 'Net Generation (Megawatthours)']].sum()
    g = x.groupby(['technology', 'fuel']).agg(mmbtu=('Elec Fuel Consumption MMBtu', 'sum'), mwh=('Net Generation (Megawatthours)', 'sum'),
                                              plants=('Plant Id', 'nunique')).reset_index()
    g = g[[(t, f) in KEEP for t, f in zip(g.technology, g.fuel)]].copy()
    g['heat_rate_btu_kwh'] = (g.mmbtu * 1000 / g.mwh).round(0).astype(int)
    g['tested_2023'] = [EPA_82[(t, f)] for t, f in zip(g.technology, g.fuel)]
    g['twh'] = (g.mwh / 1e6).round(1)
    out = g[['technology', 'fuel', 'heat_rate_btu_kwh', 'tested_2023', 'twh', 'plants']]
    out.to_csv(os.path.join(H, 'fleet_heat_rates.csv'), index=False)
    print(out.to_string(index=False))
    print('\nby fuel, against EIA Table 8.1 (2023):')
    for f, r in by_fuel.iterrows():
        print(f'  {f:8s} {r.iloc[0] * 1000 / r.iloc[1]:8.0f}  EPA 8.1 {EPA_81[f]}')


if __name__ == '__main__':
    main()
