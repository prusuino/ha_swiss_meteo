"""The start does not wait for the feeds besides the forecast: the entry is
set up with the forecast alone, the entities of a feed are unavailable until
it has answered, a feed that stays away is reported under Repairs as
before, and unloading or reloading while a feed is still awaited leaves
nothing behind."""
from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed, mock_component

from custom_components.swiss_meteo.const import DOMAIN
from custom_components.swiss_meteo.meteoalarm import WARNINGS_URL

from .conftest import ENTRY_ID, NOW, RUN, make_entry
from .fakes import FakeResponse, FakeSession
from .feeds import EVERYTHING, PRECIP_READING, RADAR_ASYNCIO, READING, SESSIONS, all_routes, entity, forecast_with, precip_reading, station_reading
from .test_everyday import MOWING_SEASON, WARM
from .test_meteoalarm import TWO_WARNINGS
from .test_open_meteo import FETCH as OPEN_METEO, make_data
from .warnfeed import warning_routes

# One entity of every feed that is read after the setup.
WAITING = (
    ("sensor", "temperature"),
    ("sensor", "apparent_temperature"),
    ("sensor", "station_time"),
    ("sensor", "fog"),
    ("sensor", "pollen_birch"),
    ("sensor", "warning_level"),
    ("binary_sensor", "warning_active"),
    ("sensor", "radar_rain_rate"),
    ("binary_sensor", "raining"),
    ("image", "radar"),
    ("sensor", "air_quality_index"),
)


class _Held:
    """A request whose answer arrives only once the gate is open."""

    def __init__(self, gate: asyncio.Event, answer: Any) -> None:
        self._gate = gate
        self._answer = answer

    async def __aenter__(self) -> FakeResponse:
        await self._gate.wait()
        return await self._answer.__aenter__()

    async def __aexit__(self, *exc: object) -> bool:
        return await self._answer.__aexit__(*exc)


class HeldSession(FakeSession):
    """The files of `FakeSession`, served when the gate opens."""

    def __init__(self, gate: asyncio.Event, routes: dict[str, Any]) -> None:
        super().__init__(routes)
        self._gate = gate

    def get(self, url: str, *, headers: dict[str, str] | None = None, **_kwargs: Any) -> Any:
        return _Held(self._gate, super().get(url, headers=headers))

    def head(self, url: str, *, headers: dict[str, str] | None = None, **_kwargs: Any) -> Any:
        return _Held(self._gate, super().head(url, headers=headers))


@contextmanager
def held_feeds(gate: asyncio.Event, routes: dict[str, Any] | None = None, precip: Any = None) -> Iterator[HeldSession]:
    """Every feed besides the forecast answers when the gate opens;
    `routes` replaces single files, `precip` is the rain gauge's answer."""
    session = HeldSession(gate, {**all_routes(), **(routes or {})})

    def held(answer: Any):
        async def _read(*_args: Any, **_kwargs: Any) -> Any:
            await gate.wait()
            return answer

        return _read

    with (
        patch(READING, side_effect=held(station_reading())),
        patch(PRECIP_READING, side_effect=held(precip if precip is not None else precip_reading())),
        patch(OPEN_METEO, side_effect=held(make_data())),
        patch(SESSIONS[0], return_value=session),
        patch(SESSIONS[1], return_value=session),
        patch(SESSIONS[2], return_value=session),
        patch(RADAR_ASYNCIO, SimpleNamespace(Lock=asyncio.Lock, sleep=AsyncMock())),
    ):
        yield session


WAIT = "custom_components.swiss_meteo.FIRST_READ_WAIT"


@pytest.fixture
def ready(hass: HomeAssistant, enable_custom_integrations, swiss_now, fake_forecast, all_entities_enabled) -> None:
    """What `setup_integration` prepares, without setting an entry up."""
    mock_component(hass, "recorder")


@pytest.fixture
def prepared(hass: HomeAssistant, ready: None) -> MockConfigEntry:
    """The invented entry with every feed switched on, not set up yet."""
    return make_entry(hass, {**EVERYTHING, "open_meteo": True})


async def test_feeds_that_answer_in_time_are_known_when_the_setup_is_through(hass: HomeAssistant, prepared: MockConfigEntry) -> None:
    """Nothing is unavailable first: what is in force is no news to the triggers after a restart."""
    gate = asyncio.Event()
    gate.set()
    with patch(WAIT, 8.0), held_feeds(gate):
        assert await hass.config_entries.async_setup(prepared.entry_id)
        data = prepared.runtime_data
        for feed in (data.station, data.pollen, data.warnings, data.radar, data.open_meteo, data.fog):
            assert feed is not None and feed.data is not None
        seen = states(hass)
        assert "unavailable" not in seen.values(), seen
        await hass.async_block_till_done(wait_background_tasks=True)


def states(hass: HomeAssistant) -> dict[str, str]:
    return {key: hass.states.get(entity(domain, key)).state for domain, key in WAITING}


async def test_the_entry_is_set_up_with_the_forecast_alone(hass: HomeAssistant, prepared: MockConfigEntry) -> None:
    gate = asyncio.Event()
    with held_feeds(gate) as session:
        async with asyncio.timeout(10):
            assert await hass.config_entries.async_setup(prepared.entry_id)
        await hass.async_block_till_done()

        # no feed has answered, and the setup is through
        assert prepared.state is ConfigEntryState.LOADED
        data = prepared.runtime_data
        for feed in (data.station, data.pollen, data.warnings, data.radar, data.open_meteo, data.fog):
            assert feed is not None and feed.data is None
        assert hass.states.get(entity("sensor", "forecast_run")).state == RUN.isoformat()
        weather = hass.states.get(entity("weather"))
        # the weather entity shows the forecast until the station is there
        assert weather.state == "sunny" and weather.attributes["temperature"] == 5.0
        assert set(states(hass).values()) == {"unavailable"}

        gate.set()
        await hass.async_block_till_done(wait_background_tasks=True)

    now = states(hass)
    assert "unavailable" not in now.values() and "unknown" not in now.values(), now
    assert (now["temperature"], now["warning_level"], now["warning_active"], now["fog"]) == ("7.5", "yellow", "on", "none")
    assert now["station_time"] == (NOW - timedelta(minutes=10)).isoformat()
    assert hass.states.get(entity("weather")).attributes["temperature"] == 7.5
    # nothing was read twice for the start
    assert session.urls().count(WARNINGS_URL) == 1


async def test_a_rain_gauge_that_answers_late_still_decides_the_mowing(hass: HomeAssistant, ready: None, fake_forecast) -> None:
    fake_forecast[1].side_effect = forecast_with(WARM)
    entry = make_entry(hass, {"precip_station": "WAG"})
    gate = asyncio.Event()
    wet = precip_reading()
    wet.rain_3h = 1.4
    with patch(MOWING_SEASON, (1, 12)), held_feeds(gate, precip=wet):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        # nothing measured yet: the forecast decides
        mowing = hass.states.get(entity("binary_sensor", "mowing_weather"))
        assert mowing.state == "on" and mowing.attributes["rain_last_3h"] is None

        gate.set()
        await hass.async_block_till_done(wait_background_tasks=True)
        mowing = hass.states.get(entity("binary_sensor", "mowing_weather"))
        assert mowing.state == "off" and mowing.attributes["rain_last_3h"] == 1.4


async def test_a_feed_that_stays_away_is_reported_and_comes_back(
    hass: HomeAssistant, prepared: MockConfigEntry, freezer, caplog: pytest.LogCaptureFixture
) -> None:
    gate = asyncio.Event()
    gate.set()
    issue_id = f"warnings_unreachable_{ENTRY_ID}"
    issues = ir.async_get(hass)
    with held_feeds(gate, {WARNINGS_URL: FakeResponse(503)}) as session:
        assert await hass.config_entries.async_setup(prepared.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert prepared.state is ConfigEntryState.LOADED
        assert "Entry 0001: warnings feed not readable yet, the warning entities start unavailable" in caplog.text
        assert hass.states.get(entity("binary_sensor", "warning_active")).state == "unavailable"
        # the other feeds are there
        assert hass.states.get(entity("sensor", "temperature")).state == "7.5"
        assert issues.async_get_issue(DOMAIN, issue_id) is None

        # an hour without the feed: the read at the start counted as the first
        for _ in range(5):
            assert issues.async_get_issue(DOMAIN, issue_id) is None
            freezer.tick(timedelta(minutes=10))
            async_fire_time_changed(hass)
            await hass.async_block_till_done(wait_background_tasks=True)
        assert issues.async_get_issue(DOMAIN, issue_id) is not None

        session.routes.update(warning_routes(TWO_WARNINGS))
        freezer.tick(timedelta(minutes=10))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert issues.async_get_issue(DOMAIN, issue_id) is None
    assert hass.states.get(entity("binary_sensor", "warning_active")).state != "unavailable"


async def test_unloading_before_the_feeds_answered_ends_their_reads(hass: HomeAssistant, prepared: MockConfigEntry) -> None:
    gate = asyncio.Event()
    with held_feeds(gate) as session:
        assert await hass.config_entries.async_setup(prepared.entry_id)
        await hass.async_block_till_done()
        data = prepared.runtime_data
        asked = len(session.calls)
        assert asked > 0

        assert await hass.config_entries.async_unload(prepared.entry_id)
        await hass.async_block_till_done()
        assert prepared.state is ConfigEntryState.NOT_LOADED

        # the answers arrive after the entry is gone: nobody takes them
        gate.set()
        await hass.async_block_till_done(wait_background_tasks=True)
        for feed in (data.station, data.pollen, data.warnings, data.radar, data.open_meteo, data.fog):
            assert feed.data is None
        assert len(session.calls) == asked
        assert not [issue_id for domain, issue_id in ir.async_get(hass).issues if domain == DOMAIN]


async def test_reloading_before_the_feeds_answered_reads_them_for_the_new_setup(hass: HomeAssistant, prepared: MockConfigEntry) -> None:
    gate = asyncio.Event()
    with held_feeds(gate):
        assert await hass.config_entries.async_setup(prepared.entry_id)
        await hass.async_block_till_done()
        before = prepared.runtime_data

        assert await hass.config_entries.async_reload(prepared.entry_id)
        await hass.async_block_till_done()
        after = prepared.runtime_data
        assert after is not before and prepared.state is ConfigEntryState.LOADED
        assert set(states(hass).values()) == {"unavailable"}

        gate.set()
        await hass.async_block_till_done(wait_background_tasks=True)
    assert before.station.data is None and before.warnings.data is None
    assert after.station.data is not None and after.warnings.data is not None
    assert "unavailable" not in states(hass).values()
