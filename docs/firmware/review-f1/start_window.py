# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F1 review: how far from its balance point may the robot be let go at the start? Simulated robots only.

    python start_window.py [robots]        environment: F1_LAB; F1_SHORT=1 (roll only, from 0 deg); F1_BUILD, F1_DEFS (a variant)

The hands hold it like a clamp, so far off its true balance point, and open in the same tick as key 1 or 0.3 or 0.7 s after it. For each
case: of N robots (monte_carlo.py's, belt), how many stand 12 s, what stopped the others, and the fastest reaction wheel of those that stood.
"""
import json
import multiprocessing
import os
import sys

import numpy as np

import common

FWS = []
BUILD, DEFS = os.environ.get("F1_BUILD", "model"), os.environ.get("F1_DEFS", "")


def prepare():
    FWS.append(common.firmware(BUILD, DEFS))


def one(job):
    number, d_roll, d_pitch, late = job
    import monte_carlo
    import scenario
    p, extra = monte_carlo.robot(number, (6.0, 14.0))
    roll, pitch = p["place"]["roll_balance"], p["place"]["pitch_balance"]
    scn = {"title": "start window", "duration_s": 6 + 12, "robot": {}, "actions": [
        {"at": 6.0, "do": "start"}, {"at": 6.0 + late, "do": "hold", "value": False}]}
    # the zeros are the factory ones (3.0, 1.0): the offset is from the true balance point
    rec = scenario.play(FWS[0], scn, params=p, roll=roll + d_roll, pitch=pitch + d_pitch, delay_ticks=extra["delay_ticks"], seed=number, stop_after_run=0.2)
    runs = rec.runs()
    wheels = np.abs(np.array(rec.wheels)[1200:, :2]).max() if len(rec.wheels) > 1200 else 0
    if not runs:
        return {"start": False, "reason": rec.reason[-1], "good": False, "wheel": 0}
    return {"start": True, "good": runs[0][1] is None, "reason": runs[0][2], "wheel": int(wheels), "ended": None if runs[0][1] is None else round(runs[0][1] - runs[0][0], 2)}


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    cases = []
    for late in (0.0, 0.3, 0.7):
        for d in ([0.0, 0.5, 1.0, 1.5, 2.0] if os.environ.get("F1_SHORT") else [0.5, 1.0, 1.5, 2.0, 2.5, 3.0]):
            cases.append(("roll", d, 0.0, late))
            if not os.environ.get("F1_SHORT"):
                cases.append(("pitch", 0.0, d, late))
    out = []
    common.firmware(BUILD, DEFS)
    with multiprocessing.Pool(initializer=prepare) as pool:
        for axis, dr, dp, late in cases:
            jobs = [(k, dr * (1 if k % 2 else -1), dp * (1 if k % 2 else -1), late) for k in range(5000, 5000 + n)]
            res = pool.map(one, jobs, chunksize=4)
            started = [r for r in res if r["start"]]
            good = [r for r in started if r["good"]]
            reasons = {}
            for r in started:
                if not r["good"]:
                    reasons[r["reason"]] = reasons.get(r["reason"], 0) + 1
            row = {"axis": axis, "offset": dr or dp, "let_go_after": late, "robots": n, "refused": n - len(started), "stood": len(good),
                   "stopped_by": reasons, "wheel_median": int(np.median([r["wheel"] for r in good])) if good else None,
                   "wheel_p95": int(np.percentile([r["wheel"] for r in good], 95)) if good else None,
                   "wheel_max": max((r["wheel"] for r in good), default=None)}
            print(json.dumps(row), flush=True)
            out.append(row)
    (common.OUT / f"start_window-{BUILD}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
