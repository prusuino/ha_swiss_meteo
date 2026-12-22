"""Config flow: a location (the instance's by default) or a place / postal
code search, then the forecast point, the weather station and the pollen
station nearest to it, pre-selected, and the nearest stations of the
precipitation network (pre-selected when one is nearer than the weather
station). The options (hourly forecast,
extended values, official warnings, radar, gust threshold) and the stations
can be changed later in the Configure dialog; Reconfigure (the entry's
menu) moves the entry to another place with the same two steps as the
setup, keeping its entities, their ids and history.

Further places for the official warnings are subentries of an entry: a
marker on the map or a place search, nothing else (PlaceSubentryFlow). So
are the rooms whose air is compared with the air outside (RoomSubentryFlow:
a name and two sensors) and the persons the rain and the warnings are told
for where they are (PersonSubentryFlow: the entity to follow)."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, ConfigSubentryFlow, OptionsFlow, SubentryFlowResult
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

try:  # Home Assistant 2026.10 and newer validate with probatio
    import probatio as vol
except ImportError:  # pragma: no cover - older Home Assistant
    import voluptuous as vol  # type: ignore[no-redef]

from .const import (
    CONF_EXTENDED,
    CONF_GUST_THRESHOLD,
    CONF_HISTORY,
    CONF_HISTORY_YEARS,
    CONF_HOURLY,
    CONF_OPEN_METEO,
    CONF_OWN_TEMPERATURE,
    CONF_PERSON,
    CONF_POINT_HEIGHT,
    CONF_POINT_ID,
    CONF_POINT_LAT,
    CONF_POINT_LON,
    CONF_POINT_NAME,
    CONF_POINT_TYPE,
    CONF_POLLEN_STATION,
    CONF_POLLEN_STATION_NAME,
    CONF_PRECIP_STATION,
    CONF_PRECIP_STATION_NAME,
    CONF_RADAR,
    CONF_RADAR_WEB,
    CONF_ROOM_HUMIDITY,
    CONF_ROOM_NAME,
    CONF_ROOM_TEMPERATURE,
    CONF_STATION,
    CONF_STATION_NAME,
    CONF_WARNINGS,
    DATA_PENDING_REWRITE,
    DEFAULT_GUST_THRESHOLD,
    DEFAULT_HISTORY_YEARS,
    DOMAIN,
    HISTORY_KEEP,
    HISTORY_REWRITE,
    MAX_PERSONS,
    MAX_PLACES,
    MAX_ROOMS,
    POINT_TYPE_MOUNTAIN,
    POINT_TYPE_POSTAL,
    POINT_TYPE_STATION,
    SUBENTRY_PERSON,
    SUBENTRY_PLACE,
    SUBENTRY_ROOM,
)
from .ogd import OgdError, Point, Station, async_fetch_points, async_fetch_precip_stations, async_fetch_stations, nearest
from .place_names import named_otherwise, plain_query, spellings
from .pollen import PollenStation, async_fetch_pollen_stations

_LOGGER = logging.getLogger(__name__)

CONF_LOCATION = "location"
CONF_SEARCH = "search"
CONF_POINT = "point"
_MAX_MATCHES = 12
NO_STATION = "none"
_NEAREST_POINTS = 5
_NEAREST_STATIONS = 4
_NEAREST_PRECIP = 4
_NEAREST_POLLEN = 3

# Station choices live in the options once Configure was used; a reconfigure
# writes the new choice to the data and drops these so the data counts again.
_STATION_KEYS = (
    CONF_STATION,
    CONF_STATION_NAME,
    CONF_PRECIP_STATION,
    CONF_PRECIP_STATION_NAME,
    CONF_POLLEN_STATION,
    CONF_POLLEN_STATION_NAME,
)


def _history_schema() -> vol.Schema:
    """What to do with the statistics of the station before."""
    return vol.Schema(
        {
            vol.Required(CONF_HISTORY, default=HISTORY_KEEP): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[HISTORY_KEEP, HISTORY_REWRITE], mode=selector.SelectSelectorMode.LIST, translation_key=CONF_HISTORY
                )
            ),
            vol.Required(CONF_HISTORY_YEARS, default=DEFAULT_HISTORY_YEARS): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=20, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
        }
    )


def _note_history_choice(hass: HomeAssistant, entry_id: str, user_input: dict[str, Any]) -> None:
    """Remember a chosen rewrite for the setup that follows the change."""
    pending: dict[str, int] = hass.data.setdefault(DATA_PENDING_REWRITE, {})
    if user_input.get(CONF_HISTORY) == HISTORY_REWRITE:
        pending[entry_id] = int(user_input.get(CONF_HISTORY_YEARS, DEFAULT_HISTORY_YEARS))
    else:
        pending.pop(entry_id, None)


def _point_label(distance: float, point: Point) -> str:
    kind = {POINT_TYPE_STATION: "station", POINT_TYPE_POSTAL: "", POINT_TYPE_MOUNTAIN: "mountain"}.get(point.point_type, "")
    name = f"{point.postal_code} {point.name}" if point.postal_code else point.name
    height = f", {point.height:.0f} m" if point.height is not None else ""
    kind_text = f" ({kind})" if kind else ""
    return f"{name}{kind_text}{height} – {distance:.1f} km"


def _station_label(distance: float, station: Station) -> str:
    height = f", {station.height:.0f} m" if station.height is not None else ""
    return f"{station.name} {station.canton} ({station.abbr}{height}) – {distance:.1f} km"


def _pollen_label(distance: float, station: PollenStation) -> str:
    height = f", {station.height:.0f} m" if station.height is not None else ""
    return f"{station.name} {station.canton} ({station.abbr}{height}) – {distance:.1f} km"


def _point_value(point: Point) -> str:
    return f"{point.point_type}:{point.point_id}"


def _point_title(point: Point) -> str:
    return f"{point.postal_code} {point.name}".strip() if point.postal_code else point.name


def search_points(points: list[Point], text: str) -> list[Point]:
    """The points whose postal code or name matches the text: postal code
    prefix first, then the place of exactly that name, then names starting
    with the text, then names containing it. The text may also be '8001 Zürich' style; the postal code alone
    decides then. Names are compared without accents (Geneve, Zuerich),
    and a place is also found under its name in another national language
    or in English (Genf, Ginevra, Geneva: see place_names.py)."""
    typed = " ".join(text.split())
    if not typed:
        return []
    first = typed.split(" ", 1)[0]
    plz = first if first.isdigit() else ""
    name_q = plain_query(typed[len(first):] if plz else typed)
    if not plz and not name_q:
        return []
    others = named_otherwise(name_q)

    def rank(point: Point) -> int:
        """1: the name is the text, or the place the text names in another
        language, 2: the name starts with the text, 3: it contains the
        text, 0: no match."""
        forms = spellings(point.name or "")
        if name_q in forms or any(forms[0] == other or forms[0].startswith(other + " ") for other in others):
            return 1
        if any(form.startswith(name_q) for form in forms):
            return 2
        return 3 if any(name_q in form for form in forms) else 0

    tiers: tuple[list[Point], list[Point], list[Point], list[Point]] = ([], [], [], [])
    for p in points:
        code = str(p.postal_code or "")
        if plz:
            if code.startswith(plz) and (not name_q or rank(p)):
                tiers[0].append(p)
            continue
        if found := rank(p):
            tiers[found].append(p)
    # places (postal-code centres) before stations and mountain points within each tier
    out = [p for tier in tiers for p in sorted(tier, key=lambda p: (p.point_type != POINT_TYPE_POSTAL, str(p.postal_code or ""), p.name or ""))]
    if plz and not out and len(plz) >= 3:
        # no such postal code in the list (3000 Bern has only its delivery
        # districts 3004…): offer the numerically nearest codes of the area
        target = int(plz.ljust(4, "0")[:4])
        near = [p for p in points if str(p.postal_code or "").isdigit() and str(p.postal_code)[:2] == plz[:2] and (not name_q or rank(p))]
        near.sort(key=lambda p: (abs(int(p.postal_code) - target), p.name or ""))
        out = near
    return out[:_MAX_MATCHES]


class SwissMeteoConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._lat: float | None = None
        self._lon: float | None = None
        self._points: list[tuple[float, Point]] = []
        self._stations: list[tuple[float, Station]] = []
        self._precip: list[tuple[float, Station]] = []
        self._pollen: list[tuple[float, PollenStation]] = []
        self._hourly = True
        self._extended = False
        self._warnings = True
        self._radar = True
        self._radar_web = False
        self._open_meteo = False
        self._all_points: list[Point] = []
        self._all_stations: list[Station] = []
        self._all_precip: list[Station] = []
        self._all_pollen: list[PollenStation] = []
        self._matches: list[Point] = []
        # The entry being reconfigured; None while setting up a new one.
        self._entry: ConfigEntry | None = None
        # The reconfigure choice, held while the history question is open.
        self._chosen: tuple[Point, Station | None, PollenStation | None, Station | None] | None = None

    # ------------------------------------------------------------ shared

    async def _async_location_submitted(
        self, user_input: dict[str, Any], search_step: str, place_step: str
    ) -> tuple[ConfigFlowResult | None, dict[str, str]]:
        """Handle the location form of setup and reconfigure: read the
        lists, then go to the search results or straight to the places
        around the location. Returns the next step's result, or None with
        the form errors to show. (A flow result is itself a dict, so the
        two are told apart by position, not by type.)"""
        errors: dict[str, str] = {}
        loc = user_input[CONF_LOCATION]
        self._lat, self._lon = float(loc["latitude"]), float(loc["longitude"])
        search = str(user_input.get(CONF_SEARCH) or "").strip()
        session = async_get_clientsession(self.hass)
        try:
            points = await async_fetch_points(session)
            stations = await async_fetch_stations(session)
            precip = await async_fetch_precip_stations(session)
            pollen = await async_fetch_pollen_stations(session)
        except OgdError as err:
            _LOGGER.debug("Point lists not readable: %s", err)
            errors["base"] = "cannot_connect"
            return None, errors
        self._all_points = points
        self._all_stations = stations
        self._all_precip = precip
        self._all_pollen = pollen
        if search:
            self._matches = search_points(points, search)
            if not self._matches:
                errors[CONF_SEARCH] = "no_match"
                return None, errors
            return await getattr(self, f"async_step_{search_step}")(), errors
        self._pick_around(self._lat, self._lon)
        return await getattr(self, f"async_step_{place_step}")(), errors

    def _pick_around(self, lat: float, lon: float, chosen: Point | None = None) -> None:
        """The nearest forecast points, weather, precipitation and pollen
        stations around a location; a chosen point (from the search) goes
        first."""
        points = nearest(self._all_points, lat, lon, _NEAREST_POINTS)
        if chosen is not None:
            others = [(d, p) for d, p in points if _point_value(p) != _point_value(chosen)]
            points = [(0.0, chosen)] + others[: _NEAREST_POINTS - 1]
        self._points = points
        self._stations = nearest(self._all_stations, lat, lon, _NEAREST_STATIONS)
        self._precip = nearest(self._all_precip, lat, lon, _NEAREST_PRECIP)
        self._pollen = nearest(self._all_pollen, lat, lon, _NEAREST_POLLEN)

    def _location_schema(self, lat: float, lon: float, with_options: bool) -> vol.Schema:
        fields: dict[Any, Any] = {
            vol.Required(CONF_LOCATION, default={"latitude": lat, "longitude": lon}): selector.LocationSelector(),
            vol.Optional(CONF_SEARCH, default=""): selector.TextSelector(),
        }
        if with_options:
            fields.update(
                {
                    vol.Required(CONF_HOURLY, default=True): selector.BooleanSelector(),
                    vol.Required(CONF_EXTENDED, default=False): selector.BooleanSelector(),
                    vol.Required(CONF_WARNINGS, default=True): selector.BooleanSelector(),
                    vol.Required(CONF_RADAR, default=True): selector.BooleanSelector(),
                    vol.Required(CONF_RADAR_WEB, default=False): selector.BooleanSelector(),
                    vol.Required(CONF_OPEN_METEO, default=False): selector.BooleanSelector(),
                }
            )
        return vol.Schema(fields)

    async def _async_search_form(
        self, step_id: str, user_input: dict[str, Any] | None, place_step: str
    ) -> ConfigFlowResult:
        """The places matching the search text; the chosen one becomes the
        location, and the stations are picked around it."""
        if user_input is not None:
            chosen = user_input[CONF_POINT]
            point = next(p for p in self._matches if _point_value(p) == chosen)
            self._lat, self._lon = point.lat, point.lon
            self._pick_around(self._lat, self._lon, point)
            result: ConfigFlowResult = await getattr(self, f"async_step_{place_step}")()
            return result
        options = [selector.SelectOptionDict(value=_point_value(p), label=_point_label(0.0, p).rsplit(" – ", 1)[0]) for p in self._matches]
        schema = vol.Schema(
            {
                vol.Required(CONF_POINT, default=options[0]["value"]): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.LIST)
                ),
            }
        )
        return self.async_show_form(step_id=step_id, data_schema=schema)

    def _current(self, key: str) -> str:
        """The current station choice of the entry being reconfigured
        (options win over data), NO_STATION when there is none."""
        if self._entry is None:
            return NO_STATION
        return str(self._entry.options.get(key, self._entry.data.get(key, "")) or "") or NO_STATION

    async def _async_place_form(self, step_id: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        if user_input is not None:
            chosen = user_input[CONF_POINT]
            point = next(p for _d, p in self._points if _point_value(p) == chosen)
            station_abbr = user_input.get(CONF_STATION, NO_STATION)
            station = next((s for _d, s in self._stations if s.abbr == station_abbr), None)
            precip_abbr = user_input.get(CONF_PRECIP_STATION, NO_STATION)
            precip = next((s for _d, s in self._precip if s.abbr == precip_abbr), None)
            pollen_abbr = user_input.get(CONF_POLLEN_STATION, NO_STATION)
            pollen = next((p for _d, p in self._pollen if p.abbr == pollen_abbr), None)
            if self._entry is not None and station is not None and station.abbr != self._current(CONF_STATION):
                # another weather station: ask about the statistics first
                self._chosen = (point, station, pollen, precip)
                return await self.async_step_reconfigure_history()
            return await self._async_finish(point, station, pollen, precip)

        point_options = [
            selector.SelectOptionDict(value=_point_value(p), label=_point_label(d, p)) for d, p in self._points
        ]
        station_options = [
            selector.SelectOptionDict(value=s.abbr, label=_station_label(d, s)) for d, s in self._stations
        ]
        station_options.append(selector.SelectOptionDict(value=NO_STATION, label="–"))
        precip_options = [
            selector.SelectOptionDict(value=s.abbr, label=_station_label(d, s)) for d, s in self._precip
        ]
        precip_options.append(selector.SelectOptionDict(value=NO_STATION, label="–"))
        pollen_options = [
            selector.SelectOptionDict(value=p.abbr, label=_pollen_label(d, p)) for d, p in self._pollen
        ]
        pollen_options.append(selector.SelectOptionDict(value=NO_STATION, label="–"))

        # Setup: nearest first. Reconfigure: the entry's current choices when
        # they are among the offered ones, otherwise nearest as well.
        point_default = point_options[0]["value"]
        station_default = station_options[0]["value"]
        pollen_default = pollen_options[0]["value"]
        # A precipitation station measures rain and nothing else, so it is
        # only the better source when it is nearer than the weather station.
        precip_default = NO_STATION
        if self._precip and (not self._stations or self._precip[0][0] < self._stations[0][0]):
            precip_default = self._precip[0][1].abbr
        if self._entry is not None:
            data = self._entry.data
            current_point = f"{data.get(CONF_POINT_TYPE)}:{data.get(CONF_POINT_ID)}"
            if any(o["value"] == current_point for o in point_options):
                point_default = current_point
            current_station = self._current(CONF_STATION)
            if any(o["value"] == current_station for o in station_options):
                station_default = current_station
            current_precip = self._current(CONF_PRECIP_STATION)
            if any(o["value"] == current_precip for o in precip_options):
                precip_default = current_precip
            current_pollen = self._current(CONF_POLLEN_STATION)
            if any(o["value"] == current_pollen for o in pollen_options):
                pollen_default = current_pollen
        schema = vol.Schema(
            {
                vol.Required(CONF_POINT, default=point_default): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=point_options, mode=selector.SelectSelectorMode.LIST)
                ),
                vol.Required(CONF_STATION, default=station_default): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=station_options, mode=selector.SelectSelectorMode.LIST)
                ),
                vol.Required(CONF_PRECIP_STATION, default=precip_default): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=precip_options, mode=selector.SelectSelectorMode.LIST)
                ),
                vol.Required(CONF_POLLEN_STATION, default=pollen_default): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=pollen_options, mode=selector.SelectSelectorMode.LIST)
                ),
            }
        )
        return self.async_show_form(step_id=step_id, data_schema=schema)

    async def _async_finish(
        self, point: Point, station: Station | None, pollen: PollenStation | None, precip: Station | None = None
    ) -> ConfigFlowResult:
        """Create the entry, or update the one being reconfigured."""
        unique_id = f"{point.point_type}-{point.point_id}"
        await self.async_set_unique_id(unique_id)
        place = {
            CONF_POINT_TYPE: point.point_type,
            CONF_POINT_ID: point.point_id,
            CONF_POINT_NAME: point.name,
            CONF_POINT_LAT: point.lat,
            CONF_POINT_LON: point.lon,
            CONF_POINT_HEIGHT: point.height,
            CONF_STATION: station.abbr if station else "",
            CONF_STATION_NAME: station.name if station else "",
            CONF_PRECIP_STATION: precip.abbr if precip else "",
            CONF_PRECIP_STATION_NAME: precip.name if precip else "",
            CONF_POLLEN_STATION: pollen.abbr if pollen else "",
            CONF_POLLEN_STATION_NAME: pollen.name if pollen else "",
        }
        if self._entry is None:
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=_point_title(point),
                data={
                    **place,
                    CONF_HOURLY: self._hourly,
                    CONF_EXTENDED: self._extended,
                    CONF_WARNINGS: self._warnings,
                    CONF_RADAR: self._radar,
                    CONF_RADAR_WEB: self._radar_web,
                    CONF_OPEN_METEO: self._open_meteo,
                },
            )
        if unique_id != self._entry.unique_id:
            self._abort_if_unique_id_configured()
        # Update only: the entry's update listener reloads it on a change
        # (Home Assistant asks integrations with a listener to do it that way).
        self.hass.config_entries.async_update_entry(
            self._entry,
            unique_id=unique_id,
            title=_point_title(point),
            data={**self._entry.data, **place},
            options={k: v for k, v in self._entry.options.items() if k not in _STATION_KEYS},
        )
        return self.async_abort(reason="reconfigure_successful")

    # ------------------------------------------------------------- setup

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._hourly = bool(user_input.get(CONF_HOURLY, True))
            self._extended = bool(user_input.get(CONF_EXTENDED, False))
            self._warnings = bool(user_input.get(CONF_WARNINGS, True))
            self._radar = bool(user_input.get(CONF_RADAR, True))
            self._radar_web = bool(user_input.get(CONF_RADAR_WEB, False))
            self._open_meteo = bool(user_input.get(CONF_OPEN_METEO, False))
            result, errors = await self._async_location_submitted(user_input, "search", "place")
            if result is not None:
                return result
        schema = self._location_schema(self.hass.config.latitude, self.hass.config.longitude, with_options=True)
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_search(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_search_form("search", user_input, "place")

    async def async_step_place(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_place_form("place", user_input)

    # ------------------------------------------------------- reconfigure

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Move the entry to another place: location or search, then the
        point and stations around it. The hourly/extended/warnings/radar
        switches stay as set in Configure."""
        self._entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            result, errors = await self._async_location_submitted(user_input, "reconfigure_search", "reconfigure_place")
            if result is not None:
                return result
        lat = float(self._entry.data.get(CONF_POINT_LAT, self.hass.config.latitude))
        lon = float(self._entry.data.get(CONF_POINT_LON, self.hass.config.longitude))
        schema = self._location_schema(lat, lon, with_options=False)
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)

    async def async_step_reconfigure_search(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_search_form("reconfigure_search", user_input, "reconfigure_place")

    async def async_step_reconfigure_place(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_place_form("reconfigure_place", user_input)

    async def async_step_reconfigure_history(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Another weather station was chosen: keep the statistics, or
        rewrite them from the archive of the new station."""
        assert self._entry is not None and self._chosen is not None
        if user_input is not None:
            _note_history_choice(self.hass, self._entry.entry_id, user_input)
            return await self._async_finish(*self._chosen)
        return self.async_show_form(
            step_id="reconfigure_history", data_schema=_history_schema(), description_placeholders={"station": self._chosen[1].name if self._chosen[1] else ""}
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> SwissMeteoOptionsFlow:
        return SwissMeteoOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(cls, config_entry: ConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_PLACE: PlaceSubentryFlow, SUBENTRY_ROOM: RoomSubentryFlow, SUBENTRY_PERSON: PersonSubentryFlow}


def place_unique_id(lat: float, lon: float) -> str:
    """Two places closer than about a hundred metres are the same place."""
    return f"{lat:.3f},{lon:.3f}"


class PlaceSubentryFlow(ConfigSubentryFlow):
    """A further place the official warnings are told for: where the
    holiday home stands, where the parents live. A marker on the map, or
    a place or postal code to search for; the place is then named after
    the forecast point found (the nearest one for a marker). Nothing but
    its name and coordinates is kept, and nothing more is read for it
    than the alerts that cover it."""

    def __init__(self) -> None:
        self._matches: list[Point] = []

    def _taken(self, unique_id: str) -> bool:
        """Is there another place of the entry at these coordinates?"""
        own = self._get_reconfigure_subentry().subentry_id if self.source == "reconfigure" else None
        return any(
            sub.unique_id == unique_id and sub.subentry_id != own for sub in self._get_entry().subentries.values()
        )

    def _finish(self, point: Point, lat: float, lon: float) -> SubentryFlowResult:
        """Keep the place under the name of the forecast point: with its
        postal code as the title in the list, without it for the device."""
        unique_id = place_unique_id(lat, lon)
        if self._taken(unique_id):
            return self.async_abort(reason="already_configured")
        title = _point_title(point)
        data = {CONF_POINT_NAME: point.name, CONF_POINT_LAT: lat, CONF_POINT_LON: lon}
        if self.source == "reconfigure":
            return self.async_update_and_abort(
                self._get_entry(), self._get_reconfigure_subentry(), title=title, data=data, unique_id=unique_id
            )
        return self.async_create_entry(title=title, data=data, unique_id=unique_id)

    async def _async_location_form(
        self, step_id: str, search_step: str, user_input: dict[str, Any] | None, lat: float, lon: float
    ) -> SubentryFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            loc = user_input[CONF_LOCATION]
            lat, lon = float(loc["latitude"]), float(loc["longitude"])
            search = str(user_input.get(CONF_SEARCH) or "").strip()
            try:
                points = await async_fetch_points(async_get_clientsession(self.hass))
            except OgdError as err:
                _LOGGER.debug("Point list not readable: %s", err)
                errors["base"] = "cannot_connect"
            else:
                if search:
                    self._matches = search_points(points, search)
                    if self._matches:
                        result: SubentryFlowResult = await getattr(self, f"async_step_{search_step}")()
                        return result
                    errors[CONF_SEARCH] = "no_match"
                else:
                    around = nearest(points, lat, lon, 1)
                    if around:
                        return self._finish(around[0][1], lat, lon)
                    errors["base"] = "cannot_connect"
        schema = vol.Schema(
            {
                vol.Required(CONF_LOCATION, default={"latitude": lat, "longitude": lon}): selector.LocationSelector(),
                vol.Optional(CONF_SEARCH, default=""): selector.TextSelector(),
            }
        )
        return self.async_show_form(step_id=step_id, data_schema=schema, errors=errors)

    async def _async_search_form(self, step_id: str, user_input: dict[str, Any] | None) -> SubentryFlowResult:
        if user_input is not None:
            point = next(p for p in self._matches if _point_value(p) == user_input[CONF_POINT])
            return self._finish(point, point.lat, point.lon)
        options = [selector.SelectOptionDict(value=_point_value(p), label=_point_label(0.0, p).rsplit(" – ", 1)[0]) for p in self._matches]
        schema = vol.Schema(
            {
                vol.Required(CONF_POINT, default=options[0]["value"]): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.LIST)
                ),
            }
        )
        return self.async_show_form(step_id=step_id, data_schema=schema)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        entry = self._get_entry()
        if not entry.options.get(CONF_WARNINGS, entry.data.get(CONF_WARNINGS, True)):
            return self.async_abort(reason="warnings_off")
        if sum(1 for sub in entry.subentries.values() if sub.subentry_type == SUBENTRY_PLACE) >= MAX_PLACES:
            return self.async_abort(reason="too_many_places")
        return await self._async_location_form("user", "search", user_input, self.hass.config.latitude, self.hass.config.longitude)

    async def async_step_search(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        return await self._async_search_form("search", user_input)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Move the place: its two entities and their history stay."""
        data = self._get_reconfigure_subentry().data
        return await self._async_location_form(
            "reconfigure", "reconfigure_search", user_input, float(data[CONF_POINT_LAT]), float(data[CONF_POINT_LON])
        )

    async def async_step_reconfigure_search(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        return await self._async_search_form("reconfigure_search", user_input)


def _count(entry: ConfigEntry, subentry_type: str) -> int:
    return sum(1 for sub in entry.subentries.values() if sub.subentry_type == subentry_type)


class RoomSubentryFlow(ConfigSubentryFlow):
    """A room whose air is compared with the air outside: a name, and the
    temperature and the humidity sensor that measure the room. The air
    outside is the one of the entry's weather station, so an entry without
    a station takes no rooms."""

    def _taken(self, unique_id: str) -> bool:
        own = self._get_reconfigure_subentry().subentry_id if self.source == "reconfigure" else None
        return any(sub.unique_id == unique_id and sub.subentry_id != own for sub in self._get_entry().subentries.values())

    async def _async_form(self, step_id: str, user_input: dict[str, Any] | None, current: dict[str, Any]) -> SubentryFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            name = str(user_input[CONF_ROOM_NAME]).strip()
            temperature, humidity = str(user_input[CONF_ROOM_TEMPERATURE]), str(user_input[CONF_ROOM_HUMIDITY])
            unique_id = f"{temperature}|{humidity}"
            if not name:
                errors[CONF_ROOM_NAME] = "no_name"
            elif self._taken(unique_id):
                return self.async_abort(reason="already_configured")
            else:
                data = {CONF_ROOM_NAME: name, CONF_ROOM_TEMPERATURE: temperature, CONF_ROOM_HUMIDITY: humidity}
                if self.source == "reconfigure":
                    return self.async_update_and_abort(self._get_entry(), self._get_reconfigure_subentry(), title=name, data=data, unique_id=unique_id)
                return self.async_create_entry(title=name, data=data, unique_id=unique_id)
            current = user_input
        schema = vol.Schema(
            {
                vol.Required(CONF_ROOM_NAME, default=str(current.get(CONF_ROOM_NAME) or "")): selector.TextSelector(),
                vol.Required(CONF_ROOM_TEMPERATURE, description={"suggested_value": current.get(CONF_ROOM_TEMPERATURE) or None}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
                ),
                vol.Required(CONF_ROOM_HUMIDITY, description={"suggested_value": current.get(CONF_ROOM_HUMIDITY) or None}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="humidity")
                ),
            }
        )
        return self.async_show_form(step_id=step_id, data_schema=schema, errors=errors)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        entry = self._get_entry()
        if not entry.options.get(CONF_STATION, entry.data.get(CONF_STATION)):
            return self.async_abort(reason="no_station")
        if _count(entry, SUBENTRY_ROOM) >= MAX_ROOMS:
            return self.async_abort(reason="too_many_rooms")
        return await self._async_form("user", user_input, {})

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Another name or other sensors: the entities of the room keep their ids and history."""
        return await self._async_form("reconfigure", user_input, dict(self._get_reconfigure_subentry().data))


class PersonSubentryFlow(ConfigSubentryFlow):
    """A person (or a device tracker) the rain on the radar and the
    official warnings are told for where they are. Nothing but the entity
    is kept; where it is, is read from its state while the entry runs."""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        entry = self._get_entry()
        radar = entry.options.get(CONF_RADAR, entry.data.get(CONF_RADAR, True))
        warnings = entry.options.get(CONF_WARNINGS, entry.data.get(CONF_WARNINGS, True))
        if not radar and not warnings:
            return self.async_abort(reason="nothing_to_follow")
        if _count(entry, SUBENTRY_PERSON) >= MAX_PERSONS:
            return self.async_abort(reason="too_many_persons")
        if user_input is not None:
            entity_id = str(user_input[CONF_PERSON])
            if any(sub.unique_id == entity_id for sub in entry.subentries.values()):
                return self.async_abort(reason="already_configured")
            state = self.hass.states.get(entity_id)
            title = str(state.name) if state is not None else entity_id.split(".", 1)[-1]
            return self.async_create_entry(title=title, data={CONF_PERSON: entity_id}, unique_id=entity_id)
        schema = vol.Schema(
            {vol.Required(CONF_PERSON): selector.EntitySelector(selector.EntitySelectorConfig(domain=["person", "device_tracker"]))}
        )
        return self.async_show_form(step_id="user", data_schema=schema)


class SwissMeteoOptionsFlow(OptionsFlow):
    """Hourly forecast on/off, extended values on/off, other stations."""

    def __init__(self) -> None:
        self._options: dict[str, Any] = {}

    async def async_step_history(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Another weather station was chosen: keep the statistics, or
        rewrite them from the archive of the new station."""
        if user_input is not None:
            _note_history_choice(self.hass, self.config_entry.entry_id, user_input)
            return self.async_create_entry(title="", data=self._options)
        return self.async_show_form(
            step_id="history", data_schema=_history_schema(), description_placeholders={"station": self._options.get(CONF_STATION_NAME, "")}
        )

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        errors: dict[str, str] = {}
        if user_input is not None:
            station_abbr = user_input.get(CONF_STATION, NO_STATION)
            station_name = ""
            if station_abbr != NO_STATION:
                try:
                    stations = await async_fetch_stations(async_get_clientsession(self.hass))
                    station_name = next((s.name for s in stations if s.abbr == station_abbr), station_abbr)
                except OgdError:
                    station_name = station_abbr
            precip_abbr = user_input.get(CONF_PRECIP_STATION, NO_STATION)
            precip_name = ""
            if precip_abbr != NO_STATION:
                try:
                    precip_stations = await async_fetch_precip_stations(async_get_clientsession(self.hass))
                    precip_name = next((s.name for s in precip_stations if s.abbr == precip_abbr), precip_abbr)
                except OgdError:
                    precip_name = precip_abbr
            pollen_abbr = user_input.get(CONF_POLLEN_STATION, NO_STATION)
            pollen_name = ""
            if pollen_abbr != NO_STATION:
                try:
                    pollen_stations = await async_fetch_pollen_stations(async_get_clientsession(self.hass))
                    pollen_name = next((p.name for p in pollen_stations if p.abbr == pollen_abbr), pollen_abbr)
                except OgdError:
                    pollen_name = pollen_abbr
            options = {
                CONF_HOURLY: bool(user_input.get(CONF_HOURLY, True)),
                CONF_EXTENDED: bool(user_input.get(CONF_EXTENDED, False)),
                CONF_WARNINGS: bool(user_input.get(CONF_WARNINGS, True)),
                CONF_RADAR: bool(user_input.get(CONF_RADAR, True)),
                CONF_RADAR_WEB: bool(user_input.get(CONF_RADAR_WEB, False)),
                CONF_OPEN_METEO: bool(user_input.get(CONF_OPEN_METEO, False)),
                CONF_GUST_THRESHOLD: float(user_input.get(CONF_GUST_THRESHOLD, DEFAULT_GUST_THRESHOLD)),
                CONF_OWN_TEMPERATURE: str(user_input.get(CONF_OWN_TEMPERATURE) or ""),
                CONF_STATION: "" if station_abbr == NO_STATION else station_abbr,
                CONF_STATION_NAME: station_name,
                CONF_PRECIP_STATION: "" if precip_abbr == NO_STATION else precip_abbr,
                CONF_PRECIP_STATION_NAME: precip_name,
                CONF_POLLEN_STATION: "" if pollen_abbr == NO_STATION else pollen_abbr,
                CONF_POLLEN_STATION_NAME: pollen_name,
            }
            before = entry.options.get(CONF_STATION, entry.data.get(CONF_STATION, ""))
            if options[CONF_STATION] and options[CONF_STATION] != before:
                self._options = options
                return await self.async_step_history()
            return self.async_create_entry(title="", data=options)

        current_station = entry.options.get(CONF_STATION, entry.data.get(CONF_STATION, "")) or NO_STATION
        current_pollen = entry.options.get(CONF_POLLEN_STATION, entry.data.get(CONF_POLLEN_STATION, "")) or NO_STATION
        current_precip = entry.options.get(CONF_PRECIP_STATION, entry.data.get(CONF_PRECIP_STATION, "")) or NO_STATION
        precip_options = [selector.SelectOptionDict(value=NO_STATION, label="–")]
        station_options = [selector.SelectOptionDict(value=NO_STATION, label="–")]
        pollen_options = [selector.SelectOptionDict(value=NO_STATION, label="–")]
        lat = float(entry.data.get(CONF_POINT_LAT, self.hass.config.latitude))
        lon = float(entry.data.get(CONF_POINT_LON, self.hass.config.longitude))
        try:
            session = async_get_clientsession(self.hass)
            stations = await async_fetch_stations(session)
            station_options = [
                selector.SelectOptionDict(value=s.abbr, label=_station_label(d, s)) for d, s in nearest(stations, lat, lon, 8)
            ] + station_options
            precip_stations = await async_fetch_precip_stations(session)
            precip_options = [
                selector.SelectOptionDict(value=s.abbr, label=_station_label(d, s)) for d, s in nearest(precip_stations, lat, lon, 8)
            ] + precip_options
            pollen_stations = await async_fetch_pollen_stations(session)
            pollen_options = [
                selector.SelectOptionDict(value=p.abbr, label=_pollen_label(d, p)) for d, p in nearest(pollen_stations, lat, lon, len(pollen_stations))
            ] + pollen_options
        except OgdError:
            errors["base"] = "cannot_connect"
        if current_station != NO_STATION and all(o["value"] != current_station for o in station_options):
            station_options.insert(0, selector.SelectOptionDict(value=current_station, label=current_station))
        if current_precip != NO_STATION and all(o["value"] != current_precip for o in precip_options):
            precip_options.insert(0, selector.SelectOptionDict(value=current_precip, label=current_precip))
        if current_pollen != NO_STATION and all(o["value"] != current_pollen for o in pollen_options):
            pollen_options.insert(0, selector.SelectOptionDict(value=current_pollen, label=current_pollen))
        schema = vol.Schema(
            {
                vol.Required(CONF_HOURLY, default=entry.options.get(CONF_HOURLY, entry.data.get(CONF_HOURLY, True))): selector.BooleanSelector(),
                vol.Required(CONF_EXTENDED, default=entry.options.get(CONF_EXTENDED, entry.data.get(CONF_EXTENDED, False))): selector.BooleanSelector(),
                vol.Required(CONF_WARNINGS, default=entry.options.get(CONF_WARNINGS, entry.data.get(CONF_WARNINGS, True))): selector.BooleanSelector(),
                vol.Required(CONF_RADAR, default=entry.options.get(CONF_RADAR, entry.data.get(CONF_RADAR, True))): selector.BooleanSelector(),
                vol.Required(CONF_RADAR_WEB, default=entry.options.get(CONF_RADAR_WEB, entry.data.get(CONF_RADAR_WEB, False))): selector.BooleanSelector(),
                vol.Required(CONF_GUST_THRESHOLD, default=float(entry.options.get(CONF_GUST_THRESHOLD, entry.data.get(CONF_GUST_THRESHOLD, DEFAULT_GUST_THRESHOLD)))): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=30, max=150, step=5, unit_of_measurement="km/h", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Required(CONF_STATION, default=current_station): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=station_options, mode=selector.SelectSelectorMode.DROPDOWN)
                ),
                vol.Required(CONF_PRECIP_STATION, default=current_precip): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=precip_options, mode=selector.SelectSelectorMode.DROPDOWN)
                ),
                vol.Required(CONF_POLLEN_STATION, default=current_pollen): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=pollen_options, mode=selector.SelectSelectorMode.DROPDOWN)
                ),
                vol.Required(CONF_OPEN_METEO, default=entry.options.get(CONF_OPEN_METEO, entry.data.get(CONF_OPEN_METEO, False))): selector.BooleanSelector(),
                # optional and without a default: emptying the field switches the local forecast off
                vol.Optional(CONF_OWN_TEMPERATURE, description={"suggested_value": entry.options.get(CONF_OWN_TEMPERATURE) or None}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
