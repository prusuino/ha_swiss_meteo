"""Sensors: the station's 10-minute values (the precipitation from the
precipitation station when one is chosen), what the stations measured
since local midnight (high, low, rain, sunshine, strongest gust), a few
figures from the
forecast (today's and tomorrow's high, low and precipitation), and
diagnostics (forecast run, station time, traffic)."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    DEGREE,
    PERCENTAGE,
    UV_INDEX,
    EntityCategory,
    UnitOfIrradiance,
    UnitOfLength,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
    UnitOfTime,
    UnitOfVolumetricFlux,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import slugify
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    ATTRIBUTION,
    ATTRIBUTION_OPEN_METEO,
    ATTRIBUTION_WARNINGS,
    CONF_PRECIP_STATION,
    CONF_PRECIP_STATION_NAME,
    DOMAIN,
    PRECIP_COLUMN,
    STATION_PARAMS,
)

try:  # the enum of newer releases; the plain constant is deprecated there
    from homeassistant.const import UnitOfDensity

    _MICROGRAMS_PER_CUBIC_METER: str = UnitOfDensity.MICROGRAMS_PER_CUBIC_METER
except (ImportError, AttributeError):  # pragma: no cover - older Home Assistant
    from homeassistant.const import CONCENTRATION_MICROGRAMS_PER_CUBIC_METER

    _MICROGRAMS_PER_CUBIC_METER = CONCENTRATION_MICROGRAMS_PER_CUBIC_METER

from .climatology import HIGH as CLIMATE_HIGH
from .climatology import LOW as CLIMATE_LOW
from .climatology import MEAN as CLIMATE_MEAN
from .climatology import NORMAL_PERIOD, ClimateCoordinator
from .climatology import RAIN as CLIMATE_RAIN
from .climatology import SUN as CLIMATE_SUN
from .cleanup import platform_done, recording
from .coordinator import EntryData, ForecastCoordinator, PrecipCoordinator, StationCoordinator
from .derived import night_minimum
from .forecast import day_from_hourly, hour_floor, value_at
from .watch import WatchManager
from .local import LEAD, READY_AFTER, SCORE_DAYS, TEMPERATURE, LocalCoordinator, LocalData
from .measured import Extreme, MeasuredToday
from .ogd import GUST_COLUMN, SUNSHINE_COLUMN, TEMPERATURE_COLUMN
from .airing import AiringEntity, Room, rooms
from .device import device_info, entry_suffix, open_meteo_device_info, person_device_info, place_device_info, room_device_info, station_choice
from .follow import Follower, followers
from .derived import (
    HDD_BASE,
    HDD_THRESHOLD,
    apparent_temperature,
    day_mean,
    day_sum,
    heating_degree_days,
    ZERO_DEGREE_LEVEL,
    hours_covered,
    lowest_zero_degree_level,
    SNOW_WINDOW_HOURS,
    snow_ahead,
    next_rain,
    pressure_trend,
    rain_probability,
    strongest_gust,
    strongest_gust_ahead,
    window_sum,
)
from .fog import STATES as FOG_STATES, FogCoordinator
from .forecast import cloud_coverage, cloud_layer, daily_values
from .meteoalarm import LEVELS as WARNING_LEVELS, Place, WarningsCoordinator, WarningsData
from .open_meteo import AQI_LEVELS, POLLEN_SPECIES, OpenMeteoCoordinator, aqi_level
from .radar import RAIN_MIN, RadarCoordinator, RadarData
from .pollen import LEVELS, SPECIES, PollenCoordinator
from .localization import get_language
from .summary import day_summary, main_weather

# key -> (device class, unit, state class, enabled by default)
_STATION_META: dict[str, tuple[SensorDeviceClass | None, str | None, SensorStateClass, bool]] = {
    "temperature": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, SensorStateClass.MEASUREMENT, True),
    "temperature_5cm": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, SensorStateClass.MEASUREMENT, False),
    "dew_point": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, SensorStateClass.MEASUREMENT, True),
    "humidity": (SensorDeviceClass.HUMIDITY, PERCENTAGE, SensorStateClass.MEASUREMENT, True),
    "pressure_qnh": (SensorDeviceClass.ATMOSPHERIC_PRESSURE, UnitOfPressure.HPA, SensorStateClass.MEASUREMENT, True),
    "pressure_qff": (SensorDeviceClass.ATMOSPHERIC_PRESSURE, UnitOfPressure.HPA, SensorStateClass.MEASUREMENT, False),
    "pressure_station": (SensorDeviceClass.PRESSURE, UnitOfPressure.HPA, SensorStateClass.MEASUREMENT, False),
    "wind_speed": (SensorDeviceClass.WIND_SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, SensorStateClass.MEASUREMENT, True),
    "wind_gust": (SensorDeviceClass.WIND_SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, SensorStateClass.MEASUREMENT, True),
    "wind_direction": (None, DEGREE, SensorStateClass.MEASUREMENT, True),
    "precipitation": (SensorDeviceClass.PRECIPITATION, UnitOfPrecipitationDepth.MILLIMETERS, SensorStateClass.MEASUREMENT, True),
    "sunshine": (SensorDeviceClass.DURATION, UnitOfTime.MINUTES, SensorStateClass.MEASUREMENT, True),
    "global_radiation": (SensorDeviceClass.IRRADIANCE, UnitOfIrradiance.WATTS_PER_SQUARE_METER, SensorStateClass.MEASUREMENT, True),
    "diffuse_radiation": (SensorDeviceClass.IRRADIANCE, UnitOfIrradiance.WATTS_PER_SQUARE_METER, SensorStateClass.MEASUREMENT, False),
    "snow_depth": (SensorDeviceClass.DISTANCE, UnitOfLength.CENTIMETERS, SensorStateClass.MEASUREMENT, False),
    "wind_chill": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, SensorStateClass.MEASUREMENT, False),
    "soil_temperature_5cm": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, SensorStateClass.MEASUREMENT, False),
    "soil_temperature_10cm": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, SensorStateClass.MEASUREMENT, False),
    "soil_temperature_20cm": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, SensorStateClass.MEASUREMENT, False),
    "surface_temperature": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, SensorStateClass.MEASUREMENT, False),
    "vapour_pressure": (SensorDeviceClass.PRESSURE, UnitOfPressure.HPA, SensorStateClass.MEASUREMENT, False),
    "wind_gust_3s": (SensorDeviceClass.WIND_SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, SensorStateClass.MEASUREMENT, False),
    "geopotential_850": (None, "gpm", SensorStateClass.MEASUREMENT, False),
    "geopotential_700": (None, "gpm", SensorStateClass.MEASUREMENT, False),
    "longwave_incoming": (SensorDeviceClass.IRRADIANCE, UnitOfIrradiance.WATTS_PER_SQUARE_METER, SensorStateClass.MEASUREMENT, False),
    "longwave_outgoing": (SensorDeviceClass.IRRADIANCE, UnitOfIrradiance.WATTS_PER_SQUARE_METER, SensorStateClass.MEASUREMENT, False),
    "reflected_radiation": (SensorDeviceClass.IRRADIANCE, UnitOfIrradiance.WATTS_PER_SQUARE_METER, SensorStateClass.MEASUREMENT, False),
    "foehn_index": (None, None, SensorStateClass.MEASUREMENT, False),
}


# The coordinators do the reading; the entities only show what they hold.
PARALLEL_UPDATES = 0


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    data: EntryData = entry.runtime_data
    async_add_entities = recording(entry, "sensor", async_add_entities)
    entities: list[SensorEntity] = []
    if data.station is not None:
        for column, (key, _unit) in STATION_PARAMS.items():
            if column == PRECIP_COLUMN and data.precip is not None:
                continue  # measured by the precipitation station instead
            entities.append(StationSensor(hass, entry, data.station, column, key))
        entities += [ApparentTemperatureSensor(hass, entry, data.station), PressureTrendSensor(hass, entry, data.station)]
        entities.append(StationTimeSensor(hass, entry, data.station))
    if data.climate is not None:
        entities += [ClimateSensor(hass, entry, data.climate, key) for key in CLIMATE_KEYS]
    if data.precip is not None:
        entities.append(PrecipSensor(hass, entry, data.precip))
    if data.measured is not None:
        # the same rule as for the 10-minute values: one sensor for each value
        # of the stations chosen; what a station does not measure stays unknown
        entities += [MeasuredTodaySensor(hass, entry, data.measured, key) for key, meta in _MEASURED_META.items() if data.measured.source(meta[0]) is not None]
    for day_key in ("today", "tomorrow"):
        for what in ("max", "min", "precipitation"):
            entities.append(DayValueSensor(hass, entry, data.forecast, day_key, what))
        entities.append(SummarySensor(hass, entry, data.forecast, day_key))
    for key in DERIVED_KEYS:
        if not data.forecast.hourly_enabled and key not in _DAILY_ONLY_KEYS:
            continue
        if key in _EXTENDED_KEYS and not data.forecast.extended_enabled:
            continue  # their series is only read with the extended hourly values
        entities.append(DerivedSensor(hass, entry, data.forecast, key))
    if data.fog is not None:
        entities.append(FogSensor(hass, entry, data.fog))
    if data.pollen is not None:
        for species in SPECIES:
            entities.append(PollenSensor(hass, entry, data.pollen, species))
        entities.append(PollenLevelSensor(hass, entry, data.pollen))
    if data.warnings is not None:
        entities.append(WarningLevelSensor(hass, entry, data.warnings))
        for place in data.warnings.places:
            async_add_entities([PlaceWarningLevelSensor(hass, entry, data.warnings, place)], config_subentry_id=place.key)
    if data.radar is not None:
        entities += [RadarRateSensor(hass, entry, data.radar), RadarDistanceSensor(hass, entry, data.radar), RadarEtaSensor(hass, entry, data.radar)]
    if data.open_meteo is not None:
        for key in _OPEN_METEO_META:
            entities.append(OpenMeteoSensor(hass, entry, data.open_meteo, key))
        entities.append(AirQualityLevelSensor(hass, entry, data.open_meteo))
        entities.append(UvIndexMaxSensor(hass, entry, data.open_meteo))
        for species in POLLEN_SPECIES:
            entities.append(PollenForecastSensor(hass, entry, data.open_meteo, species))
    if data.local is not None:
        entities += [LocalSensor(hass, entry, data.local, key) for key in LOCAL_KEYS]
    if data.watches is not None:
        entities.append(WatchedWindowsSensor(hass, entry, data.watches))
    entities.append(ForecastRunSensor(hass, entry, data.forecast))
    entities.append(TrafficSensor(hass, entry, data.forecast))
    async_add_entities(entities)
    if data.station is not None:
        for room in rooms(entry):
            async_add_entities([AiringHumiditySensor(hass, entry, data.station, room)], config_subentry_id=room.key)
    for follower in followers(entry):
        with_person: list[SensorEntity] = []
        if data.radar is not None:
            with_person.append(PersonRainEtaSensor(hass, entry, data.radar, follower))
        if data.warnings is not None:
            with_person.append(PersonWarningLevelSensor(hass, entry, data.warnings, follower))
        async_add_entities(with_person, config_subentry_id=follower.key)
    platform_done(entry, "sensor")


class _Base[CoordinatorT: DataUpdateCoordinator[Any]](CoordinatorEntity[CoordinatorT], SensorEntity):
    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: CoordinatorT, key: str) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_translation_key = key  # name, icon and state texts: strings.json and icons.json
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = device_info(hass, entry)
        self.entity_id = f"sensor.{DOMAIN}_{entry_suffix(entry)}_{key}"


class StationSensor(_Base[StationCoordinator]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: StationCoordinator, column: str, key: str) -> None:
        super().__init__(hass, entry, coordinator, key)
        self._column = column
        device_class, unit, state_class, enabled = _STATION_META[key]
        if device_class is not None:
            self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self._attr_state_class = state_class
        self._attr_entity_registry_enabled_default = enabled

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    @property
    def native_value(self) -> float | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.values.get(self._column)


class PrecipSensor(StationSensor):
    """The 10-minute precipitation of the entry's precipitation station. It
    takes the place of the weather station's value under the same unique
    id, so the entity and its history stay whichever station measures, and
    it names its station in the attributes."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: PrecipCoordinator) -> None:
        super().__init__(hass, entry, coordinator, PRECIP_COLUMN, STATION_PARAMS[PRECIP_COLUMN][0])
        self._station_name = station_choice(entry, CONF_PRECIP_STATION, CONF_PRECIP_STATION_NAME)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"station": self.coordinator.station, "station_name": self._station_name}


# key -> (column of the station file, device class, unit, state class)
_MEASURED_META: dict[str, tuple[str, SensorDeviceClass, str, SensorStateClass]] = {
    "measured_max_today": (TEMPERATURE_COLUMN, SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, SensorStateClass.MEASUREMENT),
    "measured_min_today": (TEMPERATURE_COLUMN, SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, SensorStateClass.MEASUREMENT),
    "measured_precipitation_today": (PRECIP_COLUMN, SensorDeviceClass.PRECIPITATION, UnitOfPrecipitationDepth.MILLIMETERS, SensorStateClass.TOTAL),
    "measured_sunshine_today": (SUNSHINE_COLUMN, SensorDeviceClass.DURATION, UnitOfTime.MINUTES, SensorStateClass.TOTAL),
    "measured_max_gust_today": (GUST_COLUMN, SensorDeviceClass.WIND_SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, SensorStateClass.MEASUREMENT),
}
MEASURED_KEYS = tuple(_MEASURED_META)


class MeasuredTodaySensor(SensorEntity):
    """What the station measured since local midnight: the highest and the
    lowest temperature and the strongest gust (each with the time of the
    row as the attribute `at`), the rain and the sunshine as sums. Kept
    from the 10-minute values (see measured.py); unknown until the first
    value of the day, so a sum of zero means that nothing fell, not that
    nothing was measured. The sums start anew at local midnight and say so
    with `last_reset`, as Home Assistant wants it of a total that is not
    counted up for ever."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION
    _attr_should_poll = False

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, measured: MeasuredToday, key: str) -> None:
        self._measured = measured
        self._key = key
        self._column, device_class, unit, state_class = _MEASURED_META[key]
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = device_info(hass, entry)
        self.entity_id = f"sensor.{DOMAIN}_{entry_suffix(entry)}_{key}"
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self._attr_state_class = state_class
        self._attr_suggested_display_precision = 1
        if device_class is SensorDeviceClass.DURATION:
            # summed in the station's minutes, shown in hours like the forecast's sunshine
            self._attr_suggested_unit_of_measurement = UnitOfTime.HOURS

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # after every read of the station, and at midnight when the day starts anew
        self.async_on_remove(self._measured.async_add_listener(self.async_write_ha_state))

    @property
    def available(self) -> bool:
        # like the 10-minute values: not while the station's file is too old
        source = self._measured.source(self._column)
        return source is not None and source.last_update_success and source.fresh

    def _extreme(self) -> Extreme | None:
        if self._key == "measured_min_today":
            return self._measured.lowest(self._column)
        return self._measured.highest(self._column)

    @property
    def native_value(self) -> float | None:
        if self.state_class == SensorStateClass.TOTAL:
            total = self._measured.total(self._column)
            return round(total.value, 1) if total else None
        extreme = self._extreme()
        return extreme.value if extreme else None

    @property
    def last_reset(self) -> datetime | None:
        return dt_util.start_of_local_day() if self.state_class == SensorStateClass.TOTAL else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        source = self._measured.source(self._column)
        attrs: dict[str, Any] = {"station": source.station if source else None}
        if self.state_class == SensorStateClass.TOTAL:
            total = self._measured.total(self._column)
            attrs["since"] = dt_util.as_local(total.since).isoformat() if total else None
            attrs["measurements"] = total.rows if total else 0
        else:
            extreme = self._extreme()
            attrs["at"] = dt_util.as_local(extreme.at).isoformat() if extreme else None
        return attrs


class StationTimeSensor(_Base[StationCoordinator]):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: StationCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "station_time")

    @property
    def available(self) -> bool:
        # the first read runs after the setup: no time to tell before it
        return super().available and self.coordinator.data is not None

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.data.timestamp if self.coordinator.data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"station": self.coordinator.station, "fresh": self.coordinator.fresh}


class DayValueSensor(_Base[ForecastCoordinator]):
    """Today's / tomorrow's high, low or precipitation from the daily forecast."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator, day_key: str, what: str) -> None:
        super().__init__(hass, entry, coordinator, f"{day_key}_{what}")
        self._offset = 0 if day_key == "today" else 1
        self._what = what
        if what == "precipitation":
            self._attr_device_class = SensorDeviceClass.PRECIPITATION
            self._attr_native_unit_of_measurement = UnitOfPrecipitationDepth.MILLIMETERS
        else:
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    @property
    def native_value(self) -> float | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        param = {"max": "tre200px", "min": "tre200pn", "precipitation": "rka150p0"}[self._what]
        day = dt_util.now().date()
        if self._offset:
            day = day + timedelta(days=self._offset)
        return daily_values(snap, param).get(day)


# key -> (device class, unit, enabled by default)
_DERIVED_META: dict[str, tuple[SensorDeviceClass | None, str | None, bool]] = {
    "today_mean": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, True),
    "tomorrow_mean": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, True),
    "heating_degree_days_today": (None, "K·d", True),
    "heating_degree_days_tomorrow": (None, "K·d", True),
    "radiation_today": (None, "kWh/m²", True),
    "radiation_tomorrow": (None, "kWh/m²", True),
    "sunshine_today": (SensorDeviceClass.DURATION, UnitOfTime.HOURS, True),
    "sunshine_tomorrow": (SensorDeviceClass.DURATION, UnitOfTime.HOURS, True),
    "precipitation_next_24h": (SensorDeviceClass.PRECIPITATION, UnitOfPrecipitationDepth.MILLIMETERS, True),
    "next_rain": (SensorDeviceClass.TIMESTAMP, None, True),
    "snow_next_24h": (SensorDeviceClass.PRECIPITATION, UnitOfPrecipitationDepth.MILLIMETERS, True),
    "today_precipitation_probability": (None, PERCENTAGE, True),
    "tomorrow_precipitation_probability": (None, PERCENTAGE, True),
    "today_max_gust": (SensorDeviceClass.WIND_SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, True),
    "tomorrow_max_gust": (SensorDeviceClass.WIND_SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, True),
    "max_gust_next_24h": (SensorDeviceClass.WIND_SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, True),
    "zero_degree_level": (SensorDeviceClass.DISTANCE, UnitOfLength.METERS, False),
    "zero_degree_level_min_48h": (SensorDeviceClass.DISTANCE, UnitOfLength.METERS, False),
    "cloud_cover": (None, PERCENTAGE, False),
    "cloud_cover_low": (None, PERCENTAGE, False),
    "cloud_cover_mid": (None, PERCENTAGE, False),
    "cloud_cover_high": (None, PERCENTAGE, False),
}
DERIVED_KEYS = tuple(_DERIVED_META)
# These work without the hourly forecast: from the daily files (mean from
# high and low) or from the few hourly series read along with them.
_DAILY_ONLY_KEYS = (
    "today_mean",
    "tomorrow_mean",
    "heating_degree_days_today",
    "heating_degree_days_tomorrow",
    "today_precipitation_probability",
    "tomorrow_precipitation_probability",
    "today_max_gust",
    "tomorrow_max_gust",
    "max_gust_next_24h",
)
# These need a series of the extended hourly values: without that option
# it is not read, and the sensors are not created.
_EXTENDED_KEYS = (
    "zero_degree_level",
    "zero_degree_level_min_48h",
    "cloud_cover",
    "cloud_cover_low",
    "cloud_cover_mid",
    "cloud_cover_high",
)
# The hours the lowest zero-degree level is looked for in.
ZERO_DEGREE_HOURS = 48


class SummarySensor(_Base[ForecastCoordinator]):
    """The day in one sentence (summary.py), in the language of Home Assistant."""

    _unrecorded_attributes = frozenset({"parts"})

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator, day_key: str) -> None:
        super().__init__(hass, entry, coordinator, f"{day_key}_summary")
        self._ahead = 1 if day_key == "tomorrow" else 0

    def _summary(self) -> dict[str, Any] | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        return day_summary(snap, dt_util.now().date() + timedelta(days=self._ahead), get_language(self.hass))

    @property
    def native_value(self) -> str | None:
        summary = self._summary()
        return summary["text"][:255] if summary else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        summary = self._summary()
        return {"weather": main_weather(summary["parts"]), "parts": summary["parts"]} if summary else {}


class DerivedSensor(_Base[ForecastCoordinator]):
    """A figure computed from the forecast series: daily mean and heating
    degree days (SIA 381/3, 12/20), global radiation and sunshine sums,
    the precipitation of the next 24 hours, the next hour with rain, and
    with the extended hourly values the zero-degree level."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator, key: str) -> None:
        super().__init__(hass, entry, coordinator, key)
        self._key = key
        device_class, unit, enabled = _DERIVED_META[key]
        if device_class is not None:
            self._attr_device_class = device_class
        if unit is not None:
            self._attr_native_unit_of_measurement = unit
        self._attr_entity_registry_enabled_default = enabled
        if device_class != SensorDeviceClass.TIMESTAMP:
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_suggested_display_precision = 0 if key.endswith("_probability") or "max_gust" in key or key in _EXTENDED_KEYS else 1

    def _day(self) -> date:
        day = dt_util.now().date()
        return day + timedelta(days=1) if "tomorrow" in self._key else day

    @property
    def native_value(self) -> float | datetime | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        key = self._key
        if key in ("today_mean", "tomorrow_mean"):
            return day_mean(snap, self._day())
        if key.startswith("heating_degree_days"):
            return heating_degree_days(day_mean(snap, self._day()))
        if key.startswith("radiation"):
            total = day_sum(snap, "gre000h0", self._day())  # W/m² hourly means -> Wh/m²
            return round(total / 1000, 2) if total is not None else None
        if key.startswith("sunshine"):
            total = day_sum(snap, "sre000h0", self._day())  # minutes
            return round(total / 60, 1) if total is not None else None
        if key == "precipitation_next_24h":
            return window_sum(snap.hourly.get("rre150h0"), 24)
        if key == "snow_next_24h":
            snow = snow_ahead(snap)
            return snow["snow_mm"] if snow else None
        if key.endswith("_probability"):
            return rain_probability(snap, self._day())
        if key.endswith("_max_gust"):
            peak = strongest_gust(snap, self._day())
            return peak[1] if peak else None
        if key == "max_gust_next_24h":
            peak = strongest_gust_ahead(snap, 24)
            return peak[1] if peak else None
        if key == "zero_degree_level":
            return value_at(snap.hourly.get(ZERO_DEGREE_LEVEL), dt_util.utcnow())
        if key == "zero_degree_level_min_48h":
            lowest = lowest_zero_degree_level(snap, ZERO_DEGREE_HOURS)
            return lowest[1] if lowest else None
        if key == "cloud_cover":
            return cloud_coverage(snap, dt_util.utcnow())
        if key.startswith("cloud_cover_"):
            return cloud_layer(snap, key.removeprefix("cloud_cover_"), dt_util.utcnow())
        if key == "next_rain":
            hit = next_rain(snap)
            return hit[0] if hit else None
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        if snap is None:
            return {}
        key = self._key
        if key.startswith("heating_degree_days"):
            return {"threshold": HDD_THRESHOLD, "base": HDD_BASE, "mean_temperature": day_mean(snap, self._day())}
        if key.startswith(("radiation", "sunshine", "today_mean", "tomorrow_mean")):
            return {"hours_in_forecast": hours_covered(snap, self._day())}
        if key.endswith("_max_gust"):
            peak = strongest_gust(snap, self._day())
            return {"at": dt_util.as_local(peak[0]).isoformat() if peak else None}
        if key == "max_gust_next_24h":
            peak = strongest_gust_ahead(snap, 24)
            return {"at": dt_util.as_local(peak[0]).isoformat() if peak else None}
        if key == "zero_degree_level_min_48h":
            lowest = lowest_zero_degree_level(snap, ZERO_DEGREE_HOURS)
            return {"at": dt_util.as_local(lowest[0]).isoformat() if lowest else None, "hours": ZERO_DEGREE_HOURS}
        if key == "snow_next_24h":
            snow = snow_ahead(snap)
            if snow is None:
                return {}
            return {
                "hours": SNOW_WINDOW_HOURS,
                "mixed_precipitation": snow["sleet_mm"],
                "snow_hours": snow["snow_hours"],
                "first_snow": dt_util.as_local(snow["first"]).isoformat() if snow["first"] else None,
            }
        if key == "next_rain":
            hit = next_rain(snap)
            if hit is None:
                return {}
            return {"precipitation_mm": hit[1], "hours_until": max(0, round((hit[0] - dt_util.utcnow()).total_seconds() / 3600))}
        return {}


class PollenSensor(_Base[PollenCoordinator]):
    """The newest hourly concentration of one species, with the day's mean
    and the MeteoSwiss load class as attributes."""

    _attr_native_unit_of_measurement = "pollen/m³"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: PollenCoordinator, species: str) -> None:
        super().__init__(hass, entry, coordinator, f"pollen_{species}")
        self._species = species

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    @property
    def native_value(self) -> float | None:
        return self.coordinator.data.current.get(self._species) if self.coordinator.data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if data is None:
            return {}
        return {
            "station": data.abbr,
            "measured": data.timestamp.isoformat(),
            "daily_mean": data.daily_mean.get(self._species),
            "hours_today": data.hours,
            "level": self.coordinator.level(self._species),
        }


class PollenLevelSensor(_Base[PollenCoordinator]):
    """The highest MeteoSwiss load class over the seven species, from the
    day's mean concentrations."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(LEVELS)

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: PollenCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "pollen_level")

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    @property
    def native_value(self) -> str | None:
        return self.coordinator.overall_level()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if data is None:
            return {}
        attrs: dict[str, Any] = {"station": data.abbr, "measured": data.timestamp.isoformat()}
        for species in SPECIES:
            attrs[species] = self.coordinator.level(species)
        attrs["highest"] = [s for s in SPECIES if self.coordinator.level(s) == self.coordinator.overall_level()]
        return attrs


# key -> (series, device class, unit, display precision)
_OPEN_METEO_META: dict[str, tuple[str, SensorDeviceClass | None, str | None, int]] = {
    "air_quality_index": ("european_aqi", SensorDeviceClass.AQI, None, 0),
    "pm10": ("pm10", SensorDeviceClass.PM10, _MICROGRAMS_PER_CUBIC_METER, 1),
    "pm2_5": ("pm2_5", SensorDeviceClass.PM25, _MICROGRAMS_PER_CUBIC_METER, 1),
    "nitrogen_dioxide": ("nitrogen_dioxide", SensorDeviceClass.NITROGEN_DIOXIDE, _MICROGRAMS_PER_CUBIC_METER, 1),
    "ozone": ("ozone", SensorDeviceClass.OZONE, _MICROGRAMS_PER_CUBIC_METER, 0),
    "uv_index": ("uv_index", None, UV_INDEX, 1),
}


class _OpenMeteoBase(_Base[OpenMeteoCoordinator]):
    """A value from the optional Open-Meteo read: modelled, not measured and
    not from MeteoSwiss, hence its own device and attribution. The value is
    the one of the running hour, so the state is also written at the top of
    each hour, between two reads."""

    _attr_attribution = ATTRIBUTION_OPEN_METEO

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: OpenMeteoCoordinator, key: str) -> None:
        super().__init__(hass, entry, coordinator, key)
        self._attr_device_info = open_meteo_device_info(hass, entry)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(async_track_time_change(self.hass, self._hour_changed, minute=0, second=10))

    @callback
    def _hour_changed(self, _now: datetime) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    def _day_max(self, series: str, offset: int) -> float | None:
        data = self.coordinator.data
        if data is None:
            return None
        return data.day_max(series, dt_util.now().date() + timedelta(days=offset))


class OpenMeteoSensor(_OpenMeteoBase):
    """One hourly value: the air quality index, a pollutant or the UV index."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: OpenMeteoCoordinator, key: str) -> None:
        super().__init__(hass, entry, coordinator, key)
        self._series, device_class, unit, precision = _OPEN_METEO_META[key]
        if device_class is not None:
            self._attr_device_class = device_class
        if unit is not None:
            self._attr_native_unit_of_measurement = unit
        self._attr_suggested_display_precision = precision

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.data
        return data.value(self._series, dt_util.utcnow()) if data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if data is None:
            return {}
        return {
            "today_max": self._day_max(self._series, 0),
            "tomorrow_max": self._day_max(self._series, 1),
            "model_read": data.fetched.isoformat(),
        }


class AirQualityLevelSensor(_OpenMeteoBase):
    """The band of the European Air Quality Index, in words."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(AQI_LEVELS)

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: OpenMeteoCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "air_quality_level")

    @property
    def native_value(self) -> str | None:
        data = self.coordinator.data
        return aqi_level(data.value("european_aqi", dt_util.utcnow())) if data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if data is None:
            return {}
        return {
            "index": data.value("european_aqi", dt_util.utcnow()),
            "today_worst": aqi_level(self._day_max("european_aqi", 0)),
            "tomorrow_worst": aqi_level(self._day_max("european_aqi", 1)),
        }


class UvIndexMaxSensor(_OpenMeteoBase):
    """Today's highest UV index and the hour it is reached."""

    _attr_native_unit_of_measurement = UV_INDEX
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: OpenMeteoCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "uv_index_max_today")

    @property
    def native_value(self) -> float | None:
        return self._day_max("uv_index", 0)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if data is None:
            return {}
        peak = data.day_peak("uv_index", dt_util.now().date())
        return {
            "time": dt_util.as_local(peak[1]).isoformat() if peak else None,
            "clear_sky_max": self._day_max("uv_index_clear_sky", 0),
            "tomorrow_max": self._day_max("uv_index", 1),
        }


class PollenForecastSensor(_OpenMeteoBase):
    """The modelled concentration of one species in the running hour, with
    the highest value of each forecast day. Outside the season the model
    has no values and the sensor shows unknown."""

    _attr_native_unit_of_measurement = "grains/m³"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: OpenMeteoCoordinator, species: str) -> None:
        super().__init__(hass, entry, coordinator, f"pollen_forecast_{species}")
        self._series = f"{species}_pollen"
        # Olive trees hardly matter north of the Alps.
        self._attr_entity_registry_enabled_default = species != "olive"

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.data
        return data.value(self._series, dt_util.utcnow()) if data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if data is None:
            return {}
        return {
            "today_max": self._day_max(self._series, 0),
            "tomorrow_max": self._day_max(self._series, 1),
            "daily_max": data.daily_max(self._series),
        }


class FogSensor(_Base[FogCoordinator]):
    """Fog or low stratus at the station, judged from its values and from
    stations around and above it (see fog.py): none, fog, low_stratus.
    With low stratus the attributes give the span its top lies in."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(FOG_STATES)

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: FogCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "fog")

    @property
    def available(self) -> bool:
        # judged once the station has answered, which is after the setup
        return super().available and self.coordinator.data is not None

    @property
    def native_value(self) -> str | None:
        return self.coordinator.data.state if self.coordinator.data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if data is None:
            return {}
        return {
            "basis": data.basis,
            "top_min": data.top_min,
            "top_max": data.top_max,
            "stations": data.stations,
            "judged": data.judged.isoformat(),
            "estimate": "from station measurements (sunshine, humidity), not an observation",
        }


class WarningLevelSensor(_Base[WarningsCoordinator]):
    """The highest MeteoAlarm colour of the official warnings in force for
    the forecast point: none, yellow, orange, red. The type of the most
    severe warning in force and the warnings themselves (in force and
    announced) are attributes."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(WARNING_LEVELS)
    _attr_attribution = ATTRIBUTION_WARNINGS

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: WarningsCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "warning_level")

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    @property
    def _warnings(self) -> WarningsData | None:
        """The warnings this entity tells: those of the forecast point."""
        return self.coordinator.data

    @property
    def native_value(self) -> str | None:
        data = self._warnings
        return data.level() if data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self._warnings
        if data is None:
            return {}
        active = data.active
        upcoming = data.upcoming
        onsets = [w.onset for w in upcoming if w.onset]
        leading = data.leading()
        return {
            "type": leading.type_key if leading else None,
            "count": len(active),
            "upcoming": len(upcoming),
            "highest_upcoming": max((w.level for w in upcoming), key=WARNING_LEVELS.index) if upcoming else "none",
            "next_onset": min(onsets).isoformat() if onsets else None,
            "warnings": data.as_list(),
            "feed_alerts": data.total,
            "fetched": data.fetched.isoformat(),
        }


class PlaceWarningLevelSensor(WarningLevelSensor):
    """The same for a further place of the entry, on the device of that place."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: WarningsCoordinator, place: Place) -> None:
        super().__init__(hass, entry, coordinator)
        self._place = place
        self._attr_unique_id = f"{entry.entry_id}_{place.key}_warning_level"
        self._attr_device_info = place_device_info(hass, entry, place)
        self.entity_id = f"sensor.{DOMAIN}_{entry_suffix(entry)}_{slugify(place.name)}_warning_level"

    @property
    def _warnings(self) -> WarningsData | None:
        data = self.coordinator.data
        return data.places.get(self._place.key) if data else None


class PersonWarningLevelSensor(WarningLevelSensor):
    """The same where a person of the entry is, on the device of that
    person and moving with them; unknown while nobody knows where they are."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: WarningsCoordinator, follower: Follower) -> None:
        super().__init__(hass, entry, coordinator)
        self._key = follower.key
        self._attr_unique_id = f"{entry.entry_id}_{follower.key}_warning_level"
        self._attr_device_info = person_device_info(hass, entry, follower.key, follower.name)
        self.entity_id = f"sensor.{DOMAIN}_{entry_suffix(entry)}_{slugify(follower.name)}_warning_level"

    @property
    def _warnings(self) -> WarningsData | None:
        data = self.coordinator.data
        return data.places.get(self._key) if data else None


class _RadarBase(_Base[RadarCoordinator]):
    """Common part of the radar sensors: available while the newest frame is recent."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: RadarCoordinator, key: str) -> None:
        super().__init__(hass, entry, coordinator, key)

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.data
        if d is None:
            return {}
        return {"radar_time": d.frame_ts.isoformat(), "rain_cells_in_window": d.rain_pixels_window, "estimate": "derived from the MeteoSwiss PRECIP radar composite, not an official nowcast"}


class RadarRateSensor(_RadarBase):
    """Rain rate at the point right now (the 3×3 km maximum around it)."""

    _attr_device_class = SensorDeviceClass.PRECIPITATION_INTENSITY
    _attr_native_unit_of_measurement = UnitOfVolumetricFlux.MILLIMETERS_PER_HOUR
    _attr_suggested_display_precision = 1

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: RadarCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "radar_rain_rate")

    @property
    def native_value(self) -> float | None:
        return self.coordinator.data.rate if self.coordinator.data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.data
        return {**super().extra_state_attributes, "rate_at_point": d.rate_point} if d else {}


class RadarDistanceSensor(_RadarBase):
    """Distance to the nearest rain cell (0.5 mm/h or more), up to 60 km; unknown beyond."""

    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_native_unit_of_measurement = UnitOfLength.KILOMETERS
    _attr_suggested_display_precision = 0

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: RadarCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "radar_rain_distance")

    @property
    def native_value(self) -> float | None:
        return self.coordinator.data.nearest_km if self.coordinator.data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.data
        return {**super().extra_state_attributes, "bearing": d.nearest_bearing, "search_radius_km": 60} if d else {}


def _next_hour(d: RadarData) -> dict[str, Any]:
    """The rain of the coming hour at the point: when it begins, ends and
    is strongest, and the curve itself in steps of five minutes."""
    steps = [(d.frame_ts + timedelta(minutes=5 * i), rate) for i, rate in enumerate(d.next_hour)]
    wet = [i for i, (_ts, rate) in enumerate(steps) if rate >= RAIN_MIN]
    begins = ends = None
    if wet:
        begins = steps[wet[0]][0]
        dry = next((ts for ts, rate in steps[wet[0]:] if rate < RAIN_MIN), None)
        ends = dry
    return {
        "rain_begins": dt_util.as_local(begins).isoformat() if begins else None,
        "rain_ends": dt_util.as_local(ends).isoformat() if ends else None,
        "strongest_rate": max(d.next_hour, default=None),
        "next_hour": [{"time": dt_util.as_local(ts).isoformat(), "rate": rate} for ts, rate in steps],
    }


class RadarEtaSensor(_RadarBase):
    """Minutes until rain reaches the point, from the motion of the rain
    field in the last frames (0 while it rains); unknown when no rain is
    heading here within two hours."""

    _unrecorded_attributes = frozenset({"next_hour"})
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_suggested_display_precision = 0

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: RadarCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "radar_rain_eta")

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.eta_min if self.coordinator.data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.data
        return {**super().extra_state_attributes, "speed_kmh": d.speed_kmh, "direction": d.direction, **_next_hour(d)} if d else {}


class PersonRainEtaSensor(_Base[RadarCoordinator]):
    """Minutes until rain reaches a person of the entry where they are now
    (0 while it rains there); unknown when no rain is heading there within
    two hours, when nobody knows where the person is, or when they are
    outside the radar composite."""

    _unrecorded_attributes = frozenset({"next_hour"})
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: RadarCoordinator, follower: Follower) -> None:
        super().__init__(hass, entry, coordinator, "radar_rain_eta")
        self._key = follower.key
        self._attr_unique_id = f"{entry.entry_id}_{follower.key}_radar_rain_eta"
        self._attr_device_info = person_device_info(hass, entry, follower.key, follower.name)
        self.entity_id = f"sensor.{DOMAIN}_{entry_suffix(entry)}_{slugify(follower.name)}_radar_rain_eta"

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    @property
    def native_value(self) -> int | None:
        d = self.coordinator.spots.get(self._key)
        return d.eta_min if d is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.spots.get(self._key)
        if d is None:
            return {}
        return {
            "raining": d.raining,
            "rain_rate": d.rate,
            "nearest_rain_km": d.nearest_km,
            "speed_kmh": d.speed_kmh,
            "direction": d.direction,
            **_next_hour(d),
            "radar_time": d.frame_ts.isoformat(),
            "estimate": "derived from the MeteoSwiss PRECIP radar composite, not an official nowcast",
        }


class AiringHumiditySensor(AiringEntity, SensorEntity):
    """The relative humidity a room tends to when the air outside is let
    in and takes the room's temperature. Below the room's humidity now,
    airing dries; above it, airing brings water in."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION
    _attr_device_class = SensorDeviceClass.HUMIDITY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _attr_translation_key = "airing_humidity"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: StationCoordinator, room: Room) -> None:
        super().__init__(coordinator)
        self._room = room
        self._attr_unique_id = f"{entry.entry_id}_{room.key}_airing_humidity"
        self._attr_device_info = room_device_info(hass, entry, room.key, room.name)
        self.entity_id = f"sensor.{DOMAIN}_{entry_suffix(entry)}_{slugify(room.name)}_airing_humidity"

    @property
    def native_value(self) -> float | None:
        airing = self._airing
        return round(airing.after, 1) if airing is not None else None


class ForecastRunSensor(_Base[ForecastCoordinator]):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "forecast_run")

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.data.run if self.coordinator.data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        if snap is None:
            return {}
        return {
            "daily_fetched": snap.daily_fetched.isoformat() if snap.daily_fetched else None,
            "hourly_fetched": snap.hourly_fetched.isoformat() if snap.hourly_fetched else None,
            "parameters_daily": sorted(snap.daily),
            "parameters_hourly": sorted(snap.hourly),
            "missing": snap.missing,
            "restored": self.coordinator.restored,
        }


class TrafficSensor(_Base[ForecastCoordinator]):
    """Megabytes read from MeteoSwiss since local midnight: the integration
    reads slices of large files, and this shows that it stays small."""

    _attr_device_class = SensorDeviceClass.DATA_SIZE
    _attr_native_unit_of_measurement = "MB"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_suggested_display_precision = 2

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ForecastCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "traffic_today")

    @property
    def native_value(self) -> float | None:
        snap = self.coordinator.data
        return round(snap.bytes_today / 1_000_000, 3) if snap else None

    @property
    def last_reset(self) -> datetime | None:
        # the day the count is of: it starts anew with the first read after
        # local midnight, and the statistics must not take that for a loss
        snap = self.coordinator.data
        return snap.traffic_day if snap else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        if snap is None:
            return {}
        return {
            "requests_today": snap.requests_today,
            "last_read_requests": snap.last_requests,
            "last_read_bytes": snap.last_bytes,
        }


class ApparentTemperatureSensor(_Base[StationCoordinator]):
    """What the station's air feels like in the shade, all year (Steadman's
    apparent temperature from temperature, humidity and wind)."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: StationCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "apparent_temperature")

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    @property
    def native_value(self) -> float | None:
        if self.coordinator.data is None:
            return None
        values = self.coordinator.data.values
        return apparent_temperature(values.get("tre200s0"), values.get("ure200s0"), values.get("fu3010z0"))


class PressureTrendSensor(_Base[StationCoordinator]):
    """The change of the station's air pressure over three hours, with a
    word for it (rising, steady, falling) as an attribute."""

    _attr_native_unit_of_measurement = UnitOfPressure.HPA
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: StationCoordinator) -> None:
        super().__init__(hass, entry, coordinator, "pressure_trend")

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.fresh

    def _trend(self) -> tuple[float, str] | None:
        reading = self.coordinator.data
        return pressure_trend(reading.values, reading.earlier) if reading else None

    @property
    def native_value(self) -> float | None:
        trend = self._trend()
        return trend[0] if trend else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        trend = self._trend()
        return {"tendency": trend[1] if trend else None, "hours": 3}


# key -> (unit, device class, state class)
_CLIMATE_META: dict[str, tuple[str | None, SensorDeviceClass | None, SensorStateClass | None]] = {
    "normal_temperature": (UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    "yesterday_temperature": (UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    "temperature_anomaly": ("K", None, SensorStateClass.MEASUREMENT),
    "record_high": (UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, None),
    "record_low": (UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, None),
    "first_frost": (None, SensorDeviceClass.DATE, None),
    "first_snow": (None, SensorDeviceClass.DATE, None),
    "month_temperature": (UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, None),
    "month_precipitation": (UnitOfPrecipitationDepth.MILLIMETERS, SensorDeviceClass.PRECIPITATION, None),
}
CLIMATE_KEYS = tuple(_CLIMATE_META)


class ClimateSensor(_Base[ClimateCoordinator]):
    """A figure from the station's archive: the normal of the calendar day
    (1991–2020), yesterday's mean and how far it was from its normal, the
    day's records since the station started, and the first frost and the
    first snow on the ground of the season (from 1 July), and the running
    month: its mean against the normal of the same days and its
    precipitation against the normal of the whole month."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: ClimateCoordinator, key: str) -> None:
        super().__init__(hass, entry, coordinator, key)
        self._key = key
        unit, device_class, state_class = _CLIMATE_META[key]
        if unit is not None:
            self._attr_native_unit_of_measurement = unit
            self._attr_suggested_display_precision = 1
        if device_class is not None:
            self._attr_device_class = device_class
        if state_class is not None:
            self._attr_state_class = state_class

    @property
    def native_value(self) -> float | date | None:
        c = self.coordinator.data
        if c is None:
            return None
        return {
            "normal_temperature": c.normal_mean,
            "yesterday_temperature": c.yesterday_values.get(CLIMATE_MEAN),
            "temperature_anomaly": c.anomaly,
            "record_high": c.record_high,
            "record_low": c.record_low,
            "first_frost": c.first_frost,
            "first_snow": c.first_snow,
            "month_temperature": c.month_mean,
            "month_precipitation": c.month_precipitation,
        }[self._key]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        c = self.coordinator.data
        if c is None:
            return {}
        key = self._key
        if key == "normal_temperature":
            return {"normal_high": c.normal_high, "normal_low": c.normal_low, "period": f"{NORMAL_PERIOD[0]}-{NORMAL_PERIOD[1]}", "years": c.normal_years, "day": c.day.isoformat()}
        if key in ("yesterday_temperature", "temperature_anomaly"):
            v = c.yesterday_values
            sunshine = v.get(CLIMATE_SUN)
            return {
                "date": c.yesterday.isoformat() if c.yesterday else None,
                "high": v.get(CLIMATE_HIGH),
                "low": v.get(CLIMATE_LOW),
                "precipitation": v.get(CLIMATE_RAIN),
                "sunshine_hours": round(sunshine / 60, 1) if sunshine is not None else None,
                "anomaly": c.anomaly,
            }
        if key == "record_high":
            return {"year": c.record_high_year, "since": c.first_year, "day": c.day.isoformat()}
        if key == "record_low":
            return {"year": c.record_low_year, "since": c.first_year, "day": c.day.isoformat()}
        if key == "month_temperature":
            anomaly = round(c.month_mean - c.month_normal, 1) if c.month_mean is not None and c.month_normal is not None else None
            return {"days": c.month_days, "normal_of_these_days": c.month_normal, "anomaly": anomaly, "month": c.day.strftime("%Y-%m")}
        if key == "month_precipitation":
            normal = c.month_precipitation_normal
            share = round(c.month_precipitation / normal * 100) if c.month_precipitation is not None and normal else None
            return {"days": c.month_days, "normal_of_the_month": normal, "percent_of_normal": share, "month": c.day.strftime("%Y-%m")}
        return {"season_from": f"{c.day.year if c.day.month >= 7 else c.day.year - 1}-07-01"}


# What the local forecast shows: the corrected temperatures, the correction
# itself and how far the forecast was off a day ahead.
LOCAL_TEMPERATURE_KEYS = ("local_temperature", "local_night_minimum", "local_tomorrow_min", "local_tomorrow_max")
LOCAL_DIAGNOSTIC_KEYS = ("local_correction", "forecast_error", "local_forecast_error")
LOCAL_KEYS = LOCAL_TEMPERATURE_KEYS + LOCAL_DIAGNOSTIC_KEYS
# Hours of the local forecast listed in the attribute of the temperature.
LOCAL_FORECAST_HOURS = 48
# A day's lowest and highest value need most of its hours in the run.
_LOCAL_DAY_HOURS = 20


class LocalSensor(_Base[LocalCoordinator]):
    """A figure of the local forecast: the hourly temperature forecast
    corrected by what the user's outdoor sensor measured against it. The
    temperatures are unknown until enough hours have been compared; the
    errors until the first forecast made a day ahead has come true."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    # 48 hours of forecast that change with every run: of no use in the past
    _unrecorded_attributes = frozenset({"forecast"})

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: LocalCoordinator, key: str) -> None:
        super().__init__(hass, entry, coordinator, key)
        self._key = key
        if key in LOCAL_TEMPERATURE_KEYS:
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
            self._attr_suggested_display_precision = 1
        else:
            # a difference of temperatures: kelvin, and no device class, so
            # that it is never converted like a temperature
            self._attr_native_unit_of_measurement = UnitOfTemperature.KELVIN
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            self._attr_suggested_display_precision = 1 if key == "local_correction" else 2

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.forecast.last_update_success

    def _day_value(self, data: LocalData, series_of: str) -> tuple[float | None, float | None]:
        """(local, official) lowest or highest temperature of tomorrow."""
        reducer = min if self._key.endswith("_min") else max
        day = dt_util.now().date() + timedelta(days=1)
        official_snap = self.coordinator.forecast.data
        official_series = official_snap.hourly.get(TEMPERATURE) if official_snap else None
        covered = sum(1 for ts, value in data.series if value is not None and dt_util.as_local(ts).date() == day)
        if covered < _LOCAL_DAY_HOURS:
            return None, None
        return day_from_hourly(data.series, day, reducer), day_from_hourly(official_series, day, reducer)

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.data
        if data is None:
            return None
        key = self._key
        if key == "local_correction":
            return None if data.correction is None else round(data.correction, 2)
        if key == "forecast_error":
            return data.error
        if key == "local_forecast_error":
            return data.error_local
        if data.snapshot is None:
            return None
        if key == "local_temperature":
            return value_at(data.series, dt_util.utcnow())
        if key == "local_night_minimum":
            low = night_minimum(data.snapshot)
            return low[1] if low else None
        return self._day_value(data, key)[0]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if data is None:
            return {}
        key = self._key
        learned = data.learned
        official = self.coordinator.forecast.data
        attrs: dict[str, Any] = {"sensor": data.reference, "learning": not learned.ready}
        if key == "local_correction":
            attrs["hours_compared"] = learned.compared
            attrs["hours_needed"] = READY_AFTER
            attrs["learning_since"] = dt_util.as_local(learned.since).isoformat() if learned.since else None
            attrs["sensor_now"] = data.measured
            attrs["mean_difference"] = round(learned.overall.mean, 2) if learned.overall.n else None
            attrs["by_hour"] = {f"{hour:02d}": round(mean.mean, 1) for hour, mean in sorted(learned.hours.items())}
            return attrs
        if key in ("forecast_error", "local_forecast_error"):
            attrs["lead_hours"] = int(LEAD.total_seconds() // 3600)
            attrs["days"] = SCORE_DAYS
            attrs["hours_scored"] = data.scored if key == "forecast_error" else data.scored_local
            if key == "forecast_error":
                attrs["mean_difference"] = data.bias
            return attrs
        if data.snapshot is None or official is None:
            return attrs
        if key == "local_temperature":
            now = dt_util.utcnow()
            attrs["official"] = value_at(official.hourly.get(TEMPERATURE), now)
            attrs["correction"] = None if data.correction is None else round(data.correction, 2)
            start = hour_floor(now)
            official_by_time = dict(official.hourly.get(TEMPERATURE) or [])
            attrs["forecast"] = [
                {"datetime": dt_util.as_local(ts).isoformat(), "temperature": value, "official": official_by_time.get(ts)}
                for ts, value in data.series
                if start <= ts < start + timedelta(hours=LOCAL_FORECAST_HOURS)
            ]
        elif key == "local_night_minimum":
            low, low_official = night_minimum(data.snapshot), night_minimum(official)
            attrs["at"] = dt_util.as_local(low[0]).isoformat() if low else None
            attrs["official"] = low_official[1] if low_official else None
        else:
            attrs["official"] = self._day_value(data, key)[1]
        return attrs


class WatchedWindowsSensor(SensorEntity):
    """How many windows are watched for a change of their forecast, with
    the windows and what the run in use says about each as an attribute."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION
    _attr_should_poll = False
    _attr_translation_key = "watched_windows"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, watches: WatchManager) -> None:
        self._watches = watches
        self._attr_unique_id = f"{entry.entry_id}_watched_windows"
        self._attr_device_info = device_info(hass, entry)
        self.entity_id = f"sensor.{DOMAIN}_{entry_suffix(entry)}_watched_windows"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._watches.async_add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> int:
        return len(self._watches.watches)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        windows = sorted(self._watches.watches.values(), key=lambda watch: watch.start)
        return {"windows": [watch.as_dict() for watch in windows]}
