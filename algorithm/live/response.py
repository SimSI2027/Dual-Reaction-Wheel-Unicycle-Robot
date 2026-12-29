# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How fast does the robot do what it is told? Random orders at random moments, whatever its wheels are doing. SIMULATED; nothing here talks to a robot.

    python algorithm/live/response.py 100                          # 100 robots up to 20 % off, 10 orders each: sets 1, 2 and the newest, the model with play
    python algorithm/live/response.py 100 --world old --sets 2,4
    python algorithm/live/response.py 100 --all                    # on all four models

Each robot is stood up, told its laws and its set, and then gets ten orders, one after the other: forward or back held (three in ten each way together with
drives by distance), turns by 45, 90 or 180 deg, a drive by distance of 10 to 25 quarter turns. The next order comes 0 to 1 s after the one before is over, or, three
times in ten, in the middle of it: the newest one must win. The orders are the same for every set.

What is measured, for each order:
    motors   (an order to do what it is doing already acts at once if it goes on doing it)
             s until any motor's command differs by 100 PWM or more from the same flight without the order: the flight is kept, flown on without it, and flown again
             with it, on the same noise. So this is the order's own effect and nothing else
    moves    s until the wheel rolls at 0.08 m/s the way it was told (mean of 0.05 s), or the body has turned by 3 deg the way it was told
    right    the score, orders out of 100: the motors act within 0.1 s, and it does not fall, and
                 held: at 0.08 m/s within 1.0 s, and never again under 60 % of the fastest it had reached (over 0.25 s) before the stick is released
                 by distance: it ends within 6 cm of the distance;   a turn: within 6 deg of the angle   (one that the next order cut off is judged by its start alone)
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

import bench
import build
import workers                         # (algorithm/: bench has put it on the path)
from bench import BACK, C, DT, FORWARD, M, RELEASED

FLAG_TURNING, FLAG_HOMING = 32, 16384
MOVES_AT = 0.08 / M * DT               # counts a tick
MOST_S = 12.0
QUARTER = 3117 / 4 * M                 # m
OTHER = 100.0                          # PWM


def orders(number: int, n: int = 10) -> list[dict]:
    rng = np.random.default_rng(31000 + number)
    out = []
    for _ in range(n):
        kind = rng.choice(["held", "held", "held", "held", "go", "go", "turn", "turn", "turn", "turn"])
        way = int(rng.choice([1, -1]))
        size = {"held": 0, "go": int(rng.integers(10, 26)), "turn": int(rng.choice([45, 90, 90, 180]))}[str(kind)]
        out.append({"kind": str(kind), "way": way, "size": size, "gap": float(rng.uniform(0.0, 1.0)), "cut": bool(rng.random() < 0.3), "after": float(rng.uniform(0.5, 2.0))})
    return out


def give(f: bench.Flight, o: dict) -> None:
    if o["kind"] == "held":
        f.stick(FORWARD if o["way"] > 0 else BACK)
        return
    f.stick(RELEASED)
    f.order(*((0x65, o["way"] * o["size"]) if o["kind"] == "go" else (0x10, o["way"] * o["size"] * 10)))


def fly(task: tuple) -> dict:
    library, kind, number, hold, turn, drive, off = task
    f = bench.Flight(library, kind, number, off)
    logs = [f.up(4.0, hold, turn, drive)]
    rows = []
    cut_off = False
    for o in orders(number):
        if f.over:
            break
        if not cut_off:
            logs.append(f.run(round(o["gap"] / DT)))
            if f.over:
                break
        now = logs[-1][-1] if len(logs[-1]) else logs[-2][-1]
        row = {**o, "wheel": float(max(abs(now[C["a"]]), abs(now[C["b"]]))), "common": float(now[C["a"]] + now[C["b"]]), "opposed": float(now[C["a"]] - now[C["b"]]), "speed": float(now[C["v"]]), "cut_in": cut_off}
        kept = f.keep()
        f.stick(RELEASED)
        without = f.run(400)
        f.back(kept)
        give(f, o)
        start = f.run(400)
        n = min(len(without), len(start))
        differs = np.nonzero(np.abs(start[:n, C["pwm_a"]:C["pwm_c"] + 1] - without[:n, C["pwm_a"]:C["pwm_c"] + 1]).max(1) >= OTHER)[0]
        row["motors"] = float((differs[0] + 1) * DT) if len(differs) else None
        # An order to do what it is doing already asks nothing new of the motors: it acts if it goes on (already at 0.08 m/s that way, or turning that way at 20 deg/s or more)
        row["already"] = bool(o["way"] * now[C["v"]] >= MOVES_AT if o["kind"] != "turn" else o["way"] * now[C["yaw_rate"]] >= 20.0)
        if row["already"] and len(start) and (row["motors"] is None or row["motors"] > 0.1):
            still = o["way"] * start[:20, C["v"] if o["kind"] != "turn" else C["yaw_rate"]].mean()
            row["motors"] = 0.0 if still >= (MOVES_AT if o["kind"] != "turn" else 20.0) else row["motors"]
        f.back(kept)
        give(f, o)
        log = []
        moved, ended = None, None
        yaw0, way0 = now[C["yaw"]], now[C["way"]]
        until = None
        began = False
        for step in range(round(MOST_S / DT / 10) + 400):
            part = f.run(10)
            log.append(part)
            t = (step + 1) * 10 * DT
            if f.over:
                break
            going = o["way"] * part[:, C["v"]].mean() >= MOVES_AT if o["kind"] != "turn" else o["way"] * (part[-1, C["yaw"]] - yaw0) >= 3.0
            if moved is None and going:
                whole = np.concatenate(log)
                if o["kind"] == "turn":
                    moved = float((np.nonzero(o["way"] * (whole[:, C["yaw"]] - yaw0) >= 3.0)[0][0] + 1) * DT)
                else:
                    mean = np.convolve(o["way"] * whole[:, C["v"]], np.ones(10) / 10, mode="valid")
                    hit = np.nonzero(mean >= MOVES_AT)[0]
                    moved = float((hit[0] + 10) * DT) if len(hit) else t
                until = t + o["after"]
            busy = bool(int(part[-1, C["flags"]]) & (FLAG_TURNING if o["kind"] == "turn" else FLAG_HOMING))
            began = began or busy
            if o["cut"] and moved is not None and t >= moved + 0.4 * o["after"]:
                ended = "cut"
                break
            if o["kind"] == "held":
                if until is not None and t >= until:
                    ended = "released"
                    break
            elif began and not busy and t > 0.3:
                ended = "done"
                break
            if t >= MOST_S + (0.0 if o["kind"] == "held" else 8.0):
                ended = "never"
                break
        whole = np.concatenate(log)
        logs.append(whole)
        row["moves"], row["ended"], row["fell"] = moved, ended, bench.fell(whole)
        cut_off = ended == "cut"
        if ended == "released":
            f.stick(RELEASED)
        elif ended == "done" and not f.over:
            tail = f.run(100)          # half a second to come to rest
            logs.append(tail)
            whole = np.concatenate([whole, tail])
        row["turned"], row["rolled"] = float(whole[-1, C["yaw"]] - yaw0), float((whole[-1, C["way"]] - way0) * M)
        quick = row["motors"] is not None and row["motors"] <= 0.1 + 1e-9
        good = quick and not row["fell"] and moved is not None
        if o["kind"] == "held":
            good = good and moved <= 1.0
            if len(whole) >= 60:
                v = np.convolve(o["way"] * whole[:, C["v"]], np.ones(50) / 50, mode="valid")
                best = np.maximum.accumulate(v)
                late = best > MOVES_AT
                row["kept"] = float((v[late] / best[late]).min()) if late.any() else 0.0
                good = good and row["kept"] >= 0.6
        elif ended == "done":
            row["off"] = abs(row["turned"] - o["way"] * o["size"]) if o["kind"] == "turn" else abs(row["rolled"] - o["way"] * o["size"] * QUARTER) * 100
            good = good and row["off"] <= 6.0
        elif ended == "never":
            good = False
        row["right"] = bool(good)
        rows.append(row)
    if not f.over:
        f.stick(RELEASED)
        logs.append(f.run(400))
    whole = np.concatenate(logs)
    return {"robot": number, "orders": rows, "fell": bench.fell(whole), "reason": int(whole[-1, C["reason"]]) if f.over else 0, "seconds": len(whole) * DT}


def share(values: list, level: float) -> str:
    v = [1e9 if x is None else x for x in values]
    return f"{100 * sum(x <= level + 1e-9 for x in v) / max(1, len(v)):.0f} %"


def spread(values: list) -> str:
    v = np.array([99.0 if x is None else x for x in values], float)
    if not len(v):
        return "-"
    late = int(np.sum(v >= 99.0))
    show = lambda x: "never" if x >= 99.0 else f"{x:.2f}"  # noqa: E731
    return f"best {show(v.min())}, middle {show(np.median(v))}, 9 in 10 {show(np.percentile(v, 90, method='higher'))}, worst {show(v.max())}" + (f" ({late} never)" if late else "")


def table(flights: list[dict]) -> dict:
    rows = [r for f in flights for r in f["orders"]]
    drives, turns = [r for r in rows if r["kind"] != "turn"], [r for r in rows if r["kind"] == "turn"]
    asked = 10 * len(flights)
    held = [r["kept"] for r in rows if "kept" in r and r["moves"] is not None]
    return {"orders": len(rows), "fell": sum(f["fell"] for f in flights), "stopped": sum(f["reason"] not in (0, 1) for f in flights), "right": 100 * sum(r["right"] for r in rows) / asked,
            "motors_01": share([r["motors"] for r in rows], 0.1), "motors": spread([r["motors"] for r in rows]),
            "drive_06": share([r["moves"] for r in drives], 0.6), "drive_10": share([r["moves"] for r in drives], 1.0), "drives": spread([r["moves"] for r in drives]),
            "drives_fast": spread([r["moves"] for r in drives if r["wheel"] >= 40.0]), "drives_fresh": spread([r["moves"] for r in drives if r["wheel"] < 40.0]), "turns": spread([r["moves"] for r in turns]),
            "reverse": spread([r["moves"] for r in drives if r["way"] * r["speed"] <= -6.0]), "forth_06": share([r["moves"] for r in drives if r["way"] * r["speed"] > -6.0], 0.6), "forth_10": share([r["moves"] for r in drives if r["way"] * r["speed"] > -6.0], 1.0),
            "slow_03": 100 * sum(r["moves"] is None or r["moves"] > 0.3 for r in rows) / max(1, len(rows)), "kept": f"{np.median(held):.2f}, 1 in 10 under {np.percentile(held, 10):.2f}" if held else "-",
            "off_cm": spread([r["off"] for r in rows if r["kind"] == "go" and "off" in r]), "off_deg": spread([r["off"] for r in turns if "off" in r])}


def say(name: str, t: dict) -> None:
    print(f"{name}: {t['right']:.0f} of 100 orders done right; fell {t['fell']}, stopped {t['stopped']}")
    print(f"    the motors act within 0.1 s: {t['motors_01']} ({t['motors']})")
    print(f"    forward and back, 0.08 m/s: within 0.6 s {t['drive_06']}, within 1.0 s {t['drive_10']} ({t['drives']})")
    print(f"        a wheel at 40 or more: {t['drives_fast']}; fresh: {t['drives_fresh']}")
    print(f"        not rolling the other way: within 0.6 s {t['forth_06']}, 1.0 s {t['forth_10']}; rolling the other way at 0.08 m/s or more: {t['reverse']}")
    print(f"    turns, 3 deg: {t['turns']}; orders that took longer than 0.3 s to move it: {t['slow_03']:.0f} %")
    print(f"    held: the least of its best speed that it kept, middle {t['kept']}; ends off by, cm: {t['off_cm']}; deg: {t['off_deg']}")


def measure(library: str, kind: str, hold: int, robots: int, first: int = 1, turn: int = 1, drive: int = 3, off: float = 0.2, pool=None) -> list[dict]:
    tasks = [(library, kind, first + i, hold, turn, drive, off) for i in range(robots)]
    if pool is not None:
        return pool.map(fly, tasks, chunksize=2)
    with workers.Pool() as own:
        return own.map(fly, tasks, chunksize=2)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", type=int, nargs="?", default=100)
    ap.add_argument("--world", choices=bench.WORLDS, default="play")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--sets", default="1,2")
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--laws", default="1,3", help="the turning and the driving law (command 63)")
    ap.add_argument("--name", default="live", help="the build (build.py --name)")
    ap.add_argument("--json")
    args = ap.parse_args()
    turn, drive = (int(x) for x in args.laws.split(","))
    out = {}
    with workers.Pool() as pool:
        for kind in bench.WORLDS if args.all else (args.world,):
            for hold in (int(x) for x in args.sets.split(",")):
                began = time.time()
                flights = measure(str(build.library(args.name)), kind, hold, args.robots, args.first, turn, drive, pool=pool)
                out[f"{kind} {hold}"] = flights
                say(f"SIMULATED, {kind}, set {hold}, {args.robots} robots, {sum(len(f['orders']) for f in flights)} orders ({time.time() - began:.0f} s)", table(flights))
    if args.json:
        Path(args.json).write_text(json.dumps(out), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
