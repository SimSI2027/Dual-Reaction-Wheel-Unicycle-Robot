# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Bench day 6's test pattern step by step: the real runs beside the same pattern on simulated robots. No robot, nothing is sent.

    python pattern_steps.py ../incoming/2026-12-21-a ../incoming/2026-12-21-b [--robots 40] [--out steps.md]

A real run is one whose `keys` in runs/index.csv are the moves of the app's test pattern; a run whose recording broke off gives the steps it has. A run that came over Bluetooth
(no cable) has five lines a second and no heading: its wheel peaks may be a little low, its heading is left open. A run of the open firmware's fast data (no cable either,
firmware-spec PR-19) has 50 or 25 rows a second with the heading; its time is the robot's own count of steps. A turn the app left out has no line of its own.
The simulated ones are firmware/scripts/test_pattern.py's: same firmware sources, same steps, robots on bench day 6's floor (bench_robot()), each a little
different, the sensor as late as computed at its worst.
A step is compared with the same step, never by the clock.

Of each step: the fastest reaction wheel; rocking (standard deviation) sideways and front to back; how far the heading went; for a turn also how long it took:
until the firmware called it over (or gave up, after 46 s), on the robot as in the simulation.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import itertools
import multiprocessing
import re
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO / "firmware/scripts"), str(REPO / "firmware/tests/model")]
END = 60.0
CSV_CLOCK = 0.9935      # t in a run's CSV counts 5 ms a row, and steps whose frame carries no reading have no row: this much slow against the app's clock, which `keys` has (292.9 s of 294.8)
STEPS = ("stand 10 s", "forward 1 s, then 5 s", "back 1 s, then 5 s", "90° left", "90° right", "left, 1 of 4", "left, 2 of 4", "left, 3 of 4", "left, 4 of 4", "stand 60 s")
TURNS = range(3, 9)


def measures(t, roll, pitch, yaw, wheel, a, b) -> dict:
    k = (t >= a) & (t < b) & np.isfinite(wheel)
    edge = max(1, min(20, k.sum() // 4))
    return {"wheel": float(wheel[k].max()), "side": float(np.std(roll[k])), "drive": float(np.std(pitch[k])),
            "turned": float(yaw[k][-edge:].mean() - yaw[k][:edge].mean()), "took": b - a}


def real(folder: Path) -> list[tuple[str, dict]]:
    out = []
    for meta in csv.DictReader((folder / "runs/index.csv").read_text("utf-8").splitlines()):
        clock = CSV_CLOCK if meta["source"] == "usb" else 1.0  # fast data: t is the robot's count of steps, with none left out
        moves = [(float(a) * clock, float(b) * clock) for a, b in re.findall(r"([\d.]+) to ([\d.]+) \(test pattern\)", meta["keys"])]
        if len(moves) < 3:
            continue
        with gzip.open(folder / "runs" / (meta["run"] + ".csv.gz"), "rt", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        t, roll, pitch, yaw, a, b = (np.array([float(r.get(c) or "nan") for r in rows]) for c in ("t", "roll", "pitch", "yaw", "fly_a", "fly_b"))
        yaw, wheel, length = np.degrees(np.unwrap(np.radians(yaw))), np.maximum(abs(a), abs(b)), float(meta["seconds_on"])
        starts = [0.0, *(m[0] for m in moves)]
        whole = len(moves) == 8 and length > moves[-1][1] + END - 5
        ends = [*starts[1:], moves[-1][1]] + ([length] if whole else [])
        starts += [max(moves[-1][1], length - END)] if whole else []
        steps = {n: measures(t, roll, pitch, yaw, wheel, x, y) for n, (x, y) in enumerate(zip(starts, ends, strict=True)) if y - x > 0.5}
        if not whole:
            steps.pop(max(steps))  # the step the recording broke off in
        out.append((meta["run"] + {"usb": "", "fast": " (fast data)"}.get(meta["source"], " (Bluetooth)"), steps))
    return out


def simulated(task) -> dict | None:
    import test_pattern as tp
    rec, _ = tp.play(*task[:2], robot=tp.bench_robot, cable=task[2])
    times = rec.notes.get("turn_times", [])
    if not rec.runs() or rec.runs()[0][1] is not None or len(times) < len(tp.TURNS) or times[-1][1] is None:
        return None
    truth, seen, wheel = np.array(rec.truth), np.array(rec.estimate), np.abs(np.array(rec.wheels, float)[:, :2]).max(1)
    t = np.arange(len(truth)) * 0.005 - tp.GO
    edges = [0.0, tp.FORWARD_AT, tp.BACK_AT, *(x - tp.GO for x, _ in times), times[-1][1] - tp.GO]
    steps = {n: measures(t, seen[:, 0], seen[:, 1], truth[:, 2], wheel, x, y) for n, (x, y) in enumerate(itertools.pairwise(edges))}  # the angles as the robot reads them, as in its recordings
    steps[9] = measures(t, seen[:, 0], seen[:, 1], truth[:, 2], wheel, t[-1] - END, t[-1])
    return steps


def table(runs: list[tuple[str, dict]], robots: list[dict]) -> str:
    lines = ["| Step | | " + " | ".join(name for name, _ in runs) + " | real, middle | simulated, middle (5 to 95 %) | real outside it |", "|---|---|" + "---|" * (len(runs) + 3)]
    for n, name in enumerate(STEPS):
        for key, title, digits in (("wheel", "wheel peak", 0), ("side", "rocking sideways, °", 2), ("drive", "rocking front to back, °", 2), ("turned", "heading went, °", 0), ("took", "took, s", 0)):
            if key == "took" and n not in TURNS:
                continue
            have = [steps[n][key] for _, steps in runs if n in steps and np.isfinite(steps[n][key])]
            if not have:
                continue
            low, middle, high = np.percentile([r[n][key] for r in robots], (5, 50, 95))
            outside = sum(not low <= x <= high for x in have)
            cells = [f"{steps[n][key]:.{digits}f}" if n in steps and np.isfinite(steps[n][key]) else "–" for _, steps in runs]
            lines.append(f"| {name if key == 'wheel' else ''} | {title} | " + " | ".join(cells) + f" | {np.median(have):.{digits}f} | {middle:.{digits}f} ({low:.{digits}f} to {high:.{digits}f}) | {outside} of {len(have)} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("sessions", nargs="+", type=Path)
    parser.add_argument("--robots", type=int, default=40)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--cable", action="store_true", help="the simulated robots with the USB cable in (results/twist.md); without, as runs are made since bench day 7")
    parser.add_argument("--library", type=Path, help="another firmware than the one here: a library fwcore.build() made of its sources")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    runs = [r for folder in args.sessions for r in real(folder)]
    import delay_budget
    import delay_proof
    import monte_carlo
    late = delay_budget.budget()["gate_us"] / 1000
    with multiprocessing.Pool(initializer=delay_proof.prepare, initargs=(str(args.library or monte_carlo.fwcore.build()), monte_carlo.SLACK)) as pool:
        robots = [r for r in pool.map(simulated, [(delay_proof.FIRST + n, late, args.cable) for n in range(args.robots)], chunksize=1) if r]
    text = f"{len(runs)} real runs of the pattern beside {len(robots)} of {args.robots} simulated robots that made it whole, {'with the USB cable in' if args.cable else 'without a cable'}.\n\n{table(runs, robots)}\n"
    print(text)
    if args.out:
        args.out.write_text(text, "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
