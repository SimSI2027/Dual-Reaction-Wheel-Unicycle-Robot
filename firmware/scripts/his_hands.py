# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The owner's own hands, as recorded: how he held the robot upright before the four starts of 2026-12-23-a, and hands for the simulation that hold it the same way. No robot.

    python firmware/scripts/his_hands.py          # what the recording says, and the simulated hands beside it; writes docs/firmware/figures/his-hands.json
    python firmware/scripts/his_hands.py --fit    # tries other numbers for the simulated hands (about a minute) and prints the best; HIS below is what it found
    python firmware/scripts/his_hands.py --check  # no simulation: is the written comparison good? (CI)
Exit status 1 if the simulated hands are further from his than MOST allows in any measure.

What the recording has: the fast data, 50 frames a second, from each arming to its start. The robot counts as upright while both angles are within 8 degrees of the zeros;
stretches shorter than 5 s are left out (it was being picked up). Measured in each stretch, and then the middle of the stretches, weighted by their length:
    where     the mean of each angle, from the zeros, and how far the angle strays from that mean (standard deviation)
    moves     the largest less the smallest angle within 0.5 s (what SF-13 looks at), its middle and its 95 % mark
    changes   the change over 0.1 s, the same two
    window    the share of the time inside a start window of 1 by 1 degree, and of 4 by 5

His hands are not hand_starts.py's: sideways they are as restless as its "restless" to "rough" ones and front to back as its "careful" ones, but they also shift the
robot by a degree or two about once a second, and they held it 3 to 4 degrees off the zeros for half a minute at a time, because nothing told him where the window was.
The simulated hands (hand_starts.py's spring with a damper, 2 to 5 Hz) therefore follow a place that moves: about once a second to a new one, in a quarter of a second,
around a mean that is drawn for each hold. They are his hands of that day, with no tone to guide them: a start that copes with them copes with less.
"""

from __future__ import annotations

import argparse
import gzip
import itertools
import json
import math
import multiprocessing
import sys
import time

import monte_carlo
import numpy as np
from monte_carlo import FW, fwcore, scenario, worlds
from sensitivity import HEIGHT, WAY

RECORDING = FW.parent / "docs" / "research" / "data-pack" / "incoming" / "2026-12-23-a" / "recording.jsonl.gz"
OUT = FW.parent / "docs" / "firmware" / "figures" / "his-hands.json"
ZEROS = (3.0, 1.0)                 # the firmware's zeros that day (the recording's fw line)
UPRIGHT, SHORTEST = 8.0, 5.0       # deg from the zeros; s
MOST = 0.35                        # the simulated hands may differ from his by this share in any measure (a factor of 1.35 either way)
# The simulated hands that hold as he held (found by --fit): the scatter of the quick push (deg/s2, as hand_starts.py's: sideways, front to back), how often a second they
# shift it to a new place, how far those places lie from their mean (deg), how much of the last place the next one keeps, and how long a shift takes (s). Where the mean
# lies for each hold, in deg from the zeros (mean, deviation): near them, or, in `far` of the holds, as far off as he held it for 75 of the 213 s, to either side.
HIS = {"scatter": (100.0, 25.0), "shifts": 0.8, "places": (1.25, 0.95), "keeps": 0.3, "shift_s": 0.25,
       "mean": ((0.0, 0.5), (-0.2, 0.3)), "far": 0.35, "far_mean": (3.2, 1.0)}
MEASURES = ("strays_roll", "strays_pitch", "moves_roll", "moves_roll_95", "moves_pitch", "moves_pitch_95", "changes_roll", "changes_roll_95", "changes_pitch", "changes_pitch_95")


def measures(roll: np.ndarray, pitch: np.ndarray) -> dict:
    """Of one stretch at 50 samples a second, angles from the zeros."""
    def spans(x: np.ndarray, n: int) -> np.ndarray:
        view = np.lib.stride_tricks.sliding_window_view(x, n)
        return view.max(1) - view.min(1)
    out = {"seconds": len(roll) / 50.0, "mean_roll": float(roll.mean()), "mean_pitch": float(pitch.mean()), "strays_roll": float(roll.std()), "strays_pitch": float(pitch.std()),
           "in_1_by_1": float(((np.abs(roll) <= 1) & (np.abs(pitch) <= 1)).mean()), "in_4_by_5": float(((np.abs(roll) <= 4) & (np.abs(pitch) <= 5)).mean())}
    for name, x in (("roll", roll), ("pitch", pitch)):
        move, change = spans(x, 26), np.abs(x[5:] - x[:-5])
        out |= {f"moves_{name}": float(np.median(move)), f"moves_{name}_95": float(np.percentile(move, 95)),
                f"changes_{name}": float(np.median(change)), f"changes_{name}_95": float(np.percentile(change, 95))}
    return out


def together(stretches: list[dict]) -> dict:
    """The middle of the stretches for each measure, each stretch counting by its length."""
    weights = np.array([s["seconds"] for s in stretches])
    order = lambda key: sorted(range(len(stretches)), key=lambda i: stretches[i][key])

    def middle(key: str) -> float:
        at, half = 0.0, weights.sum() / 2
        for i in order(key):
            at += weights[i]
            if at >= half:
                return round(stretches[i][key], 3)
        return 0.0
    return {key: middle(key) for key in (*MEASURES, "in_1_by_1", "in_4_by_5")} | {"seconds": round(float(weights.sum()), 1), "stretches": len(stretches)}


def recorded() -> tuple[list[dict], list[dict]]:
    """(the holds: from each arming to its start, the upright stretches' measures)"""
    with gzip.open(RECORDING, "rt", encoding="utf-8") as f:
        lines = [json.loads(line) for line in f if line.strip()]
    armed, holds, before = None, [], None
    for x in lines:
        if x["k"] != "state":
            continue
        if before is not None:
            if x.get("armed") and not before.get("armed"):
                armed = x["t"]
            if x.get("running") and not before.get("running") and armed is not None:
                holds.append((armed, x["t"]))
                armed = None
        before = x
    fd = [x for x in lines if x["k"] == "fd"]
    t, roll, pitch = (np.array([x[k] for x in fd]) for k in ("t", "roll", "pitch"))
    out, stretches = [], []
    for a, b in holds:
        m = (t >= a) & (t < b)
        r, p = roll[m] - ZEROS[0], pitch[m] - ZEROS[1]
        up = np.flatnonzero((np.abs(r) < UPRIGHT) & (np.abs(p) < UPRIGHT))
        cuts = np.flatnonzero(np.diff(up) > 1)
        own = []
        for s, e in zip(np.r_[0, cuts + 1], np.r_[cuts, len(up) - 1]):
            if (up[e] - up[s]) / 50.0 >= SHORTEST:
                own.append(measures(r[up[s]:up[e] + 1], p[up[s]:up[e] + 1]))
        stretches += own
        out.append({"armed_s": round(a, 1), "seconds": round(b - a, 1), "upright_s": round(sum(s["seconds"] for s in own), 1),
                    "in_1_by_1": round(float(((np.abs(r) <= 1) & (np.abs(p) <= 1)).mean()), 3), "in_3_by_4": round(float(((np.abs(r) <= 3) & (np.abs(p) <= 4)).mean()), 3),
                    "in_4_by_5": round(float(((np.abs(r) <= 4) & (np.abs(p) <= 5)).mean()), 3)})
    return out, stretches


# ---- hands for the simulation ----

def hold(rng: np.random.Generator, p: dict, begins: float, ends: float, his: dict = HIS) -> tuple[tuple[float, float], list[dict]]:
    """Hands like his, from `begins` to `ends` (s): (where the robot must stand when they take it: roll, pitch; the scenario's actions: the hands and their pushes).
    The pushes go on to `ends`; whoever lets go earlier drops those that come later (cut())."""
    hz, damping = float(rng.uniform(2.0, 5.0)), float(rng.uniform(0.3, 1.0))
    stiff, falls = (2 * math.pi * hz) ** 2, (p["side"]["w2r"], p["pitch"]["w2"])
    balance = (p["place"]["roll_balance"], p["place"]["pitch_balance"])
    mean = [ZEROS[a] + rng.normal(*his["mean"][a]) for a in (0, 1)]
    if rng.random() < his["far"]:
        mean[0] = ZEROS[0] + float(rng.choice([-1.0, 1.0])) * rng.normal(*his["far_mean"])
    away = np.array([rng.normal(0.0, s) for s in his["places"]])           # where it is held now, from the mean
    first = (float(mean[0] + away[0]), float(mean[1] + away[1]))
    goes, since, strength = away.copy(), 0.0, np.array(his["scatter"]) * float(np.exp(rng.uniform(-0.4, 0.4)))
    actions, push = [{"at": begins, "do": "hold", "value": True, "hands": [hz, damping, 0.0]}], np.zeros(2)
    for at in np.arange(begins, ends, 0.05):
        if rng.random() < his["shifts"] * 0.05:                             # a new place, kept partly: the hands come back towards their mean
            goes = his["keeps"] * goes + math.sqrt(1 - his["keeps"] ** 2) * np.array([rng.normal(0.0, s) for s in his["places"]])
            since = 0.0
        since += 0.05
        away = away + (goes - away) * min(1.0, 0.05 / max(0.05, his["shift_s"] - since + 0.05))
        push = 0.8 * push + 0.6 * strength * rng.standard_normal(2)
        want = [mean[a] + away[a] for a in (0, 1)]
        steady = [stiff * (want[a] - first[a]) - falls[a] * (want[a] - balance[a]) for a in (0, 1)]   # what holds it there against the spring and its own weight
        actions.append({"at": float(at), "do": "push", "roll": float(steady[0] + push[0]), "pitch": float(steady[1] + push[1]), "seconds": 0.05})
    return first, actions


def cut(actions: list[dict], let_go: float) -> list[dict]:
    """The same hands, opened at `let_go`."""
    return [a for a in actions if a["at"] < let_go - 1e-9] + [{"at": let_go, "do": "hold", "value": False}]


def prepare(library: str) -> None:
    monte_carlo.prepare(library, monte_carlo.SLACK, None)
    worlds.METRES_PER_DRIVE_COUNT, worlds.SENSOR_HEIGHT_M = WAY, HEIGHT
    monte_carlo.FIRMWARE[0].geometry(WAY, HEIGHT)


def held(task: tuple[int, dict]) -> dict:
    """One simulated hold of 30 s with the motors off, measured as the recording is."""
    number, his = task
    p, _ = monte_carlo.robot(number, monte_carlo.BELT[0])
    rng = np.random.default_rng(930000 + number)
    first, actions = hold(rng, p, 1.0, 31.0, his)
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": "held", "duration_s": 31.0, "robot": {}, "actions": actions}, params=p, roll=first[0], pitch=first[1], seed=number)
    seen = np.array(rec.estimate)[600::4]     # the fast data's 50 a second, from 3 s on: the firmware's angles have settled
    return measures(seen[:, 0] - ZEROS[0], seen[:, 1] - ZEROS[1])


def simulated(pool, his: dict, robots: int) -> dict:
    return together(pool.map(held, [(81000 + n, his) for n in range(robots)], chunksize=4))


def distance(sim: dict, real: dict) -> float:
    return max(abs(math.log(max(sim[k], 1e-3) / max(real[k], 1e-3))) for k in MEASURES)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--fit", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    began = time.time()
    holds, stretches = recorded()
    real = together(stretches)
    if args.check:
        written = json.loads(OUT.read_text(encoding="utf-8"))
        bad = [] if written["recorded"] == real else ["the recording says something else than the written comparison: run his_hands.py again"]
        bad += [] if written["hands"] == json.loads(json.dumps(HIS)) else ["the written comparison is of other hands than HIS"]
        bad += [f"{k}: simulated {written['simulated'][k]}, his {real[k]}" for k in MEASURES if abs(math.log(max(written["simulated"][k], 1e-3) / max(real[k], 1e-3))) > math.log(1 + MOST)]
        print("\n".join(bad) or f"The simulated hands hold as he held: every measure within a factor of {1 + MOST:.2f}")
        return 1 if bad else 0
    for h in holds:
        print(f"armed at {h['armed_s']:7.1f} s, started {h['seconds']:5.1f} s later; upright {h['upright_s']:5.1f} s; within 1 by 1 deg {h['in_1_by_1']:.0%} of the time, 3 by 4: {h['in_3_by_4']:.0%}, 4 by 5: {h['in_4_by_5']:.0%}")
    library = str(fwcore.build())
    with multiprocessing.Pool(initializer=prepare, initargs=(library,)) as pool:
        if args.fit:
            best = None
            for roll, pitch, shifts, keeps, shift_s in itertools.product((80.0, 100.0, 130.0), (15.0, 25.0, 35.0), (0.3, 0.5, 0.8), (0.0, 0.3), (0.15, 0.25)):
                his = HIS | {"scatter": (roll, pitch), "shifts": shifts, "keeps": keeps, "shift_s": shift_s}
                sim = simulated(pool, his, 48)
                d = distance(sim, real)
                if best is None or d < best[0]:
                    best = (d, his, sim)
                    print(f"factor {math.exp(d):.2f}: {his}")
            print(f"best: {best[1]}")
            return 0
        sim = simulated(pool, HIS, 200)
    print(f"{'':18}{'his':>8}{'simulated':>11}")
    for k in (*MEASURES, "in_1_by_1", "in_4_by_5"):
        print(f"{k:18}{real[k]:8.2f}{sim[k]:11.2f}")
    bad = [f"{k}: simulated {sim[k]}, his {real[k]}" for k in MEASURES if abs(math.log(max(sim[k], 1e-3) / max(real[k], 1e-3))) > math.log(1 + MOST)]
    OUT.write_text(json.dumps({"recording": "2026-12-23-a", "holds": holds, "recorded": real, "hands": HIS, "simulated": sim, "may_differ_by": MOST, "bad": bad}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(bad) or f"The simulated hands hold as he held: every measure within a factor of {1 + MOST:.2f}")
    print(f"({time.time() - began:.0f} s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
