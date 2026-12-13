"""The two options of the warning triggers and of the warning condition:
the types of warning that count and the lowest level that counts.

Both are optional. Without them a trigger or the condition looks at the
"warning active" sensor alone, as it always did. With one of them it looks
at what that sensor tells about the warnings in force: the highest level
for each type (the attribute `active_types`).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from homeassistant.const import STATE_ON
from homeassistant.core import State
from homeassistant.helpers import config_validation as cv

from .meteoalarm import ATTR_ACTIVE_TYPES, LEVELS, TYPE_KEYS, in_force

try:  # Home Assistant 2026.10 and newer validate with probatio
    import probatio as vol
except ImportError:  # pragma: no cover - older Home Assistant
    import voluptuous as vol  # type: ignore[no-redef]

CONF_OPTIONS = "options"  # homeassistant.const has it from 2025.12 only; this module must import on older versions too

CONF_WARNING_TYPE = "warning_type"
CONF_MINIMUM_LEVEL = "minimum_level"

# The levels a warning can have: MeteoAlarm's colours without "none".
WARNING_LEVELS = LEVELS[1:]

# Added to the options a trigger or a condition of Home Assistant takes anyway.
WARNING_OPTIONS: dict[Any, Any] = {
    vol.Optional(CONF_WARNING_TYPE): vol.All(cv.ensure_list, [vol.In(TYPE_KEYS)]),
    vol.Optional(CONF_MINIMUM_LEVEL): vol.In(WARNING_LEVELS),
}


@dataclass(frozen=True)
class WarningFilter:
    """What the options ask of a warning. Empty: any warning will do."""

    types: frozenset[str] = frozenset()
    minimum: str | None = None

    @classmethod
    def from_options(cls, options: Mapping[str, Any] | None) -> WarningFilter:
        options = options or {}
        return cls(frozenset(options.get(CONF_WARNING_TYPE) or ()), options.get(CONF_MINIMUM_LEVEL))

    def __bool__(self) -> bool:
        return bool(self.types or self.minimum)

    def passes(self, state: State) -> bool:
        """Whether the "warning active" sensor tells of a warning that counts."""
        return state.state == STATE_ON and in_force(state.attributes.get(ATTR_ACTIVE_TYPES), self.types, self.minimum)


def with_warning_options(schema: vol.Schema) -> vol.Schema:
    """The schema of a trigger or condition, taking the two options as well."""
    extended: vol.Schema = schema.extend({vol.Required(CONF_OPTIONS, default={}): WARNING_OPTIONS})
    return extended
