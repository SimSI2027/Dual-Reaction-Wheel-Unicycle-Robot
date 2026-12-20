# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""sensor_delay.py on made-up bodies, from quite free to hard, swinging, rubbing or bouncing: it must tell the delay or say that it cannot.

    python firmware/scripts/test_sensor_delay.py

The pushes have the size bench day 1 measured: 26,600 and 35,200 counts in 0.4 s at 300, the first motion 6 to 20 ms after the motor comes on. And what its recordings show beside that: the
encoder says nothing for the first 10 to 60 counts and then gives them all at once, is off by 5 counts once a turn and by a few from tick to tick; the gyro's noise is 1 to 1.5 counts; on
the floor the body moved by 20 to 60 counts only."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import sensor_delay as sd

TICK, SUB, ROWS = 0.005, 25, 120
DAY_1 = [Path(__file__).resolve().parents[2] / "docs" / "research" / "data-pack" / "delay" / f"2026-12-16-{n}.txt" for n in (1, 2)]


def pushes(rng, late_ms: float, hertz: tuple[float, float], damping: float, bounce: bool = False, noise: float = 1.5, count: int = 16, hard: float = 0.0, rub: float = 0.0,
           first: int = 0) -> str:
    """Sixteen pushes (or so many) as the bench program writes them, from the `first` of the order a up, b up, a down, b down on. The body has two ways to move, each on a spring of its own; the
    wheels turn it about both, the sensor sits askew. bounce: the support only pushes, never pulls, so the body leaves it and lands. hard: the spring gets so much stiffer where the body usually
    comes to. rub: friction, as a share of the force the spring has there."""
    dt, steps = TICK / SUB, ROWS * SUB
    t = np.arange(steps) * dt - sd.LEAD * TICK
    n = np.arange(first, first + count)
    wheel, side = n % 2, np.where(n % 4 < 2, 1, -1)
    lag, tau, rise = rng.uniform(0.006, 0.020, count), rng.uniform(0.08, 0.16, count), rng.uniform(0.002, 0.006, count)
    on = np.clip(t[:, None] - lag, 0, 0.4 - lag)                                        # first the current rises, then the wheel speeds up
    v = (1 - np.exp(-on / tau)) - rise / (tau - rise) * (np.exp(-on / tau) - np.exp(-on / rise))
    v = v * np.exp(-np.clip(t[:, None] - 0.4, 0, None) / 3)
    v = v / (v[t < 0.5].sum(0) * dt) * np.array([26600, 35200])[wheel] * side
    pull = np.stack([np.full(count, 25.0), np.where(wheel, 12.0, -12.0)]) / np.abs(v).max(0)      # degrees a second, for each count a second
    a = np.gradient(v, dt, axis=0)
    w = 2 * np.pi * np.array(hertz)[:, None]
    usual = 25.0 / np.maximum(w, 1.0) / 4                                               # degrees
    angle, rate, out = np.zeros((2, count)), np.zeros((2, count)), np.zeros((steps, 2, count))
    for i in range(steps):
        held = w * w * angle * (1 + hard * np.abs(angle) / usual) + 2 * damping * w * rate + rub * w * w * usual * np.tanh(rate)
        if bounce:
            held = np.where(angle * side * np.array([[1], [0]]) < 0, 0.0, held)
        rate = rate + (-pull * a[i] - held) * dt
        angle = angle + rate * dt
        out[i] = rate
    out = np.concatenate([np.zeros((round(late_ms / 1000 / dt), 2, count)), out])[:steps]
    at = np.arange(SUB - 1, steps, SUB)
    askew = np.linalg.qr(rng.normal(size=(3, 3)))[0][:2]
    way = np.cumsum(v, 0)[at] * dt
    lines = []
    for j in range(count):
        gyro = np.round(out[at, :, j] @ askew * 16.4 + rng.normal(0, noise, (ROWS, 3)) + (-74, 4, 14)).astype(int)
        place = way[:, j] + 5 * np.sin(2 * np.pi * way[:, j] / 4096 + rng.uniform(0, 6.28))
        place = place - place[0]
        place = place + rng.normal(0, 0.005, ROWS) * np.abs(np.diff(place, prepend=0.0))
        place = np.where(np.maximum.accumulate(np.abs(place)) < rng.uniform(10, 60), 0.0, place)     # asleep
        turned = np.diff(np.floor(place), prepend=0.0).astype(int)
        lines.append(f"READY: wheel {'AB'[wheel[j]]}, direction pin {int(side[j] > 0)}, power 300, 400 ms. Hands clear? Within 10 s: go 10")
        lines += ["T " + " ".join(map(str, (k - sd.LEAD + 1, *g, *((c, 0) if wheel[j] == 0 else (0, c)), 0))) for k, (g, c) in enumerate(zip(gyro, turned))]
        lines.append("Push over: its time was over")
    return "\r\n".join(lines) + "\r\n"


def told(text: str) -> tuple[float | None, str, list[str]]:
    """(the delay the pushes agree on, also one that is not believed; the answer; every line it says)"""
    said: list[str] = []
    sd.judge(sd.read(text), say=said.append)
    answer, ms, _ = sd.weigh([sd.one(p) for p in sd.read(text)])
    return ms, answer, said


def small_rules(check) -> None:
    """PLAN-F1, task 1: not under 2 ms; the directions. S21: eight with each wheel, both halves the same."""
    soft = (0.6, 1.5)
    for late, want in ((0.5, "NO RESULT"), (4.0, "GOOD"), (13.0, "TOO LATE")):
        text = pushes(np.random.default_rng(21), late, soft, 0.1)
        ms, answer, said = told(text)
        delay = sd.judge(sd.read(text), say=lambda _: None)
        check(answer == want and ms is not None and abs(ms - late) < 1.0 and (delay is None) == (want == "NO RESULT"), f"{late:g} ms late: {answer}, read as {ms}")
        if late == 0.5:
            check(any("own filter is 2.8 ms late" in line for line in said), "and it says why")
    def made(*delays):
        return [(w, d, 1.0, np.ones(3)) for d in delays for w in "AB"]
    for number, want in ((1.99, "NO RESULT"), (2.0, "GOOD"), (10.0, "GOOD"), (10.01, "TOO LATE")):
        check(sd.weigh(made(*[number] * 8))[0] == want, f"sixteen pushes that all read {number}: {want}")
    check("7 good pushes with wheel A, 8 with B" in sd.weigh(made(*[5.0] * 8)[1:])[2], "one too few with a wheel: how many are there, how many are needed")
    check(sd.weigh(made(*[5.0] * 8) + ["the body hardly moved"] * 17)[0] == "NO RESULT", "more than half left out: no result")
    check(sd.weigh(made(*[4.0] * 4, *[6.1] * 4))[0] == "NO RESULT" and sd.weigh(made(*[4.0] * 4, *[5.5] * 4))[0] == "GOOD", "the second half must say the same as the first")
    check(sd.weigh([(w, 4.0 if w == "A" else 6.1, 1.0, np.ones(3)) for w in "AB" * 8])[0] == "NO RESULT", "wheel A and B must say the same")

    text = pushes(np.random.default_rng(22), 4.0, soft, 0.1)
    said = told(text)[2]
    ways = [("A", 1), ("B", 1), ("A", -1), ("B", -1)] * 4
    seen = [sd.counted(p) for p in sd.read(text)]
    check(seen == ways, f"which way each wheel counted: {seen[:4]} ...")
    check(all(f"push {n}: wheel {w} counted {'up' if s > 0 else 'down'}, body kicked gyro " in said[n - 1] for n, (w, s) in enumerate(ways, 1)), "each push says so")
    both = {w: [next(line for line in said if line.startswith(f"  wheel {w} counting {s}")).split("gyro ")[1] for s in ("up", "down")] for w in "AB"}
    check(all(up[0] == down[0] and {up[2], down[2]} == {"+", "-"} for up, down in both.values()), f"the other way round it kicks the other way: {both}")
    check(sd.directions(text) == {("A", 1): {1}, ("A", 0): {-1}, ("B", 1): {1}, ("B", 0): {-1}}, "the level of the direction pin, from the line that announces the push")
    silent = "\n".join(line for line in text.splitlines() if "READY" not in line)
    check(sd.directions(silent) == {} and told(silent)[:2] == told(text)[:2], "without those lines: no directions, the same delay")
    lost = text.replace("READY: wheel A, direction pin 0", "lost", 1)
    check(sd.directions(lost) == sd.directions(text) and len(sd.scan(lost)) == 16 and sd.scan(lost)[2][0] is None, "a lost line is not made up from the one before")


# name: the two springs in hertz, damping, hard, rub, bounce
SOFT = {"free": ((0.0, 0.0), 0.0, 0.0, 0.0, False), "one way free": ((0.0, 0.3), 0.05, 0.0, 0.0, False), "very soft": ((0.5, 0.8), 0.1, 0.0, 0.0, False),
        "cushions": ((1.0, 2.0), 0.15, 0.0, 0.02, False), "cushions, much damping": ((1.5, 2.5), 0.4, 0.0, 0.0, False), "cushions, rubbing": ((1.5, 2.0), 0.15, 0.0, 0.05, False),
        "thin cushions": ((3.0, 1.0), 0.2, 0.0, 0.0, False), "cushions, lands": ((2.0, 1.0), 0.1, 0.0, 0.0, True)}
STIFF = {"getting harder": ((3.0, 2.0), 0.12, 1.0, 0.05, False), "thin and hard": ((5.0, 3.0), 0.12, 1.0, 0.05, False), "carpet": ((6.0, 8.0), 0.12, 0.5, 0.05, False),
         "floor": ((9.0, 15.0), 0.12, 1.0, 0.1, False), "floor, springy": ((9.0, 15.0), 0.1, 0.0, 0.0, False), "floor, bounces": ((11.0, 8.0), 0.1, 0.0, 0.0, True)}


def main() -> int:
    failed = 0

    def check(ok: bool, what: str) -> None:
        nonlocal failed
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {what}")

    small_rules(check)
    for path in DAY_1:
        ms, answer, said = told(path.read_text(encoding="ascii", errors="replace"))
        check(answer == "NO RESULT" and ms is None and sum("left out" in line for line in said) >= 6, f"bench day 1, {path.name}: {said[-1]}")

    rng = np.random.default_rng(13)
    off, silent, wrong, early, kept = {"soft": [], "stiff": []}, {"soft": 0, "stiff": 0}, [], 0, []
    for kind, supports in (("soft", SOFT), ("stiff", STIFF)):
        for name, (hertz, damping, hard, rub, bounce) in supports.items():
            answers = []
            for late in (0.0, 3.0, 4.0, 5.0, 7.0, 9.0, 12.0, 16.0):
                text = pushes(rng, late, hertz, damping, bounce, rng.uniform(1.0, 1.5), hard=hard, rub=rub, count=24)
                ms, answer, _ = told(text)
                early += late == 0.0 and answer != "NO RESULT"
                if kind == "soft":
                    kept.append(sum(map(sd.counts, map(sd.one, sd.read(text)))) / 24)
                if late > 11.5 and answer == "GOOD":
                    wrong.append((name, late, ms))
                if ms is None:
                    silent[kind] += 1
                else:
                    answers.append(ms - late)
            off[kind] += answers
            print(f"     {name}, {hertz[0]:.1f} and {hertz[1]:.1f} Hz: " + (f"{len(answers)} of 8 times an answer, off by {min(answers):+.1f} to {max(answers):+.1f} ms" if answers else "no result"))
    worst = {k: max(map(abs, x), default=0.0) for k, x in off.items()}
    for ok, what in ((worst["soft"] <= 1.0, f"soft supports: {len(off['soft'])} answers, off by {worst['soft']:.2f} ms at most"), (silent["soft"] == 0, f"no result for {silent['soft']} of 64"),
                     (float(np.mean(kept)) > 0.8 and min(kept) >= 0.5, f"of the pushes on soft supports {100 * np.mean(kept):.0f} % count, at least {100 * min(kept):.0f} %"),
                     (worst["stiff"] <= 2.0, f"stiff ones: {silent['stiff']} of 48 without a result, the others off by {worst['stiff']:.2f} ms at most"),
                     (not wrong, f"12 ms late or more was never called good {wrong}"), (early == 0, f"0 ms late, on 14 supports: believed {early} times")):
        check(ok, what)
    print("ALL PASSED" if not failed else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
