"""Weather where a person is: the rain on the radar and the official
warnings, told for the place a person (or a device tracker) is at, and
moving with them.

Nothing more is read for this. The radar composite covers the whole
country and is read anyway; the list of warnings is the whole country's
too, and only an alert that covers the person's place and was not read
yet is read in addition. The position never leaves Home Assistant: it is
tested against files that were fetched without it.

The position is the one of the entity (its latitude and longitude). A
person who is at home without coordinates, as a tracker of the router
tells it, counts as being at the home of the instance."""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_LATITUDE, ATTR_LONGITUDE, STATE_HOME
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.helpers.event import async_call_later, async_track_state_change_event

from .const import CONF_PERSON, DOMAIN, SUBENTRY_PERSON

if TYPE_CHECKING:
    from .meteoalarm import WarningsCoordinator
    from .radar import RadarCoordinator

_LOGGER = logging.getLogger(__name__)

# A move shorter than this is not followed: the radar's cells are a
# kilometre wide, and a phone at rest wanders by some dozen metres.
MOVE_MIN_KM = 0.5
# Moves are gathered for this long before the rain and the warnings are
# judged anew, so a phone that reports twice in a row costs one look.
SETTLE_SECONDS = 5.0


@dataclass(frozen=True)
class Follower:
    """A person the weather is told for."""

    key: str  # the id of its subentry
    name: str
    entity_id: str


def followers(entry: ConfigEntry) -> list[Follower]:
    """The persons of an entry, in the order they were added."""
    found: list[Follower] = []
    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_PERSON:
            continue
        entity_id = str(subentry.data.get(CONF_PERSON) or "")
        if entity_id:
            found.append(Follower(subentry.subentry_id, subentry.title, entity_id))
    return found


def distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Distance between two (latitude, longitude) points, good to a few
    metres over the distances that matter here."""
    lat = math.radians((a[0] + b[0]) / 2)
    return math.hypot((a[0] - b[0]) * 111.2, (a[1] - b[1]) * 111.2 * math.cos(lat))


def position_of(hass: HomeAssistant, state: State | None) -> tuple[float, float] | None:
    """Where the entity is; None when it does not say."""
    if state is None:
        return None
    try:
        return float(state.attributes[ATTR_LATITUDE]), float(state.attributes[ATTR_LONGITUDE])
    except (KeyError, TypeError, ValueError):
        pass
    if state.state == STATE_HOME:
        return hass.config.latitude, hass.config.longitude
    return None


class FollowManager:
    """Keeps the positions of the entry's persons and hands them to the
    radar and the warnings, which judge them like the entry's own point."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        radar: RadarCoordinator | None,
        warnings: WarningsCoordinator | None,
    ) -> None:
        self.hass = hass
        self.followers = followers(entry)
        self._radar = radar
        self._warnings = warnings
        self._positions: dict[str, tuple[float, float] | None] = {}
        self._settle: CALLBACK_TYPE | None = None

    def position(self, key: str) -> tuple[float, float] | None:
        return self._positions.get(key)

    @callback
    def _place(self, follower: Follower, position: tuple[float, float] | None) -> bool:
        """Note where a person is; True when that is news to the feeds."""
        known = follower.key in self._positions
        before = self._positions.get(follower.key)
        if known and (position == before or (position is not None and before is not None and distance_km(position, before) < MOVE_MIN_KM)):
            return False
        self._positions[follower.key] = position
        if self._radar is not None:
            self._radar.async_move_spot(follower.key, position)
        if self._warnings is not None:
            self._warnings.async_move_spot(follower.key, position)
        return True

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Take the positions as they are and follow them; returns what
        ends the following."""
        by_entity: dict[str, list[Follower]] = {}
        for follower in self.followers:
            by_entity.setdefault(follower.entity_id, []).append(follower)
            self._place(follower, position_of(self.hass, self.hass.states.get(follower.entity_id)))

        @callback
        def _changed(event: Event[EventStateChangedData]) -> None:
            position = position_of(self.hass, event.data["new_state"])
            moved = [self._place(follower, position) for follower in by_entity.get(event.data["entity_id"], [])]
            if any(moved) and self._settle is None:
                self._settle = async_call_later(self.hass, SETTLE_SECONDS, self._async_settled)

        unsubscribe = async_track_state_change_event(self.hass, list(by_entity), _changed) if by_entity else None

        @callback
        def _stop() -> None:
            if unsubscribe is not None:
                unsubscribe()
            if self._settle is not None:
                self._settle()
                self._settle = None

        return _stop

    async def _async_settled(self, _now: Any) -> None:
        self._settle = None
        await self.async_judge()

    async def async_judge(self) -> None:
        """Have the rain and the warnings told for where the persons are
        now, from what the feeds hold."""
        for feed in (self._radar, self._warnings):
            if feed is None:
                continue
            try:
                await feed.async_spots_moved()
            except Exception:  # the next regular read tells it
                _LOGGER.debug("%s: a moved person was not judged", DOMAIN, exc_info=True)
