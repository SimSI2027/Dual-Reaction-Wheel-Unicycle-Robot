# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The model against the flight of 2026-12-23 (data pack, incoming/2026-12-23-a: open 2.1.1, no cable, the hard smooth floor). No robot.

    python firmware/scripts/fit_flight.py             # the flight's own numbers; 2.1.1 on the robots as they were before F7 and on F7's flight robots; then one
                                                      # constant of the flight robot at a time, halved and doubled (about three minutes)
    python firmware/scripts/fit_flight.py --write     # and docs/research/data-pack/results/flight-1223.md
    python firmware/scripts/fit_flight.py --robots 32

Good enough to choose between laws, not more (the owner's order F7: at most two hours). The simulated robots play the data day's pattern with 2.1.1's own
code (versions.py), as the real robot did in runs -01 and -02; run -03 (13 of 23 steps, then a stop by the app) is held out and told beside them.

The same measures of both, from 50 readings a second (the simulation's 200 are averaged in fours, as the fast data does):
    turn    took: s until the firmware calls it over;  wrong: deg the wrong way before it goes the right way;  beyond: deg past what was asked;
            kept: units of A + B the wheels have more or less 1.5 s after it than before (a turn to the left takes it down);  wheel: the faster wheel's most
    drive   per m: units of A + B the wheels gain for a metre rolled forward (the rolling wheel's twist: its sign and its size);  swing: deg between the
            furthest headings until 3 s after;  top: counts a tick
A robot's score: for each measure, how far the middle of the simulated robots is from the middle of the flight, in units of what that measure is allowed
(ALLOWED: about the spread of the flight's own steps), averaged. 1 is "as far off as the flight's steps are from each other".
"""

from __future__ import annotations

import argparse
import csv
import gzip
import multiprocessing
import re
import sys
import time
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "tests" / "model"), str(Path(__file__).resolve().parent)]
import data_day
import delay_budget
import delay_proof
import monte_carlo
import motion
import test_pattern
import versions
from monte_carlo import scenario

ROOT = Path(__file__).resolve().parents[2]
DAY = ROOT / "docs" / "research" / "data-pack" / "incoming" / "2026-12-23-a" / "runs"
OUT = ROOT / "docs" / "research" / "data-pack" / "results" / "flight-1223.md"
FITTED, HELD_OUT = ("2026-12-23-a-01", "2026-12-23-a-02"), ("2026-12-23-a-03",)
VERSION = "2.1.1"
M = motion.M
# measure: (what it is allowed to be off by, digits)
ALLOWED = {"90 took": (0.8, 1), "90 wrong": (3.0, 1), "90 beyond": (3.0, 1), "90 kept": (50.0, 0), "90 wheel": (10.0, 0),
           "45 took": (0.8, 1), "45 wrong": (2.0, 1), "45 beyond": (2.0, 1), "15 took": (0.8, 1), "15 beyond": (1.5, 1),
           "drive per m": (60.0, 0), "drive swing": (2.0, 1), "drive top": (2.0, 1)}
CONSTANTS = {"floor": motion.FLOOR, "reach": motion.REACH, "counts": motion.COUNTS, "viscous": motion.VISCOUS, "per_metre": motion.PER_METRE}


def turn_of(d: dict, a: float, b: float, deg: float) -> dict:
    t, way = d["t"], 1.0 if deg > 0 else -1.0
    i, j, k = (int(np.searchsorted(t, x)) for x in (a, b, b + 1.5))
    gone = way * (d["yaw"][i:k] - d["yaw"][i])
    right = np.flatnonzero(gone > 0.25 * abs(deg))
    both = d["a"] + d["b"]
    return {"took": b - a, "wrong": float(max(0.0, -gone[:right[0] if len(right) else len(gone)].min())), "beyond": float(gone.max() - abs(deg)),
            "kept": float(way * (both[min(k, len(both) - 1)] - both[i])), "wheel": float(np.abs(np.stack([d["a"][i:k], d["b"][i:k]])).max())}


def drive_of(d: dict, a: float, b: float, way: float) -> dict:
    t = d["t"]
    i, j, k = (int(np.searchsorted(t, x)) for x in (a, b, b + 3.0))
    metres = float(d["drive"][i:j].sum() * 4 * M)            # a reading is the mean of four ticks
    both = d["a"] + d["b"]
    out = {"swing": float(np.ptp(d["yaw"][i:k])), "top": float((way * d["drive"][i:j]).max())}
    if abs(metres) > 0.08:
        out["per m"] = float((both[j] - both[i]) / metres)
    return out


def measures(d: dict, moves: list[tuple]) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for kind, a, b, what in moves:
        if kind == "turn":
            for key, value in turn_of(d, a, b, what).items():
                out.setdefault(f"{abs(what):g} {key}", []).append(value)
        else:
            for key, value in drive_of(d, a, b, what).items():
                out.setdefault(f"drive {key}", []).append(value)
    return out


def flown(runs: tuple[str, ...]) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    index = {m["run"]: m for m in csv.DictReader((DAY / "index.csv").read_text("utf-8").splitlines())}
    for run in runs:
        with gzip.open(DAY / f"{run}.csv.gz", "rt", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        d = {k: np.array([float(r[k]) for r in rows]) for k in ("t", "yaw", "fly_a", "fly_b", "drive")}
        d = {"t": d["t"], "yaw": np.degrees(np.unwrap(np.radians(d["yaw"]))), "a": d["fly_a"], "b": d["fly_b"], "drive": d["drive"]}
        moves = []
        for what, a, b in re.findall(r"([^;]+?) ([\d.]+) to ([\d.]+)", index[run]["keys"]):
            if "°" in what:
                moves.append(("turn", float(a), float(b), float(re.search(r"(\d+)°", what)[1]) * (1 if "left" in what else -1)))
            elif "forward" in what or "back" in what:
                moves.append(("drive", float(a), float(b), 1.0 if "forward" in what else -1.0))
        if float(index[run]["seconds_on"]) < 100:            # broken off: its last step is not a whole one
            moves = moves[:-1]
        for key, values in measures(d, moves).items():
            out.setdefault(key, []).extend(values)
    return out


def simulated(task) -> dict | None:
    number, late, constants = task
    p, extra = test_pattern.bench_robot(number) if constants is None else motion.flight_robot(number, **constants)
    actions, parts, _, end = data_day.plan()
    script = {"title": "the flight's pattern", "duration_s": end, "robot": {}, "law": True, "actions": [{"at": data_day.GO, "do": "start"}, {"at": data_day.GO, "do": "hold", "value": False}, *actions]}
    rec = scenario.play(monte_carlo.FIRMWARE[0], script, params=p, roll=p["place"]["roll_balance"] + extra["start"][0],
                        pitch=p["place"]["pitch_balance"] + extra["start"][1], delay_ticks=late / 5, seed=number)
    runs = rec.runs()
    if not runs or runs[0][1] is not None:
        return None
    fours = lambda x: np.asarray(x, float)[:len(x) // 4 * 4].reshape(-1, 4).mean(1)  # noqa: E731
    counts, truth = np.array(rec.counts, float), np.array(rec.truth)
    d = {"t": np.arange(len(counts) // 4) * 0.02, "yaw": fours(truth[:, 2]), "a": fours(counts[:, 0]) / 20, "b": fours(counts[:, 1]) / 20, "drive": fours(counts[:, 2])}
    turning, moves = (np.array(rec.flags) & scenario.FLAG_TURNING) != 0, []
    for kind, a, b, what in parts:
        if kind == "drive":
            moves.append(("drive", a, b, float(what)))
            continue
        ka, kb = round(a / 0.005), round(b / 0.005)
        edges = np.flatnonzero(np.diff(np.concatenate(([0], turning[ka:kb].astype(int)))))
        begins, ends = edges[::2], edges[1::2]
        if len(begins) == len(what) and len(ends) == len(what):
            moves += [("turn", a + i * 0.005, a + j * 0.005, float(deg)) for deg, i, j in zip(what, begins, ends)]
    return measures(d, moves)


def middle(values: dict[str, list[float]]) -> dict[str, float]:
    return {key: float(np.median(x)) for key, x in values.items() if x}


def score(sim: dict[str, float], real: dict[str, float]) -> float:
    return float(np.mean([abs(sim[key] - real[key]) / ALLOWED[key][0] for key in ALLOWED if key in sim and key in real]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--robots", type=int, default=16)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    began, late = time.time(), delay_budget.budget()["expected_us"] / 1000
    real, held = flown(FITTED), flown(HELD_OUT)
    candidates: dict[str, dict | None] = {"the robots before F7 (bench day 6's floor, the twist of the cable days' sign)": None, "the flight robots (motion.py)": dict(CONSTANTS)}
    for name in ("floor", "reach", "counts", "viscous"):
        for factor in (0.5, 2.0):
            candidates[f"{name} x {factor:g}"] = {**CONSTANTS, name: CONSTANTS[name] * factor}
    for factor in (0.6, 1.5):
        candidates[f"per metre x {factor:g}"] = {**CONSTANTS, "per_metre": tuple(x * factor for x in motion.PER_METRE)}
    candidates["per metre, the other sign"] = {**CONSTANTS, "per_metre": tuple(-x for x in reversed(motion.PER_METRE))}
    tasks = [(delay_proof.FIRST + n, late, constants) for constants in candidates.values() for n in range(args.robots)]
    with multiprocessing.Pool(initializer=delay_proof.prepare, initargs=(str(versions.library(VERSION)), monte_carlo.SLACK)) as pool:
        rows = pool.map(simulated, tasks, chunksize=1)
    sims, whole = {}, {}
    for k, name in enumerate(candidates):
        mine = [r for r in rows[k * args.robots:(k + 1) * args.robots] if r]
        whole[name] = len(mine)
        sims[name] = middle({key: [v for r in mine for v in r.get(key, [])] for key in ALLOWED})
    mid_real, mid_held = middle(real), middle(held)
    names = list(candidates)
    lines = [f"| Measure (the middle) | Flown, runs -01 and -02 (steps) | Flown, run -03, held out | {names[0]} | {names[1]} | Allowed |", "|---|---|---|---|---|---|"]
    for key, (allowed, digits) in ALLOWED.items():
        cell = lambda x: "–" if key not in x else f"{x[key]:.{digits}f}"  # noqa: E731, B023
        lines.append(f"| {key} | {cell(mid_real)} ({len(real.get(key, []))}) | {cell(mid_held)} | {cell(sims[names[0]])} | {cell(sims[names[1]])} | {allowed:g} |")
    lines.append(f"| **Score** (1: as far off as the flight's own steps differ) | | {score(mid_held, mid_real):.2f} | **{score(sims[names[0]], mid_real):.2f}** | **{score(sims[names[1]], mid_real):.2f}** | |")
    lines.append(f"| against the run held out | | | {score(sims[names[0]], mid_held):.2f} | {score(sims[names[1]], mid_held):.2f} | |")
    table = "\n".join(lines)
    one = ["| One constant changed | Score (runs -01, -02) | against -03 | 90 took | 90 wrong | 90 beyond | 90 kept | drive per m | whole runs |", "|---|---|---|---|---|---|---|---|---|"]
    for name in names[1:]:
        s = sims[name]
        get = lambda key: "–" if key not in s else f"{s[key]:.1f}"  # noqa: E731, B023
        one.append(f"| {name} | {score(s, mid_real):.2f} | {score(s, mid_held):.2f} | {get('90 took')} | {get('90 wrong')} | {get('90 beyond')} | {get('90 kept')} | {get('drive per m')} | {whole[name]} of {args.robots} |")
    one = "\n".join(one)
    print(table, "\n\n", one, sep="")
    print(f"\n{args.robots} robots each, firmware {VERSION}, the sensor {late:g} ms late, {time.time() - began:.0f} s")
    if args.write:
        text = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        mark = "<!-- fit_flight.py writes below this line -->"
        head = text.split(mark)[0] if mark in text else "# The model against the flight of 2026-12-23\n\n"
        OUT.write_text(f"{head}{mark}\n\n{table}\n\n{one}\n\n{args.robots} simulated robots each, with firmware {VERSION}'s own code; `python firmware/scripts/fit_flight.py --write`.\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
