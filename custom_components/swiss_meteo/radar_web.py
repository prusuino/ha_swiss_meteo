"""The precipitation forecast of the MeteoSwiss website, for the radar card.

This is the one part of the integration that does not read open data, and
it is off unless the entry asks for it (option *radar forecast from the
MeteoSwiss website*). The website and the app draw their radar loop from
JSON files under `/product/output/`: a manifest that lists the frames, and
one file per frame with the rain areas as contours on the 1 km grid of the
radar composite. The forecast frames come from INCA, the nowcasting system
of MeteoSwiss, and reach about 28 hours ahead. With them come the areas
where the precipitation falls as snow, as sleet or as freezing rain, and
the lightning strikes of the last hours.

MeteoSwiss neither documents nor licenses these files. They can change or
go away with any release of the website; when that happens the card falls
back to the integration's own extrapolation from the open radar frames.

Nothing is read here unless a radar card is on screen, and a frame that
was read is kept: the coming hour is read again when ten minutes old, the
hours after it when an hour old.

A frame holds its rain areas as contours: chain codes on half-cell
positions of the composite grid, one digit per vertex for the place along
the grid line."""

from __future__ import annotations

import asyncio
import json
import logging
import math
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, UTC
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import USER_AGENT
from .traffic import Account, transferred

_LOGGER = logging.getLogger(__name__)

WEB_BASE = "https://www.meteoschweiz.admin.ch"
VERSIONS_URL = f"{WEB_BASE}/product/output/versions.json"
MANIFEST_URL = WEB_BASE + "/product/output/precipitation/animation/version__{version}/en/animation.json"
LIGHTNING_URL = WEB_BASE + "/product/output/lightning/version__{version}/lightning.json"
_TIMEOUT = aiohttp.ClientTimeout(total=30, sock_connect=10)

# The frame grid in the files, in km (LV03-style): column 0 of the open
# composite lies at x = 255, row 0 at y = 480.
_X0, _Y0 = 255.0, 480.0

MAX_MINUTES = 24 * 60  # how far ahead the card may ask
NEAR_MINUTES = 60  # the coming hour is kept fresh
NEAR_AGE = timedelta(minutes=10)
FAR_AGE = timedelta(minutes=60)
MANIFEST_AGE = timedelta(minutes=5)
LIGHTNING_AGE = timedelta(minutes=5)
_PARALLEL = 4  # frames read at the same time
# A frame colour counts as a legend band when it is this close to it (the
# forecast frames carry the legend colours exactly; the masks do not).
_COLOUR_DISTANCE = 30.0
# Precipitation types: index in the type image.
TYPES = ("snow", "snowrain", "freezingrain")
TYPE_PALETTE = ((0, 0, 0), (235, 245, 255), (120, 230, 255), (255, 90, 200))
_MASKS = {"ffffff", "333e48"}


class WebRadarError(Exception):
    """The website's files could not be read or do not look as expected."""


# What reading a JSON file of another shape than expected raises.
_SHAPE_ERRORS = (KeyError, IndexError, TypeError, ValueError, AttributeError, OverflowError, OSError)


def steps(minutes: int) -> list[int]:
    """The lead times offered, in minutes: every five minutes for two hours,
    every ten up to six hours, every half hour after that."""
    out = list(range(5, min(minutes, 120) + 1, 5))
    out += list(range(130, min(minutes, 360) + 1, 10))
    out += list(range(390, min(minutes, MAX_MINUTES) + 1, 30))
    return out


def _rgb(colour: str) -> tuple[int, int, int] | None:
    colour = colour.lstrip("#")
    if len(colour) != 6:
        return None
    try:
        return int(colour[0:2], 16), int(colour[2:4], 16), int(colour[4:6], 16)
    except ValueError:
        return None


def legend_rates(legend: list[dict[str, Any]]) -> list[tuple[tuple[int, int, int], float]]:
    """(colour, rate in mm/h) of every legend band: the middle of the band,
    a little above the lower bound for the open top band."""
    out: list[tuple[tuple[int, int, int], float]] = []
    for band in legend:
        rgb = _rgb(str(band.get("color", "")))
        low = band.get("min")
        if rgb is None or not isinstance(low, (int, float)):
            continue
        high = band.get("max")
        out.append((rgb, (low + high) / 2 if isinstance(high, (int, float)) else low * 1.2))
    return out


def rate_of(colour: str, rates: list[tuple[tuple[int, int, int], float]]) -> float | None:
    """The rain rate an area colour stands for, None for a mask."""
    rgb = _rgb(colour)
    if rgb is None:
        return None
    best: tuple[float, float] | None = None
    for ref, rate in rates:
        dist = math.dist(rgb, ref)
        if best is None or dist < best[0]:
            best = (dist, rate)
    return best[1] if best and best[0] <= _COLOUR_DISTANCE else None


def contour(c: dict[str, Any], coords: dict[str, Any]) -> list[tuple[float, float]]:
    """The vertices of one chain-coded contour as (column, row) of the
    composite grid, pixel centres at .5."""
    i, j = int(c["i"]), int(c["j"])
    offsets, moves = str(c["o"]), str(c["d"])
    x_min, y_min = float(coords["x_min"]), float(coords["y_min"])
    sx = (float(coords["x_max"]) - x_min) / float(coords["x_count"])
    sy = (float(coords["y_max"]) - y_min) / float(coords["y_count"])
    out: list[tuple[float, float]] = []
    last = len(offsets) - 1
    for s, digit in enumerate(offsets):
        off = (ord(digit) - 48) / 10 + 0.05
        if i % 2 == 0:
            x = x_min + sx * (i / 2)
            y = y_min + sy * ((j - 1) / 2 + off)
        else:
            x = x_min + sx * ((i - 1) / 2 + off)
            y = y_min + sy * (j / 2)
        out.append((x - _X0, _Y0 - y))
        if s < last:
            i += ord(moves[2 * s]) - 77
            j += ord(moves[2 * s + 1]) - 77
    return out


def _near(c: dict[str, Any], coords: dict[str, Any], r0: int, c0: int, size: int) -> bool:
    """Whether a contour can reach the crop at all, from where it starts
    and how long it is (a step moves at most one cell)."""
    reach = len(str(c.get("o", ""))) + 2
    col = float(coords["x_min"]) + int(c["i"]) / 2 - _X0
    row = _Y0 - (float(coords["y_min"]) + int(c["j"]) / 2)
    return c0 - reach <= col <= c0 + size + reach and r0 - reach <= row <= r0 + size + reach


def fill(pixels: bytearray, frame: dict[str, Any], value_of: Callable[[str], int | None], r0: int, c0: int, size: int) -> None:
    """Paint the areas of a frame into the crop (`size` × `size` pixels from
    row `r0`, column `c0`). `value_of(colour)` gives the pixel value of an
    area, None to leave it out. Areas are painted in file order (weakest
    first); inside a shape the even-odd rule makes the holes."""
    coords = frame["coords"]
    for area in frame.get("areas", []):
        value = value_of(str(area.get("color", "")))
        if value is None:
            continue
        for shape in area.get("shapes", []):
            crossings: dict[int, list[float]] = defaultdict(list)
            for c in shape:
                if not _near(c, coords, r0, c0, size):
                    continue
                ring = contour(c, coords)
                x1, y1 = ring[-1]
                for x2, y2 in ring:
                    if y1 != y2:
                        low, high = (y1, y2) if y1 < y2 else (y2, y1)
                        # scan lines through the pixel centres: row + 0.5
                        first = max(math.ceil(low - 0.5), r0)
                        stop = min(math.ceil(high - 0.5), r0 + size)
                        for row in range(first, stop):
                            yc = row + 0.5
                            crossings[row].append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
                    x1, y1 = x2, y2
            for row, xs in crossings.items():
                xs.sort()
                base = (row - r0) * size
                for k in range(0, len(xs) - 1, 2):
                    a = max(math.ceil(xs[k] - 0.5), c0)
                    b = min(math.ceil(xs[k + 1] - 0.5), c0 + size)
                    if b > a:
                        pixels[base + a - c0:base + b - c0] = bytes([value]) * (b - a)


@dataclass
class WebFrame:
    ts: datetime
    read: datetime
    pixels: bytes  # rain-rate classes of the crop
    types: bytes | None = None  # precipitation type of the crop, None when not read


@dataclass
class _Manifest:
    read: datetime
    legend: list[tuple[tuple[int, int, int], float]]
    forecast: dict[datetime, dict[str, Any]] = field(default_factory=dict)


class WebRadar:
    """Reads the website's forecast frames and lightning for one crop."""

    def __init__(self, session: aiohttp.ClientSession, r0: int, c0: int, size: int, level_of: Callable[[float], int], account: Account | None = None) -> None:
        self._session = session
        self._r0, self._c0, self._size = r0, c0, size
        self._level_of = level_of  # rain rate (mm/h) -> class of the open radar's palette
        self._account = account
        self._manifest: _Manifest | None = None
        self._versions: dict[str, str] = {}
        self._frames: dict[datetime, WebFrame] = {}
        self._lightning: tuple[datetime, dict[datetime, list[tuple[float, float]]]] | None = None
        self.failed: str | None = None

    async def _json(self, url: str) -> Any:
        async with self._session.get(url, headers={"User-Agent": USER_AGENT}, timeout=_TIMEOUT) as resp:
            if resp.status != 200:
                raise WebRadarError(f"HTTP {resp.status} for {url}")
            raw = await resp.read()
            size = transferred(resp.headers, raw)
        if self._account is not None:
            self._account(1, size)
        try:
            return json.loads(raw)
        except ValueError as err:
            raise WebRadarError(f"no JSON at {url}") from err

    async def _read_manifest(self) -> _Manifest:
        now = dt_util.utcnow()
        if self._manifest is not None and now - self._manifest.read < MANIFEST_AGE:
            return self._manifest
        versions = await self._json(VERSIONS_URL)
        version = versions.get("precipitation/animation") if isinstance(versions, dict) else None
        if not version:
            raise WebRadarError("no animation version")
        self._versions = versions
        data = await self._json(MANIFEST_URL.format(version=version))
        # a file that parses but looks different (a picture that is no
        # mapping, a time that is none) is a file that could not be read
        try:
            pictures = data["map_images"][0]["pictures"]
            manifest = _Manifest(read=now, legend=legend_rates(data["legend"]))
            for pic in pictures:
                if pic.get("data_type") == "forecast" and str(pic.get("radar_url", "")).startswith("/product/output/inca/"):
                    manifest.forecast[datetime.fromtimestamp(int(pic["timestamp"]), UTC)] = pic
        except _SHAPE_ERRORS as err:
            raise WebRadarError("manifest not as expected") from err
        if not manifest.legend:
            raise WebRadarError("manifest without legend")
        self._manifest = manifest
        return manifest

    def _rate_frame(self, frame: dict[str, Any], legend: list[tuple[tuple[int, int, int], float]]) -> bytes:
        pixels = bytearray(self._size * self._size)

        def value_of(colour: str) -> int | None:
            rate = rate_of(colour, legend)
            return self._level_of(rate) if rate is not None else None

        fill(pixels, frame, value_of, self._r0, self._c0, self._size)
        return bytes(pixels)

    def _type_frame(self, frames: list[dict[str, Any] | None]) -> bytes:
        pixels = bytearray(self._size * self._size)
        for index, frame in enumerate(frames, start=1):
            if frame is not None:
                fill(pixels, frame, lambda colour: None if colour.lower() in _MASKS else index, self._r0, self._c0, self._size)  # noqa: B023
        return bytes(pixels)

    async def _read_frame(self, hass: HomeAssistant, ts: datetime, pic: dict[str, Any], legend: list[tuple[tuple[int, int, int], float]], with_types: bool) -> WebFrame:
        raw = await self._json(WEB_BASE + pic["radar_url"])
        pixels = await hass.async_add_executor_job(self._rate_frame, raw, legend)
        types: bytes | None = None
        if with_types:
            parts: list[dict[str, Any] | None] = []
            for name in TYPES:
                url = pic.get(f"{name}_url")
                try:
                    parts.append(await self._json(WEB_BASE + url) if url else None)
                except (aiohttp.ClientError, TimeoutError, WebRadarError):
                    parts.append(None)
            types = await hass.async_add_executor_job(self._type_frame, parts)
        return WebFrame(ts=ts, read=dt_util.utcnow(), pixels=pixels, types=types)

    async def async_forecast(self, hass: HomeAssistant, newest: datetime, minutes: int, with_types: bool) -> list[tuple[int, WebFrame]]:
        """(lead time in minutes, frame) after the newest measured frame."""
        try:
            manifest = await self._read_manifest()
        except (aiohttp.ClientError, TimeoutError, WebRadarError) as err:
            self.failed = str(err)
            _LOGGER.debug("Website radar manifest not read: %s", err)
            return []
        now = dt_util.utcnow()
        wanted: list[tuple[int, datetime, dict[str, Any]]] = []
        for lead in steps(min(minutes, MAX_MINUTES)):
            ts = newest + timedelta(minutes=lead)
            pic = manifest.forecast.get(ts)
            if pic is None:
                # further out the frames come every ten minutes, on the full
                # ten minutes: take the next one
                ts += timedelta(minutes=5)
                lead += 5
                pic = manifest.forecast.get(ts)
            if pic is not None:
                wanted.append((lead, ts, pic))
        gate = asyncio.Semaphore(_PARALLEL)

        async def one(lead: int, ts: datetime, pic: dict[str, Any]) -> tuple[int, WebFrame] | None:
            kept = self._frames.get(ts)
            age = NEAR_AGE if lead <= NEAR_MINUTES else FAR_AGE
            if kept is None or now - kept.read > age or (with_types and kept.types is None):
                try:
                    async with gate:
                        kept = await self._read_frame(hass, ts, pic, manifest.legend, with_types)
                except (aiohttp.ClientError, TimeoutError, WebRadarError, *_SHAPE_ERRORS) as err:
                    self.failed = str(err) or type(err).__name__
                    _LOGGER.debug("Website radar frame %s not read: %s", ts, err)
                    if kept is None:
                        return None
                else:
                    self._frames[ts] = kept
            return lead, kept

        out = [item for item in await asyncio.gather(*(one(*w) for w in wanted)) if item is not None]
        for ts in [t for t in self._frames if t < newest - timedelta(minutes=10)]:
            del self._frames[ts]
        if out:
            self.failed = None
        return out

    async def async_lightning(self, lv95: Callable[[float, float], tuple[float, float]]) -> dict[datetime, list[tuple[float, float]]]:
        """Strikes by five-minute bucket, as (column, row) of the crop."""
        now = dt_util.utcnow()
        if self._lightning is not None and now - self._lightning[0] < LIGHTNING_AGE:
            return self._lightning[1]
        try:
            if not self._versions.get("lightning"):
                versions = await self._json(VERSIONS_URL)
                if not isinstance(versions, dict):
                    raise WebRadarError("versions not as expected")
                self._versions = versions
            data = await self._json(LIGHTNING_URL.format(version=self._versions["lightning"]))
        except (aiohttp.ClientError, TimeoutError, WebRadarError, KeyError) as err:
            _LOGGER.debug("Website lightning not read: %s", err)
            return self._lightning[1] if self._lightning else {}
        out: dict[datetime, list[tuple[float, float]]] = {}
        for key, strikes in (data.items() if isinstance(data, dict) else ()):
            try:
                ts = datetime.fromtimestamp(int(key), UTC)
            except (ValueError, OSError, OverflowError):
                continue
            for strike in strikes if isinstance(strikes, list) else ():
                try:
                    e, n = lv95(float(strike[0]), float(strike[1]))
                except (ValueError, TypeError, IndexError):
                    continue
                col = e / 1000 - 2000 - _X0 - self._c0
                row = _Y0 - (n / 1000 - 1000) - self._r0
                if 0 <= col < self._size and 0 <= row < self._size:
                    out.setdefault(ts, []).append((round(col, 1), round(row, 1)))
        self._lightning = (now, out)
        return out
