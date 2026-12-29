# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How a robot stands, measured the same way for a flown run and a simulated one: second by second, from rows at 50 a second.

    of(pwm_c, drive, pitch)    per-tick arrays (a flown run's rows at 50 a second are held for four ticks) -> dict
    flown(session)             the same for every run of a flown session

A second counts as standing if the drive wheel's mean speed is below 1.5 counts a tick. In it: flips (the drive's command, as means of 8 ticks, steps by more than 300 PWM
the other way than the step before: jagged.py's count; jagged = 4 or more), the body's rate front to back (rms of the pitch's change from one row of 50 a second to the
next), and how far the wheel rocks (the span of the counts rolled within the second).
"""
from __future__ import annotations

import numpy as np

M = 6.652e-5


def of(pwm_c: np.ndarray, drive: np.ndarray, pitch: np.ndarray) -> dict:
    n = len(pwm_c) // 200
    seconds = jagged = flips = 0
    rates, rocks = [], []
    for i in range(n):
        sl = slice(200 * i, 200 * i + 200)
        d = drive[sl]
        if abs(d.mean()) > 1.5:
            continue
        pwm = pwm_c[sl].reshape(25, 8).mean(1)
        step = np.diff(pwm)
        ways = np.sign(step[np.abs(step) > 300.0])
        k = int(np.sum(ways[1:] != ways[:-1]))
        seconds, jagged, flips = seconds + 1, jagged + (k >= 4), flips + k
        p = pitch[sl][3::4]
        rates.append(float(np.sqrt(np.mean((np.diff(p) / 0.02) ** 2))))
        rocks.append(float(np.ptp(np.cumsum(d)) * M * 1000))
    return {"seconds": seconds, "jagged": jagged, "flips": flips, "rate": float(np.median(rates)) if rates else 0.0, "rock_mm": float(np.median(rocks)) if rocks else 0.0,
            "rate_90": float(np.percentile(rates, 90)) if rates else 0.0, "rock_90": float(np.percentile(rocks, 90)) if rocks else 0.0}


def flown(session: str) -> dict:
    import data
    fd = data.load(session)["fd"]
    on = (np.abs(fd["pwm_c"]) + np.abs(fd["pwm_a"]) > 0) & (fd["every"] == 4) & (np.abs(fd["pitch"]) < 10)
    total = {"seconds": 0, "jagged": 0, "flips": 0}
    rates, rocks = [], []
    edges = np.flatnonzero(np.diff(np.concatenate([[0], on.astype(int), [0]])))
    for a, b in zip(edges[::2], edges[1::2]):
        if b - a < 300:
            continue
        sl = slice(a + 150, b - 50)                       # not the start in the hand, not the end
        r = of(np.repeat(-fd["pwm_c"][sl], 4), np.repeat(fd["drive"][sl], 4), np.repeat(fd["pitch"][sl], 4))
        for k in total:
            total[k] += r[k]
        if r["seconds"]:
            rates.append(r["rate"])
            rocks.append(r["rock_mm"])
    return {**total, "rate": float(np.median(rates)), "rock_mm": float(np.median(rocks))}


if __name__ == "__main__":
    for name, sessions in (("2.9.4, flight 6", ["2026-12-27-g"]), ("3.0.0, flight 7", ["2026-12-28-a", "2026-12-28-b"]), ("3.1.1, flight 8", ["2026-12-28-c"])):
        rows = [flown(s) for s in sessions]
        sec, jag, fl = (sum(r[k] for r in rows) for k in ("seconds", "jagged", "flips"))
        print(f"{name}: jagged {jag} of {sec} standing seconds ({100 * jag / sec:.0f} %), {fl / sec:.1f} flips a second, pitch rate {np.mean([r['rate'] for r in rows]):.1f} deg/s, the wheel rocks {np.mean([r['rock_mm'] for r in rows]):.1f} mm a second")
