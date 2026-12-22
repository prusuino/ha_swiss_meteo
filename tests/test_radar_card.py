"""The radar card in the browser: run with node, where there is one."""
from __future__ import annotations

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
