"""What the map of Switzerland shows: the daily forecast of a fixed list of
places, the official warnings of the whole country and the newest radar
frames.

Nothing here runs on a schedule. Each layer is read when a card asks for it
and kept for as long as it stays current, once per Home Assistant however
many cards and entries there are:

* Forecast: the three daily files are small enough to be read whole (about
  0.2 MB each compressed, all 5800 points of the country), at most every
  three hours.
* Warnings: the MeteoAlarm feed the entries read anyway; no further request.
* Any place: a voice assistant may ask for a place that is not set up. Its
  days are looked up in the four daily files (0.8 MB compressed together),
  read then and kept compressed for three hours.
* Where the sun shines: now from the file with the newest ten minutes of all
  stations (16 KB), for a day to come from the same four daily files.
* Radar: the composite files of the last hour (30 to 160 KB each), and the
  day's catalogue entry (160 KB) when they are not there under their usual name.
"""
from __future__ import annotations

import asyncio
import base64
import csv
import io
import logging
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import DOMAIN, STATIONS_NOW_URL, USER_AGENT
from .meteoalarm import FeedEntry
from .ogd import (
    OgdError,
    OgdUnavailable,
    Point,
    Station,
    async_fetch_points,
    async_fetch_stations,
    async_find_latest_run,
    distance_km,
    forecast_file_url,
)
from .place_names import search_points
from .radar import (
    _CATALOGUE_EVERY,
    COLS,
    DEFAULT_CODE,
    LEVELS,
    PALETTE,
    RadarError,
    _level,
    _png,
    catalogue_url,
    decode_field,
    frame_url,
    frames_in_catalogue,
    lv95,
    slot,
)
from .traffic import metered

_LOGGER = logging.getLogger(__name__)

_TIMEOUT = aiohttp.ClientTimeout(total=60, sock_connect=15)
_FORECAST_MAX_AGE = timedelta(hours=3)
_FORECAST_KEEP = timedelta(hours=12)  # an older forecast is not shown any more
_RETRY_AFTER = timedelta(minutes=10)  # after a failed read
_PARAMS = {"jp2000d0": "symbol", "tre200px": "high", "tre200pn": "low"}
_ANY_PARAMS = {**_PARAMS, "rka150p0": "rain"}
_POINTS_KEEP = timedelta(days=7)  # the list of the forecast points hardly changes

Account = Callable[[int, int], None]


@dataclass(frozen=True)
class Place:
    """A postal-code point of the local forecast shown on the map. Tier 1
    places are always shown, the others once the map is zoomed in."""

    point_id: int
    name: str
    lat: float
    lon: float
    tier: int


PLACES = (
    # point ids and coordinates from the forecast point list of 2026-11-24
    Place(800100, "Zürich", 47.372289, 8.542189, 1),
    Place(301100, "Bern", 46.947708, 7.445861, 1),
    Place(400100, "Basel", 47.55675, 7.588633, 1),
    Place(120400, "Genève", 46.202164, 6.146033, 1),
    Place(100300, "Lausanne", 46.520433, 6.631964, 1),
    Place(600300, "Luzern", 47.047869, 8.300947, 1),
    Place(900000, "St. Gallen", 47.423922, 9.374475, 1),
    Place(700000, "Chur", 46.855881, 9.526189, 1),
    Place(690000, "Lugano", 46.008308, 8.953075, 1),
    Place(195000, "Sion", 46.230603, 7.358856, 1),
    Place(750000, "St. Moritz", 46.491592, 9.835431, 1),
    Place(200000, "Neuchâtel", 46.994889, 6.928972, 2),
    Place(820000, "Schaffhausen", 47.704831, 8.635986, 2),
    Place(390000, "Brig", 46.317075, 7.990064, 2),
    Place(380000, "Interlaken", 46.684258, 7.859283, 2),
    Place(170000, "Fribourg", 46.804358, 7.155722, 2),
    Place(755000, "Scuol", 46.796786, 10.299706, 2),
    Place(646000, "Altdorf", 46.878097, 8.639806, 2),
    Place(875000, "Glarus", 47.042469, 9.064219, 2),
)

# The part of the radar composite the map shows, in pixels of the composite
# (1 km): LV95 2 475 000 to 2 845 000 east, 1 305 000 to 1 065 000 north.
_R_EAST, _R_NORTH = 2475, 1305
_R_W, _R_H = 370, 240
_R_COL, _R_ROW = _R_EAST - 2255, 1480 - _R_NORTH
_RADAR_FRAMES = 13  # an hour

# Where the sun shines
SUN_SYMBOLS = frozenset({1, 2, 26})  # sunny, mostly sunny, high clouds
SUN_MINUTES = 7.0  # sunshine in ten minutes from which it shines there now
SUN_PLACES = 8  # places named
SUN_APART_KM = 10.0  # and how far they lie from each other at least
SUN_DAYLIGHT = 20.0  # W/m²: with less than this at every station it is night
_SUN_GRID_KM = 8.0  # one dot of the map stands for a square of this size
_STATIONS_NOW_EVERY = timedelta(minutes=5)
_STATIONS_NOW_KEEP = timedelta(minutes=45)


def km(lat: float, lon: float) -> tuple[float, float]:
    """LV95 kilometres, the coordinates of the map."""
    east, north = lv95(lat, lon)
    return round(east / 1000, 2), round(north / 1000, 2)


def parse_daily(bodies: dict[str, bytes]) -> list[dict[str, Any]]:
    """The places' days out of the three whole daily files."""
    wanted = {str(p.point_id): p for p in PLACES}
    found: dict[str, dict[str, dict[str, float]]] = {}
    for param, body in bodies.items():
        key = _PARAMS[param]
        for row in csv.reader(io.StringIO(body.decode("latin-1")), delimiter=";"):
            if len(row) < 4 or row[0] not in wanted or row[1] != "2":
                continue
            try:
                value = float(row[3])
            except ValueError:
                continue
            found.setdefault(row[0], {}).setdefault(row[2][:8], {})[key] = value
    out: list[dict[str, Any]] = []
    for pid, place in wanted.items():
        days = [{"date": f"{d[:4]}-{d[4:6]}-{d[6:]}", **values} for d, values in sorted(found.get(pid, {}).items())]
        if days:
            e, n = km(place.lat, place.lon)
            out.append({"name": place.name, "e": e, "n": n, "tier": place.tier, "days": days})
    return out


def point_days(packed: dict[str, bytes], point: Point) -> list[dict[str, Any]]:
    """One point's days out of the compressed daily files."""
    prefix = f"{point.point_id};{point.point_type};".encode()
    days: dict[str, dict[str, float]] = {}
    for param, body in packed.items():
        for line in zlib.decompress(body).splitlines():
            if not line.startswith(prefix):
                continue
            fields = line.decode("latin-1").split(";")
            try:
                days.setdefault(fields[2][:8], {})[_ANY_PARAMS[param]] = float(fields[3])
            except (IndexError, ValueError):
                continue
    return [{"date": f"{d[:4]}-{d[4:6]}-{d[6:]}", **values} for d, values in sorted(days.items())]


@dataclass(frozen=True)
class Spot:
    """A place of the sun search."""

    name: str
    height: float | None
    lat: float
    lon: float
    sunny: bool
    temperature: float | None
    symbol: int | None = None
    minutes: float | None = None

    def as_dict(self, lat: float, lon: float) -> dict[str, Any]:
        e, n = km(self.lat, self.lon)
        return {
            "name": self.name,
            "height": None if self.height is None else round(self.height),
            "e": e,
            "n": n,
            "km": round(distance_km(lat, lon, self.lat, self.lon)),
            "sunny": self.sunny,
            "temperature": self.temperature,
            "symbol": self.symbol,
            "minutes": self.minutes,
        }


def day_spots(packed: dict[str, bytes], points: list[Point], day: date) -> list[Spot]:
    """Every forecast point with its symbol and high of a day."""
    wanted = {"jp2000d0": "symbol", "tre200px": "high"}
    stamp = day.strftime("%Y%m%d").encode()
    found: dict[tuple[bytes, bytes], dict[str, float]] = {}
    for param, key in wanted.items():
        for line in zlib.decompress(packed[param]).splitlines():
            fields = line.split(b";")
            if len(fields) < 4 or not fields[2].startswith(stamp):
                continue
            try:
                found.setdefault((fields[0], fields[1]), {})[key] = float(fields[3])
            except ValueError:
                continue
    spots: list[Spot] = []
    for point in points:
        values = found.get((str(point.point_id).encode(), str(point.point_type).encode()))
        if values is None or "symbol" not in values:
            continue
        code = int(values["symbol"])
        spots.append(Spot(point.name, point.height, point.lat, point.lon, code in SUN_SYMBOLS, values.get("high"), symbol=code))
    return spots


def station_spots(body: bytes, stations: list[Station], now: datetime) -> tuple[list[Spot], datetime | None, bool]:
    """The stations that measure sunshine, the time of the newest row and
    whether it is day anywhere."""
    by_abbr = {station.abbr.upper(): station for station in stations}
    spots: list[Spot] = []
    newest: datetime | None = None
    day = False

    def number(row: dict[str, str], column: str) -> float | None:
        try:
            return float(row.get(column) or "")
        except ValueError:
            return None

    for row in csv.DictReader(io.StringIO(body.decode("latin-1")), delimiter=";"):
        station = by_abbr.get((row.get("Station/Location") or "").upper())
        minutes = number(row, "sre000z0")
        try:
            when = datetime.strptime(row.get("Date") or "", "%Y%m%d%H%M").replace(tzinfo=UTC)
        except ValueError:
            continue
        if station is None or minutes is None or now - when > _STATIONS_NOW_KEEP:
            continue
        newest = when if newest is None else max(newest, when)
        day = day or (number(row, "gre000z0") or 0.0) >= SUN_DAYLIGHT or minutes > 0
        spots.append(
            Spot(station.name, station.height, station.lat, station.lon, minutes >= SUN_MINUTES, number(row, "tre200s0"), minutes=minutes)
        )
    return spots, newest, day


def nearest_sun(spots: list[Spot], lat: float, lon: float) -> dict[str, Any]:
    """The nearest sunny places, the spot closest to the place itself and
    the dots of the map."""
    by_distance = sorted(spots, key=lambda spot: distance_km(lat, lon, spot.lat, spot.lon))
    chosen: list[Spot] = []
    for spot in by_distance:
        if spot.sunny and all(distance_km(spot.lat, spot.lon, other.lat, other.lon) >= SUN_APART_KM for other in chosen):
            chosen.append(spot)
            if len(chosen) == SUN_PLACES:
                break
    squares: dict[tuple[int, int], list[int]] = {}
    for spot in spots:
        e, n = km(spot.lat, spot.lon)
        count = squares.setdefault((int(e // _SUN_GRID_KM), int(n // _SUN_GRID_KM)), [0, 0])
        count[0] += 1
        count[1] += spot.sunny
    dots = [
        [round((col + 0.5) * _SUN_GRID_KM, 1), round((row + 0.5) * _SUN_GRID_KM, 1), 1 if sunny * 2 >= total else 0]
        for (col, row), (total, sunny) in sorted(squares.items())
    ]
    return {
        "here": by_distance[0].as_dict(lat, lon) if by_distance else None,
        "places": [spot.as_dict(lat, lon) for spot in chosen],
        "dots": dots,
    }


def _thin(ring: list[tuple[float, float]]) -> list[list[float]]:
    """The ring in LV95 kilometres on a 200 m grid, repeated points dropped."""
    out: list[list[float]] = []
    for lat, lon in ring:
        east, north = lv95(lat, lon)
        point = [round(east / 200) / 5, round(north / 200) / 5]
        if not out or out[-1] != point:
            out.append(point)
    return out


def warning_areas(entries: list[FeedEntry], now: datetime) -> list[dict[str, Any]]:
    """The warnings in force or announced, weakest first (drawn in this order)."""
    order = {"yellow": 0, "orange": 1, "red": 2}
    out: list[dict[str, Any]] = []
    for entry in entries:
        if not entry.actual or entry.level not in order or not entry.rings:
            continue
        if entry.expires is not None and entry.expires <= now:
            continue
        out.append(
            {
                "level": entry.level,
                "kind": entry.kind,
                "area": entry.area,
                "onset": entry.onset.isoformat() if entry.onset else None,
                "expires": entry.expires.isoformat() if entry.expires else None,
                "rings": [ring for ring in (_thin(r) for r in entry.rings) if len(ring) >= 4],
            }
        )
    return sorted(out, key=lambda item: order[item["level"]])


def render_national(raw: bytes) -> str:
    """The Swiss part of a composite file as a base64 PNG."""
    field = decode_field(raw)
    pixels = bytearray(_R_W * _R_H)
    for r in range(_R_H):
        base = (_R_ROW + r) * COLS + _R_COL
        for c, value in enumerate(field[base : base + _R_W]):
            if value >= LEVELS[0]:  # False for NaN
                pixels[r * _R_W + c] = _level(value)
    return base64.b64encode(_png(_R_W, _R_H, bytes(pixels))).decode()


class NationalData:
    """The map's layers, kept between requests."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._lock = asyncio.Lock()
        self._radar_lock = asyncio.Lock()
        self._forecast: list[dict[str, Any]] = []
        self._run: datetime | None = None
        self._read_at: datetime | None = None
        self._failed_at: datetime | None = None
        self._frames: dict[datetime, str] = {}
        self._radar_tried: datetime | None = None
        self._code = DEFAULT_CODE  # composite code of the newest frame names
        self._named: dict[datetime, str] = {}  # slot -> URL, as the catalogue lists it
        self._catalogue_at: datetime | None = None
        self._any_lock = asyncio.Lock()
        self._points: list[Point] = []
        self._points_at: datetime | None = None
        self._packed: dict[str, bytes] = {}
        self._packed_at: datetime | None = None
        self._packed_failed: datetime | None = None
        self._spots: dict[date, list[Spot]] = {}  # of the packed files
        self._now_lock = asyncio.Lock()
        self._stations: list[Station] = []
        self._stations_at: datetime | None = None
        self._stations_now: bytes = b""
        self._stations_now_at: datetime | None = None
        self._stations_now_tried: datetime | None = None

    async def _get(self, session: aiohttp.ClientSession, url: str, account: Account | None) -> bytes:
        try:
            async with session.get(url, headers={"User-Agent": USER_AGENT}, timeout=_TIMEOUT) as resp:
                if resp.status != 200:
                    raise OgdUnavailable(f"HTTP {resp.status} for {url.rsplit('/', 1)[-1]}")
                body = await resp.read()
                stated = resp.headers.get("Content-Length", "")
                coded = resp.headers.get("Content-Encoding")
        except (TimeoutError, aiohttp.ClientError) as err:
            raise OgdUnavailable(f"{type(err).__name__} for {url.rsplit('/', 1)[-1]}") from err
        if account is not None:
            # Compressed answers come in chunks without a length: what they
            # weighed is measured by compressing the body again (0.5 % off).
            if stated.isdigit():
                size = int(stated)
            elif coded:
                size = len(await self._hass.async_add_executor_job(zlib.compress, body))
            else:
                size = len(body)
            account(1, size)
        return body

    async def async_forecast(self, account: Account | None = None) -> dict[str, Any]:
        async with self._lock:
            now = dt_util.utcnow()
            today = dt_util.now().date()
            stale = (
                self._read_at is None
                or now - self._read_at >= _FORECAST_MAX_AGE
                or dt_util.as_local(self._read_at).date() != today
            )
            backoff = self._failed_at is not None and now - self._failed_at < _RETRY_AFTER
            if stale and not backoff:
                try:
                    session = async_get_clientsession(self._hass)
                    run = await async_find_latest_run(session, now)
                    if run is None:
                        raise OgdUnavailable("no forecast run for the last hours")
                    bodies = {p: await self._get(session, forecast_file_url(run, p), account) for p in _PARAMS}
                    places = await self._hass.async_add_executor_job(parse_daily, bodies)
                    if not places:
                        raise OgdError("the daily files hold none of the map's places")
                    self._forecast, self._run, self._read_at, self._failed_at = places, run, now, None
                except OgdError as err:
                    self._failed_at = now
                    _LOGGER.debug("Map forecast not read: %s", err)
            if self._read_at is None or now - self._read_at > _FORECAST_KEEP:
                return {"run": None, "places": []}
            iso = today.isoformat()
            places = [{**p, "days": [d for d in p["days"] if d["date"] >= iso]} for p in self._forecast]
            return {"run": self._run.isoformat() if self._run else None, "places": places}

    async def async_any_place(self, query: str, account: Account | None = None) -> tuple[list[Point], list[dict[str, Any]]]:
        """The places a name (or postal code) stands for, best match first,
        and the days of the first one. Raises OgdError when the files cannot
        be read and nothing recent is at hand."""
        async with self._any_lock:
            now = dt_util.utcnow()
            session = async_get_clientsession(self._hass)
            await self._read_points(session, now, account)
            matches = await self._hass.async_add_executor_job(search_points, self._points, query)
            if not matches:
                return [], []
            await self._read_packed(session, now, account)
            days = await self._hass.async_add_executor_job(point_days, self._packed, matches[0])
        today = dt_util.now().date().isoformat()
        return matches, [day for day in days if day["date"] >= today]

    async def _read_points(self, session: aiohttp.ClientSession, now: datetime, account: Account | None) -> None:
        if self._points_at is None or now - self._points_at >= _POINTS_KEEP:
            with metered(account):
                self._points = await async_fetch_points(session)
            self._points_at = now

    async def _read_packed(self, session: aiohttp.ClientSession, now: datetime, account: Account | None) -> None:
        """The daily files of all points, at most every three hours."""
        if self._packed_at is not None and now - self._packed_at < _FORECAST_MAX_AGE:
            return
        kept = self._packed_at is not None and now - self._packed_at <= _FORECAST_KEEP
        if kept and self._packed_failed is not None and now - self._packed_failed < _RETRY_AFTER:
            return
        try:
            run = await async_find_latest_run(session, now)
            if run is None:
                raise OgdUnavailable("no forecast run for the last hours")
            packed: dict[str, bytes] = {}
            for param in _ANY_PARAMS:
                body = await self._get(session, forecast_file_url(run, param), account)
                packed[param] = await self._hass.async_add_executor_job(zlib.compress, body)
            self._packed, self._packed_at, self._packed_failed, self._spots = packed, now, None, {}
        except OgdError as err:
            self._packed_failed = now
            if not kept:
                raise
            _LOGGER.debug("Daily files not read, keeping the last ones: %s", err)

    async def async_sun_day(self, lat: float, lon: float, ahead: int, account: Account | None = None) -> dict[str, Any]:
        """Where the sun is expected on a day, seen from a place. Raises
        OgdError when nothing can be read."""
        async with self._any_lock:
            now = dt_util.utcnow()
            session = async_get_clientsession(self._hass)
            await self._read_points(session, now, account)
            await self._read_packed(session, now, account)
            day = dt_util.now().date() + timedelta(days=ahead)
            if day not in self._spots:
                self._spots[day] = await self._hass.async_add_executor_job(day_spots, self._packed, self._points, day)
            spots = self._spots[day]
        result = await self._hass.async_add_executor_job(nearest_sun, spots, lat, lon)
        return {"date": day.isoformat(), "time": None, "night": False, **result}

    async def async_sun_now(self, lat: float, lon: float, account: Account | None = None) -> dict[str, Any]:
        """Where the sun shines right now, as the stations measure it."""
        async with self._now_lock:
            now = dt_util.utcnow()
            session = async_get_clientsession(self._hass)
            if self._stations_at is None or now - self._stations_at >= _POINTS_KEEP:
                with metered(account):
                    self._stations = await async_fetch_stations(session)
                self._stations_at = now
            if self._stations_now_tried is None or now - self._stations_now_tried >= _STATIONS_NOW_EVERY:
                self._stations_now_tried = now
                try:
                    self._stations_now = await self._get(session, STATIONS_NOW_URL, account)
                    self._stations_now_at = now
                except OgdError as err:
                    if self._stations_now_at is None or now - self._stations_now_at > _STATIONS_NOW_KEEP:
                        raise
                    _LOGGER.debug("Station file not read, keeping the last one: %s", err)
        spots, newest, day = station_spots(self._stations_now, self._stations, now)
        if newest is None:
            raise OgdError("the station file holds no recent sunshine")
        return {"date": dt_util.now().date().isoformat(), "time": newest.isoformat(), "night": not day, **nearest_sun(spots, lat, lon)}

    async def _read_frames(self, session: aiohttp.ClientSession, newest: datetime, account: Account | None) -> None:
        """The frames of the last hour that are not held yet."""
        for n in range(_RADAR_FRAMES):
            ts = newest - timedelta(minutes=5 * n)
            if ts in self._frames:
                continue
            try:
                raw = await self._get(session, self._named.get(ts) or frame_url(ts, self._code), account)
                self._frames[ts] = await self._hass.async_add_executor_job(render_national, raw)
            except (OgdUnavailable, RadarError) as err:
                _LOGGER.debug("Map radar frame %s not read: %s", ts, err)
                if n > 1:  # the newest two may not be published yet
                    break

    async def _read_catalogue(self, session: aiohttp.ClientSession, newest: datetime, account: Account | None) -> bool:
        """Learn the real names of the last hour's frames, as the nowcast of
        an entry does (radar.py); True if one differs from the name tried."""
        oldest = newest - timedelta(minutes=5 * (_RADAR_FRAMES - 1))
        found: dict[datetime, tuple[str, str]] = {}
        for day in sorted({oldest.date(), newest.date()}):
            try:
                raw = await self._get(session, catalogue_url(datetime(day.year, day.month, day.day, tzinfo=UTC)), account)
            except OgdUnavailable as err:
                _LOGGER.debug("Radar catalogue not read: %s", err)
                continue
            found |= {ts: named for ts, named in frames_in_catalogue(raw).items() if oldest <= ts <= newest}
        renamed = any(url != (self._named.get(ts) or frame_url(ts, self._code)) for ts, (url, _code) in found.items())
        self._named = {ts: url for ts, (url, _code) in found.items()}
        if found:
            self._code = found[max(found)][1]
        return renamed

    async def async_radar(self, account: Account | None = None) -> dict[str, Any]:
        async with self._radar_lock:
            now = dt_util.utcnow()
            newest = slot(now)
            if self._radar_tried is None or now - self._radar_tried >= timedelta(minutes=1):
                self._radar_tried = now
                session = async_get_clientsession(self._hass)
                await self._read_frames(session, newest, account)
                if not any(newest - timedelta(minutes=5 * n) in self._frames for n in range(3)) and (
                    self._catalogue_at is None or now - self._catalogue_at >= _CATALOGUE_EVERY
                ):
                    # None of the newest frames is there: they are late, or
                    # published under another name today.
                    self._catalogue_at = now
                    if await self._read_catalogue(session, newest, account):
                        await self._read_frames(session, newest, account)
            oldest = newest - timedelta(minutes=5 * _RADAR_FRAMES)
            self._frames = {ts: png for ts, png in self._frames.items() if ts > oldest}
            return {
                "origin": {"e": _R_EAST, "n": _R_NORTH},
                "size": {"w": _R_W, "h": _R_H},
                "levels": list(LEVELS),
                "palette": [list(c) for c in PALETTE],
                "frames": [{"ts": ts.astimezone(UTC).isoformat(), "png": png} for ts, png in sorted(self._frames.items())],
            }


_DATA_KEY = f"{DOMAIN}_national"


def national(hass: HomeAssistant) -> NationalData:
    """The one store of the map's layers."""
    if _DATA_KEY not in hass.data:
        hass.data[_DATA_KEY] = NationalData(hass)
    data: NationalData = hass.data[_DATA_KEY]
    return data
