# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The gentle minute (the owner's order F29, part 2): what a strike of the guard at a start costs the drives after it, set 8 against set 9.

    python algorithm/live/gentle.py [robots] [--sets 8,9] [--world play10,play11]

FLOWN, flight 12: the guard struck within the first 2.4 s of 4 of 11 starts, out of the hands, and for a minute after a strike 0 of 8 legs reached 0.5 m/s
(32 of 40 otherwise). Here each simulated robot is started and

    shaken at the start   0.3 s after the hands let go it is shoved to and fro front to back (the guard strikes in one robot of six), then, 6 s after the start
                          (a flight pattern's run begins with five seconds of standing), it sprints 1.46 m out and back three times, an order every 6 s
    shaken later          the same shoves 6 s after the start, while it stands; the legs begin 3 s after them
    not shaken            the legs alone, from 3 s after the start

and for each leg: does it reach 0.5 m/s, its top speed, how far it leant. And what the guard did (strikes, note 25), and falls.
SIMULATED, on the worlds with the belt's play (bench.py).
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
SHOVES = ((25.0, 0.10), (-40.0, 0.15), (30.0, 0.15))      # deg/s of tipping rate, and the s until the next
CASES = {"shaken at the start": 0.3, "shaken later": 6.0, "not shaken": None}
LEGS = 3


def one(task) -> dict:
    import bench
    from bench import C, Flight

    library, world, number, name, hold = task
    f = Flight(library, world, number)
    logs = [f.up(0.3 if CASES[name] == 0.3 else 3.0, hold=hold, turn=1, drive=3)]
    if CASES[name] is not None:
        if CASES[name] > 3.0:
            logs.append(f.run(round((CASES[name] - 3.0) / bench.DT)))
        for rate, then in SHOVES:
            f.push(pitch=rate)
            logs.append(f.run(round(then / bench.DT)))
        logs.append(f.run(round((5.7 if CASES[name] == 0.3 else 3.0) / bench.DT) - round(sum(t for _, t in SHOVES) / bench.DT)))
    before = np.concatenate(logs)
    legs = []
    for k in range(2 * LEGS):
        f.order(0x65, 28 if k % 2 == 0 else -28)
        log = f.run(round(6.0 / bench.DT))
        logs.append(log)
        if len(log):
            legs.append((float(np.abs(log[:, C["v"]]).max()) * MPS, float(np.abs(log[:, C["pitch"]] - f.balance[1]).max())))
    log = np.concatenate(logs)
    return {"world": world, "name": name, "hold": hold, "number": number, "fell": bool(bench.fell(log)) or f.over, "at": len(log) * bench.DT, "reason": int(log[-1, C["reason"]]),
            "strikes": int((before[:, C["note"]] == 25).sum()),
            "later": int((log[len(before):, C["note"]] == 25).sum()), "legs": legs}


def measure(worlds: list[str], sets: list[int], robots: int, first: int = 7000, say=print, who: bool = False) -> list[dict]:
    import build
    from workers import Pool

    library = str(build.build("live"))
    tasks = [(library, w, first + i, n, h) for w in worlds for h in sets for n in CASES for i in range(robots)]
    began = time.time()
    with Pool() as pool:
        rows = pool.map(one, tasks, chunksize=2)
    for w in worlds:
        for n in CASES:
            for h in sets:
                r = [x for x in rows if (x["world"], x["hold"], x["name"]) == (w, h, n)]
                struck = [x for x in r if x["strikes"]]
                those = {x["number"] for x in rows if (x["world"], x["hold"], x["name"]) == (w, sets[0], n) and x["strikes"]}     # the robots the first set's guard struck
                legs = [leg for x in r if n == "not shaken" or x["number"] in those for leg in x["legs"]]
                fast = sum(v >= 0.5 for v, _ in legs)
                say(f"{w:6s} {n:20s} set {h}: the guard struck in {len(struck):2d} of {len(r)}; legs {'of all' if n == 'not shaken' else f'of the {len(those)} set {sets[0]} struck'} that reach 0.5 m/s: {fast:3d} of {len(legs):3d}"
                    f" ({100 * fast / max(1, len(legs)):3.0f} %), top in the middle {np.median([v for v, _ in legs]) if legs else 0:.2f} m/s, lean {np.median([q for _, q in legs]) if legs else 0:4.1f} deg;"
                    f" strikes in the legs {sum(x['later'] for x in r):2d}; fell {sum(x['fell'] for x in r):2d}", flush=True)
    if who:
        for x in rows:
            if x["fell"]:
                say(f"   {x['world']} {x['number']} set {x['hold']} {x['name']}: ended after {x['at']:.1f} s, reason {x['reason']}, strikes {x['strikes']} and {x['later']}")
    say(f"   {len(rows)} flights, {time.time() - began:.0f} s", flush=True)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", type=int, nargs="?", default=24)
    ap.add_argument("--world", default="play10,play11")
    ap.add_argument("--sets", default="8,9")
    ap.add_argument("--first", type=int, default=7000)
    ap.add_argument("--who", action="store_true", help="name the robots that fell or stopped")
    args = ap.parse_args()
    measure(args.world.split(","), [int(x) for x in args.sets.split(",")], args.robots, args.first, who=args.who)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
