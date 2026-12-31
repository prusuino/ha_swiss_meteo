"""The day in one sentence, out of invented hours."""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.swiss_meteo.coordinator import ForecastSnapshot
from custom_components.swiss_meteo.ogd import by_hour_start
from custom_components.swiss_meteo.summary import day_summary, main_weather

from .conftest import NOW
from .feeds import entity, setup_everything

TOMORROW = date(2026, 11, 9)


def day_of(kinds: str, temps: tuple[float, float] = (2.0, 8.0), gust: float = 20.0, mm: float = 1.0) -> ForecastSnapshot:
    """24 hours of tomorrow, a letter each: s sun, p partly, c cloudy, f fog,
    r rain, w snow, t thunderstorm, d a drop, k clear night."""
    codes = {"s": 1, "p": 3, "c": 5, "f": 28, "r": 17, "w": 19, "t": 25, "d": 17, "k": 101}
    sun = {"s": 55.0, "p": 25.0}
    start = dt_util.as_utc(datetime(2026, 11, 9, tzinfo=dt_util.get_default_time_zone()))
    hours = [(start + timedelta(hours=n), kind) for n, kind in enumerate(kinds)]
    hourly = {
        "jww003i0": [(ts, float(codes[k])) for ts, k in hours],
        "rre150h0": [(ts, mm if k in "rwt" else 0.1 if k == "d" else 0.0) for ts, k in hours],
        "sre000h0": [(ts, sun.get(k, 0.0)) for ts, k in hours],
        "gre000h0": [(ts, 200.0 if 8 <= n < 16 else 0.0) for n, (ts, _k) in enumerate(hours)],
        "tre200h0": [(ts, temps[1] if 12 <= n < 15 else temps[0]) for n, (ts, _k) in enumerate(hours)],
        "fu3010h1": [(ts, gust) for ts, _k in hours],
    }
    return ForecastSnapshot(run=NOW, hourly=hourly)


@pytest.mark.parametrize(
    ("kinds", "text"),
    [
        ("c" * 24, "Bewölkt. 2 bis 8 °C."),
        ("f" * 11 + "s" * 6 + "r" * 7, "Bis 11 Uhr Nebel oder Hochnebel, danach sonnig, ab 17 Uhr Regen. 2 bis 8 °C, rund 5 mm Niederschlag."),
        ("k" * 8 + "s" * 8 + "k" * 8, "Sonnig. 2 bis 8 °C."),  # the clear night belongs to the sunny day
        ("c" * 12 + "d" + "c" * 11, "Bewölkt. 2 bis 8 °C."),  # a few drops
        ("c" * 12 + "p" + "c" * 11, "Bewölkt. 2 bis 8 °C."),  # an hour of sun
        ("c" * 14 + "t" * 2 + "c" * 8, "Bis 14 Uhr bewölkt, danach Gewitter, ab 16 Uhr bewölkt. 2 bis 8 °C."),  # short, but wet
        ("rccr" * 6, "Zeitweise Regen. 2 bis 8 °C, rund 8 mm Niederschlag."),
        ("w" * 24, "Schnee. 2 bis 8 °C, rund 16 mm Niederschlag."),
    ],
)
async def test_sentences(hass: HomeAssistant, swiss_now, kinds: str, text: str) -> None:
    summary = day_summary(day_of(kinds), TOMORROW, "de")
    assert summary is not None and summary["text"] == text


async def test_languages_wind_and_signs(hass: HomeAssistant, swiss_now) -> None:
    snap = day_of("c" * 12 + "w" * 12, temps=(-3.2, -0.6), gust=83)
    texts = {lang: day_summary(snap, TOMORROW, lang)["text"] for lang in ("de", "en", "fr", "it", "rm")}
    assert texts["de"] == "Bis 12 Uhr bewölkt, danach Schnee. −3 bis −1 °C, rund 10 mm Niederschlag, Böen bis 85 km/h."
    assert texts["en"] == "Until 12:00 cloudy, then snow. −3 to −1 °C, about 10 mm of precipitation, gusts up to 85 km/h."
    assert texts["fr"].startswith("Nuageux jusqu'à 12 h, puis neige.")
    assert texts["it"].startswith("Nuvoloso fino alle 12, poi neve.")
    assert texts["rm"] == texts["en"]
    assert all(len(text) <= 255 for text in texts.values())


async def test_parts_for_an_automation(hass: HomeAssistant, swiss_now) -> None:
    parts = day_summary(day_of("c" * 17 + "r" * 7), TOMORROW, "de")["parts"]
    assert [(p["from"][11:16], p["to"][11:16], p["weather"]) for p in parts] == [("06:00", "17:00", "cloudy"), ("17:00", "22:00", "rain")]
    assert main_weather(parts) == "cloudy" and main_weather([]) is None


async def test_without_hours_the_daily_symbol_speaks(hass: HomeAssistant, swiss_now) -> None:
    stamp = datetime(2026, 11, 9, tzinfo=dt_util.UTC)
    snap = ForecastSnapshot(run=NOW, daily={"jp2000d0": [(stamp, 1.0)], "tre200pn": [(stamp, 5.0)], "tre200px": [(stamp, 5.2)]})
    assert day_summary(snap, TOMORROW, "de")["text"] == "Sonnig. Um 5 °C."
    snap.daily["jp2000d0"] = [(stamp, 20.0)]
    assert day_summary(snap, TOMORROW, "en")["text"].startswith("Rain.")
    assert day_summary(ForecastSnapshot(run=NOW), TOMORROW, "de") is None


async def test_low_and_high_agree_with_the_daily_forecast(hass: HomeAssistant, swiss_now, freezer) -> None:
    """The hourly means lie between the extremes of the day; the sentence
    shows what the list of days shows, but nothing that is over."""
    stamp = datetime(2026, 11, 9, tzinfo=dt_util.UTC)
    snap = day_of("c" * 24)
    snap.daily = {"tre200pn": [(stamp, 1.0)], "tre200px": [(stamp, 10.0)]}
    snap.hourly["tre200h0"][4] = (snap.hourly["tre200h0"][4][0], 1.4)  # coldest at 04:00
    assert day_summary(snap, TOMORROW, "de")["text"] == "Bewölkt. 1 bis 10 °C."
    freezer.move_to(datetime(2026, 11, 9, 7, 30, tzinfo=dt_util.UTC))  # 08:30, the night is over, noon is not
    assert day_summary(snap, TOMORROW, "de")["text"] == "Bewölkt. 2 bis 10 °C."
    freezer.move_to(datetime(2026, 11, 9, 16, 30, tzinfo=dt_util.UTC))  # 17:30
    assert day_summary(snap, TOMORROW, "de")["text"] == "Bewölkt. Um 2 °C."


async def test_late_in_the_evening_until_midnight(hass: HomeAssistant, swiss_now, freezer) -> None:
    freezer.move_to(datetime(2026, 11, 9, 21, 30, tzinfo=dt_util.UTC))  # 22:30
    parts = day_summary(day_of("c" * 24), TOMORROW, "de")["parts"]
    assert parts[0]["from"][11:16] == "22:00" and parts[0]["to"][:10] == "2026-11-10"


def test_rows_stand_under_the_start_of_their_hour() -> None:
    rows = [(NOW, 1.0)]
    assert by_hour_start("rre150h0", rows) == [(NOW - timedelta(hours=1), 1.0)]
    assert by_hour_start("jww003i0", rows) == [(NOW - timedelta(hours=2), 1.0)]
    for param in ("zprfr0hs", "nprolohs", "tre200px"):  # of a moment, of a day
        assert by_hour_start(param, rows) == rows


async def test_sensors(hass: HomeAssistant, setup_integration) -> None:
    await setup_everything(hass, setup_integration)
    for key in ("today_summary", "tomorrow_summary"):
        state = hass.states.get(entity("sensor", key))
        assert state.state.endswith("°C.") and state.attributes["parts"] and state.attributes["weather"]
    attributes = hass.states.get(entity("sensor", "radar_rain_eta")).attributes
    assert len(attributes["next_hour"]) == 13 and "rain_ends" in attributes
