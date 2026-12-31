# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The catch map (the owner's order F28, A): from which shove can ANY law still catch this robot? Nothing here talks to a robot.

    python algorithm/catch.py                  # the limits by physics, front to back and sideways, by the drive wheel's speed
    python algorithm/catch.py --check          # the same limits flown: the best law found, on the whole model with the belt's play

A shove is what algorithm/live/shoves.py gives the simulated robot: so many deg/s of tipping, given to the body over 0.1 s. "Caught" means: 3 s later no stop of the
firmware has struck (the lean stop SF-1, the wheel-speed stops SF-5 and SF-3) and the robot is steady again, standing or rolling within 0.6 m/s.

Front to back the model is (docs/ALGORITHM.md, chapter 2; flight 11's numbers, algorithm/params-flight11.json)

    pitch'' = w2 pitch + c v' - rr s        v' = (kv u - v) / tau - fc s        s: the way it rolls

with the command u within 7,000 PWM (what 3.6.0 and 3.7.0 allow for a catch), the wheel v within SF-5 (70 counts a tick, and above 52 for less than 100 ticks on
end) and the lean within SF-1's 15 deg. That is linear, so "is there a command that catches a shove of this size?" is one linear program, and the largest such
shove is found by halving. It is an upper bound on every law in three ways: the program knows the shove from its first tick, it knows the state exactly and with
no delay, and it plays against no noise. The drive: `slow` is the drive beyond the belt's play (tau = 148 ms, where a catch happens), `quick` the motor alone
inside the play (15 ms) as if the play had no end: the truth lies between them and, for a shove of any size, next to `slow`.

Sideways the body is caught by the reaction wheels (A - B) and, while it rolls, by steering under the fall (A + B turn the robot, and the curve pulls it upright):

    roll'' = w2r (roll - vm yaw' / g) + kr (a_A - a_B)          yaw'' = -kz (a_A + a_B) - (kp lr / |vm|) (yaw' - vm roll / r) - dz yaw'

with each wheel's speed within SF-3 (130; 120 for less than 0.5 s; 110 for less than 1 s), its acceleration within what its motor gives at 3,500 PWM against
its own speed, a command that rises only as fast as the driver lets it (model.driver), and the lean within 15 deg. Standing, only A - B counts. The tyre's patch
is the fitted one while it holds (it lets go within lr of rolling; the program keeps its twist within zmax, where it would slide).

--check flies the limits on model.step1 (every nonlinear term, the belt's play, the driver's lag): a law that solves the same program again every 10 ms from the
state it finds. It is one law that exists, so the truth for "any law" lies between what it catches and the program's bound.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.linalg import expm
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model

DT = model.DT
H = 2                         # ticks a step of the program (10 ms)
STEP = H * DT
SECONDS = 3.0                 # after the shove began
SHOVE_S = 0.1                 # s: a shove lasts so long (bench.Flight.push)
MPS = model.MPS
PARAMS = "params-flight11.json"
COMMAND = 7000.0              # PWM: DRIVE_CMD_CATCH
LEAN = 15.0                   # deg: SF-1
WHEEL = (70.0, 52.0, 100)     # SF-5: counts a tick at once (10 ticks), for 100 ticks
FLY_COMMAND = 3500.0          # PWM: FLY_CMD_MAX
FLY = (130.0, 120.0, 110.0)   # SF-3: units at once (5 ticks), for 100 ticks, for 1 s
FLY_NEAR = 129.0              # units: the flown law pushes a wheel no further
RIDE = 45.0                   # counts a tick: steady again means within 0.6 m/s
SPEEDS = (-0.6, -0.5, -0.4, -0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6)     # m/s, + forward; a shove is forward (or to the left)


def steady(P: dict, v0: float) -> dict:
    """The robot rolling steadily at v0 counts a tick (standing: 0): its lean against the rolling resistance, and the command that holds the speed."""
    s = float(np.sign(v0)) if abs(v0) >= 1.0 else 0.0
    return {"s": s, "th": P["rr"] * s / P["w2"], "u": v0 + P["tau"] * P["fc"] * s}


def discrete(A: np.ndarray, B: np.ndarray, h: float) -> tuple[np.ndarray, np.ndarray]:
    n, m = B.shape
    M = expm(np.block([[A, B], [np.zeros((m, n + m))]]) * h)
    return M[:n, :n], M[:n, n:]


class Program:
    """A linear program over a horizon: states x[k] (k = 0..N) and inputs u[k] (k = 0..N-1), x[k+1] = Ad x[k] + Bd u[k] + Gd w[k], bounds and rows."""

    def __init__(self, Ad, Bd, Gd, w, x0, steps: int):
        self.n, self.m, self.N = Ad.shape[0], Bd.shape[1], steps
        self.size = (self.N + 1) * self.n + self.N * self.m
        self.eq, self.beq, self.ub, self.bub = [], [], [], []
        self.lo, self.hi = np.full(self.size, -np.inf), np.full(self.size, np.inf)
        for k in range(self.N):
            for i in range(self.n):
                row = {self.x(k + 1, i): 1.0}
                for j in range(self.n):
                    if Ad[i, j]:
                        row[self.x(k, j)] = row.get(self.x(k, j), 0.0) - Ad[i, j]
                for j in range(self.m):
                    if Bd[i, j]:
                        row[self.u(k, j)] = -Bd[i, j]
                self.eq.append(row)
                self.beq.append(float(Gd[i] @ w[k]))
        for i in range(self.n):
            self.lo[self.x(0, i)] = self.hi[self.x(0, i)] = x0[i]

    def x(self, k: int, i: int) -> int:
        return k * self.n + i

    def u(self, k: int, j: int) -> int:
        return (self.N + 1) * self.n + k * self.m + j

    def bound(self, col: int, lo: float | None = None, hi: float | None = None) -> None:
        if lo is not None:
            self.lo[col] = max(self.lo[col], lo)
        if hi is not None:
            self.hi[col] = min(self.hi[col], hi)

    def same(self, row: dict, value: float = 0.0) -> None:
        self.eq.append(row)
        self.beq.append(value)

    def most(self, row: dict, value: float) -> None:
        self.ub.append(row)
        self.bub.append(value)

    def within(self, row: dict, value: float) -> None:
        self.most(row, value)
        self.most({c: -a for c, a in row.items()}, value)

    def solve(self, cost: dict | None = None):
        def matrix(rows):
            M = lil_matrix((len(rows), self.size))
            for r, row in enumerate(rows):
                for c, a in row.items():
                    M[r, c] = a
            return M.tocsr()
        c = np.zeros(self.size)
        for col, a in (cost or {}).items():
            c[col] = a
        if np.any(self.lo > self.hi + 1e-9):
            return None
        got = linprog(c, A_ub=matrix(self.ub) if self.ub else None, b_ub=np.array(self.bub) if self.ub else None, A_eq=matrix(self.eq), b_eq=np.array(self.beq),
                      bounds=list(zip(self.lo, self.hi)), method="highs")
        return got.x if got.status == 0 else None


# ---------------------------------------------------------------------------------------------------------------------
# Front to back

def pitch_program(P: dict, x0, v0: float, shove: float, seconds: float = SECONDS, window: float = 0.0, way: float | None = None, pushed: float = 0.0,
                  above: int = 0, margin: float = 0.0, upright: float | None = None) -> tuple[Program, dict]:
    """x = (pitch, its rate, v), u = (the command as the speed it asks for, kv PWM; how far the body is from `upright`, for the cost). x0: where it is now;
    shove: deg/s of which `pushed` s have been given. window: from when the wheel may be above 52 counts a tick (for 99 ticks less `above`, the ticks it
    already was). way: the way it rolls (None: as v0, or as the shove if it stands). margin: kept from the lean's and the wheel's bounds (the flown law's)."""
    s = (float(np.sign(v0)) if abs(v0) >= 1.0 else float(np.sign(shove))) if way is None else way
    w2, c, tau, fc, rr = P["w2"], P["c"], P["tau"], P["fc"], P["rr"]
    A = np.array([[0.0, 1.0, 0.0], [w2, 0.0, -c / tau], [0.0, 0.0, -1.0 / tau]])
    B = np.array([[0.0], [c / tau], [1.0 / tau]])
    G = np.array([[0.0, 0.0], [1.0, -rr * s - c * fc * s], [0.0, -fc * s]])          # a push from outside (deg/s2); the constant terms of the way it rolls
    Ad, BGd = discrete(A, np.hstack([B, G]), STEP)
    Bd, Gd = np.hstack([BGd[:, :1], np.zeros((3, 1))]), BGd[:, 1:]
    N = round(seconds / STEP)
    left = max(0.0, SHOVE_S - pushed)
    w = np.array([[shove / SHOVE_S * min(1.0, max(0.0, (left - k * STEP) / STEP)), 1.0] for k in range(N)])
    p = Program(Ad, Bd, Gd, w, x0, N)
    top = P["kv"] * COMMAND
    k0, k1 = round(window / STEP), round(window / STEP) + (WHEEL[2] - 1 - above) // H
    cost = {}
    for k in range(N):
        p.bound(p.u(k, 0), -top, top)
        if upright is not None and k:                           # u[k, 1] >= |pitch[k] - upright|, and it costs
            p.most({p.x(k, 0): 1.0, p.u(k, 1): -1.0}, upright)
            p.most({p.x(k, 0): -1.0, p.u(k, 1): -1.0}, -upright)
            cost[p.u(k, 1)] = 1.0
        else:
            p.bound(p.u(k, 1), 0.0, 0.0)
    for k in range(1, N + 1):
        p.bound(p.x(k, 0), -LEAN + margin, LEAN - margin)
        cap = (WHEEL[0] if k0 <= k <= k1 else WHEEL[1]) - 0.5 - margin
        p.bound(p.x(k, 2), -cap, cap)
    for i in range(3):                                          # steady at the end: as a tenth of a second before, not tipping, within 0.6 m/s
        p.same({p.x(N, i): 1.0, p.x(N - 10, i): -1.0})
    p.same({p.x(N, 1): 1.0})
    p.bound(p.x(N, 2), -RIDE, RIDE)
    return p, {"top": top, "s": s, "cost": cost}


def pitch_caught(P: dict, v0: float, shove: float) -> bool:
    """Is there a command that catches a robot rolling steadily at v0 counts a tick from a shove of so many deg/s (+ forward)?"""
    at = steady(P, v0)
    for window in (0.0, 0.2, 0.4, 0.6):
        p, _ = pitch_program(P, (at["th"], 0.0, v0), v0, shove, window=window)
        if p.solve() is not None:
            return True
    return False


def largest(caught, hi: float = 400.0, to: float = 1.0) -> float:
    """The largest shove that is caught, by halving (0 if none is)."""
    if not caught(to):
        return 0.0
    lo = to
    if caught(hi):
        return hi
    while hi - lo > to:
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if caught(mid) else (lo, mid)
    return lo


def drive(P: dict, which: str) -> dict:
    """slow: the drive beyond the play (as fitted); quick: the motor alone, 15 ms, the friction the same in PWM (model.quick)."""
    return model.quick(P) if which == "quick" else dict(P)


def pitch_limit(job: tuple) -> float:
    which, mps, way = job
    P = drive(model.load(PARAMS), which)
    return largest(lambda size: pitch_caught(P, mps / MPS, way * size))


# ---------------------------------------------------------------------------------------------------------------------
# Sideways

def fly_motor(P: dict, name: str) -> tuple[float, float]:
    """(the most a reaction wheel's motor speeds it up from rest, units/s2; how much of that each unit of its speed takes)"""
    kw, b, c0, f = (P[f"{name}_{k}"] for k in ("kw", "b", "c0", "f"))
    return kw * (FLY_COMMAND - c0) - f, kw * b


def roll_program(P: dict, v0: float, shove: float, seconds: float = SECONDS, steer: bool = True, lean: float = 0.0) -> Program:
    """x = (roll, its rate, the rate of turning, A, B, A's acceleration, B's), u = how each acceleration changes in a step. v0: counts a tick, held by the drive.
    steer: A + B may turn the robot under the fall (only while it rolls). lean: deg it leans, still, when it begins."""
    vm = v0 * MPS
    rolls = steer and abs(v0) >= 1.0
    w2r, kr, kz = P["w2r"], P["kr"], P["kz"]
    A = np.zeros((7, 7))
    A[0, 1] = 1.0
    A[1, 0], A[1, 5], A[1, 6] = w2r, kr, -kr
    if rolls:
        patch = P["kp"] * P["lr"] / abs(vm)
        A[1, 2] = -w2r * vm / model.G
        A[2, 2], A[2, 0] = -patch - P["dz"], patch * vm / model.R_WHEEL
        A[2, 5] = A[2, 6] = -kz
    A[3, 5] = A[4, 6] = 1.0
    B = np.zeros((7, 2))
    G = np.zeros((7, 1))
    G[1, 0] = 1.0
    Ad, BGd = discrete(A, np.hstack([B, G]), STEP)
    Ad[5, 5] = Ad[6, 6] = 1.0
    Bd, Gd = np.zeros((7, 2)), BGd[:, 2:]
    Bd[5, 0] = Bd[6, 1] = 1.0                                   # the acceleration of the step after is this one's plus the change
    N = round(seconds / STEP)
    w = np.array([[shove / SHOVE_S * min(1.0, max(0.0, (SHOVE_S - k * STEP) / STEP))] for k in range(N)])
    p = Program(Ad, Bd, Gd, w, np.array([lean, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]), N)
    for j, name in enumerate(("a", "b")):
        most, per = fly_motor(P, name)
        rise = P[f"{name}_kw"] * P[f"rise_{name}"] * H             # the driver lets the command rise so fast (a fall of the command is taken as slow: a bound on the safe side)
        for k in range(N):
            p.bound(p.u(k, j), -rise, rise)
        for k in range(1, N + 1):
            cap = (FLY[0] if k * STEP < 0.49 else FLY[1] if k * STEP < 0.99 else FLY[2]) - 0.5
            p.bound(p.x(k, 3 + j), -cap, cap)
            p.most({p.x(k, 5 + j): 1.0, p.x(k, 3 + j): per}, most)
            p.most({p.x(k, 5 + j): -1.0, p.x(k, 3 + j): -per}, most)
        for k in range(N - 10, N + 1):
            p.bound(p.x(k, 5 + j), 0.0, 0.0)
    for k in range(1, N + 1):
        p.bound(p.x(k, 0), -LEAN, LEAN)
        if rolls:
            p.within({p.x(k, 2): 1.0, p.x(k, 0): -vm / model.R_WHEEL}, P["zmax"] * abs(vm) / P["lr"])
    for i in range(3):
        p.same({p.x(N, i): 1.0, p.x(N - 10, i): -1.0})
    p.same({p.x(N, 1): 1.0})
    return p


def roll_limit(job: tuple) -> float:
    mps, way, steer = job
    P = model.load(PARAMS)
    return largest(lambda size: roll_program(P, mps / MPS, way * size, steer=steer).solve() is not None)


# ---------------------------------------------------------------------------------------------------------------------
# The same limits flown on the whole model: a law that solves the program again every step, from the state it finds

def plant(P: dict, v0: float) -> dict:
    """model.step1's robot, rolling steadily at v0 counts a tick with the belt pulling (standing: 0)."""
    at = steady(P, v0)
    s = {k: 0.0 for k in model.STATE}
    s.update(th=at["th"], v=v0, ua=at["u"] / P["kv"], zr=at["s"])
    if P.get("play", 0.0) > 0.0:
        s.update(vw=v0, gap=0.5 * P["play"] * (at["s"] or 1.0), side=at["s"] or 1.0)
    return s


def pitch_flown(P: dict, v0: float, shove: float, seconds: float = SECONDS, before: float = 0.2) -> dict:
    """The law that plans again every 10 ms, on the whole model: did it catch the shove? (the stops are the firmware's: SF-1's 6 ticks, SF-5's 10 and 100)"""
    s = plant(P, v0)
    upright = steady(P, v0)["th"]
    lean = fast = faster = 0
    asked = s["ua"]
    above = 0
    for tick in range(-round(before / DT), round(seconds / DT)):
        if tick % H == 0:
            pushed = min(SHOVE_S, max(0.0, tick * DT))
            still = shove if 0 <= tick * DT < SHOVE_S else 0.0
            way = float(np.sign(s.get("vw", s["v"]))) if abs(s.get("vw", s["v"])) >= 0.5 else float(np.sign(still or s["th"] or 1.0))
            x0 = (s["th"], s["om"], s.get("vw", s["v"]))
            plan = None
            for window in (0.0, 0.2, 0.4):
                p, more = pitch_program(P, x0, v0, still, seconds=2.0, way=way, pushed=pushed, above=above if window == 0.0 else 0, window=window, margin=1.0,
                                        upright=upright)
                plan = p.solve(more["cost"])
                if plan is not None:
                    asked = plan[p.u(0, 0)] / P["kv"]
                    break
            if plan is None:                                    # no way inside the bounds: everything towards the fall
                fall = P["w2"] ** 0.5 * (s["th"] - steady(P, v0)["th"]) + s["om"]
                asked = COMMAND * float(np.sign(fall))
        push = shove / SHOVE_S if 0 <= tick * DT < SHOVE_S else 0.0
        model.step1(P, s, asked, 0.0, 0.0, True, (0.0, push, 0.0))
        v = abs(s.get("vw", s["v"]))
        lean = lean + 1 if abs(s["th"]) > LEAN else 0
        faster = faster + 1 if abs(s["v"]) > WHEEL[0] else 0
        fast = fast + 1 if abs(s["v"]) > WHEEL[1] else 0
        above = fast
        if lean >= 6 or faster >= 10 or fast >= WHEEL[2]:
            return {"caught": False, "t": tick * DT, "why": "lean" if lean >= 6 else "wheel", "th": s["th"], "v": v}
    return {"caught": abs(s["th"]) < 5.0 and abs(s["om"]) < 20.0, "t": seconds, "why": "", "th": s["th"], "v": s.get("vw", s["v"])}


def flown_limit(job: tuple) -> float:
    mps, way = job
    P = model.with_play(model.load(PARAMS))
    return largest(lambda size: pitch_flown(P, mps / MPS, way * size)["caught"], to=4.0)


def roll_flown(P: dict, shove: float, gain: float, unload: float, seconds: float = SECONDS) -> bool:
    """Standing, sideways, on the whole model: a law with two numbers. Both wheels against the fall while w roll + roll' says that it falls (gain), and
    against their own speed (unload < 0: it pushes on a little, the body comes to lean the other way, and its weight slows the wheels: without that SF-3's
    third clock, 110 for 1 s, ends a catch that had held). A wheel that would pass FLY_NEAR within two ticks is not pushed further.
    The stops are the firmware's (SF-1; SF-3's three clocks)."""
    s = {k: np.zeros(1) for k in model.STATE}
    w = P["w2r"] ** 0.5
    lean = 0
    clock = {"a": [0, 0, 0], "b": [0, 0, 0]}
    last = {"a": 0.0, "b": 0.0}
    for tick in range(round(seconds / DT)):
        want = gain * (w * s["ph"][0] + s["wph"][0]) + unload * (s["sa"][0] - s["sb"][0])
        pwm = {"a": -want, "b": want}
        for name in ("a", "b"):
            speed = s["s" + name][0]
            rate, last[name] = (speed - last[name]) / DT, speed
            if abs(speed + rate * 2 * DT) > FLY_NEAR and pwm[name] * speed > 0.0:
                pwm[name] = 0.0
            pwm[name] = float(np.clip(pwm[name], -FLY_COMMAND, FLY_COMMAND))
        push = shove / SHOVE_S if tick * DT < SHOVE_S else 0.0
        s = model.step(P, s, 0.0, pwm["a"], pwm["b"], True, (push, 0.0, 0.0), given={"v": np.zeros(1)})
        lean = lean + 1 if abs(s["ph"][0]) > LEAN else 0
        for name in ("a", "b"):
            speed, c = abs(s["s" + name][0]), clock[name]
            c[0] = c[0] + 1 if speed >= FLY[0] else 0
            c[1] = c[1] + 1 if speed >= FLY[1] else 0
            c[2] = max(0, c[2] + (1 if speed >= FLY[2] else -1))
            if c[0] >= 5 or c[1] >= 100 or c[2] >= 200:
                return False
        if lean >= 6:
            return False
    return bool(abs(s["ph"][0]) < 5.0 and abs(s["wph"][0]) < 20.0)


def roll_flown_limit(way: float) -> tuple[float, float, float]:
    P = model.load(PARAMS)
    return max((largest(lambda size, gain=gain, unload=unload: roll_flown(P, way * size, gain, unload), hi=200.0, to=2.0), gain, unload) for gain in (300.0, 600.0) for unload in (0.0, -6.0, -10.0, -16.0))


def still_limit(job: tuple) -> float:
    """Let go still at a lean: the largest that any law can catch, deg, with the lean's stop at `stop` (the robot's own, or a limit run's)."""
    axis, mps, stop = job
    global LEAN
    P, kept, LEAN = model.load(PARAMS), LEAN, stop
    try:
        if axis == "pitch":
            return largest(lambda lean: any(pitch_program(P, (lean, 0.0, mps / MPS), mps / MPS, 0.0, window=window, way=1.0)[0].solve() is not None for window in (0.0, 0.2, 0.4, 0.6)),
                           hi=stop - 0.01, to=0.1)
        return largest(lambda lean: roll_program(P, mps / MPS, 0.0, lean=lean).solve() is not None, hi=stop - 0.01, to=0.1)
    finally:
        LEAN = kept


STILL = (("pitch", 0.0, 15.0), ("pitch", 0.0, 30.0), ("roll", 0.0, 15.0), ("roll", 0.0, 25.0), ("roll", 0.5, 15.0), ("roll", 0.5, 25.0))


def limits(jobs: int | None = None) -> dict:
    """The whole map by physics: {"speeds", "pitch": {"slow", "quick"}: forward shoves, "roll": {"wheels", "steer"}: shoves to the left} in deg/s."""
    with ProcessPoolExecutor(jobs) as pool:
        out = {"speeds": list(SPEEDS), "pitch": {}, "roll": {}}
        for which in ("slow", "quick"):
            out["pitch"][which] = list(pool.map(pitch_limit, [(which, v, 1.0) for v in SPEEDS]))
        speeds = [v for v in SPEEDS if v >= 0.0]
        out["roll"]["speeds"] = speeds
        for name, steer in (("wheels", False), ("steer", True)):
            for way, side in ((1.0, "left"), (-1.0, "right")):
                out["roll"][f"{name}, {side}"] = list(pool.map(roll_limit, [(v, way, steer) for v in speeds]))
        out["still"] = [{"axis": axis, "m/s": mps, "stop": stop, "deg": deg} for (axis, mps, stop), deg in zip(STILL, pool.map(still_limit, STILL))]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="fly the limits on the whole model with the belt's play")
    ap.add_argument("--json", help="write the map here")
    ap.add_argument("--jobs", type=int, default=None)
    args = ap.parse_args()
    P = model.load(PARAMS)
    w = P["w2"] ** 0.5
    print(f"{PARAMS}: a fall front to back grows at {w:.2f} /s, sideways at {P['w2r'] ** 0.5:.2f} /s; a shove of 67 deg/s front to back is as a lean of 10 deg held still")
    m = limits(args.jobs)
    print("Front to back, a shove forward: the largest that any law can catch, deg/s (a shove backward at v is the same as this one at -v)")
    print("   rolling at m/s   " + "".join(f"{v:7.1f}" for v in m["speeds"]))
    for which in ("slow", "quick"):
        print(f"   {which + ' drive':16s} " + "".join(f"{x:7.0f}" for x in m["pitch"][which]))
    print("Sideways: the largest shove that any law can catch, deg/s")
    print("   rolling at m/s           " + "".join(f"{v:7.1f}" for v in m["roll"]["speeds"]))
    for name in ("wheels, left", "wheels, right", "steer, left", "steer, right"):
        print(f"   {name:24s} " + "".join(f"{x:7.0f}" for x in m["roll"][name]))
    print("Let go still at a lean, the largest that any law can catch: " + "; ".join(
        f"{'front to back' if x['axis'] == 'pitch' else 'sideways'}{f' at {x[chr(109) + chr(47) + chr(115)]:.1f} m/s' if x['m/s'] else ''}, the stop at {x['stop']:.0f} deg: {x['deg']:.1f} deg" for x in m["still"]))
    if args.check:
        with ProcessPoolExecutor(args.jobs) as pool:
            speeds = (-0.5, -0.25, 0.0, 0.25, 0.5)
            flown = list(pool.map(flown_limit, [(v, 1.0) for v in speeds]))
            sides = list(pool.map(roll_flown_limit, (1.0, -1.0)))
        m["flown"] = {"speeds": list(speeds), "pitch": flown, "roll": [x for x, _, _ in sides]}
        print("Flown on the whole model with the play, front to back: " + ", ".join(f"at {v:+.2f} m/s {x:.0f} deg/s" for v, x in zip(speeds, flown)))
        print("Flown on the whole model, sideways, standing: " + ", ".join(f"to the {side} {x:.0f} deg/s (gain {g:.0f}, unloading {u:.0f})" for side, (x, g, u) in zip(("left", "right"), sides)))
    if args.json:
        tidy = lambda x: round(x, 2) if isinstance(x, float) else [tidy(y) for y in x] if isinstance(x, list) else {k: tidy(y) for k, y in x.items()} if isinstance(x, dict) else x
        Path(args.json).write_text(json.dumps({"what": "the largest shove (deg/s, 0.1 s long) that ANY law can catch, by linear programs on " + PARAMS + "; 400 means 400 or more",
                                               **tidy(m)}, separators=(",", ":")).replace('},"', '},\n"').replace('],"', '],\n"') + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
