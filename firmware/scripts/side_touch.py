# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""A touch from the side, or while turning: is it felt, and does the run go on? Simulated on the owner's landing. No robot.

    python firmware/scripts/side_touch.py [--robots 16] [--version now] [--unfelt] [--tips -1] [--stiff 3e5]

The owner, 2026-12-25: flight 3's last start went into a wall sideways, and that ended it; a touch from the side, or while turning, is to be felt as
a wall too: let go, move away, go on. Two rooms of room.py, both the landing of 3.65 by 1.3 m with walls that the body's corners meet
(scenario.side_touch):

    slant   set down 25 to 35 cm to one side, facing 12 to 30 deg towards that wall; flight 4's laps by distance, so that drives meet it at a slant
    edge    set down with the body's side 2 to 4 cm from a wall; quarter, half and full turns on the spot, so that a corner swings into it

**The side contact is a guess** (how hard a corner is pushed back, how much of that turns and tips the body): no flight has data of one. So this
says whether the firmware's answer works against a touch of this kind and whether it costs anything where nothing is touched; it foretells no
number for the robot. --unfelt builds today's firmware without the answer (SIDE_OFF and HELD_BEHIND out of reach), for the comparison;
--tips -1 tips the body the other way at a touch.
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent), str(ROOT / "docs" / "research" / "data-pack" / "prep")]

ROOMS = {"slant": ("Flight 4: out and back",), "edge": ("Flight 4: turns the same way", "Flight 4: half and full turns")}
UNFELT = ("SIDE_OFF=400.0f", "HELD_BEHIND=4000.0f")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--robots", type=int, default=16)
    parser.add_argument("--version", default="now")
    parser.add_argument("--first", type=int, default=70001)
    parser.add_argument("--unfelt", action="store_true", help="today's firmware without the answer to a side touch")
    parser.add_argument("--tips", default="1", help="-1: a touch tips the body the other way")
    parser.add_argument("--stiff", default="3e5", help="deg/s2 for a metre a corner is in the wall")
    parser.add_argument("--open", action="store_true", help="the landing without side contact: does the answer cost anything where nothing is touched?")
    args = parser.parse_args()
    os.environ["ROOM_TIPS"], os.environ["ROOM_STIFF"] = args.tips, args.stiff     # room.py reads them when a worker loads it
    import turn_room

    began = time.time()
    print(f"firmware {args.version}{' without the answer to a side touch' if args.unfelt else ''}, {args.robots} robots a run; a touch tips the body {'one' if args.tips == '1' else 'the other'} way, stiffness {args.stiff}")
    for where, names in ((("landing", ROOMS["slant"] + ROOMS["edge"]),) if args.open else ROOMS.items()):
        _turns, rows = turn_room.simulated(args.version, args.robots, args.first, list(names), where, weights={}, defines=UNFELT if args.unfelt and args.version == "now" else ())
        for name in names:
            mine = [r for r in rows if r["pattern"] == name]
            whole = [r for r in mine if r["how"] == "whole"]
            reasons = sorted(r["reason"] for r in mine if r["how"] == "stopped")
            home = [100 * r["from_home_m"] for r in whole]
            print(f"{where:7s} {name:30s}: whole {len(whole):2d} of {len(mine)}; touched from the side {sum(r['side_hits'] for r in mine):3d} times in {sum(r['side_hits'] > 0 for r in mine)} runs, "
                  f"told {sum(r['held'] for r in mine):3d}; a wall ahead {sum(r['walls'] for r in mine)} (told {sum(r['felt'] for r in mine)}); stopped by the firmware: {reasons or 'none'}; "
                  f"not finished in time {sum(r['how'] == 'time' for r in mine)}; home at the end " + (f"{statistics.median(home):.0f} cm in the middle, worst {max(home):.0f}" if home else "-"))
    print(f"{time.time() - began:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
