# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Every rule on trial (the owner's order F24, step 2): the firmware built without it, one rule at a time, on the bench. SIMULATED; nothing here talks to a robot.

    python algorithm/live/rules.py [robots] [--world play] [--set 2] [--only DRIVE_WAITS]

Each row: orders done right out of 100, how many robots fell, how many drives reached 0.08 m/s within 1.0 s, how many orders moved the robot late (0.3 s) - with the rule out,
beside the firmware as it is. "All out" takes the waits out together. A rule that is code and not a number (an order refused because another is under way) cannot be
taken out here: refused() counts how often it struck.
"""
from __future__ import annotations

import argparse
import multiprocessing
from concurrent.futures import ThreadPoolExecutor

import build
import response

BIG = "1.0e6f"
TRIALS = {
    "as it is": [],
    "a drive waits until it faces its course (DRIVE_FACES, DRIVE_WAITS)": ["DRIVE_WAITS=0"],
    "a drive makes its wheels ready first (READY_OVER, READY_DEEP, READY_TICKS_MOST)": [f"READY_OVER={BIG}", f"READY_DEEP={BIG}"],
    "... at 35 units/s (READY_PACE): 66 instead": ["READY_PACE=66.0f"],
    "a drive by distance lets its wheels down (GO_WOUND, GO_DEEP, GO_LETS)": ["GO_LETS=0"],
    "... and faces its course (GO_FACES)": [f"GO_FACES={BIG}"],
    "a turn waits for a wheel that rolls (WIND_WAITS)": ["WIND_WAITS=0"],
    "a turn waits for A - B (OPPOSED_WAITS)": ["OPPOSED_WAITS=0"],
    "a drive ends when its wheels are spent (SPENT_*)": ["SPENT_ASKS=254", "SPENT_ROOM=-1.0e6f"],
    "the leash: 0.7 m from home it slows, at 1.0 m it walks (LEASH_*)": ["LEASH_FROM=1.0e9f", "LEASH_TO=2.0e9f"],
    "a plan slows when the drive works hard (WORKS_FROM)": [f"WORKS_FROM={BIG}"],
    "a wheel behind its plan is a wall (BUMP_*)": ["BUMP_TICKS=30000", "BUMP_SLOW_TICKS=30000"],
    "a plan waits for its wheel (PLAN_AHEAD)": [f"PLAN_AHEAD_LEAST={BIG}"],
    "the guard: 6 deg of lean (ALG_LEAN_MOST)": [f"ALG_LEAN_MOST={BIG}"],
    "the guard: 12 deg/s of shaking (ALG_SHAKE_MOST)": [f"ALG_SHAKE_MOST=8000.0f"],
    "the guard: 7 deg/s of swaying (ALG_SWAY_MOST, ALG_SWAY_ARC)": ["ALG_SWAY_MOST=8000.0f", "ALG_SWAY_ARC=8000.0f"],
    "the guard: three trips and it is out for the run (ALG_TRIPS)": ["ALG_TRIPS=255u"],
}
TRIALS["all the waits out together"] = [d for k in list(TRIALS)[1:11] for d in TRIALS[k] if not d.startswith("READY_PACE")]
TRIALS["the whole guard out"] = [d for k, v in TRIALS.items() if k.startswith("the guard") for d in v]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", type=int, nargs="?", default=100)
    ap.add_argument("--worlds", default="play")
    ap.add_argument("--sets", default="2")
    ap.add_argument("--only")
    args = ap.parse_args()
    trials = [(i, name, defines) for i, (name, defines) in enumerate(TRIALS.items()) if not args.only or args.only in name or i == 0]
    with ThreadPoolExecutor(6) as builders:
        made = list(builders.map(lambda t: str(build.build(f"live-rule-{t[0]}", *t[2])), trials))
    with multiprocessing.Pool() as pool:
        for (_, name, _), library in zip(trials, made):
            for kind in args.worlds.split(","):
                for hold in (int(x) for x in args.sets.split(",")):
                    t = response.table(response.measure(library, kind, hold, args.robots, pool=pool))
                    print(f"{name} [{kind}, set {hold}]: right {t['right']:.0f}; fell {t['fell']}, stopped {t['stopped']}; motors 0.1 s {t['motors_01']}; drives 0.6 s {t['drive_06']}, 1.0 s {t['drive_10']}; "
                          f"slower than 0.3 s {t['slow_03']:.0f} %; kept {t['kept']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
