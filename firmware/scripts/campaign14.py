# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The virtual flight campaign of F14 (2026-12-26): flight 4's five runs on simulated robots nobody chose on, class by class, on all cores. No robot.

    python firmware/scripts/campaign14.py 2.9.0 now [--robots 48] [--first 93000] [--classes plain,shaky,...] [--json firmware/build/campaign14.json]

Every robot has hands like the owner's (room.raise_up). The classes, one at a time, on top of that:
  plain            a flight robot as the data pack fits it
  shaky            a drive that breaks away easily and a body that answers it strongly (the robots that shake)
  worn belt        the belt has 1.6 times its slack (10 to 22 counts)
  low battery      22.7 V from 8 s after the start (under 23.0 V no start is taken): the firmware reads it, and every motor gives 8 % less
  warm motors      every motor gives 15 % less, and nothing tells the firmware
  slippery floor   the tyre holds 0.65 of what it held about the vertical
  grippy floor     the tyre takes 1.25 times as much of a sweep, as flight 4's floor did (the half turns that run out of wheel)
  turning hands    the hands turn the body at 10 to 30 deg/s as they let go
  lost links       the link is lost three times in a run, for 1.5 to 20 s, one time in three in the first 3 s after the hands
  weak above 80    F16: the reaction wheels' motors push 15 % less than the fitted line from 100 units on (fading in from 80): nobody has flown there
  weaker above 80  F16: 40 % less, which is what the 78 recorded ticks between 80 and 113 say (results/wheels-high.md); not in the default classes

What is told, for the table "ready to show" (the owner's targets):
  whole            runs played to their end, of all (target 99 in 100)
  quarter          quarter turns clean (flight_report.measure), of all in the five runs (95 in 100)
  half left/right  half turns that arrived within 3 s (95 in 100 either way)
  shaking          seconds that shake as shake.py counts them, of all seconds on its wheels (under 2 %)
  off course       runs in which it stood more than 3 deg off its course for more than 1 s on end, turning and driving left out; and the longest such time
  catch            rolled in the first 3 s after the hands, cm (under 3), and quiet after (within 3 s)
  home             runs that ended within 5 cm and 2 deg of where the hands let go, as the room measures it, of the whole ones
  link             losses of the link after which it still stood 5 s after the link was back (99 in 100), by what it did when the link went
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

CLASSES = {"plain": {}, "shaky": {"ROBOT_WORSE": "shaky"}, "worn belt": {"ROBOT_WORSE": "slack"}, "low battery": {"ROBOT_WORSE": "low"}, "warm motors": {"ROBOT_WORSE": "warm"},
           "slippery floor": {"ROBOT_WORSE": "slippery"}, "grippy floor": {"ROBOT_WORSE": "grippy"}, "turning hands": {"ROOM_HANDS_TURN": "1"}, "lost links": {"ROOM_LINK_LOST": "3"},
           "weak above 80": {"MODEL_FLY_FADE": "80,0.85"}, "weaker above 80": {"MODEL_FLY_FADE": "80,0.6"}}
TURNING, HOMING, BUMPED = 32, 16384, 4096


def both_full(wheels, full: float) -> bool:
    """Both reaction wheels at `full` or more for 0.2 s on end: flight 4's half turns that ended with both at 80 (2.9.1 sweeps to 76 a wheel, 2.9.2 to 96)."""
    if not len(wheels):
        return False
    both = (np.abs(np.array(wheels, float)[:, :2]).min(axis=1) >= full).astype(int)
    return bool(len(both) >= 40 and np.convolve(both, np.ones(40, int), "valid").max() >= 40)


def one(job: tuple) -> dict:
    entry, library, kind, name, number = job
    os.environ.update(CLASSES[kind])
    import delay_proof  # noqa: F401
    import motion
    import restless
    import room
    import rule13
    import shake_sim

    room.prepare(library)
    import scenario
    scenario.TURN_WHEELS[0] = 100 if entry.startswith("now") or entry >= "2.9.2" else 80    # the app asks for a turn with the wheels up to 100 from 2.9.2 on (F16), up to 80 before
    task = (name, number, "now" if entry.startswith("now") else entry, "flight4")
    rec, place, crooked = room.played(task)
    keep = room.played
    room.played = lambda _task: (rec, place, crooked)
    try:
        row = room.one(task)
    finally:
        room.played = keep
    runs = rec.runs()
    begins, ends = (runs[0][0], runs[0][1] if runs[0][1] is not None else len(rec.t) * 0.005) if runs else (0.0, 0.0)
    turned = [m for m in row["turned"] if not m.get("home_next")]
    begin = restless.beginning_of(motion.lines_of(rec, 8, believed=True), begins) if runs else None
    shake = shake_sim.shake_of(rec, room.GO) if runs and ends - begins > 8 else {}
    flags, wheels = rec.flags, rec.wheels
    # more than 3 deg off its course while it waits: note 7 comes once a second (a = 0.1 deg it faces from home's direction, b = its course)
    longest, now = 0, 0
    for t, what, a, b in rec.told:
        if what != 7:
            continue
        k = min(len(flags) - 1, round(t / 0.005))
        waits = not flags[k] & (TURNING | HOMING | BUMPED) and abs(wheels[k][2]) < 3 and t - begins > 6.0
        off = abs((a - b + 1800) % 3600 - 1800) > 30
        now = now + 1 if waits and off else 0
        longest = max(longest, now)
    links = []
    lost = rec.notes.get("link_times", [])
    for (t0, _), (t1, _) in zip(lost[::2], lost[1::2]):
        if not runs or not begins <= t0 < ends - 0.5:
            continue
        k = min(len(flags) - 1, round(t0 / 0.005))
        what = ("hands" if t0 - begins < 3.0 else "wall" if flags[k] & BUMPED else "turn" if flags[k] & TURNING else "home" if flags[k] & HOMING and abs(wheels[k][2]) < 3
                else "drive" if abs(wheels[k][2]) >= 3 else "stand")
        fell = runs[0][1] is not None and runs[0][2] != 0 and t0 <= runs[0][1] <= t1 + 5.0
        links.append((what, not fell, runs[0][2] if fell else 0))
    return {"entry": entry, "class": kind, "pattern": name, "robot": number, "how": row["how"], "reason": row["reason"], "seconds": row["seconds"],
            "quarter": [bool(m["clean"]) for m in turned if abs(m["deg"]) == 90],
            "half": [(m["deg"] > 0, bool(m["arrived"] and m["took"] <= 3.0)) for m in turned if abs(m["deg"]) == 180],
            "other": sum(1 for m in turned if m.get("other_way")),
            "shake": [sum(v[0] for v in shake.values() if isinstance(v, list) and len(v) == 2 and not isinstance(v[0], list)),
                      sum(v[1] for v in shake.values() if isinstance(v, list) and len(v) == 2 and not isinstance(v[0], list))] if shake else [0, 0],
            "fastest": float(np.abs(np.array(wheels)[:, :2]).max()) if len(wheels) else 0.0,
            "full": both_full(wheels, 96 if scenario.TURN_WHEELS[0] == 100 else 76),
            "off": longest, "started": bool(runs) and ends - begins >= 4.0,
            "catch": None if not begin else (begin["drive travel"] * rule13.M * 100, begin["quiet after"]),
            "home": (row["from_home_m"], abs(row["faces_deg"])), "links": links}


def gathered(rows: list[dict]) -> dict:
    whole = [r for r in rows if r["how"] == "whole"]
    quarter = [x for r in rows for x in r["quarter"]]
    half = {side: [ok for r in rows for left, ok in r["half"] if left == (side == "left")] for side in ("left", "right")}
    catch = [r["catch"] for r in rows if r["catch"]]
    links = [x for r in rows for x in r["links"]]
    ended: dict[str, int] = {}
    for r in rows:
        if r["how"] != "whole":
            key = "start" if not r["started"] else str(r["reason"])
            ended[key] = ended.get(key, 0) + 1
    pair = lambda v: [sum(v), len(v)]                                                             # noqa: E731
    return {"whole": [len(whole), len(rows)], "ended": ended, "quarter": pair(quarter), "half_left": pair(half["left"]), "half_right": pair(half["right"]),
            "shake": [sum(r["shake"][0] for r in rows), sum(r["shake"][1] for r in rows)],
            "off": [sum(r["off"] > 1 for r in rows), len(rows), max((r["off"] for r in rows), default=0), float(np.percentile([r["off"] for r in rows], 90)) if rows else 0.0],
            "catch_cm": [float(np.median([c[0] for c in catch])), float(np.percentile([c[0] for c in catch], 90)), sum(c[0] < 3.0 for c in catch), len(catch)] if catch else None,
            "quiet": [float(np.median([c[1] for c in catch])), sum(c[1] <= 3.0 for c in catch), len(catch)] if catch else None,
            "home": pair([r["home"][0] <= 0.05 and r["home"][1] <= 2.0 for r in whole]),
            "pace": {name.split(": ")[-1]: float(np.median([r["seconds"] for r in whole if r["pattern"] == name])) for name in sorted({r["pattern"] for r in whole})},
            "fastest": [float(np.percentile([r.get("fastest", 0) for r in rows], q)) for q in (50, 90, 100)] if rows else None,
            "full": pair([r.get("full", False) for r in rows]),
            "other": [sum(r.get("other", 0) for r in rows), sum(len(r["half"]) for r in rows)],
            "home_deg_9": float(np.percentile([r["home"][1] for r in whole], 90)) if whole else None,
            "home_cm_deg": [float(np.median([r["home"][0] for r in whole]) * 100), float(np.median([r["home"][1] for r in whole]))] if whole else None,
            "links": {what: pair([ok for w, ok, _ in links if w == what]) for what in ("hands", "stand", "drive", "turn", "home", "wall") if any(w == what for w, _, _ in links)},
            "links_all": pair([ok for _, ok, _ in links]), "links_ended": sorted({str(reason) for _, ok, reason in links if not ok})}


def line(name: str, g: dict) -> str:
    share = lambda v: "-" if not v or not v[1] else f"{100 * v[0] / v[1]:.0f} % ({v[0]}/{v[1]})"   # noqa: E731
    text = (f"{name:16s} whole {share(g['whole'])} ended by {g['ended'] or '-'} | quarter {share(g['quarter'])} | half left {share(g['half_left'])} right {share(g['half_right'])}"
            f" | shaking {100 * g['shake'][0] / max(1, g['shake'][1]):.1f} % | off course over 1 s in {share(g['off'][:2])} of runs, longest {g['off'][2]} s")
    if g["catch_cm"]:
        text += f" | catch {g['catch_cm'][0]:.1f} cm (9 in 10 under {g['catch_cm'][1]:.1f}; under 3 cm {share(g['catch_cm'][2:])}), quiet in 3 s {share(g['quiet'][1:])}"
    if g["home_cm_deg"]:
        text += f" | home {share(g['home'])} ({g['home_cm_deg'][0]:.1f} cm, {g['home_cm_deg'][1]:.1f} deg, 9 in 10 within {g.get('home_deg_9') or 0:.1f} deg)"
    if g.get("other", [0])[0]:
        text += f" | half turns the other way round {share(g['other'])}"
    text += f" | seconds {', '.join(f'{k} {v:.0f}' for k, v in g.get('pace', {}).items())} | fastest wheel {g['fastest'][0]:.0f}, 9 in 10 under {g['fastest'][1]:.0f}, most {g['fastest'][2]:.0f}; both full in {share(g['full'])}"
    if g["links_all"][1]:
        text += f" | link {share(g['links_all'])}: " + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in g["links"].items()) + f" ended by {g['links_ended'] or '-'}"
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("entries", nargs="+")
    parser.add_argument("--robots", type=int, default=48)
    parser.add_argument("--first", type=int, default=93000)
    parser.add_argument("--classes", default=",".join(k for k in CLASSES if k != "weaker above 80"))
    parser.add_argument("--patterns", default="")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    import motion
    import rule13

    began = time.monotonic()
    kinds = [k.strip() for k in args.classes.split(",")]
    names = [n for n in motion.FLIGHT4 if not args.patterns or any(p in n for p in args.patterns.split(","))]
    libraries = {entry: rule13.library_of(entry) for entry in args.entries}
    jobs = [(entry, libraries[entry], kind, name, args.first + i) for entry in args.entries for kind in kinds for name in names for i in range(args.robots)]
    with Pool(os.cpu_count() or 4, maxtasksperchild=1) as pool:
        rows = pool.map(one, jobs, chunksize=1)
    result = {"robots": args.robots, "first": args.first, "runs": len(jobs), "entries": {}}
    for entry in args.entries:
        mine = [r for r in rows if r["entry"] == entry]
        result["entries"][entry] = {"all": gathered(mine), **{kind: gathered([r for r in mine if r["class"] == kind]) for kind in kinds}}
        result["entries"][entry]["not_whole"] = [f"{r['class']}, {r['pattern']}, robot {r['robot']}: {r['how']} at {r['seconds']:.0f} s, reason {r['reason']}" for r in mine if r["how"] != "whole"]
        print(f"== {entry}: {len(mine)} flights")
        for kind in ["all", *kinds]:
            print("  " + line(kind, result["entries"][entry][kind]), flush=True)
    print(f"{len(jobs)} runs in {(time.monotonic() - began) / 60:.1f} minutes")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
