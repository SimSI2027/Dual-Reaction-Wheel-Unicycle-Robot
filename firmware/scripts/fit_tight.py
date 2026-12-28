# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F19: the model's belt and drive friction, fitted to flight 6 alone (the tension wheel on the drive belt, 2026-12-27). No robot.

    python firmware/scripts/fit_tight.py                       # the fitted belt (motion.TIGHT) and the loose one, measured as slack.py measures a flight
    python firmware/scripts/fit_tight.py --scan                # the search that found it
    python firmware/scripts/fit_tight.py --belt 0.3,1.2,1.8,2.3,0.6 --robots 16   # least and most slack, us, uc, how much more it sticks in places

What flight 6 flew (docs/firmware/history/FLIGHT-6-LOG.md; slack.py on 2026-12-27-f and -g):
  2.9.2, belt told 8.5 (built in)   2 runs, 2 falls: after 17 s as its first half turn began, after 61 s in turns the same way; the drive stood still at 912 PWM
  2.9.2 and 2.9.4, belt told 1.0    10 runs, none fell by the belt (one most likely ran into something)
  PWM to start a standing wheel     984 and 912 (flight 5, no tension wheel: 576)
  PWM to keep it rolling, 1 to 4    775 and 726 counts a tick (454)
  PWM at 4 to 8 counts a tick       852 and 907 (842)
The model's robots (motion.flight_robot with motion.tight) fly the same two runs with the same two firmwares and belt values, and their black boxes' rows
(the seconds round every start, turn, drive and end, as the firmware keeps them) are measured by slack.friction. A belt fits if the three numbers come out
as flown, if 2.9.2 falls with 8.5 told, and if nothing falls with 1.0.

What came of it first (32 runs a row): motion.TIGHT_FIRST (--belt first) = slack 0.3 to 1.2 counts, static friction times 1.8, sliding friction times 2.3.
  2.9.2, told 8.5    12 of 32 fell (after 23 s in the middle) and 12 more were stopped by SF-5; PWM to roll at 1 to 4: 715, at 4 to 8: 910
  2.9.2, told 1.0    1 of 32 fell; 744 and 888          2.9.4, told 1.0: 3 of 32 fell; 749 and 926
  the loose belt     none of 128 fell; to start 576 (flown 576), to roll 475 (454), at 4 to 8: 695 (842)
What does not fit: the PWM that starts a standing wheel reads 1300 with 1.0 told (flown 912 to 984). The flown robot stands with no command at all before one
start in three and takes a short push of 960; the model's is being pushed with 400 to 600 already at 99 starts in 100. A stronger static friction (times 2.2 to
2.5, with a quicker fall-off by speed, or larger in places: port_sticks) mends that reading and spoils the rest: it falls within 1 s with 8.5 told, which was not flown.

The second fit, motion.TIGHT (--belt tight): the floor holds the standing wheel. Flight 6's fast data (2026-12-27-g, 25 rows a second) has 41 stretches of 0.4 to
1.0 s in 740 s in which the drive wheel stands under a steady 360 to 540 PWM while the lean drifts by half a degree: the body is balanced by the motor's torque against
a wheel that does not turn. A drive train that sticks in itself cannot do that (the motor's torque stays inside it), so the first fit's robot falls freely while its
wheel stands, hops, and rocks 6.1 mm where 1.5 flew. A seventh value puts the hold under the wheel (dyn.ground: degrees of lean it is worth):
    --belt 0.3,1.2,1.2,1.5,0.6,3.65,0.6     least and most slack, us, uc, more in places, the speed by which sticking falls off, the floor's hold in degrees
It mends the reading that did not fit (PWM to start 1056 to 1104 for 1300), stands nearly as flown (2.2 mm for 1.5), and keeps the falls (see motion.py for its numbers).
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

FW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FW / "scripts"), str(FW / "tests" / "model"), str(FW / "tests"), str(FW.parent / "docs" / "research" / "data-pack" / "scripts")]

RUNS = ("Flight 4: out and back", "Flight 4: turns the same way")
FLOWN = {"start": (912, 984), "rolls": (726, 775), "faster": (852, 907)}


def one(job: tuple) -> dict:
    entry, library, belt, told, name, number = job
    os.environ["MODEL_BELT"] = belt
    if told:
        os.environ["ROOM_BELT_TOLD"] = str(told)
    import room
    import slack

    room.prepare(library)
    import scenario
    scenario.TURN_WHEELS[0] = 100
    rec, _, _ = room.played((name, number, "now" if entry == "now" else entry, "flight4"))
    runs = rec.runs()
    begins, ends = (runs[0][0], runs[0][1] if runs[0][1] is not None else len(rec.t) * 0.005) if runs else (0.0, 0.0)
    state = rec.notes.get("pattern_state", {})
    how = state.get("ended", ("time", 0, 0.0))[0]
    cmd, counts = np.array(rec.cmd, float), np.array(rec.counts, float)
    pitch = np.array(rec.estimate, float)[:, 1] if len(rec.estimate) else np.zeros(1)
    spans = [(begins, begins + 2.0), (ends - 3.0, ends)] + [(t - 0.5, t + 1.0) for t, kind in rec.notes.get("moments", []) if kind in (3, 5, 2)]
    boxes = {}
    for i, (a, b) in enumerate(spans):
        ka, kb = max(round(begins / 0.005), round(a / 0.005)), min(round(ends / 0.005), round(b / 0.005))
        if kb - ka >= 120:
            boxes[i] = slack.as_belt(pitch[ka:kb], counts[ka:kb, 2], np.round(cmd[ka:kb, 2] / 48.0) * 48.0)
    broke, keeps = slack.friction(boxes) if boxes else (np.array([]), {(1, 4): np.array([]), (4, 8): np.array([])})
    stood = 0.0                                                    # the longest the drive stood still under more than 800 PWM, s (flight 6's falls: 0.3 to 0.4 s at 912)
    k0, k1 = round(begins / 0.005), round(ends / 0.005)
    still = (counts[k0:k1, 2] == 0) & (np.abs(cmd[k0:k1, 2]) >= 800)
    n = 0
    for x in still:
        n = n + 1 if x else 0
        stood = max(stood, n * 0.005)
    return {"entry": entry, "belt": belt, "told": told, "pattern": name, "robot": number, "how": how, "reason": runs[0][2] if runs and runs[0][1] is not None else 0,
            "seconds": ends - begins, "broke": broke.tolist(), "rolls": keeps[(1, 4)].tolist(), "faster": keeps[(4, 8)].tolist(), "stood": stood}


def told(rows: list[dict], label: str) -> dict:
    mid = lambda v: float(np.median(v)) if len(v) else float("nan")   # noqa: E731
    out = {}
    for entry, t in sorted({(r["entry"], r["told"]) for r in rows}):
        mine = [r for r in rows if r["entry"] == entry and r["told"] == t]
        fell = [r for r in mine if r["how"] != "whole" and r["reason"] == 1]
        other = [r for r in mine if r["how"] != "whole" and r["reason"] != 1]
        f = {"runs": len(mine), "fell": len(fell), "other": len(other), "fell_after": mid([r["seconds"] for r in fell]),
             "start": mid([x for r in mine for x in r["broke"]]), "rolls": mid([x for r in mine for x in r["rolls"]]), "faster": mid([x for r in mine for x in r["faster"]]),
             "stood": mid([r["stood"] for r in mine])}
        out[(entry, t)] = f
        print(f"  {label} | {entry}, told {(t or 85) / 10:g}: fell {f['fell']} of {f['runs']}" + (f" (after {f['fell_after']:.0f} s in the middle)" if fell else "")
              + (f", ended otherwise {f['other']} ({sorted({r['reason'] for r in other})})" if other else "")
              + f"; PWM to start {f['start']:.0f}, to roll at 1 to 4 {f['rolls']:.0f}, at 4 to 8 {f['faster']:.0f}; stood still under 800 PWM and more for {f['stood']:.2f} s", flush=True)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--belt", action="append", help="least slack, most slack, factor of us, factor of uc, share more in places, fall-off speed, the floor's hold in degrees; or tight, first, loose")
    parser.add_argument("--robots", type=int, default=12)
    parser.add_argument("--first", type=int, default=160000)
    parser.add_argument("--scan", action="store_true")
    parser.add_argument("--entries", default="2.9.2,2.9.4")
    args = parser.parse_args()
    import rule13

    began = time.monotonic()
    belts = args.belt or ["tight", "loose"]
    if args.scan:
        belts = [f"0.3,1.2,{us},{uc},{more},{vs}" for us in (2.2, 2.5) for uc in (1.5, 1.8) for more in (0.0, 0.3) for vs in (2.0, 2.8)]
    libraries = {e: rule13.library_of(e) for e in args.entries.split(",")}
    jobs = [(e, libraries[e], belt, t, name, args.first + i) for belt in belts for e in libraries for t in (0, 10) for name in RUNS for i in range(args.robots)]
    with Pool(os.cpu_count() or 4, maxtasksperchild=1) as pool:
        rows = pool.map(one, jobs, chunksize=1)
    print(f"flown: 2.9.2 told 8.5 fell 2 of 2 (17 and 61 s); told 1.0, 2.9.2 and 2.9.4: none of 10 by the belt; PWM to start {FLOWN['start']}, at 1 to 4 {FLOWN['rolls']}, at 4 to 8 {FLOWN['faster']}")
    for belt in belts:
        told([r for r in rows if r["belt"] == belt], belt)
    print(f"{len(jobs)} runs in {(time.monotonic() - began) / 60:.1f} minutes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
