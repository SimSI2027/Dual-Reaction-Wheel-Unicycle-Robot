# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The fence (3.8.0, F29): robots driven at every edge of the landing. SIMULATED; nothing here talks to a robot.

    python algorithm/live/fence.py [robots] [--world play10,play11] [--sets 8,9] [--only left]

The firmware's own C code on simulated robots up to 20 % off. The landing is told once (command 6C, dials 12 to 15: 3.15 m ahead, 0.45 m behind, 0.60 m to either side
of where the hands let go), and then each robot is sent beyond one of its edges: by orders, by the stick, in a limit run, in an arc, set down askew, with the link lost,
and pushed. Measured against the true landing, where the simulated wheel really stood: how far beyond the edge the farthest got (negative: so far inside), how many fell,
how many said that the fence acted (note 34) and how many were home again at the end.
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "algorithm"), str(ROOT / "algorithm" / "live"), str(ROOT / "firmware" / "scripts"), str(ROOT / "firmware" / "tests" / "model")]

LANDING = (3.15, 0.45, 0.60, 0.60)          # m ahead, behind, to the left, to the right of the place where the hands let go
DIALS = (63, 9, 12, 12)                     # the same in steps of 5 cm, as command 6C takes them
GO, TURN, LIMIT, LAB, DIAL, HOME = 0x65, 0x10, 0x69, 0x67, 0x6C, 0x64
NOTE_FENCE = 34


def s16(value: int) -> int:
    return value & 0xFFFF


def tell(f, dials=DIALS) -> None:
    for which, value in zip((12, 13, 14, 15), dials):
        f.order(DIAL, which << 8 | value)
        f.run(20)


# Each: (what it is, the driving law, how askew it was set down in deg, what is done). The steps: ("order", code, argument), ("run", seconds), ("stick", angle),
# ("push", deg/s front to back), ("fence": when the fence has acted, or after so many seconds)
CASES = {
    "ahead, a sprint": (3, 0.0, [("order", GO, 40), ("run", 6.5), ("order", GO, 40), ("run", 34)]),
    "ahead, the stick held": (1, 0.0, [("stick", 270), ("run", 30), ("stick", 510), ("run", 12)]),
    "ahead, in a limit run": (3, 0.0, [("order", LIMIT, 0x0100 | 20), ("run", 0.3), ("order", GO, 40), ("run", 5.5), ("order", LIMIT, 0x0100 | 20), ("run", 0.3), ("order", GO, 40), ("run", 34)]),
    "to the left": (3, 0.0, [("order", TURN, 900), ("run", 3.5), ("order", GO, 28), ("run", 30)]),
    "to the right": (3, 0.0, [("order", TURN, s16(-900)), ("run", 3.5), ("order", GO, 28), ("run", 30)]),
    "behind": (3, 0.0, [("order", GO, s16(-20)), ("run", 30)]),
    "an arc to the left": (3, 0.0, [("order", LAB, 0x0200 | 30), ("run", 0.2), ("order", GO, 40), ("run", 2.2), ("order", TURN, 900), ("run", 34)]),
    "askew by 4 deg, a slant to the left": (3, 4.0, [("order", GO, 16), ("run", 4.5), ("order", TURN, 200), ("run", 3), ("order", GO, 40), ("run", 34)]),
    "askew by 8 deg, a slant to the left": (3, 8.0, [("order", GO, 16), ("run", 4.5), ("order", TURN, 200), ("run", 3), ("order", GO, 40), ("run", 34)]),
    "the link lost as the fence acts": (3, 0.0, [("order", GO, 40), ("run", 6.5), ("order", GO, 40), ("fence", 10), ("stick", -1), ("run", 30)]),
    "pushed at the edge": (3, 0.0, [("order", GO, 40), ("run", 6.5), ("order", GO, 40), ("fence", 10), ("run", 4.0), ("push", 30.0), ("run", 30)]),
    "home is asked for outside": (3, 0.0, [("order", GO, 40), ("run", 6.5), ("order", GO, 40), ("fence", 10), ("run", 4.0), ("push", 30.0), ("run", 1.0), ("order", HOME, 0), ("run", 30)]),
    # The first attack's ways out (F29, an adversarial agent; each went outside before it was mended):
    "the stick again, 0.2 s after the fence": (1, 0.0, [("stick", 270), ("fence", 30), ("stick", 510), ("run", 0.2), ("stick", 270), ("run", 30), ("stick", 510), ("run", 12)]),
    "the stick again, 1 s after the fence": (3, 0.0, [("stick", 270), ("fence", 30), ("stick", 510), ("run", 1.0), ("stick", 270), ("run", 30), ("stick", 510), ("run", 12)]),
    "the stick to the side, again": (3, 0.0, [("order", TURN, 900), ("run", 3.5), ("stick", 270), ("fence", 30), ("stick", 510), ("run", 0.2), ("stick", 270), ("run", 30), ("stick", 510), ("run", 12)]),
    "the link lost a second before the fence": (3, 0.0, [("order", GO, 40), ("run", 6.5), ("order", GO, 40), ("run", 0.95), ("stick", -1), ("run", 30)]),
    "a drive ordered every 0.1 s after the fence": (3, 0.0, [("order", GO, 40), ("run", 6.5), ("order", GO, 40), ("fence", 10)] + [("order", GO, 40), ("run", 0.1)] * 150 + [("run", 20)]),
    # the attack of F30: arcs that wait one behind the other, the first of them ending as it faces an edge
    "queued arcs, right then left": (3, 0.0, [("order", GO, 8), ("run", 6.0), ("order", LAB, 0x0200 | 30), ("run", 0.4), ("order", GO, 32), ("run", 0.6), ("order", TURN, s16(-900)), ("run", 0.5), ("order", TURN, 1800), ("run", 0.5), ("order", TURN, 450), ("run", 30)]),
    "queued arcs, askew by 4 deg": (3, -4.0, [("order", GO, 8), ("run", 6.0), ("order", LAB, 0x0200 | 30), ("run", 0.4), ("order", GO, 32), ("run", 0.6), ("order", TURN, s16(-900)), ("run", 0.5), ("order", TURN, 1800), ("run", 0.5), ("order", TURN, 450), ("run", 30)]),
    "the landing taken away": (3, 0.0, [("order", DIAL, 0x0C00), ("run", 0.5), ("order", GO, 40), ("run", 6.5), ("order", GO, 40), ("run", 34)]),
}


def beyond(x: np.ndarray, y: np.ndarray, askew: float) -> np.ndarray:
    """m beyond the true landing's nearest edge (negative: inside), for a robot set down so many deg to the left of the landing's own direction"""
    e = math.radians(askew)
    xr, yr = x * math.cos(e) - y * math.sin(e), x * math.sin(e) + y * math.cos(e)
    return np.max([xr - LANDING[0], -LANDING[1] - xr, yr - LANDING[2], -LANDING[3] - yr], axis=0)


def one(task) -> dict:
    import bench
    from bench import C, Flight

    library, world, number, name, hold = task
    law, askew, steps = CASES[name]
    f = Flight(library, world, number)
    f.run(100)
    tell(f)                 # with the motors off, as the app does after each connection
    assert all(f.lib.control_dial_is(12 + i) == v for i, v in enumerate(DIALS))
    f.up(3.0, hold=hold, turn=1, drive=law)
    logs = [f.run(1)]
    x0, y0 = logs[0][-1, C["x"]], logs[0][-1, C["y"]]
    for step in steps:
        if f.over:
            break
        if step[0] == "order":
            f.order(step[1], step[2])
        elif step[0] == "stick":
            f.stick(step[1])
        elif step[0] == "push":
            f.push(pitch=step[1])
        elif step[0] == "fence":
            for _ in range(round(step[1] / 0.05)):
                logs.append(f.run(10))
                if f.over or (logs[-1][:, C["note"]] == NOTE_FENCE).any():
                    break
        else:
            logs.append(f.run(round(step[1] / bench.DT)))
    log = np.concatenate(logs)
    x, y = log[:, C["x"]] - x0, log[:, C["y"]] - y0
    over = beyond(x, y, askew)
    return {"world": world, "name": name, "hold": hold, "fell": bool(bench.fell(log)) or f.over, "over": float(over.max()), "fence": int((log[:, C["note"]] == NOTE_FENCE).sum()),
            "end": float(math.hypot(x[-1], y[-1])), "ends": float(over[-1]), "fast": float(np.abs(log[:, C["v"]]).max()), "reason": int(log[-1, C["reason"]])}


def measure(worlds: list[str], sets: list[int], robots: int, only: list[str] | None = None, first: int = 7000, say=print) -> list[dict]:
    import build
    from workers import Pool

    library = str(build.build("live"))
    names = [n for n in CASES if not only or any(x in n for x in only)]
    tasks = [(library, w, first + i, n, h) for w in worlds for h in sets for n in names for i in range(robots)]
    began = time.time()
    with Pool() as pool:
        rows = pool.map(one, tasks, chunksize=2)
    for w in worlds:
        for h in sets:
            for n in names:
                r = [x for x in rows if (x["world"], x["hold"], x["name"]) == (w, h, n)]
                over = np.array([x["over"] for x in r])
                say(f"{w:6s} set {h} {n:36s} beyond the edge at most {100 * over.max():6.1f} cm (in the middle {100 * np.median(over):6.1f}); outside {int((over > 0).sum()):2d} of {len(r)}; "
                    f"fell {sum(x['fell'] for x in r):2d}; the fence acted in {sum(x['fence'] > 0 for x in r):2d}; inside at the end {sum(x['ends'] <= 0 for x in r):2d}, "
                    f"within 30 cm of home {sum(x['end'] < 0.3 for x in r):2d}; fastest {max(x['fast'] for x in r) * 0.0133:.2f} m/s", flush=True)
    say(f"   {len(rows)} flights, {time.time() - began:.0f} s", flush=True)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", type=int, nargs="?", default=16)
    ap.add_argument("--world", default="play10,play11")
    ap.add_argument("--sets", default="8")
    ap.add_argument("--only", action="append")
    ap.add_argument("--first", type=int, default=7000)
    args = ap.parse_args()
    measure(args.world.split(","), [int(x) for x in args.sets.split(",")], args.robots, args.only, args.first)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
