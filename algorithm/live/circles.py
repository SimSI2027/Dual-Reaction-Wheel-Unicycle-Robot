# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""3.7.0 (F28): the lean in circles. Full circles of one radius under the hold's sets, on the two judges. SIMULATED; nothing here talks to a robot.

    python algorithm/live/circles.py [robots] [--world play10,play11] [--sets 7,8] [--radii 30,20,15,12] [--turns 2] [--limit 0]

The firmware's own C code on simulated robots up to 20 % off (fly.py). For each radius: how fast the circle was flown (the way rolled in it by its time), the
largest lean, the radius it really had, what it turned by, what it cost the reaction wheels (A + B), how many robots fell and how often the guard gave the robot
to the old law (note 25). `--limit N` makes it a limit run with the lean into the arc at N degrees (frame 69 02 NN).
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

TOOK_BACK = 25


def circle(hold: int, radius: int, turns: int, way: int, limit: int) -> list[dict]:
    """Stand, the laws (turning 1, the sprint), the set, the radius; roll and ask for the circles as one arc; come home."""
    arcs = [{"arc": 360 * way, **({"more": 0.05} if i + 1 < turns else {})} for i in range(turns)]
    told = [{"limit": (2, limit)}] if limit else []
    return [*day.begin(1, 3, hold), {"radius": radius}, *told, day.roll(40, 0.6), *arcs, *day.END]


def measure(worlds: list[str], sets: list[int], robots: int, radii: list[int], turns: int, limit: int, first: int = 7000, say=print) -> dict:
    import fly
    from monte_carlo import fwcore

    library = str(fwcore.build(fwcore.FW / "build" / "model-day"))
    out = {}
    for world in worlds:
        for hold in sets:
            began = time.time()
            table = {f"{radius} cm, {'left' if way > 0 else 'right'}": circle(hold, radius, turns, way, limit) for radius in radii for way in (1, -1)}
            rows = fly.fly(table, library, world, robots, first)
            for radius in radii:
                r = [x for x in rows if x["pattern"].startswith(f"{radius} cm")]
                made = [a for x in r for a in x["arcs"]]
                back = sum(1 for x in r for t in x["told"] if t[1] == TOOK_BACK)
                one = {"runs": len(r), "fell": sum(x["fell"] for x in r), "whole": sum(x["how"] == "whole" for x in r), "back": back,
                       "speed": float(np.median([a["speed"] for a in made])) if made else float("nan"), "lean": float(np.median([x["lean"] for x in r])),
                       "lean9": float(np.percentile([x["lean"] for x in r], 90)), "radius": float(np.median([100 * a["radius"] for a in made])) if made else float("nan"),
                       "turned": float(np.median([abs(a["all"]) for a in made])) if made else float("nan"), "wheels": float(np.median([x["wheels"] for x in r])),
                       "wheels9": float(np.percentile([x["wheels"] for x in r], 90))}
                out[(world, hold, radius)] = one
                say(f"{world:6s} set {hold} circle of {radius:2d} cm x {turns}: {one['speed']:.2f} m/s, leans {one['lean']:.1f} deg (9 in 10 below {one['lean9']:.1f}), radius {one['radius']:.0f} cm, "
                    f"turned {one['turned']:.0f} of {360 * turns} deg, wheels {one['wheels']:.0f} ({one['wheels9']:.0f}); fell {one['fell']} of {one['runs']}, whole {one['whole']}, taken back {one['back']}", flush=True)
            say(f"   {world}, set {hold}: {time.time() - began:.0f} s", flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("robots", type=int, nargs="?", default=16)
    ap.add_argument("--world", default="play10,play11")
    ap.add_argument("--sets", default="7,8")
    ap.add_argument("--radii", default="30,20,15,12")
    ap.add_argument("--turns", type=int, default=2)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--first", type=int, default=7000)
    args = ap.parse_args()
    print("SIMULATED. Full circles under the hold's sets: the speed, the lean, the radius, the wheels.")
    measure(args.world.split(","), [int(x) for x in args.sets.split(",")], args.robots, [int(x) for x in args.radii.split(",")], args.turns, args.limit, args.first)
    return 0


if __name__ == "__main__":
    sys.exit(main())
