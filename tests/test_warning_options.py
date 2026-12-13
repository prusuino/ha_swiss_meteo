"""The two options of the warning triggers and of the warning condition:
the types of warning that count and the lowest level that counts. Told
with real automations on a registered warning sensor whose state is set by
hand, and against the files the automation editor reads."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, selector
from homeassistant.helpers.condition import ConditionConfig
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml_dict
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.swiss_meteo import condition, trigger
from custom_components.swiss_meteo.const import DOMAIN
from custom_components.swiss_meteo.meteoalarm import LEVELS, TYPE_KEYS, TYPES, in_force, parse_warnings
from custom_components.swiss_meteo.warning_filter import WARNING_LEVELS, WarningFilter

from .conftest import NOW
from .test_meteoalarm import LAT, LATER, LON, alert, info

COMPONENT = Path(__file__).parent.parent / "custom_components" / DOMAIN
LANGUAGES = ("de", "en", "fr", "it")
WITH_OPTIONS = (("triggers", "warning_issued"), ("triggers", "warning_cleared"), ("conditions", "is_warning_active"))
# these have options of their own (test_rain_options)
RAIN_OPTIONS = (("triggers", "rain_expected"), ("triggers", "rain_cleared"), ("conditions", "is_rain_expected"), ("conditions", "is_dry"))
SAFETY = {"device_class": "safety"}


def _texts(name: str) -> dict[str, Any]:
    return json.loads((COMPONENT / name).read_text(encoding="utf-8"))


def _leaves(tree: dict[str, Any], prefix: str = "") -> set[str]:
    found: set[str] = set()
    for key, value in tree.items():
        path = f"{prefix}.{key}" if prefix else key
        found |= _leaves(value, path) if isinstance(value, dict) else {path}
    return found


# --- what is in force ----------------------------------------------------------


def test_the_types_are_the_ones_the_parser_tells() -> None:
    assert TYPE_KEYS == (*TYPES.values(), "other")
    assert len(set(TYPE_KEYS)) == len(TYPE_KEYS) == 15
    assert WARNING_LEVELS == ("yellow", "orange", "red") == LEVELS[1:]


def test_highest_level_for_each_type_and_the_leading_warning(freezer) -> None:
    freezer.move_to(NOW)
    payload = {"warnings": [
        alert("wind-yellow"),
        alert("wind-orange", info(level="3; orange; Severe", onset="2026-11-08T09:00:00+00:00")),
        alert("snow-orange", info(level="3; orange; Severe", kind="2; Snow", onset="2026-11-08T06:00:00+00:00")),
        alert("unknown", info(kind="99; Something new")),
        alert("later", LATER),  # red rain, announced only
    ]}
    data = parse_warnings(payload, LAT, LON, "en", NOW)
    assert data.by_type() == {"wind": "orange", "snow_ice": "orange", "other": "yellow"}
    # of the two orange ones the one that began first
    assert data.leading().identifier == "snow-orange"
    assert data.level() == "orange"
    nothing = parse_warnings({"warnings": [alert("later", LATER)]}, LAT, LON, "en", NOW)
    assert nothing.by_type() == {} and nothing.leading() is None


def test_what_counts_as_in_force() -> None:
    now = {"wind": "orange", "rain": "yellow"}
    assert in_force(now)
    assert in_force(now, ["wind"]) and in_force(now, ["fog", "rain"]) and not in_force(now, ["fog"])
    assert in_force(now, (), "orange") and not in_force(now, (), "red")
    assert in_force(now, ["wind"], "orange") and not in_force(now, ["rain"], "orange")
    assert in_force(now, (), "yellow") and in_force(now, (), "something else")
    assert not in_force({})
    assert not in_force(None) and not in_force("wind")  # a sensor that tells no types
    assert not in_force({"wind": "purple"}) and not in_force({"wind": "none"})


def test_the_options_as_a_filter() -> None:
    assert not WarningFilter.from_options(None)
    assert not WarningFilter.from_options({"behavior": "each", "warning_type": []})
    wanted = WarningFilter.from_options({"warning_type": ["wind"], "minimum_level": "orange"})
    assert wanted and wanted == WarningFilter(frozenset({"wind"}), "orange")
    assert WarningFilter.from_options({"minimum_level": "red"})


# --- the files the automation editor reads -------------------------------------


@pytest.mark.parametrize(("group", "key"), WITH_OPTIONS)
def test_the_editor_offers_exactly_the_types_and_levels(group: str, key: str) -> None:
    fields = load_yaml_dict(str(COMPONENT / f"{group}.yaml"))[key]["fields"]
    assert list(fields) == ["behavior", "for", "warning_type", "minimum_level"]
    kinds, least = fields["warning_type"], fields["minimum_level"]
    assert kinds["required"] is False and least["required"] is False
    assert "default" not in kinds and "default" not in least
    assert kinds["selector"]["select"] == {"multiple": True, "translation_key": "warning_type", "options": list(TYPE_KEYS)}
    assert least["selector"]["select"] == {"translation_key": "warning_level", "options": list(WARNING_LEVELS)}
    for field in fields.values():
        selector.validate_selector(field["selector"])


@pytest.mark.parametrize("group", ["triggers", "conditions"])
def test_no_other_trigger_or_condition_got_the_options(group: str) -> None:
    described = load_yaml_dict(str(COMPONENT / f"{group}.yaml"))
    for key, item in described.items():
        if key.startswith(".") or (group, key) in WITH_OPTIONS + RAIN_OPTIONS:
            continue
        assert list(item["fields"]) == ["behavior", "for"], key


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_option_has_a_text_in_every_language(language: str) -> None:
    strings, texts = _texts("strings.json"), _texts(f"translations/{language}.json")
    for part in ("selector", "triggers", "conditions"):
        assert _leaves(texts[part]) == _leaves(strings[part]), part
    assert list(texts["selector"]["warning_type"]["options"]) == list(TYPE_KEYS)
    assert list(texts["selector"]["warning_level"]["options"]) == list(WARNING_LEVELS)
    assert texts["selector"]["warning_level"]["options"] == {
        level: texts["entity"]["sensor"]["warning_level"]["state"][level] for level in WARNING_LEVELS}
    for group, key in WITH_OPTIONS:
        fields = texts[group][key]["fields"]
        assert set(fields) == {"behavior", "for", "warning_type", "minimum_level"}
        for name in ("warning_type", "minimum_level"):
            assert fields[name]["name"] and fields[name]["description"], (key, name)
    told = texts["entity"]["sensor"]["warning_level"]["state_attributes"]["type"]
    assert told["name"] and list(told["state"]) == list(TYPE_KEYS)
    assert told["state"] == texts["selector"]["warning_type"]["options"]
    assert all(told["state"].values())


@pytest.mark.parametrize("language", ["de", "fr", "it"])
def test_the_types_are_translated(language: str) -> None:
    english = _texts("strings.json")["selector"]["warning_type"]["options"]
    translated = _texts(f"translations/{language}.json")["selector"]["warning_type"]["options"]
    same = {key for key in TYPE_KEYS if translated[key] == english[key]}
    assert same <= {"wind", "avalanches"}, same  # words the languages share


# --- the triggers --------------------------------------------------------------


@pytest.fixture
def sensor(hass: HomeAssistant, enable_custom_integrations) -> str:
    """A warning sensor of the integration, known to the registry."""
    return er.async_get(hass).async_get_or_create(
        "binary_sensor", DOMAIN, "entry_warning_active", suggested_object_id="meteo_warning_active", original_device_class="safety").entity_id


async def show(hass: HomeAssistant, entity_id: str, **types: str) -> None:
    """The sensor with these warnings in force (type=level); none: off."""
    level = max(types.values(), key=LEVELS.index) if types else "none"
    hass.states.async_set(entity_id, "on" if types else "off", {**SAFETY, "level": level, "count": len(types), "active_types": types})
    await hass.async_block_till_done()


async def gap(hass: HomeAssistant, entity_id: str, state: str = "unavailable") -> None:
    hass.states.async_set(entity_id, state, SAFETY)
    await hass.async_block_till_done()


async def automations(hass: HomeAssistant, entity_id: str, **options: Any) -> tuple[list, list]:
    """One automation for "issued" and one for "cleared", both with the
    options; returns the calls of each."""
    config = []
    calls = []
    for name in ("warning_issued", "warning_cleared"):
        calls.append(async_mock_service(hass, "test", name))
        item: dict[str, Any] = {"trigger": f"swiss_meteo.{name}", "target": {"entity_id": entity_id}}
        if options:
            item["options"] = options
        config.append({"alias": name, "trigger": item, "action": {"action": f"test.{name}"}})
    assert await async_setup_component(hass, "automation", {"automation": config})
    await hass.async_block_till_done()
    for name in ("warning_issued", "warning_cleared"):
        assert hass.states.get(f"automation.{name}").state == "on", "the automation was rejected"
    return calls[0], calls[1]


async def test_without_options_they_follow_the_sensor_as_before(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    issued, cleared = await automations(hass, sensor)
    await show(hass, sensor, rain="yellow")
    assert (len(issued), len(cleared)) == (1, 0)
    await show(hass, sensor, rain="yellow", wind="red")  # a second warning joins: the sensor stays on
    await show(hass, sensor, wind="red")
    assert (len(issued), len(cleared)) == (1, 0)
    await show(hass, sensor)
    assert (len(issued), len(cleared)) == (1, 1)


async def test_only_the_named_types_count(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    issued, cleared = await automations(hass, sensor, warning_type=["wind", "thunderstorm"])
    await show(hass, sensor, rain="yellow")
    assert (len(issued), len(cleared)) == (0, 0)
    await show(hass, sensor, rain="yellow", wind="yellow")  # joins the rain warning in force
    assert (len(issued), len(cleared)) == (1, 0)
    assert issued[0].context is not None
    await show(hass, sensor, rain="yellow", wind="orange")  # the same kind, raised
    await show(hass, sensor, rain="yellow", wind="orange", thunderstorm="yellow")  # one of the kind is in force already
    assert (len(issued), len(cleared)) == (1, 0)
    await show(hass, sensor, rain="red")  # the sensor stays on, the wind is over
    assert (len(issued), len(cleared)) == (1, 1)
    await show(hass, sensor)  # the rain never counted
    assert (len(issued), len(cleared)) == (1, 1)
    await show(hass, sensor, thunderstorm="yellow")
    await show(hass, sensor)
    assert (len(issued), len(cleared)) == (2, 2)


async def test_only_from_the_named_level(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    issued, cleared = await automations(hass, sensor, minimum_level="orange")
    await show(hass, sensor, rain="yellow")
    assert (len(issued), len(cleared)) == (0, 0)
    await show(hass, sensor, rain="orange")  # raised to orange
    assert (len(issued), len(cleared)) == (1, 0)
    await show(hass, sensor, rain="red")
    assert (len(issued), len(cleared)) == (1, 0)
    await show(hass, sensor, rain="yellow")  # lowered: nothing from orange up any more
    assert (len(issued), len(cleared)) == (1, 1)
    await show(hass, sensor)
    assert (len(issued), len(cleared)) == (1, 1)
    await show(hass, sensor, snow_ice="red")
    assert (len(issued), len(cleared)) == (2, 1)


async def test_type_and_level_together(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    issued, cleared = await automations(hass, sensor, warning_type="wind", minimum_level="orange")  # one type, not a list
    await show(hass, sensor, rain="red", wind="yellow")  # the level is there, but not for the wind
    assert (len(issued), len(cleared)) == (0, 0)
    await show(hass, sensor, rain="red", wind="orange")
    assert (len(issued), len(cleared)) == (1, 0)
    await show(hass, sensor, rain="red", wind="yellow")
    assert (len(issued), len(cleared)) == (1, 1)


async def test_the_options_across_an_outage(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor, rain="yellow")
    issued, cleared = await automations(hass, sensor, warning_type=["wind"])
    await gap(hass, sensor)
    await show(hass, sensor, rain="yellow", wind="orange")  # the wind warning began during the outage
    assert (len(issued), len(cleared)) == (1, 0)
    await gap(hass, sensor)
    await show(hass, sensor, rain="yellow", wind="orange")  # the same one after an outage
    assert (len(issued), len(cleared)) == (1, 0)
    await gap(hass, sensor, "unknown")
    await show(hass, sensor, rain="yellow")  # it ended during the outage
    assert (len(issued), len(cleared)) == (1, 1)
    await gap(hass, sensor)
    await show(hass, sensor, rain="yellow")
    assert (len(issued), len(cleared)) == (1, 1)


async def test_a_warning_in_force_when_the_automation_starts(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor, wind="red")
    issued, cleared = await automations(hass, sensor, warning_type=["wind"], minimum_level="red")
    await gap(hass, sensor)
    await show(hass, sensor, wind="red")
    assert (len(issued), len(cleared)) == (0, 0)
    await show(hass, sensor, wind="orange")
    assert (len(issued), len(cleared)) == (0, 1)


async def test_a_sensor_that_tells_no_types_never_matches_an_option(hass: HomeAssistant, sensor: str) -> None:
    hass.states.async_set(sensor, "off", SAFETY)
    issued, _cleared = await automations(hass, sensor, minimum_level="yellow")
    hass.states.async_set(sensor, "on", SAFETY)
    await hass.async_block_till_done()
    assert len(issued) == 0


@pytest.mark.parametrize("options", [
    {"warning_type": ["hail"]},
    {"warning_type": ["wind", "snow"]},
    {"minimum_level": "none"},
    {"minimum_level": "green"},
    {"level": "red"},
])
async def test_what_the_options_do_not_take(hass: HomeAssistant, options: dict[str, Any]) -> None:
    config = {"target": {"entity_id": "binary_sensor.meteo_warning_active"}, "options": options}
    for cls in (trigger.TRIGGERS["warning_issued"], trigger.TRIGGERS["warning_cleared"], condition.CONDITIONS["is_warning_active"]):
        with pytest.raises(Exception, match="options"):
            await cls.async_validate_config(hass, config)


async def test_what_the_options_take(hass: HomeAssistant) -> None:
    target = {"entity_id": "binary_sensor.meteo_warning_active"}
    for cls, behavior in ((trigger.TRIGGERS["warning_issued"], "each"), (condition.CONDITIONS["is_warning_active"], "any")):
        assert (await cls.async_validate_config(hass, {"target": target}))["options"] == {"behavior": behavior}
        full = await cls.async_validate_config(hass, {"target": target, "options": {"warning_type": "fog", "minimum_level": "red"}})
        assert full["options"] == {"behavior": behavior, "warning_type": ["fog"], "minimum_level": "red"}
        every = await cls.async_validate_config(hass, {"target": target, "options": {"warning_type": list(TYPE_KEYS)}})
        assert every["options"]["warning_type"] == list(TYPE_KEYS)
    # the other triggers and conditions know nothing of them
    for cls in (trigger.TRIGGERS["strong_wind_expected"], condition.CONDITIONS["is_strong_wind_expected"]):
        with pytest.raises(Exception, match="options"):
            await cls.async_validate_config(hass, {"target": target, "options": {"minimum_level": "red"}})


# --- the condition -------------------------------------------------------------


async def passing(hass: HomeAssistant, entity_id: str, **options: Any) -> list:
    """An automation that runs on the event "look" while the condition passes."""
    calls = async_mock_service(hass, "test", "passed")
    item: dict[str, Any] = {"condition": "swiss_meteo.is_warning_active", "target": {"entity_id": entity_id}}
    if options:
        item["options"] = options
    assert await async_setup_component(hass, "automation", {"automation": {
        "alias": "look", "trigger": {"trigger": "event", "event_type": "look"}, "condition": item, "action": {"action": "test.passed"}}})
    await hass.async_block_till_done()
    assert hass.states.get("automation.look").state == "on", "the automation was rejected"
    return calls


async def looked(hass: HomeAssistant, calls: list) -> bool:
    """Whether the condition lets the automation through right now."""
    before = len(calls)
    hass.bus.async_fire("look")
    await hass.async_block_till_done()
    return len(calls) == before + 1


async def test_condition_without_options_as_before(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor)
    calls = await passing(hass, sensor)
    assert not await looked(hass, calls)
    await show(hass, sensor, fog="yellow")
    assert await looked(hass, calls)
    hass.states.async_set(sensor, "on", SAFETY)  # on is enough, whatever the attributes say
    await hass.async_block_till_done()
    assert await looked(hass, calls)
    await gap(hass, sensor)
    assert not await looked(hass, calls)


async def test_condition_with_type_and_level(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor, rain="red")
    calls = await passing(hass, sensor, warning_type=["snow_ice", "low_temperature"], minimum_level="orange")
    assert not await looked(hass, calls)
    await show(hass, sensor, rain="red", snow_ice="yellow")
    assert not await looked(hass, calls)
    await show(hass, sensor, rain="red", snow_ice="orange")
    assert await looked(hass, calls)
    await show(hass, sensor, low_temperature="red")
    assert await looked(hass, calls)
    await show(hass, sensor)
    assert not await looked(hass, calls)
    await gap(hass, sensor)
    assert not await looked(hass, calls)
    hass.states.async_set(sensor, "on", SAFETY)  # a sensor that tells no types
    await hass.async_block_till_done()
    assert not await looked(hass, calls)


async def test_condition_with_a_level_only(hass: HomeAssistant, sensor: str) -> None:
    await show(hass, sensor, wind="orange")
    calls = await passing(hass, sensor, minimum_level="red")
    assert not await looked(hass, calls)
    await show(hass, sensor, wind="orange", flooding="red")
    assert await looked(hass, calls)


async def test_how_long_follows_the_attributes_once_an_option_is_named(hass: HomeAssistant, sensor: str) -> None:
    """Without options the time the sensor has been on is enough; a type
    or a level changes while it stays on, so that time is kept apart."""
    cls = condition.CONDITIONS["is_warning_active"]
    target = {"entity_id": [sensor]}
    await show(hass, sensor, wind="yellow")
    await show(hass, sensor, wind="orange")
    state = hass.states.get(sensor)
    assert state.last_updated > state.last_changed
    plain = cls(hass, ConditionConfig(target=target, options={"behavior": "any"}))
    assert plain._needs_duration_tracking is False
    assert plain._state_valid_since(state) == state.last_changed
    assert plain.is_valid_state(state)
    chosen = cls(hass, ConditionConfig(target=target, options={"behavior": "any", "minimum_level": "orange"}))
    assert chosen._needs_duration_tracking is True
    assert chosen._state_valid_since(state) == state.last_updated
    assert chosen.is_valid_state(state)
