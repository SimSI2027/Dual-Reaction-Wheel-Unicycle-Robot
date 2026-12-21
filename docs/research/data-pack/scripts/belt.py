"""The slack of the drive belt and the delays of the drive, measured from the recordings.

    python belt.py          # results/belt.md, figures/fig7_belt.png (about a minute)
    python belt.py --fit    # also fits the drive with a slack belt: model/belt.json (about half an hour on 8 cores)

The drive encoder sits on the motor, in front of the belt. So when the motor turns round, the encoder already counts while
the belt is still loose, and the body feels nothing until the slack is used up. Three independent looks at that:

1. Reversals: at every turning point of the drive wheel, how many counts and how much time pass until the body is pushed.
2. Width: the body's angular acceleration is explained from the encoder alone, through a gap of W counts. Which W fits best?
3. Fit (--fit): motor, gap and body together, from the recorded commands alone, 0.15 s ahead, on runs not used for fitting.

Needs numpy, matplotlib and scipy.
"""

from __future__ import annotations

import json
import math
import multiprocessing
import sys

import numpy as np

import pack

T = pack.TICK
MODEL = pack.ROOT / "model"
W2 = 49.38937204604392           # 1/s2, how fast it falls front to back: kept from params.json
ON_BODY = 0.0465                 # share of the turn rate in the front-to-back gyro: it sits on a leaning body
HELD_OUT = pack.held_out()
TRAVEL = 14                      # counts on both sides of a turning point that counts as a reversal
WIDTHS = np.arange(0, 20.5, 1.0)


def load() -> dict[str, dict]:
    """Every run of 5 s or more, from 1 s after the start to 0.3 s before the stop. u: command, positive = forward."""
    out = {}
    for row in pack.index():
        r = pack.run(row["run"])
        end = pack.motors_on_until(r)
        if end >= 5:
            w = pack.window(r, 1.0, end - 0.3)
            out[row["run"]] = dict(u=-r["pwm_c"][w], v=r["drive"][w], pitch=r["pitch"][w], t=r["t"][w],
                                   rate=(r["gyro_pitch"][w] + ON_BODY * r["gyro_yaw"][w]) / pack.GYRO_PER_DEG_S)
    return out


def through_gap(v, width, coast=0.02, stretch=0.0075):
    """Encoder counts per tick -> speed of the wheel behind a belt with `width` counts of slack. In the gap the wheel slows
    down with the time constant `coast`; `stretch` smooths the hand-over."""
    gap = wheel = felt = 0.0
    out = np.zeros(len(v))
    slow, soft = np.exp(-T / coast), 1 - np.exp(-T / stretch)
    for i, x in enumerate(v):
        gap += x - wheel
        if abs(gap) > width / 2:
            rest = gap - np.sign(gap) * width / 2
            wheel += rest
            gap -= rest
        else:
            wheel *= slow
        felt += soft * (wheel - felt)
        out[i] = felt
    return out


# ---- 1. reversals ----

def turning_points(position, travel):
    """(tick, direction after it) of every turning point with at least `travel` counts before and after"""
    out, side, best, at = [], 0, position[0], 0
    low, high, at_low, at_high = position[0], position[0], 0, 0
    for k, p in enumerate(position):
        if side == 0:
            if p > high: high, at_high = p, k
            if p < low: low, at_low = p, k
            if p - low >= travel: side, best, at = 1, p, k
            elif high - p >= travel: side, best, at = -1, p, k
        elif side * (p - best) >= 0:
            best, at = p, k                       # the last tick at the extreme
        elif side * (best - p) >= travel:
            out.append((at, -side))
            side, best, at = -side, p, k
    return out


def reversals(runs) -> list[dict]:
    out = []
    for run_id, r in runs.items():
        position, rate = np.cumsum(r["v"]), r["rate"]
        gravity = W2 * (r["pitch"] - np.median(r["pitch"])) * T
        pushed = np.cumsum(np.r_[0, np.diff(rate)] - gravity)     # the rate the drive gave the body
        for k, side in turning_points(position, TRAVEL):
            if k < 40 or k + 60 >= len(position):
                continue
            counts, push = side * (position[k:k + 60] - position[k]), -side * (pushed[k:k + 60] - pushed[k])
            back = np.argmax(np.maximum.accumulate(counts) - counts > 2) or 60
            peak = int(np.argmax(push[:max(back, 30)]))
            if push[peak] < 5:                                    # deg/s: too weak to say when it began
                continue
            felt = peak
            while felt > 0 and push[felt] > 0.2 * push[peak]:
                felt -= 1
            u = side * r["u"][:k + 60]
            zero = k
            while zero > k - 40 and u[zero] > 0:
                zero -= 1
            out.append(dict(run=run_id, side=side, k=k, counts=counts, push=push, back=back, felt_counts=counts[felt],
                            to_encoder=(k + 1 - zero) * 5.0, encoder_to_body=(felt - 1) * 5.0, to_body=(k + felt - zero) * 5.0,
                            command=side * r["u"][k - 1], strongest=u[zero:k + felt + 1].max(), peak=push[peak]))
    return out


def rate_by_counts(events, most=20):
    """median rate given to the body when the encoder has gone 0, 1, 2 ... counts past the turning point"""
    rows = []
    for e in events:
        row = np.full(most + 1, np.nan)
        for c in range(most + 1):
            i = int(np.argmax(e["counts"][:e["back"]] >= c))
            if e["counts"][i] >= c:
                row[c] = e["push"][i]
        rows.append(row)
    return np.array(rows)


# ---- 2. width ----

def normal_equations(r, width, coast, stretch, ahead=6):
    """Change of the body's rate over `ahead` ticks, from lean, wheel speed and its change; W2 known, balance free."""
    felt = through_gap(r["v"], width, coast, stretch)
    n = len(felt) - ahead
    total = lambda x: (np.r_[0, np.cumsum(x)][ahead:ahead + n] - np.r_[0, np.cumsum(x)][:n]) * T
    y = r["rate"][ahead:] - r["rate"][:n] - W2 * total(r["pitch"])
    X = np.c_[np.ones(n), felt[ahead:] - felt[:n], total(felt)]
    X, y = X - X.mean(0), y - y.mean()                            # each run its own balance point
    return X.T @ X, X.T @ y, y @ y


def explained(parts) -> float:
    A, b, yy = (sum(p[i] for p in parts) for i in range(3))
    keep = [1, 2]
    return float(b[keep] @ np.linalg.solve(A[np.ix_(keep, keep)], b[keep]) / yy)


def width_scan(runs):
    """share of the variance explained: pooled and per run, for every width; coast and stretch the best for each"""
    shapes = [(c, s) for c in (0.012, 0.02, 0.035, 0.07, 0.15) for s in (0.005, 0.0075, 0.011)]
    parts = {(i, w, s): normal_equations(r, w, *s) for i, r in runs.items() for w in WIDTHS for s in shapes}
    score = lambda ids: np.array([max(explained([parts[i, w, s] for i in ids]) for s in shapes) for w in WIDTHS])
    ids = list(runs)
    rng = np.random.default_rng(1)
    again = [WIDTHS[np.argmax(score(list(rng.choice(ids, len(ids)))))] for _ in range(200)]
    return score(ids), {i: score([i]) for i in ids}, again


# ---- 3. motor, gap and body from the commands alone ----

NAMES = ("kv", "tau", "us", "uc", "vs", "lag", "ta", "slack", "coast", "stretch", "c", "cv", "free")
START = dict(kv=.011, tau=.055, us=360., uc=180., vs=3.5, lag=2., ta=.0035, slack=9., coast=.015, stretch=.005, c=-6.5, cv=-5., free=.55)
STEP = dict(kv=.002, tau=.012, us=50., uc=50., vs=1., lag=.8, ta=.003, slack=3., coast=.008, stretch=.003, c=1., cv=5., free=.25)
LEAST = dict(kv=.002, tau=.005, us=50., uc=0., vs=.05, lag=0., ta=0., slack=0., coast=.004, stretch=0., c=-15., cv=-60., free=.2)
MOST = dict(kv=.03, tau=.12, us=900., uc=600., vs=12., lag=8., ta=.03, slack=25., coast=.5, stretch=.03, c=-2., cv=20., free=5.)
BEFORE, AHEAD = 80, 30           # ticks: to find out where the belt is, and to predict


def windows(runs):
    out = []
    for r in runs.values():
        A, b, _ = normal_equations(r, 9, .015, .005)
        gain = np.linalg.solve(A[1:, 1:], b[1:])                  # balance point: what is left of the mean
        felt = through_gap(r["v"], 9, .015, .005)
        acc = np.r_[0, np.diff(r["rate"])] / T - gain[0] * np.r_[0, np.diff(felt)] / T - gain[1] * felt
        balance = np.mean(r["pitch"] - acc / W2)
        for k in range(BEFORE, len(felt) - AHEAD, AHEAD):
            s = slice(k - BEFORE, k + AHEAD)
            out.append((r["u"][s], r["v"][s], r["rate"][s], r["pitch"][s] - balance))
    return [np.array(x) for x in zip(*out)]


def predict(p, data, sub=2):
    """counts travelled and body rate over the next AHEAD ticks; the equations of dyn.belt_step. With p['sway'] = (Hz, damping ratio) the body
    feels the motor's speed through the springy drive train (dyn.sway), with p['tyre'] what the tyre resists (dyn.tyre): drive_sway.py's and tyre.py's
    numbers, not fitted here."""
    U, V, R, TH = data
    n, h = len(U), T / sub
    springy = "sway" in p
    if springy:
        w, z = 2 * math.pi * p["sway"][0], p["sway"][1]
        wd = w * math.sqrt(max(1 - z * z, 1e-9))
        e, co, si = math.exp(-z * w * h), math.cos(wd * h), math.sin(wd * h)
        vr, ar = np.zeros(n), np.zeros(n)
    most, reach, fades = (*p.get("tyre", (0.0, 1.0)), 0.0)[:3]   # the third (S25): the speed, counts a tick, at which half of it is left (dyn.tyre)
    rolled = np.zeros(n)
    whole, part = int(p["lag"]), p["lag"] - int(p["lag"])
    torque, gap, wheel, felt, gone = (np.zeros(n) for _ in range(5))
    v = V[:, BEFORE - 3:BEFORE].mean(1)
    share = lambda tc: 1 - np.exp(-h / tc) if tc > 1e-4 else 1.0
    counts, rates = np.zeros((n, AHEAD)), np.zeros((n, AHEAD))
    for k in range(BEFORE + AHEAD):
        now, before = U[:, max(0, k - 1 - whole)], U[:, max(0, k - 2 - whole)]
        u = now * (1 - part) + before * part
        if k == BEFORE:
            rate, lean = R[:, k - 1].copy(), TH[:, k - 1].copy()
        for _ in range(sub):
            torque = torque + (u - torque) * share(p["ta"])
            if k < BEFORE:
                x = V[:, k]
            else:
                loose = np.abs(gap) < p["slack"] / 2 - 1e-9
                friction = p["uc"] + max(p["us"] - p["uc"], 0) * np.exp(-(v / p["vs"]) ** 2)
                slow, weak = np.abs(v) < .06, np.abs(torque) < p["us"]
                goal = p["kv"] * (torque - np.where(slow, np.sign(torque), np.sign(v)) * friction)
                new = goal + (v - goal) * np.exp(-h / (p["tau"] * np.where(loose, p["free"], 1.0)))
                new = np.where(weak & (slow | (new * v < 0)), 0.0, new)
                v = x = new
                gone = gone + v / sub
            if most:
                rolled = np.sign(x) * reach + (rolled - np.sign(x) * reach) * np.exp(-np.abs(x) / sub / reach)
            wheel = wheel * np.exp(-h / p["coast"])
            gap = gap + (x - wheel) / sub
            rest = np.where(np.abs(gap) > p["slack"] / 2, gap - np.sign(gap) * p["slack"] / 2, 0.0)
            wheel, gap = wheel + rest * sub, gap - rest
            new = felt + (wheel - felt) * share(p["stretch"])
            if springy:
                d, dd = vr - x, ar
                swayed, ar = x + e * (d * co + (dd + z * w * d) / wd * si), e * (dd * co - (w * w * d + z * w * dd) / wd * si)
            if k >= BEFORE:
                rate = rate + (W2 * lean + p["cv"] * new - most * rolled / reach / (1 + (x / fades) ** 2 if fades else 1)) * h + p["c"] * ((swayed - vr) if springy else (new - felt))
                lean = lean + rate * h
            felt = new
            if springy:
                vr = swayed
        if k >= BEFORE:
            counts[:, k - BEFORE], rates[:, k - BEFORE] = gone, rate
    return counts, rates


def misfit(p, data) -> tuple[float, float, float]:
    counts, rates = predict(p, data)
    e, f = (counts - np.cumsum(data[1][:, BEFORE:], 1)) ** 2, (rates - data[2][:, BEFORE:]) ** 2
    return (float(np.mean(np.clip(e, 0, 400)) + np.mean(np.clip(f, 0, 900))) / 25, float(np.sqrt(e.mean(0)[-1])),
            float(np.sqrt(f.mean(0)[-1])))


def fit(job):
    """Nelder-Mead from a start; fixed: names that stay as they are"""
    from scipy.optimize import minimize
    ids, fixed, seed = job
    runs = load()
    data = windows({i: runs[i] for i in ids})
    names = [n for n in NAMES if n not in fixed]
    start = {**START, **fixed}

    def params(q):
        return {**start, **{n: start[n] + STEP[n] * x for n, x in zip(names, q)}}

    def cost(q):
        p = params(q)
        if any(not LEAST[n] <= p[n] <= MOST[n] for n in names):
            return 1e4
        return misfit(p, data)[0]

    q = np.random.default_rng(seed).normal(0, .3, len(names)) if seed else np.zeros(len(names))
    for _ in range(3):
        corners = np.vstack([q, q + .6 * np.eye(len(q))])
        q = minimize(cost, q, method="Nelder-Mead", options=dict(maxiter=500, xatol=.01, fatol=1e-4, adaptive=True, initial_simplex=corners)).x
    return params(q), cost(q)


def fit_all(ids=None, draws=14, keep=None) -> dict:
    """the nominal fit, the same without a gap, and 14 fits to runs drawn at random (with repeats) for the spread. ids: only these runs.
    keep: numbers that are not fitted and go along as they are (the drive train's spring 'sway', the 'tyre')"""
    keep = dict(keep or {})
    ids = list(ids or load())
    train = [i for i in ids if i not in HELD_OUT]
    rng = np.random.default_rng(3)
    jobs = [(train, keep, 0), (train, dict(slack=0.0, coast=.02, free=1.0, **keep), 0)]
    jobs += [(list(rng.choice(train, len(train))), keep, k) for k in range(1, draws + 1)]
    with multiprocessing.Pool(maxtasksperchild=1) as pool:
        fits = pool.map(fit, jobs, chunksize=1)
    runs = load()
    held = windows({i: runs[i] for i in ids if i in HELD_OUT})
    rounded = lambda p: {**{n: float(f"{p[n]:.4g}") for n in NAMES}, **keep}
    return {"about": "The drive with a slack belt: equations in dyn.belt_step, fitted by scripts/belt.py --fit. Replaces the "
                     "drive part of params.json's pitch numbers; w2 and ng stay.",
            "nominal": rounded(fits[0][0]), "spread": [rounded(p) for p, _ in fits[2:]], "without_slack": rounded(fits[1][0]),
            "held_out": {"slack": misfit(fits[0][0], held), "without_slack": misfit(fits[1][0], held)}}


def step_response(fitted, side, command=1000.0) -> tuple[float, float]:
    """The fitted drive, standing, the belt tight on the side pushed to (side 1) or on the other (-1), gets this command.
    Returns ms until the motor has gone one count and until the body turns at 1 deg/s."""
    sys.path.insert(0, str(MODEL))
    import dyn
    p = {**fitted["nominal"], "w2": 0.0}
    st = dict(th=0.0, om=0.0, v=0.0, ua=0.0, gap=side * p["slack"] / 2, vm=0.0, vb=0.0)
    counts, first, pushed = 0.0, None, None
    for k in range(200):
        whole, part = int(p["lag"]), p["lag"] - int(p["lag"])
        u = command * ((k >= whole) * (1 - part) + (k >= whole + 1) * part)
        st = dyn.belt_step(p, st, u)
        counts += st["v"]
        first = first if first is not None or counts < 1 else (k + 1) * 5.0
        pushed = pushed if pushed is not None or abs(st["om"]) < 1 else (k + 1) * 5.0
    return first, pushed


# ---- report ----

def quartiles(x) -> str:
    q = np.percentile(x, [25, 50, 75])
    return f"**{q[1]:.0f}** | {q[0]:.0f} to {q[2]:.0f}"


def report(runs, events, scan, fitted) -> str:
    pooled, single, again = scan
    best = {i: WIDTHS[np.argmax(s)] for i, s in single.items()}
    gain = {i: s.max() - s[0] for i, s in single.items()}
    low, high = np.percentile(again, [5, 95])
    curve = np.nanmedian(rate_by_counts(events), 0)
    seconds = sum(len(r["v"]) for r in runs.values()) * T
    lines = [
        "# The slack of the drive belt", "",
        f"Made by `scripts/belt.py` from the {len(runs)} runs of 5 s or more ({seconds:.0f} s). Counts are those of the drive encoder, which sits on",
        "the motor, in front of the belt. [Figure 7](../figures/fig7_belt.png).", "",
        f"## 1. At {len(events)} reversals", "",
        f"Every turning point of the motor with at least {TRAVEL} counts before and after it.", "",
        "| From | to | Median | Middle half |", "|---|---|---|---|",
        f"| the motor turning round | the body being pushed, counts | {quartiles([e['felt_counts'] for e in events])} |",
        f"| the command changing sign | the first count the other way, ms | {quartiles([e['to_encoder'] for e in events])} |",
        f"| the first count the other way | the body being pushed, ms | {quartiles([e['encoder_to_body'] for e in events])} |",
        f"| the command changing sign | the body being pushed, ms | {quartiles([e['to_body'] for e in events])} |",
        f"| strongest command | before the body is pushed, PWM | {quartiles([e['strongest'] for e in events])} |", "",
        "\"Pushed\" = a fifth of the push has arrived. The first 5 to 10 ms of that are the gyro's own filter and the belt's stretch.",
        f"Forward and back alike: median {np.median([e['felt_counts'] for e in events if e['side'] > 0]):.0f} and "
        f"{np.median([e['felt_counts'] for e in events if e['side'] < 0]):.0f} counts.", "",
        "| Counts since the turning point | " + " | ".join(str(c) for c in range(0, 17, 2)) + " |", "|---" * 10 + "|",
        "| Rate given to the body, °/s, median | " + " | ".join(f"{curve[c]:.1f}" for c in range(0, 17, 2)) + " |", "",
        "## 2. The width that explains the body's motion best", "",
        f"**{WIDTHS[np.argmax(pooled)]:.0f} counts** over all runs; runs drawn again at random: {low:.0f} to {high:.0f} (90 %). It explains {100 * pooled.max():.0f} % of the body's",
        f"acceleration, no slack {100 * pooled[0]:.0f} %. A slack is better than none in {sum(g > 0.002 for g in gain.values())} of {len(gain)} runs.", "",
        "| Run | Best width | Explained | without slack |", "|---|---|---|---|"]
    lines += [f"| {i} | {best[i]:.0f} | {100 * s.max():.0f} % | {100 * s[0]:.0f} % |" for i, s in single.items()]
    if fitted:
        n, spread, h = fitted["nominal"], fitted["spread"], fitted["held_out"]
        span = lambda k, f=1.0, d=1: f"{n[k] * f:.{d}f} | {min(s[k] for s in spread) * f:.{d}f} to {max(s[k] for s in spread) * f:.{d}f}"
        lines += ["", "## 3. Motor, gap and body from the recorded commands alone", "",
                  f"Fitted on {len(set(runs) - set(HELD_OUT))} runs (`model/belt.json`); the spread comes from 14 fits to runs drawn again at random.", "",
                  "| | Fit | Spread |", "|---|---|---|",
                  f"| slack, counts | {span('slack')} |", f"| pure dead time, ms | {span('lag', 5.0)} |",
                  f"| motor's own lag, belt tight, ms | {span('tau', 1000., 0)} |",
                  f"| the same while the belt is loose, share of it | {span('free', 1, 2)} |",
                  f"| command that starts the motor, PWM | {span('us', 1, 0)} |",
                  f"| counts per tick for 1000 PWM more | {span('kv', 1000.)} |",
                  f"| body's rate per count per tick of wheel speed, °/s | {span('c')} |", "",
                  f"Predicting 0.15 s of the four runs never used: error {h['slack'][1]:.1f} counts and {h['slack'][2]:.1f} °/s with slack, "
                  f"{h['without_slack'][1]:.1f} counts and {h['without_slack'][2]:.1f} °/s", "for the best model without.", "",
                  "**Big steps of the command** cannot be timed one by one in these recordings: the old program changed its command because the",
                  "body had just been hit, so cause and effect lie on top of each other. The fitted drive answers the question instead. From",
                  "standing, a step to 1000 PWM:", "",
                  "| Belt | motor has gone 1 count after | body turns at 1 °/s after |", "|---|---|---|"]
        for side, name in ((1, "tight on the side pushed to"), (-1, "tight on the other side (a reversal)")):
            a, b = step_response(fitted, side)
            lines.append(f"| {name} | {a:.0f} ms | {b:.0f} ms |")
    lines += ["", "## How sure", "",
              "- **That there is slack: very.** Three methods, two programs, two days. The third was not told that a motor spins up faster with a",
              "  loose belt, and found it.",
              "- **How much: 8 to 10 counts over all runs, high; 6 to 14 for a single run, medium.** The counts at reversals are fewer because the",
              "  wheel rolls on while the motor already slows down: part of the gap is used up before the motor turns round.",
              "- **Dead time 10 ms: medium.** 0 to 15 ms with a motor lag to match fit nearly as well; the sum of both, about 70 ms, is sure.",
              "- **In degrees or millimetres: unknown.** The counts per turn of the wheel have never been measured (open point O5).",
              "- A tooth that slips, a stretching belt and play in the gearbox look the same from here.",
              "- The belt was as it was on 2026-12-13 and 14. Tightening it changes the width, not the method: run this script on new recordings.", ""]
    return "\n".join(lines)


def figure(runs, events, scan) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    pooled, single, _ = scan
    fig = plt.figure(figsize=(11, 7.2), constrained_layout=True)
    grid = fig.add_gridspec(3, 2, width_ratios=[1.25, 1])
    r = runs["2026-12-14-s4-03"]
    w = slice(*np.searchsorted(r["t"], [5.36, 5.66]))
    t = (r["t"][w] - r["t"][w][0]) * 1000
    turn = int(np.argmax(np.cumsum(r["v"][w]) == np.cumsum(r["v"][w])[:40].min()))
    position = np.cumsum(r["v"][w]) - np.cumsum(r["v"][w])[:40].min()
    first = int(np.flatnonzero((position > 0) & (np.arange(len(t)) > turn))[0])
    felt = first + int(np.argmin(np.diff(r["rate"][w][first:first + 12]) > -4))
    for row, (y, label) in enumerate(((r["u"][w], "command, PWM"), (position, "motor, counts"), (r["rate"][w], "body, °/s"))):
        ax = fig.add_subplot(grid[row, 0])
        ax.axvspan(t[first], t[felt], color="#eda100", alpha=.25, lw=0)
        ax.axhline(0, color="#c3c2b7", lw=.8)
        ax.plot(t, y, color="#2a78d6", lw=2)
        ax.set_ylabel(label)
        if row == 0:
            ax.set_title("One recorded reversal (s4-03): the motor turns, the body feels nothing yet (shaded)", loc="left", fontsize=10)
    ax.set_xlabel("ms")
    ax = fig.add_subplot(grid[:2, 1])
    rows = rate_by_counts(events)
    c = np.arange(rows.shape[1])
    ax.fill_between(c, *np.nanpercentile(rows, [25, 75], 0), color="#2a78d6", alpha=.2, lw=0, label="middle half")
    ax.plot(c, np.nanmedian(rows, 0), color="#2a78d6", lw=2, label="median")
    ax.set_title(f"All {len(events)} reversals", loc="left", fontsize=10)
    ax.set_xlabel("counts since the motor turned round")
    ax.set_ylabel("rate given to the body, °/s")
    ax.legend(frameon=False)
    ax = fig.add_subplot(grid[2, 1])
    for s in single.values():
        ax.plot(WIDTHS, 100 * (s - s[0]), color="#c3c2b7", lw=.8)
    ax.plot(WIDTHS, 100 * (pooled - pooled[0]), color="#2a78d6", lw=2)
    ax.set_ylim(-6, 14)
    ax.set_title("Which slack explains the body's motion best?", loc="left", fontsize=10)
    ax.set_xlabel("slack assumed, counts (grey: single runs)")
    ax.set_ylabel("better than none, %")
    for ax in fig.axes:
        ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(pack.ROOT / "figures" / "fig7_belt.png", dpi=110, metadata={"Software": None})


def main() -> None:
    path = MODEL / "belt.json"
    if "--fit" in sys.argv:
        path.write_text(json.dumps(fit_all(), indent=1) + "\n", encoding="utf-8", newline="\n")
    fitted = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    runs = load()
    events, scan = reversals(runs), width_scan(runs)
    text = report(runs, events, scan, fitted)
    (pack.ROOT / "results" / "belt.md").write_text(text, encoding="utf-8", newline="\n")
    figure(runs, events, scan)
    print(text)


if __name__ == "__main__":
    main()
