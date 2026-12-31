# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""3.6.0 (F27, CT-56): real walls under set 7 (and, from 3.7.0 on, under set 8), with flight 10's numbers. SIMULATED; nothing here talks to a robot.

    python algorithm/live/walls.py [robots] [--set 7|8] [--build model-walls]

The firmware's own C code drives simulated robots into a soft wall (a cushion at the body's front) and into a hard edge that stops the wheel alone, 0.3, 0.6 and 1.0 m
ahead, under the driving laws 3 (full speed) and 1. For each case: how many hit it, in how many "a wall" was said after the touch and how soon, how many fell (the
firmware's stop for the lean), how many were ended by another stop of the robot's own, and how often "a wall" was said before anything was touched.
CT-56 changed the rule that says "a wall"; these counts were the same before and after it, row for row (F27-LOG, part 2).
"""
from __future__ import annotations

import argparse
import multiprocessing
import os
import sys
from pathlib import Path

import numpy as np

os.environ.setdefault("MODEL_BELT", "tight")
os.environ.setdefault("MODEL_CONE", "23")
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "algorithm"), str(ROOT / "algorithm" / "live"), str(ROOT / "firmware" / "scripts"), str(ROOT / "firmware" / "tests" / "model")]

import day  # noqa: E402
import delay_budget  # noqa: E402
import delay_proof  # noqa: E402
import fly  # noqa: E402
import monte_carlo  # noqa: E402
import robot_world as nw  # noqa: E402
from monte_carlo import fwcore, scenario  # noqa: E402

GO, DT = fly.GO, 0.005
def cases(hold):
    return [(name, ahead, soft, steps) for name, steps in (("law 3, full speed", [*day.begin(1, 3, hold), day.roll(40, 5.0), {"stand": 3}]), ("law 1, 83 cm", [*day.begin(1, 1, hold), {"dist": 16}, {"stand": 3}]))
            for ahead in (0.3, 0.6, 1.0) for soft in (None, 3000.0)]
CASES = cases(7)
def init(lib, hold=7):
    CASES[:] = cases(hold)
    delay_proof.prepare(lib, monte_carlo.SLACK)
def one(task):
    case, number = task
    name, ahead, soft, steps = CASES[case]
    m = nw.model
    p = nw.robot(number, 0.2, m.with_play(m.load("params-flight10.json")))
    actions = [{"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False}, {"at": GO + 1.0, "do": "pattern", "steps": steps}, {"at": GO + 3.0, "do": "wall", "ahead": ahead, "soft": soft}]
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": name, "duration_s": GO + 22, "robot": {}, "actions": actions}, stop_after_run=1.0, params=p, world=nw.World,
                        roll=p["place"]["roll_balance"] + p["start"][0], pitch=p["place"]["pitch_balance"] + p["start"][1], delay_ticks=delay_budget.budget()["expected_us"] / 1000 / 5, seed=number)
    hits = rec.notes.get("wall_hits", []); felt = [t for t, n, _, _ in rec.told if n == 2]; runs = rec.runs()
    fell = bool(runs and runs[0][1] is not None and runs[0][2] == 1)      # the firmware's own stop for the lean, in the run
    return {"case": case, "hit": bool(hits), "felt": bool(hits and any(t >= hits[0] - 0.05 for t in felt)), "after": (min(t for t in felt if t >= hits[0] - 0.05) - hits[0]) if hits and any(t >= hits[0] - 0.05 for t in felt) else None,
            "early": bool(felt and (not hits or felt[0] < hits[0] - 0.05)), "fell": fell, "reason": runs[0][2] if runs and runs[0][1] is not None else 0, "again": max(0, len(hits) - 1)}
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", type=int, nargs="?", default=16)
    ap.add_argument("--build", default="model-walls", help="the folder under firmware/build for this build")
    ap.add_argument("--set", type=int, default=7, help="the hold's set: 7 (3.6.0) or 8 (3.7.0, which leans)")
    ap.add_argument("--define", action="append", default=[], help="a define for the build, for a trial")
    args = ap.parse_args()
    lib, n = str(fwcore.build(fwcore.FW / "build" / args.build, *args.define)), args.robots
    CASES[:] = cases(args.set)
    with multiprocessing.Pool(initializer=init, initargs=(lib, args.set)) as pool:
        rows = pool.map(one, [(c, 7001 + k) for c in range(len(CASES)) for k in range(n)])
    tot = {"hit": 0, "felt": 0, "fell": 0, "early": 0, "n": 0}
    for c, (name, ahead, soft, _) in enumerate(CASES):
        r = [x for x in rows if x["case"] == c]; h = [x for x in r if x["hit"]]; a = [x["after"] for x in h if x["after"] is not None]
        print(f"{name:18s} wall {ahead:.1f} m {'a hard edge' if soft is None else 'a soft wall'}: hit {len(h):2d} of {len(r)}, felt {sum(x['felt'] for x in h):2d}, after {np.median(a) if a else float('nan'):.2f} s (most {max(a) if a else float('nan'):.2f}); "
              f"fell {sum(x['fell'] for x in r):2d}; stopped otherwise {sum(1 for x in r if x['reason'] not in (0, 1)):2d} {sorted(set(x['reason'] for x in r if x['reason'] not in (0, 1)))}; a wall said before the hit {sum(x['early'] for x in r)}; hit again {sum(x['again'] for x in r)}")
        tot["hit"] += len(h); tot["felt"] += sum(x["felt"] for x in h); tot["fell"] += sum(x["fell"] for x in r); tot["early"] += sum(x["early"] for x in r); tot["n"] += len(r)
    print(f"SIMULATED, {tot['n']} runs: hit {tot['hit']}, 'a wall' said after the touch in {tot['felt']}, fell {tot['fell']}, 'a wall' said before a touch {tot['early']}")
