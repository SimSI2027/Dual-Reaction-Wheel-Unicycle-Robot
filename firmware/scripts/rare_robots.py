# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The robots that fell in the large campaigns, kept: do they stand now?

    python firmware/scripts/rare_robots.py            # all of them; fails if more than --most of the repaired ones fall

Each is a robot of monte_carlo.py by its number, or of soak.py. REPAIRED fell because of something that was changed since. EDGE still
fall: a plant faster than any recorded one, or a drive too weak and too late for it. Single robots near the edge change sides with the last
digit of a number, so a few of the repaired ones may fall on another compiler. Nothing here touches a robot.
"""

from __future__ import annotations

import argparse
import multiprocessing
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import false_stops  # noqa: E402
import fault_campaign  # noqa: E402
import heading_hold  # noqa: E402
import monte_carlo  # noqa: E402
from monte_carlo import fwcore  # noqa: E402

# S9: began to swing when the forward drive started (older drive model); a gentler start ramp
REPAIRED = {("older", "normal"): (10765, 10831, 10835, 11001, 12123, 12385, 13020, 13249, 13383, 13807, 13955, 14109, 14123, 14678, 14883, 15974,
                                  41124, 47132),  # these and the next: the weak-motor correction fed a sideways swing
            ("older", "mixed"): (41124, 47132), ("belt", "normal"): (47132,), ("belt", "mixed"): (41124, 47132)}
# S9: belt: recorded plant 4, made 3 to 19 % faster still, mostly with a weak, slow drive (51813: see S9-LOG). Older drive: the weakest drives of that model, plant 13's above all
EDGE = {("belt", "normal"): (10757, 13262, 14130, 15782, 17097, 54586, 58944, 51813), ("older", "normal"): (10857, 13406, 14239, 15001)}

# S11: SF-5's third clause as first written stopped them, healthy, on a heavy carpet with a weak drive motor (false_stops.py, set steady)
FALSE_STOPS = {"belt": (101473, 102228, 104719), "older": (105387, 107299, 109241)}

# S11, Q33: lifted in perfect balance, it rested for 14 s and was stopped 0.13 s after its drive wheel began to run. Right since M16's clock waits
RESTED = {"belt": (81679,)}

# S12, Q34: on a slippery floor the heading hold turned them round (heading_hold.py: 1314 and 27 deg in five minutes)
TURNED = {"belt": (78, 62), "older": (78,)}


def play(groups: dict) -> list[dict]:
    library, out = str(fwcore.build()), []
    for (drive, script), numbers in groups.items():
        belt = None if drive == "older" else monte_carlo.SLACK
        with multiprocessing.Pool(initializer=monte_carlo.prepare, initargs=(library, belt, None, script)) as pool:
            out += [{"drive": drive, "script": script, **r} for r in pool.map(monte_carlo.one, numbers, chunksize=1)]
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--most", type=int, default=2, help="so many of the repaired ones may fall")
    args = parser.parse_args()
    fallen = [r for r in play(REPAIRED) if not r["good"]]
    for r in fallen:
        print(f"     still falls: {r['number']} ({r['drive']}, {r['script']}) after {r['ended_s']} s, reason {r['reason']}")
    # F3-LOG, decision CD-23: the older drive model is reported, and no longer judges
    older, fallen = [r for r in fallen if r["drive"] == "older"], [r for r in fallen if r["drive"] != "older"]
    repaired = sum(len(numbers) for (drive, _), numbers in REPAIRED.items() if drive != "older")
    library, stopped = str(fwcore.build()), []
    for drive, numbers in FALSE_STOPS.items():
        with multiprocessing.Pool(initializer=monte_carlo.prepare, initargs=(library, None if drive == "older" else monte_carlo.SLACK, None)) as pool:
            stopped += [r for r in pool.map(false_stops.one, [(n, "steady") for n in numbers], chunksize=1) if r["what"] == "FALSE STOP"]
    print(f"{'FAIL' if stopped else 'ok  '} SF-5's third clause: {len(stopped)} of {sum(map(len, FALSE_STOPS.values()))} healthy robots stopped {[r['number'] for r in stopped]}")
    rested = []
    for drive, numbers in RESTED.items():
        with multiprocessing.Pool(initializer=monte_carlo.prepare, initargs=(library, None if drive == "older" else monte_carlo.SLACK, None)) as pool:
            rested += pool.map(fault_campaign.one, [(n, None if drive == "older" else monte_carlo.SLACK) for n in numbers], chunksize=1)
    late = [r for r in rested if r["what"] != "right"]
    print(f"{'FAIL' if late else 'ok  '} lifted at rest: {[(r['number'], r.get('idle'), r['after'], r['what']) for r in rested]}")
    turned = []
    for drive, numbers in TURNED.items():
        belt = None if drive == "older" else monte_carlo.SLACK
        with multiprocessing.Pool(initializer=monte_carlo.prepare, initargs=(library, belt, None)) as pool:
            turned += pool.map(heading_hold.one, [(n, belt) for n in numbers], chunksize=1)
    away = [r for r, drive in zip(turned, [d for d, numbers in TURNED.items() for _ in numbers]) if drive != "older" and (not r["stood"] or r["off"] > heading_hold.LOST_DEG)]
    print(f"{'FAIL' if away else 'ok  '} slippery floor, five minutes: heading off by {[(r['number'], round(r.get('off', -1.0), 1)) for r in turned]} deg at most")
    edge = play(EDGE)
    print(f"     at the edge: {sum(r['good'] for r in edge)} of {len(edge)} stand")
    print(f"{'FAIL' if len(fallen) > args.most else 'ok  '} rare robots: {repaired - len(fallen)} of {repaired} repaired ones stand on the drive with its belt"
          f" (older drive model, reported only: {len(older)} of {sum(map(len, REPAIRED.values())) - repaired} fall)")
    return 1 if len(fallen) > args.most or stopped or late or away else 0


if __name__ == "__main__":
    sys.exit(main())
