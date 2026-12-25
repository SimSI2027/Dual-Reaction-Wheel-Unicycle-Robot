# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The model fitted to flights 1 and 2 (2026-12-24: data pack, incoming/2026-12-24-a to -k), one run held out. No robot.

    python firmware/scripts/fit_flights.py              # the tyre from the flights, then the flown runs against the model before and after (about 3 minutes)
    python firmware/scripts/fit_flights.py --write      # and docs/research/data-pack/results/flights-1-2-fit.md, docs/firmware/figures/flights-1-2-fit.json
    python firmware/scripts/fit_flights.py --only tyre  # the first part alone (about a minute); --only page: the page again from the figures as written
    python firmware/scripts/fit_flights.py --wander 0 20 40 60     # the second part with other sizes of the twist that wanders

Two parts, and the second is the one that counts.

1. THE TYRE, from what the robot recorded, with no firmware in the loop. The heading is foretold 2 s ahead from the reaction wheels' speeds and the drive
   wheel's alone (the momentum the wheels take, the body gets, less what the floor holds: dyn.patch), in every stretch of every run: the fast data of the
   whole runs (25 or 50 a second) and the black boxes' turns and drives (200 a second). Seven numbers are fitted, and one steady twist for each run:
       kz       deg/s2 the body gets for a unit/s2 of A + B
       rocks    drive counts within which a wheel that only rocks to and fro keeps its patch (dyn.patch's patch_rocks, new with this fit)
       most     deg/s2 the tyre's patch holds before it slides          reach    deg it twists before it does
       counts   drive counts of rolling within which it lets go         viscous  1/s
       kyv      deg/s2 a rolling wheel twists the body by (for a count a tick, up to motion.TWIST_MOST)
   Least squares on the heading after 0.3, 0.75, 1.5 and 2 s, each kind of moment (standing, winding, turning, driving) weighing the same, from four
   starts. The run held out (HELD_OUT) is never seen by the fit and is foretold with no twist of its own.
2. FLOWN AGAINST MODEL, with the firmware that flew (2.4.0's own code, versions.py) on motion.py's flight robots as they were before the fit and as they
   are with it, playing flight 2's first pattern as the app does. The same figures, by the same code, of the flown runs: the two that were fitted and
   the one held out. One more number is set here, and it is the only one set by a simulated statistic: the size of a twist that wanders (deg/s2,
   motion.WANDER), for what moves a standing robot's heading and is in no wheel's speed. It is chosen from WANDERS so that the simulated robots' heading
   moves as the fitted runs' did, in 2 s of standing and in the long drives of flight 2's run 2 (each as a share of what was flown; the two weigh the same);
   of sizes that sixteen robots cannot tell apart, the smallest.

What is not fitted: a wall, a carpet, a start in the hands, and everything front to back and sideways (the drives were right before: part 2 shows them again).
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent), str(ROOT / "docs" / "research" / "data-pack" / "prep")]
import flight_report  # noqa: E402
import run_line  # noqa: E402

INCOMING = ROOT / "docs" / "research" / "data-pack" / "incoming"
OUT = ROOT / "docs" / "research" / "data-pack" / "results" / "flights-1-2-fit.md"
FIGURES = ROOT / "docs" / "firmware" / "figures" / "flights-1-2-fit.json"
DAY = "2026-12-24-"
HELD_OUT = ("k", 1)                 # flight 2, run 1, the third try: 112 s, all four turning laws, 24 turns of 24, a whole black box
SAME_PATTERN = (("h", 0), ("i", 0))  # the fitted runs that played the same pattern as the one held out
LONG_DRIVES = ("j", 0)
T = 0.005
BURN, AHEAD, STEP = 160, 400, 100   # ticks: the model follows the recording, then foretells; a new stretch every half second
BOX_BURN, BOX_AHEAD = 60, 240       # a black-box slot is 300 records
AT = (59, 149, 299, 399)            # 0.3, 0.75, 1.5 and 2 s
BOX_AT = (59, 149, 239)
KINDS = ("standing", "winding", "turning", "driving")
FREE = ("kz", "most", "viscous", "kyv", "reach", "counts", "rocks")
BEFORE = {"kz": 2.6, "most": 202.5, "viscous": 0.55, "kyv": 4.03, "reach": 1.98, "counts": 384.0, "rocks": 0.0}   # motion.py's flight robot until F10 (the middle one)
STARTS = ((2.6, 202.0, 0.55, 4.0, 1.98, 384.0, 5.0), (3.0, 350.0, 0.5, 4.0, 1.7, 30.0, 30.0), (2.7, 150.0, 2.0, 4.0, 4.0, 100.0, 10.0), (3.0, 600.0, 0.3, 4.0, 3.0, 15.0, 60.0))
LEAST, MOST, SCALE = (1.0, 10.0, 0.0, -15.0, 0.1, 3.0, 1.0), (4.5, 1500.0, 15.0, 15.0, 12.0, 5000.0, 300.0), (0.3, 50.0, 0.5, 2.0, 0.7, 60.0, 10.0)
CLIP = (4.0, 4.0, 25.0, 8.0)        # deg: an error counts up to here, by kind (a turn that is foretold a sweep late is one error, not thirty)
BEFORE_ROBOT = {"floor": 0.5, "reach": 0.6, "counts": 6.0, "viscous": 0.25, "kz": 2.6, "wander": 0.0, "rocks": 0.0}   # motion.flight_robot's constants until F10
WANDERS = (0.0, 10.0, 20.0, 30.0, 40.0)
NO_CLOSER = 0.25                    # sixteen robots do not tell two sizes apart that are closer than this: the smallest of them is taken
PATTERN, DRIVES_PATTERN = "Flight: turns and drives", "Flight: long drives"
VERSION = "2.4.0"
N = len(FREE)


# ---------------------------------------------------------------- the recordings

def recordings() -> dict[str, list[dict]]:
    return {d.name[len(DAY):]: run_line.read(d / "recording.jsonl.gz") for d in sorted(INCOMING.glob(DAY + "*"))}


def series(fd: list[dict]) -> dict:
    """The fast data of one run on the robot's own ticks: A + B, the drive wheel and the heading, drawn in straight lines between the frames."""
    tick, every = np.array([x["tick"] for x in fd]), fd[0]["every"]
    yaw = np.array([x["yaw"] for x in fd], float)
    yaw[1:] -= np.cumsum(np.round(np.diff(yaw) / 163.84) * 163.84)        # a frame's heading is counted modulo 163.84
    both, drive = np.array([x["fly_a"] + x["fly_b"] for x in fd], float), np.array([x["drive"] for x in fd], float)
    at = np.arange(tick[0], tick[-1] + 1)
    good = np.ones(len(at), bool)
    for i in np.flatnonzero(np.diff(tick) > 3 * every):                    # frames that did not arrive: nothing is foretold across them
        good[(at >= tick[i]) & (at <= tick[i + 1])] = False
    return {"s": np.interp(at, tick - every / 2, both), "v": np.interp(at, tick - every / 2, drive), "y": np.interp(at, tick, yaw), "good": good}  # a frame's wheels are the mean since the one before


def flown_runs(recs: dict[str, list[dict]]) -> list[dict]:
    out = []
    for name, lines in recs.items():
        runs = run_line.runs_of(lines)
        for k, (began, ended) in enumerate(runs):
            fd = [x for x in lines if x["k"] == "fd" and began <= x["t"] <= ended]
            if len(fd) < 200:
                continue
            slots = [s for s in flight_report.box_of(lines, ended, runs[k + 1][0] if k + 1 < len(runs) else 1e18) if s["whole"] and s["kind_name"] in ("turn", "drive") and len(s["rows"]) == 300]
            out.append({"run": (name, k), "seconds": ended - began, **series(fd),
                        "slots": [{"s": np.array([r["fly_a"] + r["fly_b"] for r in s["rows"]]), "v": np.array([float(r["drive"]) for r in s["rows"]]),
                                   "y": np.array([r["heading"] for r in s["rows"]])} for s in slots]})
    return out


def stretches(runs: list[dict]):
    """(what is foretold from: A + B's change, the turn rate, the drive wheel, the heading; which run each stretch is of), from the fast data and from the black boxes."""
    fast, box, at_fast, at_box = [], [], [], []
    for k, r in enumerate(runs):
        ds, wy = np.gradient(r["s"]) / T, np.gradient(r["y"]) / T
        for a in range(int(1.0 / T), len(r["s"]) - int(3.0 / T) - BURN - AHEAD, STEP):   # not the first second (hands) and not the last three (a wall, a hand, a fall)
            sl = slice(a, a + BURN + AHEAD)
            if r["good"][sl].all():
                fast.append((ds[sl], wy[sl], r["v"][sl], r["y"][sl] - r["y"][a + BURN]))
                at_fast.append(k)
        for s in r["slots"]:
            smooth = np.convolve(s["s"], np.ones(5) / 5, mode="same")         # an encoder reads whole counts: 0.05 units
            box.append((np.gradient(smooth) / T, np.gradient(s["y"]) / T, s["v"], s["y"] - s["y"][BOX_BURN]))
            at_box.append(k)
    pack = lambda parts: [np.array(x).T for x in zip(*parts)] if parts else None  # noqa: E731
    return pack(fast), np.array(at_fast, int), pack(box), np.array(at_box, int)


def kinds(W, burn: int) -> np.ndarray:
    """What each stretch is, by what happens in the part that is foretold: 0 standing, 1 winding (A + B changes by more than 25 units), 2 turning, 3 driving."""
    push, rate, v, y = W
    turned, wound, rolled, fastest = np.abs(y[-1] - y[burn]), np.abs(push[burn:].sum(0) * T), np.abs(v[burn:]).mean(0), np.abs(rate[burn:]).max(0)
    return np.where(rolled > 5, 3, np.where((turned > 20) | (fastest > 60), 2, np.where(wound > 25, 1, 0)))


# ---------------------------------------------------------------- part 1: the tyre

def foretold(p, twist, W, burn: int, ahead: int) -> np.ndarray:
    """dyn.side_step's heading with dyn.patch, for many stretches at once: deg from the end of the burn-in on, one row a tick."""
    import motion
    push, rate, v, _ = W
    kz, most, viscous, kyv, reach, counts, rocks = p
    h, z, wy, out, u = T / 2, np.zeros(push.shape[1]), rate[0], np.empty((ahead, push.shape[1])), np.zeros(push.shape[1])
    for k in range(burn + ahead):
        wy = rate[k] if k < burn else rate[burn - 8:burn].mean(0) if k == burn else wy       # the burn-in teaches how far the patch is twisted
        rolling = np.abs(v[k]) / T / counts
        if rocks > 0:                                                    # dyn.patch's patch_rocks: only a wheel that rolls on one way brings fresh rubber
            end = np.where(v[k] > 0, rocks, np.where(v[k] < 0, -rocks, u))
            u = end + (u - end) * np.exp(-np.abs(v[k]) / rocks)
            rolling = rolling * (u / rocks) ** 2
        for _ in range(2):
            drive = -kz * push[k] + kyv * np.clip(v[k], -motion.TWIST_MOST, motion.TWIST_MOST) + twist
            z = (z + wy * h) / (1 + (np.abs(wy) / reach + rolling) * h)
            if k >= burn:
                wy = (wy + h * (drive - most * z / reach)) / (1 + viscous * h)
        if k >= burn:
            out[k - burn] = wy
    return np.cumsum(out, 0) * T


def off(p, twist, W, burn: int, ahead: int) -> np.ndarray:
    return foretold(p, twist, W, burn, ahead) - W[3][burn:]


def fit_from(job):
    from scipy.optimize import least_squares

    start, fast, at_fast, box, at_box, n = job
    kind_fast, kind_box = kinds(fast, BURN), kinds(box, BOX_BURN) if box is not None else None
    weigh = lambda kind: np.array([1 / np.sqrt(max(1, (kind == k).sum())) for k in range(4)])[kind] * np.sqrt(len(kind) / 4)  # noqa: E731
    w_fast, clip_fast = weigh(kind_fast), np.array(CLIP)[kind_fast]
    w_box, clip_box = (weigh(kind_box) * np.sqrt(len(kind_box) / len(kind_fast)), np.array(CLIP)[kind_box]) if box is not None else (None, None)

    def cost(q):
        e = off(q[:N], q[N:][at_fast], fast, BURN, AHEAD)
        parts = [(np.clip(e[list(AT)], -clip_fast, clip_fast) * w_fast).ravel()]
        if box is not None:                                              # the black boxes are few and exact: together they weigh as much as their number says
            e = off(q[:N], q[N:][at_box], box, BOX_BURN, BOX_AHEAD)
            parts.append((np.clip(e[list(BOX_AT)], -clip_box, clip_box) * w_box).ravel())
        return np.concatenate(parts)
    found = least_squares(cost, np.r_[start, np.zeros(n)], x_scale=np.r_[SCALE, np.full(n, 5.0)], diff_step=0.03, max_nfev=40,
                          bounds=(np.r_[LEAST, np.full(n, -80.0)], np.r_[MOST, np.full(n, 80.0)]))
    return float(found.cost), found.x


def errors_by_kind(p, twist_fast, twist_box, fast, box) -> dict:
    """Root mean square (and middle) of the heading foretold 2 s ahead, deg, by kind; the black boxes' 1.2 s apart."""
    e, kind = off(p, twist_fast, fast, BURN, AHEAD)[AT[-1]], kinds(fast, BURN)
    moved = fast[3][-1] - fast[3][BURN]
    out = {KINDS[k]: {"n": int((kind == k).sum()), "rms": float(np.sqrt((e[kind == k] ** 2).mean())) if (kind == k).any() else None,
                      "middle": float(np.median(np.abs(e[kind == k]))) if (kind == k).any() else None,
                      "moved": float(np.sqrt((moved[kind == k] ** 2).mean())) if (kind == k).any() else None} for k in range(4)}
    if box is not None:
        e, kind = off(p, twist_box, box, BOX_BURN, BOX_AHEAD)[BOX_AT[-1]], kinds(box, BOX_BURN)
        for k, name in ((2, "box turns"), (3, "box drives")):
            if (kind == k).any():
                out[name] = {"n": int((kind == k).sum()), "rms": float(np.sqrt((e[kind == k] ** 2).mean())), "middle": float(np.median(np.abs(e[kind == k]))),
                             "moved": float(np.sqrt(((box[3][-1] - box[3][BOX_BURN])[kind == k] ** 2).mean()))}
    return out


def tyre(runs: list[dict]) -> dict:
    fitted, held = [r for r in runs if r["run"] != HELD_OUT], [r for r in runs if r["run"] == HELD_OUT]
    fast, at_fast, box, at_box = stretches(fitted)
    h_fast, _, h_box, _ = stretches(held)
    with multiprocessing.Pool(len(STARTS)) as pool:
        found = pool.map(fit_from, [(start, fast, at_fast, box, at_box, len(fitted)) for start in STARTS], 1)
    _, x = min(found, key=lambda f: f[0])
    p, twist = x[:N], x[N:]
    before = [BEFORE[k] for k in FREE]
    return {"fitted": dict(zip(FREE, (float(v) for v in p))), "before": dict(BEFORE), "starts": [{"cost": c, **dict(zip(FREE, (float(v) for v in q[:N])))} for c, q in found],
            "twist": {f"{r['run'][0]}-{r['run'][1]}": float(t) for r, t in zip(fitted, twist)}, "stretches": {"fitted": int(fast[0].shape[1]), "held out": int(h_fast[0].shape[1]),
                                                                                                           "box, fitted": 0 if box is None else int(box[0].shape[1]), "box, held out": 0 if h_box is None else int(h_box[0].shape[1])},
            "errors": {"before": {"fitted runs": errors_by_kind(before, 0.0, 0.0, fast, box), "held out": errors_by_kind(before, 0.0, 0.0, h_fast, h_box)},
                       "after": {"fitted runs": errors_by_kind(p, twist[at_fast], twist[at_box] if box is not None else 0.0, fast, box), "held out": errors_by_kind(p, 0.0, 0.0, h_fast, h_box)},
                       "after, no twist of its own": {"fitted runs": errors_by_kind(p, 0.0, 0.0, fast, box)}}}


# ---------------------------------------------------------------- part 2: flown against model

def in_two_seconds(r: dict, last: float = 3.0) -> dict:
    """How far the heading moves in 2 s, in every stretch of a run that is standing or winding: deg, and for winding the units of A + B wound."""
    out = {"standing": [], "winding": [], "wound": [], "rocks": []}
    n = int(2.0 / T)
    wy = np.gradient(r["y"]) / T
    for a in range(int(1.0 / T), len(r["s"]) - int(last / T) - n, STEP):
        sl = slice(a, a + n)
        if not r["good"][sl].all() or np.abs(r["v"][sl]).mean() > 5 or abs(r["y"][a + n] - r["y"][a]) > 20 or np.abs(wy[sl]).max() > 60:
            continue
        wound = abs(r["s"][a + n] - r["s"][a])
        out["winding" if wound > 25 else "standing"].append(float(abs(r["y"][a + n] - r["y"][a])))
        if wound > 25:
            out["wound"].append(float(wound))
        out["rocks"].append(float(np.sqrt(np.mean(r["v"][sl] ** 2))))
    return out


def first_seconds(fd: list[dict]) -> float | None:
    """How far the heading is, 6 s after the motors came on, from where it was after 0.6 s: deg. The hands let go somewhere in between (0.5 to 2.6 s on flight 2)."""
    t0 = fd[0]["tick"]
    early, late = (next((x["yaw"] for x in fd if (x["tick"] - t0) * T >= s), None) for s in (0.6, 6.0))
    return None if early is None or late is None else abs(late - early)


def figures_of(moves: list[dict], two: dict, extra: dict) -> dict:
    out: dict = {"turns": {}, "drives": {}}
    for law in range(4):
        every = [m for m in moves if m["kind"] == "turn" and m["laws"][0] == law]
        quarter = [m for m in every if abs(m["deg"]) == 90]
        if quarter:
            took = [m["took"] for m in quarter if m["took"] is not None]
            out["turns"][law] = {"took": statistics.median(took) if took else None, "wrong_way": statistics.median([m["wrong_way"] for m in quarter]), "over": statistics.median([m["over"] for m in quarter]),
                                 "sweeps": statistics.mean([m["sweeps"] for m in quarter]), "arrived": sum(m["arrived"] for m in every), "asked": len(every), "wheel": max(m["wheel"] for m in every)}
        legs = [m for m in moves if m["kind"] == "drive" and m["laws"][1] == law and m["held"] >= 6.0]
        if legs:
            out["drives"][law] = {"m": statistics.median([m["m"] for m in legs]), "top": statistics.median([m["top"] for m in legs]), "heading": statistics.median([m["heading"] for m in legs]),
                                  "early": sum(m["ended"] == "wheels used up" for m in legs), "n": len(legs)}
    for key in ("standing", "winding", "wound", "rocks"):
        out[key] = {"n": len(two[key]), "middle": float(np.median(two[key])) if two[key] else None, "most": float(np.percentile(two[key], 90)) if two[key] else None}
    return {**out, **extra}


def flown_figures(recs: dict, which: tuple, turns_only: bool = True) -> dict:
    import silk
    moves, two, silks, seconds, first = [], {"standing": [], "winding": [], "wound": [], "rocks": []}, [], 0.0, []
    for name, k in which:
        lines = recs[name]
        began, ended = run_line.runs_of(lines)[k]
        if turns_only:                                                    # like for like: the part of the pattern before its first drive (walls ended the flown drives)
            ended = min([ended] + [x["t"] for x in lines if x["k"] == "tx" and began <= x["t"] <= ended and x.get("name") in ("forward", "back")])
            lines = [x for x in lines if x["t"] < began or x["k"] != "state"] + [{"k": "state", "t": began, "running": True}, {"k": "state", "t": ended, "running": False}]
            lines = sorted((x for x in lines if x["t"] <= ended), key=lambda x: x["t"])
        fd, fn = [x for x in lines if x["k"] == "fd" and began <= x["t"] <= ended], [x for x in lines if x["k"] == "fn"]
        moves += [m for m in (flight_report.measure(mv, fd, fn) for mv in flight_report.moves_of(lines, began, ended)) if m]
        for key, values in in_two_seconds(series(fd), last=0.5 if turns_only else 3.0).items():
            two[key] += values
        silks.append(next(r for r in silk.of_lines(name, lines) if abs(r["seconds"] - (ended - began)) < 0.01))
        seconds += ended - began
        first.append(first_seconds(fd))
    stood = silk.gather([{k: r[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")} for r in silks])
    return figures_of(moves, two, {"silk": stood, "runs": len(which), "seconds": seconds, "first": [x for x in first if x is not None]})


def simulated(task: tuple) -> dict:
    """One simulated robot plays a flight 2 pattern with the firmware that flew; what the app would have recorded of it, measured as a flown run is."""
    import monte_carlo
    import motion
    import room
    from monte_carlo import scenario

    number, late, constants, name = task
    turns_only = name == PATTERN
    p, extra = motion.flight_robot(number, **constants)
    actions = [{"at": motion.GO, "do": "start"}, {"at": motion.GO, "do": "hold", "value": False}, {"at": motion.GO + 1.0, "do": "pattern", "steps": motion.FLIGHT[name]}]
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": name, "duration_s": motion.GO + motion.RUN_MOST, "robot": {}, "actions": actions}, stop_after_run=1.0, params=p,
                        roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1], delay_ticks=late / 5, seed=number)
    state = rec.notes.get("pattern_state", {})
    how, _, at = state.get("ended", ("time", 0, len(rec.t) * T))
    lines, sent = motion.lines_of(rec), rec.notes.get("sent", [])
    runs = rec.runs()
    i0 = round(motion.GO / T)
    i1 = min(len(rec.t) - 1, round((runs[0][1] if runs and runs[0][1] is not None else len(rec.t) * T) / T))
    cut = min([at] + [t for t, what, _ in sent if what in ("forward", "back")]) if turns_only else at   # as the flown runs are cut: before the first drive
    if turns_only:
        i1, sent, lines = min(i1, round(cut / T)), [x for x in sent if x[0] < cut], [x for x in lines if x["t"] <= cut]
    fd, fn = [x for x in lines if x["k"] == "fd" and x["t"] >= motion.GO], [x for x in lines if x["k"] == "fn"]
    moves = [m for m in (flight_report.measure(mv, fd, fn) for mv in flight_report.moves_of(lines, motion.GO, cut)) if m]
    f = room.figures(rec, i0, i1, sent, [x for x in rec.told if x[0] <= cut])
    return {"how": how, "seconds": at - motion.GO, "moves": [{k: v for k, v in m.items() if k not in ("t", "until", "n")} for m in moves],
            "two": in_two_seconds(series(fd), last=0.5 if turns_only else 3.0), "silk": {k: f[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")}, "first": first_seconds(fd)}


def simulated_figures(rows: list[dict]) -> dict:
    import silk
    two = {key: [v for r in rows for v in r["two"][key]] for key in ("standing", "winding", "wound", "rocks")}
    return figures_of([m for r in rows for m in r["moves"]], two, {"silk": silk.gather([r["silk"] for r in rows]), "runs": len(rows), "whole": sum(r["how"] == "whole" for r in rows), "first": [r["first"] for r in rows if r["first"] is not None],
                                                                  "seconds": float(np.median([r["seconds"] for r in rows]))})


def against(recs: dict, robots: int, wanders: tuple) -> dict:
    import delay_budget
    import delay_proof
    import monte_carlo
    import motion
    import versions

    late = delay_budget.budget()["expected_us"] / 1000
    now = {"floor": motion.FLOOR, "reach": motion.REACH, "counts": motion.COUNTS, "viscous": motion.VISCOUS, "kz": motion.KZ, "rocks": motion.ROCKS}
    sets = {"before": BEFORE_ROBOT, **{f"wander {w:g}": {**now, "wander": w} for w in wanders}}
    tasks = [(delay_proof.FIRST + n, late, c, PATTERN) for c in sets.values() for n in range(robots)]
    drives = [(delay_proof.FIRST + n, late, c, DRIVES_PATTERN) for c in sets.values() for n in range(robots)]
    with multiprocessing.Pool(initializer=delay_proof.prepare, initargs=(str(versions.library(VERSION)), monte_carlo.SLACK)) as pool:
        rows = pool.map(simulated, tasks + drives, chunksize=1)
    every = [(name, k) for name, lines in recs.items() if name >= "h" for k in range(len(run_line.runs_of(lines)))]
    out = {"robots": robots, "flown": {"fitted": flown_figures(recs, SAME_PATTERN), "held out": flown_figures(recs, (HELD_OUT,)), "long drives": flown_figures(recs, (LONG_DRIVES,), turns_only=False)},
           "first": sorted(round(x, 1) for x in (first_seconds([x for x in recs[name] if x["k"] == "fd" and run_line.runs_of(recs[name])[k][0] <= x["t"] <= run_line.runs_of(recs[name])[k][1]]) for name, k in every) if x is not None),
           "model": {name: simulated_figures(rows[i * robots:(i + 1) * robots]) for i, name in enumerate(sets)},
           "long drives": {name: simulated_figures(rows[len(tasks) + i * robots:len(tasks) + (i + 1) * robots]) for i, name in enumerate(sets)}}
    stood, legs = out["flown"]["fitted"]["standing"]["middle"], out["flown"]["long drives"]["drives"]

    def apart(w: float) -> float:
        """How far the simulated robots' heading is from the fitted runs', standing and in the long drives: each as a share of what was flown, the two weighing the same."""
        drove = out["long drives"][f"wander {w:g}"]["drives"]
        return abs(out["model"][f"wander {w:g}"]["standing"]["middle"] - stood) / stood + float(np.mean([abs(drove[law]["heading"] - legs[law]["heading"]) / legs[law]["heading"] for law in legs if law in drove]))
    out["wander"] = {"wanted": stood, "tried": {f"{w:g}": {"standing": out["model"][f"wander {w:g}"]["standing"]["middle"], "drives": [out["long drives"][f"wander {w:g}"]["drives"].get(law, {}).get("heading") for law in (1, 2, 3)],
                                                           "whole": [out["model"][f"wander {w:g}"]["whole"], out["long drives"][f"wander {w:g}"]["whole"]], "apart": apart(w)} for w in wanders},
                     "chosen": min(w for w in wanders if apart(w) <= min(map(apart, wanders)) + NO_CLOSER), "motion.py": motion.WANDER}
    return out


# ---------------------------------------------------------------- the page

def num(x, digits: int = 1) -> str:
    return "-" if x is None else f"{x:.{digits}f}"


def page(t: dict | None, a: dict | None) -> str:
    import motion
    out = ["# The model fitted to flights 1 and 2", "",
           "*Written by `firmware/scripts/fit_flights.py --write`; do not edit.* Session F10. Flight 1 (2.3.0, the long hard floor) and flight 2 (2.4.0, the owner's room) of 2026-12-24:",
           f"14 runs with fast data, 20 minutes on its wheels, and the turns and drives of their black boxes. **Held out: flight 2, run 1, the third try** (`{DAY}{HELD_OUT[0]}`, run {HELD_OUT[1] + 1}: 112 s, all four turning",
           "laws, 24 turns): the fit never saw it.", ""]
    if t:
        f, b = t["fitted"], t["before"]
        out += ["## 1. The tyre, from the recordings alone", "",
                "The heading foretold 2 s ahead from the wheels' speeds alone, with no firmware in the loop, in every stretch of every run "
                f"({t['stretches']['fitted']} stretches of the fitted runs and {t['stretches']['box, fitted']} black-box turns and drives; {t['stretches']['held out']} and {t['stretches']['box, held out']} of the run held out).", "",
                "| | Before (F7's fit to 2026-12-23) | **Fitted** | What it means |", "|---|---|---|---|",
                f"| The patch holds, deg/s2 | {b['most']:.0f} | **{f['most']:.0f}** | a standing tyre holds {f['most'] / b['most']:.1f} times as hard before it slides |",
                f"| It twists before it slides, deg | {b['reach']:.2f} | **{f['reach']:.2f}** | stiffer: {f['most'] / f['reach']:.0f} deg/s2 for a degree (before {b['most'] / b['reach']:.0f}) |",
                f"| It lets go within, drive counts of rolling | {b['counts']:.0f} | **{f['counts']:.0f}** | {f['counts'] * motion.M * 1000:.1f} mm of rolling on, not {b['counts'] * motion.M * 1000:.0f}: **a wheel that creeps one way holds almost nothing** |",
                f"| A wheel that only rocks keeps its hold within, counts | - | **{f['rocks']:.0f}** | {f['rocks'] * motion.M * 1000:.1f} mm to and fro: new in the model (`dyn.patch`, `patch_rocks`). Fresh rubber comes under the wheel only as it rolls on one way |",
                f"| Viscous, 1/s | {b['viscous']:.2f} | **{f['viscous']:.2f}** | |",
                f"| The body gets, deg/s2 for a unit/s2 of A + B | {b['kz']:.2f} | **{f['kz']:.2f}** | the wheels turn the body {f['kz'] / b['kz']:.2f} times as hard |",
                f"| A rolling wheel twists, deg/s2 at speed | {b['kyv'] * motion.TWIST_MOST:.0f} | **{f['kyv'] * motion.TWIST_MOST:.0f}** | as flight 1 said (F8) |", "",
                "All four starts of the fit end at the same tyre: " + "; ".join(f"holds {s['most']:.0f}, twists {s['reach']:.2f}, lets go in {s['counts']:.0f}, rocks within {s['rocks']:.0f}, kz {s['kz']:.2f}" for s in t["starts"]) + ".",
                "The steady twist of each fitted run, deg/s2: " + ", ".join(f"{v:+.0f}" for v in t["twist"].values()) + " (the model's robots have one of 0 with a spread of 10).", "",
                "Error of the heading 2 s ahead, deg, root mean square (the middle error), by what the robot was doing. \"Moved\": how far the heading really moved in those 2 s.", "",
                "| | Stretches | Moved | Before | **Fitted** | | Held out: stretches | Moved | Before | **Fitted** |", "|---|---|---|---|---|---|---|---|---|---|"]
        e = t["errors"]
        for kind in (*KINDS, "box turns", "box drives"):
            row = [e[w][runs].get(kind) for w, runs in (("before", "fitted runs"), ("after", "fitted runs"), ("before", "held out"), ("after", "held out"))]
            if row[0] is None:
                continue
            cell = lambda x: "-" if not x or x["rms"] is None else f"{x['rms']:.1f} ({x['middle']:.1f})"  # noqa: E731
            name = {"box turns": "black box: turns, 1.2 s ahead", "box drives": "black box: drives' beginnings, 1.2 s ahead"}.get(kind, kind)
            out.append(f"| {name} | {row[0]['n']} | {num(row[0]['moved'])} | {cell(row[0])} | **{cell(row[1])}** | | {row[2]['n'] if row[2] else 0} | {num(row[2]['moved']) if row[2] else '-'} | {cell(row[2])} | **{cell(row[3])}** |")
        out += ["", "The fitted runs are foretold with their own steady twist, the held-out run with none. **Where it is not better, the same table says so**: standing and driving, the middle error grew "
                "(0.9 to 1.4 deg standing in the held-out run): the fitted tyre lets a slowly rolling wheel's heading go a little where the real one kept it. What it is for is the two lines in between: winding and turning.",
                "**One thing was added to the model's form** (`patch_rocks`): without it the fit already found this tyre, but simulated robots then crept twice as far as the real one while their wheels wound (part 2's "
                "line: 5.3 deg against 2.4 flown and 1.5 held out), because every count of rocking let the patch go. With it the winding stretches of the held-out run are foretold a quarter better (2.0 to 1.6 deg). "
                "Three other forms of letting go (a speed above which no more is let go, two ways; a patch that also creeps with time) were tried on the fitted runs and did not foretell the held-out run better: not taken.", ""]
    if a:
        m, fl = a["model"], a["flown"]
        took = f"wander {a['wander']['motion.py']:g}" if f"wander {a['wander']['motion.py']:g}" in m else f"wander {a['wander']['chosen']:g}"
        after = m[took]
        cols = [fl["fitted"], fl["held out"], m["before"], after]
        out += ["## 2. Flown against model: flight 2's run 1, the firmware that flew", "",
                f"2.4.0's own code on {a['robots']} simulated robots, playing the pattern the app played. Flown: the two fitted runs of that pattern, and the one held out.",
                "The same code measures both, **up to the pattern's first drive** (24 turns with four laws: walls ended the flown drives, the simulated floor has none). Middle values; quarter turns.", "",
                "| | Flown, fitted runs (2) | **Flown, held out** | Model before | **Model fitted** |", "|---|---|---|---|---|"]
        names = {0: "kept", 1: "kept, rolling", 2: "**kept and soft**", 3: "soft, rolling"}
        for law in (2, 0, 1, 3):
            row = [c["turns"].get(law) or c["turns"].get(str(law)) for c in cols]
            out.append(f"| Turning law {law}, {names[law]}: seconds | " + " | ".join(num(x and x["took"]) for x in row) + " |")
            out.append("| the wrong way first, deg | " + " | ".join(num(x and x["wrong_way"]) for x in row) + " |")
            out.append("| sweeps; arrived within 5 deg | " + " | ".join("-" if not x else f"{x['sweeps']:.1f}; {x['arrived']} of {x['asked']}" for x in row) + " |")
        two = lambda c, key: "-" if not c[key]["n"] else f"{c[key]['middle']:.1f} (9 in 10 under {c[key]['most']:.1f}; {c[key]['n']} stretches)"  # noqa: E731
        out += ["| **Standing, nothing wound: the heading moves in 2 s, deg** | " + " | ".join(two(c, "standing") for c in cols) + " |",
                "| **Standing while the wheels wind** (A + B by more than 25 units in 2 s)**: the heading moves, deg** | " + " | ".join(two(c, "winding") for c in cols) + " |",
                "| units of A + B wound in those 2 s | " + " | ".join(num(c["wound"]["middle"], 0) for c in cols) + " |",
                "| *Not fitted: the first seconds.* The heading 6 s after the motors came on, from where it was after 0.6 s, deg | " + " | ".join(num(float(np.median(c["first"])) if c["first"] else None) for c in cols) + " |",
                "| *The same thing:* the heading wanders in 4 s of standing, deg (`silk.py`: in these runs that is seconds 2 to 4.4 after the motors came on) | " + " | ".join(num(c["silk"].get("wander")) for c in cols) + " |",
                "| The drive wheel rocks in those stretches, counts a tick (middle; 9 in 10 under) | " + " | ".join(f"{num(c['rocks']['middle'])}; {num(c['rocks']['most'])}" for c in cols) + " |",
                "| Wait before a turn moves, s | " + " | ".join(num(c["silk"].get("wait_turn"), 2) for c in cols) + " |",
                f"| Whole runs | walls ended all three | | {m['before']['whole']} of {a['robots']} | {after['whole']} of {a['robots']} |", "",
                "**The twist that wanders** is judged on the fitted runs' heading, standing and in the long drives below, each as a share of what was flown. Standing with nothing wound the fitted runs' heading moved "
                + num(a["wander"]["wanted"]) + " deg in 2 s (the held-out run: " + num(fl["held out"]["standing"]["middle"]) + "); in the long drives " + ", ".join(num((fl["long drives"]["drives"].get(law) or fl["long drives"]["drives"][str(law)])["heading"]) for law in (1, 2, 3))
                + " deg. The simulated robots, by the size of the wandering twist: " + "; ".join(f"**{w} deg/s2**: standing {num(v['standing'])}, drives {', '.join(num(x) for x in v['drives'])}, whole runs {v['whole'][0]} and {v['whole'][1]} of {a['robots']}"
                                                                                                 f" (apart {v['apart']:.2f})" for w, v in a["wander"]["tried"].items())
                + f". Taken: **{a['wander']['motion.py']:g}** (`motion.WANDER`): the smallest size that is not clearly further off than the nearest (within {NO_CLOSER:g}; {a['robots']} robots tell no closer). "
                + ("**Nothing in the flights asks for a twist that wanders.**" if a['wander']['chosen'] == 0 else ""), "",
                "**What the 9.0 deg were.** `silk.py`'s wander (9.0 deg in 4 s over flight 2's seven runs, 2.4 in the model) counts only stretches 2 s away from every move, and in these runs that leaves the seconds just after the "
                "start: the hands let go 0.5 to 2.6 s after the motors came on, and the body was turned by the catch and by 2.4.0 winding its wheels at once. Over all seven runs of flight 2 the heading stood "
                + ", ".join(f"{x:g}" for x in a["first"]) + " deg from its first direction after 6 s. **The model has no hands and is not fitted to a start**: its robots are let go at rest. Away from the start the standing "
                "robot's heading moves as the table's two bold lines say, and there model and flight agree.", "",
                "### The drives, again (flight 2's run 2, long drives: a fitted run)", "", "| Driving law | Flown: m in 12 s; heading moved; ended early | Model before | Model fitted |", "|---|---|---|---|"]
        for law, name in ((1, "dash"), (2, "run, holds its line"), (3, "run, keeps its speed")):
            row = [c["drives"].get(law) or c["drives"].get(str(law)) for c in (fl["long drives"], a["long drives"]["before"], a["long drives"][took])]
            out.append(f"| {law} {name} | " + " | ".join("-" if not x else f"{x['m']:.1f} m; {x['heading']:.1f} deg; {x['early']} of {x['n']}" for x in row) + " |")
        out += ["", f"Whole runs of that pattern: before {a['long drives']['before']['whole']} of {a['robots']}, fitted {a['long drives'][took]['whole']} of {a['robots']} (flown: a hand ended it after 255 s, at a wall)."]
    out += ["", "## 3. What the fit changes in what was believed, and what it does not show", "",
            "- **\"The soft turn: flown 1.4 s, the model said 3.1\"** was not the model's tyre. The 3.1 s (`figures/flight-2-predictions.json`) are the middle of 989 simulated turns over all four "
            "patterns of flight 2, most of them after a drive, when the wheels have to be wound first; the 1.4 s flown are run 1's turns, one after the other, from wheels the turn before had left ready. "
            "On that same pattern the model said 1.2 s before the fit and says 1.2 s now (the table above).",
            "- **\"It began after 0.3 s and crept 0.1 deg\"** is true of those turns, and they began with their wheels already wound: 2.4.0 wound them while the robot stood (84 to 103 units of A + B before "
            "a quarter turn), and the heading crept then, not in the turn: the table's line \"standing while the wheels wind\". **How far a body creeps for a unit wound is what the fit moved most**: the model "
            "before let a standing tyre creep 4.5 deg in such a stretch, the fitted one 2 to 3, the robot 2.4 and 1.5.",
            "- **The older flight** (2026-12-23, 2.1.1, another floor; `fit_flight.py`, `results/flight-1223.md`): the fitted robots score 0.47 there and 0.51 against its held-out run. F7's own fit to that "
            "flight scored 0.41 and 0.60, and that flight is 0.64 from itself: the new tyre is no worse a model of the older floor.",
            "- **Not fitted, not shown**: a start in the hands (the first seconds, above); a wall and a carpet (the flown drives that walls ended are cut off); other floors than these two; anything front to "
            "back and sideways. The drives' heading is foretold no better than before (table 1, and the run that keeps its speed strays 8.8 deg in the model where it flew 2.7). One run was held out, of one "
            "pattern, on one floor: it shows that the tyre is not fitted to noise, not that the next floor is like this one.", ""]
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--robots", type=int, default=16)
    parser.add_argument("--only", choices=("tyre", "against", "page"))
    parser.add_argument("--wander", type=float, nargs="*", default=list(WANDERS))
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    began = time.time()
    recs = recordings()
    kept = json.loads(FIGURES.read_text(encoding="utf-8")) if FIGURES.exists() else {}
    t = tyre(flown_runs(recs)) if args.only not in ("against", "page") else kept.get("tyre")
    if args.only not in ("against", "page"):
        print(json.dumps({k: t[k] for k in ("fitted", "starts", "twist", "stretches")}, indent=1))
    a = against(recs, args.robots, tuple(args.wander)) if args.only not in ("tyre", "page") else kept.get("against")
    text = page(t, a)
    print(text)
    print(f"{time.time() - began:.0f} s")
    if args.write:
        FIGURES.write_text(json.dumps({"tyre": t, "against": a}, indent=1, default=float) + "\n", encoding="utf-8", newline="\n")
        OUT.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
