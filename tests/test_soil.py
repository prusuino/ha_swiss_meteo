"""The rain still in the ground, and the watering sensor that asks for it."""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.swiss_meteo.climatology import parse_days
from custom_components.swiss_meteo.const import DOMAIN, PRECIP_COLUMN
from custom_components.swiss_meteo.soil import SoilDay, evaporation_estimate, rain_left

from .climate_files import HEADER, climate_routes
from .conftest import ENTRY_ID
from .feeds import READING, entity, feeds, forecast_with, setup_everything
from .test_measured import reading, restart

TODAY = date(2026, 7, 10)


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 7, 10, hour, minute, tzinfo=dt_util.get_time_zone("Europe/Zurich"))


def days(*rain: float | None, evaporation: float | None = 5.0) -> dict[date, SoilDay]:
    """The days up to yesterday, the last value is yesterday's."""
    return {TODAY - timedelta(days=len(rain) - n): SoilDay(mm, evaporation) for n, mm in enumerate(rain)}


@pytest.mark.parametrize(
    ("fallen", "kept", "today", "hour", "left"),
    [
        (days(0, 0, 0), {}, 0.0, 6, 0.0),
        (days(0, 0, 20), {}, 0.0, 6, 15.0),  # the day of the rain evaporates as well
        (days(20, 0, 0), {}, 0.0, 6, 5.0),
        (days(0, 0, 90), {}, 0.0, 6, 25.0),  # what does not fit runs off
        (days(90, 0, 0), {}, 0.0, 6, 15.0),
        (days(0, 0, 20), {}, 0.0, 20, 10.0),  # by the evening today has taken its share
        (days(0, 0, 0), {}, 12.0, 6, 12.0),  # rain of this morning
        (days(0, 0, None), {}, 0.0, 6, 0.0),
        (days(None, None, None), {}, None, 6, None),  # a station without a rain gauge
        ({}, {}, None, 6, None),
        # yesterday is not in the file before four in the morning
        (days(0, 0), {TODAY - timedelta(days=1): (18.0, True)}, 0.0, 5, 13.0),
        (days(0, 0), {TODAY - timedelta(days=1): (18.0, False)}, 0.0, 5, 13.0),
        # a day seen in part gives way to the file, a whole one does not
        (days(0, 0, 15), {TODAY - timedelta(days=1): (2.0, False)}, 0.0, 6, 10.0),
        (days(0, 0, 15), {TODAY - timedelta(days=1): (9.0, True)}, 0.0, 6, 4.0),
    ],
)
def test_rain_left(fallen: Any, kept: Any, today: float | None, hour: int, left: float | None) -> None:
    if kept and len(fallen) == 2:  # shift: the file ends the day before yesterday
        fallen = {day - timedelta(days=1): row for day, row in fallen.items()}
    assert rain_left(fallen, kept, today, at(hour)) == left


def test_evaporation_from_the_temperatures() -> None:
    assert evaporation_estimate(date(2026, 7, 10), 28.0, 15.0) == pytest.approx(5.5, abs=0.5)
    assert evaporation_estimate(date(2026, 12, 21), 3.0, -1.0) < 0.6
    assert evaporation_estimate(date(2026, 7, 10), None, 15.0) is None
    assert evaporation_estimate(date(2026, 7, 10), 10.0, 15.0) is None


def test_the_file_brings_the_evaporation() -> None:
    body = f"{HEADER};erefaod0\nSMA;07.11.2026 00:00;8;11;4;2.5;0;120;1.7\n".encode()
    assert parse_days(body)[date(2026, 11, 7)]["erefaod0"] == 1.7


def _recent(rain: float) -> bytes:
    rows = [f"SMA;{day:02d}.11.2026 00:00;8;11;4;{mm};0;120;1.0" for day, mm in ((5, 0), (6, 0), (7, rain))]
    return "\n".join([f"{HEADER};erefaod0", *rows, ""]).encode()


@pytest.mark.parametrize(("rain", "needed", "left"), [(0.0, "on", 0.0), (20.0, "off", 18.7)])
async def test_no_watering_after_a_downpour(hass: HomeAssistant, setup_integration, fake_forecast, climate_files, rain: float, needed: str, left: float) -> None:
    fake_forecast[1].side_effect = forecast_with({"tre200px": {0: 28.0}})
    climate_files.routes.update(climate_routes(recent_body=_recent(rain)))
    await setup_everything(hass, setup_integration)
    state = hass.states.get(entity("binary_sensor", "watering_needed"))
    assert state.state == needed
    assert state.attributes["rain_left_in_ground"] == pytest.approx(left, abs=0.4)
    assert state.attributes["precipitation_today"] is not None


# --- the rain of the last days, kept ------------------------------------------


def _day(first: datetime, rows: int, mm: float) -> dict[datetime, dict[str, float | None]]:
    return {first + timedelta(minutes=10 * n): {PRECIP_COLUMN: mm} for n in range(rows)}


async def test_the_last_row_of_a_day_comes_after_midnight(hass: HomeAssistant, setup_integration, freezer, hass_storage) -> None:
    # 01:10 to 23:50 local on the 8th, 0.1 mm each
    start = datetime(2026, 11, 8, 0, 10, tzinfo=UTC)
    evening = _day(start, 137, 0.1)
    freezer.move_to(datetime(2026, 11, 8, 22, 52, tzinfo=UTC))
    entry = await setup_everything(hass, setup_integration, reading=reading(evening))
    measured = entry.runtime_data.measured
    assert date(2026, 11, 8) not in measured.rain_of_days()  # today is not over
    freezer.move_to(datetime(2026, 11, 8, 23, 5, tzinfo=UTC))  # 00:05 local
    whole = _day(start, 138, 0.1)
    with patch(READING, return_value=reading(whole)):
        await entry.runtime_data.station.async_refresh()
        await hass.async_block_till_done()
    assert measured.rain_of_days()[date(2026, 11, 8)] == (13.8, True)
    # a restart keeps it, although the file has begun a new day
    freezer.move_to(datetime(2026, 11, 9, 4, 0, tzinfo=UTC))
    await restart(hass, entry, _day(datetime(2026, 11, 9, 0, 10, tzinfo=UTC), 20, 0.0))
    assert entry.runtime_data.measured.rain_of_days()[date(2026, 11, 8)] == (13.8, True)
    assert hass_storage[f"{DOMAIN}.measured_{ENTRY_ID}"]["data"]["rain_days"]


async def test_the_rain_of_another_station_is_not_taken_over(hass: HomeAssistant, setup_integration, freezer, hass_storage) -> None:
    entry = await setup_everything(hass, setup_integration, reading=reading(_day(datetime(2026, 11, 8, 0, 10, tzinfo=UTC), 60, 0.1)))
    assert await hass.config_entries.async_unload(entry.entry_id)
    stored = hass_storage[f"{DOMAIN}.measured_{ENTRY_ID}"]["data"]
    stored["stations"][PRECIP_COLUMN] = "BER"
    stored["rain_days"] = [["2026-11-07", 30.0, 144]]
    with feeds():
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert date(2026, 11, 7) not in entry.runtime_data.measured.rain_of_days()


async def test_a_damaged_store_of_the_rain(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    entry = await setup_everything(hass, setup_integration)
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass_storage[f"{DOMAIN}.measured_{ENTRY_ID}"]["data"]["rain_days"] = [["nonsense"]]
    with feeds():
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(entity("binary_sensor", "watering_needed")).state in ("on", "off")
