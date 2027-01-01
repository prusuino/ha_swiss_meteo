"""What a switched-off option no longer provides leaves the registries: its
entities and the devices left empty go, everything else stays as it was, a
setup that did not run to its end removes nothing, and two entries do not
touch each other."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_component

from custom_components.swiss_meteo.cleanup import Provided, async_remove_stale
from custom_components.swiss_meteo.const import DOMAIN
from custom_components.swiss_meteo.meteoalarm import WARNINGS_URL
from custom_components.swiss_meteo.ogd import OgdError
from custom_components.swiss_meteo.pollen import pollen_now_url
from custom_components.swiss_meteo.radar import frame_url

from .conftest import ENTRY_DATA, ENTRY_ID, find_device
from .fakes import FakeResponse
from .feeds import EVERYTHING, entity, feeds
from .test_airing import AFTER as BATH_HUMIDITY
from .test_airing import BATH, COOLS, DRIES, room_air
from .test_follow import ACTIVE as ANNA_ACTIVE
from .test_follow import ANNA, APPROACHING, ETA, anna_is
from .test_follow import LEVEL as ANNA_LEVEL
from .test_config_flow import BERN
from .test_open_meteo import FETCH as OPEN_METEO
from .test_open_meteo import make_data
from .test_places import ACTIVE as BERN_ACTIVE
from .test_places import BERN_PLACE, PAYLOAD
from .test_places import LEVEL as BERN_LEVEL
from .test_radar import T
from .warnfeed import warning_routes

OUTSIDE = "sensor.outside"
# Every feature on: both stations, pollen, warnings, radar, Open-Meteo, the
# extended hours, the user's own thermometer, a room, a person and a place.
FULL: dict[str, Any] = {**EVERYTHING, "precip_station": "WAG", "open_meteo": True, "extended": True}
OPTIONS: dict[str, Any] = {"own_temperature": OUTSIDE}
SECOND_ID = "swissmeteotest0002"

ROOM_DEVICE = f"{ENTRY_ID}_{BATH['subentry_id']}"
PERSON_DEVICE = f"{ENTRY_ID}_{ANNA['subentry_id']}"
PLACE_DEVICE = f"{ENTRY_ID}_{BERN_PLACE['subentry_id']}"
OPEN_METEO_DEVICE = f"{ENTRY_ID}_open_meteo"

RADAR = [
    entity("sensor", "radar_rain_rate"),
    entity("sensor", "radar_rain_distance"),
    entity("sensor", "radar_rain_eta"),
    entity("binary_sensor", "raining"),
    entity("image", "radar"),
    ETA,
    APPROACHING,
]
WARNINGS = [entity("sensor", "warning_level"), entity("binary_sensor", "warning_active"), BERN_LEVEL, BERN_ACTIVE, ANNA_LEVEL, ANNA_ACTIVE]
STATION = [
    entity("sensor", "temperature"),
    entity("sensor", "temperature_5cm"),  # off by default: its disabled row goes as well
    entity("sensor", "apparent_temperature"),
    entity("sensor", "station_time"),
    entity("sensor", "fog"),
    entity("sensor", "measured_max_today"),
    DRIES,
    COOLS,
    BATH_HUMIDITY,
]
HOURLY = [
    entity("binary_sensor", "rain_expected"),
    entity("binary_sensor", "local_frost_tonight"),
    entity("sensor", "watched_windows"),
    entity("event", "forecast_change"),
    entity("sensor", "zero_degree_level"),
]
ALWAYS = [entity("weather"), entity("sensor", "forecast_run"), entity("sensor", "today_mean")]

# name -> (options that switch it off, entities that go, entities that stay)
SWITCHES: dict[str, tuple[dict[str, Any], list[str], list[str]]] = {
    "radar": ({"radar": False}, RADAR, WARNINGS + STATION + HOURLY),
    "warnings": ({"warnings": False}, WARNINGS, RADAR + STATION + HOURLY),
    "station": (
        {"station": "", "station_name": ""},
        STATION,
        # the rain gauge goes on measuring under the same entity
        RADAR + WARNINGS + HOURLY + [entity("sensor", "precipitation"), entity("sensor", "measured_precipitation_today")],
    ),
    # the weather station measures the rain instead, under the same entity: nothing goes
    "precipitation station": ({"precip_station": "", "precip_station_name": ""}, [], RADAR + WARNINGS + STATION + HOURLY + [entity("sensor", "precipitation")]),
    "both stations": (
        {"station": "", "station_name": "", "precip_station": "", "precip_station_name": ""},
        STATION + [entity("sensor", "precipitation"), entity("sensor", "measured_precipitation_today")],
        RADAR + WARNINGS + HOURLY,
    ),
    "pollen station": ({"pollen_station": "", "pollen_station_name": ""}, [entity("sensor", "pollen_birch"), entity("sensor", "pollen_level")], RADAR + WARNINGS + STATION + HOURLY),
    "hourly": ({"hourly": False}, HOURLY + [entity("sensor", "local_temperature")], RADAR + WARNINGS + STATION),
    "extended": ({"extended": False}, [entity("sensor", "zero_degree_level"), entity("sensor", "cloud_cover")], RADAR + WARNINGS + STATION + HOURLY[:-1]),
    "open-meteo": ({"open_meteo": False}, [entity("sensor", "air_quality_index")], RADAR + WARNINGS + STATION + HOURLY),
    "own temperature": (
        {"own_temperature": ""},
        [entity("binary_sensor", "local_frost_tonight"), entity("sensor", "local_temperature")],
        RADAR + WARNINGS + STATION + [entity("binary_sensor", "rain_expected")],
    ),
}


def full_entry(hass: HomeAssistant, options: dict[str, Any] | None = None, entry_id: str = ENTRY_ID, subentries: bool = True) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        entry_id=entry_id,
        unique_id="2-800100" if entry_id == ENTRY_ID else "2-800200",
        title="8001 Zürich",
        data={**ENTRY_DATA, **FULL},
        options=OPTIONS if options is None else options,
        subentries_data=[BATH, ANNA, BERN_PLACE] if subentries else [],
    )
    entry.add_to_hass(hass)
    return entry


@contextmanager
def everything(routes: dict[str, Any] | None = None, reading: Any = None) -> Iterator[None]:
    """Every feed answers from memory; `routes` and `reading` make some fail."""
    with feeds({**warning_routes(PAYLOAD), **(routes or {})}, reading), patch(OPEN_METEO, return_value=make_data()):
        yield


@pytest.fixture
def ready(hass: HomeAssistant, enable_custom_integrations, swiss_now, fake_forecast) -> None:
    """What the entry needs around it: the room's air, the person, the thermometer."""
    mock_component(hass, "recorder")
    room_air(hass)
    anna_is(hass, (BERN.lat, BERN.lon))
    hass.states.async_set(OUTSIDE, "4.0", {"unit_of_measurement": "°C", "device_class": "temperature"})


async def settle(hass: HomeAssistant) -> None:
    await hass.async_block_till_done(wait_background_tasks=True)


async def load(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)


async def set_options(hass: HomeAssistant, entry: MockConfigEntry, **changes: Any) -> None:
    """What the Configure dialog does: new options, and the entry reloads."""
    hass.config_entries.async_update_entry(entry, options={**OPTIONS, **changes})
    await settle(hass)
    assert entry.state is ConfigEntryState.LOADED


def rows(hass: HomeAssistant, entry_id: str = ENTRY_ID) -> dict[str, str]:
    """The registry rows of an entry: entity id -> the id of the row, which
    is a new one when a row was removed and created again."""
    return {row.entity_id: row.id for row in er.async_entries_for_config_entry(er.async_get(hass), entry_id)}


# --- every switch --------------------------------------------------------------


@pytest.mark.parametrize("switch", list(SWITCHES))
async def test_switching_off_removes_its_entities_and_nothing_else(hass: HomeAssistant, ready: None, switch: str) -> None:
    off, gone, kept = SWITCHES[switch]
    entry = full_entry(hass)
    with everything():
        await load(hass, entry)
        before = rows(hass)
        await set_options(hass, entry, **off)
        after = rows(hass)
        await set_options(hass, entry)
        back = rows(hass)
        # what an installation that never had the feature looks like
        await hass.config_entries.async_remove(entry.entry_id)
        await settle(hass)
        assert rows(hass) == {}
        await load(hass, full_entry(hass, {**OPTIONS, **off}))
        never = rows(hass)

    for entity_id in ALWAYS + gone + kept:
        assert entity_id in before, entity_id
    for entity_id in gone:
        assert entity_id not in after, entity_id
    for entity_id in ALWAYS + kept:
        assert entity_id in after, entity_id
    # exactly the entities of the feature went ...
    assert set(after) == set(never)
    # ... and the others are the rows they were
    assert after.items() <= before.items()
    # switched on again, everything is back
    assert set(back) == set(before)
    assert after.items() <= back.items()


async def test_nothing_is_left_behind_that_no_platform_provides(hass: HomeAssistant, ready: None, all_entities_enabled) -> None:
    """With every entity enabled, each row of the registry has its state,
    before and after a feature went."""
    entry = full_entry(hass)
    with everything():
        await load(hass, entry)
        assert all(hass.states.get(entity_id) is not None for entity_id in rows(hass))
        await set_options(hass, entry, radar=False, warnings=False, hourly=False, station="", pollen_station="", open_meteo=False)
        assert all(hass.states.get(entity_id) is not None for entity_id in rows(hass))
        assert entity("sensor", "precipitation") in rows(hass)


# --- devices ---------------------------------------------------------------------


async def test_devices_left_without_an_entity_go_and_come_back(hass: HomeAssistant, ready: None) -> None:
    entry = full_entry(hass)
    with everything():
        await load(hass, entry)
        for identifier in (ENTRY_ID, ROOM_DEVICE, PERSON_DEVICE, PLACE_DEVICE, OPEN_METEO_DEVICE):
            assert find_device(hass, identifier) is not None, identifier

        # the room is told from the station: without it, it has no entity
        await set_options(hass, entry, station="", station_name="")
        assert find_device(hass, ROOM_DEVICE) is None
        for identifier in (ENTRY_ID, PERSON_DEVICE, PLACE_DEVICE, OPEN_METEO_DEVICE):
            assert find_device(hass, identifier) is not None, identifier

        # the person keeps its device while the radar tells something about it
        await set_options(hass, entry, warnings=False)
        assert find_device(hass, PLACE_DEVICE) is None
        assert find_device(hass, PERSON_DEVICE) is not None and find_device(hass, ROOM_DEVICE) is not None
        await set_options(hass, entry, warnings=False, radar=False, open_meteo=False)
        for identifier in (PLACE_DEVICE, PERSON_DEVICE, OPEN_METEO_DEVICE):
            assert find_device(hass, identifier) is None, identifier
        assert find_device(hass, ENTRY_ID) is not None and find_device(hass, ROOM_DEVICE) is not None

        await set_options(hass, entry)
        for identifier in (ENTRY_ID, ROOM_DEVICE, PERSON_DEVICE, PLACE_DEVICE, OPEN_METEO_DEVICE):
            assert find_device(hass, identifier) is not None, identifier


async def test_a_device_with_an_entity_of_somebody_else_stays(hass: HomeAssistant, ready: None) -> None:
    entry = full_entry(hass)
    with everything():
        await load(hass, entry)
        device = find_device(hass, OPEN_METEO_DEVICE)
        assert device is not None
        # a helper the user hung onto the device
        er.async_get(hass).async_get_or_create("sensor", "other", "helper-1", device_id=device.id)
        # the radar goes; the Open-Meteo device keeps its own entities and the helper
        await set_options(hass, entry, radar=False)
        assert find_device(hass, OPEN_METEO_DEVICE) is not None
        assert er.async_get(hass).async_get_entity_id("sensor", "other", "helper-1") is not None


# --- subentries ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("subentry", "gone", "device"),
    [(BATH, [DRIES, COOLS, BATH_HUMIDITY], ROOM_DEVICE), (ANNA, [ANNA_LEVEL, ANNA_ACTIVE, ETA, APPROACHING], PERSON_DEVICE), (BERN_PLACE, [BERN_LEVEL, BERN_ACTIVE], PLACE_DEVICE)],
    ids=["room", "person", "place"],
)
async def test_a_removed_subentry_takes_only_its_own_entities(hass: HomeAssistant, ready: None, subentry: dict[str, Any], gone: list[str], device: str) -> None:
    entry = full_entry(hass)
    with everything():
        await load(hass, entry)
        before = rows(hass)
        hass.config_entries.async_remove_subentry(entry, subentry["subentry_id"])
        await settle(hass)
        after = rows(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert set(before) - set(after) == set(gone)
    assert after.items() <= before.items()
    assert find_device(hass, device) is None
    for identifier in {ENTRY_ID, ROOM_DEVICE, PERSON_DEVICE, PLACE_DEVICE, OPEN_METEO_DEVICE} - {device}:
        assert find_device(hass, identifier) is not None, identifier


# --- a setup that did not run to its end removes nothing -------------------------------


async def test_a_platform_that_failed_removes_nothing(hass: HomeAssistant, ready: None, caplog: pytest.LogCaptureFixture) -> None:
    """The sensors could not be set up while the radar was switched off: no
    row goes, not the radar's either. The next setup that runs through
    removes them."""
    entry = full_entry(hass)
    with everything():
        await load(hass, entry)
        before = rows(hass)
        with patch("custom_components.swiss_meteo.sensor.TrafficSensor", side_effect=RuntimeError("boom")):
            hass.config_entries.async_update_entry(entry, options={**OPTIONS, "radar": False})
            await settle(hass)
        assert "Error while setting up swiss_meteo platform for sensor" in caplog.text
        assert rows(hass) == before
        assert entry.runtime_data.provided.platforms == {"weather", "binary_sensor", "image", "calendar", "event"}

        await hass.config_entries.async_reload(entry.entry_id)
        await settle(hass)
        after = rows(hass)
    assert set(before) - set(after) == set(RADAR) | {entity("binary_sensor", "rain_approaching")}
    assert after.items() <= before.items()


async def test_a_forecast_that_cannot_be_read_removes_nothing(hass: HomeAssistant, ready: None) -> None:
    entry = full_entry(hass)
    with everything():
        await load(hass, entry)
        before = rows(hass)
        with patch("custom_components.swiss_meteo.ForecastCoordinator.async_config_entry_first_refresh", side_effect=ConfigEntryNotReady("no run")):
            hass.config_entries.async_update_entry(entry, options={**OPTIONS, "radar": False, "warnings": False})
            await settle(hass)
            assert entry.state is ConfigEntryState.SETUP_RETRY
        assert rows(hass) == before
        # the entry comes up again: now the two features are gone
        await hass.config_entries.async_reload(entry.entry_id)
        await settle(hass)
        assert entry.state is ConfigEntryState.LOADED
        after = rows(hass)
    assert set(before) - set(after) == set(RADAR) | set(WARNINGS) | {entity("binary_sensor", "rain_approaching")}


async def test_feeds_that_cannot_be_read_remove_nothing(hass: HomeAssistant, ready: None) -> None:
    """The entities follow from the options, not from what a feed answered:
    with every feed down they are all there, unavailable."""
    entry = full_entry(hass)
    with everything():
        await load(hass, entry)
        before = rows(hass)
        assert await hass.config_entries.async_unload(entry.entry_id)
        await settle(hass)
    down = {
        pollen_now_url("PZH"): FakeResponse(503),
        WARNINGS_URL: FakeResponse(503),
        frame_url(T): FakeResponse(503),
        frame_url(T - timedelta(minutes=5)): FakeResponse(503),
    }
    with (
        feeds(down, OgdError("station file of SMA has no rows"), OgdError("station file of WAG has no rows")),
        patch(OPEN_METEO, side_effect=OgdError("no answer")),
    ):
        await load(hass, entry)
        assert hass.states.get(entity("sensor", "temperature")).state == "unavailable"
        assert hass.states.get(entity("binary_sensor", "raining")).state == "unavailable"
        assert rows(hass) == before


def test_no_row_goes_while_a_platform_is_missing(hass: HomeAssistant) -> None:
    entry = full_entry(hass, subentries=False)
    entry.runtime_data = type("Data", (), {"provided": Provided(platforms={"sensor"})})()
    registry = er.async_get(hass)
    stale = registry.async_get_or_create("sensor", DOMAIN, f"{ENTRY_ID}_gone", config_entry=entry)
    assert async_remove_stale(hass, entry, ["sensor", "weather"]) == []
    assert registry.async_get(stale.entity_id) is not None
    assert async_remove_stale(hass, entry, ["sensor"]) == [stale.entity_id]
    assert registry.async_get(stale.entity_id) is None


def test_rows_of_other_integrations_and_domains_are_not_judged(hass: HomeAssistant) -> None:
    entry = full_entry(hass, subentries=False)
    entry.runtime_data = type("Data", (), {"provided": Provided(unique_ids={("sensor", "a")}, platforms={"sensor"})})()
    registry = er.async_get(hass)
    ours = registry.async_get_or_create("sensor", DOMAIN, "a", config_entry=entry)
    # the same unique id in another entity domain is another entity
    twin = registry.async_get_or_create("binary_sensor", DOMAIN, "a", config_entry=entry)
    foreign = registry.async_get_or_create("sensor", "other", "b", config_entry=entry)
    assert async_remove_stale(hass, entry, ["sensor"]) == []
    assert async_remove_stale(hass, entry, ["sensor", "binary_sensor"]) == []  # binary_sensor did not say it is done
    entry.runtime_data.provided.platforms.add("binary_sensor")
    assert async_remove_stale(hass, entry, ["sensor", "binary_sensor"]) == [twin.entity_id]
    assert registry.async_get(ours.entity_id) is not None and registry.async_get(foreign.entity_id) is not None


# --- disabled entities -------------------------------------------------------------


async def test_a_disabled_entity_of_an_active_feature_stays(hass: HomeAssistant, ready: None) -> None:
    registry = er.async_get(hass)
    entry = full_entry(hass)
    rate, soil = entity("sensor", "radar_rain_rate"), entity("sensor", "temperature_5cm")
    with everything():
        await load(hass, entry)
        # off by default, and one the user switched off
        assert registry.async_get(soil).disabled_by is er.RegistryEntryDisabler.INTEGRATION
        registry.async_update_entity(rate, disabled_by=er.RegistryEntryDisabler.USER)
        await settle(hass)
        before = rows(hass)

        await hass.config_entries.async_reload(entry.entry_id)
        await settle(hass)
        assert rows(hass) == before
        assert hass.states.get(rate) is None and hass.states.get(soil) is None
        assert registry.async_get(rate).disabled_by is er.RegistryEntryDisabler.USER

        # another feature goes: the two disabled rows are not its entities
        await set_options(hass, entry, warnings=False)
        assert registry.async_get(rate) is not None and registry.async_get(soil) is not None
        # their own feature goes: so do they
        await set_options(hass, entry, radar=False, station="")
        assert registry.async_get(rate) is None and registry.async_get(soil) is None


# --- two entries -------------------------------------------------------------------


async def test_two_entries_do_not_touch_each_other(hass: HomeAssistant, ready: None) -> None:
    first = full_entry(hass)
    second = full_entry(hass, entry_id=SECOND_ID, subentries=False)
    with everything():
        await load(hass, first)  # sets the other entry of the integration up as well
        assert second.state is ConfigEntryState.LOADED
        one, two = rows(hass), rows(hass, SECOND_ID)
        assert "sensor.swiss_meteo_0002_radar_rain_rate" in two and "image.swiss_meteo_0002_radar" in two

        device = find_device(hass, OPEN_METEO_DEVICE)
        assert device is not None
        modelled = {row.entity_id for row in er.async_entries_for_device(er.async_get(hass), device.id, include_disabled_entities=True)}
        assert entity("sensor", "air_quality_index") in modelled

        await set_options(hass, first, radar=False, open_meteo=False)
        assert entity("sensor", "radar_rain_rate") not in rows(hass)
        assert rows(hass, SECOND_ID) == two
        devices = dr.async_entries_for_config_entry(dr.async_get(hass), SECOND_ID)
        assert any((DOMAIN, f"{SECOND_ID}_open_meteo") in device.identifiers for device in devices)

        hass.config_entries.async_update_entry(second, options={**OPTIONS, "warnings": False})
        await settle(hass)
        assert "sensor.swiss_meteo_0002_warning_level" not in rows(hass, SECOND_ID)
        assert "sensor.swiss_meteo_0002_radar_rain_rate" in rows(hass, SECOND_ID)
        assert set(rows(hass)) == set(one) - set(RADAR) - {entity("binary_sensor", "rain_approaching")} - modelled
