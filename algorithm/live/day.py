# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Flight 9's day with firmware 3.3.0 (docs/firmware/FLIGHT-9.md), flown on simulated robots, and its score. SIMULATED; nothing here talks to a robot.

    python algorithm/live/day.py                       # 16 robots up to 20 % off, the model with play
    python algorithm/live/day.py --world quick,old --robots 24 --only curves --only circles

The steps are those of the app (TestPattern.cs, Flight9Day), whose last stand is 6 s since F24b (the end beeps); here it is 1 or 2 s, as the table in FLIGHT-9.md was made. The score is the app's (OrderScore.cs): an order is done right if within 1.0 s the wheel rolls at 0.08 m/s
the way it was told, or the body has turned by 3 deg; if it ends within 6 cm or 6 deg (one that the next order cut off, and a drive with an arc in it, by its start alone);
and if the robot does not fall or stop in it.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "algorithm"), str(ROOT / "firmware" / "scripts"), str(ROOT / "firmware" / "tests" / "model")]

import f20  # noqa: E402

law = f20.law
QUARTER = 0.052                        # m


def roll(quarters: int, seconds: float) -> dict:
    return {"roll": quarters, "then": seconds}


PUSH = {"push": 1, "then": 0.5}
END = [{"rolled": 1}, {"stand": 1}, {"home": 1}, {"stand": 1}]


def begin(turns: int, drives: int, hold: int) -> list[dict]:
    return [{"stand": 4}, law(turns, drives), {"hold": hold}]


def orders(hold: int) -> list[dict]:
    return [*begin(3, 3, hold), {"stand": 2}, roll(12, 0.6), roll(-12, 1.0), roll(12, 1.0), {"rolled": 1}, {"turn": 90}, {"turn": -180}, {"turn": 90}, {"dist": 10}, {"dist": -10},
            {"stand": 0.4}, roll(14, 0.8), {"arc": 45}, {"rolled": 1}, {"turn": -45}, {"dist": -8}, {"turn": -90}, {"turn": 90}, {"home": 1}, {"stand": 2}]


DAY = {
    "orders, set 2": orders(2),
    "orders, set 4": orders(4),
    "to and fro": [*begin(1, 3, 4), *[x for _ in range(6) for x in (roll(28, 1.6), PUSH, PUSH, {"rolled": 1}, roll(-28, 1.6), PUSH, PUSH, {"rolled": 1})], *END],
    "hard stops": [*begin(1, 3, 4), *[x for t in (1.4, 1.8, 2.2, 2.6, 2.6) for x in (roll(40, t), roll(-20, 2.0), PUSH, *END)]],
    "the slalom at speed": [*begin(2, 3, 4), *[x for _ in range(3) for x in ({"radius": 30}, roll(20, 0.6), {"arc": 45}, {"arc": -90}, PUSH, {"arc": 90}, {"arc": -45}, roll(-40, 2.2), PUSH, *END)]],
    "curves at speed": [*begin(2, 3, 4), *[x for r in (20, 20, 15, 15) for x in ({"radius": r}, roll(12, 1.1), {"arc": 90}, PUSH, *END)]],
    "the eight at speed": [*begin(3, 3, 4), *[x for _ in range(3) for x in ({"turn": 90}, {"dist": 8}, {"turn": -90}, roll(8, 0.3), {"arc": 360}, {"arc": -360}, *END)]],
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--world", default="play", help="new, play, quick, old, or several with commas between")
    ap.add_argument("--robots", type=int, default=16)
    ap.add_argument("--only", action="append")
    ap.add_argument("--hold", type=int, help="every run with this set in place of its own (2: the algorithm of 3.2.0)")
    ap.add_argument("--wrong", action="store_true", help="say what was wrong in each run")
    args = ap.parse_args()

    import fly
    from monte_carlo import fwcore

    library = str(fwcore.build(fwcore.FW / "build" / "model-day"))
    day = {k: v for k, v in DAY.items() if not args.only or any(x in k for x in args.only)}
    if args.hold is not None:
        day = {k: [{"hold": args.hold} if "hold" in x else x for x in v] for k, v in day.items() if k != "orders, set 2"}
    for world in args.world.split(","):
        began = time.time()
        rows = fly.fly(day, library, world, args.robots)
        print(f"== {world}")
        for name in day:
            r = [x for x in rows if x["pattern"] == name]
            whole = [x for x in r if x["how"] == "whole"]
            right, asked = sum(x["score"][0] for x in r), sum(x["score"][1] for x in r)
            room = np.array([x["room"] for x in whole]) if whole else np.zeros((1, 4))
            print(f"{name:24s} whole {len(whole)} of {len(r)}, fell {sum(x['fell'] for x in r)}; score {100 * right / max(1, asked):.0f} of 100 ({asked / max(1, len(r)):.0f} orders a run); {fly.mid([x['seconds'] for x in whole], 0)} s; "
                  f"above 0.3 m/s {fly.mid([x['fast_s'] for x in whole], 0)} s, top {fly.mid([x['top'] for x in whole], 2)} m/s; leans {fly.mid([x['lean'] for x in r])} deg sideways, {fly.mid([x['tips'] for x in r])} front to back; "
                  f"wheels {fly.mid([x['wheels'] for x in r], 0)}; floor {np.percentile(room[:, 1], 90):.0f} ahead, {-np.percentile(room[:, 0], 10):.0f} behind, {np.percentile(room[:, 3], 90):.0f} left, {-np.percentile(room[:, 2], 10):.0f} right (cm, 9 in 10)", flush=True)
            for x in r:
                if x["how"] != "whole" or args.wrong and x["score"][2]:
                    print(f"    robot {x['robot']}: {x['how']} in step {x['step']} {day[name][min(x['step'], len(day[name]) - 1)]} after {x['seconds']:.0f} s, reason {x['reason']}" + (f"; {'; '.join(x['score'][2])}" if args.wrong else ""))
        print(f"   {time.time() - began:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
