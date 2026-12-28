# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""2.3.0's laws side by side, in simulation: every variant of the turns and of the drives on the same robots. Nothing here touches a robot.

    python firmware/scripts/motion.py                 # 16 robots, all parts (about two minutes)
    python firmware/scripts/motion.py --runs 48 --only drives
    python firmware/scripts/motion.py --flight --runs 48 --json docs/firmware/figures/flight-1-predictions.json
                                                      # the app's five flight patterns, step for step: what FLIGHT-1 predicts, and what
                                                      # flight_report.py holds the real flight against (the same figures, by the same code)

The robots are test_pattern.py's bench robots without a cable, with what the flight of 2026-12-23 showed (F7-LOG): rolling forward pushes the body to the
left, and the reaction wheels pay about 150 units of A + B a metre for holding against it (105 to 190) - the other way round than with the USB cable in, and
a third of it. The floor holds as the fitted tyre says times FLOOR (the law learned a grip of 0.42 to 0.59 on that floor).

Parts (each variant is chosen by command 63 while the robot stands, 3 s after it was let go):
    turns   90 left, 90 right, 45 left, 45 right, 15 left, 15 right, each once the last is over, with every turning law (0 to 3)
    drives  forward 10 s, stand, back 10 s, with every driving law (0 to 3)
    curves  forward and left 6 s, forward and right 6 s, with driving laws 1 to 3
    wall    a cushion 0.5 m ahead that the body's front meets, the stick held forward 8 s, with driving laws 1 to 3
    kerb    the same, but something that stops the wheel dead (the model then has nothing that rights the body: a real kerb is kinder)
    roam    cushions 1.0 m ahead and 1.0 m behind, the app's roam mode (scenario.py's stand-in) for 90 s, with driving laws 1 and 2

Told for each variant: how many robots were stopped by the firmware or fell (a rate, not single robots: question Q71), and the middle and the worst of what
the part is about. Exit status 0 always: this informs, it is no gate.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import os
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

GO = test_pattern.GO
M = 6.652e-5                      # metres a drive count
PER_METRE = (105.0, 190.0)        # A + B units the reaction wheels paid for a metre forward on 2026-12-23
PER_SECOND = (6.0, 9.5)           # flight 1 (2026-12-24): what they paid for a second of rolling, forward +, back -: 6.9 to 8.0 in nine legs, the same at 0.10, 0.2 and
TWIST_MOST = 5.0                  # 0.26 m/s. So the twist grows with the wheel's speed only up to this many counts a tick (0.07 m/s) and is one size beyond
# The floor and the tyre, fitted to flights 1 and 2 with a run held out (F10: fit_flights.py, data pack results/flights-1-2-fit.md), as factors of the bench robot's patch
# (405 deg/s2, 3.3 deg, 64 counts, 2.2 a second). Until F10 (F7's fit to 2026-12-23, fit_flight.py): 0.5, 0.6, 6.0, 0.25, kz 2.6 and no rocking. The real tyre holds 1.7 times
# as hard while the wheel stands, and lets go within 1 mm of rolling on, not 26; a wheel that only rocks to and fro within 2 mm keeps most of its hold.
FLOOR = 0.83                      # of the bench tyre's hold: 334 deg/s2 ...
REACH, COUNTS, VISCOUS = 0.30, 0.25, 0.32   # ... of the twist at which it holds that (1.0 deg), of the rolling that lets a twist go (16 counts), of what it takes for each deg/s (0.71)
ROCKS = float(os.environ.get("MODEL_ROCKS", "35.0"))                      # counts: a wheel that only rocks within so many keeps its patch's twist (dyn.patch's patch_rocks)
SLIDES = float(os.environ.get("MODEL_SLIDES", "0.6"))   # F13 (sweep_cost.py, data pack results/sweep-cost.md): a patch that slides at a brisk sweep's 130 deg/s holds this share of what it
# holds standing, and more the slower it slides (the square of the speed). One number, fitted to what the flown quarter sweeps cost the wheels (flight 3 without its last start: brisk 77 of
# A + B, soft 109; the model until F13: 103 and 123; with it 77 and 105; flight 2's kept sweep 83, with it 82). MODEL_SLIDES=1: the model until F13.
KZ = 3.15                         # deg/s2 the body gets for a unit/s2 of A + B (the bench robots: 2.6)
WANDER, WANDER_HZ = 0.0, 0.5       # deg/s2 and Hz: a twist about the vertical that wanders, for what moves a standing robot's heading and is in no wheel's speed (fit_flights.py, part 2)
# F12 (restless.py, data pack results/restless.md): on the robot the roll and pitch it believes shift with every turn, by the turn's direction, and fade with the accelerometer's
# pull: a gyro whose axes are not quite square reads a part of the turn about the vertical as roll and as pitch (world.raw_sensor, sense.cross). Fitted to the calm seconds of
# flights 1 to 3 with flight 3's last start held out (world.FLOWN). MODEL_CROSS="roll,pitch" sets it for a study; "0,0" is the model as it was until F12.
TURNS = (90, -90, 45, -45, 15, -15)
TURN_NAMES = ("0 soft", "1 brisk", "2 brisk", "3 brisk")   # 2.5.0 (flight 2): the soft turn is the standard, the brisk one beside it; the rolling one is gone (versions.LAWS)
DRIVE_NAMES = ("0 walk", "1 dash", "2 run, holds its line", "3 run, keeps its speed")
CHOSEN_AT = 3.0
CUSHION = 3000.0                  # deg/s2 a metre: a cushion at the body's front (scenario.py, "wall")


def flight_robot(number: int, floor: float = FLOOR, reach: float = REACH, counts: float = COUNTS, viscous: float = VISCOUS, per_metre: tuple | None = None,
                 kz: float = KZ, wander: float = WANDER, rocks: float | None = None):
    """A bench robot without a cable, with the flight's rolling push and floor. The constants can be given: fit_flight.py holds them against the flight."""
    p, extra = test_pattern.bench_robot(number)
    own = np.random.default_rng(910000 + number)
    if per_metre is not None:                                # the model until flight 1: a twist for each metre, whatever the speed (fit_flight.py holds it against 2026-12-23)
        p["side"]["kyv"] = float(own.uniform(*per_metre)) / 29.0   # 29: s2 a metre x deg/s2 per unit/s2 (kz 2.6, a count a tick is 0.0133 m/s)
    else:                                                    # flight 1: a twist of one size while it rolls. 2.6: deg/s2 for a unit/s2 of A + B (kz)
        p["side"]["kyv"] = float(own.uniform(*PER_SECOND)) * 2.6 / TWIST_MOST
        p["side"]["kyv_most"] = TWIST_MOST
    patch = list(p["side"]["patch"])
    patch[0] *= floor * float(own.uniform(0.85, 1.15))
    patch[1] *= reach
    patch[2] *= counts
    patch[3] *= viscous
    p["side"]["patch"] = patch
    p["side"]["kz"] = kz
    p["side"]["patch_rocks"] = ROCKS if rocks is None else rocks
    p["side"]["patch_slides"] = SLIDES
    if wander:
        p["sense"]["wander"] = [wander, 0.0, WANDER_HZ]
    cross = scenario.worlds.FLOWN   # one day's sensor: the roll's part was 1.3, 0.4 and 1.1 times this on the three flight days, the pitch's is known to a half at best
    p["sense"]["cross"] = [cross[0] * float(own.uniform(0.35, 1.5)), cross[1] * float(own.uniform(0.3, 1.7))]
    if os.environ.get("ROBOT_CROSS"):                        # F13 (rule13.py --cross): every robot with the error at one size of the two parts
        size = [float(x) for x in os.environ["ROBOT_CROSS"].split(",")]
        p["sense"]["cross"] = [cross[0] * size[0], cross[1] * size[1]]
    p["sense"]["known"] = list(scenario.worlds.KNOWN)   # what board_config.h has of it from 2.8.0 on (an older firmware is told nothing: fwcore.sensor_known)
    worse = os.environ.get("ROBOT_WORSE", "")                # F12 (search.py): robots worse than any flown one, to prove a choice on
    if worse == "slack" and "slack" in p["pitch"]:
        p["pitch"]["slack"] *= 1.6                           # the drive belt's slack, counts
    elif worse == "shaky":                                   # F14: a drive that breaks away easily and a body that answers it strongly: the robots that shake (shake_sim.py)
        p["pitch"]["us"] *= 0.8
        p["pitch"]["c"] *= 1.1
    elif worse == "slippery":
        patch[0] *= 0.65                                     # what the tyre holds about the vertical
        p["side"]["patch"] = patch
    elif worse == "grippy":                                  # F14: a tyre that takes more of a sweep, as flight 4's floor did (a quarter turn on the spot cost 96 of
        patch[0] *= 1.25                                     # A + B where flight 3's cost 77): the half turns that run out of wheel
        p["side"]["patch"] = patch
    elif worse in ("warm", "low"):                           # F14: motors that give less for the same command: warm (0.85), or on a battery at 22.7 V (0.92; room.py
        less = 0.85 if worse == "warm" else 0.84             # tells the firmware that voltage; F16: 0.84, was 0.92: flown, the wheels gain 8 % less for each volt,
                                                             # results/wheels-high.md). The drive's speed and push for a command, the reaction wheels' push and brake
        for key in ("kv", "c", "cu"):
            p["pitch"][key] *= less
        for key in ("fa", "fb"):
            wheel = list(p["side"][key])
            wheel[0] *= less
            wheel[3] *= less
            p["side"][key] = wheel
    tight(p, number)
    p["place"] = {**p["place"], "arc": 0.0}                  # the fitted plants' curved paths (up to 19 deg a metre, either way) are of days with the cable; what the
    return p, extra                                          # flight's wheels paid for a metre is all in kyv, and has one sign


# F19 (flight 6, 2026-12-27): the tension wheel on the drive belt. The belt has next to no slack, and the drive is harder to turn: 912 to 984 PWM start a standing
# wheel (576 without the wheel), 726 to 775 keep it rolling at 1 to 4 counts a tick (454), and at 4 to 8 counts a tick nothing changed (852 to 907; 842): the tension
# wheel rubs, it does not brake by speed. Fitted by fit_tight.py to flight 6's black boxes alone, measured as slack.py measures a flown one: the slack in counts (least,
# most), and what the drive's static and sliding friction are multiplied by (us, uc), each robot its own within +-8 per cent. MODEL_BELT="loose": the belt as it was
# until flight 6, and the model of every campaign before F19 (the default, so that their numbers stay); "tight": the tension wheel, which is the robot now (the owner, F19:
# campaign19.py flies it first).
# The second fit of F19, "tight" now: **the floor holds the standing wheel.** Flown, the drive wheel stands for 0.4 to 1.0 s at a time under a steady 360 to 540 PWM
# while the body's lean drifts by half a degree: the body is balanced by the motor's torque against a wheel that does not turn, and it rolls on at 1 to 3 counts a
# tick with 650 to 860 PWM. A drive train that sticks in itself (the first fit: us 1.8, uc 2.3, nothing held) cannot do that: its robot falls freely while the wheel
# stands, hops, and rocks 6.1 mm where 1.5 flew. So most of what the tension wheel added is put under the wheel (held: degrees of lean the floor's hold is worth,
# dyn.ground), the drive train's own friction rises a little (us 1.2, uc 1.5), and it sticks more in places (0.6: the falls with 8.5 told). Measured as flown:
# PWM to start 1056 to 1104 (912 to 984; the first fit 1300), to roll at 1 to 4: 742 to 763 (726 to 775), standing rock 2.2 mm (1.5; the first fit 6.1), 2.9.2 told
# 8.5 falls or is stopped in 23 of 32 runs (2 of 2), told 1.0 in 5 of 32 (none of 10 by the belt). TIGHT_FIRST is the first fit, for the numbers made with it (MODEL_BELT="first").
TIGHT = (0.3, 1.2, 1.2, 1.5, 0.6, 3.65, 0.6)
TIGHT_FIRST = (0.3, 1.2, 1.8, 2.3, 0.0, 3.65)
BELT_NOW = os.environ.get("MODEL_BELT", "loose")


def tight(p: dict, number: int, how: str | None = None) -> None:
    how = BELT_NOW if how is None else how
    if how == "loose" or "slack" not in p["pitch"]:
        return
    least, most, us, uc, more, vs, held = (*(TIGHT if how == "tight" else TIGHT_FIRST if how == "first" else tuple(float(x) for x in how.split(","))), 0.0)[:7]
    p["pitch"]["vs"] = vs
    own = np.random.default_rng(930000 + number)
    p["pitch"]["slack"] = float(own.uniform(least, most))
    p["pitch"]["us"] *= us * float(own.uniform(0.92, 1.08))
    p["pitch"]["uc"] *= uc * float(own.uniform(0.92, 1.08))
    if more > 0.0:                                           # it sticks more in places: by up to `more`, every 2000 to 6000 counts of rolling (13 to 40 cm)
        p["pitch"]["sticks"] = [more * float(own.uniform(0.6, 1.4)), float(own.uniform(2000.0, 6000.0)), float(own.uniform(0.0, 6.283))]
    if held > 0.0:                                           # the floor holds the standing wheel: rolling resistance worth so many degrees of lean (dyn.ground)
        p["resist"] = held * float(own.uniform(0.85, 1.15))


def play(number: int, late: float, turn: int, drive: int, actions: list[dict], seconds: float):
    p, extra = flight_robot(number)
    script = {"title": "motion", "duration_s": GO + seconds, "robot": {}, "law": True,
              "actions": sorted([{"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False},
                                 {"at": GO + CHOSEN_AT, "do": "command", "code": 0x63, "arg": turn << 4 | drive}, *actions], key=lambda a: a["at"])}
    rec = scenario.play(monte_carlo.FIRMWARE[0], script, params=p, roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1],
                        delay_ticks=late / 5, seed=number)
    return rec, p


def ended(rec, p) -> dict:
    runs = rec.runs()
    truth = np.array(rec.truth)
    fell = bool(np.abs(truth[:, :2] - [p["place"]["roll_balance"], p["place"]["pitch_balance"]]).max() > 30.0)
    return {"started": bool(runs), "stopped": bool(runs) and runs[0][1] is not None, "reason": runs[0][2] if runs else None, "fell": fell,
            "at": None if not runs or runs[0][1] is None else round(runs[0][1] - GO, 1)}


def tick(seconds: float) -> int:
    return round((GO + seconds) / 0.005)


def one_turns(number: int, late: float, variant: int) -> dict:
    rec, p = play(number, late, variant, 0, [{"at": GO + 6, "do": "turns", "deg": list(TURNS), "then": 6.0}], 6 + 30 * len(TURNS))
    out = {**ended(rec, p), "turns": []}
    heading, rolled = np.array(rec.truth)[:, 2], np.array(rec.rolled) * M
    wheels = np.abs(np.array(rec.wheels, float)[:, :2]).max(1)
    times = [(a, b) for a, b in rec.notes.get("turn_times", []) if b is not None]
    for (a, b), deg in zip(times, TURNS):
        i, j = round(a / 0.005), min(len(heading) - 1, round(b / 0.005))
        way = 1 if deg > 0 else -1
        path = (heading[i:j + 1] - heading[i]) * way          # the next turn is asked for as soon as this one is over: nothing after j belongs to it
        rate = np.convolve(np.diff(path) * 200.0, np.ones(20) / 20, mode="same") if j - i > 40 else np.zeros(1)
        moving = np.abs(rate) > 30.0                          # deg/s: the body sweeps
        starts = int(np.sum(moving[1:] & ~moving[:-1])) + int(moving[0])
        out["turns"].append({"deg": deg, "took": b - a, "off": float(heading[j] - heading[i] - deg), "wrong_way": float(-path.min()), "over": float(path.max() - abs(deg)),
                             "starts": starts, "rate": float(np.abs(rate).max()), "wheel": float(wheels[i:j + 1].max()),
                             "strayed_m": float(np.ptp(rolled[i:j + 1])), "ends_m": float(rolled[j] - rolled[i])})
    out["done"] = len(out["turns"])
    out["grip"] = rec.law[-1][7] / 80 if rec.law and rec.law[-1] else None
    out["creep"] = rec.law[-1][8] / 40 if rec.law and rec.law[-1] else None
    return out


def leg(rec, begin: float, end: float) -> dict:
    """One drive: from the stick's push to `end` seconds after GO."""
    i, j = tick(begin), min(len(rec.t) - 1, tick(end))
    heading, rolled = np.array(rec.truth)[i:j + 1, 2], np.array(rec.rolled)[i:j + 1] * M
    speed = np.abs(np.convolve(np.diff(rolled) * 200.0, np.ones(100) / 100, mode="valid"))       # m/s, the mean of half a second
    wheels = np.abs(np.array(rec.wheels, float)[i:j + 1, :2]).max(1)
    truth = np.array(rec.truth)[i:j + 1]
    return {"m": float(abs(rolled[-1] - rolled[0])), "top": float(speed.max()) if len(speed) else 0.0, "fast_s": float(np.sum(speed >= 0.25) * 0.005),
            "heading": float(np.ptp(heading)), "heading_end": float(heading[-1] - heading[0]), "wheel": float(wheels.max()), "sway": [float(np.ptp(truth[:, k])) for k in (0, 1)],
            "behind": float(max(rec.behind[i:j + 1], default=0)), "told": sorted({n for t, n, _, _ in rec.told if begin <= t - GO <= end})}


def one_drives(number: int, late: float, variant: int) -> dict:
    rec, p = play(number, late, 0, variant, [{"at": GO + 6, "do": "drive", "angle": 270, "for": 10.0}, {"at": GO + 24, "do": "drive", "angle": 90, "for": 10.0}], 42)
    out = ended(rec, p)
    if out["stopped"] or out["fell"]:
        return out
    return {**out, "forward": leg(rec, 6, 22), "back": leg(rec, 24, 40)}


def one_curves(number: int, late: float, variant: int) -> dict:
    rec, p = play(number, late, 0, variant, [{"at": GO + 6, "do": "drive", "angle": 240, "for": 6.0}, {"at": GO + 20, "do": "drive", "angle": 300, "for": 6.0}], 34)
    out = ended(rec, p)
    if out["stopped"] or out["fell"]:
        return out
    return {**out, "left": leg(rec, 6, 18), "right": leg(rec, 20, 32)}


def one_wall(number: int, late: float, variant: int, soft: float | None = CUSHION) -> dict:
    rec, p = play(number, late, 0, variant, [{"at": GO + 5, "do": "wall", "ahead": 0.5, "soft": soft}, {"at": GO + 6, "do": "drive", "angle": 270, "for": 8.0}], 24)
    out = ended(rec, p)
    hits = rec.notes.get("wall_hits", [])
    felt = [t for t, n, _, _ in rec.told if n == 2]
    rolled, pitch = np.array(rec.rolled) * M, np.array(rec.truth)[:, 1] - p["place"]["pitch_balance"]
    out.update(hit=bool(hits), felt=bool(felt), spent_first=bool(not hits and any(n == 5 for _, n, _, _ in rec.told)))
    if hits:
        i = round(hits[0] / 0.005)
        out.update(behind=[int(max(rec.behind[i:i + k], default=0)) for k in (20, 60, 100, 200)])
    if hits and felt:
        i = round(hits[0] / 0.005)
        out.update(felt_after=felt[0] - hits[0], speed_at=float((rolled[i] - rolled[i - 40]) / 0.2), tipped=float(np.abs(pitch[i:i + 600]).max()),
                   back_m=float(rolled[i] - rolled[-1]), again=len(hits) - 1)
    return out


def one_kerb(number: int, late: float, variant: int) -> dict:
    return one_wall(number, late, variant, None)


def one_roam(number: int, late: float, variant: int) -> dict:
    rec, p = play(number, late, 1, variant, [{"at": GO + 5, "do": "wall", "ahead": 1.0, "behind": 1.0, "soft": CUSHION}, {"at": GO + 6, "do": "roam", "legs": [2.0, 1.0], "seconds": 5.0}], 96)   # legs of 5 s, as the app's roam has them from flight 2 on
    out = ended(rec, p)
    roam = rec.notes.get("roam", {})
    rolled = np.array(rec.rolled) * M
    out.update(bumps=sum(1 for _, b in roam.get("bumps", []) if b), legs=len(roam.get("bumps", [])), turns=len(roam.get("turns", [])), way_m=float(np.abs(np.diff(rolled)).sum()),
               wheel=float(np.abs(np.array(rec.wheels, float)[:, :2]).max()), seconds=len(rec.t) * 0.005 - GO)
    return out


ANGLE = {"forward": 270, "back": 90, "forward_left": 240, "forward_right": 300, "back_left": 120, "back_right": 60}   # the joystick's angle for each of the app's directions


def _go(seconds: float, name: str) -> dict:
    return {"go": seconds, "angle": ANGLE[name], "name": name}


def _law(turn: int, drive: int) -> dict:
    return {"law": turn << 4 | drive}


def _turns(*degrees: int) -> list[dict]:
    return [{"turn": d} for d in degrees]


# The app's TestPattern.FlightDay (app/src/BalanceControl.Core/Safety/TestPattern.cs), step for step. Change both together.
# 2.4.0 (the owner's order F8): four runs that use their 420 s, in place of flight 1's five that he picked up 13 times for.
def _there_and_back(seconds: float, rest: float = 3) -> list[dict]:
    return [_go(seconds, "forward"), {"stand": rest}, _go(seconds, "back"), {"stand": rest}]


def _round(seconds: float) -> list[dict]:
    return [_go(seconds, "forward"), {"stand": 2}, *_turns(90, 90), _go(seconds, "forward"), {"stand": 2}, *_turns(90, 90)]


FLIGHT = {
    "Flight: turns and drives": [{"stand": 6}, *(x for law in range(4) for x in (_law(law, 1), *_turns(90, -90, 45, -45, 90, -90), {"stand": 3})),
                                 *(x for law in (1, 2, 3, 0) for x in (_law(0, law), *_there_and_back(8))), _law(0, 0), {"stand": 2}],
    "Flight: long drives": [{"stand": 6}, *(x for law in (1, 2, 3) for x in (_law(0, law), *_there_and_back(12))),
                            *(x for law in (1, 2, 3) for x in (_law(0, law), *_round(10))), _law(0, 0), *_there_and_back(10), _law(2, 1), *_round(8), _law(0, 0), {"stand": 2}],
    "Flight: curves and roam": [{"stand": 6}, *(x for law in (1, 2, 3) for x in (_law(0, law), _go(5, "forward_left"), {"stand": 4}, _go(5, "forward_right"), {"stand": 4})),
                                _law(0, 1), _go(4, "back_left"), {"stand": 4}, _go(4, "back_right"), {"stand": 4}, _go(12, "forward_left"), {"stand": 4},
                                {"roam": 240}, {"stand": 4}, _law(0, 0), {"stand": 2}],
    "Flight: the wall": [{"stand": 6}, _law(0, 2), {"roam": 170}, {"stand": 4}, _law(2, 3), {"roam": 150}, {"stand": 4}, _law(0, 0), {"stand": 2}],
}
# 2.5.0 (the owner's order F9): flight 3's four runs, the app's TestPattern.Flight3 step for step. His floor is about 3 m: legs of 1.2 m at most (4 s of a
# stride), and every run ends with "Come home" (command 64). room.py plays them in his room.
_SIX = (90, -90, 45, -45, 90, -90)
FLIGHT3 = {
    "Flight 3: turns": [{"stand": 6}, *(x for law in (0, 1, 0, 1) for x in (_law(law, 1), *_turns(*_SIX), {"stand": 3})), {"home": 1}, {"stand": 4}],
    "Flight 3: there and back": [{"stand": 6}, _law(0, 1), *_there_and_back(4), *_turns(90), *_there_and_back(4), *_turns(-90), _law(0, 2), _go(4, "forward"), {"stand": 1},
                                 *_turns(90, 90), _go(4, "forward"), {"stand": 2}, {"home": 1}, {"stand": 4}],   # the run (law 2) is not backed: 1 robot in 24 fell so, 2.4.0's too
    "Flight 3: the square": [{"stand": 6}, _law(0, 1), *(x for _ in range(4) for x in (_go(4, "forward"), {"stand": 1}, *_turns(90), {"stand": 1})),
                             *_turns(45), {"stand": 1}, _go(4, "forward"), {"stand": 2}, {"home": 1}, {"stand": 4}],
    # the wall first, on purpose: 1.5 m ahead in his room, met at a walk (the leash); then away from it, and a roam with the app's legs (5 and 2.5 s)
    "Flight 3: roam and the wall": [{"stand": 6}, _law(0, 2), _go(14, "forward"), {"stand": 3}, *_turns(90, 90), {"roam": 45, "legs": [5.0, 2.5]}, {"stand": 3},
                                    {"home": 1}, {"stand": 4}],
}
# Flight 3, added on the day (the owner's order): the app's TestPattern.Flight3BriskAfterDrives, step for step. The first pattern that turns twice the same
# way after a drive: three seconds forward, two quarter turns to the left, six times, along a narrow floor; then home.
FLIGHT3B = {
    "Flight 3: brisk after drives": [{"stand": 6}, _law(1, 1), *(x for _ in range(6) for x in (_go(3, "forward"), {"stand": 1}, *_turns(90, 90))), {"home": 1}, {"stand": 4}],
}
# F11, the hard turns, along a floor of 3.65 by 1.3 m: what the turning law of 2.7.0 was chosen on (turn_room.py --flight hard). Every drive is along
# the floor, a turn is asked 2 s after the stick is let go (a dash takes 1.7 s to stand; flight 3 asked after 1 s, with the wheel at 0.19 m/s).
HARD = {
    # out, round by two turns to the left, back, round by two turns to the right: every turn is after a drive or the second of two the same way
    "Hard turns: there and round": [{"stand": 6}, _law(1, 1), *(x for _ in range(3) for x in (_go(2.5, "forward"), {"stand": 2}, *_turns(90, 90), _go(2.5, "forward"), {"stand": 2},
                                                                                              *_turns(-90, -90))), {"home": 1}, {"stand": 5}],
    # four turns the same way after a drive, then the drive back and four the other way
    "Hard turns: full circles": [{"stand": 6}, _law(1, 1), *(x for _ in range(2) for x in (_go(2.5, "forward"), {"stand": 2}, *_turns(90, 90, 90, 90), _go(2.5, "back"), {"stand": 2},
                                                                                           *_turns(-90, -90, -90, -90))), {"home": 1}, {"stand": 5}],
    # flight 3's pattern as it was flown, for a like-for-like comparison: a turn one second after a dash
    "Hard turns: as flight 3": [{"stand": 6}, _law(1, 1), *(x for _ in range(6) for x in (_go(3, "forward"), {"stand": 1}, *_turns(90, 90))), {"home": 1}, {"stand": 5}],
}
# Flight 4 as the owner built it (2026-12-25): one run tests one thing, many times over; first simple, then hard. A lap is driven by distance (2.7.0's
# command 65: 16 quarter turns of the drive wheel are 83 cm), and its two half turns go opposite ways, so that neither the reaction wheels nor what the
# gyro's scale is off by adds up from lap to lap. Every run ends with "Come home" and five seconds of standing.
LAP = 16                          # quarter turns of the drive wheel: 83 cm
WALL_RUN = 32                     # ... and 1.66 m: further than the wall is


LAP_WAYS = tuple(int(x) for x in os.environ.get("LAP_WAYS", "1,-1").split(","))   # a study may set it (flight4.py); the app's patterns have 1, -1


def _lap(rest: float | None, way: int = 1) -> list[dict]:
    """Out, round, back, round. way: +1 = round to the left first and back to the right, -1 the other way round. The laps of a run take turns
    (F11): with the gyro's scale off by 1.5 per cent a half turn is 2.7 deg short or long, the leg back runs that much askew, and laps that all turn
    the same way first put 4 cm to the same side each time; laps that take turns put them to both sides."""
    pause = [] if rest is None else [{"stand": rest}]
    back = 180 if os.environ.get("LAP_SAME") else -180       # F14, a study: both half turns of a lap the same way (LAP_WAYS=1: all to the left)
    return [{"dist": LAP}, *pause, {"turn": 180 * way}, {"dist": LAP}, *pause, {"turn": back * way}, {"mark": "lap"}]


FLIGHT4 = {
    "Flight 4: out and back": [{"stand": 6}, _law(1, 1), *(x for i in range(6) for x in _lap(2, LAP_WAYS[i % len(LAP_WAYS)])), {"home": 1}, {"stand": 5}],
    "Flight 4: turns the same way": [{"stand": 6}, _law(1, 1), *(x for d in [90] * 8 + [-90] * 8 for x in ({"turn": d}, {"mark": "turn"})), {"home": 1}, {"stand": 5}],
    "Flight 4: out and back, fast": [{"stand": 6}, _law(1, 2), *(x for i in range(8) for x in _lap(None, LAP_WAYS[i % len(LAP_WAYS)])), {"home": 1}, {"stand": 5}],
    "Flight 4: half and full turns": [{"stand": 6}, _law(1, 1), *(x for d in (180, -180, 360, -360, 180, -180, 360, -360) for x in ({"turn": d}, {"mark": "turn"})), {"home": 1}, {"stand": 5}],
    # the wall is 1.3 m ahead of the tape (room.py: "flight4"): a drive by distance of 1.66 m meets it (beyond 0.7 m from home the firmware slows,
    # from 1.0 m on it walks; wheels that are spent on the way are let down and it goes on), back by "Come home"
    "Flight 4: the wall": [{"stand": 6}, _law(1, 1), *(x for _ in range(4) for x in ({"dist": WALL_RUN}, {"stand": 1}, {"home": 1}, {"mark": "back"}, {"stand": 2})), {"stand": 3}],
}
# F14: what the virtual flights add to the app's patterns (campaign14.py). A stand: the shake lives there. A square, by distance and quarter turns.
F14 = {
    "F14: a stand": [{"stand": 6}, _law(1, 1), {"stand": 60}, {"home": 1}, {"stand": 5}],
    "F14: a square": [{"stand": 6}, _law(1, 1), *(x for _ in range(2) for d in (90, 90, 90, 90) for x in ({"dist": 10}, {"turn": d}, {"mark": "turn"})), {"home": 1}, {"stand": 5}],
}
# F17: what the order's "45, 90, 180 and 360 degrees, each settled within 1 degree" adds: eighth turns, eight the same way and back (campaign17.py).
F17 = {
    "F17: eighth turns": [{"stand": 6}, _law(1, 1), *(x for d in [45] * 8 + [-45] * 8 for x in ({"turn": d}, {"mark": "turn"})), {"home": 1}, {"stand": 5}],
}
# F19, flight 7 (the app's TestPattern.Flight7, step for step; change both together): the new version only, on flight 4's tape (room.py: "flight4").
# Out and back, faster: flight 4's lap of 83 cm at the dash's new 0.33 m/s, without rests. (Legs of 1.04 and 1.46 m, set down 0.8 m from the end
# behind it, were tried: 4 of 16 simulated runs fell at any speed, at the wall behind home, after legs that spent wheels had cut short.)
def _lap7(way: int) -> list[dict]:
    return [{"dist": LAP}, {"turn": 180 * way}, {"dist": LAP}, {"turn": -180 * way}, {"mark": "lap"}]


# Ten spins: ten full turns one after the other, then 20 s in which the owner turns it with the arrow keys until it faces as at the start (the app: Align; here
# it stands), and home. Left and right are two runs: both in one took 342 s, and 4 of 16 ran into the 420 s. The shows: 60 to 100 s each, on a floor of 3.65 by
# 1.3 m, of turns and drives by distance only, ending at home.
_BOW = [{"dist": 2}, {"dist": -2}]                                         # a bow: 10 cm forward and back
FLIGHT7 = {
    "Flight 7: ten spins left": [{"stand": 6}, _law(1, 1), *_turns(*[360] * 10), {"stand": 20}, {"home": 1}, {"stand": 5}],
    "Flight 7: ten spins right": [{"stand": 6}, _law(1, 1), *_turns(*[-360] * 10), {"stand": 20}, {"home": 1}, {"stand": 5}],
    "Flight 7: out and back, faster": [{"stand": 6}, _law(1, 1), *(x for i in range(6) for x in _lap7(1 if i % 2 == 0 else -1)), {"home": 1}, {"stand": 5}],
    "Flight 7: turns the same way": [{"stand": 6}, _law(1, 1), *_turns(*[90] * 8, *[-90] * 8), {"home": 1}, {"stand": 5}],
    "Show: the pirouette": [{"stand": 3}, _law(1, 1), {"dist": 10}, *_turns(-90, 360, 90, -360), *_BOW, *_turns(180), {"dist": 10}, {"home": 1}, {"stand": 3}],
    "Show: the eight": [{"stand": 3}, _law(1, 1), *(x for _ in range(4) for x in ({"dist": 5}, *_turns(90))),
                        *(x for _ in range(3) for x in ({"dist": 5}, *_turns(-90))), {"home": 1}, {"stand": 3}],
    "Show: the dance": [{"stand": 3}, _law(1, 1), *(x for _ in range(4) for x in ({"dist": 4}, {"dist": -4}, *_turns(90))), *_turns(-360), *_BOW, {"home": 1}, {"stand": 3}],
}
PATTERNS = {**FLIGHT, **FLIGHT3, **FLIGHT3B, **HARD, **FLIGHT4, **F14, **F17, **FLIGHT7}   # every pattern by its name, for a worker process (room.py, turn_room.py)
ROOM = (4.0, 2.0)                 # m: the floor a roam is rehearsed on, long the way the robot faces and wide to its sides, cushions all round ...
ROOM_AT = (0.9, 0.0)              # ... and where it begins: a metre from the wall ahead
RUN_MOST = 420.0


def lines_of(rec, every: int = 4, believed: bool = False) -> list[dict]:
    """What the app would record of a simulated run, as far as flight_report.py reads it: the frames sent, the fast data at 50 a second (every 8: at 25, as
    flight 3 was recorded), the law's notes. believed (F12): roll and pitch as the firmware believes them, which is what the robot's fast data has, not the
    truth; they differ where the sensor errs (sense.cross)."""
    counts, truth = np.array(rec.counts, float), np.array(rec.truth)
    if believed:
        truth = np.column_stack([np.array(rec.estimate, float), truth[:, 2]])
    lines = [{"k": "fd", "t": k * 0.005, "tick": k, "every": every, "roll": truth[k, 0], "pitch": truth[k, 1], "yaw": truth[k, 2], "fly_a": counts[k - every + 1:k + 1, 0].mean() / 20,
              "fly_b": counts[k - every + 1:k + 1, 1].mean() / 20, "drive": counts[k - every + 1:k + 1, 2].mean(), "lost": 0} for k in range(every, len(rec.t), every)]
    for t, name, value in rec.notes.get("sent", []):
        lines.append({"k": "tx", "t": t, "name": name} if value is None else
                     {"k": "tx", "t": t, "name": name, "hex": ((b"\x79\x78\x65" + int(value).to_bytes(2, "big", signed=True) if name in ("forward_by", "back_by") else
                                                                b"\x79\x78\x10" + int(10 * value).to_bytes(2, "big", signed=True)) + b"\x00\x0a\x0d").hex().upper()})
    lines += [{"k": "fn", "t": t, "what": what, "a": a, "b": b} for t, what, a, b in rec.told]
    return sorted(lines, key=lambda x: x["t"])


def one_flight(number: int, late: float, name: str) -> dict:
    """One robot plays one of the app's flight patterns. How it ended, and every move measured as flight_report.py measures a real one."""
    import flight_report

    p, extra = flight_robot(number)
    steps = FLIGHT.get(name) or PATTERNS[name]   # a worker process has the table as this file has it, not as main() changed it
    actions = [{"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False}, {"at": GO + 1.0, "do": "pattern", "steps": steps}]
    if any("roam" in step for step in steps):
        actions.append({"at": GO + 0.5, "do": "room", "long": ROOM[0], "wide": ROOM[1], "start": ROOM_AT, "soft": CUSHION})
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": name, "duration_s": GO + RUN_MOST, "robot": {}, "actions": actions}, stop_after_run=1.0, params=p,
                        roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1], delay_ticks=late / 5, seed=number)
    state = rec.notes.get("pattern_state", {})
    how, step, at = state.get("ended", ("time", state.get("at", 0), len(rec.t) * 0.005))
    runs = rec.runs()
    lines = lines_of(rec)
    fd, fn = [x for x in lines if x["k"] == "fd"], [x for x in lines if x["k"] == "fn"]
    moves = [m for m in (flight_report.measure(mv, fd, fn) for mv in flight_report.moves_of(lines, GO, at)) if m]
    roam = rec.notes.get("roam") or {}
    return {"how": how, "step": step, "of": len(steps), "seconds": at - GO, "reason": runs[0][2] if runs and runs[0][1] is not None else 0,
            "moves": [{k: v for k, v in m.items() if k not in ("t", "until", "n")} for m in moves], "walls": sum(1 for x in fn if x["what"] == 2),
            "legs": len(roam.get("bumps", [])), "roam_turns": len(roam.get("turns", [])), "way_m": float(np.abs(np.diff(np.array(rec.rolled))).sum() * M)}


def flight_job(task: tuple) -> dict:
    name, number, late = task
    return {"pattern": name, "robot": number, **one_flight(number, late, name)}


def flight(rows: list[dict], robots: int) -> dict:
    """The predictions: flight_report.summary of every move of every robot, and how the runs of each pattern ended."""
    import flight_report
    from collections import defaultdict

    turns, drives, curves, runs = defaultdict(list), defaultdict(list), defaultdict(list), {}
    for name in FLIGHT:
        mine = [r for r in rows if r["pattern"] == name]
        ended: dict = defaultdict(int)
        for r in mine:
            if r["how"] != "whole":
                ended["a turn that did not end" if r["how"] == "stuck" else flight_report.REASONS.get(r["reason"], f"reason {r['reason']}") if r["how"] == "stopped" else "its 420 s"] += 1
            for m in r["moves"]:
                if m["kind"] == "distance":                      # flight 4's laps: flight_report.by_distance has them
                    continue
                (turns if m["kind"] == "turn" else drives if m["kind"] == "drive" else curves)[m["laws"][0] if m["kind"] == "turn" else m["laws"][1]].append(m)
        runs[name] = {"robots": len(mine), "whole": sum(r["how"] == "whole" for r in mine), "ended": dict(ended), "seconds": float(np.median([r["seconds"] for r in mine])),
                      "walls": float(np.median([r["walls"] for r in mine])), "walls_all": int(sum(r["walls"] for r in mine)), "legs": float(np.median([r["legs"] for r in mine])), "way_m": float(np.median([r["way_m"] for r in mine]))}
        early = sorted((r["seconds"], r["robot"], r["step"], r["reason"], r["how"]) for r in mine if r["how"] != "whole")
        print(f"\n{name}: whole {runs[name]['whole']} of {len(mine)}, {runs[name]['seconds']:.0f} s in the middle; walls felt {runs[name]['walls']:.0f} (all robots together {runs[name]['walls_all']}), rolled {runs[name]['way_m']:.1f} m"
              + (f"; roam legs {runs[name]['legs']:.0f}" if "roam" in name else "") + (f"\n   ended early: {dict(ended)}" if ended else ""))
        for seconds, robot, step, reason, how in early[:12]:
            print(f"      robot {robot}: {how} in step {step + 1} ({FLIGHT[name][min(step, len(FLIGHT[name]) - 1)]}) after {seconds:.0f} s, reason {reason}")
    figures = flight_report.summary(turns, drives, curves)
    print("\nturns, by law (quarter turns): seconds / wrong way first / beyond / sweeps / arrived / fastest wheel")
    for law, f in sorted(figures["turns"].items()):
        print(f"  {TURN_NAMES[int(law)]:14s} {f['took'] or 0:.1f} s  {f['wrong_way']:.1f} deg  {f['over']:.1f} deg  {f['sweeps']:.1f}  {f['arrived']} of {f['asked']}  {f['wheel']:.0f}")
    print("drives held 6 s and more, by law: metres / top m/s / heading moved / how they ended")
    for law, f in sorted(figures["drives"].items()):
        print(f"  {DRIVE_NAMES[int(law)]:24s} {f['m']:.2f} m  {f['top']:.2f}  {f['heading']:.0f} deg  {f['ended']} (of {f['n']}), wheel {f['wheel']:.0f}")
    print("curves, by law: metres / turned / top")
    for law, by_name in sorted(figures["curves"].items()):
        print(f"  {DRIVE_NAMES[int(law)]:24s} " + "; ".join(f"{name} {f['m']:.2f} m {f['turned']:.0f} deg {f['top']:.2f}" for name, f in by_name.items()))
    return {"robots": robots, **figures, "runs": runs}


PARTS = {"turns": (one_turns, range(4), TURN_NAMES), "drives": (one_drives, range(4), DRIVE_NAMES), "curves": (one_curves, range(1, 4), DRIVE_NAMES),
         "wall": (one_wall, range(1, 4), DRIVE_NAMES), "kerb": (one_kerb, range(1, 4), DRIVE_NAMES), "roam": (one_roam, range(1, 3), DRIVE_NAMES)}


def job(task: tuple) -> dict:
    part, number, late, variant = task
    return {"part": part, "variant": variant, "robot": number, **PARTS[part][0](number, late, variant)}


def mid(values, digits: int = 1) -> str:
    values = [v for v in values if v is not None]
    if not values:
        return "-"
    return f"{np.percentile(values, 50):.{digits}f} / {np.percentile(values, 90):.{digits}f} / {np.max(values):.{digits}f}"


def low(values, digits: int = 1) -> str:
    values = [v for v in values if v is not None]
    return "-" if not values else f"{np.percentile(values, 50):.{digits}f} / {np.percentile(values, 10):.{digits}f} / {np.min(values):.{digits}f}"


def report(rows: list[dict]) -> dict:
    out: dict = {}
    for part, (_, variants, names) in PARTS.items():
        mine = [r for r in rows if r["part"] == part]
        if not mine:
            continue
        print(f"\n{part} (middle / 9 in 10 / worst)")
        for v in variants:
            rs = [r for r in mine if r["variant"] == v]
            bad = [r for r in rs if r["stopped"] or r["fell"] or not r["started"]]
            good = [r for r in rs if r not in bad]
            head = f"  {names[v]:24s} stopped or fell {len(bad)} of {len(rs)}" + (f" (reasons {sorted({r['reason'] for r in bad})})" if bad else "")
            figures: dict = {"robots": len(rs), "bad": len(bad)}
            if part == "turns":
                quarter = [t for r in good for t in r["turns"] if abs(t["deg"]) == 90]
                every = [t for r in good for t in r["turns"]]
                figures.update(done=sum(r["done"] for r in good), asked=len(good) * len(TURNS), took_90=float(np.median([t["took"] for t in quarter])) if quarter else None,
                               wrong_way_90=float(np.median([t["wrong_way"] for t in quarter])) if quarter else None, off=float(np.median([abs(t["off"]) for t in every])) if every else None,
                               starts_90=float(np.mean([t["starts"] for t in quarter])) if quarter else None, strayed_m=float(np.median([t["strayed_m"] for t in quarter])) if quarter else None,
                               grip=float(np.median([r["grip"] for r in good if r["grip"]])) if good else None, creep=float(np.median([r["creep"] for r in good if r["creep"]])) if good else None)
                print(head + f"; turns done {figures['done']} of {figures['asked']}")
                print(f"      a quarter turn took {mid([t['took'] for t in quarter])} s, went the wrong way first by {mid([t['wrong_way'] for t in quarter])} deg, beyond by {mid([t['over'] for t in quarter])} deg,"
                      f" ended off by {mid([abs(t['off']) for t in every])} deg (all turns)")
                print(f"      separate sweeps in a quarter turn {mid([t['starts'] for t in quarter])}, fastest {mid([t['rate'] for t in quarter], 0)} deg/s, wheel {mid([t['wheel'] for t in quarter], 0)},"
                      f" rolled {mid([t['strayed_m'] for t in quarter], 2)} m and ended {mid([abs(t['ends_m']) for t in quarter], 2)} m away; learned grip {figures['grip']:.2f}, creep {figures['creep']:.2f}")
            elif part in ("drives", "curves"):
                print(head)
                for name in ("forward", "back") if part == "drives" else ("left", "right"):
                    legs = [r[name] for r in good]
                    figures[name] = {"m": float(np.median([x["m"] for x in legs])) if legs else None, "top": float(np.median([x["top"] for x in legs])) if legs else None,
                                     "heading": float(np.median([x["heading"] for x in legs])) if legs else None, "fast_s": float(np.median([x["fast_s"] for x in legs])) if legs else None,
                                     "turned": float(np.median([x["heading_end"] for x in legs])) if legs else None,
                                     "spent": sum(5 in x["told"] for x in legs), "let_go": sum(4 in x["told"] for x in legs)}
                    print(f"      {name:8s} {low([x['m'] for x in legs], 2)} m (middle / 1 in 10 / least), top {mid([x['top'] for x in legs], 2)} m/s, {mid([x['fast_s'] for x in legs])} s at 0.25 m/s and more,"
                          f" heading moved {mid([x['heading'] for x in legs])} deg (ended {mid([x['heading_end'] for x in legs])}), wheel {mid([x['wheel'] for x in legs], 0)},"
                          f" swayed {mid([x['sway'][0] for x in legs])} / front to back {mid([x['sway'][1] for x in legs])} deg; stopped by itself {figures[name]['spent']}, let go {figures[name]['let_go']}, wheel behind its plan {mid([x['behind'] for x in legs], 0)} counts")
            elif part in ("wall", "kerb"):
                hit = [r for r in rs if r.get("hit")]
                felt = [r for r in hit if r.get("felt")]
                figures.update(hit=len(hit), felt=len(felt), fell=sum(r["fell"] or r["stopped"] for r in hit), spent_first=sum(r.get("spent_first", False) for r in rs))
                print(head + f"; reached the wall {len(hit)}, felt it {len(felt)}, stood before it with its wheels spent {figures['spent_first']}")
                print(f"      felt after {mid([r['felt_after'] for r in felt], 2)} s at {mid([r['speed_at'] for r in felt], 2)} m/s, tipped {mid([r['tipped'] for r in felt])} deg, ended {mid([r['back_m'] for r in felt], 2)} m back,"
                      f" touched it again {mid([r['again'] for r in felt], 0)} times")
            else:
                figures.update(bumps=float(np.median([r["bumps"] for r in good])) if good else None, legs=float(np.median([r["legs"] for r in good])) if good else None,
                               way_m=float(np.median([r["way_m"] for r in good])) if good else None)
                print(head + f"; in 90 s: legs {mid([r['legs'] for r in good], 0)}, walls felt {mid([r['bumps'] for r in good], 0)}, turns {mid([r['turns'] for r in good], 0)},"
                      f" rolled {low([r['way_m'] for r in good])} m, wheel {mid([r['wheel'] for r in good], 0)}" + (f"; ended after {mid([r['at'] for r in bad])} s" if bad else ""))
            out.setdefault(part, {})[names[v]] = figures
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=16)
    parser.add_argument("--first", type=int, default=delay_proof.FIRST)
    parser.add_argument("--only", choices=sorted(PARTS), action="append")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--flight", action="store_true", help="the app's flight patterns instead of the parts")
    parser.add_argument("--pattern", action="append", help="with --flight: only this one (a part of its name)")
    parser.add_argument("--day", type=int, choices=(2, 3), default=3, help="with --flight: flight 2's four patterns or flight 3's (room.py plays those in the owner's room)")
    parser.add_argument("--version", default="now", help="an older firmware (versions.py): for a flight that was flown with it, or to set its parts beside today's")
    args = parser.parse_args(argv)
    began, late = time.time(), delay_budget.budget()["expected_us"] / 1000
    if args.version == "now":
        library = str(fwcore.build())
    else:
        import versions
        library = str(versions.library(args.version))
    if args.flight:
        if args.day == 3:
            FLIGHT.clear()
            FLIGHT.update(FLIGHT3)
        names = [n for n in FLIGHT if not args.pattern or any(x in n for x in args.pattern)]
        with multiprocessing.Pool(initializer=delay_proof.prepare, initargs=(library, monte_carlo.SLACK)) as pool:
            rows = pool.map(flight_job, [(name, args.first + n, late) for name in names for n in range(args.runs)], chunksize=1)
        print(f"{args.runs} robots, the sensor {late:g} ms late, {time.time() - began:.0f} s")
        figures = flight(rows, args.runs)
        if args.json:
            args.json.write_text(json.dumps(figures, indent=1, default=float) + "\n", encoding="utf-8")  # numpy's numbers as plain ones
        return 0
    tasks = [(part, args.first + n, late, v) for part in (args.only or PARTS) for v in PARTS[part][1] for n in range(args.runs)]
    with multiprocessing.Pool(initializer=delay_proof.prepare, initargs=(library, monte_carlo.SLACK)) as pool:
        rows = pool.map(job, tasks, chunksize=1)
    print(f"{args.runs} robots, the sensor {late:g} ms late, {time.time() - began:.0f} s")
    figures = report(rows)
    if args.json:
        args.json.write_text(json.dumps({"robots": args.runs, "first": args.first, "figures": figures}, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
