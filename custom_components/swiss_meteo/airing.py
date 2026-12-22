"""Airing: is the air outside drier than the air of a room, and is it
cooler?

Relative humidity does not answer that. Cold air at 90 % holds less water
than room air at 50 %, and warm summer air at 60 % holds more: what
counts is the water in a cubic metre of air. So a room of the user (a
temperature and a humidity sensor of theirs) is compared with what the
entry's weather station measures, in grams of water per cubic metre, and
the room is told what its humidity would tend to if the outdoor air were
let in and warmed to room temperature.

Nothing is read for this: the station's values are read anyway, and the
room's sensors are states of Home Assistant. The forecast is not
consulted either, MeteoSwiss publishes no humidity forecast as open data,
so the answer is about now, not about later today."""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN, UnitOfTemperature
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import TemperatureConverter

from .const import CONF_ROOM_HUMIDITY, CONF_ROOM_NAME, CONF_ROOM_TEMPERATURE, SUBENTRY_ROOM
from .coordinator import StationCoordinator

# The outdoor air must hold at least this much less water (g/m³) before
# airing is said to dry the room: below that the two sensors and the
# distance to the station decide, not the air.
DRIES_MARGIN = 1.0
# Airing is said to cool a room that is at least this warm, when the air
# outside is cooler by the margin.
COOLS_FROM = 24.0
COOLS_MARGIN = 2.0
# A room sensor that has not reported for this long is not read (a battery
# sensor that died keeps its last state).
ROOM_MAX_AGE = timedelta(hours=3)

OUTDOOR_TEMPERATURE = "tre200s0"
OUTDOOR_HUMIDITY = "ure200s0"
OUTDOOR_DEW_POINT = "tde200s0"


def saturation_pressure(temperature: float) -> float:
    """Saturation vapour pressure over water in hPa (Magnus formula)."""
    return 6.112 * math.exp(17.62 * temperature / (243.12 + temperature))


def absolute_humidity(temperature: float, humidity: float) -> float:
    """Grams of water in a cubic metre of air at this temperature (°C) and
    relative humidity (%)."""
    return 216.7 * (humidity / 100 * saturation_pressure(temperature)) / (273.15 + temperature)


@dataclass(frozen=True)
class Room:
    """A room of the user."""

    key: str  # the id of its subentry
    name: str
    temperature: str  # entity id
    humidity: str  # entity id


def rooms(entry: ConfigEntry) -> list[Room]:
    """The rooms of an entry, in the order they were added."""
    found: list[Room] = []
    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_ROOM:
            continue
        temperature = str(subentry.data.get(CONF_ROOM_TEMPERATURE) or "")
        humidity = str(subentry.data.get(CONF_ROOM_HUMIDITY) or "")
        if temperature and humidity:
            found.append(Room(subentry.subentry_id, str(subentry.data.get(CONF_ROOM_NAME) or subentry.title), temperature, humidity))
    return found


@dataclass(frozen=True)
class Airing:
    """A room against the air outside, at one moment."""

    room_temperature: float
    room_humidity: float
    room_absolute: float  # g/m³
    outdoor_temperature: float
    outdoor_humidity: float
    outdoor_absolute: float  # g/m³
    after: float  # % the room tends to with the outdoor air at room temperature

    @property
    def difference(self) -> float:
        """Room minus outdoors, g/m³: positive when the room is the wetter."""
        return self.room_absolute - self.outdoor_absolute

    @property
    def dries(self) -> bool:
        return self.difference >= DRIES_MARGIN

    @property
    def cools(self) -> bool:
        return self.room_temperature >= COOLS_FROM and self.room_temperature - self.outdoor_temperature >= COOLS_MARGIN

    def as_attributes(self) -> dict[str, Any]:
        return {
            "room_temperature": round(self.room_temperature, 1),
            "room_humidity": round(self.room_humidity),
            "room_absolute_humidity": round(self.room_absolute, 1),
            "outdoor_temperature": round(self.outdoor_temperature, 1),
            "outdoor_humidity": round(self.outdoor_humidity),
            "outdoor_absolute_humidity": round(self.outdoor_absolute, 1),
            "difference": round(self.difference, 1),
            "humidity_after_airing": round(self.after),
        }


def compare(room_temperature: float, room_humidity: float, outdoor_temperature: float, outdoor_humidity: float) -> Airing:
    room_absolute = absolute_humidity(room_temperature, room_humidity)
    outdoor_absolute = absolute_humidity(outdoor_temperature, outdoor_humidity)
    # the outdoor air brought to room temperature without gaining water: its
    # vapour pressure stays, the pressure it could hold changes
    after = min(100.0, outdoor_humidity * saturation_pressure(outdoor_temperature) / saturation_pressure(room_temperature))
    return Airing(room_temperature, room_humidity, room_absolute, outdoor_temperature, outdoor_humidity, outdoor_absolute, after)


def outdoor_air(values: dict[str, float | None]) -> tuple[float, float] | None:
    """Temperature and relative humidity from the station's values; the
    humidity from the dew point where the station gives no humidity."""
    temperature = values.get(OUTDOOR_TEMPERATURE)
    if temperature is None:
        return None
    humidity = values.get(OUTDOOR_HUMIDITY)
    if humidity is None:
        dew_point = values.get(OUTDOOR_DEW_POINT)
        if dew_point is None:
            return None
        humidity = min(100.0, 100 * saturation_pressure(dew_point) / saturation_pressure(temperature))
    return temperature, humidity


def _number(hass: HomeAssistant, entity_id: str, now: datetime) -> tuple[float, str | None] | None:
    state = hass.states.get(entity_id)
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return None
    try:
        value = float(state.state)
    except ValueError:
        return None
    if not math.isfinite(value) or now - state.last_reported > ROOM_MAX_AGE:
        return None
    return value, state.attributes.get("unit_of_measurement")


def read_room(hass: HomeAssistant, room: Room, station: StationCoordinator) -> Airing | None:
    """The room against the station now; None while a sensor of the room
    or the station has nothing recent to say."""
    if station.data is None or not station.fresh:
        return None
    outdoors = outdoor_air(station.data.values)
    now = dt_util.utcnow()
    temperature = _number(hass, room.temperature, now)
    humidity = _number(hass, room.humidity, now)
    if outdoors is None or temperature is None or humidity is None:
        return None
    degrees, unit = temperature
    if unit in (UnitOfTemperature.FAHRENHEIT, UnitOfTemperature.KELVIN):
        degrees = TemperatureConverter.convert(degrees, unit, UnitOfTemperature.CELSIUS)
    if not -30.0 <= degrees <= 60.0 or not 0.0 < humidity[0] <= 100.0:
        return None
    return compare(degrees, humidity[0], outdoors[0], outdoors[1])


class AiringEntity(CoordinatorEntity[StationCoordinator]):
    """What the entities of a room share: they follow the station and the
    two sensors of the room."""

    _room: Room

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    @property
    def _airing(self) -> Airing | None:
        return read_room(self.hass, self._room, self.coordinator)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        airing = self._airing
        attrs: dict[str, Any] = {"station": self.coordinator.station}
        return {**attrs, **airing.as_attributes()} if airing is not None else attrs

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        @callback
        def _changed(_event: Event[EventStateChangedData]) -> None:
            self.async_write_ha_state()

        self.async_on_remove(async_track_state_change_event(self.hass, [self._room.temperature, self._room.humidity], _changed))
