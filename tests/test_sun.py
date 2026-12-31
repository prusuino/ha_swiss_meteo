"""Where the sun shines: measured now, expected on a day."""
from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant

from custom_components.swiss_meteo.const import STATIONS_NOW_URL
from custom_components.swiss_meteo.national import NationalData, station_spots
from custom_components.swiss_meteo.ogd import OgdError, OgdUnavailable, Point, Station, forecast_file_url
from custom_components.swiss_meteo.radar import CROP, CROP_RADIUS, next_hour

from .conftest import NOW, RUN
from .fakes import FakeSession
from .feeds import entity, setup_everything

NATIONAL = "custom_components.swiss_meteo.national"
HOME = (47.37, 8.54)
POINTS = [
    Point(2, 800100, "Zürich", "8001", "", 410, 47.37, 8.54),
    Point(2, 643000, "Schwyz", "6430", "", 516, 47.02, 8.65),
    Point(3, 77, "Mythen", "", "", 1898, 47.01, 8.69),  # next to Schwyz
    Point(2, 690000, "Lugano", "6900", "", 273, 46.00, 8.95),
]
STATIONS = [Station("SMA", "Zürich / Fluntern", "ZH", 556, 47.38, 8.57), Station("LUG", "Lugano", "TI", 273, 46.00, 8.96)]


def daily(param: str, values: tuple[float, ...]) -> bytes:
    rows = [f"point_id;point_type_id;Date;{param}"]
    rows += [f"{p.point_id};{p.point_type};202611090000;{v}" for p, v in zip(POINTS, values, strict=True)]
    return "\n".join([*rows, "9;2;202611090000;", "broken"]).encode("latin-1")


FILES = {
    forecast_file_url(RUN, "jp2000d0"): daily("jp2000d0", (28, 2, 1, 1)),
    forecast_file_url(RUN, "tre200px"): daily("tre200px", (4, 9, 3, 12)),
    forecast_file_url(RUN, "tre200pn"): daily("tre200pn", (1, 1, 1, 1)),
    forecast_file_url(RUN, "rka150p0"): daily("rka150p0", (0, 0, 0, 0)),
}


def now_file(sma: str, lug: str, radiation: int = 200) -> bytes:
    stamp = f"{NOW - timedelta(minutes=10):%Y%m%d%H%M}"
    return f"Station/Location;Date;tre200s0;sre000z0;gre000z0\nSMA;{stamp};3.0;{sma};{radiation}\nLUG;{stamp};11.0;{lug};{radiation}\nXXX;{stamp};1;10;1\nSMA;bad;1;1;1".encode()


@pytest.fixture
def lists():
    with (
        patch(f"{NATIONAL}.async_fetch_points", AsyncMock(return_value=POINTS)),
        patch(f"{NATIONAL}.async_fetch_stations", AsyncMock(return_value=STATIONS)),
        patch(f"{NATIONAL}.async_find_latest_run", AsyncMock(return_value=RUN)) as run,
    ):
        yield run


async def test_a_day_to_come(hass: HomeAssistant, swiss_now, lists, freezer) -> None:
    data = NationalData(hass)
    with patch(f"{NATIONAL}.async_get_clientsession", return_value=(session := FakeSession(FILES))):
        result = await data.async_sun_day(*HOME, 1)
        read = len(session.calls) if hasattr(session, "calls") else None
        await data.async_sun_day(*HOME, 1)
        assert read is None or len(session.calls) == read  # kept
        assert (await data.async_sun_day(*HOME, 5))["here"] is None  # a day the files do not hold
    # the Mythen lie too close to Schwyz to be named as well
    assert [(p["name"], p["temperature"], p["symbol"]) for p in result["places"]] == [("Schwyz", 9.0, 2), ("Lugano", 12.0, 1)]
    assert result["date"] == "2026-11-09" and result["here"]["name"] == "Zürich" and not result["here"]["sunny"]
    assert 38 <= result["places"][0]["km"] <= 41
    assert sorted(dot[2] for dot in result["dots"])[0] == 0
    # the files cannot be read: what is held stays for twelve hours, then it is an error
    lists.side_effect = OgdUnavailable("down")
    freezer.tick(timedelta(hours=4))
    with patch(f"{NATIONAL}.async_get_clientsession", return_value=FakeSession({})):
        assert (await data.async_sun_day(*HOME, 1))["places"]
        lists.reset_mock()
        await data.async_sun_day(*HOME, 1)
        assert not lists.called  # not asked again at once
        freezer.tick(timedelta(hours=9))
        with pytest.raises(OgdError):
            await data.async_sun_day(*HOME, 1)


async def test_now(hass: HomeAssistant, swiss_now, lists, freezer) -> None:
    data = NationalData(hass)
    with patch(f"{NATIONAL}.async_get_clientsession", return_value=FakeSession({STATIONS_NOW_URL: now_file("0.0", "10.0")})):
        result = await data.async_sun_now(*HOME)
    assert [p["name"] for p in result["places"]] == ["Lugano"] and not result["night"]
    assert result["here"]["name"] == "Zürich / Fluntern" and result["here"]["minutes"] == 0
    freezer.tick(timedelta(minutes=6))
    with patch(f"{NATIONAL}.async_get_clientsession", return_value=FakeSession({})):
        assert (await data.async_sun_now(*HOME))["places"]  # kept over a failed read
        freezer.tick(timedelta(hours=1))
        with pytest.raises(OgdError):
            await data.async_sun_now(*HOME)


def test_night_and_missing_values() -> None:
    spots, newest, day = station_spots(now_file("0.0", "-", 0), STATIONS, NOW)
    assert [s.name for s in spots] == ["Zürich / Fluntern"] and newest is not None and not day
    assert station_spots(now_file("9", "9"), STATIONS, NOW + timedelta(hours=2)) == ([], None, False)


async def test_websocket(hass: HomeAssistant, setup_integration, hass_ws_client) -> None:
    await setup_everything(hass, setup_integration)
    client = await hass_ws_client(hass)

    async def ask(**msg):
        await client.send_json_auto_id({"type": "swiss_meteo/sun", **msg})
        return await client.receive_json()

    with (
        patch.object(NationalData, "async_sun_now", AsyncMock(return_value={"places": []})),
        patch.object(NationalData, "async_sun_day", AsyncMock(side_effect=OgdUnavailable("down"))) as day,
    ):
        assert (await ask(entity_id=entity("weather")))["result"] == {"places": []}
        assert (await ask(entity_id=entity("weather"), day=2))["error"]["code"] == "unavailable"
        assert day.call_args.args[2] == 2
        assert (await ask(entity_id="weather.other"))["error"]["code"] == "not_found"


def test_the_curve_of_the_next_hour() -> None:
    from array import array

    crop = array("f", [0.0]) * (CROP * CROP)
    crop[CROP_RADIUS * CROP + CROP_RADIUS - 20] = 4.0  # 20 km to the west, moving east at a kilometre a minute
    curve = next_hour(crop, (0.0, 1.0))
    assert [i * 5 for i, rate in enumerate(curve) if rate] == [20] and max(curve) == 4.0
    assert next_hour(crop, None) == [0.0] * 13
