# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The largest lean from a speed (the owner's order F29, part 3): "deep where it is slow, less where it is fast, never asked for what the motor cannot catch.
Goal: 15 degrees from 0.25 m/s."

    python algorithm/live/ladder.py [robots] [--sets 8,9] [--world play10,play11] [--speeds 0,0.15,0.25,0.35,0.5] [--leans 10,12,14,16,18,20]

A rung, as flight 13 flies it: the limit run is told its lean standing (69 01 LL); the robot sets out forward at the speed of the rung (the sprint's dial, 6C 07 VV;
"from 0" has no approach: the rung is the start itself); after ROLLS s it is ordered back (the sprint's dial as built again, then a drive by distance the other way): it leans back,
stands, and rolls back at the sprint's speed. Then the limit run is ended and it comes home. Measured from the order back until the body is upright again: how far it leant (from its balance point), how fast the
wheel ran, whether it is whole (no fall, no stop, home at the end), and whether the rung counts: whole, and leant four fifths of what it was told.

SIMULATED, on the worlds with the belt's play and with the battery (LIVE_BATTERY=1: bench.py), where the motor's top is the flown one.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

MPS = 0.0133
ROLLS = 2.0      # s a rung rolls before it is ordered back: 0.15 m/s is reached after 0.6 s, 0.5 m/s after 1.4 s and 45 cm; at 0.5 m/s it is then 75 cm ahead


def one(task) -> dict:
    import bench
    from bench import C, Flight

    library, world, number, hold, speed, lean = task
    f = Flight(library, world, number)
    f.up(5.0, hold=hold, turn=1, drive=3)
    for quarters in (16, -16):                       # its first drive: it reads its own lean there
        f.order(0x65, quarters)
        f.run(round(5.0 / bench.DT))
    zero = float(np.median(f.run(200)[:, C["pitch"]])) if not f.over else 0.0
    if speed > 0.0:
        f.order(0x6C, 0x0700 | max(8, min(50, round(speed / MPS))))
        f.run(40)
    f.order(0x69, 0x0100 | lean)
    f.run(80)
    logs = []
    if speed > 0.0:                                  # the app has no step "once it rolls at": a rung rolls for ROLLS s, then it is ordered back
        f.order(0x65, 40)
        for _ in range(round(ROLLS / bench.DT / 10)):
            logs.append(f.run(10))
            if f.over:
                break
    before = sum(len(x) for x in logs)
    f.order(0x65, -40 if speed > 0.0 else 40)
    for k in range(60):
        logs.append(f.run(10))
        if f.over or (k >= 8 and abs(logs[-1][-1, C["pitch"]] - zero) < 2.0 and (speed == 0.0 or logs[-1][-1, C["v"]] < 0.0)):      # upright again, and rolling back
            break
    after = sum(len(x) for x in logs)
    f.order(0x69, 0)
    f.run(40)
    f.order(0x64, 0)
    logs.append(f.run(round(9.0 / bench.DT)))
    if speed > 0.0 and not f.over:
        f.order(0x6C, 0x0700)                        # the sprint's own speed again, once it is home: a dial is told standing (the second attack, F29)
        f.run(20)
    log = np.concatenate(logs)
    part = log[before:after]
    whole = not f.over and not bench.fell(log)
    leant = float(np.abs(part[:, C["pitch"]] - zero).max()) if len(part) else 0.0
    home = float(np.hypot(log[-1, C["x"]] - log[0, C["x"]], log[-1, C["y"]] - log[0, C["y"]])) if len(log) else 9.0
    return {"world": world, "hold": hold, "speed": speed, "lean": lean, "whole": whole, "leant": leant, "counts": whole and leant >= 0.8 * lean,
            "from": float(np.abs(log[max(0, before - 5):before + 1, C["v"]]).mean() * MPS) if before else 0.0, "fast": float(np.abs(part[:, C["v"]]).max() * MPS) if len(part) else 0.0,
            "reason": int(log[-1, C["reason"]]) if len(log) else -1, "home": home, "number": number}


def measure(worlds: list[str], sets: list[int], robots: int, speeds: list[float], leans: list[int], first: int = 7000, say=print) -> list[dict]:
    import build
    from workers import Pool

    library = str(build.build("live"))
    tasks = [(library, w, first + i, h, v, q) for w in worlds for h in sets for v in speeds for q in leans for i in range(robots)]
    began = time.time()
    with Pool() as pool:
        rows = pool.map(one, tasks, chunksize=2)
    for w in worlds:
        for h in sets:
            say(f"{w} set {h}: told (deg) | " + " | ".join(f"{q:^21d}" for q in leans))
            for v in speeds:
                cells = []
                for q in leans:
                    r = [x for x in rows if (x["world"], x["hold"], x["speed"], x["lean"]) == (w, h, v, q)]
                    cells.append(f"{sum(x['whole'] for x in r):2d} whole {sum(x['counts'] for x in r):2d} count {np.median([x['leant'] for x in r]):4.1f}")
                r = [x for x in rows if (x["world"], x["hold"], x["speed"]) == (w, h, v)]
                best = max((q for q in leans if sum(x["counts"] for x in r if x["lean"] == q) >= 0.9 * robots), default=0)
                most = np.median([max((x["leant"] for x in r if x["number"] == n and x["whole"]), default=0.0) for n in {x["number"] for x in r}])
                say(f"   from {v:4.2f} m/s ({np.median([x['from'] for x in r]):4.2f}) | " + " | ".join(cells) + f" | counts for 9 in 10 up to {best} deg; the most a robot leant whole, in the middle: {most:4.1f} deg;"
                    f" the wheel ran up to {np.median([x['fast'] for x in r]):.2f} m/s")
    say(f"   {len(rows)} flights of {robots} robots, {time.time() - began:.0f} s", flush=True)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", type=int, nargs="?", default=16)
    ap.add_argument("--world", default="play10,play11")
    ap.add_argument("--sets", default="8,9")
    ap.add_argument("--speeds", default="0,0.15,0.25,0.35,0.5")
    ap.add_argument("--leans", default="10,12,14,16,18,20")
    ap.add_argument("--first", type=int, default=7000)
    args = ap.parse_args()
    measure(args.world.split(","), [int(x) for x in args.sets.split(",")], args.robots, [float(x) for x in args.speeds.split(",")], [int(x) for x in args.leans.split(",")], args.first)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
