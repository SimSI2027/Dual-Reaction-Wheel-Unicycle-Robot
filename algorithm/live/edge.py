# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The real edge of falling: how far may the robot lean, tip and roll, with its wheels as fast as they are, and still be caught? SIMULATED.

    python algorithm/live/edge.py [--off 0.2] [--robots 40]

Both parts have one unstable direction, q = lean + rate / w (w: how fast it falls), and only a change of wheel speed brings q back. So the edge is one number for each speed that
is left: q may be so many deg. Two ways to it, which must agree:
    by hand   q_most = k * (speed still free), k from the model alone: sideways kr / w, front to back |c| / w; less what the motor's lag lets it grow
    simulated the model with full power towards the fall from the first tick, no law at all: halved until the edge is known to 0.05 deg
No law can do better than full power; the edge of a law lies inside. Models: new, play, quick (the old one has other equations: its edge is what shoves.py shows).
"""
from __future__ import annotations

import argparse
import math

import bench
import numpy as np

m = bench.model
FLY_PWM, DRIVE_PWM = 3500.0, 6000.0      # the most the firmware ever gives (FLY_CMD_MAX, DRIVE_CMD_MAX)
WHEEL = 100.0                             # units: from here the law lets go of a reaction wheel (WHEEL_FULL)
ROLLS = 52.0                              # counts a tick: SF-5, for half a second


def sideways(P: dict, q0: float, apart: float, how: float = 1.0) -> bool:
    """Leaning right by q0 (deg; how: share of it that is lean, the rest is rate), A - B already `apart` units to the side that catches it: is it caught?"""
    s = {k: float(v[0]) for k, v in m.zeros(1).items()}
    w = math.sqrt(P["w2r"])
    s["ph"], s["wph"] = q0 * how, q0 * (1.0 - how) * w
    s["sa"], s["sb"] = -0.5 * apart, 0.5 * apart
    for _ in range(300):
        q = s["ph"] + s["wph"] / w
        if q <= 0.0:
            return True
        if abs(s["ph"]) > 40.0:
            return False
        a = -FLY_PWM if s["sa"] > -WHEEL else 0.0
        b = FLY_PWM if s["sb"] < WHEEL else 0.0
        m.step1(P, s, 0.0, a, b)
    return False


def along(P: dict, q0: float, speed: float, how: float = 1.0) -> bool:
    """Leaning forward by q0, rolling forward at `speed` counts a tick: is it caught?"""
    s = {k: float(v[0]) for k, v in m.zeros(1).items()}
    w = math.sqrt(P["w2"])
    s["th"], s["om"], s["v"], s["vw"] = q0 * how, q0 * (1.0 - how) * w, speed, speed
    for _ in range(300):
        if s["th"] + s["om"] / w <= 0.0:
            return True
        if abs(s["th"]) > 40.0:
            return False
        m.step1(P, s, DRIVE_PWM if s["v"] < ROLLS else 0.0, 0.0, 0.0)
    return False


def edge(caught, most: float = 40.0) -> float:
    lo, hi = 0.0, most
    while hi - lo > 0.05:
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if caught(mid) else (lo, mid)
    return lo


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--off", type=float, default=0.2)
    ap.add_argument("--robots", type=int, default=12)
    args = ap.parse_args()
    for kind in ("new", "play", "quick"):
        P = bench.robot(kind, 1, 0.0)[0]["algo"]
        many = [bench.robot(kind, i, args.off)[0]["algo"] for i in range(1, args.robots + 1)]
        w, wr = math.sqrt(P["w2"]), math.sqrt(P["w2r"])
        print(f"\n{kind}: sideways, q = lean + rate / {wr:.2f}; by hand {P['kr'] / wr:.3f} deg for each unit of A - B")
        for apart in (0, 50, 100, 150):
            free = 2 * WHEEL - apart
            least = min(edge(lambda q: sideways(p, q, apart)) for p in many)
            print(f"  {free:4.0f} units free: by hand {P['kr'] / wr * free:5.1f}, full power as lean {edge(lambda q: sideways(P, q, apart)):5.1f}, as rate {edge(lambda q: sideways(P, q, apart, 0.0)):5.1f}; the weakest of {args.robots} robots {least:5.1f}", flush=True)
        print(f"{kind}: front to back, q = lean + rate / {w:.2f}; by hand {-P['c'] / w:.3f} deg for each count a tick")
        for speed in (-20, 0, 15, 25, 38):
            free = ROLLS - speed
            least = min(edge(lambda q: along(p, q, speed)) for p in many)
            print(f"  at {speed * m.MPS:5.2f} m/s, {free:3.0f} counts free: by hand {-P['c'] / w * free:5.1f}, full power as lean {edge(lambda q: along(P, q, speed)):5.1f}, as rate {edge(lambda q: along(P, q, speed, 0.0)):5.1f}; the weakest of {args.robots} {least:5.1f}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
