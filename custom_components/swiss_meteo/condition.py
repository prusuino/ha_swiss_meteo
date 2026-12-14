"""Conditions for Swiss Meteo in the automation editor: rain expected or
not within the next hours (the sensor's six, or the hours, the amount and
the chance of rain named in the options), frost expected tonight, snow expected, an
official warning in force (of any kind, or of the types and from the level named in the
options). As with the triggers, a target that expands to other entities is
narrowed to the ones this integration created.

The condition platform API arrived in Home Assistant 2026.11. On an older
version the module still imports, but offers no conditions.
"""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import (
    DOMAIN as BINARY_SENSOR_DOMAIN,
    BinarySensorDeviceClass,
)
from homeassistant.components.sensor import DOMAIN as SENSOR_DOMAIN, SensorDeviceClass
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .rain_filter import RainFilter, with_rain_options
from .warning_filter import WarningFilter, with_warning_options

if TYPE_CHECKING:
    from homeassistant.helpers.condition import ConditionConfig

try:
    from homeassistant.helpers.automation import DomainSpec
    from homeassistant.helpers.condition import Condition, EntityStateConditionBase
except ImportError:  # Home Assistant before 2026.11: no condition platform API
    CONDITIONS: dict[str, type[Condition]] = {}
else:
    RAIN_SPECS = {BINARY_SENSOR_DOMAIN: DomainSpec(device_class=BinarySensorDeviceClass.MOISTURE)}
    FROST_SPECS = {BINARY_SENSOR_DOMAIN: DomainSpec(device_class=BinarySensorDeviceClass.COLD)}
    WARN_SPECS = {BINARY_SENSOR_DOMAIN: DomainSpec(device_class=BinarySensorDeviceClass.SAFETY)}
    FOG_SPECS = {SENSOR_DOMAIN: DomainSpec(device_class=SensorDeviceClass.ENUM)}

    def _own_entities(hass: HomeAssistant, entities: set[str], suffix: str | None = None) -> set[str]:
        registry = er.async_get(hass)
        return {
            entity_id
            for entity_id in entities
            if (entry := registry.async_get(entity_id)) is not None
            and entry.platform == DOMAIN
            and (not suffix or (entry.unique_id or "").endswith(suffix))
        }

    class _RainCondition(EntityStateConditionBase):
        """Common part of the two conditions on the forecast's rain. With a
        window, an amount or a chance of rain named in the options they
        judge the hours the rain sensor tells as an attribute; a sensor
        that tells no hours passes neither of them."""

        _domain_specs = RAIN_SPECS
        _schema = with_rain_options(EntityStateConditionBase._schema)
        _wanted = RainFilter()
        _expected = True  # what the hours must say for the condition to pass

        def __init__(self, hass: HomeAssistant, config: ConditionConfig) -> None:
            super().__init__(hass, config)
            self._wanted = RainFilter.from_options(config.options)

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), "_rain_expected")

        @property
        def _needs_duration_tracking(self) -> bool:
            # the hours are told by an attribute, and that changes without
            # the sensor changing its state
            return bool(self._wanted) or super()._needs_duration_tracking

        def _state_valid_since(self, _state: State) -> datetime:
            return _state.last_updated if self._wanted else super()._state_valid_since(_state)

        def is_valid_state(self, entity_state: State) -> bool:
            if not self._wanted:
                return super().is_valid_state(entity_state)
            return self._wanted.expected(entity_state) is self._expected

    class _IsRainExpected(_RainCondition):
        _states = {STATE_ON}

    class _IsDry(_RainCondition):
        _states = {STATE_OFF}
        _expected = False

    class _IsRaining(EntityStateConditionBase):
        _domain_specs = RAIN_SPECS
        _states = {STATE_ON}

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), "_raining")

    class _IsNotRaining(EntityStateConditionBase):
        _domain_specs = RAIN_SPECS
        _states = {STATE_OFF}

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), "_raining")

    class _IsRainApproaching(EntityStateConditionBase):
        _domain_specs = RAIN_SPECS
        _states = {STATE_ON}

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), "_rain_approaching")

    class _IsFrostExpected(EntityStateConditionBase):
        _domain_specs = FROST_SPECS
        _states = {STATE_ON}

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities))

    class _IsWarningActive(EntityStateConditionBase):
        """A warning is in force. With a type or a lowest level named in
        the options: a warning of that kind, as the attributes of the
        warning sensor tell it."""

        _domain_specs = WARN_SPECS
        _states = {STATE_ON}
        _schema = with_warning_options(EntityStateConditionBase._schema)
        _wanted = WarningFilter()

        def __init__(self, hass: HomeAssistant, config: ConditionConfig) -> None:
            super().__init__(hass, config)
            self._wanted = WarningFilter.from_options(config.options)

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), "_warning_active")

        @property
        def _needs_duration_tracking(self) -> bool:
            # a type or a level is told by attributes, and those change
            # without the sensor changing its state
            return bool(self._wanted) or super()._needs_duration_tracking

        def _state_valid_since(self, _state: State) -> datetime:
            return _state.last_updated if self._wanted else super()._state_valid_since(_state)

        def is_valid_state(self, entity_state: State) -> bool:
            if not self._wanted:
                return super().is_valid_state(entity_state)
            return self._wanted.passes(entity_state)

    class _IsStrongWindExpected(EntityStateConditionBase):
        _domain_specs = WARN_SPECS
        _states = {STATE_ON}

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), "_strong_wind_expected")

    class _IsSnowExpected(EntityStateConditionBase):
        _domain_specs = RAIN_SPECS
        _states = {STATE_ON}

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), "_snow_expected")

    class _IsFoggy(EntityStateConditionBase):
        _domain_specs = FOG_SPECS
        _states = {"fog", "low_stratus"}

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), "_fog")

    CONDITIONS = {
        "is_rain_expected": _IsRainExpected,
        "is_dry": _IsDry,
        "is_frost_expected": _IsFrostExpected,
        "is_warning_active": _IsWarningActive,
        "is_raining": _IsRaining,
        "is_not_raining": _IsNotRaining,
        "is_rain_approaching": _IsRainApproaching,
        "is_strong_wind_expected": _IsStrongWindExpected,
        "is_snow_expected": _IsSnowExpected,
        "is_foggy": _IsFoggy,
    }


async def async_get_conditions(hass: HomeAssistant) -> dict[str, type[Condition]]:
    """Return the conditions of this integration."""
    return CONDITIONS
