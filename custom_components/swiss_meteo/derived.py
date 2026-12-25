"""Figures derived from the forecast series: daily means and heating
degree days, radiation and sunshine sums, the coming rain, the night
minimum, and the everyday questions (laundry, windscreen, airing at
night, watering). From the station: the feels-like temperature and the
pressure trend. Used by the sensors and the binary sensors."""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.util import dt as dt_util

from .coordinator import ForecastSnapshot, Series
from .forecast import daily_values, day_from_hourly, hour_floor, value_at
from .symbols import precipitation_kind

# Heating degree days after SIA 381/3 (the Swiss standard): a day counts
# when its mean is below 12 °C, and contributes 20 °C minus the mean.
HDD_THRESHOLD = 12.0
HDD_BASE = 20.0

RAIN_THRESHOLD_MM = 0.1
# "Rain expected" looks this many hours ahead.
RAIN_WINDOW_HOURS = 6
# The rain triggers and conditions can be asked for a window of their own,
# up to this many hours. The rain sensor tells them the hours as an
# attribute: [amount in mm, chance of rain in %] for the running hour and
# each hour after it.
RAIN_HOURS_AHEAD = 48
ATTR_RAIN_HOURS = "hours_ahead"
# "Snow expected" looks this many hours ahead, and an hour counts once the
# forecast has at least this much precipitation for it under a snow symbol.
SNOW_WINDOW_HOURS = 24
SNOW_THRESHOLD_MM = 0.1
# The hourly series of the zero-degree level, one of the extended values.
ZERO_DEGREE_LEVEL = "zprfr0hs"
# "Tonight" ends at this local hour of the next morning.
NIGHT_END_HOUR = 9


def day_mean(snap: ForecastSnapshot, day: date) -> float | None:
    """The day's mean temperature: the mean of the hourly values when
    the day is covered (at least 20 hours), else the mean of the daily
    high and low."""
    temps = snap.hourly.get("tre200h0")
    if temps:
        values = [v for ts, v in temps if v is not None and dt_util.as_local(ts).date() == day]
        if len(values) >= 20:
            return round(sum(values) / len(values), 1)
    high = daily_values(snap, "tre200px").get(day)
    low = daily_values(snap, "tre200pn").get(day)
    if high is None or low is None:
        return None
    return round((high + low) / 2, 1)


def heating_degree_days(mean: float | None) -> float | None:
    if mean is None:
        return None
    return round(HDD_BASE - mean, 1) if mean < HDD_THRESHOLD else 0.0


def day_sum(snap: ForecastSnapshot, param: str, day: date) -> float | None:
    """Sum of an hourly parameter over a local day (hours in the run only)."""
    return day_from_hourly(snap.hourly.get(param), day, sum)


def hours_covered(snap: ForecastSnapshot, day: date) -> int:
    temps = snap.hourly.get("tre200h0") or []
    return sum(1 for ts, v in temps if v is not None and dt_util.as_local(ts).date() == day)


def window_sum(series: Series | None, hours: int) -> float | None:
    """Sum over the coming `hours` hours from the current hour on."""
    if not series:
        return None
    start = hour_floor(dt_util.utcnow())
    end = start + timedelta(hours=hours)
    values = [v for ts, v in series if v is not None and start <= ts < end]
    return round(sum(values), 1) if values else None


def next_rain(snap: ForecastSnapshot, threshold: float = RAIN_THRESHOLD_MM) -> tuple[datetime, float] | None:
    """The first coming hour with precipitation at or above the threshold:
    (hour start, amount)."""
    series = snap.hourly.get("rre150h0")
    if not series:
        return None
    start = hour_floor(dt_util.utcnow())
    for ts, v in series:
        if ts >= start and v is not None and v >= threshold:
            return ts, v
    return None


def rain_hours(snap: ForecastSnapshot, hours: int = RAIN_HOURS_AHEAD) -> list[list[float | None]]:
    """[amount in mm, chance of rain in %] for the running hour and each of
    the coming `hours` hours, as far as the run reaches. The chance is the
    one the weather entity shows for the hour; None where the run has none."""
    amounts = dict(snap.hourly.get("rre150h0") or [])
    chances = snap.hourly.get("rp0003i0")
    start = hour_floor(dt_util.utcnow())
    out: list[list[float | None]] = []
    for offset in range(hours + 1):
        hour = start + timedelta(hours=offset)
        chance = value_at(chances, hour) if hour in amounts else None
        out.append([amounts.get(hour), None if chance is None else round(chance)])
    while out and out[-1] == [None, None]:
        out.pop()
    return out


def night_minimum(snap: ForecastSnapshot) -> tuple[datetime, float] | None:
    """The lowest hourly temperature between now and 09:00 local of the
    next morning (or of today, before 09:00): (hour, temperature)."""
    temps = snap.hourly.get("tre200h0")
    if not temps:
        return None
    now = dt_util.now()
    end = now.replace(hour=NIGHT_END_HOUR, minute=0, second=0, microsecond=0)
    if now.hour >= NIGHT_END_HOUR:
        end += timedelta(days=1)
    start = hour_floor(dt_util.utcnow())
    best: tuple[datetime, float] | None = None
    for ts, v in temps:
        if v is None or ts < start or dt_util.as_local(ts) > end:
            continue
        if best is None or v < best[1]:
            best = (ts, v)
    return best


WIND_WINDOW_HOURS = 6


def max_gust(snap: ForecastSnapshot, hours: int = WIND_WINDOW_HOURS) -> tuple[datetime, float] | None:
    """The strongest hourly gust peak (km/h) within the coming `hours` hours:
    (hour start, km/h)."""
    series = snap.hourly.get("fu3010h1")
    if not series:
        return None
    start = hour_floor(dt_util.utcnow())
    end = start + timedelta(hours=hours)
    best: tuple[datetime, float] | None = None
    for ts, v in series:
        if v is not None and start <= ts < end and (best is None or v > best[1]):
            best = (ts, v)
    return best


def best_window(
    snap: ForecastSnapshot, hours: int, within: int, criterion: str, between: dict[date, tuple[int, int]] | None = None
) -> dict[str, Any] | None:
    """The best `hours`-hour window starting within the coming `within`
    hours: least precipitation (dry), most sunshine (sunny) or lowest gusts
    (calm); ties go to the earlier window. With `between` only windows that
    lie on one of its local days, between the two hours given for it. None when the run does not cover
    a full window."""
    rain = dict(snap.hourly.get("rre150h0") or [])
    sun = dict(snap.hourly.get("sre000h0") or [])
    gust = dict(snap.hourly.get("fu3010h1") or [])
    temp = dict(snap.hourly.get("tre200h0") or [])
    first = hour_floor(dt_util.utcnow())
    best: tuple[float, dict[str, Any]] | None = None
    for offset in range(max(1, within)):
        start = first + timedelta(hours=offset)
        hours_in = [start + timedelta(hours=h) for h in range(hours)]
        if any(h not in rain for h in hours_in):
            continue
        if between is not None:
            begins = dt_util.as_local(start)
            first_hour, last_hour = between.get(begins.date(), (24, 0))
            if begins.hour < first_hour or begins.hour + hours > last_hour:
                continue
        p = sum(rain.get(h) or 0.0 for h in hours_in)
        sh = sum(sun.get(h) or 0.0 for h in hours_in) / 60.0
        g = max((gust.get(h) or 0.0) for h in hours_in)
        temps = [value for h in hours_in if (value := temp.get(h)) is not None]
        if criterion == "sunny":
            score = -sh + p * 0.01
        elif criterion == "calm":
            score = g + p * 0.01
        else:
            score = p + g * 0.001
        if best is None or score < best[0]:
            best = (score, {
                "found": True,
                "start": start.isoformat(),
                "end": (start + timedelta(hours=hours)).isoformat(),
                "precipitation_mm": round(p, 1),
                "sunshine_h": round(sh, 1),
                "max_gust_kmh": round(g),
                "mean_temperature": round(sum(temps) / len(temps), 1) if temps else None,
                "criterion": criterion,
            })
    return best[1] if best else None


# --- everyday questions --------------------------------------------------------

# Laundry dries outside: this many dry hours in a row between 08:00 and 20:00.
DRYING_HOURS = 4
DRYING_MAX_PROBABILITY = 30  # % chance of rain in an hour of the window
DRYING_MIN_TEMPERATURE = 5.0
# A windscreen cools below the air temperature under a clear sky: ice is
# likely from an air temperature of 1 °C between 04:00 and 08:00.
WINDSCREEN_THRESHOLD = 1.0
WINDSCREEN_HOURS = (4, 8)
# Airing at night pays after a hot day when the night gets cool.
COOL_NIGHT_MAX = 17.0
HOT_DAY_MIN = 25.0
# Watering: a warm day and next to no rain in the coming two days.
WATERING_HOURS = 48
WATERING_MAX_RAIN = 2.0
WATERING_MIN_HIGH = 20.0


# Mowing: from March to October, the grass dry (no rain measured in the last
# three hours, where a station measures it) and two dry hours in a row left
# between 10:00 (the dew is gone) and 20:00, at 10 °C or more.
MOWING_MONTHS = (3, 10)
MOWING_HOURS = 2
MOWING_FROM_HOUR = 10
MOWING_MIN_TEMPERATURE = 10.0


def drying_window(snap: ForecastSnapshot) -> dict[str, Any] | None:
    """The longest run of dry hours left today between 08:00 and 20:00:
    no precipitation, a low chance of rain and not too cold. None when the
    forecast has no hours left in that part of the day."""
    return dry_window(snap, 8, DRYING_MIN_TEMPERATURE)


def mowing_window(snap: ForecastSnapshot) -> dict[str, Any] | None:
    """The longest run of dry hours left today between 10:00 and 20:00 at
    10 °C or more."""
    return dry_window(snap, MOWING_FROM_HOUR, MOWING_MIN_TEMPERATURE)


def rain_probability(snap: ForecastSnapshot, day: date) -> float | None:
    """The highest chance of rain (%) of a local day's hours in the run."""
    return day_from_hourly((snap.hourly or snap.companions).get("rp0003i0"), day, max)


def strongest_gust(snap: ForecastSnapshot, day: date) -> tuple[datetime, float] | None:
    """The strongest hourly gust peak (km/h) still to come on a local day:
    (hour start, km/h). Hours that have passed do not count."""
    start = hour_floor(dt_util.utcnow())
    best: tuple[datetime, float] | None = None
    for ts, v in (snap.hourly or snap.companions).get("fu3010h1") or []:
        if v is not None and ts >= start and dt_util.as_local(ts).date() == day and (best is None or v > best[1]):
            best = (ts, v)
    return best


def strongest_gust_ahead(snap: ForecastSnapshot, hours: int) -> tuple[datetime, float] | None:
    """The strongest hourly gust peak (km/h) of the coming `hours` hours,
    whatever the calendar day: (hour start, km/h), the earliest of equals."""
    start = hour_floor(dt_util.utcnow())
    end = start + timedelta(hours=hours)
    best: tuple[datetime, float] | None = None
    for ts, v in (snap.hourly or snap.companions).get("fu3010h1") or []:
        if v is not None and start <= ts < end and (best is None or v > best[1]):
            best = (ts, v)
    return best


def snow_ahead(snap: ForecastSnapshot, hours: int = SNOW_WINDOW_HOURS) -> dict[str, Any] | None:
    """The snow of the coming `hours` hours, by MeteoSwiss's own symbols.

    An hour counts as snow when its weather symbol shows snow; its
    precipitation is then the hour's snow, in mm of water. Hours whose
    symbol shows sleet (rain and snow mixed) are told apart and not counted
    as snow. The temperature is not consulted: at the same 0.5 °C the
    forecast has snow in one valley and sleet in the next, and which it is
    has been decided by MeteoSwiss in the symbol.

    None without the symbols or the precipitation of the window (the hourly
    forecast switched off, or a run without those files)."""
    symbols = snap.hourly.get("jww003i0")
    amounts = snap.hourly.get("rre150h0")
    if not symbols or not amounts:
        return None
    start = hour_floor(dt_util.utcnow())
    end = start + timedelta(hours=hours)
    kinds = {ts: precipitation_kind(code) for ts, code in symbols if start <= ts < end}
    if not kinds:
        return None
    snow = sleet = 0.0
    snow_hours = 0
    first: datetime | None = None
    last: datetime | None = None
    for ts, amount in amounts:
        if amount is None or not start <= ts < end:
            continue
        kind = kinds.get(ts)
        if kind == "sleet":
            sleet += amount
        elif kind == "snow":
            snow += amount
            if amount >= SNOW_THRESHOLD_MM:
                snow_hours += 1
                first = first or ts
                last = ts
    return {
        "snow_mm": round(snow, 1),
        "sleet_mm": round(sleet, 1),
        "snow_hours": snow_hours,
        "first": first,
        "last": last,
    }


# "Slippery conditions expected" looks this many hours ahead: in the evening
# that reaches the drive to work of the next morning.
SLIPPERY_WINDOW_HOURS = 18
# An hour counts at this air temperature or below. Roads and pavements are
# colder than the air two metres up on a clear night, so the line is drawn
# just above freezing.
SLIPPERY_MAX_TEMPERATURE = 0.5
# Precipitation of this many hours before counts as water still lying.
SLIPPERY_WET_HOURS = 6


def slippery_ahead(snap: ForecastSnapshot, hours: int = SLIPPERY_WINDOW_HOURS) -> dict[str, Any] | None:
    """The hours of the coming `hours` hours in which the ground may be
    slippery, and why.

    An hour counts when the forecast is at 0.5 °C or below and something
    wet meets that cold: precipitation in the hour itself (snow by the
    MeteoSwiss symbol of the hour, otherwise rain or sleet that freezes on
    the ground), or precipitation in the six hours before it (what lies
    freezes over). A cold and dry night does not count: that is frost, not
    ice on the road.

    This is a hint from the air temperature and the precipitation of the
    forecast point. The temperature of a road, the salt on it and a bridge
    over a cold stream are not known here.

    None without the hourly temperature and precipitation."""
    temps = snap.hourly.get("tre200h0")
    amounts = snap.hourly.get("rre150h0")
    if not temps or not amounts:
        return None
    start = hour_floor(dt_util.utcnow())
    end = start + timedelta(hours=hours)
    # the hours before the run come from the runs before it
    rain = {ts: amount for ts, amount in [*snap.wet, *amounts] if amount is not None}
    kinds = {ts: precipitation_kind(code) for ts, code in snap.hourly.get("jww003i0") or []}
    risky: list[tuple[datetime, str]] = []
    lowest: float | None = None
    covered = False
    for ts, degrees in temps:
        if degrees is None or not start <= ts < end:
            continue
        covered = True
        if lowest is None or degrees < lowest:
            lowest = degrees
        if degrees > SLIPPERY_MAX_TEMPERATURE:
            continue
        if rain.get(ts, 0.0) >= RAIN_THRESHOLD_MM:
            risky.append((ts, "snow" if kinds.get(ts) == "snow" else "freezing_rain"))
        elif any(rain.get(ts - timedelta(hours=back), 0.0) >= RAIN_THRESHOLD_MM for back in range(1, SLIPPERY_WET_HOURS + 1)):
            risky.append((ts, "refreezing"))
    if not covered:
        return None
    return {
        "hours": len(risky),
        "first": risky[0][0] if risky else None,
        "last": risky[-1][0] if risky else None,
        "kind": risky[0][1] if risky else None,
        "kinds": sorted({kind for _ts, kind in risky}),
        "lowest": lowest,
    }


def lowest_zero_degree_level(snap: ForecastSnapshot, hours: int) -> tuple[datetime, float] | None:
    """The lowest zero-degree level (m above sea level) of the coming
    `hours` hours: (hour start, metres), the earliest of equals. None
    without the extended hourly values."""
    start = hour_floor(dt_util.utcnow())
    end = start + timedelta(hours=hours)
    best: tuple[datetime, float] | None = None
    for ts, v in snap.hourly.get(ZERO_DEGREE_LEVEL) or []:
        if v is not None and start <= ts < end and (best is None or v < best[1]):
            best = (ts, v)
    return best


def dry_window(snap: ForecastSnapshot, from_hour: int, min_temperature: float) -> dict[str, Any] | None:
    """The longest run of dry hours left today between `from_hour` and
    20:00: no precipitation, a low chance of rain and warm enough. None
    when the forecast has no hours left in that part of the day."""
    rain = dict(snap.hourly.get("rre150h0") or [])
    prob = dict(snap.hourly.get("rp0003i0") or [])
    temp = dict(snap.hourly.get("tre200h0") or [])
    now = dt_util.now()
    hour = hour_floor(dt_util.utcnow())
    hours: list[datetime] = []
    while dt_util.as_local(hour).date() == now.date():
        if from_hour <= dt_util.as_local(hour).hour < 20 and hour in rain:
            hours.append(hour)
        hour += timedelta(hours=1)
    if not hours:
        return None
    best: list[datetime] = []
    run: list[datetime] = []
    for h in hours:
        chance, degrees = prob.get(h), temp.get(h)
        dry = (rain.get(h) or 0.0) < RAIN_THRESHOLD_MM and (chance is None or chance <= DRYING_MAX_PROBABILITY)
        warm = degrees is not None and degrees >= min_temperature
        if dry and warm and (not run or h - run[-1] == timedelta(hours=1)):
            run.append(h)
        else:
            run = [h] if dry and warm else []
        if len(run) > len(best):
            best = list(run)
    return {
        "hours": len(best),
        "start": dt_util.as_local(best[0]).isoformat() if best else None,
        "end": dt_util.as_local(best[-1] + timedelta(hours=1)).isoformat() if best else None,
    }


def morning_minimum(snap: ForecastSnapshot) -> tuple[datetime, float] | None:
    """The lowest hourly temperature of the coming early morning (04:00 to
    08:00 local; today's while it is not 08:00 yet): (hour, temperature)."""
    temps = snap.hourly.get("tre200h0")
    if not temps:
        return None
    now = dt_util.now()
    day = now.date() if now.hour < WINDSCREEN_HOURS[1] else now.date() + timedelta(days=1)
    start = hour_floor(dt_util.utcnow())
    best: tuple[datetime, float] | None = None
    for ts, v in temps:
        local = dt_util.as_local(ts)
        if v is None or ts < start or local.date() != day or not WINDSCREEN_HOURS[0] <= local.hour <= WINDSCREEN_HOURS[1]:
            continue
        if best is None or v < best[1]:
            best = (ts, v)
    return best


def todays_high(snap: ForecastSnapshot) -> float | None:
    return daily_values(snap, "tre200px").get(dt_util.now().date())


# --- from the station ----------------------------------------------------------


def apparent_temperature(temperature: float | None, humidity: float | None, wind_kmh: float | None) -> float | None:
    """What the air feels like in the shade, all year: the apparent
    temperature of Steadman as the Australian Bureau of Meteorology
    computes it, from air temperature, humidity and wind (no sunshine term).
    AT = T + 0.33 e - 0.70 v - 4.00, e in hPa, v in m/s."""
    if temperature is None or humidity is None or wind_kmh is None:
        return None
    vapour = humidity / 100 * 6.105 * math.exp(17.27 * temperature / (237.7 + temperature))
    return round(temperature + 0.33 * vapour - 0.70 * (wind_kmh / 3.6) - 4.0, 1)


PRESSURE_COLUMNS = ("pp0qffs0", "pp0qnhs0", "prestas0")  # the first the station reports
PRESSURE_STEADY = 1.0  # hPa in three hours
PRESSURE_FAST = 3.0


def pressure_trend(values: dict[str, float | None], earlier: dict[str, float | None] | None) -> tuple[float, str] | None:
    """The change of the air pressure over three hours and a word for it:
    (hPa, rising_fast | rising | steady | falling | falling_fast)."""
    if not earlier:
        return None
    for column in PRESSURE_COLUMNS:
        now, before = values.get(column), earlier.get(column)
        if now is not None and before is not None:
            change = round(now - before, 1)
            size = abs(change)
            if size < PRESSURE_STEADY:
                return change, "steady"
            word = "rising" if change > 0 else "falling"
            return change, f"{word}_fast" if size >= PRESSURE_FAST else word
    return None
