# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How wrong may a measured board value be before the robot stands, stops or falls worse? Simulated robots only; nothing here touches a robot.

    python firmware/scripts/sensitivity.py              # each value alone, 20 seeds x 5 robots; about a minute; docs/firmware/figures/sensitivity.json
    python firmware/scripts/sensitivity.py --corners    # the proven tolerances (PROVEN) at their ends, all together, 20 seeds x 10 robots; sensitivity-corners.json
    python firmware/scripts/sensitivity.py --quick      # the same with 20 seeds x 3 robots on the belt, only falls and stops are judged; writes nothing (CI)
Exit status 1 if a setting inside PROVEN is worse than the right values.

The simulated robot is as big as the real one was measured (bench day 2); the firmware is TOLD something else. Wheel radius and counts per wheel turn reach the firmware
only as their quotient, the way per count (app/main.c), so one sweep stands for both: 10 % too much radius is 10 % too much way, 10 % too many counts 9 % too little.
The sensor's delay is not told to the firmware at all; here the robot itself gets later, on top of the lateness that the recordings already contain.

Each setting on both drive models, with monte_carlo.py's robots, the same ones every time.
  stand   held, let go 0.3 s late, pushed both ways, driven forward 2 s, 19 s in all. It falls or is stopped: bad
  fall    thrown over in one of four directions. How far over is it, in truth, when the motors go off, and how long after it passed 15 degrees?
"Worse" means: more than chance makes (the right values four times, with other noises: beyond their mean by 3.4 times their scatter, 1 in 100 for so few), and enough to matter against the limit it counts towards (MEASURES):
a twentieth of the lean of 5 degrees and of the wheel speed of 60 that end a run on a bench day, a degree or two ticks of 5 ms for a stop.
"""

from __future__ import annotations

import argparse
import json
import math
import multiprocessing
import sys
import time

import monte_carlo
import numpy as np
from monte_carlo import FW, fwcore, scenario, worlds

OUT = FW.parent / "docs" / "firmware" / "figures" / "sensitivity.json"
WAY, HEIGHT = math.pi * 0.066 / 3117, 0.165      # m a count, m: bench day 2 (docs/firmware-spec/09-open-points.md)
SEEDS, FIRST = 20, 60000
WAYS = (0.0, 0.5, 0.7, 0.8, 0.9, 1.1, 1.2, 1.3, 1.5, 2.0, 3.0, 5.0)
HEIGHTS = (0.0, 0.5, 0.7, 0.8, 0.9, 1.1, 1.2, 1.3, 1.5, 2.0, 3.0)
DELAYS = (*range(1, 11), 12, 15)                 # ms
# What fill_and_build.py relies on: told this much wrong, nothing gets worse. As factors of the truth.
PROVEN = {"way": (0.7, 1.5), "height": (0.5, 2.0)}
# name: (what, what matters); smaller is better in all
MEASURES = {"sway_side": ("sideways sway while standing, sd, deg", 0.05), "sway_front": ("front-to-back sway while standing, sd, deg", 0.10),
            "angle": ("error of the firmware's own angles while driving, deg", 0.25), "lean": ("largest lean after the pushes, deg", 0.25), "wheel": ("fastest reaction wheel", 3.0),
            "over": ("thrown over: lean when the motors go off, deg", 1.0), "late": ("thrown over: motors off so long after 15 deg, ms", 10.0)}


def told(way: float, height: float) -> None:
    monte_carlo.FIRMWARE[0].geometry(way * WAY, height * HEIGHT)


def one(job: tuple) -> dict:
    """One robot in one setting. delay: ms for every robot, or None: its own 0, 5 or 10."""
    number, belt, way, height, delay, noise = job
    p, extra = monte_carlo.robot(number, belt)
    place, ticks = p["place"], extra["delay_ticks"] if delay is None else delay / 5
    told(way, height)
    roll, pitch = place["roll_balance"], place["pitch_balance"]
    stand = {"title": "stand", "duration_s": 25.0, "robot": {}, "actions": [
        {"at": 6.0, "do": "start"}, {"at": 6.3, "do": "hold", "value": False}, {"at": 12.0, "do": "push", "roll": extra["push_roll"], "seconds": 0.1},
        {"at": 15.0, "do": "push", "pitch": extra["push_pitch"], "seconds": 0.1}, {"at": 18.5, "do": "drive", "angle": 270, "for": 2.0}]}
    seed = number + 500000 * noise
    rec = scenario.play(monte_carlo.FIRMWARE[0], stand, params=p, roll=roll + extra["start"][0] / 2, pitch=pitch + extra["start"][1], delay_ticks=ticks, seed=seed)
    runs = rec.runs()
    if not runs:
        return {"stood": None}                                        # its sensor is too noisy to settle: never started
    out: dict = {"stood": runs[0][1] is None, "reason": runs[0][2]}
    if out["stood"]:
        truth, seen, wheels = np.array(rec.truth), np.array(rec.estimate), np.array(rec.wheels)
        calm, after, drive = rec.window(8, 12), rec.window(12, 18.5), rec.window(18.5, 24)
        middle = truth[calm.start:calm.stop, :2].mean(0)
        out |= {"sway_side": truth[calm.start:calm.stop, 0].std(), "sway_front": truth[calm.start:calm.stop, 1].std(),
                "angle": np.abs((seen - truth[:, :2])[drive.start:drive.stop]).max(), "lean": np.abs(truth[after.start:after.stop, :2] - middle).max(), "wheel": np.abs(wheels[1200:, :2]).max()}
    kick = [{"roll": 1500.0}, {"roll": -1500.0}, {"pitch": 2700.0}, {"pitch": -2700.0}][number % 4]
    fall = {"title": "fall", "duration_s": 12.0, "robot": {}, "actions": [{"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False}, {"at": 9.0, "do": "push", **kick, "seconds": 0.1}]}
    rec = scenario.play(monte_carlo.FIRMWARE[0], fall, params=p, roll=roll, pitch=pitch, delay_ticks=ticks, seed=seed)
    runs = rec.runs()
    if runs and runs[0][1] is not None and runs[0][1] >= 9.0:
        truth = np.abs(np.array(rec.truth)[:, :2] - (3.0, 1.0)).max(1)  # from the zeros, as SF-1 counts
        off = round(runs[0][1] / scenario.DT)
        over = np.flatnonzero(truth[1800:] > 15.0)
        out |= {"over": truth[1800:off + 1][truth[1800:off + 1] < 45.0][-1]} | ({"late": (off - 1800 - over[0]) * 5.0} if len(over) else {})
    else:
        out["never"] = True
    return out


def summary(results: list[dict]) -> dict:
    started = [r for r in results if r["stood"] is not None]
    out = {"robots": len(started), "bad": sum(not r["stood"] for r in started), "never_stopped": sum("never" in r for r in started),
           "bad_by_seed": [sum(r["stood"] is False for r in results[s::SEEDS]) for s in range(SEEDS)]}
    for key in MEASURES:
        values = [float(r[key]) for r in started if key in r]
        out[key] = [round(float(np.percentile(values, q)), 3) for q in (50, 95)]
    return out


def chance(same: list[dict]) -> tuple[dict, dict]:
    """The same setting with several noises: (their mean, what a single one may differ from it by chance). For the bad ones the most of them."""
    n = len(same)
    mean = {key: [float(np.mean([s[key][k] for s in same])) for k in (0, 1)] for key in MEASURES}
    apart = {key: [3.4 * float(np.std([s[key][k] for s in same], ddof=1)) * math.sqrt(1 + 1 / n) for k in (0, 1)] for key in MEASURES}
    return mean, apart | {"bad": max(s["bad"] for s in same), "never_stopped": max(s["never_stopped"] for s in same)}


def worse(s: dict, right: dict, noise: dict) -> list[str]:
    """What is worse than chance explains and matters."""
    out = [f"{what} {s[key]}" for key, what in (("bad", "fell or were stopped:"), ("never_stopped", "never stopped after a fall:")) if s[key] > 2 * noise[key] + 1]
    for key, (_, matters) in MEASURES.items():
        for k, name in enumerate(("middle", "19 of 20")):
            if s[key][k] - right[key][k] >= max(matters, noise[key][k]):
                out.append(f"{key}, {name} {right[key][k]:.3g} -> {s[key][k]:.3g}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--corners", action="store_true")
    args = parser.parse_args()
    began, each = time.time(), 3 if args.quick else 10 if args.corners else 5
    (w0, w1), (h0, h1) = PROVEN["way"], PROVEN["height"]
    corners = [("both", w, h, d) for w in (w0, w1) for h in (h0, h1) for d in (None, 10.0)]
    if args.quick or args.corners:
        settings = [("way", w0, 1.0, None), ("way", w1, 1.0, None), ("height", 1.0, h0, None), ("height", 1.0, h1, None), *corners]
    else:
        settings = [*(("way", w, 1.0, None) for w in WAYS), *(("height", 1.0, h, None) for h in HEIGHTS), *(("delay", 1.0, 1.0, float(d)) for d in DELAYS)]
    library, report, broken = str(fwcore.build()), {"told_right": {"mm_a_count": round(WAY * 1000, 4), "height_mm": HEIGHT * 1000}, "seeds": SEEDS, "robots_each_seed": each}, 0
    for drive, belt in (("belt", monte_carlo.SLACK), ("older drive", None))[:1 if args.quick else 2]:
        same = [("right", 1.0, 1.0, None, n) for n in range(4)] + [("right, 10 ms", 1.0, 1.0, 10.0, n) for n in range(4)] + [("right, 0 ms", 1.0, 1.0, 0.0, n) for n in range(4)]
        everything = [*same, *((*s, 0) for s in settings)]
        robots = [FIRST + SEEDS * k + s for k in range(each) for s in range(SEEDS)]
        jobs = [(n, belt, w, h, d, noise) for _, w, h, d, noise in everything for n in robots]
        with multiprocessing.Pool(initializer=monte_carlo.prepare, initargs=(library, belt, None)) as pool:
            results = pool.map(one, jobs, chunksize=10)
        sums = [summary(results[k * len(robots):(k + 1) * len(robots)]) for k in range(len(everything))]
        bases = {None: 0, 10.0: 4, 0.0: 8}
        rows = []
        print(f"\n{drive}: {sums[0]['robots']} robots that start; told right, {sums[0]['bad']} fall or are stopped (with other noise {[s['bad'] for s in sums[1:4]]}); every robot 10 ms late: {[s['bad'] for s in sums[4:8]]}")
        for (kind, w, h, d), s in zip(settings, sums[12:]):
            at = bases[0.0] if kind == "delay" else bases[d]
            found = [x for x in worse(s, *chance(sums[at:at + 4])) if not args.quick or x.startswith(("fell", "never"))]
            rows.append({"what": kind, "way": w, "height": h, "delay_ms": d, **s, "worse": found})
            inside = kind == "both" or (kind in PROVEN and PROVEN[kind][0] <= (w if kind == "way" else h) <= PROVEN[kind][1])
            broken += inside and bool(found)
            name = {"way": f"way x {w:g}", "height": f"height x {h:g}", "delay": f"sensor {d} ms later", "both": f"way x {w:g}, height x {h:g}, {'own delay' if d is None else '10 ms'}"}[kind]
            print(f"  {name:38} bad {s['bad']:3}  sway {s['sway_side'][1]:.2f} {s['sway_front'][1]:.2f}  angle {s['angle'][1]:.2f}  lean {s['lean'][1]:.2f}  wheel {s['wheel'][1]:.0f}  off at {s['over'][1]:.1f} deg, {s['late'][1]:.0f} ms   "
                  + ("as good" if not found else "WORSE: " + "; ".join(found)))
        report[drive] = {"right": sums[0], "right_other_noise": sums[1:4], "right_all_10_ms_late": sums[4], "right_all_0_ms_late": sums[8], "settings": rows}
    if not args.quick:
        OUT.with_stem(OUT.stem + "-corners" * args.corners).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"\n{'The proven tolerances hold' if not broken else f'{broken} settings inside the proven tolerances are worse'}: {PROVEN}   ({time.time() - began:.0f} s)")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
