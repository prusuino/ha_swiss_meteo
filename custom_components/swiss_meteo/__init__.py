"""Swiss Meteo: MeteoSwiss local forecast and station data from the
official open data, read sparingly."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

try:  # Home Assistant 2026.10 and newer validate with probatio
    import probatio as vol
except ImportError:  # pragma: no cover - older Home Assistant
    import voluptuous as vol  # type: ignore[no-redef]

from .issues import async_clear_entry_issues
from .const import (
    CONF_OPEN_METEO,
    CONF_POINT_LAT,
    CONF_POINT_LON,
    CONF_POLLEN_STATION,
    CONF_PRECIP_STATION,
    CONF_RADAR,
    CONF_STATION,
    CONF_WARNINGS,
    DATA_PENDING_REWRITE,
    DOMAIN,
    STATION_PARAMS,
)
from .cleanup import async_remove_stale
from .climatology import ClimateCoordinator, climate_store
from .coordinator import EntryData, ForecastCoordinator, PrecipCoordinator, StationCoordinator, forecast_store, hints_store
from .device import entry_suffix, open_meteo_identifier
from .fog import FogCoordinator
from .follow import FollowManager
from .const import CONF_OWN_TEMPERATURE
from .local import LocalCoordinator, local_store
from .measured import MeasuredToday, measured_store
from .watch import MAX_WATCHES, MAX_WINDOW, WatchManager, watch_store
from .frontend import async_serve_frontend
from .derived import best_window
from .history import GROUPS, HistoryError, async_import_history
from .open_meteo import OpenMeteoCoordinator
from .pollen import PollenCoordinator
from .meteoalarm import WarningsCoordinator
from .national import national, warning_areas
from .ogd import OgdError
from .radar import RadarCoordinator

type SwissMeteoConfigEntry = ConfigEntry[EntryData]

_LOGGER = logging.getLogger(__name__)

FIRST_READ_WAIT = 8.0  # seconds the start gives the other feeds to answer before it goes on without them

PLATFORMS = ["weather", "sensor", "binary_sensor", "image", "calendar", "event"]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_IMPORT_HISTORY = "import_history"
HOURLY_MAX_YEARS = 20  # hourly archive rows per import call (about 175 000 rows)
IMPORT_SCHEMA = vol.Schema(
    {
        vol.Required("entry"): cv.string,
        vol.Required("years", default=3): vol.All(vol.Coerce(int), vol.Range(min=1, max=60)),
        vol.Required("resolution", default="hourly"): vol.In(("hourly", "daily")),
        vol.Optional("values"): vol.All(cv.ensure_list, [vol.In(GROUPS)]),
    }
)

SERVICE_BEST_WINDOW = "best_window"
WINDOW_SCHEMA = vol.Schema(
    {
        vol.Required("entry"): cv.string,
        vol.Required("hours", default=3): vol.All(vol.Coerce(int), vol.Range(min=1, max=12)),
        vol.Required("within", default=24): vol.All(vol.Coerce(int), vol.Range(min=3, max=48)),
        vol.Required("criterion", default="dry"): vol.In(("dry", "sunny", "calm")),
    }
)

SERVICE_WATCH_WINDOW = "watch_window"
WATCH_SCHEMA = vol.Schema(
    {
        vol.Required("entry"): cv.string,
        vol.Required("name"): vol.All(cv.string, vol.Length(max=60)),
        vol.Required("start"): cv.datetime,
        vol.Required("end"): cv.datetime,
    }
)
SERVICE_UNWATCH_WINDOW = "unwatch_window"
UNWATCH_SCHEMA = vol.Schema({vol.Required("entry"): cv.string, vol.Required("name"): cv.string})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the domain-level actions."""

    async def _import_history(call: ServiceCall) -> ServiceResponse:
        entry = hass.config_entries.async_get_entry(call.data["entry"])
        data: EntryData | None = getattr(entry, "runtime_data", None) if entry else None
        if entry is None or data is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_loaded")
        if data.station is None and data.precip is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_station")
        if call.data["resolution"] == "hourly" and call.data["years"] > HOURLY_MAX_YEARS:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="hourly_years")
        groups = set(call.data.get("values") or GROUPS)
        try:
            return await _async_import(hass, entry, data, call.data["years"], call.data["resolution"], groups)
        except HistoryError as err:
            raise HomeAssistantError(str(err), translation_domain=DOMAIN, translation_key="history_import_failed", translation_placeholders={"error": str(err)}) from err

    hass.services.async_register(DOMAIN, SERVICE_IMPORT_HISTORY, _import_history, schema=IMPORT_SCHEMA, supports_response=SupportsResponse.OPTIONAL)

    async def _best_window(call: ServiceCall) -> ServiceResponse:
        entry = hass.config_entries.async_get_entry(call.data["entry"])
        data: EntryData | None = getattr(entry, "runtime_data", None) if entry else None
        if data is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_loaded")
        snap = data.forecast.data
        if snap is None or not snap.hourly:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_hourly")
        result = best_window(snap, call.data["hours"], call.data["within"], call.data["criterion"])
        return result or {"found": False, "criterion": call.data["criterion"]}

    hass.services.async_register(DOMAIN, SERVICE_BEST_WINDOW, _best_window, schema=WINDOW_SCHEMA, supports_response=SupportsResponse.ONLY)

    def _watches(call: ServiceCall) -> WatchManager:
        entry = hass.config_entries.async_get_entry(call.data["entry"])
        data: EntryData | None = getattr(entry, "runtime_data", None) if entry else None
        if data is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_loaded")
        if data.watches is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_hourly")
        return data.watches

    async def _watch_window(call: ServiceCall) -> ServiceResponse:
        watches = _watches(call)
        name = call.data["name"].strip()
        start, end = dt_util.as_utc(call.data["start"]), dt_util.as_utc(call.data["end"])
        if not name:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="window_name")
        if end <= start:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="window_order")
        if end <= dt_util.utcnow():
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="window_past")
        if end - start > MAX_WINDOW:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="window_long")
        if name not in watches.watches and len(watches.watches) >= MAX_WATCHES:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="window_count")
        return watches.async_watch(name, start, end).as_dict()

    hass.services.async_register(DOMAIN, SERVICE_WATCH_WINDOW, _watch_window, schema=WATCH_SCHEMA, supports_response=SupportsResponse.OPTIONAL)

    async def _unwatch_window(call: ServiceCall) -> None:
        name = call.data["name"].strip()
        if not _watches(call).async_unwatch(name):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="window_unknown", translation_placeholders={"name": name})

    hass.services.async_register(DOMAIN, SERVICE_UNWATCH_WINDOW, _unwatch_window, schema=UNWATCH_SCHEMA)
    websocket_api.async_register_command(hass, ws_radar_frames)
    websocket_api.async_register_command(hass, ws_map)
    websocket_api.async_register_command(hass, ws_climate)
    websocket_api.async_register_command(hass, ws_sun)
    return True


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/radar_frames",
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("forecast_minutes"): vol.All(vol.Coerce(int), vol.Range(min=0, max=1440)),
        vol.Optional("types"): cv.boolean,
        vol.Optional("lightning"): cv.boolean,
    }
)
@websocket_api.async_response
async def ws_radar_frames(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """The radar loop (past frames and extrapolated ones) of the entry an
    entity belongs to, for the radar card."""
    registry = er.async_get(hass)
    ent = registry.async_get(msg["entity_id"])
    entry = hass.config_entries.async_get_entry(ent.config_entry_id) if ent and ent.config_entry_id else None
    data: EntryData | None = getattr(entry, "runtime_data", None) if entry else None
    if data is None or data.radar is None:
        connection.send_error(msg["id"], "not_found", "No radar for this entity (radar off or entity not from Swiss Meteo)")
        return
    connection.send_result(
        msg["id"],
        await data.radar.async_frames_for_card(msg.get("forecast_minutes"), bool(msg.get("types")), bool(msg.get("lightning"))),
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/climate", vol.Required("entity_id"): cv.entity_id})
@callback
def ws_climate(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """The station's yearly means of the entry an entity belongs to, for the
    climate stripes card. Nothing is read: they come from the stored table."""
    ent = er.async_get(hass).async_get(msg["entity_id"])
    entry = hass.config_entries.async_get_entry(ent.config_entry_id) if ent and ent.config_entry_id else None
    data: EntryData | None = getattr(entry, "runtime_data", None) if entry else None
    stripes = data.climate.stripes() if data is not None and data.climate is not None else None
    if stripes is None:
        connection.send_error(msg["id"], "not_found", "No climate figures for this entity (no station, or the archive is not read yet)")
        return
    connection.send_result(msg["id"], stripes)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/map", vol.Required("layer"): vol.In(("weather", "warnings", "radar"))})
@websocket_api.async_response
async def ws_map(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """A layer of the map of Switzerland. What it reads counts towards the
    traffic of the first loaded entry."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_error(msg["id"], "not_found", "No Swiss Meteo entry is loaded")
        return
    if msg["layer"] == "warnings":
        feeds = [e.runtime_data.warnings for e in entries if e.runtime_data.warnings is not None]
        feed = next((c for c in feeds if c.feed is not None and c.fresh), None)
        areas = await hass.async_add_executor_job(warning_areas, feed.feed, dt_util.utcnow()) if feed else []
        connection.send_result(msg["id"], {"enabled": bool(feeds), "available": feed is not None, "warnings": areas})
        return
    forecast = entries[0].runtime_data.forecast

    def account(requests: int, nbytes: int) -> None:
        if forecast.data is not None:
            forecast._account(forecast.data, requests, nbytes)

    data = national(hass)
    result = await (data.async_forecast(account) if msg["layer"] == "weather" else data.async_radar(account))
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/sun",
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("day"): vol.All(vol.Coerce(int), vol.Range(min=0, max=7)),
    }
)
@websocket_api.async_response
async def ws_sun(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """The nearest sunny places seen from the forecast point of an entry:
    measured now, or expected `day` days from today."""
    ent = er.async_get(hass).async_get(msg["entity_id"])
    entry = hass.config_entries.async_get_entry(ent.config_entry_id) if ent and ent.config_entry_id else None
    data: EntryData | None = getattr(entry, "runtime_data", None) if entry and entry.domain == DOMAIN else None
    if entry is None or data is None:
        connection.send_error(msg["id"], "not_found", "Not an entity of Swiss Meteo")
        return
    forecast = data.forecast

    def account(requests: int, nbytes: int) -> None:
        if forecast.data is not None:
            forecast._account(forecast.data, requests, nbytes)

    lat, lon = float(entry.data[CONF_POINT_LAT]), float(entry.data[CONF_POINT_LON])
    country = national(hass)
    try:
        if "day" in msg:
            result = await country.async_sun_day(lat, lon, msg["day"], account)
        else:
            result = await country.async_sun_now(lat, lon, account)
    except OgdError as err:
        connection.send_error(msg["id"], "unavailable", str(err))
        return
    connection.send_result(msg["id"], result)


async def _async_import(
    hass: HomeAssistant, entry: ConfigEntry, data: EntryData, years: int, resolution: str, groups: set[str], weather_station_only: bool = False
) -> dict[str, Any]:
    """Read the archive of the entry's stations into the statistics."""
    units = {key: (unit or None) for _col, (key, unit) in STATION_PARAMS.items()}
    forecast = data.forecast

    def account(requests: int, nbytes: int) -> None:
        if forecast.data is not None:
            forecast._account(forecast.data, requests, nbytes)
            forecast.async_update_listeners()

    return await async_import_history(
        hass,
        station=data.station.station if data.station else "",
        precip_station=data.precip.station if data.precip and not weather_station_only else "",
        entry_id=entry.entry_id,
        statistic_prefix=entry_suffix(entry),
        units=units,
        years=years,
        resolution=resolution,
        groups=groups,
        account=account,
    )


async def _async_rewrite_statistics(hass: HomeAssistant, entry: SwissMeteoConfigEntry, years: int) -> None:
    """Another weather station was chosen and its history asked for: the
    hourly statistics of the last `years` years are written anew from its
    archive, over those the sensors had from the station before. The rain
    gauge of the precipitation network, when there is one, did not change."""
    data = entry.runtime_data
    groups = set(GROUPS)
    if data.precip is not None:
        groups.discard("precipitation")
    try:
        summary = await _async_import(hass, entry, data, years, "hourly", groups, weather_station_only=True)
    except HistoryError as err:
        _LOGGER.warning("Entry %s: the statistics were not rewritten from the new station, run the import_history action again: %s", entry_suffix(entry), err)
        return
    _LOGGER.info("Entry %s: %d statistics rewritten from station %s, years: %d", entry_suffix(entry), len(summary["statistics"]), summary["station"], years)


async def async_setup_entry(hass: HomeAssistant, entry: SwissMeteoConfigEntry) -> bool:
    forecast = ForecastCoordinator(hass, entry)
    await forecast.async_config_entry_first_refresh()

    def _account(requests: int, nbytes: int) -> None:
        """What a feed of this entry transferred, for the traffic sensor."""
        if forecast.data is not None:
            forecast._account(forecast.data, requests, nbytes)

    first_reads: list[asyncio.Task[None]] = []

    def _read_later(coordinator: DataUpdateCoordinator[Any], not_read: str, then: DataUpdateCoordinator[Any] | None = None) -> None:
        """Start the first read of a feed that is not the forecast. The feeds
        are read side by side and the start waits a few seconds for them (see
        below), so a feed that answers slowly or not at all holds little up. No
        platform needs a feed's first answer to create its entities; they
        are unavailable until it arrives. `then` is read after it (it is
        judged from this feed's values). The task belongs to the entry and
        ends with it."""

        async def _read() -> None:
            await coordinator.async_refresh()
            if not coordinator.last_update_success:
                _LOGGER.warning("Entry %s: %s", entry_suffix(entry), not_read)
            if then is not None:
                await then.async_refresh()

        first_reads.append(entry.async_create_background_task(hass, _read(), f"{coordinator.name} first read"))

    station: StationCoordinator | None = None
    fog: FogCoordinator | None = None
    if entry.options.get(CONF_STATION, entry.data.get(CONF_STATION)):
        station = StationCoordinator(hass, entry, _account)
        # judged from the station's values; other stations are read only when it is grey
        fog = FogCoordinator(hass, entry, station, _account)
        _read_later(station, f"station {station.station} not readable yet, its sensors start unavailable", then=fog)

    climate: ClimateCoordinator | None = None
    if station is not None:
        # The station's normals and records. The archive behind them is large
        # and read once; it must not hold up the setup, so it is read after it.
        climate = ClimateCoordinator(hass, entry, _account)
        entry.async_create_background_task(hass, climate.async_refresh(), f"{DOMAIN} climate first read")
        # the normal and the records are those of the calendar day
        day_climate = climate

        async def _new_day(_now: datetime) -> None:
            await day_climate.async_request_refresh()

        entry.async_on_unload(async_track_time_change(hass, _new_day, hour=0, minute=1, second=0))

    precip: PrecipCoordinator | None = None
    if entry.options.get(CONF_PRECIP_STATION, entry.data.get(CONF_PRECIP_STATION)):
        precip = PrecipCoordinator(hass, entry, _account)
        _read_later(precip, f"precipitation station {precip.station} not readable yet, its sensor starts unavailable")

    pollen: PollenCoordinator | None = None
    if entry.options.get(CONF_POLLEN_STATION, entry.data.get(CONF_POLLEN_STATION)):
        pollen = PollenCoordinator(hass, entry, _account)
        _read_later(pollen, f"pollen station {pollen.station} not readable yet, its sensors start unavailable")

    warnings: WarningsCoordinator | None = None
    if entry.options.get(CONF_WARNINGS, entry.data.get(CONF_WARNINGS, True)):
        warnings = WarningsCoordinator(hass, entry, _account)

    radar: RadarCoordinator | None = None
    if entry.options.get(CONF_RADAR, entry.data.get(CONF_RADAR, True)):
        try:
            radar = RadarCoordinator(hass, entry, _account)
        except ValueError:
            _LOGGER.warning("Entry %s: point outside the radar composite, radar disabled", entry_suffix(entry))

    follow: FollowManager | None = None
    if radar is not None or warnings is not None:
        # The persons of the entry: where they are is told to the radar and
        # the warnings before their first read begins, which may be through
        # before this function goes on. Nothing is read for them.
        follow = FollowManager(hass, entry, radar, warnings)
        if follow.followers:
            entry.async_on_unload(follow.async_start())
        else:
            follow = None
    if warnings is not None:
        _read_later(warnings, "warnings feed not readable yet, the warning entities start unavailable")
    if radar is not None:
        _read_later(radar, "radar not readable yet, its entities start unavailable")

    open_meteo: OpenMeteoCoordinator | None = None
    if entry.options.get(CONF_OPEN_METEO, entry.data.get(CONF_OPEN_METEO, False)):
        open_meteo = OpenMeteoCoordinator(hass, entry, _account)
        _read_later(open_meteo, "Open-Meteo not readable yet, its sensors start unavailable")
    else:
        # Switched off (again): the separate device goes, and its entities with it.
        devices = dr.async_get(hass)
        identifier = open_meteo_identifier(entry)
        for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
            if identifier in device.identifiers:
                devices.async_remove_device(device.id)

    local: LocalCoordinator | None = None
    own_temperature = str(entry.options.get(CONF_OWN_TEMPERATURE, "") or "")
    if own_temperature and forecast.hourly_enabled:
        # the forecast corrected by the user's own outdoor sensor; reads nothing,
        # so there is nothing to wait for
        local = LocalCoordinator(hass, entry, forecast, own_temperature)
        await local.async_refresh()
        entry.async_on_unload(forecast.async_add_listener(local.async_forecast_updated))

    watches: WatchManager | None = None
    if forecast.hourly_enabled:
        # windows the user wants to hear about when their forecast changes
        watches = WatchManager(hass, entry, forecast)
        await watches.async_load()

    measured: MeasuredToday | None = None
    if station is not None or precip is not None:
        # the day's highs, lows and sums, kept from the 10-minute values that
        # are read anyway; reads nothing itself
        measured = MeasuredToday(hass, entry, station, precip)
        await measured.async_load()

    entry.runtime_data = EntryData(
        forecast=forecast,
        station=station,
        precip=precip,
        pollen=pollen,
        warnings=warnings,
        radar=radar,
        open_meteo=open_meteo,
        climate=climate,
        fog=fog,
        local=local,
        watches=watches,
        measured=measured,
        follow=follow,
    )
    await async_serve_frontend(hass)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    if first_reads and FIRST_READ_WAIT > 0:
        # A feed that answers in its usual time is known before the entities and
        # the automations start: what is already in force (a warning, rain) is
        # then no news to the triggers. A feed that takes longer goes on in the
        # background and its entities start unavailable.
        await asyncio.wait(first_reads, timeout=FIRST_READ_WAIT)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # what an option switched off no longer provides leaves the registries;
    # nothing goes unless every platform ran to its end (see cleanup.py)
    async_remove_stale(hass, entry, PLATFORMS)
    if watches is not None:
        # only now: a change found at once must reach the event entity
        entry.async_on_unload(forecast.async_add_listener(watches.async_evaluate))
        watches.async_evaluate()
    # asked for in the dialog that chose another weather station
    years = hass.data.get(DATA_PENDING_REWRITE, {}).pop(entry.entry_id, None)
    if years and station is not None:
        entry.async_create_background_task(hass, _async_rewrite_statistics(hass, entry, years), f"{DOMAIN} statistics of the new station")
    return True


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: SwissMeteoConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        async_clear_entry_issues(hass, entry.entry_id)
        # the run goes along into the next setup (a reload after new options)
        await entry.runtime_data.forecast.async_save_forecast()
        if entry.runtime_data.local is not None:
            await entry.runtime_data.local.async_save()
        if entry.runtime_data.watches is not None:
            await entry.runtime_data.watches.async_save()
        if entry.runtime_data.measured is not None:
            await entry.runtime_data.measured.async_save()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: SwissMeteoConfigEntry) -> None:
    """The entry is gone: so is what was remembered about its forecast files."""
    await hints_store(hass, entry.entry_id).async_remove()
    await forecast_store(hass, entry.entry_id).async_remove()
    await climate_store(hass, entry.entry_id).async_remove()
    await local_store(hass, entry.entry_id).async_remove()
    await watch_store(hass, entry.entry_id).async_remove()
    await measured_store(hass, entry.entry_id).async_remove()

