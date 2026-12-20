"""The BMI side of the frame (design 0028): a user component whose variables are the ones its configuration declares.

A user reports only what it knows. A constituent with no concentration and no intake to carry is left out, not
reported as zero; a user with no declared power has no power output; a return with no destination is the plain return
role. So the variables are chosen at initialize, and Basin Ledger maps only the roles a user has (its users.py).
Pointers from get_value_ptr are valid from initialize on, for the component's life, as BMI 2.0 asks.
"""
from __future__ import annotations

import numpy as np

from waterledger_models.datacenter.bmi import ScalarPointBmi
from waterledger_models.users import frame


class UserBmi(ScalarPointBmi):
    """ScalarPointBmi with variables declared at initialize, a mode and a provenance label per output.

    A subclass's initialize calls self._declare(inputs, outputs, provenance) once its settings are read, then sets its
    defaults in self._values. Settings that change as it steps but aren't state (a cache of computed days) go in
    self._cache, which neither the state nor its fingerprint carries."""

    _NOT_SETTINGS = ScalarPointBmi._NOT_SETTINGS + ("_cache",)

    def __init__(self):
        self.INPUTS = {}
        self.OUTPUTS = {}
        super().__init__()
        self._mode = "free"
        self._provenance = {}
        self._cache = {}

    def _declare(self, inputs, outputs, provenance):
        self.INPUTS = dict(inputs)
        self.OUTPUTS = dict(outputs)
        missing = set(self.OUTPUTS) - set(provenance)
        if missing:
            raise RuntimeError(f"no provenance for {sorted(missing)}")
        self._provenance = {k: frame.check_provenance(provenance[k]) for k in self.OUTPUTS}
        self._values = {n: np.zeros(1) for n in list(self.INPUTS) + list(self.OUTPUTS)}
        self._set = set()
        self._cache = {}

    def get_mode(self):
        return self._mode

    def get_var_provenance(self, name):
        self._units(name)
        return "input" if name in self.INPUTS else self._provenance[name]
