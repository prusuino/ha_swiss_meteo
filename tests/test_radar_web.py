"""The reader of the MeteoSwiss website's radar forecast: contours, filling,
legend, and that nothing of it runs unless the entry asks for it."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest

from homeassistant.core import HomeAssistant

from custom_components.swiss_meteo.const import CONF_RADAR_WEB
from custom_components.swiss_meteo.radar_web import LIGHTNING_URL, MANIFEST_URL, VERSIONS_URL, WEB_BASE, WebRadar, contour, fill, legend_rates, rate_of, steps

from .fakes import FakeSession
from .feeds import setup_everything

# A grid with one cell per unit: column = i / 2, row = 640 - j / 2.
COORDS = {"system": "LV95", "x_min": 255.0, "x_max": 965.0, "x_count": 710, "y_min": -160.0, "y_max": 480.0, "y_count": 640}
LEGEND = [
    {"min": 60, "color": "#AF00DD"},
    {"min": 2, "color": "#058C2D", "max": 4},
    {"min": 1, "color": "#0001FC", "max": 2},
    {"min": 0, "color": "#9A7E95", "max": 1},
]


def diamond(half: int, digit: str = "4") -> dict[str, Any]:
    """A diamond around column 20, row 620, `half` cells to each corner, as
    a chain-coded contour (four vertices, three moves)."""
    start = (40 - 2 * half, 41)
    corners = [start, (41, 40 + 2 * half), (40 + 2 * half, 41), (41, 40 - 2 * half)]
    moves = "".join(chr(77 + b[0] - a[0]) + chr(77 + b[1] - a[1]) for a, b in zip(corners, corners[1:], strict=False))
    return {"i": start[0], "j": start[1], "d": moves, "o": digit * 4, "l": 0}


def test_contour_follows_the_chain_code() -> None:
    ring = contour(diamond(10), COORDS)
    assert len(ring) == 4
    # an even i lies on a column, the digit moves it along the row axis
    assert ring[0] == pytest.approx((10.0, 619.55))
    # an odd i lies on a row, the digit moves it along the column axis
    assert ring[1] == pytest.approx((20.45, 610.0))
    assert ring[2] == pytest.approx((30.0, 619.55))
    assert ring[3] == pytest.approx((20.45, 630.0))


def test_fill_paints_pixel_centres_and_leaves_holes() -> None:
    size = 40
    frame = {"coords": COORDS, "areas": [{"color": "0001fc", "shapes": [[diamond(10), diamond(3)]]}]}
    pixels = bytearray(size * size)
    fill(pixels, frame, lambda colour: 3, 600, 0, size)
    at = lambda row, col: pixels[(row - 600) * size + col]  # noqa: E731
    assert at(619, 14) == 3  # inside the outer ring
    assert at(619, 20) == 0  # inside the hole
    assert at(601, 1) == 0  # outside
    # about the area of the diamond without its hole: 200 - 18 cells
    assert 160 <= pixels.count(3) <= 200


def test_fill_leaves_out_what_has_no_value_and_keeps_to_the_crop() -> None:
    size = 12
    frame = {"coords": COORDS, "areas": [{"color": "ffffff", "shapes": [[diamond(10)]]}, {"color": "0001fc", "shapes": [[diamond(10)]]}]}
    pixels = bytearray(size * size)
    # the crop cuts the diamond: only its part inside is painted, nothing wraps
    fill(pixels, frame, lambda colour: None if colour == "ffffff" else 2, 614, 14, size)
    assert pixels[6 * size + 6] == 2  # the middle of the crop lies in the diamond
    assert pixels[0] == 0  # its corner does not
    assert 100 <= pixels.count(2) < size * size
    far = bytearray(size * size)
    fill(far, frame, lambda colour: 2, 100, 400, size)
    assert set(far) == {0}


def test_legend_gives_the_rate_of_an_area_colour() -> None:
    rates = legend_rates(LEGEND)
    assert rate_of("9a7e95", rates) == 0.5
    assert rate_of("#0001FC", rates) == 1.5
    assert rate_of("058c2d", rates) == 3.0
    assert rate_of("af00dd", rates) == 72.0
    # the masks of a frame are no rain
    assert rate_of("ffffff", rates) is None
    assert rate_of("333e48", rates) is None
    assert rate_of("nonsense", rates) is None


def test_steps_thin_out_with_the_lead_time() -> None:
    assert steps(60) == list(range(5, 61, 5))
    day = steps(24 * 60)
    assert day[:3] == [5, 10, 15]
    assert 130 in day and 125 not in day
    assert 390 in day and 370 not in day
    assert day[-1] == 1440
    assert len(day) == 84
    assert steps(0) == []


async def test_website_forecast_is_off_by_default(hass: HomeAssistant, setup_integration) -> None:
    entry = await setup_integration(radar=True)
    assert entry.data.get(CONF_RADAR_WEB, False) is False
    assert entry.runtime_data.radar is not None
    assert entry.runtime_data.radar.web is None
    result = await entry.runtime_data.radar.async_frames_for_card(forecast_minutes=1440, types=True, lightning=True)
    assert result["source"] == "open_data"
    assert result["website"] is False


async def test_how_far_the_card_wants_the_website_forecast(hass: HomeAssistant, setup_integration, monkeypatch) -> None:
    """No figure means an hour; 0 means no forecast, and then none is read."""
    entry = await setup_everything(hass, setup_integration)
    radar = entry.runtime_data.radar
    asked: list[int] = []

    async def forecast(_hass, _newest, minutes, _types):
        asked.append(minutes)
        return []

    radar.web = SimpleNamespace(async_forecast=forecast)
    await radar.async_frames_for_card()
    await radar.async_frames_for_card(forecast_minutes=30)
    await radar.async_frames_for_card(forecast_minutes=0)
    assert asked == [60, 30]


# --- files of the website that parse but look different ------------------------

NEWEST = datetime(2026, 11, 8, 10, 0, tzinfo=UTC)
VERSIONS = {"precipitation/animation": "v1", "lightning": "v2"}
FRAME_URL = "/product/output/inca/frame_1.json"
FRAME = {"coords": COORDS, "areas": [{"color": "#058C2D", "shapes": [[diamond(3)]]}]}


def picture(minutes: int = 5, **changes: Any) -> dict[str, Any]:
    stamp = int((NEWEST + timedelta(minutes=minutes)).timestamp())
    return {"data_type": "forecast", "radar_url": FRAME_URL, "timestamp": stamp, **changes}


def website(manifest: Any, versions: Any = VERSIONS, frame: Any = FRAME, lightning: Any = None) -> WebRadar:
    routes = {
        VERSIONS_URL: json.dumps(versions).encode(),
        MANIFEST_URL.format(version="v1"): json.dumps(manifest).encode(),
        WEB_BASE + FRAME_URL: json.dumps(frame).encode(),
        LIGHTNING_URL.format(version="v2"): json.dumps(lightning).encode(),
    }
    return WebRadar(FakeSession(routes), 600, 0, 40, lambda rate: 3)


async def test_website_forecast_as_expected(hass: HomeAssistant) -> None:
    web = website({"legend": LEGEND, "map_images": [{"pictures": [picture(), picture(10, data_type="measurement")]}]})
    frames = await web.async_forecast(hass, NEWEST, 60, False)
    assert [(lead, frame.ts) for lead, frame in frames] == [(5, NEWEST + timedelta(minutes=5))]
    assert any(frames[0][1].pixels) and web.failed is None


@pytest.mark.parametrize(
    "manifest",
    [
        {"legend": LEGEND, "map_images": [{"pictures": ["a picture"]}]},
        {"legend": LEGEND, "map_images": [{"pictures": [picture(timestamp=None)]}]},
        {"legend": LEGEND, "map_images": [{"pictures": [picture(timestamp="soon")]}]},
        {"legend": LEGEND, "map_images": [{"pictures": [{"data_type": "forecast", "radar_url": FRAME_URL}]}]},
        {"legend": LEGEND, "map_images": [{"pictures": [picture(timestamp=10**30)]}]},
        {"legend": LEGEND, "map_images": [{"pictures": 5}]},
        {"legend": ["a band"], "map_images": [{"pictures": [picture()]}]},
        {"legend": "none", "map_images": [{"pictures": [picture()]}]},
        {"legend": LEGEND, "map_images": {"pictures": [picture()]}},
        ["not", "a", "manifest"],
    ],
)
async def test_a_manifest_of_another_shape_leaves_the_estimate(hass: HomeAssistant, manifest: Any) -> None:
    web = website(manifest)
    assert await web.async_forecast(hass, NEWEST, 60, False) == []
    assert web.failed == "manifest not as expected"


@pytest.mark.parametrize("frame", [{"coords": COORDS, "areas": ["an area"]}, {"coords": COORDS, "areas": [{"color": "#058C2D", "shapes": [["a contour"]]}]}, ["a frame"]])
async def test_a_frame_of_another_shape_is_left_out(hass: HomeAssistant, frame: Any) -> None:
    web = website({"legend": LEGEND, "map_images": [{"pictures": [picture()]}]}, frame=frame)
    assert await web.async_forecast(hass, NEWEST, 60, False) == []
    assert web.failed


@pytest.mark.parametrize("versions", [["v1"], "v1", {"precipitation/animation": "v1"}])
async def test_versions_of_another_shape_give_no_lightning(versions: Any) -> None:
    web = website({}, versions=versions, lightning={})
    assert await web.async_lightning(lambda e, n: (e, n)) == {}
    assert await web.async_lightning(lambda e, n: (e, n)) == {}  # and the next time


async def test_lightning_with_entries_of_another_shape() -> None:
    stamp = str(int(NEWEST.timestamp()))
    # the corner of the crop: column 0, row 600 of the composite
    strikes = {stamp: [[2_255_500.0, 879_500.0], "a strike", [None, 1]], "never": [[1, 2]], str(10**30): [[1, 2]], "5": 7}
    web = website({}, lightning=strikes)
    assert await web.async_lightning(lambda e, n: (e, n)) == {NEWEST: [(0.5, 0.5)]}
