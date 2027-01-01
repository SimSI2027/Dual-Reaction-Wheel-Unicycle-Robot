# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The endless eight (3.9.0, set 10, CT-69), simulated: how many laps on end, inside the landing.

    LIVE_BATTERY=1 python algorithm/live/eight.py [robots] [--world play11,play10] [--radius 15] [--ahead 8] [--seconds 150] [--limit 0] [--askew 4] [--show]

Each robot is set down at the rear centre, up to --askew deg askew, with a sensor that warms and a scale that is a little off (as whole.py has them), is told
the landing, drives --ahead quarter turns forward, turns --wind deg on the spot to the right (that winds the reaction wheels the way the first circle unwinds
them), and is ordered what the app orders for the figure: the radius, a drive by distance, and three full circles one after the other, left, right, left. From
there the firmware flies it. After --seconds the app says "come home", if the figure has not ended by itself before.

Counted: laps flown on end (the firmware's own count, note 36), how the figure ended (told to stop, its wheels spent, the fence, lost, a fall), the lean it
was told at the end and whether the body said no, the lean it reached, the fastest reaction wheel, where the middle of the purse's swing went, how far the
figure turned round its crossing, how far from the crossing the wheel got, and whether the robot was ever outside the true landing.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]

GO, TURN, HOME, LAB, LIMIT = 0x65, 0x10, 0x64, 0x67, 0x69
NOTE_SPENT, NOTE_FENCE, NOTE_EIGHT = 5, 34, 36


def one(task) -> dict:
    import bench
    import fence
    import whole
    from bench import C, Flight

    library, world, number, radius, ahead, seconds, limit, askew, hold, wind = task
    me = whole.robot_of(number, askew, 1)
    f = Flight(library, world, number)
    f.lib.live_warm.argtypes = [bench.ctypes.c_double] * 5
    f.lib.live_set_down.argtypes = [bench.ctypes.c_double] * 5
    f.lib.turn_eight_seen.argtypes = [bench.ctypes.POINTER(bench.ctypes.c_float)]
    f.lib.live_warm(whole.WARM[0], whole.WARM[1], whole.WARM[2], me["slope"], me["scale"])
    bal = f.balance
    f.run(100)
    fence.tell(f)
    f.lib.live_set_down(0.0, 0.0, me["askew"][0], bal[0] + 0.2, bal[1] + 0.2)
    f.over = False
    f.run(round(whole.LIES_FIRST / bench.DT))
    f.order(whole.LAW, 2 << 4 | 3); f.run(20)
    f.order(LAB, 0x0100 | hold); f.run(20)
    f.send(whole.KEY_START)
    f.lib.live_hold(0)
    logs = [f.run(1000)]

    def run(s: float) -> None:
        logs.append(f.run(round(s / bench.DT)))

    def until(flag: int, most: float) -> None:
        run(0.4)
        for _ in range(round(most / 0.1)):
            if f.over or not int(logs[-1][-1, C["flags"]]) & flag:
                break
            run(0.1)
        run(0.2)

    s16 = whole.S
    f.order(GO, s16(ahead)); until(16384, 20); run(1.0)
    f.order(TURN, s16(-10 * wind)); until(32, 20); run(1.5)
    if limit:
        f.order(LIMIT, 0x0200 | limit); run(0.4)
    f.order(LAB, 0x0200 | radius); run(0.4)
    begun = sum(len(x) for x in logs)
    f.order(GO, s16(40)); run(0.1)
    for k in range(3):
        f.order(TURN, s16(3600 if k % 2 == 0 else -3600)); run(0.1)
    seen = (bench.ctypes.c_float * 6)()
    told, ended = 0.0, "told to stop"
    laps = lean = no = 0
    while not f.over:
        run(0.1)
        f.lib.turn_eight_seen(seen)
        if int(seen[3]) >= laps and seen[4] > 0:
            laps, lean, no = int(seen[3]), float(seen[2]), int(seen[5])
        flags = int(logs[-1][-1, C["flags"]])
        told += 0.1
        if told >= seconds:
            break
        if told > 6.0 and not flags & 32 and abs(float(logs[-1][-1, C["v"]])) < 1.0:
            ended = "ended by itself"
            break
    figure = np.concatenate(logs)[begun:]
    if not f.over:
        f.order(HOME, 0); until(16384 | 32, 40); run(2.0)
    log = np.concatenate(logs)
    notes = figure[:, C["note"]].astype(int)
    if f.over:
        ended = f"fell or was stopped (reason {int(log[-1, C['reason']])})"
    elif (notes == NOTE_SPENT).any() and ended != "told to stop" and not (notes[: int(np.argmax(notes == NOTE_SPENT))] == NOTE_FENCE).any():
        ended = "its wheels spent"       # (the fence may speak after that, as the figure's last arc rolls out: that is not what ended it)
    elif (notes == NOTE_FENCE).any():
        ended = "the fence"
    x, y = log[:, C["x"]], log[:, C["y"]]
    ab = figure[:, C["a"]] + figure[:, C["b"]]
    wheel = np.abs(figure[:, [C["a"], C["b"]]]).max() if len(figure) else 0.0
    roll = np.abs(figure[:, C["roll"]])
    fx, fy = figure[:, C["x"]], figure[:, C["y"]]
    rolling = np.abs(figure[:, C["v"]]) > 8.0
    return {"world": world, "number": number, "laps": laps, "ended": ended, "seconds": len(figure) * bench.DT, "lean": lean, "no": no,
            "leant": float(np.percentile(roll[rolling], 90)) if rolling.any() else 0.0, "wheel": float(wheel),
            "purse": (float(ab.min()), float(ab.max())) if len(ab) else (0.0, 0.0),
            "turned": float(figure[-1, C["yaw"]] - figure[0, C["yaw"]]) if len(figure) else 0.0,
            "wide": 100.0 * float(max(fx.max() - fx.min(), fy.max() - fy.min())) if len(figure) else 0.0,
            "over": 100.0 * float(fence.beyond(x, y, me["askew"][0]).max()), "fell": bool(f.over), "askew": me["askew"][0]}


def measure(worlds, robots, radius=15, ahead=6, seconds=150.0, limit=0, askew=4.0, hold=10, first=7000, say=print, show=False, wind=180) -> list[dict]:
    import build
    from workers import Pool

    library = str(build.build("live"))
    with Pool() as pool:
        rows = pool.map(one, [(library, w, first + i, radius, ahead, seconds, limit, askew, hold, wind) for w in worlds for i in range(robots)], chunksize=1)
    say(f"SIMULATED. The endless eight, set {hold}: radius {radius} cm, begun {ahead * 5.2:.0f} cm ahead of home after a turn of {wind} deg to the right on the spot, {seconds:.0f} s at most"
        + (f", in a limit run that tells {limit} deg" if limit else "") + f"; {robots} robots a world ({', '.join(worlds)}), set down up to {askew:g} deg askew")
    for w in worlds:
        part = [r for r in rows if r["world"] == w]
        laps = sorted(r["laps"] for r in part)
        why: dict[str, int] = {}
        for r in part:
            why[r["ended"]] = why.get(r["ended"], 0) + 1
        say(f"  {w}: laps on end: median {laps[len(laps) // 2]}, the least {laps[0]}, in 9 of 10 at least {laps[max(0, math.ceil(0.1 * len(laps)) - 1) if len(laps) >= 10 else 0]}; "
            f"20 laps or more: {sum(n >= 20 for n in laps)} of {len(laps)}; 10 or more: {sum(n >= 10 for n in laps)}")
        say("      ended: " + ", ".join(f"{k} {v}" for k, v in sorted(why.items())) + f"; falls {sum(r['fell'] for r in part)}; outside the true landing {sum(r['over'] > 0 for r in part)}"
            f" (nearest to an edge: {-max(r['over'] for r in part):.0f} cm inside)")
        say(f"      lean told at the end: median {np.median([r['lean'] for r in part]):.1f} deg (the body said no in {sum(r['no'] for r in part)}); leant (9 in 10 of the time rolling below): "
            f"median {np.median([r['leant'] for r in part]):.1f} deg; fastest wheel: median {np.median([r['wheel'] for r in part]):.0f}, most {max(r['wheel'] for r in part):.0f}; "
            f"the figure's width: median {np.median([r['wide'] for r in part]):.0f} cm, most {max(r['wide'] for r in part):.0f}")
        if show:
            for r in part:
                say(f"        robot {r['number']} (askew {r['askew']:+.0f}): {r['laps']:2d} laps in {r['seconds']:5.1f} s, {r['ended']}; lean told {r['lean']:.1f}{' (no)' if r['no'] else ''}, leant {r['leant']:.1f}, "
                    f"wheel {r['wheel']:.0f}, A + B {r['purse'][0]:+.0f} to {r['purse'][1]:+.0f}, turned {r['turned']:+.0f} deg, {r['wide']:.0f} cm wide, {-r['over']:.0f} cm inside")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("robots", nargs="?", type=int, default=16)
    ap.add_argument("--world", default="play11,play10")
    ap.add_argument("--radius", type=int, default=15)
    ap.add_argument("--ahead", type=int, default=6)
    ap.add_argument("--wind", type=int, default=180, help="deg turned to the right on the spot before the figure: it winds the reaction wheels")
    ap.add_argument("--seconds", type=float, default=150.0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--askew", type=float, default=4.0)
    ap.add_argument("--set", type=int, default=10, dest="hold")
    ap.add_argument("--show", action="store_true")
    args = ap.parse_args()
    measure(args.world.split(","), args.robots, args.radius, args.ahead, args.seconds, args.limit, args.askew, args.hold, show=args.show, wind=args.wind)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
