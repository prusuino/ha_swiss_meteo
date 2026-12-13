"""The blueprints of the repository: every file is one Home Assistant
takes, and the two that carry logic of their own - the rain protection for
awnings and "warning issued" - are run as real automations on registered
sensors whose state is set by hand."""
from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
from homeassistant.components.blueprint import models
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, selector
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util, yaml as yaml_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from custom_components.swiss_meteo.const import DOMAIN
from custom_components.swiss_meteo.meteoalarm import LEVELS, TYPE_KEYS
from custom_components.swiss_meteo.warning_filter import CONF_MINIMUM_LEVEL, CONF_WARNING_TYPE, WARNING_LEVELS

from .conftest import NOW

FOLDER = Path(__file__).parent.parent / "blueprints" / "automation"
NAMES = sorted(path.stem for path in FOLDER.glob("*.yaml"))
SOURCE = "https://github.com/prusuino/ha_swiss_meteo/blob/main/blueprints/automation/"
AWNING = "awning_rain_protection"
WARNING = "warning_issued_notification"
MOISTURE = {"device_class": "moisture"}
SAFETY = {"device_class": "safety"}


def _load(name: str) -> models.Blueprint:
    data = yaml_util.load_yaml_dict(str(FOLDER / f"{name}.yaml"))
    return models.Blueprint(data, expected_domain="automation", path=f"{DOMAIN}/{name}.yaml", schema=AUTOMATION_BLUEPRINT_SCHEMA)


@pytest.fixture
def blueprints() -> Iterator[None]:
    """Home Assistant finds the blueprints of the repository under
    blueprints/automation/swiss_meteo/, where an import puts them."""

    def load(self: models.DomainBlueprints, path: str) -> models.Blueprint:
        return _load(Path(path).stem)

    with patch.object(models.DomainBlueprints, "_load_blueprint", load):
        yield


# --- the files -----------------------------------------------------------------


def test_the_blueprints_of_the_repository() -> None:
    assert NAMES == [
        AWNING,
        "forecast_change_notification",
        "frost_tonight_notification",
        "irrigation_pause",
        "laundry_window",
        "rain_expected_notification",
        "strong_wind_blinds",
        WARNING,
    ]


@pytest.mark.parametrize("name", NAMES)
def test_home_assistant_takes_the_blueprint(name: str) -> None:
    blueprint = _load(name)  # the schema, and every !input has its definition
    assert blueprint.validate() is None, "needs a newer Home Assistant than the one tested with"
    meta = blueprint.metadata
    assert blueprint.name.startswith("Swiss Meteo – ")
    assert meta["domain"] == "automation" and meta["author"] == "prusuino"
    assert meta["source_url"] == f"{SOURCE}{name}.yaml"
    assert meta["description"].strip()
    assert meta["homeassistant"]["min_version"]
    used = yaml_util.extract_inputs(blueprint.data)
    assert used == set(blueprint.inputs), "an input nothing uses"
    for key, field in blueprint.inputs.items():
        assert field["name"], key
        selector.validate_selector(field["selector"])
    text = (FOLDER / f"{name}.yaml").read_text(encoding="utf-8")
    assert "\t" not in text and "\r" not in text


def test_the_awning_blueprint_moves_nothing_by_itself() -> None:
    blueprint = _load(AWNING)
    assert list(blueprint.inputs) == ["rain_sensors", "dry_minutes", "retract_actions", "release_actions"]
    assert blueprint.inputs["dry_minutes"]["default"] == 30
    for key in ("retract_actions", "release_actions"):
        assert blueprint.inputs[key]["default"] == [] and "action" in blueprint.inputs[key]["selector"]
    assert blueprint.inputs["rain_sensors"]["selector"]["entity"]["filter"] == [
        {"integration": DOMAIN, "domain": ["binary_sensor"], "device_class": ["moisture"]}]
    # no action of its own: only the two sequences of the user and the waiting
    text = (FOLDER / f"{AWNING}.yaml").read_text(encoding="utf-8")
    assert "action:" not in text.split("\nactions:")[1]
    assert "cover." not in text


def test_the_warning_blueprint_offers_the_types_and_levels_of_the_trigger() -> None:
    blueprint = _load(WARNING)
    kinds = blueprint.inputs["warning_types"]
    least = blueprint.inputs["minimum_level"]
    assert [option["value"] for option in kinds["selector"]["select"]["options"]] == list(TYPE_KEYS)
    assert kinds["selector"]["select"]["multiple"] is True and kinds["default"] == []
    assert [option["value"] for option in least["selector"]["select"]["options"]] == list(WARNING_LEVELS)
    assert least["default"] == "yellow"
    (trigger,) = blueprint.data["triggers"]
    assert trigger["trigger"] == f"{DOMAIN}.warning_issued"
    assert set(trigger["options"]) == {CONF_WARNING_TYPE, CONF_MINIMUM_LEVEL}
    assert set(blueprint.data["variables"]["type_names"]) == set(TYPE_KEYS)


# --- rain protection for awnings -----------------------------------------------


def _sensor(hass: HomeAssistant, key: str, device_class: str) -> str:
    return er.async_get(hass).async_get_or_create(
        "binary_sensor", DOMAIN, f"entry_{key}", suggested_object_id=f"meteo_{key}", original_device_class=device_class).entity_id


async def _settle() -> None:
    """Let the automation go on as far as it gets. Waiting for Home
    Assistant to be done would wait for the release: the run stays open
    while it waits for dry weather."""
    for _ in range(50):
        await asyncio.sleep(0)


async def _set(hass: HomeAssistant, entity_id: str, state: str, **attributes: Any) -> None:
    hass.states.async_set(entity_id, state, {**MOISTURE, **attributes})
    await _settle()


async def _later(hass: HomeAssistant, freezer: Any, minutes: float) -> None:
    freezer.tick(timedelta(minutes=minutes))
    async_fire_time_changed(hass, dt_util.utcnow())
    await _settle()


async def _use(hass: HomeAssistant, name: str, **inputs: Any) -> None:
    assert await async_setup_component(hass, "automation", {"automation": {
        "alias": "from blueprint", "use_blueprint": {"path": f"{DOMAIN}/{name}.yaml", "input": inputs}}})
    await hass.async_block_till_done()
    assert hass.states.get("automation.from_blueprint").state == "on", "the automation was rejected"


@pytest.fixture
async def awning(hass: HomeAssistant, enable_custom_integrations: None, blueprints: None, freezer: Any) -> tuple[str, str, list, list]:
    """The blueprint in use on both radar sensors with the dry time of 30
    minutes it comes with; returns the sensors and the calls of the two
    sequences."""
    freezer.move_to(NOW)
    approaching = _sensor(hass, "rain_approaching", "moisture")
    raining = _sensor(hass, "raining", "moisture")
    await _set(hass, approaching, "off")
    await _set(hass, raining, "off")
    retract = async_mock_service(hass, "test", "retract")
    release = async_mock_service(hass, "test", "release")
    await _use(
        hass, AWNING, rain_sensors=[approaching, raining],
        retract_actions=[{"action": "test.retract", "data": {"sensor": "{{ sensor }}", "eta": "{{ eta_min }}", "rate": "{{ rain_rate }}"}}],
        release_actions=[{"action": "test.release", "data": {"after": "{{ dry_minutes }}"}}])
    return approaching, raining, retract, release


async def test_retracts_at_once_and_releases_after_the_dry_time(hass: HomeAssistant, freezer: Any, awning: tuple[str, str, list, list]) -> None:
    approaching, raining, retract, release = awning
    await _set(hass, approaching, "on", eta_min=12, rain_rate=0.0)
    assert len(retract) == 1 and not release
    assert retract[0].data == {"sensor": approaching, "eta": 12, "rate": 0.0}
    await _set(hass, raining, "on", rain_rate=1.4)  # the rain arrives: no second retract
    await _later(hass, freezer, 40)
    assert len(retract) == 1 and not release  # it rains for as long as it likes
    await _set(hass, raining, "off")
    await _later(hass, freezer, 20)
    await _set(hass, approaching, "off")  # only now is it dry
    await _later(hass, freezer, 29)
    assert not release
    await _later(hass, freezer, 2)
    assert len(release) == 1 and release[0].data == {"after": 30}
    assert len(retract) == 1
    await _later(hass, freezer, 120)
    assert len(release) == 1
    # the next shower is a new run
    await _set(hass, raining, "on")
    assert len(retract) == 2 and retract[1].data["sensor"] == raining
    await _set(hass, raining, "off")
    await _later(hass, freezer, 31)
    assert len(release) == 2


async def test_a_shower_that_returns_starts_the_dry_time_anew(hass: HomeAssistant, freezer: Any, awning: tuple[str, str, list, list]) -> None:
    approaching, _raining, retract, release = awning
    await _set(hass, approaching, "on")
    await _set(hass, approaching, "off")
    await _later(hass, freezer, 25)
    await _set(hass, approaching, "on")  # five minutes before the release
    assert len(retract) == 1  # the awning is in already
    await _later(hass, freezer, 10)
    assert not release
    await _set(hass, approaching, "off")
    await _later(hass, freezer, 25)
    assert not release  # 25 minutes dry, not 25 + 25
    await _later(hass, freezer, 6)
    assert len(release) == 1 and len(retract) == 1


async def test_a_sensor_without_a_value_is_not_dry(hass: HomeAssistant, freezer: Any, awning: tuple[str, str, list, list]) -> None:
    approaching, _raining, retract, release = awning
    await _set(hass, approaching, "on")
    await _set(hass, approaching, "unavailable")  # the radar cannot be reached
    await _later(hass, freezer, 90)
    assert len(retract) == 1 and not release
    await _set(hass, approaching, "off")
    await _later(hass, freezer, 20)
    await _set(hass, approaching, "unavailable")  # again, within the dry time
    await _later(hass, freezer, 20)
    await _set(hass, approaching, "off")
    await _later(hass, freezer, 20)
    assert not release
    await _later(hass, freezer, 11)
    assert len(release) == 1


async def test_nothing_is_released_that_was_not_retracted(hass: HomeAssistant, freezer: Any, awning: tuple[str, str, list, list]) -> None:
    approaching, raining, retract, release = awning
    # as after a restart of Home Assistant on a dry day
    await _set(hass, approaching, "unavailable")
    await _set(hass, raining, "unknown")
    await _set(hass, approaching, "off")
    await _set(hass, raining, "off")
    await _later(hass, freezer, 60)
    assert not retract and not release


async def test_one_sensor_and_another_dry_time(hass: HomeAssistant, enable_custom_integrations: None, blueprints: None, freezer: Any) -> None:
    freezer.move_to(NOW)
    raining = _sensor(hass, "raining", "moisture")
    await _set(hass, raining, "off")
    retract = async_mock_service(hass, "test", "retract")
    release = async_mock_service(hass, "test", "release")
    await _use(hass, AWNING, rain_sensors=raining, dry_minutes=10,
               retract_actions=[{"action": "test.retract"}], release_actions=[{"action": "test.release"}])
    await _set(hass, raining, "on")
    await _set(hass, raining, "off")
    await _later(hass, freezer, 9)
    assert len(retract) == 1 and not release
    await _later(hass, freezer, 2)
    assert len(release) == 1


async def test_the_awning_blueprint_without_actions_does_no_harm(hass: HomeAssistant, enable_custom_integrations: None, blueprints: None, freezer: Any) -> None:
    freezer.move_to(NOW)
    raining = _sensor(hass, "raining", "moisture")
    await _set(hass, raining, "off")
    await _use(hass, AWNING, rain_sensors=[raining])
    await _set(hass, raining, "on")
    await _set(hass, raining, "off")
    await _later(hass, freezer, 31)
    assert hass.states.get("automation.from_blueprint").attributes["current"] == 0


# --- warning issued ------------------------------------------------------------


def _warning(kind: str, level: str, headline: str | None = None, upcoming: bool = False, **more: Any) -> dict[str, Any]:
    """A warning as the "warning active" sensor lists it."""
    return {
        "event": f"{level} {kind}", "level": level, "type": kind, "headline": headline or f"{kind} warning",
        "onset": "2026-11-08T09:00:00+00:00", "expires": "2026-11-09T17:00:00+00:00",
        "areas": ["Region"], "upcoming": upcoming, "web": None, **more}


async def _show(hass: HomeAssistant, entity_id: str, *warnings: dict[str, Any]) -> None:
    """The sensor with these warnings, as the integration tells them: those
    in force first, the highest level first."""
    listed = sorted(warnings, key=lambda w: (w["upcoming"], -LEVELS.index(w["level"])))
    active = [w for w in listed if not w["upcoming"]]
    by_type: dict[str, str] = {}
    for item in reversed(active):
        by_type[item["type"]] = item["level"]
    hass.states.async_set(entity_id, "on" if active else "off", {
        **SAFETY, "level": active[0]["level"] if active else "none", "count": len(active),
        "upcoming": len(listed) - len(active), "active_types": by_type, "warnings": listed})
    await hass.async_block_till_done()


TOLD = {name: f"{{{{ {name} }}}}" for name in (
    "warning_type", "warning_level", "valid_from", "valid_until", "type_name", "headline", "place", "sensor", "title", "message")}


@pytest.fixture
async def warned(hass: HomeAssistant, enable_custom_integrations: None, blueprints: None) -> tuple[str, list]:
    """A warning sensor without a warning and the calls of the sequence."""
    await hass.config.async_set_time_zone("Europe/Zurich")
    sensor = _sensor(hass, "warning_active", "safety")
    await _show(hass, sensor)
    return sensor, async_mock_service(hass, "test", "notify")


ACTIONS = [{"action": "test.notify", "data": TOLD}]


async def test_any_warning_with_type_level_and_validity(hass: HomeAssistant, warned: tuple[str, list]) -> None:
    sensor, calls = warned
    await _use(hass, WARNING, warning_sensors=[sensor], warning_actions=ACTIONS)
    await _show(hass, sensor, _warning("wind", "orange", "Severe wind: it's \"stormy\" above 1500 m."), _warning("rain", "red", upcoming=True))
    assert len(calls) == 1
    told = calls[0].data
    assert told["warning_type"] == "wind" and told["warning_level"] == "orange" and told["type_name"] == "Wind"
    assert told["valid_from"] == "2026-11-08T09:00:00+00:00" and told["valid_until"] == "2026-11-09T17:00:00+00:00"
    assert told["headline"] == "Severe wind: it's \"stormy\" above 1500 m."
    assert told["sensor"] == sensor
    assert told["title"].endswith(": wind warning, level orange")
    assert told["message"] == "Severe wind: it's \"stormy\" above 1500 m – valid from Sun 10:00 until Mon 18:00."
    # a second warning joins: the sensor stays on, nothing was asked by type
    await _show(hass, sensor, _warning("wind", "orange"), _warning("rain", "yellow"))
    assert len(calls) == 1


async def test_only_the_chosen_types_from_the_chosen_level(hass: HomeAssistant, warned: tuple[str, list]) -> None:
    sensor, calls = warned
    await _use(hass, WARNING, warning_sensors=[sensor], warning_types=["wind", "thunderstorm"], minimum_level="orange", warning_actions=ACTIONS)
    await _show(hass, sensor, _warning("rain", "red"))
    await _show(hass, sensor, _warning("rain", "red"), _warning("wind", "yellow"))
    assert not calls
    # the wind warning is raised: the red rain warning comes first in the list, but it is not the one meant
    await _show(hass, sensor, _warning("rain", "red"), _warning("wind", "orange", expires=None))
    assert len(calls) == 1
    told = calls[0].data
    assert (told["warning_type"], told["warning_level"]) == ("wind", "orange")
    assert told["valid_until"] is None
    assert told["message"] == "wind warning."
    await _show(hass, sensor, _warning("rain", "red"), _warning("wind", "orange"), _warning("thunderstorm", "red"))
    assert len(calls) == 1  # one of the kind is in force already
    await _show(hass, sensor, _warning("rain", "red"))
    await _show(hass, sensor, _warning("rain", "red"), _warning("thunderstorm", "red", onset=None))
    assert len(calls) == 2
    assert calls[1].data["type_name"] == "Thunderstorm"
    assert calls[1].data["message"] == "thunderstorm warning – valid until Mon 18:00."


async def test_several_places_each_get_their_turn(hass: HomeAssistant, warned: tuple[str, list]) -> None:
    sensor, calls = warned
    other = _sensor(hass, "place_warning_active", "safety")
    await _show(hass, other)
    await _use(hass, WARNING, warning_sensors=[sensor, other], minimum_level="red", warning_actions=ACTIONS)
    await _show(hass, other, _warning("snow_ice", "red"))
    await _show(hass, sensor, _warning("other", "red"))
    await _show(hass, sensor, _warning("other", "red"), _warning("fog", "yellow"))
    assert [(call.data["sensor"], call.data["warning_type"], call.data["type_name"]) for call in calls] == [
        (other, "snow_ice", "Snow and ice"), (sensor, "other", "Weather")]


async def test_a_sensor_that_lists_no_warnings(hass: HomeAssistant, warned: tuple[str, list]) -> None:
    sensor, calls = warned
    await _use(hass, WARNING, warning_sensors=[sensor], warning_actions=ACTIONS)
    hass.states.async_set(sensor, "on", {**SAFETY, "level": "yellow", "active_types": {"rain": "yellow"}})
    await hass.async_block_till_done()
    assert len(calls) == 1
    told = calls[0].data
    assert told["warning_type"] is None and told["warning_level"] == "yellow"
    assert told["valid_from"] is None and told["valid_until"] is None
    assert told["message"] == "Weather warning."
