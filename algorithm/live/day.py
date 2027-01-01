# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Flight 9's day with firmware 3.3.0 (docs/firmware/history/FLIGHT-9.md), flown on simulated robots, and its score. SIMULATED; nothing here talks to a robot.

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


# ---- Flight 10 (F25, firmware 3.4.0; F26: 3.5.0's; docs/firmware/history/FLIGHT-10.md): three long runs, one start each, in blocks. The app's are TestPattern.cs, Flight10Day. ----
# A block is said aloud, stands 2 s, tells its laws and its set, makes its moves and comes home: the place is put right before the next one begins.
# In the app a run that a fall or a stop ended goes on at the next block once the robot is stood up; here a robot that falls is counted and its run ends.


def block(name: str, turns: int, drives: int, hold: int, *moves: dict) -> list[dict]:
    return [{"mark": name}, {"stand": 2}, law(turns, drives), {"hold": hold}, {"radius": 0}, *moves, {"rolled": 1}, {"home": 1}]


HOME = [{"rolled": 1}, {"home": 1}]
STOPS = [x for t in (1.4, 1.8, 2.2, 2.6) for x in (roll(40, t), roll(-10, 1.0), PUSH, *HOME)]                     # full speed, then the order to go back: the wheel turns round as hard as it can
# The floor is 3.3 m ahead and 1.0 m to the left of "back right", a foot from the wall on the right (simulated, 9 in 10; the numbers are in docs/firmware/history/FLIGHT-10.md):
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


# ---- Flight 11 (F27, firmware 3.6.0; docs/firmware/history/FLIGHT-11.md): three long runs under set 7; the slalom also under set 5, in pairs. The app's: TestPattern.cs, Flight11Day. ----
# Begun "back, in the middle": 65 cm from either side wall, half a metre in front of the wall behind (3.15 m ahead). Every figure is flown to the left and to the right
# (as many turns one way as the other in each block: a gyro whose scale is off then adds nothing up); no push between two arcs; the long legs are 1.66 m, not 2.08.
def mirror(steps: list[dict]) -> list[dict]:
    return [{**x, **{k: -x[k] for k in ("arc", "turn") if k in x}} for x in steps]


SLALOM_L = [{"radius": 30}, roll(12, 0.6), {"arc": 45}, {"arc": -90}, {"arc": 90}, {"arc": -45}, *HOME]      # (left and right by itself: 135 deg each way)
CURVES_L = [x for r in (20, 15) for x in ({"radius": r}, roll(6, 0.5), {"arc": 90}, *HOME)]                # (31 cm, not 42: what is left after the arc rolls out sideways)
EIGHT_11 = [{"turn": -90}, {"dist": 2}, {"turn": 90}, {"radius": 15}, roll(6, 0.3), {"arc": 360}, {"arc": -360}, *HOME]   # (10 cm to the right first: its first circle lies to the left)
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


# ---- Flight 12, the breaking point (F28, firmware 3.7.0; docs/firmware/history/FLIGHT-12.md). The app's: TestPattern.cs, Flight12Day. Every run begins at the rear centre. ----
# Run A: the best of set 8 at speed (it begins with the drive's sound at 20 and at 10 kHz). Run B, the limit run: five ladders, each rung a block of its own that
# tells its limit (command 69), does its trick, ends the limit and comes home; in the app a ladder ends once it broke off twice. Run C: the free ride, leaning at
# 80 % of what B held (here: of what the simulated ladders held in 9 of 10 robots).
def limit(what: int, value: int) -> dict:
    return {"limit": (what, value)}


FREE = limit(0, 0)
SET = 8


def rung(name: str, turns: int, drives: int, *moves: dict) -> list[dict]:
    return [{"mark": name}, {"stand": 2}, law(turns, drives), {"hold": SET}, {"radius": 0}, *moves, {"rolled": 1}, FREE, {"home": 1}]


STOP_12 = [roll(32, 1.6), roll(-10, 1.0)]                                          # full speed, then the order to go back
LONG_12 = [roll(32, 2.4), {"rolled": 1}, roll(-28, 1.5), roll(14, 1.6)]            # out, back at full speed, and in the middle of that the order forward: one long lean
CIRCLE_12 = [roll(6, 0.3), {"arc": 360}]
AHEAD_12 = {"dist": 6}
# F28, part D: the wheels' purse is planned before a circle begins. A full circle to the left takes A + B down by 60 to 150 units and one to the right takes it up by 130
# to 200 (the pull of rolling ahead is on top of it), and the wheels have 160 to 170 either way: begun from where the move before left them, 14 and 15 of 64 simulated
# circles came round whole. A half turn on the spot the other way first winds A + B about 100 units to the far side: 41 and 48 of 64 (a full turn the other way: 45 and
# 49; a quarter turn: 26 and 31). So a circle is begun 83 cm ahead, with a half turn the other way: it then faces the start, and comes round towards it.
FAR_12 = {"dist": 16}


def wound(*moves: dict) -> list[dict]:
    """A circle to the left, its wheels wound first: ahead, a half turn to the right on the spot, then the moves."""
    return [FAR_12, {"turn": -180}, *moves]


# The gate after part 4: a stop that fails ends at the wheel-speed stop rolling backwards at 0.7 to 0.86 m/s, 60 to 84 cm behind where it began, and the wall behind
# the start is 50 cm away. So a stop begins 62 cm ahead (run C's; a ladder's: below), and its limit is told there, standing.
BACK_12 = {"dist": 12}
# The owner, 2026-12-31: in a limit run the wheel-speed stop is at 95 and 70 counts a tick, not 70 and 52. A stop that fails now rolls back faster and further before
# something ends it (0.95 to 0.99 m/s; begun 62 cm ahead it came 58 to 60 cm behind the start, simulated). So a ladder's stop begins 125 cm ahead.
BACK_B12 = {"dist": 24}
# To lean back the wheel first runs ahead, by about 2.5 counts a tick for each degree. Until the owner's decision of 2026-12-31 the wheel-speed stop ended most rungs
# (SF-5: 52 counts a tick for half a second, 70 for a twentieth); with a limit run's 70 and 95 the body does, or the motor at its end. The stop is also flown from a
# slow roll (driving law 2, 0.33 m/s), where the wheel has room for more lean.
LADDERS = {
    "the hard stop": [(f"{v} degrees", rung(f"the hard stop, {v} degrees", 1, 3, BACK_B12, limit(1, v), *STOP_12)) for v in (12, 14, 16, 18, 20)],
    "the slow stop": [(f"{v} degrees", rung(f"the slow stop, {v} degrees", 1, 2, BACK_B12, limit(1, v), *STOP_12)) for v in (14, 17, 20, 23)],   # (26: as 23, simulated; the run has twelve minutes)
    "the long lean": [(f"{v} degrees", rung(f"the long lean, {v} degrees", 1, 3, limit(1, v), *LONG_12)) for v in (12, 14, 16, 18, 20)],
    "the circle at speed": [(f"{v} degrees", rung(f"the circle at speed, {v} degrees", 1, 3, *wound({"radius": 20}, limit(2, v), *CIRCLE_12))) for v in (8, 10, 11)],
    "the tightest circle": [(f"{r} cm", rung(f"the tightest circle, {r} centimetres", 1, 3, *mirror(wound({"radius": r}, limit(2, v), *CIRCLE_12))))
                            for r, v in ((15, 14), (12, 18))],     # (to the right: the ladder before it turns left; the lean is the speed's, and the wheel-speed stop bounds that)
    "the catch": [(f"{v / 10:.0f} degrees", rung(f"the catch, {v / 10:.0f} degrees", 1, 1, limit(3, v), {"stand": 3}, limit(3, v), {"stand": 3})) for v in (30, 40, 50, 60, 70, 80, 100)],
}
SOUND_12 = [roll(16, 1.4), {"rolled": 1}, roll(-16, 1.4), {"rolled": 1}]
# A curve of 90 deg at 0.5 m/s rolls out 60 to 70 cm to its side (simulated), and the landing has 65: a step of 21 cm to the other side first.
CURVES_12 = [x for r in (20, 15) for x in ({"turn": -90}, {"dist": 4}, {"turn": 90}, {"radius": r}, roll(6, 0.5), {"arc": 90}, *HOME)]
CIRCLES_12 = [x for r in (20, 15) for x in (*wound({"radius": r}, *CIRCLE_12), *HOME)]
CIRCLES_12_R = mirror(CIRCLES_12)
SPIRAL_12 = [*wound({"radius": 20}, roll(8, 0.3), {"arc": 360, "more": True}, {"arc": 360}), *HOME]      # two circles as one arc: it gets faster round them, and leans more
# The ride: its full turn on the spot winds the wheels for a circle the other way (part D), 31 cm ahead; its stop begins 62 cm ahead (the gate).
RIDE_12 = [roll(28, 1.6), {"rolled": 1}, roll(-28, 1.6), *HOME, *SLALOM_L, AHEAD_12, {"turn": 360}, *mirror([{"radius": 20}, *CIRCLE_12]), *HOME,
           BACK_12, *STOP_12, *HOME, *LONG_12, *HOME]


def told(limits: list[dict], steps: list[dict]) -> list[dict]:
    """The limits at the beginning and again after every "come home" but the last: the way home ends a limit run (3.7.0, the gate)."""
    last = max(k for k, x in enumerate(steps) if "home" in x)
    return [*limits, *[y for k, x in enumerate(steps) for y in ((x, *limits) if "home" in x and k != last else (x,))]]


def flight12(held: tuple[int, int] = (0, 0)) -> dict:
    """held: the degrees run C leans by front to back and into an arc (0: no limit is told, as when run B held nothing)."""
    limits = [limit(1, held[0])] if held[0] else []
    limits += [limit(2, held[1])] if held[1] else []
    return {
        "A: the best of set 8": [{"stand": 2}, *block("the sound at 20 kilohertz", 1, 3, SET, {"pwm": 20}, *SOUND_12), *block("the sound at 10 kilohertz", 1, 3, SET, {"pwm": 10}, *SOUND_12),
                                 *block("hard stops", 1, 3, SET, {"pwm": 20}, *[x for _ in range(3) for x in (*STOP_12, *HOME)]), *block("the long lean", 1, 3, SET, *LONG_12, *HOME, *LONG_12),
                                 *block("the slalom", 2, 3, SET, *SLALOM_L, *SLALOM_L), *block("tight curves", 2, 3, SET, *CURVES_12, *mirror(CURVES_12)), *block("turns on the spot", 3, 1, SET, *SPOT),
                                 *block("circles to the left", 1, 3, SET, *CIRCLES_12), *block("circles to the right", 1, 3, SET, *CIRCLES_12_R),
                                 *block("the spiral", 1, 3, SET, {"turn": 90}, {"dist": 4}, {"turn": -90}, *SPIRAL_12, {"turn": -90}, {"dist": 4}, {"turn": 90}, *mirror(SPIRAL_12)), {"stand": 1}],   # (each reaches 70 to 100 cm to its side on 64 other robots: a step of 21 cm the other way first; the second attack)
        "B: the limit run": [{"stand": 2}, *[x for rungs in LADDERS.values() for _, steps in rungs for x in steps], {"stand": 1}],
        "C: the free ride": [{"stand": 2}, *[x for k in range(2) for x in (*block("the ride", 2, 3, SET, *told(limits, RIDE_12 if k % 2 == 0 else mirror(RIDE_12))),
                                                                              *(block("turns on the spot", 3, 1, SET, *SPOT) if k < 1 else []))], {"stand": 1}],
    }


def ladders(worlds: str, robots: int, only: list[str] | None) -> int:
    """Each rung by itself, from switch-on and one drive out and back (in which the robot learns its own lean): how many of the robots it breaks."""
    import os

    os.environ["FLY_RUN_S"] = "720"
    import fly
    from monte_carlo import fwcore

    library = str(fwcore.build(fwcore.FW / "build" / "model-day"))
    first = [{"stand": 3}, law(1, 3), {"hold": SET}, {"dist": 16}, {"dist": -16}]
    table = {f"{ladder}: {name}": [*first, *steps, {"stand": 1}] for ladder, rungs in LADDERS.items() if not only or any(x in ladder for x in only) for name, steps in rungs}
    for world in worlds.split(","):
        rows = fly.fly(table, library, world, robots)
        print(f"== {world}, SIMULATED, {robots} robots, set {SET}: each rung by itself. A ladder ends in the app once it broke off twice.")
        for name in table:
            r = [x for x in rows if x["pattern"] == name]
            room = np.array([x["room"] for x in r])
            print(f"{name:42s} fell {sum(x['fell'] for x in r):2d} of {len(r)}, whole {sum(x['how'] == 'whole' for x in r):2d}; leans {fly.mid([x['lean'] for x in r])} deg sideways (most {max(x['lean'] for x in r):.1f}), "
                  f"{fly.mid([x['tips'] for x in r])} front to back (most {max(x['tips'] for x in r):.1f}); top {fly.mid([x['top'] for x in r], 2)} m/s; wheels {fly.mid([x['wheels'] for x in r], 0)}; "
                  f"floor {room[:, 1].max():.0f} ahead, {-room[:, 0].min():.0f} behind, {room[:, 3].max():.0f} left, {-room[:, 2].min():.0f} right; "
                  f"ended by {dict(sorted((k, sum(1 for x in r if x['how'] != 'whole' and x['reason'] == k)) for k in {x['reason'] for x in r if x['how'] != 'whole'}))}")
    return 0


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
    ap.add_argument("--flight12", action="store_true", help="flight 12's three long runs (3.7.0, set 8)")
    ap.add_argument("--ladders", action="store_true", help="flight 12's ladders, each rung by itself: where it breaks")
    ap.add_argument("--held", default="0,0", help="flight 12, run C: the degrees it leans by front to back and into an arc (80 %% of what run B held)")
    args = ap.parse_args()
    if args.ladders:
        return ladders(args.world, args.robots, args.only)
    if args.flight10 or args.flight11 or args.flight12:
        held = tuple(int(x) for x in args.held.split(","))
        return flight10(args.world, args.robots, args.only, args.wrong, flight12(held) if args.flight12 else FLIGHT11 if args.flight11 else None, args.hold)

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
