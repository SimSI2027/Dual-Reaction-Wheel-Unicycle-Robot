# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F20, open firmware 3.1.0, in simulation: does it work at all? Nothing here touches a robot.

    python firmware/scripts/f20.py                    # every part on 16 robots (about five minutes)
    python firmware/scripts/f20.py --only arcs --runs 32 [--first 500]
    python firmware/scripts/f20.py --only holds --defines HOLD_EASES=5.0f

The owner's order: "The simulation was wrong about the shake (1.1 % said, 5 % flown), so do NOT polish numbers in it. Use it only to see that something
works at all; THE ROBOT DECIDES, in flight." So this tells, for each part, how many robots stood to the end and the middle of what the part is about, and
no number of the firmware was chosen on small differences here.

The robots are motion.py's flight robots on the model's tight belt (MODEL_BELT=tight), with a tyre that rolls round when it leans (MODEL_CONE=23:
plant_port.c, plant_tyre_cone; not fitted, no flight has leant yet).

Parts:
    holds   each set of the standing wheel's hold (command 67 01 SS): 20 s of standing and eight quarter turns; flips a second, the wheel's way in a turn
    lab     the lab's sets (command 67 00 03): what it measured in each slot, which set it kept; its pushes and random orders (67 00 02): whether they were stood
    ladder  circles of 60, 45, 30, 20, 15 and 12 cm in one run (67 02 RR), a tighter one only after the one before held: how far down it gets
    arcs    turns asked for while it rolls: a quarter arc of 60, 30 and 15 cm, a full circle, a slalom, an eight, under the dash and the sprint
    spins   ten full turns in a tiny circle without a stop (turning law 3, the sprint), to the left and to the right
    spot    the fastest full turn and double turn on the spot (turning law 3) beside the brisk law's (1)
    day     flight 9's runs as the app plays them (F22), each whole; the floor each needs beside the landing's 3.3 m ahead and 1.0 m to the left
    sprint  legs of 1.56 and 2.08 m out and back under driving law 3: top speed, seconds
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import sys
import time
from pathlib import Path

import numpy as np

os.environ.setdefault("MODEL_BELT", "tight")
os.environ.setdefault("MODEL_CONE", "23")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "tests" / "model"), str(Path(__file__).resolve().parent)]
import delay_budget  # noqa: E402
import delay_proof  # noqa: E402
import monte_carlo  # noqa: E402
import motion  # noqa: E402
from monte_carlo import fwcore, scenario  # noqa: E402

GO, M = motion.GO, motion.M
DT = 0.005


def law(turn: int, drive: int) -> dict:
    return {"law": turn << 4 | drive}


def turns(*deg: int) -> list[dict]:
    return [{"turn": d} for d in deg]


def arcs(*deg: int) -> list[dict]:
    return [{"arc": d} for d in deg]


HOLD_NAMES = ("0 quiet stand, firm in a turn", "1 the same with the hum", "2 quiet throughout (2.9.4)", "3 firm throughout (3.0.0, flight 7)", "4 half as firm, from 4 mm",
              "5 simple", "6 simple with the hum")   # 3.1.1 (F21)
ROOM = (330.0, 100.0)   # cm ahead and to the left of the start: what the owner's landing has (F21)


def in_a_drive(quarters: int, *steps: dict) -> list[dict]:
    return [{"roll": quarters, "then": 0.3}, *steps, {"rolled": 1}, {"stand": 2}, {"home": 1}, {"stand": 2}]


def curves(drive: int) -> list[dict]:
    first = [law(1, drive), {"radius": 45}, *in_a_drive(CURVE_ROLL, *arcs(90))] if drive == 1 else []   # under the sprint it needs 1.0 m and more to the left: 45 cm and what it rolls until it stands
    return [{"stand": 4}, *first, law(2, drive), {"radius": 0}, *in_a_drive(CURVE_ROLL, *arcs(90)), law(3, drive), *in_a_drive(CURVE_ROLL, *arcs(90))]


CURVE_ROLL, SLALOM_ROLL, EIGHT_ROLL, CIRCLE_ROLL, SPIN_ROLL, ASIDE = (int(x) for x in os.environ.get("F21_ROLLS", "7,8,8,10,12,5").split(","))
# Flight 9's day as the app plays it (TestPattern.Flight9Day), each run whole. (Its second run, the sprint with the weight, is this first one with another balance point: --shift.)
DAY: dict[str, list[dict]] = {
    "day 1: the sprint": [{"stand": 4}, law(1, 3), {"dist": 30}, {"turn": 180}, {"dist": 30}, {"turn": -180}, {"dist": 30}, {"turn": 180}, {"dist": 30}, {"turn": -180}, {"home": 1}, {"stand": 3}],
    "day 3: curves": curves(1),
    "day 4: fast curves": curves(3),
    "day 5: circles": [{"stand": 4}, law(1, 3), *[x for r in (45, 30, 20, 15, 12) for x in ({"radius": r}, {"roll": CIRCLE_ROLL, "then": 0.3}, {"arc": 360}, {"rolled": 1}, {"stand": 1}, {"home": 1}, {"stand": 2})]],
    "day 6: the slalom": [{"stand": 4}, law(2, 1), *in_a_drive(SLALOM_ROLL, *arcs(45, -90, 90, -45))],
    "day 7: the fast eight": [{"stand": 4}, law(3, 3), {"turn": 90}, {"dist": ASIDE}, {"turn": -90}, *in_a_drive(EIGHT_ROLL, *arcs(360, -360))],
    "day 8: fast turns on the spot": [{"stand": 4}, law(3, 1), *turns(360, -360, 360, 360, -360, -360), {"home": 1}, {"stand": 3}],
    "day 9: ten spins in a tiny circle": [{"stand": 4}, law(3, 3), {"turn": -360}, *in_a_drive(SPIN_ROLL, *[{"arc": 360, "more": True} for _ in range(9)], {"arc": 360})],
    "day 10: the lab, which hold": [{"stand": 4}, law(1, 1), {"lab": 3}, {"stand": 2}, {"home": 1}, {"stand": 3}],
}
PATTERNS: dict[str, list[dict]] = {
    **DAY,
    **{f"holds: {name}": [{"stand": 4}, law(1, 1), {"hold": i}, {"stand": 20}, *turns(90, 90, 90, 90, -90, -90, -90, -90), {"stand": 4}] for i, name in enumerate(HOLD_NAMES)},
    "lab: the sets": [{"stand": 4}, law(1, 1), {"lab": 3}, {"stand": 2}, {"home": 1}, {"stand": 3}],
    "lab: the pushes and the random orders": [{"stand": 4}, law(1, 1), {"lab": 2}, {"stand": 2}, {"home": 1}, {"stand": 3}],
    "ladder: circles of 60, 45, 30, 20, 15 and 12 cm, sprint": [{"stand": 4}, law(1, 3), *[x for r in (60, 45, 30, 20, 15, 12) for x in (
        {"radius": r}, {"roll": 16, "then": 0.3}, {"arc": 360}, {"rolled": 1}, {"stand": 1}, {"home": 1}, {"stand": 2})]],
    **{f"arcs: quarter, {r} cm, {name}": [{"stand": 4}, law(t, d), {"roll": 14, "then": 0.3}, *arcs(90), {"rolled": 1}, {"stand": 2}, {"home": 1}, {"stand": 3}]
       for t, r in ((1, 60), (2, 30), (3, 15)) for d, name in ((1, "dash"), (3, "sprint"))},
    **{f"arcs: circle, {r} cm, {name}": [{"stand": 4}, law(t, d), {"roll": 12, "then": 0.3}, *arcs(360), {"rolled": 1}, {"stand": 2}, {"home": 1}, {"stand": 3}]
       for t, r in ((2, 30), (3, 15)) for d, name in ((1, "dash"), (3, "sprint"))},
    **{f"arcs: slalom, 30 cm, {name}": [{"stand": 4}, law(2, d), {"roll": 20, "then": 0.3}, *arcs(45, -90, 90, -90, 45), {"rolled": 1}, {"stand": 2}, {"home": 1}, {"stand": 3}]
       for d, name in ((1, "dash"), (3, "sprint"))},
    **{f"arcs: eight, 30 cm, {name}": [{"stand": 4}, law(2, d), {"roll": 18, "then": 0.3}, *arcs(360, -360), {"rolled": 1}, {"stand": 2}, {"home": 1}, {"stand": 3}]
       for d, name in ((1, "dash"), (3, "sprint"))},
    **{f"spins: ten {name}, 15 cm, sprint": [{"stand": 4}, law(3, 3), {"roll": 12, "then": 0.3}, *[{"arc": way * 360, "more": True} for _ in range(9)], {"arc": way * 360},
                                              {"rolled": 1}, {"stand": 2}, {"home": 1}, {"stand": 3}] for way, name in ((1, "left"), (-1, "right"))},
    **{f"spins: wound up, ten {name}, 15 cm, sprint": [{"stand": 4}, law(3, 3), {"turn": -way * 360}, {"roll": 12, "then": 0.3}, *[{"arc": way * 360, "more": True} for _ in range(9)],
                                                        {"arc": way * 360}, {"rolled": 1}, {"stand": 2}, {"home": 1}, {"stand": 3}] for way, name in ((1, "left"), (-1, "right"))},
    **{f"spins: three {name}, 15 cm, sprint": [{"stand": 4}, law(3, 3), {"roll": 12, "then": 0.3}, *[{"arc": way * 360, "more": True} for _ in range(2)], {"arc": way * 360}, {"rolled": 1}, {"stand": 2}, {"home": 1}, {"stand": 3}]
       for way, name in ((1, "left"), (-1, "right"))},
    **{f"spot: {name}, law {t}": [{"stand": 4}, law(t, 1), *turns(*deg), {"stand": 3}] for t in (1, 3) for name, deg in (("full turns", (360, -360)), ("double turns", (360, 360, -360, -360)))},
    **{f"sprint: legs of {q * 5.2:.0f} cm": [{"stand": 4}, law(1, 3), {"dist": q}, {"turn": 180}, {"dist": q}, {"turn": -180}, {"dist": q}, {"turn": 180}, {"dist": q}, {"turn": -180},
                                             {"home": 1}, {"stand": 3}] for q in (30, 40)},
}


def flips_of(cmd: np.ndarray, wheel: np.ndarray) -> tuple[float, int, int]:
    """As jagged.py reads a flown run: (flips a second, seconds with 4 or more, seconds) while it stands; 25 rows a second, the mean of each."""
    rows = len(cmd) // 8
    pwm, rolls = cmd[:rows * 8].reshape(rows, 8).mean(1), wheel[:rows * 8].reshape(rows, 8).mean(1)
    seconds = jagged = flips = 0
    for i in range(0, rows - 25, 25):
        if abs(rolls[i:i + 25].mean()) > 1.5:
            continue
        step = np.diff(pwm[i:i + 25])
        ways = np.sign(step[np.abs(step) > 300.0])
        n = int(np.sum(ways[1:] != ways[:-1]))
        seconds, jagged, flips = seconds + 1, jagged + (n >= 4), flips + n
    return flips / max(1, seconds), jagged, seconds


def one(task: tuple) -> dict:
    name, number, late = task
    p, extra = motion.flight_robot(number)
    p["place"]["roll_balance"] += float(os.environ.get("F22_SHIFT", "0"))   # deg, positive = left: a weight on one side
    steps = PATTERNS[name]
    actions = [{"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False}, {"at": GO + 1.0, "do": "pattern", "steps": steps}]
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": name, "duration_s": GO + 420.0, "robot": {}, "actions": actions}, stop_after_run=1.0, params=p,
                        roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1], delay_ticks=late / 5, seed=number)
    state = rec.notes.get("pattern_state", {})
    how, step, at = state.get("ended", ("time", state.get("at", 0), len(rec.t) * DT))
    runs = rec.runs()
    truth, counts, cmd = np.array(rec.truth), np.array(rec.counts, float), np.array(rec.cmd, float)
    i0, i1 = round((GO + 6.0) / DT), min(len(truth), round(at / DT) - 20)
    lean = truth[:, 0] - p["place"]["roll_balance"]
    out = {"pattern": name, "robot": number, "how": how, "step": step, "seconds": at - GO, "reason": runs[0][2] if runs and runs[0][1] is not None else 0,
           "fell": bool(np.abs(truth[:round(at / DT), :2] - [p["place"]["roll_balance"], p["place"]["pitch_balance"]]).max() > 30.0) or (how == "stopped" and runs and runs[0][2] == 1),
           "wheels": float(np.abs(counts[i0:i1, :2]).max() / 20) if i1 > i0 else 0.0, "lean": float(np.abs(lean[i0:i1]).max()) if i1 > i0 else 0.0,
           "told": [(round(t - GO, 2), n, a, b) for t, n, a, b in rec.told if n >= 15]}
    if len(cmd) > i0 + 400:
        out["flips"], out["jagged"], out["stood"] = flips_of(-cmd[i0:, 2], counts[i0:, 2])
    rolled = np.cumsum(counts[:, 2]) * M
    speed = np.abs(np.convolve(np.diff(rolled) * 200.0, np.ones(100) / 100, mode="valid"))
    out["top"] = float(speed.max()) if len(speed) else 0.0
    # where the wheel went, from the true heading and its counts
    yaw = np.radians(truth[:, 2] - truth[min(len(truth) - 1, round(GO / DT)), 2])
    x, y = np.cumsum(counts[:, 2] * M * np.cos(yaw)), np.cumsum(counts[:, 2] * M * np.sin(yaw))
    out["ends_m"] = float(np.hypot(x[-1], y[-1]))
    k = [int(x.argmax()), int(y.argmax()), int(y.argmin())]
    steps_at = [next((f"{s[1]}{s[2] or ''}" for s in reversed(rec.notes.get("sent", [])) if s[0] <= i * DT), "") for i in k]
    out["where"] = f"ahead after {steps_at[0]} ({k[0] * DT - GO:.0f} s), left after {steps_at[1]} ({k[1] * DT - GO:.0f} s), right after {steps_at[2]} ({k[2] * DT - GO:.0f} s)"
    out["room"] = [float(100 * v) for v in (x.min(), x.max(), y.min(), y.max())]    # cm: how far behind and ahead of the start, to its right and to its left
    made, asked = [], rec.notes.get("arcs", [])
    if len(asked) > 1 and asked[0][2] is None and asked[-1][2] is not None:  # several asked at once: one arc of them all
        asked = [[asked[0][0], sum(a[1] for a in asked), asked[-1][2]]]
    for began, deg, ended in asked:
        if ended is None:
            continue
        i, j = round(began / DT), min(len(yaw) - 1, round(ended / DT))
        j0 = j
        fast = np.nonzero(np.abs(np.diff(np.degrees(yaw[i:j + 1]))) * 200.0 > 0.5 * np.abs(np.diff(np.degrees(yaw[i:j + 1]))).max() * 200.0)[0]
        if len(fast) > 20:  # the part of it that goes round: from the first to the last tick at half its fastest rate
            i, j = i + int(fast[0]), i + int(fast[-1])
        turned, way = float(np.degrees(yaw[j] - yaw[i])), float(abs(rolled[j] - rolled[i]))
        ended = began + (j - i) * DT
        made.append({"deg": deg, "turned": turned, "all": float(np.degrees(yaw[j0] - yaw[round(began / DT)])), "s": ended - began, "radius": way / max(1e-6, abs(np.radians(turned))), "lean": float(np.abs(lean[i:j + 1]).max()),
                     "speed": way / max(1e-6, ended - began), "wheels": float((counts[j, 0] + counts[j, 1] - counts[i, 0] - counts[i, 1]) / 20)})
    out["arcs"] = made
    spots = []
    for a, b in zip(rec.notes.get("sent", []), [*rec.notes.get("sent", [])[1:], (len(rec.t) * DT, "end", None)]):
        if a[1] == "turn_by" and not rec.notes.get("arcs"):
            i, j = round(a[0] / DT), min(len(yaw) - 1, round(b[0] / DT))
            rate = np.abs(np.convolve(np.diff(np.degrees(yaw[i:j + 1])) * 200.0, np.ones(20) / 20, mode="valid"))
            done = np.nonzero(np.abs(np.degrees(yaw[i:j + 1] - yaw[i])) >= abs(a[2]) - 5.0)[0]
            spots.append({"deg": a[2], "s": b[0] - a[0], "there": float(done[0] * DT) if len(done) else None, "rate": float(rate.max()) if len(rate) else 0.0,
                          "off": float(np.degrees(yaw[j] - yaw[i]) - a[2]), "way_cm": float(np.ptp(rolled[i:j + 1]) * 100)})
    out["spots"] = spots
    return out


def mid(values, digits: int = 1) -> str:
    values = [v for v in values if v is not None]
    return "-" if not values else f"{np.median(values):.{digits}f} ({np.percentile(values, 90):.{digits}f})"


def report(rows: list[dict], names: list[str]) -> None:
    for name in names:
        mine = [r for r in rows if r["pattern"] == name]
        whole = [r for r in mine if r["how"] == "whole"]
        fell = sum(r["fell"] for r in mine)
        why = sorted({(r["how"], r["reason"]) for r in mine if r["how"] != "whole"})
        line = f"{name}: whole {len(whole)} of {len(mine)}, fell {fell}" + (f", ended {why}" if why else "") + f"; {mid([r['seconds'] for r in whole], 0)} s"
        if name.startswith("holds"):
            line += (f"; flips a second {mid([r.get('flips') for r in whole])}, jagged seconds {sum(r.get('jagged', 0) for r in whole)} of {sum(r.get('stood', 0) for r in whole)}"
                     f"; the wheel's way in a quarter turn {mid([s['way_cm'] for r in whole for s in r['spots']])} cm, a turn takes {mid([s['s'] for r in whole for s in r['spots']])} s")
        elif name.startswith(("ladder", "day 5")):
            held = [min([a // 10 for _, n, a, _ in r["told"] if n == 22 and a % 10 == 1], default=0) for r in whole]
            made = [a for r in whole for a in r["arcs"]]
            line += (f"; the tightest circle it took: {sorted((c, held.count(c)) for c in set(held))} cm; most lean {mid([r['lean'] for r in whole])} deg, fastest wheel {mid([r['wheels'] for r in whole], 0)},"
                     f" {mid([a['s'] * 360 / max(1.0, abs(a['turned'])) for a in made])} s a full turn, ends {mid([100 * r['ends_m'] for r in whole], 0)} cm from home")
        elif name.startswith("lab: the pushes"):
            line += (f"; pushes told {mid([sum(n == 20 for _, n, _, _ in r['told']) for r in whole], 0)}, orders told {mid([sum(n == 23 and a != 0 for _, n, a, _ in r['told']) for r in whole], 0)},"
                     f" calms scored {mid([sum(n == 15 and a >= 2000 for _, n, a, _ in r['told']) for r in whole], 0)}: {mid([b / 10 for r in whole for _, n, a, b in r['told'] if n == 15 and a >= 2000])};"
                     f" most lean {mid([r['lean'] for r in whole])} deg, fastest wheel {mid([r['wheels'] for r in whole], 0)}, ends {mid([100 * r['ends_m'] for r in whole], 0)} cm from home")
        elif name.startswith(("lab", "day 10")):
            best = [b for r in whole for _, n, a, b in r["told"] if n == 19 for b in [a]]
            line += f"; kept the set: {sorted((s, best.count(s)) for s in set(best))}; pushes told {mid([sum(n == 20 for _, n, _, _ in r['told']) for r in whole], 0)}"
            for s in range(len(HOLD_NAMES)):
                slots = [(a, b) for r in whole for _, n, a, b in r["told"] if n == 15 and a % 100 == s]
                stands = [(a, b) for r in whole for k, (_, n, a, b) in enumerate(r["told"]) if n == 16 and r["told"][k - 1][1] == 15 and r["told"][k - 1][2] % 100 == s]
                moves = [(a, b) for r in whole for k, (_, n, a, b) in enumerate(r["told"]) if n == 18 and k >= 3 and r["told"][k - 3][1] == 15 and r["told"][k - 3][2] % 100 == s]
                line += (f"\n      set {s}: score {mid([b / 10 for _, b in slots])}, flips a second {mid([a / 10 for a, _ in stands])}, rate {mid([b / 10 for _, b in stands])} deg/s,"
                         f" the wheel's way in a turn {mid([a for a, _ in moves], 0)} mm, moves {mid([b / 10 for _, b in moves])} s")
        elif name.startswith(("arcs", "spins", "day 3", "day 4", "day 6", "day 7", "day 9")):
            made = [a for r in whole for a in r["arcs"]]
            line += (f"; radius {mid([100 * a['radius'] for a in made], 0)} cm, lean {mid([a['lean'] for a in made])} deg, {mid([a['s'] * 360 / max(1.0, abs(a['turned'])) for a in made])} s a full turn, {mid([abs(a['all']) / 360 for a in made])} turns made,"
                     f" {mid([a['speed'] for a in made], 2)} m/s, off {mid([abs(a['all'] - a['deg']) for a in made])} deg, A + B a turn {mid([abs(a['wheels']) * 360 / max(1.0, abs(a['turned'])) for a in made], 0)};"
                     f" most lean {mid([r['lean'] for r in whole])}, fastest wheel {mid([r['wheels'] for r in whole], 0)}, ends {mid([100 * r['ends_m'] for r in whole], 0)} cm from home")
        elif name.startswith(("spot", "day 8")):
            spots = [s for r in whole for s in r["spots"]]
            line += (f"; a turn is there after {mid([s['there'] for s in spots])} s and over after {mid([s['s'] for s in spots])} s, fastest {mid([s['rate'] for s in spots], 0)} deg/s,"
                     f" off {mid([abs(s['off']) for s in spots])} deg, the wheel's way {mid([s['way_cm'] for s in spots])} cm, fastest wheel {mid([r['wheels'] for r in whole], 0)}")
        else:
            line += f"; top speed {mid([r['top'] for r in whole], 2)} m/s, fastest wheel {mid([r['wheels'] for r in whole], 0)}, ends {mid([100 * r['ends_m'] for r in whole], 0)} cm from home"
        if name.startswith("day"):
            line += f"; beyond the landing: {sum(r['room'][1] > ROOM[0] or r['room'][3] > ROOM[1] for r in mine)} of {len(mine)} runs"
        if whole and not name.startswith("holds"):
            room = np.array([r["room"] for r in whole])
            line += (f"; floor used, the middle run and the widest: {-np.median(room[:, 0]):.0f} and {-room[:, 0].min():.0f} cm behind the start, {np.median(room[:, 1]):.0f} and {room[:, 1].max():.0f} ahead,"
                     f" {-np.median(room[:, 2]):.0f} and {-room[:, 2].min():.0f} to the right, {np.median(room[:, 3]):.0f} and {room[:, 3].max():.0f} to the left")
        print(line)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--runs", type=int, default=16)
    ap.add_argument("--first", type=int, default=7000, help="the first robot's number (fresh ones: another)")
    ap.add_argument("--only", action="append", help="a part, or a part of a pattern's name")
    ap.add_argument("--defines", default="", help="numbers of the firmware for a study, as -D: NAME=value,NAME=value")
    ap.add_argument("--far", type=float, default=0.0, help="print the runs that went further than so many cm from their start, any way")
    ap.add_argument("--list", type=int, default=0, help="print so many single runs that did not end whole")
    ap.add_argument("--shift", type=float, default=0.0, help="the balance point so many degrees to the left (a weight on that side)")
    args = ap.parse_args()
    os.environ["F22_SHIFT"] = str(args.shift)
    began, late = time.time(), delay_budget.budget()["expected_us"] / 1000
    if args.defines:
        os.environ["FW_MODEL_DEFINES"] = args.defines
        os.environ["FW_MODEL_BUILD"] = "model-f20-" + "".join(c if c.isalnum() else "_" for c in args.defines)[:60]
        import importlib
        importlib.reload(fwcore)
    library = str(fwcore.build(fwcore.FW / "build" / os.environ.get("FW_MODEL_BUILD", "model-f20")))
    names = [n for n in PATTERNS if not args.only or any(x in n for x in args.only)]
    with multiprocessing.Pool(initializer=delay_proof.prepare, initargs=(library, monte_carlo.SLACK)) as pool:
        rows = pool.map(one, [(name, args.first + n, late) for name in names for n in range(args.runs)], chunksize=1)
    print(f"{args.runs} robots from {args.first}, the model's tight belt, cone {os.environ['MODEL_CONE']}, {time.time() - began:.0f} s" + (f", {args.defines}" if args.defines else ""))
    report(rows, names)
    for r in [r for r in rows if max(r["room"][1], r["room"][3], -r["room"][0], -r["room"][2]) > args.far > 0]:
        print(f"   far: {r['pattern']}, robot {r['robot']}: {r['how']} in step {r['step'] + 1} after {r['seconds']:.1f} s, reason {r['reason']}, top {r['top']:.2f} m/s; "
              + "{:.0f} cm behind, {:.0f} ahead, {:.0f} right, {:.0f} left".format(-r["room"][0], r["room"][1], -r["room"][2], r["room"][3]) + f"; {r['where']}")
    for r in [r for r in rows if r["how"] != "whole"][:args.list]:
        print(f"   {r['pattern']}, robot {r['robot']}: {r['how']} in step {r['step'] + 1} after {r['seconds']:.1f} s, reason {r['reason']}, fell {r['fell']}, lean {r['lean']:.1f}, wheel {r['wheels']:.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
