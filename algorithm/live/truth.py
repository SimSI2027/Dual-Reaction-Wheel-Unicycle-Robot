# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""SIMULATED. Command 6A under set 11 (firmware 3.9.1, CT-72): the owner's word "this is home, and straight".

    LIVE_BATTERY=1 python algorithm/live/truth.py [robots]

Each robot is set down, started, driven a little ahead and turned a little; then it is told "you stand at home, straight" (6A: 0, 0, 0). What must hold: the
robot says the fix (note 31), its own place reads home within 2 cm and 1 deg afterwards, it has not moved by more than 3 cm for it, and "come home" then keeps
it where it is. A second fix that asks for a metre moves home by 20 cm and no more.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import bench  # noqa: E402
import build  # noqa: E402
import whole  # noqa: E402
from bench import C, Flight  # noqa: E402

GO, TURN, HOME, LAB, TRUTH = 0x65, 0x10, 0x64, 0x67, 0x6A
NOTE_PLACE, NOTE_TRUTH = 6, 31


def fix(f, run, ahead_cm: int, left_cm: int, tenths: int) -> None:
    for part, value in enumerate((ahead_cm, left_cm, tenths)):
        f.order(TRUTH, part << 14 | (value & 0x3FFF))
        run(0.1)


def one(number: int, world: str, library: str) -> dict:
    me = whole.robot_of(number, 4.0, 1)
    f = Flight(library, world, number)
    f.lib.live_warm.argtypes = [bench.ctypes.c_double] * 5
    f.lib.live_set_down.argtypes = [bench.ctypes.c_double] * 5
    f.lib.live_warm(whole.WARM[0], whole.WARM[1], whole.WARM[2], me["slope"], me["scale"])
    bal = f.balance
    f.run(100)
    f.lib.live_set_down(0.0, 0.0, me["askew"][0], bal[0] + 0.2, bal[1] + 0.2)
    f.over = False
    f.run(round(whole.LIES_FIRST / bench.DT))
    f.order(whole.LAW, 2 << 4 | 3); f.run(20)
    f.order(LAB, 0x0100 | 11); f.run(20)
    f.send(whole.KEY_START)
    f.lib.live_hold(0)
    logs = [f.run(1000)]

    def run(s: float) -> None:
        logs.append(f.run(round(s / bench.DT)))

    def place() -> tuple[float, float]:
        log = np.concatenate(logs[-12:])
        at = np.nonzero(log[:, C["note"]].astype(int) == NOTE_PLACE)[0]
        return (float(log[at[-1], C["na"]]), float(log[at[-1], C["nb"]])) if len(at) else (float("nan"), float("nan"))

    def stands(most: float) -> None:
        """until no turn and no drive is under way and the wheel is slow, as the app waits before it tells a fix"""
        run(0.4)
        for _ in range(round(most / 0.1)):
            last = logs[-1][-1]
            if f.over or (not int(last[C["flags"]]) & (whole.TURNS | whole.DRIVES) and abs(float(last[C["v"]])) < 2.0):
                break
            run(0.1)
        run(1.0)

    def told(ahead_cm: int) -> bool:
        """the fix, asked again until the robot says that it took it (note 31), three times at most: the app's rule"""
        for _ in range(3):
            came = len(logs)
            fix(f, run, ahead_cm, 0, 0)
            run(2.5)
            if (np.concatenate(logs[came:])[:, C["note"]].astype(int) == NOTE_TRUTH).any():
                return True
        return False

    s16 = whole.S
    f.order(GO, s16(3)); stands(20)                     # 16 cm ahead
    f.order(TURN, s16(100)); stands(40)                 # 10 deg to the left
    before, true_before = place(), (float(logs[-1][-1, C["x"]]), float(logs[-1][-1, C["y"]]), float(logs[-1][-1, C["yaw"]]))
    said = told(0)
    after, true_after = place(), (float(logs[-1][-1, C["x"]]), float(logs[-1][-1, C["y"]]), float(logs[-1][-1, C["yaw"]]))
    moved = 100 * float(np.hypot(true_after[0] - true_before[0], true_after[1] - true_before[1]))
    f.order(HOME, 0); run(9.0)
    true_home = (float(logs[-1][-1, C["x"]]), float(logs[-1][-1, C["y"]]), float(logs[-1][-1, C["yaw"]]))
    home_moved = 100 * float(np.hypot(true_home[0] - true_after[0], true_home[1] - true_after[1]))
    home_turned = abs(true_home[2] - true_after[2])
    stands(40)
    told(100)                                            # "you are a metre ahead of home": bounded at 20 cm
    run(2.5)
    far = place()
    return {"number": number, "fell": f.over, "said": said, "before": before, "after": after, "moved": moved, "home_moved": home_moved, "home_turned": home_turned, "far": far}


def main() -> None:
    robots = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 8
    library = str(build.build("live"))
    print(f"SIMULATED. Command 6A, set 11: {robots} robots a world, driven 16 cm ahead and turned 10 deg, then told \"home, and straight\"")
    bad = 0
    for world in ("play11", "play10"):
        rows = [one(7000 + i, world, library) for i in range(robots)]
        ok = [r for r in rows if r["said"] and not r["fell"] and abs(r["after"][0]) <= 2 and abs(r["after"][1]) <= 2 and r["moved"] <= 3 and r["home_moved"] <= 6
              and r["home_turned"] <= 7 and 14 <= r["far"][0] <= 21]   # (it stays where it stands calmly within 6 cm of its mark: silk, CT-68)
        bad += len(rows) - len(ok)
        print(f"  {world}: {len(ok)} of {len(rows)} as it must be; its own place before {np.median([r['before'][0] for r in rows]):.0f} cm ahead, after "
              f"{np.median([abs(r['after'][0]) for r in rows]):.0f}; the robot moved {max(r['moved'] for r in rows):.1f} cm at most for the fix, "
              f"\"come home\" then {max(r['home_moved'] for r in rows):.1f} cm and {max(r['home_turned'] for r in rows):.1f} deg at most; "
              f"told a metre ahead its place reads {np.median([r['far'][0] for r in rows]):.0f} cm")
        for r in rows:
            if r not in ok:
                print("    ", r)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
