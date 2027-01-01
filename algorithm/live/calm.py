# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Silk: the push out of the calm, counted in simulated runs as flight 13's recordings were (docs/research/data-pack/scripts/shoves.py). SIMULATED.

    python algorithm/live/calm.py [robots] [--world play11,play10] [--sets 9,10] [--seconds 300] [--show N]

A run is what a flight day is made of: drives by distance of 31 to 156 cm out and back under the three driving laws, quarter and half turns, and 6 s of standing after
each; the fence is told. Counted, from rows at 50 a second as the app records them:

  a push out of the calm   for half a second the wheel goes less than 1.5 counts a tick in the mean, the body turns front to back less than 12 deg/s (rms) and the command
                           stays under 1,500 PWM; within the next 0.35 s the command passes 2,500; and no order was sent from 1.0 s before it to 0.65 s after
  calm                     the seconds in which the first three hold: what a push is counted against (flight 13: 33 in 838 s)
  jagged                   standing seconds in which the command flips four times or more (algorithm/standing.py; flight 13: 2 %)
  a wheel above 50         the share of the standing time in which A or B turns faster than 50, as quiet.py counts it for flown and simulated rows alike (flight 13: 12 %)
  the place                how far from the order's mark the wheel stands when the drive is called done, and 5 s later

The owner, F30: "If it stands calmly within 6 cm, it stays there and moves the mark, or creeps. Let the belt go softly, not all at once. Goal: 3 or fewer in 800 s, jagged
standing under 2 %, a wheel above 50 under 5 % of the standing time."
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import bench
import fence
import quiet
import standing
from bench import C

GO, TURN, HOME, LAW = 0x65, 0x10, 0x64, 0x63
DRIVES, TURNS = 16384, 32
NOTE_GONE = 14
# (driving law, quarter turns out, and back)
LEGS = ((1, 16, -16), (3, 16, -16), (2, 6, -6), (3, 30, -30), (1, 10, -10), (3, 24, -24), (2, 16, -16), (3, 8, -8))


def S(value: int) -> int:
    return value & 0xFFFF


def shoves(log: np.ndarray, orders: list[int]) -> tuple[list[dict], float]:
    """the data pack's count, on every fourth tick"""
    rows = log[3::4]
    t = np.arange(len(rows)) * 0.02
    v, u, pitch = rows[:, C["v"]], rows[:, C["pwm_c"]], rows[:, C["pitch"]]
    rate = np.diff(pitch, prepend=pitch[0]) / 0.02
    sent = np.array(orders, float) * bench.DT
    out, calm, last = [], 0.0, -9.0
    for i in range(25, len(t) - 18):
        w = slice(i - 25, i)
        if np.abs(v[w]).mean() > 1.5 or np.sqrt((rate[w] ** 2).mean()) > 12 or np.abs(u[w]).max() > 1500:
            continue
        calm += 0.02
        n = slice(i, i + 18)
        if np.abs(u[n]).max() < 2500 or t[i] - last < 1.5 or ((sent > t[i] - 1.0) & (sent < t[i] + 0.65)).any():
            continue
        j = i + int(np.argmax(np.abs(u[n]) > 2500))
        m = slice(j, min(len(t), j + 75))
        before = sent[sent < t[i]]
        out.append({"t": float(t[j]), "after": float(t[j] - before[-1]) if len(before) else -1.0, "command": int(u[m][np.argmax(np.abs(u[m]))]), "way_cm": float(np.ptp(np.cumsum(v[m])) * 4 * 0.006652),
                    "lean": float(np.ptp(pitch[m]))})
        last = t[j]
    return out, calm


def one(job: tuple) -> dict:
    library, kind, number, hold, seconds = job
    f = bench.Flight(library, kind, number)
    f.run(100)
    fence.tell(f)
    logs = [f.up(3.0, hold=hold, turn=2, drive=1), f.run(400)]
    orders: list[int] = []
    places: list[tuple[float, float]] = []

    def now() -> int:
        return sum(len(x) for x in logs)

    def order(code: int, arg: int) -> None:
        orders.append(now())
        f.order(code, arg)

    def run(s: float) -> None:
        logs.append(f.run(round(s / bench.DT)))

    def until(flag: int, most: float) -> None:
        run(0.4)
        for _ in range(round(most / 0.1)):
            if f.over or not int(logs[-1][-1, C["flags"]]) & flag:
                break
            run(0.1)

    k, law = 0, 1
    while now() * bench.DT < seconds and not f.over:
        want, out, back = LEGS[k % len(LEGS)]
        k += 1
        if want != law:
            f.order(LAW, 2 << 4 | want)
            run(0.3)
            law = want
        for quarters in (out, back):
            x0 = float(logs[-1][-1, C["x"]])
            order(GO, S(quarters))
            until(DRIVES, 20)
            at = float(logs[-1][-1, C["x"]]) if len(logs[-1]) else x0
            run(6.0)
            if not f.over:
                goal = x0 + quarters * 0.052
                places.append((100 * (at - goal), 100 * (float(logs[-1][-1, C["x"]]) - goal)))
        if k % 2 == 0 and not f.over:
            for deg in (90, -90) if k % 4 else (180, -180):
                order(TURN, S(10 * deg))
                until(TURNS, 20)
                run(6.0)
        if k % 4 == 0 and not f.over:
            order(HOME, 0)
            until(DRIVES, 30)
            run(5.0)
    log = np.concatenate([x for x in logs if len(x)])[1600:]
    found, calm = shoves(log, [o - 1600 for o in orders])
    st = standing.of(log[:, C["pwm_c"]], log[:, C["v"]], log[:, C["pitch"]])
    q = quiet.shares(*quiet.rows50(log))
    return {"kind": kind, "number": number, "hold": hold, "shoves": found, "calm": calm, "jagged": st["jagged"], "stood": st["seconds"], "fell": bench.fell(log), "over": f.over,
            "above": q["above"], "stands": q["stands"], "places": places, "seconds": len(log) * bench.DT,
            "fences": int(((log[:, C["note"]] == fence.NOTE_FENCE) & (np.roll(log[:, C["note"]], 1) != fence.NOTE_FENCE)).sum())}


def measure(worlds, sets, robots, seconds=300.0, first=7000, say=print, show=0) -> list[dict]:
    from workers import Pool

    import build

    library = str(build.build("live"))
    began = time.time()
    with Pool() as pool:
        rows = pool.map(one, [(library, w, first + i, h, seconds) for w in worlds for h in sets for i in range(robots)], chunksize=1)
    say(f"SIMULATED. {robots} robots a world ({', '.join(worlds)}), {seconds:.0f} s each: drives by distance out and back, turns, 6 s of standing after each")
    say(f"{'set':>4} {'pushes out of the calm':>23} {'in 800 s of calm':>17} {'after a drive':>14} {'jagged':>8} {'a wheel above 50':>17} {'off its mark when done, 5 s later (median, 9 in 10)':>52} {'fell':>5} {'stopped':>8}")
    for h in sets:
        x = [r for r in rows if r["hold"] == h]
        n, calm = sum(len(r["shoves"]) for r in x), sum(r["calm"] for r in x)
        after = sum(1 for r in x for s in r["shoves"] if 0 <= s["after"] < 8.0)
        places = np.abs(np.array([p for r in x for p in r["places"]] or [(0.0, 0.0)]))
        say(f"{h:>4} {n:>10} in {calm:>6.0f} s {800 * n / max(1.0, calm):>17.1f} {after:>14} {100 * sum(r['jagged'] for r in x) / max(1, sum(r['stood'] for r in x)):>7.1f}% "
            f"{100 * sum(r['above'] for r in x) / max(1.0, sum(r['stands'] for r in x)):>16.1f}% {np.median(places[:, 0]):>22.1f} {np.percentile(places[:, 0], 90):>5.1f} cm, {np.median(places[:, 1]):>5.1f} {np.percentile(places[:, 1], 90):>5.1f} cm "
            f"{sum(r['fell'] for r in x):>5} {sum(r['over'] and not r['fell'] for r in x):>8}", flush=True)
        if show:
            for r in x[:show]:
                say(f"        robot {r['number']}: " + "; ".join(f"at {s['t']:.0f} s, {s['after']:.1f} s after an order, command {s['command']}, {s['way_cm']:.1f} cm, lean {s['lean']:.1f}" for s in r["shoves"][:10]))
    say(f"   {len(rows)} runs, {time.time() - began:.0f} s")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", nargs="?", type=int, default=16)
    ap.add_argument("--world", default="play11,play10")
    ap.add_argument("--sets", default="9,10")
    ap.add_argument("--seconds", type=float, default=300.0)
    ap.add_argument("--show", type=int, default=0)
    args = ap.parse_args()
    measure(args.world.split(","), [int(x) for x in args.sets.split(",")], args.robots, args.seconds, show=args.show)
    return 0


if __name__ == "__main__":
    sys.exit(main())
