# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Does a robot that only stands keep the way it faces, also on a slippery floor? Simulated robots only (question Q34).

    python firmware/scripts/heading_hold.py                # robots 0 to 999 on each drive, 5 minutes each; writes docs/firmware/figures/heading-hold.json
    python firmware/scripts/heading_hold.py --runs 100     # fewer; writes nothing
    python firmware/scripts/heading_hold.py --library X    # another build of the firmware core (fwsim), to compare; writes nothing

The robots are monte_carlo.py's, but the floor holds only 0.5 to 1.2 times as much as the recorded one (there: 1 to 2 times). Nobody asks for a
turn. Every 20 s each is pushed, sideways and front to back in turn. Told for those that stand: how far the robot is from where it faced when it
was let go, at most; and how far it turns in its worst minute, from the minute's first second to its last. Nothing here touches a robot.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import monte_carlo  # noqa: E402
from monte_carlo import FW, fwcore, scenario  # noqa: E402

OUT = FW.parent / "docs" / "firmware" / "figures" / "heading-hold.json"
MINUTES = 5
LOST_DEG = 75.0  # further than any one push turns it. S25: was 20; since bench day 6 the model knows that rolling turns the body, and a push that sends the wheel off at 20
                 # counts a tick turns it by 25 to 45 deg at once on such a floor. The hold does not undo that much; between the pushes it holds within a few
                 # F4: 20 cannot come back with this law: of 200 robots 101 end more than 20 deg off and 14 more than 75; the rare robots 59 and 45.
                 # Those robots still carry the twist that was the USB cable's (data pack results/twist.md); what the floor does to a rolling robot
                 # without a cable, bench day 8's heading over Bluetooth will show


def one(job: tuple) -> dict:
    number, belt = job
    p, extra = monte_carlo.robot(number, belt)
    rng = np.random.default_rng(790000 + number)
    p["floor"] = float(rng.uniform(0.5, 1.2))
    pushes = [{"at": 6.0 + 20.0 * n, "do": "push", "seconds": 0.1, **({"roll": float(rng.choice([-1, 1]) * rng.uniform(60, 200))} if n % 2 else {"pitch": float(rng.choice([-1, 1]) * rng.uniform(100, 500))})}
              for n in range(1, 3 * MINUTES)]
    scn = {"title": "standing on a slippery floor", "duration_s": 6 + 60 * MINUTES, "robot": {}, "actions": [{"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False}, *pushes]}
    place = p["place"]
    rec = scenario.play(monte_carlo.FIRMWARE[0], scn, params=p, roll=place["roll_balance"] + extra["start"][0], pitch=place["pitch_balance"] + extra["start"][1],
                        delay_ticks=extra["delay_ticks"], seed=number)
    runs = rec.runs()
    result = {"number": number, "floor": round(p["floor"], 2), "delay": extra["delay_ticks"]}
    if not runs or runs[0][1] is not None:
        return {**result, "stood": False, "started": bool(runs), "reason": runs[0][2] if runs else rec.reason[-1]}
    yaw = np.array(rec.truth)[6 * 200 + 400:, 2]
    minute = [abs(float(yaw[min(k + 12000, len(yaw)) - 1] - yaw[k])) for k in range(0, len(yaw) - 6000, 12000)]
    return {**result, "stood": True, "off": float(np.abs(yaw - yaw[0]).max()), "minute": max(minute)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=1000)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--library", help="use this build of the core instead of today's source")
    args = parser.parse_args()
    library, table = args.library or str(fwcore.build()), {}
    for drive, belt in (("belt", monte_carlo.SLACK), ("older drive", None)):
        with multiprocessing.Pool(initializer=monte_carlo.prepare, initargs=(library, belt, None)) as pool:
            results = pool.map(one, [(n, belt) for n in range(args.first, args.first + args.runs)], chunksize=2)
        stood = [r for r in results if r["stood"]]
        table[drive] = t = {"robots": len(results), "never started": sum(not r["stood"] and not r["started"] for r in results), "stood": len(stood)}
        for key in ("off", "minute"):
            t[f"{key}_deg"] = {name: round(float(np.percentile([r[key] for r in stood], q)), 1) for name, q in (("median", 50), ("p95", 95), ("p99", 99), ("worst", 100))}
        lost = sorted((r for r in stood if r["off"] > LOST_DEG), key=lambda r: -r["off"])
        t["turned away"] = len(lost)
        t["these"] = [[r["number"], r["floor"], r["delay"], round(r["off"], 1)] for r in lost[:20]]
        t["fell"] = [[r["number"], r["reason"]] for r in results if not r["stood"] and r["started"]]
        print(drive, json.dumps(t), flush=True)
    if args.runs >= 1000 and not args.library:
        OUT.write_text(json.dumps({"first": args.first, "minutes": MINUTES, "table": table}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
