# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F17's campaign (2026-12-27): the line, the waits and exact turns, by the model's own truth, on simulated robots nobody chose on. No robot.

    python firmware/scripts/campaign17.py 2.9.2 now [--robots 24] [--first 99000] [--gyro 3] [--known 0.2] [--patterns laps,turns,half,wall,square]
                                                    [--classes plain,shaky,...] [--json firmware/build/campaign17.json]

Every robot has hands like the owner's and the start as flown (room.raise_up, room.LAGS). On top of campaign14.py's classes:
  --gyro P     the gyro's scale about the vertical is off by up to P per cent, either way (the datasheet allows 3); nothing tells the firmware
               All versions are judged with the same gyro only with --gyro 0 --known 0 (F18): an older firmware cannot be told its scale, so with
               --gyro 3 --known 0.1 its turns carry an error that 2.9.3's do not, and a table of turns then shows the calibration, not the law.
  --known Q    ... and it was calibrated: before the start the firmware is told the scale to within Q per cent (command 66, from 2.9.3 on;
               an older firmware does not know the command and flies as without)

What is told (the owner's order for F17):
  whole        runs played to their end; and what ended the others
  line         where the robot truly is when a lap ends, beside the line it set out on, cm (middle, 9 in 10, worst), and how far its true direction
               is off then; the same at the run's end ("home"): the robot's own count cannot see either
  wait         seconds between a drive's order and the wheel setting out (2 counts a tick its way: 0.3 to 0.5 s of that is the lean that begins any drive), and seconds a drive stands in its middle; the share of drives that wait
               more than 1 s; the most the true heading is off its course meanwhile
  turns        by size (45, 90, 180, 360): the true error once the firmware says the turn is over, and half a second later; the share within 1 deg;
               seconds from the order until it is over; how far the drive wheel moved meanwhile (cm); A + B left in the wheels; one movement
               (flight_report.measure's "clean")
  same way     quarter turns that follow one the same way: clean, of all
  catch        the wheel's way in the first 3 s after the hands, cm
  shake        seconds that shake (shake_sim.shake_of)
The exit status is 0 always: it informs.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

FW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FW / "scripts"), str(FW / "tests" / "model"), str(FW / "tests")]

import campaign14  # noqa: E402

TURNING, HOMING, BUMPED = 32, 16384, 4096
DT = 0.005
PATTERNS = {"laps": "Flight 4: out and back", "turns": "Flight 4: turns the same way", "half": "Flight 4: half and full turns", "wall": "Flight 4: the wall",
            "fast": "Flight 4: out and back, fast", "faster": "Flight 7: out and back, faster", "spinsl": "Flight 7: ten spins left", "spinsr": "Flight 7: ten spins right", "turns7": "Flight 7: turns the same way",
            "pirouette": "Show: the pirouette", "eight": "Show: the eight", "dance": "Show: the dance", "square": "F14: a square", "eighths": "F17: eighth turns", "stand": "F14: a stand"}


def wrapped(deg: float) -> float:
    return (deg + 180.0) % 360.0 - 180.0


def one(job: tuple) -> dict:
    entry, library, kind, name, number, gyro, known = job
    os.environ.update(campaign14.CLASSES[kind])
    if gyro:
        os.environ["ROOM_GYRO"] = str(gyro)
    if known is not None and (entry.startswith("now") or entry >= "2.9.3"):
        os.environ["ROOM_GYRO_KNOWN"] = str(known)
    import delay_proof  # noqa: F401
    import motion
    import restless
    import room
    import rule13
    import shake_sim

    room.prepare(library)
    import scenario
    scenario.TURN_WHEELS[0] = 100 if entry.startswith("now") or entry >= "2.9.2" else 80
    task = (name, number, "now" if entry.startswith("now") else entry, "flight4")
    rec, place, crooked = room.played(task)
    keep = room.played
    room.played = lambda _task: (rec, place, crooked)
    try:
        row = room.one(task)
    finally:
        room.played = keep
    runs = rec.runs()
    begins, ends = (runs[0][0], runs[0][1] if runs[0][1] is not None else len(rec.t) * DT) if runs else (0.0, 0.0)
    truth, counts, flags = np.array(rec.truth, float), np.array(rec.counts, float), np.array(rec.flags)
    n = len(flags)
    at = lambda t: max(0, min(n - 1, round(t / DT)))                                             # noqa: E731
    sent = [x for x in rec.notes.get("sent", []) if begins <= x[0] <= ends]
    orders = [x for x in sent if x[1] in ("turn_by", "forward_by", "back_by", "come_home")]
    place_counts = np.cumsum(counts[:, 2]) if n else np.zeros(1)
    common = (counts[:, 0] + counts[:, 1]) / 20.0 if n else np.zeros(1)
    faces = [(t, a / 10.0, b / 10.0) for t, what, a, b in rec.told if what == 7]                # the firmware's heading and course, from home's direction
    measured = {m["t"]: m for m in row["turned"]}
    turns, drives = [], []
    for k, (t0, what, value) in enumerate(orders):
        nxt = orders[k + 1][0] if k + 1 < len(orders) else ends
        i0, i1 = at(t0), at(nxt)
        if i1 - i0 < 40:
            continue
        if what == "turn_by":
            busy = (flags[i0:i1] & TURNING) != 0
            if not busy.any():
                continue
            last = int(np.nonzero(busy)[0][-1])
            over = i0 + last + 1                                                                 # the firmware says: the turn is over
            if over >= i1 - 2 and k + 1 == len(orders):
                continue
            went = truth[over, 2] - truth[i0, 2]
            other = abs(value) == 180 and went * value < 0
            asked = -value if other else value
            later = max(over, min(n - 1, over + 100, i1 - 1))                                    # half a second on, or when the next move is asked for
            m = next((m for tm, m in measured.items() if abs(tm - t0) < 0.3), {})
            sweeps = np.abs(np.diff(truth[i0:over + 1:10, 2])) / (10 * DT) > 30.0                  # faster than 30 deg/s, in steps of 50 ms
            turns.append({"deg": value, "other": bool(other), "error": float(went - asked), "later": float(truth[later, 2] - truth[i0, 2] - asked),
                          "took": float((over - i0) * DT), "moved_cm": float(np.ptp(place_counts[i0:over + 1]) * 0.006652), "left": float(abs(common[over])),
                          "began": float(common[i0] * (1 if asked > 0 else -1)), "clean": bool(m.get("clean", False)), "after": m.get("after", ""),
                          "pieces": int(np.sum(sweeps[1:] & ~sweeps[:-1]) + (1 if len(sweeps) and sweeps[0] else 0)),
                          "wrong": float(max(0.0, -np.min((truth[i0:over + 1, 2] - truth[i0, 2]) * np.sign(asked)))),
                          "beyond": float(np.max((truth[i0:later + 1, 2] - truth[i0, 2]) * np.sign(asked)) - abs(asked))})
        elif what in ("forward_by", "back_by"):
            way = 1.0 if what == "forward_by" else -1.0
            done = next((t for t, w, _, _ in rec.told if w in (9, 2, 5) and t0 < t <= nxt), None)
            i2 = at(done) if done is not None else i1
            rolled = way * (place_counts[i0:i2] - place_counts[i0])
            going = np.convolve(way * counts[i0:i2, 2], np.ones(40) / 40.0, "same") >= 2.0 if i2 - i0 > 40 else np.zeros(1, bool)
            out = int(np.argmax(going)) if going.any() else i2 - i0                              # 2 counts a tick the right way, over 0.2 s: it has set out
            speed = np.convolve(way * counts[i0 + out:i2, 2], np.ones(40) / 40.0, "same") if i2 - i0 - out > 40 else np.zeros(1)
            stands = float(np.sum(speed < 1.5) * DT) if len(speed) > 40 else 0.0                 # after it set out: standing in its middle (its last half second is its end)
            mine = [f for f in faces if t0 - 0.6 <= f[0] <= t0 + 0.6]
            off = 0.0
            if mine and out > 1:
                near = min(mine, key=lambda f: abs(f[0] - t0))
                err = truth[i0:i0 + out, 2] - truth[at(near[0]), 2] + near[1] - near[2]
                off = float(np.abs((err + 180.0) % 360.0 - 180.0).max())
            drives.append({"wait": float(out * DT), "stands": max(0.0, stands - 0.6), "took": float((i2 - i0) * DT), "off": off, "began": float(common[i0]),
                           "done": done is not None, "back_cm": float(max(0.0, -np.min(rolled[:out + 1])) * 0.006652) if out > 0 else 0.0})
    begin = restless.beginning_of(motion.lines_of(rec, 8, believed=True), begins) if runs else None
    shake = shake_sim.shake_of(rec, room.GO) if runs and ends - begins > 8 else {}
    laps = row["course"]["laps"]
    return {"entry": entry, "class": kind, "pattern": name, "robot": number, "how": row["how"], "reason": row["reason"], "seconds": row["seconds"],
            "started": bool(runs) and ends - begins >= 4.0, "turns": turns, "drives": drives,
            "laps": [(x["beside_m"] * 100.0, x["faces_deg"]) for x in laps if x.get("t") is not None],
            "home": (row["from_home_m"] * 100.0, abs(row["faces_deg"])), "said": (row["said_mm"], row["said_deg"]),
            "catch": None if not begin else begin["drive travel"] * rule13.M * 100,
            "shake": [sum(v[0] for v in shake.values() if isinstance(v, list) and len(v) == 2 and not isinstance(v[0], list)),
                      sum(v[1] for v in shake.values() if isinstance(v, list) and len(v) == 2 and not isinstance(v[0], list))] if shake else [0, 0],
            "fastest": float(np.abs(counts[:, :2]).max() / 20.0) if n else 0.0,
            "top_ms": float(np.abs(np.convolve(counts[:, 2], np.ones(40) / 40.0, "valid")).max() * 200.0 * 6.652e-5) if n > 40 else 0.0}   # F19: the drive's fastest 0.2 s, m/s


def three(values) -> list[float]:
    v = [abs(x) for x in values]
    return [float(np.median(v)), float(np.percentile(v, 90)), float(max(v))] if v else [0.0, 0.0, 0.0]


def gathered(rows: list[dict]) -> dict:
    whole = [r for r in rows if r["how"] == "whole"]
    ended: dict[str, int] = {}
    for r in rows:
        if r["how"] != "whole":
            key = "start" if not r["started"] else "fell" if r["reason"] == 1 else f"reason {r['reason']}" if r["reason"] else r["how"]
            ended[key] = ended.get(key, 0) + 1
    turns = [t for r in rows for t in r["turns"]]
    drives = [d for r in rows for d in r["drives"]]
    by_size = {}
    for size in (45, 90, 180, 360):
        mine = [t for t in turns if abs(t["deg"]) == size]
        if mine:
            by_size[size] = {"n": len(mine), "error": three([t["error"] for t in mine]), "later": three([t["later"] for t in mine]),
                             "within_1": [sum(abs(t["later"]) <= 1.0 for t in mine), len(mine)], "took": three([t["took"] for t in mine]),
                             "moved_cm": three([t["moved_cm"] for t in mine]), "left": three([t["left"] for t in mine]),
                             "one": [sum(t["pieces"] <= 1 and t["wrong"] < 2.0 for t in mine), len(mine)], "clean": [sum(t["clean"] for t in mine), len(mine)],
                             "beyond": three([max(0.0, t["beyond"]) for t in mine]), "other": sum(t["other"] for t in mine)}
    same = [t for t in turns if abs(t["deg"]) == 90 and t["after"] == "same"]
    laps = [x for r in rows for x in r["laps"]]
    last = [r["laps"][-1] for r in rows if r["laps"] and r["how"] == "whole"]
    catch = [r["catch"] for r in rows if r["catch"] is not None]
    return {"whole": [len(whole), len(rows)], "ended": ended, "fell": sum(1 for r in rows if r["reason"] == 1 and r["how"] != "whole"),
            "turns": by_size, "same_way": [sum(t["clean"] for t in same), len(same)],
            "wait": three([d["wait"] for d in drives]), "wait_over_1": [sum(d["wait"] > 1.0 for d in drives), len(drives)],
            "stands": three([d["stands"] for d in drives]), "stands_over_1": [sum(d["stands"] > 1.0 for d in drives), len(drives)],
            "drive_took": three([d["took"] for d in drives]), "off_waiting": three([d["off"] for d in drives]), "back_cm": three([d["back_cm"] for d in drives]),
            "lap_beside_cm": three([x[0] for x in laps]), "lap_faces_deg": three([x[1] for x in laps]),
            "last_lap_cm": three([x[0] for x in last]), "home_cm": three([r["home"][0] for r in whole]), "home_deg": three([r["home"][1] for r in whole]),
            "catch_cm": three(catch), "shake": [sum(r["shake"][0] for r in rows), sum(r["shake"][1] for r in rows)],
            "seconds": {name.split(": ")[-1]: float(np.median([r["seconds"] for r in whole if r["pattern"] == name])) for name in sorted({r["pattern"] for r in whole})},
            "fastest": three([r["fastest"] for r in rows]), "top_ms": three([r.get("top_ms", 0.0) for r in rows])}


def told(name: str, g: dict) -> None:
    share = lambda v: "-" if not v or not v[1] else f"{100 * v[0] / v[1]:.0f} % ({v[0]}/{v[1]})"   # noqa: E731
    mid = lambda v, d=1: f"{v[0]:.{d}f} ({v[1]:.{d}f}, {v[2]:.{d}f})"                               # noqa: E731
    print(f"  {name}: whole {share(g['whole'])}, ended by {g['ended'] or '-'}, fell {g['fell']}; seconds {', '.join(f'{k} {v:.0f}' for k, v in g['seconds'].items())}")
    if g["wait_over_1"][1]:
        print(f"     drives: wait {mid(g['wait'])} s, over 1 s {share(g['wait_over_1'])}; stands in its middle {mid(g['stands'])} s, over 1 s {share(g['stands_over_1'])};"
              f" order to end {mid(g['drive_took'])} s; off its course while waiting {mid(g['off_waiting'])} deg; rolls back first {mid(g['back_cm'])} cm")
    if g["lap_beside_cm"][2]:
        print(f"     line (truth): beside it at a lap's end {mid(g['lap_beside_cm'])} cm, facing {mid(g['lap_faces_deg'])} deg off; the last lap {mid(g['last_lap_cm'])} cm")
    print(f"     home (truth): {mid(g['home_cm'])} cm, {mid(g['home_deg'])} deg | catch {mid(g['catch_cm'])} cm | shake {100 * g['shake'][0] / max(1, g['shake'][1]):.1f} % | fastest wheel {mid(g['fastest'], 0)} | top speed {mid(g['top_ms'], 2)} m/s")
    for size, t in g["turns"].items():
        print(f"     turn {size:3d} ({t['n']}): error when over {mid(t['error'])} deg, 0.5 s later {mid(t['later'])}, within 1 deg {share(t['within_1'])}; took {mid(t['took'])} s;"
              f" wheel moved {mid(t['moved_cm'])} cm; A+B left {mid(t['left'], 0)}; one movement {share(t['one'])}; clean {share(t['clean'])}; beyond {mid(t['beyond'])} deg"
              + (f"; the other way round {t['other']}" if t["other"] else ""))
    if g["same_way"][1]:
        print(f"     quarter turns after one the same way: clean {share(g['same_way'])}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("entries", nargs="+")
    parser.add_argument("--robots", type=int, default=24)
    parser.add_argument("--first", type=int, default=99000)
    parser.add_argument("--gyro", type=float, default=0.0)
    parser.add_argument("--known", type=float, default=None)
    parser.add_argument("--classes", default="plain")
    parser.add_argument("--patterns", default="laps,turns")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    import rule13

    began = time.monotonic()
    kinds = [k.strip() for k in args.classes.split(",")]
    names = [PATTERNS[p.strip()] for p in args.patterns.split(",")]
    libraries = {entry: rule13.library_of(entry) for entry in args.entries}
    jobs = [(entry, libraries[entry], kind, name, args.first + i, args.gyro, args.known) for entry in args.entries for kind in kinds for name in names for i in range(args.robots)]
    with Pool(os.cpu_count() or 4, maxtasksperchild=1) as pool:
        rows = pool.map(one, jobs, chunksize=1)
    result = {"robots": args.robots, "first": args.first, "gyro": args.gyro, "known": args.known, "runs": len(jobs), "entries": {}}
    for entry in args.entries:
        mine = [r for r in rows if r["entry"] == entry]
        result["entries"][entry] = {"all": gathered(mine), **{name.split(": ")[-1]: gathered([r for r in mine if r["pattern"] == name]) for name in names},
                                    **({kind: gathered([r for r in mine if r["class"] == kind]) for kind in kinds} if len(kinds) > 1 else {}),
                                    "not_whole": [f"{r['class']}, {r['pattern']}, robot {r['robot']}: {r['how']} at {r['seconds']:.0f} s, reason {r['reason']}" for r in mine if r["how"] != "whole"]}
        print(f"== {entry}: {len(mine)} flights, gyro off by up to {args.gyro} %" + ("" if args.known is None else f", known to {args.known} %"))
        for key, g in result["entries"][entry].items():
            if key != "not_whole":
                told(key, g)
        sys.stdout.flush()
    print(f"{len(jobs)} runs in {(time.monotonic() - began) / 60:.1f} minutes")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
