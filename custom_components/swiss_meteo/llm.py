"""Weather questions for a voice assistant that uses a language model.

Home Assistant (2026.10 and newer) asks this platform for its tools when a
conversation agent with access to Assist handles a request. Two tools, both
only reading:

* the weather: for a place that is set up its conditions now, rain on the
  radar, official warnings, the days and the hours of a day; for any other
  place in Switzerland the days, out of the national daily files,
* the best window of some hours: driest, sunniest or calmest.

A place that is set up is told to the model only where its weather entity
is exposed to the assistant: it is usually where someone lives, and the
model may run in a cloud. The persons an entry follows are never told.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, override

import probatio

from homeassistant.components.homeassistant import async_should_expose
from homeassistant.components.llm import LLMTools
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.llm import (
    LLM_API_ASSIST,
    LLMContext,
    Tool,
    ToolAnnotations,
    ToolInput,
    ToolResult,
)
from homeassistant.helpers.sun import get_astral_event_date
from homeassistant.util import dt as dt_util

from .const import CONF_POINT_LAT, CONF_POINT_LON, DOMAIN
from .coordinator import EntryData
from .derived import best_window
from .device import place_name
from .forecast import daily_forecast, hourly_forecast, value_at
from .meteoalarm import covering
from .national import national
from .ogd import OgdError
from .place_names import plain_query, spellings
from .symbols import meaning_for

_ANNOTATIONS = ToolAnnotations(read_only=True, destructive=False, idempotent=True, open_world=True)

PROMPT = (
    "For questions about the weather in Switzerland use the swiss_meteo tools (MeteoSwiss). "
    "Temperatures are in °C, rain in mm, wind gusts in km/h, probabilities in percent. "
    "Whether something falls as rain or snow is told by the weather text, never by the temperature. "
    "No warnings in the answer means that they are not known; an empty list means that none is in force."
)

# Something outside is done in daylight, and not before eight or after eight,
# unless the user asks for the night.
DAYTIME = (8, 20)

# what a day and an hour of the forecast tell, under the names the model reads
_DAY = {
    "native_temperature": "high",
    "native_templow": "low",
    "native_precipitation": "rain_mm",
    "precipitation_probability": "rain_probability",
    "native_wind_gust_speed": "gust",
    "sunshine_hours": "sunshine_hours",
}
_HOUR = {
    "native_temperature": "temperature",
    "native_precipitation": "rain_mm",
    "precipitation_probability": "rain_probability",
    "native_wind_gust_speed": "gust",
}


def _loaded(hass: HomeAssistant, assistant: str) -> list[ConfigEntry[EntryData]]:
    """The entries whose weather entity the assistant may see."""
    registry = er.async_get(hass)
    out = []
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        entity_id = registry.async_get_entity_id("weather", DOMAIN, f"{entry.entry_id}_weather")
        if entity_id is not None and async_should_expose(hass, assistant, entity_id):
            out.append(entry)
    return out


def _entry_for(entries: list[ConfigEntry[EntryData]], place: str | None) -> ConfigEntry[EntryData] | None:
    """The entry of a place; without one the first."""
    if not place:
        return entries[0] if entries else None
    wanted = plain_query(place.lstrip("0123456789 "))

    def named(entry: ConfigEntry[EntryData]) -> bool:
        return any(form == wanted or form.startswith(f"{wanted} ") for form in spellings(place_name(entry)))

    return next((entry for entry in entries if named(entry)), None) if wanted else None


def _picked(row: dict[str, Any], names: dict[str, str]) -> dict[str, Any]:
    return {
        name: round(row[key], 1) if isinstance(row[key], float) else row[key]
        for key, name in names.items()
        if row.get(key) is not None
    }


def _day_label(day: date) -> dict[str, str]:
    """The date with its weekday, and which day it is seen from today: models
    are bad at working that out."""
    ahead = (day - dt_util.now().date()).days
    label = {"date": day.isoformat(), "weekday": day.strftime("%A")}
    return {**label, "day": ("today", "tomorrow")[ahead]} if ahead in (0, 1) else label


def _day(row: dict[str, Any]) -> dict[str, Any]:
    day = datetime.fromisoformat(row["datetime"]).date()
    return {**_day_label(day), "weather": meaning_for(row.get("symbol")), **_picked(row, _DAY)}


def _hour(row: dict[str, Any]) -> dict[str, Any]:
    when = datetime.fromisoformat(row["datetime"])
    return {"time": when.strftime("%H:%M"), "weather": meaning_for(row.get("symbol")), **_picked(row, _HOUR)}


def _now(data: EntryData) -> dict[str, Any]:
    """The conditions now: measured where a station is chosen and current."""
    snap, now = data.forecast.data, dt_util.utcnow()
    measured = data.station.data.values if data.station is not None and data.station.fresh and data.station.data else {}
    temperature = measured.get("tre200s0")
    gust = measured.get("fu3010z1")
    out: dict[str, Any] = {
        "weather": meaning_for(value_at(snap.hourly.get("jww003i0"), now)),
        "temperature": temperature if temperature is not None else value_at(snap.hourly.get("tre200h0"), now),
        "humidity": measured.get("ure200s0"),
        "gust": gust if gust is not None else value_at(snap.hourly.get("fu3010h1"), now),
    }
    if data.radar is not None and data.radar.fresh and data.radar.data is not None:
        out["raining"] = data.radar.data.raining
        if not data.radar.data.raining:
            out["minutes_until_rain"] = data.radar.data.eta_min
    return {key: value for key, value in out.items() if value is not None}


def _local(when: datetime | None) -> str | None:
    """A moment in local time, as it is spoken of."""
    return dt_util.as_local(when).isoformat(timespec="minutes") if when else None


def _filled(**fields: Any) -> dict[str, Any]:
    return {key: value for key, value in fields.items() if value not in (None, "")}


def _country_warnings(hass: HomeAssistant, lat: float, lon: float) -> list[dict[str, Any]] | None:
    """The warnings at a point, out of the country's feed as an entry read
    it last; None where no entry reads the warnings."""
    entries: list[ConfigEntry[EntryData]] = hass.config_entries.async_loaded_entries(DOMAIN)
    feeds = [entry.runtime_data.warnings for entry in entries if entry.runtime_data.warnings is not None]
    alerts = next((feed.feed for feed in feeds if feed.feed is not None and feed.fresh), None)
    if alerts is None:
        return None
    return [
        _filled(type=alert.kind, level=alert.level, begins=_local(alert.onset), ends=_local(alert.expires))
        for alert in covering(alerts, lat, lon, dt_util.utcnow())
    ]


def _warnings(hass: HomeAssistant, entry: ConfigEntry[EntryData]) -> list[dict[str, Any]] | None:
    """The official warnings of a place that is set up; None where they are not known."""
    data = entry.runtime_data
    if data.warnings is None:
        return _country_warnings(hass, entry.data[CONF_POINT_LAT], entry.data[CONF_POINT_LON])
    if not data.warnings.fresh or data.warnings.data is None:
        return None
    now = dt_util.utcnow()
    return [
        _filled(
            type=warning.type_key,
            level=warning.level,
            headline=warning.headline,
            begins=_local(warning.onset),
            ends=_local(warning.expires),
            upcoming=warning.is_upcoming(now) or None,
            strongest_phase=warning.peak or None,
            description=warning.description,
        )
        for warning in (*data.warnings.data.active, *data.warnings.data.upcoming)
    ]


def _of_entry(hass: HomeAssistant, entry: ConfigEntry[EntryData], day: date | None) -> dict[str, Any]:
    data = entry.runtime_data
    snap = data.forecast.data
    days = {row["date"]: row for row in map(_day, daily_forecast(snap))}
    out: dict[str, Any] = {"place": place_name(entry)}
    if day is None:
        out |= {"now": _now(data), "days": list(days.values())}
    else:
        if day == dt_util.now().date():
            out["now"] = _now(data)
        out["day"] = days.get(day.isoformat())
        out["hours"] = [
            _hour(row) for row in hourly_forecast(snap) if datetime.fromisoformat(row["datetime"]).date() == day
        ]
    if (warnings := _warnings(hass, entry)) is not None:
        out["warnings"] = warnings
    return out


async def _of_any_place(hass: HomeAssistant, place: str, day: date | None) -> ToolResult:
    """The days of a place that is not set up. What is read counts towards
    the traffic of the first loaded entry, as for the map of Switzerland."""
    loaded: list[ConfigEntry[EntryData]] = hass.config_entries.async_loaded_entries(DOMAIN)

    def account(requests: int, nbytes: int) -> None:
        if loaded and loaded[0].runtime_data.forecast.data is not None:
            loaded[0].runtime_data.forecast._account(loaded[0].runtime_data.forecast.data, requests, nbytes)

    try:
        matches, days = await national(hass).async_any_place(place, account)
    except OgdError as err:
        raise HomeAssistantError(f"The MeteoSwiss forecast cannot be read right now: {err}") from err
    if not matches:
        return ToolResult(data={"error": f"No place in Switzerland found for {place!r}"}, error=True)
    found = matches[0]
    out: dict[str, Any] = {"place": f"{found.postal_code} {found.name}".strip()}
    if others := sorted({point.name for point in matches[1:]} - {found.name}):
        out["other_places_with_a_similar_name"] = others[:5]
    rows = [
        {
            **_day_label(date.fromisoformat(row["date"])),
            "weather": meaning_for(row.get("symbol")),
            **{name: row[key] for key, name in (("high", "high"), ("low", "low"), ("rain", "rain_mm")) if key in row},
        }
        for row in days
        if day is None or row["date"] == day.isoformat()
    ]
    out["days"] = rows
    out["note"] = "Only days: the hours are known for the places set up in Home Assistant."
    if (warnings := _country_warnings(hass, found.lat, found.lon)) is not None:
        out["warnings"] = warnings
    return ToolResult(data=out)


def _daylight(hass: HomeAssistant, day: date) -> tuple[int, int]:
    """The full hours of a day between which it is light."""
    first, last = DAYTIME
    if (sunrise := get_astral_event_date(hass, "sunrise", day)) is not None:
        first = max(first, dt_util.as_local(sunrise).hour)
    if (sunset := get_astral_event_date(hass, "sunset", day)) is not None:
        last = min(last, dt_util.as_local(sunset).hour + 1)
    return first, last


def _window(found: dict[str, Any]) -> dict[str, Any]:
    start, end = (dt_util.as_local(datetime.fromisoformat(found[key])) for key in ("start", "end"))
    return {
        **_day_label(start.date()),
        "from": start.strftime("%H:%M"),
        "to": end.strftime("%H:%M"),
        **_filled(
            rain_mm=found["precipitation_mm"],
            sunshine_hours=found["sunshine_h"],
            gust=found["max_gust_kmh"],
            temperature=found["mean_temperature"],
        ),
    }


class GetWeatherTool(Tool):
    """The weather of a place."""

    name = f"{DOMAIN}__get_weather"
    title = "Get the weather in Switzerland"
    description = (
        "Get the MeteoSwiss weather of a place in Switzerland: the next days, official weather warnings and, "
        "for the user's own places, the conditions now and whether rain is approaching. "
        "With a date it also tells that day's hours (own places only); use it for today, tonight or an afternoon."
    )
    annotations = _ANNOTATIONS
    integration = DOMAIN
    parameters = probatio.Schema(
        {
            probatio.Optional("place", description="Name or postal code. Leave out for the user's own place."): str,
            probatio.Optional("date", description="A single day as YYYY-MM-DD. Leave out for the next days."): str,
        }
    )

    @override
    async def async_call(self, hass: HomeAssistant, tool_input: ToolInput, llm_context: LLMContext) -> ToolResult:
        """Look the forecast up."""
        args = self.parameters(tool_input.tool_args)
        day: date | None = None
        if args.get("date"):
            try:
                day = date.fromisoformat(args["date"])
            except ValueError:
                return ToolResult(data={"error": f"Not a date in the form YYYY-MM-DD: {args['date']}"}, error=True)
        place = (args.get("place") or "").strip()
        entry = _entry_for(_loaded(hass, llm_context.assistant), place)
        if entry is not None:
            return ToolResult(data=_of_entry(hass, entry, day))
        if not place:
            return ToolResult(data={"error": "The user's own place is not known here. Ask for a place."}, error=True)
        return await _of_any_place(hass, place, day)


class BestWindowTool(Tool):
    """The best hours for something outside."""

    name = f"{DOMAIN}__best_window"
    title = "Find the best weather window"
    description = (
        "Find the driest, sunniest or calmest stretch of some hours within the next two days at one of the user's "
        "own places, for example to dry laundry, mow the lawn or go for a walk. Tells the best one of each day; "
        "other stretches of that day may be nearly as good."
    )
    annotations = _ANNOTATIONS
    integration = DOMAIN
    parameters = probatio.Schema(
        {
            probatio.Optional("place", description="One of the user's own places. Leave out for the first."): str,
            probatio.Optional("criterion", default="dry"): probatio.In(["dry", "sunny", "calm"]),
            probatio.Optional("hours", default=3, description="Length of the stretch"): probatio.All(
                probatio.Coerce(int), probatio.Range(min=1, max=12)
            ),
            probatio.Optional("within", default=24, description="It starts within this many hours"): probatio.All(
                probatio.Coerce(int), probatio.Range(min=3, max=48)
            ),
            probatio.Optional(
                "daytime_only", default=True, description="In daylight; false to include the night"
            ): bool,
        }
    )

    @override
    async def async_call(self, hass: HomeAssistant, tool_input: ToolInput, llm_context: LLMContext) -> ToolResult:
        """Look for the window in the hourly forecast."""
        args = self.parameters(tool_input.tool_args)
        entry = _entry_for(_loaded(hass, llm_context.assistant), args.get("place"))
        if entry is None:
            return ToolResult(data={"error": "Not one of the user's own places"}, error=True)
        snap, wanted = entry.runtime_data.forecast.data, (args["hours"], args["within"], args["criterion"])
        if args["daytime_only"]:
            today = dt_util.now().date()
            days = [today + timedelta(days=ahead) for ahead in range(3)]
            found = [best_window(snap, *wanted, {day: _daylight(hass, day)}) for day in days]
        else:
            found = [best_window(snap, *wanted)]
        windows: list[Any] = [_window(item) for item in found if item is not None]
        if not windows:
            return ToolResult(data={"error": "No such stretch within these hours; try a longer time"}, error=True)
        return ToolResult(data={"place": place_name(entry), "criterion": args["criterion"], "best_of_each_day": windows})


@callback
def async_get_tools(hass: HomeAssistant, llm_context: LLMContext, api_id: str) -> LLMTools | None:
    """The weather tools, for Assist."""
    if api_id != LLM_API_ASSIST or not hass.config_entries.async_loaded_entries(DOMAIN):
        return None
    entries = _loaded(hass, llm_context.assistant)
    tools: list[Tool] = [GetWeatherTool()]
    today = dt_util.now()
    prompt = f"{PROMPT} Today is {today:%A}, {today:%Y-%m-%d}."
    if entries:
        prompt += f" The user's own places: {'; '.join(place_name(entry) for entry in entries)}."
        if any(entry.runtime_data.forecast.hourly_enabled for entry in entries):
            tools.append(BestWindowTool())
    return LLMTools(tools=tools, prompt=prompt)
