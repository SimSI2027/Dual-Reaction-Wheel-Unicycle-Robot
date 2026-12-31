# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F28: how long can a lean be held? A linear program on the fitted model, front to back. Nothing here talks to a robot.

    python algorithm/lean_lp.py [params-flight10.json] [--top 0.64]

The model (docs/ALGORITHM.md, chapter 2):  q'' = w2 q - c v',  v' = (u - v) / tau,  with the lean q in deg, the wheel's speed v and the speed its command asks
for, u, in counts a tick, both within the top speed. The robot stands upright and still, leans to q0 or more for T seconds on end, and is upright and steady again
at the end. For each q0 the longest T for which such a command exists is found by bisection, each try one linear program (the window's beginning is tried at
several times). The Chief of Staff's figures for a wheel of up to 0.64 m/s on params-flight10.json were 8.6 deg for 1.0 s, 12.3 for 0.6 s, 17.6 for 0.3 s and
23.8 for a moment: this is the check of them (scripts/verify_algorithm.py holds it).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from scipy.linalg import expm
from scipy.optimize import linprog

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "algorithm")]
import model  # noqa: E402

DT = 0.01                 # s: the program's step (two ticks)
COUNT = 1.0 / 75.0        # m/s for a count a tick


def steps(P: dict) -> tuple[np.ndarray, np.ndarray]:
    """One step of [q, q', v] under the command u (a speed)."""
    w2, c, tau = P["w2"], abs(P["c"]), P["tau"]
    A = np.array([[0.0, 1.0, 0.0], [w2, 0.0, c / tau], [0.0, 0.0, -1.0 / tau]])
    B = np.array([0.0, -c / tau, 1.0 / tau])
    M = expm(np.block([[A, B[:, None]], [np.zeros((1, 4))]]) * DT)
    return M[:3, :3], M[:3, 3]


def holds(P: dict, q0: float, seconds: float, top: float, begins: float, whole: float = 4.0, v0: float = 0.0, asks: float | None = None) -> bool:
    """Is there a command that leans q0 or more from `begins` for `seconds`, with wheel and command within the top speed, upright and steady at the end?"""
    A, B = steps(P)
    n = round(whole / DT)
    G = np.zeros((n + 1, 3, n))                          # x[k] = A^k x0 + G[k] u
    x0 = np.zeros((n + 1, 3))
    x0[0] = [0.0, 0.0, v0]
    for k in range(n):
        G[k + 1] = A @ G[k]
        G[k + 1][:, k] += B
        x0[k + 1] = A @ x0[k]
    rows, rhs = [], []
    i, j = round(begins / DT), round((begins + seconds) / DT)
    if j >= n - 20:
        return False
    for k in range(i, j + 1):                            # q >= q0 in the window
        rows.append(-G[k, 0]); rhs.append(x0[k, 0] - q0)
    for k in range(1, n + 1):                            # the wheel within its top speed, the lean never beyond 45 deg either way
        rows.append(G[k, 2]); rhs.append(top - x0[k, 2])
        rows.append(-G[k, 2]); rhs.append(top + x0[k, 2])
    for k in range(1, n + 1, 2):
        rows.append(G[k, 0]); rhs.append(45.0 - x0[k, 0])
        rows.append(-G[k, 0]); rhs.append(45.0 + x0[k, 0])
    eq = np.vstack([G[n, 0], G[n, 1], G[n - 10, 0], G[n - 10, 1]])    # upright and not tipping at the end, and ten steps before it
    beq = -np.array([x0[n, 0], x0[n, 1], x0[n - 10, 0], x0[n - 10, 1]])
    got = linprog(np.zeros(n), A_ub=np.array(rows), b_ub=np.array(rhs), A_eq=eq, b_eq=beq, bounds=[(-(asks or top), asks or top)] * n, method="highs")
    return got.status == 0


def longest(P: dict, q0: float, top: float, v0: float = 0.0, asks: float | None = None) -> float:
    """The longest time q0 can be held, s (to 0.02 s); 0 if not at all."""
    def can(seconds: float) -> bool:
        return any(holds(P, q0, seconds, top, begins, v0=v0, asks=asks) for begins in (0.15, 0.25, 0.35, 0.5, 0.7))
    if not can(0.0):
        return 0.0
    lo, hi = 0.0, 2.5
    while hi - lo > 0.02:
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if can(mid) else (lo, mid)
    return lo


def closed(P: dict, q0: float, top: float) -> float:
    """The same by one line of algebra: holding q0 changes the wheel's speed by (w2 / c) q0 a second, and tipping in and out costs w q0 (1 + w tau) / c each, out of twice the top speed."""
    w2, c, tau = P["w2"], abs(P["c"]), P["tau"]
    w = np.sqrt(w2)
    return max(0.0, (2.0 * top - 2.0 * w * q0 * (1.0 + w * tau) / c) / (w2 / c * q0))


def table(P: dict, top: float, leans=(8.6, 12.3, 17.6, 23.8), asks: float | None = None) -> list[tuple[float, float, float]]:
    return [(q, longest(P, q, top, asks=asks), closed(P, q, top)) for q in leans]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("params", nargs="?", default="params-flight10.json")
    ap.add_argument("--top", type=float, default=0.64, help="m/s: the wheel's top speed, and what its command can ask for")
    args = ap.parse_args()
    P = model.load(args.params)
    top = args.top / COUNT
    print(f"{args.params}: w = {np.sqrt(P['w2']):.2f} /s, c = {abs(P['c']):.2f} deg/s2 per count a tick per s, tau = {1000 * P['tau']:.0f} ms; a degree of lean is "
          f"{P['w2'] / abs(P['c']) * COUNT:.3f} m/s2; the wheel within {args.top:.2f} m/s")
    said = {8.6: 1.0, 12.3: 0.6, 17.6: 0.3, 23.8: 0.0}
    for pwm in (None, 6000.0, 7000.0):
        asks = None if pwm is None else P["kv"] * pwm
        print("the command asks for no more than the wheel's top speed:" if pwm is None else f"the command up to {pwm:.0f} PWM (it asks for {asks * COUNT:.2f} m/s), the wheel still within {args.top:.2f}:")
        for q, lp, alg in table(P, top, asks=asks):
            print(f"   {q:4.1f} deg: held for {lp:.2f} s by the linear program (the Chief of Staff's: {said[q]:.1f} s); by the one line of algebra {alg:.2f} s")
        print("   " + ", ".join(f"{q:.1f} deg {longest(P, q, top, asks=asks):.2f} s" for q in (9.0, 10.5, 12.0, 14.0, 16.0, 20.0, 26.0, 30.0)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
