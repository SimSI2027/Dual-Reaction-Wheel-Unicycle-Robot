# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Many simulated robots, each with one fault at a moment of its own: does it stand on where it should, and stop where it must?

    python firmware/scripts/fault_campaign.py                # robots 0 to 9999; writes docs/firmware/figures/faults.json
    python firmware/scripts/fault_campaign.py --runs 200     # fewer; writes nothing
    python firmware/scripts/fault_campaign.py --first 4711 --runs 1 -v   # one of them again

The robots are monte_carlo.py's. Each is pushed, drives 2 s and turns by 90 deg; the fault (FAULTS, by the robot's number) comes 6 to 34 s
after the start, so in the middle of any of that or between. The limits are the specification's (04-safety), with the time the body itself
needs to show it. The same rules on the linked firmware: tests/target/test_rules.py. Nothing here touches a robot.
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

OUT = FW.parent / "docs" / "firmware" / "figures" / "faults.json"
TILT, BATTERY, FLY_SPEED, FLY_CMD, DRIVE_SPEED, DRIVE_CMD, LINK, SENSOR = range(1, 9)
LOST = (TILT, FLY_SPEED, FLY_CMD, DRIVE_SPEED, DRIVE_CMD)   # the body no longer answers: which rule sees it first depends on where it was
# name: (action, allowed reasons, at the latest after s); None: it must stand on
FAULTS = {
    "one sample in ten missing": ({"do": "sensor", "fault": "missing", "every": 10}, None, 0),
    "three samples missing, once a second": ({"do": "sensor", "fault": "missing", "every": 200, "skip": 3}, None, 0),
    "one false sample": ({"do": "sensor", "fault": "false", "axis": 0, "deg_s": 1000}, None, 0),
    "one false sample in fifty": ({"do": "sensor", "fault": "false", "axis": 0, "deg_s": 1000, "once": False, "every": 50}, None, 0),
    "one false edge in twenty": ({"do": "sensor", "fault": "edges", "every": 20}, None, 0),
    "a slippery floor": ({"do": "floor", "value": 0.5}, None, 0),
    "battery at 22.5 V": ({"do": "battery", "mv": 22500}, None, 0),
    "samples stop": ({"do": "sensor", "fault": "missing"}, (SENSOR,), 0.03),
    "readings freeze": ({"do": "sensor", "fault": "freeze"}, (SENSOR, *LOST), 0.11),
    "every sample false": ({"do": "sensor", "fault": "false", "axis": 0, "deg_s": 1000, "once": False}, (SENSOR,), 0.03),
    "the angles jump by 12 deg": ({"do": "sensor", "fault": "jump"}, (SENSOR,), 0.02),
    "every second sample missing": ({"do": "sensor", "fault": "missing", "every": 2}, (SENSOR,), 0.5),
    "every second tick a false edge": ({"do": "sensor", "fault": "edges", "every": 2}, (SENSOR,), 0.5),
    "battery at 21.5 V": ({"do": "battery", "mv": 21500}, (BATTERY,), 5.02),
    "no more frames": ({"do": "link", "value": False}, (LINK,), 63.02),   # SF-6 from 2.9.1 on: it holds its place and balances on; motors off 63 s after the last frame (3.02 until F16: 2.0.0's 3 s)
    "wheel A blocked": ({"do": "block", "wheel": "a", "value": True}, LOST, 1.0),
    "wheel B blocked": ({"do": "block", "wheel": "b", "value": True}, LOST, 1.0),
    "drive wheel blocked": ({"do": "block", "wheel": "c", "value": True}, LOST, 3.0),
    "grabbed": ({"do": "hold", "value": True}, LOST, 3.5),
    "lifted": ({"do": "hold", "value": "air"}, LOST, 3.0),
}

HANDS = ("grabbed", "lifted")   # their clock waits while the wheels rest (M15 and M16, questions Q27 and Q33)


def one(job: tuple) -> dict:
    number, belt, *hands = job  # hands: give way like this (dyn.hand), scripts/soft_hands.py; else a clamp
    p, extra = monte_carlo.robot(number, belt)
    rng = np.random.default_rng(490000 + number)
    name = list(FAULTS)[number % len(FAULTS)]
    action, reasons, within = FAULTS[name]
    at = round(round(200 * (6.0 + rng.uniform(6.0, 34.0))) / 200, 3)
    action = {**action, "at": at, **({"hands": hands[0]} if hands and hands[0] else {})}
    if action.get("fault") == "false":
        action.update(axis=int(rng.integers(3)), deg_s=float(rng.choice([-1, 1]) * rng.uniform(200, 2000)))
    scn = monte_carlo.script(extra)
    scn = {**scn, "duration_s": at + max(within + 1.0, 15.0), "actions": [*(a for a in scn["actions"] if a["do"] != action["do"] or a["at"] < at), action]}
    place = p["place"]
    rec = scenario.play(monte_carlo.FIRMWARE[0], scn, params=p, roll=place["roll_balance"] + extra["start"][0], pitch=place["pitch_balance"] + extra["start"][1],
                        delay_ticks=extra["delay_ticks"], seed=number)
    runs = rec.runs()
    result = {"number": number, "fault": name, "at": at, "reason": None, "after": None}
    if hands:  # how hard the reaction wheels work from then on, and the drive wheel's fastest
        wheels = np.abs(np.array(rec.wheels)[round(at * 200):])
        if len(wheels) == 0:
            return {**result, "what": "fell before"}
        result.update(reaction_rms=round(float(np.sqrt((wheels[:, :2] ** 2.0).mean())), 1), reaction_most=int(wheels[:, :2].max()), drive_most=int(wheels[:, 2].max()))
    if not runs:
        return {**result, "what": "never started"}
    _, end, why = runs[0]
    if end is not None:
        result.update(reason=why, after=round(end - at, 3))
        if end < at:
            return {**result, "what": "fell before"}
    if reasons is None and end is not None:  # would it have fallen anyway?
        scn["actions"].remove(action)
        alone = scenario.play(monte_carlo.FIRMWARE[0], scn, params=p, roll=place["roll_balance"] + extra["start"][0],
                              pitch=place["pitch_balance"] + extra["start"][1], delay_ticks=extra["delay_ticks"], seed=number).runs()
        return {**result, "what": "WRONG" if alone[0][1] is None else "falls without the fault too"}
    if reasons is None:
        return {**result, "what": "right"}
    if name in HANDS and (end is None or end - at > within):  # its wheels may have rested
        result["idle"] = round(rec.idle_for(at, rec.t[-1] if end is None else end), 3)
        return {**result, "what": "right" if rec.stopped_in_time(at, end, within) and (end is None or why in reasons) else "WRONG"}
    return {**result, "what": "right" if end is not None and why in reasons and end - at <= within + 1e-6 else "WRONG"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=10000)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--older-drive", action="store_true")
    parser.add_argument("--only", default="", help="only the faults with this in their name; writes nothing")
    parser.add_argument("-v", action="store_true", help="every run")
    args = parser.parse_args()
    belt = None if args.older_drive else monte_carlo.SLACK
    jobs = [(n, belt) for n in range(args.first, args.first + args.runs) if args.only in list(FAULTS)[n % len(FAULTS)]]
    with multiprocessing.Pool(initializer=monte_carlo.prepare, initargs=(str(fwcore.build()), belt, None)) as pool:
        results = pool.map(one, jobs, chunksize=20)
    table, wrong = {}, [r for r in results if r["what"] == "WRONG"]
    for name, (_, reasons, within) in FAULTS.items():
        mine = [r for r in results if r["fault"] == name]
        judged = [r for r in mine if r["what"] in ("right", "WRONG")]
        if not mine:
            continue
        seen = sorted({r["reason"] for r in judged if r["reason"]})
        after = sorted(r["after"] for r in judged if r["after"] is not None)
        table[name] = {"robots": len(judged), "right": sum(r["what"] == "right" for r in judged), "reasons": {str(x): sum(r["reason"] == x for r in judged) for x in seen},
                       **({"idle_first": sum("idle" in r for r in judged)} if name in HANDS else {}), **({"limit_s": within, "median_s": after[len(after) // 2], "worst_s": after[-1]} if reasons and after else {})}
        print(f"{name:38} {table[name]}")
    before = {w: sum(r["what"] == w for r in results) for w in ("never started", "fell before", "falls without the fault too")}
    for r in results if args.v else wrong[:40]:
        print("  ", r)
    print(f"{'FAIL' if wrong else 'ok  '} faults: {len(results)} robots, {len(wrong)} wrong; {before}")
    if args.runs >= 10000 and not args.only:
        out = OUT.with_name("faults-older-drive.json") if args.older_drive else OUT
        out.write_text(json.dumps({"first": args.first, "robots": len(results), **before, "faults": table, "wrong": wrong}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
