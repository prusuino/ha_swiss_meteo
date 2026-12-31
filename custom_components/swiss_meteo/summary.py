"""A day of the forecast in one sentence: "Until 11:00 fog, then sunny,
rain from 17:00. 2 to 8 °C." Put together from the hourly values by plain
rules, in the language of the instance. No language model is involved.

Whether it is wet comes from the hourly precipitation, what falls from the
MeteoSwiss symbol, and how bright the day is from the hourly sunshine; the
symbol speaks for three hours at once and would blur the times."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.util import dt as dt_util

from .coordinator import ForecastSnapshot
from .forecast import daily_values
from .symbols import condition_for, precipitation_kind

DAY_START = 6  # the day that is told begins and ends at these local hours
DAY_END = 22
LATE = 20  # from this hour on, today is told until midnight
WET_MM = 0.1  # an hour with at least this much is wet
WET_TOTAL_MM = 0.3  # a wet spell with less than this is a few drops, not told
SUNNY_MINUTES = 40  # sunshine of an hour
PARTLY_MINUTES = 12
DAYLIGHT_WM2 = 40  # below this the sun is too low to judge by its minutes
MIN_SPELL = 3  # hours a kind of sky has to last to be told on its own
MAX_SPELLS = 3
RAIN_WORTH_TELLING = 5.0  # mm
GUST_WORTH_TELLING = 60.0  # km/h

WET = frozenset({"rain", "snow", "sleet", "storm"})
_FAIR = {"sunny", "clear"}

_TEXT: dict[str, dict[str, str]] = {
    "en": {
        "sunny": "sunny", "clear": "clear", "partly": "partly sunny", "partly_night": "some clouds", "cloudy": "cloudy", "fog": "fog or low stratus",
        "rain": "rain", "snow": "snow", "sleet": "sleet", "storm": "thunderstorms", "at_times": "{kind} at times",
        "until": "until {time} {kind}", "then": "then {kind}", "from": "{kind} from {time}",
        "range": "{low} to {high} °C", "one": "around {low} °C", "amount": "about {mm} mm of precipitation", "gust": "gusts up to {gust} km/h",
        "time": "{hour}:00",
    },
    "de": {
        "sunny": "sonnig", "clear": "klar", "partly": "teils sonnig", "partly_night": "leicht bewölkt", "cloudy": "bewölkt", "fog": "Nebel oder Hochnebel",
        "rain": "Regen", "snow": "Schnee", "sleet": "Schneeregen", "storm": "Gewitter", "at_times": "zeitweise {kind}",
        "until": "bis {time} {kind}", "then": "danach {kind}", "from": "ab {time} {kind}",
        "range": "{low} bis {high} °C", "one": "um {low} °C", "amount": "rund {mm} mm Niederschlag", "gust": "Böen bis {gust} km/h",
        "time": "{hour} Uhr",
    },
    "fr": {
        "sunny": "ensoleillé", "clear": "ciel dégagé", "partly": "en partie ensoleillé", "partly_night": "quelques nuages", "cloudy": "nuageux", "fog": "brouillard ou stratus",
        "rain": "pluie", "snow": "neige", "sleet": "pluie et neige mêlées", "storm": "orages", "at_times": "{kind} par moments",
        "until": "{kind} jusqu'à {time}", "then": "puis {kind}", "from": "{kind} dès {time}",
        "range": "{low} à {high} °C", "one": "environ {low} °C", "amount": "environ {mm} mm de précipitations", "gust": "rafales jusqu'à {gust} km/h",
        "time": "{hour} h",
    },
    "it": {
        "sunny": "soleggiato", "clear": "sereno", "partly": "in parte soleggiato", "partly_night": "qualche nuvola", "cloudy": "nuvoloso", "fog": "nebbia o nebbia alta",
        "rain": "pioggia", "snow": "neve", "sleet": "pioggia mista a neve", "storm": "temporali", "at_times": "{kind} a tratti",
        "until": "{kind} fino alle {time}", "then": "poi {kind}", "from": "{kind} dalle {time}",
        "range": "da {low} a {high} °C", "one": "circa {low} °C", "amount": "circa {mm} mm di precipitazioni", "gust": "raffiche fino a {gust} km/h",
        "time": "{hour}",
    },
}


@dataclass
class Spell:
    """Hours in a row with the same weather."""

    kind: str
    start: datetime
    hours: int
    wet_hours: int = 0
    amount: float = 0.0

    @property
    def end(self) -> datetime:
        return self.start + timedelta(hours=self.hours)

    @property
    def wet(self) -> bool:
        return self.kind in WET

    @property
    def at_times(self) -> bool:
        """Wet, but dry for a good part of the hours."""
        return self.wet and self.hours >= 3 and self.wet_hours <= 0.6 * self.hours


def _dry_kind(code: float | None, sunshine: float | None, radiation: float | None) -> str:
    """The sky of a dry hour."""
    condition = condition_for(code)
    if sunshine is not None and radiation is not None and radiation >= DAYLIGHT_WM2:
        if sunshine >= SUNNY_MINUTES:
            return "sunny"
        if sunshine >= PARTLY_MINUTES:
            return "partly"
        return "fog" if condition == "fog" else "cloudy"
    if condition == "fog":
        return "fog"
    if condition == "clear-night":
        return "clear"
    if condition == "sunny":
        return "sunny" if radiation else "clear"
    if condition == "partlycloudy":
        return "partly" if radiation else "partly_night"
    return "cloudy"


def _wet_kind(code: float | None) -> str:
    condition = condition_for(code)
    if condition in ("lightning", "lightning-rainy"):
        return "storm"
    return precipitation_kind(code) or "rain"


def _same(one: str, two: str) -> bool:
    return one == two or {one, two} <= _FAIR or {one, two} <= {"partly", "partly_night"} or (one in WET and two in WET)


def _join(one: Spell, two: Spell, kind: str) -> Spell:
    return Spell(kind, one.start, one.hours + two.hours, one.wet_hours + two.wet_hours, one.amount + two.amount)


def _weight(spell: Spell) -> tuple[int, int]:
    return (1 if spell.wet else 0, spell.hours)


def _merged(spells: list[Spell]) -> list[Spell]:
    """Neighbours with the same weather become one."""
    out: list[Spell] = []
    for spell in spells:
        if out and _same(out[-1].kind, spell.kind):
            before = out[-1]
            kind = before.kind if (before.amount, before.hours) >= (spell.amount, spell.hours) else spell.kind
            # a storm is the news of a wet spell; what reaches into the day is told in the day's words
            for telling in ("storm", "sunny", "partly"):
                if telling in (before.kind, spell.kind):
                    kind = telling
            out[-1] = _join(before, spell, kind)
        else:
            out.append(spell)
    return out


def _absorb(spells: list[Spell], index: int) -> list[Spell]:
    """The spell goes to the neighbour that lasts longer (a dry one, if
    there is one: a short dry gap does not make the rain before it longer
    unless rain follows as well)."""
    before = spells[index - 1] if index else None
    after = spells[index + 1] if index + 1 < len(spells) else None
    if before is None and after is None:
        return spells
    spell = spells[index]
    if before is not None and after is not None:
        if before.wet and after.wet:
            use_before = True
        elif before.wet != after.wet:
            use_before = after.wet
        else:
            use_before = before.hours >= after.hours
    else:
        use_before = before is not None
    if use_before:
        assert before is not None
        return _merged([*spells[: index - 1], _join(before, spell, before.kind), *spells[index + 1 :]])
    assert after is not None
    return _merged([*spells[:index], _join(spell, after, after.kind), *spells[index + 2 :]])


def day_spells(snap: ForecastSnapshot, start: datetime, end: datetime) -> list[Spell]:
    """The weather between two hours as at most three spells."""
    amounts = dict(snap.hourly.get("rre150h0") or [])
    symbols = dict(snap.hourly.get("jww003i0") or [])
    sunshine = dict(snap.hourly.get("sre000h0") or [])
    radiation = dict(snap.hourly.get("gre000h0") or [])
    spells: list[Spell] = []
    hour = start
    while hour < end:
        code, amount = symbols.get(hour), amounts.get(hour)
        if code is None and amount is None:
            break
        wet = amount is not None and amount >= WET_MM
        kind = _wet_kind(code) if wet else _dry_kind(code, sunshine.get(hour), radiation.get(hour))
        spells.append(Spell(kind, hour, 1, 1 if wet else 0, amount or 0.0))
        hour += timedelta(hours=1)
    spells = _merged(spells)
    # a few drops are not worth a word
    while (drops := next((i for i, s in enumerate(spells) if s.wet and s.amount < WET_TOTAL_MM), None)) is not None and len(spells) > 1:
        spells = _absorb(spells, drops)
    # a short change of the sky is not told, the shortest first; then as many go as are too many
    while len(spells) > 1:
        short = [i for i, s in enumerate(spells) if not s.wet and s.hours < MIN_SPELL]
        if not short and len(spells) <= MAX_SPELLS:
            break
        spells = _absorb(spells, min(short or range(len(spells)), key=lambda i: _weight(spells[i])))
    return spells


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _kind_text(words: dict[str, str], spell: Spell) -> str:
    text = words[spell.kind]
    return words["at_times"].format(kind=text) if spell.at_times else text


def _sentence(words: dict[str, str], spells: list[Spell]) -> str:
    def at(when: datetime) -> str:
        return words["time"].format(hour=dt_util.as_local(when).hour or 24)

    if len(spells) == 1:
        return _capital(_kind_text(words, spells[0]))
    parts = [words["until"].format(time=at(spells[0].end), kind=_kind_text(words, spells[0]))]
    parts.append(words["then"].format(kind=_kind_text(words, spells[1])))
    parts += [words["from"].format(time=at(s.start), kind=_kind_text(words, s)) for s in spells[2:]]
    return _capital(", ".join(parts))


def _window(day: date, now: datetime) -> tuple[datetime, datetime]:
    """The hours of the day that are told: from 06:00 to 22:00, for today
    what is left of them, late in the evening until midnight."""
    local = dt_util.as_local(now)
    midnight = dt_util.start_of_local_day(day)
    start = midnight.replace(hour=DAY_START)
    end = midnight.replace(hour=DAY_END)
    if day == local.date():
        start = max(start, local.replace(minute=0, second=0, microsecond=0))
        if local.hour >= LATE:
            end = dt_util.start_of_local_day(day + timedelta(days=1))
    return dt_util.as_utc(start), dt_util.as_utc(end)


def _low_high(snap: ForecastSnapshot, day: date, now: datetime, start: datetime, end: datetime) -> tuple[float | None, float | None]:
    """The low and high of the day, as the daily forecast shows them. For
    today only as long as they are still ahead; what is over is no
    forecast any more, then the remaining hours say it."""
    low, high = daily_values(snap, "tre200pn").get(day), daily_values(snap, "tre200px").get(day)
    hours = [(ts, v) for ts, v in snap.hourly.get("tre200h0") or [] if v is not None]
    left = [v for ts, v in hours if start <= ts < end]
    if not left:
        return low, high
    if day != dt_util.as_local(now).date():
        return (min(left) if low is None else low), (max(left) if high is None else high)
    midnight, next_midnight = dt_util.start_of_local_day(day), dt_util.start_of_local_day(day + timedelta(days=1))
    whole = [(ts, v) for ts, v in hours if midnight <= ts < next_midnight]
    coldest = min(whole, key=lambda x: x[1])[0]
    warmest = max(whole, key=lambda x: x[1])[0]
    return (
        low if low is not None and coldest > start else min(left),
        high if high is not None and warmest > start else max(left),
    )


def day_summary(snap: ForecastSnapshot, day: date, language: str) -> dict[str, Any] | None:
    """The sentence of a local day and what it stands on. Without the
    hourly forecast it is told from the day's symbol, high and low."""
    words = _TEXT.get(language, _TEXT["en"])
    now = dt_util.utcnow()
    spells: list[Spell] = []
    low = high = gust = amount = None
    if snap.hourly.get("jww003i0") or snap.hourly.get("rre150h0"):
        start, end = _window(day, now)
        spells = day_spells(snap, start, end)

        def values(param: str) -> list[float]:
            return [v for ts, v in snap.hourly.get(param) or [] if v is not None and start <= ts < end]

        gusts = values("fu3010h1")
        low, high = _low_high(snap, day, now, start, end)
        gust = max(gusts) if gusts else None
        amount = sum(values("rre150h0"))
    if spells:
        text = _sentence(words, spells)
    else:
        code = daily_values(snap, "jp2000d0").get(day)
        if code is None:
            return None
        low, high = daily_values(snap, "tre200pn").get(day), daily_values(snap, "tre200px").get(day)
        amount = daily_values(snap, "rka150p0").get(day)
        kind = _wet_kind(code) if precipitation_kind(code) or condition_for(code) in ("lightning", "lightning-rainy") else _dry_kind(code, None, 100.0)
        text = _capital(words[kind])
    more: list[str] = []
    if low is not None and high is not None:
        lowest, highest = round(low), round(high)
        more.append(words["one" if lowest == highest else "range"].format(low=_signed(lowest), high=_signed(highest)))
    if amount is not None and amount >= RAIN_WORTH_TELLING:
        more.append(words["amount"].format(mm=round(amount)))
    if gust is not None and gust >= GUST_WORTH_TELLING:
        more.append(words["gust"].format(gust=round(gust / 5) * 5))
    if more:
        text += ". " + _capital(", ".join(more))
    return {
        "text": text + ".",
        "parts": [
            {
                "from": dt_util.as_local(s.start).isoformat(),
                "to": dt_util.as_local(s.end).isoformat(),
                "weather": s.kind,
                "at_times": s.at_times,
                "precipitation_mm": round(s.amount, 1),
            }
            for s in spells
        ],
    }


def _signed(value: int) -> str:
    return f"−{abs(value)}" if value < 0 else str(value)


def main_weather(parts: list[dict[str, Any]]) -> str | None:
    """The kind that lasts longest, for a condition in an automation."""
    hours: Counter[str] = Counter()
    for part in parts:
        begin, end = datetime.fromisoformat(part["from"]), datetime.fromisoformat(part["to"])
        hours[part["weather"]] += int((end - begin).total_seconds())
    return hours.most_common(1)[0][0] if hours else None
