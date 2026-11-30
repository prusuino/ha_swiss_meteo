"""The calendar: the forecast days that are hot, bring frost or heavy rain,
and the official warnings from their onset to their end."""
from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import PropertyMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.swiss_meteo.calendar import forecast_events, warning_events
from custom_components.swiss_meteo.meteoalarm import WarningsCoordinator

from .conftest import NOW
from .feeds import entity, forecast_with, setup_everything

CALENDAR = entity("calendar", "calendar")
# day 0 is today (8 November): frost tomorrow, a hot day after it, heavy rain on the 11th
DAYS = {"tre200pn": {1: -3.4}, "tre200px": {2: 31.2}, "rka150p0": {3: 25.0}}


async def events(hass: HomeAssistant, days: int = 10) -> list[dict]:
    answer = await hass.services.async_call(
        "calendar",
        "get_events",
        {"entity_id": CALENDAR, "start_date_time": NOW.isoformat(), "end_date_time": (NOW + timedelta(days=days)).isoformat()},
        blocking=True,
        return_response=True,
    )
    return answer[CALENDAR]["events"]


async def test_the_calendar_is_off_by_default(hass: HomeAssistant, setup_integration) -> None:
    await setup_integration()
    assert hass.states.get(CALENDAR) is None
    entry = er.async_get(hass).async_get(CALENDAR)
    assert entry is not None and entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION


async def test_forecast_days(hass: HomeAssistant, setup_integration, fake_forecast, all_entities_enabled) -> None:
    fake_forecast[1].side_effect = forecast_with(DAYS)
    await setup_integration()
    found = await events(hass)
    assert [(item["start"], item["end"], item["summary"]) for item in found] == [
        ("2026-11-09", "2026-11-10", "Frost: -3.4 °C"),
        ("2026-11-10", "2026-11-11", "Hot day: 31 °C"),
        ("2026-11-11", "2026-11-12", "Heavy rain: 25 mm"),
    ]
    assert found[0]["description"] == "From the MeteoSwiss local forecast."
    # nothing is on today: the entity names the next entry
    state = hass.states.get(CALENDAR)
    assert state.state == "off"
    assert (state.attributes["message"], state.attributes["all_day"]) == ("Frost: -3.4 °C", True)
    assert state.attributes["start_time"] == "2026-11-09 00:00:00"
    # only what the asked span touches
    assert [item["summary"] for item in await events(hass, days=1)] == ["Frost: -3.4 °C"]


async def test_a_quiet_forecast_has_no_entries(hass: HomeAssistant, setup_integration, all_entities_enabled) -> None:
    await setup_integration()
    assert await events(hass) == []
    assert hass.states.get(CALENDAR).state == "off"
    assert "message" not in hass.states.get(CALENDAR).attributes


async def test_entries_in_the_language_of_the_instance(hass: HomeAssistant, setup_integration, fake_forecast, all_entities_enabled) -> None:
    hass.config.language = "de"
    fake_forecast[1].side_effect = forecast_with(DAYS)
    await setup_integration()
    assert [item["summary"] for item in await events(hass)] == ["Frost: -3.4 °C", "Hitzetag: 31 °C", "Starker Regen: 25 mm"]
    assert hass.states.get(CALENDAR).attributes["friendly_name"] == "Wetter Zürich Kalender"


async def test_days_that_have_passed_are_left_out(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    fake_forecast[1].side_effect = forecast_with(DAYS)
    entry = await setup_integration()
    snap = entry.runtime_data.forecast.data
    assert len(forecast_events(hass, snap, date(2026, 11, 8), "x")) == 3
    left = forecast_events(hass, snap, date(2026, 11, 10), "x")
    assert [(item.summary, item.uid) for item in left] == [("Hot day: 31 °C", "x-hot_day-2026-11-10"), ("Heavy rain: 25 mm", "x-heavy_rain-2026-11-11")]


async def test_warnings_from_onset_to_end(hass: HomeAssistant, setup_integration, all_entities_enabled) -> None:
    entry = await setup_everything(hass, setup_integration)
    found = await events(hass)
    # in force 09:00 to 21:00 local time, the next one announced from 19:00
    assert [(item["start"], item["end"], item["summary"]) for item in found] == [
        ("2026-11-08T09:00:00+01:00", "2026-11-08T21:00:00+01:00", "Strong wind"),
        ("2026-11-08T19:00:00+01:00", "2026-11-09T07:00:00+01:00", "Strong wind"),
    ]
    assert found[0]["location"] == "Zürich"
    state = hass.states.get(CALENDAR)
    assert state.state == "on"
    assert (state.attributes["message"], state.attributes["all_day"]) == ("Strong wind", False)

    warnings = entry.runtime_data.warnings
    # a warning that names neither onset nor end: an hour from when it was sent
    first = warnings.data.items[0]
    first.onset, first.expires, first.description, first.instruction, first.areas = None, None, "", "", []
    event = warning_events(warnings)[0]
    assert event.start == first.sent and event.end == first.sent + timedelta(hours=1)
    assert event.description is None and event.location is None
    # nor when it was sent: from the read
    first.sent = None
    assert warning_events(warnings)[0].start == warnings.data.fetched

    # a feed that is no longer current shows nothing
    with patch.object(WarningsCoordinator, "fresh", new_callable=PropertyMock, return_value=False):
        assert warning_events(warnings) == []
        warnings.async_update_listeners()
        await hass.async_block_till_done()
        assert hass.states.get(CALENDAR).state == "off"
