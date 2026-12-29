# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How well a model tells what the robot does next: flown runs no fit has seen, the recorded commands in, 0.2 s and 0.5 s ahead.

    python algorithm/predict.py            # the new model beside today's (the data pack's plant as f20.py flies it) and beside "it goes on as it was"
    python algorithm/predict.py --fit      # the same on the runs the fit did see (for comparison only)

From each held-out black box (200 rows a second, run % 3 == 0) stretches of 0.55 s are taken. Over the first 10 rows each model is led by the hand: its
angles, rates and speeds are set to the measured ones tick by tick while its commands' lags and its tyre settle. Then it is let go and driven by the three
recorded commands alone. The error is what it says after 0.2 s and after 0.5 s less what was flown. Both models start from the same numbers, so the
difference is the physics. Roll and pitch fall with e-fold times of 0.13 and 0.15 s: an error of the start grows 4 and 28 times in 0.2 and 0.5 s,
whichever the model, and nothing here predicts them well in absolute terms. The baseline keeps every rate and speed as it was at the start.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np

import data
import fit
import model

T = model.DT
WARM, AHEAD = 10, (40, 100)
AXES = ("roll", "pitch", "heading", "drive", "A - B", "A + B")
ROOT = Path(__file__).resolve().parents[1]


def stretches(part="test", stride=55):
    w = fit.windows(part, length=WARM + AHEAD[-1] + 1, stride=stride)
    return w, fit._bal(w)


def rates(w, k=WARM, n=8):
    """deg/s of roll, pitch, heading at row k, from a straight line through the n rows before it."""
    t = np.arange(-n, 1) * T
    slope = lambda a: np.polyfit(t, a[:, k - n:k + 1].T, 1)[0]
    return slope(w["roll"]), slope(w["pitch"]), slope(w["heading"])


def flown(w, k):
    return np.array([w["roll"][:, k], w["pitch"][:, k], w["heading"][:, k], w["drive"][:, k], (w["enc_a"][:, k] - w["enc_b"][:, k]) / 20, (w["enc_a"][:, k] + w["enc_b"][:, k]) / 20])


def new_model(P, w, bal):
    n = len(w["roll"])
    s = fit._initial(P, w, bal)
    out = {}
    for k in range(WARM + AHEAD[-1]):
        if k <= WARM:                                       # led by the hand
            wr, wp, wy = rates(w, max(k, 8), 8) if k >= 8 else (np.zeros(n),) * 3
            s.update(th=w["pitch"][:, k] - bal[:, 1], om=wp, ph=w["roll"][:, k] - bal[:, 0], wph=wr, ps=w["heading"][:, k].astype(float), wps=wy,
                     v=w["drive"][:, k].astype(float), sa=w["enc_a"][:, k] / 20, sb=w["enc_b"][:, k] / 20)
            if k == WARM:
                v3 = w["drive"][:, k - 2:k + 1].mean(1)     # whole counts: the mean of three rows is nearer the speed
                s["v"] = v3
        s = model.step(P, s, -w["pwm_c"][:, k], w["pwm_a"][:, k], w["pwm_b"][:, k])
        if k + 1 - WARM in AHEAD:
            out[k + 1 - WARM] = np.array([s["ph"] + bal[:, 0], s["th"] + bal[:, 1], s["ps"], s["v"], s["sa"] - s["sb"], s["sa"] + s["sb"]])
    return out


def baseline(w):
    wr, wp, wy = rates(w)
    k = WARM
    out = {}
    for a in AHEAD:
        f = flown(w, k)
        f[0] += wr * a * T
        f[1] += wp * a * T
        f[2] += wy * a * T
        out[a] = f
    return out


def todays_model(w, bal, robot=7000):
    """The data pack's plant (model/plant.py, the Python twin of plant_port.c) with motion.py's flight robot on the tight belt: the model every flight was
    planned with until F23. Without its random jolts. One robot, the middle one of f20.py's."""
    os.environ["MODEL_BELT"] = "tight"
    sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(ROOT / "firmware" / "scripts")]
    import motion
    import world
    p, _ = motion.flight_robot(robot)
    p["sense"].update(jolt_roll=0.0, jolt_pitch=0.0, jolt_yaw=0.0, gyro_roll=0.0, gyro_yaw=0.0, angle=0.0)
    p["sense"].pop("unrest", None)
    p["sense"].pop("wander", None)
    p["place"].update(wob_roll=0.0, wob_speed=0.0, arc=0.0)
    p["pitch"]["ng"] = 0.0
    n = len(w["roll"])
    wr_all, wp_all, wy_all = rates(w)
    out = {a: np.zeros((6, n)) for a in AHEAD}
    for i in range(n):
        pl = world.data_pack_plant.Plant({k: v for k, v in p.items() if k not in ("floor", "resist", "slope")}, seed=0)
        pl.floor, pl.resist = p.get("floor", 1.0), p.get("resist", 0.0)
        pl.reset(roll=None, pitch=None)
        for k in range(WARM + AHEAD[-1]):
            if k <= WARM:
                v = float(w["drive"][i, k]) if k < WARM else float(w["drive"][i, k - 2:k + 1].mean())
                pl.s.update(sa=w["enc_a"][i, k] / 20, sb=w["enc_b"][i, k] / 20, r=w["roll"][i, k] - bal[i, 0], wr=wr_all[i], wy=wy_all[i], y=float(w["heading"][i, k]))
                pl.p.update(th=w["pitch"][i, k] - bal[i, 1], om=wp_all[i], v=v, vm=v, vb=v, vr=v, ar=0.0)
            pl.step(float(w["pwm_a"][i, k]), float(w["pwm_b"][i, k]), float(w["pwm_c"][i, k]))
            if k + 1 - WARM in AHEAD:
                out[k + 1 - WARM][:, i] = [pl.s["r"] + bal[i, 0], pl.p["th"] + bal[i, 1], pl.s["y"], pl.p["v"], pl.s["sa"] - pl.s["sb"], pl.s["sa"] + pl.s["sb"]]
    return out


def errors(pred, w):
    """{ahead: [median absolute error by axis]}"""
    return {a: np.median(np.abs(pred[a] - flown(w, WARM + a)), axis=1) for a in AHEAD}


def table(part="test", P=None, say=print):
    P = P or model.load()
    w, bal = stretches(part)
    groups = {"2.9.x (flight 6)": ("2026-12-27-f", "2026-12-27-g"), "3.0.0 (flight 7)": ("2026-12-28-a", "2026-12-28-b"), "3.1.1 (flight 8)": ("2026-12-28-c",), "3.3.0 (flight 9)": ("2026-12-29-a",), "all": tuple(data.sessions())}
    new, old, base = new_model(P, w, bal), todays_model(w, bal), baseline(w)
    result = {}
    for name, sessions in groups.items():
        sel = np.array([s in sessions for s in w["session"]])
        if not sel.any():
            continue
        sub = {k: (v[sel] if isinstance(v, np.ndarray) else [x for x, y in zip(v, sel) if y]) for k, v in w.items()}
        rows = {}
        for label, pred in (("as it was", base), ("today's", old), ("new", new)):
            rows[label] = errors({a: pred[a][:, sel] for a in AHEAD}, sub)
        result[name] = {"stretches": int(sel.sum()), **{label: {a: [float(x) for x in rows[label][a]] for a in AHEAD} for label in rows}}
        say(f"\n{name}: {int(sel.sum())} stretches of runs no fit saw; median error after 0.2 s / 0.5 s" if part == "test" else f"\n{name}: {int(sel.sum())} stretches (the fit's own runs)")
        say(f"  {'':12s}" + "".join(f"{x:>16s}" for x in AXES))
        for label in rows:
            say(f"  {label:12s}" + "".join(f"{rows[label][40][j]:7.2f} /{rows[label][100][j]:6.2f} " for j in range(6)))
    better = {a: [bool(result["all"]["new"][a][j] < result["all"]["today's"][a][j]) for j in range(6)] for a in AHEAD}
    result["better"] = {str(a): better[a] for a in AHEAD}
    say("\nnew better than today's, all stretches: " + "; ".join(f"{AXES[j]} {'yes' if better[40][j] else 'NO'}/{'yes' if better[100][j] else 'NO'}" for j in range(6)))
    return result


if __name__ == "__main__":
    P = None
    if "--fitted" in sys.argv:
        import json
        P = json.loads((model.HERE / "params-fitted.json").read_text())
    table("fit" if "--fit" in sys.argv else "test", P)
