"""Existing water users as daily components (design 0028): the shared frame every user type is built on, and the types.

    frame          the interface's names (decision 1), the three modes, returns by destination, provenance, records and
                   their spread, the day's split of water and the balances every step closes (numpy only)
    calendar       weekdays, holidays, seasonal occupancy, campaigns, a growing-degree-day shift [A]
    energy         electricity at the ratio level: pumping at a fixed lift [A], a declared intensity
    outdoor        FAO-56 reference ET, the lawn term, a turf root-zone bucket (numpy only)
    residential    a home's water, simple first: indoor per person, the summer extra (lawns, pools, the rest), septic
                   nitrogen and softener chloride (numpy only)
    bmi            UserBmi: ScalarPointBmi with the variables a configuration declares, a mode and provenance per output
    declared       DeclaredUserBmi: a rate, a monthly shape, a permitted volume or a record; consumption as a fraction or
                   as product; returns by destination; optional constituents and storage (section 4.1)
    supply_system  SupplySystemBmi: a town's demand by class from people and weather, losses, returns by destination
                   with mass, in all three modes, with a campus inside its record (section 4.2)

The BMI modules need bmipy (waterledger-models[bmi]); frame, calendar, energy, outdoor and residential need numpy alone.
Users read weather only from their inputs: in a study, the study's stations through Basin Ledger (B0).
"""
from waterledger_models.users import calendar, energy, frame, outdoor, residential

__all__ = ["calendar", "energy", "frame", "outdoor", "residential"]
