"""The shared mechanics of every builder: immutable fields, `without`, `build`."""

import copy
from typing import ClassVar


class Builder:
    DEFAULTS: ClassVar[dict] = {}

    def __init__(self, **fields):
        self.fields = {**copy.deepcopy(self.DEFAULTS), **fields}

    def _with(self, **changes):
        return type(self)(**{**self.fields, **changes})

    def without(self, field):
        return self._with(**{field: None})

    def build(self):
        return {
            key: copy.deepcopy(value)
            for key, value in self.fields.items()
            if value is not None
        }
