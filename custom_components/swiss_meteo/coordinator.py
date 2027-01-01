"""Data coordinators: the local forecast of one point, the 10-minute
values of one SwissMetNet station and, when one is chosen, the 10-minute
precipitation of a station of the precipitation network.

The forecast coordinator wakes every 15 minutes but reads only when a new
model run has appeared (one HEAD request tells). The daily values are
read at most every three hours — they change little from run to run — and
the hourly values with every new run; what a read cost is kept for the
diagnostics entities, so the traffic stays visible. The files of a run do
not all appear at once: a parameter whose file is not there yet keeps its
earlier values and is asked for again at the next check.

The forecast itself is kept in .storage as well: after a restart or a
reload the entities show the run they had, and nothing is read again
until MeteoSwiss publishes the next one."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, UTC

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_EXTENDED,
    CONF_HOURLY,
    CONF_POINT_ID,
    CONF_POINT_TYPE,
    CONF_PRECIP_STATION,
    CONF_STATION,
    DAILY_COMPANION_PARAMS,
    DAILY_PARAMS,
    DOMAIN,
    EXTENDED_PARAMS,
    HOURLY_PARAMS,
    PRECIP_COLUMN,
    STATION_INTERVAL_MINUTES,
)
from .cleanup import Provided
from .issues import IssueReporter
from .traffic import Account, metered
from .ogd import (
    ForecastData,
    OgdError,
    OgdUnavailable,
    SUNSHINE_COLUMN,
    StationReading,
    async_catalogue_latest_run,
    async_fetch_forecast,
    async_fetch_precip_reading,
    async_fetch_station_reading,
    async_find_latest_run,
)

if TYPE_CHECKING:
    from .fog import FogCoordinator
    from .follow import FollowManager
    from .local import LocalCoordinator
    from .measured import MeasuredToday
    from .watch import WatchManager
    from .open_meteo import OpenMeteoCoordinator
    from .pollen import PollenCoordinator
    from .meteoalarm import WarningsCoordinator
    from .radar import RadarCoordinator
    from .climatology import ClimateCoordinator

_LOGGER = logging.getLogger(__name__)

Series = list[tuple[datetime, float | None]]

_CHECK_INTERVAL = timedelta(minutes=15)
# A station row stands for ten minutes; the sums of the last hours reach three hours back.
_ROW = timedelta(minutes=10)
_SUM_HOURS = timedelta(hours=3)
_DAILY_MAX_AGE = timedelta(hours=3)
_STATION_MAX_AGE = timedelta(minutes=45)


@dataclass
class ForecastSnapshot:
    """What the entities read: the newest values per parameter."""

    run: datetime | None = None
    daily: dict[str, Series] = field(default_factory=dict)
    hourly: dict[str, Series] = field(default_factory=dict)
    # the few hourly series the daily forecast is completed from while the
    # hourly forecast is switched off (DAILY_COMPANION_PARAMS)
    companions: dict[str, Series] = field(default_factory=dict)
    # the precipitation of the last hours as earlier runs told it: a run starts
    # an hour or two before now, and what fell before that may still lie
    wet: Series = field(default_factory=list)
    daily_fetched: datetime | None = None
    hourly_fetched: datetime | None = None
    missing: list[str] = field(default_factory=list)
    # those of the missing that are asked for again at the next check
    late: list[str] = field(default_factory=list)
    # missing parameters shown with earlier values, and when those were read
    kept: dict[str, datetime] = field(default_factory=dict)
    # traffic since local midnight
    traffic_day: datetime | None = None
    requests_today: int = 0
    bytes_today: int = 0
    last_requests: int = 0
    last_bytes: int = 0


# How many hours of past precipitation are kept (derived.py looks back six).
_WET_HOURS = 6


def past_precipitation(snap: ForecastSnapshot, now: datetime) -> Series:
    """The precipitation of the last six full hours from the runs read so
    far, to be kept when the next run takes their place."""
    this_hour = now.replace(minute=0, second=0, microsecond=0)
    known = dict(snap.wet) | dict(snap.hourly.get("rre150h0") or [])
    return [(ts, known[ts]) for ts in sorted(known) if this_hour - timedelta(hours=_WET_HOURS) <= ts < this_hour]


# A kept run older than this is no forecast any more: the entities go unavailable.
_FORECAST_MAX_AGE = timedelta(hours=12)

# Where the point stood in each forecast file (the reader's hints, see ogd.py),
# kept in .storage so that the first read after a restart does not have to
# search every file again. Written a while after a read, not at every one.
HINTS_STORAGE_VERSION = 1
_HINTS_SAVE_DELAY = 60
# The same file keeps the day's traffic count, so that "today" still means
# since midnight after a restart. Counting must not turn into writing: one
# write is pending at most, this long after the first count since the last
# write (Home Assistant also writes what is pending when it stops).
_TRAFFIC_SAVE_DELAY = 900


def hints_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, HINTS_STORAGE_VERSION, f"{DOMAIN}.hints_{entry_id}")


# The run the entities show, kept so that a restart does not read it again
# (about a megabyte and some hundred requests otherwise). It is written when
# Home Assistant stops and when the entry is unloaded; while running, at most
# once in this many seconds, so that a power cut costs one ordinary read.
FORECAST_STORAGE_VERSION = 1
# The hours of a stored run are hour starts. Versions before 1.22.0 kept them as
# MeteoSwiss stamps them, by the end of the hour, and did not say so: such a run is read anew.
HOURS_STAND_FOR = "start"
_FORECAST_SAVE_DELAY = 6 * 3600


def forecast_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, FORECAST_STORAGE_VERSION, f"{DOMAIN}.forecast_{entry_id}")


def _series_out(series: dict[str, Series]) -> dict[str, list[list[float | None]]]:
    return {param: [[ts.timestamp(), value] for ts, value in rows] for param, rows in series.items()}


def _series_in(raw: Any) -> dict[str, Series]:
    """The stored series; anything that does not look like them raises."""
    if not isinstance(raw, dict):
        raise TypeError("series")
    out: dict[str, Series] = {}
    for param, rows in raw.items():
        out[str(param)] = [(datetime.fromtimestamp(float(ts), tz=UTC), None if value is None else float(value)) for ts, value in rows]
    return out


def _time_in(raw: Any) -> datetime | None:
    return None if raw is None else datetime.fromtimestamp(float(raw), tz=UTC)


class ForecastCoordinator(DataUpdateCoordinator[ForecastSnapshot]):
    """The local forecast of the entry's point."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, name=f"{DOMAIN} forecast", update_interval=_CHECK_INTERVAL, config_entry=entry)
        self._warned_run: datetime | None = None
        self.entry = entry
        self.point = (int(entry.data[CONF_POINT_ID]), int(entry.data[CONF_POINT_TYPE]))
        self.hourly_enabled = bool(entry.options.get(CONF_HOURLY, entry.data.get(CONF_HOURLY, True)))
        self.extended_enabled = bool(entry.options.get(CONF_EXTENDED, entry.data.get(CONF_EXTENDED, False)))
        self._snapshot = ForecastSnapshot()
        self.issues = IssueReporter(hass, entry.entry_id)
        self._hints: dict[str, Any] = {}  # parameter -> where the point stood in its file
        self._hints_store = hints_store(hass, entry.entry_id)
        self._hints_loaded = False
        self._save_pending = False
        self._forecast_store = forecast_store(hass, entry.entry_id)
        self._forecast_save_pending = False
        self.restored = False  # the run shown comes from .storage, not from a read of this session

    async def _async_load_hints(self) -> None:
        """The hints of the last session, if they are for this point."""
        self._hints_loaded = True
        try:
            stored = await self._hints_store.async_load()
        except Exception as err:  # noqa: BLE001 - a damaged file only costs one search
            _LOGGER.debug("Stored file positions not read: %s", err)
            return
        if not isinstance(stored, dict):
            return
        if stored.get("point") == list(self.point) and isinstance(stored.get("params"), dict):
            self._hints = {param: hint for param, hint in stored["params"].items() if isinstance(hint, dict)}
        # what was counted earlier today, before the restart
        traffic = stored.get("traffic")
        today = dt_util.start_of_local_day()
        if (
            isinstance(traffic, dict)
            and traffic.get("day") == today.isoformat()
            and isinstance(traffic.get("requests"), int)
            and isinstance(traffic.get("bytes"), int)
        ):
            snap = self._snapshot
            if snap.traffic_day != today:
                snap.traffic_day, snap.requests_today, snap.bytes_today = today, 0, 0
            snap.requests_today += traffic["requests"]
            snap.bytes_today += traffic["bytes"]

    def _hints_to_store(self) -> dict[str, Any]:
        self._save_pending = False
        snap = self._snapshot
        stored: dict[str, Any] = {"point": list(self.point), "params": self._hints}
        if snap.traffic_day is not None:
            stored["traffic"] = {"day": snap.traffic_day.isoformat(), "requests": snap.requests_today, "bytes": snap.bytes_today}
        return stored

    def _forecast_to_store(self) -> dict[str, Any]:
        self._forecast_save_pending = False
        snap = self._snapshot
        return {
            "point": list(self.point),
            "hours_stand_for": HOURS_STAND_FOR,
            "hourly_enabled": self.hourly_enabled,
            "extended_enabled": self.extended_enabled,
            "run": snap.run.timestamp() if snap.run else None,
            "daily": _series_out(snap.daily),
            "hourly": _series_out(snap.hourly),
            "companions": _series_out(snap.companions),
            "wet": _series_out({"rre150h0": snap.wet}),
            "daily_fetched": snap.daily_fetched.timestamp() if snap.daily_fetched else None,
            "hourly_fetched": snap.hourly_fetched.timestamp() if snap.hourly_fetched else None,
            "missing": snap.missing,
            "late": snap.late,
            "kept": {param: read.timestamp() for param, read in snap.kept.items()},
        }

    async def _async_load_forecast(self) -> None:
        """The run of the last session, when it is for this point, was read
        with the same settings and is still recent enough to show."""
        try:
            stored = await self._forecast_store.async_load()
            if not isinstance(stored, dict):
                return
            if (
                stored.get("point") != list(self.point)
                or stored.get("hours_stand_for") != HOURS_STAND_FOR
                or stored.get("hourly_enabled") is not self.hourly_enabled
                or stored.get("extended_enabled") is not self.extended_enabled
            ):
                return
            run = _time_in(stored.get("run"))
            daily = _series_in(stored.get("daily"))
            hourly = _series_in(stored.get("hourly"))
            companions = _series_in(stored.get("companions"))
            wet = _series_in(stored.get("wet") or {}).get("rre150h0", [])
            daily_fetched = _time_in(stored.get("daily_fetched"))
            hourly_fetched = _time_in(stored.get("hourly_fetched"))
            missing = [str(param) for param in stored.get("missing") or []]
            late = [str(param) for param in stored.get("late") or []]
            kept = {str(param): datetime.fromtimestamp(float(read), tz=UTC) for param, read in (stored.get("kept") or {}).items()}
        except Exception as err:  # noqa: BLE001 - a damaged file only costs one read
            _LOGGER.debug("Stored forecast not read: %s", err)
            return
        if run is None or not daily or dt_util.utcnow() - run > _FORECAST_MAX_AGE:
            return
        snap = self._snapshot
        snap.run, snap.daily, snap.hourly, snap.companions = run, daily, hourly, companions
        snap.daily_fetched, snap.hourly_fetched, snap.missing = daily_fetched, hourly_fetched, missing
        snap.late, snap.kept = late, kept
        snap.wet = wet
        self.restored = True
        _LOGGER.debug("Forecast run %s taken from the last session", run)

    async def async_save_forecast(self) -> None:
        """Write the run now (the entry is unloaded)."""
        if self._snapshot.run is not None:
            await self._forecast_store.async_save(self._forecast_to_store())

    async def _async_update_data(self) -> ForecastSnapshot:
        # A kept run is not a failure; only a refresh that leaves the entity
        # without a usable forecast counts towards the repair notice.
        try:
            snap = await self._async_fetch()
        except UpdateFailed as err:
            self.issues.failure("forecast_unreachable", {"error": str(err)})
            raise
        self.issues.clear("forecast_unreachable")
        return snap

    def _account(self, snap: ForecastSnapshot, requests: int, nbytes: int) -> None:
        today = dt_util.start_of_local_day()
        if snap.traffic_day != today:
            snap.traffic_day = today
            snap.requests_today = 0
            snap.bytes_today = 0
        snap.requests_today += requests
        snap.bytes_today += nbytes
        snap.last_requests = requests
        snap.last_bytes = nbytes
        if not self._save_pending:
            self._save_pending = True
            self._hints_store.async_delay_save(self._hints_to_store, _TRAFFIC_SAVE_DELAY)

    @staticmethod
    def _usable(snap: ForecastSnapshot, now: datetime) -> bool:
        """Whether the kept run is still recent enough to show."""
        if snap.run is None:
            return False
        run = snap.run if snap.run.tzinfo else snap.run.replace(tzinfo=UTC)
        return now - run <= _FORECAST_MAX_AGE

    @staticmethod
    def _merged(snap: ForecastSnapshot, params: tuple[str, ...], data: ForecastData, before: dict[str, Series], read: datetime | None, now: datetime) -> dict[str, Series]:
        """The series of a read of `params`. One that is missing keeps the
        values it had `before` (read at `read`), as long as a run is kept."""
        snap.missing = [param for param in snap.missing if param not in params] + data.missing
        snap.late = [param for param in snap.late if param not in params] + data.late
        out = dict(data.series)
        for param in params:
            since = snap.kept.pop(param, read)
            if param in data.missing and param in before and since is not None and now - since <= _FORECAST_MAX_AGE:
                out[param] = before[param]
                snap.kept[param] = since
        return out

    async def _async_read_late(self, session: aiohttp.ClientSession, run: datetime, snap: ForecastSnapshot) -> None:
        """Ask again for the files that were not there at the last read."""
        hours = snap.hourly if self.hourly_enabled else snap.companions
        for series, params in (
            (snap.daily, tuple(param for param in snap.late if param in DAILY_PARAMS)),
            (hours, tuple(param for param in snap.late if param not in DAILY_PARAMS)),
        ):
            if not params:
                continue
            try:
                data = await async_fetch_forecast(session, run, self.point, params, self._hints)
            except OgdError as err:
                _LOGGER.debug("Run %s: %s still not read: %s", run, ", ".join(params), err)
                continue
            self._account(snap, data.stats.requests, data.stats.bytes)
            series.update(data.series)
            snap.missing = [param for param in snap.missing if param not in data.series]
            for param in data.series:
                snap.kept.pop(param, None)
            snap.late = [param for param in snap.late if param not in params] + data.late
            self._schedule_save()

    def _schedule_save(self) -> None:
        self._save_pending = True
        self._hints_store.async_delay_save(self._hints_to_store, _HINTS_SAVE_DELAY)
        if not self._forecast_save_pending:
            self._forecast_save_pending = True
            self._forecast_store.async_delay_save(self._forecast_to_store, _FORECAST_SAVE_DELAY)

    async def _async_fetch(self) -> ForecastSnapshot:
        session = async_get_clientsession(self.hass)
        if not self._hints_loaded:
            await self._async_load_hints()
            await self._async_load_forecast()
        snap = self._snapshot
        now = dt_util.utcnow()
        try:
            run = await async_find_latest_run(session, now)
            if run is None:
                run = await async_catalogue_latest_run(session)
        except OgdUnavailable as err:
            if self._usable(snap, now):
                _LOGGER.debug("Run check failed, keeping run %s: %s", snap.run, err)
                return snap
            raise UpdateFailed(str(err), translation_domain=DOMAIN, translation_key="read_failed", translation_placeholders={"error": str(err)}) from err
        # One probe per check; a HEAD costs no payload.
        self._account(snap, 1, 0)
        if run is None:
            if self._usable(snap, now):
                return snap
            raise UpdateFailed("MeteoSwiss has published no local forecast run for the last hours", translation_domain=DOMAIN, translation_key="no_forecast_run")

        new_run = run != snap.run
        need_daily = (
            new_run
            and (snap.daily_fetched is None or now - snap.daily_fetched >= _DAILY_MAX_AGE)
        ) or (snap.daily_fetched is not None and dt_util.as_local(snap.daily_fetched).date() != dt_util.now().date())
        need_hourly = self.hourly_enabled and (new_run or not snap.hourly)
        if not need_daily and not need_hourly:
            await self._async_read_late(session, run, snap)
            return snap

        try:
            if need_daily:
                before = snap.daily_fetched
                data = await async_fetch_forecast(session, run, self.point, DAILY_PARAMS, self._hints)
                snap.daily = self._merged(snap, DAILY_PARAMS, data, snap.daily, before, now)
                snap.daily_fetched = now
                self._account(snap, data.stats.requests, data.stats.bytes)
                if self.hourly_enabled:
                    snap.companions = {}
                else:
                    data = await async_fetch_forecast(session, run, self.point, DAILY_COMPANION_PARAMS, self._hints)
                    snap.companions = self._merged(snap, DAILY_COMPANION_PARAMS, data, snap.companions, before, now)
                    self._account(snap, data.stats.requests, data.stats.bytes)
            if need_hourly:
                params = HOURLY_PARAMS + (EXTENDED_PARAMS if self.extended_enabled else ())
                data = await async_fetch_forecast(session, run, self.point, params, self._hints)
                snap.wet = past_precipitation(snap, now)
                snap.hourly = self._merged(snap, params, data, snap.hourly, snap.hourly_fetched, now)
                snap.hourly_fetched = now
                self._account(snap, data.stats.requests, data.stats.bytes)
        except OgdUnavailable as err:
            if self._usable(snap, now):
                if self._warned_run != run:
                    self._warned_run = run
                    _LOGGER.warning("Forecast run %s not read, keeping the previous one: %s", run, err)
                else:
                    _LOGGER.debug("Forecast run %s still not read: %s", run, err)
                return snap
            raise UpdateFailed(str(err), translation_domain=DOMAIN, translation_key="read_failed", translation_placeholders={"error": str(err)}) from err
        except OgdError as err:
            raise UpdateFailed(str(err), translation_domain=DOMAIN, translation_key="read_failed", translation_placeholders={"error": str(err)}) from err
        snap.run = run
        self.restored = False
        self._schedule_save()
        if snap.missing:
            _LOGGER.debug("Run %s: parameters not read: %s", run, ", ".join(snap.missing))
        return snap


class StationCoordinator(DataUpdateCoordinator[StationReading]):
    """The newest 10-minute values of the entry's station."""

    _conf = CONF_STATION  # the entry key that names the station
    _issue = "station_unreadable"  # the Repairs notice after an hour of failures
    _what = "station"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, account: Account | None = None) -> None:
        super().__init__(
            hass, _LOGGER, name=f"{DOMAIN} {self._what}", update_interval=timedelta(minutes=STATION_INTERVAL_MINUTES), config_entry=entry
        )
        self.entry = entry
        self.station = str(entry.options.get(self._conf, entry.data.get(self._conf, "")))
        self.issues = IssueReporter(hass, entry.entry_id)
        self._account = account  # the entry's traffic counter
        self._seen: dict[datetime, dict[str, float | None]] = {}  # the rows of the last hours
        self._rows: dict[datetime, dict[str, float | None]] = {}  # the rain and sunshine of the last hours, by row

    async def _async_read(self) -> StationReading:
        return await async_fetch_station_reading(async_get_clientsession(self.hass), self.station)

    async def _async_update_data(self) -> StationReading:
        try:
            with metered(self._account):
                reading = await self._async_read()
        except OgdError as err:
            # An hour of failures (six 10-minute refreshes): the station file
            # is gone or the station was discontinued, say so under Repairs.
            self.issues.failure(self._issue, {"station": self.station, "error": str(err)}, after=6)
            raise UpdateFailed(str(err), translation_domain=DOMAIN, translation_key="read_failed", translation_placeholders={"error": str(err)}) from err
        self.issues.clear(self._issue)
        # The file starts anew at midnight UTC: for the three hours after it
        # the row to compare with comes from what was read before.
        self._seen[reading.timestamp] = reading.values
        self._seen = {ts: row for ts, row in self._seen.items() if reading.timestamp - ts <= timedelta(hours=3)}
        if reading.earlier is None:
            reading.earlier = self._seen.get(reading.timestamp - timedelta(hours=3))
        self._bridge(reading)
        return reading

    def _bridge(self, reading: StationReading) -> None:
        """The rain of the last three hours and the sunshine of the last
        hour across midnight UTC: while the file does not reach that far
        back, the rows read before it began anew are counted with it."""
        for when, row in reading.rows.items():
            self._rows[when] = {**self._rows.get(when, {}), **row}
        self._rows = {when: row for when, row in self._rows.items() if timedelta(0) <= reading.timestamp - when <= _SUM_HOURS}
        if not reading.rows:
            return
        first = min(reading.rows)
        for attribute, column, hours in (("rain_3h", PRECIP_COLUMN, 3), ("sun_1h", SUNSHINE_COLUMN, 1)):
            start = reading.timestamp - timedelta(hours=hours)
            if first - _ROW <= start:
                continue  # the file holds the whole stretch
            amounts = {when: value for when, row in self._rows.items() if when > start and (value := row.get(column)) is not None}
            if any(when < first for when in amounts):
                setattr(reading, attribute, round(sum(amounts.values()), 1))

    @callback
    def async_remember_rows(self, rows: dict[datetime, dict[str, float | None]]) -> None:
        """Take rows that were kept across a restart (the day's figures
        keep them); what was read in this session stays as it is."""
        for when, row in rows.items():
            self._rows[when] = {**row, **self._rows.get(when, {})}
        if self.data is not None:
            self._bridge(self.data)

    @property
    def fresh(self) -> bool:
        """False once the newest row is older than the publication gap
        a station outage would cause — the sensors go unavailable then."""
        return self.data is not None and dt_util.utcnow() - self.data.timestamp <= _STATION_MAX_AGE


class PrecipCoordinator(StationCoordinator):
    """The newest 10-minute precipitation of the entry's precipitation
    station: a rain gauge of the automatic precipitation network, read and
    judged like a weather station, with a file and a notice of its own."""

    _conf = CONF_PRECIP_STATION
    _issue = "precip_station_unreadable"
    _what = "precipitation station"

    async def _async_read(self) -> StationReading:
        return await async_fetch_precip_reading(async_get_clientsession(self.hass), self.station)


@dataclass
class EntryData:
    forecast: ForecastCoordinator
    station: StationCoordinator | None
    precip: PrecipCoordinator | None = None
    pollen: PollenCoordinator | None = None
    warnings: WarningsCoordinator | None = None
    radar: RadarCoordinator | None = None
    open_meteo: OpenMeteoCoordinator | None = None
    climate: ClimateCoordinator | None = None
    fog: FogCoordinator | None = None
    local: LocalCoordinator | None = None
    watches: WatchManager | None = None
    measured: MeasuredToday | None = None
    follow: FollowManager | None = None
    provided: Provided = field(default_factory=Provided)  # what the platforms handed over, see cleanup.py
