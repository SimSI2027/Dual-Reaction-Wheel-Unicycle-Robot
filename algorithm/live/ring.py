# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The ring of 3.9.1 (set 11, CT-73) on simulated robots: rounds on end, how round, where, what a round costs. Nothing here talks to a robot.

    python algorithm/live/ring.py 16                          # 45 cm at 0.5 m/s, 16 robots in each world, 60 s of the ring
    python algorithm/live/ring.py 32 --radius 15 --speed 45   # 15 cm, told 0.6 m/s (the dial DIAL_SPRINT, counts a tick)
    python algorithm/live/ring.py 16 --ladder                 # every radius of the owner's list at 0.5 and at 0.6 m/s

The owner, F32: "THE RING, one path without a stop: rounds on a large circle, then a change of direction through its middle (an S of two half circles), rounds the
other way, and so on. Radii 45 or what the map allows, 40, 35, 30, 25, 20, 15 cm; at 0.5, then 0.6 m/s. ... First master the large circle: round within 3 cm,
5 rounds on end, in 9 of 10 simulated robots. Then smaller."

How it is flown here, as the app flies it: the landing is told (fence.py: 3.15 m ahead, 0.45 behind, 0.60 to either side of the rear centre); the robot is set
down up to 4 deg askew; it turns to the right on the spot, drives one radius, turns back, drives `--ahead` quarter turns of the wheel ahead and stands; then the
drive of 40 quarter turns and three full circles to the left, 0.1 s apart. The ring's centre is then within 2 cm of the middle line (the step to the side is whole
quarter turns of the wheel, driven at 0.2 m/s), 30 cm ahead of where that drive began. x and y are the floor's own (the robot is set down askew in them).
After `--seconds` it is called home.

What is measured, on the wheel's TRUE path (the firmware counts its own): a round is the path over the 360 deg of true heading before each of the robot's notes
40; its own best circle of the told radius is laid through it, and the round is "round within" the most the path is off that circle. "In its place": how far
those circles' centres lie from the first round's. Rounds on end: the most rounds one after the other that are each round within 3 cm, S changes between them
allowed (an S is no round). A robot that fell, was ended by the fence or by its wheels has what it flew until then.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]

GO, TURN, HOME, LAB, DIAL = 0x65, 0x10, 0x64, 0x67, 0x6C
NOTE_SPENT, NOTE_FENCE, NOTE_RING, NOTE_RING_ROUND = 5, 34, 40, 41
RADII = (45, 40, 35, 30, 25, 20, 15)
ROUND_WITHIN = 0.03
WOUND_AHEAD = 10               # quarter turns further ahead (52 cm) that a ring with its wheels wound begins: its circle lies towards home from there


def circle_of(x: np.ndarray, y: np.ndarray, radius: float) -> tuple[float, float, float]:
    """The centre of the circle of this radius that fits the path best (a few Gauss-Newton steps from the path's middle), and the most the path is off it, m."""
    cx, cy = float(x.mean()), float(y.mean())
    for _ in range(12):
        dx, dy = x - cx, y - cy
        far = np.hypot(dx, dy) + 1e-9
        off = far - radius
        jx, jy = -dx / far, -dy / far
        a = np.array([[float(jx @ jx), float(jx @ jy)], [float(jx @ jy), float(jy @ jy)]]) + 1e-9 * np.eye(2)
        step = np.linalg.solve(a, -np.array([float(jx @ off), float(jy @ off)]))
        cx, cy = cx + float(step[0]), cy + float(step[1])
    return cx, cy, float(np.abs(np.hypot(x - cx, y - cy) - radius).max())


def one(task) -> dict:
    import bench
    import fence
    import whole
    from bench import C, Flight

    library, world, number, radius, ahead, seconds, speed, askew, hold, fenced, way = task
    me = whole.robot_of(number, askew, 1)
    f = Flight(library, world, number)
    f.lib.live_warm.argtypes = [bench.ctypes.c_double] * 5
    f.lib.live_set_down.argtypes = [bench.ctypes.c_double] * 5
    f.lib.live_warm(whole.WARM[0], whole.WARM[1], whole.WARM[2], me["slope"], me["scale"])
    bal = f.balance
    f.run(100)
    if fenced:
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
    side = round(radius / 5.2)
    if os.environ.get("LIVE_RING_NO_STEP"):      # the attack: the ring asked from the middle line, without its step to the side: its disc reaches two radii to one side
        side = 0
    f.order(DIAL, 0x0700 | 15); run(0.3)                             # the step to the side at 0.2 m/s, as the app drives it (at the sprint's speed it overshot by 3 cm, to the fence's margin)
    wound = radius < 30 and not os.environ.get("LIVE_RING_NOT_WOUND")
    # A ring with no S (below 30 cm) begins with its wheels wound: one radius to the side it WILL turn to, further ahead, and half round on the spot against its
    # way; it then faces home, and its circle lies towards home with its centre on the middle line (F28's finding for a full circle, flown on flights 12 and 13).
    step = -1 if wound else 1
    f.order(TURN, s16(-900 * way * step)); until(32, 75); run(0.5)   # one radius to the side it will not turn to: the centre comes to lie on the middle line
    if side:
        f.order(GO, s16(side)); until(16384, 20); run(0.5)
    f.order(TURN, s16(900 * way * step)); until(32, 75); run(0.5)
    if ahead:
        f.order(GO, s16(ahead + (WOUND_AHEAD if wound else 0))); until(16384, 20); run(1.0)
    if wound:
        f.order(TURN, s16(-1800 * way)); until(32, 75)
    f.order(LAB, 0x0200 | radius); run(0.3)
    f.order(DIAL, 0x0700 | (speed or 38)); run(0.3)
    begun = sum(len(x) for x in logs)
    f.order(GO, s16(40)); run(0.1)
    for _ in range(3):
        f.order(TURN, s16(3600 * way)); run(0.1)
    told, ended = 0.0, "told to stop"
    while not f.over:
        run(0.1)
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
    elif ended != "told to stop" and (notes == NOTE_SPENT).any() and not (notes[: int(np.argmax(notes == NOTE_SPENT))] == NOTE_FENCE).any():
        ended = "its wheels spent"
    elif (notes == NOTE_FENCE).any():
        ended = "the fence"
    x, y, yaw = figure[:, C["x"]], figure[:, C["y"]], figure[:, C["yaw"]]
    if os.environ.get("LIVE_NOTES"):              # the figure's notes, for a look at one robot
        for i in np.nonzero((notes != 0) & ~np.isin(notes, (6, 7, 8, 9, 11, 14, 24, 29)))[0]:
            print(f"  {world} {number}: {i * bench.DT:6.1f} s note {notes[i]:2d} ({figure[i, C['na']]:.0f}, {figure[i, C['nb']]:.0f}) at {100 * x[i]:.0f}, {100 * y[i]:.0f} cm, facing {yaw[i]:.0f} deg")
    rounds = []                                   # (tick, the way, within m, centre x, centre y, what it took, its own count of "off", lean)
    at = np.nonzero(notes == NOTE_RING)[0]
    for i in at:
        back = np.nonzero(np.abs(yaw[: i + 1] - yaw[i]) >= 360.0)[0]
        if not len(back):
            # The first round: the firmware counts it round its centre from where the lean began, and the body has then turned 330 deg or so, not 360.
            # (Until F32's last night this round was not counted at all: every ring had one round less here than it flew.)
            back = np.nonzero(np.abs(yaw[: i + 1] - yaw[i]) >= 315.0)[0]
        if not len(back):
            continue
        j = int(back[-1])
        cx, cy, within = circle_of(x[j : i + 1], y[j : i + 1], radius / 100.0)
        own = np.nonzero(notes[i : i + 40] == NOTE_RING_ROUND)[0]
        k = i + int(own[0]) if len(own) else i
        rounds.append((int(i), 1 if figure[i, C["na"]] > 0 else -1, within, cx, cy, 0.1 * float(figure[i, C["nb"]]), float(figure[k, C["na"]]) if len(own) else -1.0,
                       0.1 * float(figure[k, C["nb"]]) if len(own) else -1.0))
    best = run_now = 0
    for r in rounds:
        run_now = run_now + 1 if r[2] <= ROUND_WITHIN else 0
        best = max(best, run_now)
    ab = figure[:, C["a"]] + figure[:, C["b"]]
    rolling = np.abs(figure[:, C["v"]]) > 8.0
    moved = max((math.hypot(r[3] - rounds[0][3], r[4] - rounds[0][4]) for r in rounds), default=0.0)
    apart = figure[:, C["a"]] - figure[:, C["b"]]
    arcs = np.nonzero(figure[:, C["flags"]].astype(int) & 32)[0]       # while it turns: the ring, from its first tick to where it left
    first, last = (int(arcs[0]), int(arcs[-1])) if len(arcs) else (0, 0)
    # A change of direction: the body's turning changes its sign (the S's first half goes the same way round, its second half the other way). Counted from the
    # heading itself, half a second at a time. (Until F32's last night the changes were counted between the whole rounds the robot tells, note 40: a stretch
    # to the right is seldom a whole round, so nearly every change was missed, and the log said that the robot never changed its direction.)
    rate = (yaw[first + 100 : last + 1 : 20] - yaw[first : last + 1 - 100 : 20]) / (100 * bench.DT) if last - first > 200 else np.zeros(0)
    way_now = np.sign(rate[np.abs(rate) > 15.0])
    changes = int((way_now[1:] != way_now[:-1]).sum())
    step = np.diff(yaw[first : last + 1]) if last > first else np.zeros(0)
    turned = (float(step[step > 0].sum()) / 360.0, float(-step[step < 0].sum()) / 360.0)      # rounds' worth of turning to the left and to the right
    return {"world": world, "number": number, "ended": ended, "seconds": len(figure) * bench.DT, "rounds": len(rounds), "on_end": best,
            "within": sorted(r[2] for r in rounds), "moved": moved, "changes": changes, "turned": turned,
            "left": [r[5] for r in rounds if r[1] > 0], "right": [r[5] for r in rounds if r[1] < 0],
            "n_left": sum(1 for r in rounds if r[1] > 0), "n_right": sum(1 for r in rounds if r[1] < 0),
            "leant": float(np.percentile(np.abs(figure[:, C["roll"]])[rolling], 90)) if rolling.any() else 0.0,
            "fast": float(np.percentile(np.abs(figure[:, C["v"]])[rolling], 50)) * 0.0133 if rolling.any() else 0.0,
            "wheel": float(np.abs(figure[:, [C["a"], C["b"]]]).max()) if len(figure) else 0.0,
            "purse": (float(ab.min()), float(ab.max())) if len(ab) else (0.0, 0.0),
            "wheels": (float(ab[first]), float(ab[last]), float(apart[first]), float(apart[last]), float(abs(yaw[last] - yaw[first]))) if len(ab) else (0.0,) * 5,
            "over": 100.0 * float(fence.beyond(log[:, C["x"]], log[:, C["y"]], 0.0).max()), "fell": bool(f.over), "askew": me["askew"][0],
            "each": [(r[1], round(100 * r[2], 1), round(r[5]), r[6]) for r in rounds]}


def measure(worlds, robots, radius=45, ahead=10, seconds=60.0, speed=0, askew=4.0, hold=11, first=7000, say=print, show=False, fenced=True, way=1, name="live", defines=()) -> list[dict]:
    import build
    from workers import Pool

    library = str(build.build(name, *defines))
    with Pool() as pool:
        rows = pool.map(one, [(library, w, first + i, radius, ahead, seconds, speed, askew, hold, fenced, way) for w in worlds for i in range(robots)], chunksize=1)
    say(f"SIMULATED. The ring, set {hold}: radius {radius} cm, told {'0.5 m/s' if not speed else f'{speed} counts a tick ({0.0133 * speed:.2f} m/s)'}, its centre on the middle line "
        f"{ahead * 5.2 + 30:.0f} cm ahead of home, {seconds:.0f} s; {robots} robots a world ({', '.join(worlds)}), set down up to {askew:g} deg askew{'' if fenced else ', no landing told'}")
    for w in worlds:
        part = [r for r in rows if r["world"] == w]
        n = len(part)
        on_end = sorted(r["on_end"] for r in part)
        tenth = on_end[max(0, math.ceil(0.1 * n) - 1) if n >= 10 else 0]
        why: dict[str, int] = {}
        for r in part:
            why[r["ended"]] = why.get(r["ended"], 0) + 1
        within = sorted(v for r in part for v in r["within"])
        say(f"  {w}: rounds on end within 3 cm: median {on_end[n // 2]}, the least {on_end[0]}, in 9 of 10 at least {tenth}; 5 or more: {sum(v >= 5 for v in on_end)} of {n}; "
            f"rounds flown: median {sorted(r['rounds'] for r in part)[n // 2]}")
        if within:
            say(f"      a round is round within: median {100 * within[len(within) // 2]:.1f} cm, 9 in 10 within {100 * within[min(len(within) - 1, int(0.9 * len(within)))]:.1f}, the worst {100 * within[-1]:.1f}; "
                f"the centre moved at most: median {100 * float(np.median([r['moved'] for r in part])):.1f} cm, the worst robot {100 * max(r['moved'] for r in part):.1f}")
        left = [v for r in part for v in r["left"]]
        right = [v for r in part for v in r["right"]]
        say(f"      a round takes of A + B: to the left {np.median(left) if left else 0:+.0f}, to the right {np.median(right) if right else 0:+.0f} (medians); whole rounds told to the left {sum(r['n_left'] for r in part)}, "
            f"to the right {sum(r['n_right'] for r in part)}")
        say(f"      changes of direction: median {sorted(r['changes'] for r in part)[n // 2]}, the least {min(r['changes'] for r in part)}; it turned (medians) "
            f"{np.median([r['turned'][0] for r in part]):.1f} rounds' worth to the left and {np.median([r['turned'][1] for r in part]):.1f} to the right")
        say("      ended: " + ", ".join(f"{k} {v}" for k, v in sorted(why.items())) + f"; falls {sum(r['fell'] for r in part)}; outside the true landing {sum(r['over'] > 0 for r in part)}"
            f" (nearest to an edge: {-max(r['over'] for r in part):.0f} cm inside)")
        mid = [float(np.median([r["wheels"][k] for r in part])) for k in range(5)]
        say(f"      its wheels (medians): A + B {mid[0]:+.0f} as it begins, {mid[1]:+.0f} where it leaves; A - B {mid[2]:+.0f}, {mid[3]:+.0f}; it turned {mid[4]:.0f} deg")
        say(f"      leant (9 in 10 of the time below): median {np.median([r['leant'] for r in part]):.1f} deg; rolled at: median {np.median([r['fast'] for r in part]):.2f} m/s; "
            f"fastest reaction wheel: median {np.median([r['wheel'] for r in part]):.0f}, most {max(r['wheel'] for r in part):.0f}")
        if show:
            for r in part:
                say(f"        robot {r['number']} (askew {r['askew']:+.0f}): {r['rounds']:2d} rounds ({r['n_left']} left, {r['n_right']} right), {r['on_end']} on end, in {r['seconds']:5.1f} s, {r['ended']}; "
                    f"leant {r['leant']:.1f}, {r['fast']:.2f} m/s, wheel {r['wheel']:.0f}, A + B {r['purse'][0]:+.0f} to {r['purse'][1]:+.0f}, centre moved {100 * r['moved']:.1f} cm, {-r['over']:.0f} cm inside")
                say("            " + " ".join(f"{'L' if e[0] > 0 else 'R'}{e[1]:.1f}/{e[2]:+d}/{e[3]:.0f}" for e in r["each"][:40]))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("robots", nargs="?", type=int, default=16)
    ap.add_argument("--world", default="play11,play10")
    ap.add_argument("--radius", type=int, default=45)
    ap.add_argument("--ahead", type=int, default=10, help="quarter turns of the wheel driven ahead before the ring's drive (5.2 cm each)")
    ap.add_argument("--speed", type=int, default=0, help="counts a tick told by the dial DIAL_SPRINT (38: 0.5 m/s, 45: 0.6); 0: as built")
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--askew", type=float, default=4.0)
    ap.add_argument("--set", type=int, default=11, dest="hold")
    ap.add_argument("--right", action="store_true", help="it begins to the right")
    ap.add_argument("--no-fence", action="store_true")
    ap.add_argument("--ladder", action="store_true", help="every radius of the owner's list, at 0.5 and at 0.6 m/s")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--name", default="live")
    ap.add_argument("--define", action="append", default=[])
    ap.add_argument("--first", type=int, default=7000, help="the first robot's number: others than those the numbers were chosen on (7000 to 7015) judge them fairly")
    args = ap.parse_args()
    worlds = args.world.split(",")
    if args.ladder:
        for speed in (0, 45):
            for radius in RADII:
                measure(worlds, args.robots, radius, args.ahead, args.seconds, speed, args.askew, args.hold, fenced=not args.no_fence, way=-1 if args.right else 1)
        return 0
    measure(worlds, args.robots, args.radius, args.ahead, args.seconds, args.speed, args.askew, args.hold, first=args.first, show=args.show, fenced=not args.no_fence,
            way=-1 if args.right else 1, name=args.name, defines=tuple(args.define))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
