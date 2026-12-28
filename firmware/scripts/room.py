# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The owner's room, rebuilt (his order F9, 2026-12-24: "no crutches"): flight 3's four runs, played whole in it.

    python firmware/scripts/room.py [--robots 10] [--version 2.4.0] [--only turns] [--json firmware/build/room.json]

The room: 3 m of hard floor the way the robot is meant to face, 2.4 m wide, hard walls on three sides (plant_port.c's wall, as flight 2 met it), and on
the fourth side a carpet 1 m wide with a wall behind it: more to roll against on it, and a ridge at its edge. The robot begins in the middle of the hard
floor, up to 0.15 m off, and CROOKED by up to 20 degrees. Each simulated robot (motion.flight_robot: the bench robots without a cable, on the flight's
floor) plays each of the four runs once. A run is whole if the pattern was played to its end, "Come home" included, and the robot still stands.

It prints, for each run: whole of how many, how far from home and how many degrees off its first direction the robot really was at the end (the
simulation's truth, not the robot's own count), walls touched, and silk.py's smoothness figures. --version plays an older firmware (versions.py) in the
same room: it has no "Come home", so its runs end where the last move left them.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent)]

import delay_budget  # noqa: E402
import delay_proof  # noqa: E402
import monte_carlo  # noqa: E402
import motion  # noqa: E402
import silk  # noqa: E402
from monte_carlo import fwcore, scenario  # noqa: E402

GO = motion.GO
LONG, FLOOR_WIDE, CARPET_WIDE = 3.0, 2.4, 1.0
CARPET = (1.5, 14.0)          # on the carpet: rolling resistance (deg, dyn.ground); its edge: a ridge so steep (deg) over scenario.CARPET_EDGE
CROOKED, OFF = 20.0, 0.15     # deg and m: how far from square and from the middle a run may begin
RUN_MOST = 420.0                  # as the app's patterns (200 until flight 4's runs of laps)
# F11: the floor flight 3 was flown on, and flight 4 will be: a landing 3.65 m long and 1.3 m wide, hard on all sides (banisters, walls, doors), no carpet. The robot
# begins in the middle of its width, 1.4 m from the end behind it, facing along it, up to 0.1 m off and crooked by up to 10 degrees (the heading after the hands
# let go was 0 to 5 deg on flight 3).
GYRO = float(os.environ.get("ROOM_GYRO", "0"))
BELIEVED = os.environ.get("ROOM_TRUTH", "") == ""                     # ROOM_TRUTH=1: jolt and sway from the true angles, as until F12
LANDING = {"long": 3.65, "wide": 1.3, "behind": 1.4, "crooked": 10.0, "off": 0.10, "tilt": float(os.environ.get("ROOM_TILT", "0"))}
# F11, a touch from the side or while turning (the owner's second message): the same landing with walls that the body's corners meet too
# (scenario.side_touch: a guess, fitted to nothing; ROOM_TIPS = -1 tips the body the other way at a touch, ROOM_STIFF another stiffness).
# "slant": set down 25 to 35 cm to one side and facing 12 to 30 deg towards that wall, so that a drive meets it at a slant.
# "edge": set down beside a wall, the body's side 2 to 4 cm from it, so that a turn swings a corner into it.
SIDES = {"stiff": float(os.environ.get("ROOM_STIFF", "3e5")), "tips": float(os.environ.get("ROOM_TIPS", "1")), "twists": 5.0}
# "flight4": the same floor with flight 4's one tape: on the middle line, 1.3 m from the end wall it faces. A lap of 83 cm ends 0.47 m from that
# wall (the body reaches 0.1 m ahead), and the wall run's drive of 1.66 m meets it.
ROOMS = {"f9": None, "landing": LANDING, "flight4": {**LANDING, "behind": 3.65 - 1.3},
         "slant": {**LANDING, "beside": (0.25, 0.35), "crooked": (12.0, 30.0), "sides": SIDES},
         "edge": {**LANDING, "beside": (0.535, 0.555), "crooked": 3.0, "sides": SIDES}}
HANDS = os.environ.get("MODEL_HANDS", "his")                           # F13: "his": the robot is raised into its start as the owner raises it (raise_up); "clamp": as until F13
LIES = 20.0                                                           # deg from upright, on its back, before a start
LIFTS = 25.0                                                             # deg/s: how fast he tips it up (middle; 2.2 times that in one start of ten)
LETS = tuple(float(x) for x in os.environ.get("MODEL_LETS", "0.0,0.15").split(","))   # s after the motors came on: his hands let go
STEADIES = 0.1                                                        # s: ... and no sooner than this after they brought it up
GIVES_UP = 11.5                                                       # s after the start was asked: the firmware waits 10 s for its moment
ASKED_LATE = (0.3, 0.5)                                               # s after the body came within 6.5 deg: the app's order is there (F15; 0.08 to 0.2 until then, a status line's age)
RAISED = ((2.3, 1.0), tuple(float(x) for x in os.environ.get("MODEL_RAISED", "2.2,1.2").split(",")))                                     # deg from where it then stands, sideways and front to back: where his hands end (middle, scatter)
# F16: after the raise the robot balances at another reading than later: (deg, deg per deg/s of the raise, scatter in deg, s it stays, s until it is gone).
# The 23 starts of flights 2 to 4 (data pack, results/catch-apart.md): 2 to 3.5 s after the motors came on the pitch reads 0.7 to 0.9 deg behind where the
# robot stands a minute later (21 of 23 behind; the one start raised from its front: 1.0 in front), the more the faster it was raised, and from 7 s on it
# reads as later; the wheel rolls 5.5 cm forward by 2.5 s (22 of 23) and is back at 5 s. Why is not known, so the model moves the angle at which its robot
# balances, for the first second in full and gone at 3 s, by an amount fitted until its starts read and roll as the flown ones. catch_apart's measures on
# 47 model starts of 2.9.1, flown beside them: the reading at 1, 2, 3, 4, 5, 6, 7 s: -0.2, -0.8, -1.1, -1.0, -0.65, -0.3, -0.25 (-0.2, -0.9, -0.85, -0.6,
# -0.45, -0.4, 0.0); the way: 3.9, 4.2, 3.6, 2.4, 1.0, 0.4, 0.3 cm (1.9, 5.3, 5.0, 2.4, 0.0, -0.3, -0.9); forward in 46 of 47 (22 of 23). The model's own
# filter reads 0.4 deg in front after its raise, and that is in these numbers. An offset that stayed for 2 s and was gone at 6 gave the same way and left
# the trim wrong for the turns that follow (63 clean quarter turns in a hundred where this one has 76 and none 79): the flown reading is right at 7 s.
# Until F16 the model had none of it ("0,0,0,1,3"), and its catch rolled 2.6 cm where 8 were flown.
LAGS = tuple(float(x) for x in os.environ.get("MODEL_LAGS", "1.0,0.04,0.5,1.0,3.0").split(","))
BOX = {"turn": (0.5, 1.0), "drive": (0.5, 1.0), "bump": (0.5, 1.0)}   # s before and after the moment, as the black box keeps them; start: 2 s; end: 3 s
ROUND_AB, ROUND_C = 28.0, 48.0                                        # PWM: what the black box keeps of a command


def prepare(library: str) -> None:
    delay_proof.prepare(library, monte_carlo.SLACK)


def figures(rec, i0: int, i1: int, sent: list, told: list) -> dict:
    """silk.py's figures of a simulated run, from windows as the black box cuts them. F10: a turn's window begins where the firmware's own black box
    begins it, half a second before the SWEEP, not before the order: until then a version that wound its wheels up first (2.5.0: 1.4 to 2.9 s) was
    measured while it stood, and one that swept at once (flight 2's, 2.6.0) while it swept. **A drive's window likewise** (2.6.1): from half a second
    before the firmware's own drive moment, the tick its plan begins to roll, not from the order. A dash that makes its wheels ready first stands
    for up to a second and more after the order, and a robot that stands rocks front to back at 110 to 180 deg/s2 by this measure, three times what it
    does rolling: cut at the order, the figure counted the wait as jolt. The wait is told beside it (waits: drive)."""
    truth, cmd, counts = np.array(rec.truth), np.array(rec.cmd, float), np.array(rec.counts, float)
    yaw = truth[:, 2]
    if BELIEVED:                                                      # F12: roll and pitch as the firmware believes them: that is what a black box and the fast data hold of a flown
        truth = np.column_stack([np.array(rec.estimate, float), yaw])  # run. With a sensor that reads a part of a turn as roll and pitch (sense.cross) the two differ

    def rows(a: float, b: float) -> list[dict]:
        ka, kb = max(i0, round(a / silk.DT)), min(i1, round(b / silk.DT))
        return [{"pitch": truth[k, 1], "roll": truth[k, 0], "heading": yaw[k], "pwm_a": round(cmd[k, 0] / ROUND_AB) * ROUND_AB, "pwm_b": round(cmd[k, 1] / ROUND_AB) * ROUND_AB,
                 "pwm_c": round(cmd[k, 2] / ROUND_C) * ROUND_C} for k in range(ka, kb)]

    moments, asked, spans = [], [], []
    for t, name, value in sent:
        if name == "turn_by":
            moments.append(("turn", t)); asked.append({"t": t, "kind": "turn", "deg": value}); spans.append((t, t + 3.0))
        elif name in ("forward", "back"):
            moments.append(("drive", t)); asked.append({"t": t, "kind": "drive", "way": 1 if name == "forward" else -1}); spans.append([t, t + 3.0])
        elif name == "neutral" and spans and isinstance(spans[-1], list):
            spans[-1][1] = t + 1.0
        elif name == "come_home":
            spans.append((t, t + 60.0))
    asked.sort(key=lambda m: m["t"])
    spans = silk.spans_of(motion.lines_of(rec, 8), i0 * silk.DT, i1 * silk.DT)   # F11, as silk.py has a flight's: busy until a move is over, not until the next is asked
    swept = [t for t, kind in rec.notes.get("moments", []) if kind == 3]
    if swept:
        moments = [m for m in moments if m[0] != "turn"] + [("turn", t) for t in swept]
    rolled = [t for t, kind in rec.notes.get("moments", []) if kind == 5]
    if rolled:
        moments = [m for m in moments if m[0] != "drive"] + [("drive", t) for t in rolled]
    moments += [("bump", t) for t, what, _, _ in told if what == 2]
    out = {kind: [] for kind in ("start", "turn", "drive", "bump", "end")}
    out["start"].append(silk.moment(rows(i0 * silk.DT, i0 * silk.DT + 2.0)))
    out["end"].append(silk.moment(rows(i1 * silk.DT - 3.0, i1 * silk.DT)))
    for kind, t in moments:
        out[kind].append(silk.moment(rows(t - BOX[kind][0], t + BOX[kind][1])))
    ks = np.arange(i0, i1, 8)                                         # the fast data, 25 a second
    t25 = ks * silk.DT
    drive = np.array([counts[max(0, k - 7):k + 1, 2].mean() for k in ks])
    stood = silk.sway(t25, truth[ks, 1], truth[ks, 0], yaw[ks], drive, [tuple(s) for s in spans], i0 * silk.DT, i1 * silk.DT)
    return {"moments": {k: silk.gather(v) for k, v in out.items() if v}, **stood, **silk.waits(asked, t25, yaw[ks], drive)}


def turns_of(rec, began: float, ended: float) -> list[dict]:
    """Every turn of a simulated run as flight_report.py measures a flown one, from fast data at 25 a second as flight 3's: with the room its wheels had (spent),
    whether it was clean, and what came before it (after: "drive", "same" for a turn the same way, "other")."""
    import flight_report

    lines = motion.lines_of(rec, 8)
    fd, fn = [x for x in lines if x["k"] == "fd"], [x for x in lines if x["k"] == "fn"]
    counts = np.array(rec.counts, float)
    out, before = [], None
    for move in flight_report.moves_of(lines, began, ended):
        m = flight_report.measure(move, fd, fn)
        if m and m["kind"] == "turn":
            k = min(len(counts) - 1, round(m["t"] / silk.DT))
            out.append({**{key: v for key, v in m.items() if key not in ("until", "n", "kind")}, "rolls": float(counts[max(0, k - 20):k + 1, 2].mean()),
                        "after": "first" if before is None else "drive" if before["kind"] != "turn" else "same" if before["deg"] * m["deg"] > 0 else "other"})
        before = m or before
    return out


def drives_of(rec, began: float, ended: float, path: list, home: tuple, crooked: float) -> dict:
    """F11, staying on course. Every straight drive of a run: how far off its course it began and went (the firmware's course from its own notes, the
    heading the true one), what its reaction wheels began with, and how far beside the run's line it ended: the line through the place where the hands
    let go, the way the robot faced then. And of the whole run: its largest distance from that line and from the room's middle line."""
    sent = [x for x in rec.notes.get("sent", []) if began <= x[0] <= ended]
    faces = [(t, a / 10.0, b / 10.0) for t, what, a, b in rec.told if what == 7]
    truth, counts = np.array(rec.truth), np.array(rec.counts, float)
    line = math.radians(crooked)

    def beside(x: tuple) -> float:
        return -(x[1] - home[1]) * math.sin(line) + (x[2] - home[2]) * math.cos(line)

    out, k = [], 0
    while k < len(sent):
        t0, name = sent[k][0], sent[k][1]
        if name not in ("forward", "back", "forward_by", "back_by"):
            k += 1
            continue
        j = k
        while j + 1 < len(sent) and sent[j + 1][1] == name:
            j += 1
        t1 = min(sent[j][0] + (1.0 if name in ("forward", "back") else 30.0), sent[j + 1][0] if j + 1 < len(sent) else ended)   # by distance: until the next order
        k = j + 1
        mine = [f for f in faces if t0 - 0.2 <= f[0] <= t1 + 0.6]
        if not mine or t1 - t0 < 0.5:
            continue
        near = min(mine, key=lambda f: abs(f[0] - t0))
        i0, i1, at = round(t0 / silk.DT), min(len(truth) - 1, round(t1 / silk.DT)), min(len(truth) - 1, round(near[0] / silk.DT))
        rolls = np.convolve(counts[i0:i1, 2], np.ones(100) / 100.0, "valid")                    # over half a second: standing, the wheel rocks at 2 Hz
        out_at = int(np.argmax(np.abs(rolls) > 2.5)) if (np.abs(rolls) > 2.5).any() else 0     # where it sets out: 2.7.0 waits until it faces its course
        off = truth[i0:i1, 2] + (near[1] - truth[at, 2]) - near[2]
        off = (off + 180.0) % 360.0 - 180.0
        there = next((x for x in path if x[0] >= t1), path[-1])
        out.append({"t": t0 - began, "name": name, "asked": float(off[0]), "waited": out_at * silk.DT, "began": float(off[out_at]), "most": float(np.abs(off[out_at:]).max()),
                    "end": float(off[-1]), "common": float((counts[i0, 0] + counts[i0, 1]) / 20.0), "beside_m": beside(there)})
    mine = [x for x in path if began <= x[0] <= ended]
    laps = []                                                         # where it is when a lap ends (a mark of the pattern): flight 4 is judged lap by lap
    for at, _name in rec.notes.get("marks", []):
        x = next((x for x in path if x[0] >= at), path[-1])
        laps.append({"t": at - began, "from_start_m": math.hypot(x[1] - home[1], x[2] - home[2]), "beside_m": beside(x), "middle_m": x[2],
                     "faces_deg": (x[3] - crooked + 180.0) % 360.0 - 180.0})
    return {"laps": laps, "drives": out, "beside_m": max((abs(beside(x)) for x in mine), default=0.0), "middle_m": max((abs(x[2]) for x in mine), default=0.0)}


def raised(version: str) -> bool:
    """From 2.4.0 on the start is asked once and the firmware takes its moment: only such a firmware can be raised into its start."""
    return version == "now" or tuple(int(x) for x in version.split(".")[:2]) >= (2, 4)


def raise_up(rng: np.random.Generator, p: dict) -> tuple[tuple[float, float], list[dict]]:
    """F13 and F15: the owner's hands at a start, as the 28 starts of flights 1 to 4 show them (the fast data round the tick the motors came on; data pack
    results/hands.md). The robot lies on its back, 20 deg from upright. He tips it up at 25 deg/s (55 in one start of ten); the start is asked as it comes within 6.5 deg, and
    the firmware takes its moment while the body is still coming up. His hands end 2.2 deg beyond upright front to back (scatter 1.2) and 2.3 deg to one
    side of where the robot then stands (scatter 1.0; the same side in 18 of 22), and let go LETS s after the motors came on ("let go" is said once a
    wheel turns). Hands that stayed on longer, firm, soft or only damping, wound the model's wheels to their stop in one start in three to six, and all 15
    starts of flights 2 and 3 were whole: what his hands do in the first second is not known from an angle and three wheel speeds. Until F13 the model's robot stood
    within 0.6 and 0.2 deg of its upright, still, and was let go in the tick it was started.
    F15: fitted to flight 4's six starts as well. Flown, the body goes through its upright and is 0.8 to 1.0 deg beyond it 0.2 to 0.5 s after the motors come on,
    and the wheel rolls forward to catch it; with F13's hands (ending 0.3 deg beyond, asked 0.08 to 0.2 s after 6.5 deg) it was still behind and rolled a third as
    far. The campaigns of F13 and F14 were made with those.
    Gives (where it lies: roll, pitch; the scenario's actions: soft hands (dyn.hand), their pushes, the start, the letting go)."""
    hz, damping = float(rng.uniform(2.5, 5.0)), float(rng.uniform(0.6, 1.0))
    stiff, falls = (2 * math.pi * hz) ** 2, (p["side"]["w2r"], p["pitch"]["w2"])
    balance = (p["place"]["roll_balance"], p["place"]["pitch_balance"])
    rate = float(np.clip(LIFTS * math.exp(0.62 * rng.standard_normal()), 0.48 * LIFTS, 2.8 * LIFTS))   # deg/s: 25 in the middle, 55 in one start of ten
    ends = (balance[0] + float(rng.normal(RAISED[0][0], RAISED[0][1])), balance[1] + float(rng.normal(RAISED[1][0], RAISED[1][1])))
    lies = (ends[0] + float(rng.normal(0.0, 0.5)), balance[1] - LIES)  # sideways it is raised as it lay (flown: 2 deg/s in the last 0.3 s, 4.3 in one start of ten)
    whole, asked = (ends[1] - lies[1]) / rate, (LIES - 6.5) / rate     # s the raise takes; s into it at which the body is within 6.5 deg of its zero front to back
    begins = GO - asked
    gone = {"do": "hold", "value": False, "ends_pushes": True}
    actions = [{"at": begins, "do": "hold", "value": True, "hands": [hz, damping, 0.0, 1.0]},     # (the wheel rolls under them)
               {"at": GO + float(rng.uniform(*ASKED_LATE)), "do": "start"}, {**gone, "at": GO + 20.0, "after_start": float(rng.uniform(*LETS)), "not_before": begins + whole + STEADIES},
               {**gone, "at": GO + GIVES_UP}]                           # a start that was never taken: he lays it down again
    for k in range(round((GO + GIVES_UP - begins) / silk.DT)):          # a push in every tick moves the place they hold it at, and keeps it there
        at = begins + k * silk.DT
        share = min(1.0, (at - begins) / whole)
        want = (lies[0] + (ends[0] - lies[0]) * share, lies[1] + (ends[1] - lies[1]) * share)
        steady = [stiff * (want[a] - lies[a]) - falls[a] * (want[a] - balance[a]) for a in (0, 1)]   # what holds it there against the hands' spring and its own weight (his_hands.hold)
        actions.append({"at": float(at), "do": "push", "hands": True, "roll": float(steady[0]), "pitch": float(steady[1]), "seconds": silk.DT})
    lag = -(LAGS[0] + LAGS[1] * rate) + float(rng.normal(0.0, LAGS[2])) if LAGS[1] or LAGS[0] or LAGS[2] else 0.0
    if lag:                                                             # F16: the reading at which it balances, behind at first (LAGS); why is not known
        actions += [{"at": begins, "do": "balance", "pitch": lag}]
        actions += [{"at": GO + LAGS[3] + 0.1 * k, "do": "balance", "pitch": lag * (1.0 - 0.1 * k / (LAGS[4] - LAGS[3]))} for k in range(1, round((LAGS[4] - LAGS[3]) / 0.1) + 1)]
    return lies, sorted(actions, key=lambda a: a["at"])


def played(task: tuple):
    """One simulated run of a pattern in a room: (the record, the room's place or None, how crooked it began). F12: restless.py reads the stands off the same runs."""
    name, number, version, *where = task
    late = delay_budget.budget()["expected_us"] / 1000
    p, extra = motion.flight_robot(number)
    if GYRO:                                                          # F11: the gyro's scale is not known to better than this (per cent, either way): a quarter turn is not quite one
        p["sense"]["scale_yaw"] = 1.0 + 0.01 * GYRO * float(np.random.default_rng(550000 + number).uniform(-1.0, 1.0))
    own = np.random.default_rng(770000 + number * 7 + list(motion.PATTERNS).index(name) - len(motion.FLIGHT))
    place = ROOMS[where[0]] if where else None
    if place:                                                         # F11: the landing, hard on all sides
        crooked, off = float(own.uniform(-place["crooked"], place["crooked"])) if not isinstance(place["crooked"], tuple) else 0.0, (float(own.uniform(-place["off"], place["off"])), float(own.uniform(-place["off"], place["off"])))
        if "beside" in place:                                         # beside a wall, to the left or the right; facing it, where the room says so
            side = 1.0 if own.uniform() < 0.5 else -1.0
            off = (off[0], side * float(own.uniform(*place["beside"])))
            if isinstance(place["crooked"], tuple):
                crooked = side * float(own.uniform(*place["crooked"]))
        room = {"at": GO + 0.5, "do": "room", "long": place["long"], "wide": place["wide"], "start": (place["behind"] - place["long"] / 2 + off[0], off[1]), "heading": crooked,
                "hard": scenario.HARD_WALL}
        if place.get("sides"):
            room["sides"] = place["sides"]
        if place.get("tilt"):
            room["tilt"] = (place["tilt"], float(own.uniform(-180.0, 180.0)))
    else:
        crooked, off = float(own.uniform(-CROOKED, CROOKED)), (float(own.uniform(-OFF, OFF)), float(own.uniform(-OFF, OFF)))
        wide = FLOOR_WIDE + CARPET_WIDE
        room = {"at": GO + 0.5, "do": "room", "long": LONG, "wide": wide, "start": (off[0], -CARPET_WIDE / 2 + off[1]), "heading": crooked, "hard": scenario.HARD_WALL,
                "carpet": (wide / 2 - CARPET_WIDE, *CARPET)}
    actions = [{"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False}, room, {"at": GO + 1.0, "do": "pattern", "steps": motion.PATTERNS[name]}]
    first = (p["place"]["roll_balance"] + extra["start"][0], p["place"]["pitch_balance"] + extra["start"][1])
    if HANDS == "his" and raised(version):
        first, hands = raise_up(own, p)
        actions = [*hands, room, {"at": GO + 1.0, "do": "pattern", "steps": motion.PATTERNS[name]}]
    if os.environ.get("ROBOT_WORSE", "") == "balance":                # F12 (search.py): the angle at which it balances front to back moves by 2 deg, 20 s into the run, over 2 s (flight 3: 2.5 were seen once)
        moved = 2.0 if own.uniform() < 0.5 else -2.0
        actions += [{"at": GO + 20.0 + 0.4 * i, "do": "balance", "pitch": moved * (i + 1) / 5} for i in range(5)]
        actions.sort(key=lambda a: a["at"])
    if os.environ.get("ROBOT_WORSE", "") == "low":                    # F14: the battery reads 22.7 V (and the motors give less: motion.flight_robot)
        actions = [*actions, {"at": GO + 8.0, "do": "battery", "mv": 22700}]   # after the start: under 23.0 V no start is taken
    if os.environ.get("ROOM_HANDS_TURN"):                             # F14: hands that turn the body as they let go: 10 to 30 deg/s either way in 0.3 s, from 0.1 s
        twist = np.random.default_rng(660000 + number * 13 + list(motion.PATTERNS).index(name))   # before the start is asked until they are gone (flight 4's start 6: 6 deg in 0.5 s)
        rate = float(twist.uniform(10.0, 30.0)) * (1.0 if twist.uniform() < 0.5 else -1.0)
        actions = [{**a, "yaw": rate / 0.3} if a["do"] == "push" and a.get("hands") and a["at"] >= GO - 0.1 else a for a in actions]   # until they let go
    if os.environ.get("ROOM_LINK_LOST"):                              # F14: the link is lost so many times in the run, at any moment of its first 150 s (one of
        chance = np.random.default_rng(880000 + number * 11 + list(motion.PATTERNS).index(name))   # them in the first 3 s after the motors came on), for 1.5 to 20 s
        for i in range(int(os.environ["ROOM_LINK_LOST"])):
            at = GO + (float(chance.uniform(0.3, 3.0)) if i == 0 and chance.uniform() < 0.34 else float(chance.uniform(3.0, 150.0)))
            actions += [{"at": at, "do": "link", "value": False}, {"at": at + float(chance.uniform(1.5, 20.0)), "do": "link", "value": True}]
        actions.sort(key=lambda a: a["at"])
    if os.environ.get("ROOM_GYRO_KNOWN"):                             # F18: also a gyro that is right (ROOM_GYRO 0) can be told so: then it is flown as a calibrated one. F17: the calibration was made: the firmware is told its gyro's scale (command 66, from 2.9.3 on), to within so many per cent.
        err = 0.01 * float(os.environ["ROOM_GYRO_KNOWN"]) * np.random.default_rng(990000 + number).uniform(-1.0, 1.0, 2)   # left and right apart, as the calibration measures them
        byte = lambda x: int(np.clip(round(4000.0 * x), -127, 127)) & 0xFF                             # noqa: E731  (in steps of 1/4000: true rate = read rate times 1 + x)
        true = p["sense"]["scale_yaw"] - 1.0                           # the sensor reads the true rate divided by its scale (plant_port.c)
        actions = [{"at": 0.5, "do": "command", "code": 0x66, "arg": (byte(true + err[0]) << 8) | byte(true + err[1])}, *actions]
    if os.environ.get("ROOM_BELT_TOLD"):                              # F19: page 6 is told the belt's slack before the start, in tenths of a count (flight 6: 10), as the app's Firmware page does
        actions = [{"at": 0.6, "do": "command", "code": 0x61, "arg": 0}, {"at": 1.1, "do": "settings", "values": [int(os.environ["ROOM_BELT_TOLD"])]}, *actions]
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": name, "duration_s": GO + RUN_MOST, "robot": {}, "actions": actions}, stop_after_run=1.0, params=p,
                        roll=first[0], pitch=first[1], delay_ticks=late / 5, seed=number)
    return rec, place, crooked


def one(task: tuple) -> dict:
    name, number = task[0], task[1]
    rec, place, crooked = played(task)
    state = rec.notes.get("pattern_state", {})
    how, step, at = state.get("ended", ("time", state.get("at", 0), len(rec.t) * silk.DT))
    runs = rec.runs()
    i0 = round(GO / silk.DT)
    i1 = min(len(rec.t) - 1, round((runs[0][1] if runs and runs[0][1] is not None else len(rec.t) * silk.DT) / silk.DT))
    path = rec.notes["room"]["path"]
    home = next((x for x in path if x[0] >= GO), path[0])
    last = next((x for x in reversed(path) if x[0] <= i1 * silk.DT - 0.5), path[-1])
    truth = np.array(rec.truth)
    sent, told = rec.notes.get("sent", []), [x for x in rec.told]
    said = next(((a, b) for t, what, a, b in reversed(told) if what == 8), None)
    return {"pattern": name, "robot": number, "how": how, "step": step, "of": len(motion.PATTERNS[name]), "turned": turns_of(rec, GO, i1 * silk.DT), "seconds": at - GO, "reason": runs[0][2] if runs and runs[0][1] is not None else 0,
            "crooked": crooked, "from_home_m": math.hypot(last[1] - home[1], last[2] - home[2]), "faces_deg": float((truth[i1 - 100, 2] - truth[i0, 2] + 180) % 360 - 180),
            "said_mm": None if said is None else said[0], "said_deg": None if said is None else said[1] / 10,
            "walls": len(rec.notes.get("wall_hits", [])), "felt": sum(1 for x in told if x[1] == 2), "spent": sum(1 for x in told if x[1] == 5),
            "side_hits": len(rec.notes.get("side_hits", [])), "held": sum(1 for x in told if x[1] == 10), "gone_mm": [x[2] for x in told if x[1] == 9],
            "on_carpet_s": 0.0 if place else sum(1 for x in path if x[2] > FLOOR_WIDE + CARPET_WIDE - CARPET_WIDE - (FLOOR_WIDE + CARPET_WIDE) / 2) * 0.1,
            "came_home": any(n == "come_home" for _, n, _ in sent), "course": drives_of(rec, GO, i1 * silk.DT, path, home, crooked), **figures(rec, i0, i1, sent, told)}


def report(rows: list[dict], version: str) -> dict:
    out = {"version": version, "runs": {}}
    print(f"\nfirmware {version}: the room is {LONG} m of hard floor, {FLOOR_WIDE} m wide, a carpet beside it; starts crooked by up to {CROOKED:.0f} deg")
    for name in motion.FLIGHT3:
        mine = [r for r in rows if r["pattern"] == name]
        if not mine:
            continue
        whole = [r for r in mine if r["how"] == "whole"]
        f = {"robots": len(mine), "whole": len(whole), "seconds": float(np.median([r["seconds"] for r in mine])),
             "from_home_m": [float(np.median([r["from_home_m"] for r in whole])), float(max(r["from_home_m"] for r in whole))] if whole else None,
             "faces_deg": [float(np.median([abs(r["faces_deg"]) for r in whole])), float(max(abs(r["faces_deg"]) for r in whole))] if whole else None,
             "walls": int(sum(r["walls"] for r in mine)), "felt": int(sum(r["felt"] for r in mine)), "spent": int(sum(r["spent"] for r in mine)),
             "silk": {kind: silk.gather([r["moments"][kind] for r in mine if kind in r["moments"]]) for kind in ("start", "turn", "drive", "bump", "end")},
             "standing": silk.gather([{k: r[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")} for r in mine])}
        out["runs"][name] = f
        print(f"\n{name}: whole {len(whole)} of {len(mine)}, {f['seconds']:.0f} s; walls touched {f['walls']} (felt {f['felt']}), drives ended with wheels spent {f['spent']}")
        if whole:
            print(f"   at the end: {f['from_home_m'][0]:.2f} m from home (worst {f['from_home_m'][1]:.2f}), {f['faces_deg'][0]:.1f} deg off its first direction (worst {f['faces_deg'][1]:.1f})")
        for r in sorted((r for r in mine if r["how"] != "whole"), key=lambda r: r["robot"]):
            print(f"   robot {r['robot']}: {r['how']} in step {r['step'] + 1} of {r['of']} after {r['seconds']:.0f} s, reason {r['reason']}, crooked {r['crooked']:+.0f} deg, walls {r['walls']}")
        for kind in ("start", "turn", "drive", "bump"):
            if f["silk"][kind].get("n"):
                print("   " + silk.line(f"{kind} ({f['silk'][kind]['n']} runs)", f["silk"][kind]))
        print("   " + silk.line("standing and waits", {"jolt": None, **f["standing"]}))
    whole, runs = sum(f["whole"] for f in out["runs"].values()), sum(f["robots"] for f in out["runs"].values())
    out["whole"], out["of"] = whole, runs
    print(f"\nwhole runs in the room: {whole} of {runs}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--robots", type=int, default=10)
    parser.add_argument("--version", default="now")
    parser.add_argument("--only", nargs="*", help="only the runs whose name holds one of these words")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--workers", type=int, default=0)
    args = parser.parse_args()
    began = time.time()
    if args.version == "now":
        library = str(fwcore.build())
    else:
        import versions
        library = str(versions.library(args.version))
    names = [n for n in motion.FLIGHT3 if not args.only or any(x in n for x in args.only)]
    tasks = [(name, delay_proof.FIRST + i, args.version) for name in names for i in range(args.robots)]
    import os
    with Pool(args.workers or min(len(tasks), os.cpu_count() or 4), initializer=prepare, initargs=(library,)) as pool:
        rows = pool.map(one, tasks, chunksize=1)
    out = report(rows, args.version)
    out["rows"] = [{k: v for k, v in r.items()} for r in rows]
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"{time.time() - began:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
