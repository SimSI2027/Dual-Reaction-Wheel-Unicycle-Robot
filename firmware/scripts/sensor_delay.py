# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How late is the angle sensor? From a USB recording of the bench program's pushes (the lines that begin with T). PC only.

    python firmware/scripts/sensor_delay.py <recording> [<recording> ...]

A reaction wheel that speeds up turns the body the other way at the same instant. The bench program's own `delay` compares only those two, which is right for
a body that nothing holds. On a support that swings or gives, its answer is wrong, and a slow swing makes it wrong in the dangerous direction: with a good fit
it reads many ms too early (S13-LOG, step 5). Here the support is part of the fit: for a body on any spring with any damping

    rate = -k * wheel(t - delay) - damping * angle - spring * (the angle, added up) + a constant,

and the angle is the gyro's own, added up, so it is as late as the rate and the delay stays in one place. Axes may pull at each other. What does not fit this is
a support that gets harder the further the body leans on it, or rubs.

Bench day 1 showed two more things (S21-LOG, step 3). The reaction wheel's encoder sleeps: from rest it says nothing for the first 1 to 3 ticks and then gives all of it in one, so its first
number is worthless, and with it in the fit the answer locks onto whole ticks (0, 5, 10 ms). So the wheel's speed is a smooth curve through the ticks after the first, run back to standstill. And
a stiff support gives another answer for each stretch of the push one looks at. So each push is looked at three times, up to 125, 200 and 300 ms after the wheel started: it counts only if all three say the same.

Under 2 ms it is NO RESULT too (REVIEW-F1, finding 5): the sensor's own filter is 2.8 ms late by its datasheet, so the measurement is wrong, not the sensor fast.
For each push it says which way the wheel counted and which way the body was kicked (gyro axis and sign, as the chip has them), at the end both once more for each wheel.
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
VIEWS = ((25, 2), (40, 3), (60, 4))        # ticks after the wheel's first count; degree of the curve through its speed
AWAKE = 3                                  # counts in a tick: the encoder has woken up
MOVED = 20                                 # counts (1.2 deg/s), about 15 times the noise: less says nothing
EXPLAINED = 0.95                           # of the movement, at least, in every view of a push that counts
VIEWS_APART_MS = 2.0                       # how far the three views of one push may differ
EACH, SPREAD_MS, APART_MS = 8, 2.0, 2.0    # good pushes with each wheel; their scatter (from the median, 1.48 x the middle deviation); wheel A against B, first half against second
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


def wheel_speed(counts: np.ndarray, first: int, ticks: int, degree: int):
    """The wheel's speed at any moment, from the ticks after the encoder woke up (tick `first`); before that a parabola through the first 16 of them, back to standstill."""
    k = np.arange(first + 1, first + 1 + ticks)
    curve = np.polyfit((k - first) / 20, counts[k], degree)
    start = np.polyfit((k[:16] - first) / 20, counts[k[:16]], 2)
    before = np.arange(first - 6, first + 1.5, 0.02)
    turned = np.polyval(start, (before - first) / 20) * np.sign(counts[k[5]])
    rest = before[turned <= 0][-1] if np.any(turned <= 0) else first - 6

    def at(t: np.ndarray) -> np.ndarray:
        return np.where(t <= rest, 0.0, np.where(t < first + 1.5, np.polyval(start, (t - first) / 20), np.polyval(curve, (t - first) / 20)))
    return at


def view(rate: np.ndarray, counts: np.ndarray, first: int, ticks: int, degree: int) -> tuple[float, float]:
    """(the delay that explains most of the movement up to `ticks` after the wheel's first count, how much it explains)"""
    angle = np.cumsum(rate, 0) - rate / 2
    added = np.cumsum(angle, 0) - angle / 2
    k = np.arange(LEAD - 13, first + ticks)
    target = rate[k]
    held, _ = np.linalg.qr(np.column_stack([np.ones(len(k)), angle[k] / 10, added[k] / 100]))
    speeds = wheel_speed(counts, first, ticks + 4, degree)(k[:, None] - SHIFTS / DT_MS + 0.5)  # row k holds the way from k - 1 to k: the speed in the middle of the two
    speeds = speeds - held @ (held.T @ speeds)
    rest = target - held @ (held.T @ target)
    left = (rest ** 2).sum() - ((speeds.T @ rest) ** 2).sum(1) / np.maximum((speeds ** 2).sum(0), 1e-9)
    best = int(np.argmin(left))
    return float(SHIFTS[best]), float(1 - left[best] / ((target - target.mean(0)) ** 2).sum())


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
    first = int(np.argmax(np.abs(wheels[:, which]) >= AWAKE))
    if first < LEAD or first + VIEWS[-1][0] + 5 > len(push):
        return "the wheel started too early or too late"
    rate = gyro - gyro[:LEAD].mean(0)
    if np.abs(rate).max() < MOVED:
        return "the body hardly moved"
    seen = [view(rate, wheels[:, which], first, *x) for x in VIEWS]
    delays, explained = [x[0] for x in seen], min(x[1] for x in seen)
    if min(delays) == SHIFTS[0] or max(delays) == SHIFTS[-1]:
        return "no clear best delay"
    if explained >= EXPLAINED and max(delays) - min(delays) > VIEWS_APART_MS:
        return f"its beginning says {delays[0]:g} ms, its longer stretches {delays[1]:g} and {delays[2]:g}: the support is too stiff or rubs"
    return "AB"[which], float(np.median(delays)), explained, first_motion(rate)


def axis(kick: np.ndarray) -> str:
    n = int(np.abs(kick).argmax())
    return f"gyro {'xyz'[n]} {'+' if kick[n] > 0 else '-'}"


def counts(r) -> bool:
    return not isinstance(r, str) and r[2] >= EXPLAINED


def weigh(results: list) -> tuple[str, float | None, str]:
    """What these pushes say together: ("GOOD", "TOO LATE" or "NO RESULT", the delay they agree on or None, the sentence)."""
    good = {w: [r[1] for r in results if counts(r) and r[0] == w] for w in "AB"}
    every = np.array(good["A"] + good["B"])
    if min(len(x) for x in good.values()) < EACH:
        return "NO RESULT", None, f"{len(good['A'])} good pushes with wheel A, {len(good['B'])} with B; {EACH} are needed with each wheel"
    if 2 * len(every) < len(results):
        return "NO RESULT", None, "more than half of the pushes do not fit. The body must rock softly: more cushion"
    middle = float(np.median(every))
    spread = 1.48 * float(np.median(np.abs(every - middle)))
    apart = abs(float(np.median(good["A"]) - np.median(good["B"])))
    halves = abs(float(np.median([x for g in good.values() for x in g[:len(g) // 2]]) - np.median([x for g in good.values() for x in g[len(g) // 2:]])))
    said = f"{len(every)} good pushes: {middle:.1f} ms, scatter {spread:.1f} ms, wheel A and B {apart:.1f} ms apart, first and second half {halves:.1f}"
    if spread > SPREAD_MS or apart > APART_MS or halves > APART_MS:
        return "NO RESULT", None, f"{said}. They disagree (at most {SPREAD_MS:g} ms scatter, {APART_MS:g} ms apart)"
    if middle < LEAST_MS:
        return "NO RESULT", middle, f"{said}. Under {LEAST_MS:g} ms is a wrong measurement, not a fast sensor: the sensor's own filter is 2.8 ms late. Other cushions, again"
    return "GOOD" if middle <= GOOD_MS else "TOO LATE", middle, f"{said}. The limit is {GOOD_MS:g} ms"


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
        good = counts(r)
        say(f"  push {n}: {turned}body kicked {axis(kick)}, {delay:.2f} ms, {100 * explained:.0f} % explained{'' if good else ', left out: too little'}")
        if good and way:
            kicks.setdefault(way, []).append(kick)
    for (wheel, way), found in sorted(kicks.items(), key=lambda x: (x[0][0], -x[0][1])):
        middle = np.mean(found, 0)
        same = all(k @ middle > 0 for k in found)
        say(f"  wheel {wheel} counting {'up' if way > 0 else 'down'} ({len(found)} good pushes) kicks the body {axis(middle)}{'' if same else ', BUT NOT EVERY TIME: look at the recording'}")
    answer, middle, why = weigh(results)
    say(f"{answer}: {why}")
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
