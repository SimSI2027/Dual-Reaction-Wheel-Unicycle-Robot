# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Flight 13's blocks, flown before the flight (3.8.0, F29, part 7): the predictions. SIMULATED; nothing here talks to a robot.

    LIVE_BATTERY=1 python algorithm/live/day13.py [robots] [--world play11,play10] [--only lean,circle,...]

The firmware's own C code on simulated robots, each block from a fresh start at the rear centre with the landing told (315 cm ahead, 45 behind, 60 to either
side), the orders as the app's pattern sends them (TestPattern.Flight13Day) and about as far apart. For each block: how many robots were whole at its end, in how
many the fence acted, how far the wheel was beyond the true landing at most, and what the block asks: the lean reached of the lean told ("a rung counts only if it
really leant or came round": four fifths of the lean, or nine tenths of the turn), the degrees turned, the wheels.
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
import fence
from bench import C, Flight

GO, TURN, HOME, LAB, LIMIT, DIAL, LAW = 0x65, 0x10, 0x64, 0x67, 0x69, 0x6C, 0x63
S = lambda v: v & 0xFFFF  # noqa: E731
TURNS, DRIVES = 32, 16384       # the flags the robot says it with: a turn under way; a drive by distance or the way home

WOUND = [("turn", 90), ("way", 3), ("turn", -90), ("way", 24), ("turn", -180)]   # a step of 16 cm to the side first: the circle's middle is then on the landing's
CIRCLE = [("roll", 6, 0.3), ("arc", 360), ("rolled", 30)]
STOP = [("roll", 32, 1.6), ("roll", -10, 1.0)]
PAIR = [("roll", 28, 1.6), ("rolled", 8), ("roll", -28, 1.6), ("rolled", 8), ("home",), ("way", 12), *STOP, ("rolled", 8)]
SLALOM = [("radius", 20), ("roll", 22, 0.6), ("arc", 45, 0.2), ("arc", -90, 0.2), ("arc", 90, 0.2), ("arc", -45), ("rolled", 20)]


def mirror(steps):
    return [(s[0], -s[1], *s[2:]) if s[0] in ("turn", "arc") else s for s in steps]


def lean_rung(counts: int, lean: int):
    if counts == 0:
        return [("limit", 1, lean), ("mark",), ("roll", 16, 1.2), ("rolled", 8), ("limit", 0, 0)]
    return [("dial", 7, counts), ("limit", 1, lean), ("roll", 40, 2.0), ("mark",), ("roll", -10, 1.0), ("rolled", 8), ("limit", 0, 0)]


# name: (turning law, driving law, what is measured, what was told, the steps)
BLOCKS = {
    **{f"lean from standing, {v} deg": (1, 3, "pitch", v, lean_rung(0, v)) for v in (8, 12)},
    **{f"lean from 0.15 m/s, {v} deg": (1, 3, "pitch", v, lean_rung(11, v)) for v in (12, 16)},
    **{f"lean from 0.25 m/s, {v} deg": (1, 3, "pitch", v, lean_rung(19, v)) for v in (14, 18)},
    **{f"lean from 0.35 m/s, {v} deg": (1, 3, "pitch", v, lean_rung(26, v)) for v in (16, 20)},
    **{f"lean from 0.5 m/s, {v} deg": (1, 3, "pitch", v, lean_rung(38, v)) for v in (16, 20)},
    **{f"circle to the left, {v} deg": (1, 3, "roll", v, [*WOUND, ("radius", 15), ("limit", 2, v), ("mark",), *CIRCLE, ("limit", 0, 0)]) for v in (8, 10, 12, 14)},
    **{f"circle to the right, {v} deg": (1, 3, "roll", v, mirror([*WOUND, ("radius", 15), ("limit", 2, v), ("mark",), *CIRCLE, ("limit", 0, 0)])) for v in (8, 10, 12, 14)},
    "two circles as one, to the left": (1, 3, "turn", 720, [*WOUND, ("radius", 20), ("mark",), ("roll", 8, 0.3), ("arc", 360, 0.2), ("arc", 360), ("rolled", 40)]),
    "two circles as one, to the right": (1, 3, "turn", 720, mirror([*WOUND, ("radius", 20), ("mark",), ("roll", 8, 0.3), ("arc", 360, 0.2), ("arc", 360), ("rolled", 40)])),
    "circles on end": (1, 3, "turn", 3600, [("turn", -90), ("way", 3), ("turn", 90), ("way", 12), ("radius", 15), ("roll", 40, 2.6), ("mark",), *[("arc", 360, 0.2)] * 9, ("arc", 360), ("rolled", 240)]),
    "catch, 6 deg": (1, 1, "roll", 6, [("limit", 3, 60), ("mark",), ("stand", 3), ("limit", 3, 60), ("stand", 3), ("limit", 0, 0)]),
    "catch, 8 deg": (1, 1, "roll", 8, [("limit", 3, 80), ("mark",), ("stand", 3), ("limit", 3, 80), ("stand", 3), ("limit", 0, 0)]),
    "catch, 10 deg": (1, 1, "roll", 10, [("limit", 3, 100), ("mark",), ("stand", 3), ("limit", 3, 100), ("stand", 3), ("limit", 0, 0)]),
    "spins on the spot, slow": (1, 1, "turn", 720, [("mark",), ("turn", 360), ("turn", -360)]),
    "spins on the spot, brisk": (2, 1, "turn", 720, [("mark",), ("turn", 360), ("turn", -360)]),
    "spins on the spot, fast": (3, 1, "turn", 720, [("mark",), ("turn", 360), ("turn", -360)]),
    "to and fro and a stop, as built": (1, 3, "pitch", 0, [("mark",), *PAIR]),
    "the same, leaning 14 deg": (1, 3, "pitch", 14, [("dial", 11, 14), ("dial", 6, 3), ("mark",), *PAIR]),
    "the slalom": (2, 3, "turn", 270, [("mark",), *SLALOM]),
}


def one(task) -> dict:
    library, world, number, name = task
    turns, drives, what, told, steps = BLOCKS[name]
    f = Flight(library, world, number)
    f.run(100)
    fence.tell(f)
    f.up(3.0, hold=9, turn=turns, drive=drives)
    logs = [f.run(400)]
    x0, y0 = logs[0][0, C["x"]], logs[0][0, C["y"]]
    zero = (float(np.median(logs[0][:, C["pitch"]])), float(np.median(logs[0][:, C["roll"]])))
    mark = None

    def run(seconds: float) -> None:
        logs.append(f.run(round(seconds / bench.DT)))

    def until(flag: int, most: float) -> None:
        """as the app waits: 0.4 s, then until the robot no longer says that it turns (32) or drives by distance or comes home (16384), then 0.2 s"""
        run(0.4)
        for _ in range(round(most / 0.1)):
            if f.over or not int(logs[-1][-1, C["flags"]]) & flag:
                break
            run(0.1)
        run(0.2)

    for step in [*steps, ("home",)]:
        if f.over:
            break
        kind = step[0]
        if kind == "mark":
            mark = sum(len(x) for x in logs)
        elif kind == "way":
            f.order(GO, S(step[1])); until(DRIVES, 20)
        elif kind == "turn":
            f.order(TURN, S(10 * step[1])); until(TURNS, 20)
        elif kind == "radius":
            f.order(LAB, 0x0200 | step[1]); run(0.4)
        elif kind == "limit":
            f.order(LIMIT, step[1] << 8 | step[2]); run(0.4)
        elif kind == "dial":
            f.order(DIAL, step[1] << 8 | step[2]); run(0.4)
        elif kind == "roll":
            f.order(GO, S(step[1])); run(step[2])
        elif kind == "arc":
            f.order(TURN, S(10 * step[1]))
            if len(step) > 2:
                run(step[2])
            else:
                until(TURNS, 20)
        elif kind == "rolled":
            until(DRIVES, step[1])
        elif kind == "stand":
            run(step[1])
        elif kind == "home":
            f.order(HOME, 0); until(DRIVES, 30)
    log = np.concatenate(logs)
    part = log[mark:] if mark is not None else log
    x, y = log[:, C["x"]] - x0, log[:, C["y"]] - y0
    whole = not f.over and not bench.fell(log)
    if what == "pitch":
        got = float(np.abs(part[:, C["pitch"]] - zero[0]).max())
    elif what == "roll":
        got = float(np.abs(part[:, C["roll"]] - zero[1]).max())
    else:
        got = float(np.abs(np.diff(part[:, C["yaw"]])).sum())
    counts = whole and (told == 0 or got >= (0.9 if what == "turn" else 0.8) * told)
    return {"name": name, "world": world, "whole": whole, "counts": counts, "got": got, "fence": bool((log[:, C["note"]] == 34).any()), "over": float(fence.beyond(x, y, 0.0).max()),
            "reason": int(log[-1, C["reason"]]), "wheels": float(np.abs(part[:, [C["a"], C["b"]]]).max()), "fast": float(np.abs(part[:, C["v"]]).max() * 0.0133),
            "home": float(math.hypot(x[-1], y[-1])), "seconds": len(log) * bench.DT, "side": float(np.abs(y).max()), "ahead": float(x.max())}


def measure(worlds, robots, only=None, say=print) -> list[dict]:
    import build
    from workers import Pool

    library = str(build.build("live"))
    names = [n for n in BLOCKS if not only or any(o in n for o in only)]
    began = time.time()
    with Pool() as pool:
        rows = pool.map(one, [(library, w, 7000 + i, n) for w in worlds for n in names for i in range(robots)], chunksize=2)
    say(f"SIMULATED. Flight 13's blocks under set 9 with the landing told, {robots} robots a world ({', '.join(worlds)}), each from a fresh start")
    say(f"{'block':34} {'whole':>9} {'counts':>9} {'reached (of told)':>20} {'fence':>6} {'outside':>8} {'wheels':>7} {'fastest':>8} {'to the side':>12} {'ahead':>6} {'s':>5}")
    for n in names:
        x = [r for r in rows if r["name"] == n]
        told = BLOCKS[n][3]
        got = np.median([r["got"] for r in x if r["whole"]] or [0.0])
        say(f"{n:34} {sum(r['whole'] for r in x):>3} of {len(x):<3} {sum(r['counts'] for r in x):>3} of {len(x):<3} {got:>10.1f} of {told:<6} {sum(r['fence'] for r in x):>6} "
            f"{sum(r['over'] > 0 for r in x):>8} {np.median([r['wheels'] for r in x]):>7.0f} {np.median([r['fast'] for r in x]):>8.2f} {100 * np.percentile([r['side'] for r in x], 90):>9.0f} cm "
            f"{100 * np.percentile([r['ahead'] for r in x], 90):>6.0f} {np.median([r['seconds'] for r in x]):>5.0f}", flush=True)
    say(f"   {len(rows)} flights, {time.time() - began:.0f} s")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", nargs="?", type=int, default=24)
    ap.add_argument("--world", default="play11,play10")
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    measure(args.world.split(","), args.robots, [o for o in args.only.split(",") if o])
    return 0


if __name__ == "__main__":
    sys.exit(main())
