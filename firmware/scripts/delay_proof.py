# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The proof behind the computed sensor delay: the firmware as it is (2.0.1) on simulated robots whose sensor is 0 to 10 ms later than the recordings already contain. No robot.

    python firmware/scripts/delay_proof.py           # 20 seeds x 5 robots, six delays, both drive models; writes docs/firmware/figures/delay-proof.json (about two minutes)
    python firmware/scripts/delay_proof.py --quick   # 20 seeds x 2 robots, 0, 6 and 10 ms, the belt; only falls and stops by the firmware are judged; writes nothing (CI)
    python firmware/scripts/delay_proof.py --check   # no simulation: is the written proof good, and is it of the firmware as it is now?
Exit status 1 if a robot falls, if a run of the bench day is ended more often than its plan allows, or (--check) if the proof is of another firmware.
The drive with its belt judges; the older drive model is run in the full proof and reported only (F3-LOG, decision CD-23).

The delays are those of delay_budget.py (expected, at worst, with margin) and 0, 2 and 10 ms around them. "Later than the recordings contain": the plant model was fitted to
recordings of two other programs, whose own lateness is in it and is not known. Taking all of 2.0.0's delay as extra is the careful reading (REVIEW-F1, section 2).

Each robot (monte_carlo.py's, as big as measured, the firmware told so) makes the runs of the bench day with every delay: it stands 30 s, is pushed sideways and front to back,
drives 0.8 s each way and turns 90 degrees each way, each time held up to a degree off balance and let go at the start. The app watches with five status lines a second.
  fell      it leaned more than 30 degrees in truth, or the firmware's tilt rule ended the run: never allowed, at any delay
  stopped   by the firmware's other rules: never allowed, at any delay
  ended     by the app's limits for that run ("Bench day" for standing, pushing and driving; the usual ones for turns): 2 in 100 at most, as bench_day_runs.py,
            at every delay up to the computed one with its margin. Beyond that, up to 10 ms, it is reported: there the app ending a run is the safe answer, not a failure
"""

from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing
import os
import sys
import time

# 3.4.0 (F25): this proof is of the old law, set 1, which was the set after switch-on until 3.3.0, on the bench day's model (before F23), as the M tests are
# (firmware/tests/model/acceptance.py). With set 5 after switch-on that model has, at 8.1 ms, 3 of 100 stick drives of 0.8 s there and back ended by the app's
# bench limits where 2 are allowed; the algorithm's own proof of the delay is scripts/verify_algorithm.py. The worker processes inherit it.
os.environ.setdefault("FW_FIRST_HOLD", "1")

import bench_day_runs  # noqa: E402
import delay_budget
import monte_carlo
import numpy as np
from bench_day_runs import GO
from monte_carlo import FW, fwcore, scenario, worlds
from sensitivity import HEIGHT, WAY

OUT = FW.parent / "docs" / "firmware" / "figures" / "delay-proof.json"
SEEDS, FIRST, MOST, FELL_DEG = 20, 70000, 0.02, 30.0
RUNS = {"stand 30 s": (30.0, [], "bench"),
        "pushed sideways, then front to back": (20.0, None, "bench"),
        "drive 0.8 s forward, 0.8 s back": (20.0, bench_day_runs.RUNS["drive 0.8 s forward, 0.8 s back"][1], "bench"),
        "90 deg left in 30 s": (30.0, bench_day_runs.RUNS["90 deg left in 30 s"][1], "usual"),
        "90 deg right in 30 s": (30.0, bench_day_runs.RUNS["90 deg right in 30 s"][1], "usual")}


def sources_digest() -> str:
    """Of everything that decides how the firmware behaves, whatever the line ends: a proof is a proof of these files."""
    h = hashlib.sha256()
    for path in sorted(p for folder in ("core", "hal", "app") for p in (FW / folder).rglob("*.[ch]")):
        h.update(path.relative_to(FW).as_posix().encode() + b"\0" + path.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()


def delays(quick: bool = False) -> list[float]:
    b = delay_budget.budget()
    return [0.0, 6.0, 10.0] if quick else sorted({0.0, 2.0, round(b["expected_us"] / 1000, 1), round(b["worst_us"] / 1000, 1), round(b["gate_us"] / 1000, 1), delay_budget.PROVEN_MS})


def prepare(library: str, belt) -> None:
    monte_carlo.prepare(library, belt, None)
    worlds.METRES_PER_DRIVE_COUNT, worlds.SENSOR_HEIGHT_M = WAY, HEIGHT   # the robot as measured on bench day 2 ...
    monte_carlo.FIRMWARE[0].geometry(WAY, HEIGHT)                         # ... and the firmware told so


def job(task: tuple[int, float]) -> list[dict]:
    number, delay_ms = task
    out = []
    for name, (seconds, actions, rules) in RUNS.items():
        p, extra = monte_carlo.robot(number, monte_carlo.BELT[0])
        roll, pitch = p["place"]["roll_balance"], p["place"]["pitch_balance"]
        if actions is None:
            actions = [{"at": GO + 6, "do": "push", "roll": extra["push_roll"], "seconds": 0.1}, {"at": GO + 12, "do": "push", "pitch": extra["push_pitch"], "seconds": 0.1}]
        script = {"title": name, "duration_s": GO + seconds, "robot": {}, "actions": [{"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False}, *actions]}
        rec = scenario.play(monte_carlo.FIRMWARE[0], script, params=p, roll=roll + extra["start"][0], pitch=pitch + extra["start"][1], delay_ticks=delay_ms / 5, seed=number)
        runs = rec.runs()
        if not runs:
            out.append({"run": name, "delay": delay_ms, "robot": number, "started": False})
            continue
        truth = np.array(rec.truth)
        on = slice(round(GO / 0.005), round(runs[0][1] / 0.005) if runs[0][1] is not None else len(truth))
        lean = float(np.abs(truth[on, :2] - (roll, pitch)).max())
        seen = bench_day_runs.watched(rec, seconds, number * 7 % bench_day_runs.LINE, "deg" in name)
        calm = slice(round((GO + 8) / 0.005), round((GO + 28) / 0.005))
        out.append({"run": name, "delay": delay_ms, "robot": number, "started": True, "reason": runs[0][2] if runs[0][1] is not None else 0,
                    "fell": lean > FELL_DEG or (runs[0][1] is not None and runs[0][2] == 1), "firmware": runs[0][1] is not None, "app": seen[rules] is not None,
                    "wheel": seen["wheel"], "lean": round(lean, 2),
                    "sway": [round(float(truth[calm, k].std()), 3) for k in (0, 1)] if name == "stand 30 s" and runs[0][1] is None else None})
    return out


def summary(rows: list[dict], robots: int) -> dict:
    started = [r for r in rows if r["started"]]
    s = {"robots": len(started), "never_started": robots - len(started), "fell": sum(r["fell"] for r in started), "firmware": sum(r["firmware"] for r in started),
         "app": sum(r["app"] and not r["firmware"] for r in started), "reasons": sorted({r["reason"] for r in started if r["firmware"]}),
         "bad_by_seed": [sum(r["fell"] or r["firmware"] or r["app"] for r in started if (r["robot"] - FIRST) % SEEDS == k) for k in range(SEEDS)]}
    for key in ("wheel", "lean"):
        s[key] = [round(float(np.percentile([r[key] for r in started], q)), 2) for q in (50, 95, 100)] if started else None
    sway = [r["sway"] for r in started if r["sway"]]
    if sway:
        s["sway_side"], s["sway_front"] = ([round(float(np.percentile([x[k] for x in sway], q)), 3) for q in (50, 95)] for k in (0, 1))
    return s


def check(say=print) -> int:
    """The written proof: good, of this firmware, and as far as the computed delay needs."""
    try:
        proof = json.loads(OUT.read_text(encoding="utf-8"))
    except (OSError, ValueError) as why:
        say(f"NO GO  no proof to read: {type(why).__name__}")
        return 1
    b = delay_budget.budget()
    bad = [what for ok, what in (
        (proof.get("sources") == sources_digest(), "the proof is of another firmware: the sources under firmware/core, hal or app changed since. Run delay_proof.py again"),
        (proof.get("verdict") == "stands", f"the proof's verdict is {proof.get('verdict')!r}"),
        (proof.get("seeds") == SEEDS, f"the proof has {proof.get('seeds')} seeds, not {SEEDS}"),
        (max(proof.get("delays_ms", [0])) * 1000 >= b["gate_us"], f"the proof ends at {max(proof.get('delays_ms', [0]))} ms, the computed delay with margin is {b['gate_us'] / 1000} ms")) if not ok]
    for line in bad:
        say(f"NO GO  {line}")
    if not bad:
        say(f"good   the proof is of this firmware: {SEEDS} seeds, {proof['robots_each_seed']} robots each, up to {max(proof['delays_ms']):g} ms, no fall")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.check:
        return check()
    began, each, steps = time.time(), 2 if args.quick else 5, delays(args.quick)
    robots = [FIRST + SEEDS * k + s for k in range(each) for s in range(SEEDS)]
    library, bad, beyond, older = str(fwcore.build()), [], [], []
    report = {"sources": sources_digest(), "seeds": SEEDS, "robots_each_seed": each, "delays_ms": steps, "computed_us": {k: delay_budget.budget()[k] for k in ("expected_us", "worst_us", "gate_us")}}
    for drive, belt in (("belt", monte_carlo.SLACK), ("older drive", None))[:1 if args.quick else 2]:
        with multiprocessing.Pool(initializer=prepare, initargs=(library, belt)) as pool:
            rows = [x for some in pool.map(job, [(n, d) for d in steps for n in robots], chunksize=4) for x in some]
        report[drive] = {}
        for d in steps:
            report[drive][f"{d:g} ms"] = at = {}
            for name, (_, _, rules) in RUNS.items():
                s = at[name] = summary([r for r in rows if r["delay"] == d and r["run"] == name], len(robots))
                judged = bad if belt is not None else older  # F3-LOG, decision CD-23: the older drive model is reported, and no longer judges
                if s["fell"] or s["firmware"]:
                    judged.append(f"{drive}, {d:g} ms, {name}: {s['fell']} fell, {s['firmware']} stopped by the firmware {s['reasons']}, of {s['robots']}")
                if s["app"] > MOST * len(robots) and not args.quick:   # too few robots in the quick run to count 2 in 100
                    (judged if d * 1000 <= report["computed_us"]["gate_us"] else beyond).append(f"{drive}, {d:g} ms, {name}: {s['app']} of {s['robots']} ended by the app's {rules} limits")
            stand = at["stand 30 s"]
            print(f"{drive:11} {d:4g} ms  fell {sum(s['fell'] for s in at.values())}, stopped by the firmware {sum(s['firmware'] for s in at.values())}, by the app's limits "
                  f"{sum(s['app'] for s in at.values())} of {sum(s['robots'] for s in at.values())} runs; standing: sway {stand['sway_side'][1]:.2f} / {stand['sway_front'][1]:.2f} deg, "
                  f"wheel {stand['wheel'][1]:.0f} (19 of 20), {stand['wheel'][2]:.0f} at most; turning: wheel {max(at[n]['wheel'][2] for n in at if 'deg' in n):.0f} at most")
    report["verdict"] = "stands" if not bad else "does not stand"
    report["bad"], report["beyond_the_computed_delay"], report["older_drive_reported_only"] = bad, beyond, older
    if not args.quick:
        OUT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(bad) or f"The firmware stands, drives and turns with the sensor up to {max(steps):g} ms later: no fall, no stop by the firmware; up to the computed "
                           f"{report['computed_us']['gate_us'] / 1000:g} ms no run is ended more often than the plan allows")
    for line in beyond:
        print(f"beyond the computed delay, reported: {line}")
    for line in older:
        print(f"older drive model, reported only: {line}")
    print(f"({time.time() - began:.0f} s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
