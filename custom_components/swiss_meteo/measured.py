"""What the entry's stations measured today: the highest and the lowest
temperature, the strongest gust, the rain and the sunshine since local
midnight.

Nothing is read for it. The station file that is read every ten minutes
anyway holds the rows since midnight UTC; in Switzerland the local day
begins an hour or two before that, so the day's figures cannot be taken
from one read of the file. Every 10-minute value of today is kept here
instead, by the time of its row: a row that is read again changes nothing,
a row that turns up late or out of order is simply added, and the figures
are worked out from what is kept. A row belongs to the local day its ten
minutes began in (the time of a row is the end of its ten minutes). The
rows are kept in .storage as well, so a restart during the day loses
nothing; rows of another day, or of another station, are dropped when they
are loaded.

The rain comes from the entry's precipitation station when one is chosen,
everything else from the weather station.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, PRECIP_COLUMN
from .coordinator import PrecipCoordinator, StationCoordinator
from .ogd import DAY_COLUMNS, SUNSHINE_COLUMN

_LOGGER = logging.getLogger(__name__)

# The ten minutes a row stands for end at its timestamp.
ROW = timedelta(minutes=10)

STORAGE_VERSION = 1

# The rain of the last days, for the water in the ground. A day counts as
# whole with 22 hours of rows (the day of the setup begins at 01:00, the
# shortest day of the year has 23 hours).
RAIN_DAYS = 30
_WHOLE_DAY_ROWS = 132
# The rows are written a while after a read, not at every one (Home
# Assistant also writes what is pending when it stops).
_SAVE_DELAY = 300


def measured_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.measured_{entry_id}")


def row_day(when: datetime) -> date:
    """The local calendar day a row belongs to: the one its ten minutes
    began in. Worked out from the moment itself, so a day with 23 or 25
    hours is as long as it is."""
    return dt_util.as_local(when - ROW).date()


@dataclass(frozen=True)
class Extreme:
    """The highest or lowest value of the day so far and the row it is from."""

    value: float
    at: datetime


@dataclass(frozen=True)
class Total:
    """The sum of the day so far, the start of its first ten minutes and
    the number of rows in it."""

    value: float
    since: datetime
    rows: int


class MeasuredToday:
    """The 10-minute values of the local day, per column, by row time."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, station: StationCoordinator | None, precip: PrecipCoordinator | None) -> None:
        self.hass = hass
        self._entry = entry
        self._store = measured_store(hass, entry.entry_id)
        self._save_pending = False
        self._listeners: list[CALLBACK_TYPE] = []
        # column -> the coordinator whose station measures it
        self._sources: dict[str, StationCoordinator] = {}
        if station is not None:
            self._sources = dict.fromkeys(DAY_COLUMNS, station)
        if precip is not None:
            self._sources[PRECIP_COLUMN] = precip
        # column -> row time -> value
        self._rows: dict[str, dict[datetime, float]] = {}
        # the rain of today and yesterday by row time: the last row of a day
        # comes after midnight; and per day its sum and the number of rows
        self._rain_rows: dict[datetime, float] = {}
        self._rain_days: dict[date, tuple[float, int]] = {}

    def source(self, column: str) -> StationCoordinator | None:
        """The coordinator of the station a column is measured by."""
        return self._sources.get(column)

    # --- keeping -----------------------------------------------------------------

    async def async_load(self) -> None:
        """Take over what was kept earlier today, then follow the stations."""
        try:
            stored = await self._store.async_load()
            kept = self._rows_in(stored) if isinstance(stored, dict) else {}
        except Exception as err:  # noqa: BLE001 - a damaged file only costs the hours before midnight UTC
            _LOGGER.debug("Stored measurements of the day not read: %s", err)
            kept = {}
        for column, rows in kept.items():
            # what a read of this session already brought stays
            self._rows[column] = {**rows, **self._rows.get(column, {})}
        try:
            self._load_rain(stored)
        except Exception as err:  # noqa: BLE001 - the station file has the days as well
            _LOGGER.debug("Stored rain of the last days not read: %s", err)
        self._hand_back()
        for coordinator in set(self._sources.values()):
            self._fold(coordinator)
            self._entry.async_on_unload(coordinator.async_add_listener(self._updated(coordinator)))
        self._entry.async_on_unload(async_track_time_change(self.hass, self._new_day, hour=0, minute=0, second=0))

    def _hand_back(self) -> None:
        """Give the stations the rain and the sunshine kept from before the
        restart: their sums of the last hours reach back across midnight
        UTC, where the file that is read has only just begun anew."""
        for column, rows in ((PRECIP_COLUMN, self._rain_rows), (SUNSHINE_COLUMN, self._rows.get(SUNSHINE_COLUMN, {}))):
            source = self._sources.get(column)
            if source is not None and rows:
                source.async_remember_rows({when: {column: value} for when, value in rows.items()})

    def _rows_in(self, stored: dict[str, Any]) -> dict[str, dict[datetime, float]]:
        """The stored rows that are of today and of the stations in use;
        anything that does not look like them raises."""
        today = dt_util.now().date()
        stations = stored.get("stations")
        if not isinstance(stations, dict):
            raise TypeError("stations")
        kept: dict[str, dict[datetime, float]] = {}
        for column, rows in stored["rows"].items():
            source = self._sources.get(column)
            if source is None or stations.get(column) != source.station:
                continue
            times = ((datetime.fromtimestamp(float(when), tz=UTC), float(value)) for when, value in rows)
            kept[column] = {when: value for when, value in times if row_day(when) == today}
        return kept

    def _load_rain(self, stored: Any) -> None:
        """Take over the rain of the last days, if it is of the same station."""
        source = self._sources.get(PRECIP_COLUMN)
        if source is None or not isinstance(stored, dict) or "rain_days" not in stored or stored["stations"].get(PRECIP_COLUMN) != source.station:
            return
        rows = {datetime.fromtimestamp(float(when), tz=UTC): float(value) for when, value in stored["rain_rows"]}
        days = {date.fromisoformat(day): (float(total), int(count)) for day, total, count in stored["rain_days"]}
        self._rain_rows, self._rain_days = {**rows, **self._rain_rows}, {**days, **self._rain_days}
        self._sum_rain()

    def _to_store(self) -> dict[str, Any]:
        self._save_pending = False
        return {
            "stations": {column: source.station for column, source in self._sources.items()},
            "rows": {column: [[when.timestamp(), value] for when, value in sorted(rows.items())] for column, rows in self._rows.items()},
            "rain_rows": [[when.timestamp(), value] for when, value in sorted(self._rain_rows.items())],
            "rain_days": [[day.isoformat(), total, count] for day, (total, count) in sorted(self._rain_days.items())],
        }

    def _save_later(self) -> None:
        if not self._save_pending:
            self._save_pending = True
            self._store.async_delay_save(self._to_store, _SAVE_DELAY)

    async def async_save(self) -> None:
        """Write the rows now (the entry is unloaded)."""
        await self._store.async_save(self._to_store())

    # --- following the stations ----------------------------------------------------

    def _drop_other_days(self, today: date) -> bool:
        dropped = False
        for column, rows in self._rows.items():
            kept = {when: value for when, value in rows.items() if row_day(when) == today}
            if len(kept) != len(rows):
                self._rows[column] = kept
                dropped = True
        return dropped

    def _fold(self, coordinator: StationCoordinator) -> None:
        """Take in the rows of the newest read. A row already kept changes
        nothing; one that is new, late or corrected is taken as it is."""
        today = dt_util.now().date()
        changed = self._drop_other_days(today)
        reading = coordinator.data
        if reading is not None:
            # a read that hands over its newest row only still counts
            rows = {reading.timestamp: reading.values, **reading.rows}
            columns = [column for column, source in self._sources.items() if source is coordinator]
            if PRECIP_COLUMN in columns:
                rain = {when: value for when, values in rows.items() if (value := values.get(PRECIP_COLUMN)) is not None}
                if any(self._rain_rows.get(when) != value for when, value in rain.items() if (today - row_day(when)).days <= 1):
                    self._rain_rows.update(rain)
                    self._sum_rain()
                    changed = True
            for when, values in rows.items():
                if row_day(when) != today:
                    continue
                for column in columns:
                    value = values.get(column)
                    if value is None:
                        continue
                    kept = self._rows.setdefault(column, {})
                    if kept.get(when) != value:
                        kept[when] = value
                        changed = True
        if changed:
            self._save_later()

    def _sum_rain(self) -> None:
        """The sum of each day there are rows of; then what is old goes."""
        today = dt_util.now().date()
        by_day: dict[date, list[float]] = {}
        for when, value in self._rain_rows.items():
            by_day.setdefault(row_day(when), []).append(value)
        for day, values in by_day.items():
            if len(values) >= self._rain_days.get(day, (0.0, 0))[1]:
                self._rain_days[day] = (round(sum(values), 1), len(values))
        self._rain_rows = {when: value for when, value in self._rain_rows.items() if (today - row_day(when)).days <= 1}
        self._rain_days = {day: kept for day, kept in self._rain_days.items() if (today - day).days <= RAIN_DAYS}

    def _updated(self, coordinator: StationCoordinator) -> CALLBACK_TYPE:
        @callback
        def _listener() -> None:
            self._fold(coordinator)
            self._tell()

        return _listener

    @callback
    def _new_day(self, _now: datetime) -> None:
        """Local midnight: yesterday's rows go, the figures start anew."""
        if self._drop_other_days(dt_util.now().date()):
            self._save_later()
        self._tell()

    # --- telling -------------------------------------------------------------------

    @callback
    def async_add_listener(self, listener: CALLBACK_TYPE) -> Callable[[], None]:
        """Call `listener` after every read of a station and at midnight."""
        self._listeners.append(listener)

        def _remove() -> None:
            self._listeners.remove(listener)

        return _remove

    def _tell(self) -> None:
        for listener in list(self._listeners):
            listener()

    def _today(self, column: str) -> list[tuple[datetime, float]]:
        """Today's rows of a column in the order of their time. The day is
        asked for at every call: at midnight the figures are those of the
        new day at once, whenever the old rows are dropped."""
        today = dt_util.now().date()
        return sorted((when, value) for when, value in self._rows.get(column, {}).items() if row_day(when) == today)

    def highest(self, column: str) -> Extreme | None:
        """The day's highest value so far, the earliest of equals."""
        rows = self._today(column)
        if not rows:
            return None
        when, value = max(rows, key=lambda row: (row[1], -row[0].timestamp()))
        return Extreme(value, when)

    def lowest(self, column: str) -> Extreme | None:
        """The day's lowest value so far, the earliest of equals."""
        rows = self._today(column)
        if not rows:
            return None
        when, value = min(rows, key=lambda row: (row[1], row[0].timestamp()))
        return Extreme(value, when)

    def total(self, column: str) -> Total | None:
        """The day's sum so far. None until a row of today has a value: no
        measurement is not the same as nothing measured."""
        rows = self._today(column)
        if not rows:
            return None
        return Total(sum(value for _when, value in rows), rows[0][0] - ROW, len(rows))

    def rain_of_days(self) -> dict[date, tuple[float, bool]]:
        """The rain of the days before today, and whether each was seen whole."""
        today = dt_util.now().date()
        return {day: (total, rows >= _WHOLE_DAY_ROWS) for day, (total, rows) in self._rain_days.items() if day < today}
