# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The observer on FLOWN data: the law's own steady Kalman filters (law.py) run over the 200-a-second black boxes of flights 6 to 8, fed with what the
sensors read and what the motors were told. Nothing here is simulated.

    python algorithm/observe.py            # the held-out boxes (no fit saw them)
    python algorithm/observe.py --all      # every box

What it shows:
1. It follows the real robot: what it expects of the next tick against what the sensors then read (the innovation), beside the guess "as the tick before".
2. Friction, which no sensor shows: in the boxes in which the wheel rolls, the estimate has the sign of the motion and the size the fit found.
3. The balance point, which no sensor shows: what the estimate is at the end of each box (3 s), against the middle angle of the whole session's standing,
   which the estimate never saw. (A box is too short for it to settle: by the design it has found a third of an error front to back and two thirds sideways.)

The black boxes hold angles, not rates: the rate fed to the observer is the angle's change from tick to tick, which is rougher than the gyro it has on the robot.
What was asked of A - B is kept in every second row only, in steps of 12 units/s2; the rows between are filled from their neighbours.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit  # noqa: E402
import law  # noqa: E402
import model  # noqa: E402

DT = law.DT
WARM = 60          # ticks of a box that only settle the filter


def run_pitch(d: dict, box: dict, bal: float, off: float = 0.0) -> dict | None:
    """The pitch observer over one box. Returns innovations and the states no sensor shows, for the ticks in which the motors ran."""
    on = np.asarray(box["running"]).astype(bool) & (np.abs(box["pitch"] - bal) < 8.0)
    if on.sum() < 300 or not on[:400].all():
        return None
    n = int(np.argmin(on)) if not on.all() else len(on)        # up to the first tick in which it no longer ran
    th = box["pitch"][:n] - bal + off
    om = np.gradient(th, DT)
    v = box["drive"][:n].astype(float)
    u = -box["pwm_c"][:n].astype(float)
    Ao, Bo, C, M = d["Ao"], d["Bo"][:, 0], d["C"], d["M"]
    xp, u1 = np.zeros(6), u[0]
    xp[:3] = th[0], om[0], v[0]
    inn, hidden = np.zeros((n, 3)), np.zeros((n, 2))
    for k in range(n):
        e = np.array([th[k], om[k], v[k]]) - C @ xp
        xc = xp + M @ e
        inn[k], hidden[k] = e, xc[4:6]
        xp = Ao @ xc + Bo * u1
        u1 = u[k]
    return {"inn": inn[WARM:], "friction": hidden[WARM:, 0], "zero": hidden[:, 1], "v": v[WARM:], "last": np.diff(np.stack([th, om, v], 1), axis=0)[WARM - 1:]}


def run_roll(d: dict, box: dict, bal: float, off: float = 0.0) -> dict | None:
    """The roll observer over one box in which the robot stands (no curve's push to know)."""
    on = np.asarray(box["running"]).astype(bool) & (np.abs(box["roll"] - bal) < 8.0)
    if on.sum() < 300 or not on[:400].all() or np.abs(box["drive"]).max() > 3:
        return None
    n = int(np.argmin(on)) if not on.all() else len(on)
    ph = box["roll"][:n] - bal + off
    om = np.gradient(ph, DT)
    apart = (box["enc_a"][:n] - box["enc_b"][:n]) / 20.0
    acc = box["want_opposed"][:n].astype(float)                 # the box keeps what was asked of A - B in every second row, in steps of 12 units/s2:
    known = np.isfinite(acc)                                    # the rows between are taken from their neighbours
    if known.sum() < n // 4:
        return None
    acc = np.interp(np.arange(n), np.nonzero(known)[0], acc[known])
    Ao, Bo, C, M = d["Ao"], d["Bo"][:, 0], d["C"], d["M"]
    xp, h = np.zeros(5), [acc[0]] * law.ROLL_DELAY
    xp[:3] = ph[0], om[0], apart[0]
    inn, zero = np.zeros((n, 3)), np.zeros(n)
    for k in range(n):
        e = np.array([ph[k], om[k], apart[k]]) - C @ xp
        xc = xp + M @ e
        inn[k], zero[k] = e, xc[4]
        xp = Ao @ xc + Bo * h[-1]
        h = [acc[k]] + h[:-1]
    return {"inn": inn[WARM:], "zero": zero, "last": np.diff(np.stack([ph, om, apart], 1), axis=0)[WARM - 1:]}


def settles(d: dict, n: int, states: int, off: float = 1.0) -> float:
    """What the design itself says: fed a constant angle `off` beside the truth, how much of it is in the balance point after n ticks (the body at rest)."""
    Ao, C, M = d["Ao"], d["C"], d["M"]
    xp = np.zeros(states)
    xp[0] = off                                                  # as the runs above begin: the estimate takes the first reading for the angle
    y = np.zeros(3)
    y[0] = off
    for _ in range(n):
        xc = xp + M @ (y - C @ xp)
        xp = Ao @ xc
    return float(xc[states - 1])


def study(part: str = "test") -> dict:
    P = model.load()
    D = law.design_all(P)
    boxes = fit.boxes(part)
    cache = {}
    out = {"boxes": len(boxes)}
    Pd = law.design_model(P)      # the observer's friction is in the units of the model the law is computed for; in PWM both models mean the same thing
    pwm, pwm_fit = Pd["tau"] / Pd["kv"], P["tau"] / P["kv"]
    # ---- front to back
    rows, rolls, zero_end, lengths = [], [], [], []
    for b in boxes:
        bal = cache.setdefault(b["session"], fit.balance(b["session"]))
        r = run_pitch(D["pitch"], b, bal[1])
        if r is None:
            continue
        rows.append(r)
        moving = np.abs(r["v"]) > 6.0
        if moving.sum() > 200:
            rolls.append((float(np.mean(r["friction"][moving] * np.sign(r["v"][moving]))), int(moving.sum())))
        zero_end.append(float(r["zero"][-1]))
        lengths.append(len(r["zero"]))
    inn = np.concatenate([r["inn"] for r in rows])
    last = np.concatenate([r["last"] for r in rows])
    out["pitch"] = {"boxes": len(rows), "ticks": len(inn), "innovation": [float(x) for x in np.sqrt((inn ** 2).mean(0))], "as_before": [float(x) for x in np.sqrt((last ** 2).mean(0))],
                    "rolling_boxes": len(rolls), "friction": float(pwm * np.median([f for f, _ in rolls])) if rolls else None,
                    "friction_right_sign": sum(f > 0 for f, _ in rolls), "friction_fit": float(pwm_fit * P["fc"]),
                    "zero": float(np.median(zero_end)), "zero_half": float(np.median(np.abs(np.array(zero_end) - np.median(zero_end)))), "zero_share": settles(D["pitch"], int(np.median(lengths)), 6)}
    # ---- sideways
    rows, zero_end, lengths = [], [], []
    for b in boxes:
        bal = cache[b["session"]]
        r = run_roll(D["roll"], b, bal[0])
        if r is None:
            continue
        rows.append(r)
        zero_end.append(float(r["zero"][-1]))
        lengths.append(len(r["zero"]))
    inn = np.concatenate([r["inn"] for r in rows])
    last = np.concatenate([r["last"] for r in rows])
    out["roll"] = {"boxes": len(rows), "ticks": len(inn), "innovation": [float(x) for x in np.sqrt((inn ** 2).mean(0))], "as_before": [float(x) for x in np.sqrt((last ** 2).mean(0))],
                   "zero": float(np.median(zero_end)), "zero_half": float(np.median(np.abs(np.array(zero_end) - np.median(zero_end)))), "zero_share": settles(D["roll"], int(np.median(lengths)), 5)}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--all", action="store_true", help="every box, not only those no fit saw")
    args = ap.parse_args()
    s = study("all" if args.all else "test")
    p, r = s["pitch"], s["roll"]
    print(f"FLOWN: the law's observers over {'all' if args.all else 'the held-out'} black boxes of flights 6 to 8 ({s['boxes']} boxes, 200 readings a second)")
    print(f"front to back, {p['boxes']} boxes in which it ran, {p['ticks']} ticks")
    print(f"  what it expected of the next tick was off by (rms): angle {p['innovation'][0]:.3f} deg, rate {p['innovation'][1]:.1f} deg/s, wheel {p['innovation'][2]:.2f} counts a tick")
    print(f"  the guess 'as the tick before' is off by:            angle {p['as_before'][0]:.3f} deg, rate {p['as_before'][1]:.1f} deg/s, wheel {p['as_before'][2]:.2f} counts a tick")
    print(f"  friction, in the {p['rolling_boxes']} boxes in which the wheel rolls: {p['friction']:.0f} PWM against the motion (the fit: {p['friction_fit']:.0f});"
          f" the right sign in {p['friction_right_sign']} of {p['rolling_boxes']}")
    print("  (the rate here is the angle's change from tick to tick, rougher than the robot's gyro: its figure says little; the wheel counts whole counts)")
    print(f"  the balance point at a box's end, beside the session's middle angle: {p['zero']:+.2f} deg, half of the boxes within {p['zero_half']:.2f} of that"
          f" (in a box's time it finds {p['zero_share']:.2f} of an error)")
    print(f"sideways, {r['boxes']} boxes in which it stood, {r['ticks']} ticks")
    print(f"  what it expected of the next tick was off by (rms): angle {r['innovation'][0]:.3f} deg, rate {r['innovation'][1]:.1f} deg/s, A - B {r['innovation'][2]:.2f} units")
    print(f"  the guess 'as the tick before' is off by:            angle {r['as_before'][0]:.3f} deg, rate {r['as_before'][1]:.1f} deg/s, A - B {r['as_before'][2]:.2f} units")
    print(f"  the balance point at a box's end, beside the session's middle angle: {r['zero']:+.2f} deg, half of the boxes within {r['zero_half']:.2f} of that"
          f" (in a box's time it finds {r['zero_share']:.2f} of an error)")


if __name__ == "__main__":
    main()
