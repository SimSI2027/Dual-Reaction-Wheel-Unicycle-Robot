# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Clean turns by the wheels' room (F11, from flight 3): one firmware, or two side by side, on the floor flight 3 was flown on. No robot.

    python firmware/scripts/turn_room.py [--version now] [--robots 24] [--json firmware/build/turn-room.json]
    python firmware/scripts/turn_room.py --flown        # flight 3 itself, from the data pack: the table every simulated one is held against
    python firmware/scripts/turn_room.py --version 2.6.1 --against     # the model's check: does the simulated 2.6.1 show what the robot did?

Flight 3 showed what decides a turn: the room its reaction wheels have in the turn's direction (FLIGHT-3-LOG.md, the first table; flight_report.by_room).
A quarter turn is clean if it stood within 5 deg of its aim in 2.0 s, in one movement, with less than 4 deg the wrong way. Here simulated robots
(motion.flight_robot) play flight 3's five patterns ("brisk after drives" three times, as it was flown) on the landing (room.ROOMS: 3.65 by 1.3 m,
hard on all sides), and every quarter turn is measured by the same code as a flown one, from fast data at 25 a second. Told: the table by the
wheels' room, and the same turns by what came before them: a drive, a turn the same way, a turn the other way.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent), str(ROOT / "docs" / "research" / "data-pack" / "prep")]

import flight_report
import run_line

INCOMING = ROOT / "docs" / "research" / "data-pack" / "incoming"
FLIGHT_3 = ("2026-12-25-a", "2026-12-25-b")
AFTER = (("drive", "right after a drive"), ("same", "the second of two the same way"), ("other", "after a turn the other way"))
WEIGHT = {"Flight 3: brisk after drives": 3}     # flown three times; the four runs of the plan once each (run 2 twice, both broken off)


def flown(folders=FLIGHT_3) -> list[dict]:
    """Every turn of a flown day, measured as flight_report.py measures it, with what came before it."""
    out = []
    for folder in folders:
        lines = run_line.read(INCOMING / folder / "recording.jsonl.gz")
        fd_all, fn = [x for x in lines if x["k"] == "fd"], [x for x in lines if x["k"] == "fn"]
        for number, (began, ended) in enumerate(run_line.runs_of(lines)):
            fd, before = [x for x in fd_all if began <= x["t"] <= ended], None
            for move in flight_report.moves_of(lines, began, ended):
                m = flight_report.measure(move, fd, fn)
                if m and m["kind"] == "turn":
                    rows = [x["drive"] for x in fd if m["t"] - 0.1 <= x["t"] <= m["t"]]
                    out.append({**m, "run": f"{folder} {number + 1}", "rolls": statistics.mean(rows) if rows else 0.0,
                                "after": "first" if before is None else "drive" if before["kind"] != "turn" else "same" if before["deg"] * m["deg"] > 0 else "other"})
                before = m or before
    return out


def told(turns: list[dict], name: str) -> dict:
    """The table by the wheels' room and by what came before, printed; its figures."""
    quarter = [m for m in turns if abs(m["deg"]) == 90 and not m.get("home_next")]
    rooms = flight_report.by_room(turns)
    print(f"\n{name}: {len(quarter)} quarter turns")
    print("\n".join(flight_report.room_table(rooms)))
    out = {"by_room": rooms, "after": {}, "turns": len(quarter), "clean": sum(m["clean"] for m in quarter)}
    middle = lambda values: statistics.median(values) if values else None
    show = lambda v, digits=1: "-" if v is None else f"{v:.{digits}f}"
    print("\n| What came before | Turns | Clean | Arrived | Seconds | Wait | Wrong way first, middle (worst) | Beyond | Sweeps | Spent | Still rolling, counts a tick |\n|---|---|---|---|---|---|---|---|---|---|---|")
    for key, words in AFTER:
        mine = [m for m in quarter if m["after"] == key]
        f = {"turns": len(mine), "clean": sum(m["clean"] for m in mine), "arrived": sum(m["arrived"] for m in mine), "took": middle([m["took"] for m in mine if m["took"] is not None]),
             "wait": middle([m["wait"] for m in mine if m["wait"] is not None]), "wrong_way": middle([m["wrong_way"] for m in mine]),
             "wrong_way_worst": max((m["wrong_way"] for m in mine), default=None), "over": middle([m["over"] for m in mine]),
             "sweeps": statistics.mean([m["sweeps"] for m in mine]) if mine else None, "spent": middle([m["spent"] for m in mine]), "rolls": middle([abs(m["rolls"]) for m in mine])}
        out["after"][key] = f
        print(f"| {words} | {f['turns']} | {f['clean']}{f' ({100 * f['clean'] / f['turns']:.0f} %)' if mine else ''} | {f['arrived']} | {show(f['took'])} | {show(f['wait'], 2)} | "
              f"{show(f['wrong_way'])} ({show(f['wrong_way_worst'], 0)}) | {show(f['over'])} | {show(f['sweeps'], 2)} | {show(f['spent'], 0)} | {show(f['rolls'])} |")
    return out


def simulated(version: str, robots: int, first: int, patterns: list[str], where: str = "landing", weights: dict | None = None) -> tuple[list[dict], list[dict]]:
    import delay_proof  # noqa: F401
    import room
    from monte_carlo import fwcore

    if version == "now":
        library = str(fwcore.build())
    else:
        import versions
        library = str(versions.library(version))
    weights = WEIGHT if weights is None else weights
    tasks = [(name, first + i + 1000 * again, version, where) for name in patterns for again in range(weights.get(name, 1)) for i in range(robots)]
    with Pool(min(len(tasks), os.cpu_count() or 4), initializer=room.prepare, initargs=(library,)) as pool:
        rows = pool.map(room.one, tasks, chunksize=1)
    return [{**m, "pattern": r["pattern"], "robot": r["robot"]} for r in rows for m in r["turned"]], rows


def stood_flown(folders=FLIGHT_3) -> dict:
    """silk.py's standing figures of a flown day: every stand of every run."""
    import silk

    runs = [r for folder in folders for r in silk.recording(INCOMING / folder)]
    return silk.gather([{k: r[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")} for r in runs])


def stood_told(f: dict, name: str) -> None:
    show = lambda key, digits: "-" if f.get(key) is None else f"{f[key]:.{digits}f}"
    print(f"   standing, {name}: sway {show('sway', 2)} deg, the heading wanders {show('wander', 1)} deg in 4 s, the wheel rocks at {show('rocks', 1)} counts a tick"
          f" ({'-' if f.get('rocks') is None else format(f['rocks'] * 1.33, '.1f')} cm/s); waits: turn {show('wait_turn', 2)} s, drive {show('wait_drive', 2)} s")


def runs_told(rows: list[dict]) -> dict:
    import silk

    out = {"standing": silk.gather([{k: r[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")} for r in rows])}
    stood_told(out["standing"], "simulated")
    for name in dict.fromkeys(r["pattern"] for r in rows):
        mine = [r for r in rows if r["pattern"] == name]
        whole = [r for r in mine if r["how"] == "whole"]
        out[name] = {"whole": len(whole), "of": len(mine), "home_m": statistics.median([r["from_home_m"] for r in whole]) if whole else None,
                     "home_worst_m": max((r["from_home_m"] for r in whole), default=None), "walls": sum(r["walls"] for r in mine),
                     "ended": sorted((r["robot"], r["how"], r["step"], r["reason"]) for r in mine if r["how"] != "whole")}
        f = out[name]
        print(f"   {name}: whole {f['whole']} of {f['of']}" + (f", home {f['home_m']:.2f} m (worst {f['home_worst_m']:.2f})" if whole else "") + f", walls touched {f['walls']}"
              + (f"; ended early: {f['ended']}" if f["ended"] else ""))
    return out


def main() -> int:
    import motion

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", default="now")
    parser.add_argument("--robots", type=int, default=16)
    parser.add_argument("--first", type=int, default=70000)
    parser.add_argument("--only", nargs="*", help="only the patterns whose name holds one of these words")
    parser.add_argument("--flown", action="store_true", help="flight 3 as flown, and nothing simulated")
    parser.add_argument("--against", action="store_true", help="flight 3 as flown beside the simulated one")
    parser.add_argument("--floor", default="landing", choices=("landing", "f9"))
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    began, out = time.time(), {}
    if args.flown or args.against:
        out["flown"] = told(flown(), "flight 3, flown (2.6.1)")
        out["flown"]["standing"] = stood_flown()
        stood_told(out["flown"]["standing"], "flown")
    if not args.flown:
        names = [n for n in (*motion.FLIGHT3, *motion.FLIGHT3B) if not args.only or any(x in n for x in args.only)]
        turns, rows = simulated(args.version, args.robots, args.first, names, args.floor)
        out["simulated"] = {"version": args.version, "robots": args.robots, **told(turns, f"firmware {args.version}, simulated, {args.robots} robots a pattern")}
        out["simulated"]["runs"] = runs_told(rows)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8", newline="\n")
    print(f"{time.time() - began:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
