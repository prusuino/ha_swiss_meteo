"""Further places for the official warnings: the subentries of an entry,
the dialog that adds and moves them, what the coordinator reads for them
and the two entities each place gets."""
from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service, mock_component

from custom_components.swiss_meteo.const import DOMAIN, MAX_PLACES, SUBENTRY_PLACE
from custom_components.swiss_meteo.diagnostics import async_get_config_entry_diagnostics
from custom_components.swiss_meteo.meteoalarm import Place, WarningsCoordinator, extra_places
from custom_components.swiss_meteo.ogd import OgdError

from .conftest import ENTRY_DATA, ENTRY_ID, find_device
from .fakes import FakeSession
from .feeds import feeds
from .test_config_flow import BERN, POINTS
from .test_meteoalarm import LATER, SESSION, alert, info
from .warnfeed import warning_routes

# Bern lies in this area, Zürich (the entry's point) does not.
BERN_AREA = "46.5,7.0 46.5,8.0 47.2,8.0 47.2,7.0 46.5,7.0"
ORANGE_IN_BERN = info(level="3; orange; Severe", kind="2; Snow", polygon=BERN_AREA, headline="Heavy snowfall")
# one alert for Zürich, one for Bern, one announced for Zürich
PAYLOAD = {"warnings": [alert("zurich"), alert("bern", ORANGE_IN_BERN), alert("later", LATER)]}

BERN_PLACE: dict[str, Any] = {
    "subentry_id": "placebern0001",
    "subentry_type": SUBENTRY_PLACE,
    "title": "3011 Bern",
    "unique_id": "46.948,7.447",
    "data": {"point_name": "Bern", "point_lat": BERN.lat, "point_lon": BERN.lon},
}
LEVEL = "sensor.swiss_meteo_0001_bern_warning_level"
ACTIVE = "binary_sensor.swiss_meteo_0001_bern_warning_active"


def make_entry(hass: HomeAssistant, *places: dict[str, Any], **data: Any) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        entry_id=ENTRY_ID,
        unique_id="2-800100",
        title="8001 Zürich",
        data={**ENTRY_DATA, "warnings": True, **data},
        subentries_data=list(places),
    )
    entry.add_to_hass(hass)
    return entry


def requests(session: FakeSession) -> list[tuple[str, str]]:
    return [(method, url.rsplit("/", 1)[-1]) for method, url, _headers in session.calls]


@pytest.fixture
def fake_points(hass: HomeAssistant):
    mock_component(hass, "recorder")
    with patch("custom_components.swiss_meteo.config_flow.async_fetch_points", return_value=POINTS) as fetch:
        yield fetch


@pytest.fixture
async def loaded(hass: HomeAssistant, enable_custom_integrations, swiss_now, fake_forecast):
    """The entry with Bern as a further place, set up against the feed above."""
    mock_component(hass, "recorder")
    entry = make_entry(hass, BERN_PLACE)
    with feeds(warning_routes(PAYLOAD)) as session:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        yield entry, session


# --- reading -------------------------------------------------------------------


def test_places_of_an_entry(hass: HomeAssistant) -> None:
    broken = {**BERN_PLACE, "subentry_id": "broken", "unique_id": "x", "data": {"point_name": "Nowhere"}}
    other = {**BERN_PLACE, "subentry_id": "other", "unique_id": "y", "subentry_type": "something_else"}
    unnamed = {**BERN_PLACE, "subentry_id": "unnamed", "unique_id": "z", "title": "Chalet", "data": {"point_lat": "46.8", "point_lon": 9.8}}
    entry = make_entry(hass, BERN_PLACE, broken, other, unnamed)
    assert extra_places(entry) == [Place("placebern0001", "Bern", BERN.lat, BERN.lon), Place("unnamed", "Chalet", 46.8, 9.8)]
    assert extra_places(make_entry_without_places()) == []


def make_entry_without_places() -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)


async def test_each_place_gets_its_own_warnings(hass: HomeAssistant, swiss_now) -> None:
    session = FakeSession(warning_routes(PAYLOAD))
    coordinator = WarningsCoordinator(hass, make_entry(hass, BERN_PLACE))
    with patch(SESSION, return_value=session):
        await coordinator.async_refresh()
    assert coordinator.last_update_success
    data = coordinator.data
    assert [item.identifier for item in data.items] == ["zurich", "later"]
    assert data.level() == "yellow"
    bern = data.places["placebern0001"]
    assert [item.identifier for item in bern.items] == ["bern"]
    assert bern.level() == "orange"
    assert (bern.total, bern.unlocated, bern.fetched) == (data.total, data.unlocated, data.fetched)
    assert bern.places == {}
    # the feed once, then every alert that covers one of the two places, once
    assert requests(session) == [("GET", "meteoalarm-legacy-atom-switzerland"), ("GET", "uuid-zurich"), ("GET", "uuid-later"), ("GET", "uuid-bern")]


async def test_a_place_without_a_warning_reads_nothing_more(hass: HomeAssistant, swiss_now) -> None:
    session = FakeSession(warning_routes({"warnings": [alert("zurich")]}))
    coordinator = WarningsCoordinator(hass, make_entry(hass, BERN_PLACE))
    with patch(SESSION, return_value=session):
        await coordinator.async_refresh()
    assert coordinator.data.places["placebern0001"].items == []
    assert coordinator.data.places["placebern0001"].level() == "none"
    assert requests(session) == [("GET", "meteoalarm-legacy-atom-switzerland"), ("GET", "uuid-zurich")]


async def test_without_places_nothing_changes(hass: HomeAssistant, swiss_now) -> None:
    session = FakeSession(warning_routes(PAYLOAD))
    coordinator = WarningsCoordinator(hass, make_entry(hass))
    with patch(SESSION, return_value=session):
        await coordinator.async_refresh()
    assert coordinator.places == [] and coordinator.data.places == {}
    assert requests(session) == [("GET", "meteoalarm-legacy-atom-switzerland"), ("GET", "uuid-zurich"), ("GET", "uuid-later")]


# --- entities --------------------------------------------------------------------


async def test_a_place_has_a_device_with_two_entities(hass: HomeAssistant, loaded) -> None:
    entry, _session = loaded
    assert hass.states.get(LEVEL).state == "orange"
    assert hass.states.get(ACTIVE).state == "on"
    level = hass.states.get(LEVEL).attributes
    assert (level["count"], level["upcoming"], level["highest_upcoming"]) == (1, 0, "none")
    assert level["warnings"][0]["headline"] == "Heavy snowfall"
    assert hass.states.get(ACTIVE).attributes["level"] == "orange"
    assert level["type"] == "snow_ice"
    assert hass.states.get(ACTIVE).attributes["active_types"] == {"snow_ice": "orange"}
    # the forecast point keeps its own
    assert hass.states.get("sensor.swiss_meteo_0001_warning_level").state == "yellow"
    assert hass.states.get("sensor.swiss_meteo_0001_warning_level").attributes["type"] == "wind"
    assert hass.states.get("binary_sensor.swiss_meteo_0001_warning_active").attributes["active_types"] == {"wind": "yellow"}

    registry = er.async_get(hass)
    place = find_device(hass, f"{ENTRY_ID}_placebern0001")
    assert place is not None and place.name == "Warnings Bern"
    for entity_id, key in ((LEVEL, "warning_level"), (ACTIVE, "warning_active")):
        item = registry.async_get(entity_id)
        assert item.unique_id == f"{ENTRY_ID}_placebern0001_{key}"
        assert item.device_id == place.id
        assert item.config_subentry_id == "placebern0001"
        assert item.translation_key == key
    assert hass.states.get(LEVEL).attributes["friendly_name"] == "Warnings Bern Warning Level"


async def test_a_place_follows_the_feed(hass: HomeAssistant, loaded) -> None:
    entry, session = loaded
    session.routes.update(warning_routes({"warnings": [alert("zurich")]}))
    warnings = entry.runtime_data.warnings
    warnings._read_at = None  # read the feed again
    await warnings.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(LEVEL).state == "none"
    assert hass.states.get(ACTIVE).state == "off"


async def test_type_and_level_work_for_a_place(hass: HomeAssistant, loaded) -> None:
    """The warning triggers and the condition with their options, on the
    sensor of a further place: Bern has an orange snow warning, the
    forecast point a yellow wind warning."""
    entry, session = loaded
    home = "binary_sensor.swiss_meteo_0001_warning_active"
    cleared = async_mock_service(hass, "test", "cleared")
    passed = async_mock_service(hass, "test", "passed")
    snow = {"warning_type": ["snow_ice"], "minimum_level": "orange"}
    assert await async_setup_component(hass, "automation", {"automation": [
        {"alias": "snow over", "trigger": {"trigger": "swiss_meteo.warning_cleared", "target": {"entity_id": [ACTIVE, home]}, "options": snow},
         "action": {"action": "test.cleared", "data": {"where": "{{ trigger.entity_id }}"}}},
        {"alias": "snow in bern", "trigger": {"trigger": "event", "event_type": "look"},
         "condition": {"condition": "swiss_meteo.is_warning_active", "target": {"entity_id": ACTIVE}, "options": snow},
         "action": {"action": "test.passed", "data": {"where": "bern"}}},
        {"alias": "snow at home", "trigger": {"trigger": "event", "event_type": "look"},
         "condition": {"condition": "swiss_meteo.is_warning_active", "target": {"entity_id": home}, "options": snow},
         "action": {"action": "test.passed", "data": {"where": "home"}}},
    ]})
    await hass.async_block_till_done()
    hass.bus.async_fire("look")
    await hass.async_block_till_done()
    assert [call.data["where"] for call in passed] == ["bern"]

    session.routes.update(warning_routes({"warnings": [alert("zurich")]}))  # the snow warning for Bern is gone
    warnings = entry.runtime_data.warnings
    warnings._read_at = None  # read the feed again
    await warnings.async_refresh()
    await hass.async_block_till_done()
    assert [call.data["where"] for call in cleared] == [ACTIVE]
    hass.bus.async_fire("look")
    await hass.async_block_till_done()
    assert len(passed) == 1


async def test_removing_a_place_removes_its_device(hass: HomeAssistant, loaded) -> None:
    entry, _session = loaded
    hass.config_entries.async_remove_subentry(entry, "placebern0001")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(LEVEL) is None and hass.states.get(ACTIVE) is None
    assert find_device(hass, f"{ENTRY_ID}_placebern0001") is None
    assert find_device(hass, ENTRY_ID) is not None
    assert entry.runtime_data.warnings.places == []
    assert hass.states.get("sensor.swiss_meteo_0001_warning_level") is not None


async def test_diagnostics_count_the_places_and_name_none(hass: HomeAssistant, loaded) -> None:
    entry, _session = loaded
    report = await async_get_config_entry_diagnostics(hass, entry)
    assert report["warnings"]["places"] == 1
    assert report["warnings"]["places_matching"] == [1]
    assert "Bern" not in str(report["warnings"])


# --- the dialog -------------------------------------------------------------------


async def _start(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, Any]:
    return await hass.config_entries.subentries.async_init((entry.entry_id, SUBENTRY_PLACE), context={"source": config_entries.SOURCE_USER})


async def test_add_a_place_by_search(hass: HomeAssistant, enable_custom_integrations, fake_points) -> None:
    entry = make_entry(hass)
    result = await _start(hass, entry)
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "user")
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"location": {"latitude": 47.0, "longitude": 8.0}, "search": "Bern"})
    assert result["step_id"] == "search"
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"point": "2:301100"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = entry.subentries.values()
    assert (subentry.subentry_type, subentry.title, subentry.unique_id) == (SUBENTRY_PLACE, "3011 Bern", "46.948,7.447")
    assert dict(subentry.data) == {"point_name": "Bern", "point_lat": BERN.lat, "point_lon": BERN.lon}


async def test_add_a_place_by_marker_and_refuse_it_twice(hass: HomeAssistant, enable_custom_integrations, fake_points) -> None:
    entry = make_entry(hass)
    spot = {"location": {"latitude": 47.25, "longitude": 9.34}, "search": ""}
    result = await _start(hass, entry)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], spot)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = entry.subentries.values()
    # named after the nearest forecast point, kept where the marker stands
    assert (subentry.title, subentry.unique_id) == ("Säntis", "47.250,9.340")
    assert (subentry.data["point_lat"], subentry.data["point_lon"]) == (47.25, 9.34)

    result = await _start(hass, entry)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], spot)
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "already_configured")
    assert len(entry.subentries) == 1


async def test_adding_a_place_loads_its_entities(hass: HomeAssistant, enable_custom_integrations, swiss_now, fake_forecast, fake_points) -> None:
    entry = make_entry(hass)
    with feeds(warning_routes(PAYLOAD)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert hass.states.get(LEVEL) is None
        result = await _start(hass, entry)
        result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"location": {"latitude": 47.0, "longitude": 8.0}, "search": "3011"})
        result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"point": "2:301100"})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(LEVEL).state == "orange"
    assert hass.states.get(ACTIVE).state == "on"


async def test_what_the_dialog_refuses(hass: HomeAssistant, enable_custom_integrations, fake_points) -> None:
    entry = make_entry(hass)
    result = await _start(hass, entry)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"location": {"latitude": 47.0, "longitude": 8.0}, "search": "Atlantis"})
    assert (result["type"], result["step_id"], result["errors"]) == (FlowResultType.FORM, "user", {"search": "no_match"})
    fake_points.side_effect = OgdError("down")
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"location": {"latitude": 47.0, "longitude": 8.0}, "search": ""})
    assert result["errors"] == {"base": "cannot_connect"}
    fake_points.side_effect = None
    fake_points.return_value = []
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"location": {"latitude": 47.0, "longitude": 8.0}, "search": ""})
    assert result["errors"] == {"base": "cannot_connect"}
    assert not entry.subentries


async def test_no_place_while_the_warnings_are_off(hass: HomeAssistant, enable_custom_integrations, fake_points) -> None:
    result = await _start(hass, make_entry(hass, warnings=False))
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "warnings_off")


async def test_at_most_ten_places(hass: HomeAssistant, enable_custom_integrations, fake_points) -> None:
    places = [{**BERN_PLACE, "subentry_id": f"place{n}", "unique_id": f"46.{n:03d},7.000"} for n in range(MAX_PLACES)]
    result = await _start(hass, make_entry(hass, *places))
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "too_many_places")


async def _move(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, Any]:
    return await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_PLACE), context={"source": config_entries.SOURCE_RECONFIGURE, "subentry_id": "placebern0001"}
    )


async def test_move_a_place(hass: HomeAssistant, enable_custom_integrations, fake_points) -> None:
    entry = make_entry(hass, BERN_PLACE)
    result = await _move(hass, entry)
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "reconfigure")
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"location": {"latitude": 46.9, "longitude": 7.4}, "search": "Säntis"})
    assert result["step_id"] == "reconfigure_search"
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"point": "3:90001"})
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "reconfigure_successful")
    subentry = entry.subentries["placebern0001"]
    assert (subentry.title, subentry.unique_id, subentry.data["point_name"]) == ("Säntis", "47.249,9.343", "Säntis")

    # the same spot again is the place itself, not a second one
    result = await _move(hass, entry)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"location": {"latitude": 47.2494, "longitude": 9.3433}, "search": ""})
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "reconfigure_successful")


async def test_a_place_cannot_move_onto_another(hass: HomeAssistant, enable_custom_integrations, fake_points) -> None:
    saentis = {**BERN_PLACE, "subentry_id": "placesaentis", "title": "Säntis", "unique_id": "47.249,9.343"}
    entry = make_entry(hass, BERN_PLACE, saentis)
    result = await _move(hass, entry)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"location": {"latitude": 47.2494, "longitude": 9.3433}, "search": ""})
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "already_configured")
    assert entry.subentries["placebern0001"].title == "3011 Bern"
