# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The drive with play between motor and wheel, held against the flown recordings.

    python algorithm/play.py

The fitted model's drive is one mass with one time constant (80 ms). Flown facts contradict each other about it (docs/ALGORITHM.md, chapter 3): the
recordings of drives want 55 to 110 ms, the roughness of standing wants 15. One piece of physics gives both: the encoder sits on the motor, and
between motor and wheel there is play (the belt, the gears). Inside the play the motor turns alone, with its own small inertia: quickly. At either
end of it the motor carries the wheel and the robot: slowly. Two numbers, and neither is fitted here:

    play   1.0 count at the encoder    what the firmware itself believes of the belt with the tension wheel on (flown: note 14 says 1.0 count, the
                                       least its learning can say, all 215 times it is told on flights 7 and 8)
    share  14.6 ms / 80 ms = 0.18      the motor's share of the inertia: alone it answers as the model before F23 said (bench, belt slack)

sim() is that drive alone, for many recordings at once; model.step() and model.step1() have the same lines inside the whole robot (same(), below,
holds the three against each other). against() asks the question that can be asked of flown data: does the wheel's recorded speed follow its recorded command
better with the play than without, in recordings no fit saw?
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit  # noqa: E402
import model  # noqa: E402


def sim(P: dict, u: np.ndarray, v0: np.ndarray, play: float, share: float, warm: np.ndarray | None = None, sub: int = model.SUB) -> np.ndarray:
    """The encoder's speed (counts a tick) at the beginning of each tick, from the command u (PWM, + forward), shape (recordings, ticks).
    warm: recorded speeds; for as many ticks as it has columns the motor is set to them (as fit._sim_drive does before it lets the model run)."""
    n, m = u.shape
    h = model.DT / sub
    kv, tau, fc, fs = P["kv"], P["tau"], P["fc"], P["fs"]
    lag = 1.0 - math.exp(-h / P["ta"])
    vm, vw, ua = v0.astype(float).copy(), v0.astype(float).copy(), u[:, 0].astype(float).copy()
    side = np.where(ua >= 0, 1.0, -1.0) if play > 0 else np.ones(n)          # it begins at the end of the play its command pushes on
    gap = 0.5 * play * side
    out = np.zeros((n, m))
    for k in range(m):
        out[:, k] = vm
        for _ in range(sub):
            ua = ua + (u[:, k] - ua) * lag
            force = (kv * ua - vm) / tau
            slow = np.abs(vm) < 0.05
            held = slow & (np.abs(force) < fs)
            way = np.where(held, 0.0, np.where(slow, np.sign(force), np.sign(vm)))
            nv = np.where(held, 0.0, vm + (force - fc * way) * h)
            nv = np.where(~held & (nv * vm < 0) & (np.abs(force) < fs), 0.0, nv)
            if play <= 0:
                vm = vw = nv
                continue
            through = np.where(held, force, (1.0 - share) * (nv - vm) / h + fc * way)      # what goes through the belt to the wheel
            stay = (side != 0) & (through * side >= 0)
            alone = vm + force / share * h                                                  # the motor alone, the wheel coasts
            coast = np.where(np.abs(vw) < 0.05, 0.0, vw - np.sign(vw) * np.minimum(np.abs(vw), fc / (1.0 - share) * h))
            g = gap + (alone - coast) * h / model.DT
            hit = ~stay & (np.abs(g) >= 0.5 * play)
            both = share * alone + (1.0 - share) * coast
            side = np.where(stay, side, np.where(hit, np.sign(g), 0.0))
            gap = np.where(stay, gap, np.clip(g, -0.5 * play, 0.5 * play))
            vm = np.where(stay, nv, np.where(hit, both, alone))
            vw = np.where(stay, nv, np.where(hit, both, coast))
        if warm is not None and k < warm.shape[1] - 1:
            vw = np.where(side != 0, warm[:, k + 1], vw)
            vm = warm[:, k + 1].astype(float)
    return out


def against(part: str = "test", P: dict | None = None, play: float = model.PLAY, tau_motor: float = model.TAU_MOTOR) -> dict:
    """How well the recorded wheel follows its recorded command (200 rows a second, the error as fit.stage_drive counts it): without and with the play."""
    P = P or model.load()
    w = fit.windows(part)
    u, flown = -w["pwm_c"].astype(float), w["drive"].astype(float)
    smooth = lambda a: (a[:, 6:-2] + a[:, 7:-1] + a[:, 8:]) / 3          # the encoder counts whole counts: compare means of three rows  # noqa: E731
    stands = np.abs(flown).mean(axis=1) < 1.0
    result = {"windows": len(stands), "standing": int(stands.sum())}
    square = {}
    for name, p in (("without", 0.0), ("with", play)):
        d = smooth(sim(P, u, flown[:, 0], p, tau_motor / P["tau"], warm=flown[:, :7])) - smooth(flown)
        square[name] = (d ** 2).mean(axis=1)
        result[name] = {"all": float(np.sqrt((d ** 2).mean())), "standing": float(np.sqrt((d[stands] ** 2).mean())), "rolling": float(np.sqrt((d[~stands] ** 2).mean()))}
    root = lambda name, sel: float(np.sqrt(square[name][sel].mean()))  # noqa: E731
    result["sessions"] = {s: (root("without", sel), root("with", sel)) for s in sorted(set(w["session"])) for sel in [np.array([x == s for x in w["session"]])]}
    rng = np.random.default_rng(1)      # how sure: the windows drawn again 1,000 times
    gains = [root("without", pick) - root("with", pick) for pick in (rng.integers(0, len(stands), len(stands)) for _ in range(1000))]
    result["gain"] = (result["without"]["all"] - result["with"]["all"], float(np.percentile(gains, 2.5)), float(np.percentile(gains, 97.5)))
    return result


def same(ticks: int = 400) -> float:
    """The largest difference (counts a tick) between sim(), model.step1() and model.step() with the play, on a command that pushes, reverses, rests and creeps."""
    P = model.with_play()
    t = np.arange(ticks) * model.DT
    u = 900.0 * np.sin(2 * np.pi * 1.3 * t) + 500.0 * np.sign(np.sin(2 * np.pi * 7.0 * t)) * (t > 1.0)
    u[(t > 0.6) & (t < 0.8)] = 0.0
    one = sim(P, u[None, :], np.zeros(1), P["play"], P["share"])[0]
    s = {k: 0.0 for k in model.STATE}
    s.update(side=1.0 if u[0] >= 0 else -1.0, ua=float(u[0]))
    s["gap"] = 0.5 * P["play"] * s["side"]
    Q = dict(P, c=0.0, rr=0.0, w2=0.0)                                   # the body stays upright: the drive alone
    many = model.zeros(1)
    many["ua"] = np.array([float(u[0])])
    other, third = [], []
    for k in range(ticks):
        other.append(s["v"])
        third.append(float(many["v"][0]))
        model.step1(Q, s, float(u[k]), 0.0, 0.0)
        many = model.step(Q, many, np.array([u[k]]), np.zeros(1), np.zeros(1))
    return float(max(np.abs(one - np.array(other)).max(), np.abs(one - np.array(third)).max()))


if __name__ == "__main__":
    for part in ("fit", "test"):
        r = against(part)
        print(f"{'the fit`s own windows' if part == 'fit' else 'windows no fit saw'}: {r['windows']} ({r['standing']} of them standing). Error of the wheel`s speed, counts a tick:".replace("`", "'"))
        for name in ("without", "with"):
            print(f"  {name:7s} play: {r[name]['all']:.3f} (standing {r[name]['standing']:.3f}, rolling {r[name]['rolling']:.3f})")
        print("  by session: " + "; ".join(f"{s} {a:.3f} -> {b:.3f}" for s, (a, b) in r["sessions"].items()))
        print(f"  the gain: {r['gain'][0]:.3f}, with the windows drawn again 1,000 times {r['gain'][1]:.3f} to {r['gain'][2]:.3f} (19 times in 20)")
    print(f"sim(), model.step1() and model.step() differ by at most {same():.2e} counts a tick")
