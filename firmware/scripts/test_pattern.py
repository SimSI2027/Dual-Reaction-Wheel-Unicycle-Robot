# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Bench day 6's one test pattern, in simulation: after one release the robot stands, drives, turns and stands again, in one run. No robot.

    python firmware/scripts/test_pattern.py              # 20 robots (about two minutes)
    python firmware/scripts/test_pattern.py --runs 60

The pattern (docs/firmware/BENCH-DAY-6.md), seconds after the hands open:
    0      stand 10 s
    10     forward 1 s
    16     back 1 s
    22     90 deg left, then 90 deg right, then four times 90 deg left (the full turn: the app offers no single turn over 90 deg)
    ...    stand 60 s
On the robot the next turn is asked for once the last one is over and the wheels are calm (the app asks for both). Here each gets 50 s: the firmware
gives a quarter turn up to 46 s (CT-12), so every turn is over, reached or given up, before the next. The simulated run is 382 s for every robot; how
long the pattern takes on the robot is reckoned from when each turn was there, with 4 s between turns, and printed. The app's run length of 420 s
covers the longest.

Each robot is one of monte_carlo.py's, as big as measured, the firmware told so (delay_proof.py), the sensor as late as computed at its worst.
Exit status 1 if a robot falls or is stopped, by the firmware or by the app's usual limits, if fewer than 19 of 20 quarter turns end within 5 deg, or if the pattern would not fit the app's run length.
"""

from __future__ import annotations

import argparse
import multiprocessing
import sys
import time

import bench_day_runs
import delay_budget
import delay_proof
import monte_carlo
import numpy as np
from monte_carlo import fwcore, scenario

GO = bench_day_runs.GO
STAND_S, DRIVE_S, QUARTER_S, END_S = 10.0, 1.0, 50.0, 60.0
FORWARD_AT, BACK_AT, TURNS_AT = 10.0, 16.0, 22.0
TURNS = (90, -90, 90, 90, 90, 90)          # deg, positive = left
LENGTH = TURNS_AT + QUARTER_S * len(TURNS) + END_S
NEAR_DEG, LEAST = 5.0, 0.95
THERE_DEG, BETWEEN_S, RUN_LENGTH_S = 2.0, 4.0, 420.0  # a turn counts as there within 2 deg; the wait for calm wheels; the app's run length for this pattern


def actions() -> list[dict]:
    out = [{"at": GO + FORWARD_AT, "do": "drive", "angle": 270, "for": DRIVE_S}, {"at": GO + BACK_AT, "do": "drive", "angle": 90, "for": DRIVE_S}]
    return out + [{"at": GO + TURNS_AT + QUARTER_S * n, "do": "turn", "deg": deg} for n, deg in enumerate(TURNS)]


def one(task: tuple[int, float]) -> dict:
    number, delay_ms = task
    p, extra = monte_carlo.robot(number, monte_carlo.BELT[0])
    script = {"title": "bench day 6's pattern", "duration_s": GO + LENGTH, "robot": {}, "actions": [{"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False}, *actions()]}
    rec = scenario.play(monte_carlo.FIRMWARE[0], script, params=p, roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1],
                        delay_ticks=delay_ms / 5, seed=number)
    runs = rec.runs()
    if not runs:
        return {"robot": number, "started": False}
    truth, wheels = np.array(rec.truth), np.abs(np.array(rec.wheels, float)[:, :2]).max(1)
    tick = lambda seconds: min(len(truth) - 1, round((GO + seconds) / 0.005))  # noqa: E731
    ended = None if runs[0][1] is None else round(runs[0][1] - GO, 1)
    seen = bench_day_runs.watched(rec, LENGTH, number * 7 % bench_day_runs.LINE, True)
    off = [float(truth[tick(TURNS_AT + QUARTER_S * (n + 1)) - 1, 2] - truth[tick(TURNS_AT + QUARTER_S * n) - 1, 2] - deg) for n, deg in enumerate(TURNS)]
    took = []
    for n, deg in enumerate(TURNS):
        a, b = tick(TURNS_AT + QUARTER_S * n), tick(TURNS_AT + QUARTER_S * (n + 1))
        there = np.abs(truth[a:b, 2] - truth[a - 1, 2] - deg) <= THERE_DEG
        took.append(float(np.argmax(there)) * 0.005 if there.any() else QUARTER_S)
    rest = slice(tick(LENGTH - END_S + 10), tick(LENGTH))
    sway = [float(np.std(truth[rest, k] - np.mean(truth[rest, k]))) for k in (0, 1)]
    return {"robot": number, "started": True, "fell": bool(np.abs(truth[:, :2] - [p["place"]["roll_balance"], p["place"]["pitch_balance"]]).max() > 30.0), "ended": ended,
            "reason": runs[0][2], "app": seen["usual"], "wheel": float(wheels[tick(0):].max()), "wheel_standing": float(wheels[tick(0):tick(FORWARD_AT)].max()),
            "wheel_last": float(wheels[rest].max()), "off": off, "sway": sway, "took": took, "length": TURNS_AT + sum(t + BETWEEN_S for t in took) + END_S}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=20)
    args = parser.parse_args(argv)
    began, late = time.time(), delay_budget.budget()["gate_us"] / 1000
    with multiprocessing.Pool(initializer=delay_proof.prepare, initargs=(str(fwcore.build()), monte_carlo.SLACK)) as pool:
        rows = pool.map(one, [(delay_proof.FIRST + n, late) for n in range(args.runs)], chunksize=1)
    started = [r for r in rows if r["started"]]
    bad = [r for r in started if r["fell"] or r["ended"] is not None or r["app"] is not None]
    for r in rows:
        if not r["started"]:
            print(f"robot {r['robot']}: no start")
        elif r in bad:
            print(f"robot {r['robot']}: fell {r['fell']}, ended by the firmware after {r['ended']} s (reason {r['reason']}), by the app's limits after {r['app']} s")
    good = [r for r in started if r not in bad]
    quarters = [abs(x) for r in good for x in r["off"]]
    near = sum(x <= NEAR_DEG for x in quarters)
    middle = lambda key, k=None: [round(float(np.percentile([r[key] if k is None else r[key][k] for r in good], q)), 2) for q in (50, 95, 100)]  # noqa: E731
    if good:
        print(f"{len(good)} of {len(rows)} robots made the whole pattern of {LENGTH:.0f} s, the sensor {late:g} ms late")
        print(f"quarter turns within {NEAR_DEG:g} deg: {near} of {len(quarters)}; off by {np.percentile(quarters, 50):.1f} deg in the middle, {np.percentile(quarters, 95):.1f} at 95 %, {max(quarters):.1f} at most")
        took = [t for r in good for t in r["took"]]
        print(f"a quarter turn was there after {np.percentile(took, 50):.0f} s in the middle, {np.percentile(took, 95):.0f} at 95 %, {max(took):.0f} at most; "
              f"the whole pattern on the robot: {middle('length')} s (middle, 95 %, most), run length {RUN_LENGTH_S:g} s")
        print(f"fastest wheel (middle, 95 %, most): whole run {middle('wheel')}, in the first 10 s {middle('wheel_standing')}, in the last 50 s {middle('wheel_last')}")
        print(f"rocking in the last 50 s, deg RMS (middle, 95 %, most): sideways {middle('sway', 0)}, front to back {middle('sway', 1)}")
    failed = len(good) < len(rows) or near < LEAST * len(quarters) or max(r["length"] for r in good) > RUN_LENGTH_S
    print(f"{'FAIL' if failed else 'ok  '} bench day 6's pattern ({time.time() - began:.0f} s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
