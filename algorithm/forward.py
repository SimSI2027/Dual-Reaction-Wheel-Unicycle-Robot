# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F27: which way is forward? The owner's yardstick on the flown recordings, and the firmware's own heading against the simulated truth.

    python algorithm/forward.py flown                      # every start of flights 6 to 10: the heading as the motors come on, less whole turns, against the start before
    python algorithm/forward.py hands                      # the filter alone, in the hands: rolled onto its side, turned there, stood up again
    python algorithm/forward.py sim [--robots 16] [--world play] [--set 7] [--warm 4] [--knocks 6] [--told 15,0] [--scale 0]
                                                            # flight 10's run A (12 minutes) with a gyro that warms and knocks from the side: how far the believed
                                                            # heading is from the true one at the end, and at its worst

The yardstick (the owner, 2026-12-30): "I stand the robot up facing the same way at every start, and the heading runs on between runs." So the heading as the motors come
on, less whole turns, should be the same at every start; what it is not, the robot lost: in the run before, or in the hands between the two.
The simulated gyro: its bias about the vertical moves with its temperature (WARM_RATE counts a degree, the chip warming by --warm degrees with a time constant of 300 s:
the firmware is told the temperature, as on the robot), one scale for both ways (--scale, in steps of 1/4000) where the firmware is told two (--told), and knocks:
a push sideways and about the vertical of 50 ms, as a wall gives. Nothing here talks to a robot.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

os.environ.setdefault("MODEL_BELT", "tight")
os.environ.setdefault("MODEL_CONE", "23")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(ROOT / "firmware" / "scripts"), str(ROOT / "algorithm"), str(ROOT / "algorithm" / "live")]

import data  # noqa: E402

DT = 0.005
WARM_RATE = 0.82          # counts a degree: 0.05 deg/s for each degree the chip warms (the datasheet allows 0.16; boards of this kind are measured at 0.01 to 0.05)
WARM_TAU = 300.0          # s
BEFORE, REST = 120.0, 20.0  # s: the run before the one that is measured, and the rest between them
LIES = 20.0                 # s it lies still before its first start (on the landing: a minute and more)
RAW_PER_DEGREE = 340.0
ALL = {**data.TIGHT, **data.LATER}


def wrap(x: float) -> float:
    return (x + 180.0) % 360.0 - 180.0


# ---- flown ----

def starts(session: str) -> list[dict]:
    """Every run of a session: the heading as the motors come on and as they go off, what it turned to each side meanwhile, how it ended (0: the app's stop, else the
    firmware's reason), the heading as it lies still afterwards, and the greatest roll in the hands between (deg; beyond about 45 the heading's count is not to be trusted:
    its formula leaves out the turn about the axle, and lying on a side that is the turn about the vertical)."""
    lines = data.lines_of(session)
    d = data.load(session)
    t, yaw = d["fd"]["tick"], d["fd"]["yaw"]
    runs, prev, cur = [], 0, None
    for x in d["states"]:
        m = x["mode"]
        if m in (1, 2) and prev not in (1, 2):
            cur = {"on_s": x["t"], "on_tick": x["tick"], "on": x["yaw"]}
        if m not in (1, 2) and prev in (1, 2) and cur:
            a, b = np.searchsorted(t, cur["on_tick"]), np.searchsorted(t, x["tick"])
            dy = np.diff(yaw[a:b])
            runs.append({**cur, "off_s": x["t"], "off": x["yaw"], "seconds": (x["tick"] - cur["on_tick"]) * DT, "left": float(dy[dy > 0].sum()), "right": float(-dy[dy < 0].sum()),
                         "ended": x["reason"] if m == 3 else 0})
            cur = None
        prev = m
    status = [(x["t"], x["roll"], x["pitch"]) for x in lines if x["k"] == "s"]
    for k, r in enumerate(runs):
        until = runs[k + 1]["on_s"] if k + 1 < len(runs) else r["off_s"] + 60.0
        between = [abs(roll) for at, roll, pitch in status if r["off_s"] <= at <= until]
        r["rolled_to"] = max(between) if between else float("nan")
        lying = [x["yaw"] for x in d["states"] if r["off_s"] + 8.0 <= x["t"] <= until - 6.0]
        r["lying"] = lying[-1] if lying else float("nan")
    return runs


def flown(say=print) -> dict:
    out = {}
    for session in sorted(ALL):
        runs = starts(session)
        say(f"{session}, firmware {ALL[session]}")
        rows = []
        for before, r in zip([None, *runs], runs):
            line = f"  {r['seconds']:4.0f} s on its wheels, {r['left']:5.0f} deg left and {r['right']:5.0f} right, by its own count {r['off'] - r['on']:+7.1f}; ended {r['ended']}"
            if before is not None:
                moved = wrap(r["on"] - before["on"])
                run, hands, up = wrap(before["off"] - before["on"]), before["lying"] - before["off"], r["on"] - before["lying"]
                rows.append({"moved": moved, "seconds": before["seconds"], "ended": before["ended"], "rolled_to": before["rolled_to"], "left": before["left"], "right": before["right"]})
                line += (f" | THE YARDSTICK: {moved:+6.1f} deg since the start before (in that run {run:+5.1f} less whole turns, {hands:+6.1f} until it lay, {up:+5.1f} as it was stood up; "
                         f"rolled to {before['rolled_to']:.0f} deg between)")
            say(line)
        out[session] = rows
    every = [r for rows in out.values() for r in rows]
    gentle = [r for r in every if r["rolled_to"] < 45.0 and r["ended"] in (0, 1)]
    say(f"\n{len(every)} starts after another; {len(gentle)} of them after hands that never rolled it beyond 45 deg and no hit:")
    for name, part in (("after a run of less than 60 s", [r for r in gentle if r["seconds"] < 60]), ("60 to 300 s", [r for r in gentle if 60 <= r["seconds"] < 300]),
                       ("more than 300 s", [r for r in gentle if r["seconds"] >= 300])):
        if part:
            off = np.abs([r["moved"] for r in part])
            say(f"  {name}: {len(part)} starts, off by {np.median(off):.1f} deg in the middle, {off.max():.1f} at most ({', '.join(f'{r['moved']:+.0f}' for r in part)})")
    rough = [r for r in every if not (r["rolled_to"] < 45.0 and r["ended"] in (0, 1))]
    if rough:
        off = np.abs([r["moved"] for r in rough])
        say(f"  rolled beyond 45 deg in the hands, or a hit: {len(rough)} starts, off by {np.median(off):.1f} deg in the middle, {off.max():.1f} at most")
    return out


# ---- simulated ----

def one(task: tuple) -> dict:
    name, steps, number, late, kind, hold, warm, knocks, told, scale, seconds, rests = task
    import ctypes

    import fly
    import monte_carlo
    import robot_world as new_world
    from monte_carlo import scenario

    m = new_world.model
    P = {"play": m.with_play(), "play9": m.with_play(m.load("params-flight9.json")), "play10": m.with_play(m.load("params-flight10.json")), "new": None}[kind]
    p = new_world.robot(number, 0.2, P)
    fw = monte_carlo.FIRMWARE[0]
    rng = np.random.default_rng(880000 + number)
    way = 1.0 if rng.uniform() < 0.5 else -1.0                 # this chip's bias rises or falls as it warms
    state = {"k": 0, "heading": [], "scale": scale / 4000.0}
    dither = np.random.default_rng(990000 + number)

    class Gyro(new_world.World):
        def _imu(self):
            out = list(super()._imu())
            t = state["k"] * DT
            drift = way * WARM_RATE * warm * (1.0 - math.exp(-max(0.0, t - fly.GO - LIES) / WARM_TAU))      # (it warms from the first start on, through runs and rests alike)
            turn = self.s["wps"] * 16.4
            # the sensor's third axis is the body's z in the simulated sensor (shim.c: roll axis 0, pitch axis 1): its count gets the drift and the scale
            # (whole counts, as the sensor gives them: rounded by chance, so that a part of a count is there in the mean)
            out[2] = int(max(-32768, min(32767, out[2] + math.floor(drift + state["scale"] * turn + dither.uniform()))))
            return out

    tick = fw.tick

    def ticked(inputs, rx, temperature=0):
        t = state["k"] * DT
        degrees = warm * (1.0 - math.exp(-max(0.0, t - fly.GO - LIES) / WARM_TAU))
        out = tick(inputs, rx, round(RAW_PER_DEGREE * degrees))
        state["heading"].append(fw.lib.sim_heading())
        state["k"] += 1
        return out

    fw.lib.sim_heading.restype = ctypes.c_double
    fw.tick = ticked
    # rests: before the run that is measured it stood for BEFORE seconds and lay for REST (the hands hold it still, the motors off), so many times: the second run of a day
    go = fly.GO + LIES + rests * (BEFORE + REST)
    actions = []
    for k in range(rests):
        at = fly.GO + LIES + k * (BEFORE + REST)
        actions += [{"at": at, "do": "start"}, {"at": at, "do": "hold", "value": False}, {"at": at + BEFORE, "do": "stop"}, {"at": at + BEFORE + 0.1, "do": "hold", "value": True}]
    actions += [{"at": go, "do": "start"}, {"at": go, "do": "hold", "value": False}, {"at": go + 1.0, "do": "pattern", "steps": steps}]
    for at in sorted(rng.uniform(20.0, seconds - 20.0, knocks)):   # a knock from the side: thrown over by a few degrees and turned, as a wall does to a robot that brushes it
        side = 1.0 if rng.uniform() < 0.5 else -1.0
        actions.append({"at": go + float(at), "do": "push", "roll": side * float(rng.uniform(150.0, 400.0)), "yaw": -side * float(rng.uniform(300.0, 1200.0)), "seconds": 0.05})
    try:
        if told is not None:
            fw.power_on()
        rec = scenario.play(fw, {"title": name, "duration_s": go + seconds, "robot": {}, "actions": sorted(actions, key=lambda a: a["at"])}, stop_after_run=None if rests else 1.0, params=p, world=Gyro,
                            roll=p["place"]["roll_balance"] + p["start"][0], pitch=p["place"]["pitch_balance"] + p["start"][1], delay_ticks=late / 5, seed=number)
    finally:
        fw.tick = tick
    truth, believed = np.array(rec.truth)[:, 2], np.array(state["heading"][: len(rec.truth)])
    i0 = round((go + 1.0) / DT)
    how = rec.notes.get("pattern_state", {}).get("ended", ("time", 0, len(rec.t) * DT))
    if rests and how[0] == "time":           # (played to its end: where the measured run's motors went off, if they did)
        off = [r for r in rec.runs() if r[0] >= go - 1.0 and r[1] is not None]
        how = ("stopped", 0, off[0][1]) if off else how
    end = min(len(truth) - 1, round(how[2] / DT) - 20)
    off = (believed - believed[i0]) - (truth - truth[i0])
    runs = rec.runs()
    marks = [(what, round(t - go, 1), float(off[min(end, round(t / DT))])) for t, what in rec.notes.get("marks", [])]
    return {"robot": number, "how": how[0], "seconds": how[2] - go, "end": float(off[end]), "most": float(np.abs(off[i0:end + 1]).max()), "marks": marks,
            "fell": bool(np.abs(np.array(rec.truth)[:end, :2] - [p["place"]["roll_balance"], p["place"]["pitch_balance"]]).max() > 30.0) or bool(how[0] == "stopped" and runs and runs[0][2] == 1),
            "minutes": [float(off[min(end, i0 + round(60 * k / DT))]) for k in range(1, 13) if i0 + round(60 * k / DT) <= end],
            "told": [(round(t - go, 1), n, a, b) for t, n, a, b in rec.told if n in (2, 30)], "truth": float(truth[end] - truth[i0]), "warm": way * warm}


def prepare(library: str, told) -> None:
    import delay_proof
    import monte_carlo

    delay_proof.prepare(library, monte_carlo.SLACK)
    if told is not None:           # the gyro's scale as the app tells it after each connection (command 66), kept over a power-on of the simulated chip
        lib = monte_carlo.FIRMWARE[0].lib
        power_on = lib.sim_power_on

        def on() -> None:
            power_on()
            lib.attitude_scale_set(int(told[0]), int(told[1]))
        monte_carlo.FIRMWARE[0].power_on = on


def simulated(world: str = "play", robots: int = 16, hold: int = 5, warm: float = 4.0, knocks: int = 6, told=(15, 0), scale: float = 0.0, run: str = "A", first: int = 7000, rests: int = 1,
              defines: tuple[str, ...] = (), build: str = "model-forward", flight: int = 10, say=print) -> dict:
    import day
    import delay_budget
    import workers
    from monte_carlo import fwcore

    library = str(fwcore.build(fwcore.FW / "build" / build, *(f"-D{d}" for d in defines)))
    runs = day.FLIGHT11 if flight == 11 else day.FLIGHT10            # (flight 11's runs turn as far left as right)
    name = next(k for k in runs if k.startswith(run))
    steps = [({"hold": hold} if "hold" in s and hold is not None else s) for s in runs[name]]
    late = delay_budget.budget()["expected_us"] / 1000
    tasks = [(name, steps, first + n, late, world, hold, warm, knocks, told, scale, 720.0, rests) for n in range(robots)]
    with workers.Pool(initializer=prepare, initargs=(library, told)) as pool:
        rows = pool.map(one, tasks, chunksize=1)
    end, most = np.abs([r["end"] for r in rows]), np.array([r["most"] for r in rows])
    out = {"end": float(np.median(end)), "end9": float(np.percentile(end, 90)), "worst": float(end.max()), "most": float(np.median(most)), "fell": sum(r["fell"] for r in rows),
           "whole": sum(r["how"] == "whole" for r in rows), "within5": int((end <= 5.0).sum()), "robots": robots, "rows": rows}
    say(f"{world}, flight {flight}'s run {run}, set {hold}, {'the first run after switch-on' if not rests else f'after {rests} run(s) of {BEFORE:.0f} s and a rest'}, the gyro warms by {warm:g} deg, {knocks} knocks, told {told}, its scale {scale:g}: believed against true after {np.median([r['seconds'] for r in rows]):.0f} s: "
        f"{out['end']:.1f} deg off in the middle, 9 in 10 within {out['end9']:.1f}, worst {out['worst']:.1f}; within 5 deg {out['within5']} of {robots}; at its worst in the run {out['most']:.1f}; "
        f"whole {out['whole']}, fell {out['fell']}")
    return out


def hands(say=print) -> dict:
    """The motors off, in the hands: stood up, rolled onto its side, turned there by 50 deg about the vertical, rolled back and stood up again. The attitude filter alone
    (the firmware's own C code), a perfect sensor: what the heading says with the hold's set 5 (the sum that leaves out the turn about the axle) and with set 7."""
    import ctypes

    from monte_carlo import fwcore

    lib = ctypes.CDLL(str(fwcore.build(fwcore.FW / "build" / "model-forward")))
    out = {}
    for name, on in (("set 5", 0), ("set 7", 1)):
        lib.sim_power_on()
        lib.attitude_forward(on)
        R = np.eye(3)                                  # the body's axes in the room: x backward, y right, z up
        got = (ctypes.c_int32 * 3)()
        moves = [((0, 0, 0), 3.0), ((90, 0, 0), 1.0), ((0, 0, 0), 0.5), ((0, 50, 0), 1.0), ((0, 0, 0), 0.5), ((-90, 0, 0), 1.0), ((0, 0, 0), 2.0)]   # deg/s about the body's x, y, z; s
        for rate, seconds in moves:
            w = np.radians(rate)
            for _ in range(round(seconds / DT)):
                a = np.linalg.norm(w) * DT
                if a > 0:
                    k = w / np.linalg.norm(w)
                    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
                    R = R @ (np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K)
                up = R.T @ np.array([0.0, 0.0, 1.0])
                raw = (ctypes.c_int32 * 6)(*[round(16.4 * x) for x in rate], *[round(16384 * x) for x in up])
                lib.sim_attitude(raw, 0, 0, got)
        f = -R[:, 0]
        true = math.degrees(math.atan2(f[1], f[0])) - 180.0
        out[name] = (got[2] / 100.0, wrap(true))
        say(f"{name}: lying on its side it is turned by {wrap(true):+.0f} deg about the vertical; the heading says {got[2] / 100.0:+.1f}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=("flown", "sim", "hands"))
    ap.add_argument("--world", default="play")
    ap.add_argument("--robots", type=int, default=16)
    ap.add_argument("--set", type=int, default=None, help="the hold's set for every block (default: the run's own)")
    ap.add_argument("--warm", type=float, default=4.0)
    ap.add_argument("--knocks", type=int, default=6)
    ap.add_argument("--told", default="15,0")
    ap.add_argument("--flight", type=int, default=10, help="10: flight 10's long runs (A, B, C); 11: flight 11's")
    ap.add_argument("--scale", type=float, default=0.0)
    ap.add_argument("--run", default="A")
    ap.add_argument("--rests", type=int, default=1, help="runs and rests before the run that is measured (0: the first run after switch-on)")
    ap.add_argument("--define", action="append", default=[])
    ap.add_argument("--build", default="model-forward")
    ap.add_argument("--each", action="store_true", help="every robot's line")
    args = ap.parse_args()
    began = time.time()
    if args.what == "flown":
        flown()
        return 0
    if args.what == "hands":
        hands()
        return 0
    told = None if args.told in ("", "none") else tuple(int(x) for x in args.told.split(","))
    out = simulated(args.world, args.robots, args.set, args.warm, args.knocks, told, args.scale, args.run, rests=args.rests, defines=tuple(args.define), build=args.build, flight=args.flight)
    if args.each:
        for r in out["rows"]:
            print(f"  robot {r['robot']}: {r['how']} after {r['seconds']:.0f} s, warms {r['warm']:+.0f}; off at the end {r['end']:+.1f}, minute by minute " + " ".join(f"{x:+.1f}" for x in r["minutes"]))
    print(f"{time.time() - began:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
