# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Is the sensor's low-pass the one the firmware set? Read from a USB recording of 2.0.0 lying still, motors off. It connects to nothing.

    python firmware/scripts/sensor_filter.py <recording of "stm32bc uni record"> [<another> ...]
Exit status 0 GOOD, 1 NOT CONFIRMED (a narrower filter, or the robot was not at rest), 2 NO RESULT (too little rest in the recording).

Why this, and not pushes: of the whole delay (delay_budget.py) the firmware times everything itself but one part, the sensor's own low-pass, 2.8 of 4.3 ms. That part cannot be
seen in a motion without a body that swings freely, which two bench days did not give, and a robot that stands hides it behind its own control loop (F2-LOG, step 1: fits of standing
and starting runs scatter by 20 ms and more, on simulated and on recorded runs). But a low-pass shows in the sensor's own noise. At rest the gyro's readings are noise that was
white before the filter; behind a filter of 98 Hz it stays nearly as strong at 60 to 95 Hz as at 5 to 30 Hz, behind one of 42 Hz or less it does not. A filter that is
as wide as set is as quick as the maker's table says; one that is narrower is later, and this notices it with no hand on the robot.

From each recording: every stretch with the motors off, the wheels at rest and the body quiet, in blocks of 1.28 s; at least 8 blocks (about 6 s of rest in all). For each
gyro axis the middle of the spectrum in both bands, less what rounding to whole counts adds. GOOD: on all three axes the upper band has at least LEAST of the lower one's
strength. What one pole at the bandwidth would give, the mildest filter there is: 98 Hz 0.9, 42 Hz 0.4, 20 Hz 0.2 (test_sensor_filter.py).
It also reads what the firmware timed itself (F2): the longest control step, and the ticks in which the sensor was late.
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import delay_budget
import numpy as np

RATE_HZ, BLOCK, BLOCKS_LEAST = 200, 256, 8
LOW_HZ, HIGH_HZ, LEAST = (5.0, 30.0), (60.0, 95.0), 0.55
MOVED, TOUCHED = 80.0, 1.5               # counts (5 deg/s); times the middle block's roughness
GAP_S = 0.1                              # between two lines of the recording: more, and frames were lost
ROUNDING = (1 / 12) / (RATE_HZ / 2)      # counts squared per Hz that whole counts add, evenly
GOOD, NOT_CONFIRMED, NO_RESULT = 0, 1, 2


def read(path: Path) -> tuple[list[np.ndarray], dict]:
    """(stretches of rest: gyro counts, one row a tick; what the firmware's state frames say)."""
    with (gzip.open(path, "rt", encoding="utf-8") if path.read_bytes()[:2] == b"\x1f\x8b" else path.open(encoding="utf-8")) as f:
        raw = [x for x in f if x.strip().startswith("{")]
    lines = []
    for k, x in enumerate(raw):
        try:
            lines.append(json.loads(x))
        except json.JSONDecodeError:
            if k < len(raw) - 1:   # only the last line may be cut short: the recorder is still writing
                raise
    stretches, now, last_t, state = [], [], None, {"step_us": None, "late": None, "version": None}
    for line in lines:
        kind, t = line.get("k"), line.get("t")
        if kind not in ("f1", "f2", "f3") or t is None:
            continue
        gap = last_t is not None and t - last_t > GAP_S
        last_t = t
        if kind == "f2" and line.get("layout") == 2:
            state = {"step_us": max(state["step_us"] or 0, line["tick_us_max"]), "late": line["imu_late"], "version": line["version"]}
        v = line.get("v") if kind == "f1" else None
        rest = v is None or (len(v) == 12 and not any(v[6:12]))
        if gap or not rest:
            stretches.append(now)
            now = []
        if not rest:
            continue
        now.append(v[3:6] if v else None)   # a state or event frame took this tick's place: filled in below
    stretches.append(now)
    out = []
    for s in stretches:
        if sum(x is not None for x in s) < BLOCK:
            continue
        a = np.array([x if x is not None else (np.nan,) * 3 for x in s], dtype=float)
        k = np.arange(len(a))
        for axis in range(3):
            have = ~np.isnan(a[:, axis])
            a[:, axis] = np.interp(k, k[have], a[have, axis])
        out.append(a)
    return out, state


def spectrum(stretches: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray, int]:
    """(frequencies, counts squared per Hz for each axis, blocks used). A block in which an axis is rougher than TOUCHED times the middle block, or moves by more
    than MOVED counts, was touched and is left out."""
    window, ramp = np.hanning(BLOCK), np.arange(BLOCK) - (BLOCK - 1) / 2
    blocks = []
    for a in stretches:
        for at in range(0, len(a) - BLOCK + 1, BLOCK // 2):
            x = a[at:at + BLOCK]
            if (x.max(0) - x.min(0)).max() > MOVED:
                continue
            x = x - x.mean(0)
            blocks.append(x - np.outer(ramp, (ramp @ x) / (ramp @ ramp)))
    if not blocks:
        return np.fft.rfftfreq(BLOCK, 1 / RATE_HZ), np.zeros((BLOCK // 2 + 1, 3)), 0
    rough = np.array([x.std(0) for x in blocks])
    calm = [x for x, r in zip(blocks, rough) if (r <= TOUCHED * np.maximum(np.median(rough, axis=0), 0.3)).all()]
    total = sum(2 * np.abs(np.fft.rfft(x * window[:, None], axis=0)) ** 2 / (RATE_HZ * (window ** 2).sum()) for x in calm)
    return np.fft.rfftfreq(BLOCK, 1 / RATE_HZ), total / max(len(calm), 1), len(calm)


def judge(stretches: list[np.ndarray], say=print) -> tuple[int, list[float]]:
    """(GOOD, NOT_CONFIRMED or NO_RESULT; for each axis the upper band's strength as a share of the lower one's)."""
    f, p, used = spectrum(stretches)
    if used < BLOCKS_LEAST:
        say(f"NO RESULT  {used} quiet blocks of {BLOCK / RATE_HZ:.2f} s with the motors off, {BLOCKS_LEAST} needed: let it lie untouched for ten seconds")
        return NO_RESULT, []
    low, high = (np.median(p[(f >= a) & (f <= b)], axis=0) - ROUNDING for a, b in (LOW_HZ, HIGH_HZ))
    if (low < ROUNDING).any():
        say(f"NO RESULT  the gyro's noise is hardly more than its rounding ({np.sqrt(np.maximum(low, 0) * 100).round(2).tolist()} counts): nothing to judge a filter by")
        return NO_RESULT, []
    share = [round(float(x), 2) for x in high / low]
    good = min(share) >= LEAST
    say(f"{'GOOD' if good else 'NOT CONFIRMED'}  {used} blocks at rest; noise at {HIGH_HZ[0]:g} to {HIGH_HZ[1]:g} Hz against {LOW_HZ[0]:g} to {LOW_HZ[1]:g} Hz, gyro x y z: "
        f"{share[0]:.2f} {share[1]:.2f} {share[2]:.2f} (at least {LEAST}; noise {np.sqrt(low * 100).round(1).tolist()} counts)")
    return (GOOD if good else NOT_CONFIRMED), share


def main(argv: list[str] | None = None) -> int:
    paths = [Path(x) for x in (sys.argv[1:] if argv is None else argv)]
    if not paths:
        print(__doc__)
        return NO_RESULT
    b, worst = delay_budget.budget(), GOOD
    for path in paths:
        stretches, state = read(path)
        print(f"{path.name}: {sum(map(len, stretches)) / RATE_HZ:.0f} s at rest with the motors off")
        result, _ = judge(stretches)
        worst = max(worst, result)
        if state["step_us"] is not None:
            step_ok = state["step_us"] <= delay_budget.STEP_LIMIT_US
            print(f"  the firmware's own timing: longest control step {state['step_us']} us ({'within' if step_ok else 'OVER'} the {delay_budget.STEP_LIMIT_US} us the computed delay "
                  f"allows for), sensor late in {state['late']} ticks since switch-on")
            worst = max(worst, GOOD if step_ok else NOT_CONFIRMED)
    if worst == GOOD:
        print(f"The sensor's filter is as wide as the one that is set ({b['band_hz']} Hz), so as quick as the maker's table says: the computed delay holds, "
              f"{b['expected_us'] / 1000:.1f} ms expected, {b['worst_us'] / 1000:.1f} at worst.")
    elif worst == NOT_CONFIRMED:
        print("Not confirmed. Once more with the robot lying untouched on a hard floor, nothing running near it. Twice the same: the sensor is not the one the delay was computed "
              "for. Do not start; the delay then needs a clean-room session.")
    return worst


if __name__ == "__main__":
    sys.exit(main())
