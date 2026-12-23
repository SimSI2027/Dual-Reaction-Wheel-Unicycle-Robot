# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Starts out of a person's hands: how still must the robot be held for a start to be safe, how late may the hands open, and how many honest starts do the start checks take? No robot.

    python firmware/scripts/hand_starts.py           # 20 seeds x 10 robots x 7 kinds of hands on both drive models; writes docs/firmware/figures/hand-starts.json (20 s)
    python firmware/scripts/hand_starts.py --quick   # 20 seeds x 2 robots, the belt; writes nothing (CI)
Exit status 1 if a start out of hands from pinched to restless ends in a fall (the belt; the older drive model is reported, as in delay_proof.py); if more than 1 in 100
of all the starts that are taken fall; if hands from pinched to restless are taken less than 19 times of 20; or (not --quick) if more than 2 in 100 of their starts are
ended although they opened within 0.2 s.
Until 2.1.1 no start that was taken fell, and rough hands were refused. From 2.2.0 (F6, the owner's order: the start gets wider, not perfectly still) the checks take
nearly every hold, and the firmware starts in the hands; of rough hands and hands that reach for a button about 1 start in 100 falls (F6-LOG, part B).

The hands are a spring with a damper (model/dyn.py, hand: 2 to 5 Hz, damping 0.3 to 1) that holds the robot up to 1 degree off its balance point sideways and 1.5 front to back,
and they are never still: a push that changes every 50 ms and wanders (each value 0.8 of the last plus chance), in six strengths from "pinched like an axle" to "reaching for a
button". Calibrated on the recorded holds of the data pack (docs/firmware/history/F2-LOG.md, step 2): how far the angles move in the half second before the start.
The start key comes at a moment the hands do not choose. They open between 0.05 s before and 0.6 s after it: on the word, and as late as a person does who waits to feel the
motors. A seventh kind opens 0.05 to 0.5 s too early, so that the robot is tipping freely when the key comes.
The app watches with five status lines a second and its "Bench day" limits, as in bench_day_runs.py.

For each start: what the firmware's own angles did in the last half second (the largest less the smallest, each axis) and over the last 0.1 s; taken or refused; then whether it
stood 8 s, was stopped (by which rule, and whether the hands were still on it), fell, and how fast the reaction wheels got. OLD: what the checks before F2 would have said.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import sys
import time

import bench_day_runs
import monte_carlo
import numpy as np
from bench_day_runs import GO
from monte_carlo import FW, fwcore, scenario, worlds
from sensitivity import HEIGHT, WAY

OUT = FW.parent / "docs" / "firmware" / "figures" / "hand-starts.json"
SEEDS, FIRST, SECONDS, FELL_DEG, MOST = 20, 80000, 8.0, 30.0, 0.02
FALLS_MOST = 0.01   # of all starts that are taken, whatever the hands
HANDS = {"pinched like an axle": 6.0, "careful": 15.0, "ordinary": 35.0, "restless": 70.0, "rough": 130.0, "reaching for a button": 220.0}   # deg/s2, the push's scatter
EARLY = "let go before the start"   # ordinary hands that open 0.05 to 0.5 s too early: it is tipping freely when the key comes
ON_TIME, A_LITTLE_LATE = 0.2, 0.4   # s after the start: hands that are off by then opened "on the word", "a little late"; after that "late"
OLD = {"move": (0.40, 0.40), "rate": (0.30, 0.30)}   # deg in 0.5 s (roll, pitch), deg in 0.1 s: SF-13 before F2 (Q43)


def prepare(library: str, belt) -> None:
    monte_carlo.prepare(library, belt, None)
    worlds.METRES_PER_DRIVE_COUNT, worlds.SENSOR_HEIGHT_M = WAY, HEIGHT
    monte_carlo.FIRMWARE[0].geometry(WAY, HEIGHT)


def job(task: tuple[int, str]) -> dict:
    number, kind = task
    p, _ = monte_carlo.robot(number, monte_carlo.BELT[0])
    rng = np.random.default_rng(880000 + 7 * number + [*HANDS, EARLY].index(kind))
    roll, pitch = p["place"]["roll_balance"], p["place"]["pitch_balance"]
    off = (float(rng.uniform(-1.0, 1.0)), float(rng.uniform(-1.5, 1.5)))
    hands = [float(rng.uniform(2.0, 5.0)), float(rng.uniform(0.3, 1.0)), 0.0]
    let_go = GO + float(rng.uniform(-0.5, -0.05) if kind == EARLY else rng.uniform(-0.05, 0.6))
    actions = [{"at": 3.0, "do": "hold", "value": True, "hands": hands}, {"at": GO, "do": "start"}, {"at": let_go, "do": "hold", "value": False}]
    push, strength = np.zeros(2), HANDS["ordinary" if kind == EARLY else kind] * float(np.exp(rng.uniform(-0.4, 0.4)))
    for at in np.arange(3.0, let_go, 0.05):
        push = 0.8 * push + 0.6 * strength * rng.standard_normal(2)
        actions.append({"at": float(at), "do": "push", "roll": float(push[0]), "pitch": float(push[1]), "seconds": 0.05})
    script = {"title": kind, "duration_s": GO + SECONDS, "robot": {}, "actions": actions}
    rec = scenario.play(monte_carlo.FIRMWARE[0], script, params=p, roll=roll + off[0], pitch=pitch + off[1], seed=number)
    k = round(GO / 0.005)
    seen = np.array(rec.estimate[k - 99:k + 1])
    move = [round(float(seen[:, a].max() - seen[:, a].min()), 3) for a in (0, 1)]
    rate = [round(float(abs(seen[-1, a] - seen[-21, a])), 3) for a in (0, 1)]
    truth = np.array(rec.truth)
    out = {"robot": number, "hands": kind, "off": [round(x, 2) for x in off], "late": round(let_go - GO, 2), "move": move, "rate": rate,
           "at_start": [round(float(truth[k, a] - (roll, pitch)[a]), 2) for a in (0, 1)],
           "old": all(m < x for m, x in zip(move, OLD["move"])) and all(r < x for r, x in zip(rate, OLD["rate"]))}
    runs = rec.runs()
    if not runs or abs(runs[0][0] - GO) > 0.05:
        return {**out, "taken": False, "refused": rec.reason[min(k + 4, len(rec.reason) - 1)]}
    on = slice(k, max(k + 1, round(runs[0][1] / 0.005)) if runs[0][1] is not None else len(truth))
    lean = float(np.abs(truth[on, :2] - (roll, pitch)).max())
    wheels = np.abs(np.array(rec.wheels)[on, :2]).max(1)
    lines = np.arange(k + number * 7 % bench_day_runs.LINE, on.stop, bench_day_runs.LINE)   # the app's five status lines a second, at a moment of its own
    seen_wheels = np.abs(np.array(rec.wheels)[lines, :2]).max(1) if len(lines) else np.zeros(0)
    seen_lean = np.abs(np.array(rec.estimate)[lines] - np.array(rec.zeros)[lines]).max(1) if len(lines) else np.zeros(0)
    app = bool(((seen_wheels >= bench_day_runs.WHEEL_AT_ONCE) | ((seen_wheels > bench_day_runs.WHEEL) & ((lines - k) * 0.005 > bench_day_runs.START_S)) | (seen_lean > bench_day_runs.LEAN)).any())
    in_hand = runs[0][1] is not None and runs[0][1] <= let_go   # stopped while the hands were still on it
    return {**out, "taken": True, "fell": lean > FELL_DEG or (runs[0][1] is not None and runs[0][2] == 1), "firmware": runs[0][1] is not None, "reason": runs[0][2] if runs[0][1] is not None else 0, "in_hand": in_hand,
            "app": app, "wheel_2s": int(wheels[:400].max()), "wheel_later": int(wheels[400:].max()) if len(wheels) > 400 else 0, "lean": round(lean, 2)}


def outcome(some: list[dict]) -> dict:
    """Of starts that were taken: how they went."""
    free = [r for r in some if r["firmware"] and not r["fell"] and not r["in_hand"]]
    return {"starts": len(some), "fell": sum(r["fell"] for r in some), "stopped_in_the_hand": sum(r["in_hand"] and not r["fell"] for r in some), "stopped_free": len(free),
            "ended_by_app_only": sum(r["app"] and not r["firmware"] for r in some), "reasons": sorted({r["reason"] for r in some if r["firmware"]}),
            "wheel_2s": [round(float(np.percentile([r["wheel_2s"] for r in some], q))) for q in (50, 95, 100)] if some else None,
            "wheel_later": [round(float(np.percentile([r["wheel_later"] for r in some], q))) for q in (50, 95, 100)] if some else None}


def table(rows: list[dict]) -> dict:
    taken = [r for r in rows if r["taken"]]
    word = [r for r in taken if r["late"] <= ON_TIME]
    return {"starts": len(rows), "taken": len(taken), "would_have_been_taken_before": sum(r["old"] for r in rows),
            "refused_for": {str(k): sum(r["refused"] == k for r in rows if not r["taken"]) for k in sorted({r["refused"] for r in rows if not r["taken"]})},
            "move_deg": [round(float(np.percentile([max(r["move"]) for r in rows], q)), 2) for q in (5, 50, 95)],
            "on_the_word": outcome(word), "on_the_word_refused_before": outcome([r for r in word if not r["old"]]),
            "a_little_late": outcome([r for r in taken if ON_TIME < r["late"] <= A_LITTLE_LATE]), "late": outcome([r for r in taken if r["late"] > A_LITTLE_LATE])}


def said(o: dict) -> str:
    return f"{o['starts']:4}: fell {o['fell']}, stopped in the hand {o['stopped_in_the_hand']}, after it {o['stopped_free']}, by the app {o['ended_by_app_only']}, wheel {o['wheel_2s']}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--rows", help="also write every start to this file (to try other limits on the same holds)")
    args = parser.parse_args(argv)
    began, each = time.time(), 2 if args.quick else 10
    robots = [FIRST + SEEDS * k + s for k in range(each) for s in range(SEEDS)]
    library, bad, everything = str(fwcore.build()), [], {}
    report = {"seeds": SEEDS, "robots_each_seed": each, "on_the_word_s": ON_TIME, "a_little_late_s": A_LITTLE_LATE}
    for drive, belt in (("belt", monte_carlo.SLACK), ("older drive", None))[:1 if args.quick else 2]:
        with multiprocessing.Pool(initializer=prepare, initargs=(library, belt)) as pool:
            rows = pool.map(job, [(n, kind) for kind in [*HANDS, EARLY] for n in robots], chunksize=4)
        everything[drive] = rows
        honest = [r for r in rows if r["hands"] in list(HANDS)[:4]]
        report[drive] = {kind: table([r for r in rows if r["hands"] == kind]) for kind in [*HANDS, EARLY]} | {"pinched to restless": table(honest), "all": table(rows)}
        for kind, t in report[drive].items():
            new = t["on_the_word_refused_before"]
            print(f"{drive:11} {kind:24} moves {t['move_deg'][1]:.2f} deg in 0.5 s (19 of 20: {t['move_deg'][2]:.2f}); taken {t['taken']:4} of {t['starts']:4} (before: {t['would_have_been_taken_before']:4})\n"
                  f"{'':14}hands open within {ON_TIME} s {said(t['on_the_word'])}; of them refused before {new['starts']}, ended {new['stopped_in_the_hand'] + new['stopped_free'] + new['ended_by_app_only']}\n"
                  f"{'':14}up to {A_LITTLE_LATE} s            {said(t['a_little_late'])}\n{'':14}later                 {said(t['late'])} {t['late']['reasons']}")
        whole, share = report[drive]["all"], report[drive]["pinched to restless"]
        fell, honest_fell = (sum(t[k]["fell"] for k in ("on_the_word", "a_little_late", "late")) for t in (whole, share))
        report[drive]["fell"] = {"all": fell, "pinched to restless": honest_fell, "taken": whole["taken"]}
        print(f"{drive:11} fell: {fell} of {whole['taken']} starts that were taken, {honest_fell} of {share['taken']} out of hands from pinched to restless")
        if honest_fell and belt is not None:
            bad.append(f"{drive}: {honest_fell} starts out of hands from pinched to restless fell")
        if fell > FALLS_MOST * whole["taken"]:
            bad.append(f"{drive}: {fell} of {whole['taken']} starts that were taken fell: more than {FALLS_MOST:.0%}")
        word = share["on_the_word"]
        ended = word["stopped_in_the_hand"] + word["stopped_free"] + word["ended_by_app_only"]
        if ended > MOST * word["starts"] and not args.quick:
            bad.append(f"{drive}: of {word['starts']} starts out of hands from pinched to restless that opened within {ON_TIME} s, {ended} were ended: more than {MOST:.0%}")
        if share["taken"] < 0.95 * share["starts"]:
            bad.append(f"{drive}: only {share['taken']} of {share['starts']} starts out of hands from pinched to restless are taken")
    report["bad"] = bad
    if not args.quick:
        OUT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    if args.rows:
        with open(args.rows, "w", encoding="utf-8") as f:
            json.dump(everything, f)
    print("\n".join(bad) or f"No start out of hands from pinched to restless ends in a fall on the belt, and at most {FALLS_MOST:.0%} of all that are taken; those hands are taken 19 times of 20 or more, and no more than {MOST:.0%} of their starts are ended "
                            f"when they open within {ON_TIME} s")
    print(f"({time.time() - began:.0f} s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
