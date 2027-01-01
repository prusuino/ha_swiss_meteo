# Changelog

## 1.24.0 — 2027-01-01

- **New: when a warning is at its strongest.** MeteoSwiss names the strongest phase of a storm or a snowfall in the text of the warning. It is now the attribute `peak` of every warning, as MeteoSwiss words it (for example *Fri 14 - Sat 02*), and the warning banner of the cards shows it in a second line. For a wind warning the line also has the strongest gust the forecast expects at your own place, with its hour.
- **Fixed: the text of a warning was cut off before its facts.** The description of a MeteoSwiss warning opens with the recommendations, which are the attribute `instruction` already, and ends with the gusts, the wind direction and the strongest phase. Cut to its length limit, it lost exactly those. The repeated recommendations are now left out of `description`, and the facts stay.

## 1.23.3 — 2027-01-01

- **Fixed: importing the station history again in January could make the totals fall.** MeteoSwiss starts the file of the current year anew in January and adds the past year to the archive only later (in 2026 in February). An import in between left the past year out of the running total, so precipitation, sunshine, evaporation and heating degree days dropped by that year's amount. What an earlier import stored for the span now stays, and the totals go on from it.
- **The import says when the past year is missing.** The answer of *Import station history* names the span under `missing`, and the log says to run the import again later. Asking for one year on 1 January, when there is no value of the new year yet, now says to ask for two.

## 1.23.2 — 2027-01-01

- **Fixed: entities of a feature that was switched off stayed behind.** After switching off the radar, a station, the pollen, the warnings, the hourly values or the local forecast, or removing a room, a person or a place, their entities stayed in Home Assistant as *no longer provided*. They are now removed at the next start of the entry, and a device left without entities goes with them. Nothing is removed when the start did not run to its end. On the first start with this version the leftovers of earlier changes are removed once; they are listed in the log.
- **Fixed: cards stayed without a forecast after a restart of Home Assistant.** With the dashboard open during a restart, as on a wall tablet, or opened before the integration was ready, the hourly chart and the day rows could stay empty until the page was loaded anew. The cards now ask for the forecast again by themselves, also after the entry was reloaded.
- Fixed: the forecast card and the sky card showed a new or ended warning only with the next weather update.
- Fixed: pollen, radar and warning in the cards and the month block of the climate card were not found when their sensors had been renamed.

## 1.23.1 — 2027-01-01

- **Fixed: a watched window that does not begin on the full hour.** A window such as 17:30 to 22:00 never counted as covered by the forecast, so it had no summary and the event *Forecast changed* never came. The hour the window begins in now counts.
- **Fixed: fog reported after evening rain.** Between 01:00 and 04:00 the rain of the hours before midnight UTC was not counted, so wet air after rain could be taken for fog and *Fog formed* fired. Rain and sunshine of the last hours are now carried across midnight, also after a restart.
- **Climate figures across the turn of the year.** In January MeteoSwiss starts the file of the current year anew before the archive has the year that ended; yesterday's temperature, the records of that year and its stripe were missing until then. The days read are now kept until the archive has them. This works from the next turn of the year; the figures of 2026 return when MeteoSwiss completes the archive.
- Fixed: when the radar pictures of the MeteoSwiss website come in an unexpected form, the radar card falls back to the estimate, as described, and no longer shows an error.
- Fixed: the diagnostic sensor of the day's data traffic now states since when it counts (`last_reset`), so the statistics no longer book the daily return to zero as a negative amount.

## 1.23.0 — 2026-12-31

- **Watering needed knows the rain that has fallen.** The sensor used to look ahead only and asked for water on the day after a downpour. Now it reckons how much of the rain of the last weeks is still in the ground, from the rain and the evaporation MeteoSwiss measures at your station, and stays off as long as that lasts. The amount is the new attribute `rain_left_in_ground`. Needs a weather station in the entry; nothing more is downloaded.

## 1.22.0 — 2026-12-31

- **New: a finished weather page.** Create a dashboard, pick *Swiss Meteo*, done: today in a sentence, rain in the next hour, the days, the radar, where the sun is, all of Switzerland and the climate stripes, with a tab per place and in one to three columns, as the screen allows.
- **New: rain in the next hour.** A card with the curve from the radar: when it begins, how strong it gets, when it ends. The sensor *Radar rain in* carries the same as attributes (`rain_begins`, `rain_ends`, `strongest_rate`), also for a person who is on the way.
- **New: the day in one sentence.** Two sensors, for today and tomorrow, say for example "Until 11:00 fog or low stratus, then sunny, rain from 17:00. 2 to 8 °C.", ready for a morning notification or a loudspeaker. They follow the language of Home Assistant (German, French, Italian, English). The main card shows them with `show_summary: true`.
- **New: where is the sun?** A card with the nearest places and mountains with sun, now or on one of the coming days, on a map and as a list.
- **Fixed: the hours of the forecast were told an hour late.** MeteoSwiss stamps the values of an hour with its end, and they were shown under that time: rain between 16:00 and 17:00 stood at 17:00. Hourly forecast, next rain, best window, laundry, mowing, frost, slippery conditions and the triggers now all mean the hour itself. If you moved an automation by an hour to make up for it, move it back.
- With the forecast corrected by your own sensor, the learning starts anew after this update and is back after two days: it had compared each hour with the forecast of the hour before.
- Fixed: the cards wrote "-0°" for a temperature just below zero, and on a phone the range of the precipitation in the daily list broke into two lines.

## 1.21.0 — 2026-12-31

- **New: the diffuse part of the solar radiation, hour by hour.** Direct sun comes from one direction, diffuse light from the whole sky; a facade or a north-facing roof lives mostly off the second. With both values an automation can judge each side of the house on its own, for shading for example. Every hour of the hourly forecast carries `diffuse_radiation` (W/m²) next to `global_radiation`, and the weather entity shows the running hour as an attribute. Only with the **extended hourly values** switched on; nothing more is downloaded.

## 1.20.2 — 2026-12-27

- **Fixed: with the optional Open-Meteo values switched on, a timeout wrote the rounded coordinates of the place (about a kilometre) into the log.** aiohttp puts the whole address of a request into some of its messages; now only what went wrong is said. If you have posted a log of an earlier version, look for `latitude=` in it.

## 1.20.1 — 2026-12-27

- Fixed: the dashboard cards named the wrong version, 1.19.0 instead of 1.20.0, in the console of the browser. Nothing changes in how they work. The number is now checked with every change.

## 1.20.0 — 2026-12-27

- **New: *Now* on the radar card.** One tap stops the loop at the latest measurement. A card you have stopped at another moment returns to the latest measurement by itself after five minutes.
- **Fixed: the radar card jumped away from the moment you were looking at** when it read new frames, at most five minutes after you had moved the slider.

## 1.19.0 — 2026-12-25

- **New: ask your voice assistant about the weather.** "Will it rain this afternoon?", "What is the weather like in Lugano tomorrow?", "When can I hang the laundry out?" If your assistant uses a language model with access to Assist, it now has two tools with the MeteoSwiss data: the weather of a place, and the best window of some hours (driest, sunniest, calmest). Nothing to set up; it needs Home Assistant 2026.10 or newer. Home Assistant's built-in assistant without a language model does not use them.
- For your own places it knows the conditions now, rain on the radar, the official warnings, the days and the hours. For any other place in Switzerland it knows the days and, where warnings are switched on, the warnings.
- Your own places are used once you have exposed their weather entity to the assistant.

## 1.18.1 — 2026-12-22

- **Fixed: the rain radar could go unavailable when MeteoSwiss published its frames a little later than usual.** A late frame is asked for again.
- **Fixed: values were missing until the next forecast run when single files were not published yet.** They now stay as they were and are read at the next check, a quarter of an hour later.
- **Fixed: *Rain expected* was "off" without any precipitation forecast.** It is unknown in that case.
- **Fixed: no radar on the Switzerland map on days when MeteoSwiss names the frames differently.**
- **Fixed: importing the station history again for a shorter period made the totals drop to zero** at the start of that period (precipitation, sunshine, evaporation, heating degree days). Totals that already show such a drop are repaired by importing the longer period once more.
- Fixed: the radar card kept running in the background when the view was left while it was loading, and read the website forecast when the card shows none.

## 1.18.0 — 2026-12-22

- **New: weather where a person is.** On an entry, **Add a person to follow** names a person or a device tracker. The rain on the radar and the official warnings are then told for where that person is, and move with them: a device *Weather with <name>* with the minutes until rain, *Rain approaching*, the warning level and *Warning active*. The warning triggers and the warning condition take the two warning entities as well. Nothing more is read for it — the radar composite and the list of warnings cover the whole country — and the position never leaves Home Assistant. Up to five persons per entry.
- **New: airing.** On an entry, **Add a room for airing** names a room and the temperature and humidity sensor that measure it. The room is compared with the entry's weather station in grams of water per cubic metre: *Airing dries* is on while the air outside holds at least 1 g/m³ less water than the room, *Airing cools* while a room of 24 °C or more has air at least 2 °C cooler outside, and *Humidity after airing* tells the relative humidity the room tends to with the outdoor air let in. Nothing is read for it. Up to ten rooms per entry; needs a weather station.
- **New: slippery ground.** *Slippery Conditions Expected* turns on when, within the next 18 hours, the forecast has an hour at 0.5 °C or below with precipitation in it (snow, or rain that freezes on the ground) or with precipitation in the six hours before it (what lies freezes over). A cold, dry night leaves it off. The first and the last such hour, the cause and the lowest temperature are attributes. It is a hint from the forecast of the air, the road itself is not measured.

## 1.17.0 — 2026-12-19

- **New: the cloud layers.** With the *extended hourly values* switched on, the forecast now tells how much of the sky the low, the medium and the high clouds cover: four sensors (*Cloud Cover*, *Low*, *Medium* and *High Cloud Cover*, in percent, disabled by default) for the running hour, and `cloud_coverage_low`, `cloud_coverage_mid` and `cloud_coverage_high` in every hour of the hourly forecast and as attributes of the weather entity. Low cloud is what dims a solar roof and hides the stars; a thin high veil does much less. Nothing more is read for it: the three series were fetched already, for the total cover.
- **New, optional: the radar forecast of the MeteoSwiss website.** A switch at setup and in **Configure**, off by default. With it the radar card shows, after "now", the nowcast MeteoSwiss draws on its own website instead of the integration's estimate: up to 24 hours ahead (set *Forecast* on the card), with a tint where the precipitation falls as snow, sleet or freezing rain, and the lightning strikes of the last two hours. These files are not open data: they are undocumented and unlicensed and may change at any time; the card then falls back to the estimate. They are read only while a radar card is on screen. Everything else, the radar sensors included, stays on open data.
- README: a table of everything the integration brings, right at the top; the entity table in groups, a heading per card.

## 1.16.0 — 2026-12-14

- **New: snow in the forecast.** *Snow Expected* turns on when MeteoSwiss shows snow for one of the next 24 hours, and *Snow Next 24 h* tells how much of the coming precipitation falls as snow, in mm of water. Whether an hour brings snow, sleet or rain is read from the weather symbol MeteoSwiss publishes for it, not worked out from the temperature: in the forecast the same half degree above zero is snow in one valley and sleet in the next. Sleet is told apart as an attribute and not counted as snow. For automations there are the triggers *Snow expected* and *Snow no longer expected* and the condition *Snow is expected*. The amount is given as water, not as a snow depth in centimetres: how much a millimetre piles up depends on how wet the snow is, and that the forecast does not tell. No new source is read; all of it needs the hourly forecast.

## 1.15.1 — 2026-12-13

- **Fixed: a trigger with a hold time went silent after a short outage.** With *For* set — rain expected for ten minutes, say — Home Assistant drops the running wait as soon as the sensor loses its value. When MeteoSwiss could not be reached for a moment during that wait and the same state came back, the trigger never fired. The wait now starts again when the state is back; a wait that had already run out does not fire a second time.
- **The label of the rain scale in the hourly chart keeps clear of the temperature values.** It stands on the side, and if need be a little higher or lower, where the temperature line and its values leave the most room.

## 1.15.0 — 2026-12-13

- **New: rain triggers and conditions with a window, an amount and a chance of rain of your own.** The triggers **Rain expected** and **Rain no longer expected** and the conditions **Rain is expected** and **No rain is expected** take three options, all optional: how many hours to look ahead (1 to 48), how much an hour must bring (in mm, the amount of one hour as before) and the chance of rain that hour must have (in percent). With one of them set they judge the hourly forecast themselves instead of following the six hours of the rain sensor, again with every forecast run and as the hours pass — so one automation can react to rain in the next two hours and another to 2 mm or more that are likely within a day. Without the options they behave as before. Nothing more is read for it: the rain sensor tells the hours as the new attribute `hours_ahead`, which is left out of the recorder. Where a forecast run gives no chance of rain for an hour, that hour is judged by its amount alone. The options need the hourly forecast, like the sensor itself.
- **New: what your station measured today.** Five sensors tell the highest and the lowest temperature since local midnight (each with the time as the attribute `at`), the precipitation and the sunshine duration since midnight, and the strongest gust (with its time). They are kept from the 10-minute values that are read anyway — nothing more is read — and over a restart of Home Assistant, so the hour or two after midnight that the station file no longer holds are not lost. The precipitation comes from the precipitation station when one is chosen. Until the first measurement of the day they are unknown rather than zero; the two sums start anew at local midnight and tell Home Assistant so (`last_reset`), so the long-term statistics count each day once. Enabled by default, like the station's 10-minute values; a value your station does not measure leaves its sensor unknown.
- **New: warning triggers and the warning condition by type and level.** The triggers **Warning issued** and **Warning cleared** and the condition **A warning is in force** take two options, both optional: the types of warning that count (wind, snow and ice, thunderstorm, rain, flooding, forest fire, avalanches and the other MeteoAlarm types) and the level from which a warning counts (yellow, orange, red). So an automation can react to a wind warning from orange up and leave the yellow rain warning alone; it also fires when such a warning joins another one already in force, or when a warning is raised to the chosen level. Without the options they behave as before. They work for the further places as well.
- The warning level sensor tells the type of the most severe warning in force as the new attribute `type`; the *Warning active* sensor lists the highest level for each type in force as `active_types`. Nothing more is read for it.
- **A slow feed no longer holds up the start.** The weather station, the precipitation station, the pollen station, the official warnings, the radar and the optional Open-Meteo values are now read side by side, and the start waits at most eight seconds for them — an unreachable warnings feed alone could cost about 40 seconds before. A feed that has not answered by then goes on in the background: its entities are unavailable until it answers, and a feed that stays away is reported under Repairs as before. Nothing more is read than before.
- **New: the zero-degree level as sensors.** With the extended hourly values switched on, two more sensors tell the zero-degree level of the running hour and the lowest zero-degree level of the next 48 hours, with the hour it is reached as the attribute `at` — for a tour in the mountains, or to see how far down the snow may come. In metres above sea level, both disabled by default. Nothing more is read for them: the values come with the extended hourly values, and without that option the sensors do not exist.
- **New blueprint: rain protection for awnings.** When the radar shows rain reaching the forecast point within about 30 minutes, or rain there, it runs your own actions (retract the awning, close the roof window), and a second set of actions once it has been dry for a time you choose (30 minutes by default). A shower that returns in between starts the wait anew without retracting a second time; while the radar cannot be reached it does not count as dry. The blueprint moves nothing by itself, and the dry time lives in the blueprint — the integration got no new setting.
- **New blueprint: warning issued.** It uses the trigger **Warning issued** with the types and the level you choose and runs your own actions — a notification, say — with the type, the level and the validity of the warning as variables, plus a title and a message ready to send. Needs Home Assistant 2026.10 or newer.
- **Fixed: the blueprint *Strong wind: raise the blinds* could not be imported.** Its name held a colon that made the file invalid YAML. All blueprints are now loaded in the tests the way Home Assistant loads them.
- The mowing weather sensor now follows the rain gauge with every measurement, not only with the next look at the forecast.
- **Fixed: the time axis of the cards with a twelve-hour clock.** In English the hours under the hourly chart ran into each other ("10:00 AM01:00 PM"); the axis and the hourly cells now read "2 PM" there. With a 24-hour clock nothing changes.
- **Fixed: three layout slips of the cards with longer words.** In the daily list "Tomorrow" ran into the weather symbol, in the small forecast card "Rain chance 100 %" broke in the middle, and in the hourly chart the temperature line could cross the label of the rain scale. The weekday column now follows the longest word, the values stay together, and the label stands on the side where the line is further away.
- The integration is now also listed under the Marketplace categories for public warnings and for air quality and pollen, next to forecasts.

## 1.14.1 — 2026-12-11

- **No more deprecation warnings about the device info on Home Assistant 2026.12.** With the optional Open-Meteo values switched on, the log named three places in the integration that handled the device info the way Home Assistant no longer wants it from 2027.12 on. The device info is now built in one go, for current and for older Home Assistant alike. Nothing changes for the devices and entities.

## 1.14.0 — 2026-12-09

- **New: warnings for further places.** An entry can now name further places the official warnings are told for — where the holiday home stands, where relatives live, where you work — without setting up a forecast for them. On the entry, choose **Add a place for warnings**, then set the marker or search for a place or postal code. Each place gets a device of its own with the warning level and the *Warning active* sensor; the triggers **Warning issued** and **Warning cleared** and the condition **A warning is in force** take them as well. The place's menu moves or deletes it. See *Warnings for further places* in the README.
- **Nothing more is read for a place than the alerts that cover it.** The list of warnings is read for the whole country anyway; a place without a warning costs nothing, a warning that covers it about 45 KB once.
- Up to ten places per entry; they need the official warnings switched on for the entry. Nothing changes for entries without further places.

## 1.13.1 — 2026-12-08

- **Fixed: the radar was unavailable since the morning of 8 December.** MeteoSwiss names a radar frame after the way the composite was built, and since 8 December the frames are published with another code in their name than the one the integration asked for (`ul` instead of `vl`). The radar sensors, the radar picture and the radar layer of the cards stayed empty, and a notice under Repairs said the radar could not be reached. When the newest frames are not there under the expected name, the integration now reads the day's catalogue entry and fetches the frames under the names listed there; it remembers the code and follows the next change the same way.
- The catalogue entry (about 160 KB) is only read while frames are missing, and then at most every 14 minutes. On a normal day nothing more is read than before.

## 1.13.0 — 2026-12-05

- **New: the local forecast — corrected by your own outdoor sensor.** Name an outdoor temperature sensor of yours in Configure, and the integration learns how your place differs from the forecast point: every hour the mean of the sensor is compared with what the forecast said for that hour, and the mean difference is kept per hour of the day and for clear and cloudy skies. After two days it is added to the hourly forecast. New entities: the local forecast temperature (with the next 48 hours as an attribute), the local night minimum, tomorrow's local minimum and maximum, and **Frost tonight (local)** — the frost sensor for a garden that is colder than the forecast point.
- **New: how far the forecast was off.** Two diagnostic sensors score the forecast made 24 hours ahead against your sensor over the last 30 days: the mean absolute error as published, and with the local correction. A third shows the correction in force and what was learned by hour of the day.
- **Nothing is read or sent for it.** The comparison uses the forecast the integration already holds; what was learned is kept in Home Assistant's storage and starts anew with another sensor or forecast point. Only the temperature is corrected.
- **New: watched windows — a word when the forecast changes.** The action `swiss_meteo.watch_window` names a stretch of time you care about (a barbecue on Saturday from 17:00 to 22:00, a hike on Sunday). With every new run it is summed up again and compared with what you were last told; the new event entity **Forecast change** fires when rain is now expected or no longer expected, when clearly more or less rain is forecast, when the highest temperature moved by three kelvin, or when strong wind is now expected or no longer. A new sensor lists the watched windows with their current forecast, `swiss_meteo.unwatch_window` drops one, and a blueprint sends the notification. Needs the hourly forecast.
- Without an own sensor named, the local forecast adds nothing. Entries with the hourly forecast get two new entities for the watched windows: the event entity and the sensor (0 until you name a window).

## 1.12.0 — 2026-12-04

- **The forecast survives a restart.** The run in use is kept in Home Assistant's storage. After a restart, an update or a reload the weather entity and the forecast sensors show it at once, and nothing is read again until MeteoSwiss publishes the next run — a restart cost about a megabyte and some hundred requests before. If MeteoSwiss cannot be reached at the start, the kept run is shown as long as it is younger than twelve hours. The attribute `restored` of the forecast run sensor tells when that is the case. The file is written when Home Assistant stops and when the entry is unloaded, otherwise at most every six hours.
- **Another weather station: keep or rewrite the statistics.** Picking another weather station in Configure or Reconfigure now asks what becomes of the long-term statistics the sensors have from the station before: keep them, or rewrite the last 1 to 20 years from the hourly archive of the new station. The rewrite runs once in the background after the reload. See *Station history* in the README.
- **New: strongest gust of the coming 24 hours.** One more sensor next to today's and tomorrow's strongest gust: the strongest of the next 24 hours across midnight, with its hour as the attribute `at`. It works without the hourly forecast as well.

## 1.11.1 — 2026-11-30

- **The card updates itself.** The card file is now served so that the browser asks Home Assistant on every page load whether it has changed, and gets a short "not modified" until an update of the integration brings a new one. A new version of the card so arrives on its own, without a hard reload. The resource URL needs no `?v=…`; existing resource entries keep working.

## 1.11.0 — 2026-11-30

- **New: fog and low stratus at your station.** A new sensor tells whether your weather station sits in the fog or under low stratus (Hochnebel), and between which heights the grey ends. By day it compares the sunshine of your station with stations around and above it: grey here and at the neighbours, sun higher up, means low stratus with its top between the two. Fog is told by saturated air. With the triggers **Fog formed** and **Fog cleared** and the condition **Fog or low stratus**. It is an estimate from measurements, with stated limits — see *Fog and low stratus* in the README. The other stations are read only while yours is grey by day (a megabyte or two on such a day).
- **New: weather calendar.** The official warnings in force and announced, and the days of the forecast that are hot (30 °C or more), bring frost or heavy rain (20 mm or more), as calendar entries — for the calendar view and for automations (*Calendar event starts*). The entity is off by default; enable it under the device's entities.
- **New: mowing weather.** A yes/no sensor for March to October: the grass is dry (no rain measured in the last three hours) and two dry hours at 10 °C or more are left today between 10:00 and 20:00.
- **New: rain probability and strongest gust of the day.** Four sensors: the highest chance of rain today and tomorrow, and the strongest gust still to come today and tomorrow's strongest, with its hour. They work without the hourly forecast as well.

## 1.10.0 — 2026-11-30

- **Find your place under the name you know.** The place search in the setup and in Reconfigure now finds a place under its name in the other national languages and in English: *Genf*, *Ginevra* or *Geneva* for Genève, *Neuenburg* for Neuchâtel, *Morat* for Murten, *Coira* for Chur, *Sitten* for Sion and about fifty more. Accents are optional (*Geneve*, *Zurich*, *Zuerich*), and Sankt, Saint, San and Santa are read as the list writes them (*Sankt Gallen*, *Saint-Imier*). The place of exactly the typed name is now listed first (Bern before Bernex).

## 1.9.1 — 2026-11-30

- **Quality scale: Platinum.** The whole integration is now typed and passes mypy in strict mode; a new *Types* workflow checks that on every push. That closes *strict-typing*, the last open rule, and the manifest declares the **platinum** tier. Nothing changes for entities, their ids, history or configuration.
- On Home Assistant 2026.10 and newer the dialogs and actions are validated with probatio, the library Home Assistant itself has moved to; older versions keep using voluptuous.

## 1.9.0 — 2026-11-24

- **New card: Switzerland.** The whole country on the swisstopo relief with layers to switch between: the forecast of 19 places for nine days, every official warning in force or announced as a coloured area with its details on a tap, and the radar of the last hour as a loop. No extra entries are needed for the places. Zoom with the buttons, two fingers or Ctrl and the mouse wheel; the card fits on one screen. Add it as *Swiss Meteo – Switzerland* (`custom:swiss-meteo-switzerland-card`).
- **Avalanches, alerts, forest fire, flood and drought on the same card.** More layers appear by themselves when the integration behind them is set up: the avalanche danger of every region with [Swiss Avalanche Bulletin](https://github.com/prusuino/ha_swiss_avalanche_bulletin), and the alerts of the authorities as points with [Swiss Public Alerts](https://github.com/prusuino/ha_swiss_public_alerts), and from its version 1.9.0 on also the danger of forest fire, flood and drought of every region. Nothing is read twice: the card shows what those integrations already hold. Without them the card has its three layers.
- **New card: climate stripes.** One stripe per year since your station started, blue for colder and red for warmer years than the reference mean (1961–1990 where the station covers it); tap a stripe for the year and its mean. Below it the running month against its normal. Add it as *Swiss Meteo – climate* (`custom:swiss-meteo-climate-card`).
- **Your station's climate.** Nine new sensors from the station's archive: the normal temperature of the day (1991–2020), yesterday's mean and how far it was from normal, the record high and low of the calendar day with their years, the dates of the season's first frost and first snow, and the running month's temperature and precipitation against the normal. The archive is read once (about 1.7 MB) and kept as a small table.
- **Everyday sensors.** Four new yes/no sensors from the hourly forecast: *Laundry Weather* (four dry hours in a row today), *Frozen Windscreen Tomorrow Morning* (1 °C or below between 04:00 and 08:00), *Cool Night After Hot Day* and *Watering Needed*. Each shows its thresholds and figures as attributes.
- **Feels like and pressure trend.** Two new station sensors: the apparent temperature for the whole year (Steadman), and the change of the pressure over three hours with its tendency.
- The Switzerland card reads only while it is open: about 0.65 MB for the forecast at most every three hours, the radar frames of the last hour for the radar layer, nothing extra for the warnings. It all counts in the traffic sensor.
- After the update reload the browser once so that the new card file is used.

## 1.8.4 — 2026-11-24

- **Diagnostics without values.** The diagnostics download no longer contains measured or forecast values, only whether each parameter was read and when. MeteoSwiss publishes the same figures for every station and forecast point, so a few values with their timestamp could name the station or the place although its name and coordinates were redacted. The distance to the nearest rain and the time until it arrives are left out as well. If you posted a diagnostics file publicly, consider removing it.

## 1.8.3 — 2026-11-23

- **Fixed: the triggers stayed silent for what began during an outage.** While MeteoSwiss cannot be reached the entities are unavailable, and Home Assistant ignores every change out of "unavailable". A warning that came into force, rain or frost that became expected, or strong wind that was forecast in that time switched its sensor from unavailable straight to on, and the trigger did not fire. All eleven triggers now compare with the state before the outage: something new fires, something that was already on does not fire a second time, and the "cleared" and "stopped" triggers fire only when the sensor was on before. *New forecast* fires after an outage when the run differs from the one before it.

## 1.8.2 — 2026-11-22

- **The traffic sensor keeps counting over a restart.** "Today" meant since midnight or since the last restart of Home Assistant, whichever was later, so the figure was too low on a day with a restart. The count is now stored with the remembered file positions (written at most every quarter of an hour, and when Home Assistant stops) and continued after a restart; at midnight it starts at zero as before.
- **README:** the snow stations of the SLF (snow depth, new snow, snow temperatures) are part of the sister integration Swiss Avalanche Bulletin; the list of related integrations now says so.

## 1.8.1 — 2026-11-22

- **The warnings no longer cost gigabytes.** The warnings were read from MeteoAlarm's full JSON feed every ten minutes. That feed carries every alert in five languages with its polygon: 21 MB on a day with many warnings, sent uncompressed, about 3 GB a day, and the traffic sensor did not count it. The list of alerts in force is now read from MeteoAlarm's Atom feed (1.7 MB on the same day), only when its length changed and at least once an hour; the few alerts that cover your point are then read in full, once, for the texts and the level. The warnings shown are the same: both ways were compared for twenty places across Switzerland in four languages.
- **The traffic sensor counts every feed.** Until now it showed what the forecast, the radar and a history import transferred. The station, the rain gauge, the pollen station, the warnings and Open-Meteo are counted now as well. It still starts at zero after a restart of Home Assistant.
- **The forecast is read at the place it stood last time.** Until now every model run was searched for from scratch: about 2.5 MB for the hourly forecast and another 7 MB for the extended values, every hour, which is about 230 MB a day with both switched on (the README said "a few megabytes a day"). The integration now remembers where your point stands in each file, also over a restart, and reads the rows of the large files one block at a time with a window of 1 KB instead of 4 to 12 KB. Measured: 0.4 MB per run for the hourly forecast and another 0.8 MB for the extended values, about 30 MB a day with both. The values read are the same; both ways were compared on the live files for four places.
- **Honest figures.** The README and the setup dialog now state what was measured, including 8 to 45 MB a day for the radar. The README also names MeteoAlarm as the one source besides the federal platform that is on by default, and counts six cards and the blueprints correctly.
- **Days say more without the hourly forecast.** With the hourly forecast switched off, a day showed temperature and rain amount only. It now also has the rain probability, wind, gusts and sunshine: four series are read for this, as often as the daily values (well under 2 MB a day).
- **Small files come compressed.** Station, rain gauge and pollen files are requested compressed (a station file is 4 KB instead of 16 KB).
- **Repairs notices for warnings and radar.** A warning feed that cannot be read for an hour, or radar frames that stay away for half an hour, now raise a notice under *Settings → Repairs*, as the forecast, the stations, pollen and Open-Meteo already did. It disappears with the next successful read.
- **Diagnostics without your stations.** The download already left out the coordinates and the place name. The abbreviations and names of the weather, precipitation and pollen stations and the altitude of the forecast point are redacted now too, since they give the area away just as well.
- **Fixed: radar and history import with files that do not exist yet.** The open-data host answers 403, not 404, for a file that does not exist. The radar took that for a failure instead of reading the frame before the newest one (after a restart its entities could stay unavailable for five minutes), and a history import stopped at a decade for which the station has no file.
- **Fixed: a slow server during a history import.** A request that timed out while importing the station history ended the action with an unexpected error instead of the translated "could not be read" message.
- **For contributors:** a lint workflow (ruff) and a weekly smoke test that reads every source once with the integration's own readers (`scripts/smoke_test.py`), so that a change at MeteoSwiss, MeteoAlarm or Open-Meteo is noticed before a user reports it.

## 1.8.0 — 2026-11-21

- **Quality scale: Gold.** Entity names, icons and error messages now come from Home Assistant's translation files instead of the integration's own code, in German, English, French and Italian. Entity ids, unique ids and history stay as they are, and the names read as before.
- **Icons come from the icon file.** They look as before, and the warning level still shows the outlined icon while no warning is in force. The entities no longer carry an `icon` state attribute; a template or card that read it gets nothing now. An icon you set for an entity yourself stays.
- **Translated errors.** When the station history cannot be imported, the error the action shows is translated like the other action errors; the errors of a failed read carry a translation as well.
- **README: troubleshooting.** A new section lists what to check when a sensor is unknown, unavailable or missing.

## 1.7.1 — 2026-11-19

- The Home Assistant Marketplace lists the integration under *Weather & alerts → Forecasts*. The repository is marked as made for Switzerland. Nothing changes in how the integration works.

## 1.7.0 — 2026-11-12

- **New: optional precipitation station.** Besides its weather stations, MeteoSwiss runs about 140 automatic rain gauges at other places, so in some regions a gauge is closer than the next weather station. The setup, Reconfigure and the Configure dialog now offer a fourth choice, **Precipitation station**: with a gauge chosen, the measured precipitation comes from it, while temperature, wind, pressure and all other values still come from the weather station. The precipitation sensor keeps its entity id and names the gauge in its `station` and `station_name` attributes; the weather entity names it as `precipitation_station`.
- **Nothing changes unless you choose one.** Existing entries keep the precipitation of their weather station. In a new setup a gauge is suggested only when it is nearer than the nearest weather station; "–" keeps the weather station's value.
- **Station history follows the choice.** With a precipitation station, *Import station history* builds the precipitation total from the archive of that gauge; an entry with a precipitation station alone can import it too.
- **Repair notice and diagnostics for the new part.** When the gauge could not be read for an hour a notice appears under Settings → Repairs; the diagnostics download lists the state of the precipitation read.
- **Fixed: forecast for points that are not a postal code.** The forecast files list their points in more than one order and the reader knew only one of them. With a forecast point that is a station or a mountain spot, values could be missing — the precipitation amounts most of all — and in the worst case the setup did not finish while requests kept going to the open-data server. The reader now recognises the order of each file, reads a file of daily values whole when a point is listed out of order, and no longer loses the last day of the daily temperatures for the last points of the list. Forecast points that are a postal code were read correctly.
- **One read of a file has a request budget.** Whatever a file looks like, a read ends after a fixed number of requests and the parameter is reported as not read, instead of asking the server again and again.

## 1.6.0 — 2026-11-11

- **New: optional air quality, UV index and pollen forecast from Open-Meteo.** MeteoSwiss publishes none of the three as open data for a point. A new switch in the setup and in the Configure dialog — **off by default** — adds them from the free Open-Meteo air quality API: the European Air Quality Index with its band in words, PM10, PM2.5, nitrogen dioxide, ozone, the UV index with today's maximum, and a four-day pollen forecast for alder, birch, grass, mugwort, olive and ragweed. The values are modelled (Copernicus CAMS, about 11 km), not measured and **not official MeteoSwiss data**; they sit on a device of their own and every sensor says so in its attribution. The measured MeteoSwiss pollen sensors are unchanged.
- **What the option sends.** One request an hour to Open-Meteo with the coordinates of the forecast point, rounded to two decimals. With the switch off, no request leaves for Open-Meteo. Switching it off again removes the device and its sensors.
- **Repair notice and diagnostics for the new part.** When Open-Meteo could not be read for six hours in a row a notice appears under Settings → Repairs; the diagnostics download lists the state of the Open-Meteo read.
- **Parallel updates declared.** All entity platforms set `PARALLEL_UPDATES = 0` (the coordinators do the reading), which closes the *parallel-updates* rule of the quality scale.
- **User-Agent follows the release.** The version in the request header is read from the manifest instead of being a fixed string.
- **Fixed: tomorrow's mean temperature showed today's.** `sensor.swiss_meteo_<id>_tomorrow_mean` and its `hours_in_forecast` attribute were worked out for the running day. They now cover tomorrow.
- **Silver on the quality scale.** The tests now cover 99 % of the integration — forecast, station, pollen, warnings, radar, history import, every entity platform, the actions, triggers and conditions, the config and options flow — and answer from memory, without network access. That closes the *test-coverage* rule, the last one open for Silver; the manifest declares **silver** and the test workflow fails when the coverage drops below 95 %.

## 1.5.4 — 2026-11-09

- **Listed in the Marketplace default catalog.** The README now leads with the Marketplace/HACS search and keeps the custom-repository steps as a fallback, as suggested by @frenck in the HACS review (hacs/default #13678).

## 1.5.3 — 2026-11-09

- **Card hardening.** Condition and basemap lookups match own table keys only, so an unexpected state or option can no longer break the card. Follow-up to the HACS review of Swiss Lottery by @frenck.

## 1.5.2 — 2026-11-09

- **Version on the service card.** The integration's version now appears on its service card under Settings → Devices & services, where the entities are listed.

## 1.5.1 — 2026-11-08

- **Maintenance.** The integration now keeps its per-entry data in the config entry's runtime data, as the Home Assistant quality scale asks, and declares the **bronze** tier in its manifest. The README gained a removal section. A test suite (parsers, forecast helpers, config flow) runs on every push. No change to entities or configuration.

## 1.5.0 — 2026-11-08

- **New: repair notices.** A notice under **Settings → Repairs** when the forecast could not be read for three refreshes in a row, when the weather station's values could not be read for an hour (the station may have been discontinued: pick another in *Configure*), and when the pollen station's values could not be read. Each clears itself with the next successful read. In all four languages.
- **New: reconfigure an entry in place.** The entry's menu under **Settings → Devices & services** now offers *Reconfigure*: move the marker or search for another place or postal code, then pick the forecast point, the weather station and the pollen station around it, as in the setup. The entry keeps its entities, their ids and history; the title follows the new point. The hourly forecast, extended values, warnings and radar switches stay as set in *Configure*. A change to a point another entry already uses is refused.

## 1.4.0 — 2026-11-08

- Radar nowcast from the MeteoSwiss precipitation composite (PRECIP, every 5 minutes, 29 KB per frame, read without an HDF5 library): rain rate at the point, distance to the nearest rain, estimated minutes until rain arrives from the motion of the rain field; binary sensors "Raining" and "Rain approaching"; triggers "Rain approaching", "Rain started", "Rain stopped"; conditions "It is raining", "It is not raining", "Rain is approaching"; radar chip on the main card; option to switch the radar off.
- Radar card `custom:swiss-meteo-radar-card`: the last two hours of radar frames around the place as a loop, plus up to an hour extrapolated along the measured motion (estimate), on the swisstopo national map (grey or colour, or none with the Swiss border and lakes drawn instead), distance rings, marker, zoom from 200 km down to 25 km, play/pause and slider. Image entity `image.<id>_radar` with the newest frame. The integration keeps two hours of 200 × 200 km crops and renders the PNGs itself.
- "Strong wind expected" binary sensor with a gust threshold (Configure dialog, 60 km/h by default), triggers "Strong wind expected" / "no longer expected" and condition "Strong wind is expected".
- Action `swiss_meteo.best_window`: the driest, sunniest or calmest window of a given length within the coming hours, with a response.
- Blueprints "Strong wind: raise the blinds", "Laundry window" and "Pause the irrigation when rain is coming".

## 1.3.1 — 2026-11-08

- README: screenshots of every card (main card in the three colour schemes, forecast, daily list, map, sky, compact sizes).
- Place search: when the typed postal code has no forecast point (3000 Bern, 8000 Zürich), the nearest postal codes of the area are offered; places are listed before stations.

## 1.3.0 — 2026-11-08

First public release.

- Weather entity for one forecast point (postal-code centre, weather station or mountain point) from the MeteoSwiss local forecast: nine-day daily forecast with high, low, precipitation and its 10–90 % range, chance of rain, wind and gusts; hourly forecast for the coming 200+ hours with temperature and its range, precipitation and its range, chance of rain, wind, gusts, bearing, cloud cover, global radiation, sunshine, zero-degree level and the symbol code. Condition from the MeteoSwiss symbol, day/night aware.
- Current values from a SwissMetNet station (10-minute file): temperature, dew point, humidity, pressure, wind, gusts, direction, precipitation, sunshine, radiation, and more as disabled sensors.
- Today's and tomorrow's high, low and precipitation as sensors; diagnostics for the forecast run, the station time and the data traffic.
- The forecast files (30–34 MB each) are read with HTTP range requests — about 40 KB per parameter where the rows are grouped by point, about 1.7 MB for the temperature file where they are grouped by hour — so the hourly forecast costs about 2 MB per run.
- Setup from a location: the nearest forecast points and stations are offered with their distance. Options: hourly forecast, extended values, station.
- Dashboard card `custom:swiss-meteo-card` with Meteocons icons: current conditions, hourly chart with the uncertainty bands, nine-day strip; visual editor.
- The main card in the Swiss Meteo palette by default (`theme: meteo`, or `ha`). Four cards in the look of the MeteoSwiss website: `custom:swiss-meteo-forecast-card` (the drop-in for the `weather-forecast` card, daily or hourly), `custom:swiss-meteo-daily-card` (nine-day list with low/high boxes, precipitation range, wind and sunshine toggles; Swiss Meteo or Home Assistant palette) and `custom:swiss-meteo-map-card` (Switzerland with a forecast pill per configured place; outline from Natural Earth). `custom:swiss-meteo-sky-card`: the banner look — glass panel on the blue sky, days or hours. The main, forecast and sky cards take a `size` (small, normal, large, xl); every card takes `theme` (Swiss Meteo palette, Home Assistant theme, or the deep-blue glass look) and `animated: false` for still icons.
- The weather entity carries the point's name, coordinates and elevation as attributes; the daily forecast carries the sunshine hours.
- Derived sensors: daily mean temperature, heating degree days (SIA 381/3, 12/20), global radiation and sunshine sums for today and tomorrow, precipitation of the next 24 hours, next rain. Binary sensors "Rain expected" (next six hours) and "Frost tonight".
- Automation editor entries: triggers "Rain expected", "Rain no longer expected", "Frost expected tonight", "New forecast run" (Home Assistant 2026.10+), conditions "Rain is expected", "No rain is expected", "Frost is expected tonight" (2026.11+). Blueprints "Rain is coming" and "Frost tonight".
- Action `swiss_meteo.import_history`: the station's archive (hourly since 1980, daily since the station's start) into the long-term statistics — mean/min/max of the station sensors, totals of precipitation, sunshine, evaporation and heating degree days as separate statistics.
- Official warnings (MeteoSwiss via MeteoAlarm): warning-level sensor (none, yellow, orange, red) with the warnings in force and announced as attributes, "Warning active" binary sensor, triggers "Warning issued" / "Warning cleared", condition "A warning is in force", warning banners on the main, forecast and sky cards. The alerts' polygons are matched to the forecast point locally.
- Setup by place name or postal code as an alternative to the map marker.
- Pollen: the hourly concentrations of birch, grasses, alder, hazel, beech, ash and oak from the chosen MeteoSwiss pollen station, with the day's mean and the MeteoSwiss load classes; an overall load-class sensor, shown as a chip on the main card.
- Brand icon and logo.
- German, English, French and Italian.
