# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Every run of bench day 3 (docs/firmware/history/BENCH-DAY-3.md) on many simulated robots, watched as the app watches it. No robot.

    python firmware/scripts/bench_day_runs.py            # 300 robots on both drive models; writes docs/firmware/figures/bench-day-runs.json (half a minute)
    python firmware/scripts/bench_day_runs.py --runs 40  # fewer; writes nothing

The robots are monte_carlo.py's, as big as measured. Each is held up to 1 degree off its balance point and let go at the start. The app sees five status lines a second, at a moment of its own.
Counted are the runs its rules would end: the "Bench day" limits (a wheel at 100 at any time, above 90 later than 3 s after GO, a lean above 5 degrees), and its usual ones (a wheel above 100,
turning or not, a lean above 8). A run that ends by the firmware's own rules counts too. Exit status 1 if a run of the plan is stopped more often than it may be (MOST) on the drive
with its belt; the older drive model is reported only (F3-LOG, CD-23).
"""

from __future__ import annotations

import argparse
import json
import math
import multiprocessing
import sys
from pathlib import Path

import monte_carlo
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests" / "model"))
import fwcore  # noqa: E402
import scenario  # noqa: E402
import world as worlds  # noqa: E402

OUT = monte_carlo.OUT.with_name("bench-day-runs.json")
GO, LINE = 6.0, 40                             # s; ticks from one status line to the next
WHEEL, WHEEL_AT_ONCE, START_S, LEAN = 90, 100, 3.0, 5.0                     # app: BenchDay.cs
USUAL_WHEEL, USUAL_TURNING, USUAL_LEAN = 100, 100, 8.0                      # app: UnicycleProfile.cs, BalanceRules
TURN_S = 4.0                                   # s after GO
RUNS = {"stand 30 s": (30.0, []),
        "drive 0.8 s forward, 0.8 s back": (20.0, [{"at": GO + 5, "do": "drive", "angle": 270, "for": 0.8}, {"at": GO + 12, "do": "drive", "angle": 90, "for": 0.8}]),
        "15 deg left": (10.0, [{"at": GO + TURN_S, "do": "turn", "deg": 15}]),
        "15 deg right": (10.0, [{"at": GO + TURN_S, "do": "turn", "deg": -15}]),
        "90 deg left in 30 s": (30.0, [{"at": GO + TURN_S, "do": "turn", "deg": 90}]),
        "90 deg right in 30 s": (30.0, [{"at": GO + TURN_S, "do": "turn", "deg": -90}])}
MOST = {name: ("bench", 0.02) for name in RUNS}  # since 2.0.1 the bench day's wheel limits leave room for a turn (F3-LOG, CD-22)


def watched(rec, ends: float, phase: int, turns: bool) -> dict:
    """What the app's two sets of rules say to this run: seconds after GO at which they would end it, or None."""
    seen = {"bench": None, "usual": None}
    k = np.arange(round(GO / 0.005) + phase, min(len(rec.t), round((GO + ends) / 0.005)), LINE)
    wheels, estimate, zeros = np.abs(np.array(rec.wheels)[k, :2]).max(1), np.array(rec.estimate)[k], np.array(rec.zeros)[k]
    lean, at = np.abs(estimate - zeros).max(1), (k + 1) * 0.005 - GO
    usual = np.where(turns & (at > TURN_S), USUAL_TURNING, USUAL_WHEEL)
    for name, over in (("bench", (wheels >= WHEEL_AT_ONCE) | ((wheels > WHEEL) & (at > START_S)) | (lean > LEAN)), ("usual", (wheels > usual) | (lean > USUAL_LEAN))):
        if over.any():
            seen[name] = round(float(at[np.argmax(over)]), 2)
    late = at > START_S
    if not late.any():  # it ended before the first reading that counts
        return {**seen, "wheel": int(wheels.max(initial=0)), "lean": round(float(lean.max(initial=0.0)), 2)}
    return {**seen, "wheel": int(wheels[late].max()), "lean": round(float(lean[late].max()), 2)}


def job(number: int) -> list[dict]:
    out = []
    for name, (seconds, actions) in RUNS.items():
        p, extra = monte_carlo.robot(number, monte_carlo.BELT[0])
        roll, pitch = p["place"]["roll_balance"], p["place"]["pitch_balance"]
        script = {"title": name, "duration_s": GO + seconds, "robot": {}, "actions": [{"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False}, *actions]}
        rec = scenario.play(monte_carlo.FIRMWARE[0], script, params=p, roll=roll + extra["start"][0], pitch=pitch + extra["start"][1], delay_ticks=extra["delay_ticks"], seed=number)
        runs, turned = rec.runs(), 0.0
        own = not runs or runs[0][1] is not None
        if "deg" in name and not own:
            yaw = np.array(rec.truth)[:, 2]
            turned = round(float(yaw[-1] - yaw[round((GO + TURN_S) / 0.005)]), 1)
        out.append({"run": name, "robot": number, "firmware": own, "turned": turned, **watched(rec, seconds, number * 7 % LINE, "deg" in name)})
    return out


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=300, help="robots")
    args = parser.parse_args(argv)
    worlds.METRES_PER_DRIVE_COUNT, worlds.SENSOR_HEIGHT_M = math.pi * 0.066 / 3117, 0.165  # bench day 2
    library, result, bad = str(fwcore.build()), {"robots": args.runs}, []
    for drive, belt in (("belt", monte_carlo.SLACK), ("older drive", None)):
        with multiprocessing.Pool(initializer=monte_carlo.prepare, initargs=(library, belt, None)) as pool:
            rows = [x for some in pool.map(job, range(args.runs), chunksize=4) for x in some]
        result[drive] = {}
        for name in RUNS:
            r = [x for x in rows if x["run"] == name]
            s = {"firmware": sum(x["firmware"] for x in r), "bench": sum(x["bench"] is not None for x in r), "usual": sum(x["usual"] is not None for x in r),
                 **{k: [float(np.percentile([x[k] for x in r], q)) for q in (50, 95, 100)] for k in ("wheel", "lean")}}
            if "deg" in name:
                s["turned"] = [float(np.percentile(np.abs([x["turned"] for x in r if not x["firmware"]]), q)) for q in (5, 50, 95)]
            result[drive][name] = s
            rules, most = MOST[name]
            if s[rules] + s["firmware"] > most * args.runs and belt is not None:  # the older drive model is reported, and no longer judges (F3-LOG, CD-23)
                bad.append(f"{drive}, {name}: {s[rules]} stopped by the {rules} limits, {s['firmware']} by the firmware")
            print(f"{drive:11} {name:38} stopped by the firmware {s['firmware']}, by Bench day {s['bench']}, by the usual limits {s['usual']} of {args.runs}; later than 2 s: wheel "
                  + " / ".join(f"{x:.0f}" for x in s["wheel"]) + ", lean " + " / ".join(f"{x:.1f}" for x in s["lean"]) + " (middle / 19 of 20 / worst)"
                  + (f"; turned {s['turned'][0]:.0f} / {s['turned'][1]:.0f} / {s['turned'][2]:.0f} deg" if "turned" in s else ""))
    if args.runs >= 300:
        OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(bad) or "Every run of the plan stays inside the limits chosen for it")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
