# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""One simulated run on the plant with the slack belt: what the motor is told, what it does, what the wheel behind the belt does.

    python firmware/tests/model/belt_trace.py OUT.json

Runs the firmware of the tree it lies in. scripts/figures.py calls it here and in a copy of the state before the belt was handled.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import fwcore
import scenario
import world as worlds

START, PUSH, END = 6.0, 14.0, 24.0


class Watched(worlds.Reference):
    """The Python plant; keeps what no sensor sees."""

    def __init__(self, *args, **more):
        self.seen: list[tuple[float, float, float, float]] = []
        super().__init__(*args, **more)
        Watched.last = self

    def step(self, *what) -> None:
        super().step(*what)
        p = self.plant.p
        self.seen.append((p["v"], p["vm"], p["th"], p["om"]))


def trace() -> dict:
    scn = {"title": "", "duration_s": END, "robot": {}, "actions": [
        {"at": START, "do": "start"}, {"at": START, "do": "hold", "value": False},
        {"at": PUSH, "do": "push", "pitch": 300, "seconds": 0.1}]}
    rec = scenario.play(fwcore.Firmware(fwcore.build()), scn, None, params=worlds.parameters(0, belt=True), world=Watched, seed=4)
    motor, wheel, lean, rate = (list(x) for x in zip(*Watched.last.seen))
    return {"t": rec.t, "command": [-c[2] for c in rec.cmd], "motor": motor, "wheel": wheel, "lean": lean, "rate": rate,
            "stood": [end for _, end, _ in rec.runs()] == [None]}


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(trace()) + "\n", encoding="utf-8", newline="\n")
