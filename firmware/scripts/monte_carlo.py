# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Many simulated robots, none like the other: how robust is the control law? Nothing here touches a robot.

    python firmware/scripts/monte_carlo.py                # robots 0 to 999; writes docs/firmware/figures/monte-carlo.json
    python firmware/scripts/monte_carlo.py --first 1000   # 1000 others, which no gain was chosen with: monte-carlo-unseen.json
    python firmware/scripts/monte_carlo.py --runs 60  # fewer; writes nothing

Each robot starts from one of the data pack's 15 fitted plants; then every number of its plant is changed by up to 20 %
on its own (the reaction wheels' delay 0.5 to 1.5 ticks, the frame's ringing 44 to 50 Hz with damping 0.04 to 0.10 and gain 1.6 to 4.4), its sensor noise and jolts by a factor of 0.5 to 2, its balance point lies anywhere in 2.5 to 3.6 deg
sideways and 0.3 to 1.3 deg front to back, the floor holds 1 to 2 times as much, and the sensor is up to 2 ticks late.
The body moves without small-angle shortcuts (body.py), and its three reasoned ratios vary too: inertia about the vertical 0.25 to 0.8, the others by 10 and 15 %.
It starts up to 1 deg off balance, stands, is pushed sideways and front to back, drives forward 2 s, turns 90 deg, stands.
--script mixed: pushed both ways at once, driven round a curve, pushed again in the middle of the turn. --script hard: pushes twice as hard.
The real firmware core runs, with its safety rules: a run counts as good only if nothing stops it.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import multiprocessing
import sys
from pathlib import Path

import numpy as np

FW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FW / "tests" / "model"))
import fwcore  # noqa: E402
import scenario  # noqa: E402
import world as worlds  # noqa: E402

OUT = FW.parent / "docs" / "firmware" / "figures" / "monte-carlo.json"
SPREAD = 0.20
SLACK = (6.0, 14.0)  # counts: what the recordings allow (docs/research/data-pack/results/belt.md)
SECONDS = 74.0
FIRMWARE = []
BELT: list = [None]  # what robot() is given as belt
SCRIPT: list = ["normal"]
DELAY: list = [None]  # ticks for every robot instead of its own 0 to 2


def robot(number: int, belt: tuple[float, float] | None = None) -> tuple[dict, dict]:
    """(plant parameters, what else is different), always the same for the same number. belt: least and most slack, counts;
    None: the older model without a belt. Everything else is the same robot either way."""
    rng, own = np.random.default_rng(90000 + number), np.random.default_rng(190000 + number)
    p = copy.deepcopy(worlds.parameters(int(rng.integers(15)), belt=belt is not None))
    for part, names in (("side", worlds.SIDE), ("pitch", worlds.PITCH)):
        for name in names:
            if name != "tr":
                p[part][name] = p[part].get(name, 0.0) * rng.uniform(1 - SPREAD, 1 + SPREAD)
    if belt:
        for name in ("coast", "stretch", "free"):
            p["pitch"][name] *= own.uniform(1 - SPREAD, 1 + SPREAD)
        p["pitch"]["slack"] = own.uniform(*belt)
        if "sway" in p["pitch"]:  # the spring between the drive motor and the body (F3, data pack results/drive_sway.md): Hz and damping, a little wider than the groups of runs say
            springy = np.random.default_rng(490000 + number)
            p["pitch"]["sway"] = [springy.uniform(16.5, 22.5), springy.uniform(0.14, 0.32)]
    for wheel in ("fa", "fb"):
        p["side"][wheel] = [x * rng.uniform(1 - SPREAD, 1 + SPREAD) for x in p["side"][wheel]]
    if "rise" in p["side"]:  # what 2.0.0's runs showed (F3, data pack results/motors.md): its own random numbers, so every robot keeps the rest of itself
        fast = np.random.default_rng(390000 + number)
        p["side"]["rise"] = [x * fast.uniform(1 - SPREAD, 1 + SPREAD) for x in p["side"]["rise"]]
        p["side"]["lagf"] = fast.uniform(0.5, 1.5)             # ticks: the recordings allow that much
        p["side"]["vib"] = [fast.uniform(44.0, 50.0), fast.uniform(0.04, 0.10), fast.uniform(1.6, 4.4)]  # the frame: Hz, damping, gain, as wide as the runs' own fits
    if "patch" in p["side"]:  # how the tyre holds, resists and is pushed (S23, data pack results/tyre.md): its own random numbers again
        tyre = np.random.default_rng(590000 + number)
        most, reach, counts, viscous, _ = p["side"]["patch"]
        p["side"]["patch"] = [most * tyre.uniform(0.6, 1.4), reach * tyre.uniform(0.7, 1.3), counts * tyre.uniform(0.7, 1.9), viscous * tyre.uniform(0.5, 2.0), tyre.uniform(-35.0, 45.0)]
        p["pitch"]["tyre"] = [tyre.uniform(25.0, 85.0), tyre.uniform(15.0, 50.0), tyre.uniform(3.0, 8.0)]
        p["sense"]["unrest"] = [tyre.uniform(2.0, 14.0), tyre.uniform(4.0, 12.0), tyre.uniform(0.6, 3.0)]
        if "wander" in p["sense"]:  # bench day 6 (S25, data pack results/turning.md): a rolling wheel turns the body, a twist wanders, and the accelerometer's zero is off
            p["side"]["kyv"] = tyre.uniform(-26.0, -4.0)
            p["sense"]["wander"] = [tyre.uniform(3.0, 15.0), tyre.uniform(8.0, 22.0), tyre.uniform(0.03, 0.06)]
            p["sense"]["tilt"] = [tyre.uniform(1.4, 3.0), tyre.uniform(-1.2, 0.2)]
    noise = math.exp(rng.uniform(math.log(0.5), math.log(2.0)))
    for name in ("gyro_roll", "gyro_yaw", "angle", "jolt_roll", "jolt_pitch", "jolt_yaw"):
        p["sense"][name] *= noise
    p["pitch"]["ng"] *= noise
    p["place"]["roll_balance"] = rng.uniform(2.5, 3.6)
    p["place"]["pitch_balance"] = rng.uniform(0.3, 1.3)
    p["place"]["wob_phase"] = rng.uniform(0, 2 * math.pi)
    p["floor"] = rng.uniform(1.0, 2.0)
    if "body" in p:
        shape = np.random.default_rng(290000 + number)
        p["body"] = {"yaw": shape.uniform(0.25, 0.8), "lever": 0.727 * shape.uniform(0.9, 1.1), "share": 0.76 * shape.uniform(0.85, 1.15)}
    extra = {"delay_ticks": int(rng.integers(3)), "noise": noise, "start": (rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7)),
             "push_roll": float(rng.choice([-1, 1]) * rng.uniform(60, 200)), "push_pitch": float(rng.choice([-1, 1]) * rng.uniform(100, 500))}
    return p, extra


def script(extra: dict) -> dict:
    roll, pitch = extra["push_roll"], extra["push_pitch"]
    if SCRIPT[0] == "mixed":
        return {"title": "Monte Carlo, mixed", "duration_s": 6 + SECONDS, "robot": {}, "actions": [
            {"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False},
            {"at": 18.0, "do": "push", "roll": roll, "pitch": pitch, "seconds": 0.1},
            {"at": 24.0, "do": "drive", "angle": 225 if roll > 0 else 315, "for": 2.0},
            {"at": 33.0, "do": "turn", "deg": 90 if pitch > 0 else -90},
            *({"at": at, "do": "push", "roll": roll / 2 * way, "pitch": pitch / 2, "seconds": 0.1} for at, way in ((34.1, 1), (36.3, -1), (39.2, 1)))]}
    if SCRIPT[0] == "hard":
        extra = {**extra, "push_roll": 2 * roll, "push_pitch": 2 * pitch}
    return {"title": "Monte Carlo", "duration_s": 6 + SECONDS, "robot": {}, "actions": [
        {"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False},
        {"at": 18.0, "do": "push", "roll": extra["push_roll"], "seconds": 0.1},
        {"at": 22.0, "do": "push", "pitch": extra["push_pitch"], "seconds": 0.1},
        {"at": 27.0, "do": "drive", "angle": 270, "for": 2.0},
        {"at": 33.0, "do": "turn", "deg": 90}]}


def one(number: int) -> dict:
    p, extra = robot(number, BELT[0])
    if DELAY[0] is not None:
        extra["delay_ticks"] = DELAY[0]
    roll, pitch = p["place"]["roll_balance"], p["place"]["pitch_balance"]
    rec = scenario.play(FIRMWARE[0], script(extra), params=p, roll=roll + extra["start"][0], pitch=pitch + extra["start"][1],
                        delay_ticks=extra["delay_ticks"], seed=number)
    runs = rec.runs()
    result = {"number": number, "delay": extra["delay_ticks"], "noise": round(extra["noise"], 2), "floor": round(p["floor"], 2),
              "slack": round(p["pitch"].get("slack", 0.0), 1)}
    if not runs or runs[0][1] is not None:
        start = runs[0][0] if runs else 0.0
        return {**result, "good": False, "ended_s": round(runs[0][1] - start, 2) if runs else 0.0, "reason": runs[0][2] if runs else rec.reason[-1]}
    truth, wheels = np.array(rec.truth), np.array(rec.wheels)
    calm, after, turn = rec.window(10, 18), rec.window(18, 26), rec.window(33, 79)
    side_calm = truth[calm.start:calm.stop]
    late = rec.window(68, 80)
    return {**result, "good": True,
            "sway_roll": float(side_calm[:, 0].std()), "sway_pitch": float(side_calm[:, 1].std()),
            "lean_after_push": float(np.abs(truth[after.start:after.stop, :2] - side_calm[:, :2].mean(axis=0)).max()),
            "opposed": float(abs((wheels[late.start:late.stop, 0] - wheels[late.start:late.stop, 1]).mean() / 2)),
            "fastest_wheel": int(np.abs(wheels[1200:, :2]).max()),
            "turn_error": float(abs(abs(truth[turn.stop - 1, 2] - truth[turn.start, 2]) - 90.0)),
            "turn_done": bool(abs(abs(truth[turn.stop - 1, 2] - truth[turn.start, 2]) - 90.0) <= 5.0),
            "estimate_error": abs(rec.balance_roll[int(len(rec.balance_roll) * 0.25)][1] - float(side_calm[-600:, 0].mean()))}


def prepare(library: str, belt: tuple[float, float] | None, delay: int | None, what: str = "normal") -> None:
    SCRIPT[0] = what
    DELAY[0] = delay
    FIRMWARE.append(fwcore.Firmware(Path(library)))
    BELT[0] = belt


def summary(results: list[dict]) -> dict:
    good = [r for r in results if r["good"]]
    out = {"robots": len(results), "good": len(good), "seconds_each": SECONDS,
           "by_delay": {str(d): [sum(r["good"] for r in results if r["delay"] == d), sum(r["delay"] == d for r in results)] for d in sorted({r["delay"] for r in results})},
           "failed": [{k: r[k] for k in ("number", "delay", "noise", "floor", "slack", "ended_s", "reason")} for r in results if not r["good"]]}
    out["turned_within_5_deg"] = sum(r["turn_done"] for r in good)
    for key in ("sway_roll", "sway_pitch", "lean_after_push", "opposed", "fastest_wheel", "turn_error", "estimate_error"):
        values = [r[key] for r in good]
        out[key] = {name: round(float(np.percentile(values, q)), 2) for name, q in (("median", 50), ("p95", 95), ("worst", 100)) if len(values)}
    return out


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=1000)
    parser.add_argument("--first", type=int, default=0, help="number of the first robot; its number is its random seed")
    parser.add_argument("--slack", type=float, nargs=2, default=SLACK, metavar=("LEAST", "MOST"), help="counts of slack in the belt (default: as measured)")
    parser.add_argument("--older-drive", action="store_true", help="the drive model fitted without a belt")
    parser.add_argument("--delay", type=int, help="sensor late by this many ticks in every robot (default: 0 to 2, by chance); writes nothing")
    parser.add_argument("--script", choices=("normal", "mixed", "hard"), default="normal", help="what happens to the robots; the last two write nothing")
    parser.add_argument("--least", type=float, default=0.0, help="exit status 1 below this share of good runs")
    args = parser.parse_args(argv)
    library = str(fwcore.build())
    with multiprocessing.Pool(initializer=prepare, initargs=(library, None if args.older_drive else tuple(args.slack), args.delay, args.script)) as pool:
        results = pool.map(one, range(args.first, args.first + args.runs), chunksize=4)
    s = summary(results)
    print(json.dumps(s, indent=1))
    if args.runs >= 1000 and args.delay is None and args.script == "normal":
        kind = "-older-drive" if args.older_drive else "" if tuple(args.slack) == SLACK else f"-slack-{args.slack[0]:g}-{args.slack[1]:g}"
        out = OUT.with_name(f"monte-carlo{kind}{'' if args.first == 0 else '-unseen'}.json")
        out.write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0 if s["good"] >= args.least * s["robots"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
