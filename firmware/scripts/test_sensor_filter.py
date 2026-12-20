# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""sensor_filter.py on made-up recordings of a sensor at rest, whose filter is known. Nothing here touches a robot.

    python firmware/scripts/test_sensor_filter.py

The made-up sensor: white noise at its inner rate of 1 kHz, a low-pass, every fifth sample, a fixed offset, whole counts. Two shapes of low-pass, because the maker
publishes only bandwidth and delay: one pole at the bandwidth (the mildest filter that has it) and two poles that together lose half the power at the bandwidth.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import sensor_filter
from sensor_filter import GOOD, NO_RESULT, NOT_CONFIRMED

FAILED: list[str] = []


def ok(condition: bool, what: str) -> None:
    print(f"  {'ok  ' if condition else 'FAIL'} {what}")
    if not condition:
        FAILED.append(what)


def one_pole(x: np.ndarray, hz: float) -> np.ndarray:
    a, y, out = float(np.exp(-2 * np.pi * hz / 1000)), np.zeros(x.shape[1]), np.empty_like(x)
    for k, row in enumerate(x):
        y = a * y + (1 - a) * row
        out[k] = y
    return out


def sensor(band_hz: float, poles: int, seconds: float, seed: int, noise: float = 3.0, sway: float = 0.0) -> np.ndarray:
    """Whole counts, one row a tick. noise: counts behind a filter of 98 Hz. sway: a hand on the robot, counts."""
    rng = np.random.default_rng(seed)
    x = rng.standard_normal((round(seconds * 1000) + 500, 3))
    x = one_pole(x, band_hz) if poles == 1 else one_pole(one_pole(x, band_hz / 0.6436), band_hz / 0.6436)
    x = x[500::5] * noise / one_pole(np.random.default_rng(1).standard_normal((20000, 1)), 98.0)[500:].std()
    if sway:
        x = x + sway * np.cumsum(rng.standard_normal(x.shape), axis=0) / 8
    return np.round(x + (11.3, -7.6, 4.2))


def lines(gyro: np.ndarray, motors: float = 0.0) -> list[dict]:
    """As "stm32bc uni record" writes them: an F1 a tick, a state frame in its place once a second."""
    out = [{"k": "recording", "format": 1}]
    for k, g in enumerate(gyro):
        t = round(k * 0.005, 3)
        if k % 200 == 199:
            out.append({"k": "f2", "t": t, "layout": 2, "version": 200, "mode": 0, "tick_us_max": 1010, "tick_us_last": 990, "imu_late": 0})
        else:
            out.append({"k": "f1", "t": t, "v": [90.0, 1.0, 0.0, *map(float, g), 0, 0, 0, motors, motors, 0]})
    return out


def judged(recording: list[dict], folder: Path) -> int:
    path = folder / "r.jsonl"
    path.write_text("\n".join(json.dumps(x) for x in recording) + "\n", encoding="utf-8")
    stretches, _ = sensor_filter.read(path)
    return sensor_filter.judge(stretches, say=lambda _: None)[0]


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for poles in (1, 2):
            for band, want in ((188, GOOD), (98, GOOD), (42, NOT_CONFIRMED), (20, NOT_CONFIRMED), (10, NOT_CONFIRMED), (5, NOT_CONFIRMED)):
                got = [judged(lines(sensor(band, poles, 12.0, seed)), folder) for seed in range(10)]
                ok(all(x == want for x in got), f"a filter of {band} Hz with {poles} pole(s), ten recordings of 12 s: {'GOOD' if want == GOOD else 'NOT CONFIRMED'} every time ({got})")
        shares = []
        for band in (98, 42, 20):
            path = folder / "s.jsonl"
            path.write_text("\n".join(json.dumps(x) for x in lines(sensor(band, 1, 60.0, 77))) + "\n", encoding="utf-8")
            shares.append(min(sensor_filter.judge(sensor_filter.read(path)[0], say=lambda _: None)[1]))
        ok(shares[0] > 0.75 and shares[1] < 0.45 and shares[2] < 0.25, f"one pole, the upper band's share: 98 Hz {shares[0]}, 42 Hz {shares[1]}, 20 Hz {shares[2]}; the limit {sensor_filter.LEAST} lies between")
        for noise in (1.0, 2.0, 6.0):
            ok(judged(lines(sensor(98, 2, 12.0, 5, noise)), folder) == GOOD and judged(lines(sensor(42, 2, 12.0, 5, noise)), folder) == NOT_CONFIRMED, f"noise of {noise:g} counts: 98 Hz GOOD, 42 Hz not")
        ok(judged(lines(sensor(98, 2, 12.0, 6, 0.15)), folder) == NO_RESULT, "noise far below one count: NO RESULT, not a guess")
        ok(judged(lines(sensor(98, 2, 3.0, 7)), folder) == NO_RESULT, "3 s of rest: NO RESULT")
        ok(judged(lines(sensor(98, 2, 12.0, 8), motors=300.0), folder) == NO_RESULT, "motors on throughout: nothing is judged")
        touched = sensor(98, 2, 20.0, 12)
        touched[1500:2100] += sensor(98, 2, 3.0, 13, sway=6.0)[:600] - (11.3, -7.6, 4.2)
        ok(judged(lines(touched), folder) == GOOD, "a hand on the robot for 3 s of 20: those blocks are left out, the rest is judged")
        hum = sensor(42, 2, 12.0, 15) + 4.0 * np.sin(2 * np.pi * 70.0 * 0.005 * np.arange(2400))[:, None]
        ok(judged(lines(np.round(hum)), folder) == NOT_CONFIRMED, "a narrow filter and a hum of 70 Hz from something near the robot: one line in the spectrum does not make it GOOD")
        ok(all(judged(lines(sensor(42, 2, 12.0, seed, sway=0.3)), folder) != GOOD for seed in range(10)), "a narrow filter with a robot that sways a little: never GOOD")
        gap = lines(sensor(98, 2, 12.0, 9))
        for line in gap[1200:]:
            line["t"] = round(line["t"] + 0.5, 3)
        ok(judged(gap, folder) == GOOD, "frames lost for half a second: the stretches either side are judged, not what lies across the gap")
        path = folder / "r.jsonl"
        path.write_text("\n".join(json.dumps(x) for x in lines(sensor(98, 2, 12.0, 10))) + "\n", encoding="utf-8")
        ok(sensor_filter.main([str(path)]) == GOOD, "the whole command on a good recording: exit status 0")
        with path.open("a", encoding="utf-8") as f:
            f.write('{"k": "f1", "t": 12.0, "v": [90.0, 1.')
        ok(sensor_filter.main([str(path)]) == GOOD, "a recording that is still being written, its last line cut short: read up to there")
        slow = lines(sensor(98, 2, 12.0, 11))
        for line in slow:
            if line["k"] == "f2":
                line["tick_us_max"] = 2300
        path.write_text("\n".join(json.dumps(x) for x in slow) + "\n", encoding="utf-8")
        ok(sensor_filter.main([str(path)]) == NOT_CONFIRMED, "a control step of 2300 us: over what the computed delay allows for, not confirmed")
    print(f"\n{len(FAILED)} failed" if FAILED else "\nALL PASSED")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
