# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Does the robot know what is upright? (F13) Every turn of flights 1 to 3 against two readings of what a turn leaves in the believed lean. No robot.

    python firmware/scripts/upright.py                 run by run: the error's two parts, how well each reading fits, the balance point, time since power-on
    python firmware/scripts/upright.py --json <file>
    python firmware/scripts/upright.py --sim [--robots 8] [--version 2.6.1]   the same of simulated flight robots, whose error is known (the check of the method)

The two readings of the calm half seconds after turns:
  a share   (F12) the believed roll and pitch are off by a share of the angle turned, each fading as the accelerometer pulls that angle back:
            roll = k_r * left_r, pitch = k_p * left_p. Two numbers a run.
  rotated   (the chief of staff, F13) the accelerometer's "up" is off by a small fixed angle e = (e_roll, e_pitch) in the body. The filter keeps a
            direction in the room (attitude.c: a vector "up" turned by the gyro), so in a turn the error goes round in the body: what is believed
            changes by (R(turn) - 1) e, fading with the same pulls. At 90 degrees e_pitch shows in the roll and e_roll in the pitch, with one sign for
            a turn to the left and the other to the right, and each angle loses its own part whichever way it went; at 180 it is twice its own.
            Also two numbers a run, but they tie the roll to the pitch and the left to the right.
The filter's own equations, near upright, with x what the filter believes beyond what the accelerometer says (pitch, roll), w the turn rate:
    d x_pitch = +w (x_roll + e_roll) - pull_pitch x_pitch        d x_roll = -w (x_pitch + e_pitch) - pull_roll x_roll
(pull 0.2 a second for the pitch, 0.8 for the roll while it turns slower than 5 deg/s, else 0.2). e is "believed minus true" at rest, on top of what
board_config.h already takes out; so a balance point that the robot believes moves by e when e moves.

The balance point of a run: the mean believed pitch and roll of calm half seconds in which the reaction wheels are steady (|A + B| and |A - B| change
by less than 8 in that second) and no turn is left in the angles (a unit of error would leave less than a fifth of itself): a robot that stands so IS at its balance point.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent), str(ROOT / "docs" / "research" / "data-pack" / "prep")]

import restless  # noqa: E402

DEG = 57.29578
PULL_PITCH, PULL_ROLL, SIDEWAYS = 0.2, 0.8, 5.0     # attitude.c: PULL_RUNNING, PULL_SIDEWAYS, SIDEWAYS_TURN in deg/s


def unwrapped(fd: list[dict]) -> np.ndarray:
    yaw = np.array([x["yaw"] for x in fd], float)
    if len(yaw) > 1 and np.abs(np.diff(yaw)).max() > 100:
        yaw[1:] -= np.cumsum(np.round(np.diff(yaw) / 163.84) * 163.84)
    return yaw


def left_of(yaw: np.ndarray, dt: float) -> dict:
    """What the turns so far leave in the angles, sample by sample, by both readings. "share": (for pitch, for roll), deg of turn still in the angle.
    "rotated": the answers x to a unit e_roll and to a unit e_pitch: arrays [n, 2 (e_roll, e_pitch), 2 (x_pitch, x_roll)]."""
    n = len(yaw)
    share = np.zeros((n, 2))
    rotated = np.zeros((n, 2, 2))
    unit = np.array([[0.0, 1.0], [1.0, 0.0]])              # e as (pitch, roll): a unit e_roll, a unit e_pitch
    x = np.zeros((2, 2))
    for i in range(1, n):
        d = yaw[i] - yaw[i - 1]
        fast = abs(d) / dt > SIDEWAYS
        keep = np.array([np.exp(-dt * PULL_PITCH), np.exp(-dt * (PULL_PITCH if fast else PULL_ROLL))])
        share[i] = share[i - 1] * keep + d
        c, s = np.cos(np.radians(d)), np.sin(np.radians(d))
        y = x + unit
        y = np.stack([c * y[:, 0] + s * y[:, 1], -s * y[:, 0] + c * y[:, 1]], axis=1)
        x = (y - unit) * keep
        rotated[i] = x
    return {"share": share, "rotated": rotated}


def rows_of(fd: list[dict]) -> dict | None:
    """The calm half seconds of one run (restless.calm_seconds' rule), with both readings' regressors, and the seconds that tell the balance point."""
    if len(fd) < 200:
        return None
    dt = fd[0].get("every", 8) * 0.005
    yaw = unwrapped(fd)
    col = {k: np.array([x[k] for x in fd], float) for k in ("pitch", "roll", "drive", "fly_a", "fly_b")}
    both, apart = col["fly_a"] + col["fly_b"], col["fly_a"] - col["fly_b"]
    left = left_of(yaw, dt)
    n = int(round(1.0 / dt))
    out = {"pitch": [], "roll": [], "apart": [], "share": [], "rotated": [], "t": [], "balance": []}
    for i in range(0, len(yaw) - n, n // 2):
        sl = slice(i, i + n)
        if abs(col["drive"][sl].mean()) < 0.8 and col["drive"][sl].std() < 1.5 and np.ptp(yaw[sl]) < 3.0 and col["pitch"][sl].std() < 0.4:
            out["pitch"].append(col["pitch"][sl].mean())
            out["roll"].append(col["roll"][sl].mean())
            out["apart"].append(apart[sl].mean())
            out["share"].append(left["share"][sl].mean(0))
            out["rotated"].append(left["rotated"][sl].mean(0))
            out["t"].append(fd[i]["t"])
            steady = np.ptp(both[sl]) < 8.0 and np.ptp(apart[sl]) < 8.0 and np.abs(left["rotated"][sl]).max() < 0.2
            out["balance"].append(steady)
    if len(out["t"]) < 8:
        return None
    return {k: np.array(v) for k, v in out.items()}


def fitted(groups: list[dict]) -> dict:
    """Both readings fitted to the calm half seconds of these runs, each run about its own mean. Returns the numbers, their standard errors and what is
    left unexplained (deg, root mean square over roll and pitch together; "nothing" = no reading at all)."""
    def centred(key, pick=lambda v: v):
        return np.concatenate([pick(g[key]) - pick(g[key]).mean(0) for g in groups])
    roll, pitch = centred("roll"), centred("pitch")
    y = np.concatenate([pitch, roll])
    n, free = len(roll), len(groups) * 2
    out = {"half_seconds": n, "nothing": float(np.sqrt(np.mean(y ** 2)))}
    # a share: pitch = k_p * left_p, roll = k_r * left_r
    lp, lr = centred("share", lambda v: v[:, 0]), centred("share", lambda v: v[:, 1])
    a = np.zeros((2 * n, 2))
    a[:n, 0], a[n:, 1] = lp, lr
    k, *_ = np.linalg.lstsq(a, y, rcond=None)
    rest = y - a @ k
    out["share"] = {"pitch_pct": 100 * float(k[0]), "roll_pct": 100 * float(k[1]), "left": float(np.sqrt(np.mean(rest ** 2)))}
    # rotated: (x_pitch, x_roll) = rotated[:, 0, :] e_roll + rotated[:, 1, :] e_pitch
    rot = centred("rotated")                                # [n, 2 (e_roll, e_pitch), 2 (pitch, roll)]
    a = np.concatenate([rot[:, :, 0], rot[:, :, 1]])        # rows: pitch then roll; columns e_roll, e_pitch
    e, *_ = np.linalg.lstsq(a, y, rcond=None)
    rest = y - a @ e
    cov = np.linalg.inv(a.T @ a) * (rest @ rest) / max(1, 2 * n - free - 2)
    out["rotated"] = {"e_roll": float(e[0]), "e_pitch": float(e[1]), "se_roll": float(np.sqrt(cov[0, 0])), "se_pitch": float(np.sqrt(cov[1, 1])), "left": float(np.sqrt(np.mean(rest ** 2)))}
    # the test that ties the two angles: e from the roll's rows alone and from the pitch's rows alone
    for name, sl in (("from_roll", slice(n, 2 * n)), ("from_pitch", slice(0, n))):
        ee, *_ = np.linalg.lstsq(a[sl], y[sl], rcond=None)
        r2 = y[sl] - a[sl] @ ee
        try:
            c2 = np.linalg.inv(a[sl].T @ a[sl]) * (r2 @ r2) / max(1, n - len(groups) - 2)
            se = (float(np.sqrt(c2[0, 0])), float(np.sqrt(c2[1, 1])))
        except np.linalg.LinAlgError:
            se = (float("nan"), float("nan"))
        out["rotated"][name] = {"e_roll": float(ee[0]), "e_pitch": float(ee[1]), "se_roll": se[0], "se_pitch": se[1]}
    return out


def balance_of(g: dict) -> dict | None:
    m = g["balance"]
    if m.sum() < 3:
        return None
    return {"pitch": float(g["pitch"][m].mean()), "roll": float(g["roll"][m].mean()), "seconds": int(m.sum()),
            "pitch_sd": float(g["pitch"][m].std()), "roll_sd": float(g["roll"][m].std())}


def turns_of(fd: list[dict], lines: list[dict], began: float, ended: float) -> list[dict]:
    """Every turn asked while the robot stood: the angle really turned, and the believed roll and pitch in the half second after the sweep against the
    second before it (nothing of any reading in it: what was seen)."""
    import flight_report

    if len(fd) < 50:
        return []
    every = fd[0].get("every", 8)
    n = int(200 / every)
    t, yaw = np.array([x["t"] for x in fd]), unwrapped(fd)
    col = {k: np.array([x[k] for x in fd], float) for k in ("roll", "pitch", "drive")}
    out = []
    for move in flight_report.moves_of(lines, began, ended):
        if move["kind"] != "turn":
            continue
        a = int(np.searchsorted(t, move["t"]))
        b, pre = min(len(t), a + 3 * n), slice(max(0, a - n), a)
        if pre.stop - pre.start < n // 2 or b - a < 2 * n or abs(col["drive"][pre].mean()) > 1.5:
            continue
        turned = yaw[a:b] - yaw[a]
        if abs(turned[-1]) < 0.5 * abs(move["deg"]):
            continue
        way = float(np.sign(turned[-1]))
        there = a + int(np.argmax(way * turned > 0.9 * abs(turned[-1]))) + 1
        post = slice(there, min(len(t), there + n // 2))
        out.append({"asked": move["deg"], "turned": float(turned[-1]), "roll": float(col["roll"][post].mean() - col["roll"][pre].mean()),
                    "pitch": float(col["pitch"][post].mean() - col["pitch"][pre].mean()), "t": move["t"] - began})
    return out


def flown() -> list[dict]:
    """One entry a run of flights 1 to 3."""
    import run_line

    out = []
    for flight, folders in ((name, restless.FLIGHTS[name]) for name in restless.FITTED):
        for folder in folders:
            if not (restless.INCOMING / folder).is_dir():
                continue
            lines = run_line.read(restless.INCOMING / folder / "recording.jsonl.gz")
            version = next((x["version"] for x in lines if x["k"] == "fw"), None)
            for k, (began, ended) in enumerate(run_line.runs_of(lines)):
                fd = [x for x in lines if x["k"] == "fd" and began + 2.0 <= x["t"] <= ended - 1.0]
                g = rows_of(fd)
                if g is None:
                    continue
                out.append({"flight": flight, "run": f"{folder} {k + 1}", "version": version, "since_power_on_s": fd[0]["tick"] * 0.005, "seconds": ended - began,
                            "rows": g, "balance": balance_of(g), "turns": turns_of(fd, lines, began, ended)})
    return out


def sim_one(task: tuple) -> dict | None:
    import motion
    import room

    rec, _place, _crooked = room.played(task)
    lines = motion.lines_of(rec, 8, believed=True)               # the angles the firmware believes, as the robot's fast data has them
    runs = rec.runs()
    ended = runs[0][1] if runs and runs[0][1] is not None else len(rec.t) * 0.005
    fd = [x for x in lines if x["k"] == "fd" and motion.GO + 2.0 <= x["t"] <= ended - 1.0]
    for x in fd:
        x["pitch"], x["roll"], x["yaw"] = round(x["pitch"], 2), round(x["roll"], 2), round(x["yaw"], 2)
    g = rows_of(fd)
    if g is None:
        return None
    cross = motion.flight_robot(task[1])[0]["sense"]["cross"]
    return {"flight": "simulated", "run": f"{task[0][:22]} #{task[1]}", "version": task[2], "since_power_on_s": 0.0, "seconds": ended - motion.GO, "rows": g, "balance": balance_of(g),
            "turns": turns_of(fd, lines, motion.GO, ended), "truth": {"e_roll": -DEG * cross[1], "e_pitch": -DEG * cross[0]}}


def simulated(version: str, robots: int, patterns: tuple[str, ...], first: int = 0) -> list[dict]:
    """Simulated flight robots playing flight 3's patterns on the landing: the same rows, and the error each robot really has. A gyro that reads the share c
    of a turn about its roll axis is, to this filter, an accelerometer whose upright is off by -c in the pitch (and the pitch axis's share by minus that in the roll)."""
    import os
    from multiprocessing import Pool

    import room
    from monte_carlo import fwcore

    if version == "now":
        library = str(fwcore.build())
    else:
        import versions
        library = str(versions.library(version))
    tasks = [(name, first + i, version, "landing") for name in patterns for i in range(robots)]
    with Pool(min(len(tasks), os.cpu_count() or 4), initializer=room.prepare, initargs=(library,)) as pool:
        rows = pool.map(sim_one, tasks, chunksize=1)
    return [r for r in rows if r is not None]


def told(runs: list[dict]) -> dict:
    result = {"runs": [], "flights": {}}
    print("run                 since power-on  half s |  rotated: e_roll   e_pitch (deg)  left  | a share: roll %  pitch %  left | nothing | balance pitch  roll (s)")
    for r in runs:
        f = fitted([r["rows"]])
        b = r["balance"]
        rot, sh = f["rotated"], f["share"]
        print(f"{r['run']:28s} {r['since_power_on_s']:8.0f} s   {f['half_seconds']:5d} | {rot['e_roll']:+6.2f} ±{rot['se_roll']:.2f}  {rot['e_pitch']:+6.2f} ±{rot['se_pitch']:.2f}   {rot['left']:.3f} | "
              f"{sh['roll_pct']:+6.2f}  {sh['pitch_pct']:+6.2f}   {sh['left']:.3f} | {f['nothing']:.3f}  | " + (f"{b['pitch']:+6.2f} {b['roll']:+6.2f} ({b['seconds']})" if b else "-")
              + (f" | truly {r['truth']['e_roll']:+.2f} {r['truth']['e_pitch']:+.2f}" if "truth" in r else ""))
        result["runs"].append({"run": r["run"], "flight": r["flight"], "version": r["version"], "since_power_on_s": r["since_power_on_s"], **f, "balance": b,
                               **({"truth": r["truth"]} if "truth" in r else {})})
    print()
    good = [r for r in result["runs"] if r["rotated"]["se_pitch"] < 0.35]
    if len(good) >= 5:
        e = np.array([r["rotated"]["e_pitch"] for r in good])
        w = 1.0 / np.array([r["rotated"]["se_pitch"] for r in good]) ** 2
        mean = float((w * e).sum() / w.sum())
        scatter = float(np.sqrt((w * (e - mean) ** 2).sum() / w.sum()))
        line = {"runs": len(good), "e_pitch_mean": mean, "scatter": scatter}
        print(f"the pitch's part over the {len(good)} runs that tell it to 0.35 deg or better: {mean:+.2f} deg, scatter from run to run {scatter:.2f}")
        minutes = np.array([r["since_power_on_s"] for r in good]) / 60.0
        if np.ptp(minutes) > 1:
            k = np.polyfit(minutes, e, 1, w=np.sqrt(w))
            rest = e - np.polyval(k, minutes)
            se = float(np.sqrt((w * rest ** 2).sum() / w.sum() / max(1, len(good) - 2) / ((w * (minutes - (w * minutes).sum() / w.sum()) ** 2).sum() / w.sum())))
            line.update(per_minute=float(k[0]), per_minute_se=se)
            print(f"  with the time since power-on (1 to {minutes.max():.0f} minutes): {k[0]:+.3f} deg a minute (se {se:.3f})")
        with_balance = [r for r in good if r["balance"]]
        if len(with_balance) >= 5:
            eb = np.array([r["rotated"]["e_pitch"] for r in with_balance])
            bp = np.array([r["balance"]["pitch"] for r in with_balance])
            br = np.array([r["balance"]["roll"] for r in with_balance])
            line.update(balance_runs=len(with_balance), balance_pitch_mean=float(bp.mean()), balance_pitch_sd=float(bp.std()), balance_roll_mean=float(br.mean()), balance_roll_sd=float(br.std()),
                        with_balance_pitch=float(np.corrcoef(eb, bp)[0, 1]))
            print(f"  the believed balance point of {len(with_balance)} runs: pitch {bp.mean():+.2f} (sd {bp.std():.2f}), roll {br.mean():+.2f} (sd {br.std():.2f}) deg; "
                  f"the pitch's part goes with the balance pitch by r = {line['with_balance_pitch']:+.2f} (an accelerometer whose zero moves would give +1)")
        result["over_runs"] = line
    print()
    for flight in dict.fromkeys(r["flight"] for r in runs):
        mine = [r for r in runs if r["flight"] == flight]
        f = fitted([r["rows"] for r in mine])
        rot, sh = f["rotated"], f["share"]
        print(f"{flight}: {len(mine)} runs, {f['half_seconds']} calm half seconds; unexplained with no reading {f['nothing']:.3f} deg")
        print(f"  rotated: e_roll {rot['e_roll']:+.2f} ±{rot['se_roll']:.2f}, e_pitch {rot['e_pitch']:+.2f} ±{rot['se_pitch']:.2f} deg; left {rot['left']:.3f}")
        print(f"     from the roll alone:  e_roll {rot['from_roll']['e_roll']:+.2f} ±{rot['from_roll']['se_roll']:.2f}, e_pitch {rot['from_roll']['e_pitch']:+.2f} ±{rot['from_roll']['se_pitch']:.2f}")
        print(f"     from the pitch alone: e_roll {rot['from_pitch']['e_roll']:+.2f} ±{rot['from_pitch']['se_roll']:.2f}, e_pitch {rot['from_pitch']['e_pitch']:+.2f} ±{rot['from_pitch']['se_pitch']:.2f}")
        print(f"  a share: roll {sh['roll_pct']:+.2f} %, pitch {sh['pitch_pct']:+.2f} % of the turn; left {sh['left']:.3f}")
        turns = [t for r in mine for t in r["turns"]]
        by = {}
        for size in (15, 45, 90, 180):
            for way, name in ((1, "left"), (-1, "right")):
                sel = [t for t in turns if abs(abs(t["asked"]) - size) < 1 and np.sign(t["turned"]) == way]
                if len(sel) >= 3:
                    by[f"{size} {name}"] = {"turns": len(sel), "roll": float(np.mean([t["roll"] for t in sel])), "roll_se": float(np.std([t["roll"] for t in sel]) / np.sqrt(len(sel))),
                                            "pitch": float(np.mean([t["pitch"] for t in sel])), "pitch_se": float(np.std([t["pitch"] for t in sel]) / np.sqrt(len(sel)))}
        for key, v in by.items():
            print(f"  turns of {key:9s} ({v['turns']:2d}): the believed roll moves {v['roll']:+.2f} ±{v['roll_se']:.2f}, the pitch {v['pitch']:+.2f} ±{v['pitch_se']:.2f} deg")
        result["flights"][flight] = {**f, "turns": by}
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sim", action="store_true")
    parser.add_argument("--robots", type=int, default=8)
    parser.add_argument("--version", default="now")
    parser.add_argument("--json")
    args = parser.parse_args()
    runs = simulated(args.version, args.robots, restless.SIM_PATTERNS) if args.sim else flown()
    result = told(runs)
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
