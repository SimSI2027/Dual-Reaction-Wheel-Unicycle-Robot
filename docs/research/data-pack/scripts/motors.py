# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The reaction wheels' motors and their drivers, from every 200 Hz recording: what they do with a command, and what they can do.

    python motors.py                 # results/motors.md and results/motors.json (about three minutes)
    python motors.py --out <folder>  # also params.json there, with the motors fitted again; model/ is not touched
    python motors.py --quick         # the model in use only, nothing fitted (seconds): the tables, for a test

Why (2026-12-20): the model in model/ told the wheels' speed half a second ahead to 1 unit under the stock program and firmware 1.0.0, and to
17 units under the open firmware 2.0.0, on the same robot a day apart. 2.0.0's commands change their sign almost every tick; the older
programs' never did. What the recordings show, and dyn.driver() now has: **the drivers let the size of their command rise only so fast,
about 90 PWM a tick, drop it at once, and begin at nothing after a reversal.** The motor behind them is the one the model had.

Two more things only 2.0.0's fast commands could show. **The motors answer sooner than the model had it**: the half-second windows hardly see
the delay, the phase of the wheels' answer at 40 to 50 Hz does. And **the frame rings near 47 Hz under the reaction wheels' torque, and the
angle sensor sits on it** (dyn.ring()): fitted here from the roll gyro against the wheels' speeds.

Read: runs/ (the first 33, stock and 1.0.0) and the 200 Hz runs in incoming/ of 2026-12-19 and 2026-12-20 (1.0.0 and 2.0.0). Every fifth
run is held out of the fit and judges it. Needs numpy and scipy.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
import pack

sys.path.insert(0, str(pack.ROOT / "model"))
import dyn  # noqa: E402
import plant  # noqa: E402

BEFORE, AHEAD, EVERY = 30, 100, 50       # ticks of commands before a window (the driver's ramp has a past), predicted, between two windows
SESSIONS = ("2026-12-19-a", "2026-12-20-d", "2026-12-20-e", "2026-12-20-f", "2026-12-20-g", "2026-12-20-h", "2026-12-20-i")
HELD_OUT = {"2026-12-13-u10-2-00", "2026-12-13-u10-4-00", "2026-12-13-u10-5-01", "2026-12-13-u10-11-00", "2026-12-16-a-02",
            "2026-12-19-a-02", "2026-12-20-d-02", "2026-12-20-f-00", "2026-12-20-g-01", "2026-12-20-i-00", "2026-12-20-i-02"}
WHEELS = (("fa", "pwm_a", "fly_a", "A"), ("fb", "pwm_b", "fly_b", "B"))
FULL = 3500.0                            # PWM, the firmware's limit (HW-4)
SENSOR_LATE_MS = 4.3                     # the angle sensor's own delay, as the firmware's tests take it (firmware/scripts/delay_budget.py)
CHATTER_HZ = (40.0, 50.0)                # where 2.0.0's commands swing
FRAME_HZ = (30.0, 60.0)                  # where the frame's ringing is fitted
whole = lambda x: x + 0.5 * np.sign(x)   # the reading is cut towards 0: half a unit is missing on average


# ---- the recordings ----

def read(path: Path) -> dict[str, np.ndarray]:
    root, pack.ROOT = pack.ROOT, path.parent.parent
    try:
        return pack.run(path.name[:-len(".csv.gz")])
    finally:
        pack.ROOT = root


def recordings() -> dict[str, dict]:
    """Every run recorded at 200 a second: name -> columns, with 'firmware' and 'volts' (battery just before the start, if a state frame told it)."""
    out = {}
    for m in pack.index():
        out[m["run"]] = dict(read(pack.ROOT / "runs" / f"{m['run']}.csv.gz"), firmware=m["firmware"], volts=np.nan)
    for session in SESSIONS:
        folder = pack.ROOT / "incoming" / session
        states = folder / "states2" / f"{session}.csv"
        frames = list(csv.DictReader(open(states, encoding="utf-8"))) if states.exists() else []
        with open(folder / "runs" / "index.csv", encoding="utf-8") as f:
            for m in csv.DictReader(f):
                r = read(folder / "runs" / f"{m['run']}.csv.gz")
                if len(r["t"]) < 100 or abs(float(np.median(np.diff(r["t"]))) - pack.TICK) > 1e-6:
                    continue                                       # Bluetooth: five readings a second
                start = float(m["start_rec_s"])
                before = [float(x["battery_v"]) for x in frames if start - 5 < float(x["rec_s"]) < start and float(x["battery_v"]) > 10]
                out[m["run"]] = dict(r, firmware=m["firmware"], volts=float(np.mean(before)) if before else np.nan)
    return out


def group(name: str, r: dict) -> str:
    if name in HELD_OUT:
        return "held out, 2.0.0" if r["firmware"].startswith("open") else "held out, stock and 1.0.0"
    return "2.0.0, 20 December" if r["firmware"].startswith("open") else "1.0.0, 19 December" if name.startswith("2026-12-19") else "the first 33 runs"


GROUPS = ("the first 33 runs", "1.0.0, 19 December", "2.0.0, 20 December", "held out, stock and 1.0.0", "held out, 2.0.0")
FITTED = GROUPS[:3]


def windows(runs, command: str, speed: str):
    """Stretches of 0.5 s: commands from BEFORE ticks earlier, the wheel's speed, and whether the motors were on. One more begins where the
    wheel first turns after a start: held starts are the largest commands there are."""
    U, X, ON = [], [], []
    for r in runs:
        on = np.flatnonzero(r["on"])
        first, last, n = int(on[0]), int(on[-1]), len(r["t"])
        u, s = np.r_[np.zeros(BEFORE), r[command]], whole(r[speed])
        moving = np.flatnonzero((np.abs(r[speed]) >= 2) & (np.arange(n) >= first))
        starts = [int(k) for k in moving[:1]] + list(range(first + 20, last - 30, EVERY)) + list(range(last + 12, n - 40, EVERY))
        for k in starts:
            end = min(k + AHEAD, last if k <= last else n - 1)
            if end - k < 30 or (k > last and abs(r[speed][k]) < 4):
                continue
            x = np.full(AHEAD + 1, np.nan)
            x[:end - k + 1] = s[k:end + 1]
            c = np.zeros(BEFORE + AHEAD)
            c[:len(u[k:k + BEFORE + AHEAD])] = u[k:k + BEFORE + AHEAD]
            U.append(c), X.append(x), ON.append(k <= last)
    return np.array(U), np.array(X), np.array(ON)


# ---- the model ----

def through_driver(U: np.ndarray, rise: float) -> np.ndarray:
    out = np.empty_like(U)
    out[:, 0] = U[:, 0]
    for k in range(1, U.shape[1]):
        out[:, k] = dyn.driver(out[:, k - 1], U[:, k], rise)
    return out


def path(q, U, start, on) -> np.ndarray:
    """The wheel's speed over the window. q: the seven numbers of dyn.fly_step, the delay in ticks, the driver's rise in PWM a tick (0: none)."""
    motor, lag, rise = tuple(q[:7]), q[7], q[8]
    E = through_driver(U, rise) if rise > 0 else U
    i, f = int(lag), lag - int(lag)
    s, out = start.copy(), np.zeros((len(start), AHEAD))
    for k in range(AHEAD):
        u = E[:, BEFORE + k - i] * (1 - f) + E[:, BEFORE + k - 1 - i] * f
        for _ in range(2):
            s, _a = dyn.fly_step(motor, s, u, on, pack.TICK / 2)
        out[:, k] = s
    return out


def errors(q, data):
    """At every tenth tick, and whether it counts: not once the wheel has come near a standstill (a reading of 0 is anything from -1 to 1)."""
    U, X, on = data
    e = path(q, U, X[:, 0], on)[:, 9::10] - X[:, 10::10]
    return e, np.minimum.accumulate(np.abs(X[:, 1:]), 1)[:, 9::10] >= 1.5


def rms(q, data) -> float:
    e, count = errors(q, data)
    return float(np.sqrt(np.mean(np.minimum(e[count] ** 2, 900)))) if count.any() else float("nan")


def fit(start, data: dict, with_rise: bool, lag: float | None = None) -> np.ndarray:
    """Least squares on the logarithms, from where the numbers are, with a weak pull towards them: what the recordings do not show stays.
    lag: the delay is this, not fitted (both wheels share one in the plant)."""
    from scipy.optimize import least_squares
    x0 = np.array([*start[:8], start[8] if len(start) > 8 and start[8] > 0 else 100.0]) if with_rise else np.array(start[:8])
    lo = np.array([0.2, 2.0, 30, 0.2, 20, 3, 3, 0.5, 15.0][:len(x0)])
    hi = np.array([2.5, 9.0, 300, 3.0, 300, 120, 200, 5.0, 2000.0][:len(x0)])
    free = np.array([k != 7 or lag is None for k in range(len(x0))])
    if lag is not None:
        x0[7] = lag

    def full(z):
        q = x0.copy()
        q[free] = np.exp(z)
        return q if with_rise else np.r_[q, 0.0]

    def residuals(z):
        out = []
        for name in FITTED:
            e, count = errors(full(z), data[name])
            out.append(np.clip(np.where(count, e, 0.0), -10, 10).ravel() / np.sqrt(max(count.sum(), 1)))
        return np.concatenate(out + [0.02 * (z - np.log(x0[free]))])
    best = None
    for trial in range(4):
        z0 = np.log(x0[free]) + (0 if trial == 0 else np.random.default_rng(trial).normal(0, 0.2, int(free.sum())))
        sol = least_squares(residuals, np.clip(z0, np.log(lo[free]) + 1e-6, np.log(hi[free]) - 1e-6), bounds=(np.log(lo[free]), np.log(hi[free])), diff_step=0.03, max_nfev=80)
        if best is None or sol.cost < best.cost:
            best = sol
    return full(best.x)


# ---- what only fast commands show: the delay and the frame ----

def steady(r: dict, skip: int = 400, tail: int = 100) -> slice | None:
    """The part of a run with the motors on, without its start and its end; None if under 4 s are left."""
    on = np.flatnonzero(r["on"])
    lo, hi = int(on[0]) + skip, int(on[-1]) - tail
    return slice(lo, hi) if hi - lo >= 800 else None


def spectra(pairs, n: int = 400):
    """Cross and own spectra of (input, output) pairs, summed by length: frequencies, Sxy, Sxx, Syy."""
    from scipy import signal
    sxy = sxx = syy = 0.0
    for u, y in pairs:
        f, a = signal.csd(u - u.mean(), y - y.mean(), fs=1 / pack.TICK, nperseg=n)
        _, b = signal.welch(u - u.mean(), fs=1 / pack.TICK, nperseg=n)
        _, c = signal.welch(y - y.mean(), fs=1 / pack.TICK, nperseg=n)
        sxy, sxx, syy = sxy + a * len(u), sxx + b * len(u), syy + c * len(u)
    return f, sxy, sxx, syy


def one_step(q, r: dict, command: str, speed: str, lag: float) -> np.ndarray:
    """The change of the wheel's speed each tick's step makes by the model, from the recorded commands and the recorded speed."""
    act = through_driver(r[command][None, :].astype(float), q[8])[0] if q[8] > 0 else r[command].astype(float)
    i, f, n = int(lag), lag - int(lag), len(act)
    u = np.zeros(n)
    u[i + 1:] = act[1:n - i] * (1 - f) + act[:n - i - 1] * f
    s = r[speed].astype(float)
    x = s
    for _ in range(2):
        x, _a = dyn.fly_step(tuple(q[:7]), x, u, r["on"], pack.TICK / 2)
    return x - s


def phase_at_chatter(q, runs, command: str, speed: str, lag: float) -> float:
    """Degrees by which the model's wheel answers the commands later (-) or sooner (+) than the robot's, at 40 to 50 Hz. The reading's
    rounding is noise on the output only, which leaves the robot's side unbiased."""
    robot, model = [], []
    for r in runs:
        part = steady(r)
        if part is None:
            continue
        change = np.r_[np.diff(r[speed].astype(float)), 0.0]
        robot.append((r[command][part].astype(float), change[part]))
        model.append((r[command][part].astype(float), one_step(q, r, command, speed, lag)[part]))
    f, a, _b, _c = spectra(robot, 200)
    _f, b, _b, _c = spectra(model, 200)
    band = (f >= CHATTER_HZ[0]) & (f <= CHATTER_HZ[1])
    return float(np.degrees(np.angle(np.sum(b[band] * np.conj(a[band])))))


def delay_at_chatter(models: dict, runs) -> tuple[float, list[tuple[float, float, float]]]:
    """The one delay at which both wheels' answers have the robot's phase at 40 to 50 Hz, and the phases over the delays tried."""
    rows = []
    for lag in np.arange(0.3, 2.21, 0.1):
        rows.append((float(lag), *(phase_at_chatter(models[key], runs, command, speed, float(lag)) for key, command, speed, _l in WHEELS)))
    mean = np.array([0.5 * (a + b) for _lag, a, b in rows])
    k = int(np.flatnonzero(mean <= 0)[0]) if (mean <= 0).any() else len(rows) - 1
    if k == 0:
        return rows[0][0], rows
    return float(rows[k - 1][0] + 0.1 * mean[k - 1] / (mean[k - 1] - mean[k])), rows


def frame_answer(x, f, kr: float):
    """Roll rate at the sensor per unit of A - B wheel speed: the rigid body's kr and dyn.ring()'s mode, read SENSOR_LATE_MS late."""
    hz, damping, gain = x
    w, w0 = 2 * np.pi * f, 2 * np.pi * hz
    return (kr - gain * w * w / (w0 * w0 - w * w + 2j * damping * w0 * w)) * np.exp(-1j * w * SENSOR_LATE_MS / 1000)


def frame(runs, side: dict, sense: dict):
    """dyn.ring()'s three numbers from runs whose commands swing fast: (Hz, damping, gain as measured), the coherence at the peak, the
    measured answer (frequencies, complex, coherence)."""
    from scipy.optimize import least_squares
    pairs = [((r["fly_a"] - r["fly_b"])[part].astype(float), r["gyro_roll"][part] * sense["scale_roll"] / pack.GYRO_PER_DEG_S) for r in runs for part in [steady(r)] if part is not None]
    if not pairs:
        return None
    f, sxy, sxx, syy = spectra(pairs)
    answer, coherence = sxy / sxx, np.abs(sxy) ** 2 / (sxx * syy)
    use = (f >= FRAME_HZ[0]) & (f <= FRAME_HZ[1])

    def residuals(x):
        d = (frame_answer(x, f[use], side["kr"]) - answer[use]) * np.sqrt(coherence[use])
        return np.r_[d.real, d.imag]
    best = None
    for hz in (44.0, 47.0, 50.0):
        for damping in (0.03, 0.08):
            sol = least_squares(residuals, [hz, damping, 2.0], bounds=([35, 0.005, -40], [60, 1, 40]))
            if best is None or sol.cost < best.cost:
                best = sol
    peak = int(np.argmax(np.where(use, np.abs(answer), 0)))
    return [float(v) for v in best.x], float(coherence[peak]), (f, answer, coherence)


# ---- what the motors can do ----

def holding(runs, command: str, speed: str) -> list[tuple[int, int, float, float, int]]:
    """The command that just holds a speed: stretches of 0.3 s (0.1 s above 55 units) in which the wheel's reading does not change by more than 2 and the command, which
    keeps its sign, stays within 150 PWM. By band of speed: (from, to, median speed, median command, how many stretches)."""
    pts = []
    for r in runs:
        u, s, on = r[command], r[speed], r["on"]
        for k in range(10, len(u) - 60, 20):
            n = 20 if abs(s[k]) >= 55 else 60                      # fast wheels were never held for long: 0.1 s there
            seg = slice(k, k + n)
            if on[k - 10:k + n].all() and np.ptp(s[seg]) <= 2 and np.ptp(u[k - 6:k + n]) <= 150 and abs(s[k]) >= 5 and (u[seg] * s[seg] > 0).all():
                pts.append((abs(float(np.mean(s[seg]))) + 0.5, abs(float(np.mean(u[seg])))))
    pts = np.array(pts) if pts else np.zeros((0, 2))
    bands = ((5, 15), (15, 25), (25, 40), (40, 60), (60, 80), (80, 120))
    return [(a, b, float(np.median(pts[m, 0])), float(np.median(pts[m, 1])), int(m.sum())) for a, b in bands for m in [(pts[:, 0] >= a) & (pts[:, 0] < b)] if m.sum() >= 3]


def hardest(runs: dict, command: str, speed: str) -> list[tuple]:
    """Stretches of 8 ticks or more with a command of 900 PWM or more that keeps its sign and at least 0.6 of its size, the wheel going its way:
    (run, at, ticks, mean command, speed from, to, units/s2). The wheel answers about 2.5 ticks later."""
    out = []
    for name, r in runs.items():
        u, s, n, i = r[command], r[speed], len(r["t"]), 0
        while i < n - 12:
            if abs(u[i]) < 900:
                i += 1
                continue
            j = i
            while j < n and u[j] * u[i] > 0 and abs(u[j]) >= 0.6 * abs(u[i]):
                j += 1
            a, b = i + 3, j + 2
            if j - i >= 8 and b < n and (s[a:b + 1] * np.sign(u[i]) >= 0).all():
                out.append((name, float(r["t"][i]), j - i, float(np.abs(u[i:j]).mean()), abs(float(s[a])), abs(float(s[b])),
                            float((s[b] - s[a]) * np.sign(u[i]) / ((b - a) * pack.TICK))))
            i = max(j, i + 1)
    return sorted(out, key=lambda x: -x[6])


def strength(q, r: dict, command: str, speed: str) -> float:
    """By what the commands of one run must be multiplied for the model to tell its wheel best: under 1, the motor was weaker than the model's."""
    data = windows([r], command, speed)
    if len(data[2]) < 4:
        return float("nan")
    tries = np.arange(0.70, 1.31, 0.02)
    return float(tries[int(np.argmin([rms(q, (g * data[0], data[1], data[2])) for g in tries]))])


def push_at(q, speed: float, command: float = FULL) -> float:
    """units/s2 the motor gives at this speed with this command, once the driver has got there."""
    kw, b, c, _kb, _cb, f = q[:6]
    return kw * max(command - b * speed - c, 0.0) - f


# ---- the report ----

def report(quick: bool, out: Path | None) -> str:
    runs = recordings()
    side = json.loads((plant.NUMBERS / "params.json").read_text(encoding="utf-8"))["nominal"]["side"]
    in_use_rise = side.get("rise", [0.0, 0.0])
    lines = ["# The reaction wheels' motors and their drivers", "",
             f"Made by `scripts/motors.py` from {len(runs)} runs recorded at 200 a second: the first 33 (stock program and firmware 1.0.0), 2026-12-19 (1.0.0) and "
             "2026-12-20 (open firmware 2.0.0). Errors are of the wheel's speed, in units, RMS over the half second after a window's start, from the recorded commands alone.", ""]
    numbers, fitted = {}, {}
    fast = [r for r in runs.values() if r["firmware"].startswith("open")]
    sense = json.loads((plant.NUMBERS / "params.json").read_text(encoding="utf-8"))["nominal"]["sense"]
    table = ["| Wheel | Model | " + " | ".join(GROUPS) + " |", "|---|---|" + "---|" * len(GROUPS)]
    data = {key: {g: windows([r for name, r in runs.items() if group(name, r) == g], command, speed) for g in GROUPS} for key, command, speed, _l in WHEELS}
    start = {key: np.array([*side[key], side["lagf"], 0.0]) for key, *_rest in WHEELS}
    if not quick:
        plain = {key: fit(start[key], data[key], False) for key in start}
        own = {key: fit(start[key], data[key], True) for key in start}            # each wheel with a delay of its own, from the half-second windows ...
        lag, phases = delay_at_chatter(own, fast)                                  # ... which hardly see it; the phase at 2.0.0's chatter does
        fitted = {key: fit(own[key], data[key], True, lag) for key in start}
    for n, (key, _command, _speed, letter) in enumerate(WHEELS):
        models = {"as it was, no driver": start[key]}
        if in_use_rise[n] > 0:
            models["in use"] = np.array([*side[key], side["lagf"], in_use_rise[n]])
        if not quick:
            models["fitted again, no driver"] = plain[key]
            models["fitted again, with the driver's rise"] = fitted[key]
        for name, q in models.items():
            table.append(f"| {letter} | {name} | " + " | ".join(f"{rms(q, data[key][g]):.2f}" for g in GROUPS) + " |")
        numbers[key] = {name: [float(x) for x in q] for name, q in models.items()}
        numbers[key]["windows"] = {g: int(len(data[key][g][2])) for g in GROUPS}
    best = {key: np.array(fitted[key] if key in fitted else [*side[key], side["lagf"], in_use_rise[n]]) for n, (key, *_rest) in enumerate(WHEELS)}
    lines += table + ["", "\"As it was\" for 2.0.0 is the finding: 17 units where the older programs give 1. Fitted again without a driver, no set of numbers serves both. "
                      "With the driver's rise the older runs are told as well as before or better, and 2.0.0's four times better; what is left there is in the fastest build-ups "
                      "(wheels at 35 to 55 while the command jumps by 1500 PWM from tick to tick), where the robot's wheels gained more than the model's: the model is the careful side.", "",
                      "| Number | Wheel A, was | is | Wheel B, was | is |", "|---|---|---|---|---|"]
    names = ("push, units/s2 per PWM", "PWM a unit of speed needs", "dead band, PWM", "brake, units/s2 per PWM", "brake dead band, PWM", "friction, driver on, units/s2",
             "friction, driver off", "delay, ticks", "the driver's rise, PWM a tick")
    for k, name in enumerate(names):
        was = lambda key: (side[key][k] if k < 7 else side["lagf"] if k == 7 else in_use_rise[0 if key == "fa" else 1])
        lines.append(f"| {name} | {was('fa'):.4g} | {best['fa'][k]:.4g} | {was('fb'):.4g} | {best['fb'][k]:.4g} |")

    ring = None
    if not quick:
        lines += ["", "### The delay", "", f"Left free, the half-second windows put it at {own['fa'][7]:.2f} (A) and {own['fb'][7]:.2f} (B) ticks, and hardly care: they see the wheels' speed "
                  "after many ticks. The phase of the wheels' answer to 2.0.0's commands at 40 to 50 Hz does care: degrees by which the model answers sooner (+) or later (-) than the robot.", "",
                  "| Delay, ticks | " + " | ".join(f"{row[0]:.1f}" for row in phases[::2]) + " |", "|---|" + "---|" * len(phases[::2]),
                  "| Wheel A | " + " | ".join(f"{row[1]:+.0f}" for row in phases[::2]) + " |", "| Wheel B | " + " | ".join(f"{row[2]:+.0f}" for row in phases[::2]) + " |", "",
                  f"**The model takes {lag:.2f} ticks**, where both together are right; the curves above are fitted with it. (The firmware's design took 2.47.)"]
        ring = frame(fast, side, sense)
        each = [(name, frame([r], side, sense)) for name, r in runs.items() if r["firmware"].startswith("open") and steady(r) is not None]
        f, answer, coherence = ring[2]
        lines += ["", "## The frame rings", "", "A rigid body's roll rate follows the reaction wheels' speeds apart (A - B) by one number at every frequency, "
                  f"{side['kr']:.2f} deg/s a unit. Measured under 2.0.0, whose commands swing at 40 to 50 Hz (roll gyro against A - B, {len(each)} runs):", "",
                  "| Hz | " + " | ".join(f"{hz}" for hz in (5, 10, 20, 30, 40, 44, 47, 50, 55, 60)) + " |", "|---|" + "---|" * 10,
                  "| deg/s a unit | " + " | ".join(f"{abs(answer[int(np.argmin(np.abs(f - hz)))]):.2f}" for hz in (5, 10, 20, 30, 40, 44, 47, 50, 55, 60)) + " |",
                  "| the fitted mode | " + " | ".join(f"{abs(frame_answer(ring[0], np.array([float(hz)]), side['kr'])[0]):.2f}" for hz in (5, 10, 20, 30, 40, 44, 47, 50, 55, 60)) + " |",
                  "| coherence | " + " | ".join(f"{coherence[int(np.argmin(np.abs(f - hz)))]:.2f}" for hz in (5, 10, 20, 30, 40, 44, 47, 50, 55, 60)) + " |", "",
                  f"Twenty times the rigid body's answer near 47 Hz, and the phase turns through it as a resonance's does. One mode tells it (dyn.ring()): **{ring[0][0]:.1f} Hz, "
                  f"damping {ring[0][1]:.3f}, {ring[0][2]:.2f} deg/s2 at the sensor for each unit/s2 of A - B**, with the sensor read {SENSOR_LATE_MS} ms late as the firmware's tests take it. "
                  f"The wheels' reading is whole units, noise on the input of this measurement, so the true gain lies between that and 1/{ring[1]:.2f} of it (the coherence at the peak): "
                  f"the model takes the upper end, **{ring[0][2] / ring[1]:.2f}**, the careful side (simulated 2.0.0 still swings less than the robot's did). Run by run:", "",
                  "| Run | Hz | Damping | Gain |", "|---|---|---|---|"]
        lines += [f"| {name} | {x[0][0]:.1f} | {x[0][1]:.3f} | {x[0][2]:.2f} |" for name, x in each]
        lines += ["", "Under the stock program and 1.0.0 the same line is there (40 to 46 Hz in the roll gyro, a tenth as strong): their commands hardly feed it. "
                  "2.0.0's did: its wheel command jumped across the motors' dead band with every change of sign of a small wish, the sensor read the frame's ringing as roll rate, "
                  "and the loop closed on it at 47 Hz. That swing used up the drivers' rise, so the wheels gave a third of what the control law asked (see above)."]
        numbers["frame"] = {"hz": ring[0][0], "damping": ring[0][1], "gain_measured": ring[0][2], "coherence_at_peak": ring[1], "gain": ring[0][2] / ring[1],
                            "runs": {name: x[0] for name, x in each}}
        numbers["delay"] = {"windows": [float(own["fa"][7]), float(own["fb"][7])], "at_chatter": lag, "phases": phases}

    # what they can do
    lines += ["", "## What the motors can do, as measured", "", "### The command that holds a speed (back-EMF)", "",
              "| Wheel | Speed, units | Stretches | Command that held it, PWM | The model's | Share of the full command (3500) |", "|---|---|---|---|---|---|"]
    capability = {}
    for key, command, speed, letter in WHEELS:
        q = best[key]
        rows = holding(runs.values(), command, speed)
        capability[key] = {"holding": rows}
        for a, b, s, u, count in rows:
            lines.append(f"| {letter} | {s:.0f} ({a} to {b}) | {count} | {u:.0f} | {q[1] * s + q[2] + q[5] / q[0]:.0f} | {100 * u / FULL:.0f} % |")
    fastest = max(float(np.abs(r[speed]).max()) for r in runs.values() for _k, _c, speed, _l in WHEELS)
    lines += ["", f"The fastest a wheel was ever recorded: **{fastest:.0f} units**. Up to there the holding command grows in a straight line, {best['fa'][1]:.2f} and {best['fb'][1]:.2f} PWM a unit: "
              "no sign of the motors running out.", "", "### The hardest sustained pushes on record", "",
              "| Run | Wheel | Ticks | Mean command, PWM | Speed from, to | units/s2 |", "|---|---|---|---|---|---|"]
    hard = {}
    for key, command, speed, letter in WHEELS:
        hard[key] = hardest(runs, command, speed)
        for name, _at, ticks, u, s0, s1, acc in hard[key][:6]:
            lines.append(f"| {name} | {letter} | {ticks} | {u:.0f} | {s0:.0f}, {s1:.0f} | {acc:.0f} |")
    top = sorted((x for key in hard for x in hard[key]), key=lambda x: -x[6])[:6]
    lines += ["", f"The six hardest gave {min(x[6] for x in top):.0f} to {max(x[6] for x in top):.0f} units/s2, with {min(x[3] for x in top):.0f} to {max(x[3] for x in top):.0f} PWM of 3500, "
              f"up to a speed of {max(x[5] for x in top):.0f}: **the motors have never been asked for half of their command, and at 100 units they still pushed as hard as at 40.**", "",
              "### Where the push fades", "", "The push a wheel has left at a speed, with the full command, by the fitted line. Measured up to "
              f"{fastest:.0f} units and 1500 PWM; beyond that the line is carried on, not measured.", "",
              "| Speed, units | To hold it, PWM (A / B) | Push left at 3500 PWM, units/s2 (A / B) | Of the push at rest |", "|---|---|---|---|"]
    for s in (0, 30, 60, 70, 85, 100, 110, 150, 200, 300):
        hold = [best[k][1] * s + best[k][2] + best[k][5] / best[k][0] for k in ("fa", "fb")]
        left = [push_at(best[k], s) for k in ("fa", "fb")]
        rest = [push_at(best[k], 0) for k in ("fa", "fb")]
        mark = "" if s <= fastest else " *(carried on)*"
        lines.append(f"| {s}{mark} | {hold[0]:.0f} / {hold[1]:.0f} | {left[0]:.0f} / {left[1]:.0f} | {100 * left[0] / rest[0]:.0f} % / {100 * left[1] / rest[1]:.0f} % |")
    zero = [(FULL - best[k][2] - best[k][5] / best[k][0]) / best[k][1] for k in ("fa", "fb")]
    lines += ["", f"By that line the push is gone at {zero[0]:.0f} and {zero[1]:.0f} units: seven times what the control law of 2.0.0 allowed (70). What limits a quick answer is not the "
              f"speed but the driver's rise: {best['fa'][8]:.0f} and {best['fb'][8]:.0f} PWM a tick, so {best['fa'][0] * best['fa'][8] * 200:.0f} and {best['fb'][0] * best['fb'][8] * 200:.0f} units/s2 more every second, "
              "and nothing at all for the ticks it takes to climb past the holding command after a reversal: " +
              ", ".join(f"{(best['fa'][1] * s + best['fa'][2]) / best['fa'][8]:.0f} ticks at {s}" for s in (10, 40, 70, 100)) + ".", ""]

    # battery
    lines += ["### The battery", "", "By what a run's commands must be multiplied for the model to tell its wheels best (1.00: as the model; less: weaker motors), against the battery "
              "just before the start. Runs of 5 s or more.", "", "| Run | Firmware | Battery, V | Wheel A | Wheel B |", "|---|---|---|---|---|"]
    weak = []
    for name, r in runs.items():
        if not name.startswith(("2026-12-19", "2026-12-20")) or pack.motors_on_until(r) < 5:
            continue
        g = [strength(best[key], r, command, speed) for key, command, speed, _l in WHEELS]
        weak.append((name, r["volts"], *g))
        lines.append(f"| {name} | {r['firmware']} | {'' if np.isnan(r['volts']) else format(r['volts'], '.2f')} | {g[0]:.2f} | {g[1]:.2f} |")
    known = [x for x in weak if not np.isnan(x[1])]
    if len(known) >= 3:
        v, g = np.array([x[1] for x in known]), np.array([0.5 * (x[2] + x[3]) for x in known])
        slope = float(np.polyfit(v, g, 1)[0])
        lines += ["", f"Between {v.max():.2f} and {v.min():.2f} V the motors answered with {g.min():.2f} to {g.max():.2f} of the model's strength, and not weaker at the lower voltage "
                  f"({100 * slope:+.0f} % a volt in these runs; a motor fed through a duty cycle alone would give +{100 / v.mean():.0f} % a volt, 2 % over the day). "
                  "**The battery does not explain the late failures.**"]
    lines += ["", "Sag under load, from the state frames of 2026-12-20 (one a second, the firmware's own reading): standing costs 0.15 to 0.35 V while the motors run and comes back "
              "within seconds; the falls with both wheels at 70 and the drive motor working pulled it down by up to 1.2 V (24.16 to 22.99 V in run i-01) for under a second. "
              "The low-battery stop (22.2 V for 5 s) was never near.", ""]

    result = {"wheels": numbers, "fastest_recorded": fastest, "push_gone_at": zero, "strength": weak,
              "hardest": {k: v[:10] for k, v in hard.items()}, "holding": {k: v["holding"] for k, v in capability.items()}}
    text = "\n".join(lines)
    if not quick:
        (pack.ROOT / "results" / "motors.md").write_text(text, encoding="utf-8", newline="\n")
        (pack.ROOT / "results" / "motors.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    if out and fitted:
        params = json.loads((plant.NUMBERS / "params.json").read_text(encoding="utf-8"))
        old = {k: list(side[k]) for k in ("fa", "fb")}
        lag = float(np.mean([fitted["fa"][7], fitted["fb"][7]]))
        up = 1 / ring[1]
        modes = [ring[0]] + [x[0] for _name, x in each]            # the spread's frames: the runs' own, one after the other
        for n, v in enumerate([params["nominal"], *params["spread"]]):
            hz, damping, gain = modes[n % len(modes)] if n else ring[0]
            v["side"]["vib"] = [hz, damping, gain * up]
            for key in ("fa", "fb"):                               # the spread keeps its distance from the nominal, as a factor
                v["side"][key] = [x * float(new) / was for x, new, was in zip(v["side"][key], fitted[key][:7], old[key])]
            v["side"]["lagf"] = v["side"]["lagf"] * lag / side["lagf"]
            v["side"]["rise"] = [float(fitted["fa"][8]), float(fitted["fb"][8])]
        out.mkdir(parents=True, exist_ok=True)
        (out / "params.json").write_text(json.dumps(params, indent=1) + "\n", encoding="utf-8", newline="\n")
    return text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, help="folder for params.json with the motors fitted again")
    ap.add_argument("--quick", action="store_true", help="nothing fitted and nothing written")
    args = ap.parse_args()
    if args.out and args.out.resolve() == (pack.ROOT / "model").resolve():
        ap.error("not over the model in use: judge it first")
    print(report(args.quick, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
