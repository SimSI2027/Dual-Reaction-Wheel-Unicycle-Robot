# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Circles on end (the owner's order F29, parts 4 and 5): how far the robot leans in a circle, how many rounds it makes before its reaction wheels are spent,
and what a degree costs them.

    python algorithm/live/rounds.py [robots] [--sets 8,9] [--world play10,play11] [--radii 20,15] [--rounds 3] [--limit 0] [--speed 0] [--wind]

A flight, as flight 13 flies it: stand, the first drives out and back (the robot reads its own lean there), the radius (67 02 RR), with `--limit N` the lean into
the arc of a limit run (69 02 NN), with `--speed V` the sprint's dial (6C 07 VV, m/s); with `--wind` a half turn on the spot the other way first, which leaves
the reaction wheels wound up for the circle; then a drive by distance and, ROLLS s into it, the rounds as one arc, to the left and to the right. Then home.

Measured while it goes round (its turn rate above half of the fastest): the lean sideways from its balance point in the middle and at the most, the speed, the
radius (speed by turn rate), what it turned by, and the units of A + B a degree cost. Whole: no fall, no stop.

SIMULATED, on the worlds with the belt's play and the battery (LIVE_BATTERY=1: bench.py).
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
ROLLS = 1.2      # s the drive rolls before the rounds are asked for


def one(task) -> dict:
    import bench
    from bench import C, Flight

    library, world, number, hold, radius, way, rounds, limit, speed, wind, rolls = task
    f = Flight(library, world, number)
    f.up(5.0, hold=hold, turn=1, drive=3)
    for quarters in (16, -16):
        f.order(0x65, quarters)
        f.run(round(5.0 / bench.DT))
    rest = f.run(200)
    if f.over:
        return {"world": world, "hold": hold, "radius": radius, "way": way, "whole": False, "early": True, "number": number}
    zero = float(np.median(rest[:, C["roll"]]))
    f.order(0x67, 0x0200 | radius)
    f.run(20)
    if speed > 0.0:
        f.order(0x6C, 0x0700 | max(8, min(50, round(speed / MPS))))
        f.run(20)
    if limit:
        f.order(0x69, 0x0200 | limit)
        f.run(20)
    if wind:
        f.order(0x10, -way * 1800 & 0xFFFF)
        for k in range(100):                         # until it has turned and stands (the app waits for the turn's end)
            if np.abs(f.run(20)[:, C["yaw_rate"]]).mean() < 3.0 and k > 10 or f.over:
                break
        f.run(100)
    f.order(0x65, 40)
    before = f.run(round(rolls / bench.DT))
    for _ in range(rounds):
        f.order(0x10, way * 3600 & 0xFFFF)
        before = np.concatenate([before, f.run(10)])
    logs = []
    slow = 0
    for k in range(round((4.0 * rounds + 4.0) / bench.DT / 10)):
        logs.append(f.run(10))
        slow = slow + 1 if np.abs(logs[-1][:, C["yaw_rate"]]).mean() < 15.0 else 0
        if f.over or (k > 40 and slow >= 8):
            break
    log = np.concatenate(logs) if logs else before
    fell = bench.fell(np.concatenate([before, log]))
    if limit and not f.over:
        f.order(0x69, 0)
        f.run(40)
    home = np.zeros((0, len(C)))
    if not f.over:
        f.order(0x64, 0)
        home = f.run(round(10.0 / bench.DT))
    whole = not f.over and not fell and not bench.fell(home)
    rate = log[:, C["yaw_rate"]] * way
    round_ = rate > 0.5 * np.percentile(rate, 95) if len(rate) else np.zeros(0, bool)
    if round_.sum() < 40:
        return {"world": world, "hold": hold, "radius": radius, "way": way, "whole": whole, "early": False, "number": number, "turned": 0.0}
    lean = (log[:, C["roll"]] - zero) * way          # (the sign of a lean into a turn is found below: the same for every flight of a side)
    at = np.flatnonzero(round_)
    first, last = at[0], at[-1]
    common = 0.5 * (log[:, C["a"]] + log[:, C["b"]])
    turned = float((log[last, C["yaw"]] - log[first, C["yaw"]]) * way)
    v = np.abs(log[round_, C["v"]]) * MPS
    return {"world": world, "hold": hold, "radius": radius, "way": way, "whole": whole, "early": False, "number": number, "turned": turned,
            "lean": float(np.median(np.abs(lean[round_]))), "most": float(np.percentile(np.abs(lean[round_]), 95)), "speed": float(np.median(v)),
            "round": float(np.median(100.0 * v / np.maximum(1.0, rate[round_]) * 57.3)), "price": float(abs(common[last] - common[first]) * 2.0 / max(1.0, turned)),
            "wheels": float(max(np.abs(log[:, C["a"]]).max(), np.abs(log[:, C["b"]]).max())), "seconds": float((last - first) * bench.DT),
            "reason": int(log[-1, C["reason"]]), "ended": float(len(log) * bench.DT)}


def measure(worlds, sets, robots, radii, rounds, limit, speed, wind, rolls=ROLLS, first=7000, say=print) -> list[dict]:
    import build
    from workers import Pool

    library = str(build.build("live"))
    tasks = [(library, w, first + i, h, r, way, rounds, limit, speed, wind, rolls) for w in worlds for h in sets for r in radii for way in (1, -1) for i in range(robots)]
    began = time.time()
    with Pool() as pool:
        rows = pool.map(one, tasks, chunksize=2)
    for w in worlds:
        for h in sets:
            for r in radii:
                for way in (1, -1):
                    x = [q for q in rows if (q["world"], q["hold"], q["radius"], q["way"]) == (w, h, r, way)]
                    went = [q for q in x if q.get("turned", 0.0) > 0.0]
                    if not went:
                        say(f"{w} set {h} {r:2d} cm {'left ' if way > 0 else 'right'}: none went round; whole {sum(q['whole'] for q in x)} of {len(x)}")
                        continue
                    m = lambda k: float(np.median([q[k] for q in went]))
                    say(f"{w} set {h} {r:2d} cm {'left ' if way > 0 else 'right'}: {m('speed'):.2f} m/s, leans {m('lean'):4.1f} deg (most {m('most'):4.1f}), round {m('round'):3.0f} cm, turned {m('turned'):4.0f} of {360 * rounds}"
                        f" ({np.percentile([q['turned'] for q in went], 10):.0f} to {np.percentile([q['turned'] for q in went], 90):.0f}) in {m('seconds'):.1f} s, {m('price'):.2f} units a degree,"
                        f" wheels to {m('wheels'):.0f}; whole {sum(q['whole'] for q in x)} of {len(x)}", flush=True)
    say(f"   {len(rows)} flights, {time.time() - began:.0f} s", flush=True)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", type=int, nargs="?", default=16)
    ap.add_argument("--world", default="play10,play11")
    ap.add_argument("--sets", default="8,9")
    ap.add_argument("--radii", default="20,15")
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--speed", type=float, default=0.0)
    ap.add_argument("--wind", action="store_true")
    ap.add_argument("--rolls", type=float, default=ROLLS)
    ap.add_argument("--first", type=int, default=7000)
    args = ap.parse_args()
    measure(args.world.split(","), [int(x) for x in args.sets.split(",")], args.robots, [int(x) for x in args.radii.split(",")], args.rounds, args.limit, args.speed, args.wind, args.rolls, args.first)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
