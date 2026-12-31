"""The local forecast: learning the difference between the user's outdoor
sensor and the forecast, the corrected figures, and how the forecast is
scored a day ahead. Nothing is read from MeteoSwiss for any of it."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from homeassistant.core import HomeAssistant

from custom_components.swiss_meteo import local as local_module
from custom_components.swiss_meteo.coordinator import ForecastSnapshot
from custom_components.swiss_meteo.diagnostics import async_get_config_entry_diagnostics
from custom_components.swiss_meteo.local import (
    CLEAR,
    CLOUDY,
    MEAN_MIN,
    MEMORY,
    READY_AFTER,
    SHRINK,
    Learned,
    LocalCoordinator,
    Mean,
    corrected_series,
    sky_of,
)

from .conftest import ENTRY_ID, NOW, RUN, SUFFIX

SENSOR = "sensor.outside"
KEY = f"swiss_meteo.local_{ENTRY_ID}"
OPTIONS = {"own_temperature": SENSOR}
# The fake run says 5.0 °C for every hour and a clear sky.
FORECAST = 5.0
STEP = timedelta(minutes=20)


def entity(key: str) -> str:
    return f"sensor.swiss_meteo_{SUFFIX}_{key}"


FROST = f"binary_sensor.swiss_meteo_{SUFFIX}_local_frost_tonight"


def measure(hass: HomeAssistant, value: object, unit: str = "°C") -> None:
    hass.states.async_set(SENSOR, str(value), {"unit_of_measurement": unit, "device_class": "temperature"}, force_update=True)


async def run(hass: HomeAssistant, freezer, coordinator: LocalCoordinator, hours: float, value: object, start: datetime = NOW) -> datetime:
    """Let the sensor read `value` three times an hour for `hours` hours;
    returns the moment after the last reading."""
    moment = start
    for _ in range(round(hours * 3)):
        freezer.move_to(moment)
        measure(hass, value)
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        moment += STEP
    return moment


def seeded(hass_storage, **changes) -> None:
    """A store that has compared enough: two kelvin colder than forecast."""
    data = {
        "reference": SENSOR, "point": [800100, 2], "hours_stand_for": "start", "since": (NOW - timedelta(days=5)).timestamp(), "compared": 120,
        "overall": [MEMORY, -2.0], "hours": {}, "bins": {}, "ahead": [], "scores": [],
    }
    data.update(changes)
    hass_storage[KEY] = {"version": 1, "minor_version": 1, "key": KEY, "data": data}


APPLIED = -2.0 * MEMORY / (MEMORY + SHRINK)  # what a full mean of -2.0 adds


# ----------------------------------------------------------------- the means


def test_mean_remembers_the_last_values_only() -> None:
    mean = Mean()
    for _ in range(5):
        mean.add(2.0)
    assert (mean.n, mean.mean) == (5, 2.0)
    assert mean.applied == pytest.approx(2.0 * 5 / (5 + SHRINK))
    for _ in range(200):
        mean.add(-1.0)
    # the two of the beginning has faded
    assert mean.n == MEMORY and mean.mean == pytest.approx(-1.0, abs=0.01)


def test_correction_waits_and_then_takes_the_most_specific_mean() -> None:
    learned = Learned()
    for i in range(READY_AFTER - 1):
        learned.add(i % 24, CLEAR, -2.0, NOW)
    assert not learned.ready and learned.correction(3, CLEAR) is None
    learned.add(23, CLEAR, -2.0, NOW)
    assert learned.ready and learned.since == NOW
    # two values per hour so far: too few for the hour, the overall mean serves
    assert learned.correction(3, CLEAR) == pytest.approx(APPLIED)

    for _ in range(MEAN_MIN):
        learned.add(3, CLOUDY, 1.0, NOW)
    # the hour and sky have their own mean now, and it differs
    assert learned.correction(3, CLOUDY) == pytest.approx(1.0 * MEAN_MIN / (MEAN_MIN + SHRINK))
    # the same hour under a clear sky: the mean of the hour (two of -2, six of +1)
    hour_mean = learned.hours[3]
    assert hour_mean.n == 8 and learned.correction(3, CLEAR) == pytest.approx(hour_mean.applied)
    # an hour never seen
    assert learned.correction(30, CLEAR) == pytest.approx(learned.overall.applied)


def snapshot(symbols: list[float | None], temperatures: list[float | None] | None = None) -> ForecastSnapshot:
    times = [RUN + timedelta(hours=i) for i in range(len(symbols))]
    temps = temperatures if temperatures is not None else [FORECAST] * len(symbols)
    return ForecastSnapshot(run=RUN, hourly={"jww003i0": list(zip(times, symbols)), "tre200h0": list(zip(times, temps))})


def test_sky_from_the_symbol() -> None:
    snap = snapshot([1.0, 5.0, None])
    assert sky_of(snap, RUN) == CLEAR  # sunny
    assert sky_of(snap, RUN + timedelta(hours=1)) == CLOUDY  # overcast
    # no symbol: the last one in force
    assert sky_of(snap, RUN + timedelta(hours=2)) == CLOUDY
    assert sky_of(ForecastSnapshot(), RUN) == CLOUDY


async def test_corrected_series(hass: HomeAssistant) -> None:
    snap = snapshot([1.0, 1.0, 1.0], [5.0, None, 7.04])
    assert corrected_series(snap, Learned()) == []
    learned = Learned(overall=Mean(MEMORY, -2.0), compared=READY_AFTER)
    series = corrected_series(snap, learned)
    assert [value for _, value in series] == [round(5.0 + APPLIED, 1), None, round(7.04 + APPLIED, 1)]
    assert corrected_series(ForecastSnapshot(), learned) == []


# -------------------------------------------------------------- the entities


async def test_no_entities_without_a_sensor_or_without_the_hours(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration()
    assert entry.runtime_data.local is None and hass.states.get(entity("local_temperature")) is None
    assert hass.states.get(FROST) is None


async def test_no_local_forecast_without_the_hourly_forecast(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration(options={**OPTIONS, "hourly": False})
    assert entry.runtime_data.local is None and hass.states.get(entity("local_correction")) is None


async def test_learning_from_nothing(hass: HomeAssistant, setup_integration, freezer) -> None:
    measure(hass, 3.0)
    entry = await setup_integration(options=OPTIONS)
    coordinator = entry.runtime_data.local
    assert coordinator is not None

    # At first everything is there and unknown: nothing has been compared.
    for key in ("local_temperature", "local_night_minimum", "local_tomorrow_min", "local_tomorrow_max", "local_correction", "forecast_error", "local_forecast_error"):
        assert hass.states.get(entity(key)).state == "unknown", key
    assert hass.states.get(FROST).state == "unknown"
    correction = hass.states.get(entity("local_correction"))
    assert correction.attributes["learning"] is True and correction.attributes["hours_compared"] == 0
    assert correction.attributes["hours_needed"] == READY_AFTER and correction.attributes["sensor"] == SENSOR
    assert correction.attributes["sensor_now"] == 3.0 and correction.attributes["unit_of_measurement"] == "K"

    # An hour short of ready: the hour that is still running does not count yet.
    after = await run(hass, freezer, coordinator, READY_AFTER - 1, 3.0)
    assert coordinator.data.learned.compared == READY_AFTER - 1
    assert hass.states.get(entity("local_temperature")).state == "unknown"

    await run(hass, freezer, coordinator, 1, 3.0, start=after)
    learned = coordinator.data.learned
    assert learned.compared == READY_AFTER and learned.ready
    assert learned.overall.mean == pytest.approx(-2.0) and learned.since == NOW.replace(minute=0)
    # Two values per hour of the day are too few for a mean of the hour.
    assert all(mean.n == 2 for mean in learned.hours.values()) and set(learned.bins) == {f"{hour}|{CLEAR}" for hour in range(24)}

    temperature = hass.states.get(entity("local_temperature"))
    assert float(temperature.state) == round(FORECAST + APPLIED, 1) == 3.2
    assert temperature.attributes["official"] == FORECAST and temperature.attributes["learning"] is False
    assert temperature.attributes["correction"] == round(APPLIED, 2)
    assert temperature.attributes["forecast"][0] == {"datetime": "2026-11-10T11:00:00+01:00", "temperature": 3.2, "official": 5.0}
    correction = hass.states.get(entity("local_correction"))
    assert float(correction.state) == round(APPLIED, 2)
    assert correction.attributes["mean_difference"] == -2.0 and correction.attributes["by_hour"]["07"] == -2.0
    assert correction.attributes["learning_since"] == "2026-11-08T11:00:00+01:00"

    # A day ahead the forecast was two kelvin too warm; the corrected one
    # has not been put to the test yet.
    error = hass.states.get(entity("forecast_error"))
    assert float(error.state) == 2.0 and error.attributes["mean_difference"] == -2.0
    assert error.attributes["lead_hours"] == 24 and error.attributes["days"] == 30 and error.attributes["hours_scored"] >= 20
    local_error = hass.states.get(entity("local_forecast_error"))
    assert local_error.state == "unknown" and local_error.attributes["hours_scored"] == 0


async def test_figures_of_the_local_forecast(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    seeded(hass_storage)
    measure(hass, 3.1)
    await setup_integration(options=OPTIONS)

    assert hass.states.get(entity("local_temperature")).state == "3.2"
    night = hass.states.get(entity("local_night_minimum"))
    assert night.state == "3.2" and night.attributes["official"] == FORECAST
    assert night.attributes["at"] == "2026-11-08T11:00:00+01:00"
    for key in ("local_tomorrow_min", "local_tomorrow_max"):
        state = hass.states.get(entity(key))
        assert state.state == "3.2" and state.attributes["official"] == FORECAST, key
        assert state.attributes["unit_of_measurement"] == "°C" and state.attributes["device_class"] == "temperature"
    # 48 hours are listed, each with the official value next to it
    forecast = hass.states.get(entity("local_temperature")).attributes["forecast"]
    assert len(forecast) == 48 and forecast[-1]["datetime"] == "2026-11-10T10:00:00+01:00"

    frost = hass.states.get(FROST)
    assert frost.state == "off" and frost.attributes["night_minimum"] == 3.2
    assert frost.attributes["official_night_minimum"] == FORECAST and frost.attributes["learning"] is False
    assert "device_class" not in frost.attributes  # the frost trigger must not pick it


async def test_local_frost_where_the_forecast_sees_none(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    seeded(hass_storage, overall=[MEMORY, -7.0])
    measure(hass, -2.0)
    await setup_integration(options=OPTIONS)
    frost = hass.states.get(FROST)
    assert frost.state == "on" and frost.attributes["night_minimum"] == round(FORECAST - 7.0 * MEMORY / (MEMORY + SHRINK), 1)
    assert frost.attributes["night_minimum_at"] == "2026-11-08T11:00:00+01:00" and frost.attributes["threshold"] == 0.0
    assert hass.states.get(f"binary_sensor.swiss_meteo_{SUFFIX}_frost_tonight").state == "off"


async def test_a_day_without_enough_hours_has_no_extremes(hass: HomeAssistant, setup_integration, hass_storage, freezer) -> None:
    seeded(hass_storage)
    measure(hass, 3.0)
    entry = await setup_integration(options=OPTIONS)
    # Two days on, the run of three days reaches only into the morning of tomorrow.
    freezer.move_to(NOW + timedelta(days=2))
    measure(hass, 3.0)
    await entry.runtime_data.local.async_refresh()
    await hass.async_block_till_done()
    state = hass.states.get(entity("local_tomorrow_max"))
    assert state.state == "unknown" and state.attributes["official"] is None
    assert hass.states.get(entity("local_temperature")).state == "3.2"


async def test_scoring_a_day_ahead(hass: HomeAssistant, setup_integration, hass_storage, freezer) -> None:
    seeded(hass_storage)
    measure(hass, 3.2)
    entry = await setup_integration(options=OPTIONS)
    coordinator = entry.runtime_data.local
    await run(hass, freezer, coordinator, 28, 3.2)
    data = coordinator.data
    # Measured 3.2 against a forecast of 5.0 and a corrected one of about 3.2.
    assert data.error == pytest.approx(1.8) and data.bias == pytest.approx(-1.8)
    assert data.scored == data.scored_local >= 2
    assert data.error_local is not None and data.error_local < 0.3
    assert hass.states.get(entity("local_forecast_error")).attributes["hours_scored"] == data.scored_local


# ----------------------------------------------------- what is not compared


@pytest.mark.parametrize("value", ["unavailable", "unknown", "warm"])
async def test_a_sensor_without_a_number_is_not_read(hass: HomeAssistant, setup_integration, freezer, value) -> None:
    measure(hass, value)
    entry = await setup_integration(options=OPTIONS)
    coordinator = entry.runtime_data.local
    await run(hass, freezer, coordinator, 3, value)
    assert coordinator.data.measured is None and coordinator.data.learned.compared == 0
    assert hass.states.get(entity("local_correction")).attributes["sensor_now"] is None


async def test_a_sensor_that_does_not_exist_or_went_silent(hass: HomeAssistant, setup_integration, freezer) -> None:
    entry = await setup_integration(options=OPTIONS)
    coordinator = entry.runtime_data.local
    assert coordinator.data.measured is None
    # one reading, then silence: after three hours the state is too old
    measure(hass, 3.0)
    for hours in (0, 2, 4, 6):
        freezer.move_to(NOW + timedelta(hours=hours))
        await coordinator.async_refresh()
        assert (coordinator.data.measured is None) is (hours > 3), hours
    assert coordinator.data.learned.compared == 0


async def test_fahrenheit_is_converted(hass: HomeAssistant, setup_integration) -> None:
    hass.states.async_set(SENSOR, "37.4", {"unit_of_measurement": "°F"})
    entry = await setup_integration(options=OPTIONS)
    assert entry.runtime_data.local.data.measured == pytest.approx(3.0)


async def test_a_wild_difference_is_a_sensor_fault(hass: HomeAssistant, setup_integration, freezer) -> None:
    measure(hass, 40.0)
    entry = await setup_integration(options=OPTIONS)
    coordinator = entry.runtime_data.local
    after = await run(hass, freezer, coordinator, 4, 40.0)
    assert coordinator.data.learned.compared == 0
    # from the next full hour on the sensor is sound again
    await run(hass, freezer, coordinator, 3, 4.0, start=after.replace(minute=0) + timedelta(hours=1))
    assert coordinator.data.learned.compared == 2 and coordinator.data.learned.overall.mean == pytest.approx(-1.0)


async def test_an_hour_the_forecast_did_not_cover_is_skipped(hass: HomeAssistant, setup_integration, freezer) -> None:
    measure(hass, 3.0)
    entry = await setup_integration(options=OPTIONS)
    coordinator = entry.runtime_data.local
    # past the end of the three-day run there is nothing to compare with
    start = RUN + timedelta(hours=73, minutes=10)
    await run(hass, freezer, coordinator, 3, 3.0, start=start)
    assert coordinator.data.learned.compared == 0 and coordinator.data.series == []


# ------------------------------------------------------------------ storage


async def test_what_was_learned_survives_a_reload(hass: HomeAssistant, setup_integration, hass_storage, freezer) -> None:
    measure(hass, 3.0)
    entry = await setup_integration(options=OPTIONS)
    await run(hass, freezer, entry.runtime_data.local, 6, 3.0)

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    stored = hass_storage[KEY]["data"]
    assert stored["reference"] == SENSOR and stored["point"] == [800100, 2] and stored["compared"] == 6
    assert stored["overall"] == [6, pytest.approx(-2.0)] and len(stored["ahead"]) >= 5
    learned = entry.runtime_data.local.data.learned
    assert learned.compared == 6 and learned.hours[12].mean == pytest.approx(-2.0)

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert KEY not in hass_storage


async def test_the_store_is_written_while_running(hass: HomeAssistant, setup_integration, hass_storage, freezer) -> None:
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    measure(hass, 3.0)
    entry = await setup_integration(options=OPTIONS)
    # nothing compared, nothing to write
    await run(hass, freezer, entry.runtime_data.local, 1, 3.0)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert KEY not in hass_storage
    # half an hour after an hour was compared, without an unload
    after = await run(hass, freezer, entry.runtime_data.local, 2, 3.0, start=NOW + timedelta(hours=1))
    freezer.move_to(after + timedelta(minutes=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass_storage[KEY]["data"]["compared"] >= 1


@pytest.mark.parametrize("change", [{"reference": "sensor.other"}, {"point": [1, 2]}, {"hours_stand_for": None}])
async def test_another_sensor_or_point_starts_anew(hass: HomeAssistant, setup_integration, hass_storage, change) -> None:
    seeded(hass_storage, **change)
    measure(hass, 3.0)
    entry = await setup_integration(options=OPTIONS)
    assert entry.runtime_data.local.data.learned.compared == 0
    assert hass.states.get(entity("local_temperature")).state == "unknown"


@pytest.mark.parametrize("damage", [{"overall": "x"}, {"bins": None}, {"scores": [[1]]}, {"compared": None}])
async def test_a_damaged_store_only_costs_the_learning(hass: HomeAssistant, setup_integration, hass_storage, damage) -> None:
    seeded(hass_storage, **damage)
    measure(hass, 3.0)
    entry = await setup_integration(options=OPTIONS)
    assert entry.runtime_data.local.data.learned.compared == 0


async def test_a_store_that_is_no_dict(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    hass_storage[KEY] = {"version": 1, "minor_version": 1, "key": KEY, "data": "nonsense"}
    measure(hass, 3.0)
    entry = await setup_integration(options=OPTIONS)
    assert entry.runtime_data.local.data.learned.compared == 0


async def test_stored_scores_and_forecasts_come_back(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    hour = NOW.replace(minute=0)
    seeded(
        hass_storage,
        hours={"11": [8, -3.0]},
        bins={"11|clear": [7, -4.0]},
        ahead=[[(hour + timedelta(hours=2)).timestamp(), 5.0, None], [(hour + timedelta(hours=3)).timestamp(), 5.0, 3.5]],
        scores=[[(hour - timedelta(hours=5)).timestamp(), -1.0, 0.5], [(hour - timedelta(hours=4)).timestamp(), 3.0, None]],
    )
    measure(hass, 3.0)
    entry = await setup_integration(options=OPTIONS)
    data = entry.runtime_data.local.data
    assert (data.error, data.bias, data.scored) == (2.0, 1.0, 2) and (data.error_local, data.scored_local) == (0.5, 1)
    # 11:30 local is the hour with a mean of its own under a clear sky
    assert data.correction == pytest.approx(-4.0 * 7 / (7 + SHRINK))
    assert hass.states.get(entity("local_temperature")).state == str(round(FORECAST - 4.0 * 7 / (7 + SHRINK), 1))


# ----------------------------------------------------------- the rest of it


async def test_a_new_run_is_corrected_at_once(hass: HomeAssistant, setup_integration, hass_storage, fake_forecast) -> None:
    seeded(hass_storage)
    measure(hass, 3.0)
    entry = await setup_integration(options=OPTIONS)
    forecast = entry.runtime_data.forecast
    forecast.data.hourly["tre200h0"] = [(ts, 9.0) for ts, _ in forecast.data.hourly["tre200h0"]]
    forecast.async_update_listeners()
    await hass.async_block_till_done()
    assert hass.states.get(entity("local_temperature")).state == str(round(9.0 + APPLIED, 1))
    assert hass.states.get(entity("local_temperature")).attributes["official"] == 9.0


async def test_no_forecast_no_local_forecast(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    seeded(hass_storage)
    measure(hass, 3.0)
    entry = await setup_integration(options=OPTIONS)
    coordinator = entry.runtime_data.local
    entry.runtime_data.forecast.data.hourly.pop("tre200h0")
    coordinator.async_forecast_updated()
    await hass.async_block_till_done()
    assert coordinator.data.snapshot is None and hass.states.get(entity("local_temperature")).state == "unknown"
    assert hass.states.get(FROST).state == "unknown"
    # while the forecast itself fails, its corrected figures are unavailable
    entry.runtime_data.forecast.last_update_success = False
    coordinator.async_forecast_updated()
    await hass.async_block_till_done()
    assert hass.states.get(entity("local_temperature")).state == "unavailable"
    assert hass.states.get(FROST).state == "unavailable"


async def test_the_listener_before_the_first_result(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration(options=OPTIONS)
    coordinator = LocalCoordinator(hass, entry, entry.runtime_data.forecast, SENSOR)
    coordinator.async_forecast_updated()  # nothing to show yet, nothing happens
    assert coordinator.data is None
    await coordinator.async_save()  # and nothing to write


async def test_diagnostics(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    seeded(hass_storage, hours={"7": [9, -3.26]})
    measure(hass, 3.0)
    entry = await setup_integration(options=OPTIONS)
    result = (await async_get_config_entry_diagnostics(hass, entry))["local"]
    assert result == {
        "enabled": True, "sensor_readable": True, "hours_compared": 120, "ready": True,
        "since": (NOW - timedelta(days=5)).isoformat(), "overall": -2.0, "by_hour": {"7": -3.26},
        "correction_now": pytest.approx(APPLIED), "scored_hours": 0, "error": None, "error_local": None,
    }


async def test_diagnostics_without_the_local_forecast(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration()
    result = (await async_get_config_entry_diagnostics(hass, entry))["local"]
    assert result["enabled"] is False and result["hours_compared"] is None and result["by_hour"] is None


def test_the_module_reads_nothing() -> None:
    # the promise of the settings text: no session, no request
    source = open(local_module.__file__, encoding="utf-8").read()
    assert "aiohttp" not in source and "async_get_clientsession" not in source
