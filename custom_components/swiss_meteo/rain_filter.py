"""The three options of the triggers "Rain expected" and "Rain no longer
expected" and of the conditions "Rain is expected" and "No rain is
expected": the hours to look ahead, the amount an hour must bring and the
chance of rain it must have.

All are optional. Without them a trigger or a condition looks at the "rain
expected" sensor alone, as it always did: six hours, 0.1 mm in an hour.
With one of them it judges the hours that sensor tells as an attribute
(`hours_ahead`: amount and chance of rain for the running hour and the 48
hours after it), so nothing more is read and the sensor's own window stays
what it was. The attribute moves on with every hour and with every forecast
run, and so does the judgement.

The sensor exists with the hourly forecast only; an entry that reads the
daily forecast alone has no rain sensor, and so nothing these options could
judge.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import State

from .derived import ATTR_RAIN_HOURS, RAIN_HOURS_AHEAD, RAIN_THRESHOLD_MM, RAIN_WINDOW_HOURS

try:  # Home Assistant 2026.10 and newer validate with probatio
    import probatio as vol
except ImportError:  # pragma: no cover - older Home Assistant
    import voluptuous as vol  # type: ignore[no-redef]

CONF_OPTIONS = "options"  # homeassistant.const has it from 2025.12 only; this module must import on older versions too

CONF_WITHIN_HOURS = "within_hours"
CONF_MIN_AMOUNT = "min_amount"
CONF_MIN_PROBABILITY = "min_probability"

# Added to the options a trigger or a condition of Home Assistant takes anyway.
RAIN_OPTIONS: dict[Any, Any] = {
    vol.Optional(CONF_WITHIN_HOURS): vol.All(vol.Coerce(int), vol.Range(min=1, max=RAIN_HOURS_AHEAD)),
    vol.Optional(CONF_MIN_AMOUNT): vol.All(vol.Coerce(float), vol.Range(min=RAIN_THRESHOLD_MM, max=100)),
    vol.Optional(CONF_MIN_PROBABILITY): vol.All(vol.Coerce(float), vol.Range(min=1, max=100)),
}


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


@dataclass(frozen=True)
class RainFilter:
    """What the options ask of the coming hours. Empty: the sensor decides."""

    hours: int | None = None
    amount: float | None = None
    probability: float | None = None

    @classmethod
    def from_options(cls, options: Mapping[str, Any] | None) -> RainFilter:
        options = options or {}
        return cls(options.get(CONF_WITHIN_HOURS), options.get(CONF_MIN_AMOUNT), options.get(CONF_MIN_PROBABILITY))

    def __bool__(self) -> bool:
        return self.hours is not None or self.amount is not None or self.probability is not None

    def expected(self, state: State) -> bool | None:
        """Whether the "rain expected" sensor tells of an hour that counts:
        within the window, with at least the amount and, where the forecast
        gives a chance of rain for the hour, with at least that chance. An
        hour without a chance of rain is judged by its amount alone. None
        when the sensor tells no hours (no forecast, or not this sensor)."""
        hours = state.attributes.get(ATTR_RAIN_HOURS)
        if state.state not in (STATE_ON, STATE_OFF) or not isinstance(hours, (list, tuple)):
            return None
        window = RAIN_WINDOW_HOURS if self.hours is None else self.hours
        least = RAIN_THRESHOLD_MM if self.amount is None else self.amount
        # the running hour and the hours that begin within the window, as the sensor counts them
        for hour in hours[: window + 1]:
            if not isinstance(hour, (list, tuple)) or len(hour) != 2:
                continue
            amount, chance = _number(hour[0]), _number(hour[1])
            if amount is None or amount < least:
                continue
            if self.probability is not None and chance is not None and chance < self.probability:
                continue
            return True
        return False


def with_rain_options(schema: vol.Schema) -> vol.Schema:
    """The schema of a trigger or condition, taking the three options as well."""
    extended: vol.Schema = schema.extend({vol.Required(CONF_OPTIONS, default={}): RAIN_OPTIONS})
    return extended
