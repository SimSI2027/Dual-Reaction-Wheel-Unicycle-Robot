# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How smooth is the motion? The same measures for a recorded run and for a simulated one, step by step of the bench day's test pattern. No robot.

    python firmware/scripts/smoothness.py --real                     # the recordings with 200 or 50 rows a second and moves in them
    python firmware/scripts/smoothness.py --sim [--robots 16]        # today's sources on test_pattern.py's bench robots, without the cable
    python firmware/scripts/smoothness.py --sim --cable --library X  # with the cable; another build of the core (fwcore.build)
    ... --drive 2.0     the pattern's drives last so many seconds (simulation only)
    ... --json file     every single step's numbers

Both are read from the robot's own USB frames (heading, gyro, encoders), so sensor noise is in both. Nothing is drawn or shown smoother than it was: only the
measures below filter, both alike, and the unfiltered count of the first look is told beside them.

Turn, from the moment it is asked for until 1.5 s after the firmware calls it over (or until the next one):
    starts    how often the body sets off: the turn rate (Gauss, sd 15 ms) rises over 10 deg/s after it was below 3 deg/s for 0.1 s. 1 is one sweep
    raw       the gyro's own readings that cross 10 deg/s upward: the CoS's first look; the frame's ringing and noise count too
    path      degrees turned to and fro for each degree of the turn: 1.0 never goes back
    peak      deg/s, of the same filtered rate;    jerk: RMS of its second derivative, 1000 deg/s3 (Gauss, sd 25 ms)
    took      s until the firmware calls it over;  off: deg from what was asked, 1.5 s after that
    rolled    cm between the wheel's furthest places while it lasts
Drive, from the key to 3 s after its release:
    swing     deg between the furthest headings;   left: deg off the heading of its start at the end
    jerk      RMS of the wheel's speed's second derivative, m/s3 (Gauss, sd 25 ms) in the first and the last second, the last one from the key's release
    pitched   deg between the furthest leans front to back;   top: counts a tick
Standing (from 2 s after the hands open; the last minute from its tenth second):
    reversals the drive wheel's changes of direction a second, of one count and more
    side, front   rocking, deg RMS;   wheel: mean speed of the faster reaction wheel, units;   turned: deg between the furthest headings in 10 s
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import multiprocessing
import re
import sys
from pathlib import Path

import numpy as np

FW = Path(__file__).resolve().parents[1]
PACK = FW.parent / "docs" / "research" / "data-pack"
sys.path[:0] = [str(FW / "scripts"), str(FW / "tests" / "model")]
METRES = math.pi * 0.066 / 3117           # a count of the drive wheel (bench day 2)
CSV_CLOCK = 0.9935                        # docs/research/data-pack/scripts/pattern_steps.py
AFTER_TURN, AFTER_DRIVE = 1.5, 3.0
BROKEN_OFF = 0.3   # a turn that ended further from its angle than this share of it (10 degrees at least) was broken off: by a key, a stop, the run's end. It is no measure of a turn
TURN = ("starts", "raw", "path", "peak", "jerk", "took", "off", "rolled")
DRIVE = ("swing", "left", "jerk_start", "jerk_end", "pitched", "top")
STAND = ("reversals", "side", "front", "wheel", "turned")


def gauss(x: np.ndarray, sd: float, fs: float) -> np.ndarray:
    n = max(1, math.ceil(4 * sd * fs))
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / (sd * fs)) ** 2)
    return np.convolve(np.pad(x, n, mode="edge"), k / k.sum(), "valid")


def starts(rate: np.ndarray, fs: float, go: float = 10.0, rest: float = 3.0, rests: float = 0.1) -> int:
    count, still, ready = 0, 0, True
    for r in np.abs(rate):
        still = still + 1 if r < rest else 0
        ready = ready or still >= rests * fs
        if ready and r > go:
            count, ready = count + 1, False
    return count


def turn_of(d: dict, a: float, over: float, until: float, asked: float) -> dict:
    fs, k = d["fs"], (d["t"] >= a) & (d["t"] < min(until, over + AFTER_TURN))
    yaw, rate = d["yaw"][k], gauss(d["rate"], 0.015, d["fs"])[k]
    slow = gauss(d["rate"], 0.025, fs)[k]
    raw = np.abs(d["rate"][k])
    way = np.cumsum(d["drive"][k])
    begun = yaw[:max(1, int(0.05 * fs))].mean()
    return {"starts": starts(rate, fs), "raw": int(((raw[1:] > 10) & (raw[:-1] <= 10)).sum()), "path": float(np.abs(rate).sum() / fs / abs(asked)), "peak": float(np.abs(rate).max()),
            "jerk": float(np.sqrt(np.mean(np.diff(slow, 2) ** 2)) * fs * fs / 1000), "took": over - a, "off": float(yaw[-max(1, int(0.05 * fs)):].mean() - begun - asked),
            "rolled": float(np.ptp(way) * METRES * 100)}


def drive_of(d: dict, a: float, b: float) -> dict:
    fs, t = d["fs"], d["t"]
    k = (t >= a) & (t < b + AFTER_DRIVE)
    yaw, speed = d["yaw"][k], gauss(d["drive"], 0.025, fs) * METRES * 200
    jerk = np.gradient(np.gradient(speed)) * fs * fs
    rms = lambda x: float(np.sqrt(np.mean(x ** 2)))
    return {"swing": float(np.ptp(gauss(yaw, 0.015, fs))), "left": float(yaw[-int(0.2 * fs):].mean() - yaw[:max(1, int(0.05 * fs))].mean()), "jerk_start": rms(jerk[(t >= a) & (t < a + 1)]),
            "jerk_end": rms(jerk[(t >= b) & (t < b + 1)]), "pitched": float(np.ptp(gauss(d["pitch"], 0.015, fs)[k])), "top": float(np.abs(gauss(d["drive"], 0.025, fs)[k]).max())}


def stand_of(d: dict, a: float, b: float) -> dict:
    k = (d["t"] >= a) & (d["t"] < b)
    moves = np.sign(d["drive"][k])
    moves = moves[moves != 0]
    ten = int(10 * d["fs"])
    yaw = gauss(d["yaw"][k], 0.015, d["fs"])
    return {"reversals": float((np.diff(moves) != 0).sum() / (b - a)), "side": float(np.std(d["roll"][k])), "front": float(np.std(d["pitch"][k])),
            "wheel": float(np.maximum(abs(d["a"][k]), abs(d["b"][k])).mean()), "turned": float(max(np.ptp(yaw[n:n + ten]) for n in range(0, max(1, len(yaw) - ten // 2), ten)))}


def steps_of(d: dict, moves: list, end: float) -> list[dict]:
    """moves: (kind, from, to, deg asked)"""
    out = [{"kind": "stand", "name": "first stand", **stand_of(d, 2.0, moves[0][1] if moves else end)}] if (moves[0][1] if moves else end) > 5 else []
    for n, (kind, a, b, deg) in enumerate(moves):
        until = moves[n + 1][1] if n + 1 < len(moves) else end
        if kind == "turn" and b - a > 0.5 and b + 0.3 < end:
            step = turn_of(d, a, b, max(until, b + 0.1), deg)
            out.append({"kind": "turn", "name": f"{abs(deg):g} {'left' if deg > 0 else 'right'}", "asked": abs(deg), "broken_off": abs(step["off"]) > max(10.0, BROKEN_OFF * abs(deg)), **step})
        elif kind == "drive" and b + AFTER_DRIVE < end:
            out.append({"kind": "drive", "name": "forward" if deg > 0 else "back", **drive_of(d, a, b)})
    if moves and end - moves[-1][2] > 20:
        out.append({"kind": "stand", "name": "last stand", **stand_of(d, moves[-1][2] + 10, end)})
    return out


def read(path: Path, fs: float) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    c = {k: np.array([float(r.get(k) or "nan") for r in rows]) for k in ("t", "roll", "pitch", "yaw", "gyro_yaw", "fly_a", "fly_b", "drive")}
    yaw = np.degrees(np.unwrap(np.radians(c["yaw"])))
    rate = c["gyro_yaw"] / 16.4 if np.isfinite(c["gyro_yaw"]).all() else np.gradient(yaw) * fs
    return {"fs": fs, "t": c["t"], "roll": c["roll"], "pitch": c["pitch"], "yaw": yaw, "rate": rate, "a": c["fly_a"], "b": c["fly_b"], "drive": c["drive"]}


def real() -> list[dict]:
    out = []
    for index in [PACK / "runs/index.csv", *sorted(PACK.glob("incoming/*/runs/index.csv"))]:
        for meta in csv.DictReader(index.read_text("utf-8").splitlines()):
            rate = float(meta.get("rate_hz") or 200)
            if rate < 25 or float(meta["seconds_on"]) < 9 or (index.parent.parent != PACK and any(r["run"] == meta["run"] for r in out)):
                continue
            clock, moves = CSV_CLOCK if meta.get("source", "usb") == "usb" else 1.0, []
            for what, a, b in re.findall(r"([^;]+?) ([\d.]+) to ([\d.]+)", meta["keys"]):
                a, b = float(a) * clock, float(b) * clock
                if "°" in what:
                    moves.append(("turn", a, b, float(re.search(r"(\d+)°", what)[1]) * (1 if "left" in what else -1)))
                elif "forward" in what or "back" in what:
                    moves.append(("drive", a, b, 1 if "forward" in what else -1))
                else:
                    moves.append(("key", a, b, 0))
            words = meta["keys"] and not moves  # moves told in words, without times: only the first seconds are sure to be a stand
            d = read(index.parent / (meta["run"] + ".csv.gz"), rate)
            on = min(float(meta["seconds_on"]), float(d["t"][-1]))
            if not words:
                out.append({"run": meta["run"], "firmware": meta["firmware"], "steps": steps_of(d, moves, on)})
    return out


def as_recorded(rec, go: float) -> dict:
    """The run as the robot's USB frames tell it."""
    import struct
    rows, last = [], None
    for usb in rec.frames:
        if len(usb) == 53 and usb[2] == 0xF1:
            last = struct.unpack(">12f", usb[4:52])
        rows.append(last or (0.0,) * 12)
    v = np.array(rows)
    return {"fs": 200.0, "t": np.arange(len(v)) * 0.005 - go, "roll": v[:, 0], "pitch": v[:, 1], "yaw": np.degrees(np.unwrap(np.radians(v[:, 2]))), "rate": v[:, 5] / 16.4,
            "a": v[:, 6], "b": v[:, 7], "drive": v[:, 8]}


def simulated(task) -> dict:
    number, late, cable, drive = task
    import test_pattern as tp
    tp.DRIVE_S = drive
    rec, _ = tp.play(number, late, robot=tp.bench_robot, cable=cable)
    times = [(a, b) for a, b in rec.notes.get("turn_times", []) if b is not None]
    runs = rec.runs()
    out = {"run": f"robot {number}", "whole": bool(runs) and runs[0][1] is None and len(times) == len(tp.TURNS), "reason": runs[0][2] if runs else -1}
    if not out["whole"]:
        return {**out, "steps": []}
    moves = [("drive", tp.FORWARD_AT, tp.FORWARD_AT + drive, 1), ("drive", tp.BACK_AT, tp.BACK_AT + drive, -1), *(("turn", a - tp.GO, b - tp.GO, deg) for (a, b), deg in zip(times, tp.TURNS))]
    d = as_recorded(rec, tp.GO)
    return {**out, "steps": steps_of(d, moves, float(d["t"][-1]))}


def simulate(robots: int, cable: bool = False, library: str | None = None, drive: float = 1.1, first: int | None = None) -> list[dict]:
    import delay_budget
    import delay_proof
    import monte_carlo
    late, first = delay_budget.budget()["gate_us"] / 1000, delay_proof.FIRST if first is None else first
    with multiprocessing.Pool(initializer=delay_proof.prepare, initargs=(str(library or monte_carlo.fwcore.build()), monte_carlo.SLACK)) as pool:
        return pool.map(simulated, [(first + n, late, cable, drive) for n in range(robots)], chunksize=1)


def table(groups: dict[str, list[dict]]) -> str:
    """Per group (a firmware): the middle, and in brackets 5 and 95 %, of all its steps."""
    lines = []
    every = [s for runs in groups.values() for r in runs for s in r["steps"]]
    other = sorted({s["asked"] for s in every if s["kind"] == "turn" and s.get("asked", 90) != 90 and not s.get("broken_off")}, reverse=True)
    # A turn by 15 or 45 degrees is not a turn by 90: each angle has its own table (the real data day has all three). Steps without an angle are the test pattern's, by 90.
    kinds = [("turn", TURN, "Turns by 90°", 90), *(("turn", TURN, f"Turns by {angle:g}°", angle) for angle in other), ("drive", DRIVE, "Drives", None), ("stand", STAND, "Standing", None)]
    for kind, keys, title, angle in kinds:
        lines += ["", f"| {title} | steps | " + " | ".join(k.replace("_", ", ") for k in keys) + " |", "|---|---|" + "---|" * len(keys)]
        for name, runs in groups.items():
            steps = [s for r in runs for s in r["steps"] if s["kind"] == kind and (angle is None or (s.get("asked", 90) == angle and not s.get("broken_off")))]
            if not steps:
                continue
            cells = []
            for key in keys:
                x = [abs(s[key]) if key in ("off", "left") else s[key] for s in steps]
                low, mid, high = np.percentile(x, (5, 50, 95))
                n = 0 if mid >= 20 else 1 if mid >= 1 else 2
                cells.append(f"{mid:.{n}f} ({low:.{n}f} to {high:.{n}f})")
            lines.append(f"| {name} | {len(steps)} | " + " | ".join(cells) + " |")
    broken = [f"{name}: {s['name']}, ended {abs(s['off']):.0f}° off" for name, runs in groups.items() for r in runs for s in r["steps"] if s.get("broken_off")]
    if broken:
        lines += ["", f"Left out, broken off: {'; '.join(broken)}."]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--sim", action="store_true")
    parser.add_argument("--robots", type=int, default=16)
    parser.add_argument("--cable", action="store_true")
    parser.add_argument("--library", nargs="*", help="name=file: builds of the core to measure instead of today's sources")
    parser.add_argument("--drive", type=float, default=1.1)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    groups: dict[str, list[dict]] = {}
    if args.real:
        for r in real():
            groups.setdefault(f"{r['firmware']}, real", []).append(r)
    if args.sim:
        for item in args.library or ["now="]:
            name, _, file = item.partition("=")
            rows = simulate(args.robots, args.cable, file or None, args.drive)
            groups[f"{name}, simulated{', cable' if args.cable else ''}"] = rows
            print(f"{name}: {sum(r['whole'] for r in rows)} of {len(rows)} made the pattern; stopped: {[(r['run'], r['reason']) for r in rows if not r['whole']]}", flush=True)
    print(table(groups))
    if args.json:
        args.json.write_text(json.dumps(groups, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
