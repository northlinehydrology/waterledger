"""Existing water users as daily components (design 0028): the shared frame every user type is built on, and the types.

    frame          the interface's names (decision 1), the three modes, returns by destination, provenance, records and
                   their spread, the day's split of water and the balances every step closes (numpy only)
    calendar       weekdays, holidays, seasonal occupancy, campaigns, a growing-degree-day shift [A]
    energy         electricity at the ratio level: pumping at a fixed lift [A], a declared intensity
    outdoor        FAO-56 reference ET, the lawn term, a turf root-zone bucket (numpy only)
    residential    a home's water, simple first: indoor per person, the summer extra (lawns, pools, the rest), septic
                   nitrogen and softener chloride (numpy only)
    wells          a user's wells as arrays, each with its own water column, short or dry state and standards (numpy only)
    bmi            UserBmi: ScalarPointBmi with the variables a configuration declares, a mode and provenance per output
    declared       DeclaredUserBmi: a rate, a monthly shape, a permitted volume or a record; consumption as a fraction or
                   as product; returns by destination; optional constituents and storage (section 4.1)
    supply_system  SupplySystemBmi: a town's demand by class from people and weather, losses, returns by destination
                   with mass, in all three modes, with a campus inside its record (section 4.2)
    homes          HomeWellsBmi: one group of homes on their own wells and septic (a HUC-12), each well an array entry
                   with its own state; a dry well stops drawing (section 4.3)
    herds          HerdBmi: a herd or flock, head by kind (constants or a dated series) x drinking water by air temperature,
                   plus service water; about 83% consumed, the rest to land (section 4.6)
    turf           TurfIrrigationBmi: a golf course's, campus's or school's irrigated turf, outdoor's root-zone bucket with a
                   turf Kc, a watering season, days and rule and a restriction; applied on land or consumed (section 4.7)

The BMI modules need bmipy (waterledger-models[bmi]); frame, calendar, energy, outdoor, residential and wells need numpy alone.
Users read weather only from their inputs: in a study, the study's stations through Basin Ledger (B0).
"""
from waterledger_models.users import calendar, energy, frame, outdoor, residential, wells

__all__ = ["calendar", "energy", "frame", "outdoor", "residential", "wells"]
