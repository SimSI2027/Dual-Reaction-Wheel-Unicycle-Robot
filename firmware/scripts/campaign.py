# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The large test campaign in simulation: 10,000 robots for every set, all of them on the same program.

    python firmware/scripts/campaign.py              # about two hours; writes docs/firmware/figures/campaign.json
    python firmware/scripts/campaign.py --runs 200   # a look; writes nothing

Robots and scripts are monte_carlo.py's. Its ranges already vary plant, belt, sensor delay, noise, floor, balance point and pushes all at
once; the sets below go further in one of them. Faults: fault_campaign.py. Long runs: soak.py. Nothing here touches a robot.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import monte_carlo  # noqa: E402
from monte_carlo import FW, fwcore  # noqa: E402

OUT = FW.parent / "docs" / "firmware" / "figures" / "campaign.json"
BELT, OLDER = monte_carlo.SLACK, None
# name: (belt slack or None for the older drive model, sensor delay or None for 0 to 2 ticks, script)
SETS = {
    "normal": (BELT, None, "normal"),
    "normal, older drive": (OLDER, None, "normal"),
    "mixed": (BELT, None, "mixed"),
    "mixed, older drive": (OLDER, None, "mixed"),
    "pushed twice as hard": (BELT, None, "hard"),
    "pushed twice as hard, older drive": (OLDER, None, "hard"),
    "belt slack 0 to 20 counts": ((0.0, 20.0), None, "normal"),
    "sensor 15 ms later than identified": (BELT, 3, "normal"),
    "sensor 15 ms later, older drive": (OLDER, 3, "normal"),
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=10000)
    parser.add_argument("--first", type=int, default=60000)
    args = parser.parse_args()
    library, sets = str(fwcore.build()), {}
    for name, (slack, delay, script) in SETS.items():
        began = time.time()
        with multiprocessing.Pool(initializer=monte_carlo.prepare, initargs=(library, slack, delay, script)) as pool:
            s = monte_carlo.summary(pool.map(monte_carlo.one, range(args.first, args.first + args.runs), chunksize=10))
        reasons = [f["reason"] for f in s["failed"]]
        sets[name] = {"robots": s["robots"], "never started": reasons.count(24), "fell or were stopped": sum(r != 24 for r in reasons),
                      "reasons": {str(r): reasons.count(r) for r in sorted(set(reasons))}, "turned within 5 deg": s["turned_within_5_deg"],
                      "sway_roll": s["sway_roll"], "sway_pitch": s["sway_pitch"], "numbers": [f["number"] for f in s["failed"] if f["reason"] != 24]}
        print(f"{name:36} {json.dumps({k: v for k, v in sets[name].items() if k != 'numbers'})} ({time.time() - began:.0f} s)", flush=True)
    if args.runs >= 10000:
        OUT.write_text(json.dumps({"first": args.first, "sets": sets}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
