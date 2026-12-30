# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How long does a leg take, and how hard does it stop? F25, after flight 9's run 4 (a leg of 1.46 m: 1.3 s to speed up, 3.2 s to brake). SIMULATED; nothing here talks to a robot.

    python algorithm/live/brake.py 100 --sets 4,5                 # 100 robots up to 20 % off on each judge (play with params.json, play with params-flight9.json)
    python algorithm/live/brake.py 30 --worlds play9 --name study

Each robot is stood up under the sprint (driving law 3) and gets, one after the other from standing:
    the leg     a drive by distance of 28 quarter turns (1.46 m): s from the order until it stands at its end (the wheel within 5 cm of where it comes to rest and slower than 0.05 m/s,
                half a second after the firmware calls the order done), s to speed up (to nine tenths of the speed it cruises at), s to brake (from the last tick at that speed), the lean while it brakes, how far past its goal it rolls
    the stop    forward by 40 quarter turns, and at 0.5 m/s (or after 2.6 s) back by 20: s from that order until the wheel stands for the first time, the most it leans, how far it rolls on
    falls       in either
"""
from __future__ import annotations

import argparse

import numpy as np

import bench
import build
import workers
from bench import C, DT, M

QUARTER = 3117 / 4 * M
MPS = M / DT
FLAG_HOMING = 16384


def smooth(v: np.ndarray, n: int = 10) -> np.ndarray:
    return np.convolve(v, np.ones(n) / n, mode="same")


def leg(f: bench.Flight, quarters: int = 28) -> dict:
    f.order(0x65, quarters)
    log = f.run(round(9.0 / DT))
    if f.over or len(log) < 400:
        return {"fell": bench.fell(log), "over": True}
    way = (log[:, C["way"]] - log[0, C["way"]]) * M
    v = smooth(log[:, C["v"]]) * MPS
    goal = quarters * QUARTER
    busy = int(np.argmax(~(log[40:, C["flags"]].astype(int) & FLAG_HOMING > 0)) + 40)       # the firmware calls the order done
    rest = float(way[min(len(way) - 1, busy + 100)])                                          # where it stands half a second after that
    there = np.nonzero((np.abs(way[:busy + 100] - rest) > 0.03) | (np.abs(v[:busy + 100]) > 0.05))[0]
    end = int(there[-1]) + 1 if len(there) else 0
    middle = (way > goal / 3) & (way < 2 * goal / 3)
    top = float(np.median(v[middle])) if middle.any() else float(v.max())
    up = int(np.argmax(v >= 0.9 * top))
    down = int(np.nonzero(v[:end + 1] >= 0.9 * top)[0][-1]) if (v[:end + 1] >= 0.9 * top).any() else end
    pitch = log[:, C["pitch"]] - np.median(log[-200:, C["pitch"]])
    # F26, to hold against the physical limit (algorithm/limit.py: from a speed, upright, to standing upright): the whole stop. It begins when the body begins to tip
    # back (the last tick it was within half a degree of its lean in the middle of the leg) and is over when the robot first stands for a quarter of a second: slower than 0.05 m/s
    # and within 1.5 deg of where it will stand.
    cruise = float(np.median(pitch[middle])) if middle.any() else 0.0
    deepest = max(0, down - 100) + int(np.argmin(pitch[max(0, down - 100):end + 40]))        # where it leans back most
    tips = np.nonzero(pitch[:deepest + 1] >= cruise - 0.5)[0]
    begin = int(tips[-1]) if len(tips) else down
    calm = np.convolve(((np.abs(v) <= 0.05) & (np.abs(pitch) <= 1.5)).astype(float), np.ones(50), mode="full")[49:]   # calm[k] = 50: so it is from k on for a quarter of a second
    stands = np.nonzero(calm[deepest:] >= 50)[0]
    upright = deepest + int(stands[0]) if len(stands) else len(v)
    return {"fell": bench.fell(log), "over": False, "stops": max(0, upright - begin) * DT, "stops_from": float(v[begin]), "s": end * DT, "up": up * DT, "brake": (end - down) * DT, "top": top, "peak": float(v.max()), "lean": float(-pitch[down:end + 40].min()) if end > down else 0.0,
            "lean_up": float(pitch[:up + 40].max()), "past": float(100 * (way.max() - goal)), "off": float(100 * (rest - goal)), "busy": busy * DT, "ends": float(100 * (way[-1] - goal))}


def stop(f: bench.Flight) -> dict:
    f.order(0x65, 40)
    first = []
    for _ in range(52):
        first.append(f.run(10))
        if f.over or first[-1][:, C["v"]].mean() * MPS >= 0.5:
            break
    first = np.concatenate(first)
    if f.over:
        return {"fell": bench.fell(first), "over": True}
    f.order(0x65, -20)
    log = f.run(round(6.0 / DT))
    whole = np.concatenate([first, log])
    if f.over or len(log) < 100:
        return {"fell": bench.fell(whole), "over": True}
    v = log[:, C["v"]] * MPS
    stands = int(np.argmax(smooth(v, 4) <= 0.0)) if (smooth(v, 4) <= 0.0).any() else len(v)
    half = int(np.argmax(v <= 0.5 * v[0]))
    pitch = log[:, C["pitch"]] - np.median(first[:40, C["pitch"]])
    back = int(np.argmax(smooth(v) <= -0.08)) if (smooth(v) <= -0.08).any() else len(v)
    return {"fell": bench.fell(whole), "over": False, "from": float(first[-10:, C["v"]].mean() * MPS), "s": stands * DT, "half": half * DT, "lean": float(-pitch[:stands + 60].min()), "on": float(100 * (log[:stands + 1, C["way"]].max() - log[0, C["way"]]) * M),
            "back": back * DT, "swing": float(pitch[stands:stands + 300].max()), "reached": (len(first)) * DT}


def one(job: tuple) -> dict:
    library, kind, number, hold = job
    f = bench.Flight(library, kind, number)
    f.up(4.0, hold, 1, 3)
    for quarters in (16, -16):          # the first drive after switch-on: set 5 flies it as set 4 does, and learns its own lean in it (control.c, ride_learns)
        f.order(0x65, quarters)
        f.run(1100)
    out = {"robot": number}
    if f.over:
        return {"robot": number, "leg": {"fell": True, "over": True}, "stop": {"fell": True, "over": True}}
    kept = f.keep()
    out["leg"] = leg(f)
    f.back(kept)
    out["stop"] = stop(f)
    return out


def mid(rows: list[dict], key: str, digits: int = 2) -> str:
    v = [r[key] for r in rows if not r.get("over") and key in r]
    return "-" if not v else f"{np.median(v):.{digits}f} ({np.percentile(v, 90):.{digits}f})"


def measure(library: str, kind: str, hold: int, robots: int, first: int = 1, pool=None) -> dict:
    jobs = [(library, kind, first + i, hold) for i in range(robots)]
    made = pool.map(one, jobs) if pool is not None else [one(j) for j in jobs]
    legs, stops = [m["leg"] for m in made], [m["stop"] for m in made]
    return {"legs": legs, "stops": stops, "fell": sum(x["fell"] for x in legs) + sum(x["fell"] for x in stops), "runs": 2 * len(made),
            "leg_s": float(np.median([x["s"] for x in legs if not x["over"]] or [99.0])), "stop_s": float(np.median([x["s"] for x in stops if not x["over"]] or [99.0])),
            "leg_s_9": float(np.percentile([x["s"] for x in legs if not x["over"]] or [99.0], 90)), "stop_s_9": float(np.percentile([x["s"] for x in stops if not x["over"]] or [99.0], 90)),
            "past_9": float(np.percentile([x["past"] for x in legs if not x["over"]] or [99.0], 90)), "top": float(np.median([x["top"] for x in legs if not x["over"]] or [0.0]))}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", type=int, nargs="?", default=30)
    ap.add_argument("--worlds", default=",".join(bench.JUDGES))
    ap.add_argument("--sets", default="4,5")
    ap.add_argument("--name", default="live")
    ap.add_argument("--first", type=int, default=1)
    args = ap.parse_args()
    library = str(build.library(args.name))
    print("SIMULATED; the middle robot (9 in 10 within)")
    with workers.Pool() as pool:
        for kind in args.worlds.split(","):
            for hold in (int(x) for x in args.sets.split(",")):
                m = measure(library, kind, hold, args.robots, args.first, pool)
                legs, stops = m["legs"], m["stops"]
                print(f"{kind} set {hold}: fell {m['fell']} of {m['runs']}\n"
                      f"    the leg of 1.46 m: {mid(legs, 's')} s; speeds up {mid(legs, 'up')} s leaning {mid(legs, 'lean_up', 1)} deg, cruises at {mid(legs, 'top')} m/s (the wheel's peak {mid(legs, 'peak')}), brakes {mid(legs, 'brake')} s leaning {mid(legs, 'lean', 1)} deg; "
                      f"furthest {mid(legs, 'past', 1)} cm past its goal, stands {mid(legs, 'off', 1)} cm from it (after 9 s: {mid(legs, 'ends', 1)}); the order is over after {mid(legs, 'busy')} s\n"
                      f"    the stop from {mid(stops, 'from')} m/s (reached after {mid(stops, 'reached')} s): stands after {mid(stops, 's')} s, half its speed after {mid(stops, 'half')} s, leans {mid(stops, 'lean', 1)} deg, rolls on {mid(stops, 'on', 0)} cm, "
                      f"0.08 m/s back after {mid(stops, 'back')} s, swings forward {mid(stops, 'swing', 1)} deg after it", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
