"""Weather where a person is: the positions of the entry's persons, what
the radar and the warnings tell for them, the entities a person gets and
the dialog that adds one."""
from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed, mock_component

from custom_components.swiss_meteo.const import DOMAIN, MAX_PERSONS, SUBENTRY_PERSON
from custom_components.swiss_meteo.diagnostics import async_get_config_entry_diagnostics
from custom_components.swiss_meteo.follow import Follower, distance_km, followers, position_of
from custom_components.swiss_meteo.meteoalarm import WarningsCoordinator
from custom_components.swiss_meteo.radar import RadarCoordinator

from .conftest import ENTRY_DATA, ENTRY_ID, find_device
from .fakes import FakeResponse, FakeSession
from .feeds import EVERYTHING, feeds
from .test_config_flow import BERN
from .test_meteoalarm import LATER, alert, info
from .warnfeed import warning_routes

# Bern lies in this area, Zürich (the entry's point) does not.
BERN_AREA = "46.5,7.0 46.5,8.0 47.2,8.0 47.2,7.0 46.5,7.0"
ORANGE_IN_BERN = info(level="3; orange; Severe", kind="3; Thunderstorm", polygon=BERN_AREA, headline="Severe thunderstorms")
PAYLOAD = {"warnings": [alert("zurich"), alert("bern", ORANGE_IN_BERN), alert("later", LATER)]}

PERSON = "person.anna"
ANNA: dict[str, Any] = {
    "subentry_id": "personanna0001",
    "subentry_type": SUBENTRY_PERSON,
    "title": "Anna",
    "unique_id": PERSON,
    "data": {"entity": PERSON},
}
ZURICH = (47.3769, 8.5417)
LEVEL = "sensor.swiss_meteo_0001_anna_warning_level"
ACTIVE = "binary_sensor.swiss_meteo_0001_anna_warning_active"
ETA = "sensor.swiss_meteo_0001_anna_radar_rain_eta"
APPROACHING = "binary_sensor.swiss_meteo_0001_anna_rain_approaching"


def make_entry(hass: HomeAssistant, *subentries: dict[str, Any], **data: Any) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        entry_id=ENTRY_ID,
        unique_id="2-800100",
        title="8001 Zürich",
        data={**ENTRY_DATA, **EVERYTHING, **data},
        subentries_data=list(subentries),
    )
    entry.add_to_hass(hass)
    return entry


def anna_is(hass: HomeAssistant, where: tuple[float, float] | None, state: str = "not_home") -> None:
    attributes = {"friendly_name": "Anna"}
    if where is not None:
        attributes |= {"latitude": where[0], "longitude": where[1]}
    hass.states.async_set(PERSON, state, attributes)


def requests(session: FakeSession) -> list[str]:
    return [url.rsplit("/", 1)[-1] for _method, url, _headers in session.calls]


async def settle(hass: HomeAssistant, freezer) -> None:
    """Let the moves be gathered and judged."""
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=6))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.fixture
async def loaded(hass: HomeAssistant, enable_custom_integrations, swiss_now, fake_forecast):
    """The entry in Zürich following Anna, who is in Bern."""
    mock_component(hass, "recorder")
    anna_is(hass, (BERN.lat, BERN.lon))
    entry = make_entry(hass, ANNA)
    with feeds(warning_routes(PAYLOAD)) as session:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        yield entry, session


# --- positions -------------------------------------------------------------------


def test_persons_of_an_entry(hass: HomeAssistant) -> None:
    empty = {**ANNA, "subentry_id": "empty", "unique_id": "x", "data": {}}
    other = {**ANNA, "subentry_id": "other", "unique_id": "y", "subentry_type": "place"}
    entry = make_entry(hass, ANNA, empty, other)
    assert followers(entry) == [Follower("personanna0001", "Anna", PERSON)]


def test_where_an_entity_is(hass: HomeAssistant) -> None:
    hass.config.latitude, hass.config.longitude = 47.0, 8.0
    assert position_of(hass, None) is None
    assert position_of(hass, State(PERSON, "not_home", {"latitude": 46.9, "longitude": "7.4"})) == (46.9, 7.4)
    # at home by the router: the home of the instance
    assert position_of(hass, State(PERSON, "home")) == (47.0, 8.0)
    assert position_of(hass, State(PERSON, "home", {"latitude": 46.9, "longitude": 7.4})) == (46.9, 7.4)
    assert position_of(hass, State(PERSON, "not_home")) is None
    assert position_of(hass, State(PERSON, "unknown", {"latitude": None, "longitude": None})) is None
    assert position_of(hass, State(PERSON, "not_home", {"latitude": "north", "longitude": 7.4})) is None


def test_distances() -> None:
    assert distance_km(ZURICH, ZURICH) == 0.0
    assert distance_km(ZURICH, (BERN.lat, BERN.lon)) == pytest.approx(95.5, abs=1.0)
    assert distance_km((47.0, 8.0), (47.0, 8.005)) == pytest.approx(0.38, abs=0.01)


# --- entities --------------------------------------------------------------------


async def test_a_person_has_a_device_with_four_entities(hass: HomeAssistant, loaded) -> None:
    entry, session = loaded
    # the warning of Bern, not the one of the entry's point
    assert hass.states.get(LEVEL).state == "orange"
    assert hass.states.get(ACTIVE).state == "on"
    assert hass.states.get(LEVEL).attributes["type"] == "thunderstorm"
    assert hass.states.get(ACTIVE).attributes["active_types"] == {"thunderstorm": "orange"}
    assert hass.states.get("sensor.swiss_meteo_0001_warning_level").state == "yellow"
    # the rain of the frame is at Zürich, 95 km away
    assert hass.states.get(ETA).state == "unknown"
    assert hass.states.get(APPROACHING).state == "off"
    assert hass.states.get(APPROACHING).attributes["raining"] is False
    assert hass.states.get("binary_sensor.swiss_meteo_0001_rain_approaching").state == "on"

    registry = er.async_get(hass)
    device = find_device(hass, f"{ENTRY_ID}_personanna0001")
    assert device is not None and device.name == "Weather with Anna"
    for entity_id, key in ((LEVEL, "warning_level"), (ACTIVE, "warning_active"), (ETA, "radar_rain_eta"), (APPROACHING, "rain_approaching")):
        item = registry.async_get(entity_id)
        assert item.unique_id == f"{ENTRY_ID}_personanna0001_{key}"
        assert item.device_id == device.id
        assert item.config_subentry_id == "personanna0001"
    # nobody's position is told by the entities
    for entity_id in (LEVEL, ACTIVE, ETA, APPROACHING):
        assert "latitude" not in hass.states.get(entity_id).attributes
    # the alert of Bern was read for her, once
    assert requests(session).count("uuid-bern") == 1


async def test_the_weather_moves_with_the_person(hass: HomeAssistant, loaded, freezer) -> None:
    entry, session = loaded
    before = list(session.calls)
    anna_is(hass, ZURICH)
    await settle(hass, freezer)
    assert hass.states.get(LEVEL).state == "yellow"
    assert hass.states.get(LEVEL).attributes["type"] == "wind"
    assert hass.states.get(ETA).state == "0"
    assert hass.states.get(APPROACHING).state == "on"
    assert hass.states.get(APPROACHING).attributes["rain_rate"] == 1.5
    # nothing was read for the move: the frames and the alerts were held
    assert session.calls == before
    # the list of warnings is as old as it was
    assert entry.runtime_data.warnings.data.places["personanna0001"].fetched == entry.runtime_data.warnings.data.fetched


async def test_a_step_aside_is_not_a_move(hass: HomeAssistant, loaded, freezer) -> None:
    entry, _session = loaded
    follow = entry.runtime_data.follow
    anna_is(hass, (BERN.lat + 0.001, BERN.lon))
    await hass.async_block_till_done()
    assert follow.position("personanna0001") == (BERN.lat, BERN.lon)
    assert follow._settle is None


async def test_a_person_nobody_can_place_is_unknown(hass: HomeAssistant, loaded, freezer) -> None:
    anna_is(hass, None)
    await settle(hass, freezer)
    for entity_id in (LEVEL, ACTIVE, ETA, APPROACHING):
        assert hass.states.get(entity_id).state == "unknown"
    # and found again, at home without coordinates: the home of the instance
    hass.config.latitude, hass.config.longitude = ZURICH
    anna_is(hass, None, "home")
    await settle(hass, freezer)
    assert hass.states.get(LEVEL).state == "yellow"
    assert hass.states.get(ETA).state == "0"


async def test_abroad_there_is_no_radar_and_no_warning(hass: HomeAssistant, loaded, freezer) -> None:
    anna_is(hass, (52.52, 13.40))
    await settle(hass, freezer)
    assert hass.states.get(ETA).state == "unknown"
    assert hass.states.get(APPROACHING).state == "unknown"
    assert hass.states.get(LEVEL).state == "none"


async def test_the_next_frame_is_judged_for_the_person_too(hass: HomeAssistant, loaded, freezer) -> None:
    entry, _session = loaded
    radar = entry.runtime_data.radar
    assert radar.spots["personanna0001"].raining is False
    assert len(radar._fields) == 2  # the two newest whole fields, not the two hours of the loop
    radar.async_move_spot("personanna0001", ZURICH)
    radar.async_move_spot("somebody else", ZURICH)  # not a person of the entry
    await radar.async_refresh()
    assert radar.spots["personanna0001"].raining is True
    assert set(radar.spots) == {"personanna0001"}


async def test_an_entry_without_persons_keeps_no_whole_field(hass: HomeAssistant, enable_custom_integrations, swiss_now, fake_forecast) -> None:
    mock_component(hass, "recorder")
    entry = make_entry(hass)
    with feeds(warning_routes(PAYLOAD)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.follow is None
    assert entry.runtime_data.radar._fields == [] and entry.runtime_data.radar.spots == {}
    assert entry.runtime_data.warnings.data.places == {}
    await entry.runtime_data.radar.async_spots_moved()
    await entry.runtime_data.warnings.async_spots_moved()


async def test_only_the_warnings_or_only_the_radar(hass: HomeAssistant, enable_custom_integrations, swiss_now, fake_forecast) -> None:
    mock_component(hass, "recorder")
    anna_is(hass, (BERN.lat, BERN.lon))
    entry = make_entry(hass, ANNA, radar=False)
    with feeds(warning_routes(PAYLOAD)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(LEVEL).state == "orange"
    assert hass.states.get(ETA) is None and hass.states.get(APPROACHING) is None


async def test_diagnostics_count_the_persons_and_name_none(hass: HomeAssistant, loaded) -> None:
    entry, _session = loaded
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["persons"] == {"count": 1, "located": 1, "radar": 1, "warnings_matching": [1]}
    assert diagnostics["warnings"]["places"] == 0 and diagnostics["warnings"]["places_matching"] == []
    assert "anna" not in str(diagnostics).lower()
    assert str(BERN.lat) not in str(diagnostics)


# --- the dialog --------------------------------------------------------------------


async def start(hass: HomeAssistant, entry: MockConfigEntry) -> Any:
    if "recorder" not in hass.config.components:
        mock_component(hass, "recorder")
    return await hass.config_entries.subentries.async_init((entry.entry_id, SUBENTRY_PERSON), context={"source": config_entries.SOURCE_USER})


async def test_add_a_person_and_refuse_it_twice(hass: HomeAssistant, enable_custom_integrations) -> None:
    anna_is(hass, ZURICH)
    entry = make_entry(hass)
    result = await start(hass, entry)
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "user"
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"entity": PERSON})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    subentry = next(iter(entry.subentries.values()))
    assert (subentry.subentry_type, subentry.title, subentry.unique_id, dict(subentry.data)) == (SUBENTRY_PERSON, "Anna", PERSON, {"entity": PERSON})

    result = await start(hass, entry)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"entity": PERSON})
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "already_configured")
    # an entity without a state yet is named after its id
    result = await start(hass, entry)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"entity": "device_tracker.phone_of_ben"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert [sub.title for sub in entry.subentries.values()] == ["Anna", "phone_of_ben"]


async def test_no_person_without_radar_and_warnings_and_not_more_than_five(hass: HomeAssistant, enable_custom_integrations) -> None:
    entry = make_entry(hass, radar=False, warnings=False)
    result = await start(hass, entry)
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "nothing_to_follow")

    many = [{**ANNA, "subentry_id": f"person{n}", "unique_id": f"person.p{n}", "data": {"entity": f"person.p{n}"}} for n in range(MAX_PERSONS)]
    full = MockConfigEntry(domain=DOMAIN, entry_id="full", unique_id="full", data={**ENTRY_DATA, **EVERYTHING}, subentries_data=many)
    full.add_to_hass(hass)
    result = await start(hass, full)
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "too_many_persons")


async def test_a_move_that_cannot_be_judged_waits_for_the_next_read(hass: HomeAssistant, loaded, freezer) -> None:
    entry, _session = loaded
    radar = entry.runtime_data.radar
    with patch.object(radar, "_analyse_spots", side_effect=RuntimeError("no memory")):
        anna_is(hass, ZURICH)
        await settle(hass, freezer)
    # the warnings were told all the same, the rain follows with the next frame
    assert hass.states.get(LEVEL).state == "yellow"
    assert hass.states.get(APPROACHING).state == "off"
    await radar.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(APPROACHING).state == "on"


async def test_unloading_forgets_a_move_not_judged_yet(hass: HomeAssistant, loaded) -> None:
    entry, _session = loaded
    follow = entry.runtime_data.follow
    anna_is(hass, ZURICH)
    await hass.async_block_till_done()
    assert follow._settle is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert follow._settle is None


async def test_a_move_and_a_read_at_the_same_time(hass: HomeAssistant, loaded, freezer) -> None:
    """A move judged on the list as it was must not replace what a read
    that began meanwhile found for the entry's own point."""
    entry, session = loaded
    warnings = entry.runtime_data.warnings
    anna_is(hass, ZURICH)
    await settle(hass, freezer)
    assert warnings.data.level() == "yellow"
    warnings._alerts.pop("bern", None)  # to be read again when she is back
    severe = info(level="3; orange; Severe", kind="3; Thunderstorm", headline="Severe thunderstorms")
    session.routes.update(warning_routes({"warnings": [*PAYLOAD["warnings"], alert("new", severe)]}))
    gate = asyncio.Event()
    read = warnings._get

    async def _slow(client: Any, url: str) -> bytes:
        if url.endswith("uuid-bern"):
            await gate.wait()
        return await read(client, url)

    with patch.object(warnings, "_get", _slow):
        warnings.async_move_spot("personanna0001", (BERN.lat, BERN.lon))
        move = hass.async_create_task(warnings.async_spots_moved())
        warnings._read_at = None
        refresh = hass.async_create_task(warnings.async_refresh())
        for _ in range(20):
            await asyncio.sleep(0)
        gate.set()
        await asyncio.gather(move, refresh)
    assert warnings.last_update_success
    assert warnings.data.level() == "orange"
    assert warnings.data.places["personanna0001"].level() == "orange"


async def test_an_unreadable_alert_at_a_person_leaves_the_entry_its_warnings(hass: HomeAssistant, enable_custom_integrations, swiss_now, fake_forecast) -> None:
    mock_component(hass, "recorder")
    anna_is(hass, (BERN.lat, BERN.lon))
    entry = make_entry(hass, ANNA)
    routes = warning_routes(PAYLOAD)
    broken = next(url for url in routes if url.endswith("uuid-bern"))
    with feeds({**routes, broken: FakeResponse(500)}):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("sensor.swiss_meteo_0001_warning_level").state == "yellow"
    # not "none": nobody knows what holds in Bern
    assert hass.states.get(LEVEL).state == "unknown"


async def test_only_who_moved_is_judged_anew_by_the_radar(hass: HomeAssistant, loaded) -> None:
    entry, _session = loaded
    radar = entry.runtime_data.radar
    with patch.object(radar, "_analyse_spots", wraps=radar._analyse_spots) as analyse:
        await radar.async_spots_moved()
        assert analyse.call_count == 0
        radar.async_move_spot("personanna0001", ZURICH)
        await radar.async_spots_moved()
        assert analyse.call_count == 1
    assert radar.spots["personanna0001"].raining is True


async def test_the_first_read_knows_where_the_persons_are(hass: HomeAssistant, enable_custom_integrations, swiss_now, fake_forecast) -> None:
    """A quick first read may be through before the setup goes on."""
    mock_component(hass, "recorder")
    anna_is(hass, (BERN.lat, BERN.lon))
    entry = make_entry(hass, ANNA)
    known: list[Any] = []
    reads = {feed: feed._async_update_data for feed in (WarningsCoordinator, RadarCoordinator)}

    def spy(feed: Any) -> Any:
        async def _read(self: Any) -> Any:
            known.append(self._spots["personanna0001"])
            return await reads[feed](self)

        return _read

    with (
        feeds(warning_routes(PAYLOAD)),
        patch.object(WarningsCoordinator, "_async_update_data", spy(WarningsCoordinator)),
        patch.object(RadarCoordinator, "_async_update_data", spy(RadarCoordinator)),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert len(known) == 2 and None not in known
