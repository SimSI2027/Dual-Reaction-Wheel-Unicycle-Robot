# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The bench day's one test pattern, in simulation: after one release the robot stands, drives, turns and stands again, in one run. No robot.

    python firmware/scripts/test_pattern.py              # 20 robots (about a minute)
    python firmware/scripts/test_pattern.py --runs 60

The pattern (docs/firmware/history/BENCH-DAY-7.md, the same as on bench day 6), seconds after the hands open:
    0      stand 10 s
    10     forward 1 s
    16     back 1 s
    22     90 deg left, then 90 deg right, then four times 90 deg left (the full turn: the app offers no single turn over 90 deg)
    ...    stand 60 s
As on the robot, the next turn is asked for once the last one is over and both wheels are below 40 (S25; until then each had a slot of 50 s). The firmware gives a
quarter turn up to 46 s (CT-12). The app's run length of 420 s must cover the whole.

Each robot is one of monte_carlo.py's, as big as measured, the firmware told so (delay_proof.py), the sensor as late as computed at its worst.
Exit status 1 if a robot falls or is stopped, by the firmware or by the app's usual limits, if fewer than 19 of 20 quarter turns end within 5 deg,
if the firmware gives up more than 1 turn in 50 for its time, or if a pattern would not fit the app's run length.
"""

from __future__ import annotations

import argparse
import math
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
DRIVE_S, END_S = 1.1, 60.0                 # the app's second lasted 1.1 s on the robot (bench day 6)
FORWARD_AT, BACK_AT, TURNS_AT = 10.0, 16.0, 22.0
TURNS = (90, -90, 90, 90, 90, 90)          # deg, positive = left
LIMIT_S, RUN_LENGTH_S = 46.0, 420.0        # the firmware's for a quarter turn (CT-12); the app's run length for this pattern
NEAR_DEG, LEAST, GIVEN_UP = 5.0, 0.95, 0.02


def actions() -> list[dict]:
    return [{"at": GO + FORWARD_AT, "do": "drive", "angle": 270, "for": DRIVE_S}, {"at": GO + BACK_AT, "do": "drive", "angle": 90, "for": DRIVE_S},
            {"at": GO + TURNS_AT, "do": "turns", "deg": list(TURNS), "then": END_S}]


ROBOT_TWIST, CABLE = (0.0, 10.0), (45.0, 18.0)  # deg/s2: a robot's own steady twist and its spread; the USB cable's slow twist (sd) and the seconds it lasts (data pack, results/twist.md)


def bench_robot(number: int, cable: bool = False):
    """One of monte_carlo.py's on bench day 6's floor and with its sensor, as fitted (data pack results/turning.md): what the real runs are compared with.
    F4 (results/twist.md): the steady twist of +20 and the twist that wanders were the USB cable's. Without the cable, as runs are made since bench day 7, a robot has
    neither; cable=True gives the wander back, and play() adds the cable's slow twist as pushes about the vertical."""
    p, extra = monte_carlo.robot(number, monte_carlo.BELT[0])
    day = np.random.default_rng(690000 + number)
    day.normal(20.0, 12.0)  # until F4 the steady twist of every bench robot; drawn still, so that the robots stay what they were in all else
    p["floor"] = 1.0
    p["side"].update(kz=2.6, kyv=-18.0, patch=[405.0, 3.3, 64.0, 2.2, float(np.random.default_rng(870000 + number).normal(*ROBOT_TWIST))])
    p["pitch"]["tyre"] = [day.uniform(55.0, 90.0), day.uniform(20.0, 40.0), day.uniform(3.0, 5.0)]
    p["sense"].update(wander=[5.0, 15.0, 0.04] if cable else [0.0, 0.0, 0.04], tilt=[2.2, -0.5], unrest=[5.0, 8.0, 2.5])
    for name in ("gyro_roll", "jolt_roll"):
        p["sense"][name] *= 0.6  # the four starts of that day were calmer sideways than the runs the noise came from
    return p, extra


def cable_pushes(number: int, begin: float, seconds: float) -> list[dict]:
    """The USB cable's slow twist as pushes about the vertical, one a second: a random walk held to its size, forgetting itself in CABLE[1] seconds"""
    rng, (sd, lasts) = np.random.default_rng(880000 + number), CABLE
    keep, x, out = math.exp(-1.0 / lasts), rng.normal(0.0, sd), []
    for k in range(int(seconds)):
        out.append({"at": begin + k, "do": "push", "yaw": float(x), "seconds": 1.0})
        x = keep * x + math.sqrt(1 - keep * keep) * rng.normal(0.0, sd)
    return out


def play(number: int, late: float, robot=None, cable: bool = False):
    """The pattern on one robot: what happened, and the robot. cable: a bench robot with the USB cable in"""
    p, extra = bench_robot(number, True) if cable else robot(number) if robot is not None else monte_carlo.robot(number, monte_carlo.BELT[0])
    script = {"title": "the test pattern", "duration_s": GO + RUN_LENGTH_S, "robot": {},
              "actions": sorted([{"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False}, *actions(), *(cable_pushes(number, GO, RUN_LENGTH_S) if cable else [])], key=lambda a: a["at"])}
    return scenario.play(monte_carlo.FIRMWARE[0], script, params=p, roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1],
                         delay_ticks=late / 5, seed=number), p


def one(task: tuple[int, float]) -> dict:
    number, late = task
    rec, p = play(number, late)
    runs = rec.runs()
    if not runs:
        return {"robot": number, "started": False}
    truth, wheels = np.array(rec.truth), np.abs(np.array(rec.wheels, float)[:, :2]).max(1)
    tick = lambda seconds: min(len(truth) - 1, round((GO + seconds) / 0.005))  # noqa: E731
    length = len(truth) * 0.005 - GO
    times = [(a, b) for a, b in rec.notes.get("turn_times", []) if b is not None]
    whole = runs[0][1] is None and len(times) == len(TURNS)
    out = {"robot": number, "started": True, "whole": whole, "ended": None if runs[0][1] is None else round(runs[0][1] - GO, 1), "reason": runs[0][2],
           "fell": bool(np.abs(truth[:, :2] - [p["place"]["roll_balance"], p["place"]["pitch_balance"]]).max() > 30.0), "app": bench_day_runs.watched(rec, length, number * 7 % bench_day_runs.LINE, True)["usual"]}
    if not whole:
        return out
    rest = slice(tick(length - END_S + 10), len(truth))
    at = [round(a / 0.005) for a, _ in times] + [round(times[-1][1] / 0.005)]
    heading = truth[:, 2]
    return {**out, "wheel": float(wheels[tick(0):].max()), "wheel_standing": float(wheels[tick(0):tick(FORWARD_AT)].max()), "wheel_last": float(wheels[rest].max()),
            "off": [float(heading[b] - heading[a] - deg) for a, b, deg in zip(at, at[1:], TURNS)], "took": [b - a for a, b in times], "length": length,
            "drive": [float(np.ptp(heading[tick(a):tick(a + 5.5)])) for a in (FORWARD_AT, BACK_AT)], "crept": float(abs(heading[-1] - heading[tick(length - END_S)])),
            "sway": [float(np.std(truth[rest, k])) for k in (0, 1)], "sway_first": [float(np.std(truth[tick(1):tick(FORWARD_AT), k])) for k in (0, 1)]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--first", type=int, default=delay_proof.FIRST, help="number of the first robot")
    args = parser.parse_args(argv)
    began, late = time.time(), delay_budget.budget()["gate_us"] / 1000
    with multiprocessing.Pool(initializer=delay_proof.prepare, initargs=(str(fwcore.build()), monte_carlo.SLACK)) as pool:
        rows = pool.map(one, [(args.first + n, late) for n in range(args.runs)], chunksize=1)
    for r in rows:
        if not r["started"]:
            print(f"robot {r['robot']}: no start")
        elif not r["whole"] or r["fell"] or r["app"] is not None:
            print(f"robot {r['robot']}: fell {r['fell']}, ended by the firmware after {r['ended']} s (reason {r['reason']}), by the app's limits after {r['app']} s")
    good = [r for r in rows if r["started"] and r["whole"] and not r["fell"] and r["app"] is None]
    if not good:
        print("FAIL no robot made the pattern")
        return 1
    quarters, took = [abs(x) for r in good for x in r["off"]], [t for r in good for t in r["took"]]
    near, late_ones = sum(x <= NEAR_DEG for x in quarters), sum(t >= LIMIT_S - 0.1 for t in took)
    middle = lambda values: " / ".join(f"{np.percentile(values, q):.2f}" for q in (50, 95, 100))  # noqa: E731
    print(f"{len(good)} of {len(rows)} robots made the whole pattern, the sensor {late:g} ms late; middle / 95 % / most:")
    print(f"quarter turns within {NEAR_DEG:g} deg: {near} of {len(quarters)}, given up for their time: {late_ones}; off by {middle(quarters)} deg; took {middle(took)} s")
    print(f"  left took {middle([r['took'][n] for r in good for n in (0, 2, 3, 4, 5)])} s, right {middle([r['took'][1] for r in good])} s; the whole pattern {middle([r['length'] for r in good])} s of {RUN_LENGTH_S:g}")
    print(f"heading swung in the forward drive by {middle([r['drive'][0] for r in good])} deg, back {middle([r['drive'][1] for r in good])}; crept in the last 60 s by {middle([r['crept'] for r in good])} deg")
    print(f"fastest wheel: whole run {middle([r['wheel'] for r in good])}, first 10 s {middle([r['wheel_standing'] for r in good])}, last 50 s {middle([r['wheel_last'] for r in good])}")
    for key, name in (("sway_first", "first 10 s"), ("sway", "last 50 s")):
        print(f"rocking in the {name}, deg RMS: sideways {middle([r[key][0] for r in good])}, front to back {middle([r[key][1] for r in good])}")
    failed = len(good) < len(rows) or near < LEAST * len(quarters) or late_ones > GIVEN_UP * len(took) or max(r["length"] for r in good) > RUN_LENGTH_S - 1
    print(f"{'FAIL' if failed else 'ok  '} the test pattern ({time.time() - began:.0f} s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
