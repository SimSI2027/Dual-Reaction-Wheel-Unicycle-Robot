# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""One law for both drives (the owner's order F28, C): front to back, set 8's feedback and observer, computed for the whole range of the drive at once.

    python algorithm/both.py                 # the law that flies (sets 5, 7 and 8) and the one found here, against drives of 15 to 148 ms
    python algorithm/both.py --search [n]    # look for better numbers (hours of CPU; prints what it found, writes nothing)

Why. The drive of this robot answers in about 15 ms while its belt runs through its play, and in about 148 ms once the belt pulls (flight 11's fit). The law of
3.2.0 to 3.6.0 is computed for one drive in between (34 ms). Against the slow drive its loop makes a disturbance on the encoder 4.3 times larger at 1.5 Hz, and
that is the swing of flight 11's fast legs: 3 deg to and fro at 1.8 Hz with the command at its limit (FLIGHT-11-LOG.md). A robot that leans hard is on the slow
drive all the time.

How. The feedback is still a linear-quadratic one and the observer still a steady Kalman filter (law.design_pitch), so every number is still computed from the
model and a handful of tolerances. What changes is how those are chosen: not by Bryson's rule for one drive, but so that the WORST of the drives is as good as it
can be. The choices are the drive's time constant the feedback is computed for, the one the observer is computed for, the five tolerances and three of the
noises. They are scored on drives of 15, 34, 80 and 148 ms and on robots whose other numbers are 20 % off:

    the largest sensitivity peak of the encoder's, the gyro's and the motor's loop (limit.peak), driving and standing: the encoder's at most 2.5;
    no unstable robot;
    how far a standing robot rolls after a push, and how long it takes (the worst drive): no worse than the law that flies;
    how much the sensors' noise moves the command from tick to tick (what is heard): at most half of the law that flies.

SET8 below is what the search found. algorithm/generate.py writes it beside the law that flies (ALG_L_*), and the PC's build can fly it (ALG_TWO_LAWS, LAW_RIDE in
control.c); **the chip's build of 3.7.0 does not have it.** On paper it meets every bound above but the last (the noise moves the command by 45 PWM from tick to tick
for 61, not half). Simulated with a gyro as rough as flown, the old law took set 8 back three times as often with it and standing got rougher (F28-LOG.md, section
4), so set 8 flies the law of sets 5 and 7 front to back. For F29.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import law  # noqa: E402
import limit  # noqa: E402
import model  # noqa: E402

DT = model.DT
DRIVES = (0.015, 0.034, 0.080, 0.148)     # s
QUICK, SLOW = DRIVES[0], DRIVES[-1]
ENCODER_MOST = 2.5

# What the search found (python algorithm/both.py --search). tau_k, tau_o: s, the drive the feedback and the observer are computed for; the rest as law.TOLERANCES and law.NOISE.
SET8 = {"tau_k": 0.2, "tau_o": 0.105, "pitch": 0.836, "pitch_rate": 39.8, "speed": 8.14, "place": 187.0, "drive": 356.0, "speed_jolt": 11.0, "count": 1.0, "rate": 2.42}
SET8.update(json.loads(__import__("os").environ.get("BOTH_SET8", "{}")))      # a study (never for the firmware that flies)
TODAY = dict(SET8, tau_k=None, tau_o=None, pitch=0.5, pitch_rate=6.0, speed=4.0, place=150.0, drive=300.0, speed_jolt=20.0, count=0.4, rate=1.0)


def flown() -> dict:
    """The model set 8 is computed from: the newest fit (flight 11's recordings), not params.json, which sets 5 and 7 keep."""
    return model.load(HERE / "params-flight11.json")


def with_drive(P: dict, tau: float) -> dict:
    """The same robot with another drive: what the motor must overcome stays as measured, in PWM (law.design_model)."""
    k = P["tau"] / tau
    return dict(P, tau=tau, fc=P["fc"] * k, fs=P["fs"] * k)


def design(P: dict, x: dict) -> dict:
    """The law for the choices x, as law.design_all gives the pitch law: K from the feedback's drive, the observer from its own."""
    tau_k = x["tau_k"] or law.design_model(P)["tau"]
    tau_o = x["tau_o"] or law.design_model(P)["tau"]
    tol = dict(law.TOLERANCES, **{k: x[k] for k in x if k in law.TOLERANCES})
    noise = dict(law.NOISE, **{k: x[k] for k in x if k in law.NOISE})
    dk = law.design_pitch(with_drive(P, tau_k), tol, noise)
    do = law.design_pitch(with_drive(P, tau_o), tol, noise)
    d = law.finish_pitch({**do, "K": dk["K"]})
    d["A"], d["B"] = law.discrete(*law.part(P, law.PITCH, [0]))
    d["model"] = with_drive(P, tau_o)
    return d


def firmware(P: dict | None = None, x: dict | None = None) -> dict:
    """What the firmware has of set 8's law (generate.py writes it as ALG_L_*): the matrices, and the plain numbers of law.constants() and law.ride() for this model."""
    P = flown() if P is None else P
    d = design(P, SET8 if x is None else x)
    Q = d["model"]
    K = d["K"][0]
    return {"M": d["M"], "Ao": d["Ao"], "Bo": d["Bo"][:, 0], "K": K, "design": d,
            "lean_per_acc": -Q["c"] / Q["w2"], "pwm_per_speed": 1.0 / Q["kv"], "pwm_per_acc": Q["tau"] / Q["kv"], "friction": Q["fc"], "speed_per_rate": 1.0 / Q["c"],
            "snap": -1.0 / Q["w2"], "slow": P["tau"] / Q["tau"],
            "place_most": float(round((1.0 + K[3] + K[5]) * Q["fs"] * Q["tau"] / Q["kv"] / abs(K[4])))}


def against(d: dict, P: dict, tau: float, ahead: bool = False) -> dict:
    A, B = law.discrete(*law.part(dict(P, tau=tau), law.PITCH, [0]))
    return {**d, "A": A, "B": B, "forward": d["forward"] if ahead else {}}


def push(d: dict, ticks: int = 600) -> tuple[float, float]:
    """A standing robot is pushed (1 deg/s of pitch rate at once): the furthest it rolls, counts, and the time until it is back within a tenth of that, s."""
    M = law.loop(d)
    n = d["A"].shape[0]
    x = np.zeros(M.shape[0])
    x[1] = 1.0
    x[n + d["delay"] + 1] = 1.0            # (the observer sees it at once: the gyro)
    place = np.zeros(ticks)
    for k in range(ticks):
        x = M @ x
        place[k] = x[4]
    far = float(np.max(np.abs(place)))
    late = np.nonzero(np.abs(place) > 0.1 * far)[0]
    return far, float((late[-1] + 1) * DT) if len(late) else 0.0


def noise(d: dict, x: dict | None = None) -> tuple[float, float]:
    """What the sensors' own noise (law.NOISE: angle, rate, count) does to the command of a standing robot: its size and its change from tick to tick, PWM (one standard deviation)."""
    c = limit.closed(d)
    M, S = c["M"], c["sensors"]
    V = np.diag([law.NOISE["angle"] ** 2, law.NOISE["rate"] ** 2, law.NOISE["count"] ** 2])
    W = S @ V @ S.T
    X = np.zeros_like(M)
    for _ in range(4000):                  # the place's pole is slow: the sum is taken far
        X = M @ X @ M.T + W
    n = d["A"].shape[0]
    row = (M - np.eye(M.shape[0]))[n]
    return float(np.sqrt(X[n, n])), float(np.sqrt(row @ X @ row + W[n, n]))


def robots(P: dict, count: int, seed: int = 1, off: float = 0.2) -> list:
    rng = np.random.default_rng(seed)
    out = [law.off_robot(P, rng, off) for _ in range(count)]
    for corner in range(16):
        Q = dict(P)
        for j, k in enumerate(("w2", "c", "kv", "tau")):
            Q[k] = P[k] * (1 + off if corner >> j & 1 else 1 - off)
        out.append(Q)
    return out


def score(P: dict, x: dict, count: int = 60, points: int = 500) -> dict:
    """Everything a law is judged by. count: robots 20 % off for each of the quick and the slow drive (plus the box's corners)."""
    d = design(P, x)
    out = {"peaks": {}, "unstable": 0, "worst_pole": 0.0, "robots": 0}
    for tau in DRIVES:
        for ahead in (False, True):
            da = against(d, P, tau, ahead)
            if law.spectral(limit.closed(da)["M"]) >= 1.0:
                out["peaks"][(tau, ahead)] = {k: (99.0, 0.0) for k in ("motor", "angle", "gyro", "encoder")}
                continue
            out["peaks"][(tau, ahead)] = limit.peak(da, points)
    for tau in (QUICK, SLOW):
        for Q in robots(dict(P, tau=tau), count):
            A, B = law.discrete(*law.part(Q, law.PITCH, [0]))
            r = law.spectral(law.loop({**d, "forward": {}}, A, B))
            out["robots"] += 1
            out["unstable"] += r >= 1.0
            out["worst_pole"] = max(out["worst_pole"], r)
    for name in ("encoder", "gyro", "motor", "angle"):
        out[name] = max(p[name][0] for p in out["peaks"].values())
    if out["encoder"] >= 99.0:              # a drive on which it does not stand at all
        out["rolls"] = out["back"] = out["command"] = out["jump"] = float("inf")
    else:
        pushes = [push(against(d, P, tau)) for tau in DRIVES]
        out["rolls"], out["back"] = max(p[0] for p in pushes), max(p[1] for p in pushes)
        sizes = [noise(against(d, P, tau)) for tau in (QUICK, SLOW)]
        out["command"], out["jump"] = max(s[0] for s in sizes), max(s[1] for s in sizes)
    out["K"] = d["K"][0]
    out["fits"] = bool(np.max(np.abs(d["M"])) < 3.9 and np.max(np.abs(d["Ao"])) < 3.9 and np.max(np.abs(d["K"])) < 2040.0)     # the firmware's fixed point holds it
    return out


def cost(s: dict, base: dict) -> float:
    """One number for the search. The belt's play is one count wide: whatever the robot does that can be seen, it does on the slow drive (80 to 148 ms), and there the
    peaks are held to their bounds. The quick drive (15 and 34 ms) is the drive of the last count only: there the law must stand for every robot, and its peaks may be larger."""
    over = lambda value, most: max(0.0, value / most - 1.0)     # noqa: E731
    if not np.isfinite(s["rolls"]):
        return 1e3 + s["unstable"]
    slow = {k: max(p[k][0] for (tau, _), p in s["peaks"].items() if tau >= 0.079) for k in ("encoder", "gyro", "motor", "angle")}
    quick = {k: max(p[k][0] for (tau, _), p in s["peaks"].items() if tau < 0.079) for k in ("encoder", "gyro", "motor", "angle")}
    return (slow["encoder"] + 0.3 * slow["gyro"] + 0.3 * slow["motor"] + 0.3 * slow["angle"] + 0.1 * (quick["encoder"] + quick["gyro"] + quick["motor"])
            + 0.2 * s["rolls"] / base["rolls"] + 0.2 * s["back"] / base["back"] + 0.3 * s["jump"] / base["jump"]
            + 20.0 * (over(s["rolls"], base["rolls"]) + over(s["back"], base["back"]) + over(s["jump"], base["jump"]) + over(slow["motor"], 2.0) + over(slow["gyro"], 2.5)
                      + over(slow["angle"], 2.0) + over(slow["encoder"], ENCODER_MOST - 0.1) + over(quick["encoder"], 3.0) + over(quick["gyro"], 4.0) + over(quick["motor"], 3.0))
            + 5.0 * s["unstable"] + 50.0 * max(0.0, s["worst_pole"] - 0.9995) + (1e3 if s["fits"] is False else 0.0))


KEYS = ("tau_k", "tau_o", "pitch", "pitch_rate", "speed", "place", "drive", "speed_jolt", "count", "rate")
# (the encoder stays trusted, count at most 1: an observer that believes its model of the drive more than the wheel stood 4 cm from its goal and crept on, simulated)
LOW = dict(tau_k=0.015, tau_o=0.015, pitch=0.15, pitch_rate=2.0, speed=1.5, place=60.0, drive=150.0, speed_jolt=8.0, count=0.2, rate=0.5)
HIGH = dict(tau_k=0.20, tau_o=0.20, pitch=3.0, pitch_rate=40.0, speed=30.0, place=1500.0, drive=3000.0, speed_jolt=150.0, count=1.0, rate=4.0)
_P, _BASE = None, None


def _cost_of(v) -> float:
    x = {k: float(np.exp(v[i])) for i, k in enumerate(KEYS)}
    try:
        c = cost(score(_P, x, count=30, points=250), _BASE)
        return c if np.isfinite(c) else 2e3
    except Exception:                      # a design that has no solution
        return 2e3


def _set(P, base):
    global _P, _BASE
    _P, _BASE = P, base


def search(P: dict, base: dict, rounds: int = 60, seed: int = 1, say=print) -> dict:
    """Many choices at random between LOW and HIGH, then the best ones changed a little, again and again, each round less (no gradient: the bounds make the cost full of corners)."""
    from multiprocessing import Pool
    rng = np.random.default_rng(seed)
    low, high = np.log([LOW[k] for k in KEYS]), np.log([HIGH[k] for k in KEYS])
    with Pool(initializer=_set, initargs=(P, base)) as pool:
        tried = list(rng.uniform(low, high, (384, len(KEYS))))
        tried.append(np.log([TODAY[k] or law.design_model(P)["tau"] for k in KEYS]))
        costs = pool.map(_cost_of, tried, chunksize=4)
        best = sorted(zip(costs, [tuple(v) for v in tried]))[:12]
        for r in range(rounds):
            width = 0.35 * (0.93 ** r)
            more = [np.clip(np.array(v) + rng.normal(0.0, width, len(KEYS)) * (rng.uniform(size=len(KEYS)) < 0.5), low, high) for _, v in best for _ in range(8)]
            costs = pool.map(_cost_of, more, chunksize=4)
            best = sorted(best + list(zip(costs, [tuple(v) for v in more])))[:12]
            if r % 5 == 4:
                say(f"   round {r + 1}: best {best[0][0]:.3f}")
    return {k: float(np.exp(best[0][1][i])) for i, k in enumerate(KEYS)}


def say(name: str, s: dict) -> str:
    worst = lambda which: max(((p[which][0], tau, ahead, p[which][1]) for (tau, ahead), p in s["peaks"].items()))     # noqa: E731
    e = worst("encoder")
    slow = {k: max(p[k][0] for (tau, _), p in s["peaks"].items() if tau >= 0.079) for k in ("encoder", "gyro", "motor", "angle")}
    return (f"{name}: on the slow drive encoder {slow['encoder']:.2f}, gyro {slow['gyro']:.2f}, motor {slow['motor']:.2f}, angle {slow['angle']:.2f}; over all drives encoder {s['encoder']:.2f} (drive of {1000 * e[1]:.0f} ms, {'driving' if e[2] else 'standing'}, at {e[3]:.1f} Hz), gyro {s['gyro']:.2f}, motor {s['motor']:.2f}, "
            f"angle {s['angle']:.2f}; unstable {s['unstable']} of {s['robots']} robots 20 % off (worst pole {s['worst_pole']:.4f}); a push of 1 deg/s rolls it {s['rolls']:.1f} counts, back after "
            f"{s['back']:.2f} s; the sensors' noise moves the command by {s['command']:.0f} PWM, {s['jump']:.0f} from tick to tick")


def report(count: int = 1000) -> dict:
    """The law that flies and set 8's, each on its own model, against the same drives."""
    P0, P8 = model.load(), flown()
    out = {"today": score(P0, TODAY, count, 3000), "today_on_flown": score(P8, TODAY, count, 3000), "set8": score(P8, SET8, count, 3000)}
    return out


def main() -> int:
    if "--search" in sys.argv:
        P = flown()
        base = score(P, TODAY, 30, 250)
        print(say("today, on flight 11's model", base), flush=True)
        rounds = int(sys.argv[sys.argv.index("--search") + 1]) if len(sys.argv) > sys.argv.index("--search") + 1 else 60
        x = search(P, base, rounds)
        print("found:", {k: float(f"{v:.4g}") for k, v in x.items()})
        print(say("found", score(P, x, 1000, 3000)))
        return 0
    r = report()
    print(say("The law of sets 5 and 7 (params.json)", r["today"]))
    print(say("The same choices on flight 11's model", r["today_on_flown"]))
    print(say("The law found here (flight 11's model; not in the chip of 3.7.0)", r["set8"]))
    print("Its feedback:", np.round(r["set8"]["K"], 3))
    return 0


if __name__ == "__main__":
    sys.exit(main())
