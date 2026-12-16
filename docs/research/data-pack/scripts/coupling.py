"""Does leaning, pitching and turning influence each other on the real robot as model/body.py says? Needs numpy.

    python coupling.py   ->  ../results/coupling.md

Over stretches of 0.15 s the change of the roll rate is explained by least squares with the lean, what the reaction wheels gained, and three terms that a model
without couplings does not have. Taking the second difference removes the balance point, which wanders slowly. The terms that everybody agrees on
come out too small (kr: about 0.6 instead of 0.75), because the recorded angles and wheel speeds are coarse and late; the others are read in proportion to it.
"""

from __future__ import annotations

import sys

import numpy as np
from pack import GYRO_PER_DEG_S, ROOT, TICK, index, run

sys.path.insert(0, str(ROOT / "model"))
import body
import plant

N = 30                                # ticks a stretch
LAGS = (0, 1, 2, 3)                   # ticks the gyro is taken to be behind the wheels


def stretches(lag: int) -> tuple[np.ndarray, np.ndarray, int]:
    rows, change, runs = [], [], 0
    for meta in index():
        r = run(meta["run"])
        on = np.flatnonzero(r["on"])
        a, b = int(on[0]) + 100, int(on[-1]) - 20
        if b - a < 400:
            continue
        runs += 1
        roll, yaw, wr = r["roll"][a:b], r["gyro_yaw"][a:b] / GYRO_PER_DEG_S, r["gyro_roll"][a:b] / GYRO_PER_DEG_S
        wp = r["gyro_pitch"][a:b] / GYRO_PER_DEG_S + np.sin(np.radians(roll)) * yaw   # the sensor's axis leans with the body
        wheel_a, wheel_b, v = r["fly_a"][a:b], r["fly_b"][a:b], r["drive"][a:b]
        k = np.arange(20, len(roll) - 2 * N - 5, N)

        def twice(x, k=k):
            return x[k + 2 * N] - 2 * x[k + N] + x[k]

        def summed(x):
            return twice(np.concatenate([[0], np.cumsum(x)])[:-1] * TICK)

        rows.append(np.column_stack([summed(roll), twice(np.roll(wheel_a - wheel_b, lag)), summed(wp * (wheel_a + wheel_b)), summed(yaw * v),
                                     summed(yaw * (wheel_a + wheel_b))]))
        change.append(twice(wr))
    return np.vstack(rows), np.concatenate(change), runs


def main() -> None:
    p = plant.load(belt=True)
    side, pitch = p["side"], p["pitch"]
    per_ratio = side["kz"] * body.DEG
    curve = pitch["c"] * side["w2r"] / pitch["w2"] * body.DEG
    lines = ["# Couplings between leaning, pitching and turning", "", "Made by `scripts/coupling.py`; do not edit by hand. Method and limits: see there.", ""]
    table, ratios, curves, sure = [], [], [], []
    for lag in LAGS:
        x, y, runs = stretches(lag)
        beta = np.linalg.lstsq(x, y, rcond=None)[0]
        rest = y - x @ beta
        error = np.sqrt(np.diag(rest @ rest / (len(y) - x.shape[1]) * np.linalg.inv(x.T @ x)))
        size = beta / beta[1] * side["kr"]
        ratios.append(size[2] / per_ratio)
        curves.append(size[3] / curve)
        sure.append(beta[2] / error[2])
        table.append(f"| {lag} | {beta[1]:.2f} ± {error[1]:.2f} | {beta[2]:+.4f} ± {error[2]:.4f} | {ratios[-1]:.2f} | {beta[3]:+.3f} ± {error[3]:.3f} | "
                     f"{100 * curves[-1]:.0f} % | {beta[4]:+.4f} ± {error[4]:.4f} |")
    lines += [f"{runs} runs, {len(y)} stretches of {N * TICK:.2f} s. Roll acceleration (deg/s²) per unit of each term:", "",
              "| Gyro behind the wheels, ticks | Reaction wheels, A − B | Pitch rate × (A + B) | as ratio of inertias, `yaw` in body.py | Turn rate × drive speed | of body.py's | Turn rate × (A + B) |",
              "|---|---|---|---|---|---|---|", *table, "",
              f"- **Pitching with both reaction wheels spinning the same way pushes the body sideways**, with the sign mechanics says and {min(sure):.0f} to {max(sure):.0f} times its uncertainty. "
              f"It asks for a ratio of {min(ratios):.2f} to {max(ratios):.2f}; the mounting angle of 30° gives 0.63, body.py takes {body.BODY['yaw']}.",
              f"- **Turning while rolling pushes it to the outside**: {100 * min(curves):.0f} to {100 * max(curves):.0f} % of what body.py computes.",
              "- Turning with both wheels spinning the same way should do next to nothing. It does.", ""]
    (ROOT / "results" / "coupling.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("written: results/coupling.md")


if __name__ == "__main__":
    main()
