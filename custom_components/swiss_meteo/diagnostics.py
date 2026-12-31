"""Diagnostics download: the entry's configuration, what the last reads
cost, which parameters were read and when — enough to check a forecast
problem without saying where the entry is.

The measured and forecast values themselves are left out: MeteoSwiss
publishes the same figures for every station and forecast point, so a
few of them with their timestamp point to the station or the place as
surely as its name does. Only whether a value was read is kept. The same
goes for the distance to the nearest rain and the time until it arrives."""
from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import (
    CONF_POINT_HEIGHT,
    CONF_POINT_ID,
    CONF_POINT_LAT,
    CONF_POINT_LON,
    CONF_POINT_NAME,
    CONF_POLLEN_STATION,
    CONF_POLLEN_STATION_NAME,
    CONF_PRECIP_STATION,
    CONF_PRECIP_STATION_NAME,
    CONF_STATION,
    CONF_STATION_NAME,
    USER_AGENT,
)
from .airing import read_room, rooms
from .coordinator import EntryData, Series
from .follow import followers


REDACTED = "**REDACTED**"
# Everything that says where the entry is: the forecast point and the
# stations chosen for it (an abbreviation or a name gives the area away
# as surely as the coordinates do).
_PLACE_KEYS = frozenset({
    CONF_POINT_LAT, CONF_POINT_LON, CONF_POINT_NAME, CONF_POINT_ID, CONF_POINT_HEIGHT,
    CONF_STATION, CONF_STATION_NAME,
    CONF_PRECIP_STATION, CONF_PRECIP_STATION_NAME,
    CONF_POLLEN_STATION, CONF_POLLEN_STATION_NAME,
})


def _redact(values: dict[str, Any]) -> dict[str, Any]:
    """The mapping with every place replaced; an empty choice stays empty,
    so that "no station" can still be told from "a station"."""
    return {k: (REDACTED if k in _PLACE_KEYS and v not in ("", None) else v) for k, v in values.items()}


def _configured(station: str | None) -> str | None:
    return REDACTED if station else station


def _read(values: dict[str, Any] | None) -> dict[str, bool] | None:
    """Per parameter whether a value was read, not the value."""
    return None if values is None else {key: value is not None for key, value in values.items()}


def _hidden(value: Any) -> Any:
    return REDACTED if value is not None else None


def _series_summary(series: dict[str, Series]) -> dict[str, Any]:
    return {
        param: {
            "rows": len(values),
            "first": values[0][0].isoformat() if values else None,
            "last": values[-1][0].isoformat() if values else None,
        }
        for param, values in series.items()
    }


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    data: EntryData | None = getattr(entry, "runtime_data", None)
    snap = data.forecast.data if data and data.forecast.data else None
    station = data.station if data else None
    precip = data.precip if data else None
    pollen = data.pollen if data else None
    open_meteo = data.open_meteo if data else None
    om = open_meteo.data if open_meteo else None
    warnings = data.warnings if data else None
    radar = data.radar if data else None
    climate = data.climate if data else None
    fog = data.fog if data else None
    local = data.local if data else None
    watches = data.watches if data else None
    learned = local.data.learned if local and local.data else None
    follow = data.follow if data else None
    return {
        # how many, and whether they can be judged; which rooms, which sensors
        # and which persons stay out, and so does where anybody is
        "rooms": {
            "count": len(rooms(entry)),
            "readable": sum(1 for room in rooms(entry) if read_room(hass, room, station) is not None) if station else None,
        },
        "persons": {
            "count": len(followers(entry)),
            "located": sum(1 for follower in follow.followers if follow.position(follower.key) is not None) if follow else None,
            "radar": sum(1 for found in radar.spots.values() if found is not None) if radar else None,
            "warnings_matching": [len(warnings.data.places[follower.key].items) for follower in follow.followers if follower.key in warnings.data.places]
            if follow and warnings and warnings.data
            else None,
        },
        # the names of the windows are the user's own words and stay out
        "watched_windows": {
            "enabled": watches is not None,
            "count": len(watches.watches) if watches else None,
            "covered": sum(1 for watch in watches.watches.values() if watch.current is not None) if watches else None,
        },
        "local": {
            "enabled": local is not None,
            "sensor_readable": local.data.measured is not None if local and local.data else None,
            "hours_compared": learned.compared if learned else None,
            "ready": learned.ready if learned else None,
            "since": learned.since.isoformat() if learned and learned.since else None,
            "overall": round(learned.overall.mean, 2) if learned and learned.overall.n else None,
            "by_hour": {str(hour): round(mean.mean, 2) for hour, mean in sorted(learned.hours.items())} if learned else None,
            "correction_now": local.data.correction if local and local.data else None,
            "scored_hours": local.data.scored if local and local.data else None,
            "error": local.data.error if local and local.data else None,
            "error_local": local.data.error_local if local and local.data else None,
        },
        "fog": {
            "enabled": fog is not None,
            "last_update_success": fog.last_update_success if fog else None,
            "state": fog.data.state if fog and fog.data else None,
            "basis": fog.data.basis if fog and fog.data else None,
            "stations_compared": len(fog.data.stations) if fog and fog.data else None,
        },
        "radar": {
            "enabled": radar is not None,
            "last_update_success": radar.last_update_success if radar else None,
            "frame_time": radar.data.frame_ts.isoformat() if radar and radar.data else None,
            "rate": radar.data.rate if radar and radar.data else None,
            "nearest_km": _hidden(radar.data.nearest_km) if radar and radar.data else None,
            "eta_min": _hidden(radar.data.eta_min) if radar and radar.data else None,
            "speed_kmh": radar.data.speed_kmh if radar and radar.data else None,
        },
        "warnings": {
            "enabled": warnings is not None,
            "last_update_success": warnings.last_update_success if warnings else None,
            "fetched": warnings.data.fetched.isoformat() if warnings and warnings.data else None,
            "feed_alerts": warnings.data.total if warnings and warnings.data else None,
            "unlocated": warnings.data.unlocated if warnings and warnings.data else None,
            "matching": [{"event": w.event, "level": w.level, "type": w.type_key, "upcoming": w.upcoming} for w in warnings.data.items] if warnings and warnings.data else None,
            # further places: how many, and what was found there; their names and coordinates stay out
            "places": len(warnings.places) if warnings else None,
            "places_matching": [len(warnings.data.places[place.key].items) for place in warnings.places if place.key in warnings.data.places] if warnings and warnings.data else None,
        },
        "open_meteo": {
            "enabled": open_meteo is not None,
            "last_update_success": open_meteo.last_update_success if open_meteo else None,
            "fetched": om.fetched.isoformat() if om else None,
            "fresh": open_meteo.fresh if open_meteo else None,
            "hours": len(om.times) if om else None,
            "first": om.times[0].isoformat() if om and om.times else None,
            "current": _read({key: om.value(key, dt_util.utcnow()) for key in om.series}) if om else None,
        },
        "pollen": {
            "configured": _configured(pollen.station) if pollen else None,
            "last_update_success": pollen.last_update_success if pollen else None,
            "timestamp": pollen.data.timestamp.isoformat() if pollen and pollen.data else None,
            "current": _read(pollen.data.current) if pollen and pollen.data else None,
            "daily_mean": _read(pollen.data.daily_mean) if pollen and pollen.data else None,
        },
        # which figures exist, not the figures: they would name the station
        "climate": {
            "enabled": climate is not None,
            "last_update_success": climate.last_update_success if climate else None,
            "fetched": climate.data.fetched.isoformat() if climate and climate.data else None,
            "normal_years": climate.data.normal_years if climate and climate.data else None,
            "read": _read({k: v for k, v in vars(climate.data).items() if k not in ("fetched", "day", "soil", "yesterday_values", "normal_years", "first_year")}) if climate and climate.data else None,
        },
        "integration": USER_AGENT,
        "entry": {
            "title": REDACTED,
            "unique_id": REDACTED if entry.unique_id else None,
            "data": _redact(dict(entry.data)),
            "options": _redact(dict(entry.options)),
        },
        "forecast": {
            "loaded": data is not None,
            "last_update_success": data.forecast.last_update_success if data else None,
            "run": snap.run.isoformat() if snap and snap.run else None,
            "restored": data.forecast.restored if data else None,
            "daily_fetched": snap.daily_fetched.isoformat() if snap and snap.daily_fetched else None,
            "hourly_fetched": snap.hourly_fetched.isoformat() if snap and snap.hourly_fetched else None,
            "missing": snap.missing if snap else None,
            "requests_today": snap.requests_today if snap else None,
            "bytes_today": snap.bytes_today if snap else None,
            "daily": _series_summary(snap.daily) if snap else None,
            "hourly": _series_summary(snap.hourly) if snap else None,
        },
        "station": {
            "configured": _configured(station.station) if station else None,
            "last_update_success": station.last_update_success if station else None,
            "timestamp": station.data.timestamp.isoformat() if station and station.data else None,
            "fresh": station.fresh if station else None,
            "values": _read(station.data.values) if station and station.data else None,
        },
        "precip_station": {
            "configured": _configured(precip.station) if precip else None,
            "last_update_success": precip.last_update_success if precip else None,
            "timestamp": precip.data.timestamp.isoformat() if precip and precip.data else None,
            "fresh": precip.fresh if precip else None,
            "values": _read(precip.data.values) if precip and precip.data else None,
        },
    }
