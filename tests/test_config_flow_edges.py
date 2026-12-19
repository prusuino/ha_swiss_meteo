"""The corners of the config flow and the options flow: the place search,
lists that cannot be read, and choices that are no longer on offer."""
from __future__ import annotations

from unittest.mock import patch

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.swiss_meteo.config_flow import SwissMeteoConfigFlow, search_points
from custom_components.swiss_meteo.const import DATA_PENDING_REWRITE, DOMAIN
from custom_components.swiss_meteo.ogd import OgdError, Point

from .test_config_flow import BERN, POINTS, SAENTIS, ZURICH, fake_lists  # noqa: F401  (fixture)

FLOW = "custom_components.swiss_meteo.config_flow."
BERN_LAENGGASSE = Point(point_type=2, point_id=301200, name="Bern", postal_code="3012", station_abbr="BER", height=560.0, lat=46.9550, lon=7.4330)
SWITCHES = {"hourly": True, "extended": False, "warnings": True, "radar": True, "radar_web": False}
OPTIONS = {**SWITCHES, "gust_threshold": 70, "open_meteo": False}


def entry_at_zurich(hass: HomeAssistant, **data) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="2-800100",
        title="8001 Zürich",
        data={"point_type": 2, "point_id": 800100, "point_name": "Zürich", "point_lat": 47.3769, "point_lon": 8.5417,
              "point_height": 408.0, "station": "SMA", "station_name": "Zürich / Fluntern", "pollen_station": "PZH",
              "pollen_station_name": "Zürich", **SWITCHES, **data},
    )
    entry.add_to_hass(hass)
    return entry


def defaults(result) -> dict:
    """What a form has pre-selected (a field without a default is left out)."""
    return {str(key): key.default() for key in result["data_schema"].schema if key.default is not vol.UNDEFINED}


def offered(result, field: str) -> list[str]:
    """The values a select field of a form offers, in their order."""
    selector = next(value for key, value in result["data_schema"].schema.items() if str(key) == field)
    return [option["value"] for option in selector.config["options"]]


# --- the place search --------------------------------------------------------


def test_search_by_name() -> None:
    assert search_points(POINTS, "   ") == []
    assert search_points(POINTS, "zür") == [ZURICH]
    assert search_points(POINTS, "ÄNTIS") == [SAENTIS]  # inside the name
    assert search_points(POINTS, "Atlantis") == []
    # names starting with the text come before names containing it
    places = [Point(2, 1, "Oberbern", "3099", "BER", 500.0, 46.9, 7.4), BERN]
    assert search_points(places, "bern") == [BERN, places[0]]


def test_search_without_accents_and_under_other_names() -> None:
    geneva = Point(2, 120100, "Genève", "1201", "GVE", 375.0, 46.2, 6.14)
    cointrin = Point(1, 7, "Genève / Cointrin", "", "GVE", 411.0, 46.25, 6.13)
    genolier = Point(2, 127200, "Genolier", "1272", "CGI", 560.0, 46.43, 6.22)
    st_gallen = Point(2, 900000, "St. Gallen", "9000", "STG", 670.0, 47.42, 9.37)
    kappel = Point(2, 873500, "St. Gallenkappel", "8735", "STG", 520.0, 47.24, 8.96)
    st_imier = Point(2, 261000, "St-Imier", "2610", "CHA", 790.0, 47.15, 7.0)
    sta_maria = Point(2, 753600, "Sta. Maria Val Müstair", "7536", "SMM", 1380.0, 46.6, 10.42)
    murten = Point(2, 328000, "Murten", "3280", "PAY", 450.0, 46.93, 7.12)
    points = [*POINTS, geneva, cointrin, genolier, st_gallen, kappel, st_imier, sta_maria, murten]
    # without the accent, and with ue for the umlaut
    assert search_points(points, "geneve") == [geneva, cointrin]
    assert search_points(points, "Zuerich") == [ZURICH]
    assert search_points(points, "zurich") == [ZURICH]
    assert search_points(points, "santis") == [SAENTIS]
    # the name in another national language or in English
    for name in ("Genf", "Ginevra", "Geneva", "GENF"):
        assert search_points(points, name) == [geneva, cointrin]
    assert search_points(points, "Zurigo") == [ZURICH]
    assert search_points(points, "Berne") == [BERN]
    assert search_points(points, "Morat") == [murten]
    assert search_points(points, "1201 Genf") == [geneva]
    assert search_points(points, "3280 Zurigo") == []
    # the place of that name comes before the names that only start like it
    assert search_points(points, "gen") == [geneva, cointrin, genolier]
    assert search_points(points, "St. Gallen") == [st_gallen, kappel]
    # saints as they are written out
    for text in ("Sankt Gallen", "Saint-Gall", "San Gallo", "st gallen"):
        assert search_points(points, text)[0] == st_gallen
    assert search_points(points, "Saint-Imier") == [st_imier]
    assert search_points(points, "Santa Maria") == [sta_maria]
    # two letters of another name are not enough, and signs alone find nothing
    assert geneva not in search_points(points, "gi")
    assert search_points(points, "-") == []


def test_search_by_postal_code() -> None:
    points = [*POINTS, BERN_LAENGGASSE]
    assert search_points(points, "30") == [BERN, BERN_LAENGGASSE]
    assert search_points(points, "3012 bern") == [BERN_LAENGGASSE]
    assert search_points(points, "3012 Zürich") == []
    # a postal code that has no forecast point of its own: the nearest of the area
    assert search_points(points, "3000") == [BERN, BERN_LAENGGASSE]
    assert search_points(points, "3020 Bern") == [BERN_LAENGGASSE, BERN]
    assert search_points(points, "3000 Zürich") == []
    assert search_points(points, "99") == []
    assert search_points(points, "9999") == []


# --- lists that cannot be read -----------------------------------------------


async def test_setup_without_the_lists(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    submitted = {"location": {"latitude": 47.37, "longitude": 8.54}, "search": "", **SWITCHES}
    with patch(FLOW + "async_fetch_points", side_effect=OgdError("HTTP 503")):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], submitted)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "cannot_connect"}

    # the same form again once the lists are back
    result = await hass.config_entries.flow.async_configure(result["flow_id"], submitted)
    assert result["step_id"] == "place"
    assert result["errors"] is None


async def test_reconfigure_without_the_lists(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    entry = entry_at_zurich(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    with patch(FLOW + "async_fetch_stations", side_effect=OgdError("HTTP 503")):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"location": {"latitude": 46.948, "longitude": 7.447}, "search": ""}
        )
    assert result["step_id"] == "reconfigure"
    assert result["errors"] == {"base": "cannot_connect"}
    assert entry.data["point_id"] == 800100


# --- reconfigure -------------------------------------------------------------


async def test_reconfigure_starts_from_the_current_choices(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    entry = entry_at_zurich(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    # looked at from Bern, the nearest would be Bern's point and stations
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": {"latitude": 46.948, "longitude": 7.447}, "search": ""}
    )
    assert offered(result, "point")[0] == "2:301100"
    assert defaults(result) == {"point": "2:800100", "station": "SMA", "precip_station": "none", "pollen_station": "PZH"}

    # same point, another station: nothing to compare with other entries
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"point": "2:800100", "station": "BER", "pollen_station": "none"}
    )
    assert result["step_id"] == "reconfigure_history"
    assert defaults(result) == {"history": "keep", "history_years": 3}
    hass.data[DATA_PENDING_REWRITE] = {entry.entry_id: 9}  # left over from a dialog before
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"history": "keep", "history_years": 3})
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "reconfigure_successful")
    assert hass.data[DATA_PENDING_REWRITE] == {}
    assert (entry.unique_id, entry.title) == ("2-800100", "8001 Zürich")
    assert (entry.data["station"], entry.data["station_name"]) == ("BER", "Bern / Zollikofen")
    assert (entry.data["pollen_station"], entry.data["pollen_station_name"]) == ("", "")


async def test_reconfigure_with_choices_no_longer_on_offer(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    entry = entry_at_zurich(hass, point_id=800900, station="OLD", pollen_station="POL")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": {"latitude": 47.3769, "longitude": 8.5417}, "search": ""}
    )
    assert result["step_id"] == "reconfigure_place"
    assert defaults(result) == {"point": "2:800100", "station": "SMA", "precip_station": "none", "pollen_station": "PZH"}


async def test_reconfigure_without_stations_starts_from_none(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    entry = entry_at_zurich(hass, station="", pollen_station="")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": {"latitude": 47.3769, "longitude": 8.5417}, "search": ""}
    )
    assert defaults(result) == {"point": "2:800100", "station": "none", "precip_station": "none", "pollen_station": "none"}
    # a new entry has no choice yet
    assert SwissMeteoConfigFlow()._current("station") == "none"


# --- options -----------------------------------------------------------------


async def test_options_form(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    entry = entry_at_zurich(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}
    assert offered(result, "station") == ["SMA", "BER", "none"]
    assert offered(result, "precip_station") == ["WAG", "BEP", "none"]
    assert offered(result, "pollen_station") == ["PZH", "PBE", "none"]
    assert defaults(result) == {**SWITCHES, "gust_threshold": 60.0, "station": "SMA", "precip_station": "none", "pollen_station": "PZH", "open_meteo": False}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**OPTIONS, "hourly": False, "gust_threshold": 55, "station": "BER", "pollen_station": "PBE", "open_meteo": True}
    )
    # another weather station: what about the statistics of the one before?
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "history")
    assert result["description_placeholders"] == {"station": "Bern / Zollikofen"}
    assert defaults(result) == {"history": "keep", "history_years": 3}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"history": "rewrite", "history_years": 10})
    assert hass.data[DATA_PENDING_REWRITE] == {entry.entry_id: 10}
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        "hourly": False, "extended": False, "warnings": True, "radar": True, "radar_web": False, "open_meteo": True, "gust_threshold": 55.0, "own_temperature": "",
        "station": "BER", "station_name": "Bern / Zollikofen", "precip_station": "", "precip_station_name": "",
        "pollen_station": "PBE", "pollen_station_name": "Bern",
    }


async def test_options_without_stations(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    entry = entry_at_zurich(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**OPTIONS, "station": "none", "pollen_station": "none"}
    )
    chosen = result["data"]
    assert (chosen["station"], chosen["station_name"], chosen["pollen_station"], chosen["pollen_station_name"]) == ("", "", "", "")


async def test_options_keep_a_station_that_left_the_lists(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    entry = entry_at_zurich(hass, station="OLD", pollen_station="POL")
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert offered(result, "station") == ["OLD", "SMA", "BER", "none"]
    assert offered(result, "pollen_station") == ["POL", "PZH", "PBE", "none"]

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**OPTIONS, "station": "OLD", "pollen_station": "POL"}
    )
    # no name to be found: the abbreviation stands in
    assert (result["data"]["station_name"], result["data"]["pollen_station_name"]) == ("OLD", "POL")


async def test_options_without_the_lists(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    entry = entry_at_zurich(hass)
    down = OgdError("HTTP 503")
    with patch(FLOW + "async_fetch_stations", side_effect=down), patch(FLOW + "async_fetch_pollen_stations", side_effect=down):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        assert result["errors"] == {"base": "cannot_connect"}
        # the current choices can be kept, nothing else is known
        assert offered(result, "station") == ["SMA", "none"]
        assert offered(result, "pollen_station") == ["PZH", "none"]

        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {**OPTIONS, "station": "SMA", "pollen_station": "PZH"}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert (result["data"]["station_name"], result["data"]["pollen_station_name"]) == ("SMA", "PZH")


# --- the precipitation station -----------------------------------------------


async def place_form(hass: HomeAssistant, latitude: float, longitude: float):
    """The second step of a new setup at a location."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": {"latitude": latitude, "longitude": longitude}, "search": "", **SWITCHES}
    )


async def test_precipitation_station_is_suggested_only_when_nearer(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    # in the city the weather station is two kilometres away, the gauge six
    result = await place_form(hass, 47.37, 8.54)
    assert offered(result, "precip_station") == ["WAG", "BEP", "none"]
    assert defaults(result)["precip_station"] == "none"

    # next to the gauge it is the nearer of the two
    result = await place_form(hass, 47.362, 8.455)
    assert defaults(result) == {"point": "2:800100", "station": "SMA", "precip_station": "WAG", "pollen_station": "PZH"}

    # ... and without a weather station on offer it is suggested as well
    with patch(FLOW + "async_fetch_stations", return_value=[]):
        result = await place_form(hass, 47.37, 8.54)
    assert defaults(result)["station"] == "none"
    assert defaults(result)["precip_station"] == "WAG"


async def test_setup_without_the_precipitation_list(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    with patch(FLOW + "async_fetch_precip_stations", side_effect=OgdError("HTTP 503")):
        result = await place_form(hass, 47.37, 8.54)
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_reconfigure_keeps_the_precipitation_station(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    entry = entry_at_zurich(hass, precip_station="WAG", precip_station_name="Waldegg")
    # the Configure dialog has chosen another gauge since
    hass.config_entries.async_update_entry(entry, options={"precip_station": "BEP", "precip_station_name": "Belp", "gust_threshold": 70.0})
    here = {"location": {"latitude": 47.3769, "longitude": 8.5417}, "search": ""}
    context = {"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}

    result = await hass.config_entries.flow.async_init(DOMAIN, context=context)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], here)
    assert result["step_id"] == "reconfigure_place"
    assert defaults(result)["precip_station"] == "BEP"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"point": "2:800100", "station": "SMA", "precip_station": "WAG", "pollen_station": "PZH"}
    )
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "reconfigure_successful")
    assert (entry.data["precip_station"], entry.data["precip_station_name"]) == ("WAG", "Waldegg")
    # the stations now live in the entry data alone, the other options stay
    assert entry.options == {"gust_threshold": 70.0}

    # ... and "–" switches the gauge off again
    result = await hass.config_entries.flow.async_init(DOMAIN, context=context)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], here)
    assert defaults(result)["precip_station"] == "WAG"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"point": "2:800100", "station": "SMA", "precip_station": "none", "pollen_station": "PZH"}
    )
    assert result["reason"] == "reconfigure_successful"
    assert (entry.data["precip_station"], entry.data["precip_station_name"]) == ("", "")


async def test_reconfigure_with_a_precipitation_station_no_longer_on_offer(
    hass: HomeAssistant, enable_custom_integrations, fake_lists
) -> None:
    entry = entry_at_zurich(hass, precip_station="OLD")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": {"latitude": 47.3769, "longitude": 8.5417}, "search": ""}
    )
    # the usual rule decides: the weather station is nearer than any gauge
    assert offered(result, "precip_station") == ["WAG", "BEP", "none"]
    assert defaults(result)["precip_station"] == "none"


async def test_options_with_a_precipitation_station(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    entry = entry_at_zurich(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**OPTIONS, "station": "SMA", "precip_station": "WAG", "pollen_station": "PZH"}
    )
    chosen = result["data"]
    assert (chosen["precip_station"], chosen["precip_station_name"]) == ("WAG", "Waldegg")
    assert (chosen["station"], chosen["pollen_station"]) == ("SMA", "PZH")
    assert entry.options["precip_station"] == "WAG"

    # the dialog opens with the gauge, and "–" switches it off again
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert defaults(result)["precip_station"] == "WAG"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**OPTIONS, "station": "SMA", "precip_station": "none", "pollen_station": "PZH"}
    )
    assert (result["data"]["precip_station"], result["data"]["precip_station_name"]) == ("", "")


async def test_options_keep_a_precipitation_station_that_left_the_lists(
    hass: HomeAssistant, enable_custom_integrations, fake_lists
) -> None:
    entry = entry_at_zurich(hass, precip_station="OLD")
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert offered(result, "precip_station") == ["OLD", "WAG", "BEP", "none"]
    assert defaults(result)["precip_station"] == "OLD"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**OPTIONS, "station": "SMA", "precip_station": "OLD", "pollen_station": "PZH"}
    )
    # not in the list any more: the abbreviation stands in for the name
    assert (result["data"]["precip_station"], result["data"]["precip_station_name"]) == ("OLD", "OLD")


async def test_options_without_the_precipitation_list(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    entry = entry_at_zurich(hass, precip_station="WAG", precip_station_name="Waldegg")
    with patch(FLOW + "async_fetch_precip_stations", side_effect=OgdError("HTTP 503")):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        assert result["errors"] == {"base": "cannot_connect"}
        # what was read before the failure is offered, the current choices stay selectable
        assert offered(result, "station") == ["SMA", "BER", "none"]
        assert offered(result, "precip_station") == ["WAG", "none"]
        assert offered(result, "pollen_station") == ["PZH", "none"]

        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {**OPTIONS, "station": "SMA", "precip_station": "WAG", "pollen_station": "PZH"}
        )
    chosen = result["data"]
    assert (chosen["station_name"], chosen["pollen_station_name"]) == ("Zürich / Fluntern", "Zürich")
    assert (chosen["precip_station"], chosen["precip_station_name"]) == ("WAG", "WAG")


# --- own outdoor sensor (local forecast) ---------------------------------------


def suggested(result, field: str):
    key = next(key for key in result["data_schema"].schema if str(key) == field)
    return (key.description or {}).get("suggested_value")


async def test_options_take_and_drop_the_own_sensor(hass: HomeAssistant, enable_custom_integrations, fake_lists) -> None:
    entry = entry_at_zurich(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    # optional, empty at first, and it offers temperature sensors only
    key = next(key for key in result["data_schema"].schema if str(key) == "own_temperature")
    assert isinstance(key, vol.Optional) and suggested(result, "own_temperature") is None
    assert result["data_schema"].schema[key].config["domain"] == ["sensor"]
    assert result["data_schema"].schema[key].config["device_class"] == ["temperature"]

    chosen = {**OPTIONS, "station": "SMA", "precip_station": "none", "pollen_station": "PZH"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {**chosen, "own_temperature": "sensor.outside"})
    assert result["type"] is FlowResultType.CREATE_ENTRY and result["data"]["own_temperature"] == "sensor.outside"

    # the sensor is suggested again; leaving the field empty switches the local forecast off
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert suggested(result, "own_temperature") == "sensor.outside"
    result = await hass.config_entries.options.async_configure(result["flow_id"], chosen)
    assert result["type"] is FlowResultType.CREATE_ENTRY and result["data"]["own_temperature"] == ""
