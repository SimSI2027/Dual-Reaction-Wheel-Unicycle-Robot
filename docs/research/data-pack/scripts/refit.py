# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Fits the plant model again, to the runs that are in the pack now, and says whether that made it better.

    python refit.py --out <folder>            # params.json, belt.json and refit.md there; model/ is not touched
    python refit.py --out <folder> --quick    # the drive's spread scaled along instead of fitted 14 times (minutes instead of half an hour)
    python refit.py --since 2026-12-20-a      # only sessions from this one on: after a change of the robot (belt tightened, other tyre)
    python refit.py --check                   # only: how well does the model in model/ describe each session?

What is fitted, from the recorded motor commands alone:
  - both reaction wheels with their motors (fa, fb, lagf): speed over 0.5 s, motors on and off. How fast their drivers let a command rise
    (rise) is taken as it is: motors.py fits it, from recordings whose commands jump
  - the heading (kz, kyv and how the tyre's patch holds: tyre.py's 'patch' without its twist; an older model: cz, dz, czv): turn rate over 0.5 s
  - the drive with its belt (belt.json): as belt.py --fit, 0.15 s ahead
  - the balance point: where the robot stood
What is not, and why: how fast the body falls (w2r, w2) and what a reaction wheel's push does sideways (kr). A robot that stands does not show
them: the balance law hides them, and a fit to these runs gives 4 1/s2 instead of 68. They belong to the body and change only with it. The noise (sense)
and the older drive without a belt stay as well; the latter's fit needs the robot's old control law, which is not in this pack.

Judged on all runs that no fit has seen (pack.held_out) of the sessions in use, taken together, by one number (owner's decision, QUESTIONS.md Q59): the
score is the geometric mean of the five errors after the fit, each as a share of what it was before. 1 is no change, 0.5 is every error halved.
Below 1 - BAND the fit is "better", above 1 + BAND "worse", in between "the same". BAND is 7 %: a made-up robot recorded again and fitted again,
twelve times with other noise, scored 0.95 to 1.03 (mean 0.985, standard deviation 0.022); another robot 0.46 and 0.52 (F4-LOG, step 1). The rule before
it took each error by itself, with 3 %, and called those twelve fits "worse" five times and "better" twice.
Another folder than model/ is used by: UNICYCLE_MODEL=<folder>. Needs numpy and scipy.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import belt
import numpy as np
import pack

sys.path.insert(0, str(pack.ROOT / "model"))
import dyn  # noqa: E402
import plant  # noqa: E402

AHEAD, EVERY, BEFORE = 100, 50, 10      # ticks: predicted, between two windows, of commands before a window (the motors answer late)
WHEEL = ("fa", "fb")
HEADING = ("kz", "cz", "dz", "czv", "kyv")
PATCH, SETTLE = ("most", "reach", "counts", "viscous"), 100   # of dyn.patch(); ticks before a window that say how far it is twisted then
MEASURES = ("wheel A", "wheel B", "turn rate", "drive", "body rate")
UNITS = ("units after 0.5 s", "units after 0.5 s", "deg/s after 0.5 s", "counts after 0.15 s", "deg/s after 0.15 s")


# ---- windows of the recordings ----

def side_windows(ids) -> dict[str, np.ndarray]:
    """Stretches of 0.5 s with the motors on all the time, or off all the time (just after a run, the wheels still turning)."""
    out = {k: [] for k in ("ua", "ub", "a", "b", "rate", "v", "on", "rate_before", "v_before")}
    for run in ids:
        r = pack.run(run)
        whole = lambda x: x + 0.5 * np.sign(x)                    # the reading is cut towards 0: half a unit is missing on average
        on = np.flatnonzero(r["on"])
        starts = list(range(int(on[0]) + 20, int(on[-1]) - AHEAD, EVERY)) + list(range(int(on[-1]) + BEFORE + 1, len(r["t"]) - AHEAD, EVERY))
        for k in starts:
            state = r["on"][k:k + AHEAD]
            if not (state.all() or (not state.any() and abs(r["fly_a"][k]) + abs(r["fly_b"][k]) > 6)):
                continue
            s, c = slice(k, k + AHEAD + 1), slice(k - BEFORE, k + AHEAD)
            for name, x in (("ua", r["pwm_a"][c]), ("ub", r["pwm_b"][c]), ("a", whole(r["fly_a"][s])), ("b", whole(r["fly_b"][s])),
                            ("rate", r["gyro_yaw"][s] / pack.GYRO_PER_DEG_S), ("v", r["drive"][s]), ("on", bool(state.all())),
                            ("rate_before", r["gyro_yaw"][np.maximum(np.arange(k - SETTLE, k), 0)] / pack.GYRO_PER_DEG_S), ("v_before", r["drive"][np.maximum(np.arange(k - SETTLE, k), 0)])):
                out[name].append(x)
    return {k: np.array(v) for k, v in out.items()}


def turning(x) -> np.ndarray:
    """Ticks of each window before this wheel first came near a standstill. A reading of 0 is any speed between -1 and 1, and there friction and dead band
    decide which way it goes on: with the true numbers a window across 0 misses by 1.3 to 1.5 units, any other by 0.3."""
    return np.minimum.accumulate(np.abs(x), 1) >= 1.5


def late(U, lag, k):
    i, f = int(lag), lag - int(lag)
    return U[:, BEFORE + k - i] * (1 - f) + U[:, BEFORE + k - 1 - i] * f


def acted(U, rise):
    """The commands as the driver acts on them (dyn.driver): it lets them rise only so fast. Fitted by motors.py, not here."""
    if rise <= 0:
        return U
    out = np.empty_like(U)
    out[:, 0] = U[:, 0]
    for k in range(1, U.shape[1]):
        out[:, k] = dyn.driver(out[:, k - 1], U[:, k], rise)
    return out


def rises(side) -> tuple[float, float]:
    return tuple(side.get("rise", (0.0, 0.0)))


def wheel_path(p, lag, U, start, on, rise=0.0):
    s, out = start.copy(), np.zeros((len(start), AHEAD))
    U = acted(U, rise)
    for k in range(AHEAD):
        u = late(U, lag, k)
        for _ in range(2):
            s, _a = dyn.fly_step(p, s, u, on, pack.TICK / 2)
        out[:, k] = s
    return out


def rate_path(side, w):
    """Turn rate over the window: the model's own wheels, the recorded drive wheel."""
    lanes = len(w["on"])
    st = dict(sa=w["a"][:, 0].copy(), sb=w["b"][:, 0].copy(), r=np.zeros(lanes), wr=np.zeros(lanes), wy=w["rate"][:, 0].copy(), y=np.zeros(lanes))
    out = np.zeros((lanes, AHEAD))
    if "patch" in side:
        st["patch_z"] = np.zeros(lanes)
        for k in range(SETTLE):
            st["patch_z"] = dyn.patch(side, dict(wy=w["rate_before"][:, k], patch_z=st["patch_z"]), w["v_before"][:, k], pack.TICK, 1.0)[0]
    ua, ub = acted(w["ua"], rises(side)[0]), acted(w["ub"], rises(side)[1])
    for k in range(AHEAD):
        st = dyn.side_step(side, st, late(ua, side["lagf"], k), late(ub, side["lagf"], k), w["on"], v=w["v"][:, k])
        out[:, k] = st["wy"]
    return out


# ---- fits ----

def clipped(error, most, count=None) -> float:
    squares = np.minimum(error ** 2, most ** 2)
    return float(np.mean(squares if count is None else squares[count]))


def shrink(cost, start, rounds=3):
    """Nelder-Mead on factors of the start: every parameter keeps its sign and its order of magnitude (a third to three times). One that the
    recordings do not show stays near where it was: a change by the factor e must make the fit 10 % better."""
    from scipy.optimize import minimize
    start = np.array(start, float)
    inside = lambda q: cost(start * np.exp(q)) * (1 + 0.1 * (q @ q)) if np.all(np.abs(q) < 1.1) else 1e9
    q = np.zeros(len(start))
    for n in range(rounds):
        corners = np.vstack([q, q + (0.2, 0.1, 0.05)[n % 3] * np.eye(len(q))])
        q = minimize(inside, q, method="Nelder-Mead", options=dict(maxiter=600, xatol=.002, fatol=1e-5, adaptive=True, initial_simplex=corners)).x
    return start * np.exp(q)


def fit_side(side: dict, w: dict) -> dict:
    new, lags = dict(side), []
    for fixed in (False, True):                                   # first each wheel with a delay of its own, then both with their mean
        for name, u, s, rise in (("fa", "ua", "a", rises(side)[0]), ("fb", "ub", "b", rises(side)[1])):
            count = turning(w[s])
            m = count[:, 10]                                      # at least 10 ticks to compare
            U, X, on, count = w[u][m], w[s][m], w["on"][m], count[m][:, 10::10]

            def cost(q, U=U, X=X, on=on, count=count, rise=rise):
                lag = new["lagf"] if fixed else q[7]
                return 1e9 if lag > BEFORE - 2 else clipped(wheel_path(tuple(q[:7]), lag, U, X[:, 0], on, rise)[:, 9::10] - X[:, 10::10], 10, count)
            q = shrink(cost, [*new[name]] if fixed else [*new[name], new["lagf"]], 1 if fixed else 3)
            new[name] = tuple(float(x) for x in q[:7])
            lags += [] if fixed else [float(q[7])]
        new["lagf"] = float(np.mean(lags))
    count = turning(w["a"]) & turning(w["b"])
    m = w["on"] & count[:, 10]
    both, count = {k: x[m] for k, x in w.items()}, count[m][:, 10::10]
    if "patch" in side:
        names, put = ("kz", "kyv"), lambda q: {**new, "kz": float(q[0]), "kyv": float(q[1]), "patch": (*(float(x) for x in q[2:]), new["patch"][4])}
        start = [new["kz"], new["kyv"], *new["patch"][:4]]
    else:
        names, put = HEADING, lambda q: {**new, **{k: float(x) for k, x in zip(HEADING, q)}}
        start = [new[k] for k in names]
    return put(shrink(lambda q: clipped(rate_path(put(q), both)[:, 9::10] - both["rate"][:, 10::10], 40, count), start))


def stood_at(ids) -> tuple[float, float] | None:
    """The balance point: the median of where the robot stood, 1.5 s after the start to 0.5 s before the end of every run of 8 s or more."""
    at = []
    for run in ids:
        r = pack.run(run)
        end = pack.motors_on_until(r)
        if end >= 8:
            w = pack.window(r, 1.5, end - 0.5)
            at.append((r["roll"][w].mean(), r["pitch"][w].mean()))
    return None if not at else tuple(float(x) for x in np.median(at, axis=0))


# ---- judging ----

def errors(side: dict, drive: dict, ids) -> list[float]:
    """RMS errors of MEASURES over these runs, at the end of each window."""
    w = side_windows(ids)
    w = {k: x[w["on"]] for k, x in w.items()}
    out = []
    for n, u, s, rise in (("fa", "ua", "a", rises(side)[0]), ("fb", "ub", "b", rises(side)[1])):
        m = turning(w[s])[:, -1]
        out.append(np.sqrt(clipped(wheel_path(side[n], side["lagf"], w[u][m], w[s][m, 0], w["on"][m], rise)[:, -1] - w[s][m, -1], 30)) if m.any() else np.nan)
    both = {k: x[(turning(w["a"]) & turning(w["b"]))[:, -1]] for k, x in w.items()}
    out.append(np.sqrt(clipped(rate_path(side, both)[:, -1] - both["rate"][:, -1], 90)) if len(both["on"]) else np.nan)
    runs = belt.load()
    _, counts, rate = belt.misfit(drive, belt.windows({i: runs[i] for i in ids}))
    return [float(x) for x in (*out, counts, rate)]


BAND = 0.07


def score(old: list[float], new: list[float]) -> float:
    """One number for all MEASURES over all runs that judge: the geometric mean of new error / old error. A measure that these runs do not show is left out."""
    shares = [max(b, 1e-9) / a for a, b in zip(old, new) if np.isfinite(a) and np.isfinite(b) and a > 0]
    return float(np.exp(np.mean(np.log(shares)))) if shares else 1.0


def verdict(old: list[float], new: list[float]) -> str:
    """old, new: errors over all runs that judge."""
    s = score(old, new)
    return "better" if s < 1 - BAND else "worse" if s > 1 + BAND else "the same"


def as_floats(side: dict) -> dict:
    return {k: tuple(v) if isinstance(v, (list, tuple)) else float(v) for k, v in side.items()}


def long_runs() -> list[str]:
    return list(belt.load())                                      # 5 s and more: shorter ones are falls and held starts


def by_session(ids) -> dict[str, list[str]]:
    session = {m["run"]: m["session"] for m in pack.index()}
    out: dict[str, list[str]] = {}
    for i in ids:
        out.setdefault(session[i], []).append(i)
    return out


def row(name, values) -> str:
    return f"| {name} | " + " | ".join(f"{x:.2f}" for x in values) + " |"


HEAD = "| Runs | " + " | ".join(f"{m}, {u}" for m, u in zip(MEASURES, UNITS)) + " |\n|" + "---|" * (len(MEASURES) + 1)


def check() -> str:
    """The model as it is, on every session."""
    p = plant.load(belt=True)
    side, drive = as_floats(p["side"]), {k: p["pitch"][k] for k in (*belt.NAMES, "sway", "tyre") if k in p["pitch"]}
    lines = [row(f"{s} ({len(ids)})", errors(side, drive, ids)) for s, ids in by_session(long_runs()).items()]
    return "# How well the model describes each session\n\nRMS errors, smaller is better.\n\n" + HEAD + "\n" + "\n".join(lines) + "\n"


# ---- everything ----

def along(old: dict, new: dict, variant: dict) -> dict:
    """The spread's variant moved as the nominal moved: it keeps its distance from it, as a factor."""
    def moved(a, b, x):
        if isinstance(a, (list, tuple)):
            return [moved(*t) for t in zip(a, b, x)]
        return x * b / a if a else x
    return {k: moved(old[k], new[k], x) if k in new and k in old else x for k, x in variant.items()}


def refit(out: Path, since: str = "", quick: bool = False) -> str:
    sessions = list(dict.fromkeys(m["session"] for m in pack.index()))
    if since and since not in sessions:
        raise SystemExit(f"no session {since} in the pack")
    use = set(sessions[sessions.index(since):] if since else sessions)
    session = {m["run"]: m["session"] for m in pack.index()}
    ids = [i for i in long_runs() if session[i] in use]
    held = [i for i in ids if i in pack.held_out()]
    train = [i for i in ids if i not in held]
    if len(train) < 3 or not held:
        raise SystemExit(f"{len(train)} runs to fit and {len(held)} to judge by, of 5 s or more: too few (at least 3 and 1)")

    params = json.loads((plant.NUMBERS / "params.json").read_text(encoding="utf-8"))
    drive = json.loads((plant.NUMBERS / "belt.json").read_text(encoding="utf-8"))
    old_side, old_drive = as_floats(params["nominal"]["side"]), dict(drive["nominal"])
    side = fit_side(old_side, side_windows(train))
    keep = {k: old_drive[k] for k in ("sway", "tyre") if k in old_drive}   # the drive train's spring and the tyre: drive_sway.py's and tyre.py's, not fitted here
    if quick:
        best = min((belt.fit((train, keep, seed)) for seed in (0, 1)), key=lambda r: r[1])[0]
        nominal = {**{n: float(f"{best[n]:.4g}") for n in belt.NAMES}, **keep}
        drive = {**drive, "nominal": nominal, "spread": [along(old_drive, nominal, v) for v in drive["spread"]]}
    else:
        drive = belt.fit_all(ids, keep=keep)
    before, after = errors(old_side, old_drive, held), errors(side, drive["nominal"], held)
    params["spread"] = [{**v, "side": along(old_side, side, v["side"])} for v in params["spread"]]
    params["nominal"]["side"] = {k: list(v) if isinstance(v, tuple) else v for k, v in side.items()}
    at = stood_at(train)
    if at:
        was = params["nominal"]["place"]
        move = at[0] - was["roll_balance"], at[1] - was["pitch_balance"]
        for v in [params["nominal"], *params["spread"]]:
            v["place"]["roll_balance"] += move[0]
            v["place"]["pitch_balance"] += move[1]
    out.mkdir(parents=True, exist_ok=True)
    (out / "params.json").write_text(json.dumps(params, indent=1) + "\n", encoding="utf-8", newline="\n")
    (out / "belt.json").write_text(json.dumps(drive, indent=1) + "\n", encoding="utf-8", newline="\n")

    said, combined = verdict(before, after), score(before, after)
    lines = ["# The plant model, fitted again", "", f"Fitted on {len(train)} runs of {len(use)} sessions" + (f" (from {since} on)" if since else "") +
             f", judged on {len(held)} that no fit has seen. RMS errors, smaller is better.", "", HEAD, row("held out, model as it was", before), row("held out, fitted again", after)]
    for s, some in by_session(ids).items():
        if not s.startswith(pack.FIRST_SESSIONS):
            lines += [row(f"{s}, as it was", errors(old_side, old_drive, some)), row(f"{s}, fitted again", errors(side, drive["nominal"], some))]
    lines += ["", f"**Verdict: {said}.** Combined score {combined:.3f}: the geometric mean of the five errors on the held-out runs, each as a share of what it was "
              f"(1 = no change; below {1 - BAND:.2f} better, above {1 + BAND:.2f} worse).", "", "| Number | was | is |", "|---|---|---|"]
    for k in (*WHEEL, "lagf", *(("kz", "kyv", "patch") if "patch" in side else HEADING)):
        show = lambda x: ", ".join(f"{y:.4g}" for y in x) if isinstance(x, tuple) else f"{x:.4g}"
        lines.append(f"| side.{k} | {show(old_side[k])} | {show(side[k])} |")
    lines += [f"| belt.{k} | {old_drive[k]:.4g} | {drive['nominal'][k]:.4g} |" for k in belt.NAMES]
    if at:
        lines.append(f"| balance point, roll and pitch | {was['roll_balance'] - move[0]:.2f}, {was['pitch_balance'] - move[1]:.2f} | {at[0]:.2f}, {at[1]:.2f} |")
    lines += ["", "Not fitted: side.w2r, side.kr, pitch.w2, the drive train's spring (belt.sway, by drive_sway.py), the tyre (belt.tyre) and what twists the patch (patch, last number; both by tyre.py), the noise, the older drive (see refit.py).", ""]
    text = "\n".join(lines)
    (out / "refit.md").write_text(text, encoding="utf-8", newline="\n")
    (out / "refit.json").write_text(json.dumps({"verdict": said, "score": round(combined, 4), "held_out": {"was": before, "is": after}, "fitted_on": train, "judged_on": held}, indent=1) + "\n",
                                    encoding="utf-8", newline="\n")
    return text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, help="folder for the new numbers")
    ap.add_argument("--since", default="", help="the first session to use")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if not args.check and not args.out:
        ap.error("--out or --check")
    if args.out and args.out.resolve() == (pack.ROOT / "model").resolve():
        ap.error("not over the model in use: judge it first")
    print(check() if args.check else refit(args.out, args.since, args.quick))
    return 0


if __name__ == "__main__":
    sys.exit(main())
