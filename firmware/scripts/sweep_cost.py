# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""What a quarter sweep costs the reaction wheels, by how fast the tyre rolls meanwhile (F13): flown and simulated. No robot.

    python firmware/scripts/sweep_cost.py                              flights 1 to 3, by flight and turning law
    python firmware/scripts/sweep_cost.py --sim --version 2.6.1        simulated flight robots playing flight 3's patterns on the landing (versions.py; "now"; "now:NAME=VALUE")
    python firmware/scripts/sweep_cost.py --json <file>

A sweep: the stretch of a quarter turn in which the heading goes faster than 40 deg/s (from fast data at 25 a second), if the turn arrived. Its cost: how far
A + B changed over it, scaled to 90 deg. By the drive wheel's mean speed in the sweep, without its sign (counts a tick: 1 is 1.3 cm/s), and the path it rolled.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent), str(ROOT / "docs" / "research" / "data-pack" / "prep")]

import restless  # noqa: E402
import upright  # noqa: E402

ROLLS = ((0.0, 1.0), (1.0, 2.5), (2.5, 5.0), (5.0, 20.0))
CM = 0.00665


def sweeps_of(lines: list[dict], began: float, ended: float) -> list[dict]:
    import flight_report

    fd = [x for x in lines if x["k"] == "fd" and began <= x["t"] <= ended]
    if len(fd) < 100:
        return []
    t, yaw = np.array([x["t"] for x in fd]), upright.unwrapped(fd)
    both, drive = np.array([x["fly_a"] + x["fly_b"] for x in fd]), np.array([x["drive"] for x in fd])
    every, out = fd[0].get("every", 8), []
    for m in flight_report.moves_of(lines, began, ended):
        if m["kind"] != "turn" or abs(m["deg"]) != 90:
            continue
        a, b = int(np.searchsorted(t, m["t"])), int(np.searchsorted(t, min(m["until"], m["t"] + 5.0)))
        if b - a < 20:
            continue
        y = (yaw[a:b] - yaw[a]) * np.sign(m["deg"])
        rate = np.diff(y) / np.maximum(np.diff(t[a:b]), 0.02)
        fast = np.where(rate > 40.0)[0]
        if len(fast) < 3 or y[-1] < 70.0:
            continue
        i0, i1 = a + fast[0], a + fast[-1] + 1
        swept = abs(yaw[i1] - yaw[i0])
        if swept < 45.0 or fast[-1] - fast[0] > 1.5 * len(fast):          # two sweeps with a wait between them are not one
            continue
        out.append({"law": m["laws"][0], "cost": float(abs(both[i1] - both[i0]) / swept * 90.0), "seconds": float(t[i1] - t[i0]), "rolls": float(np.abs(drive[i0:i1 + 1]).mean()),
                    "path_cm": float(np.abs(drive[i0:i1 + 1] * every).sum() * CM), "net_cm": float(abs((drive[i0:i1 + 1] * every).sum()) * CM)})
    return out


def flown() -> dict:
    import run_line

    out = defaultdict(list)
    for flight, folders in restless.FLIGHTS.items():
        for folder in folders:
            if (restless.INCOMING / folder).is_dir():
                lines = run_line.read(restless.INCOMING / folder / "recording.jsonl.gz")
                for k, (began, ended) in enumerate(run_line.runs_of(lines)):
                    held = (folder, k) == restless.HELD_OUT          # flight 3's last start, as F11 and F12 held it out: nothing is fitted to it
                    for s in sweeps_of(lines, began, ended):
                        out[f"held out, law {s['law']}" if held else f"{flight}, law {s['law']}"].append(s)
    return out


def sim_one(task: tuple) -> list[dict]:
    import motion
    import room

    rec, _place, _crooked = room.played(task)
    runs = rec.runs()
    ended = runs[0][1] if runs and runs[0][1] is not None else len(rec.t) * 0.005
    return sweeps_of(motion.lines_of(rec, 8, believed=True), motion.GO, ended)


def simulated(version: str, robots: int, first: int = 0, patterns=restless.SIM_PATTERNS) -> dict:
    import room
    import rule13

    library = rule13.library_of(version)                    # "2.6.1", "now" or "now:NAME=VALUE" (today's firmware with other numbers)
    tasks = [(name, first + i, "now" if version.startswith("now") else version, "landing") for name in patterns for i in range(robots)]
    with Pool(min(len(tasks), os.cpu_count() or 4), initializer=room.prepare, initargs=(library,)) as pool:
        rows = pool.map(sim_one, tasks, chunksize=1)
    out = defaultdict(list)
    for sweeps in rows:
        for s in sweeps:
            out[f"simulated {version}, law {s['law']}"].append(s)
    return out


def told(groups: dict) -> dict:
    result = {}
    for key in sorted(groups):
        rows = groups[key]
        cost = np.array([s["cost"] for s in rows])
        rolls = np.array([s["rolls"] for s in rows])
        by = {}
        for lo, hi in ROLLS:
            sel = cost[(rolls >= lo) & (rolls < hi)]
            if len(sel) >= 3 or (len(sel) >= 1 and len(rows) < 12):
                by[f"{lo:g} to {hi:g}"] = {"sweeps": int(len(sel)), "cost": float(np.median(sel))}
        result[key] = {"sweeps": len(rows), "cost": float(np.median(cost)), "quartiles": [float(x) for x in np.percentile(cost, [25, 75])],
                       "seconds": float(np.median([s["seconds"] for s in rows])), "rolls": float(np.median(rolls)), "path_cm": float(np.median([s["path_cm"] for s in rows])), "by_rolling": by}
        r = result[key]
        print(f"{key:28s} {r['sweeps']:4d} sweeps: 90 deg cost {r['cost']:4.0f} of A + B ({r['quartiles'][0]:.0f} to {r['quartiles'][1]:.0f}); {r['seconds']:.2f} s; the wheel rolls {r['rolls']:.1f} counts a tick, "
              f"{r['path_cm']:.1f} cm of path | by rolling: " + "; ".join(f"{k}: {v['cost']:.0f} ({v['sweeps']})" for k, v in by.items()))
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sim", action="store_true")
    parser.add_argument("--version", default="now")
    parser.add_argument("--robots", type=int, default=12)
    parser.add_argument("--json")
    args = parser.parse_args()
    result = told(simulated(args.version, args.robots) if args.sim else flown())
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
