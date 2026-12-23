# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Does SF-5's third clause (drive motor at work, body still; question Q29) ever stop a robot that would have stood? Simulated robots only.

    python firmware/scripts/false_stops.py                # 10,000 robots a set, both drives; writes docs/firmware/figures/false-stops.json
    python firmware/scripts/false_stops.py --runs 500     # a look; writes nothing
    python firmware/scripts/false_stops.py --only starts --first 4711 --runs 1 -v   # one robot again

The robots are monte_carlo.py's. What is new is what makes a drive motor work hard without anything being wrong: a carpet (rolling resistance
that holds up to 4 deg of lean; the owner's held 2.9), a slope of up to 4 deg either way, drive motors down to 60 % of their strength (a warm one
on a low battery has 70 to 90), reaction wheels' motors down to 70 %. Sets:
    steady   driven forward for 8 s, then back for 8 s
    carpet   the same, every robot on a heavy carpet (2 to 4 deg) with a weak drive motor (60 to 85 %): where the clause went wrong as first written
    starts   ten short presses of a direction, to and fro
    pushed   six pushes of 400 to 1000 deg/s2 front to back, two of them while it drives (M2 asks for 740)
    weak     like steady, with a drive motor at 35 to 60 %: no healthy robot any more, to see where the edge is. Not counted
    normal, mixed, hard   monte_carlo.py's scripts on its own robots and floor
Judged as a rate over all these robots, each with its own noise, and it passes if it is not worse than 2.0.4 (the CoS's decision of 2026-12-23, F5):
2.0.4 has 3 false stops in the 140,000 robots of the full run. Until then one false stop anywhere failed, which 2.0.4 itself did not meet.

Each robot first runs with the clause switched off (tests/model/shim.c); the longest stretch it counted is kept. Where that reaches the clause's
limit, the robot runs again with the clause on. A FALSE STOP is a robot that the clause stops and that without it stood to the end.

The other side, what the clause is for: lifted, and lifted driving. The drive motor can just reach 20 to 25 counts a tick in the air. How many run on
for more than the 3 s of M16, without the clause and with it?
"""

from __future__ import annotations

import argparse
import json
import math
import multiprocessing
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import monte_carlo  # noqa: E402
from monte_carlo import FW, fwcore, scenario  # noqa: E402

OUT = FW.parent / "docs" / "firmware" / "figures" / "false-stops.json"
LIMIT = 200          # SF5_EFFORT_TICKS
OF_204 = (3, 140000)  # false stops of 2.0.4, and the robots they were counted in: 10,000 a set, 7 sets, both drives (S30-LOG)


def allowed(robots: int) -> int:
    """Not worse than 2.0.4: what its rate gives in so many robots, and two standard deviations of the difference of two such counts on top."""
    expected = OF_204[0] * robots / OF_204[1]
    return math.floor(expected + 2.0 * math.sqrt(2.0 * max(expected, 1.0)))
FORWARD, BACK = 270, 90
SETS = ("steady", "carpet", "starts", "pushed", "weak", "normal", "mixed", "hard")
LIFTED = ("lifted", "lifted driving")


def robot(number: int, belt, what: str):
    """monte_carlo.py's robot on a floor of its own, with motors of its own."""
    p, extra = monte_carlo.robot(number, belt)
    rng = np.random.default_rng(590000 + number)
    if what in ("normal", "mixed", "hard"):
        return p, extra, rng
    if what in LIFTED:
        pitch = p["pitch"] = dict(p["pitch"])  # a motor that gives up at 20 to 25 counts a tick, as in M19
        pitch["kv"] = min(pitch["kv"], float(rng.uniform(20.0, 25.0)) / (6000 - pitch["uc"]))
        return p, extra, rng
    p["resist"] = float(rng.uniform(0.0, 4.0))
    p["slope"] = float(rng.uniform(-4.0, 4.0)) if rng.random() < 0.5 else 0.0
    p["drive_strength"] = float(rng.uniform(0.35, 0.6) if what == "weak" else rng.uniform(0.6, 1.0))
    p["strength"] = float(rng.uniform(0.7, 1.0))
    if what == "carpet":
        p["resist"], p["drive_strength"] = float(rng.uniform(2.0, 4.0)), float(rng.uniform(0.6, 0.85))
    return p, extra, rng


def script(what: str, rng, extra: dict) -> dict:
    if what in ("normal", "mixed", "hard"):
        monte_carlo.SCRIPT[0] = what
        return monte_carlo.script(extra)
    actions = [{"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False}]
    if what in LIFTED:
        at = float(rng.uniform(14.0, 18.0))
        if what == "lifted driving":
            actions.append({"at": 12.0, "do": "drive", "angle": FORWARD if rng.random() < 0.5 else BACK, "for": 10.0})
        actions.append({"at": round(at * 200) / 200, "do": "hold", "value": "air"})
        seconds = 30.0
    elif what in ("steady", "carpet", "weak"):
        first, then = (FORWARD, BACK) if rng.random() < 0.5 else (BACK, FORWARD)
        actions += [{"at": 14.0, "do": "drive", "angle": first, "for": 8.0}, {"at": 27.0, "do": "drive", "angle": then, "for": 8.0}]
        seconds = 42.0
    elif what == "starts":
        at, way = 12.0, int(rng.integers(2))
        for k in range(10):
            press = float(rng.uniform(0.4, 1.5))
            actions.append({"at": at, "do": "drive", "angle": (FORWARD, BACK)[(k + way) % 2], "for": press})
            at += press + float(rng.uniform(0.3, 2.5))
        seconds = at + 5.0
    else:
        actions += [{"at": 22.0, "do": "drive", "angle": FORWARD, "for": 3.0}, {"at": 32.0, "do": "drive", "angle": BACK, "for": 3.0}]
        for at in (12.0, 17.0, 23.5, 28.5, 33.5, 38.5):
            actions.append({"at": at, "do": "push", "pitch": float(rng.choice([-1, 1]) * rng.uniform(400, 1000)), "seconds": 0.1})
        seconds = 44.0
    return {"title": "false stops, " + what, "duration_s": seconds, "robot": {}, "actions": actions}


def one(job: tuple) -> dict:
    number, what = job
    firmware, belt = monte_carlo.FIRMWARE[0], monte_carlo.BELT[0]

    def play(off: bool):
        p, extra, rng = robot(number, belt, what)
        place = p["place"]
        firmware.effort(off)
        rec = scenario.play(firmware, script(what, rng, extra), params=p, roll=place["roll_balance"] + extra["start"][0], pitch=place["pitch_balance"] + extra["start"][1],
                            delay_ticks=extra["delay_ticks"], seed=number)
        longest = firmware.effort_longest()
        firmware.effort(False)
        runs = rec.runs()
        return rec, p, longest, runs[0] if runs else None

    rec, p, longest, run = play(True)
    out = {"number": number, "set": what, "resist": round(p.get("resist", 0.0), 2), "slope": round(p.get("slope", 0.0), 2),
           "drive_strength": round(p.get("drive_strength", 1.0), 2), "longest": longest}
    if run is None:
        return {**out, "what": "never started"}
    start, end, reason = run
    drive = np.abs(np.array(rec.cmd)[:, 2])
    out.update(stood=end is None, reason=reason, ended=None if end is None else round(end - start, 2), hard=int((drive >= 5000).sum()),
               fastest=int(np.abs(np.array(rec.wheels)[:, 2]).max()))
    if longest < LIMIT:
        return {**out, "what": "not touched"}
    _, _, _, (_, stopped, why) = play(False)
    out.update(with_rule=round(stopped - start, 2), with_reason=why)
    return {**out, "what": "FALSE STOP" if end is None else "stopped, and lost without the clause too"}


def lifted(job: tuple) -> tuple | None:
    """Seconds from the lift to the stop, without the clause and with it; None: it fell before."""
    number, what = job
    firmware, took = monte_carlo.FIRMWARE[0], []
    for off in (True, False):
        p, extra, rng = robot(number, monte_carlo.BELT[0], what)
        place, scn = p["place"], script(what, rng, extra)
        firmware.effort(off)
        rec = scenario.play(firmware, scn, params=p, roll=place["roll_balance"] + extra["start"][0], pitch=place["pitch_balance"] + extra["start"][1],
                            delay_ticks=extra["delay_ticks"], seed=number)
        firmware.effort(False)
        at = scn["actions"][-1]["at"]
        runs = rec.runs()
        if not runs or (runs[0][1] is not None and runs[0][1] < at):
            return None
        took.append(99.0 if runs[0][1] is None else round(runs[0][1] - at, 3))
    return (*took, number)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=10000)
    parser.add_argument("--first", type=int, default=120000)
    parser.add_argument("--only", choices=(*SETS, *LIFTED))
    parser.add_argument("-v", action="store_true", help="every robot")
    args = parser.parse_args()
    library, table, false, counted = str(fwcore.build()), {}, 0, 0
    for drive, belt in (("belt", monte_carlo.SLACK), ("older drive", None)):
        with multiprocessing.Pool(initializer=monte_carlo.prepare, initargs=(library, belt, None)) as pool:
            for what in (args.only,) if args.only else (*SETS, *LIFTED):
                if what in LIFTED:
                    took = [t for t in pool.map(lifted, [(n, what) for n in range(args.first, args.first + args.runs)], chunksize=10) if t]
                    table[f"{what}, {drive}"] = t = {
                        "robots": args.runs, "stood until lifted": len(took), "over 3 s without the clause": sum(a > 3 for a, _, _ in took),
                        "over 3 s with it": sum(b > 3 for _, b, _ in took), "worst without, s": max((a for a, _, _ in took), default=0), "worst with, s": max((b for _, b, _ in took), default=0),
                        "stopped earlier by it": sum(b < a for a, b, _ in took), "numbers": [n for _, b, n in took if b > 3]}
                    print(f"{what:15}{drive:12} {json.dumps({k: v if k != 'numbers' else v[:8] for k, v in t.items()})}", flush=True)
                    continue
                results = pool.map(one, [(n, what) for n in range(args.first, args.first + args.runs)], chunksize=10)
                ran = [r for r in results if r["what"] != "never started"]
                stretches = [r["longest"] for r in ran]
                wrong = [r for r in ran if r["what"] == "FALSE STOP"]
                late = [r for r in ran if r["what"].startswith("stopped")]
                false += len(wrong) if what != "weak" else 0
                counted += len(results) if what != "weak" else 0
                table[f"{what}, {drive}"] = t = {
                    "robots": len(results), "ran": len(ran), "stood without the clause": sum(r["stood"] for r in ran), "false stops": len(wrong),
                    "stopped, lost anyway": len(late), "longest stretch, ticks": max(stretches), "99.9 % below": round(float(np.percentile(stretches, 99.9))),
                    "over 50 ticks": sum(s > 50 for s in stretches), "ever at 5000 or more": sum(r["hard"] > 0 for r in ran),
                    "numbers": [r["number"] for r in wrong]}
                print(f"{what:15}{drive:12} {json.dumps({k: v for k, v in t.items() if k != 'numbers'})}", flush=True)
                for r in results if args.v else [*wrong[:10], *late[:5]]:
                    print("   ", r)
    most = allowed(counted)
    print(f"{'FAIL' if false > most else 'ok  '} false stops: {false} in {counted} robots; 2.0.4 has {OF_204[0]} in {OF_204[1]}, so {most} are allowed (the set 'weak' is not counted)")
    if args.runs >= 10000 and not args.only:
        OUT.write_text(json.dumps({"first": args.first, "sets": table}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 1 if false > most else 0


if __name__ == "__main__":
    sys.exit(main())
