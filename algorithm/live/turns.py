# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Turning, one set of the hold beside another, on the two judges (3.5.0, F26: set 6 beside set 5; 3.7.0 has the sets 5, 7 and 8). SIMULATED; nothing here talks to a robot.

    python algorithm/live/turns.py [robots] [--world play10,play11] [--sets 7,8] [--only slalom]

The firmware's own C code on simulated robots up to 20 % off (fly.py). For each figure: the arcs that end within 4 deg of what was asked (fly.arc_ends: 0.1 s after the
robot says that it no longer turns), the owner's score (orders done right of 100), how many robots fell, and the fastest reaction wheel.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "algorithm"), str(ROOT / "algorithm" / "live"), str(ROOT / "firmware" / "scripts"), str(ROOT / "firmware" / "tests" / "model")]

import day  # noqa: E402

roll, PUSH, END, begin = day.roll, day.PUSH, day.END, day.begin


def figures(hold: int) -> dict:
    """Flight 10's figures (day.py), each alone and three times over, under one set. With a push: flight 9's slalom, a small known push between two arcs."""
    return {
        "the slalom": [*begin(2, 3, hold), *[x for _ in range(3) for x in ({"radius": 30}, roll(12, 0.6), {"arc": 45}, {"arc": -90}, {"arc": 90}, {"arc": -45}, *END)]],
        "the slalom with a push": [*begin(2, 3, hold), *[x for _ in range(3) for x in ({"radius": 30}, roll(20, 0.6), {"arc": 45}, {"arc": -90}, PUSH, {"arc": 90}, {"arc": -45}, *END)]],
        # F27: the same arcs asked early (0.3 s after the drive's order: the wheel is slower than the law's hand-over) and each cut by the next after 0.7 s
        "the slalom, early and cut": [*begin(2, 3, hold), *[x for _ in range(3) for x in ({"radius": 30}, roll(20, 0.3), {"arc": 45, "more": 0.7}, {"arc": -90, "more": 0.7}, {"arc": 90, "more": 0.7}, {"arc": -45}, *END)]],
        "curves, 20 cm": [*begin(2, 3, hold), *[x for _ in range(3) for x in ({"radius": 20}, roll(8, 0.7), {"arc": 90}, *END)]],
        "curves, 15 cm": [*begin(2, 3, hold), *[x for _ in range(3) for x in ({"radius": 15}, roll(8, 0.7), {"arc": 90}, *END)]],
        "curves with a push": [*begin(2, 3, hold), *[x for r in (20, 15, 20) for x in ({"radius": r}, roll(12, 0.7), PUSH, {"arc": 90}, *END)]],
        "the eight": [*begin(3, 3, hold), *[x for _ in range(3) for x in ({"turn": 90}, {"dist": 7}, {"turn": -90}, roll(8, 0.3), {"arc": 360}, {"arc": -360}, *END)]],
        "circles": [*begin(1, 3, hold), *[x for r in (20, 15) for x in ({"radius": r}, {"turn": 90}, {"dist": 6}, {"turn": -90}, roll(10, 0.3), {"arc": 360}, *END)]],
    }


def measure(worlds: list[str], sets: list[int], robots: int, only: list[str] | None = None, first: int = 7000, say=print) -> dict:
    import fly
    from monte_carlo import fwcore

    library = str(fwcore.build(fwcore.FW / "build" / "model-day"))
    out = {}
    for world in worlds:
        for hold in sets:
            began = time.time()
            table = {k: v for k, v in figures(hold).items() if not only or any(x in k for x in only)}
            rows = fly.fly(table, library, world, robots, first)
            for name in table:
                r = [x for x in rows if x["pattern"] == name]
                ends = [a for x in r for a in x["arc_ends"]]
                asked = sum(1 for x in r for s in table[name] if "arc" in s)
                within = sum(abs(a["miss"]) <= 4.0 for a in ends)
                right, orders = sum(x["score"][0] for x in r), sum(x["score"][1] for x in r)
                made = [a for x in r for a in x["arcs"]]
                one = {"arcs": 100.0 * within / max(1, asked), "ended": len(ends), "asked": asked, "score": 100.0 * right / max(1, orders), "fell": sum(x["fell"] for x in r),
                       "whole": sum(x["how"] == "whole" for x in r), "runs": len(r), "miss": float(np.median([abs(a["miss"]) for a in ends])) if ends else float("nan"),
                       "miss9": float(np.percentile([abs(a["miss"]) for a in ends], 90)) if ends else float("nan"), "wheels": float(np.median([x["wheels"] for x in r])),
                       "radius": float(np.median([100 * a["radius"] for a in made])) if made else float("nan"), "turned": float(np.median([abs(a["all"]) for a in made])) if made else float("nan"),
                       "lean": float(np.median([x["lean"] for x in r]))}
                sums = [abs(a["sum"]) for a in ends if a["last"]]       # 3.7.0: where a drive's last arc leaves the heading, against the sum of its orders
                one["sum"] = (float(np.median(sums)), float(np.percentile(sums, 90)), float(100 * np.mean(np.array(sums) <= 4)), len(sums)) if sums else None
                out[(world, hold, name)] = one
                if "cut" in name:   # the four orders add up to nothing: how far off the heading is when the last has ended
                    alls = [abs(a["all"] - a["deg"]) for a in made]
                    one["cut"] = (float(np.median(alls)), float(np.percentile(alls, 90)), float(100 * np.mean(np.array(alls) <= 4)))
                    say(f"{world:6s} set {hold} {name:24s} the four arcs' sum is off by {np.median(alls):.1f} deg in the middle, 9 in 10 within {np.percentile(alls, 90):.1f}, within 4 deg {100 * np.mean(np.array(alls) <= 4):.0f} in 100 ({len(alls)} legs); fell {one['fell']} of {one['runs']}, whole {one['whole']}", flush=True)
                    continue
                say(f"{world:6s} set {hold} {name:24s} arcs within 4 deg {one['arcs']:3.0f} in 100 ({within} of {asked}; off {one['miss']:.1f}, 9 in 10 within {one['miss9']:.1f} deg); score {one['score']:3.0f}; "
                    f"fell {one['fell']} of {one['runs']}, whole {one['whole']}; radius {one['radius']:.0f} cm, turned {one['turned']:.0f} deg, leans {one['lean']:.1f} deg, wheels {one['wheels']:.0f}"
                    + (f"; against the sum of the orders: off {one['sum'][0]:.1f}, 9 in 10 within {one['sum'][1]:.1f}, within 4 deg {one['sum'][2]:.0f} in 100 ({one['sum'][3]} drives)" if one["sum"] else ""), flush=True)
            say(f"   {world}, set {hold}: {time.time() - began:.0f} s", flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", type=int, nargs="?", default=32)
    ap.add_argument("--world", default="play10,play11")
    ap.add_argument("--sets", default="7,8")
    ap.add_argument("--only", action="append")
    ap.add_argument("--first", type=int, default=7000)
    args = ap.parse_args()
    measure(args.world.split(","), [int(x) for x in args.sets.split(",")], args.robots, args.only, args.first)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
