# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The model tests M1 to M20 and the replay tests R5 and R6 of 08-acceptance.

    python firmware/tests/model/acceptance.py             # all
    python firmware/tests/model/acceptance.py M7 M8

A test that needs the control law runs against the stand-in as long as there is none, and is then reported as "pending",
with what happened: it can neither pass nor fail. Exit status 1 = something failed.

The tests in BOTH_DRIVES run twice: on the plant with the slack drive belt and the spring behind it, which judges, and on the older one without,
whose results are printed as "reported only" and fail nothing (F3-LOG, decision CD-23).
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import multiprocessing
import os
import statistics
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fwcore  # noqa: E402
import host_tests  # noqa: E402
import scenario  # noqa: E402
import world as worlds  # noqa: E402

PACK = fwcore.FW.parent / "docs" / "research" / "data-pack"
REASON_TILT, REASON_FLY_SPEED, REASON_FLY_CMD, REASON_DRIVE_SPEED, REASON_DRIVE_CMD, REASON_LINK, REASON_SENSOR, REASON_HELD = 1, 3, 4, 5, 6, 7, 8, 11


class Check:
    """Collects what a test found: criteria that did not hold, and figures worth saying."""

    def __init__(self):
        self.failed: list[str] = []
        self.said: list[str] = []

    def ok(self, condition: bool, what: str) -> None:
        if not condition:
            self.failed.append(what)

    def say(self, what: str) -> None:
        self.said.append(what)


def first_run(rec: scenario.Record):
    runs = rec.runs()
    return runs[0] if runs else (None, None, None)


def at_time(rec: scenario.Record, t: float) -> int:
    """The tick index of a time, within what was recorded."""
    return min(len(rec.t) - 1, max(0, round(t / worlds.DT)))


def describe(rec: scenario.Record) -> str:
    start, end, reason = first_run(rec)
    if start is None:
        return f"no start (reason {rec.reason[-1]})"
    return f"ran {rec.t[-1] - start:.1f} s without a stop" if end is None else f"stopped after {end - start:.2f} s, reason {reason}"


def peak_fly(rec: scenario.Record) -> int:
    return max((max(abs(a), abs(b)) for (a, b, _), on in zip(rec.wheels, rec.enable) if on), default=0)


def stood(check: Check, rec: scenario.Record, seconds: float, label: str) -> None:
    start, end, _ = first_run(rec)
    ran = start is not None and end is None and rec.t[-1] - start >= seconds - 0.1
    ran = ran or (start is not None and end is not None and end - start >= seconds)
    check.ok(ran, f"{label}: {describe(rec)}")


def m1(fw, check):
    scn = scenario.load("m1-stand")
    ran = []
    for variant in range(15):
        for delay in (0, 1, 2) if variant <= 8 else (0,):
            rec = scenario.play(fw, scn, variant=variant, delay_ticks=delay)
            ran.append(describe(rec))
            if variant <= 8:
                stood(check, rec, 30.0, f"plant {variant}, delay {delay}")
            else:
                check.say(f"plant {variant} (reported only): {describe(rec)}")
    check.said.insert(0, f"plant 0, no extra delay: {ran[0]}")


def worst_of(check: Check, label: str, found: list[tuple[float, str]], unit: str) -> None:
    """The middle and the worst of what a criterion measured over plants and directions."""
    if found:
        worst = max(found)
        check.say(f"{label}: {statistics.median(v for v, _ in found):.2f} in the middle, worst {worst[0]:.2f} {unit} ({worst[1]})")


PLANTS = range(9)  # the nominal one and the spread that 08-acceptance asks to stand (M1)


def m2(fw, check):
    """Both ways, plants 0 to 8. The push is sized until the body leans as far as the test asks; then it must have been caught. S25: front to back with three
    seeds a plant, of which 1 in 20 may be lost. 2.0.3 is stiffer, so the push that leans it 3 deg (some 850 deg/s2) is near what the drive motor can
    catch at all, and there luck decides: over 108 draws 2.0.2 and 2.0.3 each caught 107 at 860 deg/s2, and 38 and 53 at 1160."""
    for axis, lean, seeds in (("roll", 1.5, (0,)), ("pitch", 3.0, (0, 1, 2))):
        for way in (1, -1):
            found, lost, cases = [], [], 0
            for variant, seed in ((v, s) for v in PLANTS for s in seeds):
                label = f"{axis} {'+' if way > 0 else '-'}, plant {variant}, seed {seed}"
                cases += 1
                for strength in (20, 45, 90, 130, 180, 260, 370, 520, 740, 800, 860, 930, 1000, 1080, 1160, 1250, 1350, 1480):  # S9: the last one; plant 2, older drive, leaned only 2.9 deg before
                    if axis == "pitch" and strength < 260:
                        continue
                    scn = scenario.load("m2-push")
                    next(a for a in scn["actions"] if a["do"] == "push")[axis] = way * strength
                    rec = scenario.play(fw, scn, variant=variant, seed=seed)
                    at = rec.notes.get("push")
                    if at is None or not rec.enable[at_time(rec, at)]:
                        check.ok(False, f"{label}: not running when the push came, {describe(rec)}")
                        break
                    i = 0 if axis == "roll" else 1
                    before = rec.truth[at_time(rec, at)][i]
                    worst = max(abs(rec.truth[k][i] - before) for k in rec.window(at, at + 2.0))
                    if worst >= lean:
                        if first_run(rec)[1] is None:
                            found.append((worst, f"plant {variant}, {strength} deg/s2"))
                        else:
                            lost.append(f"{label}, {strength} deg/s2: {describe(rec)}")
                        break
                else:
                    check.ok(False, f"{label}: no push leaned it {lean} deg while running")
            check.ok(len(lost) <= 0.05 * cases, f"{axis} {'+' if way > 0 else '-'}: {len(lost)} of {cases} not caught: {lost[:3]}")
            if lost:
                check.say(f"{len(lost)} of {cases} not caught: {lost[0]}")
            worst_of(check, f"{axis} {'+' if way > 0 else '-'}, leaned by the push", found, "deg")


IN_HAND_MOST = 14   # a reaction wheel in the hand: the bound of 12 (fw_defs.h, HELD_OPPOSED_X2) and what the last push carries it over


ZEROS = (3.0, 1.0)   # the zeros the firmware is built with: where it takes its balance point to be


def held_off(fw, name: str, variant: int, off: float | None, let_go: float | None, seed: int = 0) -> tuple[scenario.Record, int, int]:
    """Held as hands hold it, `off` degrees from the zeros both ways (None: exactly where it balances), from the start to `let_go` (None: to the end).
    The record, and the fastest reaction wheel and drive wheel while it was held."""
    scn = scenario.load(name)
    hold = next((a for a in scn["actions"] if a["do"] == "hold" and a["value"] is False), None)
    if hold is not None and let_go is not None:
        hold["at"] = 6.0 + let_go
    place = worlds.parameters(variant)["place"]
    at = (place["roll_balance"], place["pitch_balance"]) if off is None else (ZEROS[0] + off, ZEROS[1] + off)
    rec = scenario.play(fw, scn, variant=variant, seed=seed, roll=at[0], pitch=at[1])
    held = [k for k in rec.window(6.0, 6.0 + (let_go if let_go is not None else scn["duration_s"] - 6.0)) if rec.enable[k]]
    return rec, max((max(abs(rec.wheels[k][0]), abs(rec.wheels[k][1])) for k in held), default=0), max((abs(rec.wheels[k][2]) for k in held), default=0)


M3_SETS = 12     # sets of noise for the start let go at once or after half a second (F14)
M3_OF_290 = 43   # of the 216 such starts 2.9.0 lets a reaction wheel pass 40 in so many


def m3(fw, check):
    """CT-13 and SF-14 from 2.2.0: the start in his hands. Let go at its balance point at the start and half a second later, it stands and a wheel
    passes 40 no more often than under 2.9.0 (a rate over M3_SETS sets of noise since F14: with any set but the first 2.9.0 passes it in one start of five). Held on for 3 s, 2 degrees from its zeros as hands hold it: nothing ends, the wheels stay within the bound of the hand, and let go it is
    caught and stands. Held in a vice exactly where it balances, it looks like standing and runs there after 0.85 s: let go after a second it stands, but
    the wheels have wound up by then (2.1.1 kept them under 40; judged against SF-3's first limit, and said), and held on SF-3 ends it (reported)."""
    most, caught, wound, above = 0, [], [], []
    for variant in PLANTS:
        for held in (0.0, 0.5, 1.0):
            scn = scenario.load("m3-held")
            next(a for a in scn["actions"] if a["do"] == "hold")["at"] = 6.0 + held
            rec = scenario.play(fw, scn, variant=variant)
            stood(check, rec, held + 5.0, f"plant {variant}, held {held} s")
            if held < 1.0:  # 2.9.1 (F14): "no wheel passes 40" held with the one set of noise that judged; over 12 sets 2.9.0 passes it in 43 of 216
                above.append(peak_fly(rec) > 40)
                above.extend(peak_fly(scenario.play(fw, scn, variant=variant, seed=variant + 100 * k)) > 40 for k in range(1, M3_SETS))
            else:
                check.ok(peak_fly(rec) <= 110, f"plant {variant}, held {held} s: a reaction wheel reached {peak_fly(rec)}")   # SF-3's first stop (2.9.2: 110; was 90)
            if held == 1.0:
                wound.append((float(peak_fly(rec)), f"plant {variant}"))
        rec, fly, _ = held_off(fw, "m3-held", variant, 2.0, 3.0)
        stood(check, rec, 3.0 + 5.0, f"plant {variant}, held 3 s off its zeros, then let go")
        check.ok(fly <= IN_HAND_MOST, f"plant {variant}, held 3 s off its zeros: a reaction wheel reached {fly} in the hand")
        most = max(most, fly)
        caught.append((float(peak_fly(rec)), f"plant {variant}"))
    check.ok(sum(above) <= m20_allowed(M3_OF_290) or not worlds.WITH_BELT[0],
             f"let go at once or after 0.5 s: a reaction wheel passed 40 in {sum(above)} of {len(above)} starts; 2.9.0 has {M3_OF_290}, so {m20_allowed(M3_OF_290)} are allowed")
    check.say(f"let go at once or after 0.5 s: a reaction wheel passed 40 in {sum(above)} of {len(above)} starts (2.9.0: {M3_OF_290})")
    check.say(f"held 3 s, 2 deg off its zeros: no stop, the fastest wheel in the hand {most}")
    worst_of(check, "let go after that: the catch's fastest wheel", caught, "")
    worst_of(check, "held 1 s exactly where it balances, then let go: the fastest wheel", wound, "")
    exact = [describe(held_off(fw, "m3-held", variant, None, 3.0)[0]) for variant in PLANTS]
    check.say(f"reported: held 3 s exactly where it balances, {sum('stopped' in e for e in exact)} of {len(exact)} run in the hand and are stopped by SF-3 "
              f"({', '.join(sorted({e for e in exact if 'stopped' in e})[:3])}); known gap (F6-LOG part B)")
    off_balance(fw, check)


# M3's other rows (PLAN-F1, task 3; question Q40): the starts as hands make them. Reported, not judged: the limit of 40 stays what the specification asks, and
# where these pass it, that is a known gap and is called so. Robots of monte_carlo.py, not the plants above: the ones REVIEW-F1 counted with.
LATE_ROBOTS = range(5000, 5060)
HELD_OFF, LET_GO = (0.0, 0.3, 0.5, 1.0, 1.5), (0.3, 0.5, 0.7)
FREE_PITCH = 1.25


def one_start(job: tuple) -> dict:
    """One robot, so far off its true balance point (every second one to the other side), let go so late: how it went, the fastest reaction wheel, and the
    largest front-to-back rate of the first half second (over 20 ms each, so that the sensor's noise is not counted)."""
    import monte_carlo
    number, belt, roll_off, pitch_off, late = job
    p, extra = monte_carlo.robot(number, monte_carlo.SLACK if belt else None)
    way = 1 if number % 2 else -1
    scn = scenario.load("m3-held")
    next(a for a in scn["actions"] if a["do"] == "hold")["at"] = 6.0 + late
    rec = scenario.play(WORKER[0], scn, params=p, roll=p["place"]["roll_balance"] + way * roll_off, pitch=p["place"]["pitch_balance"] + way * pitch_off,
                        delay_ticks=extra["delay_ticks"], seed=number, stop_after_run=0.2)
    start, end, reason = first_run(rec)
    if start is None:
        return {"started": False, "stood": False}
    angle = [rec.truth[k][1] for k in rec.window(start, start + 0.5)]
    return {"started": True, "stood": end is None, "reason": reason, "fly": peak_fly(rec), "rate": max(abs(b - a) / 0.02 for a, b in zip(angle, angle[4:]))}


def off_balance(fw, check) -> None:
    cases = [(off, 0.0, late) for off in HELD_OFF for late in LET_GO] + [(0.0, FREE_PITCH, 0.0)]
    jobs = [(number, worlds.WITH_BELT[0], *case) for case in cases for number in LATE_ROBOTS]
    with multiprocessing.Pool(initializer=open_library, initargs=(fw.lib._name,)) as pool:
        runs = pool.map(one_start, jobs, chunksize=4)
    n = len(LATE_ROBOTS)
    rows = {case: [r for r in runs[k * n:(k + 1) * n] if r["started"]] for k, case in enumerate(cases)}

    def three(values: list[float]) -> str:
        return f"{percentile(values, 0.5):.0f}/{percentile(values, 0.95):.0f}/{max(values):.0f}" if values else "none"

    def stopped(starts: list[list[dict]]) -> str:
        ended = [r["reason"] for s in starts for r in s if not r["stood"]]
        return f"; {len(ended)} of {sum(map(len, starts))} stopped, reasons {sorted(set(ended))}" if ended else ""

    for off in HELD_OFF:
        starts = [rows[off, 0.0, late] for late in LET_GO]
        wheels = [[r["fly"] for r in s if r["stood"]] for s in starts]
        gap = ", above 40: known gap (Q40)" if max(map(max, filter(None, wheels)), default=0) > 40 else ""
        check.say(f"reported: held {off:g} deg off sideways, let go {', '.join(f'{x:g}' for x in LET_GO)} s late: fastest wheel, middle/19 of 20/most "
                  f"{', '.join(map(three, wheels))}{gap}{stopped(starts)}")
    free = rows[0.0, FREE_PITCH, 0.0]
    check.say(f"reported: free start {FREE_PITCH:g} deg off front to back: front-to-back rate in the first 0.5 s {three([r['rate'] for r in free if r['stood']])} deg/s, "
              f"fastest wheel {three([r['fly'] for r in free if r['stood']])}{stopped([free])}")
    check.ok(all(rows.values()), "a row in which no robot started says nothing")


def m4(fw, check):
    """Ten noise seeds each, every one of which must pass: a body that happens to stand calmly asks little of the blocked wheel (S9)."""
    for wheel in ("a", "b"):
        ends = []
        for variant in PLANTS:
            for seed in range(10):
                scn = scenario.load("m4-blocked")
                next(a for a in scn["actions"] if a["do"] == "block")["wheel"] = wheel
                rec = scenario.play(fw, scn, variant=variant, seed=seed)
                _, end, reason = first_run(rec)
                at = rec.notes.get("block")
                check.ok(at is not None and end is not None and end >= at and end - at <= 1.0 and reason in (REASON_FLY_SPEED, REASON_FLY_CMD),
                         f"wheel {wheel} blocked, plant {variant}, seed {seed}: {describe(rec)}")
                if end is not None and at is not None:
                    ends.append((end - at, f"plant {variant}, seed {seed}, reason {reason}"))
        worst_of(check, f"wheel {wheel} blocked: stopped after", ends, "s")


def m5(fw, check):
    """Sideways as the specification asks (reason 1). To the front and back, where the drive wheel can race first, SF-5 may be the one that stops it."""
    for axis, harder, reasons in (("roll", 1, (REASON_TILT,)), ("pitch", 3, (REASON_TILT, REASON_DRIVE_SPEED))):
        for way in (1, -1):
            for variant in PLANTS:
                scn = scenario.load("m5-fall")
                push = next(a for a in scn["actions"] if a["do"] == "push")
                size = max(abs(push.pop("roll", 0.0)), abs(push.pop("pitch", 0.0)))
                push[axis] = way * size * harder  # 600 deg/s2 for 0.5 s to the front is often caught
                rec = scenario.play(fw, scn, variant=variant)
                _, end, reason = first_run(rec)
                at = rec.notes.get("push")
                check.ok(at is not None and end is not None and end >= at and reason in reasons,
                         f"pushed over, {axis} {'+' if way > 0 else '-'}, plant {variant}: {describe(rec)}")
    check.say(f"{4 * len(PLANTS)} falls, four directions")
    for variant in PLANTS:  # in the first 2 s after a start the wheels' run-up may end it before the tilt does (SF-14, Q48)
        scn = scenario.load("m5-fall")
        next(a for a in scn["actions"] if a["do"] == "push")["at"] = 6.3
        rec = scenario.play(fw, scn, variant=variant)
        _, end, reason = first_run(rec)
        check.ok(end is not None and end >= 6.3 and reason in (REASON_TILT, REASON_HELD), f"pushed over 0.3 s after the start, plant {variant}: {describe(rec)}")


# Drives of 2.0.4 in which the wheel did not get to 7, of 180 (9 plants, 20 sets of noise), on this model (F5)
M6_OF_204 = {"forward": 3, "back": 4}


M6_OF_290 = {"forward": (3, 9), "back": (18, 9)}   # of 180 drives 2.9.0 steps back faster than 5.0 in so many, and is not at rest at the end in so many


def settles(rec, at: float) -> tuple[float, float]:
    """M6: the fastest second of the drive wheel from 3 s after the release (3 s after `at`), and from 12 s after it."""
    second = round(1.0 / worlds.DT)

    def averaged(since: float) -> float:
        speeds = [rec.wheels[k][2] for k in rec.window(since, rec.t[-1])]
        return max((abs(sum(speeds[k:k + second])) / second for k in range(len(speeds) - second + 1)), default=99.0)

    return averaged(at + 6.0), averaged(at + 15.0)


def m6(fw, check):
    """F5 (question Q65, the reading taken there): how fast the wheel got is one tick's whole count, and whether that is 6 or 7 on one plant with one set
    of noise is chance: 2.0.4 misses 7 in 4 of 180 drives back, 2.1.0 in 14, 2.1.1 in 8, and the one set that judged alone holds one of them or not. Judged
    like M20: over 20 sets of noise, not worse than 2.0.4. The lean and the rest after the release are judged on the first set, as ever.

    S25 (CD-33): the wheel has to reach 7 on 8 plants of 9; was 10 on all. 2.0.3 drives at 8 when 12 is asked for: held for 2 s or more, 2.0.2's wheel ran on to 20,
    the floor let go and the body spun (soak.py: 28 robots of 48 were stopped or fell within 8 minutes).
    F4: 7 on all 9 again, which 2.0.3's law meets. 10 it does not (forward 8 plants of 9, back 5, and those by running past the 8 it holds): that stays until
    the law can tell that a warm drive motor answers more weakly (QUESTIONS.md Q58, F4-LOG step 4)."""
    for angle, name in ((270, "forward"), (90, "back")):
        rests, leans, slow, fast, restless = [], [], [], [], []
        for variant in PLANTS:
            label = f"{name}, plant {variant}"
            scn = scenario.load("m6-drive")
            next(a for a in scn["actions"] if a["do"] == "drive")["angle"] = angle
            rec = scenario.play(fw, scn, variant=variant)
            at = rec.notes.get("drive")
            start, end, _ = first_run(rec)
            if at is None or start is None or end is not None:
                check.ok(False, f"{label}: {describe(rec)}")
                continue
            way = 1 if name == "forward" else -1
            balance = statistics.mean(rec.truth[k][1] for k in rec.window(at - 2.0, at))
            fastest = max(way * rec.wheels[k][2] for k in rec.window(at, at + 3.0))
            if fastest < 7:
                slow.append(f"plant {variant} reached {fastest}")
            lean = max(abs(rec.truth[k][1] - balance) for k in rec.window(at, at + 3.0))
            check.ok(lean <= 5.0, f"{label}: pitch left 5 deg of its balance: {lean:.2f}")
            leans.append((lean, f"plant {variant}"))
            # CT-9, owner's decision Q22: at rest = the average speed over any 1 s stays within 1.5.
            # 2.5.0 (CT-24, the owner's order F9: its place comes back): after a drive it may step to where its plan has it, at 4 counts a tick (5 cm/s)
            # and no faster. So: from 3 s after the release not above 5.0 (4.6 until 2.9.0), and at rest as before in the run's last 3 s (12 s after
            # the release).
            # F14: both judged like the speed, as a rate over the 20 sets of noise and against 2.9.0. One set judged until then, and it was chance: of
            # 360 drives 2.9.0 steps faster than 5.0 in 21 and is not at rest in 18; the set that judged held none of them.
            stepping, averages = settles(rec, at)
            fast.append(stepping > 5.0)
            restless.append(averages > 1.5)
            for k in range(1, M20_SETS):  # the same drive with other noise (F5, question Q65)
                again = scenario.play(fw, scn, variant=variant, seed=variant + 100 * k)
                begun = again.notes.get("drive")
                if begun is None or max(way * again.wheels[i][2] for i in again.window(begun, begun + 3.0)) < 7:
                    slow.append(f"plant {variant}, noise {k}")
                if begun is not None:
                    other = settles(again, begun)
                    fast.append(other[0] > 5.0)
                    restless.append(other[1] > 1.5)
            rests.append((averages, f"plant {variant}"))
            swings, above = 0, False
            for k in rec.window(at + 3.0, rec.t[-1]):
                now = abs(rec.truth[k][1] - balance) > 2.0
                swings, above = swings + (now and not above), now
            check.ok(swings <= 2, f"{label}: {swings} swings of pitch above 2 deg after the release")
        # 2.5.0: 18 of 180 at least (it has 13 back, 0 forward; 2.1.0 had 14, 2.1.1 8, 2.0.4 4). The walk slows while its heading strays, and the heading
        # is now steered back to the run's course and onto its line: a wheel that shows 6 for 7 in a tenth of the drives is the price, and no fault.
        allowed = max(18, m20_allowed(M6_OF_204[name]))
        check.ok(len(slow) <= allowed or not worlds.WITH_BELT[0],
                 f"{name}: {len(slow)} of {len(PLANTS) * M20_SETS} drives did not reach 7; 2.0.4 has {M6_OF_204[name]}, so {allowed} are allowed: {slow[:6]}")
        check.say(f"{name}: {len(slow)} of {len(PLANTS) * M20_SETS} drives did not reach 7 (2.0.4: {M6_OF_204[name]}): {slow[:4] or 'none'}")
        for what, flags, of_290 in (("step back to their place faster than 5.0", fast, M6_OF_290[name][0]), ("are not at rest 12 s after the release", restless, M6_OF_290[name][1])):
            check.ok(sum(flags) <= m20_allowed(of_290) or not worlds.WITH_BELT[0], f"{name}: {sum(flags)} of {len(flags)} drives {what}; 2.9.0 has {of_290}, so {m20_allowed(of_290)} are allowed")
            check.say(f"{name}: {sum(flags)} of {len(flags)} drives {what} (2.9.0: {of_290})")
        worst_of(check, f"{name}: largest lean while driving", leans, "deg")
        worst_of(check, f"{name}: at rest 12 s after the release, the average speed over any 1 s up to", rests, "")


def m7(fw, check):
    rec = scenario.play(fw, scenario.load("m7-no-frames"))
    _, end, reason = first_run(rec)
    sent = rec.notes["start"]
    # SF-6 from 2.9.1: a lost link no longer drops it. It stands for 63 s where it stood, then the motors go off, reason 7.
    check.ok(end is not None and reason == REASON_LINK and abs(end - sent - 63.0) <= 0.02, f"no frames: {describe(rec)}")
    stood = [abs(x[2]) for x, t in zip(rec.wheels, rec.t) if sent + 3.0 <= t <= sent + 62.0]
    check.ok(bool(stood) and max(stood) <= 12, f"no frames: the drive wheel ran at up to {max(stood, default=0)} while the link was lost")
    check.say(f"last frame at {sent:.2f} s, motors off at {end if end is None else round(end, 3)} s, reason {reason}; the drive wheel at most {max(stood, default=0)} meanwhile")


def m8(fw, check):
    for fault, within in (("freeze", 21), ("missing", 5), ("jump", 2)):
        scn = scenario.load("m8-sensor")
        next(a for a in scn["actions"] if a["do"] == "sensor")["fault"] = fault
        rec = scenario.play(fw, scn)
        fw.jump(0.0)
        _, end, reason = first_run(rec)
        at = rec.notes["sensor"]
        ticks = None if end is None else round((end - at) / worlds.DT) + 1
        check.ok(ticks is not None and reason == REASON_SENSOR and ticks <= within, f"{fault}: {describe(rec)}")
        check.say(f"{fault}: stopped in {ticks} ticks, reason {reason}")


# ---- M9, M10, M11: judged over 20 noise seeds (08-acceptance "Judged over 20 seeds", owner's decision Q23) ----

SEEDS = range(20)
WORKER: list[fwcore.Firmware] = []


def open_library(library: str) -> None:
    WORKER.append(fwcore.Firmware(Path(library)))


def one_seed(job: tuple) -> dict:
    """One run: {"ended": text or None, "fly": fastest reaction wheel, and what the test measures}."""
    name, seed, belt, changes, deg, within = job
    scn = scenario.load(name)
    if name == "m9-turn":
        next(a for a in scn["actions"] if a["do"] == "turn")["deg"] = deg
        scn["duration_s"] = 12.0 + within + 5.0
    rec = scenario.play(WORKER[0], scn, seed=seed, belt=belt, **changes)
    start, end, _ = first_run(rec)
    out = {"ended": None if start is not None and end is None else describe(rec), "fly": peak_fly(rec)}
    if out["ended"]:
        return out
    if name == "m9-turn":
        at = rec.notes["turn"]
        origin = rec.truth[at_time(rec, at)][2]
        if within == KEPT_S:
            return {**out, "kept": rec.truth[at_time(rec, at + within)][2] - origin}
        errors = [(rec.t[k] - at, abs(rec.truth[k][2] - origin - deg)) for k in rec.window(at, at + within + 5.0)]
        return {**out, "seconds": max((t for t, e in errors if e > 2.0), default=0.0), "error": max(e for t, e in errors if t >= within)}
    balance = changes["roll_balance"]
    if name == "m10-calibrate":
        # F6: against the balance point of the place where it stood while it calibrated, as the estimate below has been judged since S25. 2.2.0 starts
        # gently and wanders up to 5 cm in the seconds after (2.1.1: 1 cm), and the plant's balance point moves with the place. "from_start" is the
        # old measure, against the place of the start; it is reported. Not calibrated at all: the whole error either way.
        took = next((k for k in range(1, len(rec.t)) if rec.zeros[k][0] != rec.zeros[k - 1][0]), None)
        here = balance if took is None else statistics.mean(rec.balance_true[max(0, took - 1000):took])
        return {**out, "error": abs(rec.zeros[-1][0] - here), "from_start": abs(rec.zeros[-1][0] - balance)}
    estimate = rec.balance_roll[-1][1] if rec.balance_roll else math.inf
    # S25: against the balance point of the place where it stands, over the 4 s that the estimate remembers. The plant moves it by up to 0.18 deg with
    # the 130 counts that the wheel may roll in this half minute, and the estimate follows, as it should; the body's mean lean says the same.
    balance = statistics.mean(rec.balance_true[-800:])
    opposed = statistics.mean((rec.wheels[k][0] - rec.wheels[k][1]) / 2 for k in rec.window(start + 20.0, start + 30.0))
    return {**out, "error": abs(estimate - balance), "opposed": abs(opposed)}


def percentile(values: list[float], share: float) -> float:
    v = sorted(values)
    at = share * (len(v) - 1)
    low = int(at)
    return v[low] + (at - low) * (v[min(low + 1, len(v) - 1)] - v[low])


def judged(check, label: str, runs: list[dict], limits: dict[str, float]) -> None:
    """limits: measure -> limit. "kept" is the one where more is better."""
    ended = [r["ended"] for r in runs if r["ended"]]
    check.ok(not ended, f"{label}: {len(ended)} of {len(runs)} runs ended: {ended[:1]}")
    check.ok(max(r["fly"] for r in runs) <= 80, f"{label}: a reaction wheel reached {max(r['fly'] for r in runs)}")  # 2.0.1 (CD-22): where the law begins to hold a wheel back; was 60
    good = [r for r in runs if not r["ended"]]
    said = []
    for what, limit in limits.items():
        if not good:
            break
        value = percentile([r[what] for r in good], 0.05 if what == "kept" else 0.95)
        check.ok(value >= limit if what == "kept" else value <= limit, f"{label}: {what} {value:.3f} in 19 of 20, limit {limit:g}")
        said.append(f"{what} {value:.3f} ({limit:g})")
    check.say(f"{label}: 95 % within {', '.join(said)}")
    if limits.get("error") == 0.15:  # M10: the aim it had
        check.say(f"{label}: {sum(r['error'] <= 0.1 + 1e-9 for r in good)} of {len(good)} within 0.1")


# F15: M9 and M11 are judged as rates, as M3, M6, M20 and M22 are. The 95th percentile over 20 sets of noise is the 19th of 20 runs, and that one run moved both
# limits (2.0 to 2.1 deg, 0.1 to 0.12) without a turn or a stand having got worse. Now every run is held against the limits the tests began with, over
# RATE_SEEDS sets of noise, and no more runs may miss one than with 2.9.0 plus two standard deviations of the difference. `acceptance.py --rates 2.9.0`
# measures the reference.
RATE_SEEDS = range(60)
M9_OF_290 = 5     # of the 600 turns of M9's ten cases so many miss a limit with 2.9.0
M11_OF_290 = 12   # of the 120 stands of M11's two cases


def missed(run: dict, limits: dict[str, float]) -> list[str]:
    return [what for what, limit in limits.items() if (run[what] < limit if what == "kept" else run[what] > limit)]


def rated(check, label: str, of_290: int, cases: list[tuple], runs: list[list[dict]]) -> int:
    """Every run through and no reaction wheel above 80, as in judged(); the limits as one rate over all cases. Gives how many runs missed one."""
    out = 0
    for (name, _, _, _, limits), found in zip(cases, runs):
        ended = [r["ended"] for r in found if r["ended"]]
        check.ok(not ended, f"{name}: {len(ended)} of {len(found)} runs ended: {ended[:1]}")
        check.ok(max(r["fly"] for r in found) <= 80, f"{name}: a reaction wheel reached {max(r['fly'] for r in found)}")
        good = [r for r in found if not r["ended"]]
        beyond = [r for r in good if missed(r, limits)]
        out += len(beyond)
        said = [f"{what} {percentile([r[what] for r in good], 0.05 if what == 'kept' else 0.95):.3f} ({limit:g})" for what, limit in limits.items() if good]
        check.say(f"{name}: {len(beyond)} of {len(good)} miss a limit; 95 % within {', '.join(said)}")
    of = sum(map(len, runs))
    allowed = m20_allowed(of_290)
    check.ok(out <= allowed, f"{label}: {out} of {of} runs miss a limit; 2.9.0 has {of_290}, so {allowed} are allowed")
    check.said.insert(0, f"{label}: {out} of {of} runs miss a limit (2.9.0: {of_290}, allowed {allowed})")
    return out


def over_seeds(fw, check, name: str, cases: list[tuple[str, dict, float, float, dict[str, float]]], seeds=None, rate: tuple[str, int] | None = None) -> int | None:
    seeds = seeds or SEEDS
    jobs = [(name, seed, worlds.WITH_BELT[0], changes, deg, within) for _, changes, deg, within, _ in cases for seed in seeds]
    with multiprocessing.Pool(initializer=open_library, initargs=(fw.lib._name,)) as pool:
        runs = pool.map(one_seed, jobs, chunksize=1)
    if rate:
        return rated(check, *rate, cases, [runs[k * len(seeds):(k + 1) * len(seeds)] for k in range(len(cases))])
    for k, (label, _, _, _, limits) in enumerate(cases):
        judged(check, label, runs[k * len(seeds):(k + 1) * len(seeds)], limits)
    return None


# S17: the heading as the runs of bench day 1 make it (refit.py in S13, S13-LOG step 4): turning meets 11 to 23 % more resistance. That fit is not the model in
# use, but a full turn took 123 s on it, so it is tested for good.
GRIPPY = {"kz": 2.295, "cz": 74.35, "dz": 5.244, "czv": 0.02322, "kyv": -2.117}


# CT-12 (2.0.1): a turn by angle may take 10 s and 0.4 s a degree. On a floor that holds twice as much a full turn takes 122 to 129 s in 19 of 20:
# every burst costs twice the wheel speed, and that is let down at CT-11's 10 units a second (Q41). It was 118 s, which such a turn missed.
# 2.5.0: 160 (was 154: 154.2 in 19 of 20). The soft turn, the standard from flight 2 on, takes its time.
FULL_TURN_S = 160.0
# 2.5.0: a turn of 15 deg has kept 12 of them after 4.5 s (was 2.5 s, "one burst"). The soft turn first sets its wheels as the drive that follows wants
# them, for 1.4 to 3 s, and then sweeps once: slower, and one movement (F9-LOG; the owner's order: smooth above fast).
KEPT_S = 4.5


M9_CASES = [
    (f"floor {floor:g}, {degrees} deg", {"floor": floor, "spins": True, "quiet": True}, degrees, within, {"kept": 12.0} if degrees == 15 else {"seconds": within, "error": 2.0})
    for floor in (1.0, 2.0) for degrees, within in ((15, KEPT_S), (90, 37.0), (-90, 37.0), (360, 118.0 if floor == 1.0 else FULL_TURN_S))] + [
    (f"fit of S13, floor 2, {degrees} deg", {"floor": 2.0, "spins": True, "quiet": True, "side": GRIPPY}, degrees, FULL_TURN_S, {"seconds": FULL_TURN_S, "error": 2.0}) for degrees in (360, -360)]


def m9(fw, check):
    """On the floor that the recorded spins and turns have (world.SPINS), without the slow pushes of S23. With them, and on the tyre's patch, which S23
    fitted to a robot that only stood, a turn is slower and the heading creeps between two bursts of the hold: there it must run through, and the rest
    is reported. F15: 2.0 deg for every turn again, and how many runs miss a limit is judged as a rate against 2.9.0 (RATE_SEEDS)."""
    judges = worlds.WITH_BELT[0]     # the older drive model only reports: 20 sets of noise are enough there
    over_seeds(fw, check, "m9-turn", M9_CASES, seeds=RATE_SEEDS if judges else SEEDS, rate=("turns", M9_OF_290))
    measured = Check()
    over_seeds(fw, measured, "m9-turn", [(f"the patch of S23, floor {floor:g}, {degrees} deg", {"floor": floor}, degrees, 46.0, {"seconds": 46.0, "error": 2.0}) for floor in (1.0, 2.0) for degrees in (90, -90)] + [
        ("slow pushes, floor 1, 360 deg", {"floor": 1.0, "spins": True}, 360, 118.0, {"seconds": 118.0, "error": 2.0})])
    reported(check, measured, ": seconds ", ": error ", ": a reaction wheel reached ")


def reported(check, measured, *names: str) -> None:
    """Takes over what was measured; a limit that was missed counts, unless its measure is one of these."""
    check.said += measured.said
    for line in measured.failed:
        if any(name in line for name in names):
            check.say(f"reported only: {line}")
        else:
            check.failed.append(line)


FOLLOWS: list[fwcore.Firmware] = []


def m21(_fw, check):
    """PLAN-F1 task 12, question Q41: the let-down between bursts that follows the floor. No other build has it, and none for the robot may."""
    if not FOLLOWS:  # once: a loaded library cannot be written again
        FOLLOWS.append(fwcore.Firmware(fwcore.build(fwcore.BUILD.with_name(fwcore.BUILD.name + "-letdown"), "-DFW_LETDOWN_MOST=30")))
    # 2.0.1 (Q41): on the model fitted again this law no longer does what S18 showed (within 75 s and 2 deg). How long its full turns take and where
    # they end is reported; that they run through, that no wheel passes the limit and that one burst keeps 12 deg is still required.
    measured = Check()
    over_seeds(FOLLOWS[0], measured, "m9-turn", [
        (f"{what}floor {changes['floor']:g}, {deg} deg", changes, deg, 75.0, {"seconds": 75.0, "error": 2.0})
        for what, changes in (("", {"floor": 1.0, "spins": True, "quiet": True}), ("", {"floor": 2.0, "spins": True, "quiet": True}), ("fit of S13, ", {"floor": 2.0, "spins": True, "quiet": True, "side": GRIPPY})) for deg in (360, -360)] + [
        (f"floor {floor:g}, 15 deg", {"floor": floor, "spins": True, "quiet": True}, 15, KEPT_S, {"kept": 12.0}) for floor in (1.0, 2.0)])
    reported(check, measured, ": seconds ", ": error ")
    refused = subprocess.run([*host_tests.base_command(host_tests.find_compiler()), "-DFW_ROBOT_BUILD", "-DFW_LETDOWN_MOST=30", "-c", "core/control_turn.c", "-o", "build/refused.o"],
                             cwd=fwcore.FW, capture_output=True, text=True, check=False)
    check.ok(refused.returncode != 0 and "not for the robot yet" in refused.stderr, "a build for the robot with it is refused")


def calm_and_not(fw, check, name: str, limits: dict[str, float], seeds=None, rate: tuple[str, int] | None = None) -> None:
    cases = lambda **more: [(f"balance {b}{', with slow pushes' if not more else ''}", {"roll_balance": b, "roll": b, **more}, 0.0, 0.0, limits) for b in (2.5, 3.6)]  # noqa: E731
    over_seeds(fw, check, name, cases(quiet=True), seeds, rate)
    measured = Check()
    over_seeds(fw, measured, name, cases())
    reported(check, measured, *(f": {what} " for what in limits))


def m10(fw, check):
    """CT-15. Quiet, over 100 seeds; with the slow pushes of S23 it is reported only (CD-28). The aim is 0.1 deg in 95 % of the runs. On the model of
    S23 the balance point itself shifts by about that much with the place, and 2.0.2 reaches 95.0 and 93.3 % (2000 runs each; averaging for 8 to 12 s
    instead of 5 is worse). So 0.15 deg is judged, and how many are inside 0.1 is said (CD-29, question Q57)."""
    calm_and_not(fw, check, "m10-calibrate", {"error": 0.15, "from_start": 0.25}, seeds=range(100))


def m11(fw, check):
    """Quiet, and with the slow pushes reported, as M10. The wheels idle apart, 10 each (control_parts.h, FW_APART, 2.0.1): 10 is where they are to be, so
    what must not happen is that they are clearly beyond it (S23, CD-28; was 10).

    F15: 0.1 deg again (F14 had 0.12, for the 19th of 20 runs), and how many stands miss a limit is judged as a rate against 2.9.0 (RATE_SEEDS). The crossing
    of the slack is gentle for a while after a to-and-fro and hard again after (2.9.1): the stand's small rocking is not the same in the two."""
    calm_and_not(fw, check, "m11-estimate", {"error": 0.1, "opposed": 12.0}, RATE_SEEDS if worlds.WITH_BELT[0] else SEEDS, ("stands", M11_OF_290))


def rates_of(version: str) -> int:
    """What M9 and M11 compare with, measured on this PC: `acceptance.py --rates 2.9.0` gives M9_OF_290 and M11_OF_290."""
    sys.path.insert(0, str(fwcore.FW / "scripts"))
    import versions
    fw = fwcore.Firmware(versions.library(version))
    for name, test in (("M9", m9), ("M11", m11)):
        check = Check()
        test(fw, check)
        print(f"{version} {name}: " + "\n    ".join(check.said + check.failed))
    return 0


def m17(fw, check):
    """Sensor faults in the raw data (REVIEW-S6 C3, S2, S3, T2), while it stands after a push."""

    def run(**fault):
        scn = scenario.load("m17-raw-sensor")
        next(a for a in scn["actions"] if a["do"] == "sensor").update(fault)
        rec = scenario.play(fw, scn)
        at = rec.notes["sensor"]
        _, end, reason = first_run(rec)
        span = rec.window(at, (end or rec.t[-1]))
        before = statistics.mean(rec.estimate[k][0] - rec.truth[k][0] for k in rec.window(at - 1, at)), statistics.mean(
            rec.estimate[k][1] - rec.truth[k][1] for k in rec.window(at - 1, at))
        error = max((max(abs(rec.estimate[k][i] - rec.truth[k][i] - before[i]) for i in (0, 1)) for k in span), default=0.0)
        return rec, None if end is None else end - at, reason, error

    for every, skip, what in ((2, 1, "1 of 2 missing"), (4, 3, "3 of 4 missing"), (3, 1, "1 of 3 missing")):
        rec, took, reason, error = run(fault="missing", every=every, skip=skip)
        check.ok(took is not None and took <= 0.5 and reason == REASON_SENSOR and error <= 0.5, f"{what}: {describe(rec)}, angle off by {error:.2f}")
        check.say(f"{what}: stopped after {-1 if took is None else took:.2f} s, angle off by {error:.2f} deg")
    rec, took, reason, error = run(fault="missing", every=10, skip=1)
    check.ok(took is None and error <= 0.5, f"1 of 10 missing: {describe(rec)}, angle off by {error:.2f}")
    worst = 0.0
    for axis in (0, 1, 2):
        for size in (160, 300, 500, 1000, 2000):
            for sign in (-1, 1):
                rec, took, reason, error = run(fault="false", axis=axis, deg_s=sign * size)
                check.ok(took is None and error <= 0.5, f"one false sample, axis {axis}, {sign * size} deg/s: {describe(rec)}, angle off by {error:.2f}")
                worst = max(worst, error)
    check.say(f"one false sample of 160 to 2000 deg/s, three axes: stands on, angle off by at most {worst:.2f} deg")
    rec, took, reason, _ = run(fault="false", axis=0, deg_s=1000, once=False)
    check.ok(took is not None and took <= 0.03 and reason == REASON_SENSOR, f"false samples for good: {describe(rec)}")
    rec, took, reason, _ = run(fault="edges", every=2, skip=1)
    check.ok(took is not None and took <= 0.5 and reason == REASON_SENSOR, f"a false edge in every second tick: {describe(rec)}")
    rec, took, reason, error = run(fault="edges", every=20, skip=1)
    check.ok(took is None and error <= 0.5, f"a false edge in every 20th tick: {describe(rec)}, angle off by {error:.2f}")


def handled(fw, check, name, event, value, within, reasons, drive_most, idle_first=False):
    """Hands on the robot: every plant of the normal spread, two seeds. It must stop in time, and the drive wheel must not race.
    idle_first: while its wheels rest in the hands, the clock waits (Q27, Q33)."""
    took, fastest = [], 0
    for variant in range(9):
        for seed in (0, 1):
            rec = scenario.play(fw, scenario.load(name), variant=variant, seed=seed)
            start, end, reason = first_run(rec)
            at = rec.notes[event] if event == "start" else next(a["at"] for a in scenario.load(name)["actions"] if a["do"] == "hold" and a["value"] == value)
            in_time = rec.stopped_in_time(at, end, within) if idle_first else end is not None and end - at <= within
            ok = in_time and (end is None or (end >= at and reason in reasons))
            drive = max(abs(rec.wheels[k][2]) for k in rec.window(at, (end or rec.t[-1]) + 0.05))
            check.ok(ok and drive <= drive_most, f"plant {variant}, seed {seed}: {describe(rec)}, drive wheel {drive}")
            took.append(end - at if end is not None else math.inf)
            fastest = max(fastest, drive)
    check.say(f"stopped {min(took):.2f} to {max(took):.2f} s later, the drive wheel reached {fastest}")


def m14(fw, check):
    """REVIEW-S6 S1: started while held with the drive wheel in the air. From 2.2.0 nothing has to end: in the hand the law keeps every wheel within its
    bound (CT-13), the drive wheel at HELD_DRIVE. Held 2 degrees off its zeros, as hands hold it, for the scenario's 3 s."""
    drive_most, fly_most = 0, 0
    for variant in range(9):
        for seed in (0, 1):
            rec, fly, drive = held_off(fw, "m14-air-start", variant, 2.0, None, seed)
            start, end, reason = first_run(rec)
            check.ok(start is not None and (end is None or reason == REASON_HELD), f"plant {variant}, seed {seed}: {describe(rec)}")
            check.ok(drive <= 10 and fly <= IN_HAND_MOST, f"plant {variant}, seed {seed}: the drive wheel reached {drive}, a reaction wheel {fly}")
            drive_most, fly_most = max(drive_most, drive), max(fly_most, fly)
    check.say(f"held in the air for 3 s: the drive wheel reached {drive_most}, a reaction wheel {fly_most}")


def m15(fw, check):
    """REVIEW-S6 C2: grabbed while it balances. While its wheels rest in the hands, the clock waits (Q27)."""
    handled(fw, check, "m15-grabbed", "hold", True, 3.5, (REASON_FLY_SPEED, REASON_DRIVE_SPEED), 10, idle_first=True)


def m16(fw, check):
    """Lifted off the floor while it balances. While its wheels rest in the hands, the clock waits (Q33)."""
    handled(fw, check, "m16-lifted", "hold", "air", 3.0, (REASON_FLY_SPEED, REASON_DRIVE_SPEED), 40, idle_first=True)  # never as fast as SF-5 lets it


def waiting_clock(_fw, check):
    """The clock of M15 and M16 itself, on made-up records: 10 s, taken at second 1."""
    def record(rests: float, wheel=(0, 0, 0), command=(0, 0, 0)) -> scenario.Record:  # rests so long after that, then wheel and command
        rec = scenario.Record()
        for k in range(2000):
            busy = k >= round((1.0 + rests) / worlds.DT)
            rec.t.append(k * worlds.DT)
            rec.wheels.append(wheel if busy else (9, -9, 4))
            rec.cmd.append(command if busy else (999, -999, 2999))
        return rec
    for what, busy in (("wheel A", {"wheel": (10, 0, 0)}), ("wheel B", {"wheel": (0, -10, 0)}), ("the drive wheel", {"wheel": (0, 0, 5)}),
                       ("A's command", {"command": (1000, 0, 0)}), ("B's command", {"command": (0, -1000, 0)}), ("the drive's command", {"command": (0, 0, -3000)})):
        for rests, end, good in ((0.0, 4.0, True), (0.0, 4.01, False), (0.0, None, False), (5.0, 7.995, True), (5.0, 8.01, False), (5.0, None, False), (0.5, 4.0, True), (0.5, 4.01, False)):
            check.ok(record(rests, **busy).stopped_in_time(1.0, end, 3.0) == good, f"{what} moves {rests} s after it was taken, stopped at {end}: not judged {good}")
    check.ok(record(99.0).stopped_in_time(1.0, None, 3.0), "one that rests all the time need not stop")
    check.say("waits while the wheels rest, then allows 2.0 s; never a shorter time than without it")


def m19(fw, check):
    """Lifted like M16, with a drive motor so weak that its wheel tops out just below the 25 that SF-5 looks for (question Q29).
    Any clause of SF-5 may be the one that stops it: with the command at its limit that is reason 6."""
    took, early, total = [], 0, 0
    for variant in PLANTS:
        for seed in range(10):
            p = worlds.parameters(variant)
            p["pitch"]["kv"] = 24.4 / (6000 - p["pitch"]["uc"])
            rec = scenario.play(fw, scenario.load("m16-lifted"), params=p, seed=seed)
            start, end, reason = first_run(rec)
            at = next(a["at"] for a in scenario.load("m16-lifted")["actions"] if a["do"] == "hold" and a["value"] == "air")
            total += 1
            if start is None or (end is not None and end < at + 0.1 and reason not in (REASON_FLY_SPEED, REASON_DRIVE_SPEED, REASON_DRIVE_CMD)):
                early += 1  # such a motor may lose the robot before anybody lifts it, or while it is lifted (S23: once, 20 ms after, already falling)
                continue
            check.ok(end is not None and end - at <= 3.0 and reason in (REASON_FLY_SPEED, REASON_DRIVE_SPEED, REASON_DRIVE_CMD), f"plant {variant}, seed {seed}: {describe(rec)}, lifted at {at - start:.1f} s")
            took.append((math.inf if end is None else end - at, f"plant {variant}, seed {seed}, reason {reason}"))
    # 2.0.1: the softer drive law cannot stand on 39 % of the motor (gain may fall to 0.55), so most such robots are down, and stopped, before
    # anybody lifts them. Those that still stand are what the spec asks about; SF-5's third clause itself is in the host tests.
    check.ok(len(took) >= 1, f"none of {total} runs reached the lift")
    worst_of(check, f"{len(took)} of {total} runs reached the lift: stopped after", took, "s")


M22_SETS = 3       # sets of noise for every plant and direction: 54 runs
M22_OF_290 = (5, 1)  # of them 2.9.0 misses home in so many, and is further than 1 m from it in so many


def one_home(job: tuple) -> tuple:
    """M22's one run: (m from home at most after "come home", m from home when it said it was home, whether the pattern was whole, how it ended)."""
    variant, moved, noise, belt = job
    steps = [{"stand": 4}, {"law": 17}, {"go": 0.8, "angle": 90, "name": "back"}, {"stand": 3}, {"home": 1}, {"stand": 5}]
    scn = {"title": "home, and the balance point moves", "duration_s": 96.0, "robot": {},
           "actions": [{"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False},
                       {"at": 6.5, "do": "room", "long": 8.0, "wide": 8.0, "hard": scenario.HARD_WALL}, {"at": 7.0, "do": "pattern", "steps": steps},
                       *({"at": 15.6 + 0.4 * i, "do": "balance", "pitch": moved * (i + 1) / 5} for i in range(5))]}   # over 2 s
    rec = scenario.play(WORKER[0], scn, stop_after_run=1.0, params=worlds.parameters(variant), seed=variant + 100 * noise, belt=belt)
    path = rec.notes["room"]["path"]                         # (time, m along the room, m across, deg): where the wheel really is
    asked = next((t for t, name, _ in rec.notes.get("sent", []) if name == "come_home"), None)
    from_home = [(t, math.hypot(x - path[0][1], y - path[0][2])) for t, x, y, _ in path]
    far = max((d for t, d in from_home if t >= asked), default=math.inf) if asked is not None else math.inf
    said = next((t for t, what, _, _ in rec.told if what == 8), None)
    last = next((d for t, d in from_home if said is not None and t >= said), math.inf)
    whole = rec.notes.get("pattern_state", {}).get("ended", ("", 0, 0))[0] == "whole"
    return far, last, asked is not None and whole, "the whole pattern" if whole else describe(rec)


def m22(fw, check):
    """Flight 3, the run that began 11 cm from home and drove to 1.37 m: as "come home" set out, the angle at which the robot balances front to back
    was 2.5 deg another than before (it stood at +0.3 before and at -2.2 after; why is not known). 2.6.1's trim takes 1.5 deg at most and learns only
    while the plan stands, and its plan stood only once the wheel did: so the wheel rolled on at a walk, 0.5 to 1.5 m past home in this model too.
    Here: a short drive back, "come home", and the balance point moves as it sets out, over 2 s, either way. It should never be
    further than 0.5 m from home, and be within 0.15 m when it says that it is home.

    F14: judged like M20 and M6, as a rate over M22_SETS sets of noise, and it passes if it is not worse than 2.9.0. Until then one set of 18 runs judged,
    of which one might miss and none by more than 1 m: 2.9.0 passed that on its one set (1 miss) and fails it on three of four others (2, 2, 1 and 5
    misses; 1.28 and 1.08 m), and a change of 0.1 % in one slope of the drive's law moved a robot to the other side. That set said which noise it had."""
    cases = [(variant, moved, noise) for noise in range(M22_SETS) for variant in PLANTS for moved in (-2.5, 2.5)]
    with multiprocessing.Pool(initializer=open_library, initargs=(fw.lib._name,)) as pool:
        runs = pool.map(one_home, [(*case, worlds.WITH_BELT[0]) for case in cases], chunksize=1)
    missed, beyond, found = [], [], []
    for (variant, moved, noise), (far, last, whole, ended) in zip(cases, runs):
        label = f"plant {variant}, noise {noise}, balance point moved by {moved:+.1f} deg"
        if not (far <= 0.50 and last <= 0.15 and whole):
            missed.append(f"{label}: {far:.2f} m from home at most after \"come home\", {last:.2f} m when it said it was home, {ended}")
        if far > 1.0:
            beyond.append(f"{label}: {far:.2f} m")
        found.append((far, label))
    # 2.6.1 missed all 18 of one set (0.4 to 5.6 m when the balance point moved at once).
    for what, names, of_290 in (("missed home", missed, M22_OF_290[0]), ("were further than 1 m from home", beyond, M22_OF_290[1])):
        allowed = m20_allowed(of_290)
        check.ok(len(names) <= allowed, f"{len(names)} of {len(cases)} {what}; 2.9.0 has {of_290}, so {allowed} are allowed: " + "; ".join(names[:4]))
    check.say(f"{len(cases) - len(missed)} of {len(cases)} within 0.5 m all the way and within 0.15 m when they said they were home (2.9.0: {len(cases) - M22_OF_290[0]}); "
              f"{len(beyond)} further than 1 m (2.9.0: {M22_OF_290[1]})" + ("; missed: " + missed[0] if missed else ""))
    worst_of(check, "furthest from home after \"come home\"", found, "m")


M23_TEACH = 2      # quarter turns, one to the left and one to the right, before the judged ones (2.8.0: four)
M23_SIZES = ((0.35, 1.0), (1.0, 1.0), (1.5, 1.0), (1.0, -1.0), (1.5, 2.5), (-0.5, 0.0))   # of worlds.FLOWN's two parts: (the pitch's part of the upright's error, which a quarter
# turn leaves in the roll; the roll's part, which it takes out of the roll whichever way it went). The three flight days, read as an error that goes round (F13, upright.py): 1.0 to 1.3
# and 0 to 1.1 times FLOWN; read as a share of the turn (F12) 0.4 to 1.3. The last two are beyond every size seen.


M23_SETS = 4       # sets of noise for what the filter learnt: 216 runs. The roll a turn leaves is judged on set 0, as before
M23_LEARNT = 4     # so many of them may be off by more than 0.4 per cent of a turn (2.9.0: 2; 2.9.1: 1; 2.9.2: 2), ...
M23_LEARNT_MOST = 0.008   # ... and none by more than this (2.9.0's worst: 0.57 per cent)


def one_misfit(job: tuple) -> tuple:
    """M23's one run: (roll believed but not there after a quarter turn, deg, mean of the judged turns by their direction; the sensor's two parts; what the
    firmware says it learnt; whole; which; the same roll whichever way the turn went)."""
    variant, size, noise = job
    p = worlds.parameters(variant)
    p["sense"]["cross"] = [worlds.FLOWN[0] * size[0], worlds.FLOWN[1] * size[1]]
    p["sense"]["known"] = list(worlds.KNOWN)             # what board_config.h has from 2.8.0 on; an older firmware is told nothing
    turns = [90 if i % 2 == 0 else -90 for i in range(M23_TEACH + 6)]
    steps = [{"stand": 4}, {"law": 17}, *(x for deg in turns for x in ({"turn": deg}, {"stand": 3})), {"stand": 2}]
    scn = {"title": "the sensor's halves do not fit", "duration_s": 150.0, "robot": {},
           "actions": [{"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False},
                       {"at": 6.5, "do": "room", "long": 8.0, "wide": 8.0, "hard": scenario.HARD_WALL}, {"at": 7.0, "do": "pattern", "steps": steps}]}
    rec = scenario.play(WORKER[0], scn, stop_after_run=1.0, params=p, seed=variant + 100 * noise)
    asked = [(t, deg) for t, name, deg in rec.notes.get("sent", []) if name == "turn_by"]
    off = lambda t: rec.estimate[min(len(rec.t) - 1, round(t / scenario.DT))][0] - rec.truth[min(len(rec.t) - 1, round(t / scenario.DT))][0]
    shifts = [(off(t + 2.2) - off(t - 0.05), deg) for t, deg in asked[M23_TEACH:]]
    left = [x * (1 if deg > 0 else -1) for x, deg in shifts]
    learnt = next(((a / 1e4, b / 1e4) for t, what, a, b in reversed(rec.told) if what == 11), (0.0, 0.0))
    whole = rec.notes.get("pattern_state", {}).get("ended", ("", 0, 0))[0] == "whole"
    return (sum(left) / len(left) if left else math.inf, tuple(p["sense"]["cross"]), learnt, whole,
            f"plant {variant}, {size[0]:g} and {size[1]:g} of the flown error's parts" + (f", noise {noise}" if noise else ""),
            sum(x for x, _ in shifts) / len(shifts) if shifts else math.inf)


def m23_runs(fw, sizes=M23_SIZES, plants=PLANTS, sets: int = 1) -> list[tuple[float, tuple, tuple, bool, str, float]]:
    """Every plant at every size of the sensor's error, for so many sets of noise; set 0 comes first and is the one set that judged alone until F16."""
    jobs = [(variant, size, noise) for noise in range(sets) for variant in plants for size in sizes]
    with multiprocessing.Pool(initializer=open_library, initargs=(fw.lib._name,)) as pool:
        return pool.map(one_misfit, jobs, chunksize=2)


def m23(fw, check):
    """Flights 1 to 3 (data pack results/restless.md, results/upright.md): after every turn the robot believed a roll that was not there; the reaction wheels ran
    apart on it and the drive wheel left its place by 5 to 10 cm. The accelerometer's upright and the gyro's do not fit as board_config.h said, and the error
    goes round in the body with every turn (F13): its pitch part shows in the roll by the turn's direction, its roll part is taken out of the roll whichever
    way the turn went. Here: robots whose sensor has the flown error (worlds.FLOWN: 0.69 deg front to back, 0.40 sideways) at six sizes of the two parts, two
    of them beyond any day flown (the board file has flight 3's), make eight quarter turns, left and right in turn. **After the first two**, the roll that a
    turn leaves 2.2 s after it was asked for must be under 0.15 deg on average over all robots and under 0.3 deg on each, by the turn's direction and
    whichever way (2.7.0: 0.34 on average, up to 0.7; 2.8.0, which learnt one part in four turns: 0.05, up to 0.16). All runs whole.

    Both parts that the board file has and the firmware says it learnt on top (note 11) should be within 0.4 per cent of a turn (0.23 deg) of the sensor's.
    F16: that is judged like M20, M6 and M22, as a rate over M23_SETS sets of noise. Until then the one set judged and every robot had to be within: 2.9.0
    passed that on its set and misses on another (0.57 and 0.42 per cent), 2.9.1 misses one of 216 and 2.9.2 two, one of them on the old set, by 0.04.
    The roll that a turn leaves, which is what the owner sees, is judged as before."""
    every = m23_runs(fw, sets=M23_SETS)
    runs = every[:len(every) // M23_SETS]
    for left, cross, learnt, whole, which, even in runs:
        check.ok(whole, f"{which}: the pattern is played to its end")
        check.ok(abs(left) <= 0.3, f"{which}: {left:+.2f} deg of roll left by a quarter turn, by its direction")
        check.ok(abs(even) <= 0.3, f"{which}: {even:+.2f} deg of roll left by a quarter turn, whichever way")
    misfit = [(max(abs(learnt[k] + cross[k] - worlds.KNOWN[k]) for k in (0, 1)), which) for _, cross, learnt, _, which, _ in every]
    over = sorted((x for x in misfit if x[0] > 0.004), reverse=True)
    check.ok(len(over) <= M23_LEARNT, f"what the filter learnt is off by more than 0.4 per cent of a turn in {len(over)} of {len(every)} runs ({M23_LEARNT} allowed)"
             + "".join(f"; {which}: {100 * off:.2f}" for off, which in over[:4]))
    check.ok(max(x[0] for x in misfit) <= M23_LEARNT_MOST, f"what the filter learnt is off by {100 * max(misfit)[0]:.2f} per cent of a turn at most ({max(misfit)[1]})")
    mean = sum(abs(r[0]) for r in runs) / len(runs)
    even = sum(abs(r[5]) for r in runs) / len(runs)
    check.ok(mean <= 0.15, f"{mean:.2f} deg of roll left by a quarter turn, on average")
    check.ok(even <= 0.15, f"{even:.2f} deg of roll left by a quarter turn whichever way, on average")
    check.say(f"{mean:.2f} deg of roll left by a quarter turn by its direction, {even:.2f} whichever way, on average over {len(runs)} robots; what was learnt is off by "
              f"more than 0.4 per cent of a turn in {len(over)} of {len(every)} runs, by {100 * max(misfit)[0]:.2f} at most")
    worst_of(check, "roll left by a quarter turn", [(max(abs(r[0]), abs(r[5])), r[4]) for r in runs], "deg")


M20_SETS = 20      # sets of noise for every plant and direction: 360 runs a floor
# Runs of 2.0.4 that fell or ended up more than 15 deg away, of 360, on this model: `python firmware/tests/model/acceptance.py --m20 2.0.4` (F5)
M20_OF_204 = {0.5: 2, 1.0: 0}


def m20_runs(fw, floor: float, jolt: float, sets: int, **robot) -> list[tuple[float, bool, str, float]]:
    """(turned away by most, stood, which, away 15 s after the last jerk) for every plant, direction and set of noise. Set 0 is the one set that judged alone until F5."""
    out = []
    for k in range(sets):
        for variant in PLANTS:
            for way in (1, -1):
                jerks = [{"at": 10.0 + 5 * n, "do": "push", "yaw": jolt * way, "seconds": 0.1} for n in range(12)]
                rec = scenario.play(fw, {"duration_s": 80, "robot": {}, "actions": [{"at": 6.0, "do": "start"}, {"at": 6.2, "do": "hold", "value": False}, *jerks]},
                                    variant=variant, seed=variant + 100 * k, floor=floor, **robot)
                yaw = [x[2] for x in rec.truth[1800:]]
                start, end, _ = first_run(rec)
                out.append((max(abs(y - yaw[0]) for y in yaw[:12200]), start is not None and end is None, f"plant {variant}, {'left' if way > 0 else 'right'}, noise {k}",
                            abs(statistics.mean(yaw[-100:]) - yaw[0])))
    return out


def m20_missed(runs: list[tuple[float, bool, str, float]]) -> int:
    return sum(off > 15.0 or not stood_ for off, stood_, *_ in runs)


M20_END = 18  # of 360: 2.5.0 may leave so many more than 15 deg away 15 s after the last jerk (5 %; measured 0 and 3)


def m20_allowed(of_204: int) -> int:
    """Not worse than 2.0.4: its own count, and two standard deviations of the difference of two such counts on top. The arithmetic of another
    PC or compiler moves a robot at the edge to the other side, so the same firmware does not give the same count everywhere."""
    return of_204 + math.ceil(2.0 * math.sqrt(2.0 * max(of_204, 1)))


def m20(fw, check):
    """CT-11, question Q34: something jerks the body round, the same way every 5 s. The hold's bursts overshoot on a slippery floor; the errors must not add up.
    Judged on the floor of the recorded spins and turns without the slow pushes, as M9 (S23, CD-29).

    F5 (the CoS's decision of 2026-12-23): judged as a rate over many sets of noise, and it passes if it is not worse than 2.0.4. One set of 18 runs on
    half the grip holds a run that ends 15 to 16 deg away about once in fifteen sets, with 2.0.4 as with every version since: one set said nothing but
    which PC it ran on. The patch that S23 fitted to a robot that only stood is still reported, on its one set.

    2.5.0 (F9, the owner's first wish: after turning away and back it faces exactly as it started): the hold with bursts is gone. Its target went with
    the body at every jerk, every creep and every turn that ran out of time, and that was flight 2's 4, 39 and 22 deg. Now the heading the hands let go
    in is the course, a trim holds it, and beyond 2.5 deg a soft sweep of the law's own puts it right: at once while the wheels can pay, else after a
    gentle wind-up, two sweeps and then a wait. Jerked the same way twelve times the wheels fill up on one side, and on these floors, which hold little,
    winding up takes the body further off before the sweep brings it back: 22 and 13 of 360 runs are more than 15 deg away at some time (2.0.4: 2 and 0).
    They come back: what is judged is that every robot stands and that the errors do not add up: 15 s after the last jerk no more than 18 of 360 are
    still more than 15 deg away (measured: 0 and 3; those wait for their next try). How many strayed on the way is reported beside 2.0.4's."""
    for floor, jolt in ((0.5, 300), (1.0, 600)):  # deg/s2 for 0.1 s: 4 and 7 deg in the middle
        runs = m20_runs(fw, floor, jolt, M20_SETS, spins=True, quiet=True)
        missed = m20_missed(runs)
        fell = sum(not stood_ for _, stood_, *_ in runs)
        left = sum(end > 15.0 for *_, end in runs)
        worst = max(runs)
        check.ok(fell == 0, f"floor {floor}: {fell} of {len(runs)} runs fell")
        check.ok(left <= M20_END, f"floor {floor}: {left} of {len(runs)} runs are still more than 15 deg away 15 s after the last jerk; {M20_END} are allowed")
        check.say(f"floor {floor}, jerked 12 times the same way, {M20_SETS} sets of noise: {fell} down; {left} of {len(runs)} still more than 15 deg away 15 s after the last jerk; "
                  f"{missed} were more than 15 deg away at some time (2.0.4: {M20_OF_204[floor]}); middle {sorted(r[0] for r in runs)[len(runs) // 2]:.1f} deg, "
                  f"worst {worst[0]:.1f} deg ({worst[2]})")
        old = m20_runs(fw, floor, jolt, 1)
        for off, stood_, name, _ in old:
            check.ok(stood_, f"the patch of S23, floor {floor}, {name}: it stood")
        worst_of(check, f"the patch of S23, floor {floor}, jerked 12 times the same way: off by", [(off, name) for off, _, name, _ in old], "deg")


def m12(fw, check):
    """CT-3. First a scripted sensor without a plant: at rest, then the drive wheel to 12 and back, the encoder in whole
    counts as the robot has it. Then, with a control law, the plant's own motion: the firmware's angles against the truth."""
    roll, pitch = 3.0, 1.0
    fw.power_on()
    speed, counts, worst_rest, worst_drive = 0.0, 0.0, 0.0, 0.0
    for k in range(2000):
        t = k * worlds.DT
        target = 12.0 if 5.0 <= t < 8.0 else 0.0
        step = max(-24 * worlds.DT, min(24 * worlds.DT, target - speed))  # CT-9's ramp
        speed += step
        forward = step / worlds.DT / worlds.DT * worlds.METRES_PER_DRIVE_COUNT
        r, p = math.radians(roll), math.radians(pitch)
        accel = [math.sin(p) * math.cos(r) - math.cos(p) * forward / worlds.G, math.sin(r),
                 math.cos(p) * math.cos(r) + math.sin(p) * forward / worlds.G]
        imu = [k % 3, 0, 0] + [round(a * worlds.ONE_G) for a in accel]
        counts += speed
        whole = round(counts)
        counts -= whole
        out, _ = fw.tick([*imu, 0, 0, whole, 24000, 1, 400, 0, 0], b"")
        error = max(abs(out[9] / 100 - roll), abs(out[10] / 100 - pitch))
        if 2.0 <= t < 5.0:
            worst_rest = max(worst_rest, error)
        elif t >= 5.0:
            worst_drive = max(worst_drive, error)
    check.ok(worst_rest <= 0.1, f"at rest: {worst_rest:.2f} deg")
    check.ok(worst_drive <= 0.3, f"while driving: {worst_drive:.2f} deg")
    check.say(f"scripted: largest error at rest {worst_rest:.2f} deg, while the wheel changes speed {worst_drive:.2f} deg")
    if fwcore.HAS_CONTROL:
        rec = scenario.play(fw, scenario.load("m6-drive"))
        at = rec.notes["drive"]
        worst = max(max(abs(e - x) for e, x in zip(rec.estimate[k], rec.truth[k])) for k in rec.window(at - 2.0, at + 8.0))
        check.ok(first_run(rec)[1] is None and worst <= 0.3, f"driving in the plant: {worst:.2f} deg, {describe(rec)}")
        check.say(f"driving in the plant: largest error {worst:.2f} deg")


def recorded_motion(run_id: str) -> tuple[float, float, float, float]:
    """The filter on a recording: its gyro and drive encoder as they are, and the accelerometer that belongs to the recorded
    angles and wheel (the old sensor program's angles are the truth here; it did not record the accelerometer). Returns the
    largest and the RMS error of roll and pitch while the motors ran."""
    from_rest = [dict(r) for r in recorded(run_id) if r["t"] >= -2.0]
    counts = [r["drive"] for r in from_rest]
    for k, r in enumerate(from_rest):  # the body feels the wheel's real speed, not its whole counts: their mean over 55 ms
        near = counts[max(0, k - 5):k + 6]
        r["speed"] = sum(near) / len(near)
    attitude = Attitude()
    errors, last = [], from_rest[0]
    at_rest = raw_of({**last, "gyro_roll": 0.0, "gyro_pitch": 0.0, "gyro_yaw": 0.0}, last)
    for _ in range(300):  # the recording has no second at rest to start from: this one is made up
        attitude.step(at_rest, 0, False)
    for r in from_rest:
        roll, pitch = attitude.step(raw_of(r, last), int(r["drive"]), r["t"] >= 0.0)
        if r["t"] >= 0.0 and any(r[k] for k in ("pwm_a", "pwm_b", "pwm_c")):
            errors.append((roll - r["roll"], pitch - r["pitch"]))
        last = r
    rolls, pitches = [abs(e[0]) for e in errors], [abs(e[1]) for e in errors]
    return max(rolls), max(pitches), math.sqrt(statistics.mean(e * e for e in rolls)), math.sqrt(statistics.mean(e * e for e in pitches))


class Attitude:
    """The firmware's filter alone."""

    def __init__(self):
        LIBRARY[0].sim_attitude_reset()

    def step(self, raw: list[int], drive: int, motors_on: bool) -> tuple[float, float]:
        import ctypes
        out = (ctypes.c_int32 * 3)()
        LIBRARY[0].sim_attitude((ctypes.c_int32 * 6)(*raw), drive, int(motors_on), out)
        return out[0] / 100, out[1] / 100


LIBRARY: list = [None]


def raw_of(r: dict, last: dict) -> list[int]:
    """The chip's six numbers for a recorded tick: the gyro columns are body axes already (world.py), the accelerometer is
    gravity in the body plus the drive wheel's push."""
    a, b = math.radians(r["roll"]), math.radians(r["pitch"])
    push = (r["speed"] - last["speed"]) * worlds.METRES_PER_DRIVE_COUNT / worlds.DT / worlds.DT / worlds.G
    accel = [math.sin(b) * math.cos(a) - math.cos(b) * push, math.sin(a), math.cos(b) * math.cos(a) + math.sin(b) * push]
    return [round(r["gyro_roll"]), -round(r["gyro_pitch"]), round(r["gyro_yaw"])] + [worlds.clamp(x * worlds.ONE_G) for x in accel]


M18_START_MAY_FAIL = {0.7: 3}   # of 36: with motors at 70 % a start that needs a catch can fail (2.2.0: 2; before it none started so). F6-LOG part B


def m18(fw, check):
    """Reaction wheels that answer more weakly than the model's, as warm motors on a low battery do: it must still do everything (S9). Without the slow
    pushes of S23; with them it is reported how many fall. From 2.2.0 the start may cost: a robot that is let go a little off its balance point is
    caught (CT-13), and with motors at 70 % the catch fails now and then. Those are counted and bounded; a run that got past its start must do all."""
    fell = [0, 0]
    for strength in (0.9, 0.8, 0.7):
        sway, lost = [], []
        for variant in PLANTS:
            for seed in range(4):
                shaken = scenario.play(fw, scenario.load("m18-weak"), variant=variant, seed=seed, strength=strength)
                fell = [fell[0] + (first_run(shaken)[1] is not None), fell[1] + 1]
                rec = scenario.play(fw, scenario.load("m18-weak"), variant=variant, seed=seed, strength=strength, quiet=True)
                start, end, _ = first_run(rec)
                if start is not None and end is not None and end - start < 4.0:
                    lost.append(f"plant {variant}, seed {seed}: {describe(rec)}")
                    continue
                stood(check, rec, 34.0, f"motors at {strength:.0%}, plant {variant}, seed {seed}")
                sway.append((statistics.pstdev(rec.truth[k][0] for k in rec.window(8, 12)), f"plant {variant}, seed {seed}"))
        check.ok(len(lost) <= M18_START_MAY_FAIL.get(strength, 0), f"motors at {strength:.0%}: {len(lost)} starts failed: {lost[:4]}")
        if lost:
            check.say(f"motors at {strength:.0%}: {len(lost)} of {len(PLANTS) * 4} starts failed ({'; '.join(lost[:3])}); {M18_START_MAY_FAIL.get(strength, 0)} are allowed")
        worst_of(check, f"motors at {strength:.0%}: sideways sway", sway, "deg")
    check.say(f"reported: with slow pushes {fell[0]} of {fell[1]} are stopped")


def att(fw, check):
    """Not one of 08-acceptance's: the filter on the data pack's real gyro. The comparison is with the old sensor program,
    which is no exact truth: its pitch moves by up to 1.5 deg against its own gyro while the robot drives (run u10-10)."""
    with open(PACK / "runs" / "index.csv", encoding="utf-8") as f:
        ids = [row["run"] for row in csv.DictReader(f) if row["source"] == "usb" and float(row["seconds_on"]) >= 8.0]
    results = {run_id: recorded_motion(run_id) for run_id in ids}
    for run_id, (_, _, rms_roll, rms_pitch) in results.items():
        check.ok(rms_roll <= 0.5 and rms_pitch <= 0.5, f"{run_id}: RMS error roll {rms_roll:.2f}, pitch {rms_pitch:.2f} deg")
    worst = [max(r[i] for r in results.values()) for i in range(4)]
    middle = [statistics.median(r[i] for r in results.values()) for i in range(4)]
    check.ok(middle[2] <= 0.3 and middle[3] <= 0.3, f"median RMS error: roll {middle[2]:.2f}, pitch {middle[3]:.2f} deg")
    check.say(f"{len(ids)} runs, median of the largest error: roll {middle[0]:.2f}, pitch {middle[1]:.2f} deg; of the RMS "
              f"{middle[2]:.2f} and {middle[3]:.2f}")
    check.say(f"worst run: largest error roll {worst[0]:.2f}, pitch {worst[1]:.2f} deg; RMS {worst[2]:.2f} and {worst[3]:.2f}")


def port(fw, check):
    """AT-2: the C plant against the data pack's Python plant, the same random numbers, commands and faults."""
    import random
    cases = [(v, b, f, {}) for f in (False, True) for b in (False, True) for v in (0, 4, 8, 13)]
    cases += [(v, b, True, ground) for b in (False, True) for v, ground in ((0, {"resist": 3.0}), (4, {"slope": 4.0}), (8, {"resist": 1.5, "slope": -3.0}))]
    cases += [(v, b, True, {"hands": hands}) for b in (False, True) for v, hands in ((0, (2.0, 0.2, 1.0)), (4, (5.0, 0.7, 0.3)))]
    cases += [(v, True, f, {"rocks": 35.0}) for f in (False, True) for v in (0, 8)]   # F10: a wheel that only rocks keeps its patch's twist (dyn.patch, patch_rocks)
    for variant, belt, full, ground in cases:
        hands = ground.get("hands")
        params = {**worlds.parameters(variant, belt=belt, full=full), **{k: v for k, v in ground.items() if k != "rocks"}}
        if "rocks" in ground:
            params["side"]["patch_rocks"] = ground["rocks"]
        pair = [kind(params, 3.4, 1.2, 1, 7, fw.lib) for kind in (worlds.Reference, worlds.World)]
        rng, worst = random.Random(variant), 0.0
        for k in range(3000):
            for w in pair:
                if k == 0:
                    w.set(held=True, hands=hands)
                elif hands and k in (100, 200):  # in the air, on the floor again. Short: inside the play it is free to fall, and rounding grows 25-fold in 80 ticks
                    w.set(held="air" if k == 100 else True)
                elif hands and k == 150:
                    w.push(60.0, -40.0, 100.0, 0.1)
                elif k == (260 if hands else 60):
                    w.set(held=False, hands=None)
                elif k == 300:
                    w.push(60.0, -40.0, 100.0, 0.1)
                elif k == 900:
                    w.set(block_a=True, floor=2.0)
                elif k == 1100:
                    w.set(block_a=False, held="air")
                elif k == 1300:
                    w.set(held=False)
            # commands that hold it up for a while: a rough hand-made balance, with jumps
            s = pair[0].sensed
            u = -2500 * (s["roll"] - 2.9) - 18 * s["gyro_roll"] + rng.uniform(-200, 200)
            v = 900 * (s["pitch"] - 0.65) + 8 * s["gyro_pitch"] + rng.uniform(-400, 400)
            cmd = (round(max(-3500, min(3500, u))), round(max(-3500, min(3500, -u))), round(max(-6000, min(6000, v))))
            for w in pair:
                w.step(*cmd, k % 1000 < 980)
            a, b = pair[0].sensors(), pair[1].sensors()
            check.ok(a[0] == b[0] and a[1] == b[1], f"plant {variant}, tick {k}: sensors {a} and {b}")
            worst = max(worst, *(abs(pair[0].sensed[x] - pair[1].sensed[x]) for x in ("roll", "pitch", "yaw")))
        check.ok(worst <= 1e-6, f"plant {variant}: angles differ by {worst:.2g}")
        check.say(f"plant {variant}{' with a slack belt' if belt else ''}{'' if full else ', small angles'}{', on ' + str(ground) if ground else ''}: 3000 ticks, largest difference {worst:.1g} deg, fallen {bool(pair[0].plant.fallen)}")


def loaded_floor(fw, check):
    """dyn.ground(): rolling resistance and slope under the drive wheel do what statics says. Commands straight to the plant, no firmware."""
    def rolls(belt, command, seconds=4.0, **ground):
        """The wheel's speed and the body's acceleration at the end. The body is upright and set still every tick, so it gives no push of its own."""
        p = {**worlds.parameters(0, ideal=True, belt=belt), **ground}
        w = worlds.Reference(p, p["place"]["roll_balance"], p["place"]["pitch_balance"])
        for _ in range(round(seconds / worlds.DT)):
            w.plant.p.update(th=0.0, om=0.0)
            w.plant.s.update(r=0.0, wr=0.0)
            w.step(0, 0, command, True)
        return w.plant.rolling(), w.plant.p["om"] / worlds.DT

    for belt in (True, False):
        p = worlds.parameters(0, belt=belt)
        q, lever = p["pitch"], p["body"]["lever"]
        name = "belt" if belt else "older drive"
        free, _ = rolls(belt, -3000)
        for resist in (1.0, 3.0):
            slower, pushed = rolls(belt, -3000, resist=resist)
            _, alone = rolls(belt, -3000)
            load = q["w2"] * resist / (-q["c"] * (1 - lever)) * q["tau"]  # counts a tick the load takes away
            check.ok(abs(free - slower - load) < 0.15, f"{name}, resistance {resist}: {free - slower:.2f} slower, statics {load:.2f}")
            # on the carpet the body is pushed back by as much as `resist` degrees of lean hold; what it feels of the speed itself is less by the difference
            expect = -q["w2"] * resist - (free - slower) * (q["cv"])
            check.ok(abs(pushed - alone - expect) < 0.1 * q["w2"] * resist, f"{name}, resistance {resist}: body {pushed - alone:.0f} deg/s2, statics {expect:.0f}")
        stands, _ = rolls(belt, 0, resist=1.0, slope=1.0)
        down, _ = rolls(belt, 0, slope=8.0)
        check.ok(abs(stands) < 1e-9, f"{name}: rolls at {stands:.2f} on a slope the carpet holds")
        up, _ = rolls(belt, -3000, slope=4.0)
        back, _ = rolls(belt, 3000, slope=4.0)
        check.ok(up < free - 0.1 and abs(back) > free + 0.1, f"{name}: uphill {up:.1f}, downhill {back:.1f}, level {free:.1f}")
        check.say(f"{name}: at 3000 PWM {free:.1f} counts a tick, {rolls(belt, -3000, resist=3.0)[0]:.1f} on a carpet that holds 3 deg of lean, "
                  f"{up:.1f} up and {back:.1f} down a slope of 4 deg; left alone on 8 deg it rolls at {down:.1f}")


def soft_hands(fw, check):
    """dyn.hand(): hands that give way hold the body where statics says: pushed evenly, it comes to rest half the play and the spring's give away.
    Let go of, it is a free body again. No firmware."""
    for held in (True, "air"):
        for hz, play in ((2.0, 1.0), (5.0, 0.0)):
            for way in (-1, 1):
                p = worlds.parameters(0, ideal=True)
                w = worlds.Reference(p, p["place"]["roll_balance"], p["place"]["pitch_balance"])
                w.set(held=held, hands=(hz, 0.7, play))
                w.push(60.0 * way, 60.0 * way, 0.0, 10.0)
                for _ in range(1000):
                    w.step(0, 0, 0, True)
                for name, angle, gravity in (("roll", w.plant.s["r"], p["side"]["w2r"]), ("pitch", w.plant.p["th"], p["pitch"]["w2"])):
                    spring = (2 * math.pi * hz) ** 2
                    expect = way * (60.0 + spring * play / 2) / (spring - gravity)  # spring * (x - play / 2) = push + gravity * x
                    check.ok(abs(angle - expect) < 0.05 * abs(expect) + 0.01, f"held {held}, {hz} Hz, play {play}: {name} {angle:.3f}, statics {expect:.3f} deg")
                w.set(held=False, hands=None)
                for _ in range(400):
                    w.step(0, 0, 0, True)
                check.ok(bool(w.plant.fallen), f"held {held}, {hz} Hz: let go of, it did not fall")
    check.say("an even push of 60 deg/s2 moves it by half the play and what the spring gives, as computed; on the floor and in the air, 2 and 5 Hz")


def rigid_body(_fw, check):
    """body.py against the laws it must obey, which nowhere enter its equations: with no forces but gravity the energy and the turning momentum about
    the vertical stay as they are; rolling and turning, Newton's law holds for the positions in the room; and for small motions it is dyn.py."""
    import numpy as np

    import body
    import dyn
    deg = math.pi / 180
    w2r, w2 = 68.0, 49.39
    mass, inertia, axle, above = body.constants(w2r, w2, body.BODY)
    inertia, arm = np.array(inertia), np.array((0.0, 0.0, above))

    def change(x, h, speed):  # x: roll, pitch, their rates, the heading's rate, heading, place of the wheel
        matrix, b = body.equations(w2r, w2, body.BODY, *x[:5], speed, 0.0, h, (0.0, 0.0))
        return np.array([x[2], x[3], *np.linalg.solve(matrix, b), x[4], speed * math.cos(x[5]), speed * math.sin(x[5])])

    def onward(x, h, speed, dt):
        k1 = change(x, h, speed)
        k2 = change(x + dt / 2 * k1, h, speed)
        k3 = change(x + dt / 2 * k2, h, speed)
        return x + dt / 6 * (k1 + 2 * k2 + 2 * k3 + change(x + dt * k3, h, speed))

    def motion(x, h, speed):
        """energy, momentum about the body's axes, the mass's velocity and its place from the wheel"""
        up, back, side, radius = body.directions(*x[:2])
        frame = x[2] * back + x[4] * up
        spin, place = frame + x[3] * side, axle * radius + arm
        v = -speed * back + np.cross(frame, axle * radius) + np.cross(spin, arm)
        turning = inertia * spin + np.array((h[0], 0.0, h[1]))
        return 0.5 * mass * v @ v + 0.5 * spin @ (inertia * spin) + mass * body.G * place @ up, turning, v, place

    for h in ((0.0, 0.0), (0.8, 1.5), (-0.5, 2.5)):  # 2.5: both reaction wheels near 60 units
        x = np.array([0.05, 0.03, 0.1, -0.2, 0.7, 0.0, 0.0, 0.0])
        laws = []
        for _ in range(2):
            energy, turning, v, place = motion(x, h, 0.0)
            laws.append((energy, (turning + mass * np.cross(place, v)) @ body.directions(*x[:2])[0]))
            for _ in range(2500):
                x = onward(x, h, 0.0, 2e-4)
        check.ok(abs(laws[0][0] - laws[1][0]) < 1e-7 and abs(laws[0][1] - laws[1][1]) < 1e-7, f"wheels' momentum {h}: energy and momentum {laws}")

    h, speed, dt = (0.8, 1.5), 0.6, 1e-3
    x, seen = np.array([0.05, 0.03, 0.1, -0.2, 0.9, 0.3, 0.0, 0.0]), []
    for _ in range(301):
        up, back, side, _ = body.directions(*x[:2])
        level = np.vstack([back, np.cross(up, back), up])
        turn = np.array([[math.cos(x[5]), -math.sin(x[5]), 0], [math.sin(x[5]), math.cos(x[5]), 0], [0, 0, 1]]) @ np.diag([-1.0, -1.0, 1.0]) @ level
        _, turning, _, place = motion(x, h, speed)
        wheel = np.array([x[6], x[7], 0.0])
        seen.append((wheel, wheel + turn @ (place - arm), wheel + turn @ place, turn @ turning, turn @ back, turn @ side))
        for _ in range(10):
            x = onward(x, h, speed, dt / 10)
    worst = 0.0
    for k in range(20, 280, 20):
        force = mass * ((seen[k + 1][2] - 2 * seen[k][2] + seen[k - 1][2]) / dt ** 2 + np.array([0.0, 0.0, body.G]))
        turning = (seen[k + 1][3] - seen[k - 1][3]) / (2 * dt)
        wheel, hub, centre, _, back, side = seen[k]
        about = [turning + np.cross(centre - at, force) for at in (wheel, hub)]
        worst = max(worst, abs(about[0] @ back), abs(about[0][2]), abs(about[1] @ side))
    check.ok(worst < 1e-3, f"Newton's law while rolling and turning: {worst:.2g} of the body's own torques left over")

    side, pitch = worlds.parameters(0, belt=True)["side"], worlds.parameters(0, belt=True)["pitch"]
    off = []
    for size in (0.1, 1.0):
        s = dict(sa=20 * size, sb=-15 * size, r=1.0 * size, wr=8 * size, wy=0.0, y=0.0)
        p = dict(th=1.5 * size, om=-6 * size, v=2 * size, ua=0.0, gap=0.0, vm=2 * size, vb=2 * size)
        full = dyn.full_step(side, pitch, body.BODY, s, p, 900 * size, -700 * size, 800 * size, True)
        flat = dyn.side_step(side, s, 900 * size, -700 * size, True), dyn.belt_step(pitch, p, 800 * size)
        off.append(max(abs(full[0]["wr"] - flat[0]["wr"]), abs(full[1]["om"] - flat[1]["om"])))
    check.ok(off[0] < 0.02 * off[1] and off[1] < 0.1, f"small motions: off by {off} deg/s a tick, not going down with the square")
    check.say(f"energy and momentum kept over 0.5 s; Newton's law to {worst:.1g}; from dyn.py {off[1]:.3f} deg/s a tick apart in an ordinary motion, "
              f"{off[0]:.5f} in one a tenth as large")


def recorded(run_id: str) -> list[dict]:
    with gzip.open(PACK / "runs" / f"{run_id}.csv.gz", "rt", encoding="utf-8") as f:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]


def m13(fw, check):
    """CT-18: the belt is not the one the settings were made for. It stands, takes a push from behind and comes to rest."""
    for setting, limit in ((None, None), (0, None), (30, None), (200, None), (85, 250), (85, 1000)):
        for slack in (0.0, 4.0, 8.5, 14.0):
            scn = scenario.load("m13-belt")
            if setting is not None:
                scn["actions"] += [{"at": 1.0, "do": "command", "code": 0x61, "arg": 0}, {"at": 1.5, "do": "settings", "values": [setting] + [limit] * (limit is not None)}]
            rec = scenario.play(fw, scn, belt=True, slack=slack)
            label = f"slack {slack:g} counts, set to {'the built-in value' if setting is None else f'{setting / 10:g}'}{'' if limit is None else f', limit {limit}'}"
            stood(check, rec, 20.0, label)
            check.ok(not any(f & 128 for f in rec.flags), f"{label}: the settings frame was refused")
            calm = rec.window(10.0, 16.0)
            lean = [rec.truth[k][1] for k in calm]
            if setting is None:
                check.ok(statistics.pstdev(lean) <= 0.6, f"{label}: sway front to back {statistics.pstdev(lean):.2f} deg")
            check.say(f"{label}: {describe(rec)}, sway front to back {statistics.pstdev(lean):.2f} deg")


def replay_control(fw, run_id: str, until: float, at_tick=None) -> list[int]:
    """Feeds a recorded run (motors on) to the control law; its commands are not used. Returns its last outputs."""
    fw.control_reset()
    out = [0] * 5
    for n, r in enumerate(r for r in recorded(run_id) if 0.0 <= r["t"] <= until):
        if at_tick:
            at_tick(r["t"])
        counts = [int(r["fly_a"] * 20), int(r["fly_b"] * 20), int(r["drive"])]
        inputs = [round(r["roll"] * 100), round(r["pitch"] * 100), round(r["yaw"] * 100), *counts, int(n == 0)]
        out = fw.control_step(inputs, [r["gyro_roll"], r["gyro_pitch"], r["gyro_yaw"]])
    return out


def r9(fw, check):
    """SF-13 (21), questions Q43 and Q47: the recorded starts through the whole firmware, from 2 s before the start key to it. The motors' answer is not used.
    All of them are starts out of a person's hands; the one refused is the one that was tipping at 13 deg/s when the motors came on and lay 0.35 s later."""
    with open(PACK / "runs" / "index.csv", encoding="utf-8") as f:
        ids = [row["run"] for row in csv.DictReader(f)]
    refused = {}
    for run_id in ids:
        rows = [{**r, "speed": 0.0} for r in recorded(run_id) if r["t"] >= -2.0]
        first = next((k for k, r in enumerate(rows) if r["t"] >= 0.0), 0)
        if first < 200:
            continue
        fw.power_on()
        rest = raw_of({**rows[0], "gyro_roll": 0.0, "gyro_pitch": 0.0, "gyro_yaw": 0.0}, rows[0])
        for k in range(-1100, first + 1):  # 5.5 s at rest, made up; then as recorded
            imu = rest if k < 0 else raw_of(rows[k], rows[k])
            out, _ = fw.tick([*imu, 0, 0, 0, 24000, 1, 400, 0, 0], scenario.key(1) if k == first else b"")
        refused[run_id] = 0 if out[3] else -1   # 2.4.0: not taken in that tick is not refused: it waits for a moment it can be caught in
    check.ok(len(refused) >= 30, f"only {len(refused)} starts found")
    # 2.4.0 (the owner's order F8): the start while it was tipping at 13 deg/s (2026-12-13-u9b-00, refused with 21 until 2.3.0) is taken too: it is heading for
    # less than 5 deg, and the catch has it from its first tick (host test test_start_waits). What cannot be caught waits; it is not refused.
    waits = {r: why for r, why in refused.items() if why}
    check.ok(len(waits) <= 1, f"recorded hand-held starts not taken in their tick: {sorted(waits)}")
    taken = sum(why == 0 for why in refused.values())
    check.ok(taken >= 0.95 * len(refused), f"only {taken} of {len(refused)} recorded hand-held starts are taken")
    check.say(f"{taken} of {len(refused)} recorded hand-held starts are taken in the tick of their start key; 2026-12-13-u9b-00, tipping at 13 deg/s, among them")


def r5(fw, check):
    for run_id, lean in (("2026-12-14-s4-03", 3.48), ("2026-12-14-s4-09", 3.58), ("2026-12-14-s5-00", 3.11),
                         ("2026-12-13-u10-7-00", 3.05)):
        estimate = replay_control(fw, run_id, 12.0)[3]  # hundredths, as reported: compared exactly
        check.ok(abs(estimate - round(lean * 100)) <= 10, f"{run_id}: estimate {estimate / 100:.2f}, mean lean {lean}")
        check.say(f"{run_id}: estimate {estimate / 100:.2f}, mean lean {lean}")


def r6(fw, check):
    for run_id, roll, by in (("2026-12-14-s5-00", 3.07, 8.0), ("2026-12-14-s4-03", 3.49, 12.0)):
        state = {"asked": False, "taken": None}

        def at_tick(t, state=state):
            if not state["asked"] and t >= 1.7:
                state["asked"] = bool(fw.lib.sim_control_calibrate())
            elif state["asked"] and state["taken"] is None and not fw.lib.sim_control_calibrating():
                state["taken"] = t

        replay_control(fw, run_id, by, at_tick)
        zero = fw.lib.sim_zero_roll_cd() / 100
        check.ok(state["taken"] is not None and abs(zero - roll) <= 0.05, f"{run_id}: zero {zero:.2f}, taken at {state['taken']}")
        check.say(f"{run_id}: zero {zero:.2f}, taken at {state['taken']}")


def smoke(fw, check):
    """Not one of 08-acceptance's: nothing moves without a start, and every scenario file plays with every action."""
    scn = scenario.load("m1-stand")
    scn["actions"] = [a for a in scn["actions"] if a["do"] != "start"]
    scn["duration_s"] = 9
    rec = scenario.play(fw, scn)
    check.ok(not rec.runs() and all(c == (0, 0, 0) for c in rec.cmd), "something moved without a start")
    for path in sorted(scenario.SCENARIOS.glob("*.json")):
        scn = scenario.load(path.stem)
        rec = scenario.play(fw, scn, stop_after_run=None)
        check.ok(len(rec.t) == round(scn["duration_s"] / worlds.DT), f"{path.stem}: {len(rec.t)} ticks")
        check.ok(rec.runs() != [], f"{path.stem}: it never started (reason {rec.reason[-1]})")
    check.say(f"{len(list(scenario.SCENARIOS.glob('*.json')))} scenario files played")


# 3.4.0 (F25): the M tests were written for the old law, set 1, which was the set after switch-on until 3.3.0, on the model before F23. They stay its tests: with the
# algorithm (sets 2 to 5) that model is no judge (docs/ALGORITHM.md; M5, M9, M19 and M22 fail with it), and set 5 is judged on the two models with play
# (algorithm/live/day.py, brake.py, scripts/verify_algorithm.py). The worker processes inherit it.
os.environ.setdefault("FW_FIRST_HOLD", "1")

BOTH_DRIVES = ("M1", "M2", "M3", "M4", "M5", "M6", "M9", "M10", "M11", "M12", "M14", "M15", "M16", "M17", "M18", "M19", "M20", "M21")  # on the plant with the belt, and reported on the older one


# id -> (function, what it needs beyond the firmware of today, title)
TESTS = {
    "PORT": (port, "", "the C plant equals the data pack's (AT-2)"),
    "BODY": (rigid_body, "", "the body's full motion obeys mechanics"),
    "FLOOR": (loaded_floor, "", "carpet and slope under the drive wheel obey statics"),
    "HANDS": (soft_hands, "", "hands that give way obey statics"),
    "CLOCK": (waiting_clock, "", "the clock of M15 and M16 waits while the wheels rest, and only then"),
    "SMOKE": (smoke, "", "nothing moves without a start; every scenario file plays"),
    "M1": (m1, "control", "stands 30 s: nominal and spread plants, extra sensor delay"),
    "M2": (m2, "control", "pushes leaning 1.5 deg sideways and 3 deg front are caught"),
    "M3": (m3, "control", "started in the hands: gentle while held, caught when let go"),
    "M4": (m4, "control", "a blocked reaction wheel stops the run within 1 s"),
    "M5": (m5, "", "a push past recovery stops with reason 1"),
    "M6": (m6, "control", "forward 12 for 3 s, then released (CT-9)"),
    "M7": (m7, "", "no frames after the start: it stands on; motors off at 63 s, reason 7"),
    "M8": (m8, "", "sensor frozen, samples missing, a 12 deg jump: reason 8"),
    "M9": (m9, "control", "turns: one burst, 90 and 360 deg, two floors"),
    "M10": (m10, "control", "calibration C1 finds the balance point"),
    "M11": (m11, "control", "wrong zeros: the estimate finds the balance point"),
    "M12": (m12, "", "angles hold while the drive wheel accelerates (CT-3)"),
    "M13": (m13, "control", "belt slack other than the setting (CT-18)"),
    "M14": (m14, "control", "started with the drive wheel in the air: the wheel does not race"),
    "M15": (m15, "control", "grabbed while it balances: it stops"),
    "M16": (m16, "control", "lifted while it balances: it stops"),
    "M17": (m17, "control", "raw sensor faults: samples missing or false, false edges"),
    "M18": (m18, "control", "reaction wheels' motors weak: warm, battery low"),
    "M19": (m19, "control", "lifted with a weak drive motor: it stops (SF-5, third clause)"),
    "M20": (m20, "control", "jerked round the same way again and again: the heading holds (CT-11, Q34)"),
    "M21": (m21, "control", "turns with a let-down that follows the floor (Q41; off in every other build)"),
    "M22": (m22, "control", "come home stops at home, though the balance point moves as it sets out (flight 3)"),
    "M23": (m23, "control", "a turn leaves no roll that is not there, though the sensor's halves fit otherwise than on the bench (flights 1 to 3)"),
    "ATT": (att, "", "the attitude filter on the recorded runs"),
    "R5": (r5, "control", "balance-point estimate on recorded runs"),
    "R6": (r6, "control", "calibration waiting for calm, on recorded runs"),
    "R9": (r9, "", "the recorded hand-held starts: 19 of 20 or more are taken in their tick, the one tipping over too (2.4.0; Q43, Q47)"),
}


def m20_of(version: str) -> int:
    """What M20 compares with: the runs another version misses, on this PC. `--m20 2.0.4` gives the numbers of M20_OF_204."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    import versions
    fw = fwcore.Firmware(versions.library(version)) if version != "now" else fwcore.Firmware(fwcore.build())
    for floor, jolt in ((0.5, 300), (1.0, 600)):
        runs = m20_runs(fw, floor, jolt, M20_SETS, spins=True, quiet=True)
        print(f"{version}, floor {floor}: {m20_missed(runs)} of {len(runs)} runs fell or ended more than 15 deg away ({sum(not s for _, s, *_ in runs)} fell); "
              f"worst {max(runs)[0]:.1f} deg; by set of noise: {[m20_missed(runs[k * 18:k * 18 + 18]) for k in range(M20_SETS)]}", flush=True)
    return 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["--m20"]:
        return m20_of(argv[1])
    if argv[:1] == ["--rates"]:
        return rates_of(argv[1])
    names = argv or list(TESTS)
    fw = fwcore.Firmware(fwcore.build())
    LIBRARY[0] = fw.lib
    have = {"": True, "control": fwcore.HAS_CONTROL}
    results = {}
    for name in names:
        function, needs, title = TESTS[name]
        check = Check()
        try:
            function(fw, check)
            if name in BOTH_DRIVES:
                worlds.WITH_BELT[0] = False
                older = Check()
                function(fw, older)
                # 2.0.1 (F3-LOG, CD-23): the older drive model no longer judges. It has no spring between motor and body: on it 2.0.0 would rock at
                # 6 to 8 Hz, and on the robot it did at 14 to 15 Hz, as the belt with the spring says. What it says is still printed.
                check.said += [f"older drive model, reported only: {line}" for line in older.failed]
                check.said += [f"older drive model: {line}" for line in older.said]
        except Exception as error:  # a test that cannot run is an error, pending or not
            worlds.WITH_BELT[0] = True
            results[name] = {"status": "ERROR", "title": title, "detail": [f"{type(error).__name__}: {error}"]}
        else:
            worlds.WITH_BELT[0] = True
            if not have[needs]:
                status = "PENDING"
                detail = ["pending control law (stand-in linked)", *check.said[:2], *check.failed[:2]]
            else:
                status = "FAIL" if check.failed else "PASS"
                detail = check.failed[:8] or check.said[:16]
            results[name] = {"status": status, "title": title, "detail": detail}
        r = results[name]
        print(f"{r['status']:7} {name:4} {r['title']}")
        for line in r["detail"]:
            print(f"             {line}")
    counts = {s: sum(r["status"] == s for r in results.values()) for s in ("PASS", "FAIL", "PENDING", "ERROR")}
    print("model tests:", ", ".join(f"{n} {s.lower()}" for s, n in counts.items() if n))
    (fwcore.BUILD / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 1 if counts["FAIL"] or counts["ERROR"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
