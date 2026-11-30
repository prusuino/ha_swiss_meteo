"""Conditions for Swiss Meteo in the automation editor: rain expected or
not within the next hours, frost expected tonight. As with the triggers,
a target that expands to other entities is narrowed to the ones this
integration created.

The condition platform API arrived in Home Assistant 2026.11. On an older
version the module still imports, but offers no conditions.
"""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    DOMAIN as BINARY_SENSOR_DOMAIN,
    BinarySensorDeviceClass,
)
from homeassistant.components.sensor import DOMAIN as SENSOR_DOMAIN, SensorDeviceClass
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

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

    class _IsRainExpected(EntityStateConditionBase):
        _domain_specs = RAIN_SPECS
        _states = {STATE_ON}

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), "_rain_expected")

    class _IsDry(EntityStateConditionBase):
        _domain_specs = RAIN_SPECS
        _states = {STATE_OFF}

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), "_rain_expected")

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
        _domain_specs = WARN_SPECS
        _states = {STATE_ON}

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), "_warning_active")

    class _IsStrongWindExpected(EntityStateConditionBase):
        _domain_specs = WARN_SPECS
        _states = {STATE_ON}

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), "_strong_wind_expected")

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
        "is_foggy": _IsFoggy,
    }


async def async_get_conditions(hass: HomeAssistant) -> dict[str, type[Condition]]:
    """Return the conditions of this integration."""
    return CONDITIONS
