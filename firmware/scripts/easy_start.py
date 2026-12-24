# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The easy start (F6): from "upright in his hands" to "standing by itself", with hands that hold as the owner held on 2026-12-23 (his_hands.py). No robot.

    python firmware/scripts/easy_start.py              # 400 holds, this firmware and 2.1.1, and the catch from every angle; writes docs/firmware/figures/easy-start.json (8 min)
    python firmware/scripts/easy_start.py --quick      # 80 holds, this firmware only; writes nothing (CI)
    python firmware/scripts/easy_start.py --alone      # 400 holds and the catch, this firmware only; writes nothing
    python firmware/scripts/easy_start.py --way 1      # this firmware built without its held start: the wide window alone (reported in F6-LOG, part B)

The owner's goal is 9 holds of 10 started within 3 s and standing. 2.2.0 does not reach it (F6-LOG, part B, says why), so the exit status guards what it
does reach: 1 if fewer than MUST of the holds are started within 3 s and stand, if more than FALLS of them fall, or (not --quick) if a robot let go
3 degrees off sideways, or 4 front to back, in a vice is not caught 9 times of 10.

A hold: the robot is in his hands from 1 s on, upright from 5.5 s on (the firmware starts nothing in its first 5 s). The app reads five status lines a second and
sends the start once both angles were inside its window in so many lines in a row (APP); the firmware checks for itself (SF-13). A start it refuses is a start
that failed: the app disarms. The hands open some time after the start frame: "on the tone" 0.3 to 0.7 s (the app says "let go" once a wheel turns, he needs
a moment), "late" 0.7 to 1.5 s, "whenever" 1.5 to 3 s, a third of the holds each.
    started   the firmware took the start; how long after 5.5 s
    stands    8 s after the hands opened the motors are still on and it never leaned more than 30 degrees
    ended     by the firmware, with its reason, in the hands or after them; fell: it leaned more than 30 degrees with the motors on, or SF-1 ended the run
    wheels    the fastest reaction wheel from the start on, and how long after the hands opened the last wheel came below 20

The catch: no hands, but a vice. The robot is started in it, so far off its balance point, and let go half a second later.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import re
import shutil
import sys
import time
from pathlib import Path

import his_hands
import monte_carlo
import numpy as np
import versions
from monte_carlo import FW, fwcore, scenario

OUT = FW.parent / "docs" / "firmware" / "figures" / "easy-start.json"
UP, TRIES, AGAIN, AFTER = 5.5, 1, 1.0, 8.0            # s: upright from; starts the app tries (a refusal disarms it); how long after a refusal; how long it must stand
WITHIN, NINE_OF_TEN = 3.0, 0.9                         # the owner's goal
MUST, MUST_QUICK, FALLS = 0.66, 0.58, 0.13             # the guard: what 2.2.0 reaches, less the scatter of another PC's arithmetic
CATCH_MUST = {"3 sideways, 0 front to back": 0.9, "0 sideways, 4 front to back": 0.9}
LINE = 40                                              # ticks from one status line to the next
APP = {"this firmware": (12.0, 12.0, 1), "2.1.1": (2.0, 2.0, 5), "2.1.1, as he started it": (1.0, 1.0, 8)}   # deg sideways, deg front to back, status lines in a row inside
LATE = {"on the tone": (0.3, 0.7), "late": (0.7, 1.5), "whenever": (1.5, 3.0)}
CATCH = [(0.0, 0.0), (0.5, 0.5), (1.0, 1.0)] + [(r, 0.0) for r in (2, 3, 4, 5, 6, 8)] + [(0.0, q) for q in (3, 4, 5, 6, 8)] + [(4, 5), (5, 6)]
RUNNING = 2                                            # the mode in the status frame F2
FELL = 30.0
IN_VICE = 0.5                                          # s from the start to the release in the catch


def prepare(library: str) -> None:
    his_hands.prepare(library)


def app_start(seen: np.ndarray, zeros: np.ndarray, number: int, rule: tuple[float, float, int], not_before: float) -> float | None:
    """When the app sends the start: the first status line after `not_before` that ends `rule[2]` lines in a row inside its window."""
    lines = np.arange(number * 7 % LINE, len(seen), LINE)
    inside = (np.abs(seen[lines, 0] - zeros[lines, 0]) <= rule[0]) & (np.abs(seen[lines, 1] - zeros[lines, 1]) <= rule[1])
    run = 0
    for i, ok in enumerate(inside):
        run = run + 1 if ok else 0
        if run >= int(rule[2]) and lines[i] * 0.005 >= not_before:
            return float(lines[i] * 0.005 + 0.04)   # the line's way to the PC and the frame's way back
    return None


def hold(task: tuple[int, str]) -> dict:
    number, rule = task
    fw = monte_carlo.FIRMWARE[0]
    p, _ = monte_carlo.robot(number, monte_carlo.BELT[0])
    rng = np.random.default_rng(940000 + number)
    first, hands = his_hands.hold(rng, p, 1.0, UP + 22.0)
    kind = list(LATE)[number % len(LATE)]
    late = float(rng.uniform(*LATE[kind]))
    waiting = scenario.play(fw, {"title": "waiting", "duration_s": UP + 12.0, "robot": {}, "actions": hands}, params=p, roll=first[0], pitch=first[1], seed=number)
    seen, zeros = np.array(waiting.estimate), np.array(waiting.zeros)
    out, at, refused = {"robot": number, "hands": kind, "late": round(late, 2)}, UP, []
    for _ in range(TRIES):
        at = app_start(seen, zeros, number, APP[rule], at)
        if at is None:
            break
        # 2.4.0: the firmware waits for a moment it can take (up to 10 s). He lets go on the tone, which comes when a wheel turns: so the hands are found
        # still on first, to see when the start is taken, and then the same hold is played with the hands opening `late` after that.
        asked = at
        rec = scenario.play(fw, {"title": "asked", "duration_s": asked + 10.5, "robot": {}, "actions": [*hands, {"at": asked, "do": "start"}]}, params=p, roll=first[0], pitch=first[1], seed=number)
        runs = rec.runs()
        if runs and -0.05 < runs[0][0] - asked < 10.2:
            at = float(runs[0][0])
            actions = [*his_hands.cut(hands, at + late), {"at": asked, "do": "start"}]
            rec = scenario.play(fw, {"title": "start", "duration_s": at + late + AFTER, "robot": {}, "actions": actions}, params=p, roll=first[0], pitch=first[1], seed=number)
            runs = rec.runs()
            if runs and abs(runs[0][0] - at) < 0.05:
                break
        k = min(round(at / 0.005) + 4, len(rec.reason) - 1)
        refused.append(int(rec.reason[k]))
        at += AGAIN
    else:
        at = None
    out["refused"] = refused
    if at is None:
        return {**out, "started": None}
    k, end = min(round(at / 0.005), len(seen) - 1), runs[0][1]
    truth, wheels = np.array(rec.truth), np.array(rec.wheels)
    on = slice(k, len(truth) if end is None else max(k + 1, round(end / 0.005)))
    lean = np.abs(truth[on, :2] - (p["place"]["roll_balance"], p["place"]["pitch_balance"])).max()
    fly = np.abs(wheels[on, :2]).max(1)
    free = round((at + late) / 0.005) - k
    fast = np.flatnonzero(fly[free:] >= 20) if end is None else []
    return {**out, "started": round(at - UP, 2), "off": [round(float(seen[k, a] - zeros[k, a]), 2) for a in (0, 1)],
            "stands": end is None and lean < FELL, "fell": bool(lean >= FELL or (end is not None and runs[0][2] == 1)),
            "reason": 0 if end is None else int(runs[0][2]), "in_hand": end is not None and end <= at + late, "ended_after": None if end is None else round(end - at, 2),
            "wheel": int(fly.max()), "wheel_in_hand": int(fly[:max(1, free)].max()), "slow_after": round(float((fast[-1] + 1) * 0.005), 2) if len(fast) else 0.0}


def catch(task: tuple[int, float, float]) -> dict:
    """Held as in a vice, so far off its balance point, and let go IN_VICE after the start."""
    number, roll, pitch = task
    fw = monte_carlo.FIRMWARE[0]
    p, _ = monte_carlo.robot(number, monte_carlo.BELT[0])
    way = (1 if number % 2 else -1, 1 if number // 2 % 2 else -1)
    balance = (p["place"]["roll_balance"], p["place"]["pitch_balance"])
    actions = [{"at": 6.0 - IN_VICE, "do": "start"}, {"at": 6.0, "do": "hold", "value": False}]
    rec = scenario.play(fw, {"title": "catch", "duration_s": 6.0 + AFTER, "robot": {}, "actions": actions}, params=p, roll=balance[0] + way[0] * roll, pitch=balance[1] + way[1] * pitch, seed=number)
    runs = rec.runs()
    if not runs or abs(runs[0][0] - (6.0 - IN_VICE)) > 0.05:
        return {"off": [roll, pitch], "taken": False, "reason": int(rec.reason[min(round((6.0 - IN_VICE) / 0.005) + 4, len(rec.reason) - 1)])}
    end = runs[0][1]
    if end is not None and round(end / 0.005) <= 1200 + 1:   # it ended in the vice
        return {"off": [roll, pitch], "taken": True, "stands": False, "reason": int(runs[0][2])}
    truth, wheels = np.array(rec.truth), np.array(rec.wheels)
    on = slice(1200, len(truth) if end is None else round(end / 0.005))
    lean = np.abs(truth[on, :2] - balance)
    fly = np.abs(wheels[on, :2]).max(1)
    fast = np.flatnonzero(fly >= 20) if end is None else []
    lines = np.arange(1200 + number * 7 % LINE, on.stop, LINE)
    seen = np.abs(np.array(rec.estimate)[lines] - np.array(rec.zeros)[lines]).max(1) if len(lines) else np.zeros(1)
    runs_at = next((k for k in range(round((6.0 - IN_VICE) / 0.005), on.stop) if len(rec.frames[k]) > 6 and rec.frames[k][2] == 0xF2 and rec.frames[k][6] == RUNNING), None)
    return {"off": [roll, pitch], "taken": True, "stands": end is None and float(lean.max()) < FELL, "reason": 0 if end is None else int(runs[0][2]), "wheel": int(fly.max()),
            "drive": int(np.abs(wheels[on, 2]).max()), "lean": round(float(lean.max()), 1), "lean_seen": round(float(seen.max()), 1),
            "slow_after": round(float((fast[-1] + 1) * 0.005), 2) if len(fast) else 0.0,
            "runs_after": None if runs_at is None else round(runs_at * 0.005 - 6.0 - 0.05, 2)}   # F2 tells a new mode 50 ms later


def holds_table(rows: list[dict]) -> dict:
    started = [r for r in rows if r["started"] is not None]
    good = [r for r in started if r["stands"]]
    out = {"holds": len(rows), "started": len(started), "started_within_3_s": sum(r["started"] <= WITHIN for r in started),
           "started_within_3_s_and_stands": sum(r["started"] <= WITHIN and r["stands"] for r in started), "stands": len(good), "fell": sum(r["fell"] for r in started),
           "ended_in_the_hand": sum(r["in_hand"] for r in started), "ended_after_it": sum((not r["stands"]) and not r["in_hand"] and not r["fell"] for r in started),
           "reasons": {str(k): sum(r["reason"] == k for r in started) for k in sorted({r["reason"] for r in started if r["reason"]})},
           "refused": {str(k): sum(k in r["refused"] for r in rows) for k in sorted({k for r in rows for k in r["refused"]})}}
    if started:
        out["seconds_to_start"] = [round(float(np.percentile([r["started"] for r in started], q)), 2) for q in (50, 90, 100)]
    if good:
        out["wheel"] = [round(float(np.percentile([r["wheel"] for r in good], q))) for q in (50, 95, 100)]
        out["wheel_in_hand"] = [round(float(np.percentile([r["wheel_in_hand"] for r in started], q))) for q in (50, 95, 100)]
        out["wheels_slow_after_s"] = [round(float(np.percentile([r["slow_after"] for r in good], q)), 1) for q in (50, 95, 100)]
    return out


def without_held_start() -> Path:
    """This firmware, built with HELD_MOST_TICKS 0: the start is taken as widely, and nothing waits for the hands (way 1)."""
    at = versions.BUILD / "way-1"
    for part in ("core", "boot", "board", "hal", "tests/model"):
        shutil.copytree(FW / part, at / "firmware" / part, dirs_exist_ok=True)
    defs = at / "firmware" / "core" / "fw_defs.h"
    text, n = re.subn(r"(#define HELD_MOST_TICKS\s+)\d+", r"\g<1>0", defs.read_text(encoding="utf-8"))
    assert n == 1
    defs.write_text(text, encoding="utf-8", newline="\n")
    (at / "commit.txt").write_text(versions.git("rev-parse", "HEAD").decode().strip())
    versions.VERSIONS["way-1"] = ("HEAD", "", None)
    return versions.library("way-1")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--way", type=int, choices=(1, 2), default=2)
    parser.add_argument("--alone", action="store_true", help="this firmware only, nothing written")
    args = parser.parse_args(argv)
    began, bad = time.time(), []
    robots = [82000 + n for n in range(80 if args.quick else 400)]
    report = {"holds_each": len(robots), "upright_from_s": UP, "app": {k: {"sideways_deg": v[0], "front_to_back_deg": v[1], "lines": v[2]} for k, v in APP.items()}, "late_s": LATE}
    builds = [("this firmware", str(without_held_start() if args.way == 1 else fwcore.build()), "this firmware")]
    if not args.quick and args.way == 2 and not args.alone:
        builds += [("2.1.1", str(versions.library("2.1.1")), "2.1.1"), ("2.1.1, as he started it", str(versions.library("2.1.1")), "2.1.1, as he started it")]
    for name, library, rule in builds:
        with multiprocessing.Pool(initializer=prepare, initargs=(library,)) as pool:
            rows = pool.map(hold, [(n, rule) for n in robots], chunksize=4)
            caught = pool.map(catch, [(n, r, q) for r, q in CATCH for n in robots[:80 if args.quick else 200]], chunksize=4) if name == "this firmware" else []
        report[name] = {"all": holds_table(rows)} | {kind: holds_table([r for r in rows if r["hands"] == kind]) for kind in LATE}
        t = report[name]["all"]
        print(f"{name}: of {t['holds']} holds {t['started']} started, {t['started_within_3_s']} within {WITHIN:.0f} s ({t.get('seconds_to_start')} s: middle, 9 of 10, longest); "
              f"stands {t['stands']}, within 3 s and stands {t['started_within_3_s_and_stands']}; fell {t['fell']}; ended in the hand {t['ended_in_the_hand']}, after it {t['ended_after_it']} {t['reasons']}; refused {t['refused']}")
        for kind in LATE:
            k = report[name][kind]
            print(f"    hands open {kind:12} {k['holds']:4}: started {k['started']:4}, stands {k['stands']:4}, fell {k['fell']}, ended in the hand {k['ended_in_the_hand']}, after it {k['ended_after_it']} {k['reasons']}; "
                  f"wheel in the hand {k.get('wheel_in_hand')}, in all {k.get('wheel')}, slow after {k.get('wheels_slow_after_s')} s")
        if name == "this firmware":
            must = MUST_QUICK if args.quick else MUST
            report["goal"] = {"asked": NINE_OF_TEN, "reached": round(t["started_within_3_s_and_stands"] / t["holds"], 3), "guard": must}
            if args.way == 2 and t["started_within_3_s_and_stands"] < must * t["holds"]:
                bad.append(f"only {t['started_within_3_s_and_stands']} of {t['holds']} holds are started within {WITHIN:.0f} s and stand; {must:.0%} is the guard")
            if args.way == 2 and t["fell"] > FALLS * t["holds"]:
                bad.append(f"{t['fell']} of {t['holds']} starts fell; {FALLS:.0%} is the guard")
            report["catch"] = {}
            for r, q in CATCH:
                some = [x for x in caught if x["off"] == [r, q]]
                stood = [x for x in some if x.get("stands")]
                row = {"robots": len(some), "taken": sum(x["taken"] for x in some), "stands": len(stood), "reasons": sorted({int(x["reason"]) for x in some if not x.get("stands")})}
                if stood:
                    row |= {"wheel": [round(float(np.percentile([x["wheel"] for x in stood], v))) for v in (50, 100)], "drive": max(x["drive"] for x in stood),
                            "lean": max(x["lean"] for x in stood), "lean_seen_by_the_app": max(x["lean_seen"] for x in stood),
                            "wheels_slow_after_s": [round(float(np.percentile([x["slow_after"] for x in stood], v)), 1) for v in (50, 95, 100)],
                            "runs_after_s": [round(float(np.percentile([x["runs_after"] for x in stood if x["runs_after"] is not None] or [-1], v)), 2) for v in (50, 95, 100)]}
                report["catch"][f"{r:g} sideways, {q:g} front to back"] = row
                print(f"    let go {r:3g} deg sideways, {q:3g} front to back: stands {len(stood):3} of {row['taken']} taken ({len(some)}) {row['reasons']}; wheel {row.get('wheel')}, drive {row.get('drive')}, "
                      f"lean {row.get('lean')} (the app sees {row.get('lean_seen_by_the_app')}), wheels slow after {row.get('wheels_slow_after_s')} s, runs after {row.get('runs_after_s')} s")
            for which, share in CATCH_MUST.items():
                row = report["catch"][which]
                if not args.quick and args.way == 2 and row["stands"] < share * row["robots"]:
                    bad.append(f"let go {which}: only {row['stands']} of {row['robots']} stand")
    report["bad"] = bad
    if not args.quick and args.way == 2 and not args.alone:
        OUT.write_text(json.dumps(report, indent=1, default=lambda o: o.item()) + "\n", encoding="utf-8", newline="\n")   # numpy's numbers
    reached = report["this firmware"]["all"]
    print("\n".join(bad) or f"With hands like his, {reached['started_within_3_s_and_stands']} of {reached['holds']} holds are started within {WITHIN:.0f} s and stand "
                            f"({reached['started_within_3_s_and_stands'] / reached['holds']:.0%}; the owner's goal is {NINE_OF_TEN:.0%}, the guard {MUST_QUICK if args.quick else MUST:.0%})")
    print(f"({time.time() - began:.0f} s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
