# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Is the robot in the browser the robot of the firmware's own tests? One run, played by firmware/tests/model/scenario.py and again by robot.wasm with the
same random numbers and the same bytes: every step must agree. Then robot.js alone: does it stand, drive, turn and take a push (check.mjs)?

    python web/build.py && python web/check.py

Only on Windows, with zig: there both sides have the same sin, cos and exp to the last digit. With another maths library (glibc) one rounding step, 2e-16, is enough
for another run after nine seconds: the same stops, the heading up to 9 degrees off. That is the robot's nature and no fault, but it cannot be compared step by step.
Elsewhere: node web/check.mjs --alone.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
WEB = Path(__file__).resolve().parent
sys.path[:0] = [str(WEB.parent / "firmware" / "tests" / "model"), str(WEB.parent / "firmware" / "scripts")]
import fwcore
import scenario

SEED = 7
RUN = {"title": "Stand, forward, back, turn, a push", "duration_s": 60, "robot": {"variant": 0, "seed": SEED}, "actions": [
    {"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False}, {"at": 12.0, "do": "drive", "angle": 270, "for": 1.0},
    {"at": 18.0, "do": "drive", "angle": 90, "for": 1.0}, {"at": 26.0, "do": "turn", "deg": 90}, {"at": 52.0, "do": "push", "roll": 60, "pitch": 40, "seconds": 0.1}]}


class Listening(fwcore.Firmware):
    """Writes down what the firmware was sent."""

    def __init__(self, library: Path):
        super().__init__(library)
        self.heard: list[str] = []

    def tick(self, inputs, rx, temperature=0):
        self.heard.append(rx.hex())
        return super().tick(inputs, rx, temperature)


def noise(steps: int) -> np.ndarray:
    """The random numbers as world.World draws them: 9 for the reset, then 12 for each step."""
    body, accelerometer = np.random.default_rng(SEED), np.random.default_rng(SEED + 1000)
    body.standard_normal(6)
    first = np.concatenate([body.standard_normal(6), accelerometer.standard_normal(3), np.zeros(3)])
    rows = [first[None, :]]
    while sum(len(r) for r in rows) < steps + 1:
        rows.append(np.concatenate([body.standard_normal((scenario.worlds.NOISE_CHUNK, 9)), accelerometer.standard_normal((scenario.worlds.NOISE_CHUNK, 3))], axis=1))
    return np.concatenate(rows)[:steps + 1]


def main() -> int:
    if os.name != "nt":
        sys.exit("Only on Windows (see the top of this file). Here: node web/check.mjs --alone")
    os.environ["CC"] = f'"{Path(sys.executable).as_posix()}" -m ziglang cc'
    firmware = Listening(fwcore.build(WEB / "build" / "model"))
    record = scenario.play(firmware, RUN, stop_after_run=None)
    (WEB / "build" / "noise.bin").write_bytes(noise(len(record.t)).astype("<f8").tobytes())
    actions = [[round(a["at"] / scenario.DT), a] for a in RUN["actions"] if a["do"] in ("hold", "push")]
    (WEB / "build" / "reference.json").write_text(json.dumps({
        "rx": firmware.heard, "truth": record.truth, "enable": record.enable, "cmd": record.cmd, "actions": actions}), encoding="utf-8")
    return subprocess.run(["node", str(WEB / "check.mjs")], check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
