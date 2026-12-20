"""Dated phases of power supply (design 0030, part D): a plan whose supply changes on dated steps, such as a gas bridge until the grid
connection, judged on its years rather than on the worse of its phases.

A phased plan is an ordered list of (start date, 0014 Scenario) and, optionally, the campus's build-out as load multipliers by date, in the
schedule format Basin Ledger reads for a phased user (basinledger.phases: [{from = "YYYY-MM-DD", mw, multiplier}], the user off before its
first phase). Each supply phase lasts until the next one starts, the last until the horizon's end. The horizon starts at the first phase and
runs `horizon_years` [A: 20, the campus's life; 0030 decision 7], counted in years of 365.25 days, the runs' 8,766-hour year
(scenario.HOURS_A_YEAR).

The horizon is cut into segments wherever a supply phase or a load step starts, so each segment has one scenario and one load multiplier.
Segments tile the horizon: no gap, no overlap, their days summing to the horizon's. A segment's results are its scenario's annual results at
its load multiplier; a calendar year's are its segments' annual results times the share of the year each covers (days / 365.25); a phase's
and the horizon's totals are the sum over their segments of annual results times years. So totals equal the sum of the by-year rows, and part
years count pro rata.

Sizing (0014 decision 6) is done once per phase, at the highest load multiplier the phase sees [A: a plant is built for the largest load it
will carry in that phase]; the phase's segments run with those sizes at their own load. A gas plant whose units aren't given and whose
technology, design and unit size match the previous phase's plant is that plant, kept as built: it takes its units (`carries`). So a bridge's
engines on standby or kept firm after the connection are the engines it ran on.

A bridge (bridge()): on-site gas from the start [A: engines on radiators, Gas("engine", "dry") in 20 MW units, the default bridge plant; 0030 part D, from
the bridge plants built so far, 0023], islanded by default, then the grid from the connection date with the gas plant removed, on standby or
kept firm. On standby the plant runs STANDBY_HOURS a year [A: 100, the federal limit on maintenance and readiness runs for emergency engines,
40 CFR 60.4211(f)(2) (compression ignition) and 60.4243(d)(2) (spark ignition), to verify; 0008 part 4's testing hours; a place's grid outage
hours, EIA-861 SAIDI, can be added through standby_hours] spread evenly, serving the load up to its units in those hours (scenario.standby_hours).
Kept firm, it carries the load up to its units every hour (or `firm_mw`), with the grid taking the rest.

Every phase runs in one Monte Carlo on the same weather draws (common random numbers, as 0007 compares plants): the place's hours, the
campus's draws and the supply's own draws by index (scenario.Supply), so the difference between phases is the plan, not the weather.
"""
import datetime as dt
from dataclasses import dataclass, replace

from waterledger_models.supply.scenario import HOURS_A_YEAR, Gas, Scenario

DAYS_A_YEAR = HOURS_A_YEAR / 24.0        # 365.25: the runs' year
HORIZON_YEARS = 20.0                     # [A] the campus's life (0030, decision 7)
STANDBY_HOURS = 100.0                    # [A] maintenance and readiness runs a year (module docstring)
BRIDGE_ENGINE_MW = 20.0                  # [A] a bridge engine's unit size, as the research note's overbuild arithmetic takes it
                                         # (docs/research/power-supply-water.md); gas.physics has no engine unit size of its own (300 MW)
AFTER = ("removed", "standby", "firm")


def _date(x, where):
    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    try:
        return dt.date.fromisoformat(str(x))
    except ValueError:
        raise ValueError(f"{where}: {x!r} is not a date (YYYY-MM-DD)") from None


def _number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


@dataclass(frozen=True)
class LoadStep:
    """The campus's load from `start` as a multiple of the site's own."""
    start: dt.date
    multiplier: float


def load_schedule(phases, it_mw=None):
    """Basin Ledger's phases format as LoadSteps: a list of {from, mw, multiplier}, dates increasing. `mw` is the campus's IT capacity in the
    phase, a multiplier of mw / it_mw on the site's load [A: the campus's electricity scales with its IT capacity], kept by later phases that
    don't give one, as Basin Ledger keeps a phase's config; `multiplier` (default 1) scales it in that phase only. The campus is off before the
    first phase. `config` (another design) is refused: an estimate has one design."""
    if not isinstance(phases, (list, tuple)) or not phases:
        raise ValueError('load: a list of {from = "YYYY-MM-DD", mw, multiplier}')
    out, size = [], 1.0
    for p in phases:
        if not isinstance(p, dict) or "from" not in p:
            raise ValueError(f"load: each phase has from (a date) and may have mw and multiplier; got {p!r}")
        if "config" in p:
            raise ValueError("load: a phase's config (another design or setting) is Basin Ledger's; here a phase changes the load only")
        if set(p) - {"from", "mw", "multiplier"}:
            raise ValueError(f"load: each phase has from, mw and multiplier only; got {p!r}")
        start = _date(p["from"], "load")
        if out and start <= out[-1].start:
            raise ValueError(f"load: phases' dates must increase ({out[-1].start}, then {start})")
        if "mw" in p:
            if not _number(p["mw"]) or p["mw"] < 0:
                raise ValueError(f"load: a phase's mw is a capacity, MW >= 0; got {p['mw']!r}")
            if not it_mw:
                raise ValueError("load: a phase's mw needs the site's IT capacity")
            size = float(p["mw"]) / float(it_mw)
        m = p.get("multiplier", 1.0)
        if not _number(m) or m < 0:
            raise ValueError(f"load: a phase's multiplier is a number >= 0; got {m!r}")
        out.append(LoadStep(start, size * float(m)))
    return out


@dataclass
class Phased:
    """A supply plan in dated phases: `phases` an ordered list of (start date, Scenario), `load` the campus's build-out in Basin Ledger's
    format (None: the site's own load throughout), `horizon_years` from the first phase's start."""
    phases: list
    load: list | None = None
    horizon_years: float = HORIZON_YEARS
    names: list | None = None            # a name for each phase (default phase1, phase2, ...)

    def __post_init__(self):
        if not self.phases:
            raise ValueError("a phased plan needs at least one phase")
        ps = []
        for k, item in enumerate(self.phases):
            if not (isinstance(item, (tuple, list)) and len(item) == 2 and isinstance(item[1], Scenario)):
                raise ValueError(f"phase {k + 1}: (start date, supply.scenario.Scenario); got {item!r}")
            start = _date(item[0], f"phase {k + 1}")
            if ps and start <= ps[-1][0]:
                raise ValueError(f"phases' dates must increase ({ps[-1][0]}, then {start})")
            if item[1].load_multiplier != 1.0:
                raise ValueError(f"phase {k + 1}: the build-out goes in `load`, not in a scenario's load_multiplier")
            ps.append((start, item[1]))
        self.phases = ps
        if not (_number(self.horizon_years) and self.horizon_years > 0):
            raise ValueError("horizon_years is a number of years > 0")
        if self.names is None:
            self.names = [f"phase{k + 1}" for k in range(len(ps))]
        if len(self.names) != len(ps) or len(set(self.names)) != len(ps):
            raise ValueError("names: one distinct name for each phase")

    @property
    def start(self):
        return self.phases[0][0]

    @property
    def end(self):
        """The horizon's end, exclusive: the start plus horizon_years of 365.25 days, to the day."""
        return self.start + dt.timedelta(days=round(self.horizon_years * DAYS_A_YEAR))


@dataclass(frozen=True)
class Segment:
    """A stretch of the horizon with one supply phase and one load multiplier: [start, end), `days` long, `years` = days / 365.25."""
    start: dt.date
    end: dt.date
    phase: int
    multiplier: float

    @property
    def days(self):
        return (self.end - self.start).days

    @property
    def years(self):
        return self.days / DAYS_A_YEAR


def _at(steps, d):
    """The load multiplier on date d: 0 before the first step (the campus off), else the latest step's."""
    m = 0.0
    for s in steps:
        if s.start <= d:
            m = s.multiplier
    return m


def segments(plan, it_mw=None):
    """The horizon cut where a phase or a load step starts: Segments in order, tiling [plan.start, plan.end)."""
    steps = load_schedule(plan.load, it_mw) if plan.load is not None else [LoadStep(plan.start, 1.0)]
    start, end = plan.start, plan.end
    cuts = sorted({start, end} | {s for s, _ in plan.phases if start < s < end} | {s.start for s in steps if start < s.start < end})
    out = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        k = max(i for i, (s, _) in enumerate(plan.phases) if s <= a)
        out.append(Segment(a, b, k, _at(steps, a)))
    return out


def same_plant(a, b):
    """Whether gas plant b, with no units of its own, is plant a kept as built: the same technology, design and unit size."""
    return (a is not None and b is not None and b.units is None and a.technology == b.technology and a.design == b.design
            and a.unit_mw == b.unit_mw)


def sizing_scenarios(plan, segs):
    """{phase index: Scenario at the highest load multiplier its segments see} for the phases the campus is on in; and {phase index:
    the earlier phase index whose plant it carries}."""
    out, carries = {}, {}
    for k, (_, sc) in enumerate(plan.phases):
        mult = max((s.multiplier for s in segs if s.phase == k), default=0.0)
        if mult > 0:
            out[k] = replace(sc, load_multiplier=mult)
        if k > 0 and same_plant(plan.phases[k - 1][1].gas, sc.gas):
            carries[k] = carries.get(k - 1, k - 1)
    return out, carries


def fixed(sized, multiplier):
    """A sized phase's scenario at a segment's load: sizes fixed (shares dropped so nothing is sized again), the load the segment's."""
    return replace(sized, pv_share=None, wind_share=None, load_multiplier=multiplier)


def by_year(segs):
    """[(calendar year, [(segment index, years of it in that year)])] over the horizon: each segment's days split at January 1."""
    rows = {}
    for i, s in enumerate(segs):
        a = s.start
        while a < s.end:
            b = min(s.end, dt.date(a.year + 1, 1, 1))
            rows.setdefault(a.year, []).append((i, (b - a).days / DAYS_A_YEAR))
            a = b
    return sorted(rows.items())


def bridge(start, connection, gas=None, after="removed", standby_hours=STANDBY_HOURS, firm_mw=None, residual="none", load=None,
           horizon_years=HORIZON_YEARS):
    """A gas bridge: on-site gas from `start` (default engines on radiators [A]), islanded unless `residual` says otherwise, then the grid from
    `connection` with the plant removed, on standby (`standby_hours` a year) or kept firm (up to its units every hour, or `firm_mw`)."""
    if after not in AFTER:
        raise ValueError(f"after is one of {AFTER}")
    gas = Gas("engine", "dry", unit_mw=BRIDGE_ENGINE_MW) if gas is None else gas
    first = Scenario(residual=residual, gas=gas)
    if after == "removed":
        then = Scenario()
    elif after == "standby":
        then = Scenario(residual="grid", gas=replace(gas, standby_hours=standby_hours, firm_mw=None))
    else:
        then = Scenario(residual="grid", gas=replace(gas, firm_mw=firm_mw, standby_hours=None))
    return Phased([(start, first), (connection, then)], load=load, horizon_years=horizon_years, names=["bridge", f"grid_{after}"])
