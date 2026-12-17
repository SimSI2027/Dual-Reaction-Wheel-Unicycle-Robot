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


def pushes(rng, late_ms: float, hertz: tuple[float, float], damping: float, bounce: bool = False, noise: float = 1.5) -> str:
    """Eight pushes as the bench program writes them. The body has two ways to move, each on a spring of its own; the wheels turn it about both, the
    sensor sits askew. bounce: the support only pushes, never pulls, so the body leaves it and lands."""
    lines = []
    askew = np.linalg.qr(rng.normal(size=(3, 3)))[0]
    for n in range(8):
        wheel, side = n % 2, 1 if n % 4 < 2 else -1
        dt, count = TICK / SUB, 120 * SUB
        t = np.arange(count) * dt - sd.LEAD * TICK
        lag, tau = rng.uniform(0.006, 0.020), rng.uniform(0.08, 0.16)
        u = np.clip(t - lag, 0, 0.4 - lag)
        top = (26600, 35200)[wheel] / (0.4 - lag - tau * (1 - np.exp(-(0.4 - lag) / tau)))
        v = side * top * (1 - np.exp(-u / tau)) * np.exp(-np.clip(t - 0.4, 0, None) / 3)
        a = np.gradient(v, dt)
        pull = np.array([25.0, 12.0 if wheel else -12.0]) / top
        spring, damp = (2 * np.pi * np.array(hertz)) ** 2, 2 * damping * 2 * np.pi * np.array(hertz)
        angle, rate, out = np.zeros(2), np.zeros(2), np.zeros((count, 2))
        for i in range(count):
            held = spring * angle + damp * rate
            if bounce and angle[0] * side < 0:
                held = held * 0.0
            rate = rate + (-pull * a[i] - held) * dt
            angle = angle + rate * dt
            out[i] = rate
        delay = round(late_ms / 1000 / dt)
        out = np.vstack([np.zeros((delay, 2)), out])[:count]
        at = np.arange(SUB - 1, count, SUB)
        gyro = np.round(out[at] @ askew[:2] * 16.4 + rng.normal(0, noise, (len(at), 3)) + (12, -8, 5)).astype(int)
        way = np.diff(np.concatenate([[0], np.floor(np.cumsum(v)[at] * dt)])).astype(int)
        for k, (g, w) in enumerate(zip(gyro, way)):
            lines.append("T " + " ".join(map(str, (k, *g, *((w, 0) if wheel == 0 else (0, w)), 0))))
        lines.append("Push over: its time was over")
    return "\r\n".join(lines) + "\r\n"


def main() -> int:
    rng = np.random.default_rng(13)
    failed, told_all, silent, bounced = 0, [], 0, 0
    for hertz in ((0.0, 0.0), (0.0, 0.3), (0.3, 0.5), (0.5, 0.0), (0.7, 1.0), (1.0, 0.4), (1.5, 2.0), (2.0, 0.0), (3.0, 1.0), (5.0, 3.0), (8.0, 5.0)):
        errors = []
        for late in (1.0, 4.0, 7.0, 9.0, 12.0, 16.0):
            told = sd.judge(sd.read(pushes(rng, late, hertz, rng.uniform(0.03, 0.2))), say=lambda _: None)
            if told is None:
                silent += 1
                continue
            errors.append(told - late)
            told_all.append(told - late)
            if late > 11.5 and told <= sd.GOOD_MS:
                failed += 1
                print(f"FAIL {late} ms late was called good ({told:.1f} ms) at {hertz} Hz")
        print(f"     support {hertz[0]:.1f} and {hertz[1]:.1f} Hz: " + (f"off by {min(errors):+.1f} to {max(errors):+.1f} ms" if errors else "no result"))
    for late in (4.0, 12.0):
        for hertz in ((5.0, 3.0), (11.0, 8.0)):
            told = sd.judge(sd.read(pushes(rng, late, hertz, 0.1, bounce=True)), say=lambda _: None)
            bounced += told is not None and abs(told - late) > 1.5
    worst = max(abs(x) for x in told_all)
    for ok, what in ((worst <= 1.5, f"{len(told_all)} bodies on soft and hard supports: off by {worst:.2f} ms at most"), (silent <= 6, f"no result for {silent} of 66"),
                     (bounced == 0, "a body that leaves its support and lands gives no result or the right one")):
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {what}")
    print("ALL PASSED" if not failed else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
