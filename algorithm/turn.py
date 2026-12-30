# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""3.5.0 (F26), set 6: turning under the law. Sideways and round as ONE feedback with two inputs, on what the motors can reach.

    python algorithm/turn.py            # the tie, the gains by speed, and the check on model.py's equations (the sliding tyre, robots 20 % off)

Chapter 6 of docs/ALGORITHM.md: rolling at a constant speed, one combination of the nine states (the tie) can never be changed by any command. A feedback
that is asked to bring ALL nine to their plan asks for the impossible, and optimal feedback (LQR) does not even exist for it. So:

    e   = x - x_ref over (roll, rate, A - B, its acceleration, heading, turn rate, A + B, its acceleration, the tyre's twist) and the 2 x 4 commands on their way
    l   : the left vector with l'(A - I) = 0 and l'B = 0: the tie, in the discrete model with its delay
    Z   : an orthonormal basis of {e : l'e = 0}: what the motors can reach
    K_z : optimal feedback (LQR) on Z'AZ, Z'B: there it exists
    K   = K_z Z' (I - e_c l'/l_c): an error in the tie is booked on A + B (e_c: its unit vector), never on the heading

The reference is a plan that keeps the tie by construction: a smooth heading, the lean tan(phi) = v omega / g with its rate, the twist of a patch at rest in
itself, A - B from the lean's rate, and A + B by the heading's own equation along the plan (that is the tie, and the pull).
Nothing here talks to a robot.
"""
from __future__ import annotations

import math

import numpy as np

import law
import model

DT = model.DT
DELAY = law.ROLL_DELAY            # ticks, both inputs
SIDE = law.SIDE                   # ph, wph, d, ad, ps, wps, c, ac, z
N = len(SIDE)
TOL = {"roll": 0.5, "roll_rate": 40.0, "opposed": 25.0, "heading": 1.0, "turn_rate": 40.0, "common": 80.0, "opposed_acc": 300.0, "common_acc": 300.0}
SPEEDS = (0.20, 0.30, 0.40, 0.50)       # m/s: the grid the gains are computed for
LEAN_MOST = 11.0                  # deg: the most a plan leans (3.1.0's bound for an arc; SF-1 sideways is 15)
I = {k: j for j, k in enumerate(SIDE)}


def plant(P: dict, speed: float):
    """(Aa, Ba): the discrete model of sideways and round at `speed` m/s, with the commands on their way as states."""
    A, B = law.part(P, SIDE, [1, 2], speed / model.MPS, True)
    return law.delayed(*law.discrete(A, B), DELAY)


def tie(Aa: np.ndarray, Ba: np.ndarray) -> np.ndarray:
    """l, scaled so that its entry for A + B is 1: l'(Aa - I) = 0 and l'Ba = 0."""
    n = Aa.shape[0]
    H = np.vstack([(Aa - np.eye(n)).T, Ba.T])
    scale = np.maximum(1e-12, np.abs(H).max(axis=0))            # columns to like sizes, so that the null vector is no accident of units
    _, sv, vt = np.linalg.svd(H / scale)
    assert sv[-1] < 1e-9 * sv[0] and sv[-2] > 1e-7 * sv[0], ("one tie and only one", sv[-3:])
    l = vt[-1] / scale
    return l / l[I["c"]]


def design(P: dict, speed: float, tol: dict = TOL) -> dict:
    Aa, Ba = plant(P, speed)
    n = Aa.shape[0]
    l = tie(Aa, Ba)
    u, _, _ = np.linalg.svd(l[:, None] / np.linalg.norm(l))
    Z = u[:, 1:]                                                # orthonormal, l'Z = 0
    q = np.zeros(n)
    for k, name in (("ph", "roll"), ("wph", "roll_rate"), ("d", "opposed"), ("ps", "heading"), ("wps", "turn_rate"), ("c", "common")):
        q[I[k]] = 1.0 / tol[name] ** 2
    R = np.diag([1.0 / tol["opposed_acc"] ** 2, 1.0 / tol["common_acc"] ** 2])
    Kz, _ = law.dlqr(Z.T @ Aa @ Z, Z.T @ Ba, Z.T @ np.diag(q) @ Z, R)
    ec = np.zeros(n)
    ec[I["c"]] = 1.0
    K = Kz @ Z.T @ (np.eye(n) - np.outer(ec, l))                # (l is scaled to l_c = 1)
    closed = Aa - Ba @ K
    poles = np.sort(np.abs(np.linalg.eigvals(closed)))
    return {"Aa": Aa, "Ba": Ba, "l": l, "Z": Z, "K": K, "poles": poles, "speed": speed}


# ---------------------------------------------------------------------------------------------------------------------
# The plan. A heading whose rate rises and falls smoothly (a quintic step each way) with a cruise between: omega(t) = peak x S(.), S = 10 s3 - 15 s4 + 6 s5.
def smooth(s: float) -> tuple[float, float, float]:
    """S and its first two derivatives by s, s within 0 to 1."""
    s = min(1.0, max(0.0, s))
    return s * s * s * (10.0 + s * (-15.0 + 6.0 * s)), 30.0 * s * s * (1.0 + s * (-2.0 + s)), 60.0 * s * (1.0 + s * (-3.0 + 2.0 * s))


def profile(deg: float, peak: float, ramp: float) -> dict:
    """A turn by `deg` whose rate ramps to `peak` deg/s (sign of deg) within `ramp` s, cruises and ramps down. Short turns never reach the peak."""
    peak = math.copysign(min(abs(peak), abs(deg) / ramp), deg)
    cruise = max(0.0, abs(deg) / abs(peak) - ramp)
    return {"deg": deg, "peak": peak, "ramp": ramp, "cruise": cruise, "T": 2.0 * ramp + cruise}


def rate_at(p: dict, t: float) -> tuple[float, float, float]:
    """(turn rate, its derivative, its second derivative) of the plan at t."""
    r, T = p["ramp"], p["T"]
    if t <= 0.0 or t >= T:
        return 0.0, 0.0, 0.0
    if t < r:
        s, d1, d2 = smooth(t / r)
        return p["peak"] * s, p["peak"] * d1 / r, p["peak"] * d2 / (r * r)
    if t > T - r:
        s, d1, d2 = smooth((T - t) / r)
        return p["peak"] * s, -p["peak"] * d1 / r, p["peak"] * d2 / (r * r)
    return p["peak"], 0.0, 0.0


def reference(P: dict, p: dict, speed: float, t: float, st: dict) -> np.ndarray:
    """x_ref of the nine states at t (st carries the plan's own heading and A + B, integrated tick by tick: call it once a tick, in order)."""
    w, w1, w2 = rate_at(p, t)
    k = speed / model.G * model.DEG                              # tan(lean) = k w, w in deg/s
    lean = math.degrees(math.atan(k * w))
    lean1 = math.degrees(k * w1 / (1.0 + (k * w) ** 2))
    lean2 = math.degrees((k * w2 * (1.0 + (k * w) ** 2) - 2.0 * (k * w1) ** 2 * k * w) / (1.0 + (k * w) ** 2) ** 2)
    z = (w - speed * (lean + P["camber"]) / model.R_WHEEL) * P["lr"] / speed      # the patch at rest in itself
    z = min(P["zmax"], max(-P["zmax"], z))
    ac = -(w1 + P["kp"] * z + P["dz"] * w) / P["kz"]            # the heading's own equation along the plan: the tie, and the pull
    x = np.zeros(N)
    x[I["ph"]], x[I["wph"]], x[I["d"]], x[I["ad"]] = lean, lean1, st["d0"] + lean1 / P["kr"], lean2 / P["kr"]
    x[I["ps"]], x[I["wps"]], x[I["c"]], x[I["ac"]], x[I["z"]] = st["ps"], w, st["c"], ac, z
    st["ps"] += w * DT
    st["c"] += ac * DT
    return x


def common_needed(P: dict, p: dict, speed: float) -> tuple[float, float]:
    """Units of A + B the plan takes from its start: (lowest, highest) on the way, both from 0. What the planner asks before a figure begins."""
    st = {"ps": 0.0, "c": 0.0, "d0": 0.0}
    lo = hi = 0.0
    for i in range(int(round(p["T"] / DT)) + 1):
        reference(P, p, speed, i * DT, st)
        lo, hi = min(lo, st["c"]), max(hi, st["c"])
    return lo, hi


# ---------------------------------------------------------------------------------------------------------------------
# The check, on model.py's own equations (step(): the roll with the curve's push, the heading with the tyre's patch that twists, slides and lets go).
# The drive wheel is given (a constant speed), the reaction wheels are the linear model's (an asked acceleration arrives through one lag, DELAY ticks late).
# NOT in it: play, the observer, the firmware's filters, the wheels' limits.
def gains(P: dict, speeds=SPEEDS) -> list[dict]:
    return [design(P, v) for v in speeds]


def gain_at(table: list[dict], speed: float) -> np.ndarray:
    """K at this speed: in a straight line between the two rows beside it."""
    vs = [d["speed"] for d in table]
    if speed <= vs[0]:
        return table[0]["K"]
    if speed >= vs[-1]:
        return table[-1]["K"]
    j = max(i for i, v in enumerate(vs) if v <= speed)
    f = (speed - vs[j]) / (vs[j + 1] - vs[j])
    return (1.0 - f) * table[j]["K"] + f * table[j + 1]["K"]


def fly(Pd: dict, Pr: dict, table: list[dict], speed: float, turns: list[tuple[float, float, float, float]], push: tuple[float, float] | None = None, seconds: float | None = None, seed: int = 0, noise: bool = True) -> dict:
    """One robot Pr under the law computed for Pd, rolling at `speed` m/s. turns: (when, deg, peak deg/s, ramp s). push: (when, deg/s of turn rate given within 0.1 s).
    Returns the heading, the lean and the wheels over time, and how each arc ended."""
    rng = np.random.default_rng(seed)
    K = gain_at(table, speed)
    s = model.zeros(1)
    v0 = speed / model.MPS
    s["v"][:] = v0
    hist = [np.zeros(2) for _ in range(DELAY)]                  # commands on their way: hist[0] acts in this tick
    href = [np.zeros(2) for _ in range(DELAY)]
    d, c, ad, ac = 0.0, 0.0, 0.0, 0.0
    plans = [(t0, profile(deg, peak, ramp)) for t0, deg, peak, ramp in turns]
    end = seconds or (plans[-1][0] + plans[-1][1]["T"] + 1.5)
    st = {"ps": 0.0, "c": 0.0, "d0": 0.0}
    rest = np.zeros(N)
    out = {"t": [], "ps": [], "ref": [], "ph": [], "c": [], "d": [], "cref": []}
    pull = -(P_pull(Pd, speed))                                 # A + B acceleration that holds the heading against the pull, as the law's model has it
    ticks = int(round(end / DT))
    tw_d, g_d = Pd["tw"], Pd.get("acc_gain", 1.0)
    for i in range(ticks):
        t = i * DT
        # the reference DELAY ticks ahead gives the command that is fed forward; the reference of now gives the error
        now = next(((t0, p) for t0, p in plans if t0 <= t < t0 + p["T"] + DT), None)
        if now is not None:
            xr = reference(Pd, now[1], speed, t - now[0], st)
        else:
            z0 = -Pd["camber"] * Pd["lr"] / model.R_WHEEL
            xr = np.array([0.0, 0.0, st["d0"], 0.0, st["ps"], 0.0, st["c"], pull, z0])
            st["c"] += pull * DT
        ahead = next(((t0, p) for t0, p in plans if t0 <= t + DELAY * DT < t0 + p["T"] + DT), None)
        if ahead is not None:
            # the accelerations the plan asks DELAY ticks from now, and the command that makes the lagged motor give them: u = (a + tw a') / gain
            a0 = _accs(Pd, ahead[1], speed, t + DELAY * DT - ahead[0])
            a1 = _accs(Pd, ahead[1], speed, t + (DELAY + 1) * DT - ahead[0])
            uref = (a0 + tw_d * (a1 - a0) / DT) / g_d
        else:
            uref = np.array([0.0, pull / g_d])
        x = np.array([s["ph"][0], s["wph"][0], d, ad, s["ps"][0], s["wps"][0], c, ac, s["z"][0]])
        e = np.concatenate([x - xr, *(h - r for h, r in zip(hist, href))])
        u = uref - K @ e
        acts = hist[0]
        hist, href = hist[1:] + [u], href[1:] + [uref]
        # the reaction wheels of this robot: the asked acceleration arrives through its own lag
        tw, g = Pr["tw"], Pr.get("acc_gain", 1.0)
        f = 1.0 - math.exp(-DT / tw)
        nad, nac = ad + (g * acts[0] - ad) * f, ac + (g * acts[1] - ac) * f
        nd, nc = d + 0.5 * (ad + nad) * DT, c + 0.5 * (ac + nac) * DT
        sa, sb = 0.5 * (nc + nd), 0.5 * (nc - nd)
        kick = (0.0, 0.0, 0.0)
        if noise:
            kick = (6.0 * rng.standard_normal(), 0.0, 10.0 * rng.standard_normal())             # robot_world.JOLT: deg/s2, white, a tick
        if push is not None and push[0] <= t < push[0] + 0.1:
            kick = (kick[0], 0.0, kick[2] + push[1] / 0.1)
        s = model.step(Pr, s, 0.0, 0.0, 0.0, True, kick, given={"v": np.array([v0]), "sa": np.array([sa]), "sb": np.array([sb])})
        d, c, ad, ac = nd, nc, nad, nac
        for k, val in (("t", t), ("ps", s["ps"][0]), ("ref", st["ps"]), ("ph", s["ph"][0]), ("c", c), ("d", d), ("cref", st["c"])):
            out[k].append(val)
    out = {k: np.array(v) for k, v in out.items()}
    arcs = []
    for t0, p in plans:                                         # as fly.arc_ends looks at an arc: 0.1 s after its end, how far it has turned beyond what was asked
        i0, i1 = int(round(t0 / DT)), min(ticks - 1, int(round((t0 + p["T"] + 0.1) / DT)))
        arcs.append(float(math.copysign(1.0, p["deg"]) * (out["ps"][i1] - out["ps"][i0] - p["deg"])))
    out["arcs"] = arcs
    out["fell"] = bool(np.abs(out["ph"]).max() > 30.0)
    return out


def _accs(P: dict, p: dict, speed: float, t: float) -> np.ndarray:
    """(A - B's, A + B's acceleration) the plan asks at t, units/s2."""
    w, w1, w2 = rate_at(p, t)
    k = speed / model.G * model.DEG
    lean = math.degrees(math.atan(k * w))
    lean2 = math.degrees((k * w2 * (1.0 + (k * w) ** 2) - 2.0 * (k * w1) ** 2 * k * w) / (1.0 + (k * w) ** 2) ** 2)
    z = min(P["zmax"], max(-P["zmax"], (w - speed * (lean + P["camber"]) / model.R_WHEEL) * P["lr"] / speed))
    return np.array([lean2 / P["kr"], -(w1 + P["kp"] * z + P["dz"] * w) / P["kz"]])


def P_pull(P: dict, speed: float) -> float:
    """Units/s2 of A + B the pull winds the wheels by while it rolls straight at this speed (+: it pulls to the left), by the model: kp camber lr / (r kz)."""
    return math.copysign(P["kp"] * P["camber"] * P["lr"] / (model.R_WHEEL * P["kz"]), speed)


def peak_for(speed: float, radius: float, lean_most: float = LEAN_MOST) -> float:
    """deg/s: the turn rate of a circle of this radius, no more than the lean allows."""
    return min(math.degrees(speed / radius), math.degrees(model.G * math.tan(math.radians(lean_most)) / speed))


CASES = {
    "slalom": lambda v: [(0.5 + 1.0 * k, 45.0 * (1 if k % 2 == 0 else -1) * (1 if k == 0 else 2) / (1 if k == 0 else 2), peak_for(v, 0.30), 0.25) for k in range(6)],
    "quarter curve, 20 cm": lambda v: [(0.5, 90.0, peak_for(v, 0.20), 0.25)],
    "quarter curve, 15 cm": lambda v: [(0.5, 90.0, peak_for(v, 0.15), 0.25)],
}


def check(robots: int = 60, off: float = 0.2, say=print) -> dict:
    P = model.load()
    table = gains(P)
    keys = ("w2r", "kr", "kz", "kp", "dz", "zmax", "lr", "camber", "tw", "acc_gain")
    out = {}
    for name, turns in CASES.items():
        for speed in (0.30, 0.40, 0.50):
            for push in ((None, (0.9, 30.0)) if name == "slalom" else (None,)):
                within, n, fell, worst, most_c = 0, 0, 0, 0.0, 0.0
                for r in range(robots):
                    rng = np.random.default_rng(880000 + r)
                    Pr = dict(P)
                    if r:
                        for k in keys:
                            Pr[k] = P[k] * float(rng.uniform(1.0 - off, 1.0 + off))
                    f = fly(P, Pr, table, speed, turns(speed), push, seed=r)
                    fell += f["fell"]
                    within += sum(abs(a) <= 4.0 for a in f["arcs"])
                    n += len(f["arcs"])
                    worst = max(worst, max(abs(a) for a in f["arcs"]))
                    most_c = max(most_c, float(np.abs(f["c"]).max()))
                key = f"{name}, {speed:.2f} m/s" + (", a push of 30 deg/s" if push else "")
                out[key] = {"within": within, "arcs": n, "fell": fell, "worst": worst, "common": most_c}
                say(f"{key}: arcs within 4 deg {within} of {n} ({100 * within / n:.0f} in 100), the worst {worst:.1f} deg, fell {fell} of {robots}, A + B up to {most_c:.0f}")
    return out


# ---------------------------------------------------------------------------------------------------------------------
# What the firmware needs (generate.py writes it into control_alg_gains.h; control_alg.c and control_turn.c run it).
HAND_OVER = 0.20                  # m/s: below this the tyre's patch is no linear thing (it sticks and slides): turns keep their rules there
OBSERVER_SPEED = 0.35             # m/s: the speed the observer's own damping is computed for; what another speed changes in it is told to it as a known push
COLUMNS = ("ph", "wph", "d", "ad", "ps", "wps", "ac")       # of the nine states the feedback is given these: the error of A + B is the tie's (its column is zero), the twist is the plan's own


def grip(P: dict, speed: float) -> float:
    """1/s: how fast the rolling tyre's patch takes a turn rate away at this speed, kp lr / |v| (chapter 6's k)."""
    return P["kp"] * P["lr"] / max(1e-9, abs(speed))


def leans(P: dict) -> float:
    """deg/s2 of turning for each degree the wheel leans while it rolls forward: kp lr / r (the cone)."""
    return P["kp"] * P["lr"] / model.R_WHEEL


def observer(P: dict, noise: dict = law.NOISE) -> dict:
    """Round: a steady Kalman observer of [heading, turn rate, A + B, its acceleration as it arrives, the pull] from the heading, the gyro and the wheels' encoders.
    The tyre's patch is taken at rest in itself (it lets go within 2 mm of rolling: 6 ms at 0.3 m/s), so that it is a damping of the turn rate and a push by the lean.
    Inputs: the acceleration asked of A + B (DELAY ticks ago), and a known push on the turn rate, deg/s2 (the lean's steering; the damping beside the design speed's).
    The pull is in units/s2 of A + B: what rolling straight winds the wheels up by."""
    n = 5
    A, B = np.zeros((n, n)), np.zeros((n, 2))
    A[0, 1] = 1.0
    A[1, 1] = -(P["dz"] + grip(P, OBSERVER_SPEED))
    A[1, 3] = -P["kz"]
    A[1, 4] = P["kz"]
    A[2, 3] = 1.0
    A[3, 3] = -1.0 / P["tw"]
    B[3, 0] = P.get("acc_gain", 1.0) / P["tw"]
    B[1, 1] = 1.0
    Ao, Bo = law.discrete(A, B)
    C = np.zeros((3, n))
    C[0, 0], C[1, 1], C[2, 2] = 1.0, 1.0, 1.0
    W = np.diag([1e-8, (noise["turn_jolt"] * DT) ** 2, 1e-6, noise["wheel_jolt"] ** 2, noise["pull_walk"] ** 2 * DT])
    V = np.diag([0.05 ** 2, noise["rate"] ** 2, 2.0 * noise["unit"] ** 2])
    M, _ = law.kalman(Ao, C, W, V)
    return {"Ao": Ao, "Bo": Bo, "C": C, "M": M, "poles": np.sort(np.abs(np.linalg.eigvals(Ao - Ao @ M @ C)))}


def table(P: dict, speeds=SPEEDS) -> np.ndarray:
    """K for the firmware: [speed][A - B, A + B][COLUMNS, then A - B's command of 4, 3, 2, 1 ticks ago, then A + B's]."""
    out = []
    for d in gains(P, speeds):
        K = d["K"]
        assert np.abs(K[:, I["c"]]).max() < 1e-6 * np.abs(K).max(), "an error of A + B alone is in the tie: the law does not answer it"
        cols = [I[k] for k in COLUMNS] + [N + 2 * k for k in range(DELAY)] + [N + 2 * k + 1 for k in range(DELAY)]
        out.append(K[:, cols])
    return np.array(out)


def constants(P: dict) -> dict:
    return {
        "leans": leans(P),                                           # deg/s2 per deg of lean
        "grip": P["kp"] * P["lr"] / model.MPS,                       # 1/s times counts a tick: kp lr / v with v in counts a tick
        "grip_design": grip(P, OBSERVER_SPEED),                      # 1/s: the observer's own
        "slides": P["kp"] * P["zmax"],                               # deg/s2: the most the patch holds
        "damps": P["dz"],                                            # 1/s
        "turns": P["kz"],                                            # deg/s2 per unit/s2 of A + B
        "tilts": P["kr"],                                            # deg/s2 per unit/s2 of A - B
        "lean_price": leans(P) * model.MPS / model.G,                # 1/s for each count a tick: what the lean's steering pays of a degree's price (kp lr v / (r g))
        "lag": P["tw"] / DT,                                         # ticks: the reaction wheels' lag
        "gain": P.get("acc_gain", 1.0),                              # of an asked acceleration this share arrives
        "pull": P_pull(P, 1.0),                                      # units/s2: the pull as fitted, where the observer's begins
        "hand_over": HAND_OVER / model.MPS,                          # counts a tick
        "lean_most": LEAN_MOST,
        "speeds": [v / model.MPS for v in SPEEDS],
    }


if __name__ == "__main__":
    np.set_printoptions(precision=3, suppress=True, linewidth=220)
    P = model.load()
    for d in gains(P):
        print(f"{d['speed']:.2f} m/s: the tie over {SIDE}: {d['l'][:N]}; slowest pole {d['poles'][-1]:.4f}")
        print("  K, A - B:", d["K"][0, :N], "\n  K, A + B:", d["K"][1, :N])
    check()
