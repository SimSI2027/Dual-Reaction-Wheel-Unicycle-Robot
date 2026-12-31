# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Fits the model (model.py) to the flown recordings and writes params.json: every number with its source and its spread.

    python algorithm/fit.py            # all stages (about two minutes), prints each and writes algorithm/params.json
    python algorithm/fit.py --check    # fits again and compares with params.json; exit status 1 if a number moved by more than 2 %
    python algorithm/fit.py --with-flight10   # flights 9 and 10 as well: params-flight10.json, fit-notes-flight10.json, in the same way
    python algorithm/fit.py --with-flight11   # flights 9 to 11: params-flight11.json, fit-notes-flight11.json, in the same way
    python algorithm/fit.py --with-flight12   # flights 9 to 12: params-flight12.json, fit-notes-flight12.json, in the same way
    python algorithm/fit.py --with-flight9    # the same with flight 9's recording too: writes params-flight9.json and fit-notes-flight9.json beside them. The law in
                                       # the firmware is computed from params.json and stays so until a clean-room session takes the new numbers over

The balance law hides the physics from a plain regression: while the robot stands, every lean is answered at once, and command and lean are one
signal. So each stage uses what is not the law's own answer:
    A  free fall     the half second after every stop, motors off: how fast the body falls (w2, w2r), with the wheels' own run-down as a known push (kr)
    B  run-down      the same rows: the reaction wheels' friction with the driver off, the drive's coasting
    C  wheels        200 rows a second, the recorded command in, the wheel's speed out (stable, so it can be simulated open loop)
    D  drive         the same for the drive wheel, with the measured lean as a second input (the leaning body loads the motor)
    E  pitch         the recorded wheel as the input of the body: theta'' = w2 theta + c v'; the lab's known pushes on the drive are in it
    F  roll          the recorded reaction wheels as the input: phi'' = w2r phi + kr (A - B)'; the lab's pushes on A - B; the curve's pull
    G  heading       the recorded wheels, drive and lean as inputs: the tyre's patch (what a turn on the spot costs, what a rolling curve costs, the pull)
    H  the lag       from the acceleration the law asked of A - B and A + B to the one that came
Every third run (run % 3 == 0) is held out of every stage: predict.py judges the model on those.
"""
from __future__ import annotations

import json
import sys

import numpy as np
from scipy.optimize import least_squares

import data
import model

T = model.DT
HELD_OUT = 3


def boxes(part: str = "fit") -> list[dict]:
    out = []
    for s in data.sessions():
        for b in data.load(s)["boxes"]:
            test = b["run"] % HELD_OUT == 0
            if part == "all" or (part == "test") == test:
                out.append(b)
    return out


def balance(session: str) -> tuple[float, float]:
    """Where the robot balanced in a session: the middle roll and pitch of its fast rows while it ran and stood (deg)."""
    fd = data.load(session)["fd"]
    on = (np.abs(fd["pwm_c"]) > 0) & (np.abs(fd["drive"]) < 1.0) & (np.abs(fd["pitch"]) < 6) & (np.abs(fd["roll"] - 2.4) < 4)
    return float(np.median(fd["roll"][on])), float(np.median(fd["pitch"][on]))


# ------------------------------------------------------------------------------------------------------------ A: free fall
def falls(part="fit") -> list[tuple[dict, int]]:
    out = []
    for b in boxes(part):
        if b["kind"] != "end":
            continue
        off = np.nonzero(b["running"] == 0)[0]
        if b["session"] in data.BUMPS_OUT and (b["bumped"] > 0).any():
            continue
        if len(off) >= 60 and off[0] > 0:
            out.append((b, int(off[0])))
    return out


def _fall_rows(b, k, axis, lim=8.0, skip=2):
    ang = b[axis][k + skip:k + 100]
    inp = ((b["enc_a"] - b["enc_b"]) / 20 if axis == "roll" else b["drive"])[k + skip:k + 100]
    far = np.nonzero(np.abs(ang - ang[0]) > lim)[0]
    m = far[0] if len(far) else len(ang)
    if m < 30:
        return None
    ang, inp, t = ang[:m], inp[:m], np.arange(m) * T
    return ang, np.cumsum(np.cumsum(ang) * T) * T, np.cumsum(inp - inp[0]) * T, t


def _fall_joint(sel, axis, with_input=True, k_fixed=None):
    """angle(t) = a0 + a1 t + a2 t2/2 + w x (its double integral) + k x (the input's integral): w and k shared, the rest each event's own."""
    rows, ys, n = [], [], len(sel)
    for j, (b, k) in enumerate(sel):
        ang, i2, ji, t = _fall_rows(b, k, axis)
        a = np.zeros((len(t), 2 + 3 * n))
        a[:, 0], a[:, 1] = i2, ji if with_input else 0.0
        a[:, 2 + 3 * j], a[:, 3 + 3 * j], a[:, 4 + 3 * j] = 1.0, t, t * t / 2
        rows.append(a)
        ys.append(ang)
    a, y = np.vstack(rows), np.concatenate(ys)
    if k_fixed is not None:
        y = y - k_fixed * a[:, 1]
        a[:, 1] = 0.0
    keep = np.abs(a).sum(0) > 0
    x = np.zeros(a.shape[1])
    x[keep] = np.linalg.lstsq(a[:, keep], y, rcond=None)[0]
    return float(x[0]), float(x[1]), float(np.sqrt(((y - a @ x) ** 2).mean()))


def stage_fall(part="fit") -> dict:
    out = {}
    rng = np.random.default_rng(1)
    for axis, k0 in (("roll", 0.7), ("pitch", None)):
        clean = []
        for b, k in falls(part):
            if _fall_rows(b, k, axis) is None:
                continue
            w, _, rms = _fall_joint([(b, k)], axis, with_input=k0 is not None, k_fixed=k0)
            if rms < 0.02 and w > 0:                     # a clean fall: no hand, no floor, no second axis in it
                clean.append((b, k))
        w, kk, rms = _fall_joint(clean, axis, with_input=axis == "roll")
        ws, ks = [], []
        for _ in range(200):
            idx = rng.integers(0, len(clean), len(clean))
            a, b2, _ = _fall_joint([clean[i] for i in idx], axis, with_input=axis == "roll")
            ws.append(a)
            ks.append(b2)
        out[axis] = {"w": w, "w_sd": float(np.std(ws)), "k": kk, "k_sd": float(np.std(ks)), "events": len(clean), "of": len(falls(part)), "rms": rms}
    return out


# ------------------------------------------------------------------------------------------------------------ B: run-down
def stage_rundown(part="fit") -> dict:
    sa, da, sb, db, v, dv = [], [], [], [], [], []
    for b, k in falls(part):
        a, bb, d = b["enc_a"][k + 4:k + 100] / 20, b["enc_b"][k + 4:k + 100] / 20, b["drive"][k + 4:k + 100]
        n = 10
        for s, lst_s, lst_d in ((a, sa, da), (bb, sb, db)):
            for i in range(0, len(s) - n, n):
                if abs(s[i]) > 3 and abs(s[i + n]) > 3 and s[i] * s[i + n] > 0:
                    lst_s.append(abs(s[i:i + n + 1]).mean())
                    lst_d.append((abs(s[i + n]) - abs(s[i])) / (n * T))
        for i in range(0, len(d) - n, n):
            if abs(d[i]) > 4 and abs(d[i + n]) > 2 and d[i] * d[i + n] > 0:
                v.append(abs(d[i:i + n + 1]).mean())
                dv.append((abs(d[i + n]) - abs(d[i])) / (n * T))
    out = {}
    for name, s, d in (("a", sa, da), ("b", sb, db)):
        s, d = np.array(s), np.array(d)
        co = np.linalg.lstsq(np.column_stack([np.ones(len(s)), s]), -d, rcond=None)[0]
        out[name] = {"f0": float(co[0]), "f1": float(co[1]), "n": len(s), "sd": float(np.std(-d - co[0] - co[1] * s))}
    v, dv = np.array(v), np.array(dv)
    out["drive"] = {"decel": float(np.median(-dv)), "n": len(v), "speed": float(np.median(v)), "lo": float(np.percentile(-dv, 25)), "hi": float(np.percentile(-dv, 75))}
    return out


# ------------------------------------------------------------------------------------------------------------ windows of 200 rows a second
def windows(part="fit", length=60, stride=30, kinds=None) -> dict:
    """Stretches of `length` rows with the motors on, from every box: arrays [window, row]."""
    cols = ("roll", "pitch", "heading", "enc_a", "enc_b", "drive", "pwm_a", "pwm_b", "pwm_c", "want_common", "want_opposed", "phase", "plan_speed")
    out = {k: [] for k in cols}
    out["session"], out["run"] = [], []
    for b in boxes(part):
        if kinds and b["kind"] not in kinds:
            continue
        run = b["running"] == 1
        if b["session"] in data.BUMPS_OUT:
            run &= np.cumsum(b["bumped"] > 0) == 0
        n = len(run)
        for i in range(0, n - length, stride):
            if run[i:i + length].all() and np.abs(b["pitch"][i:i + length]).max() < 14 and np.abs(b["roll"][i:i + length] - 2.4).max() < 12:
                for k in cols:
                    out[k].append(b[k][i:i + length])
                out["session"].append(b["session"])
                out["run"].append(b["run"])
    return {k: (np.array(v) if k not in ("session",) else v) for k, v in out.items()}


def _initial(P, w, bal):
    """A state for every window from its first rows: speeds as measured, rates from the first rows' slope."""
    n = len(w["roll"])
    s = model.zeros(n)
    s["th"] = w["pitch"][:, 0] - bal[:, 1]
    s["ph"] = w["roll"][:, 0] - bal[:, 0]
    s["ps"] = w["heading"][:, 0].copy()
    s["v"] = w["drive"][:, 0].astype(float)
    s["sa"], s["sb"] = w["enc_a"][:, 0] / 20, w["enc_b"][:, 0] / 20
    s["ua"] = -w["pwm_c"][:, 0].astype(float)
    s["qa"], s["qb"] = w["pwm_a"][:, 0].astype(float), w["pwm_b"][:, 0].astype(float)
    s["la"], s["lb"] = s["qa"].copy(), s["qb"].copy()
    return s


def _bal(w):
    cache = {s: balance(s) for s in set(w["session"])}
    return np.array([cache[s] for s in w["session"]])


# ------------------------------------------------------------------------------------------------------------ C: reaction wheels
WHEEL = ("kw", "b", "c0", "kb", "cb", "f")


def _sim_wheels(P, w, warm=8):
    """The wheels' speeds from the recorded commands, each window from its own start; the first `warm` rows only settle the driver and the delay."""
    n, m = w["enc_a"].shape
    s = model.zeros(n)
    s["sa"], s["sb"] = w["enc_a"][:, 0] / 20, w["enc_b"][:, 0] / 20
    s["qa"], s["qb"] = w["pwm_a"][:, 0].astype(float), w["pwm_b"][:, 0].astype(float)
    s["la"], s["lb"] = s["qa"].copy(), s["qb"].copy()
    out = np.zeros((2, n, m))
    for k in range(m):
        out[0, :, k], out[1, :, k] = s["sa"], s["sb"]
        s = model.step(P, s, 0.0, w["pwm_a"][:, k], w["pwm_b"][:, k])
        if k < warm:
            s["sa"], s["sb"] = w["enc_a"][:, k + 1] / 20, w["enc_b"][:, k + 1] / 20
    return out


def stage_wheels(P, part="fit") -> tuple[dict, dict]:
    w = windows(part)
    P = dict(P)
    names = [f"{x}_{k}" for x in "ab" for k in WHEEL] + ["rise_a", "rise_b", "lagf"]
    x0 = np.array([P[k] for k in names])
    scale = np.maximum(np.abs(x0), 1e-3)

    def res(x):
        q = {**P, **{k: v for k, v in zip(names, x * scale)}}
        q["lagf"] = float(np.clip(q["lagf"], 0.0, 1.0))
        sim = _sim_wheels(q, w)
        return np.concatenate([(sim[0] - w["enc_a"] / 20)[:, 8:].ravel(), (sim[1] - w["enc_b"] / 20)[:, 8:].ravel()])

    before = float(np.sqrt((res(x0 / scale) ** 2).mean()))
    fit = least_squares(res, x0 / scale, bounds=(0.0, np.inf), max_nfev=40, diff_step=1e-3)
    P.update({k: float(v) for k, v in zip(names, fit.x * scale)})
    P["lagf"] = float(np.clip(P["lagf"], 0.0, 1.0))
    return P, {"before": before, "after": float(np.sqrt((fit.fun ** 2).mean())), "windows": len(w["run"])}


# ------------------------------------------------------------------------------------------------------------ D: the drive
DRIVE = ("kv", "tau", "ta", "fc")
START_PWM = 950.0     # PWM that starts a standing wheel: flown, flight 6 (912 to 984; docs/development/LEDGER.md, the model's row)


def _sim_drive(P, w, bal, warm=6):
    n, m = w["drive"].shape
    s = model.zeros(n)
    s["v"] = w["drive"][:, 0].astype(float)
    s["ua"] = -w["pwm_c"][:, 0].astype(float)
    out = np.zeros((n, m))
    for k in range(m):
        out[:, k] = s["v"]
        s["th"] = w["pitch"][:, k] - bal[:, 1]
        s["om"] = np.zeros(n)
        s = model.step(P, s, -w["pwm_c"][:, k], 0.0, 0.0)
        if k < warm:
            s["v"] = w["drive"][:, k + 1].astype(float)
    return out


def _drive_res(P, w, bal):
    smooth = lambda a: (a[:, 6:-2] + a[:, 7:-1] + a[:, 8:]) / 3          # the encoder counts whole counts: compare means of three rows
    return (smooth(_sim_drive(P, w, bal)) - smooth(w["drive"].astype(float))).ravel()


def stage_drive(P, part="fit") -> tuple[dict, dict]:
    """A motor with one time constant and friction: v' = (kv u - v) / tau - fc sgn(v). Four numbers. A dead zone (u0) and a load by the body's lean (kq)
    were tried and are left out: with them the error is 0.88 to 0.89 for 0.90 counts a tick, and the load came out with the wrong sign, which is the
    balance law showing through (lean and command are one signal while it stands). The friction that comes out is the one the unpowered wheel coasts
    down with (stage B): two measurements of one number. The standing wheel's hold is set from the command that starts it (flown)."""
    w = windows(part)
    bal = _bal(w)
    P = dict(P)
    scale = np.array([0.01, 0.05, 0.005, 50.0])
    lo, hi = np.array([0.002, 0.004, 0.001, 0.0]) / scale, np.array([0.05, 0.3, 0.05, 800.0]) / scale

    def res(x):
        q = {**P, **{k: v for k, v in zip(DRIVE, x * scale)}}
        q["fs"] = max(q["fc"], START_PWM * q["kv"] / q["tau"])
        return _drive_res(q, w, bal)

    old = {**P, "kv": 0.0109, "tau": 0.0146, "ta": 0.0145, "fc": 0.0109 * 750 / 0.0146, "fs": 0.0109 * 950 / 0.0146}     # the drive as it was believed until F23
    before = float(np.sqrt((_drive_res(old, w, bal) ** 2).mean()))
    best = None
    for start in ([0.0101, 0.08, 0.004, 60.0], [0.011, 0.02, 0.012, 300.0]):
        fit = least_squares(res, np.clip(np.array(start) / scale, lo, hi), bounds=(lo, hi), max_nfev=60, diff_step=2e-3)
        if best is None or fit.cost < best.cost:
            best = fit
    P.update({k: float(v) for k, v in zip(DRIVE, best.x * scale)})
    P.update(u0=0.0, kq=0.0, coast=0.0, fs=max(P["fc"], START_PWM * P["kv"] / P["tau"]))
    return P, {"before": before, "after": float(np.sqrt((best.fun ** 2).mean())), "windows": len(w["run"])}


# ------------------------------------------------------------------------------------------------------------ E, F: the body, by regression on integrals
def _integral_fit(angle, inputs, tick=T):
    """angle(t) = a0 + a1 t + a2 t2/2 + w x its double integral + sum k_i x (the i-th input's own integral): [w, k_1 ...], their standard errors, rms.
    angle: [window, row]; inputs: a list of [window, row], each already integrated as far as it needs (speeds once, accelerations twice)."""
    n, m = angle.shape
    t = np.arange(m) * tick
    i2 = np.cumsum(np.cumsum(angle, 1) * tick, 1) * tick
    cols = [i2] + inputs
    # take each window's own a0, a1, a2 out of every column (a projection), then solve for the shared numbers
    basis = np.column_stack([np.ones(m), t, t * t / 2])
    proj = np.eye(m) - basis @ np.linalg.pinv(basis)
    a = np.column_stack([(c @ proj.T).ravel() for c in cols])
    y = (angle @ proj.T).ravel()
    x, *_ = np.linalg.lstsq(a, y, rcond=None)
    r = y - a @ x
    cov = np.linalg.inv(a.T @ a) * (r @ r) / max(1, len(y) - len(x) - 3 * n)
    return x, np.sqrt(np.diag(cov)), float(np.sqrt((r ** 2).mean()))


def _block_bootstrap(angle, inputs, tick=T, rounds=100):
    rng = np.random.default_rng(2)
    n = len(angle)
    xs = []
    for _ in range(rounds):
        i = rng.integers(0, n, n)
        xs.append(_integral_fit(angle[i], [c[i] for c in inputs], tick)[0])
    return np.std(xs, 0)


def pushes(sessions=None, axis=None, before=3, after=13):
    """The known pushes (the lab's on flight 8; on flight 9 also those a pattern asked for as it rolled), as windows of the fast rows (50 a second):
    [window, row] per column, and each push's axis and size."""
    out = {k: [] for k in data.FD}
    what = []
    for session in sessions or [s for s in data.sessions() if s >= "2026-12-28-c"]:
        d = data.load(session)
        fd = d["fd"]
        for n in d["notes"]:
            if n["what"] != 20 or (axis and n["a"] != axis):
                continue
            i = int(np.searchsorted(fd["tick"], n["tick"]))
            sl = slice(i - before, i + after)
            if len(fd["tick"][sl]) < before + after or (np.diff(fd["tick"][sl]) != 4).any():
                continue
            for k in data.FD:
                out[k].append(fd[k][sl])
            what.append((n["a"], n["b"]))
    return {k: np.array(v) for k, v in out.items()}, what


def _fixed_fit(angle, w_fixed, inputs, tick=T):
    """As _integral_fit with the fall rate known (stage A): only the inputs' numbers are fitted. Returns (numbers, rms left, rms there was)."""
    n, m = angle.shape
    t = np.arange(m) * tick
    i2 = np.cumsum(np.cumsum(angle, 1) * tick, 1) * tick
    basis = np.column_stack([np.ones(m), t, t * t / 2])
    proj = np.eye(m) - basis @ np.linalg.pinv(basis)
    y = ((angle - w_fixed * i2) @ proj.T).ravel()
    a = np.column_stack([(c @ proj.T).ravel() for c in inputs])
    x = np.linalg.lstsq(a, y, rcond=None)[0]
    return x, float(np.sqrt(((y - a @ x) ** 2).mean())), float(np.sqrt((y ** 2).mean()))


def _spread(angle, w_fixed, inputs, tick=T, rounds=100):
    rng = np.random.default_rng(2)
    n = len(angle)
    return np.std([_fixed_fit(angle[i], w_fixed, [c[i] for c in inputs], tick)[0] for i in (rng.integers(0, n, n) for _ in range(rounds))], 0)


RR_REACH = 8.0      # counts of rolling over which the tyre's resistance builds up: 3 to 20 fit alike


def stage_pitch(w2, part="fit") -> dict:
    """theta'' = w2 theta + c v' - rr zr with w2 from the free falls. c: what the wheel's acceleration does to the body. rr: the tyre's resistance to rolling."""
    w = windows(part, length=60, stride=20)
    v = w["drive"].astype(float)
    ok = np.abs(w["pitch"]).max(1) < 8
    th, vv = w["pitch"][ok], v[ok]
    inp = np.cumsum(vv - vv[:, :1], 1) * T
    over = vv + np.gradient(th, T, axis=1) / (360.0 / 3117 / T)
    zr, z = np.zeros_like(vv), np.zeros(len(vv))
    for k in range(vv.shape[1]):
        z = np.clip(z + over[:, k] / RR_REACH, -1, 1)
        zr[:, k] = z
    col = -np.cumsum(np.cumsum(zr, 1) * T, 1) * T
    x, rms, was = _fixed_fit(th, w2, [inp, col])
    sd = _spread(th, w2, [inp, col])
    out = {"boxes": {"c": float(x[0]), "rr": float(x[1]), "c_sd": float(sd[0]), "rr_sd": float(sd[1]), "windows": int(ok.sum()), "rms": rms, "was": was}}
    p, what = pushes(axis=1)
    if len(what):
        tick = 4 * T
        x, rms, was = _fixed_fit(p["pitch"], w2, [np.cumsum(p["drive"] - p["drive"][:, :1], 1) * tick], tick)
        out["pushes"] = {"c": float(x[0]), "pushes": len(what), "rms": rms, "was": was}
    return out


def stage_roll(w2r, part="fit") -> dict:
    """phi'' = w2r phi + kr (A - B)' with w2r from the free falls; and the same with the curve's pull as a second input (theory: -w2r times the lean
    the curve would hold, v x turn rate / g)."""
    w = windows(part, length=60, stride=20)
    d = (w["enc_a"] - w["enc_b"]) / 20
    v = w["drive"].astype(float) * model.MPS
    rate = np.gradient(w["heading"], T, axis=1) * model.DEG                 # rad/s
    moves = (np.ptp(d, 1) >= 3) & (np.abs(w["roll"] - 2.4).max(1) < 8)
    ph = w["roll"][moves]
    inp_d = np.cumsum(d[moves] - d[moves][:, :1], 1) * T
    curve = np.cumsum(np.cumsum(v[moves] * rate[moves] / model.G / model.DEG, 1) * T, 1) * T
    x, rms, was = _fixed_fit(ph, w2r, [inp_d])
    sd = _spread(ph, w2r, [inp_d])
    x2, rms2, _ = _fixed_fit(ph, w2r, [inp_d, curve])
    sd2 = _spread(ph, w2r, [inp_d, curve])
    out = {"boxes": {"kr": float(x[0]), "kr_sd": float(sd[0]), "windows": int(moves.sum()), "rms": rms, "was": was,
                     "kr_with_curve": float(x2[0]), "curve": float(x2[1]), "curve_sd": float(sd2[1]), "rms_with_curve": rms2}}
    p, what = pushes(axis=2)
    if len(what):
        tick = 4 * T
        dd = p["fly_a"] - p["fly_b"]
        col = [np.cumsum(dd - dd[:, :1], 1) * tick]
        x, rms, was = _fixed_fit(p["roll"], w2r, col, tick)
        out["pushes"] = {"kr": float(x[0]), "kr_sd": float(_spread(p["roll"], w2r, col, tick)[0]), "pushes": len(what), "rms": rms, "was": was}
    return out


# ------------------------------------------------------------------------------------------------------------ G: heading and the tyre
TYRE = ("kz", "kp", "zmax", "lr", "dz", "camber")


def _sim_heading(P, w, bal, tick_rows=1):
    """The heading from the recorded wheels, drive and lean (all given): what the tyre does is all that is simulated."""
    n, m = w["heading"].shape
    s = model.zeros(n)
    rate0 = (w["heading"][:, 3] - w["heading"][:, 0]) / (3 * T * tick_rows)
    s["ps"], s["wps"] = w["heading"][:, 0].astype(float), rate0
    s["sa"], s["sb"], s["v"] = w["sa"][:, 0].copy(), w["sb"][:, 0].copy(), w["v"][:, 0].copy()
    s["z"] = np.clip(np.sign(rate0) * (np.abs(rate0) > 20) * P["zmax"], -P["zmax"], P["zmax"])   # a body that sweeps has its patch sliding already
    out = np.zeros((n, m))
    for k in range(m):
        out[:, k] = s["ps"]
        if k + 1 < m:
            for j in range(tick_rows):
                f = (j + 1) / tick_rows
                given = {x: w[x][:, k] + (w[x][:, k + 1] - w[x][:, k]) * f for x in ("sa", "sb", "v")}
                s["ph"] = w["roll"][:, k] + (w["roll"][:, k + 1] - w["roll"][:, k]) * f - bal[:, 0]
                s["wph"] = np.zeros(n)
                s = model.step(P, s, 0.0, 0.0, 0.0, given=given)
    return out


def heading_windows(part="fit") -> list[tuple[dict, np.ndarray, int]]:
    """(columns, balance, rows a tick): the black boxes at 200 a second, and the fast rows at 50 a second of the same runs (turns on the spot, rolling curves,
    the pushes on A + B), 0.8 s each."""
    out = []
    w = windows(part, length=120, stride=60)
    keep = (np.ptp((w["enc_a"] + w["enc_b"]) / 20, 1) > 6) | (np.abs(w["drive"]).mean(1) > 6)
    box = {"heading": w["heading"][keep], "roll": w["roll"][keep], "sa": w["enc_a"][keep] / 20, "sb": w["enc_b"][keep] / 20, "v": w["drive"][keep].astype(float)}
    box["session"] = [s for s, k in zip(w["session"], keep) if k]
    out.append((box, _bal(box), 1))
    rows = {k: [] for k in ("heading", "roll", "sa", "sb", "v")}
    sess = []
    for s in data.sessions():
        fd = data.load(s)["fd"]
        on = (np.abs(fd["pwm_c"]) + np.abs(fd["pwm_a"]) > 0) & (fd["every"] == 4)
        run = np.cumsum(np.diff(np.concatenate([[0], on.astype(int)])) == 1)
        for i in range(0, len(on) - 40, 20):
            if not on[i:i + 40].all() or (np.diff(fd["tick"][i:i + 40]) != 4).any():
                continue
            if (run[i] % HELD_OUT == 0) != (part == "test"):
                continue
            c = fd["fly_a"][i:i + 40] + fd["fly_b"][i:i + 40]
            if np.ptp(c) < 8 and abs(fd["drive"][i:i + 40]).mean() < 6:
                continue
            if np.abs(fd["roll"][i:i + 40] - 2.4).max() > 10 or np.abs(fd["pitch"][i:i + 40]).max() > 10:
                continue
            for k, col in (("heading", "yaw"), ("roll", "roll"), ("sa", "fly_a"), ("sb", "fly_b"), ("v", "drive")):
                rows[k].append(fd[col][i:i + 40])
            sess.append(s)
    fast = {k: np.array(v) for k, v in rows.items()}
    fast["session"] = sess
    out.append((fast, _bal(fast), 4))
    return out


def stage_heading(P, part="fit") -> tuple[dict, dict]:
    sets = heading_windows(part)
    P = dict(P)
    x0 = np.array([P[k] for k in TYRE])
    scale = np.array([3.0, 300.0, 1.0, 0.001, 1.0, 2.0])

    def res(x):
        q = {**P, **{k: v for k, v in zip(TYRE, x * scale)}}
        r = []
        for w, bal, rows in sets:
            sim = _sim_heading(q, w, bal, rows)
            r.append(((sim - w["heading"])[:, 4:] / np.sqrt(sim.shape[1])).ravel())
        return np.concatenate(r)

    before = float(np.sqrt((res(x0 / scale) ** 2).sum() / sum(len(w["heading"]) for w, _, _ in sets)))
    lo = np.array([1.0, 30.0, 0.1, 1e-4, 0.0, -6.0]) / scale
    hi = np.array([6.0, 3000.0, 10.0, 0.05, 10.0, 8.0]) / scale
    fit = least_squares(res, np.clip(x0 / scale, lo, hi), bounds=(lo, hi), max_nfev=60, diff_step=2e-3)
    P.update({k: float(v) for k, v in zip(TYRE, fit.x * scale)})
    return P, {"before": before, "after": float(np.sqrt((fit.fun ** 2).sum() / sum(len(w["heading"]) for w, _, _ in sets))),
               "windows": [len(w["heading"]) for w, _, _ in sets]}


# ------------------------------------------------------------------------------------------------------------ H: asked and achieved acceleration
def stage_lag(part="fit") -> dict:
    """The firmware's own motor layer turns an acceleration asked of A - B or A + B (units/s2) into commands. How much of it comes, and how late:
    achieved' = (gain x asked - achieved) / tw, fitted on the speed that results."""
    w = windows(part, length=60, stride=30)
    out = {}
    for name, want, sign in (("opposed", "want_opposed", -1), ("common", "want_common", 1)):
        speed = (w["enc_a"] + sign * w["enc_b"]) / 20
        asked = w[want].copy()
        for k in range(1, asked.shape[1]):                      # told every other tick: hold it over the tick between
            asked[:, k] = np.where(np.isnan(asked[:, k]), asked[:, k - 1], asked[:, k])
        asked[:, 0] = np.where(np.isnan(asked[:, 0]), asked[:, 1], asked[:, 0])
        keep = (np.ptp(speed, 1) > 3) & ~np.isnan(asked).any(1) & (np.abs(asked).max(1) < 1400)
        speed, asked = speed[keep], asked[keep]

        def res(x):
            gain, tw = x
            a = np.gradient(speed[:, :4], T, axis=1).mean(1)
            s = speed[:, 0].copy()
            r = []
            for k in range(speed.shape[1]):
                r.append(s - speed[:, k])
                a = a + (gain * asked[:, k] - a) * (1 - np.exp(-T / max(tw, 1e-4)))
                s = s + a * T
            return np.concatenate(r)

        fit = least_squares(res, [0.9, 0.012], bounds=([0.2, 0.001], [1.5, 0.1]))
        out[name] = {"gain": float(fit.x[0]), "tw": float(fit.x[1]), "rms": float(np.sqrt((fit.fun ** 2).mean())), "windows": int(keep.sum())}
    return out


# ------------------------------------------------------------------------------------------------------------ all of it
START = {  # where each fit starts: the data pack's numbers (docs/research/data-pack/model) and the ledger's; a fit may move every one
    "w2": 49.4, "c": -5.1, "kv": 0.0109, "tau": 0.0146, "ta": 0.0145, "u0": 0.0, "fc": 100.0, "fs": 600.0, "kq": 0.0, "coast": 0.0,
    "rr": 36.0, "rr_reach": 8.0, "deg_per_count": 360.0 / 3117 / T,
    "w2r": 68.0, "kr": 0.75, "kz": 3.15, "kp": 334.0, "zmax": 1.0, "lr": 16 * model.M, "dz": 0.71, "camber": 2.3, "tw": 0.012,
    "a_kw": 1.074, "a_b": 4.753, "a_c0": 166.7, "a_kb": 1.108, "a_cb": 61.9, "a_f": 34.5, "a_f0": 43.2, "a_f1": 0.0,
    "b_kw": 0.856, "b_b": 4.631, "b_c0": 147.0, "b_kb": 1.141, "b_cb": 108.9, "b_f": 12.3, "b_f0": 10.4, "b_f1": 0.0,
    "rise_a": 81.0, "rise_b": 105.7, "lagf": 0.795,
}


def fit_all(say=print) -> tuple[dict, dict]:
    P, notes = dict(START), {}
    a = stage_fall()
    notes["fall"] = a
    say(f"A free fall: pitch w2 {a['pitch']['w']:.1f} +- {a['pitch']['w_sd']:.1f} 1/s2 ({a['pitch']['events']} clean falls of {a['pitch']['of']}); "
        f"roll w2r {a['roll']['w']:.1f} +- {a['roll']['w_sd']:.1f}, kr {a['roll']['k']:.2f} +- {a['roll']['k_sd']:.2f} ({a['roll']['events']} clean)")
    P["w2"], P["w2r"] = a["pitch"]["w"], a["roll"]["w"]
    b = stage_rundown()
    notes["rundown"] = b
    say(f"B run-down: wheel A {b['a']['f0']:.1f} + {b['a']['f1']:.3f} |s| units/s2 (n {b['a']['n']}), B {b['b']['f0']:.1f} + {b['b']['f1']:.3f} |s| (n {b['b']['n']}); "
        f"the drive coasts down by {b['drive']['decel']:.0f} counts a tick per second ({b['drive']['lo']:.0f} to {b['drive']['hi']:.0f}, n {b['drive']['n']}, at {b['drive']['speed']:.0f})")
    P["a_f0"], P["a_f1"], P["b_f0"], P["b_f1"] = b["a"]["f0"], b["a"]["f1"], b["b"]["f0"], b["b"]["f1"]
    P, c = stage_wheels(P)
    notes["wheels"] = c
    say(f"C wheels: speed 0.26 s ahead from the commands, rms {c['before']:.2f} -> {c['after']:.2f} units ({c['windows']} windows); lag {P['lagf']:.2f} ticks, rise {P['rise_a']:.0f}, {P['rise_b']:.0f}")
    P, d = stage_drive(P)
    notes["drive"] = d
    say(f"D drive: speed 0.26 s ahead from the command, rms {d['before']:.2f} (the drive as believed until now) -> {d['after']:.2f} counts a tick; kv {P['kv']:.4f}, tau {1000 * P['tau']:.0f} ms, "
        f"ta {1000 * P['ta']:.1f} ms, friction {P['fc']:.0f} counts a tick per second rolling ({P['fc'] * P['tau'] / P['kv']:.0f} PWM), {P['fs']:.0f} standing ({START_PWM:.0f} PWM, flown)")
    e = stage_pitch(P["w2"])
    notes["pitch"] = e
    say(f"E pitch: c {e['boxes']['c']:.2f} +- {e['boxes']['c_sd']:.2f} deg/s2 per count a tick per second, rolling resistance {e['boxes']['rr']:.0f} +- {e['boxes']['rr_sd']:.0f} deg/s2 "
        f"({e['boxes']['windows']} windows, rms {e['boxes']['was']:.3f} -> {e['boxes']['rms']:.3f} deg)"
        + (f"; the {e['pushes']['pushes']} known pushes alone: c {e['pushes']['c']:.2f} (rms {e['pushes']['was']:.3f} -> {e['pushes']['rms']:.3f})" if "pushes" in e else ""))
    P["c"], P["rr"], P["rr_reach"] = e["boxes"]["c"], max(0.0, e["boxes"]["rr"]), RR_REACH
    f = stage_roll(P["w2r"])
    notes["roll"] = f
    kr = [(f["boxes"]["kr"], f["boxes"]["kr_sd"]), (a["roll"]["k"], a["roll"]["k_sd"])] + ([(f["pushes"]["kr"], f["pushes"]["kr_sd"])] if "pushes" in f else [])
    weight = np.array([1.0 / max(sd, 0.03) ** 2 for _, sd in kr])
    P["kr"] = float((np.array([k for k, _ in kr]) * weight).sum() / weight.sum())
    say(f"F roll: kr {f['boxes']['kr']:.3f} +- {f['boxes']['kr_sd']:.3f} deg/s2 per unit/s2 of A - B ({f['boxes']['windows']} windows)"
        + (f", the {f['pushes']['pushes']} known pushes alone {f['pushes']['kr']:.3f} +- {f['pushes']['kr_sd']:.3f}" if "pushes" in f else "")
        + f", the free falls {a['roll']['k']:.2f} +- {a['roll']['k_sd']:.2f}: taken {P['kr']:.3f}; the curve's pull {f['boxes']['curve']:.0f} +- {f['boxes']['curve_sd']:.0f} (theory {-P['w2r']:.0f}; the steady lean flown in "
        f"flight 8's curves is 1.0 to 1.2 of theory, so theory is kept)")
    P, g = stage_heading(P)
    notes["heading"] = g
    say(f"G heading: 0.6 to 0.8 s ahead from the recorded wheels, rms {g['before']:.2f} -> {g['after']:.2f} deg ({g['windows']} windows); kz {P['kz']:.2f}, patch {P['kp']:.0f} deg/s2 per deg, "
        f"slides at {P['zmax']:.2f} deg ({P['kp'] * P['zmax']:.0f} deg/s2, {P['kp'] * P['zmax'] / P['kz']:.0f} units of A + B a second), lets go in {1000 * P['lr']:.2f} mm, viscous {P['dz']:.2f}, camber {P['camber']:.2f} deg")
    h = stage_lag()
    notes["lag"] = h
    say(f"H lag: A - B gets {h['opposed']['gain']:.2f} of what is asked after {1000 * h['opposed']['tw']:.1f} ms; A + B {h['common']['gain']:.2f} after {1000 * h['common']['tw']:.1f} ms")
    P["tw"] = 0.5 * (h["opposed"]["tw"] + h["common"]["tw"])
    return P, notes


def table(P: dict, n: dict) -> dict:
    """params.json: every number with its unit, where it comes from (measured, fitted, datasheet, assumed) and how sure it is."""
    def row(value, unit, source, how, spread=None):
        out = {"value": float(value), "unit": unit, "source": source, "how": how}
        if spread is not None:
            out["spread"] = float(spread)
        return out

    fall, run = n["fall"], n["rundown"]
    t = {
        "_about": "The model's numbers (algorithm/model.py). Written by algorithm/fit.py from the flown recordings of the tight belt (flights 6 to 8, every third run held out). "
                  "source: measured = read off the robot or a recording directly; fitted = least squares on recordings; assumed = reasoned, not yet seen in data.",
        "w2": row(P["w2"], "1/s2", "fitted", f"stage A: {fall['pitch']['events']} clean free falls after a stop, motors off (the half second in each end box)", fall["pitch"]["w_sd"]),
        "c": row(P["c"], "deg/s2 per count a tick per second", "fitted", "stage E: the recorded drive wheel as the body's input, w2 fixed; the lab's 4 known pushes alone give "
                 f"{n['pitch'].get('pushes', {}).get('c', float('nan')):.2f}", n["pitch"]["boxes"]["c_sd"]),
        "rr": row(P["rr"], "deg/s2", "fitted", "stage E: the tyre's resistance to rolling (weakly seen: it lowers the error by 2 %)", n["pitch"]["boxes"]["rr_sd"]),
        "rr_reach": row(P["rr_reach"], "counts", "assumed", "rolling over which the resistance builds up; 3 to 20 counts fit alike"),
        "kv": row(P["kv"], "counts a tick per PWM", "fitted", "stage D: the drive's speed from its command, 200 rows a second"),
        "tau": row(P["tau"], "s", "fitted", "stage D: the drive motor's time constant under the robot's weight (believed 0.0146 until F23)"),
        "ta": row(P["ta"], "s", "fitted", "stage D: the driver's and the current's lag"),
        "fc": row(P["fc"], "counts a tick per second", "fitted", f"stage D; the unpowered wheel coasts down by {run['drive']['decel']:.0f} ({run['drive']['lo']:.0f} to {run['drive']['hi']:.0f}): stage B, measured"),
        "fs": row(P["fs"], "counts a tick per second", "measured", f"{START_PWM:.0f} PWM start a standing wheel (flight 6: 912 to 984), times kv / tau"),
        "u0": row(0.0, "PWM", "assumed", "a dead zone of the driver: tried in stage D, not needed"),
        "kq": row(0.0, "counts a tick per second per deg", "assumed", "the leaning body's load on the motor: tried in stage D, came out with the wrong sign (the law showing through), left out"),
        "coast": row(0.0, "1/s", "measured", "motors off: no braking by speed, friction alone (stage B)"),
        "deg_per_count": row(P["deg_per_count"], "deg/s per count a tick", "measured", "3117 counts a turn of the drive wheel (bench day 2)"),
        "w2r": row(P["w2r"], "1/s2", "fitted", f"stage A: {fall['roll']['events']} clean free falls sideways, the wheels' own run-down taken as a known push", fall["roll"]["w_sd"]),
        "kr": row(P["kr"], "deg/s2 per unit/s2 of A - B", "fitted", f"stage F: the lab's known pushes {n['roll'].get('pushes', {}).get('kr', float('nan')):.3f}, the recorded wheels {n['roll']['boxes']['kr']:.3f}, "
                  f"the free falls {fall['roll']['k']:.2f}; weighted", n["roll"].get("pushes", {}).get("kr_sd", n["roll"]["boxes"]["kr_sd"])),
        "kz": row(P["kz"], "deg/s2 per unit/s2 of A + B", "fitted", "stage G: heading from the recorded wheels"),
        "kp": row(P["kp"], "deg/s2 per deg", "fitted", "stage G: the tyre's patch as a spring about the vertical"),
        "zmax": row(P["zmax"], "deg", "fitted", "stage G: the twist at which the patch slides; kp x zmax is the most it holds"),
        "lr": row(P["lr"], "m", "fitted", "stage G: rolling that lets a twist go (relaxation length)"),
        "dz": row(P["dz"], "1/s", "fitted", "stage G: what a sliding patch takes for each deg/s"),
        "camber": row(P["camber"], "deg", "fitted", "stage G: how far the wheel leans to the left while the robot balances (the pull's cause; a weight on the left makes it smaller)"),
        "tw": row(P["tw"], "s", "fitted", "stage H: from an acceleration asked of the reaction wheels to the one that comes"),
        "acc_gain": row(0.5 * (n["lag"]["opposed"]["gain"] + n["lag"]["common"]["gain"]), "-", "fitted", "stage H: the share of an asked acceleration that comes"),
        "delay": row(0.0043, "s", "measured", "the angle sensor's delay: firmware/scripts/delay_budget.py (expected; 6.0 ms at worst)"),
        "lagf": row(P["lagf"], "ticks", "fitted", "stage C: the reaction wheels' commands on their way"),
        "rise_a": row(P["rise_a"], "PWM a tick", "fitted", "stage C: wheel A's driver"),
        "rise_b": row(P["rise_b"], "PWM a tick", "fitted", "stage C: wheel B's driver"),
    }
    names = {"kw": ("units/s2 per PWM", "push"), "b": ("PWM per unit", "what a speed needs"), "c0": ("PWM", "dead band"), "kb": ("units/s2 per PWM", "braking"),
             "cb": ("PWM", "braking's dead band"), "f": ("units/s2", "friction, driver on")}
    for x in "ab":
        for k, (unit, what) in names.items():
            t[f"{x}_{k}"] = row(P[f"{x}_{k}"], unit, "fitted", f"stage C: wheel {x.upper()}'s motor, {what} (the data pack's form, its numbers refitted)")
        t[f"{x}_f0"] = row(P[f"{x}_f0"], "units/s2", "measured", f"stage B: wheel {x.upper()} running down with the driver off", run[x]["sd"])
        t[f"{x}_f1"] = row(P[f"{x}_f1"], "1/s", "measured", "stage B: ... and its part by speed")
    return t


if __name__ == "__main__":
    later = next((n for n in (9, 10, 11, 12) if f"--with-flight{n}" in sys.argv), None)
    data.WITH = {None: (), 9: data.FLIGHT_9, 10: data.FLIGHT_10, 11: data.FLIGHT_11, 12: data.FLIGHT_12}[later]
    P, notes = fit_all()
    if later:
        numbers = table(P, notes)
        numbers["_about"] = numbers["_about"].replace("flights 6 to 8", f"flights 6 to {later}") + " Beside params.json, which the firmware's law is computed from; no law uses these yet."
        (model.HERE / f"fit-notes-flight{later}.json").write_text(json.dumps(notes, indent=1) + "\n", encoding="utf-8")
        (model.HERE / f"params-flight{later}.json").write_text(json.dumps(numbers, indent=1) + "\n", encoding="utf-8")
        print(f"written: params-flight{later}.json, fit-notes-flight{later}.json")
        sys.exit(0)
    if "--check" in sys.argv:
        old = model.load()
        moved = {k: (old[k], v) for k, v in P.items() if k in old and abs(v - old[k]) > 0.02 * max(abs(old[k]), 1e-9)}
        print("moved by more than 2 %:", moved or "nothing")
        sys.exit(1 if moved else 0)
    (model.HERE / "fit-notes.json").write_text(json.dumps(notes, indent=1) + "\n", encoding="utf-8")
    (model.HERE / "params.json").write_text(json.dumps(table(P, notes), indent=1) + "\n", encoding="utf-8")
    print("written: params.json, fit-notes.json")
