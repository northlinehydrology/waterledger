"""Timing test: MODFLOW 6 with household wells and septic fields as individual WEL entries vs grouped.

A synthetic stand-in for the Dowagiac's option C groundwater model: 3 layers, ~29,000 cells a layer (170 x 170),
250 m cells, 365 daily transient stress periods, recharge, CHD edges. Wells: none; grouped by HUC-12 (40 groups,
spread over their cells -> one WEL entry per cell holding homes); individual (22,300 wells + 58,000 septic entries).
Rates are set every day through modflowapi, as Basin Ledger does, so the per-day update cost is in the timing.
"""
import sys, time, shutil, tempfile
from pathlib import Path
import numpy as np
import flopy
import modflowapi

MF6 = str(Path.home() / ".local/share/flopy/bin/mf6")
LIB = str(Path.home() / ".local/share/flopy/bin/libmf6.dylib")
NR = NC = 170
NL = 3
DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 365
rng = np.random.default_rng(7)
N_WELLS, N_SEPTIC = 22_300, 58_000


def cells(n, layer):
    r = rng.integers(1, NR - 1, n); c = rng.integers(1, NC - 1, n)
    return [(layer, int(i), int(j)) for i, j in zip(r, c)]


def build(ws, case):
    if ws.exists():
        shutil.rmtree(ws)
    sim = flopy.mf6.MFSimulation(sim_name="t", sim_ws=str(ws), exe_name=MF6)
    flopy.mf6.ModflowTdis(sim, nper=DAYS, perioddata=[(1.0, 1, 1.0)] * DAYS)
    flopy.mf6.ModflowIms(sim, complexity="moderate", outer_dvclose=1e-4, inner_dvclose=1e-5)
    gwf = flopy.mf6.ModflowGwf(sim, modelname="gwf")
    flopy.mf6.ModflowGwfdis(gwf, nlay=NL, nrow=NR, ncol=NC, delr=250.0, delc=250.0, top=250.0,
                            botm=[220.0, 180.0, 100.0])
    flopy.mf6.ModflowGwfnpf(gwf, icelltype=[1, 0, 0], k=[30.0, 10.0, 2.0])
    flopy.mf6.ModflowGwfsto(gwf, sy=0.2, ss=1e-5, iconvert=[1, 0, 0], transient={0: True})
    flopy.mf6.ModflowGwfic(gwf, strt=240.0)
    edge = [(k, i, j) for k in range(NL) for i in range(NR) for j in range(NC) if i in (0, NR - 1) or j in (0, NC - 1)]
    flopy.mf6.ModflowGwfchd(gwf, stress_period_data={0: [(c, 238.0) for c in edge]})
    flopy.mf6.ModflowGwfrcha(gwf, recharge=0.001)
    if case == "grouped":
        # one entry per cell holding homes (wells in layer 2, septic in layer 1), as Basin Ledger's wells over many cells
        w = sorted(set(cells(N_WELLS, 1))); s = sorted(set(cells(N_SEPTIC, 0)))
        spd = [(c, -0.0001) for c in w] + [(c, 0.0001) for c in s]
    elif case == "individual":
        spd = [(c, -0.0001) for c in cells(N_WELLS, 1)] + [(c, 0.0001) for c in cells(N_SEPTIC, 0)]
    else:
        spd = None
    if spd:
        flopy.mf6.ModflowGwfwel(gwf, stress_period_data={0: spd}, maxbound=len(spd), pname="homes")
    sim.write_simulation(silent=True)
    return len(spd) if spd else 0


def run(ws, with_api):
    t = time.perf_counter()
    m = modflowapi.ModflowApi(LIB, working_directory=str(ws))
    m.initialize()
    q = None
    if with_api:
        try:
            q = m.get_value_ptr(m.get_var_address("BOUND", "GWF", "HOMES"))
        except Exception:
            q = None
    end = m.get_end_time(); setting = 0.0
    while m.get_current_time() < end:
        m.prepare_time_step(0.0)
        if q is not None:
            t0 = time.perf_counter()
            q[:, 0] = q[:, 0] * (1.0 + 0.001 * rng.standard_normal(q.shape[0]))  # a new rate per entry each day
            setting += time.perf_counter() - t0
        m.do_time_step(); m.finalize_time_step()
    m.finalize()
    return time.perf_counter() - t, setting


base = Path(tempfile.mkdtemp(prefix="wells_timing_"))
for case in ("none", "grouped", "individual"):
    ws = base / case
    n = build(ws, case)
    dt, st = run(ws, True)
    print(f"{case:10s} entries={n:6d} days={DAYS} wall={dt:7.1f} s  ({dt / DAYS:.3f} s/day; setting rates {st:.2f} s)", flush=True)
