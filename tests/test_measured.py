"""What the stations measured since local midnight: the highest and the
lowest temperature, the strongest gust, the rain and the sunshine. The
figures are kept from the 10-minute rows that are read anyway; the tests
hand the station's file over row by row and look at the sensors."""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.components.sensor import SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.swiss_meteo.const import DOMAIN
from custom_components.swiss_meteo.measured import STORAGE_VERSION, Extreme, MeasuredToday, Total, measured_store, row_day
from custom_components.swiss_meteo.ogd import (
    DAY_COLUMNS,
    OgdError,
    StationReading,
    async_fetch_precip_reading,
    async_fetch_station_reading,
    precip_now_url,
    station_now_url,
)
from custom_components.swiss_meteo.sensor import MEASURED_KEYS

from .conftest import ENTRY_ID, NOW
from .fakes import FakeSession
from .feeds import PRECIP_READING, READING, entity, feeds, setup_everything

TEMP, RAIN, SUN, GUST = DAY_COLUMNS
STORE_KEY = f"{DOMAIN}.measured_{ENTRY_ID}"


def utc(hour: int, minute: int = 0, day: int = 8) -> datetime:
    """A row time in November 2026 (UTC; Swiss time is an hour ahead)."""
    return datetime(2026, 11, day, hour, minute, tzinfo=UTC)


def reading(rows: dict[datetime, dict[str, float | None]], abbr: str = "SMA") -> StationReading:
    """A read of the station's file holding these rows; the newest is the reading."""
    newest = max(rows)
    return StationReading(abbr=abbr, timestamp=newest, values=dict(rows[newest]), rows=rows)


def row(temp: float | None = None, rain: float | None = None, sun: float | None = None, gust: float | None = None) -> dict[str, float | None]:
    return {TEMP: temp, RAIN: rain, SUN: sun, GUST: gust}


# The morning of the invented day, up to the row of 10:20 UTC (11:20 local).
MORNING = {
    utc(22, 50, day=7): row(9.0, 4.0, 0.0, 70.0),   # 23:50 local: the day before
    utc(23, 0, day=7): row(8.5, 2.0, 0.0, 65.0),    # its ten minutes end at local midnight: still the day before
    utc(23, 10, day=7): row(3.0, 0.4, 0.0, 30.0),   # 00:10 local: the first row of the day
    utc(2, 0): row(-1.5, 0.0, 0.0, 12.0),
    utc(2, 10): row(-1.5, 0.0, 0.0, 12.0),
    utc(9, 0): row(6.0, 0.3, 10.0, 41.5),
    utc(9, 10): row(6.5, 0.0, 10.0, 41.5),
    utc(10, 20): row(7.5, 0.2, 4.0, 22.3),
}


def state(hass: HomeAssistant, key: str) -> str:
    return hass.states.get(entity("sensor", f"measured_{key}_today")).state


def attributes(hass: HomeAssistant, key: str) -> dict[str, Any]:
    return dict(hass.states.get(entity("sensor", f"measured_{key}_today")).attributes)


async def read(hass: HomeAssistant, entry: MockConfigEntry, rows: dict[datetime, dict[str, float | None]], gauge: bool = False) -> None:
    """The next read of the station (or of the rain gauge) brings these rows."""
    coordinator = entry.runtime_data.precip if gauge else entry.runtime_data.station
    with patch(PRECIP_READING if gauge else READING, return_value=reading(rows, "WAG" if gauge else "SMA")):
        await coordinator.async_refresh()
        await hass.async_block_till_done()


async def restart(hass: HomeAssistant, entry: MockConfigEntry, rows: dict[datetime, dict[str, float | None]], precip: Any = None) -> None:
    """Unload the entry and set it up again, as a restart does."""
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    with feeds(reading=reading(rows), precip=precip):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)


# --- the day a row belongs to --------------------------------------------------


async def test_a_row_belongs_to_the_day_its_ten_minutes_began_in(hass: HomeAssistant, swiss_now) -> None:
    assert row_day(utc(23, 0, day=7)) == date(2026, 11, 7)  # 23:50 to 24:00 local
    assert row_day(utc(23, 10, day=7)) == date(2026, 11, 8)
    assert row_day(utc(22, 50)) == date(2026, 11, 8)
    assert row_day(utc(23, 0)) == date(2026, 11, 8)
    assert row_day(utc(23, 10)) == date(2026, 11, 9)


async def test_the_day_is_as_long_as_it_is_when_the_clocks_change(hass: HomeAssistant, swiss_now) -> None:
    def rows_of(day: date) -> int:
        start = datetime(day.year, day.month, day.day, tzinfo=UTC) - timedelta(hours=6)
        times = (start + timedelta(minutes=10 * step) for step in range(6 * 36))
        return sum(1 for when in times if row_day(when) == day)

    assert rows_of(date(2026, 11, 8)) == 144
    assert rows_of(date(2026, 10, 25)) == 150  # an hour is lived twice
    assert rows_of(date(2027, 3, 28)) == 138  # an hour is skipped
    # summer time: local midnight is 22:00 UTC
    assert row_day(datetime(2026, 7, 1, 22, 0, tzinfo=UTC)) == date(2026, 7, 1)
    assert row_day(datetime(2026, 7, 1, 22, 10, tzinfo=UTC)) == date(2026, 7, 2)


# --- the rows of the file ------------------------------------------------------


async def test_every_row_of_the_file_is_handed_on() -> None:
    body = (
        "station_abbr;reference_timestamp;tre200s0;ure200s0;rre150z0;sre000z0;fu3010z1\n"
        "BER;08.11.2026 00:00;4.1;80;0.2;0.0;18.4\n"
        "BER;bad;5.0;80;9.0;9.0;99.0\n"
        "BER;08.11.2026 00:10;4.0;81;;0.0;\n"
        "BER;08.11.2026 00:20;3.9;82;0.0;0.0;20.2\n"
    ).encode("latin-1")
    got = await async_fetch_station_reading(FakeSession({station_now_url("BER"): body}), "BER")
    assert got.timestamp == utc(0, 20)
    assert got.rows == {
        utc(0, 0): {TEMP: 4.1, RAIN: 0.2, SUN: 0.0, GUST: 18.4},
        utc(0, 10): {TEMP: 4.0, RAIN: None, SUN: 0.0, GUST: None},
        utc(0, 20): {TEMP: 3.9, RAIN: 0.0, SUN: 0.0, GUST: 20.2},
    }
    # a rain gauge has its one column
    gauge = b"station_abbr;reference_timestamp;rre150z0\nWAG;08.11.2026 00:10;1.1\nWAG;08.11.2026 00:20;0.0\n"
    got = await async_fetch_precip_reading(FakeSession({precip_now_url("WAG"): gauge}), "WAG")
    assert got.rows == {utc(0, 10): {RAIN: 1.1}, utc(0, 20): {RAIN: 0.0}}


# --- the sensors ---------------------------------------------------------------


async def test_the_figures_of_the_day(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_everything(hass, setup_integration, reading=reading(MORNING))
    assert state(hass, "max") == "7.5"
    assert attributes(hass, "max")["at"] == "2026-11-08T11:20:00+01:00"
    assert state(hass, "min") == "-1.5"
    assert attributes(hass, "min")["at"] == "2026-11-08T03:00:00+01:00"  # the earlier of two equal rows
    assert state(hass, "max_gust") == "41.5"
    assert attributes(hass, "max_gust")["at"] == "2026-11-08T10:00:00+01:00"
    # the rows of the day before do not count
    assert state(hass, "precipitation") == "0.9"
    assert attributes(hass, "precipitation")["since"] == "2026-11-08T00:00:00+01:00"
    assert attributes(hass, "precipitation")["measurements"] == 6
    assert float(state(hass, "sunshine")) == pytest.approx(0.4)  # 24 minutes, shown in hours
    assert attributes(hass, "sunshine")["unit_of_measurement"] == "h"
    for key in ("max", "min", "max_gust", "precipitation", "sunshine"):
        assert attributes(hass, key)["station"] == "SMA"
        registered = er.async_get(hass).async_get(entity("sensor", f"measured_{key}_today"))
        assert registered.unique_id == f"{entry.entry_id}_measured_{key}_today"
        assert registered.translation_key == f"measured_{key}_today" and registered.has_entity_name
        assert registered.disabled_by is None


async def test_what_kind_of_figure_each_one_is(hass: HomeAssistant, setup_integration) -> None:
    await setup_everything(hass, setup_integration, reading=reading(MORNING))
    for key, device_class, unit in (("max", "temperature", "°C"), ("min", "temperature", "°C"), ("max_gust", "wind_speed", "km/h")):
        told = attributes(hass, key)
        assert (told["device_class"], told["unit_of_measurement"], told["state_class"]) == (device_class, unit, SensorStateClass.MEASUREMENT)
        assert "last_reset" not in told
    # the sums start anew every day and say when
    for key, device_class in (("precipitation", "precipitation"), ("sunshine", "duration")):
        told = attributes(hass, key)
        assert (told["device_class"], told["state_class"]) == (device_class, SensorStateClass.TOTAL)
        assert told["last_reset"] == "2026-11-08T00:00:00+01:00"
    assert len(MEASURED_KEYS) == 5


async def test_the_same_rows_again_change_nothing(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_everything(hass, setup_integration, reading=reading(MORNING))
    before = {key: state(hass, key) for key in ("max", "min", "max_gust", "precipitation", "sunshine")}
    for _ in range(3):
        await read(hass, entry, MORNING)
    assert {key: state(hass, key) for key in before} == before
    assert attributes(hass, "precipitation")["measurements"] == 6


async def test_a_new_row_is_added_once(hass: HomeAssistant, setup_integration, freezer) -> None:
    entry = await setup_everything(hass, setup_integration, reading=reading(MORNING))
    freezer.move_to(NOW + timedelta(minutes=10))
    later = {**MORNING, utc(10, 30): row(8.1, 0.5, 10.0, 55.0)}
    await read(hass, entry, later)
    await read(hass, entry, later)
    assert state(hass, "max") == "8.1"
    assert state(hass, "max_gust") == "55.0"
    assert state(hass, "precipitation") == "1.4"
    assert float(state(hass, "sunshine")) == pytest.approx(34 / 60, abs=0.01)
    assert attributes(hass, "max")["at"] == "2026-11-08T11:30:00+01:00"


async def test_rows_that_arrive_late_or_out_of_order(hass: HomeAssistant, setup_integration, freezer) -> None:
    entry = await setup_everything(hass, setup_integration, reading=reading(MORNING))
    freezer.move_to(NOW + timedelta(minutes=10))
    # the file now holds a row that was missing before, and one whose value came later
    filled = {
        **MORNING,
        utc(5, 30): row(-4.0, 1.0, 0.0, 80.0),
        utc(9, 10): row(6.5, 0.6, 10.0, 41.5),  # was 0.0 mm
        utc(10, 30): row(7.0, 0.0, 0.0, 10.0),
    }
    # handed over newest first: the order of the rows does not matter
    await read(hass, entry, dict(sorted(filled.items(), reverse=True)))
    assert state(hass, "min") == "-4.0"
    assert attributes(hass, "min")["at"] == "2026-11-08T06:30:00+01:00"
    assert state(hass, "max_gust") == "80.0"
    assert state(hass, "precipitation") == "2.5"
    assert attributes(hass, "precipitation")["measurements"] == 8
    # a read that brings fewer rows takes nothing away
    await read(hass, entry, {utc(10, 30): row(7.0, 0.0, 0.0, 10.0)})
    assert state(hass, "min") == "-4.0"
    assert state(hass, "precipitation") == "2.5"


async def test_a_read_with_the_newest_row_only_still_counts(hass: HomeAssistant, setup_integration) -> None:
    newest = StationReading(abbr="SMA", timestamp=utc(10, 20), values={TEMP: 7.5, RAIN: 0.2, SUN: 4.0, GUST: 22.3, "ure200s0": 74.0})
    await setup_everything(hass, setup_integration, reading=newest)
    assert (state(hass, "max"), state(hass, "min"), state(hass, "precipitation")) == ("7.5", "7.5", "0.2")


async def test_unknown_until_the_first_value_and_zero_once_measured(hass: HomeAssistant, setup_integration) -> None:
    # the station answers, but the row has none of the values yet
    entry = await setup_everything(hass, setup_integration, reading=reading({utc(10, 20): row()}))
    for key in ("max", "min", "max_gust", "precipitation", "sunshine"):
        assert state(hass, key) == "unknown", key
    assert attributes(hass, "precipitation")["measurements"] == 0
    assert attributes(hass, "precipitation")["since"] is None
    assert attributes(hass, "max")["at"] is None
    # measured, and nothing fell: zero is a measurement now
    await read(hass, entry, {utc(10, 20): row(5.0, 0.0, 0.0, 0.0)})
    assert state(hass, "precipitation") == "0.0"
    assert float(state(hass, "sunshine")) == 0.0
    assert state(hass, "max_gust") == "0.0"
    assert state(hass, "max") == "5.0"


async def test_a_value_the_station_does_not_measure_stays_unknown(hass: HomeAssistant, setup_integration) -> None:
    rows = {when: {TEMP: values[TEMP], RAIN: values[RAIN]} for when, values in MORNING.items()}
    await setup_everything(hass, setup_integration, reading=reading(rows))
    assert state(hass, "max") == "7.5"
    assert state(hass, "sunshine") == "unknown"
    assert state(hass, "max_gust") == "unknown"


async def test_not_shown_while_the_station_is_silent(hass: HomeAssistant, setup_integration, freezer) -> None:
    entry = await setup_everything(hass, setup_integration, reading=reading(MORNING))
    freezer.move_to(NOW + timedelta(minutes=40))
    await read(hass, entry, MORNING)  # the file did not move on
    assert state(hass, "max") == "unavailable"
    assert state(hass, "precipitation") == "unavailable"
    # it answers again: the rows it missed are in the file
    freezer.move_to(NOW + timedelta(minutes=50))
    await read(hass, entry, {**MORNING, utc(11, 0): row(9.9, 0.1, 0.0, 5.0), utc(11, 10): row(9.0, 0.0, 0.0, 5.0)})
    assert state(hass, "max") == "9.9"
    assert state(hass, "precipitation") == "1.0"


async def test_local_midnight_starts_the_day_anew(hass: HomeAssistant, setup_integration, freezer) -> None:
    entry = await setup_everything(hass, setup_integration, reading=reading(MORNING))
    evening = {**MORNING, utc(22, 50): row(4.0, 0.0, 0.0, 15.0)}
    freezer.move_to(utc(22, 55))
    await read(hass, entry, evening)
    assert state(hass, "max") == "7.5"
    midnight = utc(23, 0)  # 00:00 local of the 9th
    with feeds(reading=reading(evening)):  # the clock also sets off the next reads
        freezer.move_to(midnight)
        async_fire_time_changed(hass, midnight)
        await hass.async_block_till_done(wait_background_tasks=True)
    for key in ("max", "min", "max_gust", "precipitation", "sunshine"):
        assert state(hass, key) == "unknown", key
    assert attributes(hass, "precipitation")["last_reset"] == "2026-11-09T00:00:00+01:00"
    # the row whose ten minutes ended at midnight belongs to the day that is over
    freezer.move_to(utc(23, 5))
    await read(hass, entry, {**MORNING, utc(22, 50): row(4.0, 0.0, 0.0, 15.0), utc(23, 0): row(3.5, 0.7, 0.0, 14.0)})
    assert state(hass, "max") == "unknown"
    assert state(hass, "precipitation") == "unknown"
    # the first row of the new day
    freezer.move_to(utc(23, 15))
    await read(hass, entry, {utc(23, 0): row(3.5, 0.7, 0.0, 14.0), utc(23, 10): row(3.2, 0.0, 0.0, 9.0)})
    assert (state(hass, "max"), state(hass, "min"), state(hass, "max_gust")) == ("3.2", "3.2", "9.0")
    assert state(hass, "precipitation") == "0.0"
    assert attributes(hass, "precipitation")["since"] == "2026-11-09T00:00:00+01:00"
    assert attributes(hass, "max")["at"] == "2026-11-09T00:10:00+01:00"


async def test_the_day_turns_even_before_midnight_is_noticed(hass: HomeAssistant, setup_integration, freezer) -> None:
    """The figures ask for the day whenever they are read: a read that
    comes before the midnight tick already tells the new day."""
    entry = await setup_everything(hass, setup_integration, reading=reading(MORNING))
    freezer.move_to(utc(23, 15))  # no tick fired
    await read(hass, entry, {**MORNING, utc(23, 10): row(2.0, 0.1, 0.0, 9.0)})
    assert (state(hass, "max"), state(hass, "precipitation")) == ("2.0", "0.1")
    kept = entry.runtime_data.measured
    assert kept.highest(TEMP) == Extreme(2.0, utc(23, 10))
    assert kept.total(RAIN) == Total(0.1, utc(23, 0), 1)
    assert kept.lowest(SUN) == Extreme(0.0, utc(23, 10))
    assert kept.highest("unknown column") is None and kept.lowest("unknown column") is None and kept.total("unknown column") is None


# --- over a restart ------------------------------------------------------------


async def test_a_restart_during_the_day_loses_nothing(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    entry = await setup_everything(hass, setup_integration, reading=reading(MORNING))
    # after the restart the file holds only what came after midnight UTC
    since_utc_midnight = {when: values for when, values in MORNING.items() if when >= utc(0, 0)}
    assert utc(23, 10, day=7) not in since_utc_midnight
    await restart(hass, entry, since_utc_midnight)
    stored = hass_storage[STORE_KEY]
    assert stored["version"] == STORAGE_VERSION
    assert stored["data"]["stations"] == dict.fromkeys(DAY_COLUMNS, "SMA")
    assert [utc(23, 10, day=7).timestamp(), 0.4] in stored["data"]["rows"][RAIN]
    # the rain of 00:10 local is still in the sum, and nothing is counted twice
    assert state(hass, "precipitation") == "0.9"
    assert attributes(hass, "precipitation")["since"] == "2026-11-08T00:00:00+01:00"
    assert attributes(hass, "precipitation")["measurements"] == 6
    assert state(hass, "min") == "-1.5"
    assert state(hass, "max_gust") == "41.5"


async def test_after_a_restart_the_rain_of_the_last_hours_is_handed_back(hass: HomeAssistant, setup_integration, hass_storage, freezer) -> None:
    """After midnight UTC the file no longer reaches three hours back; what
    was kept of the rain and the sunshine fills the hours before it."""
    before = {utc(7, 0): row(5.0, 7.0, 0.0, 9.0), utc(9, 50): row(5.0, 2.0, 10.0, 9.0), utc(10, 20): row(5.0, 0.5, 4.0, 9.0)}
    entry = await setup_everything(hass, setup_integration, reading=reading(before))
    freezer.move_to(NOW + timedelta(minutes=25))
    # the file that is read after the restart begins later
    await restart(hass, entry, {utc(10, 40): row(5.0, 0.0, 3.0, 9.0), utc(10, 50): row(5.0, 0.1, 2.0, 9.0)})
    station = entry.runtime_data.station.data
    assert station.timestamp == utc(10, 50)
    assert (station.rain_3h, station.sun_1h) == (2.6, 9.0)


async def test_the_rows_are_written_a_while_after_a_read(hass: HomeAssistant, setup_integration, hass_storage, freezer) -> None:
    await setup_everything(hass, setup_integration, reading=reading(MORNING))
    assert STORE_KEY not in hass_storage
    with feeds(reading=reading(MORNING)):  # the clock also sets off the next reads
        freezer.tick(timedelta(minutes=6))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert len(hass_storage[STORE_KEY]["data"]["rows"][TEMP]) == 6


async def test_a_restart_on_another_day_starts_clean(hass: HomeAssistant, setup_integration, hass_storage, freezer) -> None:
    entry = await setup_everything(hass, setup_integration, reading=reading(MORNING))
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert len(hass_storage[STORE_KEY]["data"]["rows"][RAIN]) == 6
    freezer.move_to(NOW + timedelta(days=1))
    tomorrow = {utc(10, 10, day=9): row(1.0, None, 0.0, 3.0), utc(10, 20, day=9): row(1.5, None, 0.0, 4.0)}
    with feeds(reading=reading(tomorrow)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert (state(hass, "max"), state(hass, "min"), state(hass, "max_gust")) == ("1.5", "1.0", "4.0")
    assert state(hass, "precipitation") == "unknown"  # no rain value yet today
    assert float(state(hass, "sunshine")) == 0.0
    assert entry.runtime_data.measured.total(RAIN) is None


async def test_another_station_starts_clean(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    entry = await setup_everything(hass, setup_integration, reading=reading(MORNING))
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.config_entries.async_update_entry(entry, data={**entry.data, "station": "BER"})
    await hass.async_block_till_done()
    with feeds(reading=reading({utc(10, 20): row(2.0, 0.0, 0.0, 8.0)}, "BER")):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert (state(hass, "max"), state(hass, "min")) == ("2.0", "2.0")
    assert state(hass, "precipitation") == "0.0"
    assert attributes(hass, "max")["station"] == "BER"


@pytest.mark.parametrize("stored", [
    "nonsense",
    {"rows": {TEMP: [[1.0, 2.0]]}},  # no stations
    {"stations": dict.fromkeys(DAY_COLUMNS, "SMA")},  # no rows
    {"stations": dict.fromkeys(DAY_COLUMNS, "SMA"), "rows": {TEMP: [["yesterday", "cold"]]}},
    {"stations": dict.fromkeys(DAY_COLUMNS, "SMA"), "rows": {TEMP: "all of them"}},
])
async def test_a_store_that_cannot_be_read_only_costs_the_early_hours(hass: HomeAssistant, setup_integration, hass_storage, stored: Any) -> None:
    hass_storage[STORE_KEY] = {"version": STORAGE_VERSION, "minor_version": 1, "key": STORE_KEY, "data": stored}
    await setup_everything(hass, setup_integration, reading=reading(MORNING))
    assert state(hass, "max") == "7.5"
    assert state(hass, "precipitation") == "0.9"


async def test_stored_rows_of_a_column_no_station_measures_are_left(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    early = utc(23, 30, day=7).timestamp()
    hass_storage[STORE_KEY] = {"version": STORAGE_VERSION, "minor_version": 1, "key": STORE_KEY, "data": {
        "stations": {**dict.fromkeys(DAY_COLUMNS, "SMA"), "old": "SMA"},
        "rows": {"old": [[early, 1.0]], TEMP: [[early, -9.0], [utc(22, 0, day=7).timestamp(), -20.0]], RAIN: [[early, 2.0]]},
    }}
    await setup_everything(hass, setup_integration, reading=reading(MORNING))
    assert state(hass, "min") == "-9.0"  # kept from before the restart; the row of the day before is not
    assert state(hass, "precipitation") == "2.9"


async def test_the_store_goes_with_the_entry(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    entry = await setup_everything(hass, setup_integration, reading=reading(MORNING))
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert STORE_KEY in hass_storage
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert STORE_KEY not in hass_storage
    assert measured_store(hass, entry.entry_id).key == STORE_KEY


# --- which station measures what -----------------------------------------------


async def test_the_rain_comes_from_the_rain_gauge(hass: HomeAssistant, setup_integration, freezer) -> None:
    gauge = reading({utc(23, 0, day=7): {RAIN: 9.0}, utc(23, 10, day=7): {RAIN: 1.1}, utc(10, 20): {RAIN: 0.3}}, "WAG")
    entry = await setup_everything(hass, setup_integration, reading=reading(MORNING), precip=gauge, precip_station="WAG")
    assert state(hass, "precipitation") == "1.4"  # not the 0.9 mm of the weather station
    assert attributes(hass, "precipitation")["station"] == "WAG"
    assert attributes(hass, "max")["station"] == "SMA"
    assert state(hass, "max") == "7.5"
    # each station is followed for its own values
    freezer.move_to(NOW + timedelta(minutes=10))
    await read(hass, entry, {utc(10, 30): {RAIN: 0.6}}, gauge=True)
    assert state(hass, "precipitation") == "2.0"
    await read(hass, entry, {**MORNING, utc(10, 30): row(8.0, 5.0, 0.0, 9.0)})
    assert state(hass, "precipitation") == "2.0"
    assert state(hass, "max") == "8.0"


async def test_a_rain_gauge_alone_has_the_rain_only(hass: HomeAssistant, setup_integration) -> None:
    gauge = reading({utc(10, 10): {RAIN: 1.1}, utc(10, 20): {RAIN: 0.3}}, "WAG")
    entry = await setup_everything(hass, setup_integration, precip=gauge, station="", precip_station="WAG")
    assert state(hass, "precipitation") == "1.4"
    for key in ("max", "min", "max_gust", "sunshine"):
        assert hass.states.get(entity("sensor", f"measured_{key}_today")) is None, key
    assert entry.runtime_data.measured.source(TEMP) is None


async def test_no_station_no_figures(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_everything(hass, setup_integration, station="")
    assert entry.runtime_data.measured is None
    for key in ("max", "min", "max_gust", "precipitation", "sunshine"):
        assert hass.states.get(entity("sensor", f"measured_{key}_today")) is None, key


async def test_before_the_first_read(hass: HomeAssistant, setup_integration) -> None:
    """A station that does not answer at the start: the sensors exist and
    are unavailable, as its 10-minute values are."""
    entry = await setup_everything(hass, setup_integration, reading=OgdError("down"))
    assert state(hass, "max") == "unavailable"
    assert state(hass, "precipitation") == "unavailable"
    kept: MeasuredToday = entry.runtime_data.measured
    assert kept.highest(TEMP) is None and kept.total(RAIN) is None
    await read(hass, entry, MORNING)
    assert state(hass, "max") == "7.5"
