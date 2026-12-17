# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""A push on the plant with the slack belt: what the motor is told, what it does, what the wheel behind the belt does.

    python firmware/tests/model/belt_trace.py OUT.json

One run in full, and the main figures of 20 runs that differ only in their noise. Runs the firmware of the tree it lies in. scripts/figures.py calls it here and in a copy of the state before the belt was handled.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

import fwcore
import scenario
import world as worlds

START, PUSH, END = 6.0, 14.0, 24.0
SHOWN, RUNS = 4, 20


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


def trace(firmware: fwcore.Firmware, seed: int) -> dict:
    scn = {"title": "", "duration_s": END, "robot": {}, "actions": [
        {"at": START, "do": "start"}, {"at": START, "do": "hold", "value": False},
        {"at": PUSH, "do": "push", "pitch": 300, "seconds": 0.1}]}
    rec = scenario.play(firmware, scn, None, params=worlds.parameters(0, belt=True), world=Watched, seed=seed)
    motor, wheel, lean, rate = (list(x) for x in zip(*Watched.last.seen))
    return {"t": rec.t, "command": [-c[2] for c in rec.cmd], "motor": motor, "wheel": wheel, "lean": lean, "rate": rate,
            "stood": [end for _, end, _ in rec.runs()] == [None]}


def facts(run: dict) -> dict:
    hit = [0.0] + [abs(b - a) for a, b in zip(run["rate"], run["rate"][1:])]  # what the body gets within one tick, deg/s
    calm = [k for k, t in enumerate(run["t"]) if PUSH - 4 <= t < PUSH]
    after = [k for k, t in enumerate(run["t"]) if PUSH <= t < PUSH + 3]
    return {"stood": run["stood"], "hardest_hit_standing": max(hit[k] for k in calm), "hardest_hit_after_the_push": max(hit[k] for k in after),
            "hits_over_3_a_second_standing": sum(hit[k] > 3 for k in calm) / 4, "sway": statistics.pstdev(run["lean"][k] for k in calm),
            "lean_after_the_push": max(abs(run["lean"][k]) for k in after)}


if __name__ == "__main__":
    firmware = fwcore.Firmware(fwcore.build())
    runs = [trace(firmware, seed) for seed in range(RUNS)]
    every = [facts(run) for run in runs]
    middle = {name: round(statistics.median(f[name] for f in every), 2) for name in every[0] if name != "stood"}
    worst = {name: round(max(f[name] for f in every), 2) for name in middle}
    out = {**runs[SHOWN], "facts": {"runs": RUNS, "stood": sum(f["stood"] for f in every), "median": middle, "worst": worst,
                                    "shown": {k: round(v, 2) for k, v in every[SHOWN].items()}}}
    Path(sys.argv[1]).write_text(json.dumps(out) + "\n", encoding="utf-8", newline="\n")
