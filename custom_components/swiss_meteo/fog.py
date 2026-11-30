"""Fog and low stratus at the place, read from the stations.

MeteoSwiss measures neither visibility nor the top of the fog. What the
stations do measure tells a good deal, though:

- **Fog** at the station: the air is saturated (98 % humidity or more),
  it has not rained in the last three hours and, by day, the station had
  no sun in the last hour.
- **Low stratus** (Hochnebel): by day the station and its neighbours at
  about the same height had no sun for an hour, while a station higher
  up was in the sun. The grey layer then ends between the two, and that
  span is given as its top.

The neighbours matter: a single station without sun may stand in the
shadow of a mountain under a blue sky. Only when the low stations around
agree is the layer taken for real. Where no neighbour and no higher
station measure sunshine nearby, low stratus is not judged at all. Nor is
a cloud deck whose top lies more than 1500 m above the station called
low stratus: that is an overcast sky.

At night there is no sunshine to go by: low stratus found by day is kept
while the air stays moist and it does not rain, and fog is told by the
saturated air alone. All of it is an estimate from point measurements,
not an observation.

The other stations are read only while the own station is grey by day
(their small 10-minute files, at most every twenty minutes).
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from astral import Observer
from astral.sun import elevation
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import CONF_POINT_LAT, CONF_POINT_LON, DOMAIN, PRECIP_COLUMN
from .coordinator import StationCoordinator
from .ogd import OgdError, Station, StationReading, async_fetch_station_reading, async_fetch_stations, distance_km
from .traffic import Account, metered

_LOGGER = logging.getLogger(__name__)

STATES = ("none", "fog", "low_stratus")
HUMIDITY_COLUMN = "ure200s0"

UPDATE_INTERVAL = timedelta(minutes=20)
# The sunshine of the last hour is judged while the sun stands this high:
# lower, the sunshine sensors hardly respond even under a clear sky.
DAY_ELEVATION = 12.0
NO_SUN_MINUTES = 5.0  # at most this much sunshine in the last hour: grey
SUNNY_MINUTES = 30.0  # at least this much: in the sun
FOG_HUMIDITY = 98.0
STRATUS_MIN_HUMIDITY = 75.0  # the air below low stratus is moist
# Low stratus is a shallow layer: when the first station in the sun stands
# higher above the own one than this, the grey is an ordinary cloud deck.
STRATUS_MAX_DEPTH = 1500.0
# Neighbours: about as high as the own station; rungs: clearly higher.
PEER_HEIGHT = 200.0
PEER_KM = 40.0
PEERS = 2
RUNG_MIN_ABOVE = 250.0
RUNG_STEP = 250.0
RUNG_KM = 50.0
RUNGS = 3
_READING_MAX_AGE = timedelta(minutes=45)


@dataclass
class FogData:
    state: str  # none / fog / low_stratus
    basis: str  # sunshine / humidity / kept
    judged: datetime
    top_min: float | None = None  # the layer ends above this height (m)
    top_max: float | None = None  # and below this one
    stations: list[dict[str, Any]] = field(default_factory=list)  # what was compared


@dataclass
class Neighbour:
    station: Station
    reading: StationReading
    above: bool  # a rung of the ladder (else a neighbour at the same height)

    @property
    def height(self) -> float:
        return self.station.height or 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "station": self.station.abbr,
            "name": self.station.name,
            "height": self.station.height,
            "sunshine_last_hour": self.reading.sun_1h,
            "role": "above" if self.above else "neighbour",
        }


def pick_ladder(home: Station, stations: list[Station]) -> tuple[list[Station], list[Station]]:
    """Candidates around the own station: the nearest ones at about its
    height, and higher ones a step apart from the lowest up. More than
    are needed, since not every station measures sunshine."""
    if home.height is None:
        return [], []
    near = [(distance_km(home.lat, home.lon, s.lat, s.lon), s) for s in stations if s.abbr != home.abbr and s.height is not None]
    peers = [s for km, s in sorted(near, key=lambda item: item[0]) if km <= PEER_KM and abs((s.height or 0.0) - home.height) <= PEER_HEIGHT]
    rungs: list[Station] = []
    for _km, station in sorted((item for item in near if item[0] <= RUNG_KM), key=lambda item: item[1].height or 0.0):
        floor = (rungs[-1].height or 0.0) + RUNG_STEP if rungs else home.height + RUNG_MIN_ABOVE
        if (station.height or 0.0) >= floor:
            rungs.append(station)
    return peers[: PEERS * 2], rungs[: RUNGS * 2]


def judge(home: StationReading, home_height: float | None, others: list[Neighbour], daylight: bool, previous: str | None, now: datetime) -> FogData:
    """Fog, low stratus or neither at the own station (see the module text)."""
    humidity = home.values.get(HUMIDITY_COLUMN)
    raining = bool(home.values.get(PRECIP_COLUMN))
    saturated = humidity is not None and humidity >= FOG_HUMIDITY and not home.rain_3h
    moist = humidity is None or humidity >= STRATUS_MIN_HUMIDITY
    compared = [other.as_dict() for other in others]
    if daylight and home.sun_1h is not None:
        if home.sun_1h > NO_SUN_MINUTES:
            return FogData("none", "sunshine", now)
        fresh = [o for o in others if o.reading.sun_1h is not None and now - o.reading.timestamp <= _READING_MAX_AGE]
        peers = [o for o in fresh if not o.above]
        sunny = sorted((o for o in fresh if o.above and (o.reading.sun_1h or 0.0) >= SUNNY_MINUTES), key=lambda o: o.height)
        peers_grey = bool(peers) and all((o.reading.sun_1h or 0.0) <= NO_SUN_MINUTES for o in peers)
        shallow = home_height is not None and bool(sunny) and sunny[0].height - home_height <= STRATUS_MAX_DEPTH
        if shallow and peers_grey and moist and not raining and home_height is not None:
            top = sunny[0].height
            below = [o.height for o in fresh if o.height < top and (o.reading.sun_1h or 0.0) <= NO_SUN_MINUTES]
            return FogData("fog" if saturated else "low_stratus", "sunshine", now, max([home_height, *below]), top, compared)
        return FogData("fog" if saturated else "none", "humidity" if saturated else "sunshine", now, stations=compared)
    if saturated:
        return FogData("fog", "humidity", now)
    if previous == "low_stratus" and not daylight and moist and not raining:
        return FogData("low_stratus", "kept", now)
    return FogData("none", "humidity", now)


class FogCoordinator(DataUpdateCoordinator[FogData]):
    """Fog and low stratus at the entry's station."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, station: StationCoordinator, account: Account | None = None) -> None:
        super().__init__(hass, _LOGGER, name=f"{DOMAIN} fog", update_interval=UPDATE_INTERVAL, config_entry=entry)
        self._station = station
        self._account = account  # the entry's traffic counter
        self._observer = Observer(float(entry.data[CONF_POINT_LAT]), float(entry.data[CONF_POINT_LON]))
        self._home: Station | None = None
        self._peers: list[Station] | None = None  # None: not chosen yet
        self._rungs: list[Station] = []
        self._settled = False  # the candidates are reduced to those that measure sunshine

    def daylight(self, now: datetime) -> bool:
        return bool(elevation(self._observer, now) >= DAY_ELEVATION)

    async def _async_choose(self) -> None:
        """The stations to compare with, from the station list (read once)."""
        with metered(self._account):
            stations = await async_fetch_stations(async_get_clientsession(self.hass))
        self._home = next((s for s in stations if s.abbr == self._station.station), None)
        self._peers, self._rungs = pick_ladder(self._home, stations) if self._home else ([], [])

    async def _async_read(self, stations: list[Station], above: bool) -> list[Neighbour]:
        session = async_get_clientsession(self.hass)

        async def one(station: Station) -> Neighbour | None:
            try:
                return Neighbour(station, await async_fetch_station_reading(session, station.abbr), above)
            except OgdError as err:
                _LOGGER.debug("Station %s not read for the fog: %s", station.abbr, err)
                return None

        with metered(self._account):
            read = await asyncio.gather(*(one(station) for station in stations))
        return [item for item in read if item is not None]

    async def _async_update_data(self) -> FogData:
        home = self._station.data
        if home is None or not self._station.fresh:
            raise UpdateFailed("the station has no current values", translation_domain=DOMAIN, translation_key="read_failed", translation_placeholders={"error": "no current station values"})
        now = dt_util.utcnow()
        daylight = self.daylight(now)
        previous = self.data.state if self.data else None
        others: list[Neighbour] = []
        grey = daylight and home.sun_1h is not None and home.sun_1h <= NO_SUN_MINUTES
        if grey:
            try:
                if self._peers is None:
                    await self._async_choose()
            except OgdError as err:
                _LOGGER.debug("Station list not read for the fog: %s", err)
            else:
                others = await self._async_read(self._peers or [], False) + await self._async_read(self._rungs, True)
                if not self._settled and others:
                    # keep the stations that measure sunshine, as many as are needed
                    measuring = {o.station.abbr for o in others if o.reading.sun_1h is not None}
                    self._peers = [s for s in self._peers or [] if s.abbr in measuring][:PEERS]
                    self._rungs = [s for s in self._rungs if s.abbr in measuring][:RUNGS]
                    self._settled = True
                    kept = {s.abbr for s in [*self._peers, *self._rungs]}
                    others = [o for o in others if o.station.abbr in kept]
        return judge(home, self._home.height if self._home else None, others, daylight, previous, now)
