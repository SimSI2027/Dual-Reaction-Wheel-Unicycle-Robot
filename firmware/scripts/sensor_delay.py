# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How late is the angle sensor? From a USB recording of the bench program's pushes (the lines that begin with T). PC only.

    python firmware/scripts/sensor_delay.py <recording> [<recording> ...]

A reaction wheel that speeds up turns the body the other way at the same instant. The bench program's own `delay` compares only those two, which is right for
a body that nothing holds. On a support that swings or gives, its answer is wrong, and a slow swing makes it wrong in the dangerous direction: with a good fit
it reads many ms too early (S13-LOG, step 5). Here the support is part of the fit: for a body on any spring with any damping

    rate = -k * wheel(t - delay) - damping * angle - spring * (the angle, added up) + a constant,

and the angle is the gyro's own, added up, so it is as late as the rate and the delay stays in one place. Axes may pull at each other. What does not fit this is
a body that leaves its support and lands again: then little is explained, or the pushes disagree, and the answer is NO RESULT.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np

DT_MS = 5.0
LEAD = 20                                  # ticks before the motor comes on
SHIFTS = np.arange(-10.0, 30.01, 0.25)     # ms
MARGIN = 7                                 # ticks at both ends that some shift would look beyond
MOVED = 40                                 # counts: less (2.4 deg/s) says nothing
EXPLAINED = 0.95                           # of the movement, at least, in a push that counts
PUSHES, SPREAD_MS, APART_MS = 8, 2.0, 2.0  # good pushes; their scatter (from the median, 1.48 x the middle deviation); wheel A against wheel B
GOOD_MS = 10.0


def read(text: str) -> list[np.ndarray]:
    """The pushes: rows of tick, gyro x y z, wheel A, B, drive. A new push begins where the tick goes back."""
    rows = [[int(x) for x in m.split()] for m in re.findall(r"^T((?: -?\d+){7})\s*$", text, flags=re.MULTILINE)]
    out: list[list[list[int]]] = []
    for row in rows:
        if not out or row[0] <= out[-1][-1][0]:
            out.append([])
        out[-1].append(row)
    return [np.array(p, float) for p in out]


def one(push: np.ndarray) -> tuple[str, float, float] | str:
    """(wheel, delay in ms, share explained) of one push, or why it does not count."""
    if len(push) < LEAD + 40 or np.any(np.diff(push[:, 0]) != 1):
        return "too short, or rows are missing"
    gyro, wheels = push[:, 1:4], push[:, 4:7]
    which = int(np.abs(wheels).sum(0).argmax())
    if which == 2:
        return "the drive wheel"
    if np.abs(wheels[:, 1 - which]).sum() > 0.1 * np.abs(wheels[:, which]).sum():
        return "both reaction wheels moved"
    rate = gyro - gyro[:LEAD].mean(0)
    if np.abs(rate).max() < MOVED:
        return "the body hardly moved"
    angle = np.cumsum(rate, 0) - rate / 2
    added = np.cumsum(angle, 0) - angle / 2
    k = np.arange(MARGIN, len(push) - MARGIN)
    held = np.column_stack([np.ones(len(k)), angle[k] / 10, added[k] / 100])
    target = rate[k]
    speed = wheels[:, which]
    left = []
    for shift in SHIFTS:
        x = k - shift / DT_MS + 0.5        # row k holds the way from k - 1 to k: the speed in the middle of the two
        i = np.floor(x).astype(int)
        w = speed[i] * (1 - (x - i)) + speed[i + 1] * (x - i)
        a = np.column_stack([held, w])
        answer, *_ = np.linalg.lstsq(a, target, rcond=None)
        left.append(((target - a @ answer) ** 2).sum())
    best = int(np.argmin(left))
    if best in (0, len(SHIFTS) - 1):
        return "no clear best delay"
    return "AB"[which], float(SHIFTS[best]), 1 - left[best] / ((target - target.mean(0)) ** 2).sum()


def judge(pushes: list[np.ndarray], say=print) -> float | None:
    """The delay in ms, or None: no result."""
    good: dict[str, list[float]] = {"A": [], "B": []}
    for n, push in enumerate(pushes, 1):
        r = one(push)
        if isinstance(r, str):
            say(f"  push {n}: left out, {r}")
            continue
        wheel, delay, explained = r
        counts = explained >= EXPLAINED
        say(f"  push {n}: wheel {wheel}, {delay:.2f} ms, {100 * explained:.0f} % explained{'' if counts else ', left out: too little'}")
        if counts:
            good[wheel].append(delay)
    every = np.array(good["A"] + good["B"])
    if len(every) < PUSHES or min(len(x) for x in good.values()) < PUSHES // 2 - 1:
        say(f"NO RESULT: {len(every)} good pushes, {PUSHES} are needed, {PUSHES // 2 - 1} of them with each wheel")
        return None
    if 2 * len(every) < len(pushes):
        say("NO RESULT: more than half of the pushes do not fit. The body must rock without leaving its support")
        return None
    middle = float(np.median(every))
    spread = 1.48 * float(np.median(np.abs(every - middle)))
    apart = abs(float(np.median(good["A"]) - np.median(good["B"])))
    say(f"{len(every)} good pushes: {middle:.1f} ms, scatter {spread:.1f} ms, wheel A and B {apart:.1f} ms apart")
    if spread > SPREAD_MS or apart > APART_MS:
        say(f"NO RESULT: they disagree (at most {SPREAD_MS:g} ms scatter, {APART_MS:g} ms apart)")
        return None
    say(f"{'GOOD' if middle <= GOOD_MS else 'TOO LATE'}: {middle:.1f} ms, the limit is {GOOD_MS:g}")
    return middle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("recording", type=Path, nargs="+")
    result = 0
    for path in parser.parse_args(argv).recording:
        print(path.name)
        delay = judge(read(path.read_text(encoding="ascii", errors="replace")))
        result |= delay is None or not 0.0 <= delay <= GOOD_MS
    return int(result)


if __name__ == "__main__":
    sys.exit(main())
