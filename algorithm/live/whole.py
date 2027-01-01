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


def day(name: str):
    if name not in DAYS:
        import flight14
        DAYS["14"] = (flight14.BLOCKS, flight14.RUNS)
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
        order = [[n for n in blocks if any(o in n for o in only)]]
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
        row = {"world": world, "hold": hold, "run": r, "number": number, "fences": 0, "false": 0, "over": -9.0, "fell": 0, "blocks": 0, "stops": 0, "askew": me["askew"][r], "why": [], "eights": 0, "flown": []}

        def run(s: float) -> None:
            logs.append(f.run(round(s / bench.DT)))  # noqa: B023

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
            sent.append(sum(len(q) for q in logs))  # noqa: B023
            Flight.order(f, code, arg)

        f.order = spy
        laws = None
        while flown < seconds and not (which == "14" and k >= len(order[r % len(order)])):   # flight 14's runs are lists flown once, as the app flies them
            name = order[r % len(order)][k % len(order[r % len(order)])]
            k += 1
            turns, drives, steps = blocks[name]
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
                    f.order(TURN, S(10 * step[1])); until(TURNS, 20)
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
                elif kind == "order":
                    f.order(step[1], step[2]); run(step[3])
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
            flown = sum(len(x) for x in logs) * bench.DT
        if not f.over:
            f.send(KEY_STOP)
            f.run(200)
        log = np.concatenate([x for x in logs if len(x)])
        x, y = log[:, C["x"]], log[:, C["y"]]
        over = fence.beyond(x, y, me["askew"][r])
        said = np.flatnonzero((log[:, C["note"]] == fence.NOTE_FENCE) & (np.roll(log[:, C["note"]], 1) != fence.NOTE_FENCE))
        row["fences"] = len(said)
        # false: it stood well inside the true landing when the fence spoke, and stayed so for the next two seconds at the speed it had
        row["said"] = []
        for i in said:
            v = abs(log[i, C["v"]]) * 0.0133
            false = bool(over[i] < -(0.25 + 0.6 * v))
            row["false"] += false
            row["said"].append((next((n for at, n in marks if at > i), "?"), false, round(i * bench.DT), round(100 * float(x[i])), round(100 * float(y[i])), round(100 * float(over[i]))))
        row["over"] = float(over.max())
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
                    say(f"          robot {q['number']}, askew {q['askew']:+.1f}: " + "; ".join(f"{n} at {t} s, x {xx} y {yy} cm, {o} cm to the edge{' FALSE' if fl else ''}" for n, fl, t, xx, yy, o in q["said"][:12]))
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
    args = ap.parse_args()
    measure(args.world.split(","), [int(x) for x in args.sets.split(",")], args.robots, args.runs, args.askew, args.day, args.seconds, show=args.show, only=[o for o in args.only.split(",") if o])
    return 0


if __name__ == "__main__":
    sys.exit(main())
