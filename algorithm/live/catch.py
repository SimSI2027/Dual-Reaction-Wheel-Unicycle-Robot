# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The catch map, the firmware's half (the owner's order F28, A): from which shove does a set of the hold still catch the robot? SIMULATED.

    python algorithm/live/catch.py [robots] [--world play11] [--sets 8,7,1] [--json file]

The firmware's own C code on the simulated robot (bench.py): the fitted robot itself (number 0) and so many robots up to 20 % off. Standing, and in a drive by
distance under each driving law, forward and back, the robot is shoved front to back and sideways, to either side, harder and harder (by halving, to 5 deg/s);
every shove begins from the same kept moment. Caught: 3 s later no stop has struck, it has not fallen, and it leans less than 8 deg. The other half, what any
law could catch, is algorithm/catch.py; both shove alike (so many deg/s of tipping, given to the body over 0.1 s).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import bench
import workers
from bench import DT, C, M

import build

MPS = M / DT
WATCH = 600                # ticks after the shove
DRIVES = ((0, 0), (1, 1), (1, -1), (2, 1), (2, -1), (3, 1), (3, -1))     # (driving law, 0 standing; which way)
MOST, TO = 320.0, 5.0


def caught(f: bench.Flight, kept: list, axis: str, size: float) -> bool:
    f.back(kept)
    f.push(**{axis: size}, seconds=0.1)
    log = f.run(WATCH)
    return len(log) == WATCH and not bench.fell(log) and bool(np.abs(log[-20:, [C["roll"], C["pitch"]]] - np.array(f.balance)).max() < 8.0)


def limit(f: bench.Flight, kept: list, axis: str, way: int) -> float:
    if not caught(f, kept, axis, way * TO):
        return 0.0
    lo, hi = TO, MOST
    if caught(f, kept, axis, way * hi):
        return hi
    while hi - lo > TO:
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if caught(f, kept, axis, way * mid) else (lo, mid)
    return lo


def one(job: tuple) -> dict:
    library, kind, number, hold = job
    f = bench.Flight(library, kind, number)
    f.up(4.0, hold, 1, 3)
    f.run(600)
    out = {"robot": number, "rows": []}
    if f.over:
        return out
    stands = f.keep()
    for law, way in DRIVES:
        f.back(stands)
        if law:
            for _ in range(20):
                if f.laws() == (1, law) or f.over:
                    break
                f.order(0x63, 1 << 4 | law)
                f.run(60)
            f.order(0x65, 40 * way)
            log = f.run(300)
            if f.over:
                continue
            speed = float(log[-20:, C["v"]].mean() * MPS)
        else:
            speed = 0.0
        kept = f.keep()
        for axis in ("pitch", "roll"):
            for side in (1, -1):
                out["rows"].append({"law": law, "speed": speed, "axis": axis, "side": side, "limit": limit(f, kept, axis, side)})
    return out


def measure(library: str, kind: str, hold: int, robots: int, pool) -> dict:
    """{"fitted": the rows of robot 0, "robots": the rows of the others}"""
    made = pool.map(one, [(library, kind, number, hold) for number in range(robots + 1)])
    return {"fitted": made[0]["rows"], "robots": [m["rows"] for m in made[1:] if m["rows"]]}


def table(m: dict) -> list[dict]:
    """One line for each (driving law, way, axis, side of the shove): the speed, the fitted robot's limit, the robots' median and what nine in ten catch."""
    out = []
    for row in m["fitted"]:
        same = [r for rows in m["robots"] for r in rows if (r["law"], r["axis"], r["side"]) == (row["law"], row["axis"], row["side"]) and r["speed"] * row["speed"] >= 0
                and (r["speed"] != 0) == (row["speed"] != 0)]
        limits = [r["limit"] for r in same] or [float("nan")]
        out.append({**row, "middle": float(np.median(limits)), "nine": float(np.percentile(limits, 10)), "robots": len(same)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", type=int, nargs="?", default=16)
    ap.add_argument("--world", default="play11")
    ap.add_argument("--sets", default="8,7,1")
    ap.add_argument("--name", default="catch")
    ap.add_argument("--json")
    args = ap.parse_args()
    library = str(build.build(args.name))
    out = {}
    with workers.Pool() as pool:
        for hold in (int(s) for s in args.sets.split(",")):
            m = measure(library, args.world, hold, args.robots, pool)
            out[str(hold)] = table(m)
            print(f"{args.world}, set {hold}, SIMULATED: the largest shove caught, deg/s: the fitted robot (the middle of {args.robots} robots 20 % off; nine in ten)")
            for row in out[str(hold)]:
                print(f"   law {row['law']} at {row['speed']:+.2f} m/s, {row['axis']:5s} {'+' if row['side'] > 0 else '-'}: {row['limit']:4.0f} ({row['middle']:4.0f}; {row['nine']:4.0f})", flush=True)
    if args.json:
        Path(args.json).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
