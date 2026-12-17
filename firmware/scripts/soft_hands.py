# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Grabbed and lifted by hands that give way. The other tests' hands are a clamp; these are a spring with a damper and some play on all three
angles (model/dyn.py, hand). Simulated robots only.

    python firmware/scripts/soft_hands.py              # robots 0 to 39999, the 2000 grabbed and 2000 lifted ones of each drive; writes docs/firmware/figures/hands.json
    python firmware/scripts/soft_hands.py --runs 2000  # fewer; writes nothing

The robots, the moments and the limits are fault_campaign.py's (M15 and M16 with their clock that waits while the wheels rest), so the robots that
were stopped late there (question Q27) are among them. Every robot meets every kind of hands below; "chance" draws 2 to 5 Hz, damping 0.1 to 1 and
0 to 1 deg of play for each robot. A report, not a test: nothing in CI depends on it.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fault_campaign  # noqa: E402
import monte_carlo  # noqa: E402
from monte_carlo import FW, fwcore  # noqa: E402

OUT = FW.parent / "docs" / "firmware" / "figures" / "hands.json"
HANDS = {"a clamp": None, "firm: 5 Hz, damping 0.7, no play": (5.0, 0.7, 0.0), "loose: 2 Hz, damping 0.2, no play": (2.0, 0.2, 0.0),
         "with play: 3 Hz, damping 0.3, 1 deg": (3.0, 0.3, 1.0), "chance": "chance"}


def hands_of(kind, number: int):
    if kind != "chance":
        return kind
    rng = np.random.default_rng(690000 + number)
    return float(rng.uniform(2.0, 5.0)), float(rng.uniform(0.1, 1.0)), float(rng.uniform(0.0, 1.0))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=40000)
    parser.add_argument("--first", type=int, default=0)
    args = parser.parse_args()
    library, names, table = str(fwcore.build()), list(fault_campaign.FAULTS), {}
    for drive, belt in (("belt", monte_carlo.SLACK), ("older drive", None)):
        with multiprocessing.Pool(initializer=monte_carlo.prepare, initargs=(library, belt, None)) as pool:
            for what in ("grabbed", "lifted"):
                numbers = [n for n in range(args.first, args.first + args.runs) if names[n % len(names)] == what]
                for name, kind in HANDS.items():
                    results = pool.map(fault_campaign.one, [(n, belt, hands_of(kind, n)) for n in numbers], chunksize=10)
                    judged = [r for r in results if r["what"] in ("right", "WRONG")]
                    after = np.array([r["after"] for r in judged if r["after"] is not None])
                    wrong, kept = [r for r in judged if r["what"] == "WRONG"], [r for r in judged if r["after"] is None]
                    table[f"{what}, {drive}, {name}"] = t = {
                        "robots": len(judged), "right": len(judged) - len(wrong), "never stopped": len(kept),
                        **({"their reaction wheels, rms": round(float(np.median([r["reaction_rms"] for r in kept])), 1), "their fastest": max(r["reaction_most"] for r in kept)} if kept else {}),
                        "drive wheel, most": max(r["drive_most"] for r in judged),
                        "median_s": round(float(np.median(after)), 2), "p99_s": round(float(np.percentile(after, 99)), 2), "worst_s": round(float(after.max()), 2), "wrong": wrong}
                    print(f"{what:8} {drive:12} {name:36} { {k: v for k, v in t.items() if k != 'wrong'} } {[(r['number'], r['after'], r['reason'], r.get('idle')) for r in wrong[:10]]}", flush=True)
    if args.runs >= 40000:
        for t in table.values():  # number, seconds, reason: enough to play one again
            t["wrong"] = [[r["number"], r["after"], r["reason"]] for r in t["wrong"][:40]]
        OUT.write_text(json.dumps({"first": args.first, "runs": args.runs, "table": table}, separators=(",", ":")).replace('"grabbed', '\n"grabbed').replace('"lifted', '\n"lifted') + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
