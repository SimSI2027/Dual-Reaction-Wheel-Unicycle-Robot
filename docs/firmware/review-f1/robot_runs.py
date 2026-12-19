# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F1 proposals: what the robot's three recorded runs of 2026-12-16 show. Reads the public data pack only; no robot.

    python robot_runs.py

1. Was the body free at the start? The data pack's sideways model, r'' = w2r (r - balance point) + kr d(A - B)/dt, is fed with the recorded
   wheel speeds and started from the recorded lean and rate. Where the recording leaves that path, something else held or pushed the body.
2. The 2 s before each start: how still the body was.
3. The runs that stood, after their first 2 s: sway, wheels, rocking by band, how far the wheel wandered, heading.
"""
import csv
import gzip
import json
from pathlib import Path

import numpy as np

PACK = Path(__file__).resolve().parents[2] / "research" / "data-pack"
RUNS = PACK / "incoming" / "2026-12-16-a" / "runs"
SIDE = json.loads((PACK / "model" / "params.json").read_text())["nominal"]["side"]
W2R, KR, DT, FS, COUNTS = SIDE["w2r"], SIDE["kr"], 0.005, 200.0, 16.4


def run(name: str) -> dict:
    with gzip.open(RUNS / f"{name}.csv.gz", "rt", newline="") as f:
        rows = list(csv.DictReader(f))
    return {k: np.array([float(r[k]) for r in rows]) for k in rows[0]}


def band(x: np.ndarray, lo: float, hi: float) -> float:
    """rms of x between lo and hi Hz."""
    x = x - x.mean()
    window = np.hanning(len(x))
    spectrum, f = np.fft.rfft(x * window), np.fft.rfftfreq(len(x), 1 / FS)
    m = (f >= lo) & (f < hi)
    return float(np.sqrt(2 * (np.abs(spectrum[m]) ** 2).sum() / (window ** 2).sum() / len(x)))


def free_path(r: dict, k0: int, n: int, balance: float) -> float:
    """The lean n steps after step k0, had only gravity and the wheels acted."""
    lean, rate = r["roll"][k0], np.mean(r["gyro_roll"][k0 - 1:k0 + 2]) / COUNTS
    apart = r["fly_a"] - r["fly_b"]
    for k in range(k0, k0 + n):
        rate += (W2R * (lean - balance) + KR * (apart[k + 1] - apart[k]) / DT) * DT
        lean += rate * DT
    return float(lean)


def main() -> int:
    out = {}
    balance = {"2026-12-16-a-00": (3.0, 3.4, 3.8), "2026-12-16-a-01": (3.15,), "2026-12-16-a-02": (3.19,)}  # run 00: the three holds of that day; 01, 02: their own mean lean
    for name, points in balance.items():
        r = run(name)
        on = np.flatnonzero((np.abs(r["pwm_a"]) + np.abs(r["pwm_b"]) + np.abs(r["pwm_c"])) > 0)
        a, b = int(on[0]), int(on[-1]) + 1
        row = {"seconds_on": round((b - a) * DT, 2), "lean_at_start": round(float(r["roll"][a]), 2), "pitch_at_start": round(float(r["pitch"][a]), 2),
               "before": {"lean_moved_last_0.5_s": round(float(np.ptp(r["roll"][a - 100:a])), 2), "lean_moved_last_1_s": round(float(np.ptp(r["roll"][a - 200:a])), 2),
                          "rate_at_start_deg_s": round(float(r["gyro_roll"][a]) / COUNTS, 1),
                          "gyro_sd_deg_s": [round(float(r[g][a - 400:a].std()) / COUNTS, 2) for g in ("gyro_roll", "gyro_pitch", "gyro_yaw")]},
               "first_command": [int(r[c][a]) for c in ("pwm_a", "pwm_b", "pwm_c")],
               "pitch_rate_peak_first_0.5_s": round(float(np.abs(r["gyro_pitch"][a:a + 100]).max()) / COUNTS, 1),
               "wheels_at_0.5_s": [int(r["fly_a"][min(a + 100, b - 1)]), int(r["fly_b"][min(a + 100, b - 1)])], "free": []}
        for point in points:
            for start in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5):
                k0 = a + round(start * FS)
                if k0 + 30 >= b:
                    continue
                row["free"].append({"balance_point": point, "from_s": start, "recorded_after_0.15_s": round(float(r["roll"][k0 + 30]), 2),
                                    "free_path_after_0.15_s": round(free_path(r, k0, 30, point), 2)})
        if b - a > 1000:
            s = slice(a + 400, b - 100)
            place = np.cumsum(r["drive"][a:b])
            row["standing"] = {"lean_sd": round(float(r["roll"][s].std()), 3), "pitch_sd": round(float(r["pitch"][s].std()), 3),
                               "wheel_peak": [int(np.abs(r["fly_a"][a:b]).max()), int(np.abs(r["fly_b"][a:b]).max())],
                               "wheels_apart_mean": round(float(np.mean(r["fly_a"][s] - r["fly_b"][s])), 1),
                               "place_range_counts": int(np.ptp(place[400:])), "heading_range": round(float(np.ptp(r["yaw"][s])), 1),
                               "pitch_rate_2_7_hz": round(band(r["gyro_pitch"][s], 2, 7) / COUNTS, 2), "drive_command_2_7_hz": round(band(r["pwm_c"][s], 2, 7)),
                               "pitch_rate_2_7_hz_by_5_s": [round(band(r["gyro_pitch"][k:k + 1000], 2, 7) / COUNTS, 1) for k in range(a, b - 1000 + 1, 1000)]}
        out[name] = row
        print(name, json.dumps(row))
    results = Path(__file__).parent / "results"
    (results / "robot-runs.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
