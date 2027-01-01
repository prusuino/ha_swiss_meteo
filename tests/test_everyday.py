"""The everyday questions (laundry, windscreen, airing at night, watering)
from the hourly forecast, and from the station what the air feels like and
where the pressure is going."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from homeassistant.core import HomeAssistant

from custom_components.swiss_meteo.coordinator import StationCoordinator
from custom_components.swiss_meteo.fog import judge
from custom_components.swiss_meteo.derived import apparent_temperature, pressure_trend
from custom_components.swiss_meteo.ogd import StationReading, async_fetch_station_reading, station_now_url

from .conftest import NOW, RUN, make_entry
from .fakes import FakeSession
from .feeds import READING, entity, forecast_with, precip_reading, setup_everything, station_reading


def state(hass: HomeAssistant, key: str, domain: str = "binary_sensor") -> str:
    return hass.states.get(entity(domain, key)).state


def attributes(hass: HomeAssistant, key: str, domain: str = "binary_sensor") -> dict:
    return dict(hass.states.get(entity(domain, key)).attributes)


# The run starts at 10:00 local time; hour n of a series is 10:00 + n.


async def test_a_dry_cool_november_day(hass: HomeAssistant, setup_integration) -> None:
    await setup_integration()
    # dry from now (11:00) to 20:00, at 5 °C: good enough for the laundry
    assert state(hass, "laundry_weather") == "on"
    laundry = attributes(hass, "laundry_weather")
    assert laundry["dry_hours"] == 9 and laundry["required_hours"] == 4
    assert (laundry["window_start"], laundry["window_end"]) == ("2026-11-08T11:00:00+01:00", "2026-11-08T20:00:00+01:00")
    assert state(hass, "frozen_windscreen") == "off"
    assert attributes(hass, "frozen_windscreen")["morning_minimum"] == 5.0
    assert state(hass, "cool_night") == "off"  # no hot day
    assert state(hass, "watering_needed") == "off"  # no warm day
    assert attributes(hass, "watering_needed")["precipitation_next_48h"] == 0.0


async def test_laundry_needs_four_dry_hours_in_a_row(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    # rain at 14:00, a high chance of rain at 18:00: three dry hours at most
    fake_forecast[1].side_effect = forecast_with({"rre150h0": {4: 0.4}, "rp0003i0": {8: 60.0}})
    await setup_integration()
    assert state(hass, "laundry_weather") == "off"
    laundry = attributes(hass, "laundry_weather")
    assert laundry["dry_hours"] == 3
    assert (laundry["window_start"], laundry["window_end"]) == ("2026-11-08T11:00:00+01:00", "2026-11-08T14:00:00+01:00")


async def test_laundry_does_not_dry_in_the_cold_or_at_night(hass: HomeAssistant, setup_integration, fake_forecast, freezer) -> None:
    fake_forecast[1].side_effect = forecast_with({"tre200h0": dict.fromkeys(range(1, 8), 2.0)})
    await setup_integration()
    # too cold until 18:00, then only two hours are left
    assert attributes(hass, "laundry_weather")["dry_hours"] == 2
    assert state(hass, "laundry_weather") == "off"


async def test_frozen_windscreen_tomorrow_morning(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    # 0.5 °C at 06:00 tomorrow; the frost at 10:00 is after the drive to work
    fake_forecast[1].side_effect = forecast_with({"tre200h0": {20: 0.5, 24: -5.0}})
    await setup_integration()
    assert state(hass, "frozen_windscreen") == "on"
    windscreen = attributes(hass, "frozen_windscreen")
    assert windscreen["threshold"] == 1.0
    assert (windscreen["morning_minimum"], windscreen["morning_minimum_at"]) == (0.5, "2026-11-09T06:00:00+01:00")
    # no frost tonight by the frost sensor's own rule (0 °C before 09:00)
    assert state(hass, "frost_tonight") == "off"
    # the frost trigger picks its entity by the class "cold": only the frost sensor has it
    assert "device_class" not in windscreen
    assert attributes(hass, "frost_tonight")["device_class"] == "cold"


async def test_hot_day_cool_night_and_watering(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    fake_forecast[1].side_effect = forecast_with({"tre200px": {0: 28.0}})
    entry = await setup_integration()
    assert state(hass, "cool_night") == "on"
    night = attributes(hass, "cool_night")
    assert (night["today_high"], night["night_minimum"]) == (28.0, 5.0)
    assert state(hass, "watering_needed") == "on"

    # a warm night, and rain tomorrow
    forecast = entry.runtime_data.forecast
    forecast.data.hourly["tre200h0"] = [(ts, 21.0) for ts, _value in forecast.data.hourly["tre200h0"]]
    forecast.data.hourly["rre150h0"][30] = (forecast.data.hourly["rre150h0"][30][0], 3.5)
    forecast.async_update_listeners()
    await hass.async_block_till_done()
    assert state(hass, "cool_night") == "off"
    assert state(hass, "watering_needed") == "off"
    assert attributes(hass, "watering_needed")["precipitation_next_48h"] == 3.5


async def test_no_everyday_sensors_without_the_hourly_forecast(hass: HomeAssistant, setup_integration) -> None:
    await setup_integration(hourly=False)
    for key in ("laundry_weather", "frozen_windscreen", "cool_night", "watering_needed", "mowing_weather"):
        assert hass.states.get(entity("binary_sensor", key)) is None


async def test_hours_without_values(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration()
    forecast = entry.runtime_data.forecast
    forecast.data.hourly["tre200h0"] = [(ts, None) for ts, _value in forecast.data.hourly["tre200h0"]]
    forecast.data.hourly["rre150h0"] = []
    forecast.async_update_listeners()
    await hass.async_block_till_done()
    assert state(hass, "laundry_weather") == "off"
    assert attributes(hass, "laundry_weather")["window_start"] is None
    assert state(hass, "frozen_windscreen") == "off"
    assert attributes(hass, "frozen_windscreen")["morning_minimum"] is None
    assert state(hass, "watering_needed") == "off"


# --- mowing ------------------------------------------------------------------

MOWING_SEASON = "custom_components.swiss_meteo.binary_sensor.MOWING_MONTHS"
WARM = {"tre200h0": dict.fromkeys(range(12), 14.0)}  # 14 °C from 10:00 to 22:00


async def test_mowing_weather_in_season(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    fake_forecast[1].side_effect = forecast_with(WARM)
    with patch(MOWING_SEASON, (1, 12)):
        await setup_integration()
        # no station: the forecast decides alone
        assert state(hass, "mowing_weather") == "on"
        mowing = attributes(hass, "mowing_weather")
        assert (mowing["dry_hours"], mowing["required_hours"], mowing["from_hour"]) == (9, 2, 10)
        assert (mowing["window_start"], mowing["window_end"]) == ("2026-11-08T11:00:00+01:00", "2026-11-08T20:00:00+01:00")
        assert mowing["rain_last_3h"] is None and mowing["min_temperature"] == 10.0


async def test_no_mowing_out_of_season_or_in_the_cold(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    fake_forecast[1].side_effect = forecast_with(WARM)
    await setup_integration()
    assert state(hass, "mowing_weather") == "off"  # November
    assert attributes(hass, "mowing_weather")["dry_hours"] == 9
    assert attributes(hass, "mowing_weather")["season"] == "3-10"


async def test_mowing_needs_warm_dry_hours(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    # 5 °C all day: dry, but too cold
    with patch(MOWING_SEASON, (1, 12)):
        await setup_integration()
        assert state(hass, "mowing_weather") == "off"
        assert attributes(hass, "mowing_weather")["dry_hours"] == 0


async def test_wet_grass_is_not_mown(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    fake_forecast[1].side_effect = forecast_with(WARM)
    reading = station_reading()
    reading.rain_3h = 0.6
    with patch(MOWING_SEASON, (1, 12)):
        entry = await setup_everything(hass, setup_integration, reading=reading)
        assert state(hass, "mowing_weather") == "off"
        assert attributes(hass, "mowing_weather")["rain_last_3h"] == 0.6
        # three dry hours later
        entry.runtime_data.station.data.rain_3h = 0.0
        entry.runtime_data.forecast.async_update_listeners()
        await hass.async_block_till_done()
        assert state(hass, "mowing_weather") == "on"
        assert attributes(hass, "mowing_weather")["rain_last_3h"] == 0.0


async def test_a_silent_gauge_does_not_decide(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    fake_forecast[1].side_effect = forecast_with(WARM)
    old = station_reading(minutes_old=120)
    old.rain_3h = 4.0
    with patch(MOWING_SEASON, (1, 12)):
        await setup_everything(hass, setup_integration, reading=old)
        assert state(hass, "mowing_weather") == "on"
        assert attributes(hass, "mowing_weather")["rain_last_3h"] is None


async def test_the_rain_gauge_measures_for_the_mowing(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    fake_forecast[1].side_effect = forecast_with(WARM)
    wet = precip_reading()
    wet.rain_3h = 1.4
    with patch(MOWING_SEASON, (1, 12)):
        await setup_everything(hass, setup_integration, precip=wet, precip_station="WAG")
        assert state(hass, "mowing_weather") == "off"
        assert attributes(hass, "mowing_weather")["rain_last_3h"] == 1.4


async def test_rain_of_the_last_three_hours_comes_from_the_file() -> None:
    body = (
        "station_abbr;reference_timestamp;tre200s0;rre150z0\n"
        "BER;08.11.2026 07:20;4.1;5.0\n"   # three hours before the newest row: not counted
        "BER;08.11.2026 07:30;4.1;0.2\n"
        "BER;08.11.2026 09:00;5.0;\n"      # no value
        "BER;bad;5.0;9.0\n"
        "BER;08.11.2026 10:10;6.0;0.3\n"
        "BER;08.11.2026 10:20;6.1;0.0\n"
    ).encode("latin-1")
    reading = await async_fetch_station_reading(FakeSession({station_now_url("BER"): body}), "BER")
    assert reading.rain_3h == 0.5
    # a station that measures no precipitation
    dry = b"station_abbr;reference_timestamp;tre200s0\nBER;08.11.2026 10:20;6.1\n"
    assert (await async_fetch_station_reading(FakeSession({station_now_url("BER"): dry}), "BER")).rain_3h is None


# --- the day in numbers --------------------------------------------------------


async def test_rain_probability_and_strongest_gust(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    # hour 5 is 15:00 today, hour 20 is 06:00 tomorrow; the gust at 10:00 has passed
    fake_forecast[1].side_effect = forecast_with({"rp0003i0": {5: 70.0, 20: 40.0}, "fu3010h1": {0: 90.0, 3: 55.0, 30: 80.0}})
    await setup_integration()
    assert state(hass, "today_precipitation_probability", "sensor") == "70.0"
    assert state(hass, "tomorrow_precipitation_probability", "sensor") == "40.0"
    assert state(hass, "today_max_gust", "sensor") == "55.0"
    assert attributes(hass, "today_max_gust", "sensor")["at"] == "2026-11-08T13:00:00+01:00"
    assert state(hass, "tomorrow_max_gust", "sensor") == "80.0"
    assert attributes(hass, "tomorrow_max_gust", "sensor")["at"] == "2026-11-09T16:00:00+01:00"
    assert attributes(hass, "today_precipitation_probability", "sensor")["unit_of_measurement"] == "%"


async def test_the_day_in_numbers_without_the_hourly_forecast(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration(hourly=False)
    # from the few hourly series read along with the daily forecast
    assert state(hass, "today_precipitation_probability", "sensor") == "10.0"
    assert state(hass, "tomorrow_max_gust", "sensor") == "20.0"
    assert hass.states.get(entity("binary_sensor", "mowing_weather")) is None
    forecast = entry.runtime_data.forecast
    forecast.data.companions = {}
    forecast.async_update_listeners()
    await hass.async_block_till_done()
    assert state(hass, "today_precipitation_probability", "sensor") == "unknown"
    assert state(hass, "today_max_gust", "sensor") == "unknown"
    assert attributes(hass, "today_max_gust", "sensor")["at"] is None


# --- from the station ----------------------------------------------------------


def test_what_the_air_feels_like() -> None:
    assert apparent_temperature(20.0, 50.0, 0.0) == 19.8
    assert apparent_temperature(20.0, 50.0, 18.0) == 16.3  # wind cools
    assert apparent_temperature(30.0, 70.0, 5.0) > 30.0  # humid heat feels hotter
    assert apparent_temperature(-5.0, 80.0, 30.0) < -10.0
    for missing in ((None, 50.0, 0.0), (20.0, None, 0.0), (20.0, 50.0, None)):
        assert apparent_temperature(*missing) is None


def test_pressure_trend_over_three_hours() -> None:
    assert pressure_trend({"pp0qffs0": 1010.0}, {"pp0qffs0": 1008.5}) == (1.5, "rising")
    assert pressure_trend({"pp0qffs0": 1005.0}, {"pp0qffs0": 1008.2}) == (-3.2, "falling_fast")
    assert pressure_trend({"pp0qffs0": 1012.0}, {"pp0qffs0": 1008.5}) == (3.5, "rising_fast")
    assert pressure_trend({"pp0qffs0": 1008.9}, {"pp0qffs0": 1008.5}) == (0.4, "steady")
    assert pressure_trend({"pp0qffs0": 1007.0}, {"pp0qffs0": 1008.5}) == (-1.5, "falling")
    # the first pressure both rows have
    assert pressure_trend({"pp0qffs0": None, "pp0qnhs0": 1020.0}, {"pp0qnhs0": 1019.0}) == (1.0, "rising")
    assert pressure_trend({"prestas0": 950.0}, {"prestas0": 950.0}) == (0.0, "steady")
    assert pressure_trend({"pp0qffs0": 1010.0}, None) is None
    assert pressure_trend({"pp0qffs0": 1010.0}, {"tre200s0": 5.0}) is None


async def test_station_sensors(hass: HomeAssistant, setup_integration) -> None:
    reading = station_reading()
    reading.earlier = {"pp0qnhs0": 1016.0}
    await setup_everything(hass, setup_integration, reading=reading)
    # 7.5 °C, 74 %, 9.4 km/h
    assert state(hass, "apparent_temperature", "sensor") == "4.2"
    assert state(hass, "pressure_trend", "sensor") == "2.2"
    assert attributes(hass, "pressure_trend", "sensor")["tendency"] == "rising"
    assert attributes(hass, "pressure_trend", "sensor")["hours"] == 3


async def test_station_sensors_without_what_they_need(hass: HomeAssistant, setup_integration) -> None:
    await setup_everything(hass, setup_integration, reading=station_reading(ure200s0=None))
    assert state(hass, "apparent_temperature", "sensor") == "unknown"
    assert state(hass, "pressure_trend", "sensor") == "unknown"  # no row three hours back
    assert attributes(hass, "pressure_trend", "sensor")["tendency"] is None


async def test_station_sensors_go_with_the_station(hass: HomeAssistant, setup_integration) -> None:
    await setup_integration()
    assert hass.states.get(entity("sensor", "apparent_temperature")) is None
    assert hass.states.get(entity("sensor", "pressure_trend")) is None


async def test_the_row_three_hours_earlier_comes_from_the_file() -> None:
    body = (
        "station_abbr;reference_timestamp;tre200s0;pp0qffs0\n"
        "BER;08.11.2026 07:10;4.0;1010.0\n"
        "BER;08.11.2026 07:20;4.1;1011.0\n"
        "BER;08.11.2026 10:10;6.0;1013.0\n"
        "BER;08.11.2026 10:20;6.1;1013.5\n"
    ).encode("latin-1")
    reading = await async_fetch_station_reading(FakeSession({station_now_url("BER"): body}), "BER")
    assert reading.values["pp0qffs0"] == 1013.5
    assert reading.earlier == {"tre200s0": 4.1, "pp0qffs0": 1011.0}
    # shortly after midnight UTC the file does not reach three hours back
    short = b"\n".join(body.split(b"\n")[:1] + body.split(b"\n")[3:])
    assert (await async_fetch_station_reading(FakeSession({station_now_url("BER"): short}), "BER")).earlier is None


async def test_after_midnight_the_earlier_row_is_remembered(hass: HomeAssistant, swiss_now, freezer) -> None:
    coordinator = StationCoordinator(hass, make_entry(hass, {"station": "SMA"}))
    start = NOW - timedelta(minutes=10)
    readings = [
        StationReading(abbr="SMA", timestamp=start, values={"pp0qffs0": 1000.0}),
        StationReading(abbr="SMA", timestamp=start + timedelta(hours=1), values={"pp0qffs0": 1001.0}),
        StationReading(abbr="SMA", timestamp=start + timedelta(hours=3), values={"pp0qffs0": 1004.0}),
        StationReading(abbr="SMA", timestamp=start + timedelta(hours=7), values={"pp0qffs0": 1004.0}),
    ]
    seen = []
    for reading in readings:
        freezer.move_to(reading.timestamp + timedelta(minutes=10))
        with patch(READING, return_value=reading):
            await coordinator.async_refresh()
        seen.append(coordinator.data.earlier)
    # nothing to compare with at first, then the row read three hours before
    assert seen == [None, None, {"pp0qffs0": 1000.0}, None]
    assert pressure_trend(readings[2].values, readings[2].earlier) == (4.0, "rising_fast")
    # a row the file itself supplies is kept as it is
    own = StationReading(abbr="SMA", timestamp=start + timedelta(hours=8), values={"pp0qffs0": 1005.0}, earlier={"pp0qffs0": 990.0})
    with patch(READING, return_value=own):
        await coordinator.async_refresh()
    assert coordinator.data.earlier == {"pp0qffs0": 990.0}


def station_file(*rows: tuple[str, float, float], rain: bool = True) -> bytes:
    """The 10-minute file of a station: (time, rain, sunshine) per row."""
    head = "station_abbr;reference_timestamp;tre200s0;sre000z0" + (";rre150z0" if rain else "")
    lines = [f"SMA;{when};4.0;{sun}" + (f";{amount}" if rain else "") for when, amount, sun in rows]
    return ("\n".join([head, *lines]) + "\n").encode("latin-1")


async def test_after_midnight_the_rain_before_it_still_counts(hass: HomeAssistant, swiss_now, freezer) -> None:
    coordinator = StationCoordinator(hass, make_entry(hass, {"station": "SMA"}))
    evening = [("08.11.2026 20:40", 9.0, 0.0), ("08.11.2026 21:30", 1.2, 0.0), ("08.11.2026 23:20", 0.0, 10.0), ("08.11.2026 23:50", 0.3, 4.0)]
    night = [("09.11.2026 00:00", 0.1, 3.0), ("09.11.2026 00:10", 0.0, 2.0)]
    session = FakeSession({station_now_url("SMA"): station_file(*evening)})
    with patch("custom_components.swiss_meteo.coordinator.async_get_clientsession", return_value=session):
        freezer.move_to(datetime(2026, 11, 8, 23, 55, tzinfo=UTC))
        await coordinator.async_refresh()
        assert (coordinator.data.rain_3h, coordinator.data.sun_1h) == (1.5, 14.0)
        # midnight UTC: the file starts anew, the rain and the sun of the evening are still of the last hours
        session.routes[station_now_url("SMA")] = station_file(*night)
        freezer.move_to(datetime(2026, 11, 9, 0, 15, tzinfo=UTC))
        await coordinator.async_refresh()
        assert coordinator.data.timestamp == datetime(2026, 11, 9, 0, 10, tzinfo=UTC)
        assert (coordinator.data.rain_3h, coordinator.data.sun_1h) == (1.6, 19.0)
        # the same file read again changes nothing
        await coordinator.async_refresh()
        assert (coordinator.data.rain_3h, coordinator.data.sun_1h) == (1.6, 19.0)
        # with rain in the last hours, saturated air is not fog
        damp = StationReading(abbr="SMA", timestamp=coordinator.data.timestamp, values={"ure200s0": 100.0, "rre150z0": 0.0}, rain_3h=coordinator.data.rain_3h, sun_1h=None)
        assert judge(damp, 556.0, [], False, None, coordinator.data.timestamp).state == "none"
        # three hours on the evening is out of reach and the file is enough
        session.routes[station_now_url("SMA")] = station_file(*night, ("09.11.2026 02:50", 0.0, 0.0), ("09.11.2026 03:10", 0.0, 0.0))
        freezer.move_to(datetime(2026, 11, 9, 3, 15, tzinfo=UTC))
        await coordinator.async_refresh()
        assert (coordinator.data.rain_3h, coordinator.data.sun_1h) == (0.0, 0.0)


async def test_after_midnight_a_station_without_a_rain_gauge_has_no_rain(hass: HomeAssistant, swiss_now, freezer) -> None:
    coordinator = StationCoordinator(hass, make_entry(hass, {"station": "SMA"}))
    session = FakeSession({station_now_url("SMA"): station_file(("08.11.2026 23:50", 0.0, 4.0), rain=False)})
    with patch("custom_components.swiss_meteo.coordinator.async_get_clientsession", return_value=session):
        freezer.move_to(datetime(2026, 11, 8, 23, 55, tzinfo=UTC))
        await coordinator.async_refresh()
        session.routes[station_now_url("SMA")] = station_file(("09.11.2026 00:10", 0.0, 2.0), rain=False)
        freezer.move_to(datetime(2026, 11, 9, 0, 15, tzinfo=UTC))
        await coordinator.async_refresh()
        assert (coordinator.data.rain_3h, coordinator.data.sun_1h) == (None, 6.0)


# --- slippery ground ---------------------------------------------------------


async def test_a_mild_day_is_not_slippery(hass: HomeAssistant, setup_integration) -> None:
    await setup_integration()
    assert state(hass, "slippery_expected") == "off"
    slippery = attributes(hass, "slippery_expected")
    assert (slippery["window_hours"], slippery["max_temperature"], slippery["wet_hours_before"]) == (18, 0.5, 6)
    assert (slippery["slippery_hours"], slippery["lowest_temperature"], slippery["cause"]) == (0, 5.0, None)
    assert "first_slippery" not in slippery and "device_class" not in slippery


async def test_a_cold_dry_night_is_frost_and_not_ice(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    fake_forecast[1].side_effect = forecast_with({"tre200h0": dict.fromkeys(range(10, 16), -3.0)})
    await setup_integration()
    assert state(hass, "frost_tonight") == "on"
    assert state(hass, "slippery_expected") == "off"
    assert attributes(hass, "slippery_expected")["lowest_temperature"] == -3.0


async def test_what_fell_in_the_evening_freezes_over(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    # rain at 18:00 at 5 °C, then 0.5 °C and below from 20:00 to 22:00
    fake_forecast[1].side_effect = forecast_with({"rre150h0": {8: 0.4}, "tre200h0": {10: 0.5, 11: -1.0, 12: -1.0}})
    await setup_integration()
    assert state(hass, "slippery_expected") == "on"
    slippery = attributes(hass, "slippery_expected")
    assert (slippery["cause"], slippery["causes"], slippery["slippery_hours"]) == ("refreezing", ["refreezing"], 3)
    assert (slippery["first_slippery"], slippery["last_slippery"]) == ("2026-11-08T20:00:00+01:00", "2026-11-08T22:00:00+01:00")
    assert slippery["hours_until_slippery"] == 8


async def test_water_of_seven_hours_ago_has_gone(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    fake_forecast[1].side_effect = forecast_with({"rre150h0": {3: 0.4}, "tre200h0": {10: -1.0}})
    await setup_integration()
    assert state(hass, "slippery_expected") == "off"


async def test_snow_and_freezing_rain_are_told_apart(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    # 16 is a snow symbol, 14 a rain symbol; both hours are below zero and wet
    fake_forecast[1].side_effect = forecast_with(
        {"rre150h0": {4: 1.0, 9: 0.6}, "tre200h0": {4: -0.5, 9: -0.2}, "jww003i0": {4: 16.0, 9: 14.0}}
    )
    await setup_integration()
    slippery = attributes(hass, "slippery_expected")
    assert state(hass, "slippery_expected") == "on"
    assert (slippery["cause"], slippery["causes"]) == ("snow", ["freezing_rain", "snow"])
    assert slippery["first_slippery"] == "2026-11-08T14:00:00+01:00"


async def test_hours_beyond_the_window_do_not_count(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    # 06:00 of the day after is the 20th hour of the run and the 19th from now
    fake_forecast[1].side_effect = forecast_with({"rre150h0": {20: 1.0}, "tre200h0": {20: -2.0}})
    await setup_integration()
    assert state(hass, "slippery_expected") == "off"


async def test_the_evening_rain_still_counts_when_the_next_run_starts_after_it(hass: HomeAssistant, setup_integration, fake_forecast, freezer) -> None:
    fake_forecast[1].side_effect = forecast_with({"rre150h0": {8: 0.4}, "tre200h0": {10: 0.5, 11: -1.0, 12: -1.0}})
    entry = await setup_integration()
    coordinator = entry.runtime_data.forecast
    # 19:20: the run of 19:00 no longer tells of the rain at 18:00
    freezer.move_to(RUN + timedelta(hours=9, minutes=20))
    fake_forecast[0].return_value = RUN + timedelta(hours=9)
    fake_forecast[1].side_effect = forecast_with({"tre200h0": {1: 0.5, 2: -1.0, 3: -1.0}})
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert state(hass, "slippery_expected") == "on"
    slippery = attributes(hass, "slippery_expected")
    assert (slippery["cause"], slippery["slippery_hours"]) == ("refreezing", 3)
    # and it outlives a restart
    assert [amount for _ts, amount in coordinator._forecast_to_store()["wet"]["rre150h0"] if amount] == [0.4]
    # at 01:20 the rain is more than six hours old
    freezer.move_to(RUN + timedelta(hours=15, minutes=20))
    fake_forecast[0].return_value = RUN + timedelta(hours=15)
    fake_forecast[1].side_effect = forecast_with({"tre200h0": {0: -1.0, 1: -1.0}})
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert state(hass, "slippery_expected") == "off"
