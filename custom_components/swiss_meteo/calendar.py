"""A calendar of the weather that matters: the official warnings in force
and announced for the place (when the warnings are switched on), and the
days of the forecast that are hot, bring frost or heavy rain. It shows in
Home Assistant's calendar and can start automations ("when a calendar
event starts").

The entity is off by default: a calendar that fills with a frost entry
for every winter day is not for everyone. Nothing extra is read for it."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .cleanup import platform_done, recording
from .const import ATTRIBUTION, DOMAIN
from .coordinator import EntryData, ForecastCoordinator, ForecastSnapshot
from .device import device_info, entry_suffix
from .forecast import daily_values
from .localization import t
from .meteoalarm import WarningsCoordinator

# A day of the forecast gets an entry from these values on.
HOT_DAY_FROM = 30.0  # °C, the day's high
FROST_BELOW = 0.0  # °C, the day's low
HEAVY_RAIN_FROM = 20.0  # mm in the day

# The coordinators do the reading; the entity only shows what they hold.
PARALLEL_UPDATES = 0


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    data: EntryData = entry.runtime_data
    async_add_entities = recording(entry, "calendar", async_add_entities)
    async_add_entities([WeatherCalendar(hass, entry, data.forecast, data.warnings)])
    platform_done(entry, "calendar")


def forecast_events(hass: HomeAssistant, snap: ForecastSnapshot, today: date, uid: str) -> list[CalendarEvent]:
    """One all-day entry per forecast day from today on that is hot,
    brings frost or heavy rain."""
    highs = daily_values(snap, "tre200px")
    lows = daily_values(snap, "tre200pn")
    rain = daily_values(snap, "rka150p0")
    source = t("calendar_source", hass)
    events: list[CalendarEvent] = []
    for day in sorted(set(highs) | set(lows) | set(rain)):
        if day < today:
            continue
        high, low, amount = highs.get(day), lows.get(day), rain.get(day)
        found: list[tuple[str, float]] = []
        if high is not None and high >= HOT_DAY_FROM:
            found.append(("hot_day", high))
        if low is not None and low < FROST_BELOW:
            found.append(("frost", low))
        if amount is not None and amount >= HEAVY_RAIN_FROM:
            found.append(("heavy_rain", amount))
        for kind, value in found:
            events.append(
                CalendarEvent(
                    start=day,
                    end=day + timedelta(days=1),
                    # the frost with its decimal: -0.3 °C is frost, "-0 °C" would not say so
                    summary=t(f"calendar_{kind}", hass, value=f"{value:.1f}" if kind == "frost" else f"{value:.0f}"),
                    description=source,
                    uid=f"{uid}-{kind}-{day.isoformat()}",
                )
            )
    return events


def warning_events(warnings: WarningsCoordinator) -> list[CalendarEvent]:
    """The warnings in force and announced, from their onset to their end."""
    data = warnings.data
    if data is None or not warnings.fresh:
        return []
    events: list[CalendarEvent] = []
    for warning in data.items:
        start = warning.onset or warning.sent or data.fetched
        end = warning.expires if warning.expires and warning.expires > start else start + timedelta(hours=1)
        text = "\n\n".join(part for part in (warning.description, warning.instruction) if part)
        events.append(
            CalendarEvent(
                start=dt_util.as_local(start),
                end=dt_util.as_local(end),
                summary=warning.headline or warning.event,
                description=text or None,
                location=", ".join(warning.areas[:3]) or None,
                uid=warning.identifier,
            )
        )
    return events


def _starts(event: CalendarEvent) -> datetime:
    return event.start_datetime_local


class WeatherCalendar(CoordinatorEntity[ForecastCoordinator], CalendarEntity):
    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION
    _attr_translation_key = "calendar"
    _attr_entity_registry_enabled_default = False

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator, warnings: WarningsCoordinator | None) -> None:
        super().__init__(coordinator)
        self._warnings = warnings
        self._uid = entry.entry_id
        self._attr_unique_id = f"{entry.entry_id}_calendar"
        self._attr_device_info = device_info(hass, entry)
        self.entity_id = f"calendar.{DOMAIN}_{entry_suffix(entry)}_calendar"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._warnings is not None:
            # a warning issued between two forecast checks shows at once
            self.async_on_remove(self._warnings.async_add_listener(self.async_write_ha_state))

    def _events(self) -> list[CalendarEvent]:
        events: list[CalendarEvent] = []
        if self.coordinator.data is not None:
            events += forecast_events(self.hass, self.coordinator.data, dt_util.now().date(), self._uid)
        if self._warnings is not None:
            events += warning_events(self._warnings)
        return sorted(events, key=_starts)

    @property
    def event(self) -> CalendarEvent | None:
        """The entry that is on now, else the next one."""
        now = dt_util.now()
        return next((event for event in self._events() if event.end_datetime_local > now), None)

    async def async_get_events(self, hass: HomeAssistant, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        return [event for event in self._events() if event.end_datetime_local > start_date and event.start_datetime_local < end_date]
