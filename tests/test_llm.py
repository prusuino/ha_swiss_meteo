"""The tools for a voice assistant with a language model: the weather of
the places that are set up (only where they are exposed), the days of any
other place in Switzerland, and the best window."""
from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import llm
from homeassistant.setup import async_setup_component

from custom_components.swiss_meteo.const import DOMAIN, FORECAST_META_POINTS_URL
from custom_components.swiss_meteo.ogd import OgdUnavailable, forecast_file_url

from .conftest import RUN
from .fakes import FakeSession
from .feeds import entity, forecast_with, setup_everything
from .test_national import BODIES, LATEST_RUN, SESSION, daily_file

WEATHER = "swiss_meteo__get_weather"
WINDOW = "swiss_meteo__best_window"

POINTS = "\n".join(
    [
        "point_id;point_type_id;station_abbr;postal_code;point_name;point_height_masl;point_coordinates_wgs84_lat;point_coordinates_wgs84_lon",
        "800100;2;;8001;Zürich;408;47.3769;8.5417",
        "301100;2;;3011;Bern;540;46.9477;7.4459",
        "302700;2;;3027;Bernbach;560;46.95;7.39",
        "999900;2;;9999;Leer;400;46.0;7.0",
    ]
).encode("latin-1")


def country(**changes: Any) -> FakeSession:
    """The point list and the four daily files of the whole country."""
    files = {**BODIES, "rka150p0": daily_file("rka150p0", 0.5)}
    routes = {forecast_file_url(RUN, param): body for param, body in files.items()}
    return FakeSession({**routes, FORECAST_META_POINTS_URL: POINTS, **changes})


@pytest.fixture
async def assist(hass: HomeAssistant) -> None:
    for component in ("homeassistant", "llm"):
        assert await async_setup_component(hass, component, {})


async def _instance(hass: HomeAssistant) -> llm.APIInstance:
    context = llm.LLMContext(platform="test", context=Context(), language="de", assistant="conversation", device_id=None)
    return await llm.async_get_api(hass, llm.LLM_API_ASSIST, context)


async def _call(hass: HomeAssistant, tool: str, **args: Any) -> llm.ToolResult:
    instance = await _instance(hass)
    # the instance itself would also write to the trace of the conversation
    # component, whose packages are not part of the test environment
    chosen = next(item for item in instance.tools if item.name == tool)
    result = await chosen.async_call(hass, llm.ToolInput(tool, args), instance.llm_context)
    assert isinstance(result, llm.ToolResult)
    return result


def _ours(instance: llm.APIInstance) -> set[str]:
    return {tool.name for tool in instance.tools if tool.name.startswith(DOMAIN)}


def _expose(hass: HomeAssistant, exposed: bool = True) -> None:
    async_expose_entity(hass, "conversation", entity("weather"), exposed)


async def test_the_own_place_is_told_only_where_it_is_exposed(hass: HomeAssistant, assist, setup_integration) -> None:
    assert _ours(await _instance(hass)) == set()
    entry = await setup_everything(hass, setup_integration)
    _expose(hass, False)
    instance = await _instance(hass)
    assert _ours(instance) == {WEATHER}
    assert "Today is Sunday, 2026-11-08." in instance.api_prompt
    assert "swiss_meteo tools" in instance.api_prompt and "own places:" not in instance.api_prompt
    result = await _call(hass, WEATHER)
    assert result.error and "Ask for a place" in result.data["error"]

    _expose(hass)
    instance = await _instance(hass)
    assert _ours(instance) == {WEATHER, WINDOW}
    assert "The user's own places: Zürich." in instance.api_prompt

    await hass.config_entries.async_unload(entry.entry_id)
    assert _ours(await _instance(hass)) == set()


async def test_the_own_place_now_and_the_next_days(hass: HomeAssistant, assist, setup_integration) -> None:
    await setup_everything(hass, setup_integration)
    _expose(hass)
    data = (await _call(hass, WEATHER)).data
    assert data["place"] == "Zürich"
    assert (data["now"]["temperature"], data["now"]["humidity"], data["now"]["gust"]) == (7.5, 74, 22.3)
    assert data["now"]["weather"] == "sunny" and "raining" in data["now"]
    assert len(data["days"]) == 8
    first = data["days"][0]
    assert (first["date"], first["weekday"], first["high"], first["low"]) == ("2026-11-08", "Sunday", 10.0, 2.0)
    assert first["rain_mm"] == 0.0  # a dry day is an answer
    assert [day.get("day") for day in data["days"][:3]] == ["today", "tomorrow", None]
    assert [(w["type"], w["level"], w.get("upcoming", False)) for w in data["warnings"]] == [("wind", "yellow", False), ("rain", "red", True)]
    assert data["warnings"][0]["begins"] == "2026-11-08T09:00+01:00" and data["warnings"][0]["headline"] == "Strong wind"
    assert "hours" not in data


async def test_the_hours_of_a_day(hass: HomeAssistant, assist, setup_integration, fake_forecast) -> None:
    fake_forecast[1].side_effect = forecast_with({"rre150h0": {6: 1.2}, "rp0003i0": {6: 80.0}})
    await setup_integration()
    _expose(hass)
    data = (await _call(hass, WEATHER, place="zuerich", date="2026-11-08")).data
    # from the running hour (11:00) to the end of the day
    assert [hour["time"] for hour in data["hours"]] == [f"{hour}:00" for hour in range(11, 24)]
    rainy = next(hour for hour in data["hours"] if hour["rain_mm"])
    assert (rainy["time"], rainy["rain_mm"], rainy["rain_probability"]) == ("16:00", 1.2, 80)
    assert data["day"]["weekday"] == "Sunday" and "now" in data
    assert "warnings" not in data  # switched off: not known, which is not the same as none
    assert "humidity" not in data["now"] and data["now"]["temperature"] == 5.0  # no station: the forecast

    monday = (await _call(hass, WEATHER, place="8001 Zürich", date="2026-11-09")).data
    assert len(monday["hours"]) == 24 and "now" not in monday
    assert (await _call(hass, WEATHER, date="tomorrow")).error


async def test_the_days_of_any_other_place(hass: HomeAssistant, assist, setup_integration, freezer) -> None:
    entry = await setup_everything(hass, setup_integration)
    before = entry.runtime_data.forecast.data.requests_today
    session = country()
    with patch(SESSION, return_value=session), patch(LATEST_RUN, AsyncMock(return_value=RUN)):
        data = (await _call(hass, WEATHER, place="Berne")).data
        assert data["place"] == "3011 Bern"
        first = data["days"][0]
        assert (first["date"], first["weekday"], first["high"], first["low"], first["rain_mm"]) == ("2026-11-08", "Sunday", 18.0, 11.0, 10.5)
        assert first["weather"]
        assert len(data["days"]) == 3 and data["warnings"] == [] and "Only days" in data["note"]
        assert len(session.calls) == 5  # the list of places and four files
        assert entry.runtime_data.forecast.data.requests_today == before + 5

        # another place, and a single day: nothing is read again
        data = (await _call(hass, WEATHER, place="Zürich", date="2026-11-09")).data
        assert [day["date"] for day in data["days"]] == ["2026-11-09"] and data["days"][0]["high"] == 9.0
        # the feed covers Zürich, in Swiss time
        assert [warning["ends"] for warning in data["warnings"]] == ["2026-11-08T21:00+01:00", "2026-11-09T07:00+01:00"]
        assert "Bernbach" in (await _call(hass, WEATHER, place="Bern")).data["other_places_with_a_similar_name"]
        assert (await _call(hass, WEATHER, place="Leer")).data["days"] == []
        result = await _call(hass, WEATHER, place="Atlantis")
        assert result.error and "Atlantis" in result.data["error"]
        assert len(session.calls) == 5

    # an outage: what was read stays for half a day, then there is an error
    with patch(SESSION, return_value=country()), patch(LATEST_RUN, AsyncMock(side_effect=OgdUnavailable("down"))):
        freezer.tick(timedelta(hours=4))
        assert (await _call(hass, WEATHER, place="Bern")).data["days"]
        freezer.tick(timedelta(hours=9))
        with pytest.raises(HomeAssistantError, match="cannot be read"):
            await _call(hass, WEATHER, place="Bern")
    with patch(SESSION, return_value=country()), patch(LATEST_RUN, AsyncMock(return_value=None)), pytest.raises(HomeAssistantError):
        await _call(hass, WEATHER, place="Bern")


async def test_the_best_window_of_each_day(hass: HomeAssistant, assist, setup_integration, fake_forecast) -> None:
    hass.config.latitude, hass.config.longitude = 47.3769, 8.5417
    fake_forecast[1].side_effect = forecast_with({"rre150h0": {hour: 2.0 for hour in range(3)}})
    await setup_integration()
    _expose(hass)
    data = (await _call(hass, WINDOW, hours=2)).data
    assert (data["place"], data["criterion"]) == ("Zürich", "dry")
    today, tomorrow = data["best_of_each_day"]
    # dry from 13:00 on, Swiss time; tomorrow from eight
    assert (today["day"], today["from"], today["to"], today["rain_mm"]) == ("today", "13:00", "15:00", 0.0)
    assert (tomorrow["weekday"], tomorrow["from"]) == ("Monday", "08:00")
    for place in ("Bern", "8001"):
        result = await _call(hass, WINDOW, place=place)
        assert result.error and "own places" in result.data["error"]


async def test_no_window_without_the_hourly_forecast(hass: HomeAssistant, assist, setup_integration) -> None:
    await setup_integration(hourly=False)
    _expose(hass)
    assert _ours(await _instance(hass)) == {WEATHER}
    data = (await _call(hass, WEATHER, date="2026-11-08")).data
    assert data["hours"] == [] and data["day"]["high"] == 10.0


async def test_the_window_is_in_daylight_unless_asked_otherwise(
    hass: HomeAssistant, assist, setup_integration, fake_forecast
) -> None:
    hass.config.latitude, hass.config.longitude = 47.3769, 8.5417
    # dry only from 20:00 to midnight (the run starts at 10:00)
    fake_forecast[1].side_effect = forecast_with({"rre150h0": {hour: 2.0 for hour in range(72) if not 10 <= hour < 14}})
    await setup_integration()
    _expose(hass)
    by_day = (await _call(hass, WINDOW, hours=2)).data["best_of_each_day"]
    assert len(by_day) == 2 and all(window["rain_mm"] == 4.0 and window["to"] <= "17:00" for window in by_day)
    (at_night,) = (await _call(hass, WINDOW, hours=2, daytime_only=False)).data["best_of_each_day"]
    assert (at_night["from"], at_night["rain_mm"]) == ("20:00", 0.0)
    assert (await _call(hass, WINDOW, hours=12, within=3)).error


async def test_warnings_of_a_place_that_does_not_read_them(hass: HomeAssistant, assist, setup_integration) -> None:
    """Another entry reads the country's feed: its answer serves both."""
    entry = await setup_everything(hass, setup_integration)
    _expose(hass)
    feed, entry.runtime_data.warnings = entry.runtime_data.warnings, None
    assert "warnings" not in (await _call(hass, WEATHER)).data
    with patch("custom_components.swiss_meteo.llm.covering", return_value=feed.feed), patch.object(
        type(hass.config_entries), "async_loaded_entries",
        return_value=[entry, type("Other", (), {"runtime_data": type("Data", (), {"warnings": feed})()})()],
    ), patch("custom_components.swiss_meteo.llm._loaded", return_value=[entry]):
        assert len((await _call(hass, WEATHER)).data["warnings"]) == 2
    entry.runtime_data.warnings = feed
