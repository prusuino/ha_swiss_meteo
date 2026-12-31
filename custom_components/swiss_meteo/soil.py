"""How much of the rain that has fallen is still in the ground.

A bucket of 25 mm, about what the roots of a lawn reach: every day's rain
goes in, every day's evaporation goes out, what does not fit runs off. The
evaporation is the reference evaporation (FAO) MeteoSwiss works out for the
station; where a station has none it is estimated from the day's highest and
lowest temperature (Hargreaves). The ground itself is not measured, and
water from a hose or a sprinkler is not known to it.

Nothing is read for it: the days are in the station file the climate
figures come from. Its newest day appears there after four in the morning,
too late for those who water at dawn, so the rain of the last days is also
summed up here from the ten-minute values.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta

SOIL_HOLDS_MM = 25.0
SOIL_DAYS = 30  # the bucket is empty long before, or full anyway
_RAIN_KNOWN_DAYS = 3  # without a value in the last days the station measures no rain
_SUN_UP, _SUN_DOWN = 7, 20  # the hours a day's evaporation is spread over
_LATITUDE = math.radians(46.8)  # Switzerland is small enough for one


@dataclass(frozen=True)
class SoilDay:
    """What the station file says about a day."""

    rain: float | None
    evaporation: float | None


def evaporation_estimate(day: date, high: float | None, low: float | None) -> float | None:
    """The reference evaporation of a day from its temperatures alone, in mm
    (Hargreaves and Samani 1985)."""
    if high is None or low is None or high < low:
        return None
    angle = 2 * math.pi * day.timetuple().tm_yday / 365
    declination = 0.409 * math.sin(angle - 1.39)
    sunset = math.acos(-math.tan(_LATITUDE) * math.tan(declination))
    radiation = 37.6 * (1 + 0.033 * math.cos(angle)) * (
        sunset * math.sin(_LATITUDE) * math.sin(declination) + math.cos(_LATITUDE) * math.cos(declination) * math.sin(sunset)
    )
    return round(max(0.0, 0.0023 * ((high + low) / 2 + 17.8) * math.sqrt(high - low) * radiation / 2.45), 1)


def rain_left(days: Mapping[date, SoilDay], kept: Mapping[date, tuple[float, bool]], rain_today: float | None, now: datetime) -> float | None:
    """The rain still in the ground now, in mm. `kept` is the rain summed up
    from the ten-minute values, with whether the day was seen whole: a whole
    day is taken from there (it may come from a gauge closer by), a part of
    one only until the file has it. None when no rain is measured."""
    today = now.date()

    def rain_of(day: date) -> float | None:
        of_file = days[day].rain if day in days else None
        if day in kept and (kept[day][1] or of_file is None):
            return kept[day][0]
        return of_file

    if rain_today is None and all(rain_of(today - timedelta(days=n)) is None for n in range(1, _RAIN_KNOWN_DAYS + 1)):
        return None
    water = 0.0
    evaporation: float | None = None  # a day without a value is like the one before
    for n in range(SOIL_DAYS, 0, -1):
        day = today - timedelta(days=n)
        if day in days and days[day].evaporation is not None:
            evaporation = days[day].evaporation
        water = min(SOIL_HOLDS_MM, max(0.0, water + (rain_of(day) or 0.0) - (evaporation or 0.0)))
    hours = now.hour + now.minute / 60
    share = min(1.0, max(0.0, (hours - _SUN_UP) / (_SUN_DOWN - _SUN_UP)))
    return round(min(SOIL_HOLDS_MM, max(0.0, water + (rain_today or 0.0) - (evaporation or 0.0) * share)), 1)
