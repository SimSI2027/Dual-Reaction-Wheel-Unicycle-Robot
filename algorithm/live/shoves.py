# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Shoves against the standing robot, harder and harder: from which size on does the guard take the algorithm away, and from which does it fall? SIMULATED.

    python algorithm/live/shoves.py [robots] [--worlds new,play,quick,old] [--sets 1,2] [--name live]

Each shove gives the body so many deg/s of tipping over 0.1 s, sideways or front to back, to either side; every one begins from the same standing robot, 2.5 s are watched.
"""
from __future__ import annotations

import argparse
import multiprocessing

import bench
import build
import numpy as np
from bench import C

SIZES = (20, 30, 40, 50, 60, 70, 80, 100)
NOTE_ALG = 25


def one(job: tuple) -> dict:
    library, kind, number, hold = job
    f = bench.Flight(library, kind, number)
    f.up(5.0)
    f.choose(hold)
    f.run(600)      # (the first second and a half are the closer guard's: PROVES in control.c)
    out = {}
    if f.over:
        return out
    kept = f.keep()
    for axis in ("roll", "pitch"):
        for size in SIZES:
            for way in (1, -1):
                f.back(kept)
                f.push(**{axis: way * size}, seconds=0.1)
                log = f.run(500)
                out[axis, size, way] = (bench.fell(log), bool((log[:, C["note"]] == NOTE_ALG).any()), float(np.abs(log[:, C["roll" if axis == "roll" else "pitch"]]).max()))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", type=int, nargs="?", default=40)
    ap.add_argument("--worlds", default="new,play,quick,old")
    ap.add_argument("--sets", default="1,2")
    ap.add_argument("--name", default="live")
    ap.add_argument("--jobs", type=int, default=None)
    args = ap.parse_args()
    library = str(build.library(args.name))
    print("of 100 shoves (both ways): fell / guard took over\nworld set axis   " + "".join(f"{s:>10}" for s in SIZES) + "   deg/s")
    with multiprocessing.Pool(args.jobs) as pool:
        for kind in args.worlds.split(","):
            for hold in args.sets.split(","):
                made = pool.map(one, [(library, kind, i, int(hold)) for i in range(1, args.robots + 1)])
                for axis in ("roll", "pitch"):
                    cells = []
                    for size in SIZES:
                        rows = [m[axis, size, way] for m in made if m for way in (1, -1)]
                        cells.append(f"{100 * np.mean([r[0] for r in rows]):4.0f}/{100 * np.mean([r[1] for r in rows]):3.0f}")
                    print(f"{kind:5} {hold:3} {axis:6}" + "".join(f"{c:>10}" for c in cells), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
