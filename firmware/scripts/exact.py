# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How exact the turns of a flight were and how long each drive waited, measured on a recording as campaign17.py measures them on the model (flight 6).

    python firmware/scripts/exact.py <recording.jsonl or .jsonl.gz, or a folder: every recording of its newest day> [--scale LEFT RIGHT]
    python firmware/scripts/exact.py --self-test          # simulated robots: what this reads from their recording against the model's truth

turns    the heading when the next move is asked for (the app asks when the turn is over, half a second or so later) less the heading when the turn was asked
         for, less the angle: by the gyro's own count. **That is the truth only with a calibrated gyro**: note 13 says which scale a run flew with. A run without
         one can be put right afterwards with --scale (steps of 1/4000, as the calibration gave them). A + B when the next move is asked for
wait     from a drive's order until the wheel does 2 counts a tick its way over 0.2 s; stands: seconds below 1.5 counts a tick after that, less its last 0.6 s
The recording is 25 or 50 rows a second, the campaign's figures 200: a wait is known to 0.04 s. Reads files; nothing here touches a robot.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import flight_report
import run_line

SCALE_NOTE, STEPS = 13, 4000.0


def scale_flown(lines: list[dict], began: float, ended: float) -> tuple[int, int] | None:
    """Note 13 of a run: the scale of its gyro it flies with."""
    return next(((x["a"], x["b"]) for x in lines if x.get("k") == "fn" and x["what"] == SCALE_NOTE and began - 1.0 <= x["t"] <= ended), None)


def orders_of(lines: list[dict], began: float, ended: float) -> list[tuple[float, str, float]]:
    out: list[tuple[float, str, float]] = []
    for x in (x for x in lines if x.get("k") == "tx" and began <= x["t"] <= ended):
        deg, quarters = run_line.turn_of(x), run_line.distance_of(x)
        what = ("turn", deg) if deg is not None else ("drive", float(quarters)) if quarters is not None else ("home", 0.0) if x.get("name") == "come_home" else None
        if what is None:
            continue
        if out and out[-1][1:] == what and what[0] != "turn" and x["t"] - out[-1][0] < 6.0 and not flight_report.over_at(lines, out[-1][0], x["t"]):
            continue                                                 # asked again because it was not taken yet: the wait is counted from the first
        out.append((x["t"], *what))
    return out


def of_run(lines: list[dict], began: float, ended: float, scale: tuple[int, int] | None = None) -> dict:
    """scale: put a run right that flew without one."""
    rows = run_line.at_25([x for x in lines if x.get("k") == "fd" and began - 0.1 <= x["t"] <= ended + 0.1])
    orders, turns, drives = orders_of(lines, began, ended), [], []
    if len(rows) < 25:
        return {"scale": None, "turns": [], "drives": []}
    t = np.array([x["t"] for x in rows])
    yaw, drive = np.array([x["yaw"] for x in rows], float), np.array([x["drive"] for x in rows], float)
    common = np.array([x["fly_a"] + x["fly_b"] for x in rows], float)
    if scale:
        step = np.diff(yaw, prepend=yaw[0])
        yaw = yaw[0] + np.cumsum(step * np.where(step > 0, 1 + scale[0] / STEPS, 1 + scale[1] / STEPS))
    dt = 0.04
    at = lambda when: int(min(len(t) - 1, max(0, np.searchsorted(t, when) - 1)))    
    last = None
    for k, (when, what, value) in enumerate(orders):
        nxt = orders[k + 1][0] if k + 1 < len(orders) else ended
        i0, i1 = at(when), at(nxt)
        if i1 - i0 < 6:
            continue
        if what == "turn":
            went = yaw[i1] - yaw[i0]
            other = abs(value) == 180 and went * value < 0
            turns.append({"t": when - began, "deg": value, "other": bool(other), "error": float(went - (-value if other else value)), "left": float(abs(common[i1])),
                          "began": float(common[i0] * (1 if (value > 0) != other else -1)), "same_way": last is not None and last * value > 0})
            last = value
        elif what == "drive":
            way = 1.0 if value > 0 else -1.0
            done = flight_report.over_at(lines, when, nxt)
            i2 = at(done) if done is not None else i1
            if i2 - i0 < 10:
                continue
            speed = np.convolve(way * drive[i0:i2], np.ones(5) / 5.0, "same")
            going = speed >= 2.0
            out = int(np.argmax(going)) if going.any() else i2 - i0
            after = np.convolve(way * drive[i0 + out:i2], np.ones(5) / 5.0, "same") if i2 - i0 - out > 5 else np.zeros(1)
            drives.append({"t": when - began, "wait": out * dt, "stands": max(0.0, float(np.sum(after < 1.5)) * dt - 0.6), "off": float(np.ptp(yaw[i0:i0 + out + 1])), "began": float(common[i0])})
            last = None
        else:
            last = None
    return {"scale": scale_flown(lines, began, ended), "turns": turns, "drives": drives}


def tables(runs: list[tuple[int, dict]], corrected: tuple[int, int] | None = None) -> list[str]:
    turns, drives = [x for _, r in runs for x in r["turns"]], [x for _, r in runs for x in r["drives"]]
    if not turns and not drives:
        return []
    three = lambda v: f"{np.median(np.abs(v)):.1f} ({np.percentile(np.abs(v), 90):.1f}, {np.max(np.abs(v)):.1f})" if len(v) else "-"    
    how = "Measured as `campaign17.py` measures the model: a turn's error when the next move is asked for; a drive's wait from its order until the wheel goes. Middle (nine in ten, most)."
    out = ["## Turns by the gyro's own count, and the waits", "", how]
    flown = {n: r["scale"] for n, r in runs}
    known = {n: s for n, s in flown.items() if s}
    if corrected:
        out.append(f"The headings were put right with the scale {corrected[0]} {corrected[1]} of 4000 (--scale).")
    elif len(known) == len(runs):
        out.append("**Every run flew with its gyro's scale told** (note 13): " + "; ".join(f"run {n} {s[0] / 40:+.2f} %, {s[1] / 40:+.2f} %" for n, s in known.items()) + ". So the count is the truth, as far as the calibration is.")
    else:
        out.append(f"**{'No run' if not known else 'Not every run'} flew with its gyro's scale told** (note 13): the errors are by a gyro that may be off, and not the truth.")
    out += ["", "| Turn | n | Error, deg | Within 1 deg | A + B left | the other way round |", "|---|---|---|---|---|---|"]
    for size in (15, 45, 90, 180, 360):
        mine = [x for x in turns if abs(x["deg"]) == size]
        if mine:
            out.append(f"| {size} deg | {len(mine)} | {three([x['error'] for x in mine])} | {sum(abs(x['error']) <= 1.0 for x in mine)} of {len(mine)} | {three([x['left'] for x in mine])} | "
                       f"{sum(x['other'] for x in mine) if size == 180 else '-'} |")
    if drives:
        waits = (f"Drives by distance: {len(drives)}. Wait {three([x['wait'] for x in drives])} s, **more than 1 s: {sum(x['wait'] > 1.0 for x in drives)} of {len(drives)}**; together "
                 f"{sum(x['wait'] for x in drives):.0f} s; the body turned meanwhile {three([x['off'] for x in drives])} deg; stood in its middle more than 1 s: {sum(x['stands'] > 1.0 for x in drives)}.")
        out += ["", waits, "", "Each: " + ", ".join(f"{x['wait']:.1f} s with A + B {x['began']:.0f}" for x in drives) + "."]
    return [*out, ""]


def self_test(robots: int = 3) -> int:
    """The model's truth against what is read from the same run's recording, 25 rows a second."""
    import campaign17
    import delay_proof  # noqa: F401
    import motion
    import room
    import rule13

    library = rule13.library_of("now")
    bad, waits, errors = [], [], []
    room.prepare(library)
    for number in range(131000, 131000 + robots):
        for name in ("Flight 4: out and back", "F17: eighth turns"):
            rec, _, _ = room.played((name, number, "now", "flight4"))
            began, ended = rec.runs()[0][:2]
            mine = of_run(motion.lines_of(rec, 8), began, ended if ended is not None else len(rec.t) * 0.005)
            real = campaign17.one(("now", library, "plain", name, number, 0, None))
            if (len(mine["turns"]), len(mine["drives"])) != (len(real["turns"]), len(real["drives"])):
                bad.append(f"{name} {number}: {len(mine['turns'])} turns and {len(mine['drives'])} drives for {len(real['turns'])} and {len(real['drives'])}")
                continue
            errors += [abs(a["error"] - b["later"]) for a, b in zip(mine["turns"], real["turns"])]
            waits += [abs(a["wait"] - b["wait"]) for a, b in zip(mine["drives"], real["drives"])]
    if errors and np.percentile(errors, 90) > 0.5:
        bad.append(f"turns read {np.percentile(errors, 90):.2f} deg off the truth in one of ten")
    if waits and np.percentile(waits, 90) > 0.15:
        bad.append(f"waits read {np.percentile(waits, 90):.2f} s off in one of ten")
    print(f"{'FAIL' if bad or not errors or not waits else 'ok  '} {len(errors)} turns and {len(waits)} waits of simulated recordings against the model's truth"
          + (f" (most {max(errors):.2f} deg and {max(waits):.2f} s off)" if errors and waits else "") + (": " + "; ".join(bad) if bad else ""))
    return 1 if bad or not errors or not waits else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("recordings", nargs="*", type=Path)
    parser.add_argument("--scale", nargs=2, type=int, metavar=("LEFT", "RIGHT"))
    parser.add_argument("--json", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.recordings:
        parser.error("a recording or a folder of them, or --self-test")
    runs, n = [], 0
    for _, lines in flight_report.recordings_of(args.recordings):
        for began, ended in run_line.runs_of(lines):
            n += 1
            runs.append((n, of_run(lines, began, ended, tuple(args.scale) if args.scale else None)))
    print("\n".join(tables(runs, tuple(args.scale) if args.scale else None)))
    if args.json:
        args.json.write_text(json.dumps(runs, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
