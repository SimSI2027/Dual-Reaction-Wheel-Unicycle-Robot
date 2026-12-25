# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""One simulated robot, one pattern, turn by turn (F11): what the law did in each turn, ten lines a second. No robot.

    python firmware/scripts/turn_trace.py "brisk after" 70003 [--turns 3 4] [--define NAME=VALUE ...] [--version 2.6.1]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

FW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FW / "scripts"), str(FW / "tests" / "model"), str(FW.parent / "docs/research/data-pack/prep")]
PHASES = ("holding", "burst", "coasting", "bleeding", "planning", "winding", "sweeping", "easing", "letting", "trimming")


def main() -> int:
    import delay_budget
    import delay_proof  # noqa: F401
    import monte_carlo
    import motion
    import room
    import scenario
    from monte_carlo import fwcore

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pattern")
    parser.add_argument("robot", type=int)
    parser.add_argument("--turns", type=int, nargs="*", help="only these turns, counted from 1")
    parser.add_argument("--define", nargs="*", default=[])
    parser.add_argument("--version", default="now")
    parser.add_argument("--before", type=float, default=1.5)
    args = parser.parse_args()
    name = next(n for n in motion.PATTERNS if args.pattern in n)
    if args.version != "now":
        import versions
        library = str(versions.library(args.version))
    elif args.define:
        library = str(fwcore.build(fwcore.BUILD.with_name("study-trace"), *(f"-D{d}" for d in args.define)))
    else:
        library = str(fwcore.build())
    room.prepare(library)
    late = delay_budget.budget()["expected_us"] / 1000
    p, extra = motion.flight_robot(args.robot)
    own = np.random.default_rng(770000 + args.robot * 7 + list(motion.PATTERNS).index(name) - len(motion.FLIGHT))
    place = room.ROOMS["landing"]
    crooked, off = float(own.uniform(-place["crooked"], place["crooked"])), (float(own.uniform(-place["off"], place["off"])), float(own.uniform(-place["off"], place["off"])))
    floor = {"at": room.GO + 0.5, "do": "room", "long": place["long"], "wide": place["wide"], "start": (place["behind"] - place["long"] / 2 + off[0], off[1]), "heading": crooked,
             "hard": scenario.HARD_WALL}
    actions = [{"at": room.GO, "do": "start"}, {"at": room.GO, "do": "hold", "value": False}, floor, {"at": room.GO + 1.0, "do": "pattern", "steps": motion.PATTERNS[name]}]
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": name, "duration_s": room.GO + room.RUN_MOST, "robot": {}, "actions": actions, "law": True}, stop_after_run=1.0, params=p,
                        roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1], delay_ticks=late / 5, seed=args.robot)
    runs = rec.runs()
    ended = runs[0][1] if runs and runs[0][1] is not None else len(rec.t) * 0.005
    turns = room.turns_of(rec, room.GO, ended)
    counts, truth = np.array(rec.counts, float), np.array(rec.truth)
    print(f"{name}, robot {args.robot}: {rec.notes.get('pattern_state', {}).get('ended')}, {len(turns)} turns")
    for n, m in enumerate(turns, 1):
        print(f"turn {n:2d} at {m['t']:6.1f} s: {m['deg']:+.0f} after {m['after']:5s} spent {m['spent']:+5.0f} rolls {m['rolls']:+5.1f}  took {m['took'] if m['took'] is None else round(m['took'], 2)} wait "
              f"{m['wait'] if m['wait'] is None else round(m['wait'], 2)} wrong {m['wrong_way']:.1f} beyond {m['over']:.1f} sweeps {m['sweeps']} {'CLEAN' if m['clean'] else ''}")
        if args.turns and n in args.turns:
            k0, yaw0 = round(m["t"] / 0.005), truth[round(m["t"] / 0.005), 2]
            for k in range(k0 - round(args.before / 0.005), min(len(rec.t), k0 + 900), 20):
                law = rec.law[k] if k < len(rec.law) and rec.law[k] else None
                phase = PHASES[law[0]] if law else "?"
                print(f"   {(k - k0) * 0.005:+5.1f}  turned {(truth[k, 2] - yaw0) * (1 if m['deg'] > 0 else -1):+7.1f}  A+B {(counts[k - 19:k + 1, 0].mean() + counts[k - 19:k + 1, 1].mean()) / 20:+7.1f}"
                      f"  A-B {(counts[k - 19:k + 1, 0].mean() - counts[k - 19:k + 1, 1].mean()) / 20:+6.1f}  drive {counts[k - 19:k + 1, 2].mean():+5.1f}  {phase:9s} {law[1:5] if law else ''}"
                      f"  flags {'T' if rec.flags[k] & 32 else '-'}{'H' if rec.flags[k] & 16384 else '-'}{'B' if rec.flags[k] & 4096 else '-'}  roll {truth[k, 0]:+5.2f} pitch {truth[k, 1]:+5.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
