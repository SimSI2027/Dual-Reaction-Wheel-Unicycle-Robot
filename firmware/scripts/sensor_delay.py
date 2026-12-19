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

Under 2 ms it is NO RESULT too (REVIEW-F1, finding 5): the sensor's own filter is 2.8 ms late by its datasheet, so the measurement is wrong, not the sensor fast.
For each push it says which way the wheel counted and which way the body was kicked (gyro axis and sign, as the chip has them), at the end both once more for
each wheel, and from which push on the result no longer hangs on any single one.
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
LEAST_MS = 2.0                             # less is not believed: the sensor's low-pass alone is 2.8 ms late (datasheet, 98 Hz)
READY = re.compile(r"READY: wheel ([AB]), direction pin ([01])")


def scan(text: str) -> list[tuple[tuple[str, int] | None, np.ndarray]]:
    """The pushes, each with the wheel and the level of its direction pin, if the line that announced it is in the recording.
    A push: rows of tick, gyro x y z, wheel A, B, drive. A new one begins where the tick goes back."""
    out: list[tuple[tuple[str, int] | None, list[list[int]]]] = []
    announced = None
    for line in text.splitlines():
        if found := READY.search(line):
            announced = found[1], int(found[2])
        elif found := re.fullmatch(r"T((?: -?\d+){7})\s*", line):
            row = [int(x) for x in found[1].split()]
            if not out or row[0] <= out[-1][1][-1][0]:
                out.append((announced, []))
                announced = None           # it speaks of one push only
            out[-1][1].append(row)
    return [(a, np.array(rows, float)) for a, rows in out]


def read(text: str) -> list[np.ndarray]:
    return [rows for _, rows in scan(text)]


def counted(push: np.ndarray) -> tuple[str, int] | None:
    """(the reaction wheel that moved, 1: its encoder counted up, -1: down), or None: the drive wheel, or nothing clear."""
    way, total = push[:, 4:7].sum(0), np.abs(push[:, 4:7]).sum(0)
    which = int(total.argmax())
    if which == 2 or total[which] == 0 or abs(way[which]) < 0.9 * total[which]:
        return None
    return "AB"[which], 1 if way[which] > 0 else -1


def directions(text: str) -> dict[tuple[str, int], set[int]]:
    """(wheel, level of its direction pin) -> the ways it was seen to count. Only pushes that the recording announces."""
    out: dict[tuple[str, int], set[int]] = {}
    for announced, push in scan(text):
        if announced and (seen := counted(push)) and seen[0] == announced[0]:
            out.setdefault(announced, set()).add(seen[1])
    return out


def first_motion(rate: np.ndarray) -> np.ndarray:
    """The rate in the three ticks from the first one that is clearly more than noise: later the support swings the body back."""
    k = int(np.argmax(np.abs(rate).max(1) >= MOVED))
    return rate[k:k + 3].mean(0)


def one(push: np.ndarray) -> tuple[str, float, float, np.ndarray] | str:
    """(wheel, delay in ms, share explained, the kick: the body's first motion, three axes) of one push, or why it does not count."""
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
    return "AB"[which], float(SHIFTS[best]), 1 - left[best] / ((target - target.mean(0)) ** 2).sum(), first_motion(rate)


def axis(kick: np.ndarray) -> str:
    n = int(np.abs(kick).argmax())
    return f"gyro {'xyz'[n]} {'+' if kick[n] > 0 else '-'}"


def weigh(results: list) -> tuple[str, float | None, str]:
    """What these pushes say together: ("GOOD", "TOO LATE" or "NO RESULT", the delay they agree on or None, the sentence)."""
    good = {w: [r[1] for r in results if not isinstance(r, str) and r[0] == w and r[2] >= EXPLAINED] for w in "AB"}
    every = np.array(good["A"] + good["B"])
    each = PUSHES // 2 - 1
    if len(every) < PUSHES or min(len(x) for x in good.values()) < each:
        return "NO RESULT", None, f"{len(good['A'])} good pushes with wheel A, {len(good['B'])} with B; {PUSHES} are needed, {each} of them with each wheel"
    if 2 * len(every) < len(results):
        return "NO RESULT", None, "more than half of the pushes do not fit. The body must rock without leaving its support"
    middle = float(np.median(every))
    spread = 1.48 * float(np.median(np.abs(every - middle)))
    apart = abs(float(np.median(good["A"]) - np.median(good["B"])))
    said = f"{len(every)} good pushes: {middle:.1f} ms, scatter {spread:.1f} ms, wheel A and B {apart:.1f} ms apart"
    if spread > SPREAD_MS or apart > APART_MS:
        return "NO RESULT", None, f"{said}. They disagree (at most {SPREAD_MS:g} ms scatter, {APART_MS:g} ms apart)"
    if middle < LEAST_MS:
        return "NO RESULT", middle, f"{said}. Under {LEAST_MS:g} ms is a wrong measurement, not a fast sensor: the sensor's own filter is 2.8 ms late. Other cushions, again"
    return "GOOD" if middle <= GOOD_MS else "TOO LATE", middle, f"{said}. The limit is {GOOD_MS:g} ms"


def safe_from(results: list) -> int | None:
    """The push from which on the answer stays, also with any single push left out. None: it still hangs on one."""
    answer, since = weigh(results)[0], None
    for n in range(PUSHES, len(results) + 1):
        seen = results[:n]
        if all(weigh(x)[0] == answer for x in (seen, *(seen[:k] + seen[k + 1:] for k in range(n)))):
            since = since or n
        else:
            since = None
    return since


def judge(pushes: list[np.ndarray], say=print) -> float | None:
    """The delay in ms, or None: no result."""
    results = [one(push) for push in pushes]
    kicks: dict[tuple[str, int], list[np.ndarray]] = {}
    for n, (push, r) in enumerate(zip(pushes, results), 1):
        way = counted(push)
        turned = f"wheel {way[0]} counted {'up' if way[1] > 0 else 'down'}, " if way else ""
        if isinstance(r, str):
            say(f"  push {n}: {turned}left out, {r}")
            continue
        _, delay, explained, kick = r
        counts = explained >= EXPLAINED
        say(f"  push {n}: {turned}body kicked {axis(kick)}, {delay:.2f} ms, {100 * explained:.0f} % explained{'' if counts else ', left out: too little'}")
        if counts and way:
            kicks.setdefault(way, []).append(kick)
    for (wheel, way), found in sorted(kicks.items(), key=lambda x: (x[0][0], -x[0][1])):
        middle = np.mean(found, 0)
        same = all(k @ middle > 0 for k in found)
        say(f"  wheel {wheel} counting {'up' if way > 0 else 'down'} ({len(found)} good pushes) kicks the body {axis(middle)}{'' if same else ', BUT NOT EVERY TIME: look at the recording'}")
    answer, middle, why = weigh(results)
    say(f"{answer}: {why}")
    if answer != "NO RESULT":
        since = safe_from(results)
        say(f"This is safe since push {since}: it stays with any one push left out" if since else "It still hangs on a single push: with one of them left out there is another answer. A few more make it safe")
    return None if answer == "NO RESULT" else middle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("recording", type=Path, nargs="+")
    result = 0
    for path in parser.parse_args(argv).recording:
        print(path.name)
        delay = judge(read(path.read_text(encoding="ascii", errors="replace")))
        result |= delay is None or not LEAST_MS <= delay <= GOOD_MS
    return int(result)


if __name__ == "__main__":
    sys.exit(main())
