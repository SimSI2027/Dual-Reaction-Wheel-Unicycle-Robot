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


# ---- Flight 10 (F25, firmware 3.4.0; F26: 3.5.0's; docs/firmware/FLIGHT-10.md): three long runs, one start each, in blocks. The app's are TestPattern.cs, Flight10Day. ----
# A block is said aloud, stands 2 s, tells its laws and its set, makes its moves and comes home: the place is put right before the next one begins.
# In the app a run that a fall or a stop ended goes on at the next block once the robot is stood up; here a robot that falls is counted and its run ends.


def block(name: str, turns: int, drives: int, hold: int, *moves: dict) -> list[dict]:
    return [{"mark": name}, {"stand": 2}, law(turns, drives), {"hold": hold}, {"radius": 0}, *moves, {"rolled": 1}, {"home": 1}]


HOME = [{"rolled": 1}, {"home": 1}]
STOPS = [x for t in (1.4, 1.8, 2.2, 2.6) for x in (roll(40, t), roll(-10, 1.0), PUSH, *HOME)]                     # full speed, then the order to go back: the wheel turns round as hard as it can
# The floor is 3.3 m ahead and 1.0 m to the left of "back right", a foot from the wall on the right (simulated, 9 in 10; the numbers are in docs/firmware/FLIGHT-10.md):
# three laps and home, twice, each begun a step to the left (three laps drift 40 to 50 cm to the right); no push between two arcs (it twists the body, and the arc after it is
# measured from there); the slalom comes home by "come home", not 2 m backwards along a heading that an arc cut short has left tens of degrees off (1.0 to 1.4 m to the side);
# a curve after 42 cm, not 62 (it ended 1.0 to 1.2 m to the left); the eight and the circles begin a step to the left (a circle that its wheels cut short rolls out to the right).
STEP = [{"turn": 90}, {"dist": 8}, {"turn": -90}]
LAPS = [x for _ in range(3) for x in (roll(28, 1.6), PUSH, PUSH, {"rolled": 1}, roll(-28, 1.6), PUSH, PUSH, {"rolled": 1})]
TO_AND_FRO = [*STEP, *LAPS, *HOME, *STEP, *LAPS]
SLALOM = [{"radius": 30}, roll(12, 0.6), {"arc": 45}, {"arc": -90}, {"arc": 90}, {"arc": -45}, PUSH, *HOME]
CURVES = [x for r in (20, 15) for x in ({"radius": r}, roll(8, 0.7), {"arc": 90}, PUSH, *HOME)]
EIGHT = [{"turn": 90}, {"dist": 7}, {"turn": -90}, roll(8, 0.3), {"arc": 360}, {"arc": -360}, *HOME]
# Run B's eight (F26): a shorter step to the left and a shorter drive. Under set 6 a full circle is cut before it begins to what its wheels can pay (about 150 of 360 deg), the drive rolls out
# where that leaves it, and with run A's eight the block was 114 cm wide to the left in 9 of 10 (the landing has 100).
EIGHT_B = [{"turn": 90}, {"dist": 5}, {"turn": -90}, roll(6, 0.3), {"arc": 360}, {"arc": -360}, *HOME]
CIRCLES = [x for r in (20, 15) for x in ({"radius": r}, {"turn": 90}, {"dist": 6}, {"turn": -90}, roll(10, 0.3), {"arc": 360}, *HOME)]
SPOT = [{"turn": 90}, {"turn": -180}, {"turn": 90}, {"turn": 360}, {"turn": -360}]                              # calm for the drive's motor between two fast blocks
ORDERS = orders(5)[3:-2]                                                                                          # flight 9's orders, without their beginning and their way home
RIDE = [roll(28, 1.6), PUSH, {"rolled": 1}, roll(-28, 1.6), *HOME, *SLALOM, {"turn": 360}, {"radius": 20}, roll(8, 0.7), {"arc": 90}, *HOME,
        roll(40, 2.2), roll(-10, 1.0), PUSH, *HOME]                # (without the eight: with it the ride was 1.4 m wide in 9 of 10, and the landing is 1.3)


FLIGHT10 = {
    "A: at speed": [{"stand": 2}, *block("hard stops", 1, 3, 5, *STOPS), *block("turns on the spot", 3, 1, 5, *SPOT), *block("to and fro", 1, 3, 5, *TO_AND_FRO),
                    *block("the slalom", 2, 3, 5, *SLALOM, *SLALOM, *SLALOM), *block("tight curves", 2, 3, 5, *CURVES, *CURVES), *block("turns on the spot", 3, 1, 5, *SPOT),
                    *block("the eight", 3, 3, 5, *EIGHT, *EIGHT), *block("circles", 1, 3, 5, *CIRCLES), {"stand": 1}],
    # F26 (3.5.0; the owner: "run B flies set 5 and set 6 in pairs (5, 6, 6, 5) on the slalom, tight curves and the eight"). Until then: the orders and the turning under sets 5, 4, 4, 5.
    "B: the rules and the law": [{"stand": 2}, *[x for hold in (5, 6, 6, 5) for x in (*block(f"the slalom, set {hold}", 2, 3, hold, *SLALOM, *SLALOM), *block(f"tight curves, set {hold}", 2, 3, hold, *CURVES),
                                                                                      *block(f"the eight, set {hold}", 3, 3, hold, *EIGHT_B))], {"stand": 1}],
    "C: the free ride": [{"stand": 2}, *[x for k in range(5) for x in (*block("the ride", 2, 3, 5, *RIDE), *(block("turns on the spot", 3, 1, 5, *SPOT) if k < 4 else []))], {"stand": 1}],
}


# ---- Flight 11 (F27, firmware 3.6.0; docs/firmware/FLIGHT-11.md): three long runs under set 7; the slalom also under set 5, in pairs. The app's: TestPattern.cs, Flight11Day. ----
# Begun "back, in the middle": 65 cm from either side wall, half a metre in front of the wall behind (3.15 m ahead). Every figure is flown to the left and to the right
# (as many turns one way as the other in each block: a gyro whose scale is off then adds nothing up); no push between two arcs; the long legs are 1.66 m, not 2.08.
def mirror(steps: list[dict]) -> list[dict]:
    return [{**x, **{k: -x[k] for k in ("arc", "turn") if k in x}} for x in steps]


SLALOM_L = [{"radius": 30}, roll(12, 0.6), {"arc": 45}, {"arc": -90}, {"arc": 90}, {"arc": -45}, *HOME]      # (left and right by itself: 135 deg each way)
CURVES_L = [x for r in (20, 15) for x in ({"radius": r}, roll(6, 0.5), {"arc": 90}, *HOME)]                # (31 cm, not 42: what is left after the arc rolls out sideways)
EIGHT_11 = [{"turn": -90}, {"dist": 3}, {"turn": 90}, {"radius": 15}, roll(6, 0.3), {"arc": 360}, {"arc": -360}, *HOME]   # (16 cm to the right first: its first circle lies to the left)                                              # from the middle: no step to the side first
CIRCLE_L = [{"radius": 20}, roll(10, 0.3), {"arc": 360}, *HOME]
STOPS_11 = [x for t in (1.4, 1.8, 2.2) for x in (roll(32, t), roll(-10, 1.0), *HOME)]
LAPS_11 = [x for _ in range(2) for x in (roll(28, 1.6), PUSH, {"rolled": 1}, roll(-28, 1.6), PUSH, {"rolled": 1})]
RIDE_L = [roll(28, 1.6), {"rolled": 1}, roll(-28, 1.6), *HOME, *SLALOM_L, {"turn": 360}, {"radius": 20}, roll(6, 0.5), {"arc": 90}, *HOME, roll(32, 2.2), roll(-10, 1.0), *HOME]
FLIGHT11 = {
    "A: arcs and room": [{"stand": 2}, *block("turns on the spot", 3, 1, 7, *SPOT), *block("the slalom", 2, 3, 7, *SLALOM_L, *SLALOM_L, *SLALOM_L),
                         *block("tight curves", 2, 3, 7, *CURVES_L, *mirror(CURVES_L)), *block("to and fro", 1, 3, 7, *LAPS_11, *HOME, *LAPS_11),
                         *block("hard stops", 1, 3, 7, *STOPS_11), *block("the eight", 3, 3, 7, *EIGHT_11), *block("circles", 1, 3, 7, *CIRCLE_L, *mirror(CIRCLE_L)), {"stand": 1}],
    "B: set 7 and set 5": [{"stand": 2}, *[x for hold in (7, 5, 5, 7) for x in block(f"the slalom, set {hold}", 2, 3, hold, *SLALOM_L, *SLALOM_L)], *block("turns on the spot", 3, 1, 7, *SPOT),
                           *block("tight curves", 2, 3, 7, *CURVES_L, *mirror(CURVES_L)), {"stand": 1}],
    "C: the free ride": [{"stand": 2}, *[x for k in range(4) for x in (*block("the ride", 2, 3, 7, *(RIDE_L if k % 2 == 0 else mirror(RIDE_L))), *(block("turns on the spot", 3, 1, 7, *SPOT) if k < 3 else []))], {"stand": 1}],
}


def flight10(worlds: str, robots: int, only: list[str] | None, wrong: bool, table: dict | None = None, hold: int | None = None) -> int:
    import os

    os.environ["FLY_RUN_S"] = "720"            # the owner's approval of 2026-12-29: "One run may last up to 12 minutes"
    import fly
    from monte_carlo import fwcore

    library = str(fwcore.build(fwcore.FW / "build" / "model-day"))
    day = {k: v for k, v in (table or FLIGHT10).items() if not only or any(x in k for x in only)}
    if hold is not None:
        day = {k: [{"hold": hold} if "hold" in x else x for x in v] for k, v in day.items()}
    for world in worlds.split(","):
        rows = fly.fly(day, library, world, robots)
        print(f"== {world}, SIMULATED, {robots} robots" + (f", every block under set {hold}" if hold is not None else ""))
        for name in day:
            r = [x for x in rows if x["pattern"] == name]
            whole = [x for x in r if x["how"] == "whole"]
            right, asked = sum(x["score"][0] for x in r), sum(x["score"][1] for x in r)
            room = np.array([x["room"] for x in r])
            marks = [m for x in r for m in x["marks"][1:]]
            off = np.array([np.hypot(m[2], m[3]) for m in marks]) if marks else np.zeros(1)
            faces = np.array([abs((m[4] + 180.0) % 360.0 - 180.0) for m in marks]) if marks else np.zeros(1)
            wound = np.array([abs(m[5]) for m in marks]) if marks else np.zeros(1)
            duty = np.array([x["duty"] for x in r if "duty" in x])
            print(f"{name:18s} whole {len(whole)} of {len(r)}, fell {sum(x['fell'] for x in r)}; {fly.mid([x['seconds'] for x in whole], 0)} s; score {100 * right / max(1, asked):.0f} of 100 ({asked / max(1, len(r)):.0f} orders); "
                  f"above 0.3 m/s {fly.mid([x['fast_s'] for x in whole], 0)} s, top {fly.mid([x['top'] for x in whole], 2)} m/s; leans {fly.mid([x['lean'] for x in r])} deg sideways, {fly.mid([x['tips'] for x in r])} front to back; wheels {fly.mid([x['wheels'] for x in r], 0)}")
            print(f"{'':18s} the floor it uses: {room[:, 1].max():.0f} cm ahead, {-room[:, 0].min():.0f} behind, {room[:, 3].max():.0f} left, {-room[:, 2].min():.0f} right (the worst robot); "
                  f"as a block begins it is truly {np.median(off):.0f} cm from its start (9 in 10: {np.percentile(off, 90):.0f}, worst {off.max():.0f}), faces {np.median(faces):.0f} deg off ({np.percentile(faces, 90):.0f}, {faces.max():.0f}), "
                  f"A + B at {np.median(wound):.0f} ({np.percentile(wound, 90):.0f}); PWM (root mean square) {np.median(duty[:, 0]):.0f}, {np.median(duty[:, 1]):.0f} and the drive {np.median(duty[:, 2]):.0f}")
            print(f"{'':18s} standing: jagged {sum(x.get('jagged', 0) for x in r):.0f} of {sum(x.get('stood', 0) for x in r):.0f} s ({100 * sum(x.get('jagged', 0) for x in r) / max(1, sum(x.get('stood', 0) for x in r)):.0f} %); "
                  f"the old law took it back {sum(x.get('back', 0) for x in r) / max(1, len(r)):.1f} times a run; 'a wall' was said {sum(x.get('walls', 0) for x in r)} times in {len(r)} runs (there is none)")
            names = list(dict.fromkeys(b[0] for x in r for b in x["rooms"]))
            for what in names:
                b = np.array([b[1:] for x in r for b in x["rooms"] if b[0] == what])
                print(f"{'':18s}   {what:22s} {np.percentile(b[:, 1], 90):4.0f} ahead (worst {b[:, 1].max():.0f}), {-np.percentile(b[:, 0], 10):4.0f} behind ({-b[:, 0].min():.0f}), {np.percentile(b[:, 3], 90):4.0f} left ({b[:, 3].max():.0f}), {-np.percentile(b[:, 2], 10):4.0f} right ({-b[:, 2].min():.0f})")
            for x in r:
                if x["how"] != "whole" or wrong and x["score"][2]:
                    at = [m[0] for m in x["marks"] if m[1] <= x["seconds"]]
                    print(f"    robot {x['robot']}: {x['how']} in the block \"{at[-1] if at else '-'}\" after {x['seconds']:.0f} s, reason {x['reason']}" + (f"; {'; '.join(x['score'][2][:6])}" if wrong else ""))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--world", default="play", help="new, play, quick, old, or several with commas between")
    ap.add_argument("--robots", type=int, default=16)
    ap.add_argument("--only", action="append")
    ap.add_argument("--hold", type=int, help="every run with this set in place of its own (2: the algorithm of 3.2.0)")
    ap.add_argument("--wrong", action="store_true", help="say what was wrong in each run")
    ap.add_argument("--flight10", action="store_true", help="flight 10's three long runs in place of flight 9's day")
    ap.add_argument("--flight11", action="store_true", help="flight 11's three long runs (3.6.0, set 7)")
    args = ap.parse_args()
    if args.flight10 or args.flight11:
        return flight10(args.world, args.robots, args.only, args.wrong, FLIGHT11 if args.flight11 else None, args.hold)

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
