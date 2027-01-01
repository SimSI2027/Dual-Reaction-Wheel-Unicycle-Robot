# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Quiet while it stands (3.8.0, F29, part 6): the reaction wheels while the robot stands between moves. SIMULATED; nothing here talks to a robot.

    LIVE_BATTERY=1 python algorithm/live/quiet.py [robots] [--sets 8,9] [--world play11]

The firmware's own C code on simulated robots, through the moves of a flight day with five seconds of standing after each: a drive out and back, turns on
the spot by 90, 180 and 360 deg both ways, a curve, a hard stop. Measured as on the flown data (docs/research/data-pack, flight 12: a wheel above 50 for
9.7 % of the standing time, A - B swaying for 12.7 %): "standing" is every second in which the drive wheel rolls at 2 counts a tick or less and the body
turns slower than 12 deg/s; of that time, the share with a wheel above 50 units, the share in which A - B is more than 15 from its own mean over 6 s (the
slow sway), and how far the heading crept while the wheels were let down.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import bench
from bench import C, Flight

MOVES = ((0x65, 16), (0x65, -16), (0x10, 900), (0x10, -900), (0x10, 1800), (0x10, -1800), (0x10, 3600), (0x10, -3600), (0x65, 24), (0x65, -24), (0x10, 900), (0x10, 900), (0x10, -1800))


def shares(t, yaw, drive, a, b) -> dict:
    """Of rows 50 a second, flown or simulated: the standing time, and of it the time with a wheel above 50 and with A - B swaying."""
    dt = 0.02
    n = round(1.0 / dt)
    still = (np.abs(drive) <= 2.0) & (np.abs(np.gradient(yaw, t)) < 12.0)
    stand = np.convolve(still.astype(float), np.ones(n) / n, mode="same") > 0.98
    m = round(6.0 / dt)
    diff = a - b
    sways = np.abs(diff - np.convolve(diff, np.ones(m) / m, mode="same")) > 15.0 if len(diff) >= m else np.zeros(len(diff), bool)
    high = (np.abs(a) > 50.0) | (np.abs(b) > 50.0)
    crept = [abs(yaw[j] - yaw[i]) for i, j in stretches(stand) if j - i > 50]
    return {"stands": float(stand.sum() * dt), "above": float((stand & high).sum() * dt), "sways": float((stand & sways).sum() * dt), "crept": float(np.median(crept)) if crept else 0.0}


def rows50(log: np.ndarray):
    """The simulated ticks as the fast data gives them: 50 rows a second, the wheels' speeds as the mean of four ticks, the angles as they are."""
    k = len(log) // 4 * 4
    mean = lambda name: log[:k, C[name]].reshape(-1, 4).mean(axis=1)  # noqa: E731
    return np.arange(k // 4) * 0.02, log[3:k:4, C["yaw"]], mean("v"), mean("a"), mean("b")


def flown() -> dict:
    """Flight 12's runs in the data pack, measured the same way."""
    import gzip

    total = {"stands": 0.0, "above": 0.0, "sways": 0.0}
    for path in sorted((Path(__file__).resolve().parents[2] / "docs/research/data-pack/incoming/2026-12-31-a/runs").glob("*.csv.gz")):
        with gzip.open(path, "rt") as handle:
            d = np.genfromtxt(handle, delimiter=",", names=True)
        if d.size < 800:
            continue
        x = shares(d["t"], d["yaw"], np.nan_to_num(d["drive"], nan=99.0), np.nan_to_num(d["fly_a"]), np.nan_to_num(d["fly_b"]))
        for key in total:
            total[key] += x[key]
    return total


def one(task) -> dict:
    library, world, number, hold, turn = task
    f = Flight(library, world, number)
    f.up(5.0, hold=hold, turn=turn, drive=3)
    logs = []
    for code, arg in MOVES:
        if f.over:
            break
        f.order(code, arg & 0xFFFF)
        logs.append(f.run(round((13.0 if code == 0x10 and abs(arg) > 1800 else 9.0 if code == 0x10 and abs(arg) > 900 else 7.0) / bench.DT)))
    log = np.concatenate([x for x in logs if len(x)]) if any(len(x) for x in logs) else np.zeros((0, len(C)))
    if len(log) < 2000:
        return {"world": world, "hold": hold, "fell": True, "stands": 0.0, "above": 0.0, "sways": 0.0, "crept": 0.0}
    return {"world": world, "hold": hold, "fell": bool(f.over), **shares(*rows50(log))}


def stretches(mask: np.ndarray) -> list[tuple[int, int]]:
    edges = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return [(int(i), int(j) - 1) for i, j in zip(edges[::2], edges[1::2])]


def measure(worlds, sets, robots, say=print, turn=1) -> list[dict]:
    import build
    from workers import Pool

    library = str(build.build("live"))
    began = time.time()
    with Pool() as pool:
        rows = pool.map(one, [(library, w, 7000 + i, h, turn) for w in worlds for h in sets for i in range(robots)], chunksize=2)
    x = flown()
    say(f"FLOWN, flight 12 (set 8): standing {x['stands']:.0f} s; a wheel above 50 for {100 * x['above'] / x['stands']:.1f} % of it, A - B sways for {100 * x['sways'] / x['stands']:.1f} %")
    say(f"SIMULATED. Standing after each of {len(MOVES)} moves, {robots} robots a set, turning law {turn}")
    for w in worlds:
        for h in sets:
            x = [q for q in rows if (q["world"], q["hold"]) == (w, h)]
            stands = sum(q["stands"] for q in x)
            say(f"{w} set {h}: standing {stands / max(1, len(x)):.0f} s a robot; a wheel above 50 for {100 * sum(q['above'] for q in x) / max(1.0, stands):.1f} % of it,"
                f" A - B sways for {100 * sum(q['sways'] for q in x) / max(1.0, stands):.1f} %; the heading creeps {np.median([q['crept'] for q in x]):.1f} deg as it stands; fell {sum(q['fell'] for q in x)} of {len(x)}", flush=True)
    say(f"   {len(rows)} flights, {time.time() - began:.0f} s")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", nargs="?", type=int, default=24)
    ap.add_argument("--sets", default="8,9")
    ap.add_argument("--world", default="play11")
    ap.add_argument("--turn", type=int, default=1, help="the turning law: 1 the steady one, 3 the fast spin")
    args = ap.parse_args()
    measure(args.world.split(","), [int(x) for x in args.sets.split(",")], args.robots, turn=args.turn)
    return 0


if __name__ == "__main__":
    sys.exit(main())
