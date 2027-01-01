# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The slalom as one path (3.8.0, set 9, CT-65): the four arcs of a slalom sent at once against sent one by one. SIMULATED; nothing here talks to a robot.

    LIVE_BATTERY=1 python algorithm/live/slalom.py [robots] [--world play11,play10] [--radius 30] [--arcs 45,-90,90,-45]

The firmware's own C code on simulated robots. A drive by distance of 2.08 m, and 0.6 s later the arcs. "one by one" is what the app did until 3.7.0 and does to
set 8: the next arc is ordered once the one before is over (the heading within 6 deg of its end and turning slower than 20 deg/s, or 3 s). "at once" is what
it may do to set 9: all four orders 0.1 s apart as the drive begins; the firmware begins each in the tick the one before ends (control_turn.c). Measured from
the line the drive began on: how far to the side the track went (the figure itself needs 15 cm with a radius of 30), how far ahead the last arc ended, the
heading at the end against the orders' sum, the seconds from the first order to the last arc's end, falls.
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import bench
from bench import C, Flight


def there(rows, goal) -> bool:
    return len(rows) > 0 and abs(rows[-1, C["yaw"]] - goal) < 6.0 and np.abs(rows[:, C["yaw_rate"]]).mean() < 20.0


def one(task) -> dict:
    library, world, number, hold, radius, arcs, at_once = task
    f = Flight(library, world, number)
    f.up(5.0, hold=hold, turn=1, drive=3)
    for quarters in (16, -16):
        f.order(0x65, quarters)
        f.run(round(5.0 / bench.DT))
    f.order(0x67, 0x0200 | radius)
    rest = f.run(100)
    none = {"world": world, "hold": hold, "at_once": at_once, "fell": True, "made": False, "side": 0.0, "ahead": 0.0, "off": 0.0, "seconds": 0.0}
    if f.over or not len(rest):             # it fell in the drives before
        return none
    x0, y0, yaw0 = (float(rest[-1, C[k]]) for k in ("x", "y", "yaw"))
    f.order(0x65, 40)
    logs = [f.run(round(0.6 / bench.DT))]
    if f.over:
        return none
    goal, began = yaw0, len(logs[0])
    if at_once:
        for a in arcs:
            if not f.over:
                f.order(0x10, 10 * a & 0xFFFF)
                logs.append(f.run(20))
            goal += a
    else:
        for a in arcs:
            if f.over:
                break
            f.order(0x10, 10 * a & 0xFFFF)
            goal += a
            for k in range(30):
                logs.append(f.run(20))
                if f.over or (k > 2 and there(logs[-1], goal)):
                    break
    ended = None
    for k in range(120):                    # until the last arc is over, then the drive's end
        if f.over:
            break
        logs.append(f.run(20))
        if ended is None and there(logs[-1], goal):
            ended = sum(len(x) for x in logs)
        if len(logs[-1]) and np.abs(logs[-1][:, C["v"]]).mean() < 1.0 and k > 10:
            break
    if not any(len(x) for x in logs):
        return none
    log = np.concatenate([x for x in logs if len(x)])
    c, s = math.cos(math.radians(yaw0)), math.sin(math.radians(yaw0))
    ahead = (log[:, C["x"]] - x0) * c + (log[:, C["y"]] - y0) * s
    side = -(log[:, C["x"]] - x0) * s + (log[:, C["y"]] - y0) * c
    i = (ended or len(log)) - 1
    return {"world": world, "hold": hold, "at_once": at_once, "fell": bool(f.over), "made": ended is not None, "side": float(100.0 * np.abs(side[:i + 1]).max()),
            "ahead": float(100.0 * ahead[i]), "off": float(log[-1, C["yaw"]] - goal), "seconds": float((i - began) * bench.DT)}


def main() -> int:
    import build
    from workers import Pool

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", nargs="?", type=int, default=24)
    ap.add_argument("--world", default="play11")
    ap.add_argument("--radius", type=int, default=30)
    ap.add_argument("--arcs", default="45,-90,90,-45")
    args = ap.parse_args()
    arcs = tuple(int(x) for x in args.arcs.split(","))
    library = str(build.build("live"))
    cases = ((8, False), (9, False), (9, True))
    tasks = [(library, w, 7000 + i, h, args.radius, arcs, once) for w in args.world.split(",") for h, once in cases for i in range(args.robots)]
    began = time.time()
    with Pool() as pool:
        rows = pool.map(one, tasks, chunksize=2)
    print(f"SIMULATED. The slalom {arcs} with a radius of {args.radius} cm, {args.robots} robots a case")
    for w in args.world.split(","):
        for h, once in cases:
            x = [q for q in rows if (q["world"], q["hold"], q["at_once"]) == (w, h, once)]
            made = [q for q in x if q["made"]]
            m = lambda k: float(np.median([q[k] for q in made])) if made else float("nan")
            p = lambda k, n: float(np.percentile([abs(q[k]) for q in made], n)) if made else float("nan")
            print(f"{w} set {h} {'at once   ' if once else 'one by one'}: made by {len(made)} of {len(x)}, fell {sum(q['fell'] for q in x)}; to the side {m('side'):3.0f} cm (9 in 10 within {p('side', 90):3.0f}),"
                  f" the last arc ends {m('ahead'):3.0f} cm ahead after {m('seconds'):.1f} s, the heading {p('off', 50):.1f} deg off the orders' sum (9 in 10 within {p('off', 90):.1f})", flush=True)
    print(f"   {len(rows)} flights, {time.time() - began:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
