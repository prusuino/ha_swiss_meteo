"""The local forecast: the hourly temperature forecast, corrected by what an
outdoor sensor of the user measured against it.

The MeteoSwiss forecast is for a point — a postal code centre, a station —
and a house can sit in a hollow where the cold air gathers, on a slope, or
in a town. The difference is fairly regular: it depends on the hour of the
day and on whether the sky is clear. So every hour the mean of the sensor
is compared with what the forecast said for that hour, and the mean
difference is kept per hour of the day and sky. Once enough hours have been
compared, that difference is added to the forecast of the coming hours.

Nothing is read from MeteoSwiss for this; the comparison uses the run the
forecast coordinator holds. What was learned is kept in .storage and
starts anew when another sensor or another forecast point is chosen.

How good the forecast was is measured where it matters, a day ahead: the
value forecast for an hour 24 hours before it is kept — as published and
as corrected with what was known then — and compared with the measurement
when the hour has passed.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import TemperatureConverter

from .const import DOMAIN
from .coordinator import HOURS_STAND_FOR, ForecastCoordinator, ForecastSnapshot, Series
from .forecast import hour_floor, value_at
from .symbols import condition_for

_LOGGER = logging.getLogger(__name__)

TEMPERATURE = "tre200h0"
SYMBOL = "jww003i0"

LOCAL_STORAGE_VERSION = 1
_SAVE_DELAY = 1800

_SAMPLE_INTERVAL = timedelta(minutes=10)
# An hour counts when the sensor was read at least this often in it.
MIN_SAMPLES = 3
# A sensor that has not reported for this long is not read (a battery
# sensor that died keeps its last state).
REFERENCE_MAX_AGE = timedelta(hours=3)
# A difference beyond this is a fault of the sensor, not the local climate.
MAX_DIFFERENCE = 15.0
# A mean follows the last so many hours it was given: the difference of a
# place changes with the season, and what was learned in summer fades.
MEMORY = 30
# Hours compared before anything is corrected, and before a mean is used.
READY_AFTER = 48
MEAN_MIN = 6
# A young mean is pulled towards zero: n / (n + SHRINK) of it is applied.
SHRINK = 3
# The lead at which the forecast is scored, and how long scores are kept.
LEAD = timedelta(hours=24)
SCORE_DAYS = 30

CLEAR = "clear"
CLOUDY = "cloudy"
_CLEAR_CONDITIONS = frozenset({"sunny", "clear-night", "partlycloudy"})


def local_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, LOCAL_STORAGE_VERSION, f"{DOMAIN}.local_{entry_id}")


def sky_of(snap: ForecastSnapshot, when: datetime) -> str:
    """Clear or cloudy, from the forecast symbol in force at `when`."""
    condition = condition_for(value_at(snap.hourly.get(SYMBOL), when))
    return CLEAR if condition in _CLEAR_CONDITIONS else CLOUDY


@dataclass
class Mean:
    """A running mean that remembers about the last MEMORY values."""

    n: int = 0
    mean: float = 0.0

    def add(self, value: float) -> None:
        self.n = min(self.n + 1, MEMORY)
        self.mean += (value - self.mean) / self.n

    @property
    def applied(self) -> float:
        return self.mean * self.n / (self.n + SHRINK)


@dataclass
class Learned:
    """Measured minus forecast: per hour of the day and sky, per hour of the
    day, and over all hours."""

    bins: dict[str, Mean] = field(default_factory=dict)
    hours: dict[int, Mean] = field(default_factory=dict)
    overall: Mean = field(default_factory=Mean)
    compared: int = 0
    since: datetime | None = None

    def add(self, hour: int, sky: str, difference: float, when: datetime) -> None:
        self.bins.setdefault(f"{hour}|{sky}", Mean()).add(difference)
        self.hours.setdefault(hour, Mean()).add(difference)
        self.overall.add(difference)
        self.compared += 1
        if self.since is None:
            self.since = when

    @property
    def ready(self) -> bool:
        return self.compared >= READY_AFTER

    def correction(self, hour: int, sky: str) -> float | None:
        """What to add to the forecast of such an hour: the mean of its hour
        and sky, of its hour, or of all hours — the first that has seen
        enough. None while too few hours have been compared."""
        if not self.ready:
            return None
        for mean in (self.bins.get(f"{hour}|{sky}"), self.hours.get(hour)):
            if mean is not None and mean.n >= MEAN_MIN:
                return mean.applied
        return self.overall.applied  # has seen READY_AFTER hours by now


def corrected_series(snap: ForecastSnapshot, learned: Learned) -> Series:
    """The hourly temperatures of the run with the correction added; empty
    while nothing can be corrected yet."""
    out: Series = []
    for ts, value in snap.hourly.get(TEMPERATURE) or []:
        correction = learned.correction(dt_util.as_local(ts).hour, sky_of(snap, ts))
        if correction is None:
            return []
        out.append((ts, None if value is None else round(value + correction, 1)))
    return out


@dataclass
class LocalData:
    """What the entities read."""

    reference: str
    measured: float | None = None  # the sensor now
    learned: Learned = field(default_factory=Learned)
    series: Series = field(default_factory=list)  # corrected hourly temperatures
    snapshot: ForecastSnapshot | None = None  # the run with the corrected temperatures
    correction: float | None = None  # applied to the current hour
    error: float | None = None  # mean absolute error of the forecast a day ahead
    error_local: float | None = None  # the same, corrected
    bias: float | None = None  # mean of measured minus forecast a day ahead
    scored: int = 0
    scored_local: int = 0


def _mean_in(raw: Any) -> Mean:
    n, mean = raw
    return Mean(int(n), float(mean))


class LocalCoordinator(DataUpdateCoordinator[LocalData]):
    """Reads the outdoor sensor, learns its difference to the forecast and
    holds the corrected forecast. No request leaves Home Assistant."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, forecast: ForecastCoordinator, entity_id: str) -> None:
        super().__init__(hass, _LOGGER, name=f"{DOMAIN} local forecast", update_interval=_SAMPLE_INTERVAL, config_entry=entry)
        self.entry = entry
        self.forecast = forecast
        self.entity_id = entity_id
        self._store = local_store(hass, entry.entry_id)
        self._loaded = False
        self._save_pending = False
        self._learned = Learned()
        # hour start -> what the sensor read in that hour
        self._samples: dict[datetime, list[float]] = {}
        # hour start -> (forecast, sky) as the run said before the hour began
        self._expected: dict[datetime, tuple[float, str]] = {}
        # hour start -> (forecast, corrected forecast) as said a day before
        self._ahead: dict[datetime, tuple[float, float | None]] = {}
        # (hour start, measured - forecast, measured - corrected), a day ahead
        self._scores: list[tuple[datetime, float, float | None]] = []

    # ------------------------------------------------------------- storage

    def _to_store(self) -> dict[str, Any]:
        self._save_pending = False
        learned = self._learned
        return {
            "reference": self.entity_id,
            "point": list(self.forecast.point),
            "hours_stand_for": HOURS_STAND_FOR,
            "since": learned.since.timestamp() if learned.since else None,
            "compared": learned.compared,
            "overall": [learned.overall.n, learned.overall.mean],
            "hours": {str(hour): [mean.n, mean.mean] for hour, mean in learned.hours.items()},
            "bins": {key: [mean.n, mean.mean] for key, mean in learned.bins.items()},
            "ahead": [[ts.timestamp(), raw, corrected] for ts, (raw, corrected) in self._ahead.items()],
            "scores": [[ts.timestamp(), raw, corrected] for ts, raw, corrected in self._scores],
        }

    async def _async_load(self) -> None:
        """What was learned in earlier sessions, when it is about this
        sensor and this forecast point."""
        self._loaded = True
        try:
            stored = await self._store.async_load()
            if not isinstance(stored, dict):
                return
            if stored.get("reference") != self.entity_id or stored.get("point") != list(self.forecast.point):
                return
            if stored.get("hours_stand_for") != HOURS_STAND_FOR:
                # learned before 1.22.0, when each hour was compared with the forecast of the hour before it
                return
            since = stored.get("since")
            learned = Learned(
                bins={str(key): _mean_in(raw) for key, raw in stored["bins"].items()},
                hours={int(hour): _mean_in(raw) for hour, raw in stored["hours"].items()},
                overall=_mean_in(stored["overall"]),
                compared=int(stored["compared"]),
                since=None if since is None else datetime.fromtimestamp(float(since), tz=UTC),
            )
            ahead = {
                datetime.fromtimestamp(float(ts), tz=UTC): (float(raw), None if corrected is None else float(corrected))
                for ts, raw, corrected in stored["ahead"]
            }
            scores = [
                (datetime.fromtimestamp(float(ts), tz=UTC), float(raw), None if corrected is None else float(corrected))
                for ts, raw, corrected in stored["scores"]
            ]
        except Exception as err:  # noqa: BLE001 - a damaged file only costs the learning
            _LOGGER.debug("Stored local forecast not read: %s", err)
            return
        self._learned, self._ahead, self._scores = learned, ahead, scores

    async def async_save(self) -> None:
        """Write what was learned now (the entry is unloaded)."""
        if self._loaded:
            await self._store.async_save(self._to_store())

    def _save_later(self) -> None:
        if not self._save_pending:
            self._save_pending = True
            self._store.async_delay_save(self._to_store, _SAVE_DELAY)

    # ------------------------------------------------------------ learning

    def _read_sensor(self, now: datetime) -> float | None:
        state = self.hass.states.get(self.entity_id)
        if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        if now - state.last_reported > REFERENCE_MAX_AGE:
            return None
        unit = state.attributes.get("unit_of_measurement")
        if unit in (UnitOfTemperature.FAHRENHEIT, UnitOfTemperature.KELVIN):
            value = TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)
        return value

    def _note_forecast(self, snap: ForecastSnapshot, now: datetime) -> None:
        """Keep what the run says about the hours to compare later: the
        current and the next one, and the one a day ahead."""
        hour = hour_floor(now)
        temperatures = snap.hourly.get(TEMPERATURE) or []
        by_time = {ts: value for ts, value in temperatures if value is not None}
        for ts in (hour, hour + timedelta(hours=1)):
            if ts not in self._expected and ts in by_time:
                self._expected[ts] = (by_time[ts], sky_of(snap, ts))
        target = hour + LEAD
        if target not in self._ahead and target in by_time:
            correction = self._learned.correction(dt_util.as_local(target).hour, sky_of(snap, target))
            raw = by_time[target]
            self._ahead[target] = (raw, None if correction is None else raw + correction)

    def _close_hours(self, now: datetime) -> None:
        """Compare every hour that has passed with what was forecast for it."""
        hour = hour_floor(now)
        changed = False
        for ts in sorted(ts for ts in self._samples if ts < hour):
            samples = self._samples.pop(ts)
            expected = self._expected.pop(ts, None)
            ahead = self._ahead.pop(ts, None)
            if len(samples) < MIN_SAMPLES:
                continue
            measured = sum(samples) / len(samples)
            if expected is not None and abs(measured - expected[0]) <= MAX_DIFFERENCE:
                self._learned.add(dt_util.as_local(ts).hour, expected[1], measured - expected[0], ts)
                changed = True
            if ahead is not None and abs(measured - ahead[0]) <= MAX_DIFFERENCE:
                self._scores.append((ts, measured - ahead[0], None if ahead[1] is None else measured - ahead[1]))
                changed = True
        # hours nobody measured, and scores that have had their time
        self._expected = {ts: value for ts, value in self._expected.items() if ts >= hour}
        self._ahead = {ts: value for ts, value in self._ahead.items() if ts >= hour}
        oldest = now - timedelta(days=SCORE_DAYS)
        self._scores = [score for score in self._scores if score[0] >= oldest]
        if changed:
            self._save_later()

    # -------------------------------------------------------------- result

    def _result(self, measured: float | None, now: datetime) -> LocalData:
        data = LocalData(reference=self.entity_id, measured=measured, learned=self._learned)
        snap = self.forecast.data
        if snap is not None and snap.hourly.get(TEMPERATURE):
            data.series = corrected_series(snap, self._learned)
            if data.series:
                data.snapshot = ForecastSnapshot(
                    run=snap.run, daily=snap.daily, hourly={**snap.hourly, TEMPERATURE: data.series}, companions=snap.companions
                )
                data.correction = self._learned.correction(dt_util.as_local(now).hour, sky_of(snap, now))
        raw = [score[1] for score in self._scores]
        local = [score[2] for score in self._scores if score[2] is not None]
        data.scored, data.scored_local = len(raw), len(local)
        if raw:
            data.error = round(sum(abs(value) for value in raw) / len(raw), 2)
            data.bias = round(sum(raw) / len(raw), 2)
        if local:
            data.error_local = round(sum(abs(value) for value in local) / len(local), 2)
        return data

    async def _async_update_data(self) -> LocalData:
        if not self._loaded:
            await self._async_load()
        now = dt_util.utcnow()
        measured = self._read_sensor(now)
        snap = self.forecast.data
        if snap is not None:
            self._note_forecast(snap, now)
        if measured is not None:
            self._samples.setdefault(hour_floor(now), []).append(measured)
        self._close_hours(now)
        return self._result(measured, now)

    @callback
    def async_forecast_updated(self) -> None:
        """A new run: show it corrected at once, without reading the sensor."""
        if self.data is not None:
            self.async_set_updated_data(self._result(self.data.measured, dt_util.utcnow()))
