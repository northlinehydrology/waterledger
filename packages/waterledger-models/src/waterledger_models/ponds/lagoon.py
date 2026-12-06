"""A wastewater stabilization lagoon, step by step (design 0027): a town's sewage held in cells in series for months and discharged in the
permit's windows. What the cells held the day before decides when and how much is discharged, so the lagoon keeps state: each cell's
volume and dissolved mass, and the water's temperature.

Each step (daily, as the permits and DMRs count):
- **Into the cells:** the sewage the town's utility sends goes to the first cell. Precipitation falls on every cell's surface.
- **Evaporation:** the cooling pond's surface energy balance (ponds.physics) with no plant heat, solved implicitly in the water's new
  temperature over all the cells together (one temperature for the system [A]); the sewage comes in at its own temperature, the rain at the
  air's. Evaporation is shared out by surface area.
- **Seepage:** through each cell's bottom and wetted sides at a stated rate over its surface area [A], to the aquifer below.
- **Between the cells:** a cell above its highest operating depth passes the excess to the next cell; a cell below its lowest operating
  depth is topped up from the cell before when that one has water above its own lowest depth (operators keep cells from drying) [A].
- **Discharge (permit):** inside a discharge window, the last cell discharges at most a drawdown rate over its area, at most the outlet's
  capacity and any limit set that day, and never below the cells' lowest operating depths. Upstream cells send what the last cell lacks
  down the series, the nearest first [A]. An event lasts at most event_days, then rests rest_days before the next (MIG580000's 10 days in
  any 14, 7 days apart). Once the cells are down to their lowest depths the discharge stops until the next window (the operator draws
  down once a window [A]). Outside the windows nothing is discharged.
- **Discharge (replay):** the day's discharge comes from a dated series (the DMR flows) instead, in or out of a window; what the cells can't
  supply above their lowest depths is reported as unmet.
- **Overflow:** water above the last cell's dike top (its highest operating depth plus freeboard) leaves as an unpermitted overflow,
  reported on its own.
- **Mass:** each constituent is mixed through each cell. What leaves a cell (seepage, transfer, discharge, overflow) leaves at the cell's new
  concentration; evaporation leaves its mass behind; an optional first-order loss per constituent [A] (nitrogen in a facultative lagoon is
  not conservative) is reported as transformed.

Cell geometry: a square cell with side slopes s (horizontal : vertical) [A]. Given its surface area at its highest operating depth H, its
bottom side is b = sqrt(area) - 2 s H, its area at depth h is (b + 2 s h)^2 and its volume ((b + 2 s h)^3 - b^3) / (6 s).

[A] marks assumptions, listed in LAGOON_PARAMETERS with their defaults; docs/research/wastewater-lagoon-evidence.md has the sources.
"""
import math

from waterledger_models.ponds import physics
from waterledger_models.ponds.physics import CP, LV, RHO, T_MIN

FT = 0.3048
GALLON = 0.003785411784
ACRE = 4046.8564224
SEAL_MM_DAY = 500 * GALLON / ACRE * 1000.0      # Ten States Standards' 500 gallons an acre a day, 0.468 mm a day

# Defaults [A], each settable in a component's parameters (sources: docs/research/wastewater-lagoon-evidence.md).
LAGOON_PARAMETERS = {
    "min_depth_m": 2 * FT,          # lowest operating depth: MIG580000 I.A.2.c.3 (2 ft in every cell), Ten States Standards 93.416 [A]
    "max_depth_m": 6 * FT,          # highest operating depth: Ten States Standards 93.416(a) (6 ft) [A]
    "freeboard_m": 3 * FT,          # dike top above the highest operating depth: Ten States Standards 93.415 (3 ft; MIG580000 keeps 2) [A]
    "side_slope": 3.0,              # inner slopes, horizontal : vertical: a common earthen dike's 3:1, not checked in a standard [A]
    "seepage_mm_day": SEAL_MM_DAY,  # through the bottom: Ten States Standards 93.422, under 500 gallons an acre a day [A]
    "drawdown_m_day": 1 * FT,       # most the discharging cell's level falls in a day: MIG580000 I.A.2.c.1 (less than 1 ft a day) [A]
    "outlet_max_m3_s": math.inf,    # the outlet's or pump's capacity, m3 s-1 (none by default) [A]
    "event_days": 10.0,             # a discharge event's most days: MIG580000 I.A.1.e (10 days in any 14) [A]
    "rest_days": 7.0,               # days between events: MIG580000 I.A.1.e (at least 7) [A]
    "albedo": physics.POND_PARAMETERS["albedo"],
    "emissivity": physics.POND_PARAMETERS["emissivity"],
    "wind_height_m": physics.POND_PARAMETERS["wind_height_m"],
}
# A permit's discharge windows, (first day, last day) as MM-DD, both included (MIG580000's seasons, docs/research) [A].
PERMIT_WINDOWS = (("03-01", "05-31"), ("10-01", "12-31"))
MODES = ("permit", "replay")


class Cell:
    """One cell's shape: a square basin with side slopes."""

    def __init__(self, area_m2, max_depth_m, min_depth_m, freeboard_m, side_slope):
        self.area, self.hmax, self.hmin, self.top, self.s = area_m2, max_depth_m, min_depth_m, max_depth_m + freeboard_m, side_slope
        self.b = math.sqrt(area_m2) - 2.0 * side_slope * max_depth_m
        if not self.b > 0:
            raise ValueError(f"a cell of {area_m2:g} m2 at {max_depth_m:g} m deep with {side_slope:g}:1 slopes has no bottom: "
                             "give a larger area, a shallower depth or steeper slopes")
        if not 0 <= min_depth_m < max_depth_m:
            raise ValueError("a cell's lowest operating depth must be at least 0 and below its highest")
        self.vmin, self.vmax, self.vtop = self.volume(self.hmin), self.volume(self.hmax), self.volume(self.top)

    def volume(self, h):
        if self.s == 0:
            return self.b * self.b * h
        return ((self.b + 2.0 * self.s * h) ** 3 - self.b ** 3) / (6.0 * self.s)

    def depth(self, v):
        v = max(v, 0.0)
        if self.s == 0:
            return v / (self.b * self.b)
        return ((6.0 * self.s * v + self.b ** 3) ** (1.0 / 3.0) - self.b) / (2.0 * self.s)

    def surface(self, v):
        """Surface area at a volume, m2 (the slope carries on above the dike top: overflow keeps it there)."""
        side = self.b + 2.0 * self.s * self.depth(v)
        return side * side


# Weather a framework may not supply (Basin Ledger's user forcing gives air temperature and humidity only), each used where its input is NaN.
FALLBACK_WIND_M_S = 3.0             # wind at wind_height_m, m s-1: a lowland Great Lakes mean [A]
CLEARNESS = 0.5                     # shortwave at the ground over extraterrestrial: Angstrom's 0.25 + 0.50 n/N at half the sunshine hours
                                    # (FAO-56 eq. 35's defaults) [A]


def extraterrestrial(latitude, doy):
    """Daily mean extraterrestrial shortwave, W m-2 (FAO-56 eq. 21-25)."""
    phi = math.radians(latitude)
    dr = 1.0 + 0.033 * math.cos(2.0 * math.pi * doy / 365.0)
    decl = 0.409 * math.sin(2.0 * math.pi * doy / 365.0 - 1.39)
    ws = math.acos(min(max(-math.tan(phi) * math.tan(decl), -1.0), 1.0))
    return 1367.0 / math.pi * dr * (ws * math.sin(phi) * math.sin(decl) + math.cos(phi) * math.cos(decl) * math.sin(ws))


def fallback_shortwave(latitude, doy):
    """Shortwave down at the ground on a day of the year, W m-2, at CLEARNESS [A]."""
    return CLEARNESS * extraterrestrial(latitude, doy)


def fallback_longwave(air, ea, cloud):
    """Longwave down, W m-2: Brutsaert's (1975) clear sky, 1.24 (ea / T)^(1/7) with ea in hPa, raised for a cloud share as Crawford and
    Duchon (1999): emissivity = cloud + (1 - cloud) x clear [A]."""
    tk = air + 273.15
    clear = 1.24 * (max(ea, 0.0) / tk) ** (1.0 / 7.0)
    e = cloud + (1.0 - cloud) * clear
    return e * physics.SIGMA * tk ** 4


def cloud_share(sw, latitude, doy):
    """The cloud share from the day's shortwave against a clear sky (FAO-56's 0.75 of extraterrestrial), 0 to 1."""
    clear = 0.75 * extraterrestrial(latitude, doy)
    return min(max(1.0 - sw / clear, 0.0), 1.0) if clear > 0 else 1.0


def in_window(month_day, windows):
    """Whether a day ('MM-DD') falls in any window; a window whose first day is after its last runs over the new year."""
    for a, b in windows:
        if (a <= month_day <= b) if a <= b else (month_day >= a or month_day <= b):
            return True
    return False


def step(s, w, cells, dt, p):
    """One step of the lagoon.

    s      state: volumes [m3 per cell], mass {constituent: [kg per cell]}, temperature (C), drawn (this window's drawdown is done),
           event (days into the discharge event), rest (days since the last discharge)
    w      the step's weather and water: air (C), ea (hPa), pressure_hpa, sw and lw (W m-2 down), u2 (m s-1 at 2 m), rain (mm s-1),
           inflow (m3 s-1), inflow_c (C), conc {constituent: kg m-3 in the inflow}, loss {constituent: d-1},
           discharge: None for the permit rule or the day's discharge wanted (m3 s-1, replay); window (bool); limit (m3 s-1)
    cells  [Cell]; p the parameters
    Returns (new state, fluxes): flows in m3 s-1, heat in W, mass in kg s-1, plus the terms the balances close with.
    """
    n = len(cells)
    v0 = list(s["volumes"])
    t0 = s["temperature"]
    a = [c.surface(v) for c, v in zip(cells, v0)]
    area = sum(a)
    big_v0 = sum(v0)
    q_in = max(w["inflow"], 0.0)
    rain = [x * w["rain"] / 1000.0 for x in a]
    seep = [x * p["seepage_mm_day"] / 1000.0 / 86400.0 for x in a]

    def terms(t):
        return physics.surface(t, w["air"], w["ea"], w["pressure_hpa"], w["sw"], w["lw"], w["u2"], p)

    def residual(t):
        sw, lw, out, ev, cond = terms(t)
        advected = RHO * CP * (q_in * (w["inflow_c"] - t) + sum(rain) * (w["air"] - t))
        return RHO * CP * big_v0 * (t - t0) - dt * (area * (sw + lw - out - ev - cond) + advected)

    t = physics._solve(residual, t0)
    freeze = 0.0
    if t < T_MIN:                        # ice isn't modelled: held at 0 C, the heat that takes reported (as the other ponds)
        t = T_MIN
        freeze = residual(T_MIN) / dt
    parts = terms(t)
    evap = [x * parts[3] / (LV * RHO) for x in a]

    # the cells' own gains and losses, then the water between them
    v = [v0[i] + dt * ((q_in if i == 0 else 0.0) + rain[i] - evap[i] - seep[i]) for i in range(n)]
    transfer = [0.0] * max(n - 1, 0)    # m3 over the step through each link, cell i to cell i + 1
    for i in range(n - 1):               # above the highest operating depth: on to the next cell
        x = max(v[i] - cells[i].vmax, 0.0)
        v[i] -= x
        v[i + 1] += x
        transfer[i] += x
    for i in range(n - 1, 0, -1):        # below the lowest: topped up from the cell before, as it can
        x = min(max(cells[i].vmin - v[i], 0.0), max(v[i - 1] - cells[i - 1].vmin, 0.0))
        v[i - 1] -= x
        v[i] += x
        transfer[i - 1] += x

    # discharge from the last cell, the cells before sending what it lacks down the series
    last = n - 1
    drawn = s.get("drawn", False) and w["window"]
    if w["discharge"] is None:
        event, rest = s.get("event", 0.0), s.get("rest", math.inf)
        go = w["window"] and not drawn and event < p["event_days"] and (event > 0 or rest >= p["rest_days"])
        want = min(p["drawdown_m_day"] * a[last] / 86400.0, p["outlet_max_m3_s"]) if go else 0.0
    else:
        want = max(w["discharge"], 0.0)
    want = min(want, max(w["limit"], 0.0))
    room = [max(v[i] - cells[i].vmin, 0.0) for i in range(n)]
    out = min(want * dt, sum(room))
    need = max(out - room[last], 0.0)
    for j in range(last - 1, -1, -1):
        if need <= 0.0:
            break
        x = min(need, room[j])
        v[j] -= x
        v[last] += x                     # through the cells between, which it leaves as it came
        for k in range(j, last):
            transfer[k] += x
        need -= x
    v[last] -= out
    if w["discharge"] is None and w["window"] and sum(room) - out <= 1e-9 * sum(c.vmax for c in cells):
        drawn = True                     # down to the lowest depths: done until the next window [A]
    overflow = max(v[last] - cells[last].vtop, 0.0)
    v[last] -= overflow
    for i, x in enumerate(v):
        if x < 0.0:
            raise RuntimeError(f"the lagoon's cell {i + 1} ran dry: its seepage and evaporation outran its inflow for its size")
    freeboard_used = max(v[last] - cells[last].vmax, 0.0)

    # mass, cell by cell down the series, each well mixed, leaving at its new concentration
    outs = [seep[i] * dt + (transfer[i] if i < last else out + overflow) for i in range(n)]
    mass, m_out, m_ground, m_stream, m_lost, m_in = {}, {}, {}, {}, {}, {}
    for k, m0 in s["mass"].items():
        c_in = w["conc"].get(k, 0.0)
        kd = w["loss"].get(k, 0.0) / 86400.0
        new, ground, lost = [], 0.0, 0.0
        carried = q_in * c_in * dt                   # what comes into the cell over the step, kg
        for i in range(n):
            if v[i] > 0.0:
                m1 = (m0[i] + carried) / (1.0 + outs[i] / v[i] + kd * dt)
                c1 = m1 / v[i]
            elif outs[i] > 0.0:          # a cell left empty: its mass went with what left it
                m1, c1 = 0.0, (m0[i] + carried) / outs[i]
            else:                        # dried to nothing with no outflow: the mass stays on its floor
                m1, c1 = m0[i] + carried, 0.0
            new.append(m1)
            ground += seep[i] * dt * c1
            lost += kd * dt * m1
            carried = (transfer[i] if i < last else 0.0) * c1
            if i == last:
                stream = (out + overflow) * c1
        mass[k] = new
        m_in[k] = q_in * c_in
        m_ground[k] = ground / dt
        m_stream[k] = stream / dt
        m_out[k] = (ground + stream) / dt
        m_lost[k] = lost / dt
    v_total = sum(v)
    f = {
        "inflow": q_in, "rain": sum(rain), "evaporation": sum(evap), "seepage": sum(seep), "discharge": out / dt, "overflow": overflow / dt,
        "discharge_wanted": want, "unmet": want - out / dt if w["discharge"] is not None else 0.0, "window": w["window"],
        "transfer": [x / dt for x in transfer], "volumes": v, "volume": v_total, "freeboard_used": freeboard_used,
        "area": sum(c.surface(x) for c, x in zip(cells, v)), "depths": [c.depth(x) for c, x in zip(cells, v)], "temperature": t,
        "shortwave": area * parts[0], "longwave_in": area * parts[1], "longwave_out": area * parts[2], "evaporation_heat": area * parts[3],
        "conduction": area * parts[4], "freeze_heat": freeze,
        "heat_in_water": RHO * CP * (q_in * w["inflow_c"] + sum(rain) * w["air"]),      # enthalpy above 0 C carried in and out by the water
        "heat_out_water": RHO * CP * (sum(evap) + sum(seep) + (out + overflow) / dt) * t,
        "stored_heat_change": RHO * CP * (v_total * t - big_v0 * t0) / dt,
        "mass_in": m_in, "mass_out": m_out, "mass_to_ground": m_ground, "mass_to_stream": m_stream, "mass_lost": m_lost,
    }
    days = dt / 86400.0
    if out > 0.0:
        event, rest = s.get("event", 0.0) + days, 0.0
    else:
        event, rest = 0.0, s.get("rest", math.inf) + days
    return {"volumes": v, "mass": mass, "temperature": t, "drawn": drawn, "event": event, "rest": rest}, f


def check(p):
    """Refuse parameters the step can't use."""
    for k in ("max_depth_m", "drawdown_m_day", "event_days"):
        if not p[k] > 0:
            raise ValueError(f"{k} must be positive")
    for k in ("min_depth_m", "freeboard_m", "side_slope", "seepage_mm_day", "outlet_max_m3_s", "rest_days"):
        if not p[k] >= 0:
            raise ValueError(f"{k} can't be negative")
    if not p["min_depth_m"] < p["max_depth_m"]:
        raise ValueError("min_depth_m must be below max_depth_m")
