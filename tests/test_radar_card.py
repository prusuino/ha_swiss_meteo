"""The radar card in the browser: run with node, where there is one."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

CARD = Path(__file__).parent.parent / "custom_components" / "swiss_meteo" / "frontend" / "swiss-meteo-card.js"
NODE = shutil.which("node")

# The card is left while its frames are being read, and opened again later.
SCRIPT = """
const cards = {};
globalThis.HTMLElement = class { attachShadow() { this.shadowRoot = {}; } };
globalThis.customElements = { define: (name, cls) => { cards[name] = cls; }, get: () => undefined };
globalThis.document = { hidden: false };
globalThis.window = globalThis;
globalThis.Image = class {};
let timers = 0;
globalThis.setInterval = () => { timers += 1; return timers; };
globalThis.clearInterval = () => {};
(0, eval)(require("fs").readFileSync(process.argv[1], "utf8"));
const card = new cards["swiss-meteo-radar-card"]();
card._render = card._loadBasemap = card._draw = () => {};
card._config = { entity: "weather.x", forecast_minutes: 0 };
let answer;
card._hass = { callWS: () => new Promise((resolve) => { answer = resolve; }) };
const frame = (ts) => ({ kind: "past", ts, png: "" });
(async () => {
  card.isConnected = true;
  const loading = card._load();
  card.isConnected = false;
  card.disconnectedCallback();
  answer({ newest: "2026-11-08T10:25:00Z", frames: [frame("2026-11-08T10:20:00Z"), frame("2026-11-08T10:25:00Z")] });
  await loading;
  if (card._error) throw new Error(card._error);
  const left = timers;
  card.isConnected = true;
  card.connectedCallback();
  console.log(left + " " + timers);
})();
"""


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_card_that_was_left_starts_no_loop() -> None:
    result = subprocess.run([NODE, "-e", SCRIPT, str(CARD)], capture_output=True, text=True, check=True, timeout=60)
    assert result.stdout.splitlines()[-1] == "0 1"


# The card is stopped at another moment, reads new frames, and comes back to now.
NOW_SCRIPT = """
const cards = {};
globalThis.HTMLElement = class { attachShadow() { this.shadowRoot = {}; } };
globalThis.customElements = { define: (name, cls) => { cards[name] = cls; }, get: () => undefined };
globalThis.document = { hidden: false };
globalThis.window = globalThis;
globalThis.Image = class {};
let waiting = null, waits = 0;
globalThis.setTimeout = (run, ms) => { waiting = { run, ms, id: ++waits }; return waits; };
globalThis.clearTimeout = (id) => { if (waiting && waiting.id === id) waiting = null; };
globalThis.setInterval = () => 1;
globalThis.clearInterval = () => {};
(0, eval)(require("fs").readFileSync(process.argv[1], "utf8"));
const card = new cards["swiss-meteo-radar-card"]();
card._render = card._loadBasemap = card._draw = () => {};
card._config = { entity: "weather.x", forecast_minutes: 60 };
card.isConnected = true;
const at = (m) => `2026-11-08T10:${m}:00Z`;
let minutes = ["15", "20", "25"], ahead = ["30", "35"];
card._hass = { callWS: async () => ({
  newest: at(minutes[minutes.length - 1]),
  frames: [...minutes.map((m) => ({ kind: "past", ts: at(m), png: "" })), ...ahead.map((m, i) => ({ kind: "forecast", ts: at(m), offset_min: 5 * (i + 1), png: "" }))],
}) };
const out = [];
const say = () => out.push(card._frames[card._idx].ts.slice(14, 16) + (card._playing ? " runs" : " stops") + (waiting ? " " + waiting.ms / 60000 : ""));
const move = (i) => { card._idx = i; card._playing = false; card._stopLoop(); card._stopped(); };
(async () => {
  await card._load(); say();
  move(0); say();
  minutes = ["15", "20", "25", "30"]; ahead = ["35"];
  await card._load(); say();
  waiting.run(); say();
  minutes = ["20", "25", "30", "35"]; ahead = ["40"];
  await card._load(); say();
  move(4); say();
  minutes = ["25", "30", "35", "40"]; ahead = ["45"];
  await card._load(); say();
  move(0); card.disconnectedCallback(); say();
  console.log(out.join(","));
})();
"""


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_stopped_card_keeps_its_moment_and_returns_to_now() -> None:
    result = subprocess.run([NODE, "-e", NOW_SCRIPT, str(CARD)], capture_output=True, text=True, check=True, timeout=60)
    assert result.stdout.splitlines()[-1].split(",") == [
        "25 runs",
        "15 stops 5",  # the slider was moved
        "15 stops 5",  # new frames do not move it
        "30 stops",  # after five minutes
        "35 stops",  # and it goes along with the newest measurement
        "40 stops 5",  # a forecast frame ...
        "40 stops",  # ... that has become the latest measurement
        "40 stops",  # left at another moment: opened again at now
    ]


def test_the_card_names_the_version_of_the_integration() -> None:
    manifest = json.loads((CARD.parent.parent / "manifest.json").read_text(encoding="utf-8"))
    assert f'const CARD_VERSION = "{manifest["version"]}";' in CARD.read_text(encoding="utf-8")
