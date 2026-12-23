# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Quarter turns on floors that are not the model's: does a sweep go on, wind up for nothing, or leave a wheel fast? Simulated; nothing here touches a robot.

    python firmware/scripts/odd_floors.py                       # 24 bench robots on each floor (a quarter of a minute)
    python firmware/scripts/odd_floors.py --runs 48 --only "holds a third" slides
    python firmware/scripts/odd_floors.py --library <build>     # another build of the core (fwcore.build, versions.py)

The law of 2.1.0 (CT-12) leans on a tyre nobody has measured where it uses it: one that holds while both wheels run up, creeps 0.04 deg for each unit, and takes
405 deg/s2 in a sweep. Each floor below changes one of the model's numbers far beyond what was fitted (data pack, results/tyre.md, turning.md): how much the tyre's
patch holds, how far it twists before it lets go, over how many counts of rolling it forgets, what it takes for each deg/s, the robot's own steady twist, and what a
unit/s2 of the wheels turns the body by. Each robot stands 6 s, turns by 90, -90, 90 and 90 deg as the app's pattern asks for them, and stands for 20 s.

Told for each floor, from what the law itself tells in every tick (fwcore.Firmware.told(); a library older than 2.1.1 tells nothing, and those columns stay empty):
    stopped        robots a rule stopped, with the reasons
    took           s a quarter turn took: middle, 95 % mark, longest;   given up: turns the firmware ended for their time (CT-12)
    sweeps         in a turn: middle, most;    in vain: wind-ups after which no sweep turned the body by 5 deg (the wheels ran up for nothing);    the wrong way: sweeps
                   that turned the body back by more than 1 deg
    beyond         deg the body went past what was asked while it turned (a sweep goes past by what the let-down creeps back: some 14 deg on the model's floor);
                   on: s it still turned faster than 30 deg/s after the firmware called the turn over
    wheel          fastest reaction wheel in the turns: middle, most;   above 80: s a turn kept a wheel there, at most (from 80 on control.c holds a wheel back)
    fast after     s after a turn until both wheels are below 40 (the app asks for the next turn then): middle, most;   at rest: the faster wheel in the last 10 s, mean
Exit status 1 for what is a fault of the law on any floor (F5 found the first two in 2.1.0, on the model's own floor as on the others): more than 1 wind-up in 10
in vain, more than 1 sweep in 12 the wrong way (2.1.0 had 1 in 6 of each), a wheel above 80 for more than 3 s in a turn, wheels that take more than 10 s to come below 40 in the middle, more
than 4 sweeps in the middle, more than 2 robots of all stopped by a rule, and on the model's own floor a turn given up. On a floor that slides or twists the body
steadily some turns are given up for their time (CT-12) by any law, and on one that holds the body three times as hard a quarter turn is five sweeps and more
(HOLDS_HARD): that is told, and does not fail.
"""

from __future__ import annotations

import argparse
import copy
import multiprocessing
import sys
import time
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "tests" / "model"), str(Path(__file__).resolve().parent)]
import delay_budget  # noqa: E402
import delay_proof  # noqa: E402
import monte_carlo  # noqa: E402
import test_pattern  # noqa: E402
from monte_carlo import fwcore, scenario  # noqa: E402

TURNS = (90, -90, 90, 90)
STAND_S, AFTER_S = 6.0, 20.0
SWEEPING, WINDING = 6, 5
SWEEPS_MOST, ABOVE_MOST, AFTER_MOST = 4, 3.0, 10.0
VAIN_MOST, WRONG_MOST, STOPS_MOST = 0.10, 0.08, 2   # shares of the wind-ups and of the sweeps; robots of all
# Floors that hold the body three times as hard or more, or drag at it four times as hard: a sweep planned for the model's floor turns it by a few degrees there, and
# a quarter turn is 5 to 8 of them (10 to 14 s). Told; the number of sweeps and the wind-ups that were too weak do not fail there
HOLDS_HARD = ("holds three times", "viscous four times", "sticky", "plain friction, twice")
# name: (changes to the patch [most, reach, counts, viscous], kz times, steady twist deg/s2, the plain-friction floor of the recorded spins instead, floor)
MODEL = (1.0, 1.0, 1.0, 1.0)
FLOORS = {
    "the model's": (MODEL, 1.0, None, False, 1.0),
    "holds half": ((0.5, 1.0, 1.0, 1.0), 1.0, None, False, 1.0),
    "holds a third": ((0.33, 1.0, 1.0, 1.0), 1.0, None, False, 1.0),
    "holds twice": ((2.0, 1.0, 1.0, 1.0), 1.0, None, False, 1.0),
    "holds three times": ((3.0, 1.0, 1.0, 1.0), 1.0, None, False, 1.0),
    "stiff tyre (lets go at 1 deg)": ((1.0, 0.3, 1.0, 1.0), 1.0, None, False, 1.0),
    "soft tyre (lets go at 10 deg)": ((1.0, 3.0, 1.0, 1.0), 1.0, None, False, 1.0),
    "forgets in 16 counts (creeps a lot)": ((1.0, 1.0, 0.25, 1.0), 1.0, None, False, 1.0),
    "forgets in 256 counts (creeps little)": ((1.0, 1.0, 4.0, 1.0), 1.0, None, False, 1.0),
    "slides (holds half, forgets in 16)": ((0.5, 1.0, 0.25, 1.0), 1.0, None, False, 1.0),
    "no viscous part": ((1.0, 1.0, 1.0, 0.0), 1.0, None, False, 1.0),
    "viscous four times": ((1.0, 1.0, 1.0, 4.0), 1.0, None, False, 1.0),
    "sticky (holds twice, viscous four times)": ((2.0, 1.0, 1.0, 4.0), 1.0, None, False, 1.0),
    "wheels turn the body 0.7 times": (MODEL, 0.7, None, False, 1.0),
    "wheels turn the body 1.4 times": (MODEL, 1.4, None, False, 1.0),
    "a steady twist of 40 deg/s2": (MODEL, 1.0, 40.0, False, 1.0),
    "a steady twist of -80 deg/s2": (MODEL, 1.0, -80.0, False, 1.0),
    "plain friction": (MODEL, 1.0, None, True, 1.0),
    "plain friction, twice": (MODEL, 1.0, None, True, 2.0),
}


def play(task: tuple[str, int, float]) -> dict:
    name, number, late = task
    patch, kz, twist, plain, floor = FLOORS[name]
    p, extra = test_pattern.bench_robot(number)
    p = copy.deepcopy(p)
    side = p["side"]
    side["patch"] = [*(a * b for a, b in zip(side["patch"][:4], patch)), side["patch"][4] if twist is None else twist]
    side["kz"] *= kz
    if plain:
        p["side"] = {**{k: v for k, v in side.items() if k != "patch"}, **scenario.worlds.SPINS}
    p["floor"] = floor
    go = test_pattern.GO
    script = {"title": name, "duration_s": go + 400, "robot": {}, "law": True,
              "actions": [{"at": go, "do": "start"}, {"at": go, "do": "hold", "value": False}, {"at": go + STAND_S, "do": "turns", "deg": list(TURNS), "then": AFTER_S}]}
    rec = scenario.play(monte_carlo.FIRMWARE[0], script, params=p, roll=p["place"]["roll_balance"] + extra["start"][0],
                        pitch=p["place"]["pitch_balance"] + extra["start"][1], delay_ticks=late / 5, seed=number)
    runs = rec.runs()
    out = {"floor": name, "robot": number, "reason": -1 if not runs else 0 if runs[0][1] is None else runs[0][2], "turns": []}
    truth, wheels = np.array(rec.truth), np.abs(np.array(rec.counts, float)[:, :2]) / 20.0
    heading, fastest = truth[:, 2], wheels.max(1)
    rate = np.gradient(heading) * 200.0
    law = np.array(rec.law) if rec.law and rec.law[0] else None
    times = rec.notes.get("turn_times", [])
    for n, (a, b) in enumerate(times):
        if b is None:
            break
        ka, kb = round(a / 0.005), round(b / 0.005)
        until = min(len(heading), round(times[n + 1][0] / 0.005) if n + 1 < len(times) else kb + round(AFTER_S / 0.005))
        way = (heading[ka:kb] - heading[ka]) * np.sign(TURNS[n])
        below = np.nonzero(fastest[kb:until] < scenario.TURN_READY)[0]
        turn = {"took": b - a, "given_up": b - a >= test_pattern.LIMIT_S - 0.1, "over": float(way.max() - abs(TURNS[n])), "wheel": float(fastest[ka:kb].max()),
                "above": float((fastest[ka:until] > 80.0).sum() * 0.005), "after": float(below[0] * 0.005) if len(below) else float((until - kb) * 0.005),
                "on": float((np.abs(rate[kb:until]) > 30.0).sum() * 0.005), "off": float(heading[kb] - heading[ka] - TURNS[n])}
        if law is not None:
            phase = law[ka:kb, 0]
            begins = np.nonzero((phase[1:] != phase[:-1]))[0] + 1
            sweeps, winds, vain, wrong = 0, 0, 0, 0
            wound = False
            for k in begins:
                if phase[k] == WINDING:
                    vain += wound
                    winds, wound = winds + 1, True
                elif phase[k] == SWEEPING:
                    end = next((j for j in begins if j > k), len(phase) - 1)
                    turned = (heading[ka + min(end + 60, len(phase) - 1)] - heading[ka + k]) * np.sign(TURNS[n])
                    sweeps += 1
                    wrong += turned < -1.0
                    if abs(turned) >= 5.0:
                        wound = False
            turn.update(sweeps=sweeps, winds=winds, vain=vain + wound, wrong=wrong)
        out["turns"].append(turn)
    if out["reason"] == 0 and len(out["turns"]) == len(TURNS):
        out["rest"] = float(fastest[-2000:].mean())
        if law is not None:
            out["learned"] = [float(law[-1, 7]) / 80.0, float(law[-1, 8]) / 40.0, float(law[-1, 9]) * 0.03, float(law[-1, 10]) / 15.0]
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=24)
    parser.add_argument("--first", type=int, default=delay_proof.FIRST)
    parser.add_argument("--only", nargs="+", help="floors whose name holds one of these")
    parser.add_argument("--library", type=Path)
    args = parser.parse_args()
    began, late = time.time(), delay_budget.budget()["gate_us"] / 1000
    floors = [f for f in FLOORS if not args.only or any(word in f for word in args.only)]
    library = args.library.resolve() if args.library else fwcore.build()
    with multiprocessing.Pool(initializer=delay_proof.prepare, initargs=(str(library), monte_carlo.SLACK)) as pool:
        rows = pool.map(play, [(f, args.first + n, late) for f in floors for n in range(args.runs)], chunksize=1)
    mid = lambda x, *q: " / ".join(f"{np.percentile(x, k):.1f}" for k in (q or (50, 100))) if len(x) else "-"  # noqa: E731
    failed = []
    for f in floors:
        mine = [r for r in rows if r["floor"] == f]
        turns = [t for r in mine for t in r["turns"]]
        stops = [(r["robot"], r["reason"]) for r in mine if r["reason"] > 0]
        print(f"\n{f}: {len(mine)} robots, {len(turns)} turns; stopped {len(stops)} {stops if stops else ''}; never started {sum(r['reason'] < 0 for r in mine)}")
        if not turns:
            failed.append(f)
            continue
        print(f"    took {mid([t['took'] for t in turns], 50, 95, 100)} s, given up {sum(t['given_up'] for t in turns)}; ended off by {mid([abs(t['off']) for t in turns], 50, 95, 100)} deg")
        told = [t for t in turns if "sweeps" in t]
        if told:
            one = sum(t["sweeps"] == 1 for t in told)
            print(f"    sweeps {mid([t['sweeps'] for t in told])}, one sweep in {one} of {len(told)}; wind-ups in vain {sum(t['vain'] for t in told)} in {sum(t['winds'] for t in told)}; "
                  f"sweeps the wrong way {sum(t['wrong'] for t in told)}")
        print(f"    furthest beyond what was asked, before the let-down brings it back: {mid([t['over'] for t in turns])} deg; still turning after it was over {mid([t['on'] for t in turns])} s")
        print(f"    wheel {mid([t['wheel'] for t in turns])}; above 80 for {mid([t['above'] for t in turns])} s; below 40 after {mid([t['after'] for t in turns])} s; "
              f"at rest {mid([r['rest'] for r in mine if 'rest' in r])}")
        learned = np.array([r["learned"] for r in mine if "learned" in r])
        if len(learned):
            print("    learned, middle: grip %.2f, creep %.2f, cost of a stop %.2f, gentle %.2f" % tuple(np.median(learned, 0)))
        winds, all_sweeps, hard = sum(t["winds"] for t in told), sum(t["sweeps"] for t in told), any(f.startswith(h) for h in HOLDS_HARD)
        bad = [what for what, yes in (("a turn given up", f == "the model's" and any(t["given_up"] for t in turns)),
                                      ("wind-ups in vain", not hard and bool(winds) and sum(t["vain"] for t in told) > VAIN_MOST * winds),
                                      ("sweeps the wrong way", bool(all_sweeps) and sum(t["wrong"] for t in told) > WRONG_MOST * all_sweeps),
                                      ("sweeps", not hard and bool(told) and np.median([t["sweeps"] for t in told]) > SWEEPS_MOST),
                                      ("a wheel stays above 80", max(t["above"] for t in turns) > ABOVE_MOST),
                                      ("wheels stay fast", np.median([t["after"] for t in turns]) > AFTER_MOST)) if yes]
        if bad:
            failed.append(f)
            print(f"    WORSE THAN ALLOWED: {', '.join(bad)}")
    stopped = sum(r["reason"] > 0 for r in rows)
    wrong = bool(failed) or stopped > STOPS_MOST
    print(f"\n{'FAIL' if wrong else 'ok  '} turns on floors that are not the model's: {len(failed)} of {len(floors)} floors worse than allowed {failed if failed else ''}; "
          f"{stopped} of {len(rows)} robots stopped, {STOPS_MOST} allowed ({time.time() - began:.0f} s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
