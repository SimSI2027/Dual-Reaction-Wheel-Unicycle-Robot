# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Whole runs (3.9.0, F30): twelve minutes on end, one after the other, as a flight day has them. SIMULATED; nothing here talks to a robot.

    LIVE_BATTERY=1 python algorithm/live/whole.py [robots] [--world play11,play10] [--sets 9,10] [--runs 2] [--askew 4] [--day old|14] [--seconds 720]

F29 flew every block of flight 13 from a fresh start and so missed the fence: its doubt grows with the time and with the turning, and after some minutes it ended
straight drives in the middle of the landing (FLOWN: 31 times, never rightly). Here a robot is switched on, lies for three and a half minutes, is stood up at the rear
centre and flies a whole run of blocks, each ending with "come home" and a stand; then it is stopped, lies for a minute and a half, is set down again and flies the
next. What a whole run has and a block does not:

- the sensor warms (live.c, live_warm: as flown on flight 13, 3 deg in the first 377 s, 1.4 back in 95 s of lying), and the gyro's zero about the vertical goes with
  it by 0.022 to 0.048 deg/s a degree (the three readings of flight 13), another value for each robot;
- the gyro's scale is off by up to 0.3 per cent, as a calibration leaves it (flight 7);
- the hands set the robot down askew, by up to --askew deg at every start, another way for each robot and run;
- the heading it believes is held against the one it has: the fence is judged against the TRUE landing, where the simulated wheel really stands.

For each set and run: how often the fence spoke, how often falsely (the wheel stood more than 25 cm inside the true landing, and a stop from there would have kept
it inside), how many robots were outside the true landing at any time and by how much, how far off the heading was at the end, falls, and the blocks flown.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import bench
import fence
from bench import C, Flight

GO, TURN, HOME, LAB, LIMIT, DIAL, LAW = 0x65, 0x10, 0x64, 0x67, 0x69, 0x6C, 0x63
NOTE_EIGHT = 36
S = lambda v: v & 0xFFFF
TURNS, DRIVES = 32, 16384
KEY_START, KEY_STOP = bytes([0x79, 0x62, 1, 0x0A, 0x0D]), bytes([0x79, 0x62, 2, 0x0A, 0x0D])
LIES_FIRST, LIES = 210.0, 95.0            # s lying before the first start (flown: 220 s) and between two runs (flown: 95 s)
WARM = (5.0, 1.5, 250.0)                  # deg C above switch-on it goes to while it runs and while it lies, and in how many s

# The blocks of a day as it was flown until flight 13: what 3.8.0's robot was asked in its long runs (the kinds of steps are day13.py's)
OUT_AND_BACK = [("roll", 28, 1.6), ("rolled", 8), ("roll", -28, 1.6), ("rolled", 8)]
SLALOM = [("radius", 20), ("roll", 22, 0.6), ("arc", 45, 0.2), ("arc", -90, 0.2), ("arc", 90, 0.2), ("arc", -45), ("rolled", 20)]
CIRCLE_AT = [("way", 16), ("radius", 20), ("roll", 6, 0.3), ("arc", 360), ("rolled", 30)]
OLD_DAY = {
    "stand": (1, 3, [("stand", 10)]),
    "out and back": (1, 3, OUT_AND_BACK),
    "the slalom": (2, 3, SLALOM),
    "a circle to the left, 83 cm ahead": (1, 3, CIRCLE_AT),
    "a circle to the right, 83 cm ahead": (1, 3, [(s[0], -s[1], *s[2:]) if s[0] == "arc" else s for s in CIRCLE_AT]),
    "spins on the spot": (2, 1, [("turn", 360), ("turn", -360)]),
    "the long leg": (1, 3, [("roll", 40, 2.6), ("rolled", 10), ("roll", -40, 2.6), ("rolled", 10)]),
    "ten circles on end": (1, 3, [("way", 16), ("radius", 20), ("roll", 40, 2.6), *[("arc", 360, 0.2)] * 9, ("arc", 360), ("rolled", 240)]),
}
DAYS = {"old": (OLD_DAY, [list(OLD_DAY)] * 3)}
WORD = os.environ.get("LIVE_WORD") == "1"  # flight 14 (F32): the owner says "home, and straight" at the question when it is (command 6A); off: he never presses a key


def day(name: str):
    if name not in DAYS:
        import flight14
        import flight14m
        DAYS["14"] = (flight14.BLOCKS, flight14.RUNS)
        DAYS["14m"] = (flight14m.BLOCKS, flight14m.RUNS)
    return DAYS[name]


def robot_of(number: int, askew: float, runs: int) -> dict:
    """What a whole run adds to a simulated robot: its sensor's slope, its scale, and how the hands set it down each time."""
    rng = np.random.default_rng(90_000 + number)
    hands = [float(a) for a in rng.uniform(-askew, askew, runs)]
    hands[0] = askew if number % 2 else -askew          # the worst the hands do, in the first run: the full angle, left for one robot and right for the next
    return {"slope": float(rng.uniform(0.022, 0.048)), "scale": float(rng.uniform(-0.003, 0.003)), "askew": hands}


def one(task) -> list[dict]:
    library, world, number, hold, which, runs, askew, seconds, only = task
    blocks, order = day(which)
    if only:
        order = [[n for o in only for n in blocks if o in n]]      # in the order asked for
    me = robot_of(number, askew, runs)
    f = Flight(library, world, number)
    f.lib.live_warm.argtypes = [bench.ctypes.c_double] * 5
    f.lib.live_set_down.argtypes = [bench.ctypes.c_double] * 5
    f.lib.sim_heading.restype = bench.ctypes.c_double
    f.lib.live_warm(WARM[0], WARM[1], WARM[2], me["slope"], me["scale"])
    bal = f.balance
    f.run(100)
    fence.tell(f)
    out = []
    for r in range(runs):
        # lying (held still, the motors off: the firmware finds its gyro's zero), then stood up at the rear centre, so many deg askew
        f.lib.live_set_down(0.0, 0.0, me["askew"][r], bal[0] + 0.2, bal[1] + 0.2)
        f.over = False
        f.run(round((LIES_FIRST if r == 0 else LIES) / bench.DT))
        f.order(LAW, 1 << 4 | 3); f.run(20)
        f.order(LAB, 0x0100 | hold); f.run(20)
        f.send(KEY_START)
        f.lib.live_hold(0)
        logs = [f.run(600)]
        believed0, true0 = f.lib.sim_heading(), float(logs[0][-1, C["yaw"]])
        row = {"world": world, "hold": hold, "run": r, "number": number, "fences": 0, "false": 0, "over": -9.0, "fell": 0, "restarts": 0, "restarted": [], "blocks": 0, "stops": 0, "askew": me["askew"][r], "why": [], "eights": 0, "flown": [],
               "rings": [], "left_out": 0, "words": 0, "knocks": 0, "walk": None, "asks": [], "sidesteps": 0}
        zone = {"ahead": 245, "behind": 45, "left": 60, "right": 60}      # flight 14 (F32): what its blocks need of the landing (the app's PathBox); the walk may pull a side in

        def run(s: float) -> None:
            got = f.run(round(s / bench.DT))
            if len(got):                 # (a robot that is over flies no more ticks; an empty log broke the day of robots that were stopped inside a ring's entry)
                logs.append(got)  # noqa: B023

        def until(flag: int, most: float) -> None:
            run(0.4)
            for _ in range(round(most / 0.1)):
                if f.over or not int(logs[-1][-1, C["flags"]]) & flag:  # noqa: B023
                    break
                run(0.1)
            run(0.2)

        def stood_up() -> None:
            """after a fall or a stop of the robot: the owner stands it up at the start, and the run goes on at its next block"""
            f.lib.live_set_down(0.0, 0.0, me["askew"][r], bal[0] + 0.2, bal[1] + 0.2)  # noqa: B023
            f.over = False
            f.run(round(20.0 / bench.DT))
            f.send(KEY_START)
            f.lib.live_hold(0)
            logs.append(f.run(600))  # noqa: B023

        k, flown, marks, sent = 0, 0.0, [], []

        def spy(code: int, arg: int) -> None:
            if f.over:                   # (nothing is told to a robot that lies: its program takes no frame, and the day of a robot stopped in its walk broke here)
                return
            sent.append(sum(len(q) for q in logs))  # noqa: B023
            Flight.order(f, code, arg)

        f.order = spy
        laws = None
        def asked() -> None:
            """"Am I home and straight?" (flight 14, F32). The owner's word, if `word` is on. He has no mark on the floor and judges by eye: he taps the left and
            right arrows (5 deg each) until it faces within 2.5 deg of the landing's own direction, the up and down arrows (a quarter turn of the wheel each) while it
            stands more than 5 cm ahead of or behind home (and first, if it stands more than 8 cm to the side, a quarter turn, steps and a quarter turn back), and presses Enter ("true": 6A with 0, 0, 0) if it then stands within 10 cm of home: so his word is itself off
            by up to 10 cm and 2.5 deg. Otherwise, and with `word` off, nothing is told."""
            nonlocal laws
            if not WORD or f.over:
                return

            def yaw() -> float:
                return (float(logs[-1][-1, C["yaw"]]) + 180.0) % 360.0 - 180.0  # noqa: B023

            came = (round(100 * float(logs[-1][-1, C["x"]])), round(100 * float(logs[-1][-1, C["y"]])), round(yaw()))  # noqa: B023
            for _ in range(12):                  # straight first: what he sees best, and a step to the side of a body that stands askew goes askew
                if abs(yaw()) <= 2.5:
                    break
                f.order(TURN, S(-50 if yaw() > 0 else 50)); until(TURNS, 40)
            side = float(logs[-1][-1, C["y"]])  # noqa: B023
            if abs(side) > 0.08:                 # more than a hand's width to the side: a quarter turn (an up or down arrow with a left or right one), steps, a quarter turn back
                way = 1 if side < 0 else -1
                f.order(TURN, S(900 * way)); until(TURNS, 75)
                f.order(GO, S(min(12, round(abs(side) / 0.052)))); until(DRIVES, 12)
                f.order(TURN, S(-900 * way)); until(TURNS, 75)
                row["sidesteps"] += 1  # noqa: B023
            for _ in range(4):
                ahead = float(logs[-1][-1, C["x"]])  # noqa: B023
                if abs(ahead) <= 0.05:
                    break
                f.order(GO, S(-1 if ahead > 0 else 1)); until(DRIVES, 6)
            for _ in range(3):                   # ... and straight once more, if his steps turned it
                if abs(yaw()) <= 2.5:
                    break
                f.order(TURN, S(-50 if yaw() > 0 else 50)); until(TURNS, 40)
            last = logs[-1][-1]  # noqa: B023
            row["asks"].append((round(sum(len(q) for q in logs) * bench.DT), round(100 * float(last[C["x"]])), round(100 * float(last[C["y"]])), round(float(last[C["yaw"]]))))  # noqa: B023
            if f.over:
                return
            if math.hypot(float(last[C["x"]]), float(last[C["y"]])) > 0.10 or abs(yaw()) > 5.0:
                # The keys did not bring it home and straight (its fence refused a step, or it is turned too far): he does not say that it is. He stops it
                # (Space), carries it to the rear centre and stands it up; the run goes on at the next block. (Until F32's last night he said "home and
                # straight" to a robot that stood within 10 cm however it faced: one that came out of a ring 23 deg askew and 30 cm beside home was told so block
                # after block, 15 deg a word, until it believed itself straight while it faced 80 deg to the side.)
                row["restarts"] += 1  # noqa: B023
                row["restarted"].append((name, *came, round(100 * float(last[C["x"]])), round(100 * float(last[C["y"]])), round(yaw())))  # noqa: B023
                f.send(KEY_STOP); run(1.0)
                f.over = False
                stood_up()
                laws = None
                return
            if True:
                for _ in range(3):               # the app tells a fix that a bound cut again (note 31, negative), three times in all
                    sent = len(logs)  # noqa: B023
                    for part in range(3):
                        f.order(0x6A, part << 14); run(0.1)
                    run(1.5)
                    took = np.concatenate(logs[sent:])  # noqa: B023
                    took = took[took[:, C["note"]].astype(int) == 31]
                    if not len(took) or took[-1, C["na"]] >= 0:
                        break
                row["words"] += 1  # noqa: B023

        while flown < seconds and not (which in ("14", "14m") and k >= len(order[r % len(order)])):   # flight 14's runs are lists flown once, as the app flies them
            name = order[r % len(order)][k % len(order[r % len(order)])]
            k += 1
            turns, drives, steps = blocks[name]
            if which == "14m" and steps and steps[0][0] == "ring" and steps[0][1] + 16 > (zone["left"] + zone["right"]) / 2:
                row["left_out"] += 1        # the app holds the ring's whole disc, with its doubt, against the zone: what does not fit is not flown
                continue
            if laws != (turns, drives):
                f.order(LAW, turns << 4 | drives); run(0.3)
                laws = (turns, drives)
            for step in [*steps, ("home",), ("stand", 5)]:
                if f.over:
                    break
                kind = step[0]
                if kind == "way":
                    f.order(GO, S(step[1])); until(DRIVES, 20)
                elif kind == "turn":
                    f.order(TURN, S(10 * step[1])); until(TURNS, 75)
                elif kind == "radius":
                    f.order(LAB, 0x0200 | step[1]); run(0.4)
                elif kind == "limit":
                    f.order(LIMIT, step[1] << 8 | step[2]); run(0.4)
                elif kind == "dial":
                    f.order(DIAL, step[1] << 8 | step[2]); run(0.4)
                elif kind == "set":
                    f.order(LAB, 0x0100 | step[1]); run(0.4)
                elif kind == "eight":
                    # the endless eight (CT-69), by frames the app has: a drive by distance and three full circles, the first to the side step[1]
                    f.order(GO, S(40)); run(0.1)
                    for way in (step[1], -step[1], step[1]):
                        f.order(TURN, S(3600 * way)); run(0.1)
                    row["eights"] += 1
                    for _ in range(round(step[2] / 0.1)):
                        run(0.1)
                        last = logs[-1][-1]
                        if f.over or (not int(last[C["flags"]]) & TURNS and abs(float(last[C["v"]])) < 1.0):
                            break
                elif kind == "walk":
                    # the safe zone run (walk.py), then the fence is told the zone as it is now, its sides no longer wider
                    import walk
                    walk.tell(f, zone)                       # while it walks the two sides are told wider (the far side never)
                    row["walk"] = walk.fly(f, logs, zone, later=step[1])
                    walk.tell(f, zone, 0)
                elif kind == "ring":
                    # the ring (CT-73) as the app asks for it: one radius to the side it will not turn to (less or more by where the zone's middle lies), 52 cm
                    # ahead, the radius and the sprint's speed told, a drive by distance and three full circles the same way
                    cm, way, dial, most = step[1:5]
                    middle = (zone["left"] - zone["right"]) / 2
                    f.order(DIAL, 7 << 8 | 15); run(0.4)      # the step to the side at 0.2 m/s: at the sprint's speed a step of 41.6 cm overshot to 45, and the fence (60 less 5, less the 10 a drive may run on) ended it there
                    # A ring with no S (below 30 cm) begins with its wheels wound: one radius to the side it WILL turn to, 52 cm further ahead, and half round
                    # on the spot against its way; it then faces home and its circle lies towards home, its centre on the middle line (ring.py).
                    wound = cm < 30
                    step = -1 if wound else 1
                    f.order(TURN, S(-900 * way * step)); until(TURNS, 75)
                    f.order(GO, S(max(1, round((cm - way * step * middle) / 5.2)))); until(DRIVES, 20)
                    f.order(TURN, S(900 * way * step)); until(TURNS, 75)
                    f.order(GO, S(20 if wound else 10)); until(DRIVES, 20)
                    if wound:
                        f.order(TURN, S(-1800 * way)); until(TURNS, 75)
                    f.order(LAB, 0x0200 | cm); run(0.4)
                    f.order(DIAL, 7 << 8 | dial); run(0.4)
                    begun = len(logs)
                    f.order(GO, S(40)); run(0.1)
                    for _ in range(3):
                        f.order(TURN, S(3600 * way)); run(0.1)
                    for _ in range(round(most / 0.1)):
                        run(0.1)
                        last = logs[-1][-1]
                        if f.over or (not int(last[C["flags"]]) & DRIVES and abs(float(last[C["v"]])) < 1.0):
                            break
                    tail = [q for q in logs[begun:] if len(q)]
                    part = np.concatenate(tail) if tail else logs[-1][:0]
                    said = part[part[:, C["note"]].astype(int) == 40]
                    row["rings"].append((cm, way, dial, len(said), bool((part[:, C["note"]].astype(int) == fence.NOTE_FENCE).any()), bool(f.over)))
                elif kind == "order":
                    f.order(step[1], step[2]); run(step[3])
                elif kind == "roll":
                    f.order(GO, S(step[1])); run(step[2])
                elif kind == "arc":
                    f.order(TURN, S(10 * step[1]))
                    if len(step) > 2:
                        run(step[2])
                    else:
                        until(TURNS, 75)
                elif kind == "rolled":
                    until(DRIVES, step[1])
                elif kind == "stand":
                    run(step[1])
                elif kind == "home":
                    # "come home", until the robot says that it is there (note 8), as the app waits; at most a minute. (Until F32's last night: until it no
                    # longer drove, which is also while it turns towards home, and the owner's keys at the question then ended its way home half a metre out.)
                    came = len(logs)
                    f.order(HOME, 0); run(0.5)
                    for _ in range(600):
                        if f.over or (np.concatenate(logs[came:])[:, C["note"]].astype(int) == 8).any():
                            break
                        run(0.1)
                    run(1.0)
            if which == "14m":
                asked()
            row["blocks"] += 1
            marks.append((sum(len(q) for q in logs), name))
            if f.over:
                last = logs[-1] if len(logs[-1]) else logs[-2]
                fell = bool(np.abs(last[-1, :2]).max() > 30.0 or last[-1, C["reason"]] == 1)
                row["fell" if fell else "stops"] += 1
                row["why"].append((name, int(last[-1, C["reason"]])))
                if row["fell"] + row["stops"] >= 6:
                    break
                stood_up()
                laws = None
                if name == "the safe zone run":      # the app tells the zone's four sides at every block's beginning: a walk that broke leaves no wider sides behind
                    import walk
                    walk.tell(f, zone, 0)
            flown = sum(len(x) for x in logs) * bench.DT
        if not f.over:
            f.send(KEY_STOP)
            f.run(200)
        log = np.concatenate([x for x in logs if len(x)])
        x, y = log[:, C["x"]], log[:, C["y"]]
        # (F32: the robot is set down askew by live_set_down, so x and y are the floor's own already. Until 3.9.0 this line turned them by the askew once more,
        #  and a robot was counted outside by up to 14 cm per metre more than it was: the numbers of F30's whole runs were too dark by that.)
        over = fence.beyond(x, y, 0.0)
        row["knocks"] = int((log[:, C["note"]].astype(int) == 39).sum())
        said = np.flatnonzero((log[:, C["note"]] == fence.NOTE_FENCE) & (np.roll(log[:, C["note"]], 1) != fence.NOTE_FENCE))
        row["fences"] = len(said)
        # false: it stood well inside the true landing when the fence spoke, and stayed so for the next two seconds at the speed it had
        row["said"] = []
        for i in said:
            v = abs(log[i, C["v"]]) * 0.0133
            false = bool(over[i] < -(0.25 + 0.6 * v))
            row["false"] += false
            row["said"].append((next((n for at, n in marks if at > i), "?"), false, round(i * bench.DT), round(100 * float(x[i])), round(100 * float(y[i])), round(100 * float(over[i])),
                                round(float(log[i, C["na"]])), round(float(log[i, C["nb"]]))))       # ... and where the robot itself believed it was, cm from its home
        row["over"] = float(over.max())
        worst = int(np.argmax(over))
        row["worst"] = (next((n for at, n in marks if at > worst), "?"), round(worst * bench.DT), round(100 * float(x[worst])), round(100 * float(y[worst])))
        if os.environ.get("LIVE_TRACE"):             # for a look at one robot: "from,to" in s: every 0.25 s the true place, the heading, the wheels and the speed
            t0, t1 = (float(v) for v in os.environ["LIVE_TRACE"].split(","))
            row["trace"] = [(round(i * bench.DT, 2), round(100 * float(x[i])), round(100 * float(y[i])), round(float(log[i, C["yaw"]])), round(float(log[i, C["a"]] + log[i, C["b"]])),
                             round(float(log[i, C["a"]] - log[i, C["b"]])), round(float(log[i, C["v"]]), 1), round(float(log[i, C["roll"]]), 1), int(log[i, C["flags"]]))
                            for i in range(int(t0 / bench.DT), min(len(log), int(t1 / bench.DT)), 50)]
        told = np.flatnonzero((log[:, C["note"]] != np.roll(log[:, C["note"]], 1)) & (log[:, C["note"]] != 0))
        row["notes"] = [(round(i * bench.DT, 1), int(log[i, C["note"]]), round(float(log[i, C["na"]]), 1), round(float(log[i, C["nb"]]), 1), round(100 * float(x[i])), round(100 * float(y[i])),
                         round(float(log[i, C["yaw"]])), round(float(log[i, C["roll"]]), 1), round(float(log[i, C["a"]] + log[i, C["b"]])), round(float(log[i, C["a"]] - log[i, C["b"]])),
                         round(float(np.abs(log[max(0, i - 400):i + 1, C["roll"]]).max()), 1)) for i in told]
        # pushes out of the calm (the data pack's count, calm.py), block by block; jagged standing and a wheel above 50 over the whole run
        import quiet
        from calm import shoves
        import standing
        row["pushes"], row["calm"], a = {}, {}, 0
        for b, name in marks:
            said = log[a:b][log[a:b, C["note"]] == NOTE_EIGHT]
            if name.startswith("the eight"):
                row["flown"].append(int(np.abs(said[:, C["na"]]).max() // 100) if len(said) else 0)   # the laps the robot itself counted in this figure
            if b - a > 400:
                found, calm = shoves(log[a:b], [o - a for o in sent if a <= o < b])
                row["pushes"][name] = row["pushes"].get(name, 0) + len(found)
                row["calm"][name] = row["calm"].get(name, 0.0) + calm
            a = b
        st, q = standing.of(log[:, C["pwm_c"]], log[:, C["v"]], log[:, C["pitch"]]), quiet.shares(*quiet.rows50(log))
        row["jagged"], row["stood"], row["above"], row["stands"] = float(st["jagged"]), float(st["seconds"]), float(q["above"]), float(q["stands"])
        row["seconds"] = len(log) * bench.DT
        row["heading"] = float((f.lib.sim_heading() - believed0) - (log[-1, C["yaw"]] - true0))
        row["turned"] = float(np.abs(np.diff(log[:, C["yaw"]])).sum())
        row["wheels"] = float(np.percentile(np.abs(log[:, [C["a"], C["b"]]]).max(axis=1), 99))
        out.append(row)
    return out


def measure(worlds, sets, robots, runs=2, askew=4.0, which="old", seconds=720.0, first=7000, say=print, show=0, only=()) -> list[dict]:
    from workers import Pool

    import build

    library = str(build.build("live"))
    began = time.time()
    with Pool() as pool:
        rows = [r for part in pool.map(one, [(library, w, first + i, h, which, runs, askew, seconds, tuple(only)) for w in worlds for h in sets for i in range(robots)], chunksize=1) for r in part]
    say(f"SIMULATED. Whole runs of {seconds:.0f} s, day '{which}', {robots} robots a world ({', '.join(worlds)}), set down up to {askew:g} deg askew, a sensor that warms, a scale up to 0.3 % off")
    say(f"{'set':>4} {'run':>4} {'the fence spoke':>16} {'falsely':>8} {'robots outside':>15} {'at most':>9} {'heading off at the end (median, most)':>38} {'falls':>6} {'stops':>6} {'blocks':>7} {'turned':>8}")
    for h in sets:
        for r in range(runs):
            x = [q for q in rows if q["hold"] == h and q["run"] == r]
            head = np.abs([q["heading"] for q in x])
            say(f"{h:>4} {r + 1:>4} {sum(q['fences'] for q in x):>9} in {sum(q['fences'] > 0 for q in x):>2} {sum(q['false'] for q in x):>8} {sum(q['over'] > 0 for q in x):>8} of {len(x):<3} "
                f"{100 * max(q['over'] for q in x):>6.0f} cm {np.median(head):>22.1f} {head.max():>6.1f} deg {sum(q['fell'] for q in x):>9} {sum(q['stops'] for q in x):>6} "
                f"{np.median([q['blocks'] for q in x]):>7.0f} {np.median([q['turned'] for q in x]):>8.0f}", flush=True)
            why = {}
            for q in x:
                for name, reason in q["why"]:
                    why[(name, reason)] = why.get((name, reason), 0) + 1
            laps = np.array([n for q in x for n in q["flown"]])
            if len(laps):
                say(f"          the endless eight: {len(laps)} figures; laps a figure: median {np.median(laps):.0f}, mean {laps.mean():.1f}, most {laps.max()}; none: {(laps == 0).sum()}, "
                    f"one: {(laps == 1).sum()}, two: {(laps == 2).sum()}, three or more: {(laps >= 3).sum()}")
            names = sorted({n for q in x for n in q["calm"]}, key=lambda n: -sum(q["calm"].get(n, 0.0) for q in x))
            calm, pushes = sum(sum(q["calm"].values()) for q in x), sum(sum(q["pushes"].values()) for q in x)
            say(f"          pushes out of the calm: {pushes} in {calm:.0f} s of calm ({800 * pushes / max(calm, 1):.1f} in 800 s); jagged {100 * sum(q['jagged'] for q in x) / max(1, sum(q['stood'] for q in x)):.1f} %, a wheel above 50 for "
                f"{100 * sum(q['above'] for q in x) / max(1, sum(q['stands'] for q in x)):.1f} % of the standing; by block, in 800 s: "
                + ", ".join(f"{n} {800 * sum(q['pushes'].get(n, 0) for q in x) / max(sum(q['calm'].get(n, 0.0) for q in x), 1):.1f}" for n in names[:7]))
            if which == "14m":
                w = [q["walk"] for q in x if q["walk"]]
                if w:
                    say(f"          the safe zone run: {np.median([q['seconds'] for q in w]):.0f} s in the middle ({max(q['seconds'] for q in w):.0f} at most); touches {sum(len(q['touches']) for q in w)}, "
                        f"\"askew\" said by {sum(q['askew_said'] > 0 for q in w)}, ended by the fence {sum(q.get('fenced', 0) for q in w)}; furthest ahead {max(q['far'] for q in w):.0f} cm; "
                        f"zones left: {sorted({(q['zone']['left'], q['zone']['right']) for q in w})}")
                outside = [q for q in x if q["over"] > 0]
                if outside:
                    say("          outside the true landing (the wheel beyond 60 cm to a side, 45 behind or 315 ahead: the body at the cardboard or the wall): "
                        + "; ".join(f"robot {q['number']} {q['world']} by {100 * q['over']:.0f} cm in \"{q['worst'][0]}\" at {q['worst'][1]} s, x {q['worst'][2]} y {q['worst'][3]}" for q in outside))
                say(f"          the owner stood it up again at the rear centre (it was not home and straight, and his keys did not bring it there): "
                    f"{sum(q['restarts'] for q in x)} times in {sum(q['restarts'] > 0 for q in x)} of {len(x)} robots")
                say(f"          the owner's word taken {sum(q['words'] for q in x)} times (after a step to the side: {sum(q['sidesteps'] for q in x)}); note 39 (the zero is lost) {sum(q['knocks'] for q in x)} times in {sum(q['knocks'] > 0 for q in x)} robots; "
                    f"rings left out (they do not fit the zone) {sum(q['left_out'] for q in x)}; minutes flown: median {np.median([q['seconds'] for q in x]) / 60:.0f}")
                kinds = sorted({(cm, dial) for q in x for cm, _, dial, *_ in q["rings"]}, reverse=True)
                for cm, dial in kinds:
                    mine = [g for q in x for g in q["rings"] if g[0] == cm and g[2] == dial]
                    rounds = np.array([g[3] for g in mine])
                    say(f"          the ring of {cm} cm{' told 0.6 m/s' if dial == 45 else ''}: {len(mine)} flown; rounds: median {np.median(rounds):.0f}, 5 or more in {(rounds >= 5).sum()}, none in {(rounds == 0).sum()}; "
                        f"ended by the fence {sum(g[4] for g in mine)}, fell {sum(g[5] for g in mine)}")
            if why:
                say("          ended by a fall or a stop: " + ", ".join(f"{n} (reason {c}) x{k}" for (n, c), k in sorted(why.items(), key=lambda kv: -kv[1])[:6]))
            where = {}
            for q in x:
                for name, false, *_ in q["said"]:
                    where[name] = [where.get(name, [0, 0])[0] + 1, where.get(name, [0, 0])[1] + false]
            if where:
                say("          the fence, by block (falsely): " + ", ".join(f"{n} {a} ({b})" for n, (a, b) in sorted(where.items(), key=lambda kv: -kv[1][0])))
            if show:
                for q in x[:show]:
                    say(f"          robot {q['number']}, askew {q['askew']:+.1f}: " + "; ".join(f"{n} at {t} s, x {xx} y {yy} cm (it believed {bx}, {by}), {o} cm to the edge{' FALSE' if fl else ''}" for n, fl, t, xx, yy, o, bx, by in q["said"][:24]))
    if os.environ.get("LIVE_NOTES"):        # every note of the first robot: s, the note, its two values, the true place in cm and the true heading
        say(f"      asked at (s, true x, y cm, heading deg): {rows[0]['asks']}")
        for n in rows[0]["notes"]:
            if n[1] in (6, 7, 8, 9, 11, 14, 24, 29):
                continue
            say(f"      {n[0]:7.1f} s  note {n[1]:2d}  {n[2]:8.1f} {n[3]:8.1f}   true x {n[4]:4d} y {n[5]:4d} cm, {n[6]:5d} deg")
    say(f"   {len(rows)} runs, {time.time() - began:.0f} s")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", nargs="?", type=int, default=16)
    ap.add_argument("--world", default="play11,play10")
    ap.add_argument("--sets", default="9,10")
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--askew", type=float, default=4.0)
    ap.add_argument("--day", default="old")
    ap.add_argument("--seconds", type=float, default=720.0)
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--only", default="", help="only the blocks whose names hold one of these, on end")
    ap.add_argument("--first", type=int, default=7000, help="the first robot's number: others than those the numbers were chosen on (7000 to 7015) judge them fairly")
    args = ap.parse_args()
    measure(args.world.split(","), [int(x) for x in args.sets.split(",")], args.robots, args.runs, args.askew, args.day, args.seconds, first=args.first, show=args.show,
            only=[o for o in args.only.split(",") if o])
    return 0


if __name__ == "__main__":
    sys.exit(main())
