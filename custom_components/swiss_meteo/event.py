"""Event entity: the forecast of a watched window changed.

Fires once per change that matters — rain now expected or no longer
expected, clearly more or less rain, clearly warmer or colder, strong wind
now expected or no longer — with the window and its summary before and
after as attributes. The windows are named with the action `watch_window`
(see watch.py)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .cleanup import platform_done, recording
from .const import ATTRIBUTION, DOMAIN
from .coordinator import EntryData
from .device import device_info, entry_suffix
from .watch import EVENT_TYPES, WatchManager

# The watch manager does the work; the entity only shows what it says.
PARALLEL_UPDATES = 0


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    data: EntryData = entry.runtime_data
    async_add_entities = recording(entry, "event", async_add_entities)
    if data.watches is not None:
        async_add_entities([ForecastChangeEvent(hass, entry, data.watches)])
    platform_done(entry, "event")


class ForecastChangeEvent(EventEntity):
    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION
    _attr_should_poll = False
    _attr_translation_key = "forecast_change"
    _attr_event_types = EVENT_TYPES

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, watches: WatchManager) -> None:
        self._watches = watches
        self._attr_unique_id = f"{entry.entry_id}_forecast_change"
        self._attr_device_info = device_info(hass, entry)
        self.entity_id = f"event.{DOMAIN}_{entry_suffix(entry)}_forecast_change"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._watches.async_add_event_listener(self._fire))

    @callback
    def _fire(self, kind: str, details: dict[str, Any]) -> None:
        self._trigger_event(kind, details)
        self.async_write_ha_state()
