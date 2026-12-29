# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The robot as one nonlinear model. Our own derivation (docs/ALGORITHM.md, section 2); numbers from algorithm/params.json, each with its source.

Units are the firmware's, so that a number here is a number in the C code:
    angles deg, rates deg/s          roll phi (+ left), pitch theta (+ forward), heading psi (+ left), each from where the robot balances
    drive wheel v                    encoder counts a 5 ms tick (+ forward); one count is M metres of rolling, so 1 count a tick is 0.0133 m/s
    reaction wheels sa, sb           units (encoder counts a tick / 20); d = sa - sb leans the body, c = sa + sb turns it
    commands                         PWM: u = -pwm_c drives forward (the recorded pwm_c has the other sign); pwm_a, pwm_b as recorded

State (every entry a numpy array, one lane a robot or a window):
    th, om        pitch and its rate          v, ua      drive encoder speed, the command as the motor feels it        x     counts rolled
    ph, wph       roll and its rate           ps, wps    heading and its rate
    sa, sb        reaction wheels             qa, qb     what their drivers act on (PWM)          la, lb   the commands on their way (delay)
    z             the tyre's patch: deg it is twisted about the vertical        zr    the tyre's rolling resistance, built up (-1 to 1)

The equations, one 5 ms tick in SUB substeps:

  drive      ua' = (u - ua) / ta                                  the driver and the motor's current
             v'  = (kv g(ua) - v) / tau - kq th - fc sgn(v)       g: a dead zone of u0 PWM;  kq th: the leaning body loads the motor
             a standing wheel stays until the push exceeds fs (counts a tick per second)
  pitch      om' = w2 sin(th) + c v' cos(th) - rr zr              exact for a wheel that does not slip: v is measured against the body
  roll       wph' = w2r (sin(ph) - vm wps / g cos(ph)) + kr (sa' - sb')        vm wps: the curve's pull to the outside (vm in m/s, wps in rad/s)
  heading    wps' = -kz (sa' + sb') - kp z - dz wps               the floor turns the body through the tyre's patch:
             z'   = wps - vm (ph + camber) / r - |vm| z / lr      twisted by turning, less what a leaning wheel rolls round by itself (a cone),
                                                                  let go within lr metres of rolling; it slides at zmax deg (kp zmax: the most it holds)
  wheels     the data pack's motor (a driver that lets a command rise only so fast, a push that only pushes, friction), its numbers refitted

Nothing here talks to a robot.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DT = 0.005
SUB = 2
G = 9.81
M = 6.652e-5                 # metres a drive count (measured on bench day 2: 3117 counts a turn of a wheel of 66 mm)
R_WHEEL = 0.033              # m
MPS = M / DT                 # m/s for a count a tick: 0.0133
DEG = math.pi / 180.0
STATE = ("th", "om", "v", "ua", "x", "ph", "wph", "ps", "wps", "sa", "sb", "qa", "qb", "la", "lb", "z", "zr")


def load(name: str = "params.json") -> dict:
    """{name: value}: the numbers alone (params.json also holds each one's source and spread)."""
    return {k: (v["value"] if isinstance(v, dict) else v) for k, v in json.loads((HERE / name).read_text(encoding="utf-8")).items() if not k.startswith("_")}


QUICK_TAU = 0.015         # s: the drive's time constant at which this model gives the flown jagged seconds (quick(), below)


def quick(P: dict | None = None) -> dict:
    """The same model with a quick drive: its time constant 15 ms where the fit of the 200-a-second recordings has 80, its friction the same in PWM.
    Why it exists (F23): no one time constant fits everything flown. The recordings of drives fit best with 55 to 110 ms (fit.stage_drive). But with
    the fitted 80 ms three old firmwares, flown on this model, stand far too calmly (0, 4, 2 % of the standing seconds jagged where the robot had
    9, 41, 25 %), and with 15 ms they stand as the robot did (14, 27, 22 %: `python algorithm/fly.py jagged --world quick --runs 48`). 15 ms is where
    a scan from 14 to 16.5 ms matches the three flown shares best, and it is the figure the model before had (14.6 ms, identified on the bench). So
    the drive is quick in the small movements of standing and slow in a drive, and a law has to work on both: law.design_model. with_play(), above,
    is the physics of it; this is the bracket on the rough side, against the recordings of drives."""
    P = dict(P or load())
    k = P["tau"] / QUICK_TAU
    return dict(P, tau=QUICK_TAU, fc=P["fc"] * k, fs=P["fs"] * k)


PLAY = 1.0                # counts at the motor's encoder: the play between motor and wheel on the tight belt (with_play(), below)
TAU_MOTOR = 0.0146        # s: the motor alone, inside that play (the model before F23: identified on the bench, the belt slack)


def with_play(P: dict | None = None) -> dict:
    """The same model with play between the motor and the wheel: inside it the motor turns alone and quickly, beyond it it carries the robot.
    Two numbers, neither fitted here: the play is what the firmware itself believes of the tight belt (1.0 count, flights 6 to 8), the motor alone
    answers as the model before said (14.6 ms). step() and step1() have it; play.py holds it against the flown recordings and the three against each other."""
    P = dict(P or load())
    return dict(P, play=PLAY, share=TAU_MOTOR / P["tau"])


def zeros(n: int = 1) -> dict:
    return {k: np.zeros(n) for k in STATE}


def dead(u, u0):
    """The drive's dead zone: nothing below u0 PWM, the rest beyond it."""
    return np.sign(u) * np.maximum(np.abs(u) - u0, 0.0)


def wheel(p, s, q, u, on, h):
    """One reaction wheel for h seconds: speed s, command u as it arrives (PWM), on: the driver is enabled. p = (kw, b, c0, kb, cb, f, f0, f1).
    Forward push once the command is above what the speed needs (b |s| + c0), braking when it is reversed; friction f with the driver on,
    f0 + f1 |s| with it off. Returns (new speed, acceleration)."""
    kw, b, c0, kb, cb, f, f0, f1 = p
    moving = np.abs(s) > 1e-9
    way = np.where(moving, np.sign(s), np.sign(u))
    ud, sp = u * way, np.abs(s)
    push = np.where(ud >= 0, kw * np.maximum(ud - b * sp - c0, 0.0), -kb * np.maximum(-ud - cb, 0.0))
    push = np.where(on, push, 0.0)
    fr = np.where(on, f, f0 + f1 * sp)
    a = np.where(moving, push - fr, np.maximum(push - fr, 0.0))
    nsp = np.maximum(sp + a * h, 0.0)
    ns = way * nsp
    return ns, (ns - s) / h


def driver(acts, u, rise):
    """What a reaction wheel's driver acts on: it follows a larger command by `rise` PWM a tick, a smaller one at once, and begins at nothing after a reversal."""
    had = np.where(u * acts < 0, 0.0, np.abs(acts))
    return np.sign(u) * np.minimum(np.abs(u), had + rise)


def step(P: dict, s: dict, u, pwm_a, pwm_b, on=True, push=(0.0, 0.0, 0.0), given: dict | None = None) -> dict:
    """One tick. u: the drive's command, PWM, + forward (= -pwm_c). on: motors enabled (off: all three coast).
    push: deg/s2 from outside on roll, pitch, heading. given: measured values that take the place of the model's own for this tick
    ("v", "sa", "sb": the fits use the recorded wheels as inputs, so that each part of the physics is seen by itself). Returns the new state."""
    s = dict(s)
    h = DT / SUB
    on = np.asarray(on, bool) if not isinstance(on, bool) else on
    # reaction wheels' drivers and the commands' delay (lagf ticks, in a straight line between two)
    qa = driver(s["qa"], np.where(on, pwm_a, 0.0), P["rise_a"])
    qb = driver(s["qb"], np.where(on, pwm_b, 0.0), P["rise_b"])
    f = P["lagf"]
    ca = (1 - f) * qa + f * s["la"] if f <= 1 else s["la"]
    cb = (1 - f) * qb + f * s["lb"] if f <= 1 else s["lb"]
    s["la"], s["lb"], s["qa"], s["qb"] = qa, qb, qa, qb
    th, om, v, ua, x = s["th"], s["om"], s["v"], s["ua"], s["x"]
    ph, wph, ps, wps, sa, sb, z, zr = s["ph"], s["wph"], s["ps"], s["wps"], s["sa"], s["sb"], s["z"], s["zr"]
    fa = [P[k] for k in ("a_kw", "a_b", "a_c0", "a_kb", "a_cb", "a_f", "a_f0", "a_f1")]
    fb = [P[k] for k in ("b_kw", "b_b", "b_c0", "b_kb", "b_cb", "b_f", "b_f0", "b_f1")]
    uin = np.where(on, u, 0.0)
    play = P.get("play", 0.0) if given is None or "v" not in given else 0.0
    if play > 0.0:              # v: the motor, where the encoder is; vw: the wheel with the robot; gap: where the motor is in the play; side: which end it pushes on, 0 between
        r = P["share"]
        side = s["side"] if "side" in s else np.where(np.asarray(ua) >= 0, 1.0, -1.0) + 0.0 * v
        gap = s["gap"] if "gap" in s else 0.5 * play * side
        vw = np.where(side != 0, v, s["vw"]) if "vw" in s else v + 0.0     # at an end of the play motor and wheel are one (a state set from a recording stays so)
    for i in range(SUB):
        # the drive
        ua = ua + (uin - ua) * (1.0 - math.exp(-h / P["ta"]))
        force = np.where(on, (P["kv"] * dead(ua, P["u0"]) - v) / P["tau"], -P["coast"] * v) - P["kq"] * th
        slow = np.abs(v) < 0.05
        stuck = slow & (np.abs(force) < P["fs"])
        acc = np.where(stuck, -v / h, force - P["fc"] * np.where(slow, np.sign(force), np.sign(v)))
        nv = v + acc * h
        cross = (nv * v < 0) & (np.abs(force) < P["fs"])           # friction stops it at zero, never reverses it
        nv = np.where(stuck | cross, 0.0, nv)
        if given is not None and "v" in given:
            nv = s["v"] + (given["v"] - s["v"]) * (i + 1) / SUB
        dv = (nv - v) / h
        if play > 0.0:          # (the same lines as in step1 and in play.sim)
            way = np.where(stuck, 0.0, np.where(slow, np.sign(force), np.sign(v)))
            through = np.where(stuck, force, (1.0 - r) * dv + P["fc"] * way)
            stay = (side != 0) & (through * side >= 0)
            alone = v + force / r * h
            coast = np.where(np.abs(vw) < 0.05, 0.0, vw - np.sign(vw) * np.minimum(np.abs(vw), P["fc"] / (1.0 - r) * h))
            g = gap + (alone - coast) * h / DT
            hit = ~stay & (np.abs(g) >= 0.5 * play)
            both = r * alone + (1.0 - r) * coast
            side = np.where(stay, side, np.where(hit, np.sign(g), 0.0))
            gap = np.where(stay, gap, np.clip(g, -0.5 * play, 0.5 * play))
            nv = np.where(stay, nv, np.where(hit, both, alone))
            nw = np.where(stay, nv, np.where(hit, both, coast))
            dv = (nw - vw) / h
            vw = nw
        v = nv
        vr = vw if play > 0.0 else v                                # the wheel on the floor
        # the wheel over the floor: the encoder's turning and the body's
        over = vr + om / P["deg_per_count"]
        zr = np.clip(zr + over * h / DT / P["rr_reach"], -1.0, 1.0)
        # pitch
        om = om + (P["w2"] * np.sin(th * DEG) / DEG + P["c"] * dv * np.cos(th * DEG) - P["rr"] * zr + push[1]) * h
        th = th + om * h
        x = x + vr * h / DT
        # reaction wheels
        if given is not None and "sa" in given:
            nsa = s["sa"] + (given["sa"] - s["sa"]) * (i + 1) / SUB
            nsb = s["sb"] + (given["sb"] - s["sb"]) * (i + 1) / SUB
            aa, ab = (nsa - sa) / h, (nsb - sb) / h
            sa, sb = nsa, nsb
        else:
            sa, aa = wheel(fa, sa, s["qa"], ca, on, h)
            sb, ab = wheel(fb, sb, s["qb"], cb, on, h)
        # roll: gravity, the curve, the wheels' reaction
        vm = vr * MPS
        wph = wph + (P["w2r"] * (np.sin(ph * DEG) - vm * wps * DEG / G * np.cos(ph * DEG)) / DEG + P["kr"] * (aa - ab) + push[0]) * h
        ph = ph + wph * h
        # heading: the wheels' reaction and the tyre's patch
        free = vm * (ph + P["camber"]) / R_WHEEL                   # deg/s a leaning wheel rolls round by itself
        z = z + ((wps - free) - np.abs(vm) * z / P["lr"]) * h
        z = np.clip(z, -P["zmax"], P["zmax"])
        wps = wps + (-P["kz"] * (aa + ab) - P["kp"] * z - P["dz"] * wps + push[2]) * h
        ps = ps + wps * h
    s.update(th=th, om=om, v=v, ua=ua, x=x, ph=ph, wph=wph, ps=ps, wps=wps, sa=sa, sb=sb, z=z, zr=zr)
    if play > 0.0:
        s.update(vw=vw, gap=gap, side=side)
    return s


# ---------------------------------------------------------------------------------------------------------------------
# The same physics made linear about a steady straight roll at speed v0 (counts a tick), for the observer and the law (parts 2 and 3).
# Inputs are what the firmware's own motor layer takes: the drive's command beyond its dead zone (PWM), and the accelerations asked of
# A - B and A + B (units/s2), which arrive through one lag each.
LIN_STATE = ("th", "om", "v", "ua", "x", "ph", "wph", "d", "ad", "ps", "wps", "c", "ac", "z")
LIN_INPUT = ("u", "dd", "dc")


def linear(P: dict, v0: float = 0.0, tyre: bool | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(A, B) of x' = A x + B u, continuous time, firmware units. State LIN_STATE: pitch, its rate, drive speed, drive command felt, counts rolled;
    roll, its rate, A - B, its acceleration as it arrives; heading, its rate, A + B, its acceleration as it arrives; the patch's twist.
    tyre: with the rolling tyre's patch (default: only while it rolls, |v0| >= 1 count a tick; standing, the patch sticks or slides and is no linear thing:
    the law treats what it does as a push the observer estimates)."""
    n = len(LIN_STATE)
    A, B = np.zeros((n, n)), np.zeros((n, 3))
    i = {k: j for j, k in enumerate(LIN_STATE)}
    vm = v0 * MPS
    # pitch and drive
    A[i["th"], i["om"]] = 1.0
    acc = {"v": -1.0 / P["tau"], "ua": P["kv"] / P["tau"], "th": -P["kq"]}           # v' in terms of the state (beyond the dead zone, rolling: friction is fed forward)
    for k, a in acc.items():
        A[i["v"], i[k]] = a
        A[i["om"], i[k]] += P["c"] * a
    A[i["om"], i["th"]] += P["w2"]
    A[i["ua"], i["ua"]] = -1.0 / P["ta"]
    B[i["ua"], 0] = 1.0 / P["ta"]
    A[i["x"], i["v"]] = 1.0 / DT
    # roll
    A[i["ph"], i["wph"]] = 1.0
    A[i["wph"], i["ph"]] = P["w2r"]
    A[i["wph"], i["wps"]] = -P["w2r"] * vm / G                                        # deg/s2 per deg/s: w2r (vm wps DEG / G) / DEG
    A[i["wph"], i["ad"]] = P["kr"]
    A[i["d"], i["ad"]] = 1.0
    A[i["ad"], i["ad"]] = -1.0 / P["tw"]
    B[i["ad"], 1] = P.get("acc_gain", 1.0) / P["tw"]
    # heading
    A[i["ps"], i["wps"]] = 1.0
    A[i["wps"], i["ac"]] = -P["kz"]
    A[i["wps"], i["wps"]] = -P["dz"]
    A[i["c"], i["ac"]] = 1.0
    A[i["ac"], i["ac"]] = -1.0 / P["tw"]
    B[i["ac"], 2] = P.get("acc_gain", 1.0) / P["tw"]
    rolling = abs(v0) >= 1.0 if tyre is None else tyre
    if rolling:
        A[i["wps"], i["z"]] = -P["kp"]
        A[i["z"], i["wps"]] = 1.0
        A[i["z"], i["ph"]] = -vm / R_WHEEL
        A[i["z"], i["z"]] = -abs(vm) / P["lr"]
    else:
        A[i["z"], i["z"]] = -1.0 / DT                                                 # standing: not a state of the linear model
    return A, B


# ---------------------------------------------------------------------------------------------------------------------
# The same step for one robot with plain numbers: ten times as fast as numpy with one lane. verify_algorithm.py holds it against step().
def _wheel1(p, s, u, on, h):
    kw, b, c0, kb, cb, f, f0, f1 = p
    moving = abs(s) > 1e-9
    way = (1.0 if s > 0 else -1.0) if moving else (1.0 if u > 0 else -1.0 if u < 0 else 0.0)
    ud, sp = u * way, abs(s)
    push = (kw * max(ud - b * sp - c0, 0.0) if ud >= 0 else -kb * max(-ud - cb, 0.0)) if on else 0.0
    fr = f if on else f0 + f1 * sp
    a = push - fr if moving else max(push - fr, 0.0)
    nsp = max(sp + a * h, 0.0)
    ns = way * nsp
    return ns, (ns - s) / h


def _driver1(acts, u, rise):
    had = 0.0 if u * acts < 0 else abs(acts)
    return math.copysign(min(abs(u), had + rise), u) if u != 0 else 0.0


def step1(P: dict, s: dict, u: float, pwm_a: float, pwm_b: float, on: bool = True, push=(0.0, 0.0, 0.0), block: bool = False) -> dict:
    """step() for one robot, floats in a dict (changed in place and returned). block: the drive wheel cannot turn."""
    h = DT / SUB
    qa = _driver1(s["qa"], pwm_a if on else 0.0, P["rise_a"])
    qb = _driver1(s["qb"], pwm_b if on else 0.0, P["rise_b"])
    f = P["lagf"]
    ca = (1 - f) * qa + f * s["la"] if f <= 1 else s["la"]
    cb = (1 - f) * qb + f * s["lb"] if f <= 1 else s["lb"]
    s["la"], s["lb"], s["qa"], s["qb"] = qa, qb, qa, qb
    th, om, v, ua, x = s["th"], s["om"], s["v"], s["ua"], s["x"]
    ph, wph, ps, wps, sa, sb, z, zr = s["ph"], s["wph"], s["ps"], s["wps"], s["sa"], s["sb"], s["z"], s["zr"]
    fa = P["_fa"] if "_fa" in P else [P[k] for k in ("a_kw", "a_b", "a_c0", "a_kb", "a_cb", "a_f", "a_f0", "a_f1")]
    fb = P["_fb"] if "_fb" in P else [P[k] for k in ("b_kw", "b_b", "b_c0", "b_kb", "b_cb", "b_f", "b_f0", "b_f1")]
    uin = u if on else 0.0
    share = 1.0 - math.exp(-h / P["ta"])
    sticks = P.get("fs_now", P["fs"])
    play = P.get("play", 0.0)
    if play > 0.0:              # v: the motor, where the encoder is; vw: the wheel with the robot; gap: where the motor is in the play; side: which end it pushes on, 0 between
        r, vw, gap, side = P["share"], s.get("vw", v), s.get("gap", 0.0), s.get("side", 0.0)
    for _ in range(SUB):
        ua += (uin - ua) * share
        du = math.copysign(max(abs(ua) - P["u0"], 0.0), ua)
        force = ((P["kv"] * du - v) / P["tau"] if on else -P["coast"] * v) - P["kq"] * th
        slow = abs(v) < 0.05
        held = slow and abs(force) < sticks
        way = 0.0
        if held:
            nv = 0.0
        else:
            way = (1.0 if force > 0 else -1.0) if slow else (1.0 if v > 0 else -1.0)
            nv = v + (force - P["fc"] * way) * h
            if nv * v < 0 and abs(force) < sticks:
                nv = 0.0
        if block:
            nv = 0.0
        dv = (nv - v) / h
        if play > 0.0:
            if side != 0.0:     # motor and wheel as one, while the motor pushes on its end of the play
                through = force if held or block else (1.0 - r) * dv + P["fc"] * way         # what goes through the belt to the wheel
                if through * side < 0.0:
                    side = 0.0
                else:
                    vw = nv
            if side == 0.0:     # the motor alone, the wheel coasts
                nv = v + force / r * h
                nw = 0.0 if block or abs(vw) < 0.05 else vw - math.copysign(min(abs(vw), P["fc"] / (1.0 - r) * h), vw)
                gap += (nv - nw) * h / DT
                if abs(gap) >= 0.5 * play:           # it meets the other end: from here on one mass again, with what both had
                    side = 1.0 if gap > 0.0 else -1.0
                    gap = 0.5 * play * side
                    nv = nw = 0.0 if block else r * nv + (1.0 - r) * nw
                dv = (nw - vw) / h
                vw = nw
            v = nv
            over = vw + om / P["deg_per_count"]
            zr = min(1.0, max(-1.0, zr + over * h / DT / P["rr_reach"]))
            om += (P["w2"] * math.sin(th * DEG) / DEG + P["c"] * dv * math.cos(th * DEG) - P["rr"] * zr + push[1]) * h
            th += om * h
            x += vw * h / DT
            sa, aa = _wheel1(fa, sa, ca, on, h)
            sb, ab = _wheel1(fb, sb, cb, on, h)
            vm = vw * MPS
            wph += (P["w2r"] * (math.sin(ph * DEG) - vm * wps * DEG / G * math.cos(ph * DEG)) / DEG + P["kr"] * (aa - ab) + push[0]) * h
            ph += wph * h
            free = vm * (ph + P["camber"]) / R_WHEEL
            z += ((wps - free) - abs(vm) * z / P["lr"]) * h
            z = min(P["zmax"], max(-P["zmax"], z))
            wps += (-P["kz"] * (aa + ab) - P["kp"] * z - P["dz"] * wps + push[2]) * h
            ps += wps * h
            continue
        v = nv
        over = v + om / P["deg_per_count"]
        zr = min(1.0, max(-1.0, zr + over * h / DT / P["rr_reach"]))
        om += (P["w2"] * math.sin(th * DEG) / DEG + P["c"] * dv * math.cos(th * DEG) - P["rr"] * zr + push[1]) * h
        th += om * h
        x += v * h / DT
        sa, aa = _wheel1(fa, sa, ca, on, h)
        sb, ab = _wheel1(fb, sb, cb, on, h)
        vm = v * MPS
        wph += (P["w2r"] * (math.sin(ph * DEG) - vm * wps * DEG / G * math.cos(ph * DEG)) / DEG + P["kr"] * (aa - ab) + push[0]) * h
        ph += wph * h
        free = vm * (ph + P["camber"]) / R_WHEEL
        z += ((wps - free) - abs(vm) * z / P["lr"]) * h
        z = min(P["zmax"], max(-P["zmax"], z))
        wps += (-P["kz"] * (aa + ab) - P["kp"] * z - P["dz"] * wps + push[2]) * h
        ps += wps * h
    s.update(th=th, om=om, v=v, ua=ua, x=x, ph=ph, wph=wph, ps=ps, wps=wps, sa=sa, sb=sb, z=z, zr=zr)
    if play > 0.0:
        s.update(vw=vw, gap=gap, side=side)
    return s
