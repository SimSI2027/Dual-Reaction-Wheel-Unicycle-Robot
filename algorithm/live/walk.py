# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""SIMULATED. The safe zone run (the owner's order F32 and its change, 2027-01-01): the robot walks the edge of its zone by itself.

    LIVE_BATTERY=1 python algorithm/live/walk.py [robots] [--askew 0,2,4,6,8] [--zone 315,45,60,60] [--later] [--show]

The app's steps, by frames it has: turns by 90 deg and drives by distance, each leg to a line of the zone by the robot's own count of its place (note 6),
25 cm inside the zone's sides and 40 cm inside its far side; first a small rectangle, then the full one, the far side last and slowest; then "come home".
--later: a later day, the full rectangle only.

What is true here and what is not. The landing is 3.65 by 1.30 m with cardboard at 65 cm to either side, the stairs 315 cm ahead of home, the wall 50 cm
behind. The robot is set down at the rear centre so many degrees askew. A TOUCH is counted by geometry: the body (5 cm to either side of the wheel: an
assumption, the clean room has no drawing) reaches a cardboard. Whether the robot feels a cardboard at 0.2 m/s is not known; here it does, and the app's rule
follows: it stops, that side is pulled in by 10 cm, it steps inwards and goes on. Two touches on one leg: "I am set down askew" - it comes home, the owner
turns it straight with the arrow keys (5 deg a press, here: until it is within 2.5 deg), Enter, and the walk begins again.
"""
from __future__ import annotations

import math
import multiprocessing
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import bench  # noqa: E402
import build  # noqa: E402
import whole  # noqa: E402
from bench import C, Flight  # noqa: E402

GO, TURN, HOME, LAB, TRUTH, DIAL = 0x65, 0x10, 0x64, 0x67, 0x6A, 0x6C
DRIVES, TURNS = whole.DRIVES, whole.TURNS
NOTE_PLACE = 6
QUARTER = 5.2                      # cm a quarter turn of the drive wheel
INSET, FAR_INSET, SHORT = 25, 40, 40    # cm inside the zone's sides and its far side; the last cm before the far line are driven slowly
WIDER = 60                         # cm the fence's sides are told wider while it walks: its own doubt of the heading (4 deg and more) is what the walk settles
WALK, SLOW = 15, 12                # the sprint's dial, counts a tick: 0.2 and 0.16 m/s
HALF = 5.0                         # cm from the wheel to the body's side: what the fence the owner told (the wheel to 60, the cardboard at 65) leaves it
CARDBOARD, STAIRS, WALL = 65.0, 315.0, 50.0
S = whole.S


def legs(zone: dict, small: bool) -> list[tuple]:
    """(what is said, turn before it in deg, target ahead, target left, the heading it is driven at, the side a "too close" pulls in, slow)"""
    a, left, right = zone["ahead"], zone["left"], zone["right"]
    yl, yr, xf = left - INSET, right - INSET, a - FAR_INSET
    x1 = xf - SHORT
    out = []
    if small:
        # to the right first, and round to the left: a full turn to the left in all, which the full rectangle's full turn to the right takes back
        xs, sl, sr = min(100.0, xf / 3), yl / 2, yr / 2
        out += [("the small rectangle: to the right", -90, 0, -sr, -90, "right", False), ("ahead", 90, xs, -sr, 0, "ahead", False),
                ("to the left", 90, xs, sl, 90, "left", False), ("back", 90, 0, sl, 180, "left", False), ("to the middle", 90, 0, 0, -90, "behind", False),
                ("", 90, None, None, 0, "", False)]
    out += [("the left side", 90, 0, yl, 90, "left", False), ("along the left side", -90, x1, yl, 0, "left", False),
            ("across to the right side", -90, x1, -yr, -90, "right", False), ("back along the right side", -90, 0, -yr, 180, "right", False),
            ("the near side", -90, 0, 0, 90, "behind", False), ("up the middle", -90, x1, 0, 0, "ahead", False),
            ("the far side, slowly", 0, xf, 0, 0, "ahead", True), ("along the far side, to the left", 90, xf, yl, 90, "ahead", True),
            ("along the far side, to the right", 0, xf, -yr, 90, "ahead", True), ("to its middle", 0, xf, 0, 90, "ahead", True),
            ("", -90, None, None, 0, "", False)]
    return out


def tell(f, zone: dict, wider: int = WIDER) -> None:
    """the fence's four sides: the far side as the zone has it, the two sides so much wider (the walk's own: what it settles is how the robot stands)"""
    for which, value in zip((12, 13, 14, 15), (zone["ahead"], zone["behind"], zone["left"] + wider, zone["right"] + wider)):
        for _ in range(60):     # told again until the robot says that it has it (note 35), as the app does. (F32, whole runs: told once, while the robot still came
            f.order(DIAL, which << 8 | int(value) // 5)          # home from its walk, the left side stayed 60 cm wider for the whole day, and a ring went 17 cm beyond it.)
            log = f.run(100)
            took = log[log[:, bench.C["note"]].astype(int) == 35] if len(log) else log
            if f.over or (len(took) and int(took[-1, bench.C["na"]]) == which and int(took[-1, bench.C["nb"]]) == int(value) // 5):
                break


def one(task) -> dict:
    library, world, number, askew, zone0, later, show = task
    me = whole.robot_of(number, 4.0, 1)
    f = Flight(library, world, number)
    f.lib.live_warm.argtypes = [bench.ctypes.c_double] * 5
    f.lib.live_set_down.argtypes = [bench.ctypes.c_double] * 5
    f.lib.live_warm(whole.WARM[0], whole.WARM[1], whole.WARM[2], me["slope"], me["scale"])
    bal = f.balance
    f.run(100)
    zone = dict(zone0)
    tell(f, zone)
    f.lib.live_set_down(0.0, 0.0, askew, bal[0] + 0.2, bal[1] + 0.2)
    f.over = False
    f.run(round(whole.LIES_FIRST / bench.DT))
    f.order(whole.LAW, 1 << 4 | 3); f.run(20)
    f.order(LAB, 0x0100 | 11); f.run(20)
    f.send(whole.KEY_START)
    f.lib.live_hold(0)
    logs = [f.run(1000)]
    return fly(f, logs, zone, later, show, world, number, askew)


def fly(f, logs: list, zone: dict, later: bool, show: int = 0, world: str = "", number: int = 0, askew: float = 0.0) -> dict:
    """the walk itself, on a robot that stands at home with the zone told (whole.py flies it as the first block of flight 14); `zone` is changed where a side comes in"""
    row = {"number": number, "world": world, "askew": askew, "touches": [], "askew_said": 0, "fast": 0.0, "fast_far": 0.0, "far": -9.0, "side": -9.0, "notes": [], "paces": [], "paces_far": []}
    state = {"touch": None, "leg_touches": 0}

    def true() -> tuple[float, float]:
        last = logs[-1][-1]
        return 100 * float(last[C["x"]]), 100 * float(last[C["y"]])

    def run(s: float, watch: str | None = None) -> bool:
        """so long, in steps of 50 ms; True if the body touched a cardboard (or the wall behind) on the way"""
        for _ in range(max(1, round(s / 0.05))):
            got = f.run(10)
            if len(got):                 # (a robot that is over flies no more ticks: an empty log broke the whole day of the robots 7300 and 7400)
                logs.append(got)
            x, y = true()
            row["far"], row["side"] = max(row["far"], x), max(row["side"], abs(y))
            if watch is not None and state["touch"] is None and (abs(y) + HALF >= CARDBOARD or x - HALF <= -WALL):
                state["touch"] = "left" if y > 0 and abs(y) + HALF >= CARDBOARD else "right" if abs(y) + HALF >= CARDBOARD else "behind"
                return True
            if f.over:
                return False
        return False

    def until(flag: int, most: float, watch: str | None = None) -> bool:
        if run(0.4, watch):
            return True
        for _ in range(round(most / 0.1)):
            if f.over or not int(logs[-1][-1, C["flags"]]) & flag:
                break
            if run(0.1, watch):
                return True
            v = abs(float(logs[-1][-1, C["v"]])) * 200 * bench.M
            row["fast"] = max(row["fast"], v)
            if flag == DRIVES and v > 0.03:
                row["paces_far" if watch == "slow" else "paces"].append(v)       # what it rolls at, ten times a second (the wheel's fastest moment is not its pace: it runs ahead to lean the body)
            if watch == "slow":
                row["fast_far"] = max(row["fast_far"], v)
        return run(0.2, watch)

    def place() -> tuple[float, float]:
        run(1.2)                                        # a fresh word of its place: it says it twice a second
        log = np.concatenate(logs[-40:])
        at = np.nonzero(log[:, C["note"]].astype(int) == NOTE_PLACE)[0]
        return (float(log[at[-1], C["na"]]), float(log[at[-1], C["nb"]])) if len(at) else (0.0, 0.0)

    def turn(deg: int) -> None:
        if deg:
            f.order(TURN, S(10 * deg)); until(TURNS, 75)

    def face(heading: float) -> None:
        """as the app's walk does before every move: by what the robot says it faces, a quarter turn if that is more than 45 deg off the leg, and (F32, whole runs: a
        body that a stop had twisted by 10 deg walked its next leg 28 cm to the side, into the cardboard) turns by 15 and by 5 deg until it is within 7"""
        for _ in range(8):
            run(1.2)
            log = np.concatenate(logs[-40:])
            at = np.nonzero(log[:, C["note"]].astype(int) == 7)[0]
            if not len(at) or f.over:
                return
            off = (heading - 0.1 * float(log[at[-1], C["na"]]) + 540) % 360 - 180
            step = 90 if abs(off) > 45 else 15 if abs(off) >= 11 else 5 if abs(off) > 7 else 0
            if not step:
                return
            row["trims"] = row.get("trims", 0) + (step < 90)
            turn(step if off > 0 else -step)

    def go(quarters: int, watch: str | None) -> bool:
        f.order(GO, S(quarters))
        return until(DRIVES, 60, watch)

    def pulled(side: str) -> None:
        zone[side] = max({"ahead": 100, "behind": 20}.get(side, 25), zone[side] - 10)
        row["touches"].append(side)
        tell(f, zone)

    def fenced() -> bool:
        log = np.concatenate(logs[-60:])
        return bool((log[:, C["note"]] == 34).any())

    def walk(target: tuple[float, float], heading: int, side: str, slow: bool) -> str | None:
        """to the leg's end by its own count; None, "askew" after a second touch on this leg, "fence" if the robot's fence ended it"""
        state["leg_touches"] = 0
        for _ in range(6):
            if fenced():
                return "fence"
            px, py = place()
            tx, ty = target(zone)
            h = math.radians(heading)
            along = (tx - px) * math.cos(h) + (ty - py) * math.sin(h)
            beside = -(tx - px) * math.sin(h) + (ty - py) * math.cos(h)
            if abs(beside) > 7:
                way = 90 if beside > 0 else -90
                face(heading + way); go(max(1, round(abs(beside) / QUARTER)), None)
                continue
            q = round(along / QUARTER)
            if q == 0:
                return None
            face(heading)
            if go(max(-40, min(40, q)), "slow" if slow else "walk"):
                # a touch: it stops (a drive of one quarter turn back the other way: the newest order wins), the side is pulled in, it steps inwards
                touched = state["touch"]
                f.order(GO, S(-1 if q > 0 else 1)); until(DRIVES, 10)
                state["touch"] = None
                state["leg_touches"] += 1
                if state["leg_touches"] >= 2:
                    return "askew"
                pulled(touched)
                if touched in ("left", "right"):
                    face(-90 if touched == "left" else 90); go(2, None)
        return None

    def rectangle(small: bool) -> str | None:
        f.order(DIAL, 7 << 8 | WALK); run(0.3)
        for name, before, tx, ty, heading, side, slow in legs(zone, small):
            if f.over:
                return "fell"
            face(heading)
            if fenced():
                return "fence"
            if tx is None:
                continue
            if slow:
                f.order(DIAL, 7 << 8 | SLOW); run(0.3)
            index = name

            def target(z, name=index, small=small):  # the legs' lines move with a side that was pulled in
                for n, _, x, y, *_ in legs(z, small):
                    if n == name:
                        return x, y
                raise KeyError(name)

            t0 = sum(len(q) for q in logs)
            ended = walk(target, heading, side, slow)
            if show > 1:
                log = np.concatenate(logs[-4000:])[-(sum(len(q) for q in logs) - t0):]
                print(f"      {name:34s} {len(log) * bench.DT:5.1f} s, own place {place()}, true ({true()[0]:.0f}, {true()[1]:.0f}), faces {float(log[-1, C['yaw']]):+.1f}, "
                      f"fences {int(((log[:, C['note']] == 34) & (np.roll(log[:, C['note']], 1) != 34)).sum())}, median speed {np.median(np.abs(log[:, C['v']])) * 200 * bench.M:.2f}, "
                      f"fastest {np.abs(log[:, C['v']]).max() * 200 * bench.M:.2f}")
            if ended:
                return ended
        return None

    began = sum(len(x) for x in logs)
    for attempt in range(3):
        before = dict(zone)
        ended = rectangle(not later and attempt == 0)      # (the first day's walk is the small rectangle and the full one in one go)
        if ended == "fence":
            row["fenced"] = row.get("fenced", 0) + 1     # the robot's own fence ended the walk: it comes home by itself, and the zone is not confirmed
            until(DRIVES, 60); run(3.0)
            break
        if ended == "askew":
            # two touches on one leg: not the wall is wrong but the heading. The pull of this walk is taken back; home; the owner turns it straight.
            zone.update(before); tell(f, zone)
            row["askew_said"] += 1
            f.order(DIAL, 7 << 8 | WALK); run(0.3)
            f.order(HOME, 0); until(DRIVES, 60)
            run(2.0)
            yaw = float(logs[-1][-1, C["yaw"]])
            presses = round(yaw / 5.0)                   # he sees it askew and taps the arrow keys: 5 deg a press
            for _ in range(abs(presses)):
                turn(-5 if presses > 0 else 5)
            x, y = true()
            row["off_home"] = max(row.get("off_home", 0.0), math.hypot(x, y))
            if math.hypot(x, y) <= 12:                   # he sees it at home: Enter, "this is home, and straight". Further off he does not say so, and it goes on as it is
                for part in range(3):
                    f.order(TRUTH, part << 14); run(0.1)
            run(2.0)
            continue
        break
    if not row.get("fenced"):
        f.order(DIAL, 7 << 8 | WALK); run(0.3)
        f.order(HOME, 0); until(DRIVES, 60)
        run(3.0)
    log = np.concatenate([x for x in logs if len(x)])
    x, y = true()
    row.update(seconds=(len(log) - began) * bench.DT, fell=bool(f.over), home=math.hypot(x, y), faces=float(log[-1, C["yaw"]]), zone=dict(zone),
               fences=int(((log[:, C["note"]] == 34) & (np.roll(log[:, C["note"]], 1) != 34)).sum()), reason=int(log[-1, C["reason"]]))
    if show:
        print(f"    {world} {number} askew {askew:+.0f}: {row['seconds']:.0f} s, touches {row['touches']}, askew said {row['askew_said']}, fenced {row.get('fenced', 0)}, far {row['far']:.0f} cm, "
              f"side {row['side']:.0f}, fastest {row['fast']:.2f} m/s (far side {row['fast_far']:.2f}), home {row['home']:.0f} cm, fences {row['fences']}, fell {row['fell']}")
    return row


def main() -> None:
    args = sys.argv[1:]
    robots = int(args[0]) if args and args[0].isdigit() else 8
    askews = [float(a) for a in args[args.index("--askew") + 1].split(",")] if "--askew" in args else [0.0, 2.0, 4.0, 6.0, 8.0]
    z = [int(v) for v in args[args.index("--zone") + 1].split(",")] if "--zone" in args else [245, 45, 60, 60]
    zone = dict(zip(("ahead", "behind", "left", "right"), z))
    later, show = "--later" in args, 2 if "--trace" in args else int("--show" in args)
    library = str(build.build("live"))
    print(f"SIMULATED. The safe zone run, set 11: {robots} robots a world and an angle; the zone {z[0]} cm ahead, {z[1]} behind, {z[2]} left, {z[3]} right; "
          f"{'a later day: the full rectangle' if later else 'the first day: a small rectangle, then the full one'}")
    tasks = [(library, world, 7000 + i, a if i % 2 else -a, zone, later, show) for a in askews for world in ("play11", "play10") for i in range(robots)]
    with multiprocessing.Pool() as pool:
        rows = pool.map(one, tasks)
    for a in askews:
        mine = [r for r in rows if abs(r["askew"]) == a]
        print(f"  set down {a:.0f} deg askew: {np.median([r['seconds'] for r in mine]):.0f} s in the middle ({max(r['seconds'] for r in mine):.0f} at most); "
              f"{sum(r['fell'] for r in mine)} of {len(mine)} fell; touches {sum(len(r['touches']) for r in mine)}, \"askew\" said by {sum(r['askew_said'] > 0 for r in mine)}, ended by the fence {sum(r.get('fenced', 0) for r in mine)}; "
              f"furthest ahead {max(r['far'] for r in mine):.0f} cm (the stairs at {STAIRS:.0f}), to a side {max(r['side'] for r in mine):.0f} (cardboard at {CARDBOARD:.0f}, "
              f"the body {HALF:.0f} more); it rolls at {np.median([v for r in mine for v in r['paces']] or [0]):.2f} m/s in the middle, {np.median([v for r in mine for v in r['paces_far']] or [0]):.2f} towards and along the far side "
              f"(the wheel's fastest moment {max(r['fast'] for r in mine):.2f}, at the far side {max(r['fast_far'] for r in mine):.2f}); "
              f"home within {np.median([r['home'] for r in mine]):.0f} cm ({max(r['home'] for r in mine):.0f}); fences {sum(r['fences'] for r in mine)}")
    over = [r for r in rows if r["far"] > STAIRS]
    print(f"  over the far edge: {len(over)} of {len(rows)}")
    sys.exit(1 if over else 0)


if __name__ == "__main__":
    main()
