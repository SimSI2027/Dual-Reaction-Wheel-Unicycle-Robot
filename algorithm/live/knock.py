# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""SIMULATED. A knock and a thermometer that stands, under set 11 (firmware 3.9.1, CT-71). Nothing here talks to a robot.

    LIVE_BATTERY=1 python algorithm/live/knock.py [robots]

Each robot is set down straight at the rear centre with the landing told, started, and driven 1.25 m out and back, on and on. Four cases:

  none     nothing is wrong: the rule must stay silent (no note 39), and no robot may be outside.
  felt     in a drive, 8 s into the run, the gyro's zero about the vertical jumps by 2 deg/s and the accelerometer feels 2.5 g for three samples: note 39 must say
           "a knock", the robot must come home by the fence's own rule and stay; then it is told "home, and straight" (6A: 0, 0, 0) and must drive again.
  unfelt   the same jump with nothing in the accelerometer: the rule cannot know. What then? (The fence's doubt knows nothing of it either: counted here, not mended.)
  stuck    the thermometer's reading stands from switch-on: note 39 must say so after its 10 s (it lies then: counted from the start, negative), and the fence must
           keep the robot about home.

Measured on the wheel's TRUE place against the true landing (3.15 m ahead, 0.45 behind, 0.60 to either side).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import bench  # noqa: E402
import build  # noqa: E402
import fence  # noqa: E402
import whole  # noqa: E402
from bench import C, Flight  # noqa: E402

GO, HOME, LAB, TRUTH = 0x65, 0x64, 0x67, 0x6A
NOTE_TRUTH, NOTE_FENCE, NOTE_LOST = 31, 34, 39
CASES = {"none": (0, 0.0, 0.0, 0.0), "felt": (0, 2.0, 8.0, 2.5), "unfelt": (0, 2.0, 8.0, 0.0), "stuck": (1, 0.0, 0.0, 0.0)}
SECONDS = {"none": 120.0, "felt": 60.0, "unfelt": 60.0, "stuck": 240.0}


def one(task) -> dict:
    library, world, number, case, hold = task
    me = whole.robot_of(number, 0.0, 1)
    f = Flight(library, world, number)
    f.lib.live_warm.argtypes = [bench.ctypes.c_double] * 5
    f.lib.live_set_down.argtypes = [bench.ctypes.c_double] * 5
    f.lib.live_fault.argtypes = [bench.ctypes.c_int] + [bench.ctypes.c_double] * 3
    f.lib.live_warm(whole.WARM[0], whole.WARM[1], whole.WARM[2], me["slope"], me["scale"])
    f.lib.live_fault(*CASES[case])
    bal = f.balance
    f.run(100)
    f.lib.live_set_down(0.0, 0.0, 0.0, bal[0] + 0.2, bal[1] + 0.2)
    f.over = False
    lying = f.run(round(whole.LIES_FIRST / bench.DT))          # (a thermometer that stands is found here, while it lies: the note is in this part)
    f.order(whole.LAW, 1 << 4 | 3); f.run(20)
    f.order(LAB, 0x0100 | hold); f.run(20)
    fence.tell(f)
    f.send(whole.KEY_START)
    f.lib.live_hold(0)
    logs = [f.run(1000)]

    def run(s: float) -> None:
        logs.append(f.run(round(s / bench.DT)))

    def drives() -> bool:
        return bool(int(logs[-1][-1, C["flags"]]) & whole.DRIVES)

    def legs(seconds: float) -> None:
        out, end = True, sum(len(x) for x in logs) * bench.DT + seconds
        while sum(len(x) for x in logs) * bench.DT < end and not f.over:
            f.order(GO, whole.S(24 if out else -24))
            run(1.0)
            for _ in range(40):
                if not drives() or f.over:
                    break
                run(0.5)
            run(2.0)
            out = not out

    legs(SECONDS[case])
    log = np.concatenate(logs)
    note, na = log[:, C["note"]].astype(int), log[:, C["na"]]
    lost = np.nonzero(note == NOTE_LOST)[0]
    early = np.nonzero(lying[:, C["note"]].astype(int) == NOTE_LOST)[0]
    row = {"number": number, "case": case, "fell": bool(f.over), "fences": int((note == NOTE_FENCE).sum()),
           "lost": [(round(i * bench.DT - whole.LIES_FIRST, 1), int(lying[i, C["na"]])) for i in early] + [(round(i * bench.DT, 1), int(na[i])) for i in lost]}
    row["reason"] = int(log[-1, C["reason"]]) if f.over else 0
    row["far"] = float(100 * np.abs(log[:, C["x"]]).max())
    x, y = log[:, C["x"]], log[:, C["y"]]
    row["over"] = float(np.maximum.reduce([x - fence.LANDING[0], -x - fence.LANDING[1], y - fence.LANDING[2], -y - fence.LANDING[3]]).max())
    row["heading"] = float(abs(f.lib.sim_heading() - log[-1, C["yaw"]])) if hasattr(f.lib, "sim_heading") else float("nan")
    if case == "felt" and len(lost) and not f.over:
        at = int(lost[0])
        row["after"] = round(at * bench.DT, 1)
        # it comes home and stays: where is it 20 s after the knock, and does an order move it?
        stays = log[min(len(log) - 1, at + 4000):]
        row["home"] = float(100 * np.hypot(stays[:, C["x"]], stays[:, C["y"]]).max()) if len(stays) else float("nan")
        row["went"] = float(100 * np.abs(np.diff(log[at:, C["x"]])).sum())
        before = float(logs[-1][-1, C["x"]])
        f.order(GO, whole.S(12)); run(6.0)
        row["refused"] = abs(float(logs[-1][-1, C["x"]]) - before) < 0.10
        run(8.0)                                # the owner hears "I felt a knock. Am I home and straight?" and looks: some seconds
        row["taken"] = False
        for _ in range(3):                      # the app asks again, three times at most, until the robot confirms (note 31): on its way home it takes no fix
            sent = len(logs)
            for part in range(3):
                f.order(TRUTH, part << 14); run(0.1)
            run(3.0)
            row["taken"] = bool((np.concatenate(logs[sent:])[:, C["note"]].astype(int) == NOTE_TRUTH).any())
            if row["taken"]:
                break
        before = float(logs[-1][-1, C["x"]])
        f.order(GO, whole.S(12)); run(7.0)
        row["drives_again"] = abs(float(logs[-1][-1, C["x"]]) - before) > 0.40
        row["fell"] = bool(f.over)
    return row


def main() -> int:
    from workers import Pool

    robots = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 16
    hold = int(sys.argv[sys.argv.index("--set") + 1]) if "--set" in sys.argv else 11          # (--set 10: 3.9.0's behaviour, for the falls of the legs themselves)
    library = str(build.build("live"))
    worlds = ("play11", "play10")
    with Pool() as pool:
        rows = pool.map(one, [(library, w, 7000 + i, case, hold) for case in CASES for w in worlds for i in range(robots) if hold == 11 or case == "none"], chunksize=1)
    print(f"SIMULATED. A knock and a thermometer that stands, set {hold}: {robots} robots a world ({', '.join(worlds)}), set down straight, legs of 1.25 m out and back")
    bad = 0
    for case in CASES:
        x = [r for r in rows if r["case"] == case]
        if not x:
            continue
        said = [r for r in x if r["lost"]]
        line = (f"  {case:>7}: {len(x)} robots, {SECONDS[case]:.0f} s; note 39 in {len(said)}"
                + (f" (first after {np.median([r['lost'][0][0] for r in said]):.1f} s, kind {sorted({k for r in said for _, k in r['lost']})})" if said else "")
                + f"; fell or stopped {sum(r['fell'] for r in x)} (reasons {sorted(r['reason'] for r in x if r['fell'])}); furthest ahead or behind {max(r['far'] for r in x):.0f} cm; outside the true landing {sum(r['over'] > 0 for r in x)} (at most {100 * max(r['over'] for r in x):+.0f} cm); "
                f"the fence spoke in {sum(r['fences'] > 0 for r in x)}")
        if case == "felt":
            f = [r for r in x if "home" in r]
            line += (f"; of {len(f)} that felt it: within {np.median([r['home'] for r in f]):.0f} cm of home from 20 s on (at most {max(r['home'] for r in f):.0f}), "
                     f"an order refused while the knock stands {sum(r['refused'] for r in f)}, the word taken {sum(r['taken'] for r in f)}, drives again after it {sum(r['drives_again'] for r in f)}")
            bad += sum(1 for r in x if not r["lost"] or r["over"] > 0) + (sum(1 for r in f if r["taken"] and r["drives_again"]) < 0.9 * len(f))   # (on its way home it takes no fix: the owner presses Enter again)
        if case == "none":
            bad += len(said) + sum(r["over"] > 0 for r in x)
        if case == "stuck":
            bad += sum(1 for r in x if not any(k == 2 for _, k in r["lost"]))
        print(line, flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
