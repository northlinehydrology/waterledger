"""Emergency diesel engines (design 0029): a campus's standby generators and its diesel fire pump, hour by hour, for the hours they run.

    physics   the hour's fuel, heat and emissions for the generators' MW and the fire pump's shaft MW asked, from the federal standards
              their engines are certified to (40 CFR 60 Subpart IIII) and AP-42's diesel factors
    bmi       EmergencyDieselBmi, BMI 2.0 (imported separately, needs bmipy)
"""
from waterledger_models.diesel import physics  # noqa: F401
