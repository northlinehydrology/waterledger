"""Existing water users as daily components (design 0028): the shared frame every user type is built on, and the types.

    frame       the interface's names (decision 1), the three modes, returns by destination, provenance, records and
                their spread, the day's split of water and the balances every step closes (numpy only)
    calendar    weekdays, holidays, seasonal occupancy, campaigns, a growing-degree-day shift [A]
    energy      electricity at the ratio level: pumping at a fixed lift [A], a declared intensity
    bmi         UserBmi: ScalarPointBmi with the variables a configuration declares, a mode and provenance per output
    declared    DeclaredUserBmi: a rate, a monthly shape, a permitted volume or a record; consumption as a fraction or
                as product; returns by destination; optional constituents and storage (section 4.1)

The BMI modules need bmipy (waterledger-models[bmi]); frame, calendar and energy need numpy alone.
"""
from waterledger_models.users import calendar, energy, frame

__all__ = ["calendar", "energy", "frame"]
