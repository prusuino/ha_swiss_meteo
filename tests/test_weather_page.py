"""The weather page and the reading of the rain curve, run with node."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

CARD = Path(__file__).parent.parent / "custom_components" / "swiss_meteo" / "frontend" / "swiss-meteo-card.js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

HEAD = """
const cards = {};
globalThis.HTMLElement = class { attachShadow() { this.shadowRoot = {}; } };
globalThis.customElements = { define: (name, cls) => { cards[name] = cls; }, get: () => undefined };
globalThis.document = { hidden: false };
globalThis.window = globalThis;
const source = require("fs").readFileSync(process.argv[1], "utf8");
"""

PAGE = HEAD + """
(0, eval)(source);
const e = (entity_id, unique_id, more) => ({ entity_id, unique_id, platform: "swiss_meteo", config_entry_id: unique_id.split("_")[0], ...more });
const run = async (entities, config) => cards["ll-strategy-dashboard-swiss-meteo"].generate(config, {
  language: "de", states: { "weather.home": { attributes: { point_name: "Zürich" } } },
  callWS: async () => { if (!entities) throw new Error("no"); return entities; } });
(async () => {
  const full = [e("weather.home", "A_weather"), e("sensor.renamed", "A_radar_rain_eta"), e("sensor.m", "A_month_temperature")];
  const out = [await run(full, { theme: "glass" }), await run([e("weather.b", "B_weather"), e("sensor.off", "B_radar_rain_eta", { disabled_by: "user" })]), await run([]), await run(null)];
  console.log(JSON.stringify({ out, offered: window.customStrategies }));
})();
"""

CURVE = HEAD + """
(0, eval)(source + "; globalThis.read = rnReading; globalThis.height = rnHeight;");
const now = 1e12, steps = (rates) => rates.map((rate, i) => ({ t: now - 300000 + i * 300000, rate }));
const say = (rates) => { const r = read(steps(rates), now); return [r.key, r.n ?? null, r.until ? (r.until - now) / 60000 : null]; };
console.log(JSON.stringify([say([0, 0, 0]), say([1, 1, 1, 0, 0]), say([1, 1, 1]), say([0, 0, 0, 1, 1, 0]), say([0, 0, 1, 1]), say([]), say([1, 0, 0]), [height(0), height(0.1) > 0, height(2) > 0.33, height(500)]]));
"""


def node(script: str):
    result = subprocess.run([NODE, "-e", script, str(CARD)], capture_output=True, text=True, encoding="utf-8", check=True, timeout=60)
    return json.loads(result.stdout.splitlines()[-1])


def test_the_page_holds_what_is_set_up() -> None:
    answer = node(PAGE)
    assert [s["type"] for s in answer["offered"]] == ["swiss-meteo"]
    full, bare, empty, failed = answer["out"]

    def types(page):
        return [card["type"].removeprefix("custom:swiss-meteo-") for section in page["views"][0]["sections"] for card in section["cards"]]

    assert types(full) == ["card", "rain-card", "daily-card", "radar-card", "sun-card", "switzerland-card", "climate-card"]
    assert full["views"][0]["title"] == "Zürich"
    assert {card["theme"] for section in full["views"][0]["sections"] for card in section["cards"]} == {"glass"}
    assert types(bare) == ["card", "daily-card", "sun-card", "switzerland-card"]
    assert "noch nicht eingerichtet" in empty["views"][0]["cards"][0]["content"]
    assert "no" in failed["views"][0]["cards"][0]["content"]


def test_what_the_curve_says() -> None:
    assert node(CURVE) == [
        ["dry", None, None],
        ["ends", 10, None],
        ["stays", None, None],
        ["begins_ends", 10, 20],
        ["begins", 5, None],
        ["none", None, None],
        ["dry", None, None],  # the rain of the image has passed since
        [0, True, True, 1],
    ]
