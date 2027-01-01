/*
 * Swiss Meteo card for Home Assistant.
 *
 * The MeteoSwiss forecast of a place as one card: the current conditions
 * (station values when a station is configured), an hourly chart with the
 * temperature line, its uncertainty band, precipitation bars with their
 * 10-90 % range and the symbols, and the nine-day strip. Everything comes
 * from the integration's weather entity and its forecast subscriptions.
 *
 * Three more cards share this file: swiss-meteo-forecast-card (the drop-in
 * for the weather-forecast card), swiss-meteo-daily-card (the nine-day list
 * in the look of the MeteoSwiss local forecast page) and swiss-meteo-map-card
 * (Switzerland with a pill per configured place). The outline and the lakes
 * of the map are from Natural Earth (public domain). swiss-meteo-switzerland-card
 * shows the whole country on the swisstopo relief: forecast, warnings, radar;
 * swiss-meteo-climate-card the station's climate stripes and the running month;
 * swiss-meteo-rain-card the next hour from the radar; swiss-meteo-sun-card the
 * nearest places with sun. The dashboard strategy "swiss-meteo" at the end puts
 * them together to a page.
 *
 * Icons: Meteocons by Bas Milius (MIT), bundled under /swiss_meteo_files/icons/.
 * Served by the integration at /swiss_meteo_files/swiss-meteo-card.js.
 */

const CARD_VERSION = "1.24.0";
const ICON_BASE = "/swiss_meteo_files/icons/";

const LABELS = {
  humidity: { de: "Feuchte", en: "Humidity", fr: "Humidité", it: "Umidità" },
  wind: { de: "Wind", en: "Wind", fr: "Vent", it: "Vento" },
  gust: { de: "Böen", en: "Gusts", fr: "Rafales", it: "Raffiche" },
  pressure: { de: "Druck", en: "Pressure", fr: "Pression", it: "Pressione" },
  dew_point: { de: "Taupunkt", en: "Dew point", fr: "Point de rosée", it: "Punto di rugiada" },
  rain_prob: { de: "Regenrisiko", en: "Rain chance", fr: "Risque pluie", it: "Rischio pioggia" },
  zero_degree: { de: "Nullgradgrenze", en: "Zero-degree level", fr: "Isotherme 0 °C", it: "Isoterma 0 °C" },
  station: { de: "Station", en: "Station", fr: "Station", it: "Stazione" },
  forecast: { de: "Prognose", en: "Forecast", fr: "Prévision", it: "Previsione" },
  today: { de: "Heute", en: "Today", fr: "Aujourd'hui", it: "Oggi" },
  tomorrow: { de: "Morgen", en: "Tomorrow", fr: "Demain", it: "Domani" },
  source: { de: "Quelle: MeteoSchweiz, Lauf", en: "Source: MeteoSwiss, run", fr: "Source : MétéoSuisse, cycle", it: "Fonte: MeteoSvizzera, ciclo" },
  unavailable: { de: "Keine Daten", en: "No data", fr: "Pas de données", it: "Nessun dato" },
  hours: { de: "Stunden", en: "hours", fr: "heures", it: "ore" },
  pollen: { de: "Pollen", en: "Pollen", fr: "Pollens", it: "Pollini" },
  warning: { de: "Warnung", en: "Warning", fr: "Alerte", it: "Allerta" },
  radar: { de: "Radar", en: "Radar", fr: "Radar", it: "Radar" },
  rain_now: { de: "Regen jetzt", en: "Raining now", fr: "Il pleut", it: "Piove ora" },
  rain_in: { de: "Regen in ~{n} min", en: "Rain in ~{n} min", fr: "Pluie dans ~{n} min", it: "Pioggia tra ~{n} min" },
  dry_near: { de: "trocken, Regen in {km} km", en: "dry, rain {km} km away", fr: "sec, pluie à {km} km", it: "asciutto, pioggia a {km} km" },
  dry: { de: "trocken, kein Regen im Umkreis", en: "dry, no rain within 60 km", fr: "sec, pas de pluie à 60 km", it: "asciutto, nessuna pioggia entro 60 km" },
  estimate: { de: "Schätzung", en: "estimate", fr: "estimation", it: "stima" },
  radar_source_web: { de: "Radar: MeteoSchweiz · Vorhersage: MeteoSchweiz-Website (INCA), keine offenen Daten", en: "Radar: MeteoSwiss · forecast: MeteoSwiss website (INCA), not open data", fr: "Radar : MétéoSuisse · prévision : site de MétéoSuisse (INCA), pas de données ouvertes", it: "Radar: MeteoSvizzera · previsione: sito di MeteoSvizzera (INCA), non dati aperti" },
  radar_forecast: { de: "Prognose", en: "forecast", fr: "prévision", it: "previsione" },
  type_snow: { de: "Schnee", en: "Snow", fr: "Neige", it: "Neve" },
  type_snowrain: { de: "Schneeregen", en: "Sleet", fr: "Pluie et neige", it: "Pioggia mista a neve" },
  type_freezingrain: { de: "Eisregen", en: "Freezing rain", fr: "Pluie verglaçante", it: "Pioggia gelata" },
  lightning: { de: "Blitz", en: "Lightning", fr: "Éclair", it: "Fulmine" },
  radar_now: { de: "Jetzt", en: "Now", fr: "Maintenant", it: "Adesso" },
  radar_newest: { de: "Radarbild", en: "Radar image", fr: "Image radar", it: "Immagine radar" },
  radar_off: { de: "Radar ist für diesen Eintrag ausgeschaltet", en: "Radar is switched off for this entry", fr: "Le radar est désactivé pour cette entrée", it: "Il radar è disattivato per questa voce" },
  radar_source: { de: "Radar: MeteoSchweiz · Vorhersage = Schätzung aus der Zugrichtung", en: "Radar: MeteoSwiss · forecast = estimate from the motion", fr: "Radar : MétéoSuisse · prévision = estimation d'après le déplacement", it: "Radar: MeteoSvizzera · previsione = stima dal movimento" },
  from: { de: "ab", en: "from", fr: "dès", it: "da" },
  until: { de: "bis", en: "until", fr: "jusqu'à", it: "fino a" },
  warn_peak: { de: "Stärkste Phase", en: "Peak", fr: "Pic", it: "Fase più intensa" },
  warn_gust_here: { de: "am Ort Böen bis", en: "gusts here up to", fr: "rafales ici jusqu'à", it: "raffiche qui fino a" },
  level_none: { de: "keine", en: "none", fr: "aucun", it: "nessuno" },
  level_low: { de: "schwach", en: "low", fr: "faible", it: "debole" },
  level_moderate: { de: "mässig", en: "moderate", fr: "modéré", it: "moderato" },
  level_high: { de: "stark", en: "high", fr: "fort", it: "forte" },
  level_very_high: { de: "sehr stark", en: "very high", fr: "très fort", it: "molto forte" },
  birch: { de: "Birke", en: "birch", fr: "bouleau", it: "betulla" },
  grasses: { de: "Gräser", en: "grasses", fr: "graminées", it: "graminacee" },
  alder: { de: "Erle", en: "alder", fr: "aulne", it: "ontano" },
  hazel: { de: "Hasel", en: "hazel", fr: "noisetier", it: "nocciolo" },
  beech: { de: "Buche", en: "beech", fr: "hêtre", it: "faggio" },
  ash: { de: "Esche", en: "ash", fr: "frêne", it: "frassino" },
  oak: { de: "Eiche", en: "oak", fr: "chêne", it: "quercia" },
};

const EDITOR_LABELS = {
  show_summary: { de: "Heute und morgen in einem Satz", en: "Today and tomorrow in a sentence", fr: "Aujourd'hui et demain en une phrase", it: "Oggi e domani in una frase" },
  entity: { de: "Wetter-Entität", en: "Weather entity", fr: "Entité météo", it: "Entità meteo" },
  title: { de: "Titel (optional)", en: "Title (optional)", fr: "Titre (facultatif)", it: "Titolo (facoltativo)" },
  hours: { de: "Stunden im Verlauf", en: "Hours in the chart", fr: "Heures dans le graphique", it: "Ore nel grafico" },
  days: { de: "Tage", en: "Days", fr: "Jours", it: "Giorni" },
  show_current: { de: "Aktuelle Werte anzeigen", en: "Show current values", fr: "Afficher les valeurs actuelles", it: "Mostra valori attuali" },
  show_hourly: { de: "Stundenverlauf anzeigen", en: "Show hourly chart", fr: "Afficher le graphique horaire", it: "Mostra grafico orario" },
  show_daily: { de: "Tagesprognose anzeigen", en: "Show daily forecast", fr: "Afficher la prévision journalière", it: "Mostra previsione giornaliera" },
  theme: { de: "Farbwelt", en: "Colour scheme", fr: "Palette", it: "Palette" },
  animated: { de: "Animierte Symbole", en: "Animated icons", fr: "Icônes animées", it: "Icone animate" },
  size: { de: "Grösse (Symbole und Schrift)", en: "Size (icons and text)", fr: "Taille (icônes et texte)", it: "Dimensione (icone e testo)" },
  show_pollen: { de: "Pollen anzeigen", en: "Show pollen", fr: "Afficher les pollens", it: "Mostra pollini" },
  show_radar: { de: "Radar-Chip anzeigen", en: "Show radar chip", fr: "Afficher la puce radar", it: "Mostra chip radar" },
  show_warnings: { de: "Warnbanner anzeigen (nur wenn Warnungen vorliegen)", en: "Show warning banner (only while warnings exist)", fr: "Afficher le bandeau d'alerte (seulement s'il y a des alertes)", it: "Mostra banner allerte (solo se ci sono allerte)" },
  pollen_entity: { de: "Pollen-Sensor (leer lassen = automatisch der des Eintrags)", en: "Pollen sensor (leave empty = the entry's own, automatically)", fr: "Capteur de pollens (vide = celui de l'entrée, automatiquement)", it: "Sensore pollini (vuoto = quello della voce, automaticamente)" },
};

// MeteoSwiss symbol code -> Meteocons icon. "{dn}" becomes "day" or "night";
// the day codes 1-42 and the night codes 101-142 share one table because a
// night code has the same picture as its day counterpart, drawn at night.
const SYMBOL_ICONS = {
  1: "clear-{dn}", 2: "partly-cloudy-{dn}", 3: "partly-cloudy-{dn}", 4: "overcast-{dn}", 5: "overcast",
  6: "partly-cloudy-{dn}-rain", 7: "partly-cloudy-{dn}-sleet", 8: "partly-cloudy-{dn}-snow",
  9: "overcast-{dn}-rain", 10: "overcast-{dn}-sleet", 11: "overcast-{dn}-snow",
  12: "thunderstorms-{dn}", 13: "thunderstorms-{dn}-rain", 14: "overcast-drizzle", 15: "overcast-sleet",
  16: "overcast-snow", 17: "rain", 18: "sleet", 19: "snow", 20: "extreme-rain", 21: "sleet", 22: "extreme-snow",
  23: "thunderstorms-rain", 24: "thunderstorms-rain", 25: "thunderstorms-extreme-rain", 26: "partly-cloudy-{dn}",
  27: "overcast", 28: "fog-{dn}", 29: "partly-cloudy-{dn}-rain", 30: "partly-cloudy-{dn}-snow",
  31: "partly-cloudy-{dn}-sleet", 32: "thunderstorms-{dn}-rain", 33: "overcast-{dn}-rain", 34: "overcast-{dn}-snow",
  35: "overcast", 36: "thunderstorms-{dn}", 37: "thunderstorms-{dn}-snow", 38: "thunderstorms-rain",
  39: "thunderstorms-snow", 40: "thunderstorms", 41: "thunderstorms", 42: "thunderstorms-snow",
};
const CONDITION_ICONS = {
  "clear-night": "clear-night", sunny: "clear-day", partlycloudy: "partly-cloudy-{dn}", cloudy: "overcast",
  fog: "fog-{dn}", rainy: "rain", pouring: "extreme-rain", snowy: "snow", "snowy-rainy": "sleet",
  lightning: "thunderstorms-{dn}", "lightning-rainy": "thunderstorms-{dn}-rain", hail: "hail", windy: "wind",
  "windy-variant": "wind", exceptional: "not-available",
};

const ASL = { de: "m ü. M.", en: "m a.s.l.", fr: "m s. m.", it: "m s.l.m." };

function lang(hass) {
  return ((hass && hass.language) || "en").split("-")[0];
}
function L(hass, key) {
  const l = lang(hass);
  return (LABELS[key] && (LABELS[key][l] || LABELS[key].en)) || key;
}
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function iconUrl(name, animated = true) {
  return ICON_BASE + (animated === false ? "static/" : "") + name + ".svg";
}
function iconFor(symbol, condition, night, animated = true) {
  const dn = night ? "night" : "day";
  let name = null;
  if (symbol != null) {
    const code = Number(symbol);
    name = SYMBOL_ICONS[code > 100 ? code - 100 : code];
    if (code > 100) night = true;
  }
  if (!name) name = Object.prototype.hasOwnProperty.call(CONDITION_ICONS, condition) ? CONDITION_ICONS[condition] : "not-available";
  return iconUrl(name.replace("{dn}", symbol != null && Number(symbol) > 100 ? "night" : dn), animated);
}
function fmt(value, digits = 0) {
  if (value == null || Number.isNaN(Number(value))) return "–";
  const v = Number(value);
  // no "-0" for what rounds to zero
  return (Number(v.toFixed(digits)) === 0 ? 0 : v).toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}
// Another entity of the same place: by the usual name, else (renamed ones)
// by the device and what the entity is.
function siblingEntity(hass, entity, key) {
  const m = /^weather\.(.+)$/.exec(entity || "");
  if (!m) return null;
  const id = `sensor.${m[1]}_${key}`;
  if (hass.states[id]) return id;
  const own = hass.entities && hass.entities[entity];
  if (!own || !own.device_id) return null;
  const hit = Object.values(hass.entities).find((e) => e.device_id === own.device_id && e.platform === "swiss_meteo" && e.translation_key === key && hass.states[e.entity_id]);
  return hit ? hit.entity_id : null;
}
// The look the small cards share.
const SMALL_CARD_CSS = `
      :host { display: block; }
      ha-card { display: block; overflow: hidden; background: #1c2733; color: #fff; padding: 12px 14px 10px;
        --sm-dim: #c3ccd6; --sm-panel: #2b3a4b; --sm-on: #4a5f75; --sm-rain: #5fb0f0; --sm-sun: #ffc83d; --sm-lake: #3d6fa5; --sm-edge: #1c2733; --sm-me: #ffffff; }
      ha-card.gl { background: linear-gradient(160deg, #16305e, #0a1630); --sm-dim: #b9c8e4; --sm-panel: rgba(30,60,115,0.55); --sm-on: rgba(90,169,255,0.35); --sm-rain: #7dc4ff; --sm-edge: #0c1b38; }
      ha-card.ha { background: var(--ha-card-background, var(--card-background-color)); color: var(--primary-text-color);
        --sm-dim: var(--secondary-text-color); --sm-panel: var(--secondary-background-color, rgba(128,128,128,0.12)); --sm-on: rgba(128,128,128,0.35); --sm-rain: var(--swiss-meteo-rain, #4a90d9); --sm-sun: #eda100; --sm-lake: #7fb0dd; --sm-edge: var(--card-background-color, #fff); --sm-me: var(--primary-text-color); }
      .title { font-size: 1.15em; font-weight: 600; margin-bottom: 8px; }
      .foot { margin-top: 8px; font-size: 0.8em; color: var(--sm-dim); }
`;
// The entry's pollen-level sensor: configured, or the one that belongs to
// the weather entity (weather.swiss_meteo_<id> -> sensor.swiss_meteo_<id>_pollen_level,
// a renamed one by its device).
function pollenEntity(hass, config) {
  if (config.pollen_entity) return config.pollen_entity;
  return siblingEntity(hass, config.entity, "pollen_level");
}
const TREE_POLLEN = new Set(["birch", "alder", "hazel", "beech", "ash", "oak"]);
// The entry's radar sensors, those that belong to the weather entity.
function radarEntity(hass, config, key) {
  return siblingEntity(hass, config.entity, `radar_${key}`);
}
// The entry's warning-level sensor: configured, or the one that belongs to
// the weather entity.
function warningEntity(hass, config) {
  if (config.warning_entity) return config.warning_entity;
  return siblingEntity(hass, config.entity, "warning_level");
}
// The warning banner rows of a card: one per warning in force or announced.
function warningRows(hass, config) {
  if (config.show_warnings === false) return "";
  const id = warningEntity(hass, config);
  const st = id ? hass.states[id] : null;
  if (!st || st.state === "unavailable" || st.state === "unknown") return "";
  const items = Array.isArray(st.attributes.warnings) ? st.attributes.warnings.slice(0, 3) : [];
  if (!items.length) return "";
  const l = lang(hass);
  const when = (w) => {
    const f = (iso) => new Date(iso).toLocaleString(l, { weekday: "short", hour: "2-digit", minute: "2-digit" });
    if (w.upcoming && w.onset) return `${L(hass, "from")} ${f(w.onset)}`;
    return w.expires ? `${L(hass, "until")} ${f(w.expires)}` : "";
  };
  const lvl = (w) => (["yellow", "orange", "red"].includes(w.level) ? w.level : "none");
  // Second line: when it is strongest in the warning region, and for wind
  // the strongest gust the forecast has for the place itself.
  const gustId = siblingEntity(hass, config.entity, "max_gust_next_24h");
  const gust = gustId ? hass.states[gustId] : null;
  const detail = (w) => {
    const bits = [];
    if (w.peak) bits.push(`${L(hass, "warn_peak")}: ${w.peak}`);
    const at = gust && gust.attributes.at ? new Date(gust.attributes.at) : null;
    const speed = gust ? Number(gust.state) : NaN;
    if (w.type === "wind" && at && Number.isFinite(speed) && (!w.expires || at <= new Date(w.expires))) {
      const hour = at.toLocaleString(l, { weekday: "short", hour: "2-digit", minute: "2-digit" });
      bits.push(`${L(hass, "warn_gust_here")} ${Math.round(speed)} ${gust.attributes.unit_of_measurement || "km/h"} (${hour})`);
    }
    return bits.length ? `<span class="wd">${esc(bits.join(" · "))}</span>` : "";
  };
  return `<div class="warns" data-entity="${esc(id)}">${items.map((w) => `<div class="warn ${lvl(w)}${w.upcoming ? " soon" : ""}"><span class="wl">${esc(L(hass, "warning"))}</span><span class="we">${esc(w.event)}</span><span class="wt">${esc(when(w))}</span>${detail(w)}</div>`).join("")}</div>`;
}
const WARN_CSS = `
      .warns { display: flex; flex-direction: column; gap: 6px; margin: 10px 0 6px; cursor: pointer; }
      .warn { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 10px; padding: 9px 12px; border-radius: 8px; font-size: calc(1.15em * var(--fs, 1)); line-height: 1.25; color: #fff; background: #d8232a; }
      .warn.yellow { background: #f5c400; color: #1c2733; }
      .warn.orange { background: #f08a00; color: #1c2733; }
      .warn.red { background: #d8232a; }
      .warn.soon { opacity: 0.85; }
      .warn .wl { font-weight: 800; text-transform: uppercase; font-size: 0.82em; letter-spacing: 0.05em; }
      .warn .we { flex: 1 1 auto; font-weight: 600; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      .warn .wt { font-size: 0.9em; font-weight: 500; white-space: nowrap; }
      .warn .wd { flex: 1 1 100%; font-size: 0.85em; font-weight: 500; }
`;
// The entity a new card starts with: the first Swiss Meteo weather entity
// of the instance (whether or not the dashboard uses it already), else
// the first weather entity offered by the picker.
function stubEntity(hass, entities) {
  const all = hass && hass.states ? Object.keys(hass.states) : [];
  return (
    all.find((e) => e.startsWith("weather.swiss_meteo")) ||
    (entities || []).find((e) => e.startsWith("weather.")) ||
    all.find((e) => e.startsWith("weather.")) ||
    ""
  );
}
function bearingArrow(deg) {
  if (deg == null) return "";
  return `<span class="arrow" style="transform: rotate(${Number(deg) + 180}deg)">➤</span>`;
}
// A time for a chart axis or a narrow cell: "14:00" where the clock has 24 hours,
// "2 PM" where it has twelve ("02:00 PM" is too wide for eight ticks in a card).
function axisTime(date, l, hass) {
  // the clock chosen in the user profile wins; "language" and "system" leave it to the language
  const chosen = hass && hass.locale && hass.locale.time_format;
  const twelve = chosen === "12" ? true : chosen === "24" ? false : new Intl.DateTimeFormat((hass && hass.locale && hass.locale.language) || l, { hour: "numeric" }).resolvedOptions().hour12;
  if (chosen === "12" || chosen === "24") return date.toLocaleTimeString(l, twelve ? { hour: "numeric", hour12: true } : { hour: "2-digit", minute: "2-digit", hour12: false });
  return date.toLocaleTimeString(l, twelve ? { hour: "numeric" } : { hour: "2-digit", minute: "2-digit" });
}

function weekday(date, l) {
  return date.toLocaleDateString(l, { weekday: "short" });
}
function isNightAt(date, hass) {
  const sun = hass.states["sun.sun"];
  if (!sun) return date.getHours() < 7 || date.getHours() >= 19;
  const rising = sun.attributes.next_rising ? new Date(sun.attributes.next_rising) : null;
  const setting = sun.attributes.next_setting ? new Date(sun.attributes.next_setting) : null;
  if (!rising || !setting) return false;
  // Approximate: use today's rise/set hours for any day.
  const h = date.getHours() + date.getMinutes() / 60;
  const riseH = rising.getHours() + rising.getMinutes() / 60;
  const setH = setting.getHours() + setting.getMinutes() / 60;
  return h < riseH || h >= setH;
}

// A forecast subscription that was refused is asked for again when the
// entity's state changes, or after this many milliseconds (doubling up to
// the second figure while it goes on being refused).
const FORECAST_RETRY_MS = 15000;
const FORECAST_RETRY_MAX_MS = 300000;

/** The forecast of one entity, kept subscribed. It counts as subscribed only
 * once Home Assistant confirmed it; a refusal (the entity is not there yet
 * after a restart) is asked for again. While the entity is missing or
 * unavailable nothing is subscribed, and it is asked for anew when it is
 * back, as it is after the connection was lost or replaced. `update` is
 * called with every `hass` the card gets. */
class ForecastFeed {
  constructor(entity, type, cb) {
    this.entity = entity;
    this.type = type;
    this._cb = cb;
    this._hass = null;
    this._conn = null; // the connection listened to
    this._unsub = null; // set while subscribed
    this._pending = false; // asked for, not answered yet
    this._run = 0; // counts up whenever what was asked for before no longer counts
    this._failedMark = null; // the entity's last_updated when it was refused
    this._retryAt = 0;
    this._delay = FORECAST_RETRY_MS;
    this._timer = null;
    this._onReady = () => {
      if (this._hass) this.update(this._hass);
    };
    // the subscription went with the connection: there is nothing to take back
    this._onLost = () => this._forget();
  }
  update(hass) {
    this._hass = hass;
    const conn = hass && hass.connection;
    if (!conn || typeof conn.subscribeMessage !== "function") return;
    if (conn !== this._conn) this._listen(conn);
    const st = hass.states && hass.states[this.entity];
    if (!st || st.state === "unavailable") {
      // gone for now (a restart, the entry reloaded): let go, and ask anew when it is back
      this._drop();
      this._failedMark = null;
      return;
    }
    if (this._unsub || this._pending) return;
    if (conn.connected === false) return; // "ready" asks
    if (this._failedMark !== null && this._failedMark === st.last_updated && Date.now() < this._retryAt) return;
    this._open(conn, st.last_updated);
  }
  close() {
    this._drop();
    this._listen(null);
    this._hass = null;
    this._failedMark = null;
    this._delay = FORECAST_RETRY_MS;
  }
  _open(conn, mark) {
    const run = ++this._run;
    this._pending = true;
    let asked;
    try {
      // not subscribed again by the connection itself after a reconnect: that
      // fails unnoticed while the entity is not loaded yet; "ready" does it here
      asked = conn.subscribeMessage(
        (msg) => {
          if (run === this._run) this._cb(msg.forecast || []);
        },
        { type: "weather/subscribe_forecast", forecast_type: this.type, entity_id: this.entity },
        { resubscribe: false }
      );
    } catch (e) {
      asked = Promise.reject(e);
    }
    Promise.resolve(asked).then(
      (unsub) => {
        if (run !== this._run) {
          // let go of meanwhile: nobody wants this one
          if (typeof unsub === "function") Promise.resolve().then(() => unsub()).catch(() => {});
          return;
        }
        this._pending = false;
        if (typeof unsub !== "function") return this._refused(mark);
        this._unsub = unsub;
        this._failedMark = null;
        this._delay = FORECAST_RETRY_MS;
      },
      () => {
        if (run !== this._run) return;
        this._pending = false;
        this._refused(mark);
      }
    );
  }
  _refused(mark) {
    this._failedMark = mark;
    this._retryAt = Date.now() + this._delay;
    clearTimeout(this._timer);
    this._timer = setTimeout(() => {
      this._timer = null;
      if (this._hass) this.update(this._hass);
    }, this._delay + 50);
    this._delay = Math.min(this._delay * 2, FORECAST_RETRY_MAX_MS);
  }
  // Let go of what is subscribed or asked for, on a connection that is up.
  _drop() {
    this._run += 1;
    this._pending = false;
    clearTimeout(this._timer);
    this._timer = null;
    const unsub = this._unsub;
    this._unsub = null;
    if (typeof unsub === "function") Promise.resolve().then(() => unsub()).catch(() => {});
  }
  _forget() {
    this._run += 1;
    this._pending = false;
    this._unsub = null;
    this._failedMark = null;
    clearTimeout(this._timer);
    this._timer = null;
  }
  _listen(conn) {
    const old = this._conn;
    if (old) {
      // another connection: what was subscribed belongs to the old one
      this._drop();
      this._failedMark = null;
      if (typeof old.removeEventListener === "function") {
        old.removeEventListener("ready", this._onReady);
        old.removeEventListener("disconnected", this._onLost);
      }
    }
    this._conn = conn;
    if (conn && typeof conn.addEventListener === "function") {
      conn.addEventListener("ready", this._onReady);
      conn.addEventListener("disconnected", this._onLost);
    }
  }
}

/** The forecast subscriptions of a card: `sync` is handed every `hass` and
 * the [entity, type] pairs wanted; `cb(entity, type, forecast)` gets what arrives. */
class ForecastFeeds {
  constructor(cb) {
    this._cb = cb;
    this._feeds = new Map();
  }
  sync(hass, wanted) {
    const keep = new Set();
    for (const [entity, type] of wanted) {
      const key = `${type}|${entity}`;
      keep.add(key);
      let feed = this._feeds.get(key);
      if (!feed) {
        feed = new ForecastFeed(entity, type, (forecast) => this._cb(entity, type, forecast));
        this._feeds.set(key, feed);
      }
      feed.update(hass);
    }
    for (const [key, feed] of this._feeds) {
      if (keep.has(key)) continue;
      feed.close();
      this._feeds.delete(key);
    }
  }
  close() {
    for (const feed of this._feeds.values()) feed.close();
    this._feeds.clear();
  }
}

class SwissMeteoCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hourly = null;
    this._daily = null;
    this._feeds = new ForecastFeeds((_entity, type, forecast) => {
      if (type === "daily") this._daily = forecast;
      else this._hourly = forecast;
      this._render();
    });
    this._lastState = null;
  }

  setConfig(config) {
    if (!config || !config.entity) throw new Error("entity is required");
    this._config = {
      hours: 24,
      days: 9,
      show_current: true,
      show_hourly: true,
      show_daily: true,
      show_pollen: true,
      show_warnings: true,
      show_radar: true,
      animated: true,
      size: "normal",
      theme: "meteo",
      ...config,
    };
    this._feeds.close(); // asked for anew with the next hass
    this._render();
  }

  static getConfigElement() {
    return document.createElement("swiss-meteo-card-editor");
  }

  static getStubConfig(hass, entities) {
    const entity = stubEntity(hass, entities);
    return { entity, hours: 24, days: 9 };
  }

  getCardSize() {
    let size = 1;
    if (this._config.show_current) size += 2;
    if (this._config.show_hourly) size += 3;
    if (this._config.show_daily) size += 2;
    return size;
  }

  set hass(hass) {
    this._hass = hass;
    this._follow();
    const state = hass.states[this._config.entity];
    const pollen = this._config.show_pollen ? hass.states[pollenEntity(hass, this._config) || ""] : null;
    const warn = this._config.show_warnings !== false ? hass.states[warningEntity(hass, this._config) || ""] : null;
    const summaries = this._config.show_summary ? ["today_summary", "tomorrow_summary"].map((key) => (hass.states[siblingEntity(hass, this._config.entity, key) || ""] || {}).last_updated || "").join("|") : "";
    const radarSt = this._config.show_radar !== false ? hass.states[radarEntity(hass, this._config, "rain_eta") || ""] : null;
    const radarRate = this._config.show_radar !== false ? hass.states[radarEntity(hass, this._config, "rain_rate") || ""] : null;
    const stamp = (state ? state.last_updated + "|" + JSON.stringify(state.attributes).length : "none") + (pollen ? "|" + pollen.last_updated : "") + (warn ? "|" + warn.last_updated : "") + (radarSt ? "|" + radarSt.last_updated : "") + (radarRate ? "|" + radarRate.last_updated : "");
    if (stamp + summaries !== this._lastState) {
      this._lastState = stamp + summaries;
      this._render();
    }
  }

  connectedCallback() {
    this._follow();
  }

  disconnectedCallback() {
    this._feeds.close();
  }

  // Keep the forecasts the entity offers subscribed (see ForecastFeed).
  _follow() {
    if (!this._hass || !this._config) return;
    const entity = this._config.entity;
    const features = this._hass.states[entity]?.attributes?.supported_features || 0;
    const wanted = [];
    if (features & 2) wanted.push([entity, "daily"]);
    if (features & 1) wanted.push([entity, "hourly"]);
    this._feeds.sync(this._hass, wanted);
  }

  _render() {
    if (!this._hass || !this._config) return;
    const hass = this._hass;
    const state = hass.states[this._config.entity];
    const a = state ? state.attributes : {};
    let title = this._config.title;
    if (!title) {
      title = a.point_name || a.friendly_name || this._config.entity;
      if (a.point_name && a.elevation != null) title += `, ${fmt(a.elevation)} ${ASL[lang(hass)] || ASL.en}`;
    }
    const cls = (this._config.theme === "ha" ? "" : this._config.theme === "glass" ? "meteo gl" : "meteo") + (["small", "large", "xl"].includes(this._config.size) ? " " + this._config.size : "");
    if (!state || state.state === "unavailable") {
      this.shadowRoot.innerHTML = `${this._style()}<ha-card class="${cls}"><div class="head"><div class="title">${esc(title)}</div></div><div class="empty">${esc(L(hass, "unavailable"))}</div></ha-card>`;
      return;
    }
    const parts = [this._style(), `<ha-card class="${cls}">`];
    parts.push(`<div class="head"><div class="title">${esc(title)}</div></div>`);
    parts.push(warningRows(hass, this._config));
    if (this._config.show_summary) parts.push(this._renderSummary());
    if (this._config.show_current) parts.push(this._renderCurrent(state));
    if (this._config.show_hourly && this._hourly && this._hourly.length) parts.push(this._renderHourly());
    if (this._config.show_daily && this._daily && this._daily.length) parts.push(this._renderDaily());
    const run = state.attributes.forecast_run ? new Date(state.attributes.forecast_run) : null;
    parts.push(`<div class="foot">${esc(L(hass, "source"))} ${run ? esc(run.toLocaleString(lang(hass), { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" })) : ""}</div>`);
    parts.push("</ha-card>");
    this.shadowRoot.innerHTML = parts.join("");
    this.shadowRoot.querySelector(".head")?.addEventListener("click", () => this._more(state.entity_id));
    for (const el of this.shadowRoot.querySelectorAll(".chip.link, .warns")) el.addEventListener("click", () => this._more(el.dataset.entity));
  }

  _more(entityId) {
    const ev = new Event("hass-more-info", { bubbles: true, composed: true });
    ev.detail = { entityId };
    this.dispatchEvent(ev);
  }

  _renderSummary() {
    const hass = this._hass;
    const rows = [["today", "today_summary"], ["tomorrow", "tomorrow_summary"]].map(([day, key]) => {
      const st = hass.states[siblingEntity(hass, this._config.entity, key) || ""];
      if (!st || st.state === "unknown" || st.state === "unavailable") return "";
      return `<div class="sum"><b>${esc(L(hass, day))}</b> ${esc(st.state)}</div>`;
    }).join("");
    return rows ? `<div class="sums">${rows}</div>` : "";
  }

  _renderCurrent(state) {
    const hass = this._hass;
    const a = state.attributes;
    const night = isNightAt(new Date(), hass);
    const icon = iconFor(a.symbol, state.state, night, this._config.animated);
    const conditionText = hass.localize ? hass.localize(`component.weather.entity_component._.state.${state.state}`) || state.state : state.state;
    const chips = [];
    if (a.humidity != null) chips.push([L(hass, "humidity"), `${fmt(a.humidity)} %`, "humidity"]);
    if (a.wind_speed != null) chips.push([L(hass, "wind"), `${fmt(a.wind_speed)} ${esc(a.wind_speed_unit || "km/h")} ${bearingArrow(a.wind_bearing)}`, "wind"]);
    if (a.wind_gust_speed != null) chips.push([L(hass, "gust"), `${fmt(a.wind_gust_speed)} ${esc(a.wind_speed_unit || "km/h")}`, "windsock"]);
    if (a.pressure != null) chips.push([L(hass, "pressure"), `${fmt(a.pressure)} ${esc(a.pressure_unit || "hPa")}`, "barometer"]);
    if (a.dew_point != null) chips.push([L(hass, "dew_point"), `${fmt(a.dew_point, 1)} °`, "thermometer"]);
    if (a.precipitation_probability != null) chips.push([L(hass, "rain_prob"), `${fmt(a.precipitation_probability)} %`, "umbrella"]);
    if (a.zero_degree_level != null) chips.push([L(hass, "zero_degree"), `${fmt(a.zero_degree_level)} m`, "snowflake"]);
    const pollenId = this._config.show_pollen ? pollenEntity(hass, this._config) : null;
    const pollen = pollenId ? hass.states[pollenId] : null;
    if (pollen && pollen.state && pollen.state !== "unavailable" && pollen.state !== "unknown") {
      const level = pollen.state;
      const levelText = (hass.localize && hass.localize(`component.swiss_meteo.entity.sensor.pollen_level.state.${level}`)) || L(hass, `level_${level}`);
      const highest = Array.isArray(pollen.attributes.highest) ? pollen.attributes.highest : [];
      const species = level === "none" ? "" : highest.map((s) => L(hass, s)).join(", ");
      const icon = level === "none" || !highest.length ? "pollen" : highest.every((s) => TREE_POLLEN.has(s)) ? "pollen-tree" : "pollen-grass";
      chips.push([L(hass, "pollen"), `${esc(levelText)}${species ? ` <span class="sub">${esc(species)}</span>` : ""}`, icon, pollenId]);
    }
    const etaId = this._config.show_radar !== false ? radarEntity(hass, this._config, "rain_eta") : null;
    const rateSt = etaId ? hass.states[radarEntity(hass, this._config, "rain_rate") || ""] : null;
    const distSt = etaId ? hass.states[radarEntity(hass, this._config, "rain_distance") || ""] : null;
    const etaSt = etaId ? hass.states[etaId] : null;
    if (etaSt && etaSt.state !== "unavailable" && rateSt && rateSt.state !== "unavailable") {
      const rate = Number(rateSt.state);
      let text;
      let icon = "raindrop-measure";
      if (rate >= 0.1) {
        text = `${L(hass, "rain_now")} <span class="sub">${fmt(rate, 1)} mm/h</span>`;
        icon = "rain";
      } else if (etaSt.state !== "unknown" && Number(etaSt.state) > 0) {
        text = esc(L(hass, "rain_in").replace("{n}", fmt(Number(etaSt.state))));
        icon = "raindrops";
      } else if (distSt && distSt.state !== "unknown" && distSt.state !== "unavailable") {
        text = esc(L(hass, "dry_near").replace("{km}", fmt(Number(distSt.state))));
      } else {
        text = esc(L(hass, "dry"));
      }
      chips.push([L(hass, "radar"), text, icon, etaId]);
    }
    const station = a.station ? `<div class="station">${esc(L(hass, "station"))} ${esc(a.station)}${a.station_time ? " · " + esc(new Date(a.station_time).toLocaleTimeString(lang(hass), { hour: "2-digit", minute: "2-digit" })) : ""}</div>` : "";
    return `<div class="current">
      <img class="big" src="${icon}" alt="${esc(state.state)}" />
      <div class="now">
        <div class="cond">${esc(conditionText)}</div>
        ${station}
      </div>
      <div class="temp">${fmt(a.temperature, 1)}<span class="unit">${esc(a.temperature_unit || "°C")}</span></div>
      <div class="chips">${chips.map(([k, v, ic, id]) => `<div class="chip${id ? " link" : ""}"${id ? ` data-entity="${esc(id)}"` : ""}><img src="${iconUrl(ic, this._config.animated)}" alt="" /><div><div class="k">${esc(k)}</div><div class="v">${v}</div></div></div>`).join("")}</div>
    </div>`;
  }

  _renderHourly() {
    const hass = this._hass;
    const rows = this._hourly.slice(0, Math.max(6, Math.min(72, Number(this._config.hours) || 24)));
    const n = rows.length;
    const W = 1000, H = 362, padL = 40, padR = 40, padT = 120, padB = 66;
    const plotW = W - padL - padR, plotH = H - padT - padB;
    const x = (i) => padL + (i + 0.5) * (plotW / n);
    const temps = rows.map((r) => r.temperature).filter((v) => v != null);
    const tmin = Math.min(...temps, ...rows.map((r) => r.temperature_min ?? Infinity));
    const tmax = Math.max(...temps, ...rows.map((r) => r.temperature_max ?? -Infinity));
    const lo = Math.floor(tmin - 1), hi = Math.ceil(tmax + 1);
    const y = (t) => padT + plotH - ((t - lo) / Math.max(1, hi - lo)) * plotH;
    const pmax = Math.max(1, ...rows.map((r) => Math.max(r.precipitation || 0, r.precipitation_max || 0)));
    const barH = (p) => ((p || 0) / pmax) * (plotH * 0.55);
    const l = lang(hass);
    const parts = [];
    // precipitation bars with range whiskers
    rows.forEach((r, i) => {
      const bw = (plotW / n) * 0.6;
      const p = r.precipitation || 0;
      const prob = r.precipitation_probability != null ? Math.max(0.15, r.precipitation_probability / 100) : 0.8;
      if (p > 0 || (r.precipitation_max || 0) > 0) {
        parts.push(`<rect class="bar" x="${x(i) - bw / 2}" y="${padT + plotH - barH(p)}" width="${bw}" height="${barH(p)}" opacity="${prob.toFixed(2)}"><title>${esc(fmt(p, 1))} mm</title></rect>`);
        if (r.precipitation_max != null && r.precipitation_max > p) {
          parts.push(`<line class="whisker" x1="${x(i)}" x2="${x(i)}" y1="${padT + plotH - barH(r.precipitation_max)}" y2="${padT + plotH - barH(r.precipitation_min || 0)}" />`);
        }
      }
    });
    // temperature band
    if (rows.some((r) => r.temperature_min != null && r.temperature_max != null)) {
      const top = rows.map((r, i) => `${x(i)},${y(r.temperature_max ?? r.temperature)}`).join(" ");
      const bottom = rows.slice().reverse().map((r, i) => `${x(n - 1 - i)},${y(r.temperature_min ?? r.temperature)}`).join(" ");
      parts.push(`<polygon class="band" points="${top} ${bottom}" />`);
    }
    // temperature line
    const line = rows.map((r, i) => (r.temperature != null ? `${x(i)},${y(r.temperature)}` : null)).filter(Boolean).join(" ");
    parts.push(`<polyline class="line" points="${line}" />`);
    // zero line
    if (lo < 0 && hi > 0) parts.push(`<line class="zero" x1="${padL}" x2="${W - padR}" y1="${y(0)}" y2="${y(0)}" />`);
    // labels: temperature every 3 h, icons every 3 h, time axis
    rows.forEach((r, i) => {
      const d = new Date(r.datetime);
      const step = n > 36 ? 6 : 3;
      if (i % step === 0) {
        if (r.temperature != null) parts.push(`<text class="tlabel" x="${x(i)}" y="${y(r.temperature) - 16}">${fmt(r.temperature)}°</text>`, `<circle class="dot" cx="${x(i)}" cy="${y(r.temperature)}" r="7" />`);
        const icon = iconFor(r.symbol, r.condition, isNightAt(d, hass), this._config.animated);
        parts.push(`<image href="${icon}" x="${x(i) - 40}" y="${padT - 118}" width="80" height="80" />`);
        parts.push(`<text class="xlabel" x="${x(i)}" y="${H - 34}">${esc(axisTime(d, l, hass))}</text>`);
        if (d.getHours() < step) parts.push(`<text class="dlabel" x="${x(i)}" y="${H - 6}">${esc(weekday(d, l))}</text>`);
      }
      if (d.getHours() === 0 && i > 0) parts.push(`<line class="dayline" x1="${x(i) - plotW / n / 2}" x2="${x(i) - plotW / n / 2}" y1="${padT - 10}" y2="${padT + plotH}" />`);
    });
    // precipitation scale on the right
    // it stands on the side, and if need be a little higher or lower, where
    // the temperature line and its values leave the most room
    const py = padT + plotH - barH(pmax) - 8;
    const step = n > 36 ? 6 : 3;
    const edge = Math.max(1, Math.ceil(70 / (plotW / n)));
    const room = (from, yy) => {
      let least = Infinity;
      for (let i = from; i < from + edge && i < n; i++) {
        const t = rows[i] && rows[i].temperature;
        if (t == null) continue;
        const spans = [[y(t) - 6, y(t) + 6]];
        if (i % step === 0) spans.push([y(t) - 46, y(t) - 12]);
        for (const [a, b] of spans) least = Math.min(least, Math.max(0, a - (yy + 4), yy - 22 - b));
      }
      return least;
    };
    let best = null;
    for (const dy of [0, -14, 14, -28, 28]) {
      for (const left of [false, true]) {
        const score = Math.min(40, room(left ? 0 : Math.max(0, n - edge), py + dy)) - Math.abs(dy) * 0.5;
        if (!best || score > best.score) best = { score, left, dy };
      }
    }
    parts.push(`<text class="plabel" x="${best.left ? 4 : W - 4}" y="${py + best.dy}"${best.left ? ' style="text-anchor: start"' : ""}>${fmt(pmax, pmax < 2 ? 1 : 0)} mm</text>`);
    return `<div class="hourly"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${parts.join("")}</svg></div>`;
  }

  _renderDaily() {
    const hass = this._hass;
    const l = lang(hass);
    const today = new Date();
    const rows = this._daily.slice(0, Math.max(1, Math.min(9, Number(this._config.days) || 9)));
    const cells = rows.map((r, i) => {
      const d = new Date(r.datetime);
      const label = i === 0 && d.toDateString() === today.toDateString() ? L(hass, "today") : weekday(d, l);
      const icon = iconFor(r.symbol, r.condition, false, this._config.animated);
      const prob = r.precipitation_probability != null ? `<div class="prob">${fmt(r.precipitation_probability)} %</div>` : "";
      const rain = r.precipitation != null ? `<div class="rain ${r.precipitation > 0 ? "" : "dry"}">${fmt(r.precipitation, r.precipitation < 10 ? 1 : 0)} mm</div>` : "";
      const range = r.precipitation_max != null && r.precipitation_max > 0 ? `<div class="range">${fmt(r.precipitation_min || 0, 0)}–${fmt(r.precipitation_max, 0)}</div>` : "";
      return `<div class="day"><div class="wd">${esc(label)}</div><img src="${icon}" alt="${esc(r.condition || "")}" /><div class="tt"><div class="lo">${fmt(r.templow)}°</div><div class="hi">${fmt(r.temperature)}°</div></div>${rain}${prob}${range}</div>`;
    });
    return `<div class="daily">${cells.join("")}</div>`;
  }

  _style() {
    return `<style>
      :host { display: block; }
      ha-card { padding: 12px 16px 8px; overflow: hidden;
        --sm-text: var(--primary-text-color); --sm-dim: var(--secondary-text-color); --sm-panel: var(--secondary-background-color, rgba(128,128,128,0.08));
        --sm-box: rgba(128,128,128,0.18); --sm-line: var(--divider-color, #666); --sm-temp: var(--swiss-meteo-temp, #e07a2d); --sm-rain: var(--swiss-meteo-rain, #4a90d9); }
      ha-card.meteo { background: #1c2733; color: #fff; padding: 16px 16px 10px;
        --sm-text: #fff; --sm-dim: #c3ccd6; --sm-panel: #2b3a4b; --sm-box: #4a5f75; --sm-line: #1c2733; --sm-temp: #ff4d3d; --sm-rain: #5fb0f0; }
      .head { display: flex; align-items: baseline; justify-content: space-between; cursor: pointer; }
      .title { font-size: 1.15em; font-weight: 500; }
      ha-card.meteo .title { font-size: 1.6em; font-weight: 700; line-height: 1.15; }
      .empty { opacity: 0.7; padding: 16px 0; }
      .sums { margin: 8px 0 4px; display: grid; gap: 4px; line-height: 1.35; font-size: calc(1.05em * var(--fs)); }
      .sum + .sum { color: var(--sm-dim); }
      .sum b { font-weight: 600; margin-right: 4px; }
      ha-card { display: block; container-type: inline-size; --ico-big: 148px; --fs: 1; }
      ha-card.small { --ico-big: 112px; --fs: 0.86; }
      ha-card.small.meteo { padding: 10px 12px 6px; }
      ha-card.small.meteo .title { font-size: 1.3em; }
      ha-card.small .chips { gap: 4px 10px; }
      ha-card.small.meteo .chips { padding: 6px 10px; margin-top: 6px; }
      ha-card.small .chip img { margin: -6px 0; }
      ha-card.small .hourly { margin-top: 6px; }
      ha-card.small .daily { margin-top: 6px; }
      ha-card.small.meteo .daily { padding: 4px 2px; }
      ha-card.small .daily .day { padding: 2px 0; }
      ha-card.small .foot { margin-top: 4px; }
      ha-card.large { --ico-big: 172px; --fs: 1.18; }
      ha-card.xl { --ico-big: 200px; --fs: 1.36; }
      @container (max-width: 300px) { .current { --ico-big: 104px; grid-template-columns: var(--ico-big) minmax(0, 1fr); grid-template-areas: "icon now" "temp temp" "chips chips"; } .current .temp { justify-self: end; } }
      .current { display: grid; grid-template-columns: var(--ico-big) minmax(0, 1fr) auto; grid-template-areas: "icon now temp" "chips chips chips"; gap: 4px 8px; align-items: center; margin-top: 4px; }
      .current .big { grid-area: icon; width: var(--ico-big); height: var(--ico-big); margin: calc(var(--ico-big) * -0.1) 0 calc(var(--ico-big) * -0.1) calc(var(--ico-big) * -0.08); }
      .current .now { grid-area: now; min-width: 0; }
      .temp { grid-area: temp; font-size: calc(3em * var(--fs)); font-weight: 300; line-height: 1; white-space: nowrap; padding-right: 4px; }
      .temp .unit { font-size: 0.4em; margin-left: 2px; vertical-align: top; }
      .cond { font-size: calc(1.5em * var(--fs)); font-weight: 500; line-height: 1.15; }
      .station { font-size: calc(0.95em * var(--fs)); color: var(--sm-dim); margin-top: 4px; }
      .chips { grid-area: chips; display: flex; flex-wrap: wrap; gap: 4px 10px; margin-top: 4px; }
      ha-card.meteo .chips { background: var(--sm-panel); border-radius: 4px; padding: 10px 14px; margin-top: 10px; gap: 10px 14px; }
      .chip { display: flex; align-items: center; gap: 6px; flex: 1 1 calc(150px * var(--fs)); min-width: calc(140px * var(--fs)); overflow: hidden; }
      .chip > div { min-width: 0; }
      .chip img { width: calc(46px * var(--fs)); height: calc(46px * var(--fs)); margin: -5px 0; }
      .chip .k { font-size: calc(0.95em * var(--fs)); color: var(--sm-dim); line-height: 1.2; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      .chip .v { font-size: calc(1.2em * var(--fs)); font-weight: 500; line-height: 1.2; }
      .chip.link { cursor: pointer; }
      .chip .sub { font-size: 0.75em; font-weight: 400; opacity: 0.8; }
      .arrow { display: inline-block; font-size: 0.8em; opacity: 0.8; }
      .hourly { margin-top: 8px; }
      .hourly svg { width: 100%; height: auto; display: block; font-family: inherit; }
      ha-card.meteo .hourly { background: var(--sm-panel); border-radius: 4px; padding: 6px 4px 2px; margin-top: 12px; }
      .bar { fill: var(--sm-rain); }
      .whisker { stroke: var(--sm-rain); stroke-width: 2; opacity: 0.5; stroke-dasharray: 4 3; }
      .band { fill: var(--sm-temp); opacity: 0.15; }
      ha-card.meteo .band { opacity: 0.22; }
      .line { fill: none; stroke: var(--sm-temp); stroke-width: 4; stroke-linejoin: round; stroke-linecap: round; }
      .zero { stroke: var(--sm-dim); stroke-width: 1; stroke-dasharray: 6 4; opacity: 0.6; }
      .dayline { stroke: var(--sm-line); stroke-width: 1; opacity: 0.5; }
      ha-card.meteo .dayline { stroke: #fff; opacity: 0.25; }
      .tlabel { font-size: calc(29px * var(--fs)); text-anchor: middle; fill: var(--sm-text); font-weight: 500; }
      .xlabel { font-size: calc(27px * var(--fs)); text-anchor: middle; fill: var(--sm-dim); }
      .dlabel { font-size: calc(26px * var(--fs)); text-anchor: middle; fill: var(--sm-text); font-weight: 500; }
      .plabel { font-size: calc(24px * var(--fs)); fill: var(--sm-rain); text-anchor: end; }
      .daily { display: flex; gap: 2px; margin-top: 10px; overflow-x: auto; scrollbar-width: thin; }
      ha-card.meteo .daily { background: var(--sm-panel); border-radius: 4px; padding: 8px 4px; gap: 4px; }
      .daily .day { flex: 1 1 0; min-width: 40px; text-align: center; padding: 4px 0; border-radius: 8px; }
      @container (max-width: 460px) { .daily .rain, .daily .prob, .daily .range, .daily .wd { font-size: calc(0.72em * var(--fs)); } .daily img { width: calc(40px * var(--fs)); height: calc(40px * var(--fs)); } ha-card.meteo .daily .hi, ha-card.meteo .daily .lo { font-size: calc(0.85em * var(--fs)); min-width: 2em; } }
      .daily .day:first-child { background: var(--sm-panel); }
      ha-card.meteo .daily .day:first-child { background: rgba(255,255,255,0.06); }
      .daily img { width: calc(48px * var(--fs)); height: calc(48px * var(--fs)); }
      .daily .wd { font-size: calc(0.85em * var(--fs)); color: var(--sm-dim); }
      .daily .tt { display: flex; flex-direction: column; align-items: center; gap: 2px; }
      .daily .hi { font-weight: 500; }
      .daily .lo { opacity: 0.6; font-size: 0.9em; }
      ha-card.meteo .daily .tt { flex-direction: row; flex-wrap: wrap; justify-content: center; gap: 3px; margin: 2px 0; }
      ha-card.meteo .daily .hi, ha-card.meteo .daily .lo { background: var(--sm-box); border-radius: 3px; padding: 3px 0; min-width: 2.2em; font-size: calc(0.9em * var(--fs)); opacity: 1; font-weight: 400; }
      .daily .rain { font-size: calc(0.8em * var(--fs)); color: var(--sm-rain); }
      .daily .rain.dry { opacity: 0.45; color: inherit; }
      .daily .prob { font-size: calc(0.78em * var(--fs)); color: var(--sm-dim); }
      .daily .range { font-size: calc(0.72em * var(--fs)); color: var(--sm-dim); opacity: 0.8; }
      .foot { font-size: 0.72em; opacity: 0.55; margin-top: 8px; text-align: right; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      .dot { display: none; }
${WARN_CSS}
      ha-card.gl { --gl-bg: linear-gradient(165deg, #152c56 0%, #0c1b38 55%, #0a152d 100%); --gl-border: rgba(120,175,255,0.45);
        --gl-shadow: 0 0 0 1px rgba(120,175,255,0.12), 0 0 26px rgba(80,140,255,0.22), 0 12px 36px rgba(0,0,0,0.5);
        --gl-panel: rgba(30,60,115,0.45); --gl-tile: rgba(120,175,255,0.28); --gl-box: rgba(120,175,255,0.2); --gl-today: rgba(90,169,255,0.22);
        background: var(--gl-bg); color: #fff; border-radius: 20px; border: 1px solid var(--gl-border); box-shadow: var(--gl-shadow); }
      ha-card.gl { --sm-panel: var(--gl-panel); --sm-box: var(--gl-box); --sm-line: var(--gl-tile); --sm-temp: #5aa9ff; --sm-rain: #7dc4ff; --sm-dim: #b9c8e4; }
      ha-card.gl .chips { background: none; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(calc(164px * var(--fs)), 1fr)); gap: 8px; }
      ha-card.gl .chip { background: var(--gl-panel); border: 1px solid var(--gl-tile); border-radius: 12px; padding: 8px 10px; min-width: 0; }
      ha-card.gl .hourly { background: var(--gl-panel); border: 1px solid var(--gl-tile); border-radius: 14px; padding: 8px 6px 4px; }
      ha-card.gl .daily { background: none; padding: 0; gap: 3px; }
      ha-card.gl .daily .day { background: var(--gl-panel); border: 1px solid var(--gl-tile); border-radius: 10px; padding: 6px 0; min-width: 36px; }
      ha-card.gl .daily .day:first-child { background: var(--gl-today); border-color: rgba(120,175,255,0.6); }
      ha-card.gl .daily .tt { flex-direction: column; gap: 0; margin: 4px 0; }
      ha-card.gl .daily .hi, ha-card.gl .daily .lo { background: none; padding: 0; min-width: 0; font-size: calc(1em * var(--fs)); line-height: 1.25; }
      ha-card.gl .daily .hi { font-weight: 600; }
      ha-card.gl .daily .lo { color: var(--sm-dim); }
      ha-card.gl .line { stroke-width: 5; }
      ha-card.gl .band { opacity: 0.14; }
      ha-card.gl .dayline { stroke: #fff; opacity: 0.2; }
      ha-card.gl .dot { display: block; fill: #0c1b38; stroke: var(--sm-temp); stroke-width: 4; }
    </style>`;
  }
}

customElements.define("swiss-meteo-card", SwissMeteoCard);

class SwissMeteoCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = { hours: 24, days: 9, show_current: true, show_hourly: true, show_daily: true, show_pollen: true, show_warnings: true, show_radar: true, animated: true, size: "normal", theme: "meteo", ...config };
    this._render();
  }
  set hass(hass) {
    this._hass = hass;
    this._render();
  }
  _label(key) {
    const l = lang(this._hass);
    return (EDITOR_LABELS[key] && (EDITOR_LABELS[key][l] || EDITOR_LABELS[key].en)) || key;
  }
  _render() {
    if (!this._hass || !this._config) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.addEventListener("value-changed", (ev) => {
        this._config = { ...this._config, ...ev.detail.value };
        const event = new Event("config-changed", { bubbles: true, composed: true });
        event.detail = { config: this._config };
        this.dispatchEvent(event);
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.data = this._config;
    this._form.schema = [
      { name: "entity", required: true, selector: { entity: { domain: "weather" } } },
      { name: "title", selector: { text: {} } },
      { name: "hours", selector: { select: { mode: "dropdown", options: ["12", "24", "36", "48", "72"].map((v) => ({ value: Number(v), label: v })) } } },
      { name: "days", selector: { number: { min: 1, max: 9, mode: "box" } } },
      { name: "show_summary", selector: { boolean: {} } },
      { name: "show_current", selector: { boolean: {} } },
      { name: "show_hourly", selector: { boolean: {} } },
      { name: "show_daily", selector: { boolean: {} } },
      { name: "show_pollen", selector: { boolean: {} } },
      { name: "show_warnings", selector: { boolean: {} } },
      { name: "show_radar", selector: { boolean: {} } },
      { name: "pollen_entity", selector: { entity: { domain: "sensor" } } },
      { name: "size", selector: { select: { mode: "dropdown", options: [{ value: "small", label: "small" }, { value: "normal", label: "normal" }, { value: "large", label: "large" }, { value: "xl", label: "XL" }] } } },
      { name: "animated", selector: { boolean: {} } },
      { name: "theme", selector: { select: { mode: "dropdown", options: [{ value: "meteo", label: "Swiss Meteo" }, { value: "ha", label: "Home Assistant" }, { value: "glass", label: "Glass" }] } } },
    ];
    this._form.computeLabel = (s) => this._label(s.name);
  }
}

customElements.define("swiss-meteo-card-editor", SwissMeteoCardEditor);

/* ------------------------------------------------------------------------
 * Shared pieces for the list and map cards
 * ---------------------------------------------------------------------- */

const LIST_LABELS = {
  wind: { de: "Wind", en: "Wind", fr: "Vent", it: "Vento" },
  sunshine: { de: "Sonnenschein", en: "Sunshine", fr: "Ensoleillement", it: "Soleggiamento" },
  gusts: { de: "Böen", en: "gusts", fr: "rafales", it: "raffiche" },
  asl: { de: "m ü. M.", en: "m a.s.l.", fr: "m s. m.", it: "m s.l.m." },
  today: { de: "Heute", en: "Today", fr: "Aujourd'hui", it: "Oggi" },
  tomorrow: { de: "Morgen", en: "Tomorrow", fr: "Demain", it: "Domani" },
  map_title: { de: "Wetterprognose für", en: "Weather forecast for", fr: "Prévisions météo pour", it: "Previsioni meteo per" },
  map_today: { de: "heute", en: "today", fr: "aujourd'hui", it: "oggi" },
  map_tomorrow: { de: "morgen", en: "tomorrow", fr: "demain", it: "domani" },
  no_entities: { de: "Keine Swiss-Meteo-Wetterentität gefunden", en: "No Swiss Meteo weather entity found", fr: "Aucune entité météo Swiss Meteo", it: "Nessuna entità meteo Swiss Meteo" },
  source: { de: "Quelle: MeteoSchweiz", en: "Source: MeteoSwiss", fr: "Source : MétéoSuisse", it: "Fonte: MeteoSvizzera" },
};
const LIST_EDITOR_LABELS = {
  show_map: { de: "Karte der Schweiz", en: "Map of Switzerland", fr: "Carte de la Suisse", it: "Mappa della Svizzera" },
  entity: EDITOR_LABELS.entity,
  entities: { de: "Wetter-Entitäten (leer = alle Swiss Meteo)", en: "Weather entities (empty = all Swiss Meteo)", fr: "Entités météo (vide = toutes Swiss Meteo)", it: "Entità meteo (vuoto = tutte Swiss Meteo)" },
  title: EDITOR_LABELS.title,
  days: EDITOR_LABELS.days,
  day: { de: "Tag (0 = heute, 1 = morgen …)", en: "Day (0 = today, 1 = tomorrow …)", fr: "Jour (0 = aujourd'hui, 1 = demain …)", it: "Giorno (0 = oggi, 1 = domani …)" },
  show_wind: { de: "Wind einblenden", en: "Show wind", fr: "Afficher le vent", it: "Mostra vento" },
  show_sunshine: { de: "Sonnenschein einblenden", en: "Show sunshine", fr: "Afficher l'ensoleillement", it: "Mostra soleggiamento" },
  show_toggles: { de: "Schalter Wind/Sonnenschein anzeigen", en: "Show the wind/sunshine toggles", fr: "Afficher les boutons vent/soleil", it: "Mostra interruttori vento/sole" },
  show_names: { de: "Ortsnamen anzeigen", en: "Show place names", fr: "Afficher les noms", it: "Mostra nomi" },
  theme: { de: "Farbwelt", en: "Colour scheme", fr: "Palette", it: "Palette" },
  name: { de: "Name (optional)", en: "Name (optional)", fr: "Nom (facultatif)", it: "Nome (facoltativo)" },
  forecast_type: { de: "Prognose", en: "Forecast", fr: "Prévision", it: "Previsione" },
  columns: { de: "Spalten (0 = automatisch)", en: "Columns (0 = automatic)", fr: "Colonnes (0 = auto)", it: "Colonne (0 = auto)" },
  show_forecast: { de: "Prognose anzeigen", en: "Show forecast", fr: "Afficher la prévision", it: "Mostra previsione" },
  show_current: EDITOR_LABELS.show_current,
  show_details: { de: "Details (Feuchte, Wind, Niederschlag)", en: "Details (humidity, wind, precipitation)", fr: "Détails (humidité, vent, précipitations)", it: "Dettagli (umidità, vento, precipitazioni)" },
  background: { de: "Hintergrund", en: "Background", fr: "Arrière-plan", it: "Sfondo" },
  animated: EDITOR_LABELS.animated,
  show_warnings: EDITOR_LABELS.show_warnings,
  size: EDITOR_LABELS.size,
  past_minutes: { de: "Rückblick", en: "Look back", fr: "Rétrospective", it: "Retrospettiva" },
  forecast_minutes: { de: "Vorhersage (über 3 h nur mit der Website-Vorhersage)", en: "Forecast (beyond 3 h only with the website forecast)", fr: "Prévision (au-delà de 3 h seulement avec la prévision du site)", it: "Previsione (oltre 3 h solo con la previsione del sito)" },
  show_precipitation_type: { de: "Schnee, Schneeregen, Eisregen (Website-Vorhersage)", en: "Snow, sleet, freezing rain (website forecast)", fr: "Neige, pluie et neige, pluie verglaçante (prévision du site)", it: "Neve, pioggia mista a neve, pioggia gelata (previsione del sito)" },
  show_lightning: { de: "Blitze (Website-Vorhersage)", en: "Lightning (website forecast)", fr: "Éclairs (prévision du site)", it: "Fulmini (previsione del sito)" },
  speed: { de: "Bildwechsel (ms)", en: "Frame interval (ms)", fr: "Intervalle (ms)", it: "Intervallo (ms)" },
  show_outline: { de: "Landesgrenze und Seen (ohne Hintergrundkarte)", en: "Border and lakes (without background map)", fr: "Frontière et lacs (sans fond de carte)", it: "Confine e laghi (senza mappa di sfondo)" },
  show_marker: { de: "Ortsmarker", en: "Place marker", fr: "Marqueur du lieu", it: "Marcatore della località" },
  show_legend: { de: "Legende", en: "Legend", fr: "Légende", it: "Legenda" },
  basemap: { de: "Hintergrundkarte (swisstopo)", en: "Background map (swisstopo)", fr: "Fond de carte (swisstopo)", it: "Mappa di sfondo (swisstopo)" },
  show_years: { de: "Jahreszahlen und Vergleichsmittel", en: "Years and reference mean", fr: "Années et moyenne de référence", it: "Anni e media di riferimento" },
  show_month: { de: "Laufender Monat gegenüber der Norm", en: "Running month against normal", fr: "Mois en cours par rapport à la normale", it: "Mese in corso rispetto alla norma" },
  layers: { de: "Ebenen (leer = alle verfügbaren)", en: "Layers (empty = all available)", fr: "Couches (vide = toutes les disponibles)", it: "Livelli (vuoto = tutti i disponibili)" },
  layer: { de: "Ebene beim Start", en: "Layer at start", fr: "Couche au départ", it: "Livello all'avvio" },
  fit_screen: { de: "Höhe an den Bildschirm anpassen (kein Scrollen)", en: "Fit the height to the screen (no scrolling)", fr: "Adapter la hauteur à l'écran (sans défilement)", it: "Adatta l'altezza allo schermo (senza scorrere)" },
  show_relief: { de: "Relief (swisstopo)", en: "Relief (swisstopo)", fr: "Relief (swisstopo)", it: "Rilievo (swisstopo)" },
  radius_km: { de: "Kartenausschnitt beim Start (Breite)", en: "Map extent at start (width)", fr: "Étendue de la carte au départ (largeur)", it: "Estensione della mappa all'avvio (larghezza)" },
};
function LL(hass, key) {
  const l = lang(hass);
  return (LIST_LABELS[key] && (LIST_LABELS[key][l] || LIST_LABELS[key].en)) || key;
}
function dayLabel(hass, date, index) {
  const l = lang(hass);
  const today = new Date();
  const tomorrow = new Date(today.getTime() + 86400000);
  if (date.toDateString() === today.toDateString()) return LL(hass, "today");
  if (date.toDateString() === tomorrow.toDateString()) return LL(hass, "tomorrow");
  return date.toLocaleDateString(l, { weekday: "short" }).replace(/\.$/, "");
}
function mmRange(r) {
  if (r.precipitation_max == null && r.precipitation_min == null) return "";
  const lo = r.precipitation_min || 0, hi = r.precipitation_max || 0;
  return `${fmt(lo, 0)} - ${fmt(hi, 0)} mm`;
}

/** The size option as a factor. */
function fsOf(config) {
  return config.size === "xl" ? 1.45 : config.size === "large" ? 1.22 : config.size === "small" ? 0.85 : 1;
}

/** How many columns fit: the card's width over the width one column needs, between 3 and `max`. */
function autoColumns(el, max, per) {
  const w = el._w || el.getBoundingClientRect().width;
  if (!w) return max;
  return Math.max(3, Math.min(max, Math.floor((w - 40) / per)));
}

/** Re-renders a card when its width changes by more than a few pixels. */
function observeWidth(el) {
  if (el._ro || typeof ResizeObserver === "undefined") return;
  el._ro = new ResizeObserver(() => {
    const w = el.getBoundingClientRect().width;
    if (Math.abs(w - (el._w || 0)) > 24) {
      el._w = w;
      el._render();
    }
  });
  el._ro.observe(el);
}

/** Shared editor: an ha-form with the given schema and labels. */
class SwissMeteoBaseEditor extends HTMLElement {
  setConfig(config) {
    this._config = { ...this.constructor.defaults, ...config };
    this._render();
  }
  set hass(hass) {
    this._hass = hass;
    this._render();
  }
  _render() {
    if (!this._hass || !this._config) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.addEventListener("value-changed", (ev) => {
        this._config = { ...this._config, ...ev.detail.value };
        const event = new Event("config-changed", { bubbles: true, composed: true });
        event.detail = { config: this._config };
        this.dispatchEvent(event);
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.data = this._config;
    this._form.schema = this.constructor.schema;
    const l = lang(this._hass);
    this._form.computeLabel = (s) => (LIST_EDITOR_LABELS[s.name] && (LIST_EDITOR_LABELS[s.name][l] || LIST_EDITOR_LABELS[s.name].en)) || s.name;
  }
}

/* ------------------------------------------------------------------------
 * Daily list card — the look of the MeteoSwiss local forecast page:
 * weekday, symbol, low and high in boxes, precipitation with its range,
 * and the wind / sunshine toggles.
 * ---------------------------------------------------------------------- */

class SwissMeteoDailyCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._daily = null;
    this._feeds = new ForecastFeeds((_entity, _type, forecast) => {
      this._daily = forecast;
      this._render();
    });
    this._lastState = null;
    this._wind = null;
    this._sun = null;
  }
  setConfig(config) {
    if (!config || !config.entity) throw new Error("entity is required");
    this._config = { days: 9, show_wind: false, show_sunshine: false, show_toggles: true, theme: "meteo", ...config };
    this._feeds.close(); // asked for anew with the next hass
    this._render();
  }
  static getConfigElement() {
    return document.createElement("swiss-meteo-daily-card-editor");
  }
  static getStubConfig(hass, entities) {
    const entity = stubEntity(hass, entities);
    return { entity, days: 8 };
  }
  getCardSize() {
    return 1 + Math.ceil((Number(this._config.days) || 9) * 0.8);
  }
  set hass(hass) {
    this._hass = hass;
    this._follow();
    const state = hass.states[this._config.entity];
    const stamp = state ? state.last_updated : "none";
    if (stamp !== this._lastState) {
      this._lastState = stamp;
      this._render();
    }
  }
  connectedCallback() {
    this._follow();
    observeWidth(this);
  }
  disconnectedCallback() {
    this._feeds.close();
  }
  _follow() {
    if (this._hass && this._config) this._feeds.sync(this._hass, [[this._config.entity, "daily"]]);
  }
  _render() {
    if (!this._hass || !this._config) return;
    const hass = this._hass;
    const state = hass.states[this._config.entity];
    const a = state ? state.attributes : {};
    const showWind = this._wind ?? !!this._config.show_wind;
    const showSun = this._sun ?? !!this._config.show_sunshine;
    let title = this._config.title;
    if (!title) {
      title = a.point_name || (state ? state.attributes.friendly_name : this._config.entity);
      if (a.elevation != null) title += `, ${fmt(a.elevation)} ${LL(hass, "asl")}`;
    }
    const rows = (this._daily || []).slice(0, Math.max(1, Math.min(9, Number(this._config.days) || 9)));
    const longest = Math.max(0, ...rows.map((r, i) => String(dayLabel(hass, new Date(r.datetime), i)).length));
    const wdWidth = longest > 6 ? `--wd: ${(longest * 0.62).toFixed(2)}em;` : "";
    const lines = rows.map((r, i) => {
      const d = new Date(r.datetime);
      const icon = iconFor(r.symbol, r.condition, false, this._config.animated);
      const extra = [];
      if (showWind && r.wind_speed != null) extra.push(`<span class="x"><img src="${iconUrl("wind", this._config.animated)}" alt="" />${fmt(r.wind_speed)} km/h${r.wind_gust_speed != null ? ` <span class="dim">${esc(LL(hass, "gusts"))} ${fmt(r.wind_gust_speed)}</span>` : ""}</span>`);
      if (showSun && r.sunshine_hours != null) extra.push(`<span class="x"><img src="${iconUrl("clear-day", this._config.animated)}" alt="" />${fmt(r.sunshine_hours, 1)} h</span>`);
      return `<div class="row${i === 0 ? " first" : ""}">
        <div class="wd">${esc(dayLabel(hass, d, i))}</div>
        <img class="sym" src="${icon}" alt="${esc(r.condition || "")}" />
        <div class="temps"><span class="box lo">${fmt(r.templow)}°</span><span class="box hi">${fmt(r.temperature)}°</span></div>
        <img class="drops" src="${iconUrl("raindrops", this._config.animated)}" alt="" />
        <div class="mm"><div class="val">${r.precipitation != null ? fmt(r.precipitation, 0) + " mm" : "–"}</div><div class="rng">${esc(mmRange(r))}</div></div>
        ${extra.length ? `<div class="extra">${extra.join("")}</div>` : ""}
      </div>`;
    });
    const toggles = this._config.show_toggles
      ? `<div class="toggles">
          <label><span class="sw ${showWind ? "on" : ""}" data-t="wind"><span></span></span><img src="${iconUrl("windsock", this._config.animated)}" alt="" />${esc(LL(hass, "wind"))}</label>
          <label><span class="sw ${showSun ? "on" : ""}" data-t="sun"><span></span></span><img src="${iconUrl("clear-day", this._config.animated)}" alt="" />${esc(LL(hass, "sunshine"))}</label>
        </div>`
      : "";
    const empty = !state || state.state === "unavailable" ? `<div class="empty">${esc(L(hass, "unavailable"))}</div>` : "";
    this.shadowRoot.innerHTML = `${this._style()}<ha-card class="${(this._config.theme === "ha" ? "ha" : this._config.theme === "glass" ? "meteo gl" : "meteo") + (this._config.size === "small" ? " small" : "")}">
      <div class="head">${esc(title)}</div>
      ${empty}
      <div class="list"${wdWidth ? ` style="${wdWidth}"` : ""}>${lines.join("")}</div>
      ${toggles}
      <div class="foot">${esc(LL(hass, "source"))}</div>
    </ha-card>`;
    this.shadowRoot.querySelector(".head")?.addEventListener("click", () => {
      const ev = new Event("hass-more-info", { bubbles: true, composed: true });
      ev.detail = { entityId: this._config.entity };
      this.dispatchEvent(ev);
    });
    for (const sw of this.shadowRoot.querySelectorAll(".sw")) {
      sw.addEventListener("click", () => {
        if (sw.dataset.t === "wind") this._wind = !showWind;
        else this._sun = !showSun;
        this._render();
      });
    }
  }
  _style() {
    return `<style>
      :host { display: block; }
      ha-card { padding: 16px 16px 10px; overflow: hidden;
        --sm-bg: var(--card-background-color); --sm-panel: var(--secondary-background-color, rgba(128,128,128,0.08));
        --sm-line: var(--divider-color, rgba(128,128,128,0.3)); --sm-box: rgba(128,128,128,0.18); --sm-text: var(--primary-text-color);
        --sm-dim: var(--secondary-text-color); --sm-accent: var(--primary-color, #1f5fd6); }
      ha-card.meteo { background: #1c2733; color: #fff;
        --sm-bg: #1c2733; --sm-panel: #2b3a4a; --sm-line: #1c2733; --sm-box: #4a5f75; --sm-text: #fff; --sm-dim: #c3ccd6; --sm-accent: #ffffff; }
      .head { font-size: 1.6em; font-weight: 700; line-height: 1.15; margin-bottom: 12px; cursor: pointer; color: var(--sm-text); }
      ha-card.small { padding: 10px 12px 6px; font-size: 0.9em; }
      ha-card.small .head { font-size: 1.3em; margin-bottom: 8px; }
      ha-card.small .row { padding: 4px 8px; grid-template-columns: var(--wd, 3em) 44px auto 24px 1fr; }
      ha-card.small .sym { width: 44px; height: 44px; }
      ha-card.small .box { padding: 4px 3px; min-width: 2.4em; }
      ha-card.small .toggles { margin: 10px 0 2px 4px; }
      .empty { opacity: 0.7; padding: 8px 0; }
      .list { background: var(--sm-panel); border-radius: 4px; overflow: hidden; }
      .row { display: grid; grid-template-columns: var(--wd, 3.4em) 56px auto 28px minmax(max-content, 1fr); grid-template-areas: "wd sym temps drops mm" "extra extra extra extra extra";
        align-items: center; gap: 0 8px; padding: 8px 12px; border-top: 2px solid var(--sm-line); color: var(--sm-text); }
      .row.first { border-top: none; }
      .wd { grid-area: wd; font-size: 1.05em; white-space: nowrap; }
      .sym { grid-area: sym; width: 56px; height: 56px; }
      .temps { grid-area: temps; display: flex; gap: 6px; }
      .box { display: inline-block; min-width: 2.6em; text-align: center; padding: 6px 4px; border-radius: 3px; background: var(--sm-box); font-size: 1.05em; }
      .drops { grid-area: drops; width: 28px; height: 28px; justify-self: end; }
      .mm { grid-area: mm; text-align: right; }
      .mm .val { font-size: 1.15em; font-weight: 500; }
      .mm .rng { white-space: nowrap; font-size: 0.85em; color: var(--sm-dim); }
      .extra { grid-area: extra; display: flex; flex-wrap: wrap; gap: 4px 18px; font-size: 0.9em; padding: 2px 0 0 calc(var(--wd, 3.4em) + 8px); color: var(--sm-dim); }
      .x { display: inline-flex; align-items: center; gap: 2px; }
      .x img { width: 26px; height: 26px; }
      .dim { opacity: 0.75; margin-left: 4px; }
      .toggles { display: flex; flex-wrap: wrap; gap: 10px 28px; margin: 18px 0 6px 4px; color: var(--sm-text); font-size: 1.05em; }
      .toggles label { display: inline-flex; align-items: center; gap: 8px; cursor: pointer; user-select: none; }
      .toggles img { width: 30px; height: 30px; }
      .sw { position: relative; width: 44px; height: 26px; border-radius: 13px; background: #3a4a5a; display: inline-block; transition: background 0.2s; }
      ha-card:not(.meteo) .sw { background: rgba(128,128,128,0.4); }
      .sw span { position: absolute; top: 3px; left: 3px; width: 20px; height: 20px; border-radius: 50%; background: #fff; transition: left 0.2s; }
      .sw.on { background: var(--sm-accent); }
      ha-card.meteo .sw.on { background: #4a7ddb; }
      .sw.on span { left: 21px; }
      .foot { font-size: 0.72em; color: var(--sm-dim); margin-top: 8px; text-align: right; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      ha-card.gl { --gl-bg: linear-gradient(165deg, #152c56 0%, #0c1b38 55%, #0a152d 100%); --gl-border: rgba(120,175,255,0.45);
        --gl-shadow: 0 0 0 1px rgba(120,175,255,0.12), 0 0 26px rgba(80,140,255,0.22), 0 12px 36px rgba(0,0,0,0.5);
        --gl-panel: rgba(30,60,115,0.45); --gl-tile: rgba(120,175,255,0.28); --gl-box: rgba(120,175,255,0.2); --gl-today: rgba(90,169,255,0.22);
        background: var(--gl-bg); color: #fff; border-radius: 20px; border: 1px solid var(--gl-border); box-shadow: var(--gl-shadow); }
      ha-card.gl { --sm-bg: transparent; --sm-panel: transparent; --sm-line: var(--gl-tile); --sm-box: var(--gl-box); --sm-text: #fff; --sm-dim: #b9c8e4; --sm-accent: #5aa9ff; }
      ha-card.gl .list { background: none; display: flex; flex-direction: column; gap: 6px; overflow: visible; }
      ha-card.gl .row { background: var(--gl-panel); border: 1px solid var(--gl-tile); border-radius: 12px; }
      ha-card.gl .row.first { border-top: 1px solid rgba(120,175,255,0.6); background: var(--gl-today); }
      ha-card.gl .sw { background: rgba(120,175,255,0.25); }
      ha-card.gl .sw.on { background: #5aa9ff; }
    </style>`;
  }
}
customElements.define("swiss-meteo-daily-card", SwissMeteoDailyCard);

class SwissMeteoDailyCardEditor extends SwissMeteoBaseEditor {}
SwissMeteoDailyCardEditor.defaults = { animated: true, size: "normal", days: 8, show_wind: false, show_sunshine: false, show_toggles: true, theme: "meteo" };
SwissMeteoDailyCardEditor.schema = [
  { name: "entity", required: true, selector: { entity: { domain: "weather" } } },
  { name: "title", selector: { text: {} } },
  { name: "days", selector: { number: { min: 1, max: 9, mode: "box" } } },
  { name: "show_wind", selector: { boolean: {} } },
  { name: "show_sunshine", selector: { boolean: {} } },
  { name: "show_toggles", selector: { boolean: {} } },
  { name: "theme", selector: { select: { mode: "dropdown", options: [{ value: "meteo", label: "Swiss Meteo" }, { value: "ha", label: "Home Assistant" }, { value: "glass", label: "Glass" }] } } },
  { name: "animated", selector: { boolean: {} } },
  { name: "size", selector: { select: { mode: "dropdown", options: [{ value: "small", label: "small" }, { value: "normal", label: "normal" }] } } },
];
customElements.define("swiss-meteo-daily-card-editor", SwissMeteoDailyCardEditor);

/* ------------------------------------------------------------------------
 * Map card — Switzerland with a pill per configured place: symbol, name,
 * low and high of the chosen day. The outline and the lakes come from
 * Natural Earth (public domain), projected equirectangular.
 * ---------------------------------------------------------------------- */

const MAP = {"W":1000.0,"H":668.6,"LON0":5.85,"LAT1":47.9,"KX":0.68423,"SX":310.9572,"ch":"M979.5,322.0 977.6,334.8 971.7,342.4 974.2,355.8 971.6,359.8 968.0,362.1 966.9,372.9 962.5,378.8 961.5,381.7 963.3,387.7 967.2,392.2 976.2,393.2 980.7,396.9 982.3,402.9 982.1,410.9 980.4,418.6 977.4,423.6 973.6,424.4 958.4,420.3 950.9,421.0 945.8,419.5 941.7,415.0 932.9,411.9 932.0,408.6 933.1,402.2 932.7,398.7 929.3,395.9 923.9,395.9 901.7,402.9 898.1,415.3 889.9,425.1 889.0,440.3 890.5,444.3 892.3,445.6 888.6,452.1 891.9,456.3 911.4,462.1 912.9,465.5 911.3,472.3 905.3,478.5 902.6,485.7 902.5,488.5 905.3,494.6 914.1,503.7 916.8,509.2 914.0,515.2 908.1,518.9 899.1,522.4 892.1,522.3 891.9,515.2 889.7,509.9 881.3,502.4 878.2,498.1 875.3,480.1 870.0,476.6 865.6,475.4 861.5,475.1 852.2,476.7 833.6,485.5 830.9,484.9 825.7,481.8 823.4,481.7 821.1,484.3 820.9,493.9 817.7,498.4 813.7,500.1 789.3,499.8 784.4,498.0 779.8,494.9 777.1,491.1 772.9,479.9 764.8,474.1 762.7,435.9 757.6,438.8 754.4,444.9 752.0,445.8 745.0,439.9 744.9,436.0 740.6,434.9 730.3,436.2 726.2,440.0 722.5,447.5 720.8,455.1 722.9,459.3 725.7,461.3 725.6,472.7 728.8,487.8 727.4,494.6 721.2,507.8 718.1,518.9 713.7,524.4 708.8,527.4 704.9,537.2 689.5,547.9 685.6,553.8 684.7,557.9 685.2,564.9 684.5,568.7 682.8,571.6 676.1,574.3 670.7,578.6 669.7,582.1 673.5,593.0 666.5,599.5 666.1,601.9 668.8,605.0 670.6,610.7 672.5,613.6 681.2,617.1 683.6,622.2 682.8,627.5 677.5,638.1 670.7,646.6 664.3,645.3 657.4,642.2 648.9,644.8 651.9,632.5 651.5,627.1 642.8,607.3 639.9,604.2 627.7,597.5 620.8,596.1 625.7,585.0 631.8,577.5 635.0,570.2 629.6,562.9 626.4,561.8 616.4,561.4 613.2,557.4 611.5,556.8 605.3,561.2 601.6,561.0 591.7,555.2 585.5,552.6 572.1,532.5 566.0,526.2 554.6,520.9 550.7,517.6 548.3,512.6 547.5,505.0 548.2,497.0 551.7,480.9 552.3,462.6 551.4,455.6 548.5,451.3 542.4,450.2 530.5,452.8 524.7,456.0 520.2,460.8 518.4,464.8 520.6,467.2 520.7,470.3 517.3,475.7 508.9,480.7 498.4,494.7 494.0,497.8 484.8,499.9 480.2,502.0 476.0,506.3 473.0,512.0 478.7,517.5 485.0,529.9 485.6,541.3 481.0,551.3 471.7,559.5 465.0,560.8 462.8,562.5 461.3,565.7 459.7,581.6 457.1,587.5 454.4,591.0 450.9,593.0 435.8,596.4 432.7,598.9 430.4,603.4 429.8,609.4 425.5,609.6 424.2,615.9 421.5,617.4 416.5,616.2 410.7,616.3 400.4,612.5 395.0,613.9 392.3,613.0 388.0,606.3 381.5,601.3 359.8,595.8 356.3,597.6 351.9,604.3 347.4,604.9 341.1,607.6 328.5,617.0 321.7,619.5 305.7,617.7 283.8,628.0 277.4,629.2 270.4,629.3 263.9,628.0 258.9,625.0 247.9,611.6 242.1,593.0 226.6,575.7 221.8,573.5 216.9,577.1 213.0,575.4 213.4,567.2 213.1,564.1 212.5,564.4 216.6,558.3 216.9,555.9 213.6,552.7 196.7,548.9 194.8,543.7 196.8,533.0 200.5,521.9 208.0,507.0 203.2,498.6 195.6,490.5 191.6,483.4 192.7,479.8 198.3,473.1 199.8,467.9 199.4,462.0 197.4,458.9 194.2,457.3 162.5,449.1 148.3,448.6 134.7,451.3 116.5,463.9 109.6,465.7 102.6,466.0 96.1,468.2 89.2,474.2 78.6,488.5 77.5,492.7 82.5,507.5 85.6,510.0 89.1,508.3 90.6,509.0 91.7,516.2 86.2,522.1 72.6,531.2 61.8,544.1 54.9,547.7 47.6,544.4 37.9,544.8 28.3,547.1 23.2,550.2 28.3,537.7 22.3,528.7 23.1,524.9 41.0,515.2 45.1,515.8 51.0,514.2 51.9,512.1 51.8,505.9 53.3,497.1 60.9,479.1 60.7,475.6 54.9,467.5 43.5,460.4 45.9,458.0 46.3,456.0 44.7,447.8 45.6,444.3 48.0,441.7 55.4,428.9 62.9,419.3 57.8,413.5 57.1,409.4 60.0,405.6 88.6,379.3 103.8,370.8 111.5,362.7 118.6,358.9 123.2,354.2 124.0,346.4 120.7,341.4 127.0,324.1 126.6,316.4 122.9,308.1 126.1,297.2 136.4,291.2 159.3,284.0 173.5,273.2 178.4,266.2 175.8,260.5 178.7,255.5 180.7,253.5 186.0,251.6 186.8,249.7 190.6,247.5 190.4,242.2 196.8,240.0 210.7,227.1 214.7,220.5 220.9,214.2 235.4,203.6 234.5,195.9 235.9,189.5 239.9,185.4 243.0,184.7 246.1,180.6 252.5,177.4 254.1,174.0 251.9,170.8 245.5,165.4 241.6,167.3 216.3,169.7 220.0,160.9 223.1,156.8 228.6,153.6 229.0,147.7 234.5,146.5 238.0,144.5 242.8,139.2 239.0,127.8 246.8,124.6 250.6,126.6 256.2,127.4 266.8,125.5 277.4,128.6 283.2,128.0 279.3,136.9 280.5,141.9 285.1,144.7 291.4,146.6 293.7,149.6 295.3,150.3 304.8,146.5 310.4,145.3 325.2,145.9 331.1,143.6 335.3,138.1 336.0,135.2 332.9,129.3 332.8,127.4 335.3,126.7 344.1,130.0 347.8,126.6 348.1,124.9 346.3,122.0 346.2,119.8 351.3,119.0 352.2,117.2 352.2,114.1 347.4,111.2 356.7,103.7 361.8,100.9 380.2,94.8 385.0,94.4 382.2,102.1 380.0,104.3 374.4,104.2 385.4,110.0 390.1,110.6 407.8,107.0 411.8,104.7 419.1,94.7 422.1,96.2 435.8,97.1 437.1,98.4 438.8,105.6 466.4,105.6 476.0,103.4 478.1,102.0 481.7,97.1 488.0,93.3 491.9,92.1 495.5,88.4 507.0,86.5 510.9,86.4 518.8,88.4 522.6,95.7 524.7,97.1 532.8,99.2 546.4,99.3 553.0,98.2 555.7,91.4 562.2,87.1 568.6,86.5 571.9,89.5 576.7,96.6 579.6,95.6 581.0,93.2 580.9,81.2 583.7,80.0 584.1,82.5 585.5,83.2 586.7,75.8 578.3,73.7 568.0,75.5 558.7,80.7 555.0,80.9 545.1,74.3 540.7,72.9 542.1,69.6 540.6,64.6 540.9,62.3 543.0,60.0 550.6,55.0 552.2,48.8 556.1,42.3 557.8,41.3 571.6,39.2 574.8,37.5 572.8,32.6 576.2,30.7 581.5,31.0 585.5,32.8 586.7,42.8 588.8,44.4 591.5,42.7 592.6,35.9 594.5,33.9 597.2,34.8 602.5,43.9 609.2,44.3 610.6,47.5 606.5,54.9 609.1,59.5 610.0,63.9 621.3,63.7 619.5,61.8 621.4,55.7 627.1,56.0 634.1,60.0 639.6,65.1 635.7,66.0 635.7,68.2 645.0,75.8 650.3,77.2 658.6,76.4 666.3,74.0 669.7,70.3 673.7,68.8 697.5,71.4 709.2,71.4 712.1,75.8 720.1,75.8 728.3,77.7 786.7,113.6 788.3,121.0 794.6,130.4 802.5,134.0 808.6,139.3 808.4,152.5 806.3,157.2 798.1,167.5 795.2,177.9 787.9,186.6 777.6,204.1 773.9,214.6 773.4,225.0 779.1,239.6 779.2,246.3 777.2,250.4 771.5,257.1 771.7,260.0 789.5,263.6 793.9,262.2 797.9,263.2 809.0,261.8 812.6,262.4 852.8,275.0 852.4,278.6 855.4,280.2 853.4,295.7 853.7,298.6 856.4,302.4 861.7,306.5 884.4,313.8 892.7,321.7 897.5,324.4 906.7,327.4 911.1,327.6 916.6,326.0 925.8,321.3 928.0,318.1 929.8,309.2 933.0,303.7 936.5,303.1 940.6,304.1 945.9,303.9 946.0,298.1 949.7,291.0 955.1,284.8 961.3,281.3 963.6,281.3 967.0,284.4 971.4,291.6 980.5,299.6 981.7,304.8 979.0,315.4 979.5,322.0Z","lakes":"M714.1,241.8 699.6,238.6 698.2,236.1 702.2,234.9 719.6,236.5 734.5,239.2 729.8,241.3 714.1,241.8ZM565.3,256.4 559.4,250.6 558.7,241.5 555.1,231.3 555.8,221.8 562.2,222.3 566.0,229.8 563.7,240.9 569.5,252.3 568.9,256.8 565.3,256.4ZM264.2,262.7 261.0,261.3 292.7,236.1 294.3,236.7 284.5,255.8 277.3,262.7 270.8,265.2 264.2,262.7ZM611.3,203.3 619.5,204.5 629.0,203.4 634.6,209.1 656.8,208.9 653.6,212.2 643.2,213.5 634.8,217.0 621.0,212.9 613.0,213.9 608.2,212.1 599.1,203.3 592.9,199.2 587.3,197.3 583.1,193.9 576.2,180.7 571.7,167.7 574.9,167.3 584.7,185.4 596.3,194.5 611.3,203.3ZM220.6,313.6 213.5,321.8 191.4,338.0 187.3,337.3 172.3,343.9 168.8,341.5 169.6,336.7 178.6,330.7 188.1,322.0 196.1,311.7 207.0,300.4 214.0,296.0 217.7,290.3 219.2,285.3 241.5,273.7 249.4,276.4 253.9,279.1 252.1,286.0 220.6,313.6ZM256.7,306.9 253.4,304.4 255.5,298.4 263.6,292.7 269.5,290.7 272.2,292.8 267.8,300.0 260.3,306.1 256.7,306.9ZM532.6,264.7 539.6,261.9 547.0,256.7 549.0,258.8 545.3,264.5 547.6,267.9 556.5,270.5 561.2,276.5 565.4,279.6 571.8,279.9 577.1,278.9 581.0,277.1 584.9,278.0 588.4,286.7 588.7,300.0 590.3,304.3 588.7,309.4 585.2,311.0 582.5,300.8 582.4,293.9 584.0,284.9 583.2,281.4 570.6,287.2 562.5,288.7 547.3,283.0 550.8,279.9 545.7,276.8 534.0,279.3 525.9,289.0 520.0,291.8 517.7,290.8 524.5,281.6 524.0,274.2 528.8,276.3 529.6,271.3 527.8,261.8 529.4,261.4 532.6,264.7ZM697.7,627.4 700.3,623.5 698.1,611.4 702.5,601.5 719.4,592.3 720.7,588.8 720.5,582.0 722.3,576.2 727.8,568.0 730.9,549.1 735.7,543.7 742.4,540.3 744.4,537.3 749.0,536.4 751.0,540.5 749.6,544.6 740.1,549.1 737.7,552.5 737.5,558.5 735.2,563.7 736.8,569.9 735.7,574.2 730.8,582.8 738.4,615.4 742.8,620.8 747.5,623.7 757.1,640.1 758.1,647.0 755.4,646.9 754.5,640.7 751.4,634.7 746.0,627.7 736.1,620.1 730.2,607.2 726.5,595.6 722.7,595.5 717.7,600.8 712.4,604.3 706.0,606.5 703.0,611.5 703.4,622.2 701.6,631.0 697.3,632.3 692.8,636.2 686.4,645.9 684.6,644.7 685.8,639.9 688.2,636.2 693.0,630.5 697.7,627.4ZM78.3,652.4 74.6,641.5 64.1,634.8 61.6,620.1 63.2,617.7 68.7,623.7 72.1,633.4 74.6,637.1 78.9,640.7 81.3,646.1 80.4,650.4 78.3,652.4ZM662.9,605.5 666.6,615.2 665.4,617.5 661.7,609.8 654.9,613.2 649.3,618.0 646.0,598.8 649.6,591.0 650.3,594.7 649.5,606.3 650.8,610.6 654.2,610.6 659.9,598.6 660.3,591.4 661.8,587.0 668.0,587.4 674.8,583.6 684.4,580.4 696.1,578.0 693.7,582.6 684.8,585.3 678.6,585.5 671.7,589.8 664.1,598.6 662.9,605.5ZM437.1,373.7 434.9,371.2 454.1,355.0 458.6,352.9 463.9,352.9 467.7,355.9 465.5,358.6 459.7,360.8 445.6,370.2 437.1,373.7ZM400.9,381.8 384.4,369.8 380.3,364.3 379.4,359.8 381.9,356.8 402.0,372.1 410.1,375.8 418.4,377.3 419.6,381.2 410.0,384.2 400.9,381.8ZM889.0,694.7 881.5,692.3 878.2,693.0 876.9,692.0 880.8,688.8 893.6,685.8 893.6,675.3 892.7,667.6 890.9,662.0 900.1,644.4 903.6,647.2 903.1,653.1 899.7,655.4 898.2,657.9 906.5,678.5 904.1,684.9 897.2,691.4 889.0,694.7ZM4.1,696.0 1.8,690.1 2.0,678.4 -5.9,652.3 -5.2,649.4 -1.4,649.3 2.5,654.7 7.8,669.8 6.6,672.8 7.9,676.2 9.6,690.7 7.7,697.1 4.1,696.0ZM217.3,448.2 226.9,453.4 230.9,459.3 226.4,465.1 216.5,465.7 180.3,459.3 138.2,463.6 133.9,469.9 118.8,477.2 115.7,481.6 113.6,482.6 111.9,481.8 107.5,475.3 94.6,474.5 82.4,493.7 70.8,516.6 60.3,527.2 61.8,522.3 64.5,518.9 66.0,507.2 69.5,497.5 99.7,450.6 103.1,447.4 107.0,445.5 121.1,443.7 137.2,431.2 140.6,429.9 159.1,428.4 163.9,429.3 217.3,448.2ZM823.1,109.9 826.0,112.4 828.6,118.2 817.0,118.2 814.1,124.6 808.3,124.6 807.0,123.9 806.6,121.1 805.3,120.6 799.6,124.6 796.4,124.6 793.4,123.9 787.8,120.6 780.4,126.6 775.4,128.1 754.9,110.7 751.2,101.3 749.2,99.2 714.2,78.6 709.1,71.3 714.1,70.8 713.9,67.9 709.1,60.9 704.6,47.6 701.8,43.7 698.1,41.1 685.8,35.0 678.7,27.7 677.0,24.6 685.5,25.9 707.7,41.8 715.1,43.7 718.4,54.5 738.8,67.8 742.8,69.0 756.0,70.0 767.4,75.7 774.1,76.5 778.1,80.2 781.2,89.4 784.6,93.6 787.8,95.3 796.7,97.0 805.3,101.3 814.1,107.6 823.1,109.9ZM684.3,55.0 692.3,62.0 697.3,71.3 673.6,68.7 669.7,70.2 666.2,73.9 658.4,76.4 650.1,77.1 644.9,75.7 652.1,75.7 656.4,72.1 667.3,66.4 671.2,60.9 658.1,51.6 659.4,47.8 660.9,47.4 664.1,50.1 671.2,52.2 671.2,50.1 666.7,47.8 666.7,45.9 684.3,55.0ZM637.5,538.2 638.1,539.5 636.5,542.8 623.4,554.3 616.2,562.0 615.3,570.9 617.7,585.4 614.5,592.5 610.7,596.6 595.4,607.9 589.1,614.9 586.5,620.1 586.0,627.3 589.7,638.4 589.7,644.6 587.9,648.6 579.8,654.8 578.8,659.5 580.3,663.4 589.5,676.2 587.7,677.2 583.9,674.8 580.6,671.1 575.7,661.3 574.2,655.8 578.1,647.3 579.7,636.8 578.0,631.2 568.3,622.6 562.3,610.2 564.6,608.5 572.5,611.7 576.7,611.9 588.4,604.8 601.8,587.6 605.6,584.5 609.3,578.8 609.3,574.7 606.5,565.6 606.5,562.2 608.7,556.5 613.5,550.2 626.6,539.7 634.3,537.4 637.5,538.2ZM1064.9,623.3 1067.6,628.2 1068.1,634.3 1066.5,641.3 1063.4,648.8 1036.2,693.3 1030.2,716.0 1029.7,722.7 1034.2,721.1 1034.7,726.0 1038.6,740.6 1032.8,760.7 1032.1,762.0 1027.7,759.6 1022.5,758.9 1017.1,756.6 1013.2,752.1 1012.4,744.9 1011.2,752.2 1007.0,755.0 1002.0,754.3 997.7,751.2 999.3,749.1 995.8,747.2 991.8,746.9 991.8,744.9 993.5,744.3 1003.7,733.7 1005.0,731.0 1001.2,721.0 1005.0,719.2 1003.8,715.6 1001.5,713.4 994.8,712.7 1011.2,702.1 1016.6,695.7 1035.0,678.8 1038.2,674.7 1045.4,657.1 1049.6,653.0 1058.3,639.4 1062.1,626.7 1064.9,623.3Z"};

function mapXY(lat, lon) {
  const x = ((lon - MAP.LON0) * MAP.KX * MAP.SX) / MAP.W;
  const y = ((MAP.LAT1 - lat) * MAP.SX) / MAP.H;
  return [Math.min(0.97, Math.max(0.03, x)), Math.min(0.97, Math.max(0.03, y))];
}

class SwissMeteoMapCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._daily = {};
    this._feeds = new ForecastFeeds((entity, _type, forecast) => {
      this._daily[entity] = forecast;
      this._render();
    });
    this._lastStamp = null;
  }
  setConfig(config) {
    this._config = { day: 0, show_names: true, theme: "meteo", ...(config || {}) };
    this._render();
  }
  static getConfigElement() {
    return document.createElement("swiss-meteo-map-card-editor");
  }
  static getStubConfig() {
    return { day: 0 };
  }
  getCardSize() {
    return 6;
  }
  _entities() {
    const configured = this._config.entities;
    if (Array.isArray(configured) && configured.length) return configured.map((e) => (typeof e === "string" ? e : e.entity)).filter(Boolean);
    return Object.keys(this._hass.states).filter((e) => e.startsWith("weather.swiss_meteo")).sort();
  }
  set hass(hass) {
    this._hass = hass;
    if (!this._config) return;
    const ents = this._entities();
    this._follow(ents);
    const stamp = ents.map((e) => (hass.states[e] ? hass.states[e].last_updated : "x")).join("|");
    if (stamp !== this._lastStamp) {
      this._lastStamp = stamp;
      this._render();
    }
  }
  connectedCallback() {
    if (this._hass && this._config) this.hass = this._hass;
  }
  disconnectedCallback() {
    this._feeds.close();
    this._daily = {};
  }
  // The daily forecast of every place shown; what is no longer shown is let go of.
  _follow(ents) {
    for (const e of Object.keys(this._daily)) {
      if (!ents.includes(e)) delete this._daily[e];
    }
    this._feeds.sync(this._hass, ents.map((e) => [e, "daily"]));
  }
  _render() {
    if (!this._hass || !this._config) return;
    const hass = this._hass;
    const l = lang(hass);
    const dayIdx = Math.max(0, Math.min(8, Number(this._config.day) || 0));
    const ents = this._entities();
    let date = null;
    const pills = [];
    for (const e of ents) {
      const s = hass.states[e];
      if (!s || s.attributes.latitude == null || s.attributes.longitude == null) continue;
      const rows = this._daily[e] || [];
      const r = rows[dayIdx];
      if (r && !date) date = new Date(r.datetime);
      const [x, y] = mapXY(Number(s.attributes.latitude), Number(s.attributes.longitude));
      const icon = r ? iconFor(r.symbol, r.condition, false, this._config.animated) : iconFor(s.attributes.symbol, s.state, false, this._config.animated);
      const rawName = this._config.show_names ? String(s.attributes.point_name || s.attributes.friendly_name || "") : "";
      // size in map percent: icon 11 cqw, body padding, the name or the two boxes
      const w = 11 + 6 + Math.max(12, rawName.length * 1.75);
      pills.push({ e, x: x * 100, y: y * 100, x0: x * 100, y0: y * 100, w, h: 11 * (MAP.W / MAP.H), icon, name: esc(rawName), lo: fmt(r ? r.templow : null), hi: fmt(r ? r.temperature : null) });
    }
    // pills that overlap are pushed down, one below the other
    pills.sort((a, b) => a.y - b.y || a.x - b.x);
    for (let pass = 0; pass < 4; pass++) {
      for (let i = 0; i < pills.length; i++) {
        for (let j = i + 1; j < pills.length; j++) {
          const a = pills[i], b = pills[j];
          const dx = Math.abs(a.x + 0.34 * a.w - (b.x + 0.34 * b.w));
          const dy = Math.abs(a.y - b.y);
          if (dx < (a.w + b.w) / 2 && dy < a.h) b.y = a.y + a.h + 1;
        }
      }
    }
    for (const p of pills) p.y = Math.max(p.h / 2 + 1, Math.min(100 - p.h / 2 - 1, p.y));
    const leaders = pills
      .filter((p) => Math.abs(p.y - p.y0) > 2 || Math.abs(p.x - p.x0) > 2)
      .map((p) => `<line class="lead" x1="${((p.x0 / 100) * MAP.W).toFixed(1)}" y1="${((p.y0 / 100) * MAP.H).toFixed(1)}" x2="${((p.x / 100) * MAP.W).toFixed(1)}" y2="${((p.y / 100) * MAP.H).toFixed(1)}" /><circle class="anchor" cx="${((p.x0 / 100) * MAP.W).toFixed(1)}" cy="${((p.y0 / 100) * MAP.H).toFixed(1)}" r="5" />`)
      .join("");
    const pillHtml = pills.map((p) => `<div class="pill" style="left:${p.x.toFixed(2)}%;top:${p.y.toFixed(2)}%" data-e="${esc(p.e)}">
        <img src="${p.icon}" alt="" />
        <div class="body">${p.name ? `<div class="name">${p.name}</div>` : ""}<div class="t"><span>${p.lo}°</span><span>${p.hi}°</span></div></div>
      </div>`);
    let title = this._config.title;
    if (!title) {
      const when = dayIdx === 0 ? LL(hass, "map_today") : dayIdx === 1 ? LL(hass, "map_tomorrow") : date ? date.toLocaleDateString(l, { weekday: "long" }) : "";
      const ds = date ? date.toLocaleDateString(l, { day: "numeric", month: "long", year: "numeric" }) : "";
      title = `${LL(hass, "map_title")} ${when}${ds ? ", " + ds : ""}`;
    }
    const empty = ents.length ? "" : `<div class="empty">${esc(LL(hass, "no_entities"))}</div>`;
    this.shadowRoot.innerHTML = `${this._style()}<ha-card class="${this._config.theme === "ha" ? "ha" : this._config.theme === "glass" ? "meteo gl" : "meteo"}">
      <div class="map">
        <svg viewBox="0 0 ${MAP.W} ${MAP.H}" preserveAspectRatio="none">
          <defs><clipPath id="ch"><path d="${MAP.ch}" /></clipPath>
          <filter id="sh" x="-5%" y="-5%" width="115%" height="115%"><feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="#000" flood-opacity="0.45" /></filter></defs>
          <path class="land" d="${MAP.ch}" filter="url(#sh)" />
          <g clip-path="url(#ch)"><path class="lake" d="${MAP.lakes}" /></g>
          <path class="border" d="${MAP.ch}" />
          ${leaders}
        </svg>
        <div class="title">${esc(title)}</div>
        ${pillHtml.join("")}
        ${empty}
        <div class="info" title="${esc(LL(hass, "source"))}">i</div>
      </div>
    </ha-card>`;
    for (const p of this.shadowRoot.querySelectorAll(".pill")) {
      p.addEventListener("click", () => {
        const ev = new Event("hass-more-info", { bubbles: true, composed: true });
        ev.detail = { entityId: p.dataset.e };
        this.dispatchEvent(ev);
      });
    }
  }
  _style() {
    return `<style>
      :host { display: block; }
      ha-card { overflow: hidden; background: #4b5661; color: #fff; }
      ha-card.ha { background: var(--card-background-color); color: var(--primary-text-color); }
      .map { position: relative; width: 100%; aspect-ratio: ${MAP.W} / ${MAP.H}; background: radial-gradient(ellipse at 50% 40%, #5a6773 0%, #414b55 70%, #39424b 100%); container-type: inline-size; }
      ha-card.ha .map { background: var(--secondary-background-color, rgba(128,128,128,0.12)); }
      ha-card.ha .land { fill: rgba(128,128,128,0.3); }
      ha-card.ha .lake { fill: rgba(74,144,217,0.45); }
      ha-card.ha .border { stroke: var(--primary-text-color); opacity: 0.35; }
      ha-card.ha .title { text-shadow: none; }
      ha-card.ha .pill .body { background: var(--primary-color, #1f5fd6); color: var(--text-primary-color, #fff); }
      ha-card.ha .pill .t span { background: rgba(0,0,0,0.25); }
      ha-card.ha .info { border-color: var(--secondary-text-color); color: var(--secondary-text-color); }
      .map svg { position: absolute; inset: 0; width: 100%; height: 100%; }
      .land { fill: #86c3a1; }
      .lake { fill: #a9d9f3; }
      .border { fill: none; stroke: #d6efe0; stroke-width: 1.2; opacity: 0.6; }
      .lead { stroke: #fff; stroke-width: 2; opacity: 0.8; }
      .anchor { fill: #2f6cf0; stroke: #fff; stroke-width: 2; }
      .title { position: absolute; left: 4%; top: 4%; font-weight: 700; font-size: 4.2cqw; text-shadow: 0 1px 3px rgba(0,0,0,0.5); }
      .pill { position: absolute; transform: translate(-16%, -50%); display: flex; align-items: center; cursor: pointer; filter: drop-shadow(0 3px 4px rgba(0,0,0,0.45)); }
      .pill img { width: 11cqw; height: 11cqw; margin-right: -3.5cqw; position: relative; z-index: 1; }
      .pill .body { background: linear-gradient(180deg, #2f6cf0 0%, #1f4fd2 100%); border-radius: 2.2cqw; padding: 0.8cqw 1.6cqw 0.8cqw 4.4cqw; display: flex; flex-direction: column; gap: 0.4cqw; }
      .pill .name { font-size: 3.1cqw; font-weight: 500; line-height: 1.1; white-space: nowrap; }
      .pill .t { display: flex; gap: 0.6cqw; }
      .pill .t span { background: #1a3fb2; border-radius: 0.6cqw; padding: 0.3cqw 1cqw; font-size: 2.9cqw; min-width: 4.5cqw; text-align: center; }
      .empty { position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); background: rgba(0,0,0,0.5); padding: 8px 12px; border-radius: 6px; font-size: 0.9em; }
      ha-card.gl { --gl-bg: linear-gradient(165deg, #152c56 0%, #0c1b38 55%, #0a152d 100%); --gl-border: rgba(120,175,255,0.45);
        --gl-shadow: 0 0 0 1px rgba(120,175,255,0.12), 0 0 26px rgba(80,140,255,0.22), 0 12px 36px rgba(0,0,0,0.5);
        --gl-panel: rgba(30,60,115,0.45); --gl-tile: rgba(120,175,255,0.28); --gl-box: rgba(120,175,255,0.2); --gl-today: rgba(90,169,255,0.22);
        background: var(--gl-bg); color: #fff; border-radius: 20px; border: 1px solid var(--gl-border); box-shadow: var(--gl-shadow); }
      ha-card.gl .map { background: radial-gradient(ellipse at 50% 40%, rgba(60,110,200,0.35) 0%, rgba(20,40,80,0.15) 70%, rgba(0,0,0,0) 100%); }
      ha-card.gl .land { fill: rgba(120,175,255,0.22); }
      ha-card.gl .lake { fill: rgba(125,196,255,0.6); }
      ha-card.gl .border { stroke: rgba(160,200,255,0.9); opacity: 0.8; }
      ha-card.gl .pill .body { background: linear-gradient(180deg, #4f9cf5 0%, #2d6fd6 100%); border: 1px solid rgba(180,215,255,0.5); }
      ha-card.gl .pill .t span { background: rgba(10,30,70,0.5); }
      .info { position: absolute; right: 3%; bottom: 4%; width: 3.6cqw; height: 3.6cqw; border-radius: 50%; border: 0.3cqw solid rgba(255,255,255,0.7); font-size: 2.6cqw; line-height: 3.3cqw; text-align: center; opacity: 0.8; font-family: serif; font-weight: 700; }
    </style>`;
  }
}
customElements.define("swiss-meteo-map-card", SwissMeteoMapCard);

class SwissMeteoMapCardEditor extends SwissMeteoBaseEditor {}
SwissMeteoMapCardEditor.defaults = { animated: true, day: 0, show_names: true };
SwissMeteoMapCardEditor.schema = [
  { name: "entities", selector: { entity: { domain: "weather", multiple: true } } },
  { name: "title", selector: { text: {} } },
  { name: "day", selector: { number: { min: 0, max: 8, mode: "box" } } },
  { name: "show_names", selector: { boolean: {} } },
  { name: "animated", selector: { boolean: {} } },
  { name: "theme", selector: { select: { mode: "dropdown", options: [{ value: "meteo", label: "Swiss Meteo" }, { value: "ha", label: "Home Assistant" }, { value: "glass", label: "Glass" }] } } },
];
customElements.define("swiss-meteo-map-card-editor", SwissMeteoMapCardEditor);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "swiss-meteo-daily-card",
  name: "Swiss Meteo – daily list",
  description: "Nine-day list in the MeteoSwiss look: symbol, low/high, precipitation with range, wind and sunshine.",
  preview: true,
});
window.customCards.push({
  type: "swiss-meteo-map-card",
  name: "Swiss Meteo – map",
  description: "Switzerland with a forecast pill for every configured place.",
  preview: true,
});

window.customCards = window.customCards || [];
window.customCards.push({
  type: "swiss-meteo-card",
  name: "Swiss Meteo",
  description: "MeteoSwiss forecast: current values, hourly chart with uncertainty, nine-day strip.",
  preview: true,
});

/* ------------------------------------------------------------------------
 * Forecast card — the drop-in for Home Assistant's own weather-forecast
 * card (same options: forecast_type, show_current, show_forecast), drawn
 * in the MeteoSwiss look: the current conditions on top, below a row of
 * days (symbol, low and high in boxes, precipitation) or hours (symbol,
 * temperature, precipitation).
 * ---------------------------------------------------------------------- */

class SwissMeteoForecastCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._forecast = null;
    this._feeds = new ForecastFeeds((_entity, _type, forecast) => {
      this._forecast = forecast;
      this._render();
    });
    this._lastState = null;
  }
  setConfig(config) {
    if (!config || !config.entity) throw new Error("entity is required");
    this._config = { forecast_type: "daily", show_current: true, show_forecast: true, columns: 0, size: "normal", animated: true, theme: "meteo", ...config };
    this._feeds.close(); // asked for anew with the next hass
    this._forecast = null;
    this._render();
  }
  static getConfigElement() {
    return document.createElement("swiss-meteo-forecast-card-editor");
  }
  static getStubConfig(hass, entities) {
    const entity = stubEntity(hass, entities);
    return { entity, forecast_type: "daily" };
  }
  getCardSize() {
    return (this._config.show_current ? 2 : 0) + (this._config.show_forecast ? 3 : 0);
  }
  set hass(hass) {
    this._hass = hass;
    this._follow();
    const state = hass.states[this._config.entity];
    const warn = this._config.show_warnings !== false ? hass.states[warningEntity(hass, this._config) || ""] : null;
    const stamp = (state ? state.last_updated : "none") + (warn ? "|" + warn.last_updated : "");
    if (stamp !== this._lastState) {
      this._lastState = stamp;
      this._render();
    }
  }
  connectedCallback() {
    this._follow();
    observeWidth(this);
  }
  disconnectedCallback() {
    this._feeds.close();
  }
  _follow() {
    if (!this._hass || !this._config) return;
    this._feeds.sync(this._hass, [[this._config.entity, this._config.forecast_type === "hourly" ? "hourly" : "daily"]]);
  }
  _render() {
    if (!this._hass || !this._config) return;
    const hass = this._hass;
    const l = lang(hass);
    const state = hass.states[this._config.entity];
    const a = state ? state.attributes : {};
    const hourly = this._config.forecast_type === "hourly";
    const cls = (this._config.theme === "ha" ? "" : this._config.theme === "glass" ? "meteo gl" : "meteo") + (["small", "large", "xl"].includes(this._config.size) ? " " + this._config.size : "");
    let title = this._config.name || this._config.title;
    let asl = "";
    if (!title) {
      title = a.point_name || a.friendly_name || this._config.entity;
      if (a.point_name && a.elevation != null) asl = `<span class="asl">${fmt(a.elevation)} ${esc(ASL[l] || ASL.en)}</span>`;
    }
    if (!state || state.state === "unavailable") {
      this.shadowRoot.innerHTML = `${this._style()}<ha-card class="${cls}"><div class="title">${esc(title)}</div><div class="empty">${esc(L(hass, "unavailable"))}</div></ha-card>`;
      return;
    }
    const parts = [this._style(), `<ha-card class="${cls}"><div class="wrap">`];
    if (this._config.show_current) {
      const night = isNightAt(new Date(), hass);
      const conditionText = hass.localize ? hass.localize(`component.weather.entity_component._.state.${state.state}`) || state.state : state.state;
      const secondary = [];
      if (a.humidity != null) secondary.push(`${esc(L(hass, "humidity"))} ${fmt(a.humidity)} %`);
      if (a.wind_speed != null) secondary.push(`${esc(L(hass, "wind"))} ${fmt(a.wind_speed)} ${esc(a.wind_speed_unit || "km/h")}`);
      if (a.precipitation_probability != null) secondary.push(`${esc(L(hass, "rain_prob"))} ${fmt(a.precipitation_probability)} %`);
      parts.push(`<div class="current">
        <img class="big" src="${iconFor(a.symbol, state.state, night, this._config.animated)}" alt="${esc(state.state)}" />
        <div class="now">
          <div class="title">${esc(title)}${asl}</div>
          <div class="cond">${esc(conditionText)}</div>
          <div class="sec">${secondary.map((s) => `<span>${s}</span>`).join(" · ")}</div>
        </div>
        <div class="temp">${fmt(a.temperature, 1)}<span class="unit">${esc(a.temperature_unit || "°C")}</span></div>
      </div>`);
    } else {
      parts.push(`<div class="title small">${esc(title)}</div>`);
    }
    parts.push(warningRows(hass, this._config));
    if (this._config.show_forecast && this._forecast && this._forecast.length) {
      const wanted = Number(this._config.columns) || autoColumns(this, hourly ? 8 : 7, (hourly ? 50 : 62) * fsOf(this._config) + (this._config.theme === "glass" ? 8 : 0));
      const rows = this._forecast.slice(0, Math.max(3, Math.min(hourly ? 24 : 9, wanted)));
      const cells = rows.map((r, i) => {
        const d = new Date(r.datetime);
        if (hourly) {
          const label = axisTime(d, l, hass);
          const icon = iconFor(r.symbol, r.condition, isNightAt(d, hass), this._config.animated);
          const rain = r.precipitation != null && r.precipitation > 0 ? `<div class="rain">${fmt(r.precipitation, 1)} mm</div>` : `<div class="rain dry">${r.precipitation_probability != null ? fmt(r.precipitation_probability) + " %" : "–"}</div>`;
          return `<div class="col${d.getHours() === 0 && i > 0 ? " daybreak" : ""}"><div class="lbl">${esc(label)}</div><img src="${icon}" alt="" /><div class="t one">${fmt(r.temperature)}°</div>${rain}</div>`;
        }
        const label = i === 0 && d.toDateString() === new Date().toDateString() ? L(hass, "today") : d.toLocaleDateString(l, { weekday: "short" }).replace(/\.$/, "");
        const icon = iconFor(r.symbol, r.condition, false, this._config.animated);
        const rain = r.precipitation != null ? `<div class="rain${r.precipitation > 0 ? "" : " dry"}">${fmt(r.precipitation, 0)} mm</div>` : "";
        return `<div class="col"><div class="lbl">${esc(label)}</div><img src="${icon}" alt="" /><div class="t"><span class="lo">${fmt(r.templow)}°</span><span class="hi">${fmt(r.temperature)}°</span></div>${rain}</div>`;
      });
      parts.push(`<div class="row ${hourly ? "hourly" : "daily"}">${cells.join("")}</div>`);
    }
    parts.push("</div></ha-card>");
    this.shadowRoot.innerHTML = parts.join("");
    this.shadowRoot.querySelector(".warns")?.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const e2 = new Event("hass-more-info", { bubbles: true, composed: true });
      e2.detail = { entityId: ev.currentTarget.dataset.entity };
      this.dispatchEvent(e2);
    });
    this.shadowRoot.querySelector(".current, .title")?.addEventListener("click", () => {
      const ev = new Event("hass-more-info", { bubbles: true, composed: true });
      ev.detail = { entityId: this._config.entity };
      this.dispatchEvent(ev);
    });
  }
  _style() {
    return `<style>
      :host { display: block; }
      ha-card { padding: 14px 16px 12px; overflow: hidden;
        --sm-text: var(--primary-text-color); --sm-dim: var(--secondary-text-color); --sm-panel: var(--secondary-background-color, rgba(128,128,128,0.08));
        --sm-box: rgba(128,128,128,0.18); --sm-rain: var(--swiss-meteo-rain, #4a90d9); }
      ha-card.meteo { background: #1c2733; color: #fff; --sm-text: #fff; --sm-dim: #c3ccd6; --sm-panel: #2b3a4b; --sm-box: #4a5f75; --sm-rain: #9fd0f5; }
      ha-card { --ico-big: 84px; --ico-row: 46px; --fs: 1; }
      ha-card.small { --ico-big: 64px; --ico-row: 38px; --fs: 0.86; padding: 10px 12px 8px; }
      ha-card.small .row { margin-top: 8px; }
      ha-card.small .col { padding: 0; }
      ha-card.large { --ico-big: 112px; --ico-row: 64px; --fs: 1.22; }
      ha-card.xl { --ico-big: 144px; --ico-row: 84px; --fs: 1.45; }
      ha-card { display: block; container-type: inline-size; }
      @container (max-width: 300px) { .wrap { --ico-big: 64px; --ico-row: 40px; --fs: 0.9; } .current { grid-template-columns: var(--ico-big) minmax(0, 1fr); } .temp { grid-column: 1 / -1; justify-self: end; } }
      .empty { opacity: 0.7; padding: 8px 0; }
      .current { display: grid; grid-template-columns: var(--ico-big) minmax(0, 1fr) auto; gap: 12px; align-items: center; cursor: pointer; }
      .current .big { width: var(--ico-big); height: var(--ico-big); }
      .title { font-size: calc(1.25em * min(var(--fs), 1.2)); font-weight: 700; line-height: 1.15; color: var(--sm-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      .title .asl { font-size: 0.68em; font-weight: 400; color: var(--sm-dim); margin-left: 0.45em; }
      .title.small { cursor: pointer; margin-bottom: 8px; }
      .cond { font-size: calc(0.95em * var(--fs)); margin-top: 2px; color: var(--sm-text); }
      .sec { font-size: calc(0.8em * var(--fs)); color: var(--sm-dim); margin-top: 2px; }
      .sec span { white-space: nowrap; }
      .temp { font-size: calc(2.6em * var(--fs)); font-weight: 300; line-height: 1; color: var(--sm-text); white-space: nowrap; }
      .temp .unit { font-size: 0.45em; margin-left: 2px; vertical-align: top; }
      .row { display: flex; gap: 2px; margin-top: 12px; overflow-x: auto; scrollbar-width: thin; }
      ha-card.meteo .row { background: var(--sm-panel); border-radius: 4px; padding: 8px 4px; }
      .col { flex: 1 1 0; min-width: calc(54px * var(--fs)); text-align: center; padding: 2px 0; color: var(--sm-text); }
      .row.daily .col { min-width: calc(40px * var(--fs)); }
      .col.daybreak { border-left: 1px solid rgba(255,255,255,0.25); }
      ha-card:not(.meteo) .col.daybreak { border-left: 1px solid var(--divider-color, #666); }
      .col img { width: var(--ico-row); height: var(--ico-row); }
      .lbl { font-size: calc(0.8em * var(--fs)); color: var(--sm-dim); }
      .t { display: flex; flex-wrap: wrap; justify-content: center; gap: 3px; margin: 2px 0; }
      .t span { border-radius: 3px; padding: 3px 0; min-width: 2.2em; font-size: calc(0.9em * var(--fs)); }
      ha-card.meteo .t span { background: var(--sm-box); }
      ha-card:not(.meteo) .t .lo { opacity: 0.6; }
      ha-card:not(.meteo) .t .hi { font-weight: 500; }
      .t.one { font-size: calc(1.05em * var(--fs)); }
      .rain { font-size: calc(0.78em * var(--fs)); color: var(--sm-rain); }
      .rain.dry { color: var(--sm-dim); opacity: 0.8; }
${WARN_CSS}
      ha-card.gl { --gl-bg: linear-gradient(165deg, #152c56 0%, #0c1b38 55%, #0a152d 100%); --gl-border: rgba(120,175,255,0.45);
        --gl-shadow: 0 0 0 1px rgba(120,175,255,0.12), 0 0 26px rgba(80,140,255,0.22), 0 12px 36px rgba(0,0,0,0.5);
        --gl-panel: rgba(30,60,115,0.45); --gl-tile: rgba(120,175,255,0.28); --gl-box: rgba(120,175,255,0.2); --gl-today: rgba(90,169,255,0.22);
        background: var(--gl-bg); color: #fff; border-radius: 20px; border: 1px solid var(--gl-border); box-shadow: var(--gl-shadow); }
      ha-card.gl { --sm-panel: var(--gl-panel); --sm-box: var(--gl-box); --sm-dim: #b9c8e4; --sm-rain: #7dc4ff; }
      ha-card.gl .row { background: none; padding: 0; gap: 6px; }
      ha-card.gl .col { background: var(--gl-panel); border: 1px solid var(--gl-tile); border-radius: 12px; padding: 6px 0; }
      ha-card.gl .col:first-child { background: var(--gl-today); border-color: rgba(120,175,255,0.6); }
      ha-card.gl .col.daybreak { border-left: 1px solid var(--gl-tile); }
      ha-card.gl .t span { background: var(--gl-box); }
    </style>`;
  }
}
customElements.define("swiss-meteo-forecast-card", SwissMeteoForecastCard);

class SwissMeteoForecastCardEditor extends SwissMeteoBaseEditor {}
SwissMeteoForecastCardEditor.defaults = { forecast_type: "daily", show_current: true, show_forecast: true, size: "normal", animated: true, theme: "meteo" };
SwissMeteoForecastCardEditor.schema = [
  { name: "entity", required: true, selector: { entity: { domain: "weather" } } },
  { name: "name", selector: { text: {} } },
  { name: "forecast_type", selector: { select: { mode: "dropdown", options: [{ value: "daily", label: "daily" }, { value: "hourly", label: "hourly" }] } } },
  { name: "columns", selector: { number: { min: 0, max: 24, mode: "box" } } },
  { name: "show_current", selector: { boolean: {} } },
  { name: "show_forecast", selector: { boolean: {} } },
  { name: "size", selector: { select: { mode: "dropdown", options: [{ value: "small", label: "small" }, { value: "normal", label: "normal" }, { value: "large", label: "large" }, { value: "xl", label: "XL" }] } } },
  { name: "animated", selector: { boolean: {} } },
  { name: "theme", selector: { select: { mode: "dropdown", options: [{ value: "meteo", label: "Swiss Meteo" }, { value: "ha", label: "Home Assistant" }, { value: "glass", label: "Glass" }] } } },
  { name: "show_warnings", selector: { boolean: {} } },
];
customElements.define("swiss-meteo-forecast-card-editor", SwissMeteoForecastCardEditor);

window.customCards.push({
  type: "swiss-meteo-forecast-card",
  name: "Swiss Meteo – forecast",
  description: "The weather-forecast card in the MeteoSwiss look: current conditions and a row of days or hours.",
  preview: true,
});

/* ------------------------------------------------------------------------
 * Sky card — the glass panel of the Swiss Meteo banner: place and
 * condition, the big temperature with the symbol, a row of details and
 * a row of days or hours, on the blue sky gradient with the mountain
 * silhouette (or as the panel alone, for dashboards of your own).
 * ---------------------------------------------------------------------- */

const SKY_MOUNTAINS = "M0 170 L140 90 L230 140 L380 40 L520 150 L640 95 L760 160 L900 70 L1050 150 L1160 110 L1280 160 L1280 220 L0 220Z";

class SwissMeteoSkyCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._forecast = null;
    this._feeds = new ForecastFeeds((_entity, _type, forecast) => {
      this._forecast = forecast;
      this._render();
    });
    this._lastState = null;
  }
  setConfig(config) {
    if (!config || !config.entity) throw new Error("entity is required");
    this._config = { forecast_type: "daily", show_current: true, show_details: true, show_forecast: true, columns: 0, size: "normal", animated: true, background: "sky", theme: "meteo", ...config };
    this._feeds.close(); // asked for anew with the next hass
    this._forecast = null;
    this._render();
  }
  static getConfigElement() {
    return document.createElement("swiss-meteo-sky-card-editor");
  }
  static getStubConfig(hass, entities) {
    const entity = stubEntity(hass, entities);
    return { entity, forecast_type: "daily" };
  }
  getCardSize() {
    return (this._config.show_current ? 2 : 0) + (this._config.show_details ? 1 : 0) + (this._config.show_forecast ? 2 : 0);
  }
  set hass(hass) {
    this._hass = hass;
    this._follow();
    const state = hass.states[this._config.entity];
    const warn = this._config.show_warnings !== false ? hass.states[warningEntity(hass, this._config) || ""] : null;
    const stamp = (state ? state.last_updated : "none") + (warn ? "|" + warn.last_updated : "");
    if (stamp !== this._lastState) {
      this._lastState = stamp;
      this._render();
    }
  }
  connectedCallback() {
    this._follow();
    observeWidth(this);
  }
  disconnectedCallback() {
    this._feeds.close();
  }
  _follow() {
    if (!this._hass || !this._config) return;
    this._feeds.sync(this._hass, [[this._config.entity, this._config.forecast_type === "hourly" ? "hourly" : "daily"]]);
  }
  _render() {
    if (!this._hass || !this._config) return;
    const hass = this._hass;
    const l = lang(hass);
    const state = hass.states[this._config.entity];
    const a = state ? state.attributes : {};
    const hourly = this._config.forecast_type === "hourly";
    const cls = (this._config.background === "panel" ? "panel" : "sky") + (this._config.theme === "sky" ? " blue" : this._config.theme === "ha" ? " ha" : this._config.theme === "glass" ? " gl" : "") + (["small", "large", "xl"].includes(this._config.size) ? " " + this._config.size : "");
    const name = this._config.name || this._config.title || a.point_name || a.friendly_name || this._config.entity;
    const sky = cls === "sky" ? `<svg class="mtn" viewBox="0 0 1280 220" preserveAspectRatio="none"><path d="${SKY_MOUNTAINS}" /></svg>` : "";
    if (!state || state.state === "unavailable") {
      this.shadowRoot.innerHTML = `${this._style()}<ha-card class="${cls}">${sky}<div class="glass"><div class="loc">${esc(name)}</div><div class="cond">${esc(L(hass, "unavailable"))}</div></div></ha-card>`;
      return;
    }
    const parts = [this._style(), `<ha-card class="${cls}">${sky}<div class="glass">`];
    if (this._config.show_current) {
      const night = isNightAt(new Date(), hass);
      const conditionText = hass.localize ? hass.localize(`component.weather.entity_component._.state.${state.state}`) || state.state : state.state;
      parts.push(`<div class="top">
        <div class="who"><div class="loc">${esc(name)}</div><div class="cond">${esc(conditionText)}</div></div>
        <div class="big"><img src="${iconFor(a.symbol, state.state, night, this._config.animated)}" alt="${esc(state.state)}" /><div class="tmp">${fmt(a.temperature)}°</div></div>
      </div>`);
    } else {
      parts.push(`<div class="top"><div class="who"><div class="loc">${esc(name)}</div></div></div>`);
    }
    parts.push(warningRows(hass, this._config));
    if (this._config.show_details) {
      const det = [];
      if (a.humidity != null) det.push(["humidity", `${fmt(a.humidity)} %`]);
      if (a.wind_speed != null) det.push(["wind", `${fmt(a.wind_speed)} ${esc(a.wind_speed_unit || "km/h")} ${bearingArrow(a.wind_bearing)}`]);
      const next = this._forecast && this._forecast.length ? this._forecast[0] : null;
      if (next && next.precipitation != null) det.push(["raindrops", `${fmt(next.precipitation, 1)} mm`]);
      else if (a.precipitation_probability != null) det.push(["umbrella", `${fmt(a.precipitation_probability)} %`]);
      if (det.length) parts.push(`<div class="det">${det.map(([ic, v]) => `<span><img src="${iconUrl(ic, this._config.animated)}" alt="" />${v}</span>`).join("")}</div>`);
    }
    if (this._config.show_forecast && this._forecast && this._forecast.length) {
      const wanted = Number(this._config.columns) || autoColumns(this, hourly ? 6 : 5, (hourly ? 50 : 56) * fsOf(this._config) + (this._config.theme === "glass" ? 6 : 0));
      const rows = this._forecast.slice(0, Math.max(3, Math.min(hourly ? 24 : 9, wanted)));
      const cells = rows.map((r, i) => {
        const d = new Date(r.datetime);
        if (hourly) {
          const label = axisTime(d, l, hass);
          const icon = iconFor(r.symbol, r.condition, isNightAt(d, hass), this._config.animated);
          const sub = r.precipitation != null && r.precipitation > 0 ? `${fmt(r.precipitation, 1)} mm` : r.precipitation_probability != null ? `${fmt(r.precipitation_probability)} %` : "";
          return `<div class="d"><div class="dn">${esc(label)}</div><img src="${icon}" alt="" /><div class="hi">${fmt(r.temperature)}°</div><div class="lo">${esc(sub)}</div></div>`;
        }
        const label = i === 0 && d.toDateString() === new Date().toDateString() ? L(hass, "today") : d.toLocaleDateString(l, { weekday: "short" }).replace(/\.$/, "");
        const icon = iconFor(r.symbol, r.condition, false, this._config.animated);
        return `<div class="d"><div class="dn">${esc(label)}</div><img src="${icon}" alt="" /><div class="hi">${fmt(r.temperature)}°</div><div class="lo">${fmt(r.templow)}°</div></div>`;
      });
      parts.push(`<div class="fc">${cells.join("")}</div>`);
    }
    parts.push("</div></ha-card>");
    this.shadowRoot.innerHTML = parts.join("");
    this.shadowRoot.querySelector(".warns")?.addEventListener("click", (ev) => {
      const e2 = new Event("hass-more-info", { bubbles: true, composed: true });
      e2.detail = { entityId: ev.currentTarget.dataset.entity };
      this.dispatchEvent(e2);
    });
    this.shadowRoot.querySelector(".top")?.addEventListener("click", () => {
      const ev = new Event("hass-more-info", { bubbles: true, composed: true });
      ev.detail = { entityId: this._config.entity };
      this.dispatchEvent(ev);
    });
  }
  _style() {
    return `<style>
      :host { display: block; }
      ha-card { position: relative; overflow: hidden; color: #fff; border: none; --ico-big: 96px; --ico-row: 48px; --fs: 1; }
      ha-card.small { --ico-big: 76px; --ico-row: 40px; --fs: 0.86; }
      ha-card.sky.small { padding: 10px 12px; }
      ha-card.small .glass { padding: 10px 12px 8px; }
      ha-card.small .det { margin: 6px 0 8px; }
      ha-card.small .fc { padding-top: 8px; }
      ha-card.large { --ico-big: 124px; --ico-row: 64px; --fs: 1.22; }
      ha-card.xl { --ico-big: 156px; --ico-row: 84px; --fs: 1.45; }
      ha-card { --sk-bg: linear-gradient(160deg, #27384a 0%, #1c2733 100%); --sk-mtn: #121a23; --sk-glass: rgba(43,58,75,0.92); --sk-border: rgba(195,204,214,0.18);
        --sk-text: #fff; --sk-dim: #c3ccd6; --sk-line: rgba(195,204,214,0.2); }
      ha-card.blue { --sk-bg: radial-gradient(ellipse at 78% 18%, #2a8ae0 0%, rgba(42,138,224,0) 55%), linear-gradient(160deg, #0d4a86 0%, #082a4e 100%); --sk-mtn: #06223f;
        --sk-glass: rgba(10,30,56,0.86); --sk-border: rgba(143,195,240,0.25); --sk-text: #fff; --sk-dim: #8fc3f0; --sk-line: rgba(143,195,240,0.2); }
      ha-card.ha { --sk-bg: var(--card-background-color); --sk-mtn: var(--secondary-background-color, rgba(128,128,128,0.15)); --sk-glass: var(--card-background-color);
        --sk-border: var(--divider-color, rgba(128,128,128,0.3)); --sk-text: var(--primary-text-color); --sk-dim: var(--secondary-text-color); --sk-line: var(--divider-color, rgba(128,128,128,0.3)); color: var(--primary-text-color); }
      ha-card.ha.sky .glass { box-shadow: none; }
      ha-card.sky { padding: 18px 20px; background: var(--sk-bg); }
      ha-card { display: block; container-type: inline-size; }
      @container (max-width: 300px) { .glass { --ico-big: 72px; --ico-row: 36px; --fs: 0.9; padding: 12px 12px 10px; } }
      ha-card.panel { padding: 0; background: var(--sk-glass); border: 1px solid var(--sk-border); }
      .mtn { position: absolute; left: 0; right: 0; bottom: 0; width: 100%; height: 34%; }
      .mtn path { fill: var(--sk-mtn); opacity: 0.7; }
      .glass { position: relative; padding: 16px 18px 14px; border-radius: 16px; }
      ha-card.sky .glass { background: var(--sk-glass); border: 1px solid var(--sk-border); box-shadow: 0 12px 30px rgba(0,0,0,0.35); }
      .top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 4px 8px; cursor: pointer; }
      .who { min-width: 0; flex: 1 1 120px; }
      .loc { font-size: calc(1.45em * var(--fs)); color: var(--sk-text); line-height: 1.2; font-weight: 500; }
      ha-card.blue .loc { color: #bfdcf7; }
      .cond { font-size: calc(1.08em * var(--fs)); color: var(--sk-dim); margin-top: 3px; }
      .big { display: flex; align-items: center; gap: 2px; flex: 0 0 auto; margin-left: auto; margin-right: 4px; }
      .big img { width: var(--ico-big); height: var(--ico-big); margin: calc(var(--ico-big) * -0.12) calc(var(--ico-big) * -0.06) calc(var(--ico-big) * -0.12) 0; }
      .tmp { font-size: calc(3.3em * var(--fs)); font-weight: 700; line-height: 1; letter-spacing: -1px; white-space: nowrap; margin-left: 8px; }
      .det { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 10px 0 12px; font-size: calc(1em * var(--fs)); color: var(--sk-dim); }
      ha-card.blue .det { color: #bfdcf7; }
      .det span { display: inline-flex; align-items: center; gap: 2px; }
      .det img { width: calc(30px * var(--fs)); height: calc(30px * var(--fs)); margin: -3px 0; }
      .fc { display: flex; justify-content: space-between; border-top: 1px solid var(--sk-line); padding-top: 12px; overflow-x: auto; gap: 0; scrollbar-width: thin; }
      .d { flex: 1 1 0; min-width: calc(var(--ico-row) * 0.95); text-align: center; }
      .dn { font-size: calc(0.95em * var(--fs)); color: var(--sk-dim); margin-bottom: 0; white-space: nowrap; }
      .d img { width: var(--ico-row); height: var(--ico-row); margin: calc(var(--ico-row) * -0.08) 0; }
      .hi { font-size: calc(1.2em * var(--fs)); font-weight: 700; margin-top: 0; }
      .lo { font-size: calc(0.95em * var(--fs)); color: var(--sk-dim); white-space: nowrap; }
${WARN_CSS}
      ha-card.gl { --gl-bg: linear-gradient(165deg, #152c56 0%, #0c1b38 55%, #0a152d 100%); --gl-border: rgba(120,175,255,0.45);
        --gl-shadow: 0 0 0 1px rgba(120,175,255,0.12), 0 0 26px rgba(80,140,255,0.22), 0 12px 36px rgba(0,0,0,0.5);
        --gl-panel: rgba(30,60,115,0.45); --gl-tile: rgba(120,175,255,0.28); --gl-box: rgba(120,175,255,0.2); --gl-today: rgba(90,169,255,0.22);
        background: var(--gl-bg); color: #fff; border-radius: 20px; border: 1px solid var(--gl-border); box-shadow: var(--gl-shadow); }
      ha-card.gl { --sk-bg: var(--gl-bg); --sk-mtn: #091430; --sk-glass: var(--gl-panel); --sk-border: var(--gl-border); --sk-text: #fff; --sk-dim: #b9c8e4; --sk-line: var(--gl-tile); }
      ha-card.gl .glass { border-radius: 16px; }
      ha-card.gl .fc { border-top: none; gap: 6px; padding-top: 8px; }
      ha-card.gl .d { background: rgba(30,60,115,0.5); border: 1px solid var(--gl-tile); border-radius: 12px; padding: 6px 2px; }
      ha-card.gl .d:first-child { background: var(--gl-today); border-color: rgba(120,175,255,0.6); }
    </style>`;
  }
}
customElements.define("swiss-meteo-sky-card", SwissMeteoSkyCard);

class SwissMeteoSkyCardEditor extends SwissMeteoBaseEditor {}
SwissMeteoSkyCardEditor.defaults = { forecast_type: "daily", show_current: true, show_details: true, show_forecast: true, size: "normal", animated: true, background: "sky", theme: "meteo" };
SwissMeteoSkyCardEditor.schema = [
  { name: "entity", required: true, selector: { entity: { domain: "weather" } } },
  { name: "name", selector: { text: {} } },
  { name: "forecast_type", selector: { select: { mode: "dropdown", options: [{ value: "daily", label: "daily" }, { value: "hourly", label: "hourly" }] } } },
  { name: "columns", selector: { number: { min: 0, max: 24, mode: "box" } } },
  { name: "show_current", selector: { boolean: {} } },
  { name: "show_details", selector: { boolean: {} } },
  { name: "show_forecast", selector: { boolean: {} } },
  { name: "size", selector: { select: { mode: "dropdown", options: [{ value: "small", label: "small" }, { value: "normal", label: "normal" }, { value: "large", label: "large" }, { value: "xl", label: "XL" }] } } },
  { name: "animated", selector: { boolean: {} } },
  { name: "background", selector: { select: { mode: "dropdown", options: [{ value: "sky", label: "Sky" }, { value: "panel", label: "Panel" }] } } },
  { name: "theme", selector: { select: { mode: "dropdown", options: [{ value: "meteo", label: "Swiss Meteo" }, { value: "ha", label: "Home Assistant" }, { value: "sky", label: "Banner blue" }, { value: "glass", label: "Glass" }] } } },
  { name: "show_warnings", selector: { boolean: {} } },
];
customElements.define("swiss-meteo-sky-card-editor", SwissMeteoSkyCardEditor);

window.customCards.push({
  type: "swiss-meteo-sky-card",
  name: "Swiss Meteo – sky",
  description: "Glass panel on a sky with mountains: current conditions, details and a row of days or hours.",
  preview: true,
});


/* ------------------------------------------------------------------------
 * Radar card — the MeteoSwiss precipitation composite around the place
 * as a loop: the last two hours of frames, then frames extrapolated along
 * the measured motion (an estimate). Frames come from the integration
 * over the WebSocket as small PNGs; the Swiss outline and lakes are drawn
 * in the radar's projection (LV95).
 * ---------------------------------------------------------------------- */


/* swisstopo national map as the background: free WMTS tiles in Web
 * Mercator, each tile drawn with its own affine transform into the
 * radar's LV95 grid (exact to a fraction of a pixel per tile). Attribution
 * "© swisstopo" is required and shown on the map. */
const BASEMAPS = {
  grey: "https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.pixelkarte-grau/default/current/3857/{z}/{x}/{y}.jpeg",
  color: "https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.pixelkarte-farbe/default/current/3857/{z}/{x}/{y}.jpeg",
};
const RADAR_PX = 804; // canvas pixels for the 201 km crop (4 px per km)
const ZOOM_RADII = [100, 50, 25, 12]; // km from the place to the edge of the map
const tileZoomFor = (r) => (r >= 75 ? 9 : r >= 38 ? 11 : r >= 19 ? 12 : 13); // tiles a step finer than the canvas when zoomed in, for crisp labels
const ringsFor = (r) => (r >= 75 ? [25, 50] : r >= 38 ? [10, 25] : r >= 19 ? [5, 10] : [2, 5]);

function lv95ToWgs(eKm, nKm) {
  const y = (eKm * 1000 - 2600000) / 1e6;
  const x = (nKm * 1000 - 1200000) / 1e6;
  const lam = 2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x * x - 0.0436 * y * y * y;
  const phi = 16.9023892 + 3.238272 * x - 0.270978 * y * y - 0.002528 * x * x - 0.0447 * y * y * x - 0.014 * x * x * x;
  return [(lam * 100) / 36, (phi * 100) / 36];
}
function wgsToLv95(lon, lat) {
  const phi = (lat * 3600 - 169028.66) / 10000;
  const lam = (lon * 3600 - 26782.5) / 10000;
  const e = 2600072.37 + 211455.93 * lam - 10938.51 * lam * phi - 0.36 * lam * phi * phi - 44.54 * lam ** 3;
  const n = 1200147.07 + 308807.95 * phi + 3745.25 * lam * lam + 76.63 * phi * phi - 194.56 * lam * lam * phi + 119.79 * phi ** 3;
  return [e / 1000, n / 1000];
}
function tileOf(lon, lat, z) {
  const n = 2 ** z;
  const r = (lat * Math.PI) / 180;
  return [((lon + 180) / 360) * n, ((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * n];
}
function tileToWgs(tx, ty, z) {
  const n = 2 ** z;
  return [(tx / n) * 360 - 180, (Math.atan(Math.sinh(Math.PI * (1 - (2 * ty) / n))) * 180) / Math.PI];
}

// a radar card left at another moment returns to the latest measurement after this
const RADAR_RETURN_MS = 5 * 60 * 1000;

const RADAR_OUTLINE = {"ch":[[[2829.8,1194.8],[2829.3,1190.2],[2827.3,1187.4],[2828.4,1182.6],[2826.3,1180.3],[2826.0,1176.4],[2824.2,1173.2],[2826.4,1169.6],[2829.6,1169.3],[2831.3,1168.0],[2832.0,1163.1],[2830.5,1158.5],[2819.0,1159.5],[2814.3,1162.0],[2814.1,1166.8],[2810.8,1167.7],[2802.9,1164.9],[2801.8,1160.4],[2799.0,1156.8],[2798.8,1151.3],[2800.1,1149.5],[2798.8,1147.2],[2800.1,1145.7],[2807.2,1143.9],[2807.8,1142.6],[2804.3,1135.3],[2805.4,1132.2],[2809.7,1127.1],[2806.7,1123.5],[2800.9,1122.1],[2799.9,1126.5],[2795.6,1130.6],[2794.3,1137.0],[2790.8,1138.5],[2785.9,1137.9],[2779.3,1134.6],[2775.6,1135.8],[2774.8,1131.5],[2772.3,1129.2],[2761.6,1129.6],[2758.9,1132.0],[2757.3,1136.0],[2754.3,1138.0],[2753.2,1151.6],[2749.5,1148.0],[2746.9,1150.0],[2746.8,1151.4],[2745.2,1151.8],[2741.5,1151.2],[2740.1,1149.8],[2738.3,1144.4],[2740.1,1142.2],[2741.4,1132.8],[2737.8,1121.5],[2734.5,1118.4],[2733.2,1114.9],[2727.6,1111.0],[2726.3,1108.8],[2725.4,1102.4],[2721.0,1099.8],[2722.2,1094.7],[2719.5,1091.5],[2722.0,1087.3],[2725.2,1086.2],[2726.1,1084.3],[2724.0,1078.6],[2721.5,1075.6],[2716.6,1077.0],[2713.6,1076.0],[2714.4,1082.4],[2711.1,1089.4],[2703.0,1093.3],[2708.0,1102.6],[2706.0,1105.2],[2701.2,1105.6],[2699.4,1107.3],[2695.8,1105.7],[2689.9,1108.6],[2682.7,1117.9],[2677.1,1120.9],[2675.9,1125.4],[2677.4,1140.6],[2676.0,1144.6],[2673.8,1145.0],[2667.5,1142.9],[2665.2,1139.7],[2666.1,1137.7],[2664.9,1135.8],[2661.8,1134.0],[2658.1,1128.9],[2650.0,1124.7],[2648.9,1122.7],[2653.3,1116.3],[2653.6,1112.2],[2651.9,1108.6],[2648.6,1105.6],[2645.4,1104.6],[2644.3,1097.7],[2642.4,1094.3],[2635.6,1092.4],[2633.7,1089.8],[2633.5,1087.7],[2631.9,1087.7],[2630.5,1084.8],[2619.8,1086.4],[2615.8,1090.6],[2607.9,1092.5],[2605.0,1089.5],[2594.0,1084.0],[2588.2,1084.7],[2577.9,1080.6],[2571.1,1082.1],[2567.2,1086.9],[2565.1,1093.6],[2559.5,1099.8],[2557.7,1100.6],[2555.9,1099.3],[2554.5,1100.0],[2554.4,1103.9],[2556.0,1106.9],[2548.7,1109.5],[2548.7,1115.2],[2552.9,1124.4],[2547.0,1132.9],[2549.5,1136.6],[2549.9,1140.5],[2548.0,1142.2],[2536.6,1145.3],[2526.6,1144.6],[2520.0,1140.2],[2512.5,1138.8],[2505.7,1130.1],[2507.4,1124.8],[2510.4,1124.2],[2510.7,1121.6],[2497.2,1110.6],[2494.6,1111.8],[2491.0,1111.7],[2485.6,1109.9],[2487.6,1114.3],[2485.5,1117.6],[2485.8,1118.9],[2492.3,1122.3],[2496.0,1122.6],[2496.9,1128.7],[2499.8,1135.1],[2497.7,1139.2],[2493.6,1141.8],[2494.6,1143.4],[2494.4,1147.6],[2500.8,1156.4],[2498.8,1160.0],[2510.3,1170.6],[2515.8,1173.5],[2522.9,1179.3],[2523.2,1182.1],[2522.0,1184.0],[2524.4,1190.1],[2523.0,1195.8],[2524.2,1199.7],[2536.1,1204.3],[2541.2,1208.1],[2543.0,1210.6],[2542.1,1212.7],[2543.1,1214.4],[2547.4,1217.2],[2547.3,1219.1],[2549.6,1219.9],[2558.3,1229.1],[2563.5,1232.8],[2563.7,1237.9],[2569.6,1242.2],[2570.2,1243.4],[2567.2,1246.5],[2556.8,1245.0],[2558.1,1248.1],[2561.2,1250.7],[2561.3,1252.8],[2564.5,1253.9],[2566.2,1255.8],[2564.9,1259.9],[2567.7,1261.0],[2580.6,1259.8],[2579.2,1256.6],[2579.6,1254.8],[2584.9,1251.8],[2590.2,1253.5],[2597.6,1254.2],[2599.3,1257.1],[2598.2,1259.9],[2602.2,1259.0],[2603.5,1260.2],[2602.9,1262.7],[2604.7,1263.0],[2605.0,1264.7],[2603.3,1265.7],[2608.4,1269.4],[2614.9,1271.6],[2616.6,1271.8],[2615.6,1269.0],[2612.9,1268.2],[2618.4,1266.0],[2624.7,1267.3],[2628.7,1271.7],[2634.6,1270.9],[2635.6,1267.9],[2645.4,1267.9],[2648.8,1268.7],[2655.7,1274.2],[2659.7,1274.9],[2663.9,1274.2],[2665.3,1271.6],[2668.9,1270.4],[2676.0,1270.9],[2676.9,1273.3],[2681.5,1275.1],[2684.4,1271.6],[2685.9,1272.8],[2685.8,1277.1],[2686.8,1277.5],[2687.4,1276.4],[2687.8,1279.1],[2684.9,1279.8],[2676.6,1277.1],[2671.6,1279.9],[2671.6,1283.6],[2675.0,1286.3],[2676.8,1290.9],[2683.4,1292.7],[2682.7,1294.4],[2683.9,1295.1],[2687.1,1294.4],[2688.4,1290.3],[2690.3,1294.1],[2693.2,1290.5],[2695.6,1290.4],[2696.1,1289.3],[2694.7,1286.6],[2696.0,1283.4],[2699.9,1283.6],[2699.9,1286.4],[2702.0,1286.4],[2706.4,1283.2],[2705.1,1282.1],[2708.4,1279.4],[2713.2,1279.3],[2718.5,1282.1],[2731.0,1281.4],[2732.1,1279.9],[2737.8,1279.3],[2758.8,1267.0],[2761.7,1261.1],[2766.8,1258.1],[2766.2,1251.6],[2763.3,1247.9],[2762.4,1244.1],[2756.4,1234.6],[2755.2,1230.8],[2755.1,1227.1],[2757.4,1219.5],[2754.8,1214.6],[2761.2,1213.4],[2769.4,1214.1],[2783.9,1210.0],[2784.9,1208.2],[2784.5,1201.6],[2785.5,1200.3],[2795.7,1196.5],[2798.7,1193.8],[2803.8,1191.9],[2810.6,1194.3],[2812.9,1200.7],[2817.6,1200.8],[2818.8,1205.5],[2820.6,1207.7],[2823.6,1209.1],[2829.9,1202.8],[2829.8,1194.8]]],"lakes":[[[2734.1,1220.6],[2728.9,1221.6],[2728.4,1222.5],[2729.8,1222.9],[2741.4,1221.6],[2739.7,1220.9],[2734.1,1220.6]],[[2681.1,1214.4],[2679.0,1216.4],[2677.4,1223.3],[2677.6,1226.7],[2679.9,1226.5],[2681.3,1223.9],[2680.5,1219.9],[2682.6,1215.9],[2682.4,1214.2],[2681.1,1214.4]],[[2573.6,1211.6],[2572.5,1212.2],[2584.4,1220.9],[2580.9,1214.1],[2578.3,1211.6],[2576.0,1210.7],[2573.6,1211.6]],[[2697.2,1233.6],[2703.5,1233.7],[2705.6,1231.7],[2713.5,1231.9],[2712.4,1230.7],[2705.7,1228.8],[2700.8,1230.2],[2697.9,1229.8],[2696.2,1230.4],[2692.9,1233.5],[2687.1,1236.8],[2683.0,1246.1],[2684.1,1246.3],[2687.7,1239.9],[2697.2,1233.6]],[[2557.9,1193.5],[2555.4,1190.6],[2547.4,1184.9],[2546.0,1185.1],[2540.5,1182.8],[2539.3,1183.7],[2539.6,1185.4],[2546.3,1190.6],[2553.1,1198.3],[2555.6,1199.9],[2557.5,1203.7],[2565.5,1207.7],[2569.9,1205.8],[2569.3,1203.3],[2557.9,1193.5]],[[2570.9,1195.8],[2569.7,1196.7],[2570.5,1198.9],[2575.5,1201.6],[2576.5,1200.8],[2574.9,1198.3],[2570.9,1195.8]],[[2669.5,1211.3],[2674.6,1214.2],[2675.3,1213.4],[2674.0,1211.4],[2674.9,1210.2],[2678.0,1209.3],[2681.3,1206.1],[2688.3,1206.8],[2689.5,1203.7],[2690.3,1197.4],[2689.8,1195.6],[2688.5,1195.0],[2687.5,1198.6],[2687.7,1205.5],[2680.3,1202.8],[2674.8,1204.8],[2676.1,1205.9],[2674.2,1207.0],[2670.1,1206.0],[2667.2,1202.6],[2665.1,1201.5],[2664.3,1201.9],[2666.7,1205.2],[2666.5,1207.8],[2668.2,1207.1],[2667.8,1212.3],[2669.5,1211.3]],[[2731.2,1082.6],[2732.2,1084.0],[2731.3,1088.3],[2732.8,1091.9],[2738.9,1095.3],[2739.8,1101.1],[2741.7,1104.1],[2742.7,1110.9],[2747.5,1115.2],[2749.1,1115.6],[2749.9,1114.1],[2749.4,1112.6],[2746.1,1111.0],[2745.2,1109.7],[2744.4,1105.7],[2745.0,1103.5],[2743.0,1098.8],[2746.0,1087.2],[2749.4,1084.3],[2753.0,1078.6],[2753.4,1076.1],[2752.5,1076.1],[2752.1,1078.4],[2748.9,1082.9],[2745.2,1085.5],[2741.5,1094.2],[2740.1,1094.2],[2738.3,1092.3],[2734.1,1090.1],[2733.1,1088.3],[2732.7,1081.3],[2729.5,1079.4],[2727.2,1075.9],[2726.6,1076.3],[2727.9,1079.4],[2731.2,1082.6]],[[2505.1,1073.0],[2503.8,1076.9],[2500.0,1079.4],[2499.2,1084.6],[2499.8,1085.5],[2506.2,1075.2],[2505.1,1073.0]],[[2718.4,1090.2],[2719.8,1086.7],[2719.4,1085.9],[2718.0,1088.6],[2713.5,1085.6],[2712.2,1092.5],[2713.5,1095.3],[2713.5,1089.8],[2714.0,1088.3],[2715.3,1088.3],[2717.3,1092.6],[2717.9,1096.8],[2720.1,1096.7],[2722.6,1098.1],[2730.3,1100.3],[2729.5,1098.6],[2724.0,1097.4],[2721.5,1095.9],[2718.8,1092.7],[2718.4,1090.2]],[[2635.6,1172.0],[2634.8,1172.9],[2641.7,1178.7],[2645.2,1179.5],[2646.6,1178.4],[2635.6,1172.0]],[[2622.6,1169.0],[2616.7,1173.3],[2614.9,1176.9],[2615.8,1177.9],[2623.0,1172.5],[2628.9,1170.7],[2629.4,1169.3],[2625.9,1168.2],[2622.6,1169.0]],[[2801.8,1060.5],[2797.3,1061.3],[2798.7,1062.5],[2803.4,1063.7],[2802.1,1072.2],[2805.3,1078.6],[2806.6,1077.6],[2806.5,1075.5],[2804.7,1073.7],[2808.0,1066.5],[2807.2,1064.2],[2804.8,1061.7],[2801.8,1060.5]],[[2477.7,1057.9],[2476.9,1060.0],[2477.0,1064.2],[2474.3,1073.6],[2474.6,1074.6],[2476.0,1074.6],[2477.4,1072.7],[2479.2,1067.2],[2478.7,1066.2],[2479.7,1059.7],[2479.0,1057.5],[2477.7,1057.9]],[[2556.4,1145.4],[2559.9,1143.5],[2561.3,1141.4],[2559.6,1139.3],[2556.1,1139.2],[2543.0,1141.6],[2527.8,1140.2],[2526.2,1138.0],[2520.7,1135.4],[2518.8,1133.5],[2516.7,1136.2],[2512.0,1136.5],[2503.1,1121.6],[2499.2,1117.9],[2500.8,1120.8],[2502.8,1128.4],[2515.2,1146.2],[2521.7,1147.4],[2528.8,1152.2],[2535.5,1152.7],[2556.4,1145.4]],[[2771.6,1268.7],[2773.7,1265.8],[2769.5,1265.7],[2768.6,1263.4],[2766.5,1263.3],[2765.4,1264.7],[2762.3,1263.2],[2759.2,1264.5],[2754.9,1261.7],[2747.5,1267.8],[2745.4,1271.8],[2732.8,1278.9],[2731.0,1281.5],[2732.8,1281.7],[2732.7,1282.7],[2730.9,1285.2],[2729.2,1289.9],[2726.9,1292.2],[2722.5,1294.3],[2719.3,1297.9],[2722.3,1297.5],[2730.2,1292.0],[2732.9,1291.4],[2734.1,1287.5],[2741.4,1282.9],[2747.5,1282.3],[2751.6,1280.4],[2754.0,1280.1],[2755.4,1278.9],[2757.8,1274.2],[2762.1,1273.1],[2768.4,1269.4],[2771.6,1268.7]],[[2722.1,1287.1],[2725.0,1284.7],[2726.8,1281.4],[2718.4,1282.1],[2713.1,1279.3],[2708.4,1279.4],[2710.9,1279.5],[2716.2,1282.9],[2717.5,1284.9],[2712.8,1288.1],[2713.3,1289.5],[2717.5,1288.0],[2715.8,1290.2],[2722.1,1287.1]],[[2708.7,1114.0],[2708.4,1112.4],[2701.1,1105.4],[2700.8,1102.2],[2701.8,1097.1],[2700.7,1094.5],[2693.8,1088.9],[2690.6,1084.5],[2691.9,1075.7],[2691.3,1074.3],[2688.4,1072.0],[2688.0,1070.3],[2692.0,1064.4],[2691.4,1064.1],[2688.7,1066.2],[2686.3,1071.7],[2687.7,1074.7],[2688.2,1078.5],[2687.6,1080.4],[2684.0,1083.5],[2681.8,1087.9],[2682.6,1088.5],[2687.0,1087.3],[2691.3,1090.0],[2698.7,1099.4],[2697.6,1104.1],[2698.3,1107.4],[2704.8,1113.4],[2708.7,1114.0]],[[2865.1,1088.4],[2866.2,1086.7],[2866.0,1082.0],[2855.7,1063.0],[2853.8,1054.8],[2853.8,1052.4],[2855.4,1053.0],[2857.3,1046.1],[2855.4,1038.9],[2855.2,1038.4],[2849.6,1040.1],[2848.1,1041.6],[2847.7,1044.2],[2847.4,1041.6],[2845.9,1040.5],[2844.0,1040.7],[2842.4,1041.7],[2843.0,1042.5],[2840.2,1043.2],[2840.2,1043.9],[2844.4,1048.1],[2844.8,1049.0],[2843.3,1052.5],[2844.7,1053.3],[2843.3,1055.3],[2840.8,1055.4],[2846.7,1059.5],[2856.1,1069.6],[2858.5,1076.1],[2862.9,1082.6],[2865.1,1088.4]]]};

class SwissMeteoRadarCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._meta = null;
    this._frames = [];
    this._imgs = [];
    this._idx = 0;
    this._playing = true;
    this._timer = null;
    this._lastLoad = 0;
    this._loading = false;
    this._error = null;
    this._built = false;
    this._r = 100;
  }
  setConfig(config) {
    if (!config || !config.entity) throw new Error("entity is required");
    this._config = { past_minutes: 120, forecast_minutes: 60, speed: 400, basemap: "grey", radius_km: 100, show_outline: true, show_marker: true, show_legend: true, show_precipitation_type: true, show_lightning: true, theme: "meteo", ...config };
    this._r = ZOOM_RADII.includes(Number(this._config.radius_km)) ? Number(this._config.radius_km) : 100;
    this._base = null;
    this._baseKey = "";
    this._built = false;
    this._lastLoad = 0;
    this._render();
  }
  static getConfigElement() {
    return document.createElement("swiss-meteo-radar-card-editor");
  }
  static getStubConfig(hass, entities) {
    return { entity: stubEntity(hass, entities) };
  }
  getCardSize() {
    return 7;
  }
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._render();
    if (!this._loading && !document.hidden && Date.now() - this._lastLoad > 4.5 * 60 * 1000) this._load();
  }
  connectedCallback() {
    if (this._frames.length) this._startLoop();
  }
  disconnectedCallback() {
    this._stopLoop();
    // opened again, the card starts at the latest measurement
    if (this._back) this._toNow();
  }
  /* the latest measurement among the frames */
  _nowIdx() {
    return Math.max(0, this._frames.map((f) => f.kind).lastIndexOf("past"));
  }
  /* stops at the latest measurement */
  _toNow() {
    clearTimeout(this._back);
    this._back = null;
    this._playing = false;
    this._stopLoop();
    this._idx = this._nowIdx();
    this._draw();
  }
  /* the card was stopped by hand: at another moment than now it returns by itself */
  _stopped() {
    clearTimeout(this._back);
    this._back = this._idx === this._nowIdx() ? null : setTimeout(() => this._toNow(), RADAR_RETURN_MS);
  }
  async _load() {
    if (!this._hass || !this._hass.callWS) return;
    this._loading = true;
    try {
      const past = Number(this._config.past_minutes) || 120;
      const fc = Number(this._config.forecast_minutes) || 0;
      const res = await this._hass.callWS({
        type: "swiss_meteo/radar_frames",
        entity_id: this._config.entity,
        forecast_minutes: Math.min(Math.max(fc, 0), 1440),
        types: this._config.show_precipitation_type !== false,
        lightning: this._config.show_lightning !== false,
      });
      this._meta = res;
      const newest = res.newest ? new Date(res.newest).getTime() : 0;
      // the moment being looked at, while the card is stopped there
      const kept = this._back && this._frames[this._idx] ? this._frames[this._idx].ts : null;
      this._frames = (res.frames || []).filter((f) => (f.kind === "past" ? newest - new Date(f.ts).getTime() <= past * 60000 : f.offset_min <= fc));
      this._imgs = this._frames.map((f) => {
        const im = new Image();
        im.src = "data:image/png;base64," + f.png;
        return im;
      });
      this._timgs = this._frames.map((f) => {
        if (!f.type_png) return null;
        const im = new Image();
        im.src = "data:image/png;base64," + f.type_png;
        return im;
      });
      const same = kept ? this._frames.findIndex((f) => f.ts === kept) : -1;
      this._idx = same >= 0 ? same : this._nowIdx();
      if (this._back && this._idx === this._nowIdx()) this._stopped();
      this._error = null;
      this._lastLoad = Date.now();
      this._loadBasemap();
      this._render();
      this._startLoop();
    } catch (e) {
      this._error = (e && (e.message || e.code)) || "error";
      this._lastLoad = Date.now();
      this._render();
    } finally {
      this._loading = false;
    }
  }
  _startLoop() {
    this._stopLoop();
    // the view can be left while the frames are read
    if (!this.isConnected || !this._playing || this._frames.length < 2) return;
    const speed = Math.max(100, Number(this._config.speed) || 400);
    this._timer = setInterval(() => {
      const last = this._frames.length - 1;
      this._hold = this._idx === last ? (this._hold || 0) + 1 : 0;
      if (this._idx === last && this._hold < 4) return;
      this._idx = this._idx === last ? 0 : this._idx + 1;
      this._draw();
    }, speed);
  }
  _stopLoop() {
    if (this._timer) clearInterval(this._timer);
    this._timer = null;
  }
  _render() {
    if (!this._hass || !this._config) return;
    const hass = this._hass;
    const state = hass.states[this._config.entity];
    const a = state ? state.attributes : {};
    const theme = this._config.theme === "ha" ? "" : this._config.theme === "glass" ? "meteo gl" : "meteo";
    const title = this._config.title || `${a.point_name || a.friendly_name || this._config.entity} – ${L(hass, "radar")}`;
    if (!this._built) {
      this.shadowRoot.innerHTML = `${this._style()}<ha-card class="${theme}">
        <div class="head"><div class="title">${esc(title)}</div><div class="stamp"></div></div>
        <div class="stage"><canvas width="804" height="804"></canvas><svg class="ov" viewBox="0 0 402 402" preserveAspectRatio="none"></svg><div class="msg"></div><div class="attr"></div><div class="zoom"><button class="zi" title="+">+</button><button class="zo" title="−">−</button></div><button class="nw" hidden></button></div>
        <div class="ctl"><button class="pp" title="play/pause"></button><input class="pos" type="range" min="0" max="0" value="0" /><div class="lab"></div></div>
        <div class="legend"></div>
        <div class="foot">${esc(L(hass, "radar_source"))}</div>
      </ha-card>`;
      this._built = true;
      const root = this.shadowRoot;
      root.querySelector(".pp").addEventListener("click", () => {
        this._playing = !this._playing;
        if (this._playing) {
          clearTimeout(this._back);
          this._back = null;
          this._startLoop();
        } else {
          this._stopLoop();
          this._stopped();
        }
        this._draw();
      });
      root.querySelector(".pos").addEventListener("input", (ev) => {
        this._idx = Number(ev.target.value) || 0;
        this._playing = false;
        this._stopLoop();
        this._stopped();
        this._draw();
      });
      root.querySelector(".nw").addEventListener("click", () => this._toNow());
      root.querySelector(".zi").addEventListener("click", () => this._zoom(1));
      root.querySelector(".zo").addEventListener("click", () => this._zoom(-1));
      root.querySelector(".head").addEventListener("click", () => {
        const ev = new Event("hass-more-info", { bubbles: true, composed: true });
        ev.detail = { entityId: this._config.entity };
        this.dispatchEvent(ev);
      });
    }
    this.shadowRoot.querySelector(".title").textContent = title;
    this._drawOverlay();
    this._drawLegend();
    this._draw();
  }
  _basemapUrl() {
    return Object.prototype.hasOwnProperty.call(BASEMAPS, this._config.basemap) ? BASEMAPS[this._config.basemap] : null;
  }
  _zoom(dir) {
    const i = ZOOM_RADII.indexOf(this._r) + dir;
    if (i < 0 || i >= ZOOM_RADII.length) return;
    this._r = ZOOM_RADII[i];
    this._loadBasemap();
    this._drawOverlay();
    this._draw();
  }
  /* the window shown: `r` km from the place to each edge, its top-left corner in LV95 km */
  _view() {
    const m = this._meta;
    if (!m) return null;
    const r = this._r;
    const ce = m.origin.e_km + m.center.col + 0.5;
    const cn = m.origin.n_km - (m.center.row + 0.5);
    return { r, e0: ce - r, n0: cn + r, w: 2 * r };
  }
  _loadBasemap() {
    const m = this._meta;
    const url = this._basemapUrl();
    if (!m || !url) {
      this._base = null;
      this._baseKey = "";
      return;
    }
    const v = this._view();
    const z = tileZoomFor(v.r);
    const key = `${url}|${v.e0}|${v.n0}|${v.w}|${z}`;
    if (key === this._baseKey) return;
    this._baseKey = key;
    this._base = null;
    const base = document.createElement("canvas");
    base.width = base.height = 804;
    const bctx = base.getContext("2d");
    const s = 804 / v.w; // canvas px per km
    const toPx = (eKm, nKm) => [(eKm - v.e0) * s, (v.n0 - nKm) * s];
    // tile range covering the window (its four corners in WGS84)
    const corners = [[0, 0], [v.w, 0], [0, -v.w], [v.w, -v.w]].map(([dx, dy]) => lv95ToWgs(v.e0 + dx, v.n0 + dy));
    const txy = corners.map(([lon, lat]) => tileOf(lon, lat, z));
    const x0 = Math.floor(Math.min(...txy.map((t) => t[0]))), x1 = Math.floor(Math.max(...txy.map((t) => t[0])));
    const y0 = Math.floor(Math.min(...txy.map((t) => t[1]))), y1 = Math.floor(Math.max(...txy.map((t) => t[1])));
    let pending = 0;
    for (let tx = x0; tx <= x1; tx++) {
      for (let ty = y0; ty <= y1; ty++) {
        const img = new Image();
        pending++;
        img.onload = () => {
          // affine transform from tile pixels to canvas pixels, from three tile corners
          const c = (dx, dy) => {
            const [lon, lat] = tileToWgs(tx + dx, ty + dy, z);
            const [e, n] = wgsToLv95(lon, lat);
            return toPx(e, n);
          };
          const tl = c(0, 0), tr = c(1, 0), bl = c(0, 1);
          bctx.setTransform((tr[0] - tl[0]) / 256, (tr[1] - tl[1]) / 256, (bl[0] - tl[0]) / 256, (bl[1] - tl[1]) / 256, tl[0], tl[1]);
          bctx.drawImage(img, 0, 0, 256, 256, -0.5, -0.5, 257, 257);
          bctx.setTransform(1, 0, 0, 1, 0, 0);
          if (this._baseKey === key) this._base = base;
          if (--pending === 0) this._draw();
        };
        img.onerror = () => {
          if (--pending === 0) this._draw();
        };
        img.src = url.replace("{z}", z).replace("{x}", tx).replace("{y}", ty);
      }
    }
  }
  _geo() {
    const m = this._meta;
    if (!m) return null;
    const v = this._view();
    const s = 402 / v.w;
    return { s, r: v.r, x: (e) => (e - v.e0) * s, y: (n) => (v.n0 - n) * s, cx: 201, cy: 201 };
  }
  _drawOverlay() {
    const svg = this.shadowRoot.querySelector(".ov");
    const g = this._geo();
    if (!svg || !g) return;
    const path = (rings) => rings.map((r) => "M" + r.map(([e, n]) => `${g.x(e).toFixed(1)},${g.y(n).toFixed(1)}`).join("L") + "Z").join("");
    const parts = [];
    const attr = this.shadowRoot.querySelector(".attr");
    if (attr) attr.textContent = this._basemapUrl() ? "© swisstopo" : "";
    svg.classList.toggle("map", !!this._basemapUrl());
    if (this._config.show_outline !== false && !this._basemapUrl()) {
      parts.push(`<path class="land" d="${path(RADAR_OUTLINE.ch)}" />`);
      parts.push(`<path class="lake" d="${path(RADAR_OUTLINE.lakes)}" />`);
    }
    for (const km of ringsFor(g.r)) {
      parts.push(`<circle class="ring" cx="${g.cx}" cy="${g.cy}" r="${km * g.s}" /><text class="rl" x="${g.cx + km * g.s + 3}" y="${g.cy - 3}">${km} km</text>`);
    }
    if (this._config.show_marker !== false) {
      parts.push(`<circle class="mark" cx="${g.cx}" cy="${g.cy}" r="5" /><circle class="mark2" cx="${g.cx}" cy="${g.cy}" r="9" />`);
    }
    svg.innerHTML = parts.join("");
  }
  _drawLegend() {
    const el = this.shadowRoot.querySelector(".legend");
    if (!el) return;
    if (this._config.show_legend === false || !this._meta) {
      el.innerHTML = "";
      return;
    }
    const lv = this._meta.levels;
    const pal = this._meta.palette;
    let html = lv.map((b, i) => `<span class="lg"><i style="background:rgb(${pal[i + 1].join(",")})"></i>${b < 1 ? b.toFixed(1) : b}</span>`).join("") + `<span class="lgu">mm/h</span>`;
    const web = this._meta.source === "website";
    if (web && this._config.show_precipitation_type !== false && this._frames.some((f) => f.type_png)) {
      html += (this._meta.types || []).map((name, i) => `<span class="lg"><i style="background:rgb(${this._meta.type_palette[i + 1].join(",")})"></i>${esc(L(this._hass, "type_" + name))}</span>`).join("");
    }
    if (this._meta.website && this._config.show_lightning !== false && this._frames.some((f) => f.strikes)) {
      html += `<span class="lg"><i class="bolt"></i>${esc(L(this._hass, "lightning"))}</span>`;
    }
    el.innerHTML = html;
    const foot = this.shadowRoot.querySelector(".foot");
    if (foot) foot.textContent = L(this._hass, web ? "radar_source_web" : "radar_source");
  }
  _draw() {
    const root = this.shadowRoot;
    const canvas = root.querySelector("canvas");
    const msg = root.querySelector(".msg");
    const lab = root.querySelector(".lab");
    const pos = root.querySelector(".pos");
    const pp = root.querySelector(".pp");
    const stamp = root.querySelector(".stamp");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, 804, 804);
    if (this._base) ctx.drawImage(this._base, 0, 0);
    if (this._error) {
      msg.textContent = this._error === "not_found" ? L(this._hass, "radar_off") : this._error;
      return;
    }
    if (!this._frames.length) {
      msg.textContent = this._loading ? "…" : L(this._hass, "unavailable");
      return;
    }
    msg.textContent = "";
    const f = this._frames[this._idx];
    const im = this._imgs[this._idx];
    const v = this._view();
    ctx.imageSmoothingEnabled = v.r < 60;
    ctx.globalAlpha = this._base ? 0.85 : 1;
    const m = this._meta;
    if (im && im.complete) ctx.drawImage(im, m.center.col + 0.5 - v.r, m.center.row + 0.5 - v.r, v.w, v.w, 0, 0, 804, 804);
    else im.onload = () => this._draw();
    // where the precipitation falls as snow, sleet or freezing rain (website forecast)
    const tim = this._timgs ? this._timgs[this._idx] : null;
    if (tim && this._config.show_precipitation_type !== false) {
      ctx.globalAlpha = 0.6;
      if (tim.complete) ctx.drawImage(tim, m.center.col + 0.5 - v.r, m.center.row + 0.5 - v.r, v.w, v.w, 0, 0, 804, 804);
      else tim.onload = () => this._draw();
    }
    ctx.globalAlpha = 1;
    if (f.strikes && this._config.show_lightning !== false) {
      const s = 804 / v.w;
      ctx.fillStyle = "#ffe84a";
      ctx.strokeStyle = "#3a2a00";
      ctx.lineWidth = 1.5;
      for (const [col, row] of f.strikes) {
        const x = (col - (m.center.col + 0.5 - v.r)) * s;
        const y = (row - (m.center.row + 0.5 - v.r)) * s;
        if (x < 0 || y < 0 || x > 804 || y > 804) continue;
        ctx.beginPath();
        ctx.moveTo(x + 2, y - 9); ctx.lineTo(x - 5, y + 1); ctx.lineTo(x - 1, y + 1); ctx.lineTo(x - 3, y + 9); ctx.lineTo(x + 5, y - 2); ctx.lineTo(x + 1, y - 2);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      }
    }
    const l = lang(this._hass);
    const stamp0 = new Date(f.ts);
    const dayNote = stamp0.toDateString() !== new Date().toDateString() ? stamp0.toLocaleDateString(l, { weekday: "short" }) + " " : "";
    const when = dayNote + stamp0.toLocaleTimeString(l, { hour: "2-digit", minute: "2-digit" });
    const ahead = f.offset_min >= 120 ? `${Math.round(f.offset_min / 6) / 10} h` : `${f.offset_min} min`;
    lab.textContent = f.kind === "forecast" ? `${when} · +${ahead} · ${f.official ? L(this._hass, "radar_forecast") : L(this._hass, "estimate")}` : when;
    lab.classList.toggle("fc", f.kind === "forecast");
    pos.max = String(this._frames.length - 1);
    pos.value = String(this._idx);
    pp.textContent = this._playing ? "❚❚" : "▶";
    const nw = root.querySelector(".nw");
    nw.textContent = L(this._hass, "radar_now");
    nw.hidden = !this._playing && this._idx === this._nowIdx();
    const newest = this._meta && this._meta.newest ? new Date(this._meta.newest).toLocaleTimeString(l, { hour: "2-digit", minute: "2-digit" }) : "";
    stamp.textContent = newest ? `${L(this._hass, "radar_newest")} ${newest}` : "";
  }
  _style() {
    return `<style>
      :host { display: block; }
      ha-card { padding: 14px 16px 10px; overflow: hidden; --sm-text: var(--primary-text-color); --sm-dim: var(--secondary-text-color); --sm-panel: var(--secondary-background-color, rgba(128,128,128,0.08)); --sm-line: var(--divider-color, rgba(128,128,128,0.3)); }
      ha-card.meteo { background: #1c2733; color: #fff; --sm-text: #fff; --sm-dim: #c3ccd6; --sm-panel: #2b3a4b; --sm-line: #1c2733; }
      ha-card.gl { background: linear-gradient(165deg, #152c56 0%, #0c1b38 55%, #0a152d 100%); border-radius: 20px; border: 1px solid rgba(120,175,255,0.45); box-shadow: 0 0 0 1px rgba(120,175,255,0.12), 0 0 26px rgba(80,140,255,0.22), 0 12px 36px rgba(0,0,0,0.5); --sm-panel: rgba(30,60,115,0.45); --sm-dim: #b9c8e4; --sm-line: rgba(120,175,255,0.28); }
      .head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; cursor: pointer; margin-bottom: 8px; }
      .title { font-size: 1.25em; font-weight: 700; color: var(--sm-text); }
      .stamp { font-size: 0.8em; color: var(--sm-dim); white-space: nowrap; }
      .stage { position: relative; width: 100%; aspect-ratio: 1 / 1; background: var(--sm-panel); border-radius: 6px; overflow: hidden; }
      ha-card.gl .stage { border: 1px solid var(--sm-line); border-radius: 14px; }
      canvas, .ov { position: absolute; inset: 0; width: 100%; height: 100%; }
      canvas { image-rendering: auto; }
      .attr { position: absolute; right: 4px; bottom: 4px; font-size: 10px; color: #222; background: rgba(255,255,255,0.75); padding: 1px 5px; border-radius: 3px; pointer-events: none; }
      .attr:empty { display: none; }
      .zoom { position: absolute; right: 6px; top: 6px; display: flex; flex-direction: column; gap: 4px; }
      .zoom button { width: 28px; height: 28px; border-radius: 6px; border: 1px solid rgba(0,0,0,0.25); background: rgba(255,255,255,0.85); color: #17324f; font-size: 1.1em; line-height: 1; cursor: pointer; padding: 0; }
      .ov:not(.map) ~ .zoom button { background: var(--sm-panel); color: var(--sm-text); border-color: var(--sm-line); }
      .nw { position: absolute; left: 6px; bottom: 6px; height: 28px; padding: 0 12px; border-radius: 14px; border: 1px solid rgba(0,0,0,0.25); background: rgba(255,255,255,0.85); color: #17324f; font: inherit; font-size: 0.85em; cursor: pointer; }
      .nw[hidden] { display: none; }
      .ov:not(.map) ~ .nw { background: var(--sm-panel); color: var(--sm-text); border-color: var(--sm-line); }
      .land { fill: none; stroke: var(--sm-text); stroke-width: 1.4; opacity: 0.85; }
      .lake { fill: rgba(120,180,240,0.35); stroke: rgba(120,180,240,0.9); stroke-width: 0.8; }
      .ring { fill: none; stroke: var(--sm-text); stroke-width: 0.8; stroke-dasharray: 4 4; opacity: 0.35; }
      .rl { font-size: 10px; fill: var(--sm-text); opacity: 0.6; }
      .ov.map .ring { stroke: #17324f; stroke-width: 1.3; stroke-dasharray: 5 4; opacity: 0.75; }
      .ov.map .rl { fill: #17324f; opacity: 0.95; font-weight: 600; paint-order: stroke; stroke: rgba(255,255,255,0.85); stroke-width: 3px; }
      .ov.map .mark2 { stroke-width: 2; opacity: 0.9; }
      .mark { fill: #ff4d3d; stroke: #fff; stroke-width: 1.5; }
      .mark2 { fill: none; stroke: #ff4d3d; stroke-width: 1.5; opacity: 0.7; }
      .msg { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: var(--sm-dim); font-size: 0.95em; text-align: center; padding: 20px; pointer-events: none; }
      .ctl { display: flex; align-items: center; gap: 10px; margin-top: 8px; }
      .pp { width: 36px; height: 30px; border-radius: 6px; border: 1px solid var(--sm-line); background: var(--sm-panel); color: var(--sm-text); cursor: pointer; font-size: 0.85em; }
      .pos { flex: 1 1 auto; accent-color: #5fb0f0; }
      .lab { font-size: 0.9em; color: var(--sm-text); white-space: nowrap; min-width: 3.2em; text-align: right; }
      .lab.fc { color: #ffb347; }
      .legend { display: flex; flex-wrap: wrap; gap: 4px 10px; margin-top: 6px; font-size: 0.75em; color: var(--sm-dim); align-items: center; }
      .lg { display: inline-flex; align-items: center; gap: 3px; }
      .lg i { display: inline-block; width: 14px; height: 10px; border-radius: 2px; }
      .lg i.bolt { width: 8px; height: 12px; border-radius: 0; background: #ffe84a; clip-path: polygon(60% 0, 0 55%, 40% 55%, 20% 100%, 100% 40%, 55% 40%); }
      .foot { font-size: 0.72em; color: var(--sm-dim); margin-top: 6px; text-align: right; }
    </style>`;
  }
}
customElements.define("swiss-meteo-radar-card", SwissMeteoRadarCard);

class SwissMeteoRadarCardEditor extends SwissMeteoBaseEditor {}
SwissMeteoRadarCardEditor.defaults = { past_minutes: 120, forecast_minutes: 60, speed: 400, basemap: "grey", radius_km: 100, show_outline: true, show_marker: true, show_legend: true, show_precipitation_type: true, show_lightning: true, theme: "meteo" };
SwissMeteoRadarCardEditor.schema = [
  { name: "entity", required: true, selector: { entity: { domain: "weather" } } },
  { name: "title", selector: { text: {} } },
  { name: "past_minutes", selector: { select: { mode: "dropdown", options: [30, 60, 90, 120].map((v) => ({ value: v, label: `${v} min` })) } } },
  { name: "forecast_minutes", selector: { select: { mode: "dropdown", options: [0, 30, 60, 90, 120, 180, 360, 720, 1440].map((v) => ({ value: v, label: v > 180 ? `${v / 60} h` : `${v} min` })) } } },
  { name: "speed", selector: { number: { min: 100, max: 1500, step: 50, mode: "box", unit_of_measurement: "ms" } } },
  { name: "basemap", selector: { select: { mode: "dropdown", options: [{ value: "grey", label: "swisstopo grey" }, { value: "color", label: "swisstopo colour" }, { value: "none", label: "none (outline only)" }] } } },
  { name: "radius_km", selector: { select: { mode: "dropdown", options: [{ value: 100, label: "200 km" }, { value: 50, label: "100 km" }, { value: 25, label: "50 km" }, { value: 12, label: "25 km" }] } } },
  { name: "show_outline", selector: { boolean: {} } },
  { name: "show_marker", selector: { boolean: {} } },
  { name: "show_legend", selector: { boolean: {} } },
  { name: "show_precipitation_type", selector: { boolean: {} } },
  { name: "show_lightning", selector: { boolean: {} } },
  { name: "theme", selector: { select: { mode: "dropdown", options: [{ value: "meteo", label: "Swiss Meteo" }, { value: "ha", label: "Home Assistant" }, { value: "glass", label: "Glass" }] } } },
];
customElements.define("swiss-meteo-radar-card-editor", SwissMeteoRadarCardEditor);

window.customCards.push({
  type: "swiss-meteo-radar-card",
  name: "Swiss Meteo – radar",
  description: "The MeteoSwiss precipitation radar around your place as a loop: the last two hours and an hour of estimated movement.",
  preview: true,
});

/* ------------------------------------------------------------------------
 * Switzerland card — the whole country on the swisstopo relief with three
 * layers: forecast (a fixed list of places, nine days), official warnings
 * (areas) and radar (the last hour). Two more layers appear when the
 * integration behind them is set up: the avalanche danger of every region
 * (Swiss Avalanche Bulletin) and the alerts of the authorities as points
 * (Swiss Public Alerts, which also offers the maps of forest fire, flood and
 * drought). Map coordinates are LV95 kilometres,
 * x = east, y = minus north; relief tiles and radar come in LV95, so nothing
 * is warped. The layers are read from the integration when they are shown.
 * ---------------------------------------------------------------------- */

const SM_TEXT = {
  weather: { de: "Wetter", en: "Weather", fr: "Météo", it: "Meteo" },
  warnings: { de: "Warnungen", en: "Warnings", fr: "Alertes", it: "Allerte" },
  radar: { de: "Radar", en: "Radar", fr: "Radar", it: "Radar" },
  none: { de: "Keine Warnungen", en: "No warnings", fr: "Aucune alerte", it: "Nessuna allerta" },
  off: { de: "Warnungen sind ausgeschaltet", en: "Warnings are switched off", fr: "Les alertes sont désactivées", it: "Le allerte sono disattivate" },
  nodata: { de: "Im Moment keine Daten", en: "No data at the moment", fr: "Pas de données pour le moment", it: "Nessun dato al momento" },
  dry: { de: "Kein Niederschlag", en: "No precipitation", fr: "Pas de précipitations", it: "Nessuna precipitazione" },
  avalanche: { de: "Lawinen", en: "Avalanches", fr: "Avalanches", it: "Valanghe" },
  alerts: { de: "Meldungen", en: "Alerts", fr: "Alertes civiles", it: "Allerte civili" },
  forestfire: { de: "Waldbrand", en: "Forest fire", fr: "Feux de forêt", it: "Incendi boschivi" },
  flood: { de: "Hochwasser", en: "Flood", fr: "Crues", it: "Piene" },
  drought: { de: "Trockenheit", en: "Drought", fr: "Sécheresse", it: "Siccità" },
  forestfire_title: { de: "Waldbrandgefahr (BAFU)", en: "Forest fire danger (FOEN)", fr: "Danger d'incendie de forêt (OFEV)", it: "Pericolo di incendio boschivo (UFAM)" },
  flood_title: { de: "Hochwassergefahr (BAFU)", en: "Flood danger (FOEN)", fr: "Danger de crues (OFEV)", it: "Pericolo di piena (UFAM)" },
  drought_title: { de: "Trockenheit (BAFU)", en: "Drought (FOEN)", fr: "Sécheresse (OFEV)", it: "Siccità (UFAM)" },
  more_layers: { de: "Weitere Ebenen sind möglich:", en: "More layers are possible:", fr: "D'autres couches sont possibles :", it: "Sono possibili altri livelli:" },
  install: { de: "installieren", en: "(install)", fr: "(à installer)", it: "(da installare)" },
  update_to: { de: "auf 1.9.0 oder neuer aktualisieren", en: "(update to 1.9.0 or newer)", fr: "(mettre à jour vers 1.9.0 ou plus récent)", it: "(aggiornare alla 1.9.0 o successiva)" },
  avalanche_title: { de: "Lawinengefahr (SLF)", en: "Avalanche danger (SLF)", fr: "Danger d'avalanches (SLF)", it: "Pericolo di valanghe (SLF)" },
  no_bulletin: { de: "Zurzeit kein Lawinenbulletin mit Gefahrenstufen", en: "No avalanche bulletin with danger levels at the moment", fr: "Pas de bulletin d'avalanches avec degrés de danger pour le moment", it: "Al momento nessun bollettino valanghe con gradi di pericolo" },
  no_level: { de: "Keine Gefahrenstufe", en: "No danger level", fr: "Pas de degré de danger", it: "Nessun grado di pericolo" },
  no_alerts: { de: "Keine Meldungen", en: "No alerts", fr: "Aucune alerte", it: "Nessuna allerta" },
  not_on_map: { de: "ohne Ort auf der Karte", en: "without a place on the map", fr: "sans lieu sur la carte", it: "senza luogo sulla mappa" },
  tap_point: { de: "Punkt antippen für Details", en: "Tap a point for details", fr: "Toucher un point pour les détails", it: "Tocca un punto per i dettagli" },
  details: { de: "Mehr", en: "More", fr: "Plus", it: "Altro" },
  needs: { de: "Diese Ebene braucht die Integration", en: "This layer needs the integration", fr: "Cette couche nécessite l'intégration", it: "Questo livello richiede l'integrazione" },
  minor: { de: "Gering", en: "Minor", fr: "Mineur", it: "Lieve" },
  moderate: { de: "Mässig", en: "Moderate", fr: "Modéré", it: "Moderato" },
  severe: { de: "Gross", en: "Severe", fr: "Grave", it: "Grave" },
  tap: { de: "Fläche antippen für Details", en: "Tap an area for details", fr: "Toucher une zone pour les détails", it: "Tocca un'area per i dettagli" },
  loading: { de: "Lädt …", en: "Loading …", fr: "Chargement …", it: "Caricamento …" },
  yellow: { de: "Gelb", en: "Yellow", fr: "Jaune", it: "Giallo" },
  orange: { de: "Orange", en: "Orange", fr: "Orange", it: "Arancione" },
  red: { de: "Rot", en: "Red", fr: "Rouge", it: "Rosso" },
};
const SM_KINDS = {
  rain: { de: "Regen", en: "Rain", fr: "Pluie", it: "Pioggia" },
  wind: { de: "Wind", en: "Wind", fr: "Vent", it: "Vento" },
  "snow-ice": { de: "Schnee und Glätte", en: "Snow and ice", fr: "Neige et verglas", it: "Neve e ghiaccio" },
  thunderstorm: { de: "Gewitter", en: "Thunderstorm", fr: "Orage", it: "Temporale" },
  fog: { de: "Nebel", en: "Fog", fr: "Brouillard", it: "Nebbia" },
  "high-temperature": { de: "Hitze", en: "Heat", fr: "Canicule", it: "Caldo" },
  "low-temperature": { de: "Kälte und Frost", en: "Cold and frost", fr: "Froid et gel", it: "Freddo e gelo" },
  avalanches: { de: "Lawinen", en: "Avalanches", fr: "Avalanches", it: "Valanghe" },
  flooding: { de: "Hochwasser", en: "Flooding", fr: "Crues", it: "Piene" },
  "rain-flood": { de: "Regen und Hochwasser", en: "Rain and flooding", fr: "Pluie et crues", it: "Pioggia e piene" },
  "forest-fire": { de: "Waldbrand", en: "Forest fire", fr: "Incendie de forêt", it: "Incendio boschivo" },
};
// Border: swissBOUNDARIES3D (swisstopo); lakes: FOEN. Simplified to about 150 m.
const SM_SHAPE = {"ch":[[[2495.2,1143.2],[2496.1,1144.5],[2495.2,1145.6],[2495.4,1146.1],[2495.1,1146.9],[2497.0,1148.7],[2498.2,1151.8],[2500.2,1154.1],[2500.6,1153.8],[2501.4,1154.8],[2501.0,1155.0],[2501.7,1155.7],[2498.2,1159.2],[2500.5,1161.5],[2502.1,1162.9],[2503.5,1163.5],[2503.6,1164.0],[2504.9,1164.9],[2505.1,1165.6],[2505.7,1165.7],[2506.6,1166.7],[2507.3,1167.0],[2507.7,1167.7],[2510.4,1170.1],[2510.5,1170.8],[2511.5,1171.7],[2516.1,1173.8],[2516.9,1174.3],[2517.6,1175.2],[2517.9,1175.1],[2518.4,1175.3],[2518.4,1175.9],[2518.1,1175.9],[2519.5,1176.1],[2520.0,1177.0],[2519.7,1177.4],[2520.3,1178.0],[2523.0,1178.9],[2523.7,1179.6],[2523.6,1180.0],[2524.7,1180.8],[2524.6,1181.3],[2525.2,1182.4],[2523.4,1183.9],[2523.1,1185.1],[2523.9,1185.4],[2523.8,1186.4],[2524.1,1187.3],[2525.4,1189.4],[2525.8,1193.7],[2523.4,1198.0],[2525.0,1199.1],[2526.9,1201.6],[2528.3,1203.0],[2528.9,1202.0],[2530.0,1202.6],[2534.2,1203.8],[2535.7,1204.9],[2537.6,1204.8],[2539.3,1206.1],[2540.8,1208.8],[2542.1,1209.6],[2543.6,1209.9],[2545.3,1211.4],[2544.7,1211.7],[2544.6,1212.2],[2543.9,1212.3],[2543.2,1213.1],[2544.4,1213.9],[2544.5,1214.5],[2544.1,1214.8],[2545.9,1215.9],[2546.3,1215.6],[2547.1,1215.8],[2547.5,1216.5],[2547.0,1217.9],[2547.5,1217.9],[2548.9,1219.0],[2549.7,1219.1],[2552.0,1220.2],[2552.2,1220.7],[2552.7,1220.7],[2553.7,1221.9],[2554.5,1222.3],[2554.6,1222.7],[2555.4,1223.0],[2556.0,1224.0],[2554.9,1224.2],[2554.7,1224.7],[2556.4,1225.7],[2556.7,1226.2],[2557.2,1226.2],[2557.7,1227.9],[2560.0,1229.8],[2561.0,1230.3],[2561.3,1231.0],[2562.3,1231.3],[2562.5,1232.0],[2563.4,1232.6],[2562.8,1233.4],[2563.2,1235.6],[2562.4,1237.4],[2563.1,1238.0],[2564.8,1237.9],[2565.1,1238.5],[2566.5,1238.4],[2567.1,1239.1],[2567.5,1239.1],[2568.0,1240.4],[2567.8,1241.1],[2567.5,1241.1],[2567.6,1241.6],[2569.4,1242.0],[2570.3,1241.8],[2571.2,1242.7],[2570.8,1242.9],[2571.6,1243.8],[2570.6,1244.2],[2570.8,1244.6],[2570.6,1245.7],[2570.1,1246.0],[2569.5,1245.9],[2569.4,1246.6],[2568.4,1246.7],[2568.0,1247.0],[2566.6,1246.0],[2565.7,1246.0],[2564.9,1245.6],[2561.8,1245.4],[2561.1,1245.1],[2559.5,1245.6],[2557.7,1244.8],[2558.2,1246.4],[2558.1,1247.0],[2559.0,1248.0],[2559.7,1248.1],[2560.4,1248.7],[2560.0,1249.6],[2560.5,1249.7],[2560.7,1250.4],[2560.3,1250.6],[2560.8,1250.8],[2562.2,1250.7],[2562.5,1251.8],[2562.4,1253.7],[2564.2,1254.0],[2564.7,1255.3],[2565.5,1255.5],[2566.2,1255.3],[2567.1,1256.0],[2566.7,1256.3],[2567.0,1257.5],[2566.3,1257.4],[2566.4,1257.9],[2565.9,1258.5],[2566.1,1259.7],[2565.7,1260.5],[2565.9,1260.4],[2567.0,1261.1],[2568.6,1261.6],[2569.7,1260.8],[2570.3,1260.9],[2572.4,1260.2],[2572.6,1259.8],[2574.0,1260.6],[2575.4,1260.5],[2576.6,1261.5],[2578.3,1260.8],[2579.2,1260.0],[2582.1,1260.4],[2582.2,1260.1],[2581.3,1259.8],[2580.3,1257.5],[2580.4,1256.5],[2579.8,1254.7],[2581.4,1254.3],[2581.7,1253.9],[2582.5,1253.8],[2583.7,1254.4],[2584.5,1254.2],[2584.9,1253.1],[2585.4,1252.9],[2585.5,1252.2],[2587.3,1252.9],[2588.2,1253.8],[2589.0,1253.6],[2589.7,1254.2],[2591.3,1254.2],[2591.8,1254.6],[2592.5,1254.5],[2592.9,1253.9],[2593.7,1253.7],[2596.0,1253.5],[2597.3,1253.9],[2597.3,1254.2],[2598.6,1255.0],[2599.4,1256.5],[2600.5,1256.8],[2601.3,1257.8],[2601.3,1258.1],[2600.9,1258.3],[2600.7,1258.1],[2600.4,1258.6],[2599.3,1259.1],[2598.7,1258.8],[2599.6,1260.7],[2601.3,1259.7],[2601.8,1259.8],[2602.5,1258.8],[2603.7,1259.0],[2604.2,1259.7],[2604.8,1260.0],[2604.7,1260.3],[2605.5,1260.7],[2605.4,1261.7],[2604.6,1262.8],[2604.5,1263.4],[2604.8,1262.7],[2605.9,1263.0],[2606.3,1262.6],[2607.0,1264.2],[2606.6,1264.7],[2606.1,1264.9],[2605.4,1264.3],[2604.8,1264.2],[2604.6,1265.5],[2605.3,1266.1],[2605.9,1266.1],[2606.7,1266.9],[2608.9,1268.3],[2608.9,1269.1],[2609.6,1269.7],[2611.0,1269.4],[2611.3,1271.0],[2612.5,1270.5],[2612.5,1269.7],[2613.6,1269.6],[2615.4,1271.2],[2615.3,1271.5],[2615.6,1271.8],[2617.8,1271.3],[2618.4,1272.0],[2619.2,1272.3],[2617.5,1270.8],[2618.2,1270.2],[2618.4,1269.3],[2618.9,1269.0],[2618.6,1268.4],[2618.4,1269.0],[2617.8,1268.3],[2618.0,1268.1],[2617.0,1268.3],[2615.8,1267.7],[2614.9,1268.2],[2614.7,1267.9],[2615.9,1266.4],[2616.7,1266.1],[2617.3,1265.0],[2619.1,1264.7],[2621.1,1265.7],[2623.6,1266.1],[2624.1,1266.5],[2626.9,1267.5],[2628.1,1268.8],[2628.6,1270.7],[2628.9,1270.9],[2630.4,1270.2],[2632.3,1271.0],[2634.1,1270.8],[2634.9,1270.1],[2635.5,1269.1],[2635.3,1267.8],[2635.6,1266.8],[2636.1,1266.4],[2638.1,1266.0],[2638.4,1266.3],[2638.7,1267.2],[2639.2,1267.6],[2640.5,1267.3],[2642.3,1267.4],[2643.9,1266.8],[2645.8,1267.4],[2646.7,1268.3],[2647.3,1268.4],[2648.4,1267.7],[2649.0,1267.6],[2649.7,1268.2],[2650.0,1269.7],[2650.5,1270.4],[2652.5,1270.6],[2652.6,1271.3],[2653.4,1271.9],[2654.6,1271.8],[2656.2,1273.0],[2657.0,1274.5],[2657.7,1274.8],[2658.7,1274.4],[2659.2,1273.0],[2660.1,1273.9],[2661.5,1274.2],[2662.1,1273.5],[2663.2,1273.8],[2664.2,1273.5],[2664.6,1273.1],[2664.4,1271.9],[2664.6,1271.3],[2667.0,1269.3],[2669.2,1269.2],[2671.0,1268.8],[2672.1,1270.0],[2674.6,1268.9],[2677.2,1269.6],[2678.1,1270.2],[2678.7,1270.1],[2679.5,1270.6],[2679.0,1271.3],[2677.4,1270.9],[2677.2,1271.3],[2676.9,1271.4],[2676.6,1272.9],[2677.4,1273.1],[2677.6,1273.6],[2677.9,1273.5],[2678.2,1274.4],[2679.3,1274.3],[2680.4,1274.6],[2680.3,1275.3],[2680.9,1275.3],[2680.7,1275.5],[2680.9,1276.5],[2682.7,1276.2],[2682.7,1275.6],[2684.1,1275.5],[2684.5,1274.6],[2685.0,1274.7],[2685.4,1274.1],[2684.8,1273.9],[2684.5,1272.8],[2684.8,1272.4],[2686.0,1272.3],[2687.7,1274.3],[2687.1,1276.1],[2687.0,1277.6],[2687.9,1278.6],[2688.3,1277.7],[2687.5,1277.1],[2688.4,1277.0],[2689.0,1277.4],[2689.4,1278.3],[2689.3,1278.8],[2687.8,1279.9],[2687.7,1280.8],[2687.1,1280.9],[2686.7,1280.2],[2685.6,1279.6],[2684.6,1280.0],[2684.3,1280.6],[2682.7,1280.0],[2682.9,1279.0],[2682.3,1279.3],[2682.2,1279.7],[2681.8,1279.4],[2682.3,1278.2],[2682.1,1277.8],[2679.2,1277.9],[2679.2,1277.4],[2678.8,1277.7],[2678.5,1277.6],[2678.3,1278.1],[2678.0,1278.2],[2677.7,1278.0],[2678.1,1277.6],[2677.6,1277.4],[2678.1,1277.1],[2677.8,1276.9],[2677.3,1277.3],[2677.0,1278.0],[2677.2,1279.0],[2676.5,1278.5],[2676.3,1278.7],[2675.6,1278.6],[2674.0,1280.0],[2673.1,1280.0],[2672.6,1280.8],[2672.8,1281.3],[2673.4,1281.5],[2673.7,1281.9],[2673.1,1283.1],[2672.5,1283.5],[2673.4,1284.9],[2674.1,1285.0],[2674.9,1285.8],[2675.3,1285.7],[2675.2,1285.9],[2675.5,1286.3],[2676.3,1286.3],[2676.4,1287.1],[2676.1,1287.2],[2675.9,1288.2],[2676.3,1288.5],[2676.4,1289.3],[2677.1,1289.7],[2677.5,1290.8],[2678.4,1291.7],[2678.7,1291.9],[2679.3,1291.7],[2680.3,1292.3],[2681.1,1291.7],[2681.5,1292.5],[2683.5,1293.3],[2684.3,1292.8],[2684.3,1292.5],[2685.3,1293.0],[2685.2,1293.8],[2684.2,1294.2],[2684.2,1295.4],[2684.6,1295.9],[2685.0,1295.7],[2685.2,1295.0],[2686.1,1295.3],[2686.5,1294.9],[2687.1,1295.4],[2688.4,1294.9],[2688.4,1294.6],[2688.7,1294.5],[2688.2,1293.3],[2688.5,1292.6],[2688.8,1292.5],[2688.5,1291.5],[2689.5,1290.4],[2690.4,1291.1],[2690.6,1291.4],[2690.5,1291.6],[2691.0,1292.1],[2690.7,1292.2],[2690.8,1293.2],[2690.5,1294.0],[2690.7,1294.9],[2691.3,1295.1],[2691.5,1294.7],[2691.3,1294.2],[2692.7,1293.5],[2693.1,1293.6],[2693.3,1292.6],[2693.7,1292.2],[2693.3,1291.9],[2693.7,1290.5],[2694.2,1290.2],[2695.6,1291.3],[2696.6,1291.0],[2696.7,1290.5],[2697.7,1289.9],[2697.7,1289.4],[2696.4,1289.1],[2695.7,1288.3],[2695.5,1287.4],[2696.0,1286.5],[2697.4,1285.9],[2696.8,1284.1],[2696.8,1283.3],[2699.0,1282.9],[2701.4,1281.4],[2701.9,1281.4],[2701.7,1281.9],[2702.2,1283.2],[2703.0,1283.4],[2702.7,1283.8],[2702.0,1283.8],[2702.0,1284.5],[2701.7,1284.6],[2699.9,1284.9],[2700.1,1285.6],[2699.9,1286.2],[2700.3,1286.2],[2700.4,1286.6],[2700.7,1286.5],[2701.0,1287.2],[2702.1,1287.2],[2701.9,1288.0],[2702.6,1288.4],[2702.8,1287.6],[2703.0,1287.5],[2702.5,1286.9],[2703.1,1286.8],[2703.5,1286.1],[2704.1,1286.2],[2703.6,1285.6],[2704.1,1285.4],[2704.7,1285.8],[2705.4,1285.6],[2705.8,1284.6],[2707.6,1284.7],[2707.4,1284.5],[2707.9,1283.9],[2707.7,1283.6],[2707.0,1283.4],[2707.2,1283.8],[2706.9,1284.1],[2706.7,1283.8],[2706.5,1284.1],[2706.1,1284.0],[2706.0,1283.6],[2706.5,1283.4],[2706.0,1282.1],[2706.8,1282.0],[2707.3,1281.6],[2707.8,1280.9],[2707.9,1279.2],[2708.6,1279.1],[2709.3,1278.5],[2712.9,1279.5],[2715.4,1280.9],[2715.8,1281.5],[2719.0,1283.0],[2722.9,1282.2],[2724.3,1282.3],[2726.1,1281.1],[2727.7,1280.7],[2728.6,1281.1],[2729.1,1280.9],[2730.1,1279.7],[2730.5,1279.8],[2730.5,1279.6],[2731.3,1280.0],[2733.4,1279.8],[2736.6,1280.3],[2747.0,1276.2],[2754.8,1268.8],[2759.6,1267.8],[2760.0,1262.8],[2761.5,1261.4],[2762.6,1259.2],[2763.2,1259.1],[2763.6,1260.0],[2764.7,1258.6],[2767.4,1258.1],[2766.4,1256.0],[2766.9,1254.6],[2767.0,1252.8],[2767.7,1252.0],[2768.6,1251.5],[2768.8,1250.5],[2767.8,1249.0],[2765.1,1248.4],[2763.7,1246.8],[2763.3,1246.1],[2762.5,1243.0],[2762.0,1242.2],[2760.2,1240.8],[2759.4,1238.7],[2758.3,1237.7],[2758.3,1236.7],[2757.6,1234.7],[2756.2,1232.0],[2755.2,1227.6],[2755.6,1225.6],[2757.3,1222.2],[2757.9,1218.3],[2757.5,1217.0],[2754.5,1214.7],[2754.8,1213.2],[2755.3,1213.7],[2755.5,1212.9],[2755.9,1213.7],[2756.6,1213.5],[2756.6,1213.8],[2757.5,1213.8],[2757.8,1214.2],[2759.6,1214.8],[2760.5,1214.1],[2760.8,1213.2],[2761.1,1213.0],[2762.1,1213.5],[2762.8,1213.5],[2764.4,1214.6],[2765.5,1213.7],[2766.7,1213.5],[2767.3,1213.8],[2767.6,1214.4],[2768.6,1214.3],[2770.4,1214.8],[2770.9,1214.0],[2771.6,1213.7],[2772.4,1213.9],[2772.3,1213.3],[2773.2,1212.8],[2775.0,1212.8],[2775.5,1212.1],[2778.3,1212.4],[2780.1,1210.8],[2781.3,1210.4],[2782.3,1209.6],[2783.5,1210.1],[2784.0,1210.9],[2785.3,1210.7],[2785.6,1210.2],[2784.9,1209.8],[2784.9,1209.4],[2785.1,1209.0],[2786.3,1208.4],[2786.6,1207.3],[2786.1,1206.7],[2786.1,1206.2],[2785.4,1205.4],[2785.4,1204.7],[2785.1,1204.2],[2785.7,1203.6],[2785.4,1202.8],[2785.6,1201.7],[2785.9,1201.7],[2785.6,1201.1],[2787.0,1200.8],[2787.9,1200.1],[2788.4,1200.2],[2789.1,1199.4],[2790.3,1198.8],[2791.0,1198.7],[2792.0,1199.2],[2792.5,1198.8],[2793.4,1199.2],[2793.8,1198.2],[2794.4,1197.7],[2795.6,1197.4],[2796.5,1197.7],[2797.6,1196.3],[2798.2,1196.0],[2798.4,1195.4],[2799.2,1195.1],[2799.2,1193.6],[2799.8,1193.3],[2801.9,1193.4],[2802.4,1193.1],[2802.3,1192.3],[2803.4,1191.2],[2804.4,1191.6],[2804.7,1192.1],[2806.0,1192.0],[2806.5,1192.5],[2807.3,1192.1],[2807.7,1192.5],[2808.2,1192.5],[2808.4,1192.8],[2809.2,1193.0],[2810.0,1194.3],[2810.8,1194.1],[2812.0,1194.4],[2813.0,1194.4],[2813.1,1196.4],[2812.5,1197.0],[2812.3,1197.6],[2812.9,1198.3],[2813.1,1199.9],[2813.5,1200.2],[2813.3,1201.6],[2815.3,1201.4],[2817.7,1200.5],[2817.9,1201.0],[2819.1,1201.1],[2819.2,1201.8],[2818.3,1202.8],[2818.5,1203.9],[2819.9,1204.4],[2820.0,1205.5],[2820.7,1207.4],[2821.1,1207.6],[2821.2,1208.4],[2821.8,1208.7],[2823.1,1208.6],[2824.0,1209.6],[2825.1,1209.4],[2826.2,1207.8],[2827.3,1207.1],[2827.0,1205.4],[2827.4,1205.0],[2829.6,1204.6],[2831.2,1203.4],[2832.2,1203.0],[2832.0,1202.3],[2832.2,1201.8],[2832.1,1200.5],[2831.5,1200.0],[2831.3,1198.2],[2830.6,1197.0],[2831.0,1196.7],[2831.1,1195.8],[2830.9,1194.6],[2831.3,1193.1],[2830.7,1192.2],[2830.9,1191.6],[2830.5,1191.5],[2830.2,1191.0],[2830.5,1190.4],[2830.2,1190.1],[2830.3,1189.4],[2829.6,1187.7],[2828.3,1187.2],[2828.1,1186.4],[2827.8,1186.2],[2829.2,1184.7],[2829.5,1182.5],[2829.4,1182.3],[2828.9,1182.3],[2826.4,1180.1],[2827.8,1178.5],[2827.6,1177.4],[2827.2,1177.0],[2826.7,1177.0],[2826.0,1175.2],[2825.2,1174.9],[2825.1,1174.6],[2826.0,1173.2],[2826.0,1171.4],[2826.7,1170.3],[2826.9,1169.3],[2827.4,1169.2],[2830.2,1170.0],[2833.2,1167.4],[2833.8,1167.2],[2833.3,1166.1],[2833.6,1165.3],[2833.3,1164.6],[2833.6,1164.4],[2833.4,1163.0],[2832.7,1161.8],[2833.0,1160.8],[2832.5,1159.7],[2832.6,1159.1],[2831.6,1158.9],[2831.2,1157.7],[2829.9,1158.4],[2828.5,1159.9],[2826.9,1159.0],[2825.2,1159.9],[2823.4,1160.2],[2823.3,1159.5],[2822.4,1158.7],[2821.3,1159.7],[2820.3,1159.1],[2820.0,1159.4],[2819.1,1159.4],[2819.1,1160.4],[2818.4,1161.6],[2817.5,1161.9],[2816.9,1162.4],[2815.8,1161.6],[2815.2,1162.0],[2814.8,1163.9],[2816.0,1166.0],[2814.9,1167.3],[2814.4,1168.7],[2813.3,1168.0],[2812.6,1166.6],[2810.9,1167.2],[2810.9,1167.6],[2808.6,1166.3],[2806.7,1165.7],[2806.6,1165.4],[2806.0,1165.1],[2804.0,1165.6],[2803.7,1163.7],[2804.0,1163.2],[2804.0,1162.5],[2803.6,1161.9],[2802.3,1161.6],[2802.9,1160.7],[2802.7,1160.3],[2801.9,1159.8],[2801.7,1158.9],[2801.1,1158.3],[2800.0,1158.1],[2799.8,1157.7],[2800.0,1157.1],[2800.6,1156.7],[2800.4,1156.4],[2800.6,1155.7],[2800.5,1154.7],[2799.8,1154.3],[2800.4,1153.1],[2800.1,1152.4],[2800.4,1151.8],[2799.9,1151.0],[2800.6,1150.1],[2800.9,1149.3],[2800.0,1147.9],[2799.8,1147.3],[2800.0,1146.8],[2800.8,1146.5],[2801.1,1146.6],[2801.6,1145.2],[2801.8,1145.0],[2802.8,1145.3],[2803.0,1144.5],[2804.6,1144.6],[2805.1,1145.4],[2805.9,1145.1],[2806.0,1145.5],[2806.8,1145.8],[2807.8,1145.5],[2808.2,1144.9],[2808.2,1143.9],[2809.3,1144.1],[2809.7,1143.2],[2809.4,1142.8],[2809.4,1141.0],[2809.0,1140.7],[2808.0,1140.8],[2806.8,1139.8],[2807.0,1137.9],[2805.5,1136.9],[2805.2,1134.8],[2806.2,1132.7],[2808.0,1131.7],[2808.0,1131.2],[2809.2,1130.4],[2809.3,1129.6],[2809.9,1129.3],[2810.0,1128.1],[2810.7,1127.6],[2811.1,1126.7],[2811.0,1126.3],[2809.2,1124.5],[2808.8,1123.5],[2807.1,1122.7],[2805.6,1123.2],[2804.4,1123.0],[2803.1,1121.8],[2802.1,1122.7],[2800.9,1123.1],[2801.7,1123.8],[2801.6,1124.5],[2802.2,1125.2],[2801.7,1127.2],[2799.8,1128.4],[2797.1,1129.2],[2796.7,1130.4],[2797.4,1131.0],[2797.0,1131.6],[2797.3,1132.3],[2795.7,1133.4],[2796.1,1134.6],[2796.9,1135.5],[2796.9,1136.5],[2796.0,1136.5],[2794.4,1137.8],[2793.6,1138.9],[2793.8,1139.5],[2792.0,1139.0],[2791.7,1138.6],[2791.8,1138.2],[2791.3,1138.0],[2791.1,1138.5],[2790.7,1138.5],[2789.9,1139.6],[2788.1,1138.7],[2787.9,1138.1],[2787.0,1137.4],[2786.7,1137.7],[2786.0,1137.5],[2785.5,1137.6],[2785.2,1137.3],[2784.2,1137.2],[2783.2,1135.9],[2780.6,1134.9],[2780.0,1134.2],[2779.1,1134.4],[2777.4,1136.0],[2776.9,1135.9],[2775.8,1134.7],[2776.2,1133.8],[2775.5,1132.8],[2776.1,1132.4],[2776.2,1131.7],[2775.6,1130.9],[2775.4,1129.4],[2774.4,1129.1],[2773.4,1129.4],[2772.4,1130.4],[2771.8,1129.6],[2771.3,1129.7],[2770.4,1129.1],[2770.4,1128.9],[2769.2,1128.4],[2768.0,1128.6],[2767.3,1129.3],[2764.9,1129.3],[2763.6,1130.1],[2763.4,1130.5],[2763.0,1130.5],[2762.6,1130.1],[2761.7,1130.8],[2759.8,1133.4],[2759.3,1135.4],[2758.7,1135.9],[2758.3,1136.8],[2755.6,1138.0],[2755.6,1138.9],[2756.2,1139.5],[2755.7,1141.6],[2755.0,1143.0],[2755.4,1145.4],[2755.2,1147.7],[2755.7,1148.5],[2755.4,1149.7],[2754.4,1149.6],[2754.4,1150.1],[2755.3,1150.2],[2755.4,1152.8],[2753.2,1151.6],[2752.5,1150.5],[2752.5,1149.1],[2751.5,1148.1],[2749.8,1148.7],[2749.5,1149.7],[2748.8,1150.0],[2748.1,1151.0],[2748.5,1152.1],[2747.7,1152.7],[2747.1,1152.1],[2745.9,1152.0],[2745.7,1152.3],[2743.7,1152.0],[2741.5,1151.1],[2740.9,1149.7],[2741.2,1149.2],[2740.9,1147.7],[2741.3,1147.3],[2740.4,1146.1],[2738.9,1145.5],[2739.1,1144.0],[2740.3,1142.6],[2741.2,1142.6],[2741.6,1142.0],[2741.8,1141.0],[2741.5,1140.8],[2741.8,1140.6],[2741.3,1139.8],[2742.0,1138.7],[2741.3,1137.5],[2741.4,1136.8],[2741.9,1135.7],[2743.0,1135.5],[2743.3,1134.2],[2742.7,1133.3],[2743.3,1132.4],[2743.0,1131.3],[2742.2,1130.9],[2742.0,1130.3],[2742.2,1129.0],[2741.3,1128.1],[2741.0,1127.3],[2740.3,1126.9],[2740.2,1125.8],[2739.7,1125.5],[2739.9,1125.0],[2739.6,1124.3],[2739.8,1123.8],[2739.5,1123.4],[2739.6,1121.9],[2738.5,1121.8],[2737.5,1121.3],[2737.7,1120.7],[2737.4,1119.7],[2737.0,1119.3],[2736.1,1119.0],[2735.6,1117.3],[2735.8,1116.6],[2735.6,1115.7],[2734.7,1114.7],[2733.0,1114.7],[2732.7,1113.7],[2731.0,1112.7],[2730.0,1110.7],[2729.3,1110.6],[2728.4,1109.7],[2727.6,1109.6],[2726.3,1108.7],[2727.7,1105.3],[2726.9,1104.0],[2726.8,1102.7],[2725.5,1102.3],[2724.7,1102.5],[2722.6,1101.4],[2722.2,1101.0],[2722.2,1100.3],[2721.6,1099.6],[2721.5,1098.8],[2722.7,1097.4],[2723.2,1094.8],[2722.7,1094.7],[2722.4,1094.1],[2721.9,1094.1],[2721.6,1093.3],[2720.6,1093.3],[2720.7,1092.4],[2720.1,1092.4],[2720.2,1092.2],[2722.1,1091.1],[2722.4,1089.8],[2722.0,1089.2],[2722.8,1088.5],[2722.6,1087.5],[2724.4,1087.5],[2724.9,1086.7],[2725.8,1086.8],[2725.7,1086.3],[2726.4,1085.9],[2726.4,1085.6],[2726.8,1085.9],[2727.1,1085.8],[2727.1,1084.4],[2727.9,1084.7],[2728.1,1084.6],[2728.1,1084.2],[2727.2,1083.6],[2727.3,1082.8],[2726.4,1081.7],[2725.5,1081.5],[2725.1,1080.3],[2725.3,1079.4],[2725.0,1079.2],[2725.2,1079.1],[2724.1,1077.9],[2724.3,1077.2],[2723.7,1076.0],[2724.0,1075.9],[2723.8,1075.6],[2723.1,1075.7],[2722.6,1075.3],[2721.2,1075.8],[2720.9,1075.7],[2721.1,1077.1],[2720.5,1077.2],[2720.3,1077.5],[2719.9,1077.2],[2719.5,1077.3],[2719.0,1076.8],[2718.3,1077.2],[2717.9,1078.0],[2716.6,1077.7],[2716.1,1077.5],[2715.8,1076.8],[2715.1,1076.9],[2714.5,1076.5],[2714.6,1077.8],[2716.0,1079.9],[2717.0,1080.6],[2716.7,1081.0],[2716.4,1080.6],[2716.1,1081.0],[2715.9,1082.7],[2715.1,1083.8],[2715.3,1084.9],[2714.5,1086.2],[2714.0,1086.2],[2712.8,1087.7],[2713.2,1089.4],[2712.8,1090.8],[2711.6,1090.5],[2710.8,1090.9],[2707.9,1093.9],[2707.0,1093.8],[2706.6,1094.2],[2705.2,1094.3],[2704.8,1093.9],[2704.4,1094.0],[2704.9,1096.1],[2705.9,1097.6],[2706.9,1098.0],[2707.5,1098.8],[2707.7,1099.9],[2707.9,1099.7],[2708.1,1100.1],[2707.6,1100.4],[2708.0,1100.9],[2708.8,1100.6],[2709.6,1102.1],[2709.3,1103.7],[2707.9,1104.4],[2705.7,1106.5],[2705.3,1105.7],[2704.0,1105.6],[2702.8,1106.3],[2702.2,1106.4],[2700.8,1108.7],[2699.4,1107.3],[2698.6,1105.9],[2697.3,1106.4],[2696.4,1106.4],[2695.9,1107.3],[2695.2,1107.1],[2694.2,1107.5],[2693.4,1108.7],[2690.7,1108.5],[2690.5,1109.7],[2689.2,1110.8],[2690.0,1112.2],[2688.8,1112.3],[2688.7,1112.9],[2688.0,1112.9],[2687.7,1113.2],[2687.4,1114.6],[2686.9,1115.3],[2686.1,1115.6],[2686.1,1116.2],[2685.1,1116.9],[2684.4,1119.1],[2683.6,1119.5],[2683.1,1119.3],[2681.3,1120.3],[2679.6,1120.6],[2679.1,1122.0],[2677.6,1122.4],[2677.4,1123.0],[2677.9,1123.8],[2678.4,1124.1],[2676.2,1127.9],[2677.2,1128.6],[2677.4,1130.3],[2678.2,1130.5],[2678.3,1131.2],[2679.1,1131.9],[2678.7,1134.1],[2679.4,1135.1],[2679.1,1137.0],[2678.6,1137.8],[2679.4,1138.8],[2678.8,1139.8],[2679.2,1140.6],[2678.3,1141.8],[2678.6,1142.4],[2678.3,1143.1],[2678.9,1144.2],[2677.4,1146.3],[2676.4,1146.3],[2675.2,1145.7],[2674.5,1145.7],[2673.3,1144.9],[2671.3,1144.9],[2668.2,1142.0],[2667.4,1141.7],[2666.8,1142.0],[2666.1,1140.7],[2665.4,1140.0],[2666.5,1139.4],[2667.0,1139.6],[2667.5,1139.0],[2667.6,1138.4],[2667.3,1138.0],[2667.7,1137.6],[2667.3,1136.6],[2666.3,1136.2],[2665.1,1135.0],[2664.2,1135.4],[2663.5,1135.1],[2663.3,1134.7],[2663.7,1133.7],[2663.2,1133.4],[2663.5,1133.1],[2662.7,1133.1],[2662.5,1132.5],[2661.3,1132.4],[2660.5,1131.8],[2660.3,1131.3],[2660.6,1130.9],[2659.8,1130.1],[2659.6,1128.9],[2658.6,1128.2],[2658.2,1128.3],[2657.0,1127.6],[2655.7,1127.4],[2654.6,1128.0],[2653.8,1128.1],[2652.6,1126.9],[2652.0,1125.7],[2651.4,1125.6],[2651.0,1124.9],[2649.9,1124.1],[2649.9,1123.6],[2649.5,1123.4],[2649.7,1123.0],[2651.1,1122.5],[2651.1,1122.2],[2651.8,1122.2],[2652.2,1120.7],[2652.6,1120.7],[2653.1,1119.9],[2654.0,1119.7],[2654.4,1118.0],[2655.0,1117.1],[2655.2,1115.8],[2656.1,1114.8],[2656.1,1114.2],[2655.6,1113.9],[2654.9,1112.6],[2655.4,1110.9],[2654.5,1109.7],[2653.1,1109.5],[2652.3,1109.0],[2652.2,1107.6],[2651.8,1106.9],[2649.7,1106.2],[2648.8,1106.3],[2647.6,1105.7],[2646.1,1105.7],[2645.7,1103.4],[2645.2,1102.7],[2645.1,1102.1],[2646.2,1099.3],[2645.2,1098.8],[2644.4,1097.9],[2644.8,1097.2],[2644.3,1096.5],[2644.4,1095.8],[2643.6,1095.8],[2642.6,1094.0],[2641.7,1094.4],[2640.2,1094.0],[2636.4,1094.0],[2635.3,1092.0],[2634.0,1091.5],[2634.4,1090.4],[2633.8,1089.7],[2634.1,1089.3],[2634.0,1088.7],[2633.5,1088.5],[2633.3,1087.3],[2634.0,1086.3],[2633.6,1085.4],[2633.2,1085.4],[2633.0,1085.1],[2632.6,1085.6],[2630.9,1085.6],[2629.6,1086.2],[2628.0,1085.1],[2625.6,1087.3],[2624.0,1087.8],[2623.8,1087.1],[2623.0,1085.9],[2621.9,1085.8],[2620.8,1087.1],[2621.0,1088.5],[2620.2,1089.2],[2618.8,1089.5],[2618.5,1090.4],[2617.5,1091.6],[2616.9,1091.7],[2615.6,1091.0],[2614.0,1091.2],[2613.3,1090.9],[2611.6,1091.0],[2611.1,1091.4],[2610.8,1092.7],[2608.6,1092.8],[2608.0,1091.6],[2608.4,1090.2],[2608.1,1089.5],[2607.7,1089.3],[2606.9,1089.4],[2606.2,1090.1],[2605.3,1089.6],[2604.7,1090.1],[2604.2,1089.3],[2603.0,1089.0],[2602.5,1088.4],[2602.8,1087.1],[2602.4,1086.9],[2601.6,1087.1],[2601.4,1086.8],[2600.4,1086.7],[2599.1,1084.9],[2597.8,1084.1],[2597.1,1084.4],[2595.9,1082.8],[2595.6,1082.8],[2594.4,1083.6],[2594.0,1083.5],[2593.6,1084.3],[2592.7,1084.9],[2591.1,1084.3],[2590.6,1084.5],[2590.5,1085.0],[2589.4,1085.1],[2588.8,1085.6],[2588.1,1084.9],[2587.4,1083.2],[2587.0,1083.2],[2585.9,1081.9],[2585.3,1082.4],[2584.6,1082.1],[2583.7,1082.3],[2582.7,1081.9],[2582.7,1081.4],[2581.5,1080.5],[2581.3,1079.9],[2581.5,1079.1],[2580.7,1078.6],[2579.8,1079.1],[2579.5,1079.1],[2578.5,1080.0],[2578.7,1080.6],[2577.9,1080.9],[2576.4,1080.2],[2576.2,1079.6],[2575.1,1078.7],[2573.8,1078.7],[2573.1,1080.1],[2573.3,1080.5],[2572.2,1081.6],[2571.9,1082.7],[2570.9,1083.2],[2571.0,1084.3],[2570.7,1084.7],[2570.1,1085.0],[2569.4,1085.8],[2568.7,1087.5],[2568.9,1089.3],[2567.3,1090.0],[2566.7,1090.9],[2566.8,1091.4],[2567.8,1092.0],[2567.0,1092.9],[2566.8,1094.1],[2566.4,1094.5],[2566.1,1094.2],[2564.9,1094.9],[2564.6,1096.6],[2563.4,1097.8],[2563.2,1097.8],[2562.2,1100.1],[2561.7,1100.0],[2561.0,1100.6],[2561.2,1101.5],[2560.2,1101.7],[2559.1,1100.1],[2557.9,1099.8],[2557.6,1099.2],[2556.6,1099.6],[2556.1,1100.1],[2556.8,1102.1],[2557.7,1102.6],[2557.4,1103.2],[2557.7,1103.9],[2557.0,1105.0],[2558.0,1106.4],[2557.8,1107.0],[2558.4,1108.2],[2557.6,1108.4],[2557.0,1108.1],[2556.3,1108.4],[2554.6,1108.5],[2553.6,1109.2],[2551.8,1108.8],[2551.2,1109.6],[2550.5,1109.6],[2549.9,1111.6],[2550.0,1112.6],[2551.7,1114.6],[2551.0,1117.2],[2552.4,1119.3],[2552.4,1120.3],[2553.1,1120.5],[2553.8,1122.0],[2555.0,1122.8],[2555.0,1123.3],[2555.4,1124.0],[2555.3,1124.9],[2555.8,1125.6],[2555.2,1126.8],[2555.0,1127.0],[2554.4,1126.7],[2553.5,1127.8],[2553.1,1127.8],[2553.1,1128.5],[2552.3,1129.5],[2551.4,1130.1],[2550.8,1130.0],[2550.5,1131.5],[2549.6,1131.5],[2549.6,1131.9],[2548.6,1133.8],[2548.7,1134.6],[2549.0,1135.0],[2550.3,1135.3],[2551.3,1136.5],[2551.4,1137.0],[2551.0,1137.7],[2552.5,1141.9],[2541.9,1145.1],[2529.4,1145.4],[2522.1,1141.0],[2515.1,1139.7],[2508.8,1135.0],[2506.1,1129.7],[2508.3,1128.5],[2508.3,1127.7],[2508.6,1127.2],[2507.5,1126.3],[2507.4,1125.8],[2508.3,1124.1],[2509.2,1123.3],[2509.1,1122.9],[2509.6,1122.5],[2510.6,1122.9],[2511.8,1124.3],[2511.8,1123.4],[2513.0,1123.4],[2512.6,1122.8],[2512.9,1122.7],[2513.0,1122.0],[2511.7,1119.9],[2510.4,1118.9],[2508.6,1118.2],[2508.2,1117.8],[2507.0,1117.9],[2506.1,1117.3],[2505.3,1116.4],[2504.8,1116.3],[2504.2,1115.4],[2503.4,1115.1],[2503.5,1113.5],[2503.2,1113.3],[2502.3,1112.6],[2500.3,1111.8],[2500.0,1111.2],[2499.8,1111.5],[2499.4,1110.8],[2498.7,1110.7],[2496.5,1111.1],[2495.9,1112.1],[2494.6,1111.7],[2492.9,1112.0],[2492.5,1111.0],[2491.9,1110.8],[2491.6,1110.2],[2491.0,1110.9],[2490.0,1111.2],[2489.1,1111.0],[2488.4,1111.4],[2487.6,1111.2],[2487.0,1110.1],[2485.5,1109.6],[2485.4,1110.1],[2486.2,1110.7],[2486.1,1111.4],[2487.5,1114.6],[2488.0,1114.3],[2488.5,1115.5],[2488.2,1116.2],[2486.2,1117.2],[2486.9,1117.8],[2486.6,1118.3],[2486.9,1119.1],[2487.4,1119.5],[2488.4,1119.2],[2488.2,1120.0],[2489.1,1119.8],[2490.0,1121.0],[2491.0,1121.2],[2491.6,1121.8],[2492.6,1120.9],[2493.9,1122.5],[2494.2,1122.1],[2494.7,1122.0],[2494.7,1122.3],[2495.8,1122.6],[2496.9,1121.6],[2498.4,1122.7],[2498.7,1123.2],[2498.4,1123.4],[2498.3,1124.5],[2497.6,1125.2],[2497.9,1125.4],[2497.1,1126.1],[2497.2,1126.6],[2497.0,1126.8],[2497.9,1127.9],[2498.4,1127.8],[2498.4,1129.9],[2499.7,1131.6],[2499.9,1132.8],[2500.7,1133.2],[2500.9,1133.7],[2501.4,1134.0],[2501.7,1135.1],[2502.4,1135.8],[2501.6,1137.3],[2500.8,1137.1],[2498.1,1139.6],[2498.1,1139.2],[2497.5,1139.5],[2496.9,1140.6],[2494.3,1141.5]],[[2717.8,1091.5],[2719.2,1091.2],[2719.4,1092.2],[2719.2,1093.6],[2718.4,1093.7]],[[2696.0,1283.0],[2696.0,1283.5],[2695.5,1283.6],[2695.6,1284.2],[2694.9,1285.7],[2694.5,1285.7],[2693.6,1285.0],[2693.2,1285.2],[2693.3,1285.4],[2692.5,1285.2],[2692.0,1285.5],[2692.1,1284.9],[2692.7,1284.5],[2692.9,1283.7],[2692.3,1283.1],[2691.6,1282.9],[2692.0,1282.7],[2692.0,1282.4],[2692.8,1282.5],[2693.9,1283.5],[2695.3,1282.9]]],"lakes":[[[2725.0,1098.0],[2725.0,1096.8],[2724.0,1096.8],[2723.0,1095.6],[2721.9,1095.3],[2721.4,1094.7],[2719.5,1093.9],[2719.0,1093.1],[2719.0,1092.6],[2718.7,1092.3],[2718.2,1090.0],[2718.4,1089.6],[2718.3,1088.9],[2718.6,1088.5],[2718.6,1088.0],[2719.3,1087.6],[2719.3,1087.1],[2719.9,1086.4],[2719.6,1084.9],[2719.3,1084.9],[2719.0,1085.1],[2719.1,1085.5],[2718.8,1085.9],[2718.9,1086.7],[2718.6,1087.2],[2717.1,1088.3],[2716.3,1087.5],[2716.1,1087.0],[2715.3,1086.1],[2714.3,1085.6],[2713.8,1085.0],[2713.8,1084.6],[2713.2,1084.8],[2713.1,1085.0],[2713.4,1085.7],[2713.3,1086.3],[2712.7,1086.8],[2712.4,1088.0],[2712.6,1088.8],[2712.9,1089.1],[2712.5,1089.8],[2712.6,1090.2],[2711.5,1090.2],[2711.3,1090.7],[2710.7,1090.8],[2710.3,1091.1],[2710.1,1091.4],[2710.2,1091.9],[2710.8,1092.2],[2711.2,1091.7],[2711.3,1091.8],[2711.0,1091.4],[2711.0,1090.9],[2711.4,1090.7],[2711.9,1090.8],[2712.2,1090.9],[2712.4,1091.2],[2712.0,1091.9],[2712.7,1092.2],[2712.9,1092.6],[2712.7,1093.9],[2713.0,1094.5],[2713.3,1094.4],[2713.7,1094.8],[2714.1,1094.6],[2714.1,1093.9],[2713.1,1091.9],[2713.4,1090.6],[2713.7,1090.3],[2713.5,1090.0],[2713.7,1089.8],[2713.2,1087.9],[2714.2,1086.8],[2714.7,1086.8],[2716.2,1088.7],[2716.6,1089.8],[2717.0,1090.2],[2717.8,1090.2],[2717.1,1090.5],[2716.9,1090.8],[2717.0,1091.8],[2717.6,1092.8],[2717.7,1093.5],[2717.6,1094.1],[2716.8,1094.7],[2717.1,1095.7],[2717.7,1095.9],[2718.0,1095.6],[2718.1,1095.9],[2718.5,1096.0],[2718.9,1095.5],[2719.5,1095.4],[2721.3,1096.1],[2722.8,1097.6],[2724.2,1098.3],[2727.8,1098.3],[2728.5,1098.6],[2729.0,1099.2],[2729.9,1099.7],[2730.4,1099.2],[2730.6,1098.7],[2730.6,1098.5],[2730.0,1098.0]],[[2510.9,1134.0],[2510.6,1133.8],[2510.6,1133.3],[2510.2,1132.6],[2509.0,1131.0],[2509.1,1130.5],[2508.7,1129.5],[2508.3,1129.0],[2507.7,1128.8],[2507.8,1128.2],[2507.3,1127.1],[2506.7,1126.7],[2505.3,1124.5],[2504.6,1124.5],[2504.3,1124.3],[2504.0,1123.7],[2503.8,1122.4],[2504.0,1122.0],[2503.9,1121.3],[2502.5,1119.0],[2502.2,1118.8],[2502.3,1118.7],[2501.6,1118.3],[2501.5,1118.4],[2501.1,1118.0],[2501.0,1118.2],[2501.1,1118.0],[2500.9,1117.8],[2500.4,1118.1],[2500.8,1118.5],[2501.1,1118.4],[2500.8,1118.5],[2500.7,1119.3],[2500.9,1119.7],[2500.5,1120.3],[2500.9,1122.4],[2500.7,1123.0],[2501.6,1124.3],[2501.9,1124.4],[2501.9,1124.3],[2502.3,1125.4],[2502.0,1126.4],[2502.4,1127.2],[2502.3,1127.9],[2502.9,1128.5],[2503.7,1129.8],[2504.4,1130.5],[2504.8,1131.7],[2504.9,1132.3],[2505.2,1132.7],[2505.2,1133.7],[2506.3,1135.4],[2507.3,1136.3],[2507.4,1136.8],[2508.1,1137.6],[2508.3,1137.5],[2508.4,1138.0],[2509.2,1138.6],[2509.7,1138.6],[2509.9,1138.4],[2510.5,1138.5],[2510.7,1138.9],[2511.1,1139.1],[2511.0,1140.0],[2511.7,1141.0],[2511.8,1142.0],[2512.1,1142.0],[2512.3,1142.3],[2512.9,1142.6],[2513.9,1143.7],[2514.0,1144.2],[2515.0,1144.8],[2515.5,1145.7],[2516.1,1146.1],[2516.5,1146.1],[2518.3,1146.6],[2519.0,1146.4],[2519.6,1145.9],[2520.4,1145.8],[2521.8,1146.9],[2524.0,1147.4],[2524.4,1148.0],[2525.0,1147.9],[2524.9,1148.3],[2525.2,1148.9],[2525.6,1149.3],[2526.5,1149.4],[2526.6,1150.1],[2527.1,1150.4],[2527.0,1150.6],[2527.2,1150.6],[2527.1,1150.4],[2527.6,1150.8],[2528.0,1151.2],[2528.2,1151.8],[2528.6,1152.0],[2529.0,1151.9],[2529.0,1152.1],[2529.0,1152.0],[2529.2,1152.1],[2529.8,1151.8],[2530.7,1151.1],[2532.2,1151.1],[2532.6,1151.1],[2533.0,1151.6],[2533.5,1151.7],[2533.9,1152.2],[2534.7,1152.1],[2534.9,1152.3],[2535.8,1151.5],[2536.0,1151.4],[2536.0,1151.6],[2536.2,1151.6],[2537.0,1151.0],[2537.0,1151.2],[2537.3,1151.0],[2537.4,1151.0],[2537.6,1150.7],[2538.1,1151.0],[2539.0,1150.7],[2540.6,1150.8],[2540.8,1150.6],[2541.7,1150.5],[2542.1,1150.3],[2542.4,1150.3],[2543.3,1149.9],[2544.7,1148.8],[2544.9,1148.6],[2545.5,1148.6],[2545.9,1148.9],[2546.7,1148.9],[2547.9,1147.9],[2549.3,1147.2],[2550.1,1147.2],[2551.6,1146.8],[2551.6,1146.6],[2551.8,1146.7],[2552.5,1146.7],[2552.7,1146.5],[2553.4,1146.5],[2553.6,1145.7],[2554.9,1145.3],[2555.5,1144.1],[2555.9,1144.3],[2556.6,1144.2],[2557.2,1143.5],[2557.5,1143.6],[2557.4,1143.4],[2557.8,1143.2],[2558.8,1143.4],[2559.3,1142.8],[2559.3,1142.3],[2559.5,1142.1],[2560.0,1142.2],[2560.3,1141.7],[2560.4,1141.2],[2560.7,1140.9],[2560.9,1140.1],[2560.9,1139.7],[2560.5,1139.1],[2560.5,1138.7],[2560.1,1138.4],[2560.0,1138.6],[2560.0,1138.3],[2559.0,1138.5],[2558.2,1138.3],[2557.7,1138.4],[2557.5,1138.9],[2557.6,1138.5],[2557.4,1138.4],[2556.0,1138.1],[2555.3,1138.3],[2555.5,1138.0],[2555.3,1138.2],[2555.5,1137.7],[2555.3,1137.3],[2555.2,1137.5],[2555.1,1137.3],[2554.4,1137.6],[2553.2,1137.3],[2551.7,1137.9],[2551.3,1138.3],[2550.2,1138.2],[2547.8,1139.0],[2547.6,1139.3],[2545.9,1139.5],[2545.0,1139.9],[2542.4,1139.9],[2540.6,1139.5],[2538.3,1139.7],[2535.6,1139.3],[2534.6,1139.3],[2531.3,1138.5],[2529.4,1139.5],[2529.5,1139.6],[2528.9,1139.7],[2529.0,1139.4],[2528.8,1139.6],[2528.8,1139.4],[2528.7,1139.3],[2528.5,1139.6],[2528.3,1139.5],[2528.4,1139.2],[2528.2,1139.5],[2527.2,1139.0],[2526.7,1138.5],[2526.5,1138.3],[2526.4,1137.2],[2526.0,1136.4],[2525.5,1136.2],[2525.5,1136.4],[2525.4,1136.2],[2522.5,1134.8],[2521.1,1134.8],[2520.4,1133.8],[2519.9,1133.6],[2519.4,1132.7],[2519.1,1132.7],[2519.3,1132.6],[2518.6,1132.9],[2518.6,1132.7],[2518.2,1133.0],[2518.2,1132.7],[2518.1,1133.0],[2517.2,1133.5],[2517.2,1133.4],[2516.4,1134.7],[2516.3,1135.7],[2515.7,1136.0],[2514.8,1136.0],[2514.2,1136.2],[2514.0,1135.9],[2512.6,1135.6],[2512.6,1135.4],[2511.7,1134.9]],[[2683.4,1246.8],[2683.5,1246.8],[2683.7,1246.3],[2684.0,1245.3],[2684.6,1245.1],[2685.1,1244.4],[2686.1,1241.8],[2686.1,1241.4],[2686.3,1240.9],[2689.0,1237.1],[2690.0,1236.3],[2690.6,1236.2],[2690.8,1235.9],[2691.5,1235.9],[2691.8,1235.6],[2692.5,1235.6],[2692.7,1235.3],[2693.7,1235.0],[2694.6,1234.5],[2694.6,1234.3],[2695.5,1233.7],[2696.0,1233.6],[2696.7,1232.8],[2697.4,1232.7],[2698.2,1232.2],[2698.7,1232.4],[2699.9,1232.2],[2700.8,1232.4],[2701.4,1232.3],[2701.7,1232.5],[2702.1,1232.4],[2702.6,1232.9],[2703.0,1233.0],[2703.1,1232.8],[2704.3,1232.6],[2704.5,1231.9],[2703.9,1231.6],[2704.1,1231.3],[2704.2,1231.4],[2704.1,1231.2],[2705.0,1231.0],[2705.5,1230.5],[2706.3,1230.4],[2706.4,1230.3],[2706.5,1230.5],[2706.5,1230.3],[2706.8,1230.5],[2707.0,1230.5],[2706.7,1230.7],[2706.9,1231.0],[2707.6,1231.1],[2708.1,1230.7],[2708.7,1230.7],[2709.0,1230.4],[2711.3,1231.3],[2711.9,1231.3],[2712.1,1231.6],[2714.3,1231.5],[2714.2,1231.2],[2713.8,1231.1],[2713.8,1230.7],[2714.1,1230.7],[2713.6,1230.3],[2713.3,1230.2],[2713.5,1230.4],[2713.3,1230.3],[2713.3,1230.5],[2713.4,1230.2],[2713.1,1230.1],[2710.8,1229.3],[2710.5,1229.2],[2710.6,1229.4],[2710.4,1229.2],[2710.5,1229.4],[2710.0,1229.6],[2710.3,1229.2],[2709.9,1229.3],[2709.8,1229.6],[2709.9,1229.6],[2709.7,1229.7],[2709.4,1229.4],[2709.0,1229.5],[2708.9,1229.2],[2708.9,1229.4],[2707.9,1229.2],[2708.0,1228.8],[2707.8,1229.2],[2707.7,1228.8],[2707.7,1229.0],[2707.5,1228.8],[2707.7,1229.1],[2707.4,1229.1],[2707.4,1228.9],[2707.3,1229.0],[2707.1,1229.0],[2707.3,1228.9],[2707.0,1229.0],[2707.4,1228.6],[2707.1,1228.6],[2707.3,1228.5],[2707.1,1228.5],[2707.1,1228.0],[2706.3,1227.7],[2705.6,1228.1],[2705.2,1227.9],[2704.7,1228.1],[2704.5,1228.0],[2704.3,1228.6],[2703.5,1228.8],[2703.1,1229.1],[2703.1,1228.9],[2702.6,1229.0],[2702.7,1229.3],[2702.5,1229.4],[2702.4,1229.2],[2701.2,1229.4],[2701.2,1229.2],[2699.9,1229.4],[2699.1,1229.2],[2698.9,1229.3],[2698.5,1229.0],[2698.4,1229.2],[2698.8,1229.4],[2698.7,1229.6],[2698.5,1229.3],[2698.5,1229.5],[2698.3,1229.4],[2698.4,1229.5],[2698.0,1228.9],[2697.9,1229.0],[2697.9,1228.8],[2697.3,1228.5],[2696.7,1228.7],[2695.6,1230.3],[2694.6,1230.8],[2694.4,1231.1],[2694.1,1231.1],[2693.5,1231.9],[2692.6,1232.5],[2691.8,1233.9],[2691.1,1234.1],[2690.6,1233.9],[2689.7,1234.2],[2687.3,1235.5],[2686.6,1236.5],[2686.5,1237.2],[2685.8,1238.4],[2684.8,1239.8],[2684.5,1241.1],[2683.0,1244.1],[2682.8,1244.8],[2682.9,1246.2]],[[2703.7,1230.7],[2703.1,1230.3],[2702.8,1230.3],[2702.9,1230.4],[2702.7,1230.5],[2702.5,1229.5],[2702.8,1229.4],[2703.1,1230.0],[2703.5,1230.1]],[[2584.2,1220.4],[2584.4,1220.4],[2584.3,1220.3],[2584.6,1220.1],[2584.5,1220.0],[2584.6,1220.1],[2584.4,1219.8],[2584.6,1219.6],[2584.4,1219.7],[2583.5,1218.5],[2583.2,1217.4],[2582.8,1217.1],[2582.6,1216.5],[2582.3,1216.1],[2582.1,1214.9],[2581.6,1214.4],[2581.0,1213.1],[2580.4,1212.5],[2580.1,1212.7],[2579.6,1211.5],[2578.7,1210.8],[2578.3,1210.8],[2578.1,1210.9],[2578.1,1210.8],[2577.3,1210.3],[2575.8,1209.7],[2575.0,1209.7],[2574.3,1210.4],[2574.4,1210.6],[2574.2,1210.7],[2574.1,1211.0],[2574.1,1210.7],[2574.0,1210.7],[2573.0,1210.6],[2572.7,1210.7],[2572.5,1211.1],[2572.7,1211.3],[2572.4,1211.3],[2572.2,1211.6],[2572.4,1212.0],[2573.6,1212.2],[2574.9,1212.8],[2575.4,1213.8],[2578.1,1215.6],[2580.1,1216.7],[2580.6,1217.5],[2582.3,1218.7],[2583.3,1219.8]],[[2577.6,1213.9],[2577.4,1214.0],[2577.2,1213.9],[2577.3,1213.5],[2577.1,1213.1],[2577.0,1213.1],[2577.1,1213.0],[2576.9,1212.7],[2576.2,1212.3],[2574.7,1211.0],[2574.3,1210.7],[2574.7,1210.7],[2576.8,1212.1],[2578.0,1213.5]],[[2652.0,1225.0],[2652.2,1224.9],[2652.2,1224.7],[2652.4,1224.9],[2652.8,1224.4],[2653.1,1224.4],[2654.3,1223.0],[2656.1,1221.7],[2656.9,1220.8],[2657.2,1220.0],[2656.4,1218.8],[2655.7,1219.0],[2655.3,1219.5],[2654.4,1220.0],[2653.3,1220.9],[2652.0,1222.5],[2651.8,1223.7],[2651.9,1224.6],[2652.1,1224.6],[2651.8,1224.8]],[[2678.6,1226.2],[2678.8,1226.2],[2678.8,1225.7],[2679.0,1225.7],[2679.0,1225.5],[2679.5,1225.8],[2680.2,1225.6],[2680.3,1225.4],[2680.6,1225.5],[2681.0,1225.0],[2681.1,1225.2],[2681.0,1225.0],[2681.5,1224.8],[2681.3,1223.1],[2680.9,1222.4],[2681.0,1221.1],[2680.1,1219.7],[2680.8,1218.0],[2681.2,1217.8],[2682.4,1215.9],[2682.3,1215.3],[2682.7,1214.2],[2682.2,1212.9],[2681.7,1212.8],[2681.3,1213.6],[2680.4,1214.1],[2678.9,1215.5],[2678.3,1215.7],[2677.9,1216.7],[2678.9,1217.8],[2679.5,1218.2],[2679.6,1218.6],[2679.3,1218.8],[2678.5,1218.7],[2677.9,1219.3],[2677.8,1220.4],[2678.4,1221.5],[2678.3,1221.6],[2677.9,1221.3],[2677.3,1221.7],[2677.3,1222.4],[2677.7,1222.7],[2677.6,1223.2],[2677.7,1223.3],[2677.4,1223.5],[2677.4,1224.1],[2676.9,1225.0],[2677.6,1225.9],[2678.0,1225.7],[2678.1,1226.0],[2678.6,1226.1]],[[2675.6,1215.0],[2676.0,1214.7],[2675.7,1214.5],[2675.5,1214.0],[2675.3,1212.9],[2675.1,1212.5],[2675.1,1211.7],[2674.5,1210.8],[2673.2,1209.8],[2672.7,1209.1],[2672.8,1208.9],[2673.1,1209.0],[2673.2,1208.8],[2673.8,1209.2],[2674.6,1209.1],[2675.0,1209.4],[2675.8,1209.5],[2676.6,1209.2],[2677.2,1208.6],[2678.2,1208.6],[2678.7,1207.8],[2679.3,1207.5],[2679.6,1206.3],[2678.9,1205.8],[2678.7,1205.4],[2679.2,1205.2],[2679.7,1205.3],[2680.2,1204.9],[2682.0,1205.3],[2683.4,1204.7],[2684.5,1204.8],[2685.0,1205.0],[2686.3,1206.0],[2687.3,1206.2],[2687.7,1205.6],[2689.0,1205.3],[2689.2,1204.7],[2689.2,1203.0],[2689.5,1201.6],[2690.0,1200.8],[2689.8,1200.5],[2690.0,1200.0],[2689.6,1199.5],[2689.3,1198.2],[2689.3,1197.9],[2690.0,1197.4],[2690.2,1197.0],[2690.1,1196.2],[2690.4,1195.5],[2690.3,1195.2],[2690.1,1195.2],[2690.1,1195.0],[2689.3,1194.8],[2689.3,1194.4],[2689.0,1194.4],[2689.1,1194.3],[2688.8,1193.8],[2688.4,1193.8],[2688.0,1194.5],[2688.1,1194.7],[2687.9,1195.6],[2687.9,1196.5],[2688.2,1197.1],[2686.9,1198.2],[2686.9,1199.0],[2687.3,1199.9],[2687.6,1201.6],[2687.9,1201.9],[2688.0,1202.5],[2687.7,1203.3],[2688.1,1204.2],[2687.8,1204.6],[2687.2,1204.7],[2685.6,1203.9],[2684.9,1203.2],[2682.8,1202.6],[2681.4,1201.8],[2679.2,1202.0],[2678.2,1202.8],[2677.1,1202.7],[2676.3,1203.1],[2675.3,1203.1],[2675.0,1203.4],[2675.1,1203.6],[2674.6,1203.6],[2674.5,1204.5],[2676.1,1205.2],[2677.6,1205.4],[2677.9,1205.7],[2677.8,1205.8],[2676.7,1206.1],[2676.4,1206.0],[2673.7,1206.3],[2670.7,1206.2],[2670.3,1205.5],[2669.5,1204.6],[2669.4,1204.2],[2669.0,1203.8],[2668.0,1203.5],[2668.0,1203.2],[2668.4,1202.7],[2668.1,1202.2],[2665.5,1200.5],[2665.4,1200.6],[2665.3,1200.3],[2665.0,1200.5],[2665.3,1200.6],[2665.2,1200.7],[2664.8,1200.6],[2664.9,1200.9],[2664.7,1200.6],[2664.7,1200.9],[2664.5,1200.6],[2664.0,1200.8],[2664.3,1201.2],[2665.1,1201.7],[2665.1,1202.0],[2666.1,1202.4],[2666.8,1202.4],[2667.9,1203.0],[2667.9,1203.5],[2667.7,1203.6],[2666.5,1203.5],[2666.5,1204.3],[2666.8,1204.7],[2666.4,1206.0],[2665.9,1206.4],[2666.0,1206.8],[2666.8,1207.1],[2667.1,1206.3],[2667.7,1205.9],[2668.7,1206.4],[2668.7,1207.4],[2668.5,1207.7],[2668.7,1207.8],[2668.3,1208.3],[2668.2,1208.6],[2668.5,1209.3],[2668.4,1209.5],[2667.8,1209.9],[2667.8,1210.6],[2667.4,1210.5],[2667.0,1211.1],[2666.7,1211.1],[2666.4,1211.5],[2666.2,1211.5],[2666.2,1211.7],[2667.9,1211.9],[2668.1,1211.4],[2668.6,1211.2],[2669.1,1210.8],[2669.6,1210.0],[2669.5,1209.7],[2670.2,1209.6],[2671.6,1211.1],[2672.7,1211.9],[2673.4,1213.0],[2673.8,1213.1],[2674.1,1213.0],[2674.6,1213.5]],[[2701.7,1223.5],[2702.0,1223.4],[2702.2,1223.0],[2702.5,1223.1],[2702.6,1222.4],[2702.3,1222.2],[2702.5,1221.8],[2702.6,1221.9],[2702.7,1221.6],[2702.5,1221.2],[2702.2,1221.1],[2702.6,1221.1],[2703.1,1220.1],[2703.0,1219.3],[2703.3,1218.3],[2703.3,1217.6],[2704.1,1217.2],[2704.1,1216.9],[2704.3,1217.1],[2704.2,1216.9],[2704.5,1216.9],[2704.8,1216.6],[2704.7,1216.1],[2704.2,1216.0],[2704.1,1215.7],[2704.0,1216.3],[2703.3,1216.6],[2703.0,1217.3],[2701.9,1217.8],[2701.8,1218.2],[2702.2,1218.9],[2701.9,1219.0],[2701.5,1219.4],[2701.4,1220.1],[2700.6,1221.7],[2700.1,1221.9],[2700.5,1222.8],[2700.7,1223.0],[2700.9,1222.8],[2701.5,1223.0]],[[2575.2,1200.8],[2575.6,1200.8],[2575.6,1200.5],[2575.9,1200.7],[2576.7,1199.6],[2576.8,1199.1],[2574.4,1196.9],[2574.0,1196.7],[2573.4,1196.8],[2573.4,1196.5],[2573.2,1196.0],[2572.7,1195.6],[2571.8,1195.2],[2571.5,1194.9],[2570.9,1195.0],[2570.6,1194.9],[2570.1,1195.1],[2569.5,1195.7],[2569.1,1196.2],[2569.1,1196.7],[2570.3,1198.0],[2571.1,1198.4],[2571.7,1199.1]],[[2810.7,1167.4],[2811.6,1167.3],[2812.6,1166.8],[2812.9,1167.0],[2812.8,1166.7],[2813.7,1165.9],[2813.8,1165.0],[2813.4,1164.1],[2813.7,1165.2],[2813.4,1165.8],[2812.9,1166.3],[2812.1,1166.8],[2811.1,1167.0],[2810.5,1166.5],[2809.8,1163.9],[2809.4,1161.9],[2808.9,1160.5],[2809.1,1160.2],[2808.5,1160.3],[2808.1,1160.2],[2807.7,1159.9],[2807.5,1159.1],[2807.5,1159.6],[2807.3,1159.5],[2807.5,1159.7],[2807.4,1159.9],[2808.1,1160.8],[2808.0,1161.1],[2808.3,1160.9],[2808.9,1161.6],[2809.6,1165.2],[2810.2,1166.8]],[[2514.5,1168.7],[2514.8,1169.1],[2515.2,1168.8],[2514.7,1168.1],[2514.6,1167.3],[2514.2,1167.2],[2513.4,1166.3],[2511.9,1165.2],[2511.3,1164.9],[2511.2,1164.5],[2510.4,1164.3],[2509.4,1163.3],[2509.1,1163.2],[2509.0,1163.3],[2508.5,1162.9],[2508.3,1163.3],[2508.7,1163.7],[2508.8,1164.1],[2509.3,1164.4],[2509.3,1164.7]],[[2596.9,1103.2],[2597.6,1103.2],[2597.6,1103.0],[2597.0,1101.5],[2597.3,1100.2],[2597.5,1099.9],[2597.6,1098.8],[2598.0,1097.9],[2597.7,1097.9],[2597.3,1097.8],[2596.9,1099.5],[2596.4,1100.2],[2596.2,1100.8],[2596.2,1101.5],[2596.6,1102.2]],[[2691.9,1247.6],[2692.5,1247.7],[2694.1,1246.1],[2694.6,1245.2],[2694.7,1244.1],[2695.9,1243.2],[2695.8,1242.6],[2695.4,1242.4],[2695.1,1241.9],[2694.6,1242.1],[2694.2,1243.4],[2693.5,1244.6],[2692.9,1244.8],[2692.6,1245.5],[2692.3,1245.6],[2691.8,1246.3],[2691.7,1247.0],[2691.8,1247.1],[2691.7,1247.4]],[[2639.0,1175.3],[2639.9,1176.3],[2640.5,1176.5],[2640.8,1177.1],[2641.3,1177.6],[2642.7,1178.3],[2643.5,1178.4],[2644.1,1178.7],[2645.2,1178.2],[2646.2,1178.3],[2646.7,1177.8],[2646.5,1177.6],[2646.7,1177.3],[2646.5,1177.0],[2646.7,1176.7],[2645.7,1176.7],[2645.3,1176.4],[2644.7,1176.4],[2643.4,1175.5],[2640.9,1173.7],[2640.4,1173.5],[2640.3,1173.7],[2639.9,1173.2],[2639.1,1173.0],[2638.2,1171.9],[2637.3,1171.4],[2636.7,1170.9],[2635.2,1170.9],[2635.1,1171.3],[2634.3,1171.3],[2634.1,1171.4],[2635.4,1172.6],[2636.4,1173.1]],[[2657.7,1241.1],[2658.3,1241.0],[2658.7,1240.3],[2659.1,1238.6],[2659.0,1238.5],[2660.1,1235.2],[2660.1,1234.8],[2659.7,1233.8],[2659.9,1233.3],[2659.7,1233.1],[2659.4,1233.1],[2658.3,1235.9],[2657.8,1237.6],[2657.5,1239.7],[2657.5,1240.8],[2657.8,1241.0]],[[2711.2,1218.3],[2712.1,1218.3],[2712.4,1218.2],[2712.7,1217.4],[2713.2,1216.8],[2713.1,1216.5],[2713.2,1216.1],[2713.2,1215.5],[2712.9,1215.2],[2713.1,1215.2],[2712.8,1215.0],[2712.8,1214.7],[2712.0,1213.9],[2711.9,1214.9],[2712.2,1216.0],[2712.1,1216.7],[2711.6,1217.2],[2711.6,1217.6],[2711.0,1218.1]],[[2581.0,1192.6],[2581.5,1192.5],[2580.9,1192.1],[2581.1,1191.5],[2580.9,1191.7],[2581.0,1191.2],[2580.8,1191.1],[2581.0,1190.9],[2580.7,1191.0],[2580.3,1190.8],[2580.3,1190.4],[2579.9,1190.1],[2580.1,1189.7],[2579.9,1190.0],[2579.7,1190.0],[2579.3,1189.1],[2578.9,1188.7],[2578.2,1188.6],[2577.7,1188.2],[2577.8,1187.0],[2579.4,1186.2],[2579.7,1185.8],[2579.6,1185.4],[2579.0,1185.3],[2579.3,1184.9],[2579.3,1184.7],[2579.2,1184.7],[2579.2,1184.9],[2578.9,1185.0],[2579.0,1185.4],[2579.6,1185.5],[2579.5,1186.0],[2579.3,1186.1],[2578.5,1186.2],[2578.3,1186.5],[2578.2,1186.4],[2578.2,1186.7],[2577.7,1186.8],[2577.3,1187.8],[2577.4,1188.4],[2577.2,1188.5],[2579.1,1189.4],[2579.2,1190.1],[2579.9,1190.8],[2579.6,1190.9],[2579.9,1190.9],[2580.1,1191.1],[2580.0,1191.3],[2580.7,1191.4],[2580.6,1192.0],[2580.5,1192.0]],[[2755.0,1149.7],[2755.0,1149.0],[2754.4,1147.6],[2754.2,1145.5],[2753.7,1143.7],[2753.6,1142.2],[2753.2,1143.0],[2753.3,1144.2],[2753.7,1145.6],[2753.8,1147.4],[2754.4,1149.0],[2754.4,1150.0],[2754.7,1149.8],[2755.0,1150.0]],[[2778.0,1145.2],[2777.8,1144.8],[2777.1,1144.3],[2777.4,1144.2],[2777.7,1144.6],[2778.0,1144.2],[2777.9,1143.9],[2777.5,1143.4],[2777.0,1143.5],[2776.6,1143.1],[2776.4,1143.1],[2776.4,1142.5],[2776.2,1142.3],[2775.9,1142.4],[2774.4,1142.0],[2774.2,1142.0],[2774.2,1142.3],[2776.1,1143.4],[2775.9,1143.6],[2776.0,1144.1],[2777.2,1144.9]],[[2707.8,1115.2],[2708.3,1115.1],[2709.2,1113.6],[2709.7,1114.3],[2709.6,1113.7],[2709.4,1113.6],[2709.6,1113.6],[2709.4,1113.4],[2709.2,1113.4],[2709.4,1113.2],[2709.8,1113.6],[2709.7,1113.4],[2710.1,1113.5],[2709.3,1113.1],[2710.1,1113.1],[2709.9,1113.1],[2710.0,1112.8],[2709.8,1113.2],[2709.8,1112.7],[2709.6,1113.1],[2709.4,1113.0],[2709.5,1112.9],[2709.3,1112.7],[2709.9,1112.7],[2710.0,1112.6],[2709.4,1112.4],[2709.5,1112.0],[2709.8,1112.0],[2710.1,1112.5],[2710.0,1112.1],[2710.2,1112.1],[2710.3,1111.9],[2709.5,1111.9],[2709.3,1111.6],[2708.3,1111.3],[2707.9,1110.9],[2706.7,1110.7],[2705.8,1110.3],[2705.1,1109.5],[2703.9,1108.9],[2703.9,1108.6],[2702.1,1106.8],[2700.5,1106.5],[2700.3,1105.7],[2699.3,1104.6],[2699.1,1104.2],[2700.1,1102.7],[2699.9,1101.9],[2700.3,1100.9],[2700.1,1100.5],[2700.3,1100.2],[2700.1,1099.6],[2700.4,1099.2],[2700.9,1099.2],[2701.2,1098.8],[2701.4,1098.0],[2698.0,1098.0],[2698.5,1098.4],[2698.5,1099.1],[2698.2,1099.4],[2698.0,1100.4],[2698.2,1101.0],[2697.7,1101.7],[2697.6,1102.6],[2697.1,1103.1],[2697.2,1103.6],[2696.9,1104.6],[2696.8,1105.3],[2697.1,1106.1],[2697.8,1107.3],[2698.1,1107.5],[2698.3,1108.2],[2698.6,1108.4],[2699.0,1110.1],[2700.1,1111.5],[2702.1,1112.3],[2702.3,1112.1],[2702.6,1112.3],[2703.2,1111.7],[2703.9,1111.3],[2704.6,1111.4],[2704.6,1111.6],[2704.8,1111.6],[2705.0,1112.0],[2705.1,1111.8],[2705.2,1111.9],[2705.5,1112.2],[2705.2,1112.4],[2705.4,1112.4],[2705.5,1112.8],[2705.3,1112.8],[2705.5,1112.8],[2705.5,1113.4],[2705.2,1114.2],[2706.6,1114.4]],[[2588.7,1202.4],[2589.3,1202.3],[2590.0,1201.6],[2590.8,1201.9],[2591.6,1201.6],[2593.1,1201.4],[2593.5,1201.7],[2594.6,1201.8],[2594.9,1201.7],[2594.8,1201.3],[2595.1,1201.0],[2595.7,1201.7],[2598.4,1202.3],[2597.7,1201.9],[2597.0,1202.0],[2596.7,1201.7],[2595.7,1201.6],[2595.2,1200.9],[2594.8,1201.0],[2594.6,1201.5],[2594.3,1201.7],[2593.3,1201.3],[2593.0,1201.0],[2591.9,1201.3],[2591.2,1201.2],[2590.8,1201.6],[2590.0,1201.2],[2589.5,1201.3],[2589.0,1202.0],[2588.5,1201.4],[2588.2,1201.3],[2587.9,1201.6],[2588.2,1202.0],[2588.6,1201.9],[2588.8,1202.2]],[[2615.3,1177.2],[2615.8,1176.8],[2616.2,1176.7],[2616.5,1176.3],[2617.1,1175.6],[2617.5,1175.5],[2617.7,1175.2],[2618.2,1175.2],[2619.1,1173.9],[2620.1,1173.4],[2620.3,1173.5],[2621.9,1173.0],[2622.7,1172.2],[2622.9,1171.6],[2623.3,1171.4],[2623.5,1170.4],[2624.0,1170.0],[2625.9,1170.1],[2627.0,1170.6],[2628.7,1170.0],[2628.6,1169.8],[2628.9,1169.8],[2629.1,1169.4],[2629.8,1169.0],[2629.9,1169.0],[2629.9,1168.7],[2629.8,1168.5],[2630.0,1168.6],[2629.7,1168.4],[2629.7,1168.1],[2628.9,1167.7],[2628.2,1168.2],[2627.3,1167.9],[2626.7,1167.5],[2624.6,1167.1],[2624.0,1167.3],[2623.2,1168.0],[2622.2,1168.1],[2621.8,1168.6],[2621.3,1168.6],[2620.3,1169.2],[2620.3,1170.1],[2619.7,1170.5],[2618.9,1170.8],[2619.2,1170.8],[2619.1,1171.2],[2617.2,1171.8],[2616.9,1172.5],[2615.7,1173.3],[2615.7,1173.8],[2615.5,1173.8],[2615.7,1173.9],[2615.3,1173.9],[2615.8,1174.0],[2615.5,1174.3],[2615.1,1174.0],[2615.4,1174.3],[2614.8,1174.4],[2614.6,1174.1],[2614.8,1174.4],[2614.6,1174.3],[2614.3,1174.9],[2614.5,1174.8],[2614.6,1174.9],[2614.5,1175.6],[2614.8,1175.9],[2614.6,1175.9],[2614.8,1175.9],[2614.7,1176.2],[2614.9,1176.6],[2614.5,1176.5],[2614.9,1176.7],[2614.6,1176.8]],[[2544.7,1188.4],[2545.0,1188.8],[2546.0,1189.2],[2546.7,1189.9],[2547.7,1190.5],[2548.0,1191.7],[2548.9,1193.3],[2549.1,1193.5],[2549.7,1193.6],[2550.5,1194.9],[2550.9,1195.2],[2551.7,1196.3],[2552.4,1196.5],[2552.8,1197.0],[2553.7,1197.4],[2554.2,1197.4],[2554.4,1198.3],[2555.0,1198.8],[2555.4,1198.7],[2555.5,1199.0],[2555.9,1199.0],[2556.8,1199.5],[2557.1,1200.9],[2557.0,1202.4],[2557.2,1202.3],[2557.8,1203.0],[2559.6,1203.4],[2560.9,1204.4],[2561.3,1204.3],[2561.6,1204.6],[2561.8,1204.4],[2561.8,1204.6],[2561.9,1204.5],[2562.7,1204.9],[2562.6,1205.1],[2563.3,1205.1],[2563.5,1205.7],[2565.2,1206.8],[2565.7,1206.5],[2565.6,1206.7],[2566.0,1206.7],[2566.2,1206.1],[2566.9,1206.0],[2567.1,1205.8],[2568.1,1206.1],[2568.2,1205.8],[2567.8,1205.3],[2568.7,1206.1],[2569.3,1205.7],[2569.3,1205.9],[2569.6,1205.6],[2569.4,1205.8],[2569.5,1205.6],[2569.6,1205.6],[2570.3,1204.4],[2570.4,1204.0],[2570.1,1203.8],[2569.5,1203.4],[2568.8,1203.5],[2569.5,1203.2],[2569.5,1202.8],[2568.5,1201.3],[2565.4,1199.4],[2565.0,1198.7],[2563.4,1197.3],[2563.1,1197.2],[2563.0,1197.4],[2563.0,1196.8],[2562.3,1196.4],[2562.2,1196.2],[2561.2,1195.6],[2561.1,1195.5],[2561.5,1195.3],[2561.2,1195.0],[2561.0,1195.1],[2560.6,1194.7],[2560.7,1195.2],[2559.0,1194.0],[2558.7,1194.4],[2558.9,1194.0],[2558.9,1193.6],[2557.8,1192.6],[2557.7,1192.2],[2556.8,1191.1],[2555.8,1190.4],[2555.7,1189.9],[2555.6,1190.1],[2555.4,1190.0],[2555.6,1189.8],[2555.3,1189.9],[2554.9,1189.7],[2554.6,1189.3],[2554.7,1189.2],[2554.2,1189.2],[2554.3,1188.9],[2553.9,1188.5],[2553.0,1188.0],[2552.1,1187.7],[2550.4,1186.2],[2550.3,1185.9],[2550.5,1185.9],[2550.1,1185.7],[2550.2,1185.4],[2550.1,1185.6],[2549.8,1185.2],[2549.7,1185.3],[2548.2,1183.9],[2547.7,1183.7],[2547.2,1183.8],[2546.8,1184.3],[2546.5,1184.1],[2545.8,1184.2],[2544.9,1184.1],[2541.9,1182.6],[2541.1,1182.0],[2540.4,1181.8],[2539.6,1181.9],[2539.3,1182.3],[2539.4,1182.4],[2539.2,1182.7],[2539.0,1182.5],[2538.6,1183.4],[2538.8,1183.9],[2540.6,1185.3],[2541.9,1185.8],[2542.0,1186.1],[2542.2,1186.0],[2542.6,1186.4],[2542.6,1186.7],[2544.2,1187.7]],[[2746.8,1281.6],[2747.8,1281.6],[2748.0,1281.4],[2748.1,1281.6],[2748.0,1281.5],[2748.9,1281.3],[2749.9,1280.4],[2750.6,1280.4],[2751.3,1280.2],[2751.6,1279.8],[2751.9,1279.8],[2752.1,1279.5],[2752.7,1279.8],[2753.5,1279.5],[2753.8,1279.9],[2754.5,1279.7],[2755.8,1278.1],[2756.1,1278.0],[2756.3,1276.6],[2756.7,1276.1],[2757.0,1276.0],[2757.3,1274.5],[2757.5,1274.4],[2757.7,1273.9],[2758.0,1273.8],[2758.0,1273.6],[2758.0,1273.8],[2758.3,1273.7],[2758.9,1272.9],[2759.1,1272.9],[2758.8,1273.0],[2758.9,1273.1],[2759.1,1273.0],[2759.1,1273.3],[2759.3,1273.2],[2759.1,1272.9],[2759.2,1272.9],[2759.4,1272.7],[2759.3,1272.8],[2759.5,1273.2],[2759.7,1273.1],[2759.5,1272.6],[2760.5,1272.6],[2762.3,1273.0],[2762.8,1272.6],[2763.2,1271.7],[2763.0,1271.5],[2763.3,1271.2],[2764.0,1270.9],[2764.1,1271.1],[2764.7,1271.2],[2764.9,1271.0],[2764.7,1270.8],[2764.9,1270.5],[2764.9,1270.8],[2765.6,1270.7],[2765.9,1270.1],[2766.5,1269.7],[2767.0,1269.6],[2767.7,1269.8],[2768.5,1269.8],[2768.9,1269.2],[2769.6,1269.0],[2770.3,1269.2],[2770.5,1269.0],[2771.2,1269.1],[2772.0,1268.4],[2772.4,1267.4],[2772.6,1267.4],[2772.3,1267.3],[2773.1,1267.1],[2773.4,1266.7],[2773.4,1266.8],[2774.1,1266.1],[2774.4,1265.2],[2774.2,1264.5],[2773.9,1264.2],[2773.8,1264.5],[2773.8,1264.2],[2773.4,1264.0],[2772.7,1264.3],[2772.5,1264.1],[2772.6,1264.4],[2772.2,1264.2],[2772.5,1264.4],[2771.7,1264.1],[2771.7,1264.3],[2771.3,1264.2],[2770.9,1264.4],[2770.9,1264.2],[2770.8,1264.4],[2770.4,1264.1],[2770.4,1264.3],[2770.1,1264.0],[2770.3,1263.6],[2770.3,1263.4],[2769.6,1263.8],[2769.5,1263.7],[2769.7,1263.6],[2769.5,1263.7],[2769.5,1264.0],[2769.2,1263.9],[2769.5,1263.9],[2769.3,1263.9],[2769.4,1263.6],[2769.7,1263.5],[2769.4,1263.6],[2769.6,1263.5],[2769.5,1262.9],[2769.3,1263.5],[2769.5,1262.7],[2769.3,1262.5],[2768.9,1262.6],[2768.7,1262.0],[2769.1,1262.0],[2768.7,1262.0],[2768.7,1261.8],[2768.7,1262.6],[2768.9,1262.6],[2768.8,1263.1],[2769.2,1263.7],[2768.9,1263.2],[2768.4,1263.3],[2768.4,1262.1],[2768.2,1264.0],[2767.7,1264.5],[2767.2,1264.8],[2767.9,1264.3],[2768.2,1263.8],[2768.1,1263.6],[2767.6,1264.4],[2766.7,1265.0],[2766.2,1265.7],[2766.6,1265.0],[2767.1,1264.6],[2766.9,1264.3],[2767.8,1263.8],[2767.8,1263.2],[2768.0,1262.8],[2767.8,1263.0],[2767.5,1262.8],[2767.6,1262.7],[2767.4,1262.8],[2767.2,1262.6],[2767.4,1262.4],[2767.6,1262.6],[2768.0,1262.5],[2767.5,1262.4],[2767.7,1262.5],[2767.9,1262.2],[2767.7,1262.3],[2767.7,1262.1],[2768.0,1261.9],[2767.6,1262.2],[2767.5,1262.1],[2767.5,1262.4],[2767.0,1262.6],[2766.5,1262.2],[2766.9,1261.9],[2766.0,1262.5],[2765.6,1263.4],[2765.9,1263.4],[2766.2,1263.7],[2766.4,1264.1],[2766.2,1264.2],[2765.9,1264.2],[2765.7,1263.8],[2765.3,1263.7],[2765.1,1263.3],[2765.2,1263.1],[2765.0,1263.3],[2764.7,1262.7],[2764.1,1262.8],[2764.0,1262.5],[2763.6,1262.3],[2763.5,1262.2],[2763.6,1262.0],[2763.1,1262.1],[2763.2,1261.9],[2763.1,1262.1],[2763.0,1261.9],[2762.8,1262.0],[2761.9,1261.9],[2761.8,1262.1],[2761.8,1261.9],[2761.8,1262.1],[2760.7,1262.7],[2760.4,1263.4],[2760.0,1263.2],[2760.0,1262.7],[2759.8,1263.0],[2759.7,1262.9],[2759.4,1263.2],[2759.4,1262.7],[2758.8,1262.2],[2759.0,1262.0],[2758.8,1262.2],[2758.6,1261.4],[2758.2,1261.1],[2757.8,1261.0],[2757.8,1261.2],[2757.6,1260.9],[2757.6,1261.1],[2757.4,1260.9],[2755.3,1260.6],[2754.0,1260.9],[2753.6,1261.4],[2753.6,1261.9],[2752.8,1262.5],[2751.9,1263.0],[2751.7,1262.9],[2751.8,1263.0],[2751.4,1263.1],[2751.2,1263.6],[2750.7,1263.5],[2750.3,1263.6],[2750.4,1264.2],[2750.7,1264.3],[2750.6,1264.5],[2750.8,1264.4],[2750.6,1265.0],[2750.2,1265.3],[2749.9,1265.2],[2749.6,1265.3],[2748.0,1266.9],[2746.6,1267.9],[2746.6,1268.4],[2746.5,1268.4],[2746.1,1268.9],[2746.3,1270.0],[2746.5,1269.7],[2746.3,1270.2],[2746.1,1270.0],[2746.1,1270.2],[2746.5,1270.3],[2746.4,1270.7],[2746.3,1270.5],[2746.2,1270.9],[2742.0,1273.1],[2739.7,1275.2],[2739.2,1275.3],[2737.5,1276.4],[2737.5,1276.3],[2736.8,1276.6],[2735.9,1277.2],[2735.0,1277.4],[2734.7,1277.7],[2734.3,1277.6],[2733.4,1278.3],[2733.2,1278.6],[2732.8,1278.5],[2731.9,1279.1],[2732.0,1278.9],[2731.8,1278.9],[2731.9,1279.1],[2731.6,1279.0],[2731.7,1279.1],[2731.2,1279.5],[2731.1,1279.4],[2731.2,1279.5],[2731.1,1279.6],[2730.9,1279.4],[2730.9,1280.3],[2730.9,1280.0],[2730.7,1280.0],[2730.7,1280.3],[2730.9,1280.4],[2730.6,1280.7],[2730.7,1281.0],[2731.6,1281.0],[2732.8,1280.6],[2733.6,1281.0],[2733.0,1282.1],[2733.2,1282.8],[2733.1,1282.7],[2733.2,1282.9],[2733.0,1283.0],[2732.4,1283.8],[2731.3,1284.5],[2731.2,1285.0],[2730.7,1285.2],[2730.8,1286.1],[2730.2,1288.3],[2729.1,1289.0],[2728.3,1290.0],[2732.8,1290.0],[2733.3,1289.8],[2734.0,1289.3],[2734.1,1288.9],[2734.0,1288.5],[2734.3,1287.8],[2734.1,1287.4],[2734.4,1287.4],[2734.2,1287.3],[2735.1,1286.1],[2736.4,1284.8],[2737.1,1284.2],[2738.5,1283.5],[2739.0,1283.0],[2740.8,1281.9],[2740.9,1282.1],[2741.7,1281.9],[2742.2,1281.3],[2743.2,1280.8],[2744.1,1280.6],[2744.7,1281.0],[2744.9,1280.8],[2745.1,1281.2],[2746.3,1281.1],[2746.4,1281.4]],[[2768.8,1268.1],[2769.0,1268.4],[2769.0,1268.2],[2769.2,1268.2],[2769.5,1268.7],[2769.6,1268.8],[2769.4,1268.9],[2768.5,1268.7],[2768.4,1268.5]],[[2661.5,1229.8],[2662.2,1229.8],[2662.7,1229.1],[2662.9,1227.6],[2663.5,1226.4],[2663.5,1225.9],[2663.2,1225.9],[2663.1,1225.5],[2663.0,1225.7],[2662.5,1226.2],[2661.9,1227.4],[2661.0,1228.9],[2661.0,1229.2],[2661.2,1229.2],[2661.1,1229.8]],[[2661.2,1193.5],[2661.4,1193.1],[2661.2,1192.6],[2661.4,1192.8],[2661.2,1191.6],[2659.5,1190.3],[2658.3,1188.6],[2658.1,1188.6],[2658.1,1188.8],[2657.7,1189.1],[2657.5,1189.2],[2657.3,1189.0],[2657.5,1189.2],[2657.2,1189.5],[2657.8,1190.8],[2659.5,1191.8],[2660.0,1192.2],[2660.6,1193.4]],[[2727.2,1222.3],[2729.2,1222.1],[2729.5,1221.8],[2730.1,1222.0],[2730.6,1221.7],[2732.7,1221.7],[2734.7,1221.3],[2737.4,1221.5],[2741.2,1221.4],[2741.4,1221.1],[2741.1,1220.0],[2740.5,1220.0],[2740.3,1219.7],[2739.7,1219.6],[2738.7,1220.0],[2737.9,1220.0],[2737.5,1219.6],[2735.8,1219.4],[2735.3,1219.4],[2734.9,1219.8],[2734.6,1219.5],[2734.2,1219.5],[2732.8,1219.8],[2732.5,1219.7],[2728.9,1220.8],[2727.7,1220.8],[2727.1,1221.0],[2726.6,1221.0],[2725.9,1221.7],[2726.1,1221.8],[2726.5,1221.6]],[[2687.5,1221.4],[2687.9,1221.3],[2688.5,1221.4],[2689.1,1220.7],[2689.6,1220.9],[2690.4,1220.5],[2691.4,1218.8],[2691.2,1217.7],[2690.5,1217.5],[2690.4,1217.9],[2690.0,1218.1],[2690.0,1218.8],[2689.6,1218.9],[2688.3,1219.6],[2687.5,1219.7],[2687.9,1220.2],[2687.6,1221.0],[2687.2,1221.3]],[[2574.9,1174.2],[2575.2,1174.1],[2574.8,1173.8],[2574.7,1173.3],[2574.4,1173.1],[2574.2,1173.2],[2573.9,1172.8],[2574.0,1172.3],[2574.4,1172.2],[2574.4,1171.7],[2574.9,1171.4],[2575.0,1170.7],[2575.4,1170.7],[2575.7,1171.0],[2575.7,1170.8],[2575.3,1170.2],[2574.9,1170.3],[2575.0,1170.1],[2574.7,1170.4],[2574.9,1169.9],[2574.6,1169.3],[2574.4,1169.6],[2574.0,1169.1],[2574.4,1167.9],[2574.2,1168.1],[2573.9,1167.8],[2574.0,1167.5],[2574.0,1167.2],[2573.9,1167.4],[2573.8,1167.2],[2574.0,1166.9],[2573.9,1166.1],[2574.2,1165.9],[2574.2,1165.0],[2574.5,1164.5],[2574.5,1162.8],[2574.6,1162.5],[2574.3,1162.5],[2574.1,1162.7],[2573.9,1162.6],[2573.7,1162.6],[2573.8,1162.8],[2573.5,1163.6],[2573.7,1164.0],[2573.4,1164.2],[2573.5,1164.7],[2573.4,1165.7],[2573.7,1167.1],[2573.3,1167.7],[2573.8,1168.4],[2573.3,1168.7],[2573.1,1168.2],[2572.7,1168.3],[2572.6,1167.9],[2572.3,1167.7],[2572.7,1168.4],[2572.4,1168.4],[2572.9,1168.6],[2573.0,1169.1],[2572.8,1169.2],[2573.1,1169.1],[2573.2,1169.4],[2572.9,1169.6],[2573.2,1169.5],[2573.5,1170.2],[2574.4,1170.8],[2574.6,1171.3],[2574.5,1171.4],[2574.1,1171.0],[2574.0,1171.4],[2573.2,1171.5],[2573.5,1171.7],[2573.5,1172.2],[2573.8,1172.3],[2573.9,1172.6],[2573.6,1172.8],[2573.1,1172.8],[2573.9,1173.2],[2574.1,1173.5],[2574.4,1173.4]]]};
const SM_VIEW = { x: 2476, y: -1303, w: 366, h: 236 };
const SM_RES = { 15: 0.5, 16: 0.25, 17: 0.1, 18: 0.05 }; // km per pixel of the LV95 tile levels
const SM_RELIEF = "https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.swissalti3d-reliefschattierung_monodirektional/default/current/2056/{z}/{x}/{y}.png";
const SM_LEVEL_COLORS = { yellow: "#ffd83d", orange: "#ff9326", red: "#e5312d" };
const SM_REFRESH = { weather: 30 * 60000, warnings: 5 * 60000, radar: 2 * 60000, avalanche: 30 * 60000, alerts: 0, forestfire: 30 * 60000, flood: 30 * 60000, drought: 30 * 60000 };
// layers fed by other integrations: the component that must be set up, and its name
const SM_EXTRA = { avalanche: { component: "slf_avalanche", name: "Swiss Avalanche Bulletin" }, alerts: { component: "swiss_public_alerts", name: "Swiss Public Alerts" }, forestfire: { component: "swiss_public_alerts", name: "Swiss Public Alerts 1.9.0" }, flood: { component: "swiss_public_alerts", name: "Swiss Public Alerts 1.9.0" }, drought: { component: "swiss_public_alerts", name: "Swiss Public Alerts 1.9.0" } };
const SM_HAZARDS = ["forestfire", "flood", "drought"]; // maps the public alerts integration offers from 1.9.0 on
const SM_DANGER = { 1: "#ccff66", 2: "#ffff00", 3: "#ff9900", 4: "#ff0000", 5: "#8b0000" }; // the European avalanche danger scale
const SM_SEVERITY = { minor: "#ffd83d", moderate: "#ff9326", severe: "#e5312d" };
const SM_SOURCES = { avalanche: "SLF", alerts: "Alertswiss", forestfire: "", flood: "", drought: "" };
// the towns named on a layer other than the forecast, before the forecast was ever shown (name, latitude, longitude)
const SM_TOWNS = [["Zürich", 47.3723, 8.5422], ["Bern", 46.9477, 7.4459], ["Basel", 47.5568, 7.5886], ["Genève", 46.2022, 6.146], ["Lausanne", 46.5204, 6.632], ["Luzern", 47.0479, 8.3009], ["St. Gallen", 47.4239, 9.3745], ["Chur", 46.8559, 9.5262], ["Lugano", 46.0083, 8.9531], ["Sion", 46.2306, 7.3589], ["St. Moritz", 46.4916, 9.8354]];

const smText = (hass, key) => (SM_TEXT[key] && (SM_TEXT[key][lang(hass)] || SM_TEXT[key].en)) || key;
const smKind = (hass, kind) => (SM_KINDS[kind] ? SM_KINDS[kind][lang(hass)] || SM_KINDS[kind].en : kind ? kind[0].toUpperCase() + kind.slice(1) : "");
const smDeg = (v) => (v == null ? "–" : `${fmt(Math.round(Number(v)) || 0)}°`);
const smPath = (rings) => rings.map((r) => "M" + r.map((p) => `${p[0]},${-p[1]}`).join("L") + "Z").join("");

class SwissMeteoSwitzerlandCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = {};
    this._loadedAt = {};
    this._busy = {};
    this._day = 0;
    this._frame = -1;
    this._playing = true;
    this._view = { ...SM_VIEW };
    this._pick = null;
    this._built = false;
  }
  setConfig(config) {
    this._config = { show_relief: true, animated: false, theme: "meteo", ...(config || {}) };
    this._layers = this._layerList();
    this._layer = this._layers.includes(this._config.layer) ? this._config.layer : this._layers[0];
    this._built = false;
    this._paint();
  }
  static getConfigElement() {
    return document.createElement("swiss-meteo-switzerland-card-editor");
  }
  static getStubConfig() {
    return {};
  }
  getCardSize() {
    return 8;
  }
  set hass(hass) {
    const first = !this._hass;
    const relang = this._hass && lang(this._hass) !== lang(hass);
    this._hass = hass;
    if (this._config) this._discover();
    // an integration that supplies a layer may be set up after the card
    const layers = this._config ? this._layerList() : this._layers;
    const relayer = this._config && layers.join() !== this._layers.join();
    if (relayer) {
      this._layers = layers;
      if (!layers.includes(this._layer)) this._layer = layers[0];
      // the layer to start with may be one that has only just become available
      if (!this._chosen && layers.includes(this._config.layer)) this._layer = this._config.layer;
    }
    const stamp = this._layer === "alerts" ? this._alertStates().map((s) => s.entity_id + s.last_updated).join() : "";
    const moved = stamp !== this._alertStamp;
    this._alertStamp = stamp;
    if (first || relang || relayer) {
      this._built = false;
      this._paint();
    } else if (moved) {
      this._paint();
    }
    if (this.isConnected) this._refresh();
  }
  connectedCallback() {
    this._tick = setInterval(() => this._step(), 450);
    if (this._hass) this._refresh();
    this._sizes = new ResizeObserver(() => {
      this._fit();
      this._overlay();
    });
    this._onResize = () => this._fit();
    window.addEventListener("resize", this._onResize);
    this._sizes.observe(this);
  }
  disconnectedCallback() {
    clearInterval(this._tick);
    if (this._sizes) this._sizes.disconnect();
    window.removeEventListener("resize", this._onResize);
  }
  async _refresh() {
    const layer = this._layer;
    if (!this._hass || !this._hass.callWS || this._busy[layer] || document.hidden) return;
    if (layer === "alerts" || !this._ready(layer)) return; // nothing to fetch
    if (Date.now() - (this._loadedAt[layer] || 0) < SM_REFRESH[layer]) return;
    this._busy[layer] = true;
    this._loadedAt[layer] = Date.now();
    try {
      if (layer === "avalanche") {
        // the avalanche integration's own bulletin for its cards; the outlines are turned into map paths once
        const d = await this._hass.callApi("GET", `slf_avalanche/bulletin?lang=${lang(this._hass)}`);
        for (const r of d.regions || []) r.path = (r.polygons || []).map((poly) => smPath(poly.map((ring) => ring.map((p) => wgsToLv95(p[0], p[1]))))).join("");
        this._data[layer] = d;
      } else if (SM_HAZARDS.includes(layer)) {
        this._data[layer] = await this._hass.callApi("GET", `swiss_public_alerts/hazard_map?kind=${layer}&lang=${lang(this._hass)}`);
      } else {
        this._data[layer] = await this._hass.callWS({ type: "swiss_meteo/map", layer });
      }
      if (layer === "radar") this._frame = (this._data.radar.frames || []).length - 1;
    } catch (e) {
      // an older answer stays; without one the card says that there is no data
      if (!this._data[layer]) this._data[layer] = { failed: true };
    } finally {
      this._busy[layer] = false;
    }
    if (layer === this._layer) this._paint();
  }
  _step() {
    if (this._layer !== "radar" || !this._playing || document.hidden) return;
    const n = ((this._data.radar || {}).frames || []).length;
    if (n < 2) return;
    this._hold = this._frame >= n - 1 ? (this._hold || 0) + 1 : 0;
    if (this._frame >= n - 1 && this._hold < 4) return;
    this._frame = this._frame >= n - 1 ? 0 : this._frame + 1;
    this._radarFrame();
  }
  _build() {
    const tabs = this._layers.length > 1 ? this._layers.map((l) => `<button class="tab" data-l="${l}">${esc(smText(this._hass, l))}</button>`).join("") : "";
    const cls = this._config.theme === "ha" ? "ha" : this._config.theme === "glass" ? "gl" : "meteo";
    this.shadowRoot.innerHTML = `${this._style()}<ha-card class="${cls}">
      <div class="src">© swisstopo, FOEN · MeteoSwiss</div>
      <div class="top"><div class="title"></div><div class="tabs">${tabs}</div></div>
      <div class="map">
        <svg preserveAspectRatio="xMidYMid meet">
          <defs><clipPath id="sm-ch"><path clip-rule="evenodd" d="${smPath(SM_SHAPE.ch)}" /></clipPath></defs>
          <path class="land" d="${smPath(SM_SHAPE.ch)}" />
          <g class="shade" clip-path="url(#sm-ch)"><g class="relief"></g></g>
          <path class="lakes" d="${smPath(SM_SHAPE.lakes)}" />
          <g class="layer"></g>
          <path class="border" d="${smPath(SM_SHAPE.ch)}" />
        </svg>
        <div class="pins"></div>
        <div class="zoom"><button data-z="in">+</button><button data-z="out">−</button><button data-z="home">⌂</button></div>
        <div class="legend"></div>
        <div class="note"></div>
      </div>
      <div class="foot"></div></ha-card>`;
    const root = this.shadowRoot;
    root.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => {
      this._layer = b.dataset.l;
      this._chosen = true;
      this._pick = null;
      this._paint();
      this._refresh();
    }));
    root.querySelectorAll(".zoom button").forEach((b) => b.addEventListener("click", () => this._zoom(b.dataset.z === "in" ? 0.6 : b.dataset.z === "out" ? 1 / 0.6 : 0)));
    this._gestures(root.querySelector(".map"));
    this._built = true;
  }
  _zoom(factor, cx, cy) {
    const v = this._view;
    if (!factor) {
      this._view = { ...SM_VIEW };
    } else {
      const w = Math.min(SM_VIEW.w, Math.max(45, v.w * factor));
      const k = w / v.w;
      const px = cx == null ? v.x + v.w / 2 : cx;
      const py = cy == null ? v.y + v.h / 2 : cy;
      this._view = { x: px - (px - v.x) * k, y: py - (py - v.y) * k, w, h: v.h * k };
    }
    this._clampView();
    this._viewChanged();
  }
  _clampView() {
    const v = this._view;
    v.x = Math.min(Math.max(v.x, SM_VIEW.x), SM_VIEW.x + SM_VIEW.w - v.w);
    v.y = Math.min(Math.max(v.y, SM_VIEW.y), SM_VIEW.y + SM_VIEW.h - v.h);
  }
  // Drag moves a zoomed map, two fingers zoom; at the full view one finger
  // keeps scrolling the dashboard.
  _gestures(map) {
    const points = new Map();
    const at = (ev) => {
      const r = map.getBoundingClientRect();
      return [this._view.x + ((ev.clientX - r.left) / r.width) * this._view.w, this._view.y + ((ev.clientY - r.top) / r.height) * this._view.h];
    };
    map.addEventListener("pointerdown", (ev) => {
      if (ev.target.closest("button")) return;
      points.set(ev.pointerId, ev);
      this._moved = false;
    });
    map.addEventListener("pointermove", (ev) => {
      const old = points.get(ev.pointerId);
      if (!old) return;
      const r = map.getBoundingClientRect();
      if (points.size === 2) {
        const other = [...points.entries()].find(([id]) => id !== ev.pointerId)[1];
        const before = Math.hypot(old.clientX - other.clientX, old.clientY - other.clientY);
        const after = Math.hypot(ev.clientX - other.clientX, ev.clientY - other.clientY);
        points.set(ev.pointerId, ev);
        if (before > 10 && after > 10) this._zoom(before / after, ...at({ clientX: (ev.clientX + other.clientX) / 2, clientY: (ev.clientY + other.clientY) / 2 }));
        this._moved = true;
        return;
      }
      if (this._view.w >= SM_VIEW.w - 0.5) return;
      const dx = ev.clientX - old.clientX;
      const dy = ev.clientY - old.clientY;
      if (!this._moved && Math.hypot(dx, dy) < 5) return;
      this._moved = true;
      points.set(ev.pointerId, ev);
      this._view.x -= (dx / r.width) * this._view.w;
      this._view.y -= (dy / r.height) * this._view.h;
      this._clampView();
      this._viewChanged();
    });
    for (const name of ["pointerup", "pointercancel", "pointerleave"]) map.addEventListener(name, (ev) => points.delete(ev.pointerId));
    map.addEventListener("wheel", (ev) => {
      if (!ev.ctrlKey) return; // the wheel alone scrolls the dashboard
      ev.preventDefault();
      this._zoom(ev.deltaY < 0 ? 0.8 : 1.25, ...at(ev));
    }, { passive: false });
  }
  _viewChanged() {
    if (!this._built) return;
    const v = this._view;
    this.shadowRoot.querySelector("svg").setAttribute("viewBox", `${v.x} ${v.y} ${v.w} ${v.h}`);
    const zoomed = v.w < SM_VIEW.w - 0.5;
    this.shadowRoot.querySelector(".map").style.touchAction = zoomed ? "none" : "pan-y";
    this.shadowRoot.querySelector('[data-z="home"]').style.visibility = zoomed ? "" : "hidden";
    this._relief();
    this._overlay();
  }
  _relief() {
    const g = this.shadowRoot.querySelector(".relief");
    if (!g || !this._config.show_relief) return;
    const v = this._view;
    const px = (this.shadowRoot.querySelector(".map").clientWidth || 500) * Math.min(2, window.devicePixelRatio || 1);
    const want = v.w / px;
    const z = [15, 16, 17].find((q) => SM_RES[q] <= want * 1.6) || 17;
    const size = 256 * SM_RES[z];
    const key = [z, Math.floor((v.x - 2420) / size), Math.floor((v.y + 1350) / size), Math.floor((v.x + v.w - 2420) / size), Math.floor((v.y + v.h + 1350) / size)];
    if (this._reliefKey === key.join()) return;
    this._reliefKey = key.join();
    const tiles = [];
    for (let x = key[1]; x <= key[3]; x++) {
      for (let y = key[2]; y <= key[4]; y++) {
        const href = SM_RELIEF.replace("{z}", z).replace("{x}", x).replace("{y}", y);
        tiles.push(`<image href="${href}" x="${2420 + x * size}" y="${-1350 + y * size}" width="${size * 1.002}" height="${size * 1.002}" />`);
      }
    }
    g.innerHTML = tiles.join("");
  }
  _paint() {
    if (!this._hass || !this._config) return;
    if (!this._built) {
      this._reliefKey = null;
      this._build();
      this._viewChanged();
    }
    const root = this.shadowRoot;
    root.querySelectorAll(".tab").forEach((b) => b.classList.toggle("on", b.dataset.l === this._layer));
    const d = this._data[this._layer];
    const note = root.querySelector(".note");
    const legend = root.querySelector(".legend");
    const g = root.querySelector(".layer");
    const foot = root.querySelector(".foot");
    note.textContent = "";
    legend.innerHTML = "";
    g.innerHTML = "";
    foot.innerHTML = "";
    const extra = SM_EXTRA[this._layer];
    root.querySelector(".src").textContent = ["© swisstopo, FOEN", this._layer in SM_SOURCES ? SM_SOURCES[this._layer] : "MeteoSwiss"].filter(Boolean).join(" · ");
    if (extra && !this._ready(this._layer)) note.textContent = `${smText(this._hass, "needs")} ${extra.name}`;
    else if (this._layer === "alerts") this._alerts(note, legend, foot);
    else if (!d) note.textContent = smText(this._hass, "loading");
    else if (d.failed) note.textContent = smText(this._hass, "nodata");
    else if (this._layer === "weather") this._weather(d, note, foot);
    else if (this._layer === "warnings") this._warnings(d, note, legend, g, foot);
    else if (this._layer === "avalanche") this._avalanche(d, note, legend, g, foot);
    else if (SM_HAZARDS.includes(this._layer)) this._hazard(d, note, legend, g, foot);
    else this._radar(d, note, legend, g, foot);
    root.querySelector(".title").textContent = this._title();
    this._fit();
    this._overlay();
  }
  _title() {
    if (this._config.title) return this._config.title;
    const l = lang(this._hass);
    if (this._layer === "weather") {
      const p = ((this._data.weather || {}).places || [])[0];
      const day = p && p.days[this._day];
      if (day) return new Date(day.date + "T12:00").toLocaleDateString(l, { weekday: "long", day: "numeric", month: "long" });
    }
    return { de: "Schweiz", en: "Switzerland", fr: "Suisse", it: "Svizzera" }[l] || "Switzerland";
  }
  _weather(d, note, foot) {
    const places = d.places || [];
    if (!places.length) {
      note.textContent = smText(this._hass, "nodata");
      return;
    }
    const shown = places.find((p) => p.name === this._pick);
    const l = lang(this._hass);
    const days = (shown || places[0]).days;
    if (this._day >= days.length) this._day = 0;
    const strip = days.map((x, i) => {
      const wd = new Date(x.date + "T12:00").toLocaleDateString(l, { weekday: "short" });
      const more = shown ? `<img src="${iconFor(x.symbol, null, false, false)}" alt="" /><span class="hi">${smDeg(x.high)}</span><span class="lo">${smDeg(x.low)}</span>` : "";
      return `<button class="day${i === this._day ? " on" : ""}" data-i="${i}"><span>${esc(wd)}</span>${more}</button>`;
    });
    foot.innerHTML = `${shown ? `<div class="place">${esc(shown.name)}</div>` : ""}<div class="days">${strip.join("")}</div>`;
    foot.querySelectorAll(".day").forEach((b) => b.addEventListener("click", () => {
      this._day = Number(b.dataset.i);
      this._paint();
    }));
  }
  _warnings(d, note, legend, g, foot) {
    if (!d.enabled || !d.available) {
      note.textContent = smText(this._hass, d.enabled ? "nodata" : "off");
      return;
    }
    const list = d.warnings || [];
    if (!list.length) {
      note.textContent = smText(this._hass, "none");
      return;
    }
    g.innerHTML = list.map((w, i) => `<path class="warn${this._pick === i ? " on" : ""}" data-i="${i}" fill="${SM_LEVEL_COLORS[w.level]}" d="${smPath(w.rings)}" />`).join("");
    g.querySelectorAll(".warn").forEach((p) => p.addEventListener("click", (ev) => {
      if (this._moved) return;
      // every warning under the point, the strongest first
      const hit = this.shadowRoot.elementsFromPoint(ev.clientX, ev.clientY).filter((x) => x.classList && x.classList.contains("warn")).map((x) => Number(x.dataset.i));
      const next = hit.indexOf(this._pick);
      this._pick = hit[(next + 1) % hit.length];
      this._hits = hit;
      this._paint();
    }));
    const levels = ["red", "orange", "yellow"].filter((q) => list.some((w) => w.level === q));
    legend.innerHTML = levels.map((q) => `<div><i style="background:${SM_LEVEL_COLORS[q]}"></i>${esc(smText(this._hass, q))}</div>`).join("");
    const w = list[this._pick];
    if (!w) {
      const kinds = {};
      for (const x of list) kinds[x.kind] = (kinds[x.kind] || 0) + 1;
      const sum = Object.entries(kinds).map(([k, n]) => `${smKind(this._hass, k)} (${n})`).join(" · ");
      foot.innerHTML = `<div class="info"><b>${esc(sum)}</b><span>${esc(smText(this._hass, "tap"))}</span></div>`;
      return;
    }
    const t = (iso) => (iso ? new Date(iso).toLocaleString(lang(this._hass), { weekday: "short", hour: "2-digit", minute: "2-digit" }) : "–");
    const pos = this._hits && this._hits.length > 1 ? ` (${this._hits.indexOf(this._pick) + 1}/${this._hits.length})` : "";
    foot.innerHTML = `<div class="info"><b><i style="background:${SM_LEVEL_COLORS[w.level]}"></i>${esc(smKind(this._hass, w.kind))}${pos}</b><span>${esc(w.area)} · ${esc(t(w.onset))} – ${esc(t(w.expires))}</span></div>`;
  }
  _radar(d, note, legend, g, foot) {
    const frames = d.frames || [];
    if (!frames.length) {
      note.textContent = smText(this._hass, "nodata");
      return;
    }
    if (this._frame < 0 || this._frame >= frames.length) this._frame = frames.length - 1;
    g.innerHTML = `<image class="rain" x="${d.origin.e}" y="${-d.origin.n}" width="${d.size.w}" height="${d.size.h}" />`;
    legend.innerHTML = `<div>mm/h</div>` + d.levels.map((v, i) => `<div><i style="background:rgb(${d.palette[i + 1].join()})"></i>${v}</div>`).reverse().join("");
    foot.innerHTML = `<div class="play"><button class="pp"></button><input type="range" min="0" max="${frames.length - 1}" step="1" /><span class="time"></span></div>`;
    foot.querySelector(".pp").addEventListener("click", () => {
      this._playing = !this._playing;
      this._radarFrame();
    });
    foot.querySelector("input").addEventListener("input", (ev) => {
      this._playing = false;
      this._frame = Number(ev.target.value);
      this._radarFrame();
    });
    this._radarFrame();
  }
  _radarFrame() {
    const frames = ((this._data.radar || {}).frames) || [];
    const f = frames[this._frame];
    const img = this.shadowRoot.querySelector(".rain");
    if (!f || !img) return;
    img.setAttribute("href", "data:image/png;base64," + f.png);
    this.shadowRoot.querySelector(".pp").textContent = this._playing ? "❚❚" : "▶";
    this.shadowRoot.querySelector(".play input").value = this._frame;
    this.shadowRoot.querySelector(".time").textContent = new Date(f.ts).toLocaleTimeString(lang(this._hass), { hour: "2-digit", minute: "2-digit" });
  }
  // The whole card fits on one screen: the map is no taller than the window
  // leaves below Home Assistant's header, the card's own head and its foot.
  // A map that is limited by the height gets narrower and stays centred.
  _fit() {
    if (!this._built) return;
    if (this._config.fit_screen === false) {
      this.style.removeProperty("--sm-h");
      return;
    }
    const root = this.shadowRoot;
    const used = root.querySelector(".top").offsetHeight + root.querySelector(".foot").offsetHeight;
    const height = Math.max(200, window.innerHeight - 56 - used - 24);
    if (height !== this._fitted) {
      this._fitted = height;
      this.style.setProperty("--sm-h", height + "px");
    }
  }
  // Layers that other integrations of this author supply: shown when the
  // integration is set up, or when the configuration names them.
  _has(component) {
    return Boolean(this._hass && this._hass.config && (this._hass.config.components || []).includes(component));
  }
  // A layer is ready when its integration is set up; a hazard map also has
  // to be offered by it (older versions have none), which is asked once.
  _ready(layer) {
    const extra = SM_EXTRA[layer];
    if (!extra) return true;
    return this._has(extra.component) && (!SM_HAZARDS.includes(layer) || (this._kinds || []).includes(layer));
  }
  async _discover() {
    if (this._asked || !this._hass.callApi || !this._has("swiss_public_alerts")) return;
    this._asked = true;
    try {
      this._kinds = (await this._hass.callApi("GET", "swiss_public_alerts/hazard_map")).kinds || [];
    } catch (e) {
      this._kinds = []; // a version without the maps
    }
    if (this._kinds.length) this.hass = this._hass;
  }
  _layerList() {
    const wanted = (Array.isArray(this._config.layers) ? this._config.layers : []).filter((l) => Object.prototype.hasOwnProperty.call(SM_REFRESH, l));
    if (wanted.length) return wanted;
    return ["weather", "warnings", "radar", ...Object.keys(SM_EXTRA).filter((l) => this._ready(l))];
  }
  _alertStates() {
    return Object.values(this._hass.states).filter((s) => s.entity_id.startsWith("geo_location.") && s.attributes.source === SM_EXTRA.alerts.component && s.state !== "unavailable");
  }
  _avalanche(d, note, legend, g, foot) {
    const regions = d.regions || [];
    if (!d.season || !regions.some((r) => r.level != null)) {
      note.textContent = smText(this._hass, "no_bulletin");
      return;
    }
    g.innerHTML = regions.map((r, i) => `<path class="warn${this._pick === i ? " on" : ""}" data-i="${i}" fill-rule="evenodd" fill="${SM_DANGER[r.level] || "rgba(150,150,150,0.4)"}" d="${r.path}" />`).join("");
    g.querySelectorAll(".warn").forEach((p) => p.addEventListener("click", () => {
      if (this._moved) return;
      this._pick = this._pick === Number(p.dataset.i) ? null : Number(p.dataset.i);
      this._paint();
    }));
    const levels = [5, 4, 3, 2, 1].filter((q) => regions.some((r) => r.level === q));
    legend.innerHTML = levels.map((q) => `<div><i style="background:${SM_DANGER[q]}"></i>${q}</div>`).join("");
    const r = regions[this._pick];
    foot.innerHTML = r
      ? `<div class="info"><b><i style="background:${SM_DANGER[r.level] || "#999"}"></i>${esc(r.level != null ? `${r.detail || r.level} ${r.text || ""}` : smText(this._hass, "no_level"))}</b><span>${esc(r.name)}</span></div>`
      : `<div class="info"><b>${esc(smText(this._hass, "avalanche_title"))}</b><span>${esc(smText(this._hass, "tap"))}</span></div>`;
  }
  // Regions (and, for floods, rivers as lines) in the colour of their level.
  _hazard(d, note, legend, g, foot) {
    const regions = d.regions || [];
    if (!regions.length) {
      note.textContent = smText(this._hass, "nodata");
      return;
    }
    const color = (r) => SM_DANGER[r.level] || "rgba(150,150,150,0.4)";
    // rivers last, so that they lie above the regions
    const order = regions.map((r, i) => i).sort((a, b) => regions[a].lines.length - regions[b].lines.length);
    g.innerHTML = order.map((i) => {
      const r = regions[i];
      const on = this._pick === i ? " on" : "";
      if (r.rings.length) return `<path class="warn${on}" data-i="${i}" fill-rule="evenodd" fill="${color(r)}" d="${smPath(r.rings)}" />`;
      const path = r.lines.map((l) => "M" + l.map((p) => `${Number(p[0])},${-Number(p[1])}`).join("L")).join("");
      return `<path class="river${on}" data-i="${i}" stroke="${color(r)}" d="${path}" />`;
    }).join("");
    g.querySelectorAll("path").forEach((p) => p.addEventListener("click", () => {
      if (this._moved) return;
      this._pick = this._pick === Number(p.dataset.i) ? null : Number(p.dataset.i);
      this._paint();
    }));
    const levels = [5, 4, 3, 2, 1].filter((q) => regions.some((r) => r.level === q));
    legend.innerHTML = levels.map((q) => {
      const r = regions.find((x) => x.level === q);
      const text = this._layer === "drought" && r.text ? r.text : String(q);
      return `<div><i style="background:${SM_DANGER[q]}"></i>${esc(text)}</div>`;
    }).join("");
    const r = regions[this._pick];
    foot.innerHTML = r
      ? `<div class="info"><b><i style="background:${color(r)}"></i>${esc(r.name)}</b><span>${esc(r.text || smText(this._hass, "no_level"))}</span></div>`
      : `<div class="info"><b>${esc(smText(this._hass, this._layer + "_title"))}</b><span>${esc(smText(this._hass, "tap"))}</span></div>`;
  }
  _alerts(note, legend, foot) {
    const list = this._alertStates();
    if (!list.length) {
      note.textContent = smText(this._hass, "no_alerts");
      return;
    }
    const order = ["severe", "moderate", "minor"];
    legend.innerHTML = order.filter((q) => list.some((s) => s.attributes.severity === q)).map((q) => `<div><i style="background:${SM_SEVERITY[q]}"></i>${esc(smText(this._hass, q))}</div>`).join("");
    const s = list.find((x) => x.entity_id === this._pick);
    if (!s) {
      const nowhere = list.filter((x) => x.attributes.latitude == null).length;
      foot.innerHTML = `<div class="info"><b>${list.length} ${esc(smText(this._hass, "alerts"))}${nowhere ? ` (${nowhere} ${esc(smText(this._hass, "not_on_map"))})` : ""}</b><span>${esc(smText(this._hass, "tap_point"))}</span></div>`;
      return;
    }
    const a = s.attributes;
    const areas = Array.isArray(a.areas) ? a.areas.join(", ") : "";
    foot.innerHTML = `<div class="info"><b><i style="background:${SM_SEVERITY[a.severity] || "#999"}"></i>${esc(a.title || a.friendly_name || "")}</b>
      <span>${esc([a.event, areas, a.publisher].filter(Boolean).join(" · "))}</span><button class="more" data-e="${esc(s.entity_id)}">${esc(smText(this._hass, "details"))}</button></div>`;
    foot.querySelector(".more").addEventListener("click", (ev) => {
      const event = new Event("hass-more-info", { bubbles: true, composed: true });
      event.detail = { entityId: ev.currentTarget.dataset.e };
      this.dispatchEvent(event);
    });
  }
  _alertPins(box, v) {
    const pins = this._alertStates().filter((s) => s.attributes.latitude != null && s.attributes.longitude != null).map((s) => {
      const [e, n] = wgsToLv95(Number(s.attributes.longitude), Number(s.attributes.latitude));
      if (e < v.x || e > v.x + v.w || -n < v.y || -n > v.y + v.h) return "";
      const pos = `left:${(((e - v.x) / v.w) * 100).toFixed(2)}%;top:${(((-n - v.y) / v.h) * 100).toFixed(2)}%`;
      return `<div class="alert${this._pick === s.entity_id ? " on" : ""}" style="${pos};background:${SM_SEVERITY[s.attributes.severity] || "#999"}" data-e="${esc(s.entity_id)}">!</div>`;
    });
    box.insertAdjacentHTML("beforeend", pins.join(""));
    box.querySelectorAll(".alert").forEach((el) => el.addEventListener("click", () => {
      if (this._moved) return;
      this._pick = this._pick === el.dataset.e ? null : el.dataset.e;
      this._paint();
    }));
  }
  // The places as HTML above the map, so that text keeps its size when zooming.
  _overlay() {
    if (!this._built || !this._hass) return;
    const box = this.shadowRoot.querySelector(".pins");
    const weather = this._layer === "weather";
    let places = (this._data.weather || {}).places || [];
    if (!weather && !places.length) places = SM_TOWNS.map(([name, lat, lon]) => ({ name, tier: 1, e: wgsToLv95(lon, lat)[0], n: wgsToLv95(lon, lat)[1], days: [] }));
    const v = this._view;
    const width = this.shadowRoot.querySelector(".map").clientWidth || 500;
    // text size follows the card width: 13 px on a phone, 20 px on a wide panel
    const f = Math.max(13, Math.min(20, width * 0.017));
    box.style.setProperty("--f", f + "px");
    const [pw, ph] = [f * 4.6, f * 5.2];
    const scale = width / v.w;
    const show = [];
    for (const p of [...places].sort((a, b) => a.tier - b.tier)) {
      if (p.e < v.x || p.e > v.x + v.w || -p.n < v.y || -p.n > v.y + v.h) continue;
      if (!weather && p.tier > 1) continue;
      if (weather && show.some((q) => Math.abs(q.e - p.e) * scale < pw && Math.abs(q.n - p.n) * scale < ph)) continue;
      show.push(p);
    }
    box.innerHTML = show.map((p) => {
      // a place near the edge keeps its label inside the map
      const half = (pw / 2 / width) * 100;
      const x = Math.min(100 - half, Math.max(half, ((p.e - v.x) / v.w) * 100));
      const y = ((-p.n - v.y) / v.h) * 100;
      const pos = `left:${x.toFixed(2)}%;top:${y.toFixed(2)}%`;
      if (!weather) return p.tier === 1 ? `<div class="town" style="${pos}"><i></i><span>${esc(p.name)}</span></div>` : "";
      const day = p.days[this._day] || {};
      return `<div class="pin${this._pick === p.name ? " on" : ""}" style="${pos}" data-n="${esc(p.name)}">
        <img src="${iconFor(day.symbol, null, false, this._config.animated)}" alt="" />
        <div class="nm">${esc(p.name)}</div><div class="tt"><span class="lo">${smDeg(day.low)}</span><span class="hi">${smDeg(day.high)}</span></div></div>`;
    }).join("");
    box.querySelectorAll(".pin").forEach((el) => el.addEventListener("click", () => {
      if (this._moved) return;
      this._pick = this._pick === el.dataset.n ? null : el.dataset.n;
      this._paint();
    }));
    if (this._layer === "alerts" && this._has(SM_EXTRA.alerts.component)) this._alertPins(box, v);
  }
  _style() {
    return `<style>
      :host { display: block; }
      ha-card { position: relative; overflow: hidden; background: #1c2733; color: #fff; }
      ha-card.gl { background: linear-gradient(160deg, #16305e, #0a1630); }
      ha-card.ha { background: var(--ha-card-background, var(--card-background-color)); color: var(--primary-text-color); }
      .top { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; justify-content: space-between; padding: 18px 14px 8px; }
      .title { font-size: 1.15em; font-weight: 600; }
      .tabs { display: flex; flex-wrap: wrap; gap: 4px; }
      button { font: inherit; color: inherit; border: 0; cursor: pointer; }
      .tab { background: rgba(140,160,180,0.18); border-radius: 999px; padding: 6px 13px; font-size: 0.9em; white-space: nowrap; }
      .tab.on, .day.on { background: #1f5fd6; color: #fff; }
      .map { position: relative; width: min(100%, calc(var(--sm-h, 100000px) * ${(SM_VIEW.w / SM_VIEW.h).toFixed(4)})); margin: 0 auto; aspect-ratio: ${SM_VIEW.w} / ${SM_VIEW.h}; overflow: hidden; user-select: none; touch-action: pan-y; }
      svg { position: absolute; inset: 0; width: 100%; height: 100%; }
      .land { fill: #8ccf9f; fill-rule: evenodd; }
      .lakes { fill-rule: evenodd; }
      .ha .land { fill: #a9c7b2; }
      .gl .land { fill: #5a86c9; }
      .shade { mix-blend-mode: multiply; pointer-events: none; }
      .relief { filter: brightness(1.36) contrast(1.15); }
      svg { isolation: isolate; }
      .lakes { fill: #8fd0f5; stroke: #4c9fd0; stroke-width: 0.25; pointer-events: none; }
      .border { fill: none; stroke: #e8f5ec; stroke-width: 1; vector-effect: non-scaling-stroke; pointer-events: none; }
      .warn { fill-opacity: 0.62; stroke: rgba(30,30,30,0.55); stroke-width: 0.8; vector-effect: non-scaling-stroke; cursor: pointer; }
      .warn.on { fill-opacity: 0.85; stroke: #fff; stroke-width: 2.4; }
      .river { fill: none; stroke-width: 3.5; stroke-linecap: round; vector-effect: non-scaling-stroke; cursor: pointer; filter: drop-shadow(0 0 1px #123); }
      .river.on { stroke-width: 7; }
      .rain { image-rendering: pixelated; opacity: 0.82; pointer-events: none; }
      .pins { position: absolute; inset: 0; pointer-events: none; }
      .pin { position: absolute; transform: translate(-50%, -62%); width: calc(var(--f) * 6.5); font-size: var(--f); text-align: center; pointer-events: auto; cursor: pointer; line-height: 1.15; }
      .pin img { width: calc(var(--f) * 3.2); height: calc(var(--f) * 3.2); display: block; margin: 0 auto calc(var(--f) * -0.4); filter: drop-shadow(0 1px 2px rgba(0,0,0,0.5)); }
      .pin .nm { font-size: 1em; font-weight: 700; color: #fff; text-shadow: 0 0 3px #000, 0 0 3px #000, 0 1px 2px #000; white-space: nowrap; }
      .pin .tt { display: inline-flex; border-radius: 6px; overflow: hidden; font-size: 1em; font-weight: 700; box-shadow: 0 1px 3px rgba(0,0,0,0.4); }
      .pin .tt span { padding: 0.1em 0.4em; color: #fff; }
      .tt .lo { background: #2a6fdb; } .tt .hi { background: #d4452f; }
      .pin.on .tt { outline: 2px solid #fff; }
      .town { position: absolute; display: flex; align-items: center; gap: 4px; transform: translate(-3px, -50%); font-size: calc(var(--f) * 0.9); font-weight: 600; color: #fff; text-shadow: 0 0 3px #000, 0 0 3px #000; }
      .town i { width: 6px; height: 6px; border-radius: 50%; background: #fff; box-shadow: 0 0 0 1px #223; flex: none; }
      .alert { position: absolute; transform: translate(-50%, -50%); width: calc(var(--f) * 1.5); height: calc(var(--f) * 1.5); border-radius: 50%; color: #222; font-weight: 800; font-size: var(--f); line-height: calc(var(--f) * 1.5); text-align: center; border: 2px solid #fff; box-shadow: 0 1px 4px rgba(0,0,0,0.6); pointer-events: auto; cursor: pointer; }
      .alert.on { outline: 3px solid #1f5fd6; }
      .more { margin-top: 6px; align-self: flex-start; background: rgba(140,160,180,0.2); border-radius: 999px; padding: 4px 12px; font-size: 0.9em; }
      .zoom { position: absolute; right: 10px; top: 10px; display: flex; flex-direction: column; gap: 4px; }
      .zoom button { width: 32px; height: 32px; border-radius: 8px; background: rgba(15,24,36,0.72); color: #fff; font-size: 18px; line-height: 1; }
      .legend { position: absolute; left: 10px; bottom: 10px; font-size: 11px; color: #fff; background: rgba(15,24,36,0.72); border-radius: 8px; padding: 5px 8px; pointer-events: none; }
      .legend:empty, .note:empty, .foot:empty { display: none; }
      .legend div { display: flex; align-items: center; gap: 6px; }
      .legend i, .info i { width: 11px; height: 11px; border-radius: 3px; display: inline-block; flex: none; }
      .note { position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); background: rgba(15,24,36,0.82); color: #fff; border-radius: 10px; padding: 8px 14px; }
      .src { position: absolute; right: 10px; top: 4px; font-size: 9px; line-height: 12px; opacity: 0.7; pointer-events: none; }
      .foot { padding: 8px 12px 12px; }
      .place { font-weight: 600; margin: 0 2px 6px; }
      .days { display: flex; gap: 4px; }
      .day { flex: 1 1 0; min-width: 0; background: rgba(140,160,180,0.15); border-radius: 8px; padding: 6px 0; display: flex; flex-direction: column; align-items: center; font-size: 0.85em; }
      .day img { width: 30px; height: 30px; max-width: 100%; }
      .day .lo { opacity: 0.75; }
      .info { display: flex; flex-direction: column; gap: 2px; }
      .info b { display: flex; align-items: center; gap: 7px; } .info span { opacity: 0.8; font-size: 0.9em; }
      .play { display: flex; align-items: center; gap: 10px; }
      .play input { flex: 1; } .pp { width: 34px; height: 34px; border-radius: 50%; background: rgba(140,160,180,0.2); }
      .time { font-variant-numeric: tabular-nums; min-width: 3.2em; text-align: right; }
    </style>`;
  }
}
customElements.define("swiss-meteo-switzerland-card", SwissMeteoSwitzerlandCard);

const SM_LINK = "https://my.home-assistant.io/redirect/hacs_repository/?owner=prusuino&category=integration&repository=";
// What else the card could show, below its settings: only what is missing here.
class SwissMeteoSwitzerlandCardEditor extends SwissMeteoBaseEditor {
  _render() {
    super._render();
    if (!this._hass || !this._form) return;
    if (!this._hint) {
      this._hint = document.createElement("div");
      this._hint.style.cssText = "margin-top: 16px; font-size: 0.9em; color: var(--secondary-text-color);";
      this.appendChild(this._hint);
      this._discover();
    }
    this._hints();
  }
  async _discover() {
    try {
      this._kinds = (await this._hass.callApi("GET", "swiss_public_alerts/hazard_map")).kinds || [];
    } catch (e) {
      this._kinds = [];
    }
    this._hints();
  }
  _hints() {
    const hass = this._hass;
    const has = (c) => ((hass.config && hass.config.components) || []).includes(c);
    const names = (keys) => keys.map((k) => smText(hass, k)).join(", ");
    const rows = [];
    const row = (keys, repo, name, what) => rows.push(`<li>${esc(names(keys))}: <a href="${SM_LINK}${repo}" target="_blank" rel="noopener" style="color: var(--primary-color)">${esc(name)}</a> ${esc(smText(hass, what))}</li>`);
    if (!has("slf_avalanche")) row(["avalanche"], "ha_swiss_avalanche_bulletin", "Swiss Avalanche Bulletin", "install");
    if (!has("swiss_public_alerts")) row(["alerts", ...SM_HAZARDS], "ha_swiss_public_alerts", "Swiss Public Alerts", "install");
    else if (this._kinds && !this._kinds.length) row(SM_HAZARDS, "ha_swiss_public_alerts", "Swiss Public Alerts", "update_to");
    this._hint.innerHTML = rows.length ? `${esc(smText(hass, "more_layers"))}<ul style="margin: 4px 0; padding-inline-start: 20px;">${rows.join("")}</ul>` : "";
  }
}
SwissMeteoSwitzerlandCardEditor.defaults = { show_relief: true, fit_screen: true, animated: false, theme: "meteo" };
SwissMeteoSwitzerlandCardEditor.schema = [
  { name: "title", selector: { text: {} } },
  { name: "layers", selector: { select: { multiple: true, mode: "list", options: [{ value: "weather", label: "Weather" }, { value: "warnings", label: "Warnings" }, { value: "radar", label: "Radar" }, { value: "avalanche", label: "Avalanches (Swiss Avalanche Bulletin)" }, { value: "alerts", label: "Alerts (Swiss Public Alerts)" }, { value: "forestfire", label: "Forest fire (Swiss Public Alerts)" }, { value: "flood", label: "Flood (Swiss Public Alerts)" }, { value: "drought", label: "Drought (Swiss Public Alerts)" }] } } },
  { name: "layer", selector: { select: { mode: "dropdown", options: [{ value: "weather", label: "Weather" }, { value: "warnings", label: "Warnings" }, { value: "radar", label: "Radar" }, { value: "avalanche", label: "Avalanches (Swiss Avalanche Bulletin)" }, { value: "alerts", label: "Alerts (Swiss Public Alerts)" }, { value: "forestfire", label: "Forest fire (Swiss Public Alerts)" }, { value: "flood", label: "Flood (Swiss Public Alerts)" }, { value: "drought", label: "Drought (Swiss Public Alerts)" }] } } },
  { name: "show_relief", selector: { boolean: {} } },
  { name: "fit_screen", selector: { boolean: {} } },
  { name: "animated", selector: { boolean: {} } },
  { name: "theme", selector: { select: { mode: "dropdown", options: [{ value: "meteo", label: "Swiss Meteo" }, { value: "ha", label: "Home Assistant" }, { value: "glass", label: "Glass" }] } } },
];
customElements.define("swiss-meteo-switzerland-card-editor", SwissMeteoSwitzerlandCardEditor);

window.customCards.push({
  type: "swiss-meteo-switzerland-card",
  name: "Swiss Meteo – Switzerland",
  description: "The whole country on the swisstopo relief: forecast for nine days, official warnings and radar.",
  preview: false,
});

/* ------------------------------------------------------------------------
 * Climate card — the station's climate stripes: one stripe per year since
 * the station started, blue for years colder and red for years warmer than
 * the reference mean, and below them the running month against its normal.
 * The yearly means come from the integration's stored table of the station
 * archive (nothing is fetched for the card).
 * ---------------------------------------------------------------------- */

const SC_TEXT = {
  title: { de: "Klima", en: "Climate", fr: "Climat", it: "Clima" },
  loading: { de: "Lädt …", en: "Loading …", fr: "Chargement …", it: "Caricamento …" },
  none: {
    de: "Keine Klimadaten: Der Eintrag braucht eine Messstation, und ihr Archiv wird nach dem Start einmal gelesen.",
    en: "No climate figures: the entry needs a station, and its archive is read once after the start.",
    fr: "Pas de données climatiques : l'entrée nécessite une station, dont l'archive est lue une fois après le démarrage.",
    it: "Nessun dato climatico: la voce richiede una stazione, il cui archivio viene letto una volta dopo l'avvio.",
  },
  reference: { de: "Mittel", en: "mean", fr: "moyenne", it: "media" },
  hint: { de: "Streifen antippen für das Jahr", en: "Tap a stripe for its year", fr: "Toucher une bande pour l'année", it: "Tocca una striscia per l'anno" },
  so_far: { de: "bisher", en: "so far", fr: "jusqu'ici", it: "finora" },
  vs_normal: { de: "gegenüber der Norm", en: "against normal", fr: "par rapport à la normale", it: "rispetto alla norma" },
  days: { de: "Tage", en: "days", fr: "jours", it: "giorni" },
  of_month: { de: "der Monatsnorm", en: "of the month's normal", fr: "de la normale du mois", it: "della norma del mese" },
  temperature: { de: "Temperatur", en: "Temperature", fr: "Température", it: "Temperatura" },
  precipitation: { de: "Niederschlag", en: "Precipitation", fr: "Précipitations", it: "Precipitazioni" },
  no_year: { de: "kein vollständiges Jahr", en: "no complete year", fr: "année incomplète", it: "anno incompleto" },
};
// the colours of the warming stripes, coldest to warmest
const SC_COLORS = ["#08306b", "#08519c", "#2171b5", "#4292c6", "#6baed6", "#9ecae1", "#c6dbef", "#deebf7", "#fee0d2", "#fcbba1", "#fc9272", "#fb6a4a", "#ef3b2c", "#cb181d", "#a50f15", "#67000d"];
const SC_SPAN = 2.4; // kelvin from the reference to the darkest colour
const scText = (hass, key) => (SC_TEXT[key] && (SC_TEXT[key][lang(hass)] || SC_TEXT[key].en)) || key;
const scSigned = (v, digits = 1) => (v > 0 ? "+" : v < 0 ? "−" : "±") + fmt(Math.abs(v), digits);
function scColor(anomaly) {
  const step = Math.floor(((anomaly + SC_SPAN) / (2 * SC_SPAN)) * SC_COLORS.length);
  return SC_COLORS[Math.max(0, Math.min(SC_COLORS.length - 1, step))];
}

class SwissMeteoClimateCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = null;
    this._loadedAt = 0;
    this._busy = false;
    this._pick = null;
  }
  setConfig(config) {
    if (!config || !config.entity) throw new Error("entity is required");
    this._config = { show_month: true, show_years: true, theme: "meteo", ...config };
    this._data = null;
    this._loadedAt = 0;
    this._render();
  }
  static getConfigElement() {
    return document.createElement("swiss-meteo-climate-card-editor");
  }
  static getStubConfig(hass, entities) {
    return { entity: stubEntity(hass, entities) };
  }
  getCardSize() {
    return 4;
  }
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    // the archive is read once after a start: ask again soon while there is nothing, else every six hours
    const wait = this._data && this._data.years ? 6 * 3600000 : 60000;
    if (!this._busy && Date.now() - this._loadedAt > wait) this._load();
    const stamp = this._monthStamp();
    if (first || stamp !== this._stamp) {
      this._stamp = stamp;
      this._render();
    }
  }
  async _load() {
    if (!this._hass || !this._hass.callWS) return;
    this._busy = true;
    this._loadedAt = Date.now();
    try {
      this._data = await this._hass.callWS({ type: "swiss_meteo/climate", entity_id: this._config.entity });
    } catch (e) {
      this._data = { missing: true };
    } finally {
      this._busy = false;
    }
    this._render();
  }
  _sensor(key) {
    const id = siblingEntity(this._hass, this._config.entity, key);
    return id ? this._hass.states[id] : null;
  }
  _monthStamp() {
    return ["month_temperature", "month_precipitation"].map((k) => (this._sensor(k) || {}).last_updated || "").join("|");
  }
  _month() {
    if (this._config.show_month === false) return "";
    const hass = this._hass;
    const t = this._sensor("month_temperature");
    const p = this._sensor("month_precipitation");
    const num = (s) => (s && !Number.isNaN(Number(s.state)) ? Number(s.state) : null);
    const tv = num(t);
    const pv = num(p);
    if (tv == null && pv == null) return "";
    const a = (t && t.attributes) || {};
    const b = (p && p.attributes) || {};
    const when = a.month || b.month;
    const name = when ? new Date(when + "-15T12:00").toLocaleDateString(lang(hass), { month: "long" }) : "";
    const rows = [];
    if (tv != null) {
      const more = a.anomaly != null ? `<span class="${a.anomaly > 0 ? "warm" : a.anomaly < 0 ? "cold" : ""}">${esc(scSigned(Number(a.anomaly)))} K</span> ${esc(scText(hass, "vs_normal"))}` : "";
      rows.push(`<div class="row"><span class="k">${esc(scText(hass, "temperature"))}</span><b>${fmt(tv, 1)} °C</b><span class="more">${more}</span></div>`);
    }
    if (pv != null) {
      const more = b.percent_of_normal != null ? `${fmt(b.percent_of_normal)} % ${esc(scText(hass, "of_month"))} (${fmt(b.normal_of_the_month)} mm)` : "";
      rows.push(`<div class="row"><span class="k">${esc(scText(hass, "precipitation"))}</span><b>${fmt(pv, 1)} mm</b><span class="more">${more}</span></div>`);
    }
    const days = a.days != null ? a.days : b.days;
    return `<div class="month"><div class="mh">${esc(name)} ${esc(scText(hass, "so_far"))}${days != null ? ` · ${fmt(days)} ${esc(scText(hass, "days"))}` : ""}</div>${rows.join("")}</div>`;
  }
  _render() {
    if (!this._hass || !this._config) return;
    const hass = this._hass;
    const state = hass.states[this._config.entity];
    const place = state ? state.attributes.station_name || state.attributes.point_name || "" : "";
    const title = this._config.title || `${scText(hass, "title")}${place ? " – " + place : ""}`;
    const cls = this._config.theme === "ha" ? "ha" : this._config.theme === "glass" ? "gl" : "meteo";
    const d = this._data;
    let body = `<div class="note">${esc(scText(hass, d ? "none" : "loading"))}</div>`;
    if (d && d.years && d.years.length) {
      const first = d.years[0].year;
      const last = d.years[d.years.length - 1].year;
      const byYear = new Map(d.years.map((y) => [y.year, y.mean]));
      const n = last - first + 1;
      const rects = [];
      for (let i = 0; i < n; i++) {
        const mean = byYear.get(first + i);
        rects.push(`<rect x="${i}" y="0" width="1.03" height="100" fill="${mean == null ? "rgba(128,128,128,0.35)" : scColor(mean - d.reference)}" />`);
      }
      const period = d.reference_period ? `${d.reference_period[0]}–${d.reference_period[1]}` : "";
      const picked = this._pick != null && this._pick >= first && this._pick <= last ? this._pick : null;
      const mean = picked != null ? byYear.get(picked) : null;
      const info = picked == null
        ? esc(scText(hass, "hint"))
        : mean == null
          ? `<b>${picked}</b> ${esc(scText(hass, "no_year"))}`
          : `<b>${picked}</b> ${fmt(mean, 1)} °C · ${esc(scSigned(mean - d.reference))} K`;
      const marker = picked != null ? `<rect class="pick" x="${picked - first}" y="0" width="1" height="100" />` : "";
      body = `<svg class="stripes" viewBox="0 0 ${n} 100" preserveAspectRatio="none" data-first="${first}" data-n="${n}">${rects.join("")}${marker}</svg>
        ${this._config.show_years === false ? "" : `<div class="years"><span>${first}</span><span class="ref">${esc(scText(hass, "reference"))} ${esc(period)}: ${fmt(d.reference, 1)} °C</span><span>${last}</span></div>`}
        <div class="info">${info}</div>`;
    }
    this.shadowRoot.innerHTML = `<style>
      :host { display: block; }
      ha-card { overflow: hidden; background: #1c2733; color: #fff; padding: 12px 14px 14px; }
      ha-card.gl { background: linear-gradient(160deg, #16305e, #0a1630); }
      ha-card.ha { background: var(--ha-card-background, var(--card-background-color)); color: var(--primary-text-color); }
      .title { font-size: 1.15em; font-weight: 600; margin-bottom: 10px; }
      .stripes { display: block; width: 100%; height: 120px; border-radius: 8px; cursor: pointer; touch-action: pan-y; }
      .pick { fill: none; stroke: #fff; stroke-width: 2; vector-effect: non-scaling-stroke; }
      .years { display: flex; justify-content: space-between; font-size: 0.85em; opacity: 0.85; margin-top: 4px; }
      .info { margin-top: 6px; min-height: 1.4em; font-size: 0.95em; }
      .note { opacity: 0.85; padding: 6px 0; }
      .month { margin-top: 12px; padding-top: 10px; border-top: 1px solid rgba(140,160,180,0.3); }
      .mh { font-weight: 600; margin-bottom: 4px; }
      .row { display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline; padding: 2px 0; }
      .k { min-width: 7.5em; opacity: 0.85; } .more { opacity: 0.85; font-size: 0.92em; }
      .warm { color: #ff8a75; font-weight: 600; } .cold { color: #7fb8ff; font-weight: 600; }
      ha-card.ha .warm { color: #c0392b; } ha-card.ha .cold { color: #1f5fd6; }
    </style><ha-card class="${cls}"><div class="title">${esc(title)}</div>${body}${this._month()}</ha-card>`;
    const svg = this.shadowRoot.querySelector(".stripes");
    if (svg) {
      const choose = (ev) => {
        const r = svg.getBoundingClientRect();
        const n = Number(svg.dataset.n);
        const year = Number(svg.dataset.first) + Math.max(0, Math.min(n - 1, Math.floor(((ev.clientX - r.left) / r.width) * n)));
        if (year !== this._pick) {
          this._pick = year;
          this._render();
        }
      };
      svg.addEventListener("click", choose);
      svg.addEventListener("pointermove", (ev) => {
        if (ev.pointerType === "mouse") choose(ev);
      });
    }
  }
}
customElements.define("swiss-meteo-climate-card", SwissMeteoClimateCard);

class SwissMeteoClimateCardEditor extends SwissMeteoBaseEditor {}
SwissMeteoClimateCardEditor.defaults = { show_month: true, show_years: true, theme: "meteo" };
SwissMeteoClimateCardEditor.schema = [
  { name: "entity", required: true, selector: { entity: { domain: "weather" } } },
  { name: "title", selector: { text: {} } },
  { name: "show_years", selector: { boolean: {} } },
  { name: "show_month", selector: { boolean: {} } },
  { name: "theme", selector: { select: { mode: "dropdown", options: [{ value: "meteo", label: "Swiss Meteo" }, { value: "ha", label: "Home Assistant" }, { value: "glass", label: "Glass" }] } } },
];
customElements.define("swiss-meteo-climate-card-editor", SwissMeteoClimateCardEditor);

window.customCards.push({
  type: "swiss-meteo-climate-card",
  name: "Swiss Meteo – climate",
  description: "Climate stripes of your station since it started, and the running month against its normal.",
  preview: false,
});

/* ------------------------------------------------------------------------
 * Rain card — the coming hour at the place in steps of five minutes, from
 * the radar: when it begins, how strong it gets, when it ends. The field is
 * moved on as it lies, so it is an estimate and says so.
 * ---------------------------------------------------------------------- */

const RN_TEXT = {
  title: { de: "Regen in der nächsten Stunde", en: "Rain in the next hour", fr: "Pluie dans l'heure à venir", it: "Pioggia nella prossima ora" },
  dry: { de: "Die nächste Stunde bleibt trocken", en: "Dry for the next hour", fr: "Sec pendant l'heure à venir", it: "Asciutto per la prossima ora" },
  begins: { de: "Regen in etwa {n} min", en: "Rain in about {n} min", fr: "Pluie dans environ {n} min", it: "Pioggia tra circa {n} min" },
  begins_ends: { de: "Regen in etwa {n} min, bis gegen {t}", en: "Rain in about {n} min, until about {t}", fr: "Pluie dans environ {n} min, jusque vers {t}", it: "Pioggia tra circa {n} min, fin verso le {t}" },
  ends: { de: "Es regnet noch etwa {n} min", en: "Raining for about {n} more min", fr: "Il pleut encore environ {n} min", it: "Piove ancora per circa {n} min" },
  stays: { de: "Es regnet die ganze nächste Stunde", en: "Raining for the whole next hour", fr: "Il pleut pendant toute l'heure à venir", it: "Piove per tutta la prossima ora" },
  light: { de: "leicht", en: "light", fr: "faible", it: "debole" },
  moderate: { de: "mässig", en: "moderate", fr: "modérée", it: "moderata" },
  heavy: { de: "stark", en: "heavy", fr: "forte", it: "forte" },
  now: { de: "jetzt", en: "now", fr: "maintenant", it: "ora" },
  source: { de: "Schätzung aus dem Radar von MeteoSchweiz, Bild von {t}", en: "Estimate from the MeteoSwiss radar, image of {t}", fr: "Estimation d'après le radar de MétéoSuisse, image de {t}", it: "Stima dal radar di MeteoSvizzera, immagine delle {t}" },
  none: { de: "Kein aktuelles Radarbild", en: "No recent radar image", fr: "Pas d'image radar récente", it: "Nessuna immagine radar recente" },
  off: { de: "Das Radar ist für diesen Ort ausgeschaltet (Einstellungen der Integration)", en: "The radar is switched off for this place (options of the integration)", fr: "Le radar est désactivé pour ce lieu (options de l'intégration)", it: "Il radar è disattivato per questo luogo (opzioni dell'integrazione)" },
};
const rnText = (hass, key) => RN_TEXT[key][lang(hass)] || RN_TEXT[key].en;
const RN_WET = 0.1; // mm/h
const RN_BANDS = [["light", 0.1, 2], ["moderate", 2, 10], ["heavy", 10, 50]]; // each takes a third of the height
/** The height of a rate between 0 and 1: every band a third, even steps by ratio within it. */
function rnHeight(rate) {
  if (!(rate >= RN_WET)) return 0;
  const i = rate < 2 ? 0 : rate < 10 ? 1 : 2;
  const [, lo, hi] = RN_BANDS[i];
  return Math.min(1, (i + 0.12 + 0.88 * (Math.log(Math.min(rate, hi) / lo) / Math.log(hi / lo))) / 3);
}
/** What the curve says, seen from `now`: a text key, minutes and a time. */
function rnReading(steps, now) {
  const ahead = steps.filter((s) => s.t > now - 150000); // a step stands for the five minutes around it
  const first = ahead.findIndex((s) => s.rate >= RN_WET);
  if (!ahead.length) return { key: "none", ahead };
  if (first < 0) return { key: "dry", ahead };
  const end = ahead.slice(first).find((s) => s.rate < RN_WET);
  const minutes = (t) => Math.max(5, Math.round((t - now) / 300000) * 5);
  if (first === 0) return end ? { key: "ends", n: minutes(end.t), ahead } : { key: "stays", ahead };
  return { key: end ? "begins_ends" : "begins", n: minutes(ahead[first].t), until: end ? end.t : null, ahead };
}

class SwissMeteoRainCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }
  setConfig(config) {
    if (!config || !config.entity) throw new Error("entity is required");
    this._config = { theme: "meteo", ...config };
    this._stamp = null;
    if (this._hass) this.hass = this._hass;
  }
  static getConfigElement() {
    return document.createElement("swiss-meteo-rain-card-editor");
  }
  static getStubConfig(hass, entities) {
    return { entity: stubEntity(hass, entities) };
  }
  getCardSize() {
    return 3;
  }
  set hass(hass) {
    this._hass = hass;
    const st = this._sensor();
    const stamp = `${st ? st.last_updated + st.state : ""}|${Math.floor(Date.now() / 60000)}|${lang(hass)}`;
    if (stamp === this._stamp) return;
    this._stamp = stamp;
    this._render();
  }
  connectedCallback() {
    this._timer = setInterval(() => this._hass && (this.hass = this._hass), 30000);
  }
  disconnectedCallback() {
    clearInterval(this._timer);
  }
  _sensor() {
    const own = /^sensor\./.test(this._config.entity) ? this._config.entity : siblingEntity(this._hass, this._config.entity, "radar_rain_eta");
    return own ? this._hass.states[own] : null;
  }
  _render() {
    const hass = this._hass;
    const l = lang(hass);
    const st = this._sensor();
    const time = (t) => new Date(t).toLocaleTimeString(l, { hour: "2-digit", minute: "2-digit" });
    const steps = ((st && st.attributes.next_hour) || []).map((s) => ({ t: Date.parse(s.time), rate: Number(s.rate) || 0 }));
    const now = Date.now();
    const said = !st ? { key: "off", ahead: [] } : rnReading(steps, now);
    const text = rnText(hass, said.key).replace("{n}", said.n).replace("{t}", said.until ? time(said.until) : "");
    let chart = "";
    if (said.ahead.some((s) => s.rate >= RN_WET)) {
      const W = 600, H = 150, L0 = 74, B = 24, n = said.ahead.length;
      const w = (W - L0) / n, plot = H - B;
      const lines = [0, 1, 2].map((i) => {
        const y = plot - ((i + 1) / 3) * plot;
        return `<line class="grid" x1="${L0}" x2="${W}" y1="${y + 0.5}" y2="${y + 0.5}" /><text class="band" x="0" y="${y + plot / 6 + 5}">${esc(rnText(hass, RN_BANDS[i][0]))}</text>`;
      });
      const bars = said.ahead.map((s, i) => {
        const h = rnHeight(s.rate) * plot;
        const x = L0 + i * w;
        const label = i % 3 === 0 ? `<text class="x" x="${x + w / 2}" y="${H - 5}">${esc(i === 0 ? rnText(hass, "now") : time(s.t))}</text>` : "";
        const bar = h ? `<path class="bar" d="M${x + 1.5},${plot} V${plot - Math.max(0, h - 4)} q0,-4 4,-4 H${x + w - 5.5} q4,0 4,4 V${plot} Z" />` : "";
        return `<g><title>${esc(time(s.t))}: ${fmt(s.rate, 1)} mm/h</title><rect x="${x}" y="0" width="${w}" height="${plot}" fill="transparent" />${bar}</g>${label}`;
      });
      chart = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(text)}">${lines.join("")}<line class="base" x1="${L0}" x2="${W}" y1="${plot}" y2="${plot}" />${bars.join("")}</svg>`;
    }
    const cls = this._config.theme === "ha" ? "ha" : this._config.theme === "glass" ? "gl" : "meteo";
    const icon = said.key === "dry" ? "umbrella" : said.key === "none" || said.key === "off" ? "not-available" : "raindrops";
    const at = st && st.attributes.radar_time ? time(Date.parse(st.attributes.radar_time)) : "";
    this.shadowRoot.innerHTML = `<style>${SMALL_CARD_CSS}
      .say { display: flex; align-items: center; gap: 8px; font-size: 1.15em; font-weight: 500; line-height: 1.25; }
      .say img { width: 46px; height: 46px; flex: none; margin: -4px 0 -4px -6px; }
      svg { display: block; width: 100%; height: auto; margin-top: 10px; }
      .bar { fill: var(--sm-rain); } .grid { stroke: var(--sm-dim); opacity: 0.25; } .base { stroke: var(--sm-dim); opacity: 0.6; }
      text { fill: var(--sm-dim); font-size: 15px; } .x { text-anchor: middle; }
    </style><ha-card class="${cls}"><div class="title">${esc(this._config.title || rnText(hass, "title"))}</div>
      <div class="say"><img src="${iconUrl(icon, false)}" alt="" /><span>${esc(text)}</span></div>${chart}
      ${at ? `<div class="foot">${esc(rnText(hass, "source").replace("{t}", at))}</div>` : ""}</ha-card>`;
  }
}
customElements.define("swiss-meteo-rain-card", SwissMeteoRainCard);

const SMALL_THEME = { name: "theme", selector: { select: { mode: "dropdown", options: [{ value: "meteo", label: "Swiss Meteo" }, { value: "ha", label: "Home Assistant" }, { value: "glass", label: "Glass" }] } } };
class SwissMeteoRainCardEditor extends SwissMeteoBaseEditor {}
SwissMeteoRainCardEditor.defaults = { theme: "meteo" };
SwissMeteoRainCardEditor.schema = [
  // the place, or the "radar rain in" sensor of a person
  { name: "entity", required: true, selector: { entity: { filter: [{ domain: "weather" }, { domain: "sensor", integration: "swiss_meteo", device_class: "duration" }] } } },
  { name: "title", selector: { text: {} } },
  SMALL_THEME,
];
customElements.define("swiss-meteo-rain-card-editor", SwissMeteoRainCardEditor);
window.customCards.push({
  type: "swiss-meteo-rain-card",
  name: "Swiss Meteo – next hour",
  description: "Rain in the next hour at your place: when it begins, how strong it gets and when it ends.",
  preview: true,
});

/* ------------------------------------------------------------------------
 * Sun card — where the sun shines: the nearest places and mountains with
 * sun, now (measured by the stations) or on one of the coming days (from
 * the daily symbol of every forecast point), on a small map and as a list.
 * ---------------------------------------------------------------------- */

const SU_TEXT = {
  title: { de: "Wo scheint die Sonne?", en: "Where is the sun?", fr: "Où est le soleil ?", it: "Dov'è il sole?" },
  now: { de: "Jetzt", en: "Now", fr: "Maintenant", it: "Ora" },
  loading: { de: "Wird gelesen …", en: "Reading …", fr: "Lecture …", it: "Lettura …" },
  failed: { de: "Die Daten sind gerade nicht lesbar", en: "The data cannot be read at the moment", fr: "Données illisibles pour le moment", it: "Dati non leggibili al momento" },
  night: { de: "Es ist Nacht. Tippe auf einen Tag.", en: "It is night. Pick a day.", fr: "Il fait nuit. Choisissez un jour.", it: "È notte. Scegli un giorno." },
  nowhere_now: { de: "Im Moment scheint an keiner Messstation die Sonne.", en: "No station measures sunshine at the moment.", fr: "Aucune station ne mesure de soleil pour le moment.", it: "Nessuna stazione misura sole al momento." },
  nowhere_day: { de: "An diesem Tag ist nirgends ein sonniger Tag vorhergesagt.", en: "No place has a sunny day in the forecast.", fr: "Aucun lieu n'a une journée ensoleillée dans la prévision.", it: "Nessun luogo ha una giornata di sole nella previsione." },
  here_now: { de: "Auch bei dir scheint die Sonne ({p}).", en: "The sun shines at your place as well ({p}).", fr: "Le soleil brille aussi chez vous ({p}).", it: "Il sole splende anche da te ({p})." },
  here_day: { de: "Auch bei dir wird es sonnig.", en: "It will be sunny at your place as well.", fr: "Il fera aussi beau chez vous.", it: "Sarà soleggiato anche da te." },
  nearest: { de: "Am nächsten: {p}, {km} km {dir}", en: "Nearest: {p}, {km} km {dir}", fr: "Le plus proche : {p}, {km} km {dir}", it: "Il più vicino: {p}, {km} km {dir}" },
  you: { de: "dein Ort", en: "your place", fr: "votre lieu", it: "il tuo luogo" },
  sunny: { de: "sonnig", en: "sunny", fr: "ensoleillé", it: "soleggiato" },
  not_sunny: { de: "keine Sonne", en: "no sun", fr: "pas de soleil", it: "niente sole" },
  src_now: { de: "Gemessen von MeteoSchweiz, {t}", en: "Measured by MeteoSwiss, {t}", fr: "Mesuré par MétéoSuisse, {t}", it: "Misurato da MeteoSvizzera, {t}" },
  src_day: { de: "Lokalprognose von MeteoSchweiz, Tageswetter", en: "MeteoSwiss local forecast, weather of the day", fr: "Prévision locale de MétéoSuisse, temps du jour", it: "Previsione locale di MeteoSvizzera, tempo del giorno" },
};
const suText = (hass, key) => SU_TEXT[key][lang(hass)] || SU_TEXT[key].en;
const SU_WINDS = { de: ["N", "NO", "O", "SO", "S", "SW", "W", "NW"], en: ["N", "NE", "E", "SE", "S", "SW", "W", "NW"], fr: ["N", "NE", "E", "SE", "S", "SO", "O", "NO"], it: ["N", "NE", "E", "SE", "S", "SO", "O", "NO"] };
const SU_REFRESH = { now: 10 * 60000, day: 60 * 60000 };

class SwissMeteoSunCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = {};
    this._at = {};
    this._busy = {};
    this._pick = null;
  }
  setConfig(config) {
    if (!config || !config.entity) throw new Error("entity is required");
    this._config = { days: 5, show_map: true, theme: "meteo", ...config };
    this._data = {};
    this._at = {};
    this._tab = this._tab ?? null;
    if (this._hass) this._go();
  }
  static getConfigElement() {
    return document.createElement("swiss-meteo-sun-card-editor");
  }
  static getStubConfig(hass, entities) {
    return { entity: stubEntity(hass, entities) };
  }
  getCardSize() {
    return 7;
  }
  set hass(hass) {
    this._hass = hass;
    if (this._tab == null) {
      // while it is dark, the day to come is the question: today before sunrise, tomorrow after sunset
      const dark = hass.states["sun.sun"] ? hass.states["sun.sun"].state === "below_horizon" : isNightAt(new Date(), hass);
      this._tab = !dark ? "now" : new Date().getHours() < 12 ? 0 : 1;
    }
    this._go();
  }
  _go() {
    const tab = this._tab;
    const key = String(tab);
    const every = tab === "now" ? SU_REFRESH.now : SU_REFRESH.day;
    const failed = this._data[key] && this._data[key].failed;
    // a tab read yesterday is another day now
    const old = Date.now() - (this._at[key] || 0) > (failed ? 60000 : every) || new Date(this._at[key] || 0).toDateString() !== new Date().toDateString();
    if (!this._busy[key] && old && !document.hidden) this._load(tab, key);
    else if (!this._drawn) this._render();
  }
  async _load(tab, key) {
    if (!this._hass || !this._hass.callWS) return;
    this._busy[key] = true;
    this._at[key] = Date.now();
    if (!this._data[key]) this._render();
    const msg = { type: "swiss_meteo/sun", entity_id: this._config.entity };
    if (tab !== "now") msg.day = tab;
    try {
      this._data[key] = await this._hass.callWS(msg);
    } catch (e) {
      this._data[key] = { failed: true };
    } finally {
      this._busy[key] = false;
    }
    if (String(this._tab) === key) this._render();
  }
  _direction(place, here) {
    const names = SU_WINDS[lang(this._hass)] || SU_WINDS.en;
    const deg = (Math.atan2(place.e - here.e, place.n - here.n) * 180) / Math.PI;
    return names[Math.round(((deg + 360) % 360) / 45) % 8];
  }
  _map(d, home) {
    const dot = (x, y, r, cls, more = "") => `<circle class="${cls}" cx="${x}" cy="${-y}" r="${r}"${more} />`;
    const dots = d.night ? "" : d.dots.map(([e, n, sun]) => dot(e, n, sun ? 2.6 : 1.7, sun ? "sun" : "grey")).join("");
    const picks = d.night ? "" : d.places.map((p, i) => `<g class="pin${this._pick === i ? " on" : ""}" data-i="${i}"><title>${esc(p.name)}, ${fmt(p.km)} km</title>${dot(p.e, p.n, 9, "hit")}${dot(p.e, p.n, this._pick === i ? 6 : 4.4, "place")}</g>`).join("");
    const lakes = SM_SHAPE.lakes ? `<path class="lake" d="${smPath(SM_SHAPE.lakes)}" />` : "";
    const me = home ? `<g class="me"><title>${esc(suText(this._hass, "you"))}</title>${dot(home.e, home.n, 4.2, "ring")}${dot(home.e, home.n, 1.6, "core")}</g>` : "";
    return `<svg class="map" viewBox="${SM_VIEW.x} ${SM_VIEW.y} ${SM_VIEW.w} ${SM_VIEW.h}" role="img" aria-label="${esc(suText(this._hass, "title"))}"><path class="land" d="${smPath(SM_SHAPE.ch)}" />${dots}${lakes}${picks}${me}</svg>`;
  }
  _home() {
    const st = this._hass.states[this._config.entity];
    const lat = st && st.attributes.latitude, lon = st && st.attributes.longitude;
    if (lat == null || lon == null) return null;
    const [e, n] = wgsToLv95(Number(lon), Number(lat));
    return { e, n };
  }
  _render() {
    if (!this._hass || !this._config) return;
    this._drawn = true;
    const hass = this._hass;
    const l = lang(hass);
    const d = this._data[String(this._tab)];
    const now = this._tab === "now";
    const count = Math.max(1, Math.min(8, Number(this._config.days) || 5));
    const tabs = ["now", ...Array.from({ length: count }, (_, i) => i)].map((t) => {
      const date = new Date();
      date.setDate(date.getDate() + (t === "now" ? 0 : t));
      const label = t === "now" ? suText(hass, "now") : dayLabel(hass, date, t);
      return `<button class="tab${t === this._tab ? " on" : ""}" data-t="${t}" aria-pressed="${t === this._tab}">${esc(label)}</button>`;
    });
    let body = `<div class="say">${esc(suText(hass, d && d.failed ? "failed" : "loading"))}</div>`;
    let foot = "";
    if (d && !d.failed) {
      const home = d.home || this._home() || d.here;
      const first = d.places[0];
      let say;
      if (d.night) say = suText(hass, "night");
      else if (!first) say = suText(hass, now ? "nowhere_now" : "nowhere_day");
      else if (d.here && d.here.sunny && d.here.km <= 10) say = suText(hass, now ? "here_now" : "here_day").replace("{p}", d.here.name);
      else say = suText(hass, "nearest").replace("{p}", first.name).replace("{km}", fmt(first.km)).replace("{dir}", home ? this._direction(first, home) : "");
      const rows = d.night ? [] : d.places.map((p, i) => {
        const icon = iconFor(p.symbol ?? 1, "sunny", false, false);
        const where = [p.height != null ? `${fmt(p.height)} ${LL(hass, "asl")}` : "", `${fmt(p.km)} km ${home && p.km > 0 ? this._direction(p, home) : ""}`].filter(Boolean).join(" · ");
        return `<button class="row${this._pick === i ? " on" : ""}" data-i="${i}"><img src="${icon}" alt="" /><span class="nm"><b>${esc(p.name)}</b><small>${esc(where)}</small></span><span class="t">${p.temperature == null ? "–" : smDeg(p.temperature)}</span></button>`;
      });
      body = `<div class="say">${esc(say)}</div><div class="in">${this._config.show_map === false ? "" : this._map(d, home)}${rows.length ? `<div class="list">${rows.join("")}</div>` : ""}</div>`;
      foot = now && d.time ? suText(hass, "src_now").replace("{t}", new Date(d.time).toLocaleTimeString(l, { hour: "2-digit", minute: "2-digit" })) : suText(hass, "src_day");
      if (!d.night && d.dots.length && this._config.show_map !== false) foot = `<span class="key"><i class="k1"></i>${esc(suText(hass, "sunny"))}<i class="k0"></i>${esc(suText(hass, "not_sunny"))}<i class="k2"></i>${esc(suText(hass, "you"))}</span><span>${esc(foot)}</span>`;
      else foot = esc(foot);
    }
    const cls = this._config.theme === "ha" ? "ha" : this._config.theme === "glass" ? "gl" : "meteo";
    this.shadowRoot.innerHTML = `<style>${SMALL_CARD_CSS}
      ha-card { container-type: inline-size; }
      button { font: inherit; color: inherit; border: 0; background: none; cursor: pointer; }
      button:focus-visible { outline: 2px solid var(--sm-sun); outline-offset: 1px; }
      .tabs { display: flex; gap: 4px; overflow-x: auto; scrollbar-width: none; margin-bottom: 8px; }
      .tab { flex: 1 0 auto; padding: 7px 10px; border-radius: 8px; background: var(--sm-panel); white-space: nowrap; }
      .tab.on { background: var(--sm-on); font-weight: 600; }
      .say { font-size: 1.1em; font-weight: 500; line-height: 1.3; min-height: 1.3em; }
      .in { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; margin-top: 6px; }
      @container (min-width: 620px) { .in { grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); align-items: start; } }
      .map { display: block; width: 100%; height: auto; }
      .land { fill: var(--sm-panel); stroke: var(--sm-dim); stroke-width: 0.8; } .lake { fill: var(--sm-lake); }
      .sun { fill: var(--sm-sun); opacity: 0.75; } .grey { fill: var(--sm-dim); opacity: 0.35; }
      .place { fill: var(--sm-sun); stroke: var(--sm-edge); stroke-width: 1.4; } .hit { fill: transparent; } .pin { cursor: pointer; }
      .ring { fill: var(--sm-edge); stroke: var(--sm-me); stroke-width: 2; } .core { fill: var(--sm-me); }
      .list { display: flex; flex-direction: column; }
      .row { display: flex; align-items: center; gap: 8px; padding: 4px 6px; border-radius: 8px; text-align: left; }
      .row.on { background: var(--sm-panel); }
      .row img { width: 34px; height: 34px; flex: none; } .nm { flex: 1; min-width: 0; line-height: 1.2; }
      .nm b { display: block; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; } .nm small { color: var(--sm-dim); }
      .t { font-size: 1.15em; font-variant-numeric: tabular-nums; }
      .foot { display: flex; flex-wrap: wrap; gap: 2px 12px; justify-content: space-between; }
      .key { display: inline-flex; align-items: center; gap: 4px; } .key i { width: 8px; height: 8px; border-radius: 50%; display: inline-block; margin-left: 6px; } .key i:first-child { margin-left: 0; }
      .k1 { background: var(--sm-sun); } .k0 { background: var(--sm-dim); opacity: 0.5; } .k2 { box-shadow: inset 0 0 0 2px var(--sm-me); }
    </style><ha-card class="${cls}"><div class="title">${esc(this._config.title || suText(hass, "title"))}</div>
      <div class="tabs">${tabs.join("")}</div>${body}${foot ? `<div class="foot">${foot}</div>` : ""}</ha-card>`;
    for (const el of this.shadowRoot.querySelectorAll(".tab")) el.addEventListener("click", () => {
      this._tab = el.dataset.t === "now" ? "now" : Number(el.dataset.t);
      this._pick = null;
      this._drawn = false;
      this._render();
      this._go();
    });
    for (const el of this.shadowRoot.querySelectorAll("[data-i]")) el.addEventListener("click", () => {
      const i = Number(el.dataset.i);
      this._pick = this._pick === i ? null : i;
      this._render();
    });
  }
}
customElements.define("swiss-meteo-sun-card", SwissMeteoSunCard);

class SwissMeteoSunCardEditor extends SwissMeteoBaseEditor {}
SwissMeteoSunCardEditor.defaults = { days: 5, show_map: true, theme: "meteo" };
SwissMeteoSunCardEditor.schema = [
  { name: "entity", required: true, selector: { entity: { domain: "weather", integration: "swiss_meteo" } } },
  { name: "title", selector: { text: {} } },
  { name: "days", selector: { number: { min: 1, max: 8, mode: "box" } } },
  { name: "show_map", selector: { boolean: {} } },
  SMALL_THEME,
];
customElements.define("swiss-meteo-sun-card-editor", SwissMeteoSunCardEditor);
window.customCards.push({
  type: "swiss-meteo-sun-card",
  name: "Swiss Meteo – where is the sun",
  description: "The nearest places and mountains with sun, now or on one of the coming days, on a map and as a list.",
  preview: false,
});

/* ------------------------------------------------------------------------
 * Weather page — a dashboard that puts the cards together by itself: one
 * page per place, with what is set up for it. Home Assistant offers it as
 * "Swiss Meteo" when a dashboard is created. Entities are found through the
 * registry, so renamed ones are found as well. Nothing is stored.
 *   strategy: { type: custom:swiss-meteo, theme: meteo|ha|glass, title, max_columns }
 * ---------------------------------------------------------------------- */
(() => {
  const TEXT = {
    title: { de: "Wetter", en: "Weather", fr: "Météo", it: "Meteo" },
    nothing: {
      de: "Swiss Meteo ist noch nicht eingerichtet. Füge unter **Einstellungen → Geräte & Dienste** die Integration «Swiss Meteo» mit deinem Ort hinzu und lade diese Seite neu.",
      en: "Swiss Meteo is not set up yet. Add the integration “Swiss Meteo” with your place under **Settings → Devices & services** and reload this page.",
      fr: "Swiss Meteo n'est pas encore configuré. Ajoutez l'intégration « Swiss Meteo » avec votre lieu sous **Paramètres → Appareils et services**, puis rechargez cette page.",
      it: "Swiss Meteo non è ancora configurato. Aggiungi l'integrazione «Swiss Meteo» con il tuo luogo in **Impostazioni → Dispositivi e servizi** e ricarica questa pagina.",
    },
    failed: { de: "Die Liste der Entitäten ist nicht lesbar:", en: "The list of entities cannot be read:", fr: "La liste des entités est illisible :", it: "L'elenco delle entità non è leggibile:" },
  };
  const word = (hass, key) => TEXT[key][lang(hass)] || TEXT[key].en;
  const section = (...cards) => ({ type: "grid", cards: cards.filter(Boolean).map((c) => ({ ...c, grid_options: { columns: "full" } })) });

  const pageOf = (hass, entry, own, config) => {
    const has = (key) => own.some((e) => e.unique_id === `${entry}_${key}`);
    const weather = own.find((e) => e.entity_id.startsWith("weather.") && !e.config_subentry_id).entity_id;
    const theme = config.theme || "meteo";
    const card = (type, more = {}) => ({ type: `custom:swiss-meteo-${type}`, entity: weather, theme, ...more });
    const state = hass.states[weather];
    const a = (state && state.attributes) || {};
    return {
      title: a.point_name || a.friendly_name || word(hass, "title"),
      path: entry.toLowerCase(),
      type: "sections",
      max_columns: Number(config.max_columns) > 0 ? Number(config.max_columns) : 3,
      sections: [
        section({ type: "custom:swiss-meteo-card", entity: weather, theme, show_summary: true, show_daily: false }, has("radar_rain_eta") && card("rain-card")),
        section(card("daily-card")),
        has("radar_rain_eta") && section(card("radar-card")),
        section(card("sun-card")),
        section({ type: "custom:swiss-meteo-switzerland-card", theme, fit_screen: false }),
        has("month_temperature") && section(card("climate-card")),
      ].filter(Boolean),
    };
  };

  class SwissMeteoDashboard extends HTMLElement {
    static async generate(config, hass) {
      const title = (config && config.title) || "Swiss Meteo";
      const note = (content) => ({ title, views: [{ title, cards: [{ type: "markdown", content }] }] });
      let entities;
      try {
        entities = await hass.callWS({ type: "config/entity_registry/list" });
      } catch (err) {
        return note(`${word(hass, "failed")} ${(err && err.message) || err}`);
      }
      const byEntry = new Map();
      for (const e of entities) {
        if (e.platform !== "swiss_meteo" || e.disabled_by || !e.config_entry_id) continue;
        if (!byEntry.has(e.config_entry_id)) byEntry.set(e.config_entry_id, []);
        byEntry.get(e.config_entry_id).push(e);
      }
      const views = [...byEntry]
        .filter(([, own]) => own.some((e) => e.entity_id.startsWith("weather.") && !e.config_subentry_id))
        .map(([entry, own]) => pageOf(hass, entry, own, config || {}));
      if (!views.length) return note(word(hass, "nothing"));
      return { title, views };
    }
    static getCreateSuggestions(hass) {
      return { title: word(hass, "title"), icon: "mdi:weather-partly-cloudy" };
    }
  }
  customElements.define("ll-strategy-dashboard-swiss-meteo", SwissMeteoDashboard);
  window.customStrategies = window.customStrategies || [];
  window.customStrategies.push({
    type: "swiss-meteo",
    strategyType: "dashboard",
    name: "Swiss Meteo",
    description: "The weather of your places: today in a sentence, rain in the next hour, radar, the coming days and where the sun is.",
  });
})();

console.info(`%c SWISS-METEO-CARD %c ${CARD_VERSION} `, "color: white; background: #c8102e; font-weight: 700;", "color: #c8102e; background: white; font-weight: 700;");
