# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Front to back only, in Python: the law as mathematics (floats) around the nonlinear model, to choose between designs before any C is written.
Sideways the body is held (roll and heading clamped). A design is judged as flown runs are: standing.of()."""
from __future__ import annotations

import math

import numpy as np

import law
import model
import standing

DT = model.DT


class PitchLaw:
    """One tick: correct the estimate with what the sensors say, command, predict. Exactly the firmware's order (control_alg.c)."""

    def __init__(self, d: dict, P: dict, hum: float = 0.0, forward: float = 1.0, slip: float = 0.0):
        self.d, self.P, self.hum, self.fwd, self.slip = d, P, hum, forward, slip
        self.x = np.zeros(6)
        self.u1 = 0.0
        self.up = False

    def step(self, y_th, y_om, y_v, v_ref=0.0, a_ref=0.0, place=0.0, limit=6048.0):
        d, P = self.d, self.P
        e = np.array([y_th, y_om, y_v]) - d["C"] @ self.x
        xc = self.x + d["M"] @ e
        K = d["K"][0]
        th_ref = -P["c"] * a_ref / P["w2"]
        u_ref = (v_ref + P["tau"] * a_ref) / P["kv"]
        u = u_ref - (K[0] * (xc[0] - th_ref) + K[1] * xc[1] + K[2] * (xc[2] - v_ref) + K[3] * (xc[3] - u_ref) + K[4] * place + K[5] * (self.u1 - u_ref))
        u += self.fwd * P["tau"] / P["kv"] * xc[4]
        u = max(-limit, min(limit, u))
        self.x = d["Ao"] @ xc + d["Bo"][:, 0] * self.u1
        self.u1 = u
        self.up = not self.up
        return u + (self.hum if self.up else -self.hum), xc


def stand(P_true: dict, d: dict, P: dict, seconds: float = 40.0, seed: int = 0, hum: float = 0.0, forward: float = 1.0, late: float = 0.86, start=(0.5, 0.0), drive=None) -> dict:
    rng = np.random.default_rng(seed)
    s = {k: 0.0 for k in model.STATE}
    s["th"] = start[0]
    L = PitchLaw(d, P, hum, forward)
    n = int(seconds / DT)
    pwm, cnt, pit, est = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros((n, 6))
    frac, place, unrest = 0.0, 0.0, 0.0
    prev = (s["th"], s["om"])
    offset = 0.4                                          # the stored zero is this far off the real balance point
    keep = math.exp(-2 * math.pi * 2.5 * DT)
    for k in range(n):
        t = k * DT
        v_ref = a_ref = 0.0
        if drive is not None:
            v_ref, a_ref = drive(t)
        th_seen = prev[0] + late * (s["th"] - prev[0]) if late <= 1 else prev[0]     # the sensor is 4.3 ms old: 0.86 of the way from the tick before
        om_seen = prev[1] + late * (s["om"] - prev[1])
        prev = (s["th"], s["om"])
        frac += s["v"]
        c = round(frac)
        frac -= c
        place += c - v_ref
        u, xc = L.step(th_seen + offset + rng.normal(0, 0.03), om_seen + rng.normal(0, 0.2), float(c), v_ref, a_ref, place)
        unrest = keep * unrest + math.sqrt(1 - keep * keep) * rng.normal()
        push = (0.0, 10.0 * rng.normal() + 5.0 * unrest, 0.0)
        model.step1(P_true, s, u, 0.0, 0.0, True, push)
        s["ph"] = s["wph"] = s["ps"] = s["wps"] = 0.0
        pwm[k], cnt[k], pit[k], est[k] = u, c, s["th"], xc
        if abs(s["th"]) > 30:
            return {"fell": True, "seconds": t}
    i0 = int(5.0 / DT)
    out = standing.of(pwm[i0:], cnt[i0:], pit[i0:]) if drive is None else {}
    out.update(fell=False, th_rms=float(np.std(pit[i0:])), place_mm=float(np.ptp(np.cumsum(cnt[i0:])) * model.M * 1000), b=float(est[-200:, 5].mean()), f_sd=float(est[i0:, 4].std()),
               u_rms=float(np.std(pwm[i0:])), pwm=pwm, cnt=cnt, pit=pit, est=est)
    return out


def robots(n: int, off: float = 0.2):
    import robot_world
    return [robot_world.robot(7000 + i, off)["algo"] for i in range(n)]


def judge(d: dict, P: dict, n: int = 12, **kw) -> str:
    rows = [stand(Q, d, P, seed=i, **kw) for i, Q in enumerate(robots(n))]
    fell = sum(r["fell"] for r in rows)
    ok = [r for r in rows if not r["fell"]]
    if not ok:
        return f"fell {fell} of {n}"
    sec, jag, fl = (sum(r[k] for r in ok) for k in ("seconds", "jagged", "flips"))
    return (f"fell {fell} of {n}; jagged {100 * jag / max(1, sec):.0f} %, flips {fl / max(1, sec):.1f}/s, pitch rate {np.median([r['rate'] for r in ok]):.1f} deg/s, rocks {np.median([r['rock_mm'] for r in ok]):.1f} mm/s, "
            f"wanders {np.median([r['place_mm'] for r in ok]):.0f} mm, pitch sd {np.median([r['th_rms'] for r in ok]):.2f} deg, PWM sd {np.median([r['u_rms'] for r in ok]):.0f}")


if __name__ == "__main__":
    import itertools
    P = model.load()
    for dr, fw, hum, fwd in itertools.product((150, 300, 800), (15, 60), (0, 400), (0, 1)):
        d = law.finish_pitch(law.design_pitch(P, {**law.TOLERANCES, "drive": dr}, {**law.NOISE, "friction_walk": fw, "zero_walk": 0.08}))
        print(f"drive tol {dr}, friction walk {fw}, hum {hum}, fed forward {fwd}: {judge(d, P, hum=hum, forward=fwd)}", flush=True)
