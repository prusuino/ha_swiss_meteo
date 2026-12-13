"""The three options of the rain triggers and of the rain conditions: the
hours to look ahead, the amount an hour must bring and the chance of rain
it must have. Told with real automations on a registered rain sensor whose
state is set by hand, against the files the automation editor reads, and
once with the sensor of a loaded entry."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er, selector
from homeassistant.helpers.condition import ConditionConfig
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml_dict
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from custom_components.swiss_meteo import condition, trigger
from custom_components.swiss_meteo.binary_sensor import RainExpectedSensor
from custom_components.swiss_meteo.const import DOMAIN
from custom_components.swiss_meteo.derived import ATTR_RAIN_HOURS, RAIN_HOURS_AHEAD, RAIN_WINDOW_HOURS, rain_hours
from custom_components.swiss_meteo.rain_filter import RainFilter

from .conftest import NOW
from .feeds import entity, forecast_with

COMPONENT = Path(__file__).parent.parent / "custom_components" / DOMAIN
LANGUAGES = ("de", "en", "fr", "it")
OPTIONS = ("within_hours", "min_amount", "min_probability")
WITH_OPTIONS = (("triggers", "rain_expected"), ("triggers", "rain_cleared"), ("conditions", "is_rain_expected"), ("conditions", "is_dry"))
MOISTURE = {"device_class": "moisture"}


def _texts(name: str) -> dict[str, Any]:
    return json.loads((COMPONENT / name).read_text(encoding="utf-8"))


def hours(rain: dict[int, float] | None = None, chance: dict[int, float | None] | None = None, default_chance: float | None = 10) -> list[list[float | None]]:
    """What the sensor tells: [amount, chance] for the running hour and the
    48 after it; dry with a 10 % chance unless said otherwise."""
    rain, chance = rain or {}, chance or {}
    return [[rain.get(hour, 0.0), chance.get(hour, default_chance)] for hour in range(RAIN_HOURS_AHEAD + 1)]


def told(state: str, ahead: Any) -> State:
    return State("binary_sensor.rain", state, {**MOISTURE, ATTR_RAIN_HOURS: ahead})


# --- judging the hours ---------------------------------------------------------


def test_the_options_as_a_filter() -> None:
    assert not RainFilter.from_options(None)
    assert not RainFilter.from_options({"behavior": "each"})
    assert RainFilter.from_options({"within_hours": 12}) == RainFilter(12, None, None)
    assert RainFilter.from_options({"min_amount": 1.0})
    assert RainFilter.from_options({"min_probability": 50.0}) == RainFilter(None, None, 50.0)


def test_without_a_window_the_filter_counts_as_the_sensor_does() -> None:
    """The running hour and the six after it, 0.1 mm in an hour."""
    wanted = RainFilter(amount=0.1)
    assert RAIN_WINDOW_HOURS == 6
    assert wanted.expected(told("on", hours({6: 0.1}))) is True
    assert wanted.expected(told("off", hours({7: 5.0}))) is False
    assert wanted.expected(told("off", hours())) is False


def test_the_window() -> None:
    ahead = hours({20: 0.4})
    assert RainFilter(hours=19).expected(told("off", ahead)) is False
    assert RainFilter(hours=20).expected(told("off", ahead)) is True
    assert RainFilter(hours=48).expected(told("off", hours({48: 0.1}))) is True
    assert RainFilter(hours=1).expected(told("on", hours({0: 0.2}))) is True
    assert RainFilter(hours=1).expected(told("on", hours({2: 0.2}))) is False
    # a run that ends before the window does: what is there is judged
    assert RainFilter(hours=48).expected(told("off", hours({3: 0.2})[:5])) is True
    assert RainFilter(hours=48).expected(told("off", hours()[:5])) is False


def test_the_amount_is_the_amount_of_one_hour() -> None:
    wanted = RainFilter(hours=12, amount=2.0)
    assert wanted.expected(told("on", hours({1: 1.9, 2: 1.9, 3: 1.9}))) is False  # 5.7 mm, but no hour with 2
    assert wanted.expected(told("on", hours({4: 2.0}))) is True
    assert wanted.expected(told("on", hours({13: 9.0}))) is False


def test_the_chance_of_rain_belongs_to_the_same_hour() -> None:
    wanted = RainFilter(hours=12, probability=60)
    assert wanted.expected(told("on", hours({3: 0.5}, {3: 60}))) is True
    assert wanted.expected(told("on", hours({3: 0.5}, {3: 59}))) is False
    # the chance is high in one hour, the rain falls in another
    assert wanted.expected(told("on", hours({3: 0.5}, {3: 20, 4: 90}))) is False
    # a high chance alone is not rain: the hour must bring the amount too
    assert wanted.expected(told("off", hours({}, {3: 95}))) is False
    assert RainFilter(amount=1.0, probability=60).expected(told("on", hours({3: 0.5, 5: 1.0}, {3: 90, 5: 70}))) is True


def test_an_hour_without_a_chance_is_judged_by_its_amount() -> None:
    wanted = RainFilter(probability=80)
    assert wanted.expected(told("on", hours({2: 0.3}, default_chance=None))) is True
    assert wanted.expected(told("off", hours(default_chance=None))) is False


@pytest.mark.parametrize("state", [
    State("binary_sensor.rain", "on", MOISTURE),  # tells no hours
    told("unavailable", hours({1: 1.0})),
    told("unknown", hours({1: 1.0})),
    told("on", "soon"),
    told("on", None),
])
def test_a_sensor_that_tells_no_hours_is_no_judgement(state: State) -> None:
    assert RainFilter(hours=12).expected(state) is None


def test_hours_that_make_no_sense_do_not_count() -> None:
    wanted = RainFilter(hours=12)
    assert wanted.expected(told("on", [[None, 90], "wet", [1.0], [True, 90], ["1.0", 90]])) is False
    assert wanted.expected(told("on", [[None, 90], (0.4, "high")])) is True


# --- the files the automation editor reads -------------------------------------


@pytest.mark.parametrize(("group", "key"), WITH_OPTIONS)
def test_the_editor_offers_the_three_options(group: str, key: str) -> None:
    fields = load_yaml_dict(str(COMPONENT / f"{group}.yaml"))[key]["fields"]
    assert list(fields) == ["behavior", "for", *OPTIONS]
    for name in OPTIONS:
        assert fields[name]["required"] is False and "default" not in fields[name], name
    assert fields["within_hours"]["selector"]["number"] == {"min": 1, "max": RAIN_HOURS_AHEAD, "step": 1, "mode": "box", "unit_of_measurement": "h"}
    assert fields["min_amount"]["selector"]["number"] == {"min": 0.1, "max": 100, "step": 0.1, "mode": "box", "unit_of_measurement": "mm"}
    assert fields["min_probability"]["selector"]["number"] == {"min": 1, "max": 100, "step": 1, "mode": "slider", "unit_of_measurement": "%"}
    for field in fields.values():
        selector.validate_selector(field["selector"])


@pytest.mark.parametrize("group", ["triggers", "conditions"])
def test_the_radar_entries_did_not_get_the_options(group: str) -> None:
    described = load_yaml_dict(str(COMPONENT / f"{group}.yaml"))
    for key in ("rain_starting", "rain_started", "rain_stopped", "is_raining", "is_not_raining", "is_rain_approaching"):
        if key in described:
            assert list(described[key]["fields"]) == ["behavior", "for"], key


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_option_has_a_text_in_every_language(language: str) -> None:
    texts = _texts(f"translations/{language}.json")
    for group, key in WITH_OPTIONS:
        fields = texts[group][key]["fields"]
        assert set(fields) == {"behavior", "for", *OPTIONS}
        for name in OPTIONS:
            assert fields[name]["name"] and fields[name]["description"], (key, name)
        # the same option reads the same wherever it is offered
        assert {name: fields[name] for name in OPTIONS} == {name: texts["triggers"]["rain_expected"]["fields"][name] for name in OPTIONS}


@pytest.mark.parametrize("language", ["de", "fr", "it"])
def test_the_options_are_translated(language: str) -> None:
    english, translated = _texts("strings.json"), _texts(f"translations/{language}.json")
    for group, key in WITH_OPTIONS:
        assert translated[group][key]["description"] != english[group][key]["description"]
        for name in OPTIONS:
            assert translated[group][key]["fields"][name] != english[group][key]["fields"][name], (key, name)
            assert translated[group][key]["fields"][name]["name"] != english[group][key]["fields"][name]["name"], (key, name)


# --- what the options take -----------------------------------------------------


@pytest.mark.parametrize("options", [
    {"within_hours": 0},
    {"within_hours": 49},
    {"within_hours": "soon"},
    {"min_amount": 0},
    {"min_amount": 0.05},
    {"min_amount": 101},
    {"min_probability": 0},
    {"min_probability": 101},
    {"hours": 12},
    {"minimum_level": "red"},
])
async def test_what_the_options_do_not_take(hass: HomeAssistant, options: dict[str, Any]) -> None:
    config = {"target": {"entity_id": "binary_sensor.meteo_rain_expected"}, "options": options}
    for group, key in WITH_OPTIONS:
        cls = (trigger.TRIGGERS if group == "triggers" else condition.CONDITIONS)[key]
        with pytest.raises(Exception, match="options"):
            await cls.async_validate_config(hass, config)


async def test_what_the_options_take(hass: HomeAssistant) -> None:
    target = {"entity_id": "binary_sensor.meteo_rain_expected"}
    for group, key in WITH_OPTIONS:
        cls = (trigger.TRIGGERS if group == "triggers" else condition.CONDITIONS)[key]
        behavior = "each" if group == "triggers" else "any"
        assert (await cls.async_validate_config(hass, {"target": target}))["options"] == {"behavior": behavior}
        # the editor's number fields hand over floats
        full = await cls.async_validate_config(hass, {"target": target, "options": {"within_hours": 24.0, "min_amount": 1, "min_probability": 60}})
        assert full["options"] == {"behavior": behavior, "within_hours": 24, "min_amount": 1.0, "min_probability": 60.0}
        assert isinstance(full["options"]["within_hours"], int)
        edges = await cls.async_validate_config(hass, {"target": target, "options": {"within_hours": 48, "min_amount": 0.1, "min_probability": 100}})
        assert edges["options"]["within_hours"] == 48
    # the radar triggers and conditions know nothing of them
    for cls in (trigger.TRIGGERS["rain_starting"], trigger.TRIGGERS["rain_stopped"], condition.CONDITIONS["is_raining"]):
        with pytest.raises(Exception, match="options"):
            await cls.async_validate_config(hass, {"target": target, "options": {"within_hours": 12}})


# --- the triggers --------------------------------------------------------------


@pytest.fixture
def sensor(hass: HomeAssistant, enable_custom_integrations) -> str:
    """A rain sensor of the integration, known to the registry."""
    return er.async_get(hass).async_get_or_create(
        "binary_sensor", DOMAIN, "entry_rain_expected", suggested_object_id="meteo_rain_expected", original_device_class="moisture").entity_id


async def show(hass: HomeAssistant, entity_id: str, rain: dict[int, float] | None = None, chance: dict[int, float | None] | None = None, **more: Any) -> None:
    """The sensor with this rain ahead (hour: mm); its own state as it
    would be: on with 0.1 mm in the running hour or one of the six after."""
    on = any(amount >= 0.1 for hour, amount in (rain or {}).items() if hour <= RAIN_WINDOW_HOURS)
    hass.states.async_set(entity_id, "on" if on else "off", {**MOISTURE, ATTR_RAIN_HOURS: hours(rain, chance), **more})
    await hass.async_block_till_done()


async def gap(hass: HomeAssistant, entity_id: str, state: str = "unavailable") -> None:
    hass.states.async_set(entity_id, state, MOISTURE)
    await hass.async_block_till_done()


async def automations(hass: HomeAssistant, entity_id: str, **options: Any) -> tuple[list, list]:
    """One automation for "expected" and one for "no longer expected",
    both with the options; returns the calls of each."""
    config = []
    calls = []
    for name in ("rain_expected", "rain_cleared"):
        calls.append(async_mock_service(hass, "test", name))
        item: dict[str, Any] = {"trigger": f"swiss_meteo.{name}", "target": {"entity_id": entity_id}}
        if options:
            item["options"] = options
        config.append({"alias": name, "trigger": item, "action": {"action": f"test.{name}"}})
    assert await async_setup_component(hass, "automation", {"automation": config})
    await hass.async_block_till_done()
    for name in ("rain_expected", "rain_cleared"):
        assert hass.states.get(f"automation.{name}").state == "on", "the automation was rejected"
    return calls[0], calls[1]


async def test_without_options_they_follow_the_sensor_as_before(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    expected, cleared = await automations(hass, sensor)
    await show(hass, sensor, {20: 3.0})  # far ahead: the sensor stays off
    await show(hass, sensor, {10: 3.0})
    assert (len(expected), len(cleared)) == (0, 0)
    await show(hass, sensor, {6: 3.0})
    assert (len(expected), len(cleared)) == (1, 0)
    await show(hass, sensor, {5: 3.0, 6: 1.0})  # the hours move on, the sensor stays on
    await show(hass, sensor, {4: 0.1})
    assert (len(expected), len(cleared)) == (1, 0)
    await show(hass, sensor, {9: 4.0})
    assert (len(expected), len(cleared)) == (1, 1)
    # on is on, whatever the hours say
    hass.states.async_set(sensor, "on", MOISTURE)
    await hass.async_block_till_done()
    assert (len(expected), len(cleared)) == (2, 1)


async def test_a_window_of_its_own(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    expected, cleared = await automations(hass, sensor, within_hours=24)
    await show(hass, sensor, {30: 2.0})  # a new run brings rain, beyond the window
    assert (len(expected), len(cleared)) == (0, 0)
    for hour in (29, 28, 27, 26, 25):  # the hours pass
        await show(hass, sensor, {hour: 2.0})
    assert (len(expected), len(cleared)) == (0, 0)
    await show(hass, sensor, {24: 2.0})  # into the window, the sensor itself still off
    assert hass.states.get(sensor).state == "off"
    assert (len(expected), len(cleared)) == (1, 0)
    for hour in (23, 12, 6, 3, 0):  # nearer and nearer, and the sensor turns on: nothing new
        await show(hass, sensor, {hour: 2.0})
    assert (len(expected), len(cleared)) == (1, 0)
    await show(hass, sensor)  # the hour with the rain is over
    assert (len(expected), len(cleared)) == (1, 1)
    await show(hass, sensor, {24: 0.1})
    await show(hass, sensor, {24: 0.0, 40: 1.0})  # a new run takes it out again
    assert (len(expected), len(cleared)) == (2, 2)


async def test_a_shorter_window_than_the_sensor(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    expected, cleared = await automations(hass, sensor, within_hours=2)
    await show(hass, sensor, {5: 1.0})  # the sensor turns on
    assert hass.states.get(sensor).state == "on"
    assert (len(expected), len(cleared)) == (0, 0)
    await show(hass, sensor, {2: 1.0})
    assert (len(expected), len(cleared)) == (1, 0)


async def test_only_from_the_named_amount(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    expected, cleared = await automations(hass, sensor, min_amount=1.5)
    await show(hass, sensor, {2: 0.4, 3: 1.4})  # the sensor is on, but no hour brings 1.5 mm
    assert (len(expected), len(cleared)) == (0, 0)
    await show(hass, sensor, {2: 0.4, 3: 1.5})  # a new run raises the hour
    assert (len(expected), len(cleared)) == (1, 0)
    await show(hass, sensor, {2: 0.4, 3: 6.0})
    assert (len(expected), len(cleared)) == (1, 0)
    await show(hass, sensor, {2: 0.4, 3: 1.0})  # lowered: still rain for the sensor, not for the option
    assert hass.states.get(sensor).state == "on"
    assert (len(expected), len(cleared)) == (1, 1)
    await show(hass, sensor)
    assert (len(expected), len(cleared)) == (1, 1)


async def test_only_from_the_named_chance(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    expected, cleared = await automations(hass, sensor, min_probability=70)
    await show(hass, sensor, {3: 0.5}, {3: 40})
    assert (len(expected), len(cleared)) == (0, 0)
    await show(hass, sensor, {3: 0.5}, {3: 70})  # the same rain, now likely
    assert (len(expected), len(cleared)) == (1, 0)
    await show(hass, sensor, {3: 0.5}, {3: 30})
    assert (len(expected), len(cleared)) == (1, 1)
    await show(hass, sensor, {3: 0.5}, {3: None})  # the run gives no chance: the amount decides
    assert (len(expected), len(cleared)) == (2, 1)


async def test_window_amount_and_chance_together(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    expected, cleared = await automations(hass, sensor, within_hours=12, min_amount=1, min_probability=50)
    await show(hass, sensor, {10: 0.9, 11: 2.0, 13: 5.0}, {10: 90, 11: 40, 13: 90})  # each hour misses one of the three
    assert (len(expected), len(cleared)) == (0, 0)
    await show(hass, sensor, {10: 0.9, 11: 2.0, 12: 5.0}, {10: 90, 11: 40, 12: 90})
    assert (len(expected), len(cleared)) == (1, 0)
    assert expected[0].context is not None


async def test_other_attributes_that_change_do_not_fire_again(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    expected, cleared = await automations(hass, sensor, within_hours=12)
    await show(hass, sensor, {8: 1.0}, precipitation_next_24h=1.0)
    await show(hass, sensor, {8: 1.0}, precipitation_next_24h=1.4)
    await show(hass, sensor, {8: 1.0, 30: 0.4}, precipitation_next_24h=1.4)
    assert (len(expected), len(cleared)) == (1, 0)


async def test_the_options_across_an_outage(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    expected, cleared = await automations(hass, sensor, within_hours=24)
    await gap(hass, sensor)
    await show(hass, sensor, {20: 1.0})  # the rain came into the forecast during the outage
    assert (len(expected), len(cleared)) == (1, 0)
    await gap(hass, sensor)
    await show(hass, sensor, {19: 1.0})  # the same rain after an outage
    assert (len(expected), len(cleared)) == (1, 0)
    await gap(hass, sensor, "unknown")
    await show(hass, sensor, {30: 1.0})  # it left the window during the outage
    assert (len(expected), len(cleared)) == (1, 1)
    await gap(hass, sensor)
    await show(hass, sensor, {29: 1.0})
    assert (len(expected), len(cleared)) == (1, 1)


async def test_rain_ahead_when_the_automation_starts(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor, {20: 1.0})
    expected, cleared = await automations(hass, sensor, within_hours=24)
    await gap(hass, sensor)
    await show(hass, sensor, {20: 1.0})
    assert (len(expected), len(cleared)) == (0, 0)
    await show(hass, sensor, {30: 1.0})
    assert (len(expected), len(cleared)) == (0, 1)


async def test_nothing_known_when_the_automation_starts(hass: HomeAssistant, sensor: str) -> None:
    await gap(hass, sensor)
    expected, cleared = await automations(hass, sensor, within_hours=24)
    await show(hass, sensor)  # dry: "no longer expected" needs rain that was expected before
    assert (len(expected), len(cleared)) == (0, 0)
    await gap(hass, sensor)
    await show(hass, sensor, {20: 1.0})
    assert (len(expected), len(cleared)) == (1, 0)


async def test_a_sensor_that_tells_no_hours_never_matches_an_option(hass: HomeAssistant, sensor: str) -> None:
    hass.states.async_set(sensor, "off", MOISTURE)
    expected, cleared = await automations(hass, sensor, within_hours=12)
    hass.states.async_set(sensor, "on", MOISTURE)
    await hass.async_block_till_done()
    hass.states.async_set(sensor, "off", MOISTURE)
    await hass.async_block_till_done()
    assert (len(expected), len(cleared)) == (0, 0)
    # the first hours it tells are news to "expected", and none to "no longer expected"
    await show(hass, sensor, {5: 1.0})
    assert (len(expected), len(cleared)) == (1, 0)
    hass.states.async_set(sensor, "on", MOISTURE)
    await hass.async_block_till_done()
    await show(hass, sensor)
    assert (len(expected), len(cleared)) == (1, 0)


# --- the conditions ------------------------------------------------------------


async def passing(hass: HomeAssistant, entity_id: str, name: str = "is_rain_expected", **options: Any) -> list:
    """An automation that runs on the event "look" while the condition passes."""
    calls = async_mock_service(hass, "test", f"passed_{name}")
    item: dict[str, Any] = {"condition": f"swiss_meteo.{name}", "target": {"entity_id": entity_id}}
    if options:
        item["options"] = options
    assert await async_setup_component(hass, "automation", {"automation": {
        "alias": "look", "trigger": {"trigger": "event", "event_type": "look"}, "condition": item, "action": {"action": f"test.passed_{name}"}}})
    await hass.async_block_till_done()
    assert hass.states.get("automation.look").state == "on", "the automation was rejected"
    return calls


async def looked(hass: HomeAssistant, calls: list) -> bool:
    """Whether the condition lets the automation through right now."""
    before = len(calls)
    hass.bus.async_fire("look")
    await hass.async_block_till_done()
    return len(calls) == before + 1


@pytest.mark.parametrize(("name", "when_on"), [("is_rain_expected", True), ("is_dry", False)])
async def test_conditions_without_options_as_before(hass: HomeAssistant, sensor: str, name: str, when_on: bool) -> None:
    await show(hass, sensor, {20: 9.0})  # off for the sensor
    calls = await passing(hass, sensor, name)
    assert await looked(hass, calls) is not when_on
    await show(hass, sensor, {2: 0.3})
    assert await looked(hass, calls) is when_on
    hass.states.async_set(sensor, "on", MOISTURE)  # on is enough, whatever the attributes say
    await hass.async_block_till_done()
    assert await looked(hass, calls) is when_on
    await gap(hass, sensor)
    assert not await looked(hass, calls)


async def test_rain_is_expected_with_options(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor, {2: 0.3})
    calls = await passing(hass, sensor, within_hours=36, min_amount=2, min_probability=50)
    assert not await looked(hass, calls)  # rain for the sensor, too little for the options
    await show(hass, sensor, {2: 0.3, 30: 2.5}, {30: 40})
    assert not await looked(hass, calls)
    await show(hass, sensor, {2: 0.3, 30: 2.5}, {30: 55})
    assert await looked(hass, calls)
    await show(hass, sensor, {37: 2.5}, {37: 90})
    assert not await looked(hass, calls)
    await gap(hass, sensor)
    assert not await looked(hass, calls)


async def test_no_rain_is_expected_with_options(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor, {2: 0.3})
    calls = await passing(hass, sensor, "is_dry", within_hours=24, min_amount=1)
    assert await looked(hass, calls)  # a drizzle the options do not count
    await show(hass, sensor, {20: 1.0})  # off for the sensor, rain for the options
    assert hass.states.get(sensor).state == "off"
    assert not await looked(hass, calls)
    await show(hass, sensor, {25: 1.0})
    assert await looked(hass, calls)
    await gap(hass, sensor)
    assert not await looked(hass, calls)
    hass.states.async_set(sensor, "off", MOISTURE)  # a sensor that tells no hours: no judgement, so not "dry" either
    await hass.async_block_till_done()
    assert not await looked(hass, calls)


async def test_how_long_follows_the_attributes_once_an_option_is_named(hass: HomeAssistant, sensor: str) -> None:
    """Without options the time the sensor has been on is enough; the
    hours change while it stays on, so that time is kept apart."""
    target = {"entity_id": [sensor]}
    await show(hass, sensor, {3: 1.0})
    await show(hass, sensor, {2: 1.0})
    state = hass.states.get(sensor)
    assert state.last_updated > state.last_changed
    for key in ("is_rain_expected", "is_dry"):
        cls = condition.CONDITIONS[key]
        plain = cls(hass, ConditionConfig(target=target, options={"behavior": "any"}))
        assert plain._needs_duration_tracking is False
        assert plain._state_valid_since(state) == state.last_changed
        assert plain.is_valid_state(state) is (key == "is_rain_expected")
        chosen = cls(hass, ConditionConfig(target=target, options={"behavior": "any", "within_hours": 12}))
        assert chosen._needs_duration_tracking is True
        assert chosen._state_valid_since(state) == state.last_updated
        assert chosen.is_valid_state(state) is (key == "is_rain_expected")


# --- the sensor of a loaded entry ----------------------------------------------


async def test_the_sensor_tells_the_hours(hass: HomeAssistant, setup_integration, fake_forecast) -> None:
    # the run starts at 09:00 UTC, it is 10:30: the running hour is the second of the run
    fake_forecast[1].side_effect = forecast_with({"rre150h0": {1: 0.2, 31: 2.5}, "rp0003i0": {31: 80.0}})
    await setup_integration()
    state = hass.states.get(entity("binary_sensor", "rain_expected"))
    ahead = state.attributes[ATTR_RAIN_HOURS]
    assert len(ahead) == RAIN_HOURS_AHEAD + 1
    assert ahead[0] == [0.2, 10] and ahead[1] == [0.0, 10] and ahead[30] == [2.5, 80]
    assert state.state == "on"
    # of no use in the past: not written to the database
    assert RainExpectedSensor._unrecorded_attributes == frozenset({ATTR_RAIN_HOURS})
    # the conditions judge it
    assert RainFilter(hours=36, amount=2, probability=70).expected(state) is True
    assert RainFilter(hours=29, amount=2).expected(state) is False


async def test_the_hours_move_on_with_the_clock(hass: HomeAssistant, setup_integration, fake_forecast, freezer) -> None:
    fake_forecast[1].side_effect = forecast_with({"rre150h0": {27: 3.0}})  # 12:00 UTC of the next day
    await setup_integration()
    sensor = entity("binary_sensor", "rain_expected")
    expected, _cleared = await automations(hass, sensor, within_hours=24)
    assert hass.states.get(sensor).attributes[ATTR_RAIN_HOURS][26] == [3.0, 10]
    for hour in (11, 12):
        tick = NOW.replace(hour=hour, minute=0, second=30)
        freezer.move_to(tick)
        async_fire_time_changed(hass, tick)
        await hass.async_block_till_done()
    # at 12:00 the rain of 12:00 tomorrow begins within 24 hours
    assert hass.states.get(sensor).attributes[ATTR_RAIN_HOURS][24] == [3.0, 10]
    assert hass.states.get(sensor).state == "off"
    assert len(expected) == 1


async def test_a_run_that_ends_inside_the_two_days(hass: HomeAssistant, setup_integration, fake_forecast, freezer) -> None:
    await setup_integration()
    late = NOW.replace(day=10, hour=20, minute=0, second=30)  # the invented run has 72 hours, to 08:00 UTC of the 11th
    freezer.move_to(late)
    snap = hass.config_entries.async_entries(DOMAIN)[0].runtime_data.forecast.data
    ahead = rain_hours(snap)
    assert len(ahead) == 13 and ahead[-1] == [0.0, 10]
    snap.hourly.pop("rp0003i0")  # a run whose chance of rain could not be read
    assert rain_hours(snap)[0] == [0.0, None]
    snap.hourly.pop("rre150h0")
    assert rain_hours(snap) == []
