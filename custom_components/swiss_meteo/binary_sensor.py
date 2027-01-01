"""Binary sensors: rain expected within the next hours, frost tonight and
the everyday questions — laundry weather, frozen windscreen tomorrow
morning, slippery ground, cool night after a hot day, watering needed (all from the hourly
forecast; without it they stay unavailable) — and an official warning in
force (from the MeteoAlarm feed)."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import slugify
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .cleanup import platform_done, recording
from .climatology import ClimateCoordinator
from .const import ATTRIBUTION, ATTRIBUTION_WARNINGS, CONF_GUST_THRESHOLD, DEFAULT_GUST_THRESHOLD, DOMAIN, PRECIP_COLUMN
from .coordinator import EntryData, ForecastCoordinator, StationCoordinator
from .derived import (
    COOL_NIGHT_MAX,
    DRYING_HOURS,
    DRYING_MAX_PROBABILITY,
    DRYING_MIN_TEMPERATURE,
    HOT_DAY_MIN,
    MOWING_FROM_HOUR,
    MOWING_HOURS,
    MOWING_MIN_TEMPERATURE,
    MOWING_MONTHS,
    ATTR_RAIN_HOURS,
    RAIN_THRESHOLD_MM,
    RAIN_WINDOW_HOURS,
    SLIPPERY_MAX_TEMPERATURE,
    SLIPPERY_WET_HOURS,
    SLIPPERY_WINDOW_HOURS,
    SNOW_THRESHOLD_MM,
    SNOW_WINDOW_HOURS,
    WATERING_HOURS,
    WATERING_MAX_RAIN,
    WATERING_MIN_HIGH,
    WIND_WINDOW_HOURS,
    WINDSCREEN_THRESHOLD,
    drying_window,
    max_gust,
    morning_minimum,
    mowing_window,
    next_rain,
    night_minimum,
    rain_hours,
    slippery_ahead,
    snow_ahead,
    todays_high,
    window_sum,
)
from .airing import COOLS_FROM, COOLS_MARGIN, DRIES_MARGIN, AiringEntity, Room, rooms
from .device import device_info, entry_suffix, person_device_info, place_device_info, room_device_info
from .follow import Follower, followers
from .local import LocalCoordinator
from .measured import MeasuredToday
from .meteoalarm import ATTR_ACTIVE_TYPES, Place, WarningsCoordinator, WarningsData
from .radar import RadarCoordinator
from .soil import rain_left

FROST_THRESHOLD = 0.0


# The coordinators do the reading; the entities only show what they hold.
PARALLEL_UPDATES = 0


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    data: EntryData = entry.runtime_data
    async_add_entities = recording(entry, "binary_sensor", async_add_entities)
    entities: list[BinarySensorEntity] = []
    if data.forecast.hourly_enabled:
        entities += [RainExpectedSensor(hass, entry, data.forecast), FrostTonightSensor(hass, entry, data.forecast), StrongWindExpectedSensor(hass, entry, data.forecast), SnowExpectedSensor(hass, entry, data.forecast)]
        entities += [cls(hass, entry, data.forecast) for cls in (LaundryWeatherSensor, FrozenWindscreenSensor, SlipperySensor, CoolNightSensor)]
        entities.append(WateringNeededSensor(hass, entry, data.forecast, data.climate, data.measured))
        entities.append(MowingWeatherSensor(hass, entry, data.forecast, data.precip or data.station))
    if data.local is not None:
        entities.append(LocalFrostTonightSensor(hass, entry, data.local))
    if data.warnings is not None:
        entities.append(WarningActiveSensor(hass, entry, data.warnings))
        for place in data.warnings.places:
            async_add_entities([PlaceWarningActiveSensor(hass, entry, data.warnings, place)], config_subentry_id=place.key)
    if data.radar is not None:
        entities += [RainingSensor(hass, entry, data.radar), RainApproachingSensor(hass, entry, data.radar)]
    async_add_entities(entities)
    if data.station is not None:
        for room in rooms(entry):
            async_add_entities(
                [AiringDriesSensor(hass, entry, data.station, room), AiringCoolsSensor(hass, entry, data.station, room)], config_subentry_id=room.key
            )
    for follower in followers(entry):
        with_person: list[BinarySensorEntity] = []
        if data.radar is not None:
            with_person.append(PersonRainApproachingSensor(hass, entry, data.radar, follower))
        if data.warnings is not None:
            with_person.append(PersonWarningActiveSensor(hass, entry, data.warnings, follower))
        async_add_entities(with_person, config_subentry_id=follower.key)
    platform_done(entry, "binary_sensor")


class _Base(CoordinatorEntity[ForecastCoordinator], BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = device_info(hass, entry)
        self.entity_id = f"binary_sensor.{DOMAIN}_{entry_suffix(entry)}_{key}"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # The state depends on the clock as well as on the data: re-evaluate
        # every full hour so "within 6 hours" slides along without a new run.
        self.async_on_remove(async_track_time_change(self.hass, self._tick, minute=0, second=30))

    @callback
    def _tick(self, _now: datetime) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return super().available and bool(self.coordinator.data and self.coordinator.data.hourly)


class RainExpectedSensor(_Base):
    """On when at least 0.1 mm of precipitation is forecast for one of the
    next six hours. The rain triggers and conditions can be given a window,
    an amount and a chance of rain of their own: they judge the hours this
    sensor tells as an attribute."""

    _attr_device_class = BinarySensorDeviceClass.MOISTURE
    # two days of hours that move on with every hour: of no use in the past
    _unrecorded_attributes = frozenset({ATTR_RAIN_HOURS})

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "rain_expected")

    @property
    def is_on(self) -> bool | None:
        snap = self.coordinator.data
        if snap is None or not snap.hourly.get("rre150h0"):
            return None
        hit = next_rain(snap)
        if hit is None:
            return False
        return hit[0] < dt_util.utcnow() + timedelta(hours=RAIN_WINDOW_HOURS)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        if snap is None:
            return {}
        hit = next_rain(snap)
        attrs: dict[str, Any] = {
            "window_hours": RAIN_WINDOW_HOURS,
            "threshold_mm": RAIN_THRESHOLD_MM,
            "precipitation_next_6h": window_sum(snap.hourly.get("rre150h0"), RAIN_WINDOW_HOURS),
            "precipitation_next_24h": window_sum(snap.hourly.get("rre150h0"), 24),
        }
        if hit is not None:
            attrs["next_rain"] = dt_util.as_local(hit[0]).isoformat()
            attrs["next_rain_mm"] = hit[1]
            attrs["hours_until_rain"] = max(0, round((hit[0] - dt_util.utcnow()).total_seconds() / 3600))
        # what the rain triggers and conditions judge a window of their own by
        attrs[ATTR_RAIN_HOURS] = rain_hours(snap)
        return attrs


class FrostTonightSensor(_Base):
    """On when the hourly forecast drops to 0 °C or below between now and
    09:00 of the next morning."""

    _attr_device_class = BinarySensorDeviceClass.COLD

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "frost_tonight")

    @property
    def is_on(self) -> bool | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        low = night_minimum(snap)
        return low is not None and low[1] <= FROST_THRESHOLD

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        if snap is None:
            return {}
        low = night_minimum(snap)
        if low is None:
            return {"threshold": FROST_THRESHOLD}
        return {
            "threshold": FROST_THRESHOLD,
            "night_minimum": low[1],
            "night_minimum_at": dt_util.as_local(low[0]).isoformat(),
        }


class StrongWindExpectedSensor(_Base):
    """On when the hourly forecast has a gust peak at or above the configured
    threshold (60 km/h by default) within the next six hours."""

    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "strong_wind_expected")
        self._threshold = float(entry.options.get(CONF_GUST_THRESHOLD, entry.data.get(CONF_GUST_THRESHOLD, DEFAULT_GUST_THRESHOLD)))

    @property
    def is_on(self) -> bool | None:
        if not self.coordinator.data or not self.coordinator.data.hourly:
            return None
        peak = max_gust(self.coordinator.data)
        return bool(peak and peak[1] >= self._threshold)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.coordinator.data:
            return {}
        peak = max_gust(self.coordinator.data)
        return {
            "threshold_kmh": self._threshold,
            "window_hours": WIND_WINDOW_HOURS,
            "max_gust": peak[1] if peak else None,
            "max_gust_at": peak[0].isoformat() if peak else None,
        }


class SnowExpectedSensor(_Base):
    """On when MeteoSwiss shows snow for one of the next 24 hours, with at
    least 0.1 mm of precipitation in that hour. Whether it is snow is read
    from the weather symbol of the hour, not worked out from the
    temperature; an hour of sleet does not turn the sensor on."""

    _attr_device_class = BinarySensorDeviceClass.MOISTURE

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "snow_expected")

    @property
    def is_on(self) -> bool | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        snow = snow_ahead(snap)
        if snow is None:
            return None
        return snow["first"] is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        snow = snow_ahead(snap) if snap is not None else None
        attrs: dict[str, Any] = {"window_hours": SNOW_WINDOW_HOURS, "threshold_mm": SNOW_THRESHOLD_MM}
        if snow is None:
            return attrs
        attrs["snow_next_24h"] = snow["snow_mm"]
        attrs["mixed_precipitation_next_24h"] = snow["sleet_mm"]
        attrs["snow_hours"] = snow["snow_hours"]
        if snow["first"] is not None:
            attrs["next_snow"] = dt_util.as_local(snow["first"]).isoformat()
            attrs["hours_until_snow"] = max(0, round((snow["first"] - dt_util.utcnow()).total_seconds() / 3600))
            attrs["last_snow"] = dt_util.as_local(snow["last"]).isoformat()
        return attrs


class WarningActiveSensor(CoordinatorEntity[WarningsCoordinator], BinarySensorEntity):
    """On while an official warning (MeteoAlarm) is in force for the
    forecast point."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION_WARNINGS
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: WarningsCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_translation_key = "warning_active"
        self._attr_unique_id = f"{entry.entry_id}_warning_active"
        self._attr_device_info = device_info(hass, entry)
        self.entity_id = f"binary_sensor.{DOMAIN}_{entry_suffix(entry)}_warning_active"

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    @property
    def _warnings(self) -> WarningsData | None:
        """The warnings this entity tells: those of the forecast point."""
        return self.coordinator.data

    @property
    def is_on(self) -> bool | None:
        data = self._warnings
        return bool(data.active) if data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self._warnings
        if data is None:
            return {}
        return {
            "level": data.level(),
            "count": len(data.active),
            "upcoming": len(data.upcoming),
            # what the warning triggers and the condition judge type and level by
            ATTR_ACTIVE_TYPES: data.by_type(),
            "warnings": data.as_list(brief=True),
        }


class PlaceWarningActiveSensor(WarningActiveSensor):
    """The same for a further place of the entry, on the device of that
    place. Its unique id ends like the one of the forecast point, so the
    warning triggers and the condition take it as well."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: WarningsCoordinator, place: Place) -> None:
        super().__init__(hass, entry, coordinator)
        self._place = place
        self._attr_unique_id = f"{entry.entry_id}_{place.key}_warning_active"
        self._attr_device_info = place_device_info(hass, entry, place)
        self.entity_id = f"binary_sensor.{DOMAIN}_{entry_suffix(entry)}_{slugify(place.name)}_warning_active"

    @property
    def _warnings(self) -> WarningsData | None:
        data = self.coordinator.data
        return data.places.get(self._place.key) if data else None


class PersonWarningActiveSensor(WarningActiveSensor):
    """The same where a person of the entry is, on the device of that
    person and moving with them. Unknown while nobody knows where the
    person is. Its unique id ends like the one of the forecast point, so
    the warning triggers and the condition take it as well."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: WarningsCoordinator, follower: Follower) -> None:
        super().__init__(hass, entry, coordinator)
        self._key = follower.key
        self._attr_unique_id = f"{entry.entry_id}_{follower.key}_warning_active"
        self._attr_device_info = person_device_info(hass, entry, follower.key, follower.name)
        self.entity_id = f"binary_sensor.{DOMAIN}_{entry_suffix(entry)}_{slugify(follower.name)}_warning_active"

    @property
    def _warnings(self) -> WarningsData | None:
        data = self.coordinator.data
        return data.places.get(self._key) if data else None


class _RadarBinary(CoordinatorEntity[RadarCoordinator], BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION
    _attr_device_class = BinarySensorDeviceClass.MOISTURE

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: RadarCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = device_info(hass, entry)
        self.entity_id = f"binary_sensor.{DOMAIN}_{entry_suffix(entry)}_{key}"

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.data
        if d is None:
            return {}
        return {"rain_rate": d.rate, "nearest_rain_km": d.nearest_km, "eta_min": d.eta_min, "speed_kmh": d.speed_kmh, "direction": d.direction, "radar_time": d.frame_ts.isoformat()}


class RainingSensor(_RadarBinary):
    """On while the radar shows rain at the point (0.1 mm/h or more within 1 km)."""


    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: RadarCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "raining")

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.raining if self.coordinator.data else None


class RainApproachingSensor(_RadarBinary):
    """On while it rains or rain is estimated to reach the point within 30 minutes."""


    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: RadarCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "rain_approaching")

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.approaching if self.coordinator.data else None


class PersonRainApproachingSensor(CoordinatorEntity[RadarCoordinator], BinarySensorEntity):
    """On while it rains where a person of the entry is, or rain is
    estimated to reach them within 30 minutes. Unknown while nobody knows
    where the person is, or they are outside the radar composite."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION
    _attr_device_class = BinarySensorDeviceClass.MOISTURE
    _attr_translation_key = "rain_approaching"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: RadarCoordinator, follower: Follower) -> None:
        super().__init__(coordinator)
        self._key = follower.key
        self._attr_unique_id = f"{entry.entry_id}_{follower.key}_rain_approaching"
        self._attr_device_info = person_device_info(hass, entry, follower.key, follower.name)
        self.entity_id = f"binary_sensor.{DOMAIN}_{entry_suffix(entry)}_{slugify(follower.name)}_rain_approaching"

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    @property
    def is_on(self) -> bool | None:
        d = self.coordinator.spots.get(self._key)
        return d.approaching if d is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.spots.get(self._key)
        if d is None:
            return {}
        return {"raining": d.raining, "rain_rate": d.rate, "nearest_rain_km": d.nearest_km, "eta_min": d.eta_min, "speed_kmh": d.speed_kmh, "direction": d.direction, "radar_time": d.frame_ts.isoformat()}


class _AiringBinary(AiringEntity, BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: StationCoordinator, room: Room, key: str) -> None:
        super().__init__(coordinator)
        self._room = room
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{room.key}_{key}"
        self._attr_device_info = room_device_info(hass, entry, room.key, room.name)
        self.entity_id = f"binary_sensor.{DOMAIN}_{entry_suffix(entry)}_{slugify(room.name)}_{key}"


class AiringDriesSensor(_AiringBinary):
    """On while the air outside holds at least 1 g/m³ less water than the
    air of the room: letting it in dries the room. The air outside is the
    one the entry's weather station measures."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: StationCoordinator, room: Room) -> None:
        super().__init__(hass, entry, coordinator, room, "airing_dries")

    @property
    def is_on(self) -> bool | None:
        airing = self._airing
        return airing.dries if airing is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {**super().extra_state_attributes, "margin": DRIES_MARGIN}


class AiringCoolsSensor(_AiringBinary):
    """On while the room is at 24 °C or more and the air outside is at
    least 2 °C cooler: letting it in cools the room."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: StationCoordinator, room: Room) -> None:
        super().__init__(hass, entry, coordinator, room, "airing_cools")

    @property
    def is_on(self) -> bool | None:
        airing = self._airing
        return airing.cools if airing is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {**super().extra_state_attributes, "warm_room_from": COOLS_FROM, "margin": COOLS_MARGIN}


class LaundryWeatherSensor(_Base):
    """On while today still has four dry hours in a row between 08:00 and
    20:00: no precipitation, at most a 30 % chance of rain, 5 °C or more."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "laundry_weather")

    @property
    def is_on(self) -> bool | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        window = drying_window(snap)
        return bool(window and window["hours"] >= DRYING_HOURS)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        window = drying_window(snap) if snap else None
        return {
            "required_hours": DRYING_HOURS,
            "max_rain_probability": DRYING_MAX_PROBABILITY,
            "min_temperature": DRYING_MIN_TEMPERATURE,
            "dry_hours": window["hours"] if window else 0,
            "window_start": window["start"] if window else None,
            "window_end": window["end"] if window else None,
        }


class MowingWeatherSensor(_Base):
    """On from March to October while the grass is dry and today still has
    two dry hours in a row between 10:00 and 20:00 at 10 °C or more. The
    grass counts as dry when the entry's rain gauge (or weather station)
    measured no precipitation in the last three hours; without a station
    only the forecast decides."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator, gauge: StationCoordinator | None) -> None:
        super().__init__(hass, entry, coordinator, "mowing_weather")
        self._gauge = gauge

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._gauge is not None:
            # the gauge is read after the setup and every ten minutes: what
            # it measured counts as soon as it is there
            self.async_on_remove(self._gauge.async_add_listener(self.async_write_ha_state))

    def _measured(self) -> float | None:
        """The rain of the last three hours, while the gauge is fresh."""
        gauge = self._gauge
        return gauge.data.rain_3h if gauge is not None and gauge.fresh else None

    @property
    def is_on(self) -> bool | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        if not MOWING_MONTHS[0] <= dt_util.now().month <= MOWING_MONTHS[1]:
            return False
        window = mowing_window(snap)
        return bool(window and window["hours"] >= MOWING_HOURS) and not self._measured()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        window = mowing_window(snap) if snap else None
        return {
            "season": f"{MOWING_MONTHS[0]}-{MOWING_MONTHS[1]}",
            "required_hours": MOWING_HOURS,
            "from_hour": MOWING_FROM_HOUR,
            "max_rain_probability": DRYING_MAX_PROBABILITY,
            "min_temperature": MOWING_MIN_TEMPERATURE,
            "dry_hours": window["hours"] if window else 0,
            "window_start": window["start"] if window else None,
            "window_end": window["end"] if window else None,
            "rain_last_3h": self._measured(),
        }


class FrozenWindscreenSensor(_Base):
    """On when the hourly forecast is at 1 °C or below between 04:00 and
    08:00 of the coming morning: ice on the windscreen is likely. It has no
    device class on purpose: the frost trigger and condition pick their
    entity by the class "cold", which stays the frost sensor's alone."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "frozen_windscreen")

    @property
    def is_on(self) -> bool | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        low = morning_minimum(snap)
        return low is not None and low[1] <= WINDSCREEN_THRESHOLD

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        low = morning_minimum(snap) if snap else None
        return {
            "threshold": WINDSCREEN_THRESHOLD,
            "morning_minimum": low[1] if low else None,
            "morning_minimum_at": dt_util.as_local(low[0]).isoformat() if low else None,
        }


class SlipperySensor(_Base):
    """On when the ground may be slippery within the next 18 hours: an hour
    at 0.5 °C or below with precipitation in it (snow, or rain that
    freezes), or with precipitation in the six hours before it (what lies
    freezes over). A cold, dry night leaves it off. A hint from the forecast
    of the air: the road itself is not measured."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "slippery_expected")

    @property
    def is_on(self) -> bool | None:
        snap = self.coordinator.data
        ahead = slippery_ahead(snap) if snap is not None else None
        return None if ahead is None else ahead["hours"] > 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        ahead = slippery_ahead(snap) if snap is not None else None
        attrs: dict[str, Any] = {
            "window_hours": SLIPPERY_WINDOW_HOURS,
            "max_temperature": SLIPPERY_MAX_TEMPERATURE,
            "wet_hours_before": SLIPPERY_WET_HOURS,
        }
        if ahead is None:
            return attrs
        attrs["slippery_hours"] = ahead["hours"]
        attrs["lowest_temperature"] = ahead["lowest"]
        attrs["cause"] = ahead["kind"]
        attrs["causes"] = ahead["kinds"]
        if ahead["first"] is not None:
            attrs["first_slippery"] = dt_util.as_local(ahead["first"]).isoformat()
            attrs["last_slippery"] = dt_util.as_local(ahead["last"]).isoformat()
            attrs["hours_until_slippery"] = max(0, round((ahead["first"] - dt_util.utcnow()).total_seconds() / 3600))
        return attrs


class CoolNightSensor(_Base):
    """On when a hot day (25 °C or more) is followed by a cool night (17 °C
    or less before 09:00): airing at night cools the house."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "cool_night")

    @property
    def is_on(self) -> bool | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        low, high = night_minimum(snap), todays_high(snap)
        return low is not None and high is not None and high >= HOT_DAY_MIN and low[1] <= COOL_NIGHT_MAX

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        low = night_minimum(snap) if snap else None
        return {
            "hot_day_from": HOT_DAY_MIN,
            "cool_night_up_to": COOL_NIGHT_MAX,
            "today_high": todays_high(snap) if snap else None,
            "night_minimum": low[1] if low else None,
            "night_minimum_at": dt_util.as_local(low[0]).isoformat() if low else None,
        }


class WateringNeededSensor(_Base):
    """On when today reaches 20 °C or more and the rain still in the ground
    and the rain forecast for the next 48 hours come to less than 2 mm.
    Without a weather station it looks ahead only."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator, climate: ClimateCoordinator | None, measured: MeasuredToday | None) -> None:
        super().__init__(hass, entry, coordinator, "watering_needed")
        self._climate = climate
        self._measured = measured

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._climate is not None:
            self.async_on_remove(self._climate.async_add_listener(self.async_write_ha_state))
        if self._measured is not None:
            self.async_on_remove(self._measured.async_add_listener(self.async_write_ha_state))

    def _rain_today(self) -> float | None:
        total = self._measured.total(PRECIP_COLUMN) if self._measured is not None else None
        return round(total.value, 1) if total is not None else None

    def _rain_left(self) -> float | None:
        """Unknown until the station's days are read."""
        climate = self._climate.data if self._climate is not None else None
        if climate is None or not climate.soil:
            return None
        kept = self._measured.rain_of_days() if self._measured is not None else {}
        return rain_left(climate.soil, kept, self._rain_today(), dt_util.now())

    @property
    def is_on(self) -> bool | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        rain, high = window_sum(snap.hourly.get("rre150h0"), WATERING_HOURS), todays_high(snap)
        return rain is not None and high is not None and high >= WATERING_MIN_HIGH and rain + (self._rain_left() or 0.0) < WATERING_MAX_RAIN

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        return {
            "window_hours": WATERING_HOURS,
            "max_rain_mm": WATERING_MAX_RAIN,
            "warm_day_from": WATERING_MIN_HIGH,
            "precipitation_next_48h": window_sum(snap.hourly.get("rre150h0"), WATERING_HOURS) if snap else None,
            "precipitation_today": self._rain_today(),
            "rain_left_in_ground": self._rain_left(),
            "today_high": todays_high(snap) if snap else None,
        }


class LocalFrostTonightSensor(CoordinatorEntity[LocalCoordinator], BinarySensorEntity):
    """On when the local forecast — the hourly forecast corrected by the
    user's outdoor sensor — drops to 0 °C or below between now and 09:00 of
    the next morning. Unknown until enough hours have been compared. It has
    no device class on purpose: the frost trigger and condition pick their
    entity by the class "cold", which stays the frost sensor's alone."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION
    _attr_translation_key = "local_frost_tonight"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: LocalCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_local_frost_tonight"
        self._attr_device_info = device_info(hass, entry)
        self.entity_id = f"binary_sensor.{DOMAIN}_{entry_suffix(entry)}_local_frost_tonight"

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.forecast.last_update_success

    @property
    def is_on(self) -> bool | None:
        data = self.coordinator.data
        if data is None or data.snapshot is None:
            return None
        low = night_minimum(data.snapshot)
        return low is not None and low[1] <= FROST_THRESHOLD

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        attrs: dict[str, Any] = {"threshold": FROST_THRESHOLD}
        if data is None:
            return attrs
        attrs["sensor"] = data.reference
        attrs["learning"] = not data.learned.ready
        official = self.coordinator.forecast.data
        low_official = night_minimum(official) if official else None
        attrs["official_night_minimum"] = low_official[1] if low_official else None
        if data.snapshot is not None:
            low = night_minimum(data.snapshot)
            if low is not None:
                attrs["night_minimum"] = low[1]
                attrs["night_minimum_at"] = dt_util.as_local(low[0]).isoformat()
        return attrs
