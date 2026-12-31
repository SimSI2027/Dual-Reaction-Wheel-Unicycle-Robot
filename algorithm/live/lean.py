# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Lean as the way to move, front to back (the owner's order F28): how hard the sets lean, how soon they stand, and how often the guard takes the robot back.

    python algorithm/live/lean.py [robots] [--sets 7,8] [--worlds play10,play11] [--name live] [--who]

Each robot is switched on, drives 83 cm out and back once (its first drive: it learns its own lean there), and then, each from the same state:

    the leg         1.46 m, standing to standing (brake.py's measure)
    the hard stop   at 0.5 m/s the order to turn back (brake.py's measure): how soon it stands, how far it leans
    the long lean   rolling back at its top speed it is ordered forward: from that order until it rolls forward at 0.45 m/s. One steady lean and one steady
                    acceleration is the goal: the time, the lean in the middle half of it, and how much that lean moves (deg, largest less smallest)
    standing        eight seconds after the drives: jagged seconds (standing.py), how the body and the wheel move, and the command's jumps from tick to tick
    take-backs      how often the guard gave the robot to the old law (note 25) in all of it, and falls

SIMULATED, on the worlds with the belt's play (bench.py: play10 and play11 are flights 10's and 11's fits).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import bench  # noqa: E402
import brake  # noqa: E402
import build  # noqa: E402
import standing  # noqa: E402
import workers  # noqa: E402
from bench import C, DT, M  # noqa: E402

MPS = M / DT
PARTS = ("leg", "stop", "long", "stands")


def long_lean(f: bench.Flight) -> dict:
    f.order(0x65, -40)
    first = []
    for _ in range(60):
        first.append(f.run(10))
        if f.over or first[-1][:, C["v"]].mean() * MPS <= -0.55:
            break
    first = np.concatenate(first)
    if f.over:
        return {"fell": bench.fell(first), "over": True}
    f.order(0x65, 40)
    log = f.run(round(4.0 / DT))
    if f.over or len(log) < 100:
        return {"fell": bench.fell(np.concatenate([first, log])), "over": True}
    v = brake.smooth(log[:, C["v"]], 4) * MPS
    v0 = float(first[-10:, C["v"]].mean() * MPS)
    there = int(np.argmax(v >= 0.45)) if (v >= 0.45).any() else len(v) - 1
    pitch = log[:, C["pitch"]] - np.median(first[:40, C["pitch"]])
    a, b = int(np.argmax(v >= v0 + 0.25 * (0.45 - v0))), int(np.argmax(v >= v0 + 0.75 * (0.45 - v0)))
    mid = pitch[a:max(a + 2, b)]
    return {"fell": False, "over": False, "from": v0, "s": there * DT, "lean": float(np.median(mid)), "moves": float(np.ptp(mid)), "most": float(pitch[:there + 1].max()),
            "acc": (0.45 - v0) / max(DT, there * DT), "reached": bool((v >= 0.45).any())}


def stands(f: bench.Flight) -> dict:
    """Eight seconds of standing after the drives: standing.py's measures (jagged seconds, the body's rate, how far the wheel rocks), and the command's jumps from tick to tick."""
    log = f.run(round(8.0 / DT))
    if f.over or len(log) < 1600:
        return {"fell": bench.fell(log), "over": True}
    st = standing.of(log[:, C["pwm_c"]], log[:, C["v"]], log[:, C["pitch"]])
    jump = np.abs(np.diff(log[:, C["pwm_c"]]))
    return {"fell": False, "over": False, "seconds": st["seconds"], "jagged": st["jagged"], "rate": st["rate"], "rock": st["rock_mm"], "jump": float(np.mean(jump)), "jump_90": float(np.quantile(jump, 0.9)),
            "swing": float(np.ptp(log[:, C["pitch"]]))}


def one(job: tuple) -> dict:
    library, kind, number, hold = job
    f = bench.Flight(library, kind, number)
    f.up(4.0, hold, 1, 3)
    for quarters in (16, -16):
        f.order(0x65, quarters)
        f.run(1100)
    if f.over:
        gone = {"fell": True, "over": True}
        return {"robot": number, "leg": gone, "stop": gone, "long": gone, "stands": gone, "took_back": f.took_back}
    kept = f.keep()
    out = {"robot": number, "leg": brake.leg(f)}
    f.back(kept)
    out["stop"] = brake.stop(f)
    f.back(kept)
    out["long"] = long_lean(f)
    f.back(kept)
    out["stands"] = stands(f)
    out["took_back"] = f.took_back
    return out


def measure(library: str, kind: str, hold: int, robots: int, first: int = 1, pool=None) -> dict:
    jobs = [(library, kind, n, hold) for n in range(first, first + robots)]
    rows = pool.map(one, jobs) if pool else [one(j) for j in jobs]
    out = {"robots": robots, "took_back": sum(r["took_back"] for r in rows), "rows": rows}
    for part in PARTS:
        whole = [r[part] for r in rows if not r[part]["over"]]
        out[part] = {"fell": sum(r[part]["fell"] for r in rows), "ended": sum(r[part]["over"] for r in rows), "whole": whole}
    return out


def mid(rows: list, key: str, digits: int = 2, nine: bool = True) -> str:
    if not rows:
        return "-"
    x = np.array([r[key] for r in rows], float)
    return f"{np.median(x):.{digits}f}" + (f" ({np.quantile(x, 0.9):.{digits}f})" if nine else "")


def say(kind: str, hold: int, m: dict) -> str:
    leg, stop, lng, st = (m[part]["whole"] for part in PARTS)
    fell, ended = sum(m[part]["fell"] for part in PARTS), sum(m[part]["ended"] for part in PARTS)
    sec, jag = sum(r["seconds"] for r in st), sum(r["jagged"] for r in st)
    return (f"{kind} set {hold}: fell {fell} and ended {ended - fell} otherwise of {len(PARTS) * m['robots']}; the guard took it back {m['took_back']} times\n"
            f"    the leg of 1.46 m: over after {mid(leg, 'busy')} s, cruises at {mid(leg, 'top')} m/s, speeds up leaning {mid(leg, 'lean_up', 1)} deg, brakes leaning {mid(leg, 'lean', 1)} deg, "
            f"furthest {mid(leg, 'past', 1)} cm past, stands {mid(leg, 'off', 1)} cm off (after 9 s {mid(leg, 'ends', 1)})\n"
            f"    the hard stop from {mid(stop, 'from')} m/s: stands after {mid(stop, 's')} s leaning {mid(stop, 'lean', 1)} deg, rolls on {mid(stop, 'on', 0)} cm\n"
            f"    the long lean from {mid(lng, 'from')} m/s back to 0.45 forward: {mid(lng, 's')} s, {sum(r['reached'] for r in lng)} of {len(lng)} got there; leans {mid(lng, 'lean', 1)} deg in the middle, "
            f"moving {mid(lng, 'moves', 1)} deg, most {mid(lng, 'most', 1)} deg\n"
            f"    standing 8 s: jagged {jag} of {sec} s ({100 * jag / max(1, sec):.1f} %), the body's rate {mid(st, 'rate', 1)} deg/s, the wheel rocks {mid(st, 'rock', 1)} mm, the body swings {mid(st, 'swing', 1)} deg, "
            f"the command jumps {mid(st, 'jump', 0)} PWM a tick, in 1 of 10 ticks {mid(st, 'jump_90', 0)}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("robots", type=int, nargs="?", default=24)
    ap.add_argument("--worlds", default="play10,play11")
    ap.add_argument("--sets", default="7,8")
    ap.add_argument("--name", default="live")
    ap.add_argument("--first", type=int, default=1, help="the first robot's number")
    ap.add_argument("--who", action="store_true", help="name the robots that ended early or were taken back")
    args = ap.parse_args()
    library = str(build.library(args.name))
    with workers.Pool() as pool:
        for kind in args.worlds.split(","):
            for hold in (int(s) for s in args.sets.split(",")):
                m = measure(library, kind, hold, args.robots, first=args.first, pool=pool)
                print(say(kind, hold, m), flush=True)
                if args.who:
                    print("    ended early:", [(r["robot"], part, "fell" if r[part]["fell"] else "stopped") for r in m["rows"] for part in PARTS if r[part]["over"]],
                          "taken back:", [(r["robot"], r["took_back"]) for r in m["rows"] if r["took_back"]], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
