"""Fog and low stratus, judged from the station and the stations around
and above it."""
from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from homeassistant.core import HomeAssistant

from custom_components.swiss_meteo.fog import FogCoordinator, Neighbour, judge, pick_ladder
from custom_components.swiss_meteo.ogd import OgdError, Station, StationReading

from .conftest import NOW
from .feeds import entity, feeds, setup_everything, station_reading

FOG = entity("sensor", "fog")
LIST = "custom_components.swiss_meteo.fog.async_fetch_stations"
READ = "custom_components.swiss_meteo.fog.async_fetch_station_reading"
DAYLIGHT = "custom_components.swiss_meteo.fog.FogCoordinator.daylight"

HOME = Station("SMA", "Zürich / Fluntern", "ZH", 556.0, 47.378, 8.566)
KLOTEN = Station("KLO", "Zürich / Kloten", "ZH", 426.0, 47.480, 8.536)
AFFOLTERN = Station("REH", "Zürich / Affoltern", "ZH", 444.0, 47.428, 8.518)
LAEGERN = Station("LAE", "Lägern", "AG", 845.0, 47.482, 8.397)
UETLIBERG = Station("UEB", "Uetliberg", "ZH", 854.0, 47.351, 8.490)
HOERNLI = Station("HOE", "Hörnli", "ZH", 1133.0, 47.371, 8.942)
SAENTIS = Station("SAE", "Säntis", "AR", 2501.0, 47.249, 9.343)  # more than 50 km away
NOWHERE = Station("XXX", "No height", "ZH", None, 47.38, 8.57)
STATIONS = [HOME, KLOTEN, AFFOLTERN, LAEGERN, UETLIBERG, HOERNLI, SAENTIS, NOWHERE]


def reading(abbr: str = "SMA", sun: float | None = 0.0, humidity: float | None = 88.0, rain: float | None = 0.0, rain_3h: float | None = 0.0, minutes_old: int = 10) -> StationReading:
    return StationReading(
        abbr=abbr, timestamp=NOW - timedelta(minutes=minutes_old), values={"ure200s0": humidity, "rre150z0": rain}, rain_3h=rain_3h, sun_1h=sun
    )


def neighbour(station: Station, sun: float | None, above: bool, minutes_old: int = 10) -> Neighbour:
    return Neighbour(station, reading(station.abbr, sun, minutes_old=minutes_old), above)


GREY_BELOW = [neighbour(KLOTEN, 0.0, False), neighbour(AFFOLTERN, 2.0, False)]
SUN_ABOVE = [neighbour(LAEGERN, 0.0, True), neighbour(HOERNLI, 55.0, True)]


def verdict(home: StationReading, others: list[Neighbour], daylight: bool = True, previous: str | None = None) -> tuple[str, str, float | None, float | None]:
    data = judge(home, 556.0, others, daylight, previous, NOW)
    return data.state, data.basis, data.top_min, data.top_max


# --- choosing the stations -------------------------------------------------------


def test_the_ladder_around_a_station() -> None:
    peers, rungs = pick_ladder(HOME, STATIONS)
    # about as high as the station, the nearest first
    assert [s.abbr for s in peers] == ["REH", "KLO"]
    # higher ones a step apart; Uetliberg is as high as Lägern, Säntis too far
    assert [s.abbr for s in rungs] == ["LAE", "HOE"]
    assert pick_ladder(NOWHERE, STATIONS) == ([], [])
    # nothing higher around a summit
    assert pick_ladder(SAENTIS, STATIONS)[1] == []


# --- the judgement ---------------------------------------------------------------


def test_low_stratus_by_day() -> None:
    # grey here and at the neighbours, sun on the Hörnli: the top lies between Lägern and Hörnli
    assert verdict(reading(), GREY_BELOW + SUN_ABOVE) == ("low_stratus", "sunshine", 845.0, 1133.0)
    data = judge(reading(), 556.0, GREY_BELOW + SUN_ABOVE, True, None, NOW)
    assert data.stations[0] == {"station": "KLO", "name": "Zürich / Kloten", "height": 426.0, "sunshine_last_hour": 0.0, "role": "neighbour"}
    assert data.stations[3]["role"] == "above" and data.judged == NOW
    # the station itself in the saturated air: fog, with the same top
    assert verdict(reading(humidity=99.0), GREY_BELOW + SUN_ABOVE) == ("fog", "sunshine", 845.0, 1133.0)
    # no rung below the sunny one: the top lies above the station
    assert verdict(reading(), [*GREY_BELOW, neighbour(HOERNLI, 60.0, True)]) == ("low_stratus", "sunshine", 556.0, 1133.0)


def test_what_is_not_low_stratus() -> None:
    assert verdict(reading(sun=40.0), GREY_BELOW + SUN_ABOVE) == ("none", "sunshine", None, None)
    # overcast: nobody above is in the sun
    assert verdict(reading(), [*GREY_BELOW, neighbour(LAEGERN, 0.0, True), neighbour(HOERNLI, 10.0, True)])[0] == "none"
    # the shadow of a mountain: a neighbour at the same height is in the sun
    assert verdict(reading(), [neighbour(KLOTEN, 50.0, False), neighbour(AFFOLTERN, 0.0, False), *SUN_ABOVE])[0] == "none"
    # no neighbour to confirm it
    assert verdict(reading(), SUN_ABOVE)[0] == "none"
    # the first station in the sun stands far above: a cloud deck, not low stratus
    summit = Station("SUM", "Summit", "GR", 2400.0, 47.3, 8.9)
    assert verdict(reading(), [*GREY_BELOW, neighbour(HOERNLI, 0.0, True), neighbour(summit, 60.0, True)])[0] == "none"
    # rain, dry air
    assert verdict(reading(rain=0.2), GREY_BELOW + SUN_ABOVE)[0] == "none"
    assert verdict(reading(humidity=60.0), GREY_BELOW + SUN_ABOVE)[0] == "none"
    # what the others reported long ago does not count, nor a station without a sunshine value
    old = [neighbour(KLOTEN, 0.0, False, minutes_old=90), neighbour(HOERNLI, 55.0, True, minutes_old=90)]
    assert verdict(reading(), old)[0] == "none"
    assert verdict(reading(), [neighbour(KLOTEN, None, False), *SUN_ABOVE])[0] == "none"
    # a station whose humidity is not measured can still be under the layer
    assert verdict(reading(humidity=None), GREY_BELOW + SUN_ABOVE)[0] == "low_stratus"


def test_fog_from_the_saturated_air() -> None:
    assert verdict(reading(humidity=98.5), []) == ("fog", "humidity", None, None)
    assert verdict(reading(humidity=98.5), [], daylight=False) == ("fog", "humidity", None, None)
    # it rained in the last three hours: wet air, not fog
    assert verdict(reading(humidity=100.0, rain_3h=1.2), [], daylight=False)[0] == "none"
    # a rain gauge that is not there says nothing against fog
    assert verdict(reading(humidity=100.0, rain_3h=None), [], daylight=False)[0] == "fog"
    # by day the sun decides first
    assert verdict(reading(sun=30.0, humidity=99.0), [])[0] == "none"
    # a station without a sunshine sensor: humidity alone
    assert verdict(reading(sun=None, humidity=99.0), []) == ("fog", "humidity", None, None)
    assert verdict(reading(sun=None), [])[0] == "none"


def test_low_stratus_is_kept_through_the_night() -> None:
    assert verdict(reading(), [], daylight=False, previous="low_stratus") == ("low_stratus", "kept", None, None)
    assert verdict(reading(), [], daylight=False, previous="none")[0] == "none"
    assert verdict(reading(), [], daylight=False, previous=None)[0] == "none"
    assert verdict(reading(rain=0.1), [], daylight=False, previous="low_stratus")[0] == "none"
    assert verdict(reading(humidity=55.0), [], daylight=False, previous="low_stratus")[0] == "none"
    # by day it has to show again
    assert verdict(reading(sun=20.0), [], previous="low_stratus")[0] == "none"


# --- the sensor ------------------------------------------------------------------


def answers(sun: dict[str, float | None]):
    async def _read(_session, abbr: str) -> StationReading:
        if abbr not in sun:
            raise OgdError(f"no file for {abbr}")
        return reading(abbr, sun[abbr])

    return _read


async def refresh(hass: HomeAssistant, coordinator: FogCoordinator) -> None:
    await coordinator.async_refresh()
    await hass.async_block_till_done()


async def test_a_sunny_station_reads_nobody_else(hass: HomeAssistant, setup_integration) -> None:
    home = station_reading()
    home.sun_1h = 45.0
    with patch(LIST) as stations, patch(READ) as read:
        await setup_everything(hass, setup_integration, reading=home)
        assert hass.states.get(FOG).state == "none"
        assert hass.states.get(FOG).attributes["basis"] == "sunshine"
        assert stations.call_count == 0 and read.call_count == 0


async def test_no_fog_sensor_without_a_station(hass: HomeAssistant, setup_integration) -> None:
    await setup_integration()
    assert hass.states.get(FOG) is None


async def test_low_stratus_at_the_station(hass: HomeAssistant, setup_integration) -> None:
    home = station_reading(ure200s0=88.0, rre150z0=0.0)
    home.sun_1h, home.rain_3h = 0.0, 0.0
    sun = {"REH": 0.0, "KLO": 0.0, "LAE": None, "HOE": 55.0}  # Lägern measures no sunshine here
    with patch(LIST, return_value=STATIONS) as stations, patch(READ, side_effect=answers(sun)) as read:
        entry = await setup_everything(hass, setup_integration, reading=home)
        state = hass.states.get(FOG)
        assert state.state == "low_stratus"
        assert (state.attributes["top_min"], state.attributes["top_max"], state.attributes["basis"]) == (556.0, 1133.0, "sunshine")
        assert [item["station"] for item in state.attributes["stations"]] == ["REH", "KLO", "HOE"]
        assert state.attributes["options"] == ["none", "fog", "low_stratus"]
        assert read.call_count == 4
        # from now on only the stations that measure sunshine are read, and the list is not read again
        fog = entry.runtime_data.fog
        with feeds(reading=home):
            await refresh(hass, fog)
        assert stations.call_count == 1 and read.call_count == 7
        # the sun comes out at the station: nobody else needs to be read
        home.sun_1h = 35.0
        with feeds(reading=home):
            await refresh(hass, fog)
        assert hass.states.get(FOG).state == "none"
        assert read.call_count == 7


async def test_low_stratus_stays_overnight_and_fog_is_told_by_the_air(hass: HomeAssistant, setup_integration) -> None:
    home = station_reading(ure200s0=88.0, rre150z0=0.0)
    home.sun_1h, home.rain_3h = 0.0, 0.0
    with patch(LIST, return_value=STATIONS), patch(READ, side_effect=answers({"REH": 0.0, "KLO": 0.0, "HOE": 55.0})) as read:
        entry = await setup_everything(hass, setup_integration, reading=home)
        assert hass.states.get(FOG).state == "low_stratus"
        fog = entry.runtime_data.fog
        seen = read.call_count
        with patch(DAYLIGHT, return_value=False):
            await refresh(hass, fog)
            assert hass.states.get(FOG).state == "low_stratus"
            assert hass.states.get(FOG).attributes["basis"] == "kept"
            home.values["ure200s0"] = 99.0
            await refresh(hass, fog)
            assert hass.states.get(FOG).state == "fog"
            home.values["ure200s0"] = 70.0
            await refresh(hass, fog)
            assert hass.states.get(FOG).state == "none"
        assert read.call_count == seen  # nobody is read at night


async def test_lists_and_stations_that_cannot_be_read(hass: HomeAssistant, setup_integration) -> None:
    home = station_reading(ure200s0=88.0, rre150z0=0.0)
    home.sun_1h = 0.0
    with patch(LIST, side_effect=OgdError("no list")) as stations, patch(READ, side_effect=answers({})) as read:
        entry = await setup_everything(hass, setup_integration, reading=home)
        # nothing to compare with: no verdict of low stratus, and no failure
        assert hass.states.get(FOG).state == "none"
        assert read.call_count == 0
        fog = entry.runtime_data.fog
        # the list is tried again; every station fails
        stations.side_effect = None
        stations.return_value = STATIONS
        await refresh(hass, fog)
        assert stations.call_count == 2 and read.call_count == 4
        assert hass.states.get(FOG).state == "none"
        # a station that is not in the list has no ladder
        fog._peers, fog._home = None, None
        stations.return_value = [KLOTEN]
        await refresh(hass, fog)
        assert hass.states.get(FOG).state == "none" and read.call_count == 4


async def test_the_fog_sensor_goes_with_the_station(hass: HomeAssistant, setup_integration, freezer) -> None:
    entry = await setup_everything(hass, setup_integration)
    assert hass.states.get(FOG).state == "none"
    # the station's row gets old
    freezer.move_to(NOW + timedelta(hours=2))
    await refresh(hass, entry.runtime_data.fog)
    assert hass.states.get(FOG).state == "unavailable"


async def test_the_sun_stands_high_enough_around_noon(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_everything(hass, setup_integration)
    fog = entry.runtime_data.fog
    assert fog.daylight(NOW) is True  # 11:30 in November
    assert fog.daylight(NOW.replace(hour=5)) is False  # 06:00
    assert fog.daylight(NOW.replace(hour=15, minute=30)) is False  # 16:30: the sun is low
