# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The law: discrete optimal state feedback with a steady-gain observer, computed from the model's numbers (params.json) and a handful of tolerances.

    python algorithm/law.py            # the gains, the closed loop's poles, the margins, what can and cannot be steered

Nothing here is tuned by hand on a run: the model's numbers are measured or fitted (params.json says which), and TOLERANCES are the only free choices.
They are Bryson's rule: "this much of each is as bad as that much of the other". The lab on the robot may move four of them by up to 30 %.

Three parts, each a linear model at 5 ms with the command's delay of one tick inside it:
  front to back   pitch, its rate, the drive wheel's speed, the driver's lag, the place          -> the drive's PWM
  sideways        roll, its rate, A - B, the acceleration as it arrives                          -> the acceleration asked of A - B
  round           heading, its rate, A + B, its acceleration, the tyre's twist (rolling only)    -> the acceleration asked of A + B
Standing, the three do not touch each other (the gain matrix of all 14 states is block-diagonal: shown by blocks()). Rolling, the lean steers the heading
through the tyre and a turn pushes the body outwards, so sideways and round are one design with two inputs, for a grid of speeds.
"""
from __future__ import annotations

import json

import numpy as np
from scipy.linalg import expm, solve_discrete_are

import model

DT = model.DT

# What counts as equally bad (Bryson's rule): the only numbers here that are choices and not physics.
TOLERANCES = {
    # front to back
    "pitch": 0.5,          # deg from the balance point
    "pitch_rate": 6.0,     # deg/s
    "speed": 4.0,          # counts a tick beside the plan (5 cm/s)
    "place": 150.0,        # counts beside its place (1 cm)
    "drive": 300.0,        # PWM
    # sideways
    "roll": 0.5,           # deg
    "roll_rate": 40.0,     # deg/s
    "opposed": 25.0,       # units of A - B away from rest
    "opposed_acc": 300.0,  # units/s2 asked of A - B
    # round
    "heading": 3.0,        # deg
    "turn_rate": 60.0,     # deg/s
    "common": 40.0,        # units of A + B beside the plan
    "common_acc": 150.0,   # units/s2 asked of A + B
}
for _item in filter(None, __import__("os").environ.get("ALGO_TOL", "").split(",")):       # a study: ALGO_TOL=drive=300,pitch=1.0 (never for the firmware that flies)
    TOLERANCES[_item.split("=")[0]] = float(_item.split("=")[1])
# How unsure the model and the sensors are (the observer's side of the same rule).
NOISE = {
    "pitch_jolt": 10.0, "roll_jolt": 6.0, "turn_jolt": 10.0,     # deg/s2 a tick: the floor's and the bearings' small pushes (the data pack's sense.jolt_*)
    "speed_jolt": 20.0,       # counts a tick per second, a tick: what the drive does that its model does not
    "wheel_jolt": 30.0,       # units/s2 a tick: the reaction wheels beside their model
    "friction_walk": 15.0,    # counts a tick per second, per root second: how fast the drive's friction may change (it turns round with the direction)
    "zero_walk": 0.05,        # deg per root second: how fast a balance point may move (the floor, the weight, the tyre's rolling resistance)
    "side_walk": 0.01,        # deg per root second: the same sideways (a weight, the floor)
    "pull_walk": 20.0,        # units/s2 per root second: how fast the heading's pull may change
    "angle": 0.15,            # deg: the angle filter's error, tick to tick
    "rate": 1.0,              # deg/s: the gyro
    "count": 0.4,             # counts a tick: the drive's encoder counts whole counts
    "unit": 0.03,             # units: the reaction wheels' encoders (20 counts a unit)
}
# F28 ("smoother than silk"), tried and left out. Flight 11's black boxes, 200 a second: from tick to tick the gyro's pitch rate changes by 2.3 to 2.5 deg/s (rms:
# noise of about 1.65 deg/s a reading) and the encoder's speed by 0.8 counts, each change half undone in the next (a place read in whole counts). The observer takes a
# deg/s of the gyro into the command as 37 PWM and a count as 84 in the same tick: about 64 PWM a tick of the flown 160 to 340. An observer computed for "rate" 3.0
# and "count" 1.0 halves that share on paper with no unstable robot of 2,016; simulated, the old law then takes set 8 back three times as often (15 of 16 runs for
# 4 to 6) and standing is rougher. One for 1.6 and 0.6 changes nothing. Not better by the numbers: docs/firmware/history/F28-LOG.md.


def discrete(A: np.ndarray, B: np.ndarray, dt: float = DT) -> tuple[np.ndarray, np.ndarray]:
    """Zero-order hold: the command is constant over a tick."""
    n, m = B.shape
    big = np.zeros((n + m, n + m))
    big[:n, :n], big[:n, n:] = A * dt, B * dt
    e = expm(big)
    return e[:n, :n], e[:n, n:]


def delayed(Ad: np.ndarray, Bd: np.ndarray, ticks: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """The command of this tick acts `ticks` later: the commands on their way become states."""
    n, m = Bd.shape
    if ticks == 0:
        return Ad, Bd
    N = n + m * ticks
    A, B = np.zeros((N, N)), np.zeros((N, m))
    A[:n, :n] = Ad
    A[:n, n:n + m] = Bd
    for k in range(ticks - 1):
        A[n + m * k:n + m * (k + 1), n + m * (k + 1):n + m * (k + 2)] = np.eye(m)
    B[N - m:, :] = np.eye(m)
    return A, B


def dlqr(A, B, Q, R):
    X = solve_discrete_are(A, B, Q, R)
    K = np.linalg.solve(R + B.T @ X @ B, B.T @ X @ A)
    return K, X


def kalman(A, C, W, V):
    """Steady gain of the correcting form: xc = xp + M (y - C xp), then xp+ = A xc + B u."""
    X = solve_discrete_are(A.T, C.T, W, V)
    return X @ C.T @ np.linalg.inv(C @ X @ C.T + V), X


def pick(names, wanted):
    return [names.index(k) for k in wanted]


# ---------------------------------------------------------------------------------------------------------------------
PITCH = ("th", "om", "v", "ua", "x")
ROLL = ("ph", "wph", "d", "ad")
ROUND = ("ps", "wps", "c", "ac")
SIDE = ("ph", "wph", "d", "ad", "ps", "wps", "c", "ac", "z")


def part(P: dict, names, inputs, v0: float = 0.0, tyre=None):
    A, B = model.linear(P, v0, tyre)
    i = pick(list(model.LIN_STATE), names)
    return A[np.ix_(i, i)], B[np.ix_(i, inputs)]


def design_pitch(P: dict, tol: dict = TOLERANCES, noise: dict = NOISE, delay: int = 1, v0: float = 0.0) -> dict:
    """Front to back. Feedback from [pitch, rate, speed - plan, driver, place, command on its way] to the drive's PWM; observer of
    [pitch, rate, speed, driver, friction, balance point] from the angle, the gyro and the encoder."""
    A, B = part(P, PITCH, [0], v0, True if v0 else None)
    Ad, Bd = discrete(A, B)
    Aa, Ba = delayed(Ad, Bd, delay)
    q = np.zeros(Aa.shape[0])
    q[:5] = [1 / tol["pitch"] ** 2, 1 / tol["pitch_rate"] ** 2, 1 / tol["speed"] ** 2, 0.0, 1 / tol["place"] ** 2]
    K, X = dlqr(Aa, Ba, np.diag(q), np.array([[1 / tol["drive"] ** 2]]))
    # the observer: th, om, v, ua, f (friction: v' = ... - f), b (the angle reads th + b)
    n = 6
    Ao, Bo = np.zeros((n, n)), np.zeros((n, 1))
    Ac = np.zeros((n, n))
    Ac[:4, :4] = A[:4, :4]
    Ac[2, 4] = -1.0
    Ac[1, 4] = -P["c"]
    Bc = np.zeros((n, 1))
    Bc[:4] = B[:4]
    Ao, Bo = discrete(Ac, Bc)
    C = np.zeros((3, n))
    C[0, 0], C[0, 5], C[1, 1], C[2, 2] = 1.0, 1.0, 1.0, 1.0
    W = np.diag([0.0, (noise["pitch_jolt"] * DT) ** 2, (noise["speed_jolt"] * DT) ** 2, 1.0, noise["friction_walk"] ** 2 * DT, noise["zero_walk"] ** 2 * DT])
    W[0, 0] = 1e-8
    V = np.diag([noise["angle"] ** 2, noise["rate"] ** 2, noise["count"] ** 2])
    M, _ = kalman(Ao, C, W, V)
    return {"A": Ad, "B": Bd, "Aa": Aa, "Ba": Ba, "K": K, "Ao": Ao, "Bo": Bo, "C": C, "M": M, "states": PITCH + ("u1",), "observer": ("th", "om", "v", "ua", "f", "b"),
            "forward": {4: P["tau"] / P["kv"]}, "delay": delay}


ROLL_DELAY = 4      # ticks: one as front to back, and three of the filter that takes the frame's ringing out of roll, its rate and A - B (control.c: CALM)


def design_roll(P: dict, tol: dict = TOLERANCES, noise: dict = NOISE, delay: int = ROLL_DELAY, v0: float = 0.0) -> dict:
    """Sideways, standing or rolling straight. Feedback from [roll, rate, A - B, its acceleration, the command on its way]; observer of
    [roll, rate, A - B, acceleration, balance point] from the angle, the gyro and the wheels' encoders."""
    A, B = part(P, ROLL, [1], v0, True if v0 else None)
    Ad, Bd = discrete(A, B)
    Aa, Ba = delayed(Ad, Bd, delay)
    q = np.zeros(Aa.shape[0])
    q[:3] = [1 / tol["roll"] ** 2, 1 / tol["roll_rate"] ** 2, 1 / tol["opposed"] ** 2]
    K, _ = dlqr(Aa, Ba, np.diag(q), np.array([[1 / tol["opposed_acc"] ** 2]]))
    n = 5
    Ac, Bc = np.zeros((n, n)), np.zeros((n, 2))
    Ac[:4, :4] = A
    Bc[:4, :1] = B
    Bc[1, 1] = 1.0                                   # a known push on the roll rate, deg/s2: what a curve does (-w2r v turn rate / g)
    Ao, Bo = discrete(Ac, Bc)
    C = np.zeros((3, n))
    C[0, 0], C[0, 4], C[1, 1], C[2, 2] = 1.0, 1.0, 1.0, 1.0
    W = np.diag([1e-8, (noise["roll_jolt"] * DT) ** 2, 1e-6, (noise["wheel_jolt"]) ** 2, noise["side_walk"] ** 2 * DT])
    V = np.diag([noise["angle"] ** 2, noise["rate"] ** 2, noise["unit"] ** 2])
    M, _ = kalman(Ao, C, W, V)
    return {"A": Ad, "B": Bd, "Aa": Aa, "Ba": Ba, "K": K, "Ao": Ao, "Bo": Bo, "C": C, "M": M, "states": ROLL + tuple(f"u{delay - j}" for j in range(delay)), "observer": ("ph", "wph", "d", "ad", "b"), "delay": delay}


def loop(d: dict, Ap=None, Bp=None, extra_delay: int = 0) -> np.ndarray:
    """The closed loop's matrix as the firmware runs it, tick by tick:
        xc = xp + M (y - C xp);   u = -K [xc, place, the commands on their way] (+ an estimated push fed forward);   xp+ = Ao xc + Bo u(D ticks ago)
    around a plant (Ap, Bp: discrete, default the design's own) that feels a command D ticks late, D the design's delay (sensors read late count as
    that), plus extra_delay whole ticks that the design does not know of."""
    Ap = d["A"] if Ap is None else Ap
    Bp = d["B"] if Bp is None else Bp
    n = Ap.shape[0]
    K, Mf, Ao, Bo, C, Cp, D = d["K"], d["M"], d["Ao"], d["Bo"], d["C"], d["Cp"], d["delay"]
    no = Ao.shape[0]
    pipe = D + extra_delay                         # h[j] = the command of j + 1 ticks ago
    N = n + pipe + no
    ix, io = slice(0, n), slice(n + pipe, N)
    xc_x, xc_o = Mf @ Cp, np.eye(no) - Mf @ C      # xc = (I - M C) xp + M Cp x
    row = np.zeros(N)                              # u of this tick over [x, h, xp]
    nk = K.shape[1] - D
    kx = K[0, :nk]
    for j, col in enumerate(d["feedback"]):
        if col is not None:
            row[ix] -= kx[j] * xc_x[col]
            row[io] -= kx[j] * xc_o[col]
    for j, col in enumerate(d["plant_feedback"]):
        if col is not None:
            row[col] -= kx[j]
    for col, g in d.get("forward", {}).items():
        row[ix] += g * xc_x[col]
        row[io] += g * xc_o[col]
    for i in range(D):                             # K's column nk + i is the command of D - i ticks ago
        row[n + (D - i) - 1] -= K[0, nk + i]
    M = np.zeros((N, N))
    M[ix, ix] = Ap
    M[ix, n + pipe - 1] = Bp[:, 0]                 # the plant feels the oldest
    for j in range(pipe - 1, 0, -1):
        M[n + j, n + j - 1] = 1.0
    M[n, :] = row
    M[io, ix] = Ao @ xc_x
    M[io, io] = Ao @ xc_o
    M[io, n + D - 1] = Bo[:, 0]                    # the observer counts on the command of D ticks ago
    return M


def spectral(M) -> float:
    return float(np.max(np.abs(np.linalg.eigvals(M))))


def finish_pitch(d: dict) -> dict:
    d["feedback"] = [0, 1, 2, 3, None]            # th, om, v, ua from the observer; the place from the counter
    d["plant_feedback"] = [None, None, None, None, 4]
    Cp = np.zeros((3, 5))
    Cp[0, 0], Cp[1, 1], Cp[2, 2] = 1.0, 1.0, 1.0
    d["Cp"] = Cp
    return d


def finish_roll(d: dict) -> dict:
    d["feedback"] = [0, 1, 2, 3]
    d["plant_feedback"] = []
    Cp = np.zeros((3, 4))
    Cp[0, 0], Cp[1, 1], Cp[2, 2] = 1.0, 1.0, 1.0
    d["Cp"] = Cp
    return d


def off_robot(P: dict, rng, off: float = 0.2) -> dict:
    Q = dict(P)
    for k in ("w2", "c", "kv", "tau", "ta", "w2r", "kr", "kz", "tw", "acc_gain"):
        Q[k] = P[k] * float(rng.uniform(1 - off, 1 + off))
    return Q


def margins(P: dict, dp: dict, dr: dict, robots: int = 2000, off: float = 0.2, seed: int = 1) -> dict:
    """Stability with the delay, for robots whose numbers are up to `off` away, each its own way: the largest pole of the closed loop
    (below 1 = stable), with no, one and two ticks of delay more than the design counts on; and the corners of the box."""
    rng = np.random.default_rng(seed)
    out = {}
    for name, d, names, col in (("pitch", dp, PITCH, 0), ("roll", dr, ROLL, 1)):
        worst = {0: 0.0, 1: 0.0, 2: 0.0}
        unstable = {0: 0, 1: 0, 2: 0}
        robots_list = [off_robot(P, rng, off) for _ in range(robots)]
        keys = ("w2", "c", "kv", "tau") if name == "pitch" else ("w2r", "kr", "tw", "acc_gain")
        for corner in range(16):                                      # the corners of the box: every number at its end
            Q = dict(P)
            for j, k in enumerate(keys):
                Q[k] = P[k] * (1 + off if corner >> j & 1 else 1 - off)
            robots_list.append(Q)
        for Q in robots_list:
            A, B = part(Q, names, [col])
            Ad, Bd = discrete(A, B)
            for extra in worst:
                r = spectral(loop(d, Ad, Bd, extra))
                worst[extra] = max(worst[extra], r)
                unstable[extra] += r >= 1.0
        out[name] = {"robots": len(robots_list), "worst_pole": worst, "unstable": unstable, "nominal": {e: spectral(loop(d, extra_delay=e)) for e in (0, 1, 2, 3, 4, 5, 6, 8)}}
    return out


def margins_standing(P, dp, dr, **kw):
    """As margins(), front to back without the friction fed forward: the law as it stands (the friction is fed forward only while a drive is planned)."""
    return margins(P, {**dp, "forward": {}}, dr, **kw)


def gain_margin(d: dict) -> tuple[float, float]:
    """The command may be this many times weaker or stronger than the model's and the loop stays stable (found by trying)."""
    lo = hi = 1.0
    for g in np.arange(1.0, 0.05, -0.01):
        if spectral(loop(d, Bp=d["B"] * g)) >= 1.0:
            break
        lo = g
    for g in np.arange(1.0, 8.0, 0.02):
        if spectral(loop(d, Bp=d["B"] * g)) >= 1.0:
            break
        hi = g
    return float(lo), float(hi)


def steerable(P: dict, v0: float, tyre=None) -> dict:
    """Can the two wheel pairs take the sideways-and-round part anywhere? Hautus's test: the part is controllable if and only if [A - sI, B] has full
    rank at every eigenvalue s of A. Rows and columns are first brought to like sizes, so that the rank is no accident of units. Where a rank is
    missing, the left null vector q (q A = s q, q B = 0) names what no command can change: q . x keeps its value (s = 0) for ever.
    v0 in counts a tick. Returns the states, the rank, and for each missing direction its eigenvalue and q over the states."""
    names = SIDE if (abs(v0) >= 1.0 if tyre is None else tyre) else SIDE[:-1]
    A, B = part(P, names, [1, 2], v0, tyre)
    n = len(names)
    lost = []
    seen = []
    for lam in np.linalg.eigvals(A):
        if any(abs(lam - t) < 1e-6 * max(1.0, abs(lam)) for t in seen):
            continue
        seen.append(lam)
        H = np.hstack([A - lam * np.eye(n), B]).astype(complex)
        rows = 1 / np.maximum(1e-12, np.abs(H).max(axis=1))
        Hs = rows[:, None] * H
        Hs = Hs / np.maximum(1e-12, np.abs(Hs).max(axis=0))[None, :]
        u, sv, _ = np.linalg.svd(Hs)
        for j in range(n):
            if sv[j] < 1e-8 * sv[0]:
                q = np.real(u[:, j].conj() * rows)
                q = q / q[np.argmax(np.abs(q))]
                lost.append({"eigenvalue": complex(lam), "q": {k: float(x) for k, x in zip(names, q) if abs(x) > 1e-9}})
    return {"states": n, "rank": n - len(lost), "lost": lost}


def tie(P: dict, speed: float) -> dict:
    """What a linear tyre ties together at a constant speed (m/s), from the equations by hand (docs/ALGORITHM.md has the derivation), with the tyre's
    patch at rest in itself (z' = 0): this sum never changes, whatever the wheels do,

        turn rate + kz (A + B) + [k (1 - v2/(g r)) + dz] heading - (k v / (r w2r)) (roll rate - kr (A - B)),      k = kp lr / |v|

    so with the robot standing upright before and after, a degree of heading costs `common_per_deg` units of A + B, or `opposed_per_deg` of A - B."""
    v = speed
    k = P["kp"] * P["lr"] / max(1e-9, abs(v))
    heading = k * (1 - v * v / (model.G * model.R_WHEEL)) + P["dz"]
    lean = k * v / (model.R_WHEEL * P["w2r"])
    return {"heading": heading, "common_per_deg": heading / P["kz"], "opposed_per_deg": heading / (lean * P["kr"]) if lean else float("inf"), "roll_rate": -lean, "opposed": lean * P["kr"], "common": P["kz"]}


def speed_grid(P: dict, speeds=None) -> dict:
    """The gains over a grid of speeds, -0.6 to 0.6 m/s (the owner's order: computed for a grid and interpolated). In this model the speed enters the two
    parts only as a known push from outside (a body that rolls round a curve is pushed outwards by v x turn rate / g, which the law feeds forward) and
    not in their own dynamics, so the gains come out the same at every speed and the table to interpolate in has one row. This function is the test of that:
    the largest difference between the feedback at any speed of the grid and at rest, as a share of the gain."""
    speeds = np.linspace(-0.6, 0.6, 13) if speeds is None else speeds
    P = design_model(P)
    rest = {"pitch": design_pitch(P)["K"], "roll": design_roll(P)["K"]}
    worst = {"pitch": 0.0, "roll": 0.0}
    for v in speeds:
        for name, design in (("pitch", design_pitch), ("roll", design_roll)):
            K = design(P, v0=v / model.MPS)["K"]
            worst[name] = max(worst[name], float(np.max(np.abs(K - rest[name]) / np.maximum(1e-12, np.abs(rest[name])))))
    return {"speeds": [float(v) for v in speeds], "largest_relative_difference": worst}


TAU_BEFORE = 0.0146       # s: the drive's time constant in the plant model the project had before F23 (docs/research/data-pack/model/MODEL.md)


def design_model(P: dict) -> dict:
    """The model the law is computed for. It is the fitted one in every number but the drive's time constant, the one number on which the two models
    of this robot disagree by a factor of five (80 ms fitted in F23 under the robot's weight, 15 ms in the model before). The design takes their
    geometric middle (34 ms), so that each is the same factor away, and the proof then holds the law against drives from 12 to 96 ms (robust()).
    What the motor must overcome is kept as it was measured, in PWM: friction x time constant / gain is the same number in both."""
    tau = float(np.sqrt(P["tau"] * TAU_BEFORE))
    k = P["tau"] / tau
    return dict(P, tau=tau, fc=P["fc"] * k, fs=P["fs"] * k)


def design_all(P: dict | None = None, tol: dict = TOLERANCES) -> dict:
    P = P or model.load()
    dp = finish_pitch(design_pitch(design_model(P), tol))
    A, B = part(P, PITCH, [0])
    dp["A"], dp["B"] = discrete(A, B)              # the plant the proofs hold the law against is the fitted one, not the design's
    return {"pitch": dp, "roll": finish_roll(design_roll(P, tol))}


def robust(P: dict, dp: dict, taus=None) -> dict:
    """Front to back, standing, against a drive whose time constant is anything from 20 % below the model before's to 20 % above the fitted one:
    how many whole ticks of delay beyond the design's the loop bears, and by which factors the command may be weaker or stronger."""
    taus = np.geomspace(0.8 * TAU_BEFORE, 1.2 * P["tau"], 13) if taus is None else taus
    d = {**dp, "forward": {}}
    out = {}
    for tau in taus:
        A, B = part(dict(P, tau=float(tau)), PITCH, [0])
        Ad, Bd = discrete(A, B)
        ticks = -1 if spectral(loop(d, Ad, Bd)) >= 1.0 else 0
        while 0 <= ticks < 12 and spectral(loop(d, Ad, Bd, ticks + 1)) < 1.0:
            ticks += 1
        lo, hi = gain_margin({**d, "A": Ad, "B": Bd})
        out[float(tau)] = {"ticks": ticks, "weaker": lo, "stronger": hi}
    return out


# ---------------------------------------------------------------------------------------------------------------------
# The law as the firmware runs it, in floating point: what control_alg.c is held against, number by number (scripts/verify_algorithm.py).
PLACE_BEFORE = 300.0      # counts (2 cm): the limit this law had first, typed by hand; kept only to show what it did (scripts/verify_algorithm.py)
FADE_FULL = 2.0           # counts a tick: from this planned speed on the drive's friction is fed forward in full
FRICTION_LEARNS = 0.5     # s: so fast the fed-forward friction follows the observer's while a drive is planned
TUNE_LEAST, TUNE_MOST = 0.7, 1.3    # the owner's bound (F23): each number the lab may change stays within 30 % of the computed one


def place_most(P: dict | None = None, K=None) -> float:
    """Counts: the most of the place's error the law answers. Beyond it the answer stays as it is, so that a plan that ran ahead cannot wind the command up.
    It must not be less than what breaks a standing wheel away. Once the place's answer no longer grows, nothing in the law brings the wheel back: the balance
    point's estimate takes the steady lean for the robot's own, and the command settles at (K_v v + K_x place) / (1 + K_ua + K_u1). If that is less than the
    friction, the wheel rolls on slowly for ever (F23: found in simulation with 300 counts typed by hand: a robot stood 1.5 m from its place). So the limit is
    where the place's answer alone is the PWM that breaks a standing wheel away, fs tau / kv: about twice what keeps a rolling one rolling."""
    P = design_model(P or model.load())
    K = design_pitch(P)["K"][0] if K is None else K
    return float(round((1.0 + K[3] + K[5]) * P["fs"] * P["tau"] / P["kv"] / abs(K[4])))


def constants(P: dict) -> dict:
    """The plain numbers the law needs beside its matrices, all from the model."""
    return {
        "lean_per_acc": -P["c"] / P["w2"],                 # deg of lean that goes with a count a tick per second of planned acceleration
        "pwm_per_speed": 1.0 / P["kv"],                    # PWM that holds a count a tick
        "pwm_per_acc": P["tau"] / P["kv"],                 # PWM for a count a tick per second (of acceleration, or of friction)
        "friction": P["fc"],                               # counts a tick per second: where the fed-forward friction begins
        "curve": -P["w2r"] * model.MPS / model.G,          # deg/s2 of roll for each count a tick times deg/s of turning
        "hum": (P["fs"] - P["fc"]) * P["tau"] / P["kv"],   # PWM: from what holds a standing wheel to what a rolling one takes
        "speed_per_rate": 1.0 / P["c"],                    # counts a tick the wheel is behind its plan for each deg/s the body tips forward: th'' = w2 th + c v', a plan whose lean changes
    }


def ride(P: dict | None = None) -> dict:
    """3.4.0, what set 5's reference is made with (control.c, RIDE; docs/ALGORITHM.md, chapter 5):
    snap     counts a tick per second the wheel gains for each count a tick per s3 by which the plan's change of acceleration changes: the lean's own acceleration, lean_per_acc x snap,
             needs c v' = th'' of the wheel: lean_per_acc / c = -1 / w2
    slow     how much slower the drive answers under the robot's weight than the drive the law is computed for (tau fitted / tau of the design, 80 ms / 34): what is fed forward
             for a planned acceleration is that much more. The law's gains do not change"""
    P = P or model.load()
    return {"snap": -1.0 / P["w2"], "slow": P["tau"] / design_model(P)["tau"]}


def ride_more(acc: float, snap: float, k: dict) -> float:
    """Counts a tick per second the command holds beside the plan's own acceleration: the slower drive's share of it, and the wheel's part in the lean's acceleration."""
    return (k["slow"] - 1.0) * acc + k["slow"] * k["snap"] * snap


class Reference:
    def __init__(self, P: dict | None = None, D: dict | None = None):
        self.P = P or model.load()
        self.D = D or design_all(self.P)
        self.k = constants(design_model(self.P))
        self.place_most = place_most(self.P, self.D["pitch"]["K"][0])
        self.tune = [1.0, 1.0, 1.0, 1.0]
        self.reset()

    def reset(self):
        self.xp, self.u1, self.g = np.zeros(6), 0.0, self.k["friction"]
        self.xr, self.h = np.zeros(5), [0.0] * ROLL_DELAY
        self.seen_p = self.seen_r = False
        self.jerk = self.more = 0.0
        self.leans = 1.0

    def pitch_jerk(self, jerk, more=0.0, leans=1.0):
        """3.4.0 (set 5): the plan's change of acceleration, counts a tick per s2. The lean that goes with the plan then changes at lean_per_acc x jerk, and the pitch's own
        equation, th'' = w2 th + c v', says where the wheel is meanwhile: its speed is the plan's and the lean's rate / c. `more`: counts a tick per second of acceleration
        that the command is to hold besides the plan's (ride_more(), below). Zero (sets 0 to 4): the reference of 3.2.0."""
        self.jerk, self.more, self.leans = jerk * leans, more, leans    # leans: this robot's lean for an acceleration over the computed one, as it learned it (control.c, RIDE_LEARNS)

    def pitch(self, y_th, y_om, y_v, v_ref, a_ref, place, limit):
        d, k = self.D["pitch"], self.k
        if not self.seen_p:                              # the first tick of a run: the estimate begins at what the sensors say
            self.xp[:3], self.seen_p = [y_th, y_om, y_v], True
        e = np.array([y_th - self.xp[0] - self.xp[5], y_om - self.xp[1], y_v - self.xp[2]])
        xc = self.xp + d["M"] @ e
        K = d["K"][0]
        fade = min(1.0, abs(v_ref) / FADE_FULL)
        way = 1.0 if v_ref > 0 else -1.0 if v_ref < 0 else 0.0
        if fade >= 1.0:
            self.g += (xc[4] * way - self.g) * DT / FRICTION_LEARNS
            self.g = min(2.0 * k["friction"], max(0.0, self.g))
        u_ref = k["pwm_per_speed"] * v_ref + k["pwm_per_acc"] * (a_ref + self.more + self.g * way * fade)
        th_ref = k["lean_per_acc"] * a_ref * self.leans
        om_ref = k["lean_per_acc"] * self.jerk
        v_ref = v_ref + k["speed_per_rate"] * om_ref
        place = max(-self.place_most, min(self.place_most, place))
        u = (u_ref - self.tune[0] * (K[0] * (xc[0] - th_ref) + K[1] * (xc[1] - om_ref)) - self.tune[1] * (K[2] * (xc[2] - v_ref) + K[4] * place)
             - K[3] * (xc[3] - u_ref) - K[5] * (self.u1 - u_ref))
        self.xc = xc
        return max(-limit, min(limit, u))

    def pitch_applied(self, u):
        d = self.D["pitch"]
        self.xp = d["Ao"] @ self.xc + d["Bo"][:, 0] * self.u1
        self.u1 = u

    def roll(self, y_ph, y_om, y_d, lean_ref, apart, limit):
        d = self.D["roll"]
        if not self.seen_r:
            self.xr[:3], self.seen_r = [y_ph, y_om, y_d], True
        e = np.array([y_ph - self.xr[0] - self.xr[4], y_om - self.xr[1], y_d - self.xr[2]])
        xc = self.xr + d["M"] @ e
        K = d["K"][0]
        acc = -self.tune[2] * (K[0] * (xc[0] - lean_ref) + K[1] * xc[1]) - K[2] * (xc[2] - apart) - K[3] * xc[3]
        for i in range(ROLL_DELAY):                      # K's column 4 + i is the command of ROLL_DELAY - i ticks ago; h[j] is that of j + 1 ticks ago
            acc -= K[4 + i] * self.h[ROLL_DELAY - 1 - i]
        self.xrc = xc
        return max(-limit, min(limit, acc))

    def roll_applied(self, acc, curve):
        d = self.D["roll"]
        self.xr = d["Ao"] @ self.xrc + d["Bo"][:, 0] * self.h[ROLL_DELAY - 1] + d["Bo"][:, 1] * curve
        self.h = [acc] + self.h[:-1]


if __name__ == "__main__":
    np.set_printoptions(precision=4, suppress=True, linewidth=200)
    P = model.load()
    D = design_all(P)
    for name in ("pitch", "roll"):
        d = D[name]
        print(f"\n{name}: feedback K over {d['states']}:\n  {d['K'][0]}")
        print(f"  observer M over {d['observer']} (rows) from angle, rate, speed:\n{d['M']}")
        print(f"  poles of the feedback alone: {np.sort(np.abs(np.linalg.eigvals(d['Aa'] - d['Ba'] @ d['K'])))}")
        print(f"  largest pole with the observer: {spectral(loop(d)):.4f}; gain margin {gain_margin(d)}")
    m = margins_standing(P, D["pitch"], D["roll"])
    print("standing, robots 20 % off:", json.dumps(m))
    m = margins(P, D["pitch"], D["roll"])
    print("friction fed forward at full:", json.dumps(m["pitch"]))
