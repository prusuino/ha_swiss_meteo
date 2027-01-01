# Swiss Meteo for Home Assistant

[![marketplace_badge](https://img.shields.io/badge/Marketplace-Default-41BDF5.svg)](https://hacs.xyz/docs/marketplace/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/prusuino/ha_swiss_meteo/blob/main/LICENSE)
[![Release](https://img.shields.io/github/v/release/prusuino/ha_swiss_meteo)](https://github.com/prusuino/ha_swiss_meteo/releases)
[![Validate](https://github.com/prusuino/ha_swiss_meteo/actions/workflows/validate.yml/badge.svg)](https://github.com/prusuino/ha_swiss_meteo/actions/workflows/validate.yml)
[![Tests](https://github.com/prusuino/ha_swiss_meteo/actions/workflows/tests.yml/badge.svg)](https://github.com/prusuino/ha_swiss_meteo/actions/workflows/tests.yml)
[![Home Assistant](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fprusuino%2Fha_swiss_meteo%2Fmain%2Fhacs.json&query=%24.homeassistant&label=Home%20Assistant&suffix=%2B&color=41BDF5)](https://www.home-assistant.io/)
[![Quality scale](https://img.shields.io/badge/Quality%20Scale-Platinum-e5e4e2.svg)](https://developers.home-assistant.io/docs/core/integration-quality-scale/)
[![Downloads](https://img.shields.io/github/downloads/prusuino/ha_swiss_meteo/total?label=Downloads&color=brightgreen)](https://github.com/prusuino/ha_swiss_meteo/releases)
<a href="https://www.buymeacoffee.com/prusuino"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="20"></a>

![Swiss Meteo](readme_header.png)

**The most extensive MeteoSwiss integration for Home Assistant.** The official weather for your place: forecast, measurements, warnings, radar and pollen from open data, with a finished weather page, ten cards and the automation building blocks to use them.

| | What you get |
|---|---|
| **Forecast** | nine days with the official MeteoSwiss symbols, highs and lows, rain, chance of rain, wind and gusts — for a postal code, a summit, a pass or a resort |
| **Hour by hour** *(option)* | temperature, rain, chance of rain, wind, gusts, radiation and sunshine; with the extended values the 10–90 % uncertainty range, the low, medium and high cloud layers, the diffuse part of the radiation and the zero-degree level |
| **Right now** | the nearest SwissMetNet station every ten minutes, and the rain of a closer gauge of the precipitation network where there is one |
| **Official warnings** | the MeteoSwiss warnings tested against your place, and for further places you care about |
| **Where you are** | the minutes until rain and the official warnings for where a person is, moving with them |
| **Rain radar** | raining now, the minutes until rain arrives, and the loop on a card — from the open radar composite |
| **Pollen** | seven species from the nearest of the 15 MeteoSwiss pollen stations |
| **Fog and low stratus** | whether your station sits in the fog or under the grey, and where it ends |
| **Climate** | the normal of the day, the records back to the station's first year, and the archive since 1980 in your statistics |
| **Everyday answers** | rain expected, frost tonight, snow expected, slippery ground, laundry weather, frozen windscreen, watering, heating degree days, solar radiation today and tomorrow |
| **Airing** | whether the air outside is drier or cooler than the air of your rooms, in grams of water per cubic metre |
| **Your own place** | name an outdoor sensor, and the forecast is corrected for your garden |
| **Dashboard** | a finished weather page, and ten cards with animated icons and a visual editor, among them all of Switzerland on one card |
| **Automations** | 15 triggers, 10 conditions and 8 blueprints, no templates needed |
| **Nothing hidden** | open data only, no API key; about 10 MB a day for the hourly forecast, shown by a traffic sensor |
| **Set up in a minute** | from your Home Assistant location; English, German, French and Italian |

**One of a family, each part on its own.** Swiss Meteo covers the weather. What lies next to it comes as an integration of its own, to add only if you need it: the SLF avalanche bulletin and snow stations ([Swiss Avalanche Bulletin](https://github.com/prusuino/ha_swiss_avalanche_bulletin)), hail warnings that raise your blinds ([Swiss Hail Protection](https://github.com/prusuino/ha_swiss_hail_protection)), rivers, lakes and flood levels ([Swiss Waters](https://github.com/prusuino/ha_swiss_waters)), Alertswiss ([Swiss Public Alerts](https://github.com/prusuino/ha_swiss_public_alerts)), earthquakes ([Swiss Earthquakes](https://github.com/prusuino/ha_swiss_earthquakes)) and the PV forecast from the same MeteoSwiss data ([Swiss Solar Forecast](https://github.com/prusuino/ha_swiss_solar_forecast)). [All of them](#related-integrations) are listed below.

![Main card](docs/card-main.png)

[![Open in Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=prusuino&repository=ha_swiss_meteo&category=integration)

[Highlights](#highlights) · [Screenshots](#screenshots) · [Installation](#installation) · [Setup](#setup) · [Entities](#what-it-provides) · [Automations](#automations) · [Dashboard cards](#dashboard-cards) · [Troubleshooting](#troubleshooting) · [Changelog](CHANGELOG.md)

> **Open data by default, on purpose.** Everything comes from the files MeteoSwiss publishes under CC BY 4.0 on the federal geodata platform, plus the official warnings from MeteoAlarm (EUMETNET, CC BY 4.0), where MeteoSwiss publishes them. No app backend, no scraping, no API key, no Python dependencies. The one source besides the federal platform that is on by default is the MeteoAlarm feed for the warnings; Open-Meteo (air quality, UV index, pollen forecast) is off until you switch it on. That is a decision, not a gap: out of the box nothing but licensed, documented data is read.
>
> A second exception, also opt-in and **off by default**: the radar card can show the precipitation forecast of the MeteoSwiss website (up to 24 hours, with snow, sleet, freezing rain and lightning). Those files are not open data — undocumented, without a licence, and they can change with any release of the website. You choose it at setup; without it the card keeps to the integration's own estimate from the open radar frames. See [the radar card](#swiss-meteo--radar).
>
> One exception, opt-in and **off by default**: a switch adds air quality, UV index and a pollen forecast from [Open-Meteo](https://open-meteo.com) — modelled values on a device of their own, labelled as not official MeteoSwiss data. See [Optional: air quality, UV index and pollen forecast](https://github.com/prusuino/ha_swiss_meteo#optional-air-quality-uv-index-and-pollen-forecast).

## Highlights

- **Everything official, in one device**: the MeteoSwiss local forecast, the live values of a SwissMetNet station, the official warnings and the pollen counts — all from open data, read by one integration.
- **Reads sparingly, and says what it reads**: a forecast file is 30 to 34 MB for all of Switzerland; range requests fetch only the rows of your point, so the hourly forecast costs about 10 MB a day. A traffic sensor shows what the entry transferred since midnight ([the measured figures](https://github.com/prusuino/ha_swiss_meteo#background)).
- **Built for the automation editor**: 15 triggers and 10 conditions for rain, snow, frost, strong wind, fog, warnings and new forecast runs, plus eight blueprints — no templates needed ([the full list](https://github.com/prusuino/ha_swiss_meteo#triggers-and-conditions-in-the-automation-editor)).
- **Figures for heating and solar**: heating degree days, daily mean temperature, global radiation and sunshine sums for today and tomorrow, as sensors.
- **Everyday answers without templates**: laundry weather, frozen windscreen tomorrow morning, cool night after a hot day, watering needed, a good day to mow — plus what the air feels like and where the pressure is going.
- **Fog and low stratus from the stations**: whether your station sits in the fog or under low stratus, and between which heights the grey ends — estimated from the sunshine of the stations around and above it.
- **A weather calendar**: the official warnings and the hot, frosty and very wet days of the forecast as calendar entries (off by default).
- **Your station's climate**: the normal of the day (1991–2020), yesterday against its normal, the day's records back to the station's first year, the first frost and the first snow of the season.
- **A forecast for your own place**: name an outdoor sensor of yours, and the integration learns how your place differs from the forecast point: corrected temperatures, a frost sensor for your own garden and the proof of how far the forecast was off.
- **A word when the forecast changes**: name a stretch of time you care about — a barbecue, a hike — and an event fires when a new run changes the rain, the temperature or the wind to expect in it. With a notification blueprint.
- **The sky in layers**: how much of it the low, the medium and the high clouds cover, hour by hour — low cloud dims a solar roof, a thin high veil hardly does (with the extended hourly values).
- **Rain and frost at a glance**: the next rain as a timestamp, "rain expected" for the coming hours, "frost tonight" for the garden.
- **Official warnings matched to your place**: the MeteoSwiss warnings (via MeteoAlarm) are tested against your forecast point itself, with a banner on the cards.
- **Warnings for further places**: the holiday home, where your parents live, where you work — each place gets its own warning level and warning sensor, and nothing more is read than the alerts that cover it.
- **Weather where a person is**: name a person or a device tracker, and the minutes until rain and the official warnings are told for where that person is right now. The position never leaves Home Assistant.
- **Airing by the numbers**: a room's own sensors against the weather station, in grams of water per cubic metre: whether opening the window dries the room, whether it cools it, and the humidity to expect afterwards.
- **Slippery ground ahead**: a sensor for freezing hours with snow, freezing rain or wet ground that freezes again, with the cause and the first hour.
- **Pollen with the MeteoSwiss load classes**: seven species from the nearest of the 15 pollen stations.
- **Rain from a gauge nearby**: MeteoSwiss runs about 140 automatic rain gauges besides its weather stations. Where one is closer to you, the measured precipitation comes from it.
- **Optional: air quality, UV index and pollen forecast**: a switch (off by default) adds them from Open-Meteo — modelled values on a device of their own, labelled as not official MeteoSwiss data.
- **Ask your voice assistant**: with a language model behind it, it answers weather questions for your own places by the hour and for any other place in Switzerland by the day ([how it works](https://github.com/prusuino/ha_swiss_meteo#voice-assistant)).
- **Decades of station history**: one action imports the station's archive (hourly since 1980, daily since the station started) into the long-term statistics.
- **Switzerland at a glance**: one card shows the whole country — the forecast of 19 places for nine days, every official warning as a coloured area and the radar of the last hour, without a single extra entry.
- **A weather page that builds itself**: create a dashboard, pick *Swiss Meteo*, and every place you set up has its page, on the phone as on the wall tablet.
- **The day in one sentence**: "Until 11:00 fog or low stratus, then sunny, rain from 17:00." As a sensor, for the morning notification, in four languages.
- **Where is the sun?** The nearest places and mountains with sun, now or on a day to come.
- **Ten dashboard cards**: the main card with hourly chart and nine-day strip, forecast, daily list, map, sky, radar, rain in the next hour, where the sun is, Switzerland and climate stripes — in three looks, in sizes from small to XL, with animated or still icons, all with a visual editor.
- **Set up in a minute**: from your Home Assistant location or by typing a place or postal code — summits, passes and resorts are found by name too; German, English, French and Italian; diagnostics download with your location redacted.

## Screenshots

The [weather page](https://github.com/prusuino/ha_swiss_meteo#the-weather-page), put together by itself, here for Zürich and Davos:

![The weather page with the day in a sentence, rain in the next hour, the daily list, the radar, where the sun is, Switzerland and the climate stripes](docs/weather-page.png)

The cards one by one, here for Zürich. The main card in the Swiss Meteo palette, the glass look and the Home Assistant theme:

| Swiss Meteo palette | Glass | Home Assistant theme |
|---|---|---|
| ![Main card](docs/card-main.png) | ![Main card, glass](docs/card-main-glass.png) | ![Main card, Home Assistant theme](docs/card-main-ha.png) |

| Forecast card, daily and hourly | Daily list |
|---|---|
| ![Forecast card](docs/card-forecast.png) | ![Daily list card](docs/card-daily.png) |

| Map of Switzerland | Sky card |
|---|---|
| ![Map card](docs/card-map.png) | ![Sky card](docs/card-sky.png) |

The Switzerland card with its forecast layer and its warning layer (a third layer shows the radar):

| Forecast of 19 places, nine days | Official warnings as areas |
|---|---|
| ![Switzerland card, forecast](docs/card-switzerland.png) | ![Switzerland card, warnings](docs/card-switzerland-warnings.png) |

With Swiss Avalanche Bulletin set up, the same card shows the avalanche danger of every region:

![Switzerland card with the avalanche danger of the SLF bulletin](docs/card-switzerland-avalanche.png)

And with Swiss Public Alerts 1.9.0 or newer forest fire, flood and drought, here the drought:

![Switzerland card with the drought of every region](docs/card-switzerland-drought.png)

The climate card: the stripes of the station since its first year, and the running month against its normal:

![Climate card with the climate stripes of Zürich since 1864](docs/card-climate.png)

The main card and the compact sizes on a wall tablet:

![Compact cards](docs/compact.png)

## Background

Since 2025 MeteoSwiss publishes its data openly: the local forecast for every Swiss postal code, the automatic station network, radar, pollen. The forecast, though, comes as one file per parameter and model run covering all of Switzerland — 30 to 34 MB for an hourly value, every hour. Reading your place out of that without pulling the whole file is what this integration does differently: the rows of one forecast point are fetched with HTTP range requests — a binary search over the file where the rows are grouped by point, a predicted position where they are grouped by hour — so a parameter costs some 40 KB instead of 33 MB. The traffic is shown as a sensor, so you can see it stay small: the hourly forecast costs about ten megabytes a day where the files it lives in would be many gigabytes.

The integration also remembers where the rows of your point stood, so the next model run is read at the known place instead of searched for. Measured on 2026-11-22: the hourly forecast costs about 0.4 MB per model run (MeteoSwiss publishes one every hour, so about 10 MB a day), the extended hourly values another 0.8 MB per run (about 20 MB a day), the radar 30 to 160 KB per frame depending on how much rain there is (8 to 45 MB a day), the daily forecast alone about 2 MB a day. The very first read, before anything is remembered, costs about 4 MB. The warnings cost what the MeteoAlarm feed weighs, 1.7 MB on a day with 200 alerts in force, read when it changed and at least once an hour. A traffic sensor shows what the entry transferred since midnight; the count is kept over a restart of Home Assistant. The forecast is kept as well: after a restart or a reload the entities show the run they had, and nothing is read again until MeteoSwiss publishes the next one.

## What it provides

### Weather entity and station

| Entity | Description |
|---|---|
| `weather.swiss_meteo_<id>` | The weather entity. Condition from the MeteoSwiss symbol (day/night aware), temperature, humidity, dew point, pressure, wind, gusts and bearing from the station when one is configured (else from the forecast). **Daily forecast** for nine days: condition, high, low, precipitation and its 10–90 % range, chance of rain, wind and gusts. **Hourly forecast** (option, on by default) for the coming 200+ hours: temperature with its 10–90 % range, precipitation with its range, chance of rain, wind, gusts, bearing, cloud cover, global radiation, diffuse radiation (with the extended hourly values), sunshine minutes, zero-degree level and the symbol code. Attributes: `forecast_run`, `symbol`, `symbol_meaning`, `precipitation_probability`, `zero_degree_level`, `global_radiation`, `diffuse_radiation`, `station`, `station_time`, `station_fresh`, `precipitation_station` (with a precipitation station), and the point's `point_name`, `latitude`, `longitude` and `elevation` (so the entity can be placed on a map). |
| `sensor.swiss_meteo_<id>_temperature` … | The station's 10-minute values: temperature, dew point, humidity, pressure (QNH), wind, gusts, wind direction, precipitation, sunshine, global radiation enabled by default; temperature at 5 cm and at the surface, pressure QFF and station level, vapour pressure, 3-second gusts, diffuse, reflected and longwave radiation, snow depth, wind chill, soil temperatures at 5/10/20 cm, the 850 and 700 hPa geopotential heights and the foehn index created disabled — every column of the station file, 28 in all; a station that does not measure a value leaves its sensor unknown. Unavailable once the station's file is older than 45 minutes. With a **precipitation station** chosen, the precipitation sensor shows that rain gauge instead — same entity id, so history and dashboards stay — and names it in its `station` and `station_name` attributes; it follows the gauge's own file and its 45 minutes. |
| `sensor.swiss_meteo_<id>_measured_max_today` / `_measured_min_today` | **Measured today:** the highest and the lowest temperature your weather station measured since local midnight, each with the time of the measurement as the attribute `at`. Kept from the 10-minute values that are read anyway — nothing more is read — and over a restart of Home Assistant. Unknown from midnight until the first measurement of the day, unavailable with the station's other values. |
| `sensor.swiss_meteo_<id>_measured_precipitation_today` / `_measured_sunshine_today` | The precipitation (mm) and the sunshine duration (shown in hours) measured since local midnight, as sums of the 10-minute values; the precipitation comes from the **precipitation station** when one is chosen (the attribute `station` says which). Zero means that nothing was measured to fall or shine; until the first measurement of the day they are unknown. Attributes: `since` and the number of `measurements` in the sum. They start anew at local midnight and say so with `last_reset`, so the long-term statistics count each day once. |
| `sensor.swiss_meteo_<id>_measured_max_gust_today` | The strongest gust measured since local midnight, in km/h, with its time as the attribute `at`. A value your station does not measure leaves its sensor unknown, as with the 10-minute values. |

### Figures from the forecast

| Entity | Description |
|---|---|
| `sensor.swiss_meteo_<id>_today_max` / `_today_min` / `_today_precipitation` | Today's high, low and precipitation from the daily forecast; the same for tomorrow (`_tomorrow_…`). |
| `sensor.swiss_meteo_<id>_today_mean` / `_tomorrow_mean` | The day's mean temperature: the mean of the hourly values when the day is covered, else of the high and low. |
| `sensor.swiss_meteo_<id>_heating_degree_days_today` / `_tomorrow` | Heating degree days after SIA 381/3 (12/20): 20 °C minus the mean on days with a mean below 12 °C, else 0. For heating and heat-pump automations. |
| `sensor.swiss_meteo_<id>_radiation_today` / `_tomorrow` | Global radiation sum of the day in kWh/m², from the hourly forecast — tomorrow's figure is the one for PV planning; today's covers the hours still in the run. |
| `sensor.swiss_meteo_<id>_sunshine_today` / `_tomorrow` | Sunshine hours of the day. |
| `sensor.swiss_meteo_<id>_precipitation_next_24h` | Precipitation of the coming 24 hours. |
| `sensor.swiss_meteo_<id>_snow_next_24h` | The part of that precipitation MeteoSwiss shows as snow, in mm of water (as a rough guide, 1 mm is about 1 cm of fresh powder and less of wet snow). An hour counts as snow when its weather symbol shows snow; the temperature is not consulted. Attributes: `mixed_precipitation` (the hours shown as sleet, not counted as snow), `snow_hours`, `first_snow`. |
| `sensor.swiss_meteo_<id>_next_rain` | The first coming hour with rain (0.1 mm or more), as a timestamp, with the amount and the hours until then as attributes. |
| `sensor.swiss_meteo_<id>_today_precipitation_probability` / `_tomorrow_precipitation_probability` | The highest chance of rain of the day's hours, in percent. |
| `sensor.swiss_meteo_<id>_today_max_gust` / `_tomorrow_max_gust` | The strongest gust still to come today (hours that have passed do not count) and tomorrow's strongest, in km/h, with the hour as the attribute `at`. |
| `sensor.swiss_meteo_<id>_max_gust_next_24h` | The strongest gust of the coming 24 hours, whatever the calendar day, in km/h, with the hour as the attribute `at`. |
| `sensor.swiss_meteo_<id>_zero_degree_level` | The zero-degree level of the running hour, in metres above sea level. Only with the **extended hourly values** switched on; disabled by default. |
| `sensor.swiss_meteo_<id>_zero_degree_level_min_48h` | The lowest zero-degree level of the next 48 hours, with the hour it is reached as the attribute `at`. Only with the **extended hourly values** switched on; disabled by default. |
| `sensor.swiss_meteo_<id>_cloud_cover` / `_cloud_cover_low` / `_cloud_cover_mid` / `_cloud_cover_high` | The share of sky covered in the running hour, in percent: in total, and by the low, the medium and the high clouds. The layers also stand in every hour of the hourly forecast (`cloud_coverage_low`, `_mid`, `_high`) and as attributes of the weather entity. Only with the **extended hourly values** switched on; disabled by default. |
| `sensor.swiss_meteo_<id>_today_summary`, `…_tomorrow_summary` | The day in one sentence, from 06:00 to 22:00 (today: what is left of it), in the language of Home Assistant. Attributes: `parts` (from, to, weather, precipitation) and `weather`, the kind that lasts longest |

### Yes or no: what the forecast means for the day

| Entity | Description |
|---|---|
| `binary_sensor.swiss_meteo_<id>_rain_expected` | On when rain is forecast for one of the next six hours. Attributes: next rain, amount in 6 and 24 hours, and `hours_ahead` — amount and chance of rain for the running hour and the 48 after it, which the rain triggers and conditions judge a [window of their own](https://github.com/prusuino/ha_swiss_meteo#rain-by-window-amount-and-chance) by (not recorded). |
| `binary_sensor.swiss_meteo_<id>_strong_wind_expected` | On when the hourly forecast has gusts at or above your threshold (60 km/h by default, set in the Configure dialog) within the next six hours; the peak and its hour as attributes. For blinds and awnings. |
| `binary_sensor.swiss_meteo_<id>_snow_expected` | On when MeteoSwiss shows snow for one of the next 24 hours, with at least 0.1 mm of precipitation in that hour; sleet does not turn it on. The amount, the first and the last hour of snow as attributes. Whether snow or rain falls near 0 °C is the least certain part of any forecast: take it as what MeteoSwiss expects, not as a promise. |
| `binary_sensor.swiss_meteo_<id>_frost_tonight` | On when the forecast drops to 0 °C or below before 09:00 the next morning, with the minimum and its hour. |
| `binary_sensor.swiss_meteo_<id>_laundry_weather` | On while today still has four dry hours in a row between 08:00 and 20:00: no precipitation, at most a 30 % chance of rain and 5 °C or more. Attributes: the window and its length. |
| `binary_sensor.swiss_meteo_<id>_frozen_windscreen` | On when the forecast is at 1 °C or below between 04:00 and 08:00 of the coming morning — ice on the windscreen is likely (glass cools below the air temperature). With the minimum and its hour. |
| `binary_sensor.swiss_meteo_<id>_slippery_expected` | On when the ground may be slippery within the next 18 hours: an hour at 0.5 °C or below with precipitation in it (snow, or rain that freezes on the ground), or with precipitation in the six hours before it (what lies freezes over). A cold, dry night leaves it off — that is frost, not ice on the road. Attributes: the first and the last such hour, their number, the cause (`snow`, `freezing_rain`, `refreezing`) and the lowest temperature of the window. A hint from the forecast of the air: the temperature of a road, the salt on it and a bridge over a cold stream are not known to it. |
| `binary_sensor.swiss_meteo_<id>_cool_night` | On when a hot day (25 °C or more) is followed by a cool night (17 °C or less before 09:00): airing at night cools the house. |
| `binary_sensor.swiss_meteo_<id>_watering_needed` | On when today reaches 20 °C or more and the rain still in the ground together with the rain forecast for the next 48 hours comes to less than 2 mm. What is left in the ground (`rain_left_in_ground`, in mm) is reckoned from the station's rain and evaporation of the last 30 days, up to 25 mm: after 20 mm of rain the sensor stays off for about four summer days. The ground itself is not measured, and water from your own sprinkler is not known to it. Without a weather station it looks ahead only. |
| `binary_sensor.swiss_meteo_<id>_mowing_weather` | On from March to October while the grass is dry and today still has two dry hours in a row between 10:00 and 20:00 at 10 °C or more. The grass counts as dry when your rain gauge (or weather station) measured no precipitation in the last three hours; without a station the forecast decides alone. Attributes: the window, the dry hours and the rain of the last three hours. |

### Derived from the station

| Entity | Description |
|---|---|
| `sensor.swiss_meteo_<id>_apparent_temperature` | What the station's air feels like in the shade, all year: the apparent temperature after Steadman (as the Australian Bureau of Meteorology computes it) from temperature, humidity and wind. |
| `sensor.swiss_meteo_<id>_pressure_trend` | The change of the station's air pressure over three hours in hPa, with the tendency as an attribute: `rising_fast`, `rising`, `steady` (less than 1 hPa), `falling`, `falling_fast` (3 hPa or more). |
| `sensor.swiss_meteo_<id>_fog` | **Fog or low stratus at your station**, as an estimate from measurements: `none`, `fog` or `low_stratus`. See [Fog and low stratus](https://github.com/prusuino/ha_swiss_meteo#fog-and-low-stratus). Attributes: the span the top of the layer lies in (`top_min`, `top_max`, in metres), what the verdict rests on and the stations compared. Only with a weather station. |

### Calendar and climate

| Entity | Description |
|---|---|
| `calendar.swiss_meteo_<id>_calendar` | **Off by default.** A calendar of the weather that matters: the official warnings in force and announced (from their onset to their end), and the days of the forecast that are hot (30 °C or more), bring frost (a low below 0 °C) or heavy rain (20 mm or more). It shows in Home Assistant's calendar and can start automations with the trigger *Calendar event starts*. Enable it under the device's entities. |
| `sensor.swiss_meteo_<id>_normal_temperature` | **Climate of your station:** the normal mean temperature of today's calendar day over 1991–2020 (all days within a week of it, 15 days by 30 years), with the normal high and low. Needs at least ten years of the period. |
| `sensor.swiss_meteo_<id>_yesterday_temperature` / `_temperature_anomaly` | Yesterday's measured mean (high, low, precipitation and sunshine as attributes) and how far it was from its normal, in kelvin. Until yesterday's values are published in the morning it is the day before, the `date` attribute tells which. |
| `sensor.swiss_meteo_<id>_record_high` / `_record_low` | The highest maximum and the lowest minimum ever measured at the station on today's calendar day, with the year — for many stations back to 1864. |
| `sensor.swiss_meteo_<id>_first_frost` / `_first_snow` | The date of the season's first frost (minimum below 0 °C) and of the first day with snow on the ground (1 cm or more, where the station measures snow depth); the season runs from 1 July. |
| `sensor.swiss_meteo_<id>_month_temperature` / `_month_precipitation` | The running month up to the newest measured day: its mean temperature with the normal of the same days and the difference, and its precipitation with the normal of the whole month (1991–2020) and the share reached. |

### Pollen

| Entity | Description |
|---|---|
| `sensor.swiss_meteo_<id>_pollen_birch` / `_grasses` / `_alder` / `_hazel` / `_beech` / `_ash` / `_oak` | Hourly pollen concentration (pollen/m³) of the chosen MeteoSwiss pollen station, with the day's mean and the MeteoSwiss load class (`level`) as attributes. |
| `sensor.swiss_meteo_<id>_pollen_level` | The highest load class of the day over the seven species: none, low, moderate, high, very high (MeteoSwiss classes, from the mean daily concentration), with the class per species as attributes. |

### Official warnings

| Entity | Description |
|---|---|
| `sensor.swiss_meteo_<id>_warning_level` | The highest colour of the **official warnings** in force for the forecast point — none, yellow, orange, red (MeteoAlarm's levels; MeteoSwiss publishes its warnings through MeteoAlarm, the EUMETNET warning service). Attributes: the warnings in force and the announced ones (event, level, type, headline, description, instruction, onset, expiry, the strongest phase as `peak`, area names), counts, the next onset. Switzerland's alerts carry the warned area as polygons, so the integration matches them to your point itself — no region to pick, no key. The list of alerts is read when it changed and at least once an hour (1.7 MB on a day with 200 alerts in force); an alert that covers your point is then read in full, once (about 45 KB). The attribute `type` names the type of the most severe warning in force (`wind`, `snow_ice`, `thunderstorm`, `rain`, `flooding`, …). |
| `binary_sensor.swiss_meteo_<id>_warning_active` | On while an official warning is in force for the point (device class *safety*), with the warnings as attributes; `active_types` lists the highest level for each type in force, e.g. `{"wind": "orange", "rain": "yellow"}`. |
| `sensor.swiss_meteo_<id>_<place>_warning_level`, `binary_sensor.swiss_meteo_<id>_<place>_warning_active` | The same two for every [further place](https://github.com/prusuino/ha_swiss_meteo#warnings-for-further-places) added to the entry, on a device of their own named after the place. |

### Radar

| Entity | Description |
|---|---|
| `sensor.swiss_meteo_<id>_radar_rain_rate` / `_radar_rain_distance` / `_radar_rain_eta` | **Radar nowcast** from the MeteoSwiss precipitation composite (PRECIP, 1 km, every 5 minutes, 30 to 160 KB per frame): the rain rate at your point right now (mm/h, the 3×3 km maximum), the distance to the nearest rain cell within 60 km, and the estimated minutes until rain reaches the point, derived from the motion of the rain field between the last frames (0 while it rains, unknown when nothing is heading your way within two hours). An estimate of the integration, not an official nowcast — the official INCA nowcast is not open data. Can be switched off in the options. |
| `image.swiss_meteo_<id>_radar` | The newest radar frame around the point as a 200 × 200 km picture (1 km per pixel, rain-rate colours), for the picture cards. |
| `binary_sensor.swiss_meteo_<id>_raining` / `_rain_approaching` | Radar: on while it rains at the point (0.1 mm/h or more), and on while it rains or rain is estimated within 30 minutes. |

### Optional, from Open-Meteo

| Entity | Description |
|---|---|
| `sensor.swiss_meteo_<id>_air_quality_index` / `_air_quality_level` | **Optional, from Open-Meteo — modelled, not official MeteoSwiss data** ([details](https://github.com/prusuino/ha_swiss_meteo#optional-air-quality-uv-index-and-pollen-forecast)). The European Air Quality Index of the running hour and its band in words: good, fair, moderate, poor, very poor, extremely poor. Attributes: today's and tomorrow's maximum, and the worst band of today and tomorrow. |
| `sensor.swiss_meteo_<id>_pm10` / `_pm2_5` / `_nitrogen_dioxide` / `_ozone` | Optional, from Open-Meteo: the modelled concentration of the running hour in µg/m³, with today's and tomorrow's maximum as attributes. |
| `sensor.swiss_meteo_<id>_uv_index` / `_uv_index_max_today` | Optional, from Open-Meteo: the UV index of the running hour, and today's maximum with the hour it is reached, the clear-sky maximum and tomorrow's maximum as attributes. |
| `sensor.swiss_meteo_<id>_pollen_forecast_alder` / `_birch` / `_grass` / `_mugwort` / `_olive` / `_ragweed` | Optional, from Open-Meteo: the modelled pollen concentration of the running hour (grains/m³), with today's and tomorrow's maximum and the highest value of each of the four forecast days as attributes. Olive is disabled by default; outside the season the model has no values and the sensors show *unknown*. |

### Diagnostics

| Entity | Description |
|---|---|
| `sensor.swiss_meteo_<id>_forecast_run` | When the forecast run in use was issued (diagnostic), with the parameters read and any that were missing; `restored` tells that the run was taken over from before the restart and not read again. |
| `sensor.swiss_meteo_<id>_station_time` | Time of the newest station row (diagnostic). |
| `sensor.swiss_meteo_<id>_traffic_today` | Megabytes the entry transferred since midnight (diagnostic), with the request count. Every feed counts: the forecast, the station, the rain gauge, the pollen station, the radar, the warnings from MeteoAlarm, Open-Meteo when switched on, and a history import. The count is kept over a restart of Home Assistant. |

`<id>` is a short per-entry code so that two places do not collide; names are translated (German, English, French, Italian), ids are not.

The radar nowcast reads one frame every five minutes (30 KB when it is dry, up to 160 KB when it rains widely: 8 to 45 MB a day) and estimates the motion of the rain field within 80 km of your point from consecutive frames. At times MeteoSwiss publishes the frames under another name than usual; the integration then looks the names up in the day's catalogue entry (about 160 KB, at most every 14 minutes while frames are missing). The chip on the main card says "raining now", "rain in ~25 min" or how far the nearest rain is.

Data updates: a new forecast run is looked for every 15 minutes with a single HEAD request and read when it appears (hourly values with every run, daily values at most every three hours); a file that is not published yet with the rest of the run is asked for again at the next check, and until then the values read before stay; the station file is read every ten minutes, and so is the file of the precipitation station when one is chosen (a few kilobytes). Everything is read from `data.geo.admin.ch` over TLS.

The climate figures come from the station's daily archive. It is read once (6 MB for a station that began in 1864, about 1.7 MB on the wire), reduced to a small table and kept; every 30 days (daily in the new year, until last year has been added) a single request looks whether MeteoSwiss has replaced it. The daily values of the current year (about 50 KB) are read every three hours. The rules behind the everyday sensors are fixed and stated above; their attributes show the thresholds and the figures they decided on.

## Optional: air quality, UV index and pollen forecast

MeteoSwiss publishes no air quality, no UV index and no pollen *forecast* as open data for a point. If you want them next to the forecast, the switch **Air quality, UV index and pollen forecast from Open-Meteo** — in the setup and in the Configure dialog, **off by default** — adds them from the free [Open-Meteo air quality API](https://open-meteo.com/en/docs/air-quality-api).

> **Not official MeteoSwiss data.** These values are *modelled*, not measured: they come from the Copernicus CAMS European air quality forecast (a grid of about 11 km, hourly, four days ahead) as served by Open-Meteo. A valley, a busy road or the birch in front of your window is below what the model resolves. To keep the two apart, the sensors sit on a **device of their own** ("Open-Meteo <place>"), and every one of them carries the attribution "Open-Meteo.com (CAMS model data, CC BY 4.0), not official MeteoSwiss data".

- **Air quality**: the European Air Quality Index and its band in words, PM10, PM2.5, nitrogen dioxide and ozone of the running hour, each with today's and tomorrow's maximum.
- **UV index**: the value of the running hour, and today's maximum with the hour it is reached, the clear-sky maximum and tomorrow's maximum.
- **Pollen forecast**: alder, birch, grass, mugwort, olive and ragweed for today and the three days after. The *measured* MeteoSwiss pollen sensors stay exactly as they are — the forecast stands beside them, with its own species list, and the MeteoSwiss load classes apply to the measured values only.

**What leaves your network.** With the switch off, nothing changes: no request goes to Open-Meteo. With it on, one request an hour goes to `air-quality-api.open-meteo.com` with the coordinates of the chosen **forecast point**, rounded to two decimals (about a kilometre), and a User-Agent naming the integration and its version. No API key, no account.

**Outages.** The sensors show the value of the running hour from the last forecast read, so a short outage goes unnoticed; when Open-Meteo could not be read for six hours in a row a repair notice appears, and the sensors become unavailable once the last forecast is twelve hours old. The MeteoSwiss data are never affected.

**Terms.** The Open-Meteo API is free for non-commercial use; the data are licensed CC BY 4.0. Switching the option off again removes the device and its sensors.

## Local forecast: corrected by your own outdoor sensor

The MeteoSwiss forecast is made for a point — a postal-code centre, a station. Your house may sit in a hollow where the cold air gathers on clear nights, on a sunny slope, or in a town that stays warmer. The difference is fairly regular, and it is the reason why "2 °C tonight" can mean frost in your garden.

Name an outdoor temperature sensor of yours in **Configure** (*Own outdoor temperature sensor*), and the integration learns that difference: every hour the mean of the sensor is compared with what the forecast said for that hour, and the mean difference is kept per hour of the day and for clear and cloudy skies. After two days of comparing, it is added to the hourly forecast.

| Entity | Meaning |
|---|---|
| `sensor.swiss_meteo_<id>_local_temperature` | The forecast temperature of the current hour at your place. Attributes: the official value, the correction applied, and `forecast` — the next 48 hours, each with the local and the official temperature. |
| `sensor.swiss_meteo_<id>_local_night_minimum` | The lowest local temperature between now and 09:00 of the next morning, with its hour (`at`) and the official minimum. |
| `sensor.swiss_meteo_<id>_local_tomorrow_min`, `…_local_tomorrow_max` | Tomorrow's lowest and highest local temperature, with the official value. |
| `binary_sensor.swiss_meteo_<id>_local_frost_tonight` | On when the local night minimum is 0 °C or below — the frost sensor for *your* garden. The official *Frost tonight* stays as it is. |
| `sensor.swiss_meteo_<id>_local_correction` (diagnostic) | What is added to the forecast of the current hour, in kelvin. Attributes: the hours compared so far and needed (`learning` is on until there are 48), the mean difference, and the difference by hour of the day. |
| `sensor.swiss_meteo_<id>_forecast_error`, `…_local_forecast_error` (diagnostic) | How far the forecast made **24 hours ahead** was off on average over the last 30 days (mean absolute error in kelvin) — as published, and with the local correction. The second one below the first is the proof that the correction helps at your place. |

What to know:

- **It takes time.** The local figures are unknown for the first two days. For the first weeks one mean over all hours is used; the finer means — by hour of the day, then by hour and sky — take over as each has seen six hours. A mean remembers about the last 30 hours it was given, so the correction follows the seasons.
- **Only the temperature is corrected.** Rain, wind and sunshine stay as published.
- **The sensor matters.** It should hang outside in the shade, away from walls that warm up. A sensor in the sun teaches the integration the sun on the sensor. A difference of more than 15 K to the forecast is taken for a fault and ignored, and so is a sensor that has not reported for three hours.
- **Nothing is read or sent for this.** The comparison uses the forecast the integration already holds. What was learned is kept in Home Assistant's storage and starts anew when you name another sensor or move the entry to another forecast point.
- It needs the **hourly forecast**. Empty the field in Configure to switch the local forecast off; its entities are then removed.

## Fog and low stratus

MeteoSwiss measures neither visibility nor the top of the fog. What the stations do measure tells a good deal, and the sensor `sensor.swiss_meteo_<id>_fog` reads it for your weather station:

- **Fog**: the air at the station is saturated (98 % humidity or more), it has not rained in the last three hours and, by day, the station had no sun in the last hour.
- **Low stratus** (Hochnebel): by day your station *and its neighbours at about the same height* had no sun for an hour, while a station higher up was in the sun. The grey then ends between the two heights, and the attributes `top_min` and `top_max` give that span — "above 845 m, below 1133 m" tells you whether the walk up the hill ends in the sun.

The neighbours are there for a reason: a single station without sun may stand in the shadow of a mountain under a blue sky, which is common in Alpine valleys in winter. Only when the low stations around agree is the layer taken for real. A cloud deck whose top lies more than 1500 m above the station is an overcast sky, not low stratus. Where no neighbour or no higher station within 40 to 50 km measures sunshine, low stratus is not judged, and a local fog bank that the neighbouring stations do not share goes unnoticed unless your station is in it.

At night there is no sunshine to go by: low stratus found by day is kept while the air stays moist and it does not rain, and fog is told by the saturated air alone. The sunshine is judged while the sun stands at least 12° high — around noon only in December. **All of it is an estimate from point measurements, not an observation.**

What it reads: nothing while your station is in the sun or it is night. While the station is grey by day, the 10-minute files of up to five other stations (two neighbours, three higher ones; 5 to 15 KB each) every twenty minutes — a megabyte or two on a grey day, counted by the traffic sensor. The station list is read once to choose them.

## Warnings for further places

The official warnings are matched to the forecast point of an entry. Often there are more places you care about: where the holiday home stands, where relatives live, where you work. Such a place does not need an entry of its own with a forecast, a station and all its sensors — add it to an entry as a **place for warnings**:

1. **Settings → Devices & services → Swiss Meteo**, and on the entry choose **Add a place for warnings**.
2. Set the marker on the map, or type a place or postal code and pick it from the matches (the place search knows the same names as the setup). A place set by the marker is named after the nearest forecast point and kept exactly where the marker stands.

Each place gets a device of its own, *Warnings <place>*, with two entities: the **warning level** (none, yellow, orange, red, with the warnings in force and announced as attributes) and **Warning active** (on while a warning is in force). They behave like those of the forecast point: the triggers **Warning issued** and **Warning cleared** and the condition **A warning is in force** take them, and the warning banner of the cards shows them when you name the level sensor as `warning_entity`.

What it costs: nothing but the alerts themselves. The list of warnings is read for the whole country anyway; the place is tested against the same list, and only an alert that covers it is read in full (about 45 KB, once). A place without a warning reads nothing.

The place's menu (⋮) has **Move this place** — the two entities keep their ids and history — and **Delete**, which removes the device and its entities. An entry takes up to ten places; they need the official warnings switched on for the entry. The calendar and the forecast stay those of the entry's own point.

## Weather where a person is

The rain on the radar and the official warnings are told for the forecast point of an entry. With a **person to follow** they are told for where that person is, and move with them: rain in 15 minutes on the way home, a thunderstorm warning where your daughter is.

1. **Settings → Devices & services → Swiss Meteo**, and on the entry choose **Add a person to follow**.
2. Choose a person or a device tracker.

The person gets a device of their own, *Weather with <name>*, with up to four entities:

| Entity | Description |
|---|---|
| `sensor.swiss_meteo_<id>_<name>_radar_rain_eta` | Minutes until rain reaches the person where they are now, 0 while it rains there; unknown when no rain is heading there within two hours. Attributes: raining, rain rate, the nearest rain, speed and direction of the rain field. |
| `binary_sensor.swiss_meteo_<id>_<name>_rain_approaching` | On while it rains where the person is, or rain is estimated to arrive within 30 minutes. |
| `sensor.swiss_meteo_<id>_<name>_warning_level` | The highest colour of the official warnings in force where the person is: none, yellow, orange, red, with the warnings as attributes. |
| `binary_sensor.swiss_meteo_<id>_<name>_warning_active` | On while an official warning is in force where the person is. |

The two warning entities behave like those of the forecast point: the triggers **Warning issued** and **Warning cleared** and the condition **A warning is in force** take them. The two rain entities need the radar switched on for the entry, the two warning entities the official warnings.

What it costs: nothing more. The radar composite covers the whole country and is read anyway; the list of warnings is the whole country's too, and only an alert that covers the person's place and was not read yet is read in full (about 45 KB, once). **The position never leaves Home Assistant**: it is tested against files that were fetched without it, and none of the entities tells it.

A move of less than 500 metres is not followed. A person at home without coordinates (as a tracker of the router tells it) counts as being at the home of the instance. While nobody knows where the person is, the four entities are unknown; outside Switzerland and its surroundings the radar has no data and the rain entities stay unknown. As for the forecast point, the minutes until rain are the integration's own estimate from the motion of the rain field, not an official nowcast. An entry follows up to five persons.

## Airing: is the air outside drier?

Relative humidity does not answer whether opening the window dries a room. Cold air at 90 % holds less water than room air at 50 %, and warm summer air at 60 % holds more than a cool cellar at 70 %. What counts is the water in a cubic metre of air. So a room of yours is compared with what the entry's weather station measures, in grams of water per cubic metre.

1. **Settings → Devices & services → Swiss Meteo**, and on the entry choose **Add a room for airing**.
2. Name the room and choose the temperature and the humidity sensor that measure it.

The room gets a device of its own, *Airing <room>*, with three entities:

| Entity | Description |
|---|---|
| `binary_sensor.swiss_meteo_<id>_<room>_airing_dries` | On while the air outside holds at least 1 g/m³ less water than the air of the room: letting it in dries the room. Attributes: temperature, relative and absolute humidity of the room and of the air outside, and their difference. |
| `binary_sensor.swiss_meteo_<id>_<room>_airing_cools` | On while the room is at 24 °C or more and the air outside is at least 2 °C cooler. |
| `sensor.swiss_meteo_<id>_<room>_airing_humidity` | The relative humidity the room tends to when the air outside is let in and takes the room's temperature. Below the room's humidity now, airing dries; at 100 % the outdoor air would leave water on a cold wall. |

For a bathroom after the shower, a cellar in summer (where airing on a warm day often brings water in) or a bedroom in the morning. Use them in an automation of your own: a notification to close the window once *Airing dries* turns off, a dehumidifier that only runs while airing would not do.

What it costs: nothing. The station's values are read anyway, and the room's sensors are states of Home Assistant. The answer is about now: MeteoSwiss publishes no humidity forecast as open data, so the integration cannot say when the best hour for airing will be later today. The air outside is the one of the weather station, which may stand some kilometres away; the water in the air changes far less over that distance than the temperature does. An entry takes up to ten rooms and needs a weather station. A room sensor that has not reported for three hours is not read.

## Voice assistant

If your voice assistant uses a language model (one of Home Assistant's conversation integrations for cloud or local models, with **Assist** selected under *Control Home Assistant*), it can look up the MeteoSwiss forecast by itself, from Home Assistant 2026.10 on. Ask for example:

- "Will it rain this afternoon?"
- "What is the weather like in Lugano tomorrow?"
- "Is there a storm warning?"
- "When is the best time today to hang the laundry out?"

**One step first:** expose the weather entity of your place under **Settings → Voice assistants → Expose**. Without it the assistant asks for a place, and knows of it only what it knows of any other.

| | Your own places | Any other place in Switzerland |
|---|---|---|
| The next days: weather, high, low, precipitation | yes | yes |
| The hours of a day | yes, with the hourly forecast on | no |
| Conditions now, rain approaching on the radar | yes | no |
| Official warnings | yes, with warnings on | type, level and time, with warnings on |
| Best window of each day (driest, sunniest, calmest), in daylight or at night | yes, with the hourly forecast on | no |

Good to know:

- **What it reads.** Questions about your own places read nothing. The first question about another place reads the list of places (kept for a week) and the country's four daily files (about 0.8 MB, kept for three hours); it counts towards the traffic sensor. Without such a question nothing is read.
- **What the language model learns.** The names of the places whose weather entity you have exposed, what you ask, and the answers. Home Assistant itself exposes new temperature and humidity sensors to the assistant by default, and their names contain the place too; take them out under *Expose* if you do not want that. The persons you follow are never told by these tools.
- **Only reading.** The tools change nothing.
- **Not without a language model.** Home Assistant's built-in assistant only understands fixed sentences and does not use these tools.

## Automations

### Triggers and conditions in the automation editor

On Home Assistant 2026.10 or newer the integration adds its own entries to the automation editor, so you do not need a state trigger on a specific entity:

| Trigger | Fires when |
|---|---|
| **Rain expected** | rain is forecast for one of the next six hours, optionally within the hours, from the amount and from the chance of rain you choose |
| **Rain no longer expected** | the six-hour window (or the window, amount and chance you chose) is dry again |
| **Frost expected tonight** | the forecast drops to 0 °C or below before the next morning |
| **New forecast run** | a new MeteoSwiss run has been read (hourly) |
| **Warning issued** | an official warning comes into force for the point or a further place, optionally only of the chosen types and from the chosen level |
| **Warning cleared** | no official warning (of the chosen types and level) is in force any more |
| **Rain approaching** | the radar shows rain reaching the point within about 30 minutes, or rain has started |
| **Rain started** / **Rain stopped** | the radar shows rain at the point / no longer |
| **Strong wind expected** / **no longer expected** | gusts at or above your threshold are forecast for the next six hours / not any more |
| **Snow expected** / **no longer expected** | MeteoSwiss shows snow for one of the next 24 hours / not any more |
| **Fog formed** / **Fog cleared** | the fog sensor finds fog or low stratus at the station / neither any more |

![The triggers in the automation editor](docs/automation-triggers.png)

**After an outage.** Home Assistant ignores a change that comes out of "unavailable", which is what an entity shows while MeteoSwiss cannot be reached. These triggers compare with the state before the outage instead: what began in the meantime still fires, and what was already there does not fire a second time; the "cleared", "stopped" and "no longer expected" triggers fire only when their sensor was on before.

On 2026.11 or newer there are also the conditions **Rain is expected**, **No rain is expected**, **Frost is expected tonight**, **A warning is in force**, **It is raining**, **It is not raining**, **Rain is approaching**, **Strong wind is expected**, **Snow is expected** and **Fog or low stratus**. **Rain is expected** and **No rain is expected** take the same window, amount and chance of rain as the two rain triggers, **A warning is in force** the type and level of the warning triggers. Each trigger and condition targets the integration's own entities (pick an entity, a device or an area); the usual *for* duration and *trigger when* / *condition passes if* options apply.

```yaml
triggers:
  - trigger: swiss_meteo.rain_expected
    target:
      entity_id: binary_sensor.swiss_meteo_ab12_rain_expected
conditions:
  - condition: swiss_meteo.is_dry
    target:
      entity_id: binary_sensor.swiss_meteo_ab12_rain_expected
```

On older versions use a state trigger on the binary sensors; they carry the same information.

### Rain by window, amount and chance

**Rain expected**, **Rain no longer expected** and the conditions **Rain is expected** and **No rain is expected** take three options, all optional:

- **Within the next hours**: how far to look ahead, 1 to 48 hours; nothing entered means the six hours of the sensor.
- **At least this much in an hour**: the precipitation an hour must bring to count, in mm; nothing entered means 0.1 mm. It is the amount of one hour, as the sensor counts it, not the sum over the window.
- **At least this chance of rain**: the chance of rain that hour must have, in percent; nothing chosen means every chance.

With an option set, the trigger or condition no longer follows the state of the rain sensor but judges the hourly forecast itself: an hour counts when it lies in the window, brings the amount and has the chance — all three in the same hour. *Rain expected* fires when such an hour comes into the window and none was in it before, whether a new forecast run brought it or the clock moved it in; *Rain no longer expected* fires when the last such hour is gone. So one automation can retract the awning for rain in the next two hours and another can skip the watering when 2 mm or more are likely within a day, both on the same sensor. Without the options all four behave as before.

Nothing more is read for it. The rain sensor tells the hours as the attribute `hours_ahead` — amount and chance of rain for the running hour and the 48 after it — which moves on with every hour and every forecast run and is left out of the recorder. The chance is the one the weather entity shows for the hour; where a run gives none, the hour is judged by its amount alone. The options need the hourly forecast, like the sensor itself: an entry that reads the daily forecast only has no rain sensor to point them at.

```yaml
triggers:
  - trigger: swiss_meteo.rain_expected
    target:
      entity_id: binary_sensor.swiss_meteo_ab12_rain_expected
    options:
      within_hours: 12
      min_amount: 1
      min_probability: 60
```

### Warnings by type and level

**Warning issued**, **Warning cleared** and the condition **A warning is in force** take two options, both optional:

- **Type of warning**: one or several of wind, snow and ice, thunderstorm, fog, high temperature, low temperature, coastal event, forest fire, avalanches, rain, flooding, rain and flooding, marine hazard, drought, other. These are the MeteoAlarm types; nothing chosen means every type.
- **From level**: yellow, orange or red; nothing chosen means every level.

With an option set, the trigger looks at the warnings of that kind only: *Warning issued* fires when a wind warning from orange up comes into force even though a yellow rain warning is already in force, and when a wind warning is raised from yellow to orange. *Warning cleared* fires when the last warning of that kind ends, whatever else stays in force. Without the options all three behave as before. They work the same way for the sensors of the further places.

```yaml
triggers:
  - trigger: swiss_meteo.warning_issued
    target:
      entity_id: binary_sensor.swiss_meteo_ab12_warning_active
    options:
      warning_type:
        - wind
        - thunderstorm
      minimum_level: orange
```

### Blueprints

Blueprints with an import button:

**Rain is coming** — a notification when rain is expected within six hours (when and how much), plus your own actions when rain is expected and when it is over (close the awning, skip the irrigation). Quiet hours for the notification.

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fprusuino%2Fha_swiss_meteo%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Frain_expected_notification.yaml)

**Frost tonight** — an evening notification when frost is expected before the morning (the minimum and its hour), plus your own actions.

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fprusuino%2Fha_swiss_meteo%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ffrost_tonight_notification.yaml)

**Strong wind: raise the blinds** – raises the selected covers when gusts above your threshold are expected within six hours, with your own actions for both directions.

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fprusuino%2Fha_swiss_meteo%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fstrong_wind_blinds.yaml)

**Laundry window** – every morning, asks the best-window action for the best dry (or sunny, or calm) window of the day and sends it to you.

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fprusuino%2Fha_swiss_meteo%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Flaundry_window.yaml)

**Pause the irrigation when rain is coming** – switches a switch, input boolean or automation off while rain is expected or the next 24 hours bring more than your threshold, and on again when the forecast is dry.

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fprusuino%2Fha_swiss_meteo%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Firrigation_pause.yaml)

**Rain protection for awnings** – when the rain radar shows rain reaching the forecast point within about 30 minutes, or rain there, it runs your own actions (retract the awning, close the roof window), and a second set of actions once it has been dry for the time you choose (30 minutes by default). A shower that returns in between starts the wait anew without retracting a second time. The blueprint moves nothing by itself – what happens is in your two sets of actions. Needs the rain radar switched on.

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fprusuino%2Fha_swiss_meteo%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fawning_rain_protection.yaml)

**Warning issued** – runs your own actions when an official warning comes into force for the forecast point or for a further place: choose the types of warning that count and the level from which they count (a wind warning from orange up, say). The type, the level and the validity of the warning are handed to your actions as variables, together with a title and a message ready to send. Needs Home Assistant 2026.10 or newer.

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fprusuino%2Fha_swiss_meteo%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwarning_issued_notification.yaml)

### Action: best window

`swiss_meteo.best_window` finds the best window of a given length within the coming hours — the driest, the sunniest or the calmest — and returns its start and end, precipitation, sunshine hours, strongest gust and mean temperature (`found: false` when the forecast covers no full window). For "when do I hang the laundry out", "when do I mow", "when do I varnish the fence":

```yaml
action: swiss_meteo.best_window
data:
  entry: <config entry id>
  hours: 4
  within: 14
  criterion: dry   # dry | sunny | calm
response_variable: window
```

### Watched windows: a word when the forecast changes

You planned a barbecue for Saturday evening on Wednesday's forecast. Did it change since? Name the window once, and the integration tells you when a new run changes what to expect in it — instead of you checking every day.

```yaml
action: swiss_meteo.watch_window
data:
  entry: <config entry id>
  name: Barbecue
  start: "2026-12-12 17:00:00"
  end: "2026-12-12 22:00:00"
```

With every new run the window is summed up again — rain, rain probability, highest and lowest temperature, strongest gust, sunshine — and compared with what you were last told. The event entity `event.swiss_meteo_<id>_forecast_change` fires once for each change that matters:

| Event type | Fires when, in the window |
|---|---|
| `rain_expected` / `rain_cleared` | a dry window (below 0.3 mm) now gets rain (1 mm or more), or the other way round |
| `more_rain` / `less_rain` | a wet window changes by 3 mm or more |
| `warmer` / `colder` | the highest temperature moves by 3 K or more |
| `wind_expected` / `wind_cleared` | the strongest gust crosses your gust threshold |

Each event carries the window's name, start and end and its summary after and before (`precipitation` and `precipitation_before`, and so on), so a notification can say what changed. The comparison is with what you were last told, not with the run before: a forecast that drifts a little with every run is noticed too, and nothing is repeated.

`sensor.swiss_meteo_<id>_watched_windows` counts the windows and lists them, each with what the run in use says about it. A window may lie further ahead than the hourly forecast reaches; the watching starts with the first run that covers it. A window is at most 48 hours long, up to twenty are watched, one of the same name is replaced, and a window disappears when its time has passed — or with `swiss_meteo.unwatch_window` (entry and name). The windows survive a restart. Needs the hourly forecast; nothing is read for it.

The blueprint sends the notification for you:

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fprusuino%2Fha_swiss_meteo%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fforecast_change_notification.yaml)

### Energy

The heating degree days and the mean temperature feed heating and heat-pump automations (lower the flow temperature on a mild day, pre-heat before a cold one); tomorrow's global radiation and sunshine hours tell a PV household what to expect, hour by hour via the hourly forecast's `global_radiation` (W/m²) and `sunshine_minutes`.

## Station history

MeteoSwiss publishes every station's archive next to its live file: hourly values in ten-year files since 1980 and daily values since the station's start. The action **Swiss Meteo: Import station history** (`swiss_meteo.import_history`) reads it and writes it into Home Assistant's long-term statistics, so a statistics graph of the temperature sensor shows decades, not days:

```yaml
action: swiss_meteo.import_history
data:
  entry: <config entry id>      # the entry picker in the UI
  years: 3
  resolution: hourly            # or daily
  values: [temperature, precipitation, sunshine]   # empty = all
```

- The station sensors (temperature, humidity, pressure, wind, radiation, snow depth, soil temperatures) get the mean per hour or per day — and the minimum and maximum where the archive has them (temperature, gusts) — under their own entity ids; a sensor that is disabled is skipped (the summary lists them). Hourly values are limited to 20 years per call; run the action again for earlier years.
- Totals that the 10-minute sensors cannot carry come as separate statistics: `swiss_meteo:<id>_precipitation` (mm), `_sunshine` (min), `_evaporation` (FAO reference evaporation, mm) and, with daily values, `_heating_degree_days` (12/20). Pick them in a statistics graph card.
- With a precipitation station, the precipitation total comes from the archive of that rain gauge (the summary names it as `precipitation_station`); everything else still comes from the weather station. An entry with a precipitation station alone imports just that total.
- **Another weather station.** The station sensors keep their entity ids when you pick another weather station in **Configure** or **Reconfigure**, so their statistics so far are those of the station before. The dialog asks what to do with them: **Keep** (the graphs continue with the new station from now on) or **Rewrite from the archive of the new station** for the last 1 to 20 years. The rewrite runs once in the background after the reload, with hourly values (about 8 MB for every decade the years reach into; measured on 2026-12-04: 8.9 MB for one year); years before the chosen ones and the short-term history of the last days stay as they are. The precipitation of a separate precipitation station is left alone. If the archive cannot be read, the log says so; run the action then.
- `years` counts calendar years, this one included. **In January and February the past year can be missing:** MeteoSwiss' current file starts anew with the year, and the archive gets the past year once a year (in 2026 in February). The import then names the span under `missing` in its answer and in the log; run it again later. What an earlier import stored for that span stays, and the totals go on from it.
- Hourly values cost about 7 MB per ten-year file plus 1 MB for the current year; daily values about 2.5 MB for the whole history. The traffic sensor counts them. Run it once; a second run over the same or a shorter period replaces the rows, and the totals go on from the rows before it. Keep one resolution for the totals (precipitation, sunshine, evaporation): an hourly run after a daily one, or the other way round, mixes rows of both kinds in the same statistic.

## Dashboard cards

The integration ships ten Lovelace cards in one file, each with a visual editor. The main one is **Swiss Meteo** (`custom:swiss-meteo-card`): the current conditions with a large animated icon and the station values, an hourly chart — temperature line with its uncertainty band, precipitation bars with their 10–90 % range (the chance of rain sets their opacity), the symbols along the top, day boundaries — and the nine-day strip with high, low, precipitation, chance and range. The icons are [Meteocons](https://meteocons.com) by Bas Milius (MIT), bundled with the integration; the MeteoSwiss pictures themselves are proprietary and not used.

The card file is served by the integration, but registering it as a Lovelace resource is left to you — the resource list is part of your dashboard configuration. It is a one-time step:

**Settings → Dashboards → ⋮ (top right) → Resources → + Add resource**

| | |
|---|---|
| URL | `/swiss_meteo_files/swiss-meteo-card.js` |
| Resource type | JavaScript module |

Then reload the page (Ctrl/Cmd+Shift+R). The *Resources* entry is only shown when **Advanced mode** is enabled in your user profile. Afterwards the cards appear in the card picker, the main one as **Swiss Meteo**:

```yaml
type: custom:swiss-meteo-card
entity: weather.swiss_meteo_ab12
hours: 24        # 12–72 hours in the chart
days: 9          # 1–9 days in the strip
show_current: true
show_hourly: true
show_daily: true
show_pollen: true   # pollen chip from the entry's pollen-level sensor (pollen_entity: another one)
show_warnings: true # banner for official warnings (warning_entity: another warning-level sensor)
show_radar: true    # radar chip: raining now / rain in N min / nearest rain
size: normal        # or small, large, xl
animated: true
```

With a pollen station configured, the current values carry a **pollen chip**: the day's load class and the species behind it; a click opens the pollen-level sensor. `pollen_entity` names another pollen-level sensor, `show_pollen: false` drops the chip. With official warnings on, the main, forecast and sky cards show a **warning banner** per warning in force or announced (yellow, orange or red; a click opens the warning sensor); `show_warnings: false` drops it. The main card uses the dark blue Swiss Meteo palette by default (`theme: meteo`); every card takes `theme: ha` to follow your Home Assistant theme instead of the Swiss Meteo palette, `theme: glass` for the deep-blue glass look (glowing borders, values and days as tiles, blue temperature line), and `animated: false` for still icons. Nine more cards come with the same file; the daily list and the map follow the look of the MeteoSwiss website:

### The weather page

A whole dashboard, put together from the cards below. With the card file registered as above: **Settings → Dashboards → Add dashboard**, pick **Swiss Meteo**. It has a tab per place and shows what is set up there (radar and climate only where they exist). Nothing has to be kept up: a new place appears by itself.

For another look, open the dashboard's raw configuration:

```yaml
strategy:
  type: custom:swiss-meteo
  theme: glass        # meteo (default), glass or ha
  max_columns: 2      # default 3
```

### Swiss Meteo – forecast

`custom:swiss-meteo-forecast-card`: the drop-in for Home Assistant's `weather-forecast` card with the same options — current conditions on top and a row of days (symbol, low and high, precipitation) or hours (symbol, temperature, precipitation or chance of rain).

```yaml
type: custom:swiss-meteo-forecast-card
entity: weather.swiss_meteo_ab12
forecast_type: daily   # or hourly
show_current: true
show_forecast: true
columns: 0             # 0 = automatic (7 days / 8 hours)
size: normal           # or small, large, xl — icon and text size
animated: true         # false for still icons
theme: meteo
```


### Swiss Meteo – sky

`custom:swiss-meteo-sky-card`: a glass panel on a sky with the mountain silhouette, in the Swiss Meteo palette (`theme: sky` for the blue of the Swiss Meteo banner): place and condition, the big temperature with the symbol, a row of details (humidity, wind, precipitation of the next day or hour) and a row of days (symbol, high, low) or hours (symbol, temperature, precipitation). `background: panel` draws the panel alone, for a dashboard with its own background.

```yaml
type: custom:swiss-meteo-sky-card
entity: weather.swiss_meteo_ab12
forecast_type: daily   # or hourly
columns: 0             # 0 = automatic (5 days / 6 hours)
show_current: true
show_details: true
show_forecast: true
size: normal           # or small, large, xl
animated: true
background: sky        # or panel
theme: meteo           # or ha (your Home Assistant theme), glass, sky (banner blue)
```

### Swiss Meteo – radar

`custom:swiss-meteo-radar-card`: the precipitation radar around your place as a loop — the last two hours of MeteoSwiss frames (every five minutes) and up to three hours of frames extrapolated along the measured motion, marked as an estimate (an hour by default; the rain field is only moved, not grown or dissolved, so the further out, the rougher it gets). On the swisstopo national map (grey or colour, free WMTS tiles that your browser loads from `wmts.geo.admin.ch`, attribution shown on the map) or, with `basemap: none`, on a plain background with the Swiss border and lakes drawn in the radar's projection. Distance rings, your place as the marker, +/− buttons to zoom from the whole region (200 km) down to your town (25 km; the radar's 1 km cells are smoothed when zoomed in), play/pause and a slider, the rain-rate legend. **Now** stops the loop at the latest measurement; a card stopped at another moment returns there by itself after five minutes. The radar frames come from the integration (small PNGs over the WebSocket).

```yaml
type: custom:swiss-meteo-radar-card
entity: weather.swiss_meteo_ab12
past_minutes: 120     # 30–120
forecast_minutes: 60  # 0–180, estimate; the further out, the rougher. With the website forecast: up to 1440 (24 h)
speed: 400            # ms per frame
basemap: grey         # grey | color | none
radius_km: 100        # map extent at start: 100 (200 km wide), 50, 25 or 12; +/− buttons on the map
show_outline: true    # border and lakes, used with basemap: none
show_marker: true
show_legend: true
show_precipitation_type: true  # snow, sleet, freezing rain as a tint (website forecast only)
show_lightning: true           # strikes of the last two hours (website forecast only)
theme: meteo          # or ha, glass
```

**Optional: the forecast of the MeteoSwiss website.** Switch on *Radar forecast from the MeteoSwiss website* at setup or in **Configure**, and the frames after "now" are no longer the integration's estimate but the nowcast MeteoSwiss shows on its own website (INCA): every five minutes for two hours, every ten minutes up to six hours, every half hour up to 24 hours. Where the precipitation falls as snow, as sleet or as freezing rain, the card tints it; lightning strikes are drawn into the frames of the past. These files are **not open data**: MeteoSwiss neither documents nor licenses them, and they may change or disappear at any time — the card then falls back to the estimate by itself. They are read only while a radar card is on screen, and a frame is kept (the coming hour for ten minutes, the rest for an hour). Measured on a day with precipitation over most of the country (2026-12-19): one hour of forecast costs about 0.35 MB per refresh, so about 2 MB an hour while the card is shown; with 24 hours of forecast about 5 MB more per hour. On a dry day it is a fraction of that. The traffic sensor counts it. The radar sensors (*raining*, *rain approaching*, minutes until rain) stay on open data.

![Radar card](docs/card-radar.png)

### Swiss Meteo – daily list

`custom:swiss-meteo-daily-card`: the nine-day list — weekday, symbol, low and high in boxes, precipitation with its 10–90 % range — with the *Wind* and *Sunshine* toggles that add the day's wind, gusts and sunshine hours to each row. `size: small` tightens the rows for a wall tablet. `theme: meteo` (default) uses the dark blue Swiss Meteo palette, `theme: ha` your Home Assistant theme.

```yaml
type: custom:swiss-meteo-daily-card
entity: weather.swiss_meteo_ab12
days: 8
show_wind: false
show_sunshine: false
show_toggles: true
theme: meteo
```

### Swiss Meteo – map

`custom:swiss-meteo-map-card`: Switzerland with a forecast pill for every configured place — symbol, name, low and high of the chosen day (`day: 0` today, `1` tomorrow, …). Add the integration once per place you want on the map; without `entities` every Swiss Meteo weather entity is shown. The outline and the lakes come from [Natural Earth](https://www.naturalearthdata.com) (public domain).

```yaml
type: custom:swiss-meteo-map-card
day: 0
show_names: true
# entities: [weather.swiss_meteo_ab12, weather.swiss_meteo_cd34]
```

### Swiss Meteo – Switzerland

`custom:swiss-meteo-switzerland-card`: the whole country on the swisstopo relief, with three layers to switch between.

- **Weather**: the forecast of 19 places (11 in the overview, the others appear when you zoom in or when the card is wide enough) with symbol, low and high. The row of days below the map picks one of nine days; a tap on a place shows its nine days in that row.
- **Warnings**: every official warning in force or announced as an area in its colour (yellow, orange, red). A tap on an area names the hazard, the region and the period; where warnings overlap, further taps go through them. This layer needs the official warnings switched on in at least one entry.
- **Radar**: the precipitation radar of the last hour as a loop, with a slider.

More layers appear by themselves when the integration behind them is set up — nothing is read twice, the card shows what that integration already holds. The card's editor lists the integrations that would add layers and are missing:

- **Avalanches**, with [Swiss Avalanche Bulletin](https://github.com/prusuino/ha_swiss_avalanche_bulletin): the danger level of every region of the SLF bulletin in the colours of the European scale; a tap names the region and its level.
- **Alerts**, with [Swiss Public Alerts](https://github.com/prusuino/ha_swiss_public_alerts): the alerts of the authorities (Alertswiss) as points in the colour of their severity; a tap shows the alert, *More* opens it.
- **Forest fire, flood and drought**, with Swiss Public Alerts 1.9.0 or newer: the danger level of every region (for floods also the rivers as lines) from the open geodata of the FOEN; a tap names the region and its level.

Zoom with the buttons, with two fingers or with Ctrl and the mouse wheel; a zoomed map is moved by dragging. The card needs no entity and no extra entry — it works as soon as one Swiss Meteo entry exists.

```yaml
type: custom:swiss-meteo-switzerland-card
# layers: [weather, warnings, radar, avalanche, alerts, forestfire, flood, drought]  # default: every layer that is available
layer: weather                      # the one shown first
show_relief: true                   # false: plain colour, nothing is loaded from swisstopo
fit_screen: true                    # the whole card fits on one screen; false: always the full width
animated: false                     # animated symbols
theme: meteo                        # or ha, glass
```

What it reads, and only while a card is open: the three daily forecast files of the whole country (about 0.65 MB together, at most every three hours), the radar frames of the last hour when the radar layer is shown (13 frames of 30 to 160 KB, then one every five minutes; on a day when MeteoSwiss names them differently also the catalogue entry of about 160 KB), and nothing extra for the warnings — the feed is read for your own place anyway. All of it counts in the traffic sensor of your first entry. The relief tiles are loaded by your browser directly from swisstopo and do not pass through Home Assistant.

### Swiss Meteo – next hour

`custom:swiss-meteo-rain-card`: rain in the coming hour at your place in steps of five minutes, with a sentence above it: when it begins, how long it lasts. It needs the radar. The rain field is moved on along its measured motion; showers that form or fade within the hour are not foreseen, so it is an estimate, and the card says so.

![Rain in the next hour as a curve in steps of five minutes](docs/card-rain.png)

```yaml
type: custom:swiss-meteo-rain-card
entity: weather.swiss_meteo_ab12    # or the "Radar rain in" sensor of a person
```

### Swiss Meteo – where is the sun

`custom:swiss-meteo-sun-card`: the eight nearest places and mountains with sun, on a map and as a list with height, distance and temperature. *Now* is measured: a place counts when its station had at least seven minutes of sunshine in the last ten. The days come from the weather symbol of the day (sunny, mostly sunny or high clouds) of all 5800 forecast points.

![The nearest places with sun tomorrow, on a map and as a list](docs/card-sun.png)

```yaml
type: custom:swiss-meteo-sun-card
entity: weather.swiss_meteo_ab12
days: 5                             # tabs besides "Now", 1 to 8
show_map: true
```

Read only while the card is open: the newest values of all stations (16 KB, at most every five minutes) and the daily files of the country (about 1.6 MB, at most every three hours).

### Swiss Meteo – climate

`custom:swiss-meteo-climate-card`: the climate stripes of your station — one stripe per year since the station started, blue for years colder and red for years warmer than the reference mean. The reference is the mean of 1961–1990 when the station covers at least twenty of those years, else the mean of all its years; the darkest colours stand for 2.4 K or more. A year counts when the station measured on at least 350 days, other years are grey. Tap a stripe (or move the mouse over it) for the year, its mean and the difference. Below the stripes the running month: its mean against the normal of the same days and its precipitation against the normal of the whole month. The entry needs a station; nothing is read for the card, the figures come from the table kept from the station's archive.

```yaml
type: custom:swiss-meteo-climate-card
entity: weather.swiss_meteo_ab12
show_years: true    # first and last year, the reference mean
show_month: true    # the running month against its normal
theme: meteo        # or ha, glass
```

The standard `weather-forecast` card and the weather tile features work with the entity as well.

## Installation

### Home Assistant Marketplace (recommended)

1. Open **Settings → Marketplace** (Home Assistant 2026.11 or newer; on older versions open **HACS**), search for **"Swiss Meteo"** and download it — or use the button, which opens the integration directly in your Marketplace:

   [![Open in Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=prusuino&repository=ha_swiss_meteo&category=integration)

2. Restart Home Assistant.

The integration is listed in the Marketplace default catalog (formerly the HACS default store), so no custom repository is needed. If your installation does not show it yet, add `https://github.com/prusuino/ha_swiss_meteo` under **⋮ → Custom repositories** with the category *Integration* as a fallback.

### Manual

Copy `custom_components/swiss_meteo` into your `custom_components` directory and restart.

## Setup

![Setup dialog](docs/setup.png)

1. **Settings → Devices & Services → Add Integration → Swiss Meteo.**
2. Confirm or move the **location** (your Home Assistant location is pre-filled), and choose whether you want the **hourly forecast** (about 0.4 MB per model run, every hour: about 10 MB a day) and the **extended hourly values** (temperature and precipitation uncertainty range, cloud layers, diffuse radiation, zero-degree level — another 0.8 MB per run, about 20 MB a day). The switches **Official warnings** (the MeteoSwiss warnings via MeteoAlarm, matched to the forecast point) and **Radar nowcast** (rain now, the nearest rain and rain in the next minutes; 8 to 45 MB a day) are on by default; switch them off if you do not need them. The last switch, **Air quality, UV index and pollen forecast from Open-Meteo**, is off by default: it adds modelled values that are not official MeteoSwiss data and sends the coordinates of the forecast point to Open-Meteo once an hour ([details](https://github.com/prusuino/ha_swiss_meteo#optional-air-quality-uv-index-and-pollen-forecast)).
   Or type a **place name or postal code** instead of moving the marker: the matching forecast points are listed, and the stations are then offered around the one you choose. The name may be the one you know: *Genf*, *Ginevra* or *Geneva* find Genève, *Neuenburg* finds Neuchâtel, *Morat* finds Murten — and accents are optional (*Zurich*, *Zuerich*, *Geneve*). The search goes over every forecast point, so the mountain points — summits, passes, resorts — are found by name as well; places are listed before stations and mountain points.
3. Pick the **forecast point** — the five nearest are listed with their distance: postal-code centres, weather stations and mountain points (summits, passes, resorts) — the **weather station** for the live values among the four nearest, optionally a **precipitation station** among the four nearest rain gauges of the MeteoSwiss precipitation network, and the **pollen station** among the three nearest of the 15 MeteoSwiss pollen stations (hourly concentrations of birch, grasses, alder, hazel, beech, ash and oak with the MeteoSwiss load classes; the pollen file is read every 30 minutes, 1 KB). Altitude and exposure matter more than distance: a station on a nearby hill is not your valley. Without a station the current values come from the forecast.
   The rain gauges stand at other places than the weather stations, so in some regions one of them is closer to you. With one chosen, the measured precipitation comes from it; temperature, wind, pressure and all other values still come from the weather station. A gauge is suggested only when it is nearer than the weather station; "–" keeps the precipitation of the weather station.
4. Done. The **Configure** dialog switches the hourly forecast, the extended values, the official warnings, the radar nowcast and the optional Open-Meteo values on or off, sets the **gust threshold** for "strong wind expected" (30–150 km/h, 60 by default) and lets you pick another weather station or precipitation station (the eight nearest of each are listed) or pollen station, and takes your **own outdoor temperature sensor** for the [local forecast](https://github.com/prusuino/ha_swiss_meteo#local-forecast-corrected-by-your-own-outdoor-sensor); a change reloads the entry, entity ids and history are kept; the entities of what you switch off are removed. With another weather station the dialog asks whether the long-term statistics are kept or rewritten from the new station's archive ([details](https://github.com/prusuino/ha_swiss_meteo#station-history)).
   **Reconfigure** (the entry's ⋮ menu) moves the entry to another place: move the marker or search for a place or postal code, then pick the forecast point and stations around it as in the setup. Entities, ids and history are kept; the entry title follows the new point.

Each entry is one place; add the integration again for another postal code or a summit. If all you want for another place are the official warnings, add it to an entry as a [place for warnings](https://github.com/prusuino/ha_swiss_meteo#warnings-for-further-places) instead.

## Removal

1. **Settings → Devices & services → Swiss Meteo**, open the entry's menu (⋮) and choose **Delete**. Repeat for every place. The entities, their history and the device go with the entry.
2. Remove the integration itself in the **Marketplace** (or HACS), then restart Home Assistant. With a manual installation, delete `custom_components/swiss_meteo` instead.
3. Station history imported with the *Import station history* action stays in the long-term statistics; delete it under **Developer tools → Statistics** if you do not want to keep it.

## Troubleshooting

- **A station sensor shows "unknown".** Not every station measures every value: a station without a snow gauge has no snow depth, most have no soil temperatures. The sensor stays, in case the station delivers the value later; disable it if you do not need it.
- **A value you expect is missing.** The less common station values and the olive pollen forecast are created disabled. Open the device under **Settings → Devices & services → Swiss Meteo**, choose **+ n disabled entities** and enable what you need.
- **Sensors are unavailable.** The feed behind them could not be read and the last values are too old to show: station values after 45 minutes, the forecast once its run is older than 12 hours, warnings after two hours, radar once its newest frame is older than 25 minutes. They return on their own with the next successful read. A feed that stays away longer raises a notice under **Settings → Repairs** that names the feed and what to do.
- **The setup says it cannot connect.** The setup reads the list of forecast points and stations from `data.geo.admin.ch`; check that Home Assistant reaches the internet and that no DNS filter blocks that host.
- **The forecast looks old.** `sensor.swiss_meteo_<id>_forecast_run` shows when the run in use was issued and, in its attributes, which parameters were read and which were missing. MeteoSwiss publishes a run every hour; the integration looks for a new one every 15 minutes.
- **No hourly forecast, no "rain expected".** The hourly forecast is a switch in the setup and in the Configure dialog; the sensors that need it exist only while it is on.
- **Names are in the wrong language.** Entity and device names follow the language of the Home Assistant instance (**Settings → System → General**), not the language of your user profile. German, English, French and Italian are available; every other language gets English. A changed language shows after a restart.
- **Something else.** Switch on debug logging on the integration's page (**Enable debug logging**), reproduce the problem, switch it off again and attach the log together with the **Download diagnostics** file (coordinates and place name are redacted) to an [issue](https://github.com/prusuino/ha_swiss_meteo/issues).

## Quality scale

The integration declares **Platinum** on the [Home Assistant integration quality scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/). Bronze: a config flow with tests, unique ids for every entity, brand images, installation and removal instructions, a connection check before an entry is created, no duplicate entries, runtime data on the config entry. Silver on top of it: entities turn unavailable when their feed cannot be read and that is logged once, entries unload cleanly, the actions raise an error when they cannot do what was asked, every setup and Configure parameter is documented, parallel updates are declared, and the tests cover more than 95 % of the code (the test workflow fails below that). Gold on top of that: a device per place, a diagnostics download, repair notices, a Reconfigure flow, entity names, icons and error messages from the translation files in German, English, French and Italian, rarely needed entities disabled by default, and documentation of the data updates, use cases, examples, known limitations and troubleshooting. Platinum on top of that: no Python dependencies and Home Assistant's own web session for every request, and the whole code is typed and checked by mypy in strict mode on every push. The tier is self-assessed, as it is for every custom integration; the per-rule status is in `custom_components/swiss_meteo/quality_scale.yaml`.

## Notes

- **Repairs.** When the forecast could not be read for three refreshes in a row, the weather station's or the precipitation station's values for an hour, the pollen station's values for three refreshes, the warning feed for an hour, the radar frames for half an hour, or — with the option switched on — Open-Meteo for six hours, a notice appears under **Settings → Repairs** that says what happened and what to do; it disappears on its own with the next successful read.
- The forecast is the one shown in the MeteoSwiss app and on its website for the postal code, updated every hour; the symbol codes (1–42 by day, 101–142 by night) are mapped to Home Assistant conditions and, in the card, to Meteocons.
- Daily highs, lows and precipitation count the local calendar day; the daily entries also carry the day's maximum wind and gusts, the chance of rain and the sunshine hours. The hourly list starts with the current hour; past hours of the run are dropped.
- MeteoSwiss has announced a point API for the local forecast; its open-data roadmap, as read in December 2026, names a beta by mid-February 2027. The file reader is built behind an interface so the integration can switch to it when it is there — entities and ids will not change.
- **Official warnings** are not in the MeteoSwiss open-data files; the integration reads them from MeteoAlarm (EUMETNET), where MeteoSwiss publishes them, and matches the warned polygons to the forecast point itself.
- **Download diagnostics** (entry menu) gives the entry's configuration (place redacted), the parameters read, when they were read and the traffic figures; the coordinates, the altitude, the stations, the place name and the point id are redacted. Measured and forecast values are left out — only whether each one was read is shown — because the public figures of a station or a forecast point would name it; the distance to the nearest rain is left out for the same reason.

## Disclaimer

This is an independent project and is not affiliated with, endorsed by or supported by the Federal Office of Meteorology and Climatology MeteoSwiss. Data: MeteoSwiss, CC BY 4.0. The optional air quality, UV index and pollen forecast values come from Open-Meteo.com (CAMS model data, CC BY 4.0); they are modelled, not measured, and not official MeteoSwiss data, and this project is not affiliated with Open-Meteo either. The forecast and the measurements are provided as published; I give no warranty for their correctness, completeness or availability. Do not rely on this integration for safety-relevant decisions — MeteoSwiss's own warnings and channels remain the authoritative source.

## License

MIT — see [LICENSE](https://github.com/prusuino/ha_swiss_meteo/blob/main/LICENSE). Third-party notices in [NOTICE.md](https://github.com/prusuino/ha_swiss_meteo/blob/main/NOTICE.md).

## Related integrations

More of my Home Assistant integrations:

- [Swiss Hail Protection](https://github.com/prusuino/ha_swiss_hail_protection) — hail warnings (VKF signal or MeteoSwiss radar) to raise your blinds in time
- [Swiss Public Alerts](https://github.com/prusuino/ha_swiss_public_alerts) — official Swiss public alerts (Alertswiss) with home-location matching
- [Swiss Waters](https://github.com/prusuino/ha_swiss_waters) — live water temperature, water level, discharge and flood danger levels of Swiss rivers and lakes
- [Swiss Earthquakes](https://github.com/prusuino/ha_swiss_earthquakes) — recent Swiss earthquakes on a map (SED)
- [Swiss Avalanche Bulletin](https://github.com/prusuino/ha_swiss_avalanche_bulletin) — the official SLF avalanche bulletin for your location, and the SLF snow stations (IMIS: snow depth, new snow in 24 hours, snow and air temperature, wind) with a station card
- [Swiss Charging Stations](https://github.com/prusuino/ha_swiss_charging_stations) — real-time availability and prices of public EV charging stations in Switzerland
- [Austrian Charging Stations](https://github.com/prusuino/ha_austrian_charging_stations) — real-time availability of public EV charging stations in Austria
- [Swiss Transport](https://github.com/prusuino/ha_swiss_transport) — live public-transport departure boards and saved connections
- [Swiss Parking](https://github.com/prusuino/ha_swiss_parking) — live free parking spaces in Swiss cities
- [Swiss Electricity Price](https://github.com/prusuino/ha_swiss_electricity_price) — electricity tariffs of any Swiss grid operator (ElCom)
- [Swiss Solar Reference Price](https://github.com/prusuino/ha_swiss_solar_reference_price) — the Swiss solar reference market price (SFOE)
- [Innoxel Master 3](https://github.com/prusuino/ha_innoxel_master3) — local control of the Innoxel Master 3 home-automation system
- [Swiss Lottery](https://github.com/prusuino/ha_swiss_lottery) — the latest Swiss Lotto, EuroMillions and EuroDreams draws from Swisslos, your tickets checked against every draw, with a dashboard card
- [Swiss Solar Forecast](https://github.com/prusuino/ha_swiss_solar_forecast) — PV production forecast from the MeteoSwiss local forecast and the Sonnendach solar cadastre
- [Marstek Venus Surplus Control](https://github.com/prusuino/ha_venus_surplus_control) — runs a Marstek Venus battery from PV surplus, also next to an inverter battery
- [Swiss Shared Mobility](https://github.com/prusuino/ha_swiss_shared_mobility) — shared bikes, e-scooters and cars available near you in Switzerland
- [RD30 Digital Interface](https://github.com/prusuino/ha_rd30) — 30 contact inputs of an AK MODUL-BUS RD30 over a serial device server
- [Swiss Webcams](https://github.com/prusuino/ha_swiss_webcams) — the weather cameras of MeteoSwiss and any webcam of your own, with a card for panoramas

## Support

Questions and bug reports: [Issues](https://github.com/prusuino/ha_swiss_meteo/issues). Please attach the diagnostics download to a bug report.

If this integration is useful to you, you can support its development:

<a href="https://www.buymeacoffee.com/prusuino"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" height="41"></a>
