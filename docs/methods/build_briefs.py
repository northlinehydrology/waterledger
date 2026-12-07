"""Write a short methods brief (PDF, two pages) for each state Water Ledger covers, from that state's published snapshot, so
every count, station and report year in a brief comes from the data it describes.

    uv run python docs/methods/build_briefs.py [MI OH ...]      -> docs/methods/<st>.pdf (default: every state in states.toml)

Text that is the same for every state lives here; anything state-specific is read from the snapshot (manifest, places,
supply, wastewater, receiving, climate, energy).
"""
import collections, json, os, sys, tomllib

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, KeepTogether, Spacer, Table, TableStyle

from waterledger.national.data import fetch_snapshot

HERE = os.path.dirname(os.path.abspath(__file__))
STATES = tomllib.load(open(os.path.join(HERE, "..", "..", "states.toml"), "rb"))       # the states built, with each one's example place and ATTAINS agency
NAMES = {st: s["name"] for st, s in STATES.items()}
EXAMPLES = {st: s["example"] for st, s in STATES.items()}
DESIGNS = (("towers", "Cooling towers"), ("hybrid", "Hybrid"), ("assist", "Dry with pads on hot days"), ("dry", "Dry (no evaporation)"))     # by how heat leaves (Nov 15, 2026)
EXAMPLE_MW = 300
AGENCIES = {s["attains"]: s["agency"] for s in STATES.values()}
INK, MUTED, ACCENT, LINE = colors.HexColor("#142231"), colors.HexColor("#5A6672"), colors.HexColor("#1C6B8A"), colors.HexColor("#D8DCDB")
H1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=INK, spaceAfter=2)
SUB = ParagraphStyle("sub", fontName="Helvetica", fontSize=9, leading=12, textColor=MUTED, spaceAfter=8)
H2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=10.5, leading=13, textColor=ACCENT, spaceBefore=8, spaceAfter=3)
BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=8.8, leading=11.6, textColor=INK, alignment=TA_LEFT, spaceAfter=3)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=7.8, leading=10, textColor=MUTED)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8, leading=10, spaceAfter=0)
CELLB = ParagraphStyle("cellb", parent=CELL, fontName="Helvetica-Bold")


def load(state):
    folder = fetch_snapshot(state)
    j = lambda n: json.load(open(os.path.join(folder, n + ".json"), encoding="utf-8"))
    return folder, j("manifest"), j("places")["places"], j("supply"), j("wastewater")["plants"], j("receiving"), j("climate"), j("energy")


def table(rows, widths):
    t = Table([[Paragraph(str(c), CELLB if i == 0 else CELL) for c in r] for i, r in enumerate(rows)], colWidths=[w * inch for w in widths])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.6, ACCENT), ("LINEBELOW", (0, 1), (-1, -1), 0.3, LINE),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]))
    return t


def pct(x):
    if x is None:
        return "n/a"
    return f"{100 * x:.1f}%" if 0.99 < x < 1 else f"{100 * x:.0f}%"          # 99.7% is not 100%


def mgd(r):
    f = lambda x: "<0.01" if x < 0.005 else f"{x:.2f}"
    return "<0.01" if r.p90 < 0.005 else f"{f(r.p50)} ({f(r.p10)}-{f(r.p90)})"


def example(state):
    """The worked example: EXAMPLE_MW at one place in the state, every cooling design."""
    import waterledger as wl
    place = wl.place(EXAMPLES[state])
    rows = [["Design", "Withdrawn, average day", "Withdrawn, peak day", "Consumed, average day", "Source / wastewater"]]
    for c, label in DESIGNS:
        e = wl.Site(place=place, facility=wl.DataCenter(it_mw=EXAMPLE_MW, cooling=c)).estimate()
        rows.append([label, mgd(e.water.withdrawn.avg), mgd(e.water.withdrawn.peak_day), mgd(e.water.consumed.avg),
                     f"{e.site.source} / {e.site.wastewater}"])
    return place, rows


def brief(state):
    folder, m, places, supply, plants, rec, clim, en = load(state)
    name = NAMES.get(state, state)
    words = {"places": "cities, towns and villages", "subdivisions": "townships"} | {k: v for k, v in STATES.get(state, {}).items() if k in ("places", "subdivisions")}
    mi = state == "MI"
    levels = collections.Counter(p["level"] for p in places)
    cov = (m.get("checks") or {}).get("coverage", {})
    divs = clim["divisions"]
    ncell = len(m.get("cells", {})) - 1 if m.get("cells") else 0                 # model 1.8: cells/index.json is listed too
    corr = m.get("correction", {})
    shore = sorted({a["name"].title() for a in corr.get("anchors", [])})
    att = rec.get("attains") or {}
    agency = AGENCIES.get(att.get("organization"), att.get("organization", ""))
    out = os.path.join(HERE, f"{state.lower()}.pdf")
    doc = SimpleDocTemplate(out, pagesize=letter, leftMargin=0.75 * inch, rightMargin=0.75 * inch, topMargin=0.6 * inch, bottomMargin=0.6 * inch,
                            title=f"Water Ledger {name}: methods brief", author="Northline Hydrology")
    S = [Paragraph(f"Water Ledger {name}: methods brief", H1),
         Paragraph(f"Model version {m['model_version']} · data snapshot {m['date']} · waterledger.org · github.com/northlinehydrology/waterledger", SUB)]

    S += [Paragraph("What it estimates", H2),
          Paragraph(f"For any {'city or township' if mi else 'city, town, village, township or county'} in {name}, Water Ledger estimates the water a data center campus of a "
                    "given size and cooling design would withdraw, consume and return on an average day and on a 1-in-10-year peak day, and "
                    "compares it with the local water system, sewer plant, downstream waters and electric utility. All inputs are public data.", BODY)]

    rows = [["Category", "Source", f"In {name}"],
            ["Places", "Census TIGERweb: county subdivisions (Michigan's cities and townships)" if mi else
             "Census TIGERweb: incorporated places; county subdivisions that are governments; counties",
             f"{len(places):,} places" + ("" if mi else ": " + "; ".join(f"{levels[k]:,} {w}" for k, w in
                                             (("place", words["places"]), ("township", words["subdivisions"]), ("county", "counties")) if levels.get(k)))],
            ["Water supply", "EPA community water system service areas, with SDWIS population and connections",
             f"{len(supply['systems']):,} systems; {pct(cov.get('water_system'))} of places have one mapped" if cov else f"{len(supply['systems']):,} systems"],
            ["Wastewater", "EPA Clean Watersheds Needs Survey 2022 (design flow) matched to ECHO (recent flow, receiving water)",
             f"{len(plants):,} plants" + (f"; {pct(cov.get('sewer_plant_within_40km'))} of places have one within 40 km" if cov else "")],
            ["Receiving waters", f"USGS Watershed Boundary Dataset; EPA ATTAINS ({agency}, {att.get('cycle', '')} report)",
             f"{len(rec['downstream']):,} watersheds with a downstream path; {len(rec['reaches']):,} watersheds on those paths"],
            ["Climate", "Copernicus ERA5, 1995-2024, at each place's 0.25-degree cell (the nearest at least half land), corrected toward nearby NOAA "
             "and Environment and Climate Change Canada stations; " + ("eight Michigan regions" if mi else "NOAA stations by climate division") +
             " for rainfall and road salt; Atlas 14 design storms; Climate at a Glance rainfall",
             f"{ncell} cells, {corr.get('cells_corrected', 0)} corrected toward stations; {len(divs)} {'regions' if mi else 'climate divisions'}"],
            ["Energy", "MPSC territories; EIA-861 sales and peaks" if mi else
             "HIFLD retail service territories (PNNL copy); EIA-861 sales and peaks; EIA-923 plant reports for power-plant water",
             f"{len(en['loads'])} utilities with loads; grid regions: {', '.join(sorted(en['grid_water']))}"]]
    S += [Paragraph("Data", H2), table(rows, [1.0, 3.6, 2.4])]

    S += [Paragraph("Overall method (all states)", H2),
          Paragraph("<b>Weather (model 1.9).</b> Each place takes its hourly temperature and dew point, 1995-2024, from its own ERA5 grid "
                    "cell (0.25 degrees, about 10 km away), or the nearest cell at least half land where its own is mostly water. Its weather is "
                    "corrected month by month and by time of day toward up to four weather stations within 100 km: where the cell is under 90% "
                    "land, stations near the shore, since ERA5 runs cool beside lakes and the sea; elsewhere, stations inland. Hybrid and assist estimates "
                    "depend most on the hottest hours, and so on this.", BODY),
          Paragraph("<b>Cooling water.</b> Hourly temperature and humidity drive the heat rejected by the campus under four "
                    "cooling designs: cooling towers; hybrid, evaporative in warm weather only; dry coolers with adiabatic pre-cooling above "
                    "a switch temperature (20-30 C, assumed); and closed loop with no evaporative cooling. Evaporation is the heat load "
                    "times the evaporative fraction of Rutberg et al. (2011), as used in the USGS cooling tower method. Blowdown is evaporation "
                    "divided by cycles of concentration minus one (DOE FEMP).", BODY),
          Paragraph("<b>Uncertainty.</b> Each estimate is 400 Monte Carlo runs, sampling 17 cooling parameters from published or estimated "
                    "ranges; estimated ranges are marked [A]. We report the 10th, 50th and 90th percentiles. The peak day is the 1-in-10-year "
                    "maximum day, taken as the 90th percentile of the annual maximum daily withdrawal.", BODY),
          Paragraph("<b>Other water.</b> Staff use, 10-30 gallons a person a day, scaled to the number of people on site; maintenance and "
                    "cleaning, up to 2,000 gallons a day plus 2-20 per MW, bracketed by applicants' projections; and make-up water for closed "
                    "loops, which lose 1-5% of their volume a year to leaks.", BODY),
          Paragraph("<b>Source and wastewater.</b> If a community water system is mapped in the place, the campus is served by it. If not, a "
                    "closed loop connects to the nearest system serving more than 3,300 people when it is within 10 km; all other cases use new "
                    "wells. Discharge goes to the nearest sewer plant if it is within reach and, for evaporative designs, has enough unused "
                    "capacity for the blowdown. Otherwise closed loops use an on-site septic system and evaporative designs discharge directly.", BODY),
          Paragraph("<b>Downstream.</b> The place's main HUC-12 watershed is traced downstream for up to 25 watersheds, across state lines "
                    "where needed, with the EPA-listed impairments and TMDLs for each.", BODY),
          Paragraph("<b>Electricity use.</b> Worked out hour by hour from the same weather and heat balance as the cooling water (after Lei and Masanet 2022): computers, power losses, "
                    "fans, pumps, and chillers when outside air is too warm. Some inputs are assumptions, marked [A], including how much of a campus is liquid-cooled.", BODY),
          Paragraph("<b>Electricity.</b> Utilities come from the national retail territory layer, ordered by number of customers because "
                    "it draws many small utilities as whole counties. Power-plant water is each state's own: 2024 plant reports to EIA, with "
                    "a plant energy balance on the fleet's 2024 heat rates where a report is implausible or missing (Macknick et al. 2012 for cooling "
                    "reservoirs), weighted for imports, updated with 2022 reports "
                    "and Siddik et al. (2024) on the same basis. States can add their own layers (reported water use, wells, "
                    "coldwater streams, state rules) on top of this method.", BODY)]

    S += [Paragraph(f"What is specific to {name}", H2)]
    if mi:
        S += [Paragraph(f"<b>Weather.</b> {ncell} ERA5 cells for its 1,541 places; {corr.get('cells_corrected', 0)} cells corrected toward "
                        f"{len(shore)} stations: {', '.join(shore)}. Michigan's eight regions stay for road salt and golf.", BODY),
              Paragraph("<b>Places and electricity.</b> Cities and townships only (county subdivisions); utility territories from the "
                        "Michigan Public Service Commission.", BODY),
              Paragraph("<b>State layers.</b> EGLE reported water use by county and sector, domestic wells (EGLE Wellogic), designated "
                        "trout streams (Michigan DNR), Great Lakes lake-source cooling, and Michigan rules (Part 327 withdrawals, Part 22 "
                        "septic limits, Part 91 soil erosion, Rule 57 and temperature standards). waterledger.org also tracks Michigan data "
                        "center proposals and moratoria.", BODY)]
    else:
        n = collections.Counter(v["station"] for v in divs.values())
        st = "; ".join(f"{k.title()}" + (f" ({c} divisions)" if c > 1 else "") for k, c in n.items())
        S += [Paragraph(f"{name} follows the overall method with national data throughout. What is particular to it:", BODY),
              Paragraph(f"<b>Weather.</b> {ncell} ERA5 cells; {corr.get('cells_corrected', 0)} cells corrected toward "
                        f"{len(shore)} stations: {', '.join(shore) or 'none'}. Rainfall and road salt come from {len(divs)} NOAA climate divisions, "
                        f"with these stations: {st}.", BODY),
              Paragraph("<b>Places.</b> " + "; ".join(f"{levels[k]:,} {w}" for k, w in (("place", words["places"]),
                        ("township", words["subdivisions"] + " that are governments"), ("county", "counties")) if levels.get(k)) +
                        ". Counties are included so that unincorporated land is covered.", BODY)]
        if STATES.get(state, {}).get("weather_check"):
            S += [Paragraph("<b>Weather check.</b> " + STATES[state]["weather_check"], BODY)]
        S += [Paragraph(f"<b>Water quality.</b> Impairments and TMDLs from {agency}'s {att.get('cycle', '')} integrated "
                        "report, through EPA ATTAINS.", BODY),
              Paragraph(f"<b>Not yet added:</b> {name}'s reported water use by sector, domestic wells, coldwater streams, lake-source "
                        "cooling and state rules.", BODY)]

    place, rows = example(state)
    S += [Paragraph(f"Example: {EXAMPLE_MW} MW of IT capacity in {place.name}", H2),
          Paragraph("Million gallons per day, median with the 10th-90th percentile range. Peak day is the 1-in-10-year maximum day. "
                    "Consumed water is evaporated or otherwise not returned. Source and wastewater are the defaults described above (muni: "
                    "community water system; sewer: nearest sewer plant).", SMALL),
          table(rows, [1.5, 1.45, 1.45, 1.45, 1.15])]
    S[-3:] = [KeepTogether(S[-3:])]

    if cov:
        sample = (m.get("checks") or {}).get("sampled")
        errs = len((m.get("checks") or {}).get("errors", []))
        S += [Paragraph("Checks on this snapshot", H2),
              Paragraph(f"Coverage of {name}'s places: water system {pct(cov.get('water_system'))}, watersheds {pct(cov.get('watersheds'))}, "
                        f"utilities {pct(cov.get('utilities'))}, climate division {pct(cov.get('climate_division'))}, a sewer plant within 40 km "
                        f"{pct(cov.get('sewer_plant_within_40km'))}. {sample} randomly selected places were run through every step and cooling design "
                        f"with {errs} errors. Most places without a mapped water system are rural areas on private wells.", BODY)]
    elif mi:
        S += [Paragraph("Checks on this snapshot", H2),
              Paragraph("The Michigan snapshot includes the site's own data files, so results are identical from either source. Tests "
                        "also confirm that the shared-format files match Michigan's for a random sample of places.", BODY)]

    S += [Paragraph("Limits", H2),
          Paragraph("These are screening estimates from public data, intended for comparing designs and sizes before an applicant's "
                    "figures are available. They are not a substitute for facility design data, a utility capacity analysis or a permit "
                    "review. Downstream paths are traced between HUC-12 watersheds, not along individual stream reaches. EPA assessments are "
                    "from each state's most recent integrated report. Weather covers 1995-2024.", BODY),
          Spacer(1, 6),
          Paragraph("Planning-level hydrologic assessment. Not engineering design. Built with the open waterledger Python packages "
                    f"(waterledger {m['packages']['waterledger']}); methods, parameters and sources: waterledger.org and the package "
                    "repository. Northline Hydrology.", SMALL)]
    doc.build(S)
    return out


if __name__ == "__main__":
    for st in (sys.argv[1:] or list(STATES)):
        try:
            print("wrote", brief(st.upper()))
        except Exception as e:                       # noqa: BLE001  a state whose snapshot isn't published yet
            print(f"{st}: skipped ({type(e).__name__}: {e})"[:200])
