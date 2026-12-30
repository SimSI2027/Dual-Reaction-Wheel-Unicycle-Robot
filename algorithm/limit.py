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

The sensitivity peak: the largest factor by which the closed loop makes a disturbance larger at the place where it comes in, over all frequencies (1: it never does; 2 is
the usual bound for a robust loop, and it means that the loop's curve stays at least 0.5 away from the point of instability). At the motor, where the observer is not told
of it, and on each sensor (closed(), peak()).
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


DRIVES = (law.TAU_BEFORE, 0.034, 0.080, 0.125)   # s: the drive's time constant: the model before F23 (14.6 ms), the one the law is computed for, F23's fit, the fit with flight 9


def closed(d: dict) -> dict:
    """The closed loop as the firmware runs it (law.loop: the plant, the commands on their way, the observer), with two things put right (the owner's check, flight 10's order):

    - the friction the observer finds is not fed forward at once: it goes through the firmware's own slow filter (control_alg.c, ALG_FRICTION_LEARNS, 0.5 s) first.
      One more state g: g = g + (DT / 0.5 s) (friction - g), then the command has gain * g. Its limits (0 to twice the friction) are left out: this is the loop inside them;
    - a disturbance enters at the motor (`motor`: Bp, the plant's own input, behind the commands on their way) and nobody tells the observer. Until F26 it entered at the
      command, which the observer is told: it then knew the disturbance, and the peak came out too small (1.31).

    Returns the matrix, where each disturbance enters (motor; the angle, the gyro, the encoder) and what is read for each loop."""
    bare = {**d, "forward": {}}
    M = law.loop(bare)
    n, N, D = d["A"].shape[0], M.shape[0], d["delay"]
    Mf, C, Cp, Ao, K = d["M"], d["C"], d["Cp"], d["Ao"], d["K"]
    no = Ao.shape[0]
    xc = np.zeros((no, N))                               # the corrected estimate over the state, and over the sensors' disturbances
    xc[:, :n], xc[:, n + D:] = Mf @ Cp, np.eye(no) - Mf @ C
    sensors = np.zeros((N, Mf.shape[1]))
    for j, col in enumerate(d["feedback"]):
        if col is not None:
            sensors[n, :] -= K[0, j] * Mf[col, :]
    sensors[n + D:, :] = Ao @ Mf
    ahead = d.get("forward", {})
    if ahead:
        (col, gain), share = next(iter(ahead.items())), DT / law.FRICTION_LEARNS
        big = np.zeros((N + 1, N + 1))
        big[:N, :N] = M
        big[N, :N], big[N, N] = share * xc[col], 1.0 - share
        big[n, :] += gain * big[N, :]                    # this tick's command has this tick's g (alg_pitch: a.fed is moved first, then used)
        more = np.vstack([sensors, share * Mf[col][None, :]])
        more[n, :] += gain * more[N, :]
        M, sensors, N = big, more, N + 1
    motor = np.zeros(N)
    motor[:n] = d["B"][:, 0]
    felt = np.zeros(N)
    felt[n + D - 1] = 1.0                                # the command the motor gets in this tick
    read = np.zeros((Cp.shape[0], N))
    read[:, :n] = Cp
    return {"M": M, "motor": motor, "felt": felt, "sensors": sensors, "read": read}


def peak(d: dict, points: int = 3000) -> dict:
    """The largest |S| over all frequencies and where it is (Hz), for the motor and for each sensor's own loop broken alone (the angle, the gyro, the encoder).
    S(z) = 1 + read (z I - M)^-1 enter: how large a disturbance is at the place where it comes in, once the loop has answered it."""
    c = closed(d)
    M, eye = c["M"], np.eye(c["M"].shape[0])
    if law.spectral(M) >= 1.0:
        raise RuntimeError("this loop is not stable: it has no sensitivity peak")
    best = {k: (0.0, 0.0) for k in ("motor", "angle", "gyro", "encoder")}
    enter = np.column_stack([c["motor"], c["sensors"]])
    out = np.vstack([c["felt"], c["read"]])
    for w in np.geomspace(0.02, 0.5 / DT, points):       # Hz, up to half the tick's rate
        S = 1.0 + np.einsum("ij,ji->i", out, np.linalg.solve(np.exp(2j * np.pi * w * DT) * eye - M, enter))
        for name, s in zip(best, np.abs(S)):
            if s > best[name][0]:
                best[name] = (float(s), float(w))
    return best


def peaks(P: dict | None = None, drives=DRIVES) -> dict:
    """The law that flies, against a drive as quick or as slow as each of the four models of it (the friction fed forward only while it drives), and sideways."""
    P = model.load() if P is None else P
    D = law.design_all(P)
    out = {}
    for ahead, name in ((D["pitch"]["forward"], "driving"), ({}, "standing")):
        for tau in drives:
            A, B = law.discrete(*law.part(dict(P, tau=tau), law.PITCH, [0]))
            out[f"{name}, drive of {1000 * tau:.0f} ms"] = peak({**D["pitch"], "A": A, "B": B, "forward": ahead})
    out["sideways"] = peak(D["roll"])
    return out


def main() -> int:
    P = model.load()
    m = limits(P)
    print(f"A degree of lean is {m['per_degree']:.3f} m/s2 of speeding up or braking (w2 / |c|).")
    print(f"The fastest leg of {LEG} m, standing to standing, lean <= {LEAN:.0f} deg, speed <= {TOP} m/s, the motor's push: {m['leg']['s']:.2f} s "
          f"(it leans {m['leg']['lean']:.1f} deg and reaches {m['leg']['top']:.2f} m/s); without the motor's bound {m['leg_no_motor']['s']:.2f} s; with 15 deg {m['leg_15']['s']:.2f} s")
    print(f"The fastest stop from {FROM} m/s to standing upright, the same bounds: {m['stop']['s']:.2f} s (it leans {m['stop']['lean']:.1f} deg, and speeds up to {m['stop']['top']:.2f} m/s first); "
          f"without the motor's bound {m['stop_no_motor']['s']:.2f} s; with 15 deg {m['stop_15']['s']:.2f} s")
    print("The sensitivity peaks, at the motor (the observer is not told) and for each sensor's own loop:")
    for name, k in peaks(P).items():
        print(f"  {name:26s}" + "   ".join(f"{where} {s:.2f} at {w:4.1f} Hz" for where, (s, w) in k.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
