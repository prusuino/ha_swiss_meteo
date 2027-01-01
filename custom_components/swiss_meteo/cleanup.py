"""What an entry no longer provides leaves the registries.

A feature switched off in the options (the radar, a station, the warnings,
the hourly values, ...) creates no entities in the next setup. Their rows in
the entity registry would stay for good, shown as "no longer provided".
Here they are removed, and with them the devices left without an entity.

What is still provided is never judged from the registry or from the data
of the moment: every platform hands its entities to Home Assistant through
`recording`, which notes their unique ids, and says with `platform_done`
that its setup ran to its end. Only when every platform said so is anything
removed, and then only the rows of this entry whose unique id was not
handed over. An entity the user disabled is handed over like the others
(Home Assistant does not add it, but it was noted before), so its row stays.

This rests on one rule of the platforms: which entities are created follows
from the options and the subentries alone, never from what a feed answered.
A feed that is not readable creates its entities all the same; they start
unavailable. A platform that ever creates entities by the data must keep
their rows from this cleanup.
"""
from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import Entity

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

_LOGGER = logging.getLogger(__name__)


@dataclass
class Provided:
    """The entities the platforms of an entry handed over in this setup."""

    unique_ids: set[tuple[str, str]] = field(default_factory=set)  # (entity domain, unique id)
    platforms: set[str] = field(default_factory=set)  # those whose setup ran to its end


def recording(entry: ConfigEntry, domain: str, async_add_entities: AddConfigEntryEntitiesCallback) -> AddConfigEntryEntitiesCallback:
    """The callback of a platform, noting the unique ids that pass through it."""
    provided: Provided = entry.runtime_data.provided

    @callback
    def _add(new_entities: Iterable[Entity], update_before_add: bool = False, *, config_subentry_id: str | None = None) -> None:
        entities = list(new_entities)
        for entity in entities:
            if entity.unique_id is not None:
                provided.unique_ids.add((domain, entity.unique_id))
        async_add_entities(entities, update_before_add, config_subentry_id=config_subentry_id)

    return _add


def platform_done(entry: ConfigEntry, domain: str) -> None:
    """A platform handed over everything it provides."""
    provided: Provided = entry.runtime_data.provided
    provided.platforms.add(domain)


@callback
def async_remove_stale(hass: HomeAssistant, entry: ConfigEntry, platforms: Iterable[str]) -> list[str]:
    """Remove the registry rows of the entry that no platform handed over in
    this setup, then the devices of the entry left without an entity.
    Returns the entity ids removed. Nothing is touched unless every platform
    ran to its end."""
    provided: Provided = entry.runtime_data.provided
    wanted = set(platforms)
    missing = wanted - provided.platforms
    if missing:
        _LOGGER.debug("Entry %s: %s not set up to the end, no entity is removed", entry.entry_id[-4:], ", ".join(sorted(missing)))
        return []
    entities = er.async_get(hass)
    removed: list[str] = []
    for row in er.async_entries_for_config_entry(entities, entry.entry_id):
        if row.platform != DOMAIN or row.domain not in wanted:
            continue  # not ours to judge
        if (row.domain, row.unique_id) in provided.unique_ids:
            continue
        entities.async_remove(row.entity_id)
        removed.append(row.entity_id)
    devices = dr.async_get(hass)
    main = (DOMAIN, entry.entry_id)
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        if main in device.identifiers:
            continue
        if er.async_entries_for_device(entities, device.id, include_disabled_entities=True):
            continue
        # the device goes when this entry was its last
        devices.async_update_device(device.id, remove_config_entry_id=entry.entry_id)
    if removed:
        _LOGGER.info("Entry %s: %d entities no longer provided were removed: %s", entry.entry_id[-4:], len(removed), ", ".join(sorted(removed)))
    return removed
