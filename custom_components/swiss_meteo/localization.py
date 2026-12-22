"""Device texts (name, manufacturer, model) and the calendar's entries in
German, French, Italian and English, keyed by the instance language, with
English as the fallback. They carry the place, the stations or a value,
so they are put together here; entity names, icons and every other text are in the
translation files."""
from __future__ import annotations

from homeassistant.core import HomeAssistant

SUPPORTED_LANGUAGES = ("de", "en", "fr", "it")

STRINGS: dict[str, dict[str, str]] = {
    "device_name": {
        "de": "Wetter {place}",
        "en": "Weather {place}",
        "fr": "Météo {place}",
        "it": "Meteo {place}",
    },
    "manufacturer": {
        "de": "Bundesamt für Meteorologie und Klimatologie MeteoSchweiz",
        "en": "Federal Office of Meteorology and Climatology MeteoSwiss",
        "fr": "Office fédéral de météorologie et de climatologie MétéoSuisse",
        "it": "Ufficio federale di meteorologia e climatologia MeteoSvizzera",
    },
    "model": {
        "de": "Lokalprognose + Station {station} (Open Data)",
        "en": "Local forecast + station {station} (Open Data)",
        "fr": "Prévision locale + station {station} (Open Data)",
        "it": "Previsione locale + stazione {station} (Open Data)",
    },
    "model_no_station": {
        "de": "Lokalprognose (Open Data)",
        "en": "Local forecast (Open Data)",
        "fr": "Prévision locale (Open Data)",
        "it": "Previsione locale (Open Data)",
    },
    "device_name_open_meteo": {
        "de": "Open-Meteo {place}",
        "en": "Open-Meteo {place}",
        "fr": "Open-Meteo {place}",
        "it": "Open-Meteo {place}",
    },
    "model_open_meteo": {
        "de": "Luftqualität, UV-Index, Pollenprognose (CAMS-Modell, nicht amtlich)",
        "en": "Air quality, UV index, pollen forecast (CAMS model, not official)",
        "fr": "Qualité de l'air, indice UV, prévision pollinique (modèle CAMS, non officiel)",
        "it": "Qualità dell'aria, indice UV, previsione pollini (modello CAMS, non ufficiale)",
    },
    "device_name_place": {
        "de": "Warnungen {place}",
        "en": "Warnings {place}",
        "fr": "Alertes {place}",
        "it": "Allerte {place}",
    },
    "model_place": {
        "de": "Amtliche Warnungen für einen weiteren Ort (MeteoAlarm)",
        "en": "Official warnings for a further place (MeteoAlarm)",
        "fr": "Alertes officielles pour un autre lieu (MeteoAlarm)",
        "it": "Allerte ufficiali per un altro luogo (MeteoAlarm)",
    },
    "device_name_room": {
        "de": "Lüften {room}",
        "en": "Airing {room}",
        "fr": "Aération {room}",
        "it": "Aerazione {room}",
    },
    "model_room": {
        "de": "Raumluft gegen Aussenluft der Wetterstation",
        "en": "Room air against the outdoor air of the weather station",
        "fr": "Air de la pièce comparé à l'air extérieur de la station météo",
        "it": "Aria del locale rispetto all'aria esterna della stazione meteo",
    },
    "device_name_person": {
        "de": "Wetter bei {person}",
        "en": "Weather with {person}",
        "fr": "Météo auprès de {person}",
        "it": "Meteo presso {person}",
    },
    "model_person": {
        "de": "Regenradar und amtliche Warnungen am Aufenthaltsort",
        "en": "Rain radar and official warnings where the person is",
        "fr": "Radar de pluie et alertes officielles là où se trouve la personne",
        "it": "Radar della pioggia e allerte ufficiali dove si trova la persona",
    },
    "model_precip": {
        "de": "{station}, Niederschlag {precip}",
        "en": "{station}, precipitation {precip}",
        "fr": "{station}, précipitations {precip}",
        "it": "{station}, precipitazioni {precip}",
    },
    "calendar_hot_day": {
        "de": "Hitzetag: {value} °C",
        "en": "Hot day: {value} °C",
        "fr": "Journée tropicale : {value} °C",
        "it": "Giornata tropicale: {value} °C",
    },
    "calendar_frost": {
        "de": "Frost: {value} °C",
        "en": "Frost: {value} °C",
        "fr": "Gel : {value} °C",
        "it": "Gelo: {value} °C",
    },
    "calendar_heavy_rain": {
        "de": "Starker Regen: {value} mm",
        "en": "Heavy rain: {value} mm",
        "fr": "Fortes pluies : {value} mm",
        "it": "Forti piogge: {value} mm",
    },
    "calendar_source": {
        "de": "Aus der Lokalprognose von MeteoSchweiz.",
        "en": "From the MeteoSwiss local forecast.",
        "fr": "D'après la prévision locale de MétéoSuisse.",
        "it": "Dalla previsione locale di MeteoSvizzera.",
    },
    "model_pollen": {
        "de": "{station}, Pollen {pollen}",
        "en": "{station}, pollen {pollen}",
        "fr": "{station}, pollen {pollen}",
        "it": "{station}, pollini {pollen}",
    },
}


def get_language(hass: HomeAssistant) -> str:
    lang = (hass.config.language or "en").split("-")[0].lower()
    return lang if lang in SUPPORTED_LANGUAGES else "en"


def t(key: str, hass: HomeAssistant, **kwargs: object) -> str:
    """A localized string, formatted with the keyword arguments."""
    lang = get_language(hass)
    template = STRINGS.get(key, {}).get(lang) or STRINGS.get(key, {}).get("en") or key
    return template.format(**kwargs) if kwargs else template
