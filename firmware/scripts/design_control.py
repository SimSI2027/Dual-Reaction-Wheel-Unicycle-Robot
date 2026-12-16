# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Derives the balance gains from the plant model and measures the margins of the gains in the firmware.

    python firmware/scripts/design_control.py          # gains and margins, as docs/firmware/CONTROL.md quotes them
    python firmware/scripts/design_control.py --check  # exit status 1 if a required margin is missing

The model is the data pack's (docs/research/data-pack/model), taken linear: no static friction, no limits. What the firmware does
beyond that is put in apart: the friction term as more gain (it acts so on a small command), the easing as less speed gain (on a
fast wheel), the limits of the command and of its change per tick in a simulated push. Front to back the plant is
the drive with the belt (belt.json) while the belt is tight; what its slack does only a simulation can say (monte_carlo.py). The
older drive, fitted without a belt, is checked too.
The gains are read from core/settings.c and core/control.c, so this measures what is really built.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
from scipy.linalg import expm, solve_discrete_are

FW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FW.parent / "docs" / "research" / "data-pack" / "model"))
import plant  # noqa: E402

T = 0.005
PLANTS = plant.load("spread")
BELT_PLANTS = plant.load("spread", belt=True)
CONTROL = (FW / "core" / "control.c").read_text(encoding="utf-8")
SETTINGS = (FW / "core" / "settings.c").read_text(encoding="utf-8")
PARTS = (FW / "core" / "control_parts.h").read_text(encoding="utf-8")


def c_array(name: str) -> np.ndarray:
    body = re.search(rf"{name}\[\d+\] = \{{([^}}]*)\}}", CONTROL).group(1)
    return np.array([float(x.strip().rstrip("f")) for x in body.split(",")])


def c_value(name: str) -> float:
    return float(re.search(rf"#define {name}\s+\(?(-?[\d.]+)f?", CONTROL + PARTS).group(1))


NUMBERS = [int(d) for d in re.findall(r"\{\d+, \d+, (\d+)\}", SETTINGS)]
assert len(NUMBERS) == 17
GAIN = NUMBERS[:15]  # then page 6: the belt


PITCH_PAST = np.array([c_value("PITCH_PAST_1"), c_value("PITCH_PAST_2")])


# ---- the plant, linear ----
def sideways(p: dict):
    """states: lean, its rate, opposed speed A - B; input: change of A - B, units/s2; delay in ticks"""
    s = p["side"]
    return np.array([[0, 1, 0], [s["w2r"], 0, 0], [0, 0, 0.0]]), np.array([[0], [s["kr"]], [1.0]]), s["lagf"]


def front_to_back(p: dict):
    """states: lean, its rate, motor speed (counts per tick), motor torque (PWM), motor position (counts), with a belt also the
    wheel's speed behind the belt's stretch; input: PWM"""
    q = p["pitch"]
    if "slack" in q:
        s = q["stretch"]
        A = np.array([[0, 1, 0, 0, 0, 0], [q["w2"], 0, q["c"] / s, 0, 0, q["cv"] - q["c"] / s], [0, 0, -1 / q["tau"], q["kv"] / q["tau"], 0, 0],
                      [0, 0, 0, -1 / q["ta"], 0, 0], [0, 0, 1 / T, 0, 0, 0], [0, 0, 1 / s, 0, 0, -1 / s]])
        return A, np.array([[0], [0], [0], [1 / q["ta"]], [0.0], [0]]), q["lag"]
    a = q["c"] / q["tau"]
    A = np.array([[0, 1, 0, 0, 0], [q["w2"], 0, q["cv"] - a, a * q["kv"] + q["cu"] / 1000, 0], [0, 0, -1 / q["tau"], q["kv"] / q["tau"], 0],
                  [0, 0, 0, -1 / q["ta"], 0], [0, 0, 1 / T, 0, 0.0]])
    return A, np.array([[0], [0], [0], [1 / q["ta"]], [0.0]]), q["lag"]


def discrete(A, B, t=T):
    n, m = B.shape
    M = np.zeros((n + m, n + m))
    M[:n, :n], M[:n, n:] = A * t, B * t
    E = expm(M)
    return E[:n, :n], E[:n, n:]


def lqr(A, B, weights, effort):
    Ad, Bd = discrete(A, B)
    X = solve_discrete_are(Ad, Bd, np.diag(weights), np.array([[effort]]))
    return np.linalg.solve(effort + Bd.T @ X @ Bd, Bd.T @ X @ Ad)


def with_prediction(A, B, K, lag):
    """K acts on the state `lag` ticks ahead: gains on the state now, and on the past commands (newest first)."""
    Ad, Bd = discrete(A, B)
    whole, part = int(lag), lag - int(lag)
    P, G = discrete(A, B, part * T) if part > 1e-9 else (np.eye(len(A)), np.zeros_like(B))
    past = [G]
    for _ in range(whole):
        P, past = Ad @ P, [Ad @ h for h in past] + [Bd]
    return (K @ P)[0], np.array([(K @ h)[0, 0] for h in reversed(past)])


# ---- the closed loop of the firmware, one tick as a matrix ----
PAST = 12


class Loop:
    """One plant with one axis of control.c around it. Built by feeding unit vectors through one tick of both."""

    def __init__(self, axis: str, params: dict, extra: int, boost: float = 1.0, speed: float = 1.0):
        """boost: what the friction term makes of a small command; speed: the share `eased` leaves of the speed gain"""
        self.boost, self.speed = boost, speed
        A, B, lag = (sideways if axis == "roll" else front_to_back)(params)
        self.axis, self.extra, self.n = axis, extra, len(A)
        whole, part = int(lag), lag - int(lag)
        E1, G1 = discrete(A, B, max(part, 1e-9) * T)
        E2, G2 = discrete(A, B, (1 - part) * T)
        self.Ad, _ = discrete(A, B)
        self.arrive = [(whole + 1, (E2 @ G1)[:, 0]), (whole, G2[:, 0])]
        self.size = self.n + PAST + 2 * extra + 4  # plant, past commands, late angle and rate, controller memory
        self.I = np.eye(self.size)
        self.C = np.array([self.law(column)[0] for column in self.I])

    def law(self, x):
        """command wanted, new controller memory: as in control.c"""
        n, e = self.n, self.extra
        late = x[n + PAST:n + PAST + 2 * e]
        lean, rate = (late[-2], late[-1]) if e else (x[0], x[1])
        past, (trim, last_rate, last_speed, torque) = x[n:n + PAST], x[-4:]
        if self.axis == "roll":
            k = np.array([GAIN[0], 0.1 * GAIN[1], -0.01 * GAIN[2]])
            learn, fall, react, speed = 0.01 * GAIN[3], c_value("FALL"), c_value("REACTION"), x[2]
            trim = trim + learn * (T * (lean - trim) - (rate - last_rate - react * (speed - last_speed)) / fall)
            u = -(k[0] * (lean - trim) + k[1] * rate + k[2] * speed) - c_array("ROLL_PAST") @ past[:5]
            torque = 0.0  # front to back only
        else:
            k = np.array([GAIN[5], 0.1 * GAIN[6], GAIN[7] * self.speed, 0.001 * GAIN[8]])
            learn, fall, react, speed = c_value("PITCH_TRIM_RATE"), c_value("PITCH_FALL"), c_value("PITCH_REACTION"), x[2]
            gained = rate - last_rate - react * (speed - last_speed) + fall * c_value("LEAN_PER_SPEED") * speed * T
            trim = trim + learn * (T * (lean - trim) - gained / fall)
            late, off = c_value("SENSOR_LATE"), lean - trim  # carried on over the sensor's lateness, as in control.c
            ahead = rate + late * (fall * T * off + react * (speed - last_speed))
            u = k[0] * (off + late * T * rate) + k[1] * ahead + k[2] * speed + k[3] * x[4] - c_value("PITCH_TORQUE") * torque - PITCH_PAST @ past[:2]
            torque = torque + c_value("DRIVE_LAG") * (past[2] - torque)
        return u, (trim, rate, speed, torque)

    def tick(self, x, gain):
        """one tick; the plant gets `gain` times every command"""
        n, e = self.n, self.extra
        new = np.zeros(self.size)
        new[:n] = self.Ad @ x[:n]
        for back, g in self.arrive:
            new[:n] += g * gain * self.boost * x[n + back - 1]  # back is at least 1: no plant answers within the tick
        new[n] = self.law(x)[0]
        new[n + 1:n + PAST] = x[n:n + PAST - 1]
        if e:
            new[n + PAST:n + PAST + 2] = x[:2]
            new[n + PAST + 2:n + PAST + 2 * e] = x[n + PAST:n + PAST + 2 * e - 2]
        new[-4:] = self.law(x)[1]
        return new

    def closed(self, gain=1.0):
        return np.array([self.tick(column, gain) for column in self.I]).T

    def slowest(self, gain=1.0) -> float:
        """magnitude of the slowest mode per tick; below 1 = stable"""
        return float(np.abs(np.linalg.eigvals(self.closed(gain))).max())

    def sensitivity(self, w: np.ndarray) -> np.ndarray:
        """what the loop makes of a push at the motor command, at these frequencies (rad/s)"""
        # A push d is added to what the plant gets, unseen by the law: it arrives like a command, so S = 1 + C (zI - M)^-1 d
        z = np.exp(1j * w * T)
        into = np.zeros((len(w), self.size), complex)
        for back, g in self.arrive:
            into[:, :self.n] += g * self.boost * z[:, None] ** -back
        return 1 + np.linalg.solve(z[:, None, None] * self.I - self.closed(), into[..., None])[..., 0] @ self.C

    def peak_sensitivity(self) -> float:
        """the largest amplification of a disturbance at the motor command; 1 / it = distance to the edge of stability"""
        return float(np.abs(self.sensitivity(np.geomspace(0.3, np.pi / T * 0.98, 160))).max())

    def phase_margin(self) -> tuple[float, float]:
        """deg of lag at the motor command that the loop bears, and the same as a time in ms: the least of all its crossings"""
        w = np.geomspace(0.3, np.pi / T * 0.98, 800)
        loop = 1 / self.sensitivity(w) - 1  # the sign such that -1 is the edge
        at = np.nonzero(np.diff(np.abs(loop) > 1))[0]
        lag = np.degrees(np.angle(-loop[at])) % 360  # how far the loop may turn back until it meets -1
        turn = np.minimum(lag, 360 - lag)
        return float(turn.min()), float((np.radians(lag) / w[at]).min() * 1000)

    def largest_push(self, step: float, most: float) -> float:
        """deg/s: the largest sudden turn rate the loop catches when the command is limited to `most` and changes by `step` a tick"""
        kicks = np.arange(1.0, 301.0)
        x = np.zeros((self.size, len(kicks)))
        x[1] = kicks
        free = self.closed()
        arrive = np.array([g for _, g in self.arrive]).T * self.boost  # what the plant gets of the last commands
        rows = [self.n + back - 1 for back, _ in self.arrive]
        lost = np.zeros(len(kicks), bool)
        for _ in range(1000):  # 5 s
            new = free @ x
            new[:self.n] = self.Ad @ x[:self.n] + arrive @ x[rows]
            new[self.n] = np.clip(x[self.n] + np.clip(self.C @ x - x[self.n], -step, step), -most, most)
            lost |= np.abs(new[0]) > 25.0
            x = np.where(lost, 0.0, new)
        return float(kicks[np.argmax(lost)] - 1) if lost.any() else float(kicks[-1])

    def delay_borne(self, axis: str, params: dict) -> int:
        """ticks the angle sensor may be later than identified before the loop is unstable"""
        return next((e for e in range(1, 12) if Loop(axis, params, e, self.boost, self.speed).slowest() >= 1), 12) - 1

    def gain_margin(self) -> tuple[float, float]:
        low = next((g for g in np.arange(0.95, 0.0, -0.05) if self.slowest(g) >= 1), 0.0)
        high = next((g for g in np.arange(1.05, 4.0, 0.05) if self.slowest(g) >= 1), 4.0)
        return float(low), float(high)


def as_built() -> None:
    """Gain, phase and delay margins per axis with what the linear table leaves out (docs/firmware/CONTROL.md, Margins)."""
    friction = 1 + c_value("DRIVE_FRICTION") / c_value("FRICTION_SOFT")
    step = float(re.search(r"BELT\[SETTINGS_BELT\] = \{\{.*?\}, \{\d+, \d+, (\d+)\}", SETTINGS).group(1))
    print("\nas built, over all 15 plants (worst / median): gain down to, up to | phase, deg | motor later by, ms | sensor later by, ticks | peak sensitivity with 0, 1, 2 of them")
    for title, axis, plants, boost, speed in (
            ("sideways", "roll", PLANTS, 1, 1),
            ("front to back, belt", "pitch", BELT_PLANTS, 1, 1), ("  small, below 198 PWM", "pitch", BELT_PLANTS, friction, 1),
            ("  fast, speed gain eased", "pitch", BELT_PLANTS, 1, c_value("SPEED_REST")),
            ("front to back, older drive", "pitch", PLANTS, 1, 1), ("  small, below 198 PWM", "pitch", PLANTS, friction, 1),
            ("  fast, speed gain eased", "pitch", PLANTS, 1, c_value("SPEED_REST"))):
        loops = [Loop(axis, p, 0, boost, speed) for p in plants]
        steady = [l for l in loops if l.slowest() < 1]
        low, high = zip(*(l.gain_margin() for l in steady))
        phase, ms = zip(*(l.phase_margin() for l in steady))
        borne = [l.delay_borne(axis, p) for l, p in zip(loops, plants) if l.slowest() < 1]
        peaks = []
        for e in (0, 1, 2):
            v = [l.peak_sensitivity() if l.slowest() < 1 else np.inf for l in (Loop(axis, p, e, boost, speed) for p in plants)]
            peaks.append(f"{max(v):.1f}/{np.median(v):.1f}" + (f" ({sum(np.isinf(v))} unstable)" if np.isinf(v).any() else ""))
        print(f"  {title:27}| {max(low):.2f}/{np.median(low):.2f}  {min(high):.2f}/{np.median(high):.2f} | {min(phase):.0f}/{np.median(phase):.0f} | "
              f"{min(ms):.0f}/{np.median(ms):.0f} | {min(borne)}/{np.median(borne):.0f} | " + "  ".join(peaks))
        if axis == "pitch" and boost == 1 and speed == 1:
            for what, change in (("limit 6000 PWM", 1e9), (f"and {step:.0f} PWM a tick", step)):
                push = [[Loop(axis, p, e).largest_push(change, 6000.0) for p in plants] for e in (0, 2)]
                print(f"  {'':27}  {what}: catches a push of {min(push[0]):.0f}/{np.median(push[0]):.0f} deg/s, "
                      f"{min(push[1]):.0f}/{np.median(push[1]):.0f} with the sensor 2 ticks later")


def main(argv: list[str]) -> int:
    A, B, lag = sideways(PLANTS[0])
    kx, past = with_prediction(A, B, lqr(A, B, [1, 0.065, 0.0022], 3.7e-4), lag + 1.88)
    print("Sideways, from LQR on the nominal plant: lean %.0f, rate %.1f, opposed speed %.2f; past commands %s" % (*kx[:2], kx[2], np.round(past, 3)))
    print(f"  in the firmware: {GAIN[0]}, {GAIN[1] / 10}, {-GAIN[2] / 100}; {c_array('ROLL_PAST')}")
    A, B, lag = front_to_back(BELT_PLANTS[0])
    kx, past = with_prediction(A, B, lqr(A, B, [1, 1.2e-4, 0.1, 0, 1.6e-6, 0], 1e-5), lag)
    print("Front to back, from LQR, belt tight: lean %.0f, rate %.1f, speed %.0f, torque %.3f, position %.2f; past commands %s"
          % (-kx[0], -kx[1], -kx[2] - kx[5], kx[3], -kx[4], np.round(past, 3)))
    print(f"  in the firmware, after tuning with static friction: {GAIN[5]}, {GAIN[6] / 10}, {GAIN[7]}, {c_value('PITCH_TORQUE')}, "
          f"{GAIN[8] / 1000}; {PITCH_PAST}")
    bad = 0
    for axis, plants, title in (("roll", PLANTS, "sideways"), ("pitch", BELT_PLANTS, "front to back, drive with a belt"),
                                ("pitch", PLANTS, "front to back, the older drive")):
        print(f"\n{title}: plant | peak sensitivity with 0, 1, 2 ticks more delay | gain may be lowered to / raised to")
        worst = [0.0, 0.0, 0.0]
        for v, p in enumerate(plants):
            loops = [Loop(axis, p, e) for e in (0, 1, 2)]
            peaks = [l.peak_sensitivity() if l.slowest() < 1 else float("inf") for l in loops]
            low, high = loops[0].gain_margin()
            print(f"  {v:2} | " + "  ".join(f"{x:5.2f}" for x in peaks) + f" | {low:.2f}  {high:.2f}")
            if peaks[0] > 3.5 or peaks[1] > 4.5 or not np.isfinite(peaks[2]) or low > 0.75 or high < 1.5:
                bad += 1
                print("       less than required")
            worst = [max(a, b) for a, b in zip(worst, peaks)]
        print("  worst " + "  ".join(f"{x:5.2f}" for x in worst) + " (required: 3.5, 4.5, stable)")
    as_built()
    return 1 if bad and "--check" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
