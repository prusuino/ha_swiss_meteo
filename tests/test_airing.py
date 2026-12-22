"""Airing: a room of the user against the air the weather station
measures, in grams of water per cubic metre; the subentry dialog that
adds and changes a room, and the three entities a room gets."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_component

from custom_components.swiss_meteo.airing import Room, absolute_humidity, compare, outdoor_air, rooms, saturation_pressure
from custom_components.swiss_meteo.const import DOMAIN, MAX_ROOMS, SUBENTRY_ROOM
from custom_components.swiss_meteo.diagnostics import async_get_config_entry_diagnostics

from .conftest import ENTRY_DATA, ENTRY_ID, find_device
from .feeds import feeds, station_reading

TEMPERATURE = "sensor.bath_temperature"
HUMIDITY = "sensor.bath_humidity"
BATH: dict[str, Any] = {
    "subentry_id": "roombath0001",
    "subentry_type": SUBENTRY_ROOM,
    "title": "Bath",
    "unique_id": f"{TEMPERATURE}|{HUMIDITY}",
    "data": {"name": "Bath", "temperature": TEMPERATURE, "humidity": HUMIDITY},
}
DRIES = "binary_sensor.swiss_meteo_0001_bath_airing_dries"
COOLS = "binary_sensor.swiss_meteo_0001_bath_airing_cools"
AFTER = "sensor.swiss_meteo_0001_bath_airing_humidity"


def make_entry(hass: HomeAssistant, *subentries: dict[str, Any], **data: Any) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        entry_id=ENTRY_ID,
        unique_id="2-800100",
        title="8001 Zürich",
        data={**ENTRY_DATA, "station": "SMA", **data},
        subentries_data=list(subentries),
    )
    entry.add_to_hass(hass)
    return entry


def room_air(hass: HomeAssistant, temperature: Any = 22.0, humidity: Any = 65.0, unit: str = "°C") -> None:
    hass.states.async_set(TEMPERATURE, str(temperature), {"unit_of_measurement": unit, "device_class": "temperature"})
    hass.states.async_set(HUMIDITY, str(humidity), {"unit_of_measurement": "%", "device_class": "humidity"})


@pytest.fixture
async def loaded(hass: HomeAssistant, enable_custom_integrations, swiss_now, fake_forecast):
    """The entry with a bathroom at 22 °C and 65 %, the station at 7.5 °C and 74 %."""
    mock_component(hass, "recorder")
    room_air(hass)
    entry = make_entry(hass, BATH)
    with feeds():
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        yield entry


# --- the air -------------------------------------------------------------------


def test_water_in_the_air() -> None:
    # saturated air at 20 °C holds 17.3 g/m³, at 0 °C 4.8 g/m³
    assert absolute_humidity(20.0, 100.0) == pytest.approx(17.3, abs=0.1)
    assert absolute_humidity(0.0, 100.0) == pytest.approx(4.85, abs=0.05)
    assert saturation_pressure(20.0) == pytest.approx(23.4, abs=0.1)


def test_cold_damp_air_dries_a_room() -> None:
    # 2 °C at 90 % outside, 21 °C at 55 % inside
    winter = compare(21.0, 55.0, 2.0, 90.0)
    assert (round(winter.room_absolute, 1), round(winter.outdoor_absolute, 1)) == (10.1, 5.0)
    assert winter.dries and not winter.cools
    assert winter.after == pytest.approx(25.5, abs=0.5)
    assert winter.as_attributes()["difference"] == 5.1


def test_warm_damp_air_brings_water_in() -> None:
    # a cellar at 16 °C and 70 % on a summer day of 28 °C and 60 %
    summer = compare(16.0, 70.0, 28.0, 60.0)
    assert not summer.dries
    assert summer.difference < 0
    assert summer.after == 100.0  # it would condense


def test_cooling_needs_a_warm_room_and_cooler_air() -> None:
    assert compare(26.0, 50.0, 18.0, 70.0).cools
    assert not compare(26.0, 50.0, 25.0, 70.0).cools  # a degree is not worth it
    assert not compare(21.0, 50.0, 5.0, 70.0).cools  # the room is not warm
    # the margin for drying: a gram per cubic metre
    assert not compare(20.0, 50.0, 20.0, 45.0).dries
    assert compare(20.0, 50.0, 20.0, 40.0).dries


def test_the_station_without_a_humidity_value() -> None:
    assert outdoor_air({"tre200s0": 7.5, "ure200s0": 74.0}) == (7.5, 74.0)
    temperature, humidity = outdoor_air({"tre200s0": 10.0, "ure200s0": None, "tde200s0": 10.0})
    assert (temperature, humidity) == (10.0, 100.0)
    assert outdoor_air({"tre200s0": 10.0, "tde200s0": 0.0})[1] == pytest.approx(49.8, abs=0.3)
    assert outdoor_air({"ure200s0": 74.0}) is None
    assert outdoor_air({"tre200s0": 10.0}) is None


def test_rooms_of_an_entry(hass: HomeAssistant) -> None:
    half = {**BATH, "subentry_id": "half", "unique_id": "x", "data": {"name": "Half", "temperature": TEMPERATURE}}
    other = {**BATH, "subentry_id": "other", "unique_id": "y", "subentry_type": "place"}
    unnamed = {**BATH, "subentry_id": "unnamed", "unique_id": "z", "title": "Cellar", "data": {"temperature": "sensor.a", "humidity": "sensor.b"}}
    entry = make_entry(hass, BATH, half, other, unnamed)
    assert rooms(entry) == [Room("roombath0001", "Bath", TEMPERATURE, HUMIDITY), Room("unnamed", "Cellar", "sensor.a", "sensor.b")]


# --- entities --------------------------------------------------------------------


async def test_a_room_has_a_device_with_three_entities(hass: HomeAssistant, loaded) -> None:
    assert hass.states.get(DRIES).state == "on"
    assert hass.states.get(COOLS).state == "off"
    assert float(hass.states.get(AFTER).state) == pytest.approx(29.1, abs=0.3)
    dries = hass.states.get(DRIES).attributes
    assert (dries["room_temperature"], dries["room_humidity"], dries["outdoor_temperature"], dries["outdoor_humidity"]) == (22.0, 65, 7.5, 74)
    assert (dries["room_absolute_humidity"], dries["outdoor_absolute_humidity"], dries["difference"]) == (12.6, 5.9, 6.7)
    assert (dries["humidity_after_airing"], dries["margin"], dries["station"]) == (29, 1.0, "SMA")
    assert hass.states.get(COOLS).attributes["warm_room_from"] == 24.0
    assert hass.states.get(AFTER).attributes["unit_of_measurement"] == "%"

    registry = er.async_get(hass)
    device = find_device(hass, f"{ENTRY_ID}_roombath0001")
    assert device is not None and device.name == "Airing Bath"
    for entity_id, key in ((DRIES, "airing_dries"), (COOLS, "airing_cools"), (AFTER, "airing_humidity")):
        item = registry.async_get(entity_id)
        assert item.unique_id == f"{ENTRY_ID}_roombath0001_{key}"
        assert item.device_id == device.id
        assert item.config_subentry_id == "roombath0001"
    assert hass.states.get(DRIES).attributes["friendly_name"] == "Airing Bath Airing Dries"


async def test_the_entities_follow_the_room(hass: HomeAssistant, loaded) -> None:
    # after a long airing the room is nearly as dry as the air outside
    room_air(hass, 19.0, 40.0)
    await hass.async_block_till_done()
    assert hass.states.get(DRIES).state == "off"
    assert hass.states.get(DRIES).attributes["difference"] == 0.6
    # a hot room in the evening
    room_air(hass, 27.0, 50.0)
    await hass.async_block_till_done()
    assert hass.states.get(COOLS).state == "on"
    assert hass.states.get(DRIES).state == "on"


async def test_the_entities_follow_the_station(hass: HomeAssistant, loaded) -> None:
    station = loaded.runtime_data.station
    # a muggy afternoon: 26 °C at 80 % outside
    station.async_set_updated_data(station_reading(tre200s0=26.0, ure200s0=80.0))
    await hass.async_block_till_done()
    assert hass.states.get(DRIES).state == "off"
    assert hass.states.get(DRIES).attributes["difference"] == -6.8
    assert hass.states.get(AFTER).state == "100.0"


async def test_a_room_sensor_in_fahrenheit(hass: HomeAssistant, loaded) -> None:
    room_air(hass, 71.6, 65.0, "°F")
    await hass.async_block_till_done()
    assert hass.states.get(DRIES).attributes["room_temperature"] == 22.0


@pytest.mark.parametrize(("temperature", "humidity"), [("unavailable", 65.0), (22.0, "unknown"), ("warm", 65.0), (22.0, 0.0), (22.0, 140.0), (90.0, 65.0)])
async def test_a_room_that_cannot_be_read_is_unknown(hass: HomeAssistant, loaded, temperature: Any, humidity: Any) -> None:
    room_air(hass, temperature, humidity)
    await hass.async_block_till_done()
    assert hass.states.get(DRIES).state == "unknown"
    assert hass.states.get(COOLS).state == "unknown"
    assert hass.states.get(AFTER).state == "unknown"
    assert dict(hass.states.get(DRIES).attributes).get("room_temperature") is None


async def test_a_sensor_that_fell_silent_is_not_read(hass: HomeAssistant, loaded, freezer) -> None:
    station = loaded.runtime_data.station
    freezer.tick(timedelta(hours=4))
    with feeds(reading=station_reading(minutes_old=-230)):
        await station.async_refresh()
        await hass.async_block_till_done()
    assert station.fresh
    assert hass.states.get(DRIES).state == "unknown"


async def test_without_the_station_the_entities_are_unavailable(hass: HomeAssistant, loaded, freezer) -> None:
    freezer.tick(timedelta(hours=4))
    room_air(hass, 22.5, 65.0)
    await hass.async_block_till_done()
    assert hass.states.get(DRIES).state == "unavailable"


async def test_an_entry_without_a_station_creates_no_room_entities(hass: HomeAssistant, enable_custom_integrations, swiss_now, fake_forecast) -> None:
    mock_component(hass, "recorder")
    entry = make_entry(hass, BATH, station="")
    with feeds():
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(DRIES) is None


async def test_diagnostics_count_the_rooms_and_name_none(hass: HomeAssistant, loaded) -> None:
    diagnostics = await async_get_config_entry_diagnostics(hass, loaded)
    assert diagnostics["rooms"] == {"count": 1, "readable": 1}
    assert "bath" not in str(diagnostics).lower()


# --- the dialog --------------------------------------------------------------------


async def start(hass: HomeAssistant, entry: MockConfigEntry) -> Any:
    if "recorder" not in hass.config.components:
        mock_component(hass, "recorder")
    return await hass.config_entries.subentries.async_init((entry.entry_id, SUBENTRY_ROOM), context={"source": config_entries.SOURCE_USER})


async def test_add_a_room_and_refuse_it_twice(hass: HomeAssistant, enable_custom_integrations) -> None:
    entry = make_entry(hass)
    result = await start(hass, entry)
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "user"
    answer = {"name": "  Bath ", "temperature": TEMPERATURE, "humidity": HUMIDITY}
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    subentry = next(iter(entry.subentries.values()))
    assert (subentry.subentry_type, subentry.title, subentry.unique_id) == (SUBENTRY_ROOM, "Bath", f"{TEMPERATURE}|{HUMIDITY}")
    assert dict(subentry.data) == {"name": "Bath", "temperature": TEMPERATURE, "humidity": HUMIDITY}

    result = await start(hass, entry)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {**answer, "name": "Bath again"})
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "already_configured")


async def test_a_room_needs_a_name(hass: HomeAssistant, enable_custom_integrations) -> None:
    entry = make_entry(hass)
    result = await start(hass, entry)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"name": "   ", "temperature": TEMPERATURE, "humidity": HUMIDITY})
    assert result["type"] is FlowResultType.FORM and result["errors"] == {"name": "no_name"}
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"name": "Bath", "temperature": TEMPERATURE, "humidity": HUMIDITY})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_no_room_without_a_station_and_not_more_than_ten(hass: HomeAssistant, enable_custom_integrations) -> None:
    entry = make_entry(hass, station="")
    result = await start(hass, entry)
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "no_station")

    many = [{**BATH, "subentry_id": f"room{n}", "unique_id": f"sensor.t{n}|sensor.h{n}"} for n in range(MAX_ROOMS)]
    full = MockConfigEntry(domain=DOMAIN, entry_id="full", unique_id="full", data={**ENTRY_DATA, "station": "SMA"}, subentries_data=many)
    full.add_to_hass(hass)
    result = await start(hass, full)
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "too_many_rooms")


async def test_change_a_room(hass: HomeAssistant, loaded) -> None:
    entry = loaded
    result = await entry.start_subentry_reconfigure_flow(hass, "roombath0001")
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "reconfigure"
    hass.states.async_set("sensor.shower_temperature", "24.0", {"unit_of_measurement": "°C"})
    with feeds():
        result = await hass.config_entries.subentries.async_configure(
            result["flow_id"], {"name": "Shower", "temperature": "sensor.shower_temperature", "humidity": HUMIDITY}
        )
        await hass.async_block_till_done(wait_background_tasks=True)
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "reconfigure_successful")
    subentry = entry.subentries["roombath0001"]
    assert (subentry.title, subentry.unique_id) == ("Shower", f"sensor.shower_temperature|{HUMIDITY}")
    # the entities keep their ids, and read the new sensor
    assert hass.states.get(DRIES).attributes["room_temperature"] == 24.0
    assert find_device(hass, f"{ENTRY_ID}_roombath0001").name == "Airing Shower"
