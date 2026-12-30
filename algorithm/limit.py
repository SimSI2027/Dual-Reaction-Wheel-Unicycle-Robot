# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How good can it be, by physics? The fastest leg and the fastest stop that the model allows, and the loops' sensitivity peaks.

    python algorithm/limit.py

The fastest leg and stop (the owner's order F26). Front to back the model is, for small angles (docs/ALGORITHM.md, chapter 2; algorithm/model.py),

    pitch''  =  w2 pitch  +  c v'              v: the drive wheel's speed, v' its acceleration; c < 0: speeding up tips the body back

so the body must first be leant before the wheel may speed up, and leant back before it may brake, and to lean it the wheel has to roll the other way
first. That is linear in (pitch, its rate, v, the place) with v' as the input, so "is there a leg of N ticks?" is a linear program: find v'[0..N) with

    the model's equations in every tick,
    |pitch| <= LEAN (9 deg: what set 5 plans a brake at, 8.9),     |v| <= TOP (0.56 m/s: the most the simulated robots reached below SF-5),
    |v' + v / tau| <= what the motor can push with the command at its limit, with the friction on its side whichever way it rolls,
    from standing upright at 0 to standing upright at 1.46 m (or from 0.5 m/s, upright, to standing upright anywhere).

The smallest N for which it has a solution is the limit: no law, plan or tuning on this model can be faster within those three bounds. It is a lower bound
in a second way too: the reaction wheels, the play in the drive, the driver's lag and the sensors' noise are left out, and each only costs time.

The sensitivity peak: the largest factor by which the closed loop makes a disturbance at the motor's command larger, over all frequencies (1: it never
does; 2 is the usual bound for a robust loop, and it means that the loop's curve stays at least 0.5 away from the point of instability).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import law  # noqa: E402
import model  # noqa: E402

DT = model.DT
MPS = model.M / DT                      # m/s for each count a tick
LEAN = 9.0                              # deg
TOP = 0.56                              # m/s
LEG = 1.46                              # m
FROM = 0.5                              # m/s
COMMAND = 6000.0                        # PWM: the drive's command at its limit (fw_defs.h, DRIVE_CMD_MAX)


def feasible(P: dict, n: int, leg: float | None, start: float = 0.0, lean: float = LEAN, top: float = TOP, motor: bool = True, upright: bool = True):
    """Is there a way in n ticks? leg: metres from standing to standing; None: from `start` m/s to standing, wherever (upright=False: until the wheel stands against the body,
    however the body leans then: no bound worth the name, 0.04 s, since the body then falls). Returns the solution (pitch, v) or None.
    Unknowns for k = 0..n: pitch, rate, v (counts a tick), place (counts); for k = 0..n-1: a = v' (counts a tick a second)."""
    N = n + 1
    th, om, v, x, a = (lambda k: k), (lambda k: N + k), (lambda k: 2 * N + k), (lambda k: 3 * N + k), (lambda k: 4 * N + k)
    size = 4 * N + n
    rows = 4 * n + 8
    A = lil_matrix((rows, size))
    b = np.zeros(rows)
    r = 0
    for k in range(n):                  # the model's own step (model.step1: the rate first, then the angle with the new rate)
        A[r, om(k + 1)], A[r, om(k)], A[r, th(k)], A[r, a(k)] = 1.0, -1.0, -P["w2"] * DT, -P["c"] * DT
        r += 1
        A[r, th(k + 1)], A[r, th(k)], A[r, om(k + 1)] = 1.0, -1.0, -DT
        r += 1
        A[r, v(k + 1)], A[r, v(k)], A[r, a(k)] = 1.0, -1.0, -DT
        r += 1
        A[r, x(k + 1)], A[r, x(k)], A[r, v(k)] = 1.0, -1.0, -1.0
        r += 1
    v0 = start / MPS
    for col, value in ((th(0), 0.0), (om(0), 0.0), (v(0), v0), (x(0), 0.0), (v(n), 0.0), *(((th(n), 0.0), (om(n), 0.0)) if upright else ())):
        A[r, col] = 1.0
        b[r] = value
        r += 1
    if leg is not None:
        A[r, x(n)] = 1.0
        b[r] = leg / model.M
        r += 1
    bounds = [(-lean, lean)] * N + [(None, None)] * N + [(-top / MPS, top / MPS)] * N + [(None, None)] * N + [(None, None)] * n
    G = h = None
    if motor:                           # v' = (kv u - v) / tau -+ fc, |u| <= COMMAND; the friction is counted as a help either way (a bound, not a plan)
        G = lil_matrix((2 * n, size))
        h = np.zeros(2 * n)
        push = P["kv"] * (COMMAND - P["u0"]) / P["tau"]
        for k in range(n):
            G[2 * k, a(k)], G[2 * k, v(k)] = 1.0, 1.0 / P["tau"]
            h[2 * k] = push + P["fc"]
            G[2 * k + 1, a(k)], G[2 * k + 1, v(k)] = -1.0, -1.0 / P["tau"]
            h[2 * k + 1] = push + P["fc"]
        G = G.tocsr()
    out = linprog(np.zeros(size), A_ub=G, b_ub=h, A_eq=A[:r].tocsr(), b_eq=b[:r], bounds=bounds, method="highs")
    if out.status != 0:
        return None
    return out.x[:N], out.x[2 * N:3 * N] * MPS


def fastest(P: dict, leg: float | None, start: float = 0.0, **kw) -> dict:
    """The smallest number of ticks with a solution, by halving."""
    lo, hi = 1, 100 if leg is None else 600
    while feasible(P, hi, leg, start, **kw) is None:
        lo, hi = hi, 2 * hi
        if hi > 6400:
            raise RuntimeError("no way found")
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if feasible(P, mid, leg, start, **kw) is None:
            lo = mid
        else:
            hi = mid
    pitch, speed = feasible(P, hi, leg, start, **kw)
    return {"s": hi * DT, "lean": float(np.abs(pitch).max()), "top": float(speed.max()), "least": float(speed.min())}


def limits(P: dict | None = None) -> dict:
    P = model.load() if P is None else P
    return {
        "leg": fastest(P, LEG), "stop": fastest(P, None, FROM),
        "leg_no_motor": fastest(P, LEG, motor=False), "stop_no_motor": fastest(P, None, FROM, motor=False),
        "leg_15": fastest(P, LEG, lean=15.0), "stop_15": fastest(P, None, FROM, lean=15.0),
        "per_degree": -P["w2"] / P["c"] * MPS,          # m/s2 of steady speeding up for each degree of lean
    }


def peak(d: dict, points: int = 4000) -> tuple[float, float]:
    """(the largest |S|, its frequency in Hz): S = 1 / (1 + L) at the command, L the loop as the firmware runs it (law.loop: the plant, the commands on their way,
    the observer). With M the closed loop's matrix, row its command and e the place where a command enters: S(z) = 1 + row (z I - M)^-1 e."""
    M = law.loop(d)
    n = d["A"].shape[0]
    row, e = M[n, :].copy(), np.zeros(M.shape[0])
    e[n] = 1.0
    best = (0.0, 0.0)
    eye = np.eye(M.shape[0])
    for w in np.geomspace(0.02, 0.5 / DT, points):           # Hz, up to half the tick's rate
        z = np.exp(2j * np.pi * w * DT)
        s = abs(1.0 + row @ np.linalg.solve(z * eye - M, e))
        if s > best[0]:
            best = (float(s), float(w))
    return best


def sensor_peaks(d: dict, points: int = 3000) -> list[tuple[float, float]]:
    """The same for each sensor's own loop, broken alone (the angle, the gyro, the encoder): a disturbance n on that reading reaches the command of the same
    tick through the observer's correction (xc = xp + M (y + n - C xp)) and stays in the observer; S_i(z) = 1 + Cp_i (z I - M)^-1 B_i."""
    M = law.loop(d)
    n, N, D = d["A"].shape[0], M.shape[0], d["delay"]
    K, Mf, Ao, Cp = d["K"], d["M"], d["Ao"], d["Cp"]
    kx = K[0, :K.shape[1] - D]
    Bn = np.zeros((N, Mf.shape[1]))
    for j, col in enumerate(d["feedback"]):
        if col is not None:
            Bn[n, :] -= kx[j] * Mf[col, :]
    for col, g in d.get("forward", {}).items():
        Bn[n, :] += g * Mf[col, :]
    Bn[n + D:, :] = Ao @ Mf
    Cx = np.zeros((Cp.shape[0], N))
    Cx[:, :n] = Cp
    best = [(0.0, 0.0)] * Cp.shape[0]
    eye = np.eye(N)
    for w in np.geomspace(0.02, 0.5 / DT, points):
        z = np.exp(2j * np.pi * w * DT)
        S = np.eye(Cp.shape[0]) + Cx @ np.linalg.solve(z * eye - M, Bn)
        for i in range(Cp.shape[0]):
            if abs(S[i, i]) > best[i][0]:
                best[i] = (float(abs(S[i, i])), float(w))
    return best


def peaks(P: dict | None = None) -> dict:
    P = model.load() if P is None else P
    D = law.design_all(P)
    loops = {"front to back": D["pitch"], "front to back, standing": {**D["pitch"], "forward": {}}, "sideways": D["roll"]}
    return {name: {"command": peak(d), "sensors": sensor_peaks(d)} for name, d in loops.items()}


def main() -> int:
    P = model.load()
    m = limits(P)
    print(f"A degree of lean is {m['per_degree']:.3f} m/s2 of speeding up or braking (w2 / |c|).")
    print(f"The fastest leg of {LEG} m, standing to standing, lean <= {LEAN:.0f} deg, speed <= {TOP} m/s, the motor's push: {m['leg']['s']:.2f} s "
          f"(it leans {m['leg']['lean']:.1f} deg and reaches {m['leg']['top']:.2f} m/s); without the motor's bound {m['leg_no_motor']['s']:.2f} s; with 15 deg {m['leg_15']['s']:.2f} s")
    print(f"The fastest stop from {FROM} m/s to standing upright, the same bounds: {m['stop']['s']:.2f} s (it leans {m['stop']['lean']:.1f} deg, and speeds up to {m['stop']['top']:.2f} m/s first); "
          f"without the motor's bound {m['stop_no_motor']['s']:.2f} s; with 15 deg {m['stop_15']['s']:.2f} s")
    for name, k in peaks(P).items():
        print(f"The sensitivity peak {name}: {k['command'][0]:.2f} at {k['command'][1]:.1f} Hz at the command; each sensor's own loop (angle, gyro, encoder): "
              + ", ".join(f"{s:.2f} at {w:.1f} Hz" for s, w in k["sensors"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
