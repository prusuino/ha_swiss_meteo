"""Device info and entity-id helpers shared by the platforms."""
from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any, cast

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import (
    CONF_POINT_HEIGHT,
    CONF_POINT_NAME,
    CONF_POLLEN_STATION,
    CONF_POLLEN_STATION_NAME,
    CONF_PRECIP_STATION,
    CONF_PRECIP_STATION_NAME,
    CONF_STATION,
    CONF_STATION_NAME,
    DOMAIN,
    VERSION,
)
from .localization import t

if TYPE_CHECKING:
    from .meteoalarm import Place

WARNINGS_URL = "https://www.meteoswiss.admin.ch/weather/hazards.html"
CONFIGURATION_URL = "https://opendatadocs.meteoswiss.ch/e-forecast-data/e4-local-forecast-data"
OPEN_METEO_URL = "https://open-meteo.com/en/docs/air-quality-api"


def entry_suffix(entry: ConfigEntry) -> str:
    """The last four characters of the entry id: keeps the suggested entity
    ids of two entries (two places) apart. Only the id suggested on first
    creation is affected; existing entities keep theirs."""
    return entry.entry_id[-4:].lower()


def place_name(entry: ConfigEntry) -> str:
    return entry.data.get(CONF_POINT_NAME) or "Swiss Meteo"


def station_choice(entry: ConfigEntry, key: str, name_key: str) -> str:
    """The name of a chosen station (its abbreviation when the name is not
    known), "" for none. The Configure dialog writes to the options, and
    they count as a whole: a station switched off there is off, whatever
    the setup had chosen."""
    source = entry.options if key in entry.options else entry.data
    return str(source.get(name_key) or source.get(key) or "")


def _main_device_fields(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    """The fields of the main device, as plain keywords: the entities wrap
    them in a `DeviceInfo`, the device registry takes them as they are."""
    station = station_choice(entry, CONF_STATION, CONF_STATION_NAME)
    height = entry.data.get(CONF_POINT_HEIGHT)
    model = t("model", hass, station=station) if station else t("model_no_station", hass)
    precip = station_choice(entry, CONF_PRECIP_STATION, CONF_PRECIP_STATION_NAME)
    if precip:
        model = t("model_precip", hass, station=model, precip=precip)
    pollen = station_choice(entry, CONF_POLLEN_STATION, CONF_POLLEN_STATION_NAME)
    if pollen:
        model = t("model_pollen", hass, station=model, pollen=pollen)
    if isinstance(height, (int, float)):
        model = f"{model} · {height:.0f} m"
    return {
        "identifiers": {(DOMAIN, entry.entry_id)},
        "sw_version": VERSION,
        "name": t("device_name", hass, place=place_name(entry)),
        "manufacturer": t("manufacturer", hass),
        "model": model,
        "entry_type": DeviceEntryType.SERVICE,
        "configuration_url": CONFIGURATION_URL,
    }


def _info(fields: dict[str, Any]) -> DeviceInfo:
    """A `DeviceInfo` from plain keywords. Built without reading or writing
    its keys afterwards: it is a dataclass from Home Assistant 2026.12 on
    and a typed dict before, and keywords suit both."""
    build: Any = DeviceInfo
    return cast(DeviceInfo, build(**fields))


def device_info(hass: HomeAssistant, entry: ConfigEntry) -> DeviceInfo:
    return _info(_main_device_fields(hass, entry))


def open_meteo_identifier(entry: ConfigEntry) -> tuple[str, str]:
    return (DOMAIN, f"{entry.entry_id}_open_meteo")


def place_identifier(entry: ConfigEntry, key: str) -> tuple[str, str]:
    return (DOMAIN, f"{entry.entry_id}_{key}")


def place_device_info(hass: HomeAssistant, entry: ConfigEntry, place: Place) -> DeviceInfo:
    """A further place of the entry gets a device of its own, named after
    the place: its two warning entities are not those of the forecast point."""
    return DeviceInfo(
        identifiers={place_identifier(entry, place.key)},
        sw_version=VERSION,
        name=t("device_name_place", hass, place=place.name),
        manufacturer=t("manufacturer", hass),
        model=t("model_place", hass),
        entry_type=DeviceEntryType.SERVICE,
        configuration_url=WARNINGS_URL,
    )


def room_device_info(hass: HomeAssistant, entry: ConfigEntry, key: str, name: str) -> DeviceInfo:
    """A room of the user gets a device of its own, named after the room."""
    return DeviceInfo(
        identifiers={place_identifier(entry, key)},
        sw_version=VERSION,
        name=t("device_name_room", hass, room=name),
        manufacturer=t("manufacturer", hass),
        model=t("model_room", hass),
        entry_type=DeviceEntryType.SERVICE,
    )


def person_device_info(hass: HomeAssistant, entry: ConfigEntry, key: str, name: str) -> DeviceInfo:
    """A person the weather is told for gets a device of its own."""
    return DeviceInfo(
        identifiers={place_identifier(entry, key)},
        sw_version=VERSION,
        name=t("device_name_person", hass, person=name),
        manufacturer=t("manufacturer", hass),
        model=t("model_person", hass),
        entry_type=DeviceEntryType.SERVICE,
    )


def links_by_device_id() -> bool:
    """Current Home Assistant names the parent of a device by its registry
    id (`via_device_id`); older versions only know its identifier
    (`via_device`), which newer ones report as deprecated. `DeviceInfo` is
    a dataclass from Home Assistant 2026.12 on and a typed dict before."""
    if dataclasses.is_dataclass(DeviceInfo):
        return any(field.name == "via_device_id" for field in dataclasses.fields(DeviceInfo))
    keys: frozenset[str] = getattr(DeviceInfo, "__optional_keys__", frozenset()) | getattr(
        DeviceInfo, "__required_keys__", frozenset()
    )
    return "via_device_id" in keys


def open_meteo_device_info(hass: HomeAssistant, entry: ConfigEntry) -> DeviceInfo:
    """The optional Open-Meteo values get a device of their own, so that
    nobody takes modelled third-party values for MeteoSwiss data."""
    fields: dict[str, Any] = {
        "identifiers": {open_meteo_identifier(entry)},
        "sw_version": VERSION,
        "name": t("device_name_open_meteo", hass, place=place_name(entry)),
        "manufacturer": "Open-Meteo",
        "model": t("model_open_meteo", hass),
        "entry_type": DeviceEntryType.SERVICE,
        "configuration_url": OPEN_METEO_URL,
    }
    if links_by_device_id():
        # The id is only known once the main device is registered, and the
        # platforms are set up in no fixed order: registering it here
        # returns the existing device or creates it, as the entities do.
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=entry.entry_id, **_main_device_fields(hass, entry)
        )
        fields["via_device_id"] = device.id
    else:
        fields["via_device"] = (DOMAIN, entry.entry_id)  # the key of older Home Assistant
    return _info(fields)
