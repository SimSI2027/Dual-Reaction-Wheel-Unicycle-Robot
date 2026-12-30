# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Is the robot in the browser the robot of the firmware's own tests? One run with each version of the firmware, played by firmware/tests/model/scenario.py and
again by that version's .wasm with the same random numbers and the same bytes: every step must agree. The page's measures (site/measures.js) of that run must be
those of firmware/scripts/smoothness.py. Then robot.js alone: does it stand, drive, turn and take a push (check.mjs)?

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
import build
import fwcore
import scenario
import smoothness
import versions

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
    bad = 0
    for one in json.loads((WEB / "dist" / "versions.json").read_text(encoding="utf-8")):
        bad += compare(one["file"], fwcore.build(WEB / "build" / "model") if one["file"] == "robot.wasm" else versions.library(one["id"]), one["id"])
    return subprocess.run(["node", str(WEB / "check.mjs"), "--alone"], check=False).returncode or bad


def same_measures() -> bool:
    """What measures.js made of the simulated body's motion, against smoothness.py's functions on the same numbers."""
    told = json.loads((WEB / "build" / "measures.json").read_text(encoding="utf-8"))
    whole = {"fs": 200.0, **{k: np.array(v) for k, v in told["steps"].items()}}
    whole["t"] = np.arange(len(whole["yaw"])) / 200
    whole["a"] = whole["b"] = np.zeros(len(whole["t"]))
    apart = []
    for name, (a, over, end) in told["moves"].items():
        d = {k: v if k == "fs" else v[:end] for k, v in whole.items()}  # the page measures the moment a move is over
        if name == "turn":
            mine = smoothness.turn_of(d, a / 200, over / 200, end / 200, 90)
        elif name == "drive":
            mine = smoothness.drive_of(d, a / 200, over / 200)
        else:
            mine = smoothness.stand_of(d, a / 200, end / 200)
        apart += [abs(mine[k] - v) / max(abs(v), 0.1) for k, v in told[name].items()]
    good = "drive" in told["moves"] and max(apart) < 0.02
    print(f"{'ok  ' if good else 'FAIL'} the page's measures of {', '.join(told['moves'])} are those of smoothness.py, within {100 * max(apart, default=1):.2f} %")
    return good


def compare(wasm: str, library: Path, version: str) -> int:
    print(f"--- {version}", flush=True)
    firmware = Listening(library)
    import motion  # the page's robot is the middle of the simulated flight robots: the same tyre, the same wheels
    import world
    mine, bench = build.robot()["side"], world.parameters(0)["side"]["patch"]
    has = [mine["kz"], mine["patch_rocks"], mine["kyv_most"], *(round(mine["patch"][i] / bench[i], 6) for i in range(4)), mine["patch_slides"]]
    if has != [motion.KZ, motion.ROCKS, motion.TWIST_MOST, motion.FLOOR, motion.REACH, motion.COUNTS, motion.VISCOUS, motion.SLIDES]:
        raise SystemExit(f"the page's robot is not motion.py's flight robot: {has}")
    # 3.4.0 (F25): the page tells its robot the old law's set after switch-on (sim.c, switch_on), and so does this flight; the versions before had it by themselves.
    if tuple(map(int, version.split("."))) >= (3, 4, 0):
        os.environ["FW_FIRST_HOLD"] = "1"
    else:
        os.environ.pop("FW_FIRST_HOLD", None)
    record = scenario.play(firmware, RUN, stop_after_run=None, params=build.robot())  # the page's robot
    (WEB / "build" / "noise.bin").write_bytes(noise(len(record.t)).astype("<f8").tobytes())
    actions = [[round(a["at"] / scenario.DT), a] for a in RUN["actions"] if a["do"] in ("hold", "push")]
    (WEB / "build" / "reference.json").write_text(json.dumps({
        "rx": firmware.heard, "truth": record.truth, "enable": record.enable, "cmd": record.cmd, "actions": actions}), encoding="utf-8")
    code = subprocess.run(["node", str(WEB / "check.mjs"), wasm], check=False).returncode
    return int(code != 0 or not same_measures())


if __name__ == "__main__":
    sys.exit(main())
