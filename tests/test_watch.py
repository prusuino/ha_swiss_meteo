"""Watched windows: summing a window up, telling what changed between two
runs, the two actions, the event entity and the sensor, and what is kept
across a restart."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from custom_components.swiss_meteo.const import DOMAIN
from custom_components.swiss_meteo.coordinator import ForecastSnapshot
from custom_components.swiss_meteo.diagnostics import async_get_config_entry_diagnostics
from custom_components.swiss_meteo.watch import EVENT_TYPES, MAX_WATCHES, changes, window_summary

from .conftest import ENTRY_ID, NOW, RUN, SUFFIX

KEY = f"swiss_meteo.watches_{ENTRY_ID}"
EVENT = f"event.swiss_meteo_{SUFFIX}_forecast_change"
SENSOR = f"sensor.swiss_meteo_{SUFFIX}_watched_windows"
# Monday afternoon, 14:00 to 18:00 Swiss time — a day after the fixed moment.
START = datetime(2026, 11, 9, 13, 0, tzinfo=UTC)
END = datetime(2026, 11, 9, 17, 0, tzinfo=UTC)
WINDOW = {"name": "Barbecue", "start": "2026-11-09 14:00:00", "end": "2026-11-09 18:00:00"}
# What the fake run says about any four hours.
CALM = {"precipitation": 0.0, "precipitation_probability": 10.0, "temperature_max": 5.0, "temperature_min": 5.0, "gust": 20.0, "sunshine_hours": 2.0}


async def call(hass: HomeAssistant, action: str, **data):
    return await hass.services.async_call(DOMAIN, action, {"entry": ENTRY_ID, **data}, blocking=True, return_response=action == "watch_window")


def new_run(hass: HomeAssistant, entry, **series: float) -> None:
    """Another run arrives: the given hourly parameters take a new value
    for every hour, the run is an hour younger."""
    forecast = entry.runtime_data.forecast
    snap = forecast.data
    for param, value in series.items():
        snap.hourly[param] = [(ts, value) for ts, _ in snap.hourly[param]]
    snap.run = (snap.run or RUN) + timedelta(hours=1)
    forecast.async_update_listeners()


def event(hass: HomeAssistant):
    return hass.states.get(EVENT)


# ------------------------------------------------------------- the summary


def snapshot(hours: int = 8, **series: list[float | None]) -> ForecastSnapshot:
    times = [RUN + timedelta(hours=i) for i in range(hours)]
    hourly = {"tre200h0": list(zip(times, [float(i) for i in range(hours)]))}
    for param, values in series.items():
        hourly[param] = list(zip(times, values))
    return ForecastSnapshot(run=RUN, hourly=hourly)


def test_summary_of_a_window() -> None:
    snap = snapshot(
        rre150h0=[0.0, 0.2, 1.1, None, 0.4, 0.0, 9.0, 9.0], rp0003i0=[5, 10, 60, 40, 20, 5, 90, 90],
        fu3010h1=[10, 30, 45, 62, 20, 10, 99, 99], sre000h0=[60, 30, 0, 0, 15, 60, 60, 60],
    )
    # hours 1 to 4; the end is not part of the window
    summary = window_summary(snap, RUN + timedelta(hours=1), RUN + timedelta(hours=5))
    assert summary == {
        "precipitation": 1.7, "precipitation_probability": 60, "temperature_max": 4.0, "temperature_min": 1.0,
        "gust": 62, "sunshine_hours": 0.8,
    }


def test_summary_needs_every_hour_of_the_window() -> None:
    snap = snapshot()
    # reaches past the end of the run, or began before it
    assert window_summary(snap, RUN + timedelta(hours=6), RUN + timedelta(hours=10)) is None
    assert window_summary(snap, RUN - timedelta(hours=2), RUN + timedelta(hours=2)) is None
    # an hour without a temperature
    snap.hourly["tre200h0"][2] = (RUN + timedelta(hours=2), None)
    assert window_summary(snap, RUN, RUN + timedelta(hours=4)) is None


def test_a_window_takes_the_hours_it_begins_and_ends_in() -> None:
    snap = snapshot()  # hour n has n degrees

    def span(start: timedelta, end: timedelta) -> tuple[float, float] | None:
        summary = window_summary(snap, RUN + start, RUN + end)
        return (summary["temperature_min"], summary["temperature_max"]) if summary else None

    # begins half past: the hour it begins in counts
    assert span(timedelta(hours=1, minutes=30), timedelta(hours=5)) == (1.0, 4.0)
    # ends half past: the hour it ends in counts
    assert span(timedelta(hours=1), timedelta(hours=4, minutes=30)) == (1.0, 4.0)
    assert span(timedelta(hours=1, minutes=30), timedelta(hours=4, minutes=30)) == (1.0, 4.0)
    assert span(timedelta(hours=1, minutes=59, seconds=59), timedelta(hours=2, minutes=0, seconds=1)) == (1.0, 2.0)
    # shorter than an hour
    assert span(timedelta(hours=2, minutes=10), timedelta(hours=2, minutes=40)) == (2.0, 2.0)
    # every hour is still needed: the one it begins in, the one it ends in
    assert span(timedelta(minutes=-30), timedelta(hours=2)) is None
    assert span(timedelta(hours=6, minutes=30), timedelta(hours=8, minutes=1)) is None
    assert span(timedelta(hours=6, minutes=30), timedelta(hours=8)) == (6.0, 7.0)
    snap.hourly["tre200h0"][1] = (RUN + timedelta(hours=1), None)
    assert span(timedelta(hours=1, minutes=30), timedelta(hours=5)) is None


def test_a_window_across_midnight_and_a_change_of_the_clock() -> None:
    zurich = ZoneInfo("Europe/Zurich")

    def run_from(first: datetime) -> ForecastSnapshot:
        return ForecastSnapshot(run=first, hourly={"tre200h0": [(first + timedelta(hours=i), float(i)) for i in range(24)]})

    # an ordinary night: 22:30 to 02:15, the hours of 22, 23, 0, 1 and 2 o'clock
    snap = run_from(datetime(2026, 11, 8, 12, 0, tzinfo=UTC))
    summary = window_summary(snap, datetime(2026, 11, 8, 22, 30, tzinfo=zurich), datetime(2026, 11, 9, 2, 15, tzinfo=zurich))
    assert (summary["temperature_min"], summary["temperature_max"]) == (9.0, 13.0)
    # the night the clock goes back (25 hours): 22:30 to 04:00 is six and a half hours
    snap = run_from(datetime(2026, 10, 24, 12, 0, tzinfo=UTC))
    summary = window_summary(snap, datetime(2026, 10, 24, 22, 30, tzinfo=zurich), datetime(2026, 10, 25, 4, 0, tzinfo=zurich))
    assert (summary["temperature_min"], summary["temperature_max"]) == (8.0, 14.0)
    # the night it goes forward (23 hours): 23:30 to 05:00 is four and a half
    snap = run_from(datetime(2027, 3, 27, 12, 0, tzinfo=UTC))
    summary = window_summary(snap, datetime(2027, 3, 27, 23, 30, tzinfo=zurich), datetime(2027, 3, 28, 5, 0, tzinfo=zurich))
    assert (summary["temperature_min"], summary["temperature_max"]) == (10.0, 14.0)
    # temperatures alone are enough; what is not in the run is left open
    assert window_summary(snapshot(), RUN, RUN + timedelta(minutes=90)) == {
        "precipitation": None, "precipitation_probability": None, "temperature_max": 1.0, "temperature_min": 0.0,
        "gust": None, "sunshine_hours": None,
    }


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [
        ({"precipitation": 0.0}, {"precipitation": 1.0}, ["rain_expected"]),
        ({"precipitation": 0.2}, {"precipitation": 0.9}, []),  # a few tenths are no rain yet
        ({"precipitation": 0.5}, {"precipitation": 4.0}, []),  # neither dry before
        ({"precipitation": 2.0}, {"precipitation": 0.2}, ["rain_cleared"]),
        ({"precipitation": 2.0}, {"precipitation": 0.5}, []),  # not dry enough to say so
        ({"precipitation": 2.0}, {"precipitation": 5.0}, ["more_rain"]),
        ({"precipitation": 8.0}, {"precipitation": 4.5}, ["less_rain"]),
        ({"precipitation": 2.0}, {"precipitation": 4.9}, []),
        ({"precipitation": None}, {"precipitation": 9.0}, []),
        ({"temperature_max": 10.0}, {"temperature_max": 13.0}, ["warmer"]),
        ({"temperature_max": 10.0}, {"temperature_max": 6.5}, ["colder"]),
        ({"temperature_max": 10.0}, {"temperature_max": 12.9}, []),
        ({"gust": 40.0}, {"gust": 60.0}, ["wind_expected"]),
        ({"gust": 60.0}, {"gust": 59.0}, ["wind_cleared"]),
        ({"gust": 61.0}, {"gust": 90.0}, []),
        ({"gust": None}, {"gust": 90.0}, []),
        (
            {"precipitation": 0.0, "temperature_max": 12.0, "gust": 30.0},
            {"precipitation": 6.0, "temperature_max": 7.0, "gust": 75.0},
            ["rain_expected", "colder", "wind_expected"],
        ),
    ],
)
def test_changes_worth_a_word(before, after, expected) -> None:
    assert changes(before, after, 60.0) == expected
    assert set(expected) <= set(EVENT_TYPES)


# ------------------------------------------------- the actions and entities


async def test_watching_a_window(hass: HomeAssistant, setup_integration) -> None:
    await setup_integration()
    sensor = hass.states.get(SENSOR)
    assert sensor.state == "0" and sensor.attributes["windows"] == []
    assert event(hass).state == "unknown" and event(hass).attributes["event_types"] == EVENT_TYPES

    answer = await call(hass, "watch_window", **WINDOW)
    expected = {"name": "Barbecue", "start": "2026-11-09T14:00:00+01:00", "end": "2026-11-09T18:00:00+01:00", "covered": True, **CALM}
    assert answer == expected
    sensor = hass.states.get(SENSOR)
    assert sensor.state == "1" and sensor.attributes["windows"] == [expected]
    # the first look tells nothing
    assert event(hass).state == "unknown"


async def test_a_new_run_changes_the_window(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration()
    await call(hass, "watch_window", **WINDOW)

    # a run that says the same: nothing
    new_run(hass, entry)
    await hass.async_block_till_done()
    assert event(hass).state == "unknown"

    # rain appears: 0.5 mm an hour, two millimetres in the window
    new_run(hass, entry, rre150h0=0.5)
    await hass.async_block_till_done()
    fired = event(hass)
    assert fired.state != "unknown" and fired.attributes["event_type"] == "rain_expected"
    assert fired.attributes["window"] == "Barbecue" and fired.attributes["start"] == "2026-11-09T14:00:00+01:00"
    assert fired.attributes["end"] == "2026-11-09T18:00:00+01:00" and fired.attributes["run"] == (RUN + timedelta(hours=2)).isoformat()
    assert (fired.attributes["precipitation"], fired.attributes["precipitation_before"]) == (2.0, 0.0)
    assert (fired.attributes["temperature_max"], fired.attributes["temperature_max_before"]) == (5.0, 5.0)
    window = hass.states.get(SENSOR).attributes["windows"][0]
    assert window["precipitation"] == 2.0 and window["last_change"] == ["rain_expected"]
    assert window["last_change_at"] == "2026-11-08T11:30:00+01:00"

    # the same run again, and a run that says the same: told once is enough
    first = fired.state
    new_run(hass, entry)
    await hass.async_block_till_done()
    assert event(hass).state == first

    # it clears up again
    new_run(hass, entry, rre150h0=0.0)
    await hass.async_block_till_done()
    assert event(hass).attributes["event_type"] == "rain_cleared" and event(hass).attributes["precipitation_before"] == 2.0


async def test_a_window_that_begins_within_an_hour(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration()
    answer = await call(hass, "watch_window", name="Evening", start="2026-11-09 17:30:00", end="2026-11-09 22:00:00")
    # the hours of 17 to 21 o'clock: five of them
    assert answer == {"name": "Evening", "start": "2026-11-09T17:30:00+01:00", "end": "2026-11-09T22:00:00+01:00", "covered": True, **CALM, "sunshine_hours": 2.5}
    new_run(hass, entry, rre150h0=0.5)
    await hass.async_block_till_done()
    fired = event(hass)
    assert fired.attributes["event_type"] == "rain_expected" and fired.attributes["precipitation"] == 2.5


async def test_a_slow_drift_is_noticed(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration()
    await call(hass, "watch_window", **WINDOW)
    # one kelvin a run: no run differs enough from the one before, the third does from what was told
    for value in (6.0, 7.0):
        new_run(hass, entry, tre200h0=value)
        await hass.async_block_till_done()
        assert event(hass).state == "unknown"
    new_run(hass, entry, tre200h0=8.0)
    await hass.async_block_till_done()
    assert event(hass).attributes["event_type"] == "warmer"
    assert (event(hass).attributes["temperature_max"], event(hass).attributes["temperature_max_before"]) == (8.0, 5.0)


async def test_several_changes_in_one_run(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration()
    await call(hass, "watch_window", **WINDOW)
    seen: list[str] = []
    entry.runtime_data.watches.async_add_event_listener(lambda kind, details: seen.append(kind))
    new_run(hass, entry, rre150h0=2.0, tre200h0=1.0, fu3010h1=80.0)
    await hass.async_block_till_done()
    assert seen == ["rain_expected", "colder", "wind_expected"]
    assert event(hass).attributes["event_type"] == "wind_expected" and event(hass).attributes["gust_before"] == 20.0


async def test_the_gust_threshold_of_the_entry_counts(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration(options={"gust_threshold": 90.0})
    await call(hass, "watch_window", **WINDOW)
    new_run(hass, entry, fu3010h1=80.0)
    await hass.async_block_till_done()
    assert event(hass).state == "unknown"
    new_run(hass, entry, fu3010h1=95.0)
    await hass.async_block_till_done()
    assert event(hass).attributes["event_type"] == "wind_expected"


async def test_a_window_beyond_the_run_waits(hass: HomeAssistant, setup_integration, freezer) -> None:
    entry = await setup_integration()
    # the fake run reaches three days; this one starts on the fifth
    answer = await call(hass, "watch_window", name="Hike", start="2026-11-13 09:00:00", end="2026-11-13 15:00:00")
    assert answer == {"name": "Hike", "start": "2026-11-13T09:00:00+01:00", "end": "2026-11-13T15:00:00+01:00", "covered": False}
    new_run(hass, entry, rre150h0=3.0)
    await hass.async_block_till_done()
    assert event(hass).state == "unknown" and hass.states.get(SENSOR).attributes["windows"][0]["covered"] is False

    # the run reaches it: the first look, rain and all, is where the watching starts
    snap = entry.runtime_data.forecast.data
    first = datetime(2026, 11, 13, 0, 0, tzinfo=UTC)
    for param in list(snap.hourly):
        snap.hourly[param] = [(first + timedelta(hours=i), value) for i, (_, value) in enumerate(snap.hourly[param])]
    new_run(hass, entry)
    await hass.async_block_till_done()
    window = hass.states.get(SENSOR).attributes["windows"][0]
    assert window["covered"] is True and window["precipitation"] == 18.0 and "last_change" not in window
    assert event(hass).state == "unknown"


async def test_windows_are_sorted_replaced_and_dropped(hass: HomeAssistant, setup_integration, freezer) -> None:
    entry = await setup_integration()
    await call(hass, "watch_window", name="Late", start="2026-11-10 08:00:00", end="2026-11-10 10:00:00")
    await call(hass, "watch_window", **WINDOW)
    assert [window["name"] for window in hass.states.get(SENSOR).attributes["windows"]] == ["Barbecue", "Late"]
    # the same name again: another time, one window
    await call(hass, "watch_window", name=" Barbecue ", start="2026-11-09 18:00:00", end="2026-11-09 22:00:00")
    windows = hass.states.get(SENSOR).attributes["windows"]
    assert len(windows) == 2 and windows[0]["start"] == "2026-11-09T18:00:00+01:00"

    await call(hass, "unwatch_window", name="Late")
    assert hass.states.get(SENSOR).state == "1"
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "unwatch_window", name="Late")
    assert err.value.translation_key == "window_unknown" and err.value.translation_placeholders == {"name": "Late"}

    # once its time has passed a window goes by itself
    freezer.move_to(datetime(2026, 11, 9, 21, 0, 1, tzinfo=UTC))
    entry.runtime_data.forecast.async_update_listeners()
    await hass.async_block_till_done()
    assert hass.states.get(SENSOR).state == "0" and entry.runtime_data.watches.watches == {}


async def test_a_window_that_has_begun_keeps_quiet(hass: HomeAssistant, setup_integration, freezer) -> None:
    entry = await setup_integration()
    await call(hass, "watch_window", name="Now", start="2026-11-08 12:00:00", end="2026-11-08 16:00:00")
    # an hour into the window a new run starts after its beginning
    freezer.move_to(NOW + timedelta(hours=2))
    snap = entry.runtime_data.forecast.data
    for param in list(snap.hourly):
        snap.hourly[param] = [(ts, 9.0) for ts, _ in snap.hourly[param] if ts >= NOW + timedelta(hours=1)]
    new_run(hass, entry)
    await hass.async_block_till_done()
    assert event(hass).state == "unknown" and hass.states.get(SENSOR).attributes["windows"][0]["covered"] is False


@pytest.mark.parametrize(
    ("data", "key"),
    [
        ({"name": "  ", "start": "2026-11-09 14:00:00", "end": "2026-11-09 18:00:00"}, "window_name"),
        ({"name": "x", "start": "2026-11-09 18:00:00", "end": "2026-11-09 14:00:00"}, "window_order"),
        ({"name": "x", "start": "2026-11-09 18:00:00", "end": "2026-11-09 18:00:00"}, "window_order"),
        ({"name": "x", "start": "2026-11-07 14:00:00", "end": "2026-11-08 09:00:00"}, "window_past"),
        ({"name": "x", "start": "2026-11-09 14:00:00", "end": "2026-11-11 14:00:01"}, "window_long"),
    ],
)
async def test_windows_that_are_refused(hass: HomeAssistant, setup_integration, data, key) -> None:
    await setup_integration()
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "watch_window", **data)
    assert err.value.translation_key == key and hass.states.get(SENSOR).state == "0"


async def test_a_window_may_have_begun_and_be_two_days_long(hass: HomeAssistant, setup_integration) -> None:
    await setup_integration()
    answer = await call(hass, "watch_window", name="Weekend", start="2026-11-08 08:00:00", end="2026-11-10 08:00:00")
    assert answer["covered"] is False and hass.states.get(SENSOR).state == "1"


async def test_twenty_windows_at_most(hass: HomeAssistant, setup_integration) -> None:
    await setup_integration()
    for number in range(MAX_WATCHES):
        await call(hass, "watch_window", **{**WINDOW, "name": f"Window {number}"})
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "watch_window", **{**WINDOW, "name": "One more"})
    assert err.value.translation_key == "window_count"
    # replacing one of them is still possible
    await call(hass, "watch_window", **{**WINDOW, "name": "Window 3"})
    assert hass.states.get(SENSOR).state == str(MAX_WATCHES)


async def test_no_watching_without_the_hourly_forecast(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration(hourly=False)
    assert entry.runtime_data.watches is None and hass.states.get(SENSOR) is None and event(hass) is None
    for action, data in (("watch_window", WINDOW), ("unwatch_window", {"name": "Barbecue"})):
        with pytest.raises(ServiceValidationError) as err:
            await call(hass, action, **data)
        assert err.value.translation_key == "no_hourly"


async def test_an_entry_that_is_not_loaded(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration()
    await hass.config_entries.async_unload(entry.entry_id)
    for action, data in (("watch_window", WINDOW), ("unwatch_window", {"name": "Barbecue"})):
        with pytest.raises(ServiceValidationError) as err:
            await call(hass, action, **data)
        assert err.value.translation_key == "entry_not_loaded"
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "unwatch_window", {"entry": "nothing", "name": "x"}, blocking=True)


# ------------------------------------------------------------------ storage


def stored(hass_storage, watches) -> None:
    hass_storage[KEY] = {"version": 1, "minor_version": 1, "key": KEY, "data": {"watches": watches}}


async def test_windows_survive_a_reload_and_go_with_the_entry(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    entry = await setup_integration()
    await call(hass, "watch_window", **WINDOW)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass_storage[KEY]["data"] == {"watches": [{"name": "Barbecue", "start": START.timestamp(), "end": END.timestamp(), "told": CALM}]}
    assert hass.states.get(SENSOR).state == "1" and entry.runtime_data.watches.watches["Barbecue"].told == CALM
    assert event(hass).state == "unknown"

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert KEY not in hass_storage


async def test_the_windows_are_written_soon_after_a_change(hass: HomeAssistant, setup_integration, hass_storage, freezer) -> None:
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    await setup_integration()
    await call(hass, "watch_window", **WINDOW)
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert [watch["name"] for watch in hass_storage[KEY]["data"]["watches"]] == ["Barbecue"]


async def test_a_change_during_the_restart_is_told_after_it(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    # told dry before the restart; the run in use says the same but colder by five kelvin
    stored(hass_storage, [{"name": "Barbecue", "start": START.timestamp(), "end": END.timestamp(), "told": {**CALM, "temperature_max": 10.0}}])
    await setup_integration()
    await hass.async_block_till_done()
    fired = event(hass)
    assert fired.attributes["event_type"] == "colder" and fired.attributes["window"] == "Barbecue"
    assert (fired.attributes["temperature_max"], fired.attributes["temperature_max_before"]) == (5.0, 10.0)


async def test_a_stored_window_whose_time_has_passed(hass: HomeAssistant, setup_integration, hass_storage) -> None:
    stored(hass_storage, [{"name": "Gone", "start": (NOW - timedelta(hours=5)).timestamp(), "end": (NOW - timedelta(hours=1)).timestamp(), "told": None}])
    await setup_integration()
    assert hass.states.get(SENSOR).state == "0"


@pytest.mark.parametrize("data", ["nonsense", {"watches": "x"}, {"watches": [{"name": "x"}]}, {"watches": [{"name": "x", "start": 1, "end": 2, "told": 5}]}, {}])
async def test_a_damaged_store_only_costs_the_windows(hass: HomeAssistant, setup_integration, hass_storage, data) -> None:
    hass_storage[KEY] = {"version": 1, "minor_version": 1, "key": KEY, "data": data}
    await setup_integration()
    assert hass.states.get(SENSOR).state == "0"


async def test_diagnostics_name_no_window(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration()
    await call(hass, "watch_window", **WINDOW)
    await call(hass, "watch_window", name="Secret plan", start="2026-11-13 09:00:00", end="2026-11-13 15:00:00")
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["watched_windows"] == {"enabled": True, "count": 2, "covered": 1}
    assert "Secret plan" not in str(result["watched_windows"])
