# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The data day's pattern (the app's TestPattern.DataDay, docs/firmware/history/BENCH-DAY-8.md), in simulation: does it fit the run length, and what will be seen? No robot.

    python firmware/scripts/data_day.py                # 24 bench robots without a cable (a minute)
    python firmware/scripts/data_day.py --runs 96

The pattern, after one hand release (protocol/test-vectors.json, "data_day_pattern", which the app's tests compare with what the app plays):
    stand 20 s; 90 deg left, 90 right; forward 2 s, stand 5, back 2 s, stand 5; 45 left, 45 right, 15 left, 15 right; forward 1 s, stand 5, back 1 s, stand 5;
    90 left, 90 left, 90 right, 90 right; forward 2 s, stand 5, back 2 s; stand 60 s.
Here each group of turns has a slot of SLOT_S seconds a turn, and the drives come at fixed times after it; the app goes on as soon as a turn is over and both
wheels are below 40. So the time the app needs is told from what each part took, not from the slots. A robot whose turns did not fit their slot is told and left out
of the figures.

Told: robots that stood to the end, with the reasons of the others; the seconds the app would need (its run length is 420 s); for each kind of turn how long it
took and how far off it ended; for each drive how far the heading swung and how fast the wheel got; the fastest reaction wheel; the peak rate of turning (SF-8
takes a step of 150 deg/s between two readings for no sample: question Q64).
Exit status 1 if a robot is stopped or falls, or if more than 1 robot in 20 would need more than the app's run length.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import sys
import time
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "tests" / "model"), str(Path(__file__).resolve().parent)]
import delay_budget  # noqa: E402
import delay_proof  # noqa: E402
import monte_carlo  # noqa: E402
import test_pattern  # noqa: E402
from monte_carlo import fwcore, scenario  # noqa: E402

VECTORS = Path(__file__).resolve().parents[2] / "protocol" / "test-vectors.json"
STEPS = [tuple(s) for s in json.loads(VECTORS.read_text(encoding="utf-8"))["data_day_pattern"]["steps"]]  # ("stand", s) | ("drive", +1 or -1, s) | ("turn", deg)
SLOT_S, RUN_LENGTH_S, READY = 24.0, 420.0, scenario.TURN_READY
GO = test_pattern.GO


def plan() -> tuple[list[dict], list[tuple], float, float]:
    """(the scenario's actions, the parts in order as (kind, begin, end or None, amount), seconds of the fixed parts, the end)"""
    t, actions, parts, fixed, k = GO, [], [], 0.0, 0
    while k < len(STEPS):
        kind = STEPS[k][0]
        if kind == "turn":
            group = []
            while k < len(STEPS) and STEPS[k][0] == "turn":
                group.append(STEPS[k][1])
                k += 1
            actions.append({"at": t, "do": "turns", "deg": group, "then": 1e6})
            parts.append(("turns", t, t + SLOT_S * len(group), group))
            t += SLOT_S * len(group)
            continue
        if kind == "drive":
            actions.append({"at": t, "do": "drive", "angle": 270 if STEPS[k][1] > 0 else 90, "for": STEPS[k][2]})
            parts.append(("drive", t, t + STEPS[k][2], STEPS[k][1]))
        seconds = STEPS[k][-1]
        t, fixed, k = t + seconds, fixed + seconds, k + 1
    return actions, parts, fixed, t


def play(task: tuple[int, float]) -> dict:
    number, late = task
    p, extra = test_pattern.bench_robot(number)
    actions, parts, fixed, end = plan()
    script = {"title": "data day", "duration_s": end, "robot": {}, "law": True, "actions": [{"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False}, *actions]}
    rec = scenario.play(monte_carlo.FIRMWARE[0], script, params=p, roll=p["place"]["roll_balance"] + extra["start"][0],
                        pitch=p["place"]["pitch_balance"] + extra["start"][1], delay_ticks=late / 5, seed=number)
    runs = rec.runs()
    out = {"robot": number, "reason": -1 if not runs else 0 if runs[0][1] is None else runs[0][2], "ended": None if not runs or runs[0][1] is None else runs[0][1] - GO}
    if out["reason"] != 0:
        return out
    truth, wheels = np.array(rec.truth), np.abs(np.array(rec.counts, float)[:, :2]) / 20.0
    heading, fastest, drive = truth[:, 2], wheels.max(1), np.array(rec.counts, float)[:, 2]
    turning = (np.array(rec.flags) & scenario.FLAG_TURNING) != 0
    at = lambda s: min(len(heading) - 1, round(s / 0.005))  # noqa: E731
    out.update(turns=[], drives=[], app_s=fixed, fits=True, wheel=float(fastest[at(GO + 2):].max()), rate=float(np.abs(heading[at(GO + 2) + 4:] - heading[at(GO + 2):-4]).max() / 0.02),
               rock=[float(truth[at(end - 60):, 0].std()), float(truth[at(end - 60):, 1].std())], rest=float(fastest[at(end - 60):].max()))
    for kind, a, b, what in parts:
        ka, kb = at(a), at(b)
        if kind == "drive":
            way = heading[ka:at(b + 3.0)] - heading[ka]
            out["drives"].append({"way": what, "seconds": b - a, "swing": float(np.abs(way).max()), "left": float(abs(way[-1])), "top": float((what * drive[ka:at(b + 1.0)]).max())})
            continue
        edges = np.flatnonzero(np.diff(np.concatenate(([0], turning[ka:kb].astype(int)))))  # the first turn is asked for in the slot's first tick
        begins, ends = edges[::2], edges[1::2]
        if turning[kb - 1] or len(begins) != len(what) or len(ends) != len(what):
            out["fits"] = False
            continue
        calm = np.flatnonzero(fastest[ka + ends[-1]:kb] < READY)
        out["app_s"] += (ends[-1] + (calm[0] if len(calm) else 0)) * 0.005
        for deg, i, j in zip(what, begins, ends):
            out["turns"].append({"deg": abs(deg), "took": float((j - i) * 0.005), "off": float(abs(heading[ka + j] - heading[ka + i] - deg)),
                                 "beyond": float(((heading[ka + i:ka + j] - heading[ka + i]) * np.sign(deg)).max() - abs(deg))})
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=24)
    parser.add_argument("--first", type=int, default=delay_proof.FIRST)
    args = parser.parse_args()
    began, late = time.time(), delay_budget.budget()["gate_us"] / 1000
    with multiprocessing.Pool(initializer=delay_proof.prepare, initargs=(str(fwcore.build()), monte_carlo.SLACK)) as pool:
        rows = pool.map(play, [(args.first + n, late) for n in range(args.runs)], chunksize=1)
    mid = lambda x: " / ".join(f"{np.percentile(x, q):.1f}" for q in (50, 95, 100)) if len(x) else "-"  # noqa: E731
    stood = [r for r in rows if r["reason"] == 0]
    whole = [r for r in stood if r["fits"]]
    print(f"{len(STEPS)} steps; {len(stood)} of {len(rows)} robots stood to the end; stopped (robot, reason, s): {[(r['robot'], r['reason'], round(r['ended'] or 0)) for r in rows if r['reason'] != 0]}")
    print(f"turns that did not fit their slot of {SLOT_S:.0f} s: in {len(stood) - len(whole)} robots (left out below)")
    needs = [r["app_s"] for r in whole]
    late_ones = sum(n > RUN_LENGTH_S for n in needs)
    print(f"the app would need {mid(needs)} s (middle / 95 % / most); its run length is {RUN_LENGTH_S:.0f} s; over it: {late_ones}")
    for deg in (90, 45, 15):
        turns = [t for r in whole for t in r["turns"] if t["deg"] == deg]
        print(f"turns by {deg}: took {mid([t['took'] for t in turns])} s; ended off by {mid([t['off'] for t in turns])} deg; went beyond by {mid([t['beyond'] for t in turns])} deg before the let-down")
    for way, seconds in ((1, 2), (-1, 2), (1, 1), (-1, 1)):
        drives = [d for r in whole for d in r["drives"] if d["way"] == way and d["seconds"] == seconds]
        print(f"{'forward' if way > 0 else 'back   '} {seconds} s: the heading swings by {mid([d['swing'] for d in drives])} deg, is off by {mid([d['left'] for d in drives])} 3 s later; "
              f"the wheel gets to {mid([d['top'] for d in drives])} counts a tick")
    print(f"fastest reaction wheel {mid([r['wheel'] for r in whole])}; in the last 60 s {mid([r['rest'] for r in whole])}; peak rate of turning over 20 ms {mid([r['rate'] for r in whole])} deg/s (SF-8: a step of 150 between two readings)")
    print(f"rocking in the last 60 s: sideways {mid([r['rock'][0] for r in whole])} deg, front to back {mid([r['rock'][1] for r in whole])} deg")
    wrong = len(stood) < len(rows) or late_ones * 20 > len(rows)
    print(f"{'FAIL' if wrong else 'ok  '} the data day's pattern in simulation ({time.time() - began:.0f} s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
