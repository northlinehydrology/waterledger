"""A thermal power plant as a water user (design 0026): steam, combined cycle, combustion turbine and engine plants on once-through, tower,
pond or dry cooling, their generation set from outside, closing an energy and a water balance every step and tying them together.

    physics   one step: the air side, the water-side efficiency, fuel and heat, cooling, and the water's limits on power
    bmi       ThermalPlantBmi, BMI 2.0 with get_state/set_state (imported separately, needs bmipy)
"""
from waterledger_models.thermal import physics  # noqa: F401
