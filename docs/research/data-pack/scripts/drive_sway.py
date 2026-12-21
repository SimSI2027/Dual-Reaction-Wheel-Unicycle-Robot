# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How the body answers the drive, front to back: the pitch gyro per count of encoder speed over frequency, and the springy drive train fitted to it.

    python drive_sway.py                 # reads the 200 Hz runs (as motors.py), writes results/drive_sway.md and .json (15 s)
    python drive_sway.py --out FOLDER    # also FOLDER/belt.json: the model's belt numbers with 'sway' and the new 'c'
    python drive_sway.py --quick         # every third piece, nothing written

The model had the drive's push reach the body from the wheel behind the belt's slack, through a plain lag (dyn.belt_step). The recordings say
otherwise: per count of encoder speed the pitch gyro answers 2.4 times as strongly at 15 Hz as at 5 Hz, and hardly at 30 Hz, in every firmware's
runs; and the slack that the encoder shows is none for the body. So here the recorded encoder speed drives the body's own equation
    d(rate)/dt = w2 * lean + c * d(felt)/dt + cv * felt
in pieces of a quarter of a second, each from its recorded state, and `felt` is tried three ways:
    A  as the model had it: the wheel behind the slack, then a lag;
    B  the encoder speed through a second-order answer (Hz, damping ratio): dyn.sway();
    C  the wheel behind a slack of its own size through that answer.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pack
from scipy.optimize import least_squares

import motors

sys.path.insert(0, str(pack.ROOT / "model"))
import plant  # noqa: E402

DT, BEFORE, AHEAD = pack.TICK, 40, 50   # ticks of encoder speed before a piece (the answer has a past), and predicted
SKIP, TAIL = 600, 200                   # ticks after the start and before the end of a run that are left out
BANDS = ((2, 4), (4, 6), (6, 8), (8, 10), (10, 12), (12, 14), (14, 16), (16, 18), (18, 22), (22, 28), (28, 36))
GROUPS = ("stock, 13 December", "1.0.0, 14 to 16 December", "1.0.0, 19 and 20 December", "2.0.0, 20 December")


def group(name: str, r: dict) -> str:
    if r["firmware"].startswith("open"):
        return GROUPS[3]
    if r["firmware"].startswith("stock"):
        return GROUPS[0]
    return GROUPS[2] if name.startswith(("2026-12-19", "2026-12-20")) else GROUPS[1]


def standing(r: dict) -> slice | None:
    on = np.flatnonzero(r["on"])
    return slice(on[0] + SKIP, on[-1] - TAIL) if len(on) >= SKIP + TAIL + 800 else None


def answer(runs: list[dict]) -> list[tuple[int, int, float, float, float]]:
    """(from Hz, to Hz, deg/s of pitch rate per count a tick, its phase in deg, coherence) from Welch spectra, one second a piece."""
    n = 200
    w, f = np.hanning(n), np.fft.rfftfreq(n, DT)
    sxy, sxx, syy = np.zeros(len(f), complex), np.zeros(len(f)), np.zeros(len(f))
    for r in runs:
        part = standing(r)
        x, y = r["drive"][part].astype(float), r["gyro_pitch"][part] / pack.GYRO_PER_DEG_S
        for k in range(0, len(x) - n + 1, n // 2):
            a, b = np.fft.rfft((x[k:k + n] - x[k:k + n].mean()) * w), np.fft.rfft((y[k:k + n] - y[k:k + n].mean()) * w)
            sxy += np.conj(a) * b
            sxx += np.abs(a) ** 2
            syy += np.abs(b) ** 2
    out = []
    for lo, hi in BANDS:
        m = (f >= lo) & (f < hi)
        h = sxy[m].sum() / sxx[m].sum()
        out.append((lo, hi, float(abs(h)), float(np.degrees(np.angle(h))), float(abs(sxy[m].sum()) ** 2 / (sxx[m].sum() * syy[m].sum()))))
    return out


def pieces(runs: list[dict], every: int) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """(encoder speed, pitch rate in deg/s, lean from the run's mean) for BEFORE + AHEAD ticks each."""
    out = []
    for r in runs:
        part = standing(r)
        mean = r["pitch"][part].mean()
        for k in range(part.start, part.stop - AHEAD, AHEAD * every):
            sl = slice(k - BEFORE, k + AHEAD)
            out.append((r["drive"][sl].astype(float), r["gyro_pitch"][sl] / pack.GYRO_PER_DEG_S, r["pitch"][sl] - mean))
    return out


def wheel(v: np.ndarray, slack: float, coast: float) -> np.ndarray:
    gap, vm, out = 0.0, 0.0, []
    for x in v:
        vm *= math.exp(-DT / coast)
        gap += x - vm
        over = gap - math.copysign(slack / 2, gap) if abs(gap) > slack / 2 else 0.0
        vm += over
        gap -= over
        out.append(vm)
    return np.array(out)


def lagged(x: np.ndarray, tc: float) -> np.ndarray:
    y, out, a = 0.0, [], 1 - math.exp(-DT / max(tc, 1e-5))
    for v in x:
        y += (v - y) * a
        out.append(y)
    return np.array(out)


def swayed(x: np.ndarray, hz: float, damping: float) -> np.ndarray:
    """dyn.sway(), a tick at a time."""
    w = 2 * math.pi * hz
    wd = w * math.sqrt(max(1 - damping * damping, 1e-9))
    e, c, s = math.exp(-damping * w * DT), math.cos(wd * DT), math.sin(wd * DT)
    y = dy = 0.0
    out = []
    for v in x:
        a, b = y - v, dy
        y, dy = v + e * (a * c + (b + damping * w * a) / wd * s), e * (b * c - (w * w * a + damping * w * b) / wd * s)
        out.append(y)
    return np.array(out)


def told(piece, felt: np.ndarray, c: float, P: dict) -> np.ndarray:
    """The model's pitch rate less the gyro's, over the piece. The gyro is read about a tick late."""
    _v, gyro, lean = piece
    k = np.arange(BEFORE, BEFORE + AHEAD)
    om = gyro[BEFORE] + np.cumsum((P["w2"] * lean[k] + c * (felt[k] - felt[k - 1]) / DT + P["cv"] * felt[k]) * DT)
    return om[:-1] - gyro[BEFORE + 1:]


def rms(ps, make, c: float, P: dict) -> float:
    e = np.concatenate([told(p, make(p[0]), c, P) for p in ps])
    return float(math.sqrt(np.mean(e * e)))


def fit(ps, P: dict, with_slack: bool) -> np.ndarray:
    def make(x):
        return (lambda v: swayed(wheel(v, x[3], P["coast"]), x[0], x[1])) if with_slack else (lambda v: swayed(v, x[0], x[1]))

    def residuals(x):
        return np.concatenate([told(p, make(x)(p[0]), x[2], P) for p in ps])
    start, lo, hi = [20.0, 0.2, P["c"]], [8.0, 0.03, -20.0], [40.0, 2.0, -1.0]
    if with_slack:
        start, lo, hi = [*start, P["slack"]], [*lo, 0.0], [*hi, 20.0]
    return least_squares(residuals, start, bounds=(lo, hi), diff_step=0.02).x


def report(quick: bool, out: Path | None) -> str:
    P = plant.load("nominal", belt=True)["pitch"]
    P = {k: v for k, v in P.items() if k != "sway"}
    runs = {name: r for name, r in motors.recordings().items() if standing(r) is not None}
    by = {g: [r for name, r in runs.items() if group(name, r) == g] for g in GROUPS}
    every = 9 if quick else 3
    data = {g: pieces(rs, every) for g, rs in by.items()}
    everything = [p for ps in data.values() for p in ps][::2]

    lines = ["# Front to back: how the body answers the drive", "",
             "*Written by `scripts/drive_sway.py`; do not edit.*", "",
             f"{len(runs)} runs recorded at 200 a second in which the robot stood for 8 s or more: " + ", ".join(f"{len(by[g])} {g}" for g in GROUPS) + ".", "",
             "## The pitch gyro per count of encoder speed", "",
             "Deg/s of pitch rate at the sensor per count a tick of the drive encoder, and its phase (180 deg: the body tips against the wheel). A rigid body "
             f"on the model's drive would show the model's `c` ({P['c']:.2f}) at every frequency above the body's own slow falling.", "",
             "| Hz | " + " | ".join(GROUPS) + " |", "|---|" + "---|" * len(GROUPS)]
    answers = {g: answer(by[g]) for g in GROUPS}
    for k, (lo, hi) in enumerate(BANDS):
        lines.append(f"| {lo} to {hi} | " + " | ".join(f"{answers[g][k][2]:.1f} at {answers[g][k][3]:+.0f} deg ({answers[g][k][4]:.2f})" for g in GROUPS) + " |")
    lines += ["", "In brackets the coherence: 1 means the gyro follows the encoder exactly. The same curve under three firmwares with different control laws: "
              "it belongs to the robot. It rises to 2.4 times its low value near 15 to 20 Hz and is gone above 30: the drive train is springy.", ""]

    a = lambda v: lagged(wheel(v, P["slack"], P["coast"]), P["stretch"])
    b, c = fit(everything, P, False), fit(everything, P, True)
    make_b, make_c = (lambda v: swayed(v, b[0], b[1])), (lambda v: swayed(wheel(v, c[3], P["coast"]), c[0], c[1]))
    lines += ["## Three ways to pass the drive's motion on to the body", "",
              "The error of the model's pitch rate a quarter of a second ahead, deg/s RMS, when the recorded encoder speed drives it.", "",
              "| | " + " | ".join(GROUPS) + " |", "|---|" + "---|" * len(GROUPS),
              "| the gyro's own change in a piece | " + " | ".join(f"{float(np.concatenate([p[1][BEFORE:] - p[1][BEFORE] for p in data[g]]).std()):.1f}" for g in GROUPS) + " |",
              f"| A: the model before (slack {P['slack']:.1f} counts, lag {1000 * P['stretch']:.0f} ms, c {P['c']:.2f}) | " + " | ".join(f"{rms(data[g], a, P['c'], P):.2f}" for g in GROUPS) + " |",
              f"| B: encoder speed through {b[0]:.1f} Hz, damping {b[1]:.2f}, c {b[2]:.2f} | " + " | ".join(f"{rms(data[g], make_b, b[2], P):.2f}" for g in GROUPS) + " |",
              f"| C: as B behind a slack of its own: {c[0]:.1f} Hz, {c[1]:.2f}, c {c[2]:.2f}, slack {c[3]:.1f} counts | " + " | ".join(f"{rms(data[g], make_c, c[2], P):.2f}" for g in GROUPS) + " |", "",
              f"B halves the error on 2.0.0's runs and is better on every other group. C finds a slack of {c[3]:.1f} counts where the encoder shows {P['slack']:.1f}: "
              "for the body there is next to none, so the model takes B. The slack stays what it was for the wheel's own motion (how far the robot rolls).", "",
              "## Each group by itself", "", "| Runs | Hz | Damping | c | Error, deg/s |", "|---|---|---|---|---|"]
    each = {}
    for g in GROUPS:
        x = fit(data[g], P, False)
        each[g] = [float(v) for v in x]
        lines.append(f"| {g} | {x[0]:.1f} | {x[1]:.2f} | {x[2]:.2f} | {rms(data[g], lambda v, x=x: swayed(v, x[0], x[1]), x[2], P):.2f} |")
    lines += ["", "2.0.0's commands swung at 14 to 16 Hz, so its runs show the answer there best, and the sharpest. The spread of the model's plants takes "
              "these four, one after the other.", ""]
    text = "\n".join(lines)
    result = {"all": [float(v) for v in b], "with_slack": [float(v) for v in c], "each": each, "answer": answers}
    if not quick:
        (pack.ROOT / "results" / "drive_sway.md").write_text(text, encoding="utf-8", newline="\n")
        (pack.ROOT / "results" / "drive_sway.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    if out:
        belt = json.loads((plant.NUMBERS / "belt.json").read_text(encoding="utf-8"))
        modes = [list(b)] + [each[g] for g in GROUPS]
        was = belt["nominal"]["c"]
        for n, v in enumerate([belt["nominal"], *belt["spread"]]):
            hz, damping, _c = modes[n % len(modes)] if n else modes[0]
            v["sway"] = [round(float(hz), 3), round(float(damping), 4)]
            v["c"] = round(v["c"] * float(b[2]) / was, 4)             # the spread keeps its distance from the nominal, as a factor
        out.mkdir(parents=True, exist_ok=True)
        (out / "belt.json").write_text(json.dumps(belt, indent=1) + "\n", encoding="utf-8", newline="\n")
    return text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, help="folder for belt.json with the springy drive train")
    ap.add_argument("--quick", action="store_true", help="every third piece, nothing written")
    args = ap.parse_args()
    if args.out and args.out.resolve() == (pack.ROOT / "model").resolve():
        ap.error("not over the model in use: judge it first")
    print(report(args.quick, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
