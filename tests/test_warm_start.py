"""The forecast kept over a restart, the strongest gust of the coming 24
hours, and the statistics rewritten after another weather station was
chosen."""
from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.swiss_meteo.const import DAILY_PARAMS, DATA_PENDING_REWRITE, DOMAIN, HOURLY_PARAMS
from custom_components.swiss_meteo.coordinator import ForecastCoordinator
from custom_components.swiss_meteo.derived import strongest_gust_ahead
from custom_components.swiss_meteo.diagnostics import async_get_config_entry_diagnostics
from custom_components.swiss_meteo.history import GROUPS, HistoryError
from custom_components.swiss_meteo.ogd import OgdUnavailable

from .conftest import ENTRY_ID, NOW, RUN, make_entry
from .feeds import entity, forecast_with, setup_everything

IMPORT = "custom_components.swiss_meteo.async_import_history"
KEY = f"{DOMAIN}.forecast_{ENTRY_ID}"
HOUR = timedelta(hours=1)


def fetched(fetch) -> list[tuple[str, ...]]:
    return [call.args[3] for call in fetch.call_args_list]


def stored(hass_storage, data) -> None:
    hass_storage[KEY] = {"version": 1, "minor_version": 1, "key": KEY, "data": data}


# --- the forecast over a restart ----------------------------------------------


async def test_the_run_is_not_read_again_after_a_restart(hass: HomeAssistant, swiss_now, hass_storage, fake_forecast) -> None:
    _find, fetch = fake_forecast
    entry = make_entry(hass)
    first = ForecastCoordinator(hass, entry)
    await first.async_refresh()
    assert first.restored is False
    await first.async_save_forecast()
    assert hass_storage[KEY]["data"]["point"] == [800100, 2]
    fetch.reset_mock()

    again = ForecastCoordinator(hass, entry)
    await again.async_refresh()
    assert again.last_update_success and again.restored is True
    assert fetch.call_count == 0
    snap = again.data
    assert snap.run == RUN
    assert snap.daily == first.data.daily and snap.hourly == first.data.hourly
    assert (snap.daily_fetched, snap.hourly_fetched) == (NOW, NOW)
    # the one probe for the run is all the restart cost
    assert (snap.last_requests, snap.last_bytes) == (1, 0)


async def test_a_new_run_after_the_restart_is_read(hass: HomeAssistant, swiss_now, hass_storage, fake_forecast, freezer) -> None:
    find, fetch = fake_forecast
    entry = make_entry(hass)
    first = ForecastCoordinator(hass, entry)
    await first.async_refresh()
    await first.async_save_forecast()
    fetch.reset_mock()

    freezer.move_to(NOW + HOUR)
    find.return_value = RUN + HOUR
    again = ForecastCoordinator(hass, entry)
    await again.async_refresh()
    # the days are young enough, the hours come with the new run
    assert fetched(fetch) == [HOURLY_PARAMS]
    assert again.data.run == RUN + HOUR and again.restored is False
    assert set(again.data.daily) == set(DAILY_PARAMS)


async def test_the_kept_run_shows_while_meteoswiss_cannot_be_reached(hass: HomeAssistant, swiss_now, hass_storage, fake_forecast) -> None:
    find, fetch = fake_forecast
    entry = make_entry(hass)
    first = ForecastCoordinator(hass, entry)
    await first.async_refresh()
    await first.async_save_forecast()
    fetch.reset_mock()

    find.side_effect = OgdUnavailable("HTTP 503")
    again = ForecastCoordinator(hass, entry)
    await again.async_refresh()
    assert again.last_update_success and again.restored is True
    assert again.data.run == RUN and fetch.call_count == 0


@pytest.mark.parametrize(
    "change",
    [
        {"point": [120100, 2]},  # another place
        {"hourly_enabled": False},  # read with other settings
        {"extended_enabled": True},
        {"run": (RUN - timedelta(hours=13)).timestamp()},  # too old to show
        {"run": None},
        {"daily": {}},
        {"hourly": "nonsense"},
        {"daily": {"tre200px": [["yesterday", 1.0]]}},
    ],
)
async def test_a_kept_run_that_does_not_fit_is_not_used(hass: HomeAssistant, swiss_now, hass_storage, fake_forecast, change) -> None:
    _find, fetch = fake_forecast
    entry = make_entry(hass)
    first = ForecastCoordinator(hass, entry)
    await first.async_refresh()
    stored(hass_storage, {**first._forecast_to_store(), **change})
    fetch.reset_mock()

    again = ForecastCoordinator(hass, entry)
    await again.async_refresh()
    assert again.last_update_success and again.restored is False
    assert fetched(fetch) == [DAILY_PARAMS, HOURLY_PARAMS]


async def test_a_store_that_is_no_forecast_only_costs_a_read(hass: HomeAssistant, swiss_now, hass_storage, fake_forecast) -> None:
    _find, fetch = fake_forecast
    stored(hass_storage, "nonsense")
    coordinator = ForecastCoordinator(hass, make_entry(hass))
    await coordinator.async_refresh()
    assert coordinator.last_update_success and coordinator.restored is False

    broken = ForecastCoordinator(hass, coordinator.entry)
    with patch.object(broken._forecast_store, "async_load", side_effect=OSError("disk")):
        await broken.async_refresh()
    assert broken.last_update_success and broken.restored is False
    assert fetched(fetch) == [DAILY_PARAMS, HOURLY_PARAMS] * 2


async def test_nothing_is_written_without_a_run(hass: HomeAssistant, swiss_now, hass_storage) -> None:
    coordinator = ForecastCoordinator(hass, make_entry(hass))
    await coordinator.async_save_forecast()
    assert KEY not in hass_storage


async def test_the_run_is_written_rarely_while_running(hass: HomeAssistant, swiss_now, hass_storage, fake_forecast, freezer) -> None:
    """One write is pending at most, six hours after the first read since
    the last write; it then holds the newest run."""
    find, _fetch = fake_forecast
    coordinator = ForecastCoordinator(hass, make_entry(hass))
    await coordinator.async_refresh()
    freezer.move_to(NOW + HOUR)
    find.return_value = RUN + HOUR
    await coordinator.async_refresh()
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert KEY not in hass_storage

    freezer.move_to(NOW + 6 * HOUR + timedelta(minutes=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass_storage[KEY]["data"]["run"] == (RUN + HOUR).timestamp()
    assert coordinator._forecast_save_pending is False


async def test_unloading_writes_the_run_and_removing_drops_it(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    entry = await setup_integration()
    assert KEY not in hass_storage
    assert hass.states.get(entity("sensor", "forecast_run")).attributes["restored"] is False
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["forecast"]["restored"] is False

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass_storage[KEY]["data"]["run"] == RUN.timestamp()

    # set up again: the entities show the kept run
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.forecast.restored is True
    assert hass.states.get(entity("sensor", "forecast_run")).attributes["restored"] is True

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert KEY not in hass_storage


# --- the strongest gust of the coming 24 hours ---------------------------------


async def test_strongest_gust_of_the_coming_24_hours(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    # the run starts at 10:00 local time, it is 11:30: hour 0 has passed,
    # hour 20 is 06:00 tomorrow, hour 30 lies beyond the 24 hours
    fake_forecast[1].side_effect = forecast_with({"fu3010h1": {0: 95.0, 3: 55.0, 20: 70.0, 22: 70.0, 30: 90.0}})
    entry = await setup_integration()
    state = hass.states.get(entity("sensor", "max_gust_next_24h"))
    assert state.state == "70.0"
    assert state.attributes["at"] == "2026-11-09T06:00:00+01:00"
    assert state.attributes["unit_of_measurement"] == "km/h"
    snap = entry.runtime_data.forecast.data
    assert strongest_gust_ahead(snap, 6) == (RUN + 3 * HOUR, 55.0)


async def test_strongest_gust_without_the_hourly_forecast(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration(hourly=False)
    assert hass.states.get(entity("sensor", "max_gust_next_24h")).state == "20.0"
    snap = entry.runtime_data.forecast.data
    snap.companions = {}
    assert strongest_gust_ahead(snap, 24) is None
    entry.runtime_data.forecast.async_set_updated_data(snap)
    await hass.async_block_till_done()
    state = hass.states.get(entity("sensor", "max_gust_next_24h"))
    assert state.state == "unknown" and state.attributes["at"] is None


# --- statistics after another station was chosen --------------------------------


async def test_statistics_are_rewritten_from_the_new_station(hass: HomeAssistant, setup_integration, caplog) -> None:
    hass.data[DATA_PENDING_REWRITE] = {ENTRY_ID: 5}
    answer = {"station": "SMA", "statistics": {"sensor.a": 10, "sensor.b": 10}}
    with patch(IMPORT, AsyncMock(return_value=answer)) as importer, caplog.at_level("INFO"):
        entry = await setup_everything(hass, setup_integration)
        await hass.async_block_till_done(wait_background_tasks=True)
    order = importer.call_args.kwargs
    assert (order["station"], order["precip_station"], order["entry_id"]) == ("SMA", "", ENTRY_ID)
    assert (order["years"], order["resolution"], order["groups"]) == (5, "hourly", set(GROUPS))
    assert hass.data[DATA_PENDING_REWRITE] == {}
    assert "2 statistics rewritten from station SMA, years: 5" in caplog.text

    # asked for once: a later reload does not import again
    importer.reset_mock()
    with patch(IMPORT, AsyncMock(return_value=answer)) as importer:
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert importer.call_count == 0


async def test_the_rain_gauge_keeps_its_statistics(hass: HomeAssistant, setup_integration) -> None:
    """The precipitation of an entry with a precipitation station comes
    from that gauge, which did not change."""
    hass.data[DATA_PENDING_REWRITE] = {ENTRY_ID: 3}
    with patch(IMPORT, AsyncMock(return_value={"station": "SMA", "statistics": {}})) as importer:
        await setup_everything(hass, setup_integration, precip_station="WAG")
        await hass.async_block_till_done(wait_background_tasks=True)
    order = importer.call_args.kwargs
    assert (order["station"], order["precip_station"]) == ("SMA", "")
    assert order["groups"] == set(GROUPS) - {"precipitation"}


async def test_a_rewrite_that_fails_is_reported_and_harms_nothing(hass: HomeAssistant, setup_integration, caplog) -> None:
    hass.data[DATA_PENDING_REWRITE] = {ENTRY_ID: 3}
    with patch(IMPORT, AsyncMock(side_effect=HistoryError("HTTP 503"))):
        entry = await setup_everything(hass, setup_integration)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert "the statistics were not rewritten from the new station" in caplog.text
    assert "HTTP 503" in caplog.text


async def test_no_rewrite_without_a_weather_station(hass: HomeAssistant, setup_integration) -> None:
    hass.data[DATA_PENDING_REWRITE] = {ENTRY_ID: 3}
    with patch(IMPORT, AsyncMock(return_value={})) as importer:
        await setup_integration()
        await hass.async_block_till_done(wait_background_tasks=True)
    assert importer.call_count == 0
    assert hass.data[DATA_PENDING_REWRITE] == {}
