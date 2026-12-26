# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Which version flies, by the owner's rule of F13 (2026-12-26): firmwares side by side on simulated robots. No robot.

    python firmware/scripts/rule13.py 2.7.0 2.8.0 now [--robots 12] [--first 93000] [--json firmware/build/rule13.json]
    python firmware/scripts/rule13.py now "now:HOLD_FLIGHT=65.0f" --only turns      # today's firmware with other numbers (-DNAME=VALUE, as search.py builds them)
    python firmware/scripts/rule13.py 2.8.0 now --cross "0.35,1;1,1;1.5,1.7;0,0;-0.5,2.5"   # every robot with the sensor's error at these sizes of world.FLOWN's two parts

The rule: FIRST whole runs in flight 4's five runs (motion.FLIGHT4, on the owner's floor, room "flight4"), THEN clean turns (the hard kind: quarter turns right
after a drive and two the same way, the three "Hard turns" runs on the landing; and how many of the second ones the same way), THEN calm standing after turns.
Small losses elsewhere do not block, only a fall or a clear loss. To be proved on robots no choice was made on (--first: 83000 and following are for choosing,
93000 and following are never chosen on) and with the sensor's error at every size seen so far (--cross).

Told for each firmware:
  whole            runs of flight 4's five that were played to their end, of all; and what ended the others (the firmware's reason; 1 = it fell)
  clean            hard quarter turns that were clean (flight_report.measure: within 5 deg in 2.0 s, one sweep, under 4 deg the wrong way); "second": of two the same way
  after a turn     the 3 s after a quarter turn has arrived (or until the next order): sway (deg, roll and pitch as believed, about their mean), how far the drive
                   wheel goes to and fro (cm), and the roll believed that is not there (deg, mean of its size)
  jolt             a turn's and a wall's touch (silk.py's figure, deg/s2), the fastest reaction wheel of all runs
The exit status is 0 always: it informs, the session decides and writes down why.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent), str(ROOT / "docs" / "research" / "data-pack" / "prep")]

M = 6.652e-5
AFTER_S = 3.0


def library_of(entry: str) -> str:
    """"2.7.0" (versions.py), "now", or "now:NAME=VALUE,NAME=VALUE"."""
    import delay_proof  # noqa: F401
    from monte_carlo import fwcore

    if entry == "now":
        return str(fwcore.build())
    if entry.startswith("now:"):
        defines = entry[4:]
        return str(fwcore.build(fwcore.BUILD.with_name("rule13-" + hashlib.sha256(defines.encode()).hexdigest()[:10]), *(f"-D{d}" for d in defines.split(",") if d)))
    import versions
    return str(versions.library(entry))


def after_turns(rec, turns: list[dict], go: float) -> list[dict]:
    import numpy as np

    estimate, truth, counts = np.array(rec.estimate, float), np.array(rec.truth, float), np.array(rec.counts, float)
    out = []
    for m, nxt in zip(turns, [*turns[1:], None]):
        if abs(m["deg"]) != 90 or not m.get("arrived") or m.get("took") is None:
            continue
        a = round((m["t"] + m["took"] + 0.3) / 0.005)
        b = min(len(counts) - 1, round(min(m["t"] + m["took"] + 0.3 + AFTER_S, nxt["t"] if nxt else 1e9) / 0.005))
        if b - a < 200:
            continue
        roll, pitch = estimate[a:b, 0], estimate[a:b, 1]
        out.append({"sway": float(np.hypot(roll.std(), pitch.std())), "travel_cm": float(np.ptp(np.cumsum(counts[a:b, 2])) * M * 100), "not_there": float(np.abs(estimate[a:b, 0] - truth[a:b, 0]).mean())})
    return out


def played(job: tuple) -> dict:
    entry, library, name, number, where, cross = job
    if cross:
        os.environ["ROBOT_CROSS"] = cross
    import delay_proof  # noqa: F401
    import numpy as np
    import room

    room.prepare(library)
    task = (name, number, "now" if entry.startswith("now") else entry, where)
    rec, place, crooked = room.played(task)
    keep = room.played
    room.played = lambda _task: (rec, place, crooked)       # room.one measures the run that was just played
    try:
        row = room.one(task)
    finally:
        room.played = keep
    turned = [m for m in row["turned"] if not m.get("home_next")]      # a turn in whose time "Come home" begins is that movement too: left out, as everywhere
    moments = row.get("moments", {})
    wheels = np.abs(np.array(rec.counts, float)[:, :2]).max() / 20.0 if len(rec.counts) else 0.0
    return {"entry": entry, "pattern": name, "robot": number, "cross": cross, "how": row["how"], "reason": row["reason"], "seconds": row["seconds"], "walls": row["walls"],
            "turns": [{k: m.get(k) for k in ("deg", "clean", "after", "took", "spent", "arrived", "wait", "wrong_way", "sweeps", "over")} for m in turned], "after": after_turns(rec, turned, room.GO),
            "jolt_turn": moments.get("turn", {}).get("jolt"), "jolt_wall": moments.get("bump", {}).get("jolt"), "jolt_end": moments.get("end", {}).get("jolt"),
            "sway": row.get("sway"), "wheel_most": float(wheels), "from_home_m": row["from_home_m"]}


def gathered(rows: list[dict]) -> dict:
    import motion

    share = lambda values: None if not values else sum(values) / len(values)                      # noqa: E731
    middle = lambda values: None if not values else statistics.median(values)                     # noqa: E731
    f4 = [r for r in rows if r["pattern"] in motion.FLIGHT4]
    hard = [r for r in rows if r["pattern"] in motion.HARD]
    quarter = [m for r in hard for m in r["turns"] if abs(m["deg"]) == 90 and m["after"] in ("drive", "same")]
    quarter4 = [m for r in f4 if r["pattern"] == "Flight 4: turns the same way" for m in r["turns"] if abs(m["deg"]) == 90]
    after = [x for r in rows for x in r["after"]]
    ended = {}
    for r in f4:
        if r["how"] != "whole":
            ended[str(r["reason"])] = ended.get(str(r["reason"]), 0) + 1
    by_run = {name: [sum(r["how"] == "whole" for r in f4 if r["pattern"] == name), sum(r["pattern"] == name for r in f4)] for name in motion.FLIGHT4}
    return {"whole": [sum(r["how"] == "whole" for r in f4), len(f4)], "whole_by_run": by_run, "ended_by": ended, "walls": sum(r["walls"] for r in f4 if r["pattern"] != "Flight 4: the wall"),
            "hard_whole": [sum(r["how"] == "whole" for r in hard), len(hard)],
            "clean": share([bool(m["clean"]) for m in quarter]), "second": share([bool(m["clean"]) for m in quarter if m["after"] == "same"]), "after_drive": share([bool(m["clean"]) for m in quarter if m["after"] == "drive"]),
            "not_clean": {"did not arrive": share([not m["arrived"] for m in quarter]), "over 2.0 s": share([bool(m["arrived"] and m["took"] > 2.0) for m in quarter]),
                          "4 deg the wrong way": share([m["wrong_way"] >= 4.0 for m in quarter]), "more than one sweep": share([m["sweeps"] != 1 for m in quarter])},
            "by_room": {name: [sum(bool(m["clean"]) for m in quarter if lo < m["spent"] <= hi), sum(1 for m in quarter if lo < m["spent"] <= hi)]
                        for name, lo, hi in (("room, spent -10 or less", -1e9, -10.0), ("-10 to 10", -10.0, 10.0), ("10 to 25", 10.0, 25.0), ("25 to 40", 25.0, 40.0), ("over 40", 40.0, 1e9))},
            "turns": len(quarter), "clean_run2": share([bool(m["clean"]) for m in quarter4]), "wait": middle([m["wait"] for m in quarter if m["wait"] is not None]),
            "after_sway": middle([x["sway"] for x in after]), "after_travel_cm": middle([x["travel_cm"] for x in after]), "after_not_there": middle([x["not_there"] for x in after]), "stands_after": len(after),
            "jolt_turn": middle([r["jolt_turn"] for r in rows if r["jolt_turn"]]), "jolt_wall": middle([r["jolt_wall"] for r in f4 if r["pattern"] == "Flight 4: the wall" and r["jolt_wall"]]),
            "jolt_end": middle([r["jolt_end"] for r in rows if r["jolt_end"]]), "sway": middle([r["sway"] for r in rows if r["sway"]]), "wheel_most": max((r["wheel_most"] for r in rows), default=None),
            "home_m": middle([r["from_home_m"] for r in f4])}


def line(entry: str, g: dict) -> str:
    show = lambda x, d=0, k=1.0: "-" if x is None else f"{k * x:.{d}f}"                           # noqa: E731
    runs = " ".join(f"{a}/{b}" for a, b in g["whole_by_run"].values())
    return (f"{entry:28s} whole {g['whole'][0]:3d} of {g['whole'][1]:3d} ({runs}; ended by {g['ended_by'] or '-'}; walls {g['walls']}) | clean {show(g['clean'], 0, 100)} % second {show(g['second'], 0, 100)} % "
            f"after a drive {show(g['after_drive'], 0, 100)} % run 2 {show(g['clean_run2'], 0, 100)} % (hard runs whole {g['hard_whole'][0]}/{g['hard_whole'][1]}) wait {show(g['wait'], 2)} | after a turn: sway {show(g['after_sway'], 2)} "
            f"travel {show(g['after_travel_cm'], 1)} cm not there {show(g['after_not_there'], 2)} | jolt turn {show(g['jolt_turn'])} wall {show(g['jolt_wall'])} end {show(g['jolt_end'])} | sway {show(g['sway'], 2)} wheel {show(g['wheel_most'])} home {show(g['home_m'], 2)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("entries", nargs="+")
    parser.add_argument("--robots", type=int, default=12)
    parser.add_argument("--first", type=int, default=93000)
    parser.add_argument("--only", choices=("flight4", "turns", "wall"))
    parser.add_argument("--cross", default="", help="sizes of world.FLOWN's two parts, 'a,b;a,b': every robot at each")
    parser.add_argument("--why", action="store_true", help="why turns were not clean, and clean turns by the wheels' room")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    import motion

    began = time.monotonic()
    libraries = {entry: library_of(entry) for entry in args.entries}
    patterns = [(name, "flight4") for name in motion.FLIGHT4 if args.only in (None, "flight4") or (args.only == "wall" and name.endswith("the wall")) or (args.only == "turns" and "turns the same" in name)]
    patterns += [(name, "landing") for name in motion.HARD if args.only in (None, "turns")]
    sizes = [s for s in args.cross.split(";") if s] or [""]
    jobs = [(entry, libraries[entry], name, args.first + i, where, cross) for entry in args.entries for cross in sizes for name, where in patterns for i in range(args.robots)]
    with Pool(os.cpu_count() or 4, maxtasksperchild=1) as pool:
        rows = pool.map(played, jobs, chunksize=1)
    result = {"robots": args.robots, "first": args.first, "sizes": sizes, "entries": {}}
    for entry in args.entries:
        mine = [r for r in rows if r["entry"] == entry]
        result["entries"][entry] = {"all": gathered(mine)}
        print(line(entry, result["entries"][entry]["all"]), flush=True)
        broke = [f"{r['pattern']}, robot {r['robot']}{', sensor ' + r['cross'] if r['cross'] else ''}: {r['how']} at {r['seconds']:.0f} s, reason {r['reason']}" for r in mine if r["how"] != "whole"]
        result["entries"][entry]["not_whole"] = broke
        if args.why and broke:
            print("      not whole: " + "; ".join(broke))
        if args.why:
            g = result["entries"][entry]["all"]
            print("      not clean: " + ", ".join(f"{k} {100 * v:.0f} %" for k, v in g["not_clean"].items() if v is not None) + " | clean by the wheels' room: "
                  + "; ".join(f"{k}: {a} of {b}" for k, (a, b) in g["by_room"].items()))
        if len(sizes) > 1:
            for cross in sizes:
                g = gathered([r for r in mine if r["cross"] == cross])
                result["entries"][entry][cross] = g
                print(line(f"   error at {cross}", g), flush=True)
    print(f"{len(jobs)} runs in {(time.monotonic() - began) / 60:.1f} minutes")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
