# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""What turns the robot, and what its turning does to its idea of upright, from bench day 6's 200 Hz runs. No robot, nothing is sent.

    python turning.py [--out ../results/turning.md] [--adopt]          # --adopt: ADOPTED goes into model/params.json and belt.json

1. The sensor. In a turn about the vertical the gyro's roll and pitch axes read nothing if they are level. What the accelerometer had to take back for each degree
   turned says how far from level they are; the accelerometer's own angles say something else. The difference is the misfit the firmware corrects since 2.0.3.
2. The heading. Two-second windows: from the measured wheel speeds alone, how does the body turn? Tyre as in tyre.py (a spring that lets go as the wheel rolls),
   plus a push that goes with the rolling speed (kyv) and one steady push for each run.
3. What is left of the push, window by window: how large, and is it a wound-up cable? That would push against the winding.
"""

from __future__ import annotations

import argparse
import csv
import json
import multiprocessing
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import motors  # noqa: E402

DT, COUNTS = 0.005, 16.4
SESSIONS = ("2026-12-21-a", "2026-12-21-b")
ADOPTED = {"kz": 2.6, "kyv": -18.0, "patch": [405.0, 3.3, 64.0, 2.2, 20.0], "unrest": [5.0, 8.0, 2.5], "wander": [5.0, 15.0, 0.04], "tilt": [2.2, -0.5], "tyre": [60.0, 30.0, 4.0]}
BURN, AHEAD, STEP = 120, 400, 150          # ticks: the tyre's state settles on the measured rate, then the model runs by itself
NOW = (2.72, 202.0, 1.36, 170.0, 2.6, -2.4)  # kz, most, reach, counts, viscous, kyv: tyre.py's, until S25


def runs() -> dict[str, dict]:
    out = {}
    for session in SESSIONS:
        folder = HERE.parent / "incoming" / session / "runs"
        for meta in csv.DictReader((folder / "index.csv").read_text("utf-8").splitlines()):
            r = motors.read(folder / (meta["run"] + ".csv.gz"))
            if len(r["t"]) > 10000:
                r["heading"] = np.degrees(np.unwrap(np.radians(np.nan_to_num(r["yaw"]))))
                out[meta["run"]] = r
    return out


def taken_back(r) -> tuple[np.ndarray, np.ndarray]:
    """Roll and pitch the filter took from the accelerometer in each tick, deg: the logged angles against the logged rates."""
    roll, pitch = np.radians(r["roll"]), np.radians(r["pitch"])
    up = np.array([np.sin(pitch) * np.cos(roll), np.sin(roll), np.cos(pitch) * np.cos(roll)]).T
    w = np.array([r["gyro_roll"], -r["gyro_pitch"], r["gyro_yaw"]]).T * np.radians(1 / COUNTS) * DT
    d = np.cross(up[:-1], w[1:])
    went = up[:-1] + d + 0.5 * np.cross(d, w[1:])
    went /= np.linalg.norm(went, axis=1)[:, None]
    dr = np.r_[0, r["roll"][1:] - np.degrees(np.arcsin(np.clip(went[:, 1], -1, 1)))]
    dp = np.r_[0, r["pitch"][1:] - np.degrees(np.arctan2(went[:, 0], went[:, 2]))]
    gap = np.r_[False, np.diff(r["t"]) > 0.0051]
    dr[gap] = dp[gap] = 0
    return np.nan_to_num(dr), np.nan_to_num(dp)


def misfit(r) -> tuple[list[float], list[float]]:
    """How far the axis the body turns about leans in the gyro's frame, sideways and to the front, deg, each with its error; and what the accelerometer says."""
    on = np.flatnonzero(r["on"])
    k = slice(on[0] + 200, on[-1] - 400)
    dr, dp = (x[k] for x in taken_back(r))
    fast = np.abs(r["gyro_yaw"][k]) >= 82            # the firmware's two pulls and biases (attitude.c, 2.0.2)
    turned = np.cumsum(r["gyro_yaw"][k]) / COUNTS * DT
    by_pitch = np.cumsum(r["gyro_pitch"][k] / COUNTS * DT - 0.05 * np.cumsum(dp) * DT)
    by_roll = np.cumsum(r["gyro_roll"][k] / COUNTS * DT - np.cumsum(np.where(fast, 0.05, 0.0125) * dr) * DT)
    felt = r["pitch"][k] + dp / (0.2 * DT), r["roll"][k] + dr / (np.where(fast, 0.2, 0.8) * DT)
    n, t, out = 400, np.arange(len(turned)) * DT, []
    mean = lambda x: x[: len(x) // n * n].reshape(-1, n).mean(1)  # noqa: E731
    for accel, gyro, sign in ((felt[0], by_pitch, 1), (felt[1], by_roll, -1)):
        y, s = mean(accel - gyro), mean(t)
        a = np.c_[mean(turned), np.ones(len(s)), s, s**2, s**3]   # the gyro's own drift is a slow curve
        q = np.linalg.lstsq(a, y, rcond=None)[0]
        e = y - a @ q
        again = max(0.0, np.corrcoef(e[1:], e[:-1])[0, 1])
        out.append((sign * float(np.degrees(q[0])), float(np.degrees(np.sqrt(e.var() * (1 + again) / (1 - again) * np.linalg.inv(a.T @ a)[0, 0])))))
    says = [float(r["roll"][k].mean()), float(r["pitch"][k].mean())]
    return [x for pair in out for x in pair], says


def windows(rs):
    parts, at = [], []
    for n, r in enumerate(rs.values()):
        on, whole = np.flatnonzero(r["on"]), lambda x: x + 0.5 * np.sign(x)
        together = gaussian_filter1d(whole(np.nan_to_num(r["fly_a"])) + whole(np.nan_to_num(r["fly_b"])), 1.5)
        gaps = np.r_[0, np.diff(r["t"]) > 0.0051].cumsum()
        for a in range(on[0] + 300, on[-1] - 40 - BURN - AHEAD, STEP):
            s = slice(a, a + BURN + AHEAD)
            if gaps[s.stop] - gaps[a] <= 3:
                parts.append((np.gradient(together[s]) / DT, r["gyro_yaw"][s] / COUNTS, r["drive"][s].astype(float), r["heading"][s] - r["heading"][on[0]]))
                at.append(n)
    return [np.array(x).T for x in zip(*parts)], np.array(at)


def ahead(q, twist, push, rate, v) -> np.ndarray:
    kz, most, reach, counts, viscous, kyv = q
    h, z, out, w = DT / 2, np.zeros(push.shape[1]), np.empty((AHEAD, push.shape[1])), rate[0]
    for k in range(BURN + AHEAD):
        w = rate[k] if k < BURN else rate[BURN - 3:BURN].mean(0) if k == BURN else w
        d = -kz * push[k] + kyv * v[k] + twist
        for _ in range(2):
            z = (z + w * h) / (1 + (np.abs(w) / reach + np.abs(v[k]) / DT / counts) * h)
            if k >= BURN:
                w = (w + h * (d - most * z / reach)) / (1 + viscous * h)
        if k >= BURN:
            out[k - BURN] = w
    return out


def fit(job):
    """with_v False: the same without the push that goes with rolling"""
    (push, rate, v, _), at, with_v = job
    n = at.max() + 1

    def cost(q):
        e = ahead(q[:6] * [1, 1, 1, 1, 1, with_v], q[6:][at], push, rate, v) - rate[BURN:]
        way = np.cumsum(e, 0)[[79, 199, 399]] * DT
        return np.concatenate([(np.clip(e[::8], -25, 25) * 0.3).ravel(), (3 * np.clip(way, -20, 20)).ravel(), q[6:] / 3])
    s = least_squares(cost, np.r_[2.6, 300, 2.5, 90, 3, -15, np.zeros(n)], x_scale=np.r_[0.3, 30, 0.5, 40, 1, 4, np.full(n, 8.0)], diff_step=0.02, max_nfev=25,
                      bounds=(np.r_[0.5, 5, 0.1, 3, 0, -60, np.full(n, -150)], np.r_[5, 1500, 12, 5000, 25, 20, np.full(n, 150)]))
    return s.x


def adopt() -> None:
    for name in ("params.json", "belt.json"):
        path = HERE.parent / "model" / name
        model = json.loads(path.read_text("utf-8"))
        nominal = model["nominal"]["side"]["kz"] if name == "params.json" else 0
        for v in [model["nominal"], *model["spread"]]:
            if name == "belt.json":
                v["tyre"] = ADOPTED["tyre"]
                continue
            v["side"].update(kz=round(ADOPTED["kz"] * v["side"]["kz"] / nominal, 4), kyv=ADOPTED["kyv"], patch=ADOPTED["patch"])
            v["sense"].update(unrest=ADOPTED["unrest"], wander=ADOPTED["wander"], tilt=ADOPTED["tilt"])
        path.write_text(json.dumps(model, indent=1) + "\n", "utf-8", newline="\n")


def errors(e) -> str:
    return f"{np.sqrt((e**2).mean()):.2f}, {np.sqrt(((e.sum(0) * DT) ** 2).mean()):.2f}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=HERE.parent / "results/turning.md")
    parser.add_argument("--adopt", action="store_true")
    args = parser.parse_args(argv)
    if args.adopt:
        adopt()
    rs = runs()
    lines = ["# What turns the robot, and what turning does to its idea of upright", "", "*Written by `scripts/turning.py`; do not edit.*", "",
             "Bench day 6, firmware 2.0.2, the three runs of the test pattern, 200 a second.", "", "## The two halves of the sensor do not agree about upright", "",
             "| Run | axis of turning in the gyro's frame, to the left, ° | the accelerometer says | misfit | to the front, ° | the accelerometer says | misfit |", "|---|---|---|---|---|---|---|"]
    for name, r in rs.items():
        (left, e1, front, e2), says = misfit(r)
        lines.append(f"| {name} | {left:.2f} ± {e1:.2f} | {says[0]:.2f} | **{says[0] - left:.2f}** | {front:.2f} ± {e2:.2f} | {says[1]:.2f} | **{says[1] - front:.2f}** |")
    lines += ["", "Balancing, the body turns about the vertical through its wheel's contact. An MPU6050's accelerometer zero may be 50 mg off, 2.9°; its gyro may have 2 % of cross-axis "
              "error, 1.1°. Which of the two it is does not matter: turning the gyro's rates by the misfit makes them agree. Without that every degree turned adds 0.04° of false pitch, "
              "the drive wheel rolls after it, and where it rolls the floor holds less.", ""]
    w, at = windows(rs)
    push, rate, v, heading = w
    with multiprocessing.Pool(2) as pool:
        plain, best = pool.map(fit, [(w, at, 0), (w, at, 1)])
    now = ahead(NOW, np.full(len(at), -25.0), push, rate, v) - rate[BURN:]
    lines += ["## The heading", "", f"{len(at)} windows, two seconds ahead. Errors: turn rate, deg/s, and heading after the two seconds, deg (RMS).", "",
              "| Model | kz | most, deg/s2 | reach, deg | counts | viscous | kyv | steady push for each run, deg/s2 | error |", "|---|---|---|---|---|---|---|---|---|",
              "| until S25 | " + " | ".join(f"{x:g}" for x in NOW) + f" | -25 | {errors(now)} |"]
    for name, q in (("fitted, no push from rolling", plain * np.r_[1, 1, 1, 1, 1, 0, np.ones(len(rs))]), ("**fitted**", best)):
        e = ahead(q[:6], q[6:][at], push, rate, v) - rate[BURN:]
        lines.append(f"| {name} | " + " | ".join(f"{x:.1f}" for x in q[:6]) + " | " + ", ".join(f"{x:+.0f}" for x in q[6:]) + f" | {errors(e)} |")
    lines += ["", "`kyv`: deg/s2 for every count a tick the wheel rolls. Rolling forward turns the body to the right, backward to the left. A drive of 1 s reaches 9 counts a tick: some 160 deg/s2, "
              "as much as both reaction wheels give at 60 units/s2, and the rolling tyre holds little against it.", ""]
    low, high, real = np.full(len(at), -400.0), np.full(len(at), 400.0), rate[BURN:].sum(0)
    for _ in range(12):
        middle = (low + high) / 2
        less = ahead(best[:6], middle, push, rate, v).sum(0) < real
        low, high = np.where(less, middle, low), np.where(less, high, middle)
    twist = (low + high) / 2
    lines += ["## What is left", "", "The push each window needs to end where the robot did, deg/s2, and how it goes with the way the cable was wound up:", "",
              "| Run | mean | scatter | standing still or nearly | rolling faster than 2 counts a tick | for 100° more to the left |", "|---|---|---|---|---|---|"]
    fast = np.abs(v[BURN:]).mean(0) > 2
    for n, name in enumerate(rs):
        k = at == n
        wound = np.polyfit(heading[BURN][k & ~fast] / 100, twist[k & ~fast], 1)[0]
        lines.append(f"| {name} | {twist[k].mean():+.0f} | {twist[k].std():.0f} | {twist[k & ~fast].std():.0f} | {twist[k & fast].std():.0f} | {wound:+.0f} |")
    lines += ["", "A wound-up cable would push back: less for more to the left. It does not show. A cable that drags now and then could still be a part of the scatter; the runs of bench day 7 without it will tell.", "",
              "## What the model takes", "", "```json", json.dumps(ADOPTED), "```", "",
              "`tilt` is the misfit. `wander`: a push that wanders about the vertical, 5 deg/s2 and 15 more for each count a tick, over about 4 s: chosen from the scatter above, not fitted. "
              "`unrest` (slow pushes: deg/s2 front to back, sideways, and up to how many Hz) was 14, 16 and 1 (S23): with that a simulated 2.0.2 rolled to and fro over 480 counts in the first nine "
              "seconds, the robot over 78 to 215. Chosen by playing 2.0.2 against 16 calm stretches of 9 s of the real runs. "
              "`tyre` (what resists rolling, tyre.md had 36 over 25 counts): 60 over 30 counts standing, and half of it at 4 counts a tick. Standing needs that much, and the "
              "pattern's drives went as far as they did (2800 counts) only with less than half of it.", ""]
    text = "\n".join(lines)
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    args.out.write_text(text, "utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
