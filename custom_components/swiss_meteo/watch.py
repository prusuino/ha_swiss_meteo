"""Watched windows: a stretch of time the user cares about — a barbecue on
Saturday evening, a hike on Sunday — and a word when a new forecast run
changes what to expect in it.

A window is named with the action `watch_window`. Whenever the forecast
coordinator holds another run, the window is summed up again (rain,
temperature, gusts) and compared with the summary the user was last told
about — not with the run before, so that a forecast drifting a little with
every run is noticed as well. Each change that matters is fired on the
event entity, and the new summary becomes the one to compare with.

The windows are kept in .storage and dropped when their time has passed.
Nothing is read from MeteoSwiss for this.
"""
from __future__ import annotations

import logging
import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import CONF_GUST_THRESHOLD, DEFAULT_GUST_THRESHOLD, DOMAIN
from .coordinator import ForecastCoordinator, ForecastSnapshot, Series

_LOGGER = logging.getLogger(__name__)

WATCH_STORAGE_VERSION = 1
_SAVE_DELAY = 60

MAX_WATCHES = 20
MAX_WINDOW = timedelta(hours=48)

# Below the first a window counts as dry, from the second on as wet (mm in
# the whole window); between them nothing is said, so that a forecast
# hovering around a few tenths does not flip back and forth.
DRY_BELOW = 0.3
WET_FROM = 1.0
# In a window that stays wet, the amount has to move this far (mm).
RAIN_STEP = 3.0
# The highest temperature of the window has to move this far (K).
TEMPERATURE_STEP = 3.0

RAIN_EXPECTED = "rain_expected"
RAIN_CLEARED = "rain_cleared"
MORE_RAIN = "more_rain"
LESS_RAIN = "less_rain"
WARMER = "warmer"
COLDER = "colder"
WIND_EXPECTED = "wind_expected"
WIND_CLEARED = "wind_cleared"
EVENT_TYPES = [RAIN_EXPECTED, RAIN_CLEARED, MORE_RAIN, LESS_RAIN, WARMER, COLDER, WIND_EXPECTED, WIND_CLEARED]

Summary = dict[str, float | None]
EventListener = Callable[[str, dict[str, Any]], None]


def watch_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, WATCH_STORAGE_VERSION, f"{DOMAIN}.watches_{entry_id}")


def _within(series: Series | None, start: datetime, end: datetime) -> list[float]:
    return [value for ts, value in series or [] if value is not None and start <= ts < end]


def window_summary(snap: ForecastSnapshot, start: datetime, end: datetime) -> Summary | None:
    """What the run says about a window; None unless every hour of it has a
    temperature (a window further ahead than the run reaches, or one that
    has begun). The hours are told by their start, so a window that begins
    within an hour takes that hour with it; counted in UTC, a day with 23
    or 25 hours is as long as it is."""
    start, end = dt_util.as_utc(start), dt_util.as_utc(end)
    start = start.replace(minute=0, second=0, microsecond=0)
    temperatures = _within(snap.hourly.get("tre200h0"), start, end)
    if len(temperatures) < math.ceil((end - start) / timedelta(hours=1)):
        return None
    rain = _within(snap.hourly.get("rre150h0"), start, end)
    probability = _within(snap.hourly.get("rp0003i0"), start, end)
    gusts = _within(snap.hourly.get("fu3010h1"), start, end)
    sunshine = _within(snap.hourly.get("sre000h0"), start, end)
    return {
        "precipitation": round(sum(rain), 1) if rain else None,
        "precipitation_probability": max(probability) if probability else None,
        "temperature_max": max(temperatures),
        "temperature_min": min(temperatures),
        "gust": max(gusts) if gusts else None,
        "sunshine_hours": round(sum(sunshine) / 60, 1) if sunshine else None,
    }


def changes(before: Summary, after: Summary, gust_threshold: float) -> list[str]:
    """The changes between two summaries of a window that are worth a word."""
    found: list[str] = []
    rain_before, rain_after = before.get("precipitation"), after.get("precipitation")
    if rain_before is not None and rain_after is not None:
        if rain_before < DRY_BELOW and rain_after >= WET_FROM:
            found.append(RAIN_EXPECTED)
        elif rain_before >= WET_FROM and rain_after < DRY_BELOW:
            found.append(RAIN_CLEARED)
        elif rain_before >= WET_FROM and rain_after >= WET_FROM and abs(rain_after - rain_before) >= RAIN_STEP:
            found.append(MORE_RAIN if rain_after > rain_before else LESS_RAIN)
    high_before, high_after = before.get("temperature_max"), after.get("temperature_max")
    if high_before is not None and high_after is not None and abs(high_after - high_before) >= TEMPERATURE_STEP:
        found.append(WARMER if high_after > high_before else COLDER)
    gust_before, gust_after = before.get("gust"), after.get("gust")
    if gust_before is not None and gust_after is not None:
        if gust_before < gust_threshold <= gust_after:
            found.append(WIND_EXPECTED)
        elif gust_after < gust_threshold <= gust_before:
            found.append(WIND_CLEARED)
    return found


@dataclass
class Watch:
    name: str
    start: datetime
    end: datetime
    # the summary the user was last told about, and the one of the run in use
    told: Summary | None = None
    current: Summary | None = None
    last_change: list[str] | None = None
    last_change_at: datetime | None = None

    def as_dict(self) -> dict[str, Any]:
        """For the sensor's attribute and the answer of the action."""
        out: dict[str, Any] = {
            "name": self.name,
            "start": dt_util.as_local(self.start).isoformat(),
            "end": dt_util.as_local(self.end).isoformat(),
            "covered": self.current is not None,
        }
        out.update(self.current or {})
        if self.last_change:
            out["last_change"] = self.last_change
            out["last_change_at"] = dt_util.as_local(self.last_change_at).isoformat() if self.last_change_at else None
        return out


def _summary_in(raw: Any) -> Summary | None:
    if raw is None:
        return None
    return {str(key): None if value is None else float(value) for key, value in dict(raw).items()}


class WatchManager:
    """The watched windows of one entry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, forecast: ForecastCoordinator) -> None:
        self.hass = hass
        self.forecast = forecast
        self.gust_threshold = float(entry.options.get(CONF_GUST_THRESHOLD, entry.data.get(CONF_GUST_THRESHOLD, DEFAULT_GUST_THRESHOLD)))
        self.watches: dict[str, Watch] = {}
        self._store = watch_store(hass, entry.entry_id)
        self._listeners: list[CALLBACK_TYPE] = []
        self._event_listeners: list[EventListener] = []

    # ------------------------------------------------------------- storage

    def _to_store(self) -> dict[str, Any]:
        return {
            "watches": [
                {"name": watch.name, "start": watch.start.timestamp(), "end": watch.end.timestamp(), "told": watch.told}
                for watch in self.watches.values()
            ]
        }

    async def async_load(self) -> None:
        try:
            stored = await self._store.async_load()
            if not isinstance(stored, dict):
                return
            watches = {
                str(raw["name"]): Watch(
                    name=str(raw["name"]),
                    start=datetime.fromtimestamp(float(raw["start"]), tz=UTC),
                    end=datetime.fromtimestamp(float(raw["end"]), tz=UTC),
                    told=_summary_in(raw.get("told")),
                )
                for raw in stored["watches"]
            }
        except Exception as err:  # noqa: BLE001 - a damaged file only costs the windows
            _LOGGER.debug("Stored watched windows not read: %s", err)
            return
        self.watches = watches

    async def async_save(self) -> None:
        await self._store.async_save(self._to_store())

    def _save_later(self) -> None:
        self._store.async_delay_save(self._to_store, _SAVE_DELAY)

    # ----------------------------------------------------------- listeners

    @callback
    def async_add_listener(self, update: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Called whenever the windows or their summaries changed."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def async_add_event_listener(self, listener: EventListener) -> CALLBACK_TYPE:
        """Called with (kind of change, details) for every change of a window."""
        self._event_listeners.append(listener)
        return lambda: self._event_listeners.remove(listener)

    # ------------------------------------------------------------- windows

    @callback
    def async_watch(self, name: str, start: datetime, end: datetime) -> Watch:
        """Watch a window; a window of the same name is replaced."""
        watch = Watch(name=name, start=start, end=end)
        self.watches[name] = watch
        self._evaluate(changed=True)
        return watch

    @callback
    def async_unwatch(self, name: str) -> bool:
        if self.watches.pop(name, None) is None:
            return False
        self._changed()
        return True

    def _changed(self) -> None:
        self._save_later()
        for update in list(self._listeners):
            update()

    @callback
    def async_evaluate(self) -> None:
        """Sum the windows up from the run in use and say what changed."""
        self._evaluate(changed=False)

    def _evaluate(self, changed: bool) -> None:
        now = dt_util.utcnow()
        snap = self.forecast.data
        dirty = changed
        for name in [name for name, watch in self.watches.items() if watch.end <= now]:
            del self.watches[name]
            dirty = True
        for watch in self.watches.values():
            summary = window_summary(snap, watch.start, watch.end) if snap is not None else None
            if summary != watch.current:
                watch.current = summary
                dirty = True
            if summary is None:
                continue
            if watch.told is None:
                watch.told = summary  # the first look: nothing to compare with
                dirty = True
                continue
            found = changes(watch.told, summary, self.gust_threshold)
            if not found:
                continue
            details = self._details(watch, watch.told, summary, snap.run if snap else None)
            watch.told, watch.last_change, watch.last_change_at = summary, found, now
            dirty = True
            for kind in found:
                for listener in list(self._event_listeners):
                    listener(kind, details)
        if dirty:
            self._changed()

    @staticmethod
    def _details(watch: Watch, before: Summary, after: Summary, run: datetime | None) -> dict[str, Any]:
        details: dict[str, Any] = {
            "window": watch.name,
            "start": dt_util.as_local(watch.start).isoformat(),
            "end": dt_util.as_local(watch.end).isoformat(),
            "run": run.isoformat() if run else None,
        }
        details.update(after)
        details.update({f"{key}_before": value for key, value in before.items()})
        return details
