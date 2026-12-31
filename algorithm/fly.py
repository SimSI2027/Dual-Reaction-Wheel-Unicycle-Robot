# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Simulated flights: any version of the firmware's own C code, on the new model (robot_world.py) or on today's (the data pack's plant, as f20.py flies it).
Nothing here touches a robot.

    python algorithm/fly.py jagged                    # criterion 2: 2.9.4, 3.0.0 and 3.1.1 stand and turn on the new model: jagged seconds beside the flown ones
    python algorithm/fly.py jagged --world old        # the same on today's model
    python algorithm/fly.py day [--world old] [--runs 16] [--only sprint]     # the firmware in this folder through flight 9's runs and the lab
    python algorithm/fly.py sets [--world old]        # the sets of the law side by side: stand, quarter turns, short drives

A run is measured as f20.py measures one (the same code where it can be): whole or not, fell or not, flips of the drive's command a second while it stands
(jagged.py's count), top speed, the floor it used, turns and arcs.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np

os.environ.setdefault("MODEL_BELT", "tight")
os.environ.setdefault("MODEL_CONE", "23")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(ROOT / "firmware" / "scripts"), str(Path(__file__).resolve().parent)]
import delay_budget  # noqa: E402
import delay_proof  # noqa: E402
import f20  # noqa: E402
import monte_carlo  # noqa: E402
import motion  # noqa: E402
import robot_world as new_world  # noqa: E402
import standing  # noqa: E402
import workers  # noqa: E402
from monte_carlo import fwcore, scenario  # noqa: E402

GO, M, DT = motion.GO, motion.M, 0.005
FLOWN_JAGGED = {"2.9.4": 9, "3.0.0": 41, "3.1.1": 25}       # per cent of the standing seconds, flights 6, 7 and 8 (jagged.py)
law, turns = f20.law, f20.turns


def stand_and_turn(hold: int | None = None) -> list[dict]:
    return [{"stand": 4}, law(1, 1), *([{"hold": hold}] if hold is not None else []), {"stand": 30}, *turns(90, 90, 90, 90, -90, -90, -90, -90), {"stand": 10}]


def score(sent: list, flags: list, yaw_deg: np.ndarray, rolled: np.ndarray, whole: bool) -> tuple[int, int, list[str]]:
    """The owner's score (F24), as the app counts it (OrderScore.cs): orders done right, orders, and what was wrong. An order is right if within 1.0 s the wheel rolls at
    0.08 m/s the way it was told or the body has turned by 3 deg, if it ends within 6 cm or 6 deg (cut off by the next one, or a drive with an arc in it: by its start
    alone), and if the robot does not fall or stop in it."""
    orders = [(round(t / DT), n, v) for t, n, v in sent if n in ("turn_by", "forward_by", "back_by", "home")]
    end = len(flags)
    right, wrong = 0, []
    speed = np.convolve(np.diff(rolled) / DT, np.ones(10) / 10)[: end]
    drive = None
    asked = 0
    for k, (i, name, value) in enumerate(orders):
        if name == "home":
            continue
        turn = name == "turn_by"
        arc = turn and drive is not None and i < drive
        nxt = next((o[0] for o in orders[k + 1:] if arc or turn or o[1] != "turn_by"), end)
        bit = 32 if turn else 16384
        on = next((j for j in range(i + 10, min(nxt, end)) if flags[j] & bit), None)
        off = next((j for j in range(on, min(nxt, end)) if not flags[j] & bit), None) if on is not None else None
        if not turn:
            drive = off if off is not None else min(nxt, end)
            drive_ends = drive
        stop = off if off is not None else min(nxt, end)
        way = 1 if value > 0 else -1
        moves = way * (yaw_deg[i:stop] - yaw_deg[i]) >= 3.0 if turn else way * speed[i:stop] >= 0.08
        moved = float(np.argmax(moves)) * DT if len(moves) and moves.any() else None
        cut = off is None and nxt < end
        if cut and moved is None and (nxt - i) * DT < 1.0:
            continue
        asked += 1
        why = []
        if off is None and not cut and not whole:
            why.append("it fell or stopped")
        elif moved is None or moved > 1.0:
            why.append("it never moved" if moved is None else f"it moved after {moved:.1f} s")
        if off is not None:
            j = min(end - 1, off + 20)
            if arc and (k + 1 == len(orders) or orders[k + 1][0] >= drive_ends):
                j = min(end - 1, drive_ends + 20)      # (3.3.0: what its wheels could not pay for is made on the spot; no newer order came)
            miss = abs(yaw_deg[j] - yaw_deg[i] - value) if turn else abs(rolled[j] - rolled[i] - 0.052 * value)
            with_arc = not turn and any(o[1] == "turn_by" and i < o[0] < off for o in orders[k + 1:])
            if not with_arc and miss > (6.0 if turn else 0.06):
                why.append(f"it ended {miss if turn else 100 * miss:.0f} {'deg' if turn else 'cm'} off")
        if why:
            wrong.append(f"{value:.0f} {'deg' if turn else 'quarters'}: {', '.join(why)}")
        else:
            right += 1
    return right, asked, wrong


def arc_ends(sent: list, flags: list, yaw_deg: np.ndarray) -> list[dict]:
    """3.4.0 (F25): how each arc ended, as the score looks at it: 0.1 s after the robot said that it no longer turns, how far the body has turned since the order beyond
    what was asked (deg, + is too far), how late it began (s until 3 deg), and how fast it still turned as it said so. An arc that the next order cut off is not in it."""
    orders = [(round(t / DT), n, v) for t, n, v in sent if n in ("turn_by", "forward_by", "back_by", "home")]
    end, out, drive, base, asked = len(flags), [], None, None, 0.0
    for k, (i, name, value) in enumerate(orders):
        if name != "turn_by":
            drive = next((j for j in range(i + 10, end) if flags[j] & 16384), None) if name != "home" else None
            drive = next((j for j in range(drive, end) if not flags[j] & 16384), end) if drive is not None else None
            base, asked = None, 0.0
            continue
        if drive is None or i >= drive:
            continue
        base, asked = (i if base is None else base), asked + value      # 3.7.0: ... and against the sum of the drive's orders so far ("sum": deg, + is to the left of it)
        nxt = orders[k + 1][0] if k + 1 < len(orders) else end
        on = next((j for j in range(i + 10, min(nxt, end)) if flags[j] & 32), None)
        off = next((j for j in range(on, min(nxt, end)) if not flags[j] & 32), None) if on is not None else None
        if off is None:
            continue
        way, j = (1 if value > 0 else -1), min(end - 1, off + 20)
        moves = way * (yaw_deg[i:off] - yaw_deg[i]) >= 3.0
        out.append({"deg": value, "sum": float(yaw_deg[j] - yaw_deg[base] - asked), "last": k + 1 >= len(orders) or orders[k + 1][1] != "turn_by",
                    "miss": float(way * (yaw_deg[j] - yaw_deg[i] - value)), "late": float(np.argmax(moves)) * DT if moves.any() else None,
                    "rate": float(way * (yaw_deg[off] - yaw_deg[off - 10]) * 20.0), "later": float(way * (yaw_deg[min(end - 1, off + 200)] - yaw_deg[i] - value))})
    return out


def one(task: tuple) -> dict:
    name, steps, number, late, kind, off, told = task
    if kind in ("new", "quick", "play", "play9", "play10", "play11"):      # play: the new model with play between motor and wheel (model.with_play); quick: with the drive at 15 ms throughout (model.quick); play9: play, flight 9's numbers; play10: play, the numbers of flights 9 and 10 (the drive at 146 ms)
        m = new_world.model
        p = new_world.robot(number, off, m.with_play() if kind == "play" else m.with_play(m.load("params-flight9.json")) if kind == "play9" else m.with_play(m.load("params-flight10.json")) if kind == "play10" else m.with_play(m.load("params-flight11.json")) if kind == "play11" else m.quick() if kind == "quick" else None)
        start = p["start"]
        world = new_world.World
    else:
        p, extra = motion.flight_robot(number)
        start = extra["start"]
        world = scenario.worlds.World
    actions = [{"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False}, {"at": GO + 1.0, "do": "pattern", "steps": steps}]
    if told is not None:      # page 6 is told the belt's slack before the start, as the app's Firmware page did on flight 6 (2.9.4 needs it; tenths of a count)
        actions = [{"at": 0.6, "do": "command", "code": 0x61, "arg": 0}, {"at": 1.1, "do": "settings", "values": [told]}, *actions]
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": name, "duration_s": GO + float(os.environ.get("FLY_RUN_S", "420")), "robot": {}, "actions": actions}, stop_after_run=1.0, params=p, world=world,
                        roll=p["place"]["roll_balance"] + start[0], pitch=p["place"]["pitch_balance"] + start[1], delay_ticks=late / 5, seed=number)
    state = rec.notes.get("pattern_state", {})
    how, step, at = state.get("ended", ("time", state.get("at", 0), len(rec.t) * DT))
    runs = rec.runs()
    truth, counts, cmd = np.array(rec.truth), np.array(rec.counts, float), np.array(rec.cmd, float)
    bal = [p["place"]["roll_balance"], p["place"]["pitch_balance"]]
    i0, i1 = round((GO + 6.0) / DT), min(len(truth), round(at / DT) - 20)
    lean = truth[:, 0] - bal[0]
    out = {"pattern": name, "robot": number, "how": how, "step": step, "seconds": at - GO, "reason": runs[0][2] if runs and runs[0][1] is not None else 0,
           "fell": bool(np.abs(truth[:round(at / DT), :2] - bal).max() > 30.0) or bool(how == "stopped" and runs and runs[0][2] == 1),
           "wheels": float(np.abs(counts[i0:i1, :2]).max() / 20) if i1 > i0 else 0.0, "lean": float(np.abs(lean[i0:i1]).max()) if i1 > i0 else 0.0, "tips": float(np.abs(truth[i0:i1, 1] - bal[1]).max()) if i1 > i0 else 0.0,
           "told": [(round(t - GO, 2), n, a, b) for t, n, a, b in rec.told if n >= 15 or n in (2, 8)]}
    if i1 > i0 + 400:      # what the guard looks at sideways: the roll rate's size smoothed as the firmware does (a share of 0.02 a tick), and how far apart the two wheels run
        rate, level, most = np.abs(np.diff(truth[i0:i1, 0])) / DT, 0.0, 0.0
        for r in rate:
            level += 0.02 * (r - level)
            most = max(most, level)
        out["sway"], out["apart"] = most, float(np.abs(counts[i0:i1, 0] - counts[i0:i1, 1]).max() / 20)
    if len(cmd) > i0 + 400:
        st = standing.of(-cmd[i0:i1, 2], counts[i0:i1, 2], np.array(rec.estimate, float)[i0:i1, 1])
        out["flips"], out["jagged"], out["stood"], out["pitch_rate"], out["rock_mm"] = st["flips"] / max(1, st["seconds"]), st["jagged"], st["seconds"], st["rate"], st["rock_mm"]
    rolled = np.cumsum(counts[:, 2]) * M
    speed = np.abs(np.convolve(np.diff(rolled) * 200.0, np.ones(100) / 100, mode="valid"))
    out["top"] = float(speed.max()) if len(speed) else 0.0
    out["fast_s"] = float((np.abs(np.convolve(np.diff(rolled) * 200.0, np.ones(20) / 20, mode="valid")) > 0.3).sum() * DT)
    out["score"] = score(rec.notes.get("sent", []), rec.flags, truth[:, 2], rolled, how == "whole")
    out["walls"] = sum(1 for x in rec.told if x[1] == 2)       # F27: how often the firmware said "a wall" (note 2); the simulated floor has none
    out["back"] = sum(1 for x in rec.told if x[1] == 25)       # F27: how often the old law took the robot back from the algorithm (note 25)
    out["arc_ends"] = arc_ends(rec.notes.get("sent", []), rec.flags, truth[:, 2])
    yaw = np.radians(truth[:, 2] - truth[min(len(truth) - 1, round(GO / DT)), 2])
    x, y = np.cumsum(counts[:, 2] * M * np.cos(yaw)), np.cumsum(counts[:, 2] * M * np.sin(yaw))
    out["ends_m"] = float(np.hypot(x[-1], y[-1]))
    # 3.4.0 (F25), the long runs of flight 10: where it truly is as each block begins (cm ahead, cm to the left, deg it faces from the start, A + B), and what the motors were asked for
    out["marks"] = [(what, round(t - GO, 1), float(100 * x[min(len(x) - 1, round(t / DT))]), float(100 * y[min(len(y) - 1, round(t / DT))]), float(np.degrees(yaw[min(len(yaw) - 1, round(t / DT))])),
                     float((counts[min(len(counts) - 1, round(t / DT)), 0] + counts[min(len(counts) - 1, round(t / DT)), 1]) / 20)) for t, what in rec.notes.get("marks", [])]
    edges = [round(t / DT) for t, _ in rec.notes.get("marks", [])] + [len(x)]
    out["rooms"] = [(what, *(float(100 * v) for v in (x[a:b].min(), x[a:b].max(), y[a:b].min(), y[a:b].max()))) for (_, what), a, b in zip(rec.notes.get("marks", []), edges, edges[1:]) if b > a]
    if i1 > i0:
        out["duty"] = [float(np.sqrt(np.mean(cmd[i0:i1, k] ** 2))) for k in range(3)]       # PWM, root mean square: A, B, the drive
    out["room"] = [float(100 * v) for v in (x.min(), x.max(), y.min(), y.max())]
    if os.environ.get("FLY_PATH"):      # for a look at one run: where it was every quarter of a second (s, cm ahead, cm to the left, deg), and what was sent
        out["path"] = [(round(i * DT - GO, 2), float(100 * x[i]), float(100 * y[i]), float(np.degrees(yaw[i]))) for i in range(round(GO / DT), len(x), 50)]
        out["sent"] = [(round(t - GO, 2), n, v) for t, n, v in rec.notes.get("sent", [])]
    made, asked = [], rec.notes.get("arcs", [])
    if len(asked) > 1 and asked[0][2] is None and asked[-1][2] is not None:
        asked = [[asked[0][0], sum(a[1] for a in asked), asked[-1][2]]]
    for began, deg, ended in asked:
        if ended is None:
            continue
        i, j = round(began / DT), min(len(yaw) - 1, round(ended / DT))
        j0 = j
        d = np.abs(np.diff(np.degrees(yaw[i:j + 1]))) * 200.0
        fast = np.nonzero(d > 0.5 * d.max())[0] if len(d) else []
        if len(fast) > 20:
            i, j = i + int(fast[0]), i + int(fast[-1])
        turned, way = float(np.degrees(yaw[j] - yaw[i])), float(abs(rolled[j] - rolled[i]))
        made.append({"deg": deg, "turned": turned, "all": float(np.degrees(yaw[j0] - yaw[round(began / DT)])), "s": (j - i) * DT, "radius": way / max(1e-6, abs(np.radians(turned))),
                     "lean": float(np.abs(lean[i:j + 1]).max()), "speed": way / max(1e-6, (j - i) * DT), "wheels": float((counts[j, 0] + counts[j, 1] - counts[i, 0] - counts[i, 1]) / 20)})
    out["arcs"] = made
    spots = []
    sent = rec.notes.get("sent", [])
    for a, b in zip(sent, [*sent[1:], (len(rec.t) * DT, "end", None)]):
        if a[1] == "turn_by" and not rec.notes.get("arcs"):
            i, j = round(a[0] / DT), min(len(yaw) - 1, round(b[0] / DT))
            done = np.nonzero(np.abs(np.degrees(yaw[i:j + 1] - yaw[i])) >= abs(a[2]) - 5.0)[0]
            spots.append({"deg": a[2], "s": b[0] - a[0], "there": float(done[0] * DT) if len(done) else None, "off": float(np.degrees(yaw[j] - yaw[i]) - a[2]),
                          "way_cm": float(np.ptp(rolled[i:j + 1]) * 100), "wheels": float((counts[j, 0] + counts[j, 1] - counts[i, 0] - counts[i, 1]) / 20)})
    out["spots"] = spots
    return out


def fly(patterns: dict, library: str, kind: str = "new", runs: int = 16, first: int = 7000, off: float = 0.2, told: int | None = None) -> list[dict]:
    late = delay_budget.budget()["expected_us"] / 1000
    tasks = [(name, steps, first + n, late, kind, off, told) for name, steps in patterns.items() for n in range(runs)]
    with workers.Pool(initializer=delay_proof.prepare, initargs=(library, monte_carlo.SLACK)) as pool:
        return pool.map(one, tasks, chunksize=1)


def mid(values, digits=1):
    values = [v for v in values if v is not None]
    return "-" if not values else f"{np.median(values):.{digits}f} ({np.percentile(values, 90):.{digits}f})"


def line(name: str, rows: list[dict]) -> str:
    whole = [r for r in rows if r["how"] == "whole"]
    j, s = sum(r.get("jagged", 0) for r in rows), sum(r.get("stood", 0) for r in rows)
    out = (f"{name}: whole {len(whole)} of {len(rows)}, fell {sum(r['fell'] for r in rows)}; {mid([r['seconds'] for r in whole], 0)} s; jagged {j} of {s} standing seconds "
           f"({100 * j / max(1, s):.0f} %), flips a second {mid([r.get('flips') for r in rows])}, pitch rate {mid([r.get('pitch_rate') for r in rows])} deg/s, the wheel rocks {mid([r.get('rock_mm') for r in rows])} mm a second")
    spots = [x for r in whole for x in r["spots"]]
    if spots:
        out += f"; turns: {mid([x['s'] for x in spots])} s, off {mid([abs(x['off']) for x in spots])} deg, wheel's way {mid([x['way_cm'] for x in spots])} cm, A + B {mid([abs(x['wheels']) for x in spots], 0)}"
    arcs = [a for r in whole for a in r["arcs"]]
    if arcs:
        out += (f"; arcs: radius {mid([100 * a['radius'] for a in arcs], 0)} cm, lean {mid([a['lean'] for a in arcs])} deg, {mid([a['speed'] for a in arcs], 2)} m/s, turned {mid([abs(a['all']) for a in arcs], 0)} of "
                f"{mid([abs(a['deg']) for a in arcs], 0)} deg, A + B a turn {mid([abs(a['wheels']) * 360 / max(1.0, abs(a['turned'])) for a in arcs], 0)}")
    if any(r["top"] > 0.15 for r in whole):
        room = np.array([r["room"] for r in whole])
        out += (f"; top {mid([r['top'] for r in whole], 2)} m/s, fastest wheel {mid([r['wheels'] for r in whole], 0)}, ends {mid([100 * r['ends_m'] for r in whole], 0)} cm from home; floor "
                f"{np.median(room[:, 1]):.0f} ahead, {np.median(room[:, 3]):.0f} left, {-np.median(room[:, 2]):.0f} right (cm)")
    return out


def jagged(kind: str, runs: int, say=print) -> dict:
    import versions
    out = {}
    for version, hold, told in (("2.9.4", None, 10), ("3.0.0", None, None), ("3.1.1", 1, None)):
        rows = fly({version: stand_and_turn(hold)}, str(versions.library(version)), kind, runs, off=0.1, told=told)
        j, s = sum(r.get("jagged", 0) for r in rows), sum(r.get("stood", 0) for r in rows)
        out[version] = {"jagged": j, "stood": s, "per_cent": 100 * j / max(1, s), "fell": sum(r["fell"] for r in rows), "whole": sum(r["how"] == "whole" for r in rows), "runs": len(rows)}
        say(line(f"{version} (flown: {FLOWN_JAGGED[version]} %)", rows))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=("jagged", "day", "sets", "lab"))
    ap.add_argument("--world", choices=("new", "play", "play9", "play10", "play11", "quick", "old"), default="new", help="new: the fitted model; play: the same with play between motor and wheel; play9: play with the numbers fitted again with flight 9; quick: the same with the drive at 15 ms; old: the model before F23")
    ap.add_argument("--runs", type=int, default=16)
    ap.add_argument("--first", type=int, default=7000)
    ap.add_argument("--off", type=float, default=0.2, help="how far each robot's numbers are from the fitted ones (the new world)")
    ap.add_argument("--only", action="append")
    args = ap.parse_args()
    began = time.time()
    if args.what == "jagged":
        jagged(args.world, args.runs)
    else:
        import patterns
        library = str(fwcore.build(fwcore.FW / "build" / os.environ.get("FLY_BUILD", "model-f23")))
        table = {"day": patterns.DAY, "sets": patterns.SETS, "lab": patterns.LAB}[args.what]
        table = {k: v for k, v in table.items() if not args.only or any(x in k for x in args.only)}
        rows = fly(table, library, args.world, args.runs, args.first, args.off)
        for name in table:
            print(line(name, [r for r in rows if r["pattern"] == name]))
    print(f"{args.world} model, {args.runs} robots, {time.time() - began:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
