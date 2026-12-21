"""How well the plant model predicts the flywheels and the heading from the recorded motor commands alone (open loop).

    python model_check.py   ->  ../results/model_check.md, ../results/model_check.json

For every run of the stock program, windows of 0.5 s start every 0.25 s while the motors are on. Each window starts from the
recorded flywheel speeds and turn rate, feeds the recorded commands (with the model's own delay) and compares the model's
flywheel speeds and heading change at the end with the recording. Roll and pitch are not compared: an upright pendulum
leaves any open-loop prediction within tenths of a second, so only a closed loop can judge them, and the closed loop needs
the robot's control law, which is not part of this pack.

The model was fitted on ten of these runs; four were held out and never used by any fit (marked below).
"""

from __future__ import annotations

import json
import sys

import numpy as np
from pack import GYRO_PER_DEG_S, ROOT, held_out, index, run

sys.path.insert(0, str(ROOT / "model"))
import dyn
import plant

HELD_OUT = held_out()
WINDOW = 100  # ticks (0.5 s)
STEP = 50


def side_params() -> dict:
    p = plant.load()["side"]
    return {k: (tuple(v) if isinstance(v, list) else float(v)) for k, v in p.items()}


def delayed(history: list[tuple[float, float]], lag: float, k: int) -> float:
    i = int(lag)
    f = lag - i
    return history[-1 - i][k] * (1 - f) + history[-2 - i][k] * f


def windows(r: dict, P: dict):
    on = np.flatnonzero(r["on"])
    first, last = int(on[0]) + 20, int(on[-1]) - WINDOW
    for k in range(first, last, STEP):
        if not r["on"][k:k + WINDOW].all():
            continue
        rise = P.get("rise", (0.0, 0.0))                             # the drivers let a command rise only so fast (dyn.driver)
        acts = [float(r["pwm_a"][k - 13]), float(r["pwm_b"][k - 13])]

        def through(j):
            for n, name in enumerate(("pwm_a", "pwm_b")):
                acts[n] = float(dyn.driver(np.float64(acts[n]), np.float64(r[name][j]), rise[n]))
            return acts[0], acts[1]
        hist = [through(j) for j in range(k - 12, k)]
        st = dict(sa=float(r["fly_a"][k]), sb=float(r["fly_b"][k]), r=0.0, wr=0.0, wy=float(r["gyro_yaw"][k]) / GYRO_PER_DEG_S, y=0.0)
        for j in range(k, k + WINDOW):
            hist.append(through(j))
            ua, ub = delayed(hist, P["lagf"], 0), delayed(hist, P["lagf"], 1)
            st = dyn.side_step(P, st, np.float64(ua), np.float64(ub), True, v=float(r["drive"][j]))
            st = {key: float(v) for key, v in st.items()}
        e = k + WINDOW
        yield (st["sa"], float(r["fly_a"][e]), st["sb"], float(r["fly_b"][e]), st["y"], float(r["yaw"][e] - r["yaw"][k]),
               float(r["fly_a"][k]), float(r["fly_b"][k]))


def r2(pred: np.ndarray, real: np.ndarray) -> float:
    return float(1 - ((pred - real) ** 2).sum() / ((real - real.mean()) ** 2).sum())


def main() -> None:
    P = side_params()
    rows, results = [], {}
    for m in index():
        if m["firmware"] != "stock":
            continue
        r = run(m["run"])
        if (r["on"].sum()) < 4 * WINDOW:
            continue
        w = np.array(list(windows(r, P)))
        if len(w) < 5:
            continue
        res = dict(windows=len(w), held_out=m["run"] in HELD_OUT,
                   fly_a=(r2(w[:, 0], w[:, 1]), float(np.sqrt(((w[:, 0] - w[:, 1]) ** 2).mean()))),
                   fly_b=(r2(w[:, 2], w[:, 3]), float(np.sqrt(((w[:, 2] - w[:, 3]) ** 2).mean()))),
                   heading=(r2(w[:, 4], w[:, 5]), float(np.sqrt(((w[:, 4] - w[:, 5]) ** 2).mean()))),
                   unchanged=(r2(w[:, 6], w[:, 1]), r2(w[:, 7], w[:, 3])))
        results[m["run"]] = res
        rows.append([m["run"], "held out" if res["held_out"] else "training", len(w),
                     f"{res['fly_a'][0]:.2f} ({res['fly_a'][1]:.1f})", f"{res['fly_b'][0]:.2f} ({res['fly_b'][1]:.1f})",
                     f"{res['unchanged'][0]:.2f}, {res['unchanged'][1]:.2f}",
                     f"{res['heading'][0]:.2f} ({res['heading'][1]:.2f})"])
    head = ["run", "fit", "windows", "flywheel A: r2 (rms)", "flywheel B: r2 (rms)", "baseline \"speed stays\": r2 A, B",
            "heading change: r2 (rms deg)"]
    text = ("# Plant model, open loop, 0.5 s ahead\n\n" + "| " + " | ".join(head) + " |\n|" + "---|" * len(head) + "\n" +
            "\n".join("| " + " | ".join(str(c) for c in row) + " |" for row in rows) +
            "\n\nFlywheel speeds in status-line units, heading in degrees. r2 = 1 - (squared error / variance of the recorded "
            "value over the windows). The baseline predicts that each flywheel keeps the speed it had at the start of the window; "
            "the model has to beat it to be of use. Heading r2 is low in runs without turns, where the heading hardly changes.\n")
    (ROOT / "results" / "model_check.md").write_text(text, encoding="utf-8")
    (ROOT / "results" / "model_check.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
