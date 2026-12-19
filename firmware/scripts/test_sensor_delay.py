# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""sensor_delay.py on made-up bodies: on supports from quite free to hard, swinging or bouncing, it must tell the delay or say that it cannot.

    python firmware/scripts/test_sensor_delay.py

The pushes have the size bench day 1 measured: 26,600 and 35,200 counts in 0.4 s at 300, the first motion 6 to 20 ms after the motor comes on."""

from __future__ import annotations

import sys

import numpy as np
import sensor_delay as sd

TICK, SUB = 0.005, 50


def pushes(rng, late_ms: float, hertz: tuple[float, float], damping: float, bounce: bool = False, noise: float = 1.5, count: int = 8) -> str:
    """Eight pushes (or so many) as the bench program writes them. The body has two ways to move, each on a spring of its own; the wheels turn it about both, the
    sensor sits askew. bounce: the support only pushes, never pulls, so the body leaves it and lands."""
    lines = []
    askew = np.linalg.qr(rng.normal(size=(3, 3)))[0]
    for n in range(count):
        wheel, side = n % 2, 1 if n % 4 < 2 else -1
        dt, steps = TICK / SUB, 120 * SUB
        t = np.arange(steps) * dt - sd.LEAD * TICK
        lag, tau = rng.uniform(0.006, 0.020), rng.uniform(0.08, 0.16)
        u = np.clip(t - lag, 0, 0.4 - lag)
        top = (26600, 35200)[wheel] / (0.4 - lag - tau * (1 - np.exp(-(0.4 - lag) / tau)))
        v = side * top * (1 - np.exp(-u / tau)) * np.exp(-np.clip(t - 0.4, 0, None) / 3)
        a = np.gradient(v, dt)
        pull = np.array([25.0, 12.0 if wheel else -12.0]) / top
        spring, damp = (2 * np.pi * np.array(hertz)) ** 2, 2 * damping * 2 * np.pi * np.array(hertz)
        angle, rate, out = np.zeros(2), np.zeros(2), np.zeros((steps, 2))
        for i in range(steps):
            held = spring * angle + damp * rate
            if bounce and angle[0] * side < 0:
                held = held * 0.0
            rate = rate + (-pull * a[i] - held) * dt
            angle = angle + rate * dt
            out[i] = rate
        delay = round(late_ms / 1000 / dt)
        out = np.vstack([np.zeros((delay, 2)), out])[:steps]
        at = np.arange(SUB - 1, steps, SUB)
        gyro = np.round(out[at] @ askew[:2] * 16.4 + rng.normal(0, noise, (len(at), 3)) + (12, -8, 5)).astype(int)
        way = np.diff(np.concatenate([[0], np.floor(np.cumsum(v)[at] * dt)])).astype(int)
        lines.append(f"READY: wheel {'AB'[wheel]}, direction pin {int(side > 0)}, power 300, 400 ms. Hands clear? Within 10 s: go 10")
        for k, (g, w) in enumerate(zip(gyro, way)):
            lines.append("T " + " ".join(map(str, (k, *g, *((w, 0) if wheel == 0 else (0, w)), 0))))
        lines.append("Push over: its time was over")
    return "\r\n".join(lines) + "\r\n"


def told(text: str) -> tuple[float | None, str, list[str]]:
    """(the delay the pushes agree on, also one that is not believed; the answer; every line it says)"""
    said: list[str] = []
    sd.judge(sd.read(text), say=said.append)
    answer, ms, _ = sd.weigh([sd.one(p) for p in sd.read(text)])
    return ms, answer, said


def small_rules(check) -> None:
    """PLAN-F1, task 1: not under 2 ms; the directions; from which push on it is safe."""
    soft = (0.6, 1.5)
    for late, want in ((1.0, "NO RESULT"), (4.0, "GOOD"), (12.0, "TOO LATE")):
        text = pushes(np.random.default_rng(21), late, soft, 0.1)
        ms, answer, said = told(text)
        delay = sd.judge(sd.read(text), say=lambda _: None)
        check(answer == want and ms is not None and abs(ms - late) < 0.9 and (delay is None) == (want == "NO RESULT"), f"{late:g} ms late: {answer}, read as {ms}")
        if late == 1.0:
            check(any("own filter is 2.8 ms late" in line for line in said), "and it says why")
    for number, want in ((1.99, "NO RESULT"), (2.0, "GOOD"), (10.0, "GOOD"), (10.01, "TOO LATE")):
        answer = sd.weigh([(w, number, 1.0, np.ones(3)) for w in "ABABABAB"])[0]
        check(answer == want, f"eight pushes that all read {number}: {answer}")

    text = pushes(np.random.default_rng(22), 4.0, soft, 0.1)
    said = told(text)[2]
    ways = [("A", 1), ("B", 1), ("A", -1), ("B", -1)] * 2
    seen = [sd.counted(p) for p in sd.read(text)]
    check(seen == ways, f"which way each wheel counted: {seen}")
    check(all(f"push {n}: wheel {w} counted {'up' if s > 0 else 'down'}, body kicked gyro " in said[n - 1] for n, (w, s) in enumerate(ways, 1)), "each push says so")
    both = {w: [next(line for line in said if line.startswith(f"  wheel {w} counting {s}")).split("gyro ")[1] for s in ("up", "down")] for w in "AB"}
    check(all(up[0] == down[0] and {up[2], down[2]} == {"+", "-"} for up, down in both.values()), f"the other way round it kicks the other way: {both}")
    check(sd.directions(text) == {("A", 1): {1}, ("A", 0): {-1}, ("B", 1): {1}, ("B", 0): {-1}}, "the level of the direction pin, from the line that announces the push")
    silent = "\n".join(line for line in text.splitlines() if "READY" not in line)
    check(sd.directions(silent) == {} and told(silent)[:2] == told(text)[:2], "without those lines: no directions, the same delay")
    lost = text.replace("READY: wheel A, direction pin 0", "lost", 1)
    check(sd.directions(lost) == sd.directions(text) and len(sd.scan(lost)) == 8 and sd.scan(lost)[2][0] is None, "a lost line is not made up from the one before")

    text = pushes(np.random.default_rng(23), 4.0, soft, 0.1, count=12)
    results = [sd.one(p) for p in sd.read(text)]
    check(sd.safe_from(results) == 9 and "safe since push 9" in told(text)[2][-1], f"safe since push {sd.safe_from(results)} of 12")
    check(sd.safe_from(results[:8]) is None and sd.weigh(results[:8])[0] == "GOOD", "eight are a result, but each of them is needed")
    check(sd.weigh(results[:4])[0] == "NO RESULT" and "2 good pushes with wheel A, 2 with B" in sd.weigh(results[:4])[2], "four: how many are there, how many are needed")


def main() -> int:
    rng = np.random.default_rng(13)
    failed, told_all, silent, bounced = 0, [], 0, 0

    def check(ok: bool, what: str) -> None:
        nonlocal failed
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {what}")

    small_rules(check)
    early = 0
    for hertz in ((0.0, 0.0), (0.0, 0.3), (0.3, 0.5), (0.5, 0.0), (0.7, 1.0), (1.0, 0.4), (1.5, 2.0), (2.0, 0.0), (3.0, 1.0), (5.0, 3.0), (8.0, 5.0)):
        errors = []
        for late in (1.0, 4.0, 7.0, 9.0, 12.0, 16.0):
            ms, answer, _ = told(pushes(rng, late, hertz, rng.uniform(0.03, 0.2)))
            early += late == 1.0 and answer != "NO RESULT"
            if ms is None:
                silent += 1
                continue
            errors.append(ms - late)
            told_all.append(ms - late)
            if late > 11.5 and answer == "GOOD":
                failed += 1
                print(f"FAIL {late} ms late was called good ({ms:.1f} ms) at {hertz} Hz")
        print(f"     support {hertz[0]:.1f} and {hertz[1]:.1f} Hz: " + (f"off by {min(errors):+.1f} to {max(errors):+.1f} ms" if errors else "no result"))
    for late in (4.0, 12.0):
        for hertz in ((5.0, 3.0), (11.0, 8.0)):
            ms = sd.judge(sd.read(pushes(rng, late, hertz, 0.1, bounce=True)), say=lambda _: None)
            bounced += ms is not None and abs(ms - late) > 1.5
    worst = max(abs(x) for x in told_all)
    for ok, what in ((worst <= 1.5, f"{len(told_all)} bodies on soft and hard supports: off by {worst:.2f} ms at most"), (silent <= 6, f"no result for {silent} of 66"),
                     (bounced == 0, "a body that leaves its support and lands gives no result or the right one"),
                     (early == 0, f"1 ms late, on 11 supports: believed {early} times")):
        check(ok, what)
    print("ALL PASSED" if not failed else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
