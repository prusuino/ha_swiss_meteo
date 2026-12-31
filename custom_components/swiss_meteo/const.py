"""Constants for the Swiss Meteo integration."""
from __future__ import annotations
import json
from pathlib import Path

DOMAIN = "swiss_meteo"

ATTRIBUTION = "Source: MeteoSwiss (Open Data, CC BY 4.0)"
ATTRIBUTION_WARNINGS = "Source: MeteoSwiss via MeteoAlarm (EUMETNET), CC BY 4.0"
# The optional Open-Meteo values are modelled, not measured, and not from MeteoSwiss.
ATTRIBUTION_OPEN_METEO = "Source: Open-Meteo.com (CAMS model data, CC BY 4.0), not official MeteoSwiss data"

# The integration's own version, shown on the service card. Read from the
# manifest so that a release never needs to touch two places.
VERSION: str = json.loads((Path(__file__).parent / "manifest.json").read_text(encoding="utf-8"))["version"]

# Sent with every request. MeteoSwiss serves the files from the federal
# geodata platform; identifying the client helps them attribute traffic.
USER_AGENT = f"SwissMeteo/{VERSION} (Home Assistant integration; +https://github.com/prusuino/ha_swiss_meteo)"

# --- Open data endpoints -----------------------------------------------------
DATA_BASE = "https://data.geo.admin.ch"
STAC_BASE = f"{DATA_BASE}/api/stac/v1/collections"
COLLECTION_FORECAST = "ch.meteoschweiz.ogd-local-forecasting"
COLLECTION_STATIONS = "ch.meteoschweiz.ogd-smn"
COLLECTION_PRECIP = "ch.meteoschweiz.ogd-smn-precip"  # the automatic precipitation network
COLLECTION_POLLEN = "ch.meteoschweiz.ogd-pollen"

FORECAST_META_POINTS_URL = f"{DATA_BASE}/{COLLECTION_FORECAST}/ogd-local-forecasting_meta_point.csv"
STATIONS_META_URL = f"{DATA_BASE}/{COLLECTION_STATIONS}/ogd-smn_meta_stations.csv"
STATIONS_NOW_URL = f"{DATA_BASE}/ch.meteoschweiz.messwerte-aktuell/VQHA80.csv"  # the newest 10 minutes of every station
PRECIP_STATIONS_META_URL = f"{DATA_BASE}/{COLLECTION_PRECIP}/ogd-smn-precip_meta_stations.csv"

# --- Config entry keys -------------------------------------------------------
CONF_POINT_TYPE = "point_type"  # 1 station, 2 postal code centre, 3 mountain point
CONF_POINT_ID = "point_id"
CONF_POINT_NAME = "point_name"
CONF_POINT_LAT = "point_lat"
CONF_POINT_LON = "point_lon"
CONF_POINT_HEIGHT = "point_height"
CONF_STATION = "station"  # SwissMetNet abbreviation, "" for none
CONF_STATION_NAME = "station_name"
CONF_PRECIP_STATION = "precip_station"  # precipitation-only station, "" for none
CONF_PRECIP_STATION_NAME = "precip_station_name"
CONF_POLLEN_STATION = "pollen_station"  # pollen station abbreviation, "" for none
CONF_POLLEN_STATION_NAME = "pollen_station_name"
CONF_HOURLY = "hourly"  # hourly forecast on/off (the expensive part)
CONF_EXTENDED = "extended"  # uncertainty quantiles, cloud layers, zero-degree level
CONF_WARNINGS = "warnings"  # official warnings (MeteoAlarm) on/off
# A further place the warnings are told for: a subentry of the entry, holding
# its name and coordinates (CONF_POINT_NAME, CONF_POINT_LAT, CONF_POINT_LON).
SUBENTRY_PLACE = "place"
MAX_PLACES = 10
# A room whose air is compared with the air outside: a subentry holding its
# name and the two sensors of the user that measure it.
SUBENTRY_ROOM = "room"
MAX_ROOMS = 10
CONF_ROOM_NAME = "name"
CONF_ROOM_TEMPERATURE = "temperature"
CONF_ROOM_HUMIDITY = "humidity"
# A person (or a device tracker) the rain and the warnings are told for where
# they are: a subentry holding the entity whose position is followed.
SUBENTRY_PERSON = "person"
MAX_PERSONS = 5
CONF_PERSON = "entity"
CONF_RADAR_WEB = "radar_web"  # radar forecast of the MeteoSwiss website (not open data), off by default
CONF_RADAR = "radar"  # radar nowcast (PRECIP composite every 5 min) on/off
CONF_OPEN_METEO = "open_meteo"  # air quality, UV index, pollen forecast from Open-Meteo (opt-in)
CONF_GUST_THRESHOLD = "gust_threshold"  # km/h for "strong wind expected"
CONF_OWN_TEMPERATURE = "own_temperature"  # the user's outdoor temperature sensor, "" for none
DEFAULT_GUST_THRESHOLD = 60.0
# Asked when another weather station is chosen: what becomes of the long-term
# statistics the sensors have from the station before. Not stored in the entry;
# a "rewrite" is noted in hass.data and done once by the setup that follows.
CONF_HISTORY = "history"
CONF_HISTORY_YEARS = "history_years"
HISTORY_KEEP = "keep"
HISTORY_REWRITE = "rewrite"
DEFAULT_HISTORY_YEARS = 3
DATA_PENDING_REWRITE = f"{DOMAIN}_pending_rewrite"

POINT_TYPE_STATION = 1
POINT_TYPE_POSTAL = 2
POINT_TYPE_MOUNTAIN = 3

# --- Update cadence ----------------------------------------------------------
# A new forecast run appears every hour, a few minutes past the hour; the
# station files are rewritten every ten minutes.
FORECAST_INTERVAL_MINUTES = 60
STATION_INTERVAL_MINUTES = 10
# The 10-minute precipitation: the one column a precipitation station has,
# and the column of a weather station it stands in for.
PRECIP_COLUMN = "rre150z0"

# --- Forecast parameters -----------------------------------------------------
# Daily values of the local forecast (one row per day, nine days). The
# "p" variants count the day in local time; the "d" variants (0-24 UTC)
# exist for weather stations only and are not used.
DAILY_PARAMS = (
    "jp2000d0",  # pictogram number, daytime
    "tre200px",  # max temperature, local day
    "tre200pn",  # min temperature, local day
    "rka150p0",  # precipitation, local day
    "rreq10p0",  # precipitation 10 % quantile
    "rreq90p0",  # precipitation 90 % quantile
)

# Hourly values, the standard set.
HOURLY_PARAMS = (
    "tre200h0",  # air temperature, hourly mean
    "jww003i0",  # icon, weather type of the preceding 3 hours
    "rre150h0",  # precipitation, hourly total
    "rp0003i0",  # probability of precipitation, 3 hours
    "fu3010h0",  # wind speed, hourly mean
    "fu3010h1",  # gust peak, hourly maximum
    "dkl010h0",  # wind direction, hourly mean
    "gre000h0",  # global radiation, hourly mean
    "sre000h0",  # sunshine duration, hourly total
)

# What the daily forecast takes from hourly values: the day's highest rain
# probability, wind and gust, and its sunshine. With the hourly forecast
# switched off, just these four are read, and only as often as the daily
# values, so that a day still says more than temperature and rain amount.
DAILY_COMPANION_PARAMS = (
    "rp0003i0",  # probability of precipitation, 3 hours
    "fu3010h0",  # wind speed, hourly mean
    "fu3010h1",  # gust peak, hourly maximum
    "sre000h0",  # sunshine duration, hourly total
)

# Hourly values added by the "extended" option.
EXTENDED_PARAMS = (
    "treq10h0",  # temperature 10 % quantile
    "treq90h0",  # temperature 90 % quantile
    "rreq10h0",  # precipitation 10 % quantile
    "rreq90h0",  # precipitation 90 % quantile
    "nprolohs",  # low cloud cover
    "npromths",  # medium cloud cover
    "nprohihs",  # high cloud cover
    "zprfr0hs",  # zero-degree level
    "ods000h0",  # diffuse radiation
)

# Hourly values that are those of the moment they are stamped with; every
# other one is a mean, a sum or a maximum over the time before its stamp.
INSTANT_PARAMS = frozenset({"nprolohs", "npromths", "nprohihs", "zprfr0hs"})
# How far the rows of an hourly file are moved when it is not the usual hour:
# values over three hours are put on the middle one of the three.
HOURS_BEFORE_STAMP = {"jww003i0": 2, "rp0003i0": 2}

# Files whose rows are grouped by timestamp rather than by point (stable per
# parameter, measured on the published files). Every other file is grouped
# by point, where one block holds all rows of a point.
DATE_MAJOR_PARAMS = frozenset(
    {"tre200h0", "treq10h0", "treq90h0", "zprfr0hs", "tre200dn", "tre200dx", "tre200pn", "tre200px"}
)

# --- Station measurements (10-minute file) -----------------------------------
# column -> (key, unit) of the values exposed as sensors
STATION_PARAMS: dict[str, tuple[str, str]] = {
    "tre200s0": ("temperature", "°C"),
    "tre005s0": ("temperature_5cm", "°C"),
    "tde200s0": ("dew_point", "°C"),
    "ure200s0": ("humidity", "%"),
    "pp0qnhs0": ("pressure_qnh", "hPa"),
    "pp0qffs0": ("pressure_qff", "hPa"),
    "prestas0": ("pressure_station", "hPa"),
    "fu3010z0": ("wind_speed", "km/h"),
    "fu3010z1": ("wind_gust", "km/h"),
    "dkl010z0": ("wind_direction", "°"),
    "rre150z0": ("precipitation", "mm"),
    "sre000z0": ("sunshine", "min"),
    "gre000z0": ("global_radiation", "W/m²"),
    "ods000z0": ("diffuse_radiation", "W/m²"),
    "htoauts0": ("snow_depth", "cm"),
    "xchills0": ("wind_chill", "°C"),
    "tso005s0": ("soil_temperature_5cm", "°C"),
    "tso010s0": ("soil_temperature_10cm", "°C"),
    "tso020s0": ("soil_temperature_20cm", "°C"),
    # the rest of the file's columns, created disabled
    "tresurs0": ("surface_temperature", "°C"),
    "pva200s0": ("vapour_pressure", "hPa"),
    "fu3010z3": ("wind_gust_3s", "km/h"),
    "ppz850s0": ("geopotential_850", "gpm"),
    "ppz700s0": ("geopotential_700", "gpm"),
    "oli000z0": ("longwave_incoming", "W/m²"),
    "olo000z0": ("longwave_outgoing", "W/m²"),
    "osr000z0": ("reflected_radiation", "W/m²"),
    "wcc006s0": ("foehn_index", ""),
}
