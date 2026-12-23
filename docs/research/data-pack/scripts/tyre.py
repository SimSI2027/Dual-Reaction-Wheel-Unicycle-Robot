# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How the tyre resists rolling (dyn.tyre) and holds the heading (dyn.patch): the two things the model lacked in 2.0.0's runs.

    python tyre.py                  # reads the 200 Hz runs (as motors.py), writes results/tyre.md and .json (half a minute)
    python tyre.py --out FOLDER     # also FOLDER/params.json and belt.json: the model with the numbers in ADOPTED

Rolling. The body's push that gravity does not explain is laid on: the encoder's speed through the drive train's spring (c), that speed itself
(cv), and Dahl's friction: a resistance that builds up over `reach` counts after every reversal and then stays. Least squares between 0.35 and
3.5 Hz, where the robot rocks, over whole runs; the error is that of each half of a run with the numbers of the other half.

Heading. The turn rate over 1.5 s from the reaction wheels' speeds and the encoder alone, the floor once as the model had it (Coulomb and viscous
friction) and once as a patch that twists like a spring, gives way after some degrees, and lets go of its twist while the wheel rolls. One steady
twisting push per run is fitted with it.

What this does not fit: ADOPTED's slow pushes ('unrest', deg/s2). They stand for what is still unexplained, and are set so that the simulated 2.0.0 rocks
as the robot did in the evening of 20 December (docs/firmware/history/S23-LOG.md, step 3).
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import sys
from pathlib import Path

import motors
import numpy as np
import pack
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import least_squares
from scipy.signal import butter, lfilter, sosfiltfilt

sys.path.insert(0, str(pack.ROOT / "model"))
import plant  # noqa: E402

T = pack.TICK
W2 = 49.4                                                    # 1/s2: how fast the body falls (params.json, w2)
REACHES = (4, 8, 12, 16, 20, 25, 30, 36, 45, 60, 90)
GROUPS = (("stock, 13 December", "2026-12-13", "2026-12-14"), ("1.0.0, 14 to 19 December", "2026-12-14", "2026-12-20"), ("2.0.0, 20 December", "2026-12-20", "2027"))
SPRING = {True: (17.4, .145), False: (21.0, .28)}            # Hz, damping: the evening's softer drive train, and before (drive_sway.py)
BURN, AHEAD = 160, 300                                       # ticks: to learn how far the patch is twisted, and predicted
FREE = ("kz", "most", "viscous", "kyv", "reach", "counts")
START, LEAST, MOST, SCALE = ((2.07, 60.0, 3.0, -2.0, 1.5, 150.0), (.5, 10.0, 0.0, -15.0, .2, 5.0), (4.0, 400.0, 15.0, 15.0, 8.0, 3000.0), (.3, 20.0, 1.5, 2.0, .7, 60.0))
# What the model takes: the heading from the fit over all runs together (the stock program's hold the fast spins), rounded; the rolling from 2.0.0's, whose wheel moves far enough
# to show where the resistance stops growing. c and cv as factors of what they were: the resistance now does what a large cv had to.
ADOPTED = {"tyre": [36.0, 25.0], "c": 0.98, "cv": 0.2, "patch": [202.0, 1.36, 170.0, 2.6, -25.0], "kz": 2.72, "kyv": -2.4, "unrest": [14.0, 16.0, 1.0]}


def band(x):
    return sosfiltfilt(butter(2, [.35, 3.5], "band", fs=1 / T, output="sos"), x)


def swayed(v, hz, damping):
    """dyn.sway() for a whole recording."""
    w = 2 * np.pi * hz
    wd = w * np.sqrt(1 - damping ** 2)
    e, c, s = np.exp(-damping * w * T), np.cos(wd * T), np.sin(wd * T)
    A = np.array([[e * (c + damping * w / wd * s), e * s / wd], [-e * w * w / wd * s, e * (c - damping * w / wd * s)]])
    return lfilter([1 - A[0, 0], -A[0, 1] * A[1, 0] - A[1, 1] * (1 - A[0, 0])], [1, -np.trace(A), np.linalg.det(A)], v)


def built_up(v, reach):
    """dyn.tyre(): how far the resistance is built up, counts."""
    z, out = 0.0, np.empty(len(v))
    for k, x in enumerate(v.tolist()):
        if x:
            end = reach if x > 0 else -reach
            z = end + (z - end) * np.exp(-abs(x) / reach)
        out[k] = z
    return out


def rolling(job) -> dict:
    name, v, gyro, lean = job
    y = band(gyro - W2 * np.cumsum(lean - lean.mean()) * T)
    base = [band(swayed(v, *SPRING[name > "2026-12-20-e"])), band(np.cumsum(v) * T)]
    half, out = len(y) // 2, {}
    for reach in (0, *REACHES):
        A = np.array(base + ([band(np.cumsum(built_up(v, reach)) * T)] if reach else [])).T
        first, second = slice(100, half), slice(half, len(y) - 100)
        e = [np.mean((y[q] - A[q] @ np.linalg.lstsq(A[p], y[p], rcond=None)[0]) ** 2) for p, q in ((first, second), (second, first))]
        out[reach] = (float(np.mean(e)), A.T @ A, A.T @ y, float(y @ y), len(y))
    return {"name": name, "fits": out}


def pooled(rows, reach) -> tuple[float, np.ndarray]:
    """RMS error with one set of numbers for all these runs, and the numbers"""
    A, b, yy, n = (sum(r["fits"][reach][k] for r in rows) for k in (1, 2, 3, 4))
    x = np.linalg.solve(A, b)
    return float(np.sqrt((yy - b @ x) / n)), x


def heading_windows(names, runs):
    parts, at = [], []
    for k, name in enumerate(names):
        r = runs[name]
        on = np.flatnonzero(r["on"])
        whole = lambda x: x + .5 * np.sign(x)                 # the reading is cut towards 0
        together = gaussian_filter1d(whole(r["fly_a"]) + whole(r["fly_b"]), 1.5)
        for a in range(on[0] + 300, on[-1] - 40 - BURN - AHEAD, 150):
            s = slice(a, a + BURN + AHEAD)
            parts.append((np.gradient(together[s]) / T, r["gyro_yaw"][s] / pack.GYRO_PER_DEG_S, r["drive"][s].astype(float)))
            at.append(k)
    return [np.array(x).T for x in zip(*parts)], np.array(at)


def predicted(p, twist, W, old=None):
    """Turn rate over AHEAD ticks. old: the model's side with cz, dz, czv instead of the patch."""
    push, rate, v = W
    h, z, wy, out = T / 2, np.zeros(push.shape[1]), rate[0], np.empty((AHEAD, push.shape[1]))
    kz, most, viscous, kyv, reach, counts = (old["kz"], old["cz"], old["dz"], old["kyv"], 1, 1) if old else p
    for k in range(BURN + AHEAD):
        wy = rate[k] if k < BURN else rate[BURN - 3:BURN].mean(0) if k == BURN else wy
        for _ in range(2):
            drive = -kz * push[k] + kyv * v[k] + twist
            if old:
                hold = most / (1 + old["czv"] * np.abs(v[k]))
                stuck = (np.abs(wy) < .5) & (np.abs(drive) < hold)
                new = wy + h * np.where(stuck, -wy / h, drive - hold * np.where(np.abs(wy) < .5, np.sign(drive), np.sign(wy)) - viscous * wy)
                wy = np.where((new * wy < 0) & (np.abs(drive) < hold), 0.0, new) if k >= BURN else wy
            else:
                z = (z + wy * h) / (1 + (np.abs(wy) / reach + np.abs(v[k]) / T / counts) * h)
                wy = (wy + h * (drive - most * z / reach)) / (1 + viscous * h) if k >= BURN else wy
        if k >= BURN:
            out[k - BURN] = wy
    return out


def heading_errors(e) -> tuple[float, float]:
    """RMS of the turn rate, and of the heading after 1.5 s"""
    return float(np.sqrt((e ** 2).mean())), float(np.sqrt(((e.sum(0) * T) ** 2).mean()))


def fit_heading(job):
    W, at, runs, weight = job
    n = len(FREE)

    def cost(q):
        e = predicted(q[:n], q[n:][at], W) - W[1][BURN:]
        way = np.cumsum(e, 0)[[59, 149, 299]] * T
        return np.concatenate([(np.clip(e[::5], -25, 25) * .3 * weight).ravel(), (3 * weight * np.clip(way, -15, 15)).ravel()])
    return least_squares(cost, np.r_[START, np.zeros(runs)], x_scale=np.r_[SCALE, np.full(runs, 3.0)], diff_step=.03, max_nfev=25,
                         bounds=(np.r_[LEAST, np.full(runs, -60.0)], np.r_[MOST, np.full(runs, 60.0)])).x


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, help="write the model with ADOPTED into this folder")
    args = ap.parse_args(argv)
    runs = {n: r for n, r in motors.recordings().items() if r["on"].sum() >= 2500}
    groups = {g: [n for n in runs if a <= n < b] for g, a, b in GROUPS}
    jobs = []
    for n, r in runs.items():
        on = np.flatnonzero(r["on"])
        s = slice(on[0] + 400, on[-1] - 60)
        jobs.append((n, r["drive"][s].astype(float), r["gyro_pitch"][s] / pack.GYRO_PER_DEG_S, r["pitch"][s]))
    new, both = groups[GROUPS[2][0]], [n for g in groups.values() for n in g]
    heading = {k: heading_windows(names, runs) for k, names in (("2.0.0 alone", new), ("all runs", both))}
    fits = []
    for k, (W, at) in heading.items():                        # each firmware counts the same, however long it stood
        names = new if k == "2.0.0 alone" else both
        group = np.array([next(g for g, ns in groups.items() if names[i] in ns) for i in at])
        weight = np.array([1 / np.sqrt((group == g).sum()) for g in group]) * np.sqrt(len(at) / len(set(group)))
        fits.append((W, at, len(names), weight))
    with multiprocessing.Pool() as pool:
        later = pool.map_async(fit_heading, fits, 1)
        rows = pool.map(rolling, jobs, 1)
        found = later.get()

    lines = ["# The tyre: how it resists rolling and holds the heading", "", "*Written by `scripts/tyre.py`; do not edit.*", "", f"{len(runs)} standing runs at 200 a second, 12.5 s or longer.", "",
             "## Rolling", "", "The unexplained push on the body front to back, 0.35 to 3.5 Hz, deg/s RMS, with one set of numbers per group. Resistance = `most` deg/s2, built up over `reach` counts after every reversal.", "",
             "| Runs | without | with | c | most, deg/s2 | reach, counts | error at every reach (" + ", ".join(map(str, REACHES)) + ") |", "|---|---|---|---|---|---|---|"]
    result: dict = {"rolling": {}, "heading": {}, "adopted": ADOPTED}
    for g, names in groups.items():
        mine = [r for r in rows if r["name"] in names]
        all_ = {reach: pooled(mine, reach) for reach in REACHES}
        reach = min(all_, key=lambda k: all_[k][0])
        e, x = all_[reach]
        result["rolling"][g] = {"without": pooled(mine, 0)[0], "with": e, "c": x[0], "most": -x[2] * reach, "reach": reach}
        lines.append(f"| {g} | {pooled(mine, 0)[0]:.2f} | {e:.2f} | {x[0]:.2f} | {-x[2] * reach:.0f} | {reach} | " + " ".join(f"{all_[k][0]:.2f}" for k in REACHES) + " |")
    lines += ["", "Each run with its own numbers, judged on its other half:", "", "| Run | without | with | reach |", "|---|---|---|---|"]
    for r in rows:
        if r["name"] >= "2026-12-14":
            reach = min(REACHES, key=lambda k: r["fits"][k][0])
            lines.append(f"| {r['name']} | {np.sqrt(r['fits'][0][0]):.2f} | {np.sqrt(r['fits'][reach][0]):.2f} | {reach} |")
    side = plant.load()["side"]
    lines += ["", "## Heading", "", "Errors: turn rate over 1.5 s, deg/s, and the heading after it, deg (RMS). \"Before\": the model with Coulomb and viscous friction.", "",
              "| Runs, fitted on | kz | most, deg/s2 | reach, deg | counts | viscous | kyv | error | before |", "|---|---|---|---|---|---|---|---|---|"]
    old = {**side, "kz": 2.07, "kyv": -2.03}
    for (k, (W, at)), q in zip(heading.items(), found):
        n, names = len(FREE), new if k == "2.0.0 alone" else both
        e, b = heading_errors(predicted(q[:n], q[n:][at], W) - W[1][BURN:]), heading_errors(predicted(None, 0.0, W, old) - W[1][BURN:])
        p = dict(zip(FREE, q[:n]))
        twist = {name: round(float(x), 1) for name, x in zip(names, q[n:])}
        result["heading"][k] = {**{a: round(float(x), 3) for a, x in p.items()}, "twist": twist, "error": e, "before": b}
        if k == "all runs":
            by = np.array([next(g for g, ns in groups.items() if names[i] in ns) for i in at])
            new_e, old_e = predicted(q[:n], q[n:][at], W) - W[1][BURN:], predicted(None, 0.0, W, old) - W[1][BURN:]
            parts = {g: (heading_errors(new_e[:, by == g]), heading_errors(old_e[:, by == g])) for g in groups}
        lines.append(f"| {k} | {p['kz']:.2f} | {p['most']:.0f} | {p['reach']:.2f} | {p['counts']:.0f} | {p['viscous']:.2f} | {p['kyv']:.1f} | {e[0]:.2f}, {e[1]:.2f} | {b[0]:.2f}, {b[1]:.2f} |")
    twist = result["heading"]["all runs"]["twist"]
    lines += ["", "The fit over all runs, group by group: " + "; ".join(f"{g} {a[0]:.2f}, {a[1]:.2f} (before {b[0]:.2f}, {b[1]:.2f})" for g, (a, b) in parts.items()) + ".", "",
              "The steady twisting push in it, deg/s2: " + "; ".join(f"{g} " + ", ".join(f"{twist[n]:+.0f}" for n in ns) for g, ns in groups.items()) + ".", "",
              "A wheel that stands holds such a push for good. One that rolls to and fro lets go a little with every count, and the heading creeps: 2.0.0's drift of up to 0.35 deg/s. What pushes is open (the USB cable, the "
              "floor, a wheel that leans while it rolls); it was there, and always the same way, in every run of the evening of 20 December; before, it was weaker and went either way.", "",
              "## What the model takes", "", "```json", json.dumps(ADOPTED), "```", "",
              "`unrest` is not fitted here: slow pushes of so many deg/s2 front to back and sideways, below about 1 Hz, for what is still unexplained (docs/firmware/history/S23-LOG.md, step 3).", ""]
    text = "\n".join(lines)
    (pack.ROOT / "results" / "tyre.md").write_text(text, encoding="utf-8", newline="\n")
    (pack.ROOT / "results" / "tyre.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(text)
    if args.out:
        write(args.out)
    return 0


def write(out) -> None:
    """The model's files with ADOPTED in them. Files that have it already stay as they are."""
    out.mkdir(parents=True, exist_ok=True)
    for name in ("params.json", "belt.json"):
        model = json.loads((plant.NUMBERS / name).read_text(encoding="utf-8"))
        nominal = model["nominal"]["side"]["kz"] if name == "params.json" else 0
        for v in [model["nominal"], *model["spread"]]:
            if name == "params.json" and "patch" not in v["side"]:
                v["side"].update(kz=round(ADOPTED["kz"] * v["side"]["kz"] / nominal, 4), kyv=ADOPTED["kyv"], patch=ADOPTED["patch"])
                v["sense"]["unrest"] = ADOPTED["unrest"]
            elif name == "belt.json" and "tyre" not in v:
                v.update(c=round(v["c"] * ADOPTED["c"], 4), cv=round(v["cv"] * ADOPTED["cv"], 3), tyre=ADOPTED["tyre"])
        if name == "belt.json" and "tyre.py" not in model["about"]:
            model["about"] += " 'tyre' (deg/s2, counts), and 'c' and 'cv' with it: dyn.tyre(), by scripts/tyre.py (2026-12-21)."
        (out / name).write_text(json.dumps(model, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
