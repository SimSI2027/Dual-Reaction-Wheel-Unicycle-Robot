# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""What twists the robot about the vertical: the USB cable and the robot, taken apart (bench days 6 and 7). No robot, nothing is sent.

    python twist.py [--robots 40] [--out ../results/twist.md] [--json ../results/twist.json]

Until F4 the model had one steady twist for each robot (+20 deg/s2, spread 12), fitted to runs that all had the USB cable (turning.py). Bench day 7's one run
without the cable stood with both reaction wheels near zero, and its turns took the same time left and right.

1. With the cable (200 rows a second, the heading recorded): the push each window of 2 s needs to end where the robot did (turning.py's tyre, as adopted),
   and its slow part, the mean over 10 s. How large it is, whether the runs share a part of it, how long it lasts.
2. The model that follows: the robot has no steady twist of its own; a cable adds a slow one, a random walk held to a size (sd, and the seconds it lasts),
   both from the runs in FIT. A simulated run "with the cable" gets it as pushes about the vertical, one a second (firmware/scripts/test_pattern.py), and keeps
   the wandering twist the model had; without the cable a robot has neither. Exit status 1 if test_pattern.py's numbers are not the ones found here.
3. Judged as QUESTIONS.md Q59 says: on the runs no number here was taken from (HELD: one with the cable, one without), by one score, the geometric mean of
   the new model's errors as shares of the old model's, with refit.py's band. The errors are those of five things the twist shows itself in, each the real run
   against the middle of simulated robots with this firmware: both wheels together (A+B) in the first stand, A+B in the last minute, the wheel peak of the
   last 50 s, the left turns' time, and the rocking sideways in the last minute. All read at five readings a second, as the run without the cable came.

The simulated robots are test_pattern.py's (bench day 6's floor and tyre), the firmware the one in firmware/, whose control law is 2.0.3's. Needs numpy and scipy.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "firmware/scripts"), str(REPO / "firmware/tests/model")]
import refit  # noqa: E402
import turning  # noqa: E402

SESSIONS = ("2026-12-21-a", "2026-12-21-b", "2026-12-21-e")     # with the cable, 200 rows a second: bench day 6 (2.0.2) and bench day 7 (2.0.3)
FIT = ("2026-12-21-a-00", "2026-12-21-a-01", "2026-12-21-b-00", "2026-12-21-e-00")
HELD = (("2026-12-21-e", "2026-12-21-e-01", True), ("2026-12-21-d", "2026-12-21-d-00", False))  # session, run, with the cable
TYRE = (2.6, 405.0, 3.3, 64.0, 2.2, -18.0)                     # kz, most, reach, counts, viscous, kyv: turning.py's ADOPTED
TEN = 13                                                        # windows in 10 s (turning.STEP ticks apart)
OLD_TWIST = (20.0, 12.0)                                        # deg/s2: the steady twist of a simulated bench robot until F4, and its spread
LINE, CSV_CLOCK, APP_LAG = 40, 0.9935, 0.6                      # ticks between two status lines; pattern_steps.py's clock; s from a turn's end to the app's next step (BD7-FINDINGS)
MEASURES = ("A+B, first stand", "A+B, last minute", "wheel peak, last 50 s", "left turns", "rocking sideways, last minute")
UNITS = ("units", "units", "units", "s", "deg")


# ---- 1. the runs with the cable ----

def needed() -> dict[str, np.ndarray]:
    """For each run with the cable: the steady push about the vertical, deg/s2, that each window of 2 s needs to end where the robot did."""
    turning.SESSIONS = SESSIONS
    rs = turning.runs()
    (push, rate, v, _), at = turning.windows(rs)
    low, high, real = np.full(len(at), -400.0), np.full(len(at), 400.0), rate[turning.BURN:].sum(0)
    for _ in range(12):
        middle = (low + high) / 2
        less = turning.ahead(TYRE, middle, push, rate, v).sum(0) < real
        low, high = np.where(less, middle, low), np.where(less, high, middle)
    return {name: ((low + high) / 2)[at == n] for n, name in enumerate(rs)}


def slow(twist: np.ndarray) -> np.ndarray:
    """Its means over 10 s"""
    return twist[: len(twist) // TEN * TEN].reshape(-1, TEN).mean(1)


def kept(parts: list[np.ndarray], lag: int) -> float:
    """How much of the slow part is still there `lag` stretches of 10 s later: the correlation, over these runs together, each about the common mean"""
    mean = np.concatenate(parts).mean()
    pairs = np.concatenate([np.c_[p[:-lag], p[lag:]] for p in parts if len(p) > lag]) - mean
    return float((pairs[:, 0] * pairs[:, 1]).mean() / (pairs**2).mean())


def cable_model(parts: dict[str, np.ndarray]) -> dict:
    """From the runs in FIT: what they share (the robot's own steady twist, with its error), and the cable's slow twist about that: sd, and the seconds it lasts."""
    fit = [parts[name] for name in FIT]
    together = np.concatenate(fit)
    after = [kept(fit, lag) for lag in (1, 2, 4)]
    lasts = float(np.clip(-10.0 / math.log(max(after[0], 0.05)), 5.0, 120.0))
    independent = max(2.0, len(together) * 10.0 / (2 * lasts))                # stretches that do not know of each other
    return {"shared": float(together.mean()), "shared_error": float(together.std() / math.sqrt(independent)), "sd": float(together.std()), "lasts_s": lasts, "kept": after}


# ---- 2. simulated robots ----

def simulated(task) -> dict | None:
    """One simulated bench robot through the pattern; None if it did not make the whole of it. task: number, model ("old" or "new"), with the cable.
    old: as the model was until F4, a steady twist of +20 (spread 12) and the wandering twist for every robot, cable or not."""
    import delay_budget
    import test_pattern as tp
    number, model, cable = task
    late = delay_budget.budget()["gate_us"] / 1000
    if model == "new":
        rec, _ = tp.play(number, late, robot=tp.bench_robot, cable=cable)
    else:
        def old(n):
            p, extra = tp.bench_robot(n, True)
            p["side"]["patch"][4] = float(np.random.default_rng(690000 + n).normal(*OLD_TWIST))
            return p, extra
        rec, _ = tp.play(number, late, robot=old)
    times = rec.notes.get("turn_times", [])
    if not rec.runs() or rec.runs()[0][1] is not None or len(times) < len(tp.TURNS) or any(b is None for _, b in times):
        return None
    seen, wheels = np.array(rec.estimate)[::LINE], np.array(rec.wheels, float)[::LINE]
    t = np.arange(len(seen)) * LINE * 0.005 - tp.GO
    return measures(t, seen[:, 0], wheels[:, 0], wheels[:, 1], float(t[-1]) + 0.5, [b - a for (a, b), deg in zip(times, tp.TURNS) if deg > 0], [b - a for (a, b), deg in zip(times, tp.TURNS) if deg < 0])


def measures(t, roll, a, b, end: float, left: list[float], right: list[float]) -> dict:
    """What a run shows of the twist. A+B is taken without its sign: a cable twists either way."""
    both, end = a + b, end - 0.5                                    # the stop itself is not in it
    last = [float(both[(t >= x) & (t < x + 10)].mean()) for x in np.arange(end - 60, end - 5, 10)]
    return {"A+B, first stand": abs(float(both[(t >= 2) & (t < 10)].mean())), "A+B, last minute": float(np.mean(np.abs(last))),
            "wheel peak, last 50 s": float(np.fmax(np.abs(a), np.abs(b))[(t >= end - 50) & (t <= end)].max()), "left turns": float(np.median(left)),
            "rocking sideways, last minute": float(np.std(roll[(t >= end - 60) & (t <= end)])), "right turn": float(np.median(right)),
            "signed": float(both[(t >= 2) & (t < 10)].mean())}


def real(session: str, run: str) -> dict:
    """The same of a real run, at five readings a second"""
    folder = HERE.parent / "incoming" / session / "runs"
    meta = next(m for m in csv.DictReader((folder / "index.csv").read_text("utf-8").splitlines()) if m["run"] == run)
    with gzip.open(folder / f"{run}.csv.gz", "rt", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    usb = meta["source"] == "usb"
    t, roll, a, b = (np.array([float(r[c] or "nan") for r in rows])[::LINE if usb else 1] for c in ("t", "roll", "fly_a", "fly_b"))
    moves = re.findall(r"90\S* (left|right) ([\d.]+) to ([\d.]+) \(test pattern\)", meta["keys"])
    took = {way: [float(y) - float(x) - APP_LAG for w, x, y in moves if w == way and float(y) - float(x) > 1.0] for way in ("left", "right")}  # under 1 s: the app left that turn out
    return measures(t, roll, a, b, float(meta["seconds_on"]) * (CSV_CLOCK if usb else 1.0), took["left"], took["right"])


def middle(rows: list[dict], key: str) -> float:
    return float(np.median([r[key] for r in rows]))


# ---- the report ----

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--robots", type=int, default=40)
    parser.add_argument("--out", type=Path, default=HERE.parent / "results/twist.md")
    parser.add_argument("--json", type=Path, default=HERE.parent / "results/twist.json")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    twists = needed()
    parts = {name: slow(tw) for name, tw in twists.items()}
    m = cable_model(parts)
    m["robot"] = 0.0 if abs(m["shared"]) < 2 * m["shared_error"] else round(m["shared"], 1)
    import test_pattern
    fits = test_pattern.ROBOT_TWIST[0] == m["robot"] and abs(test_pattern.CABLE[0] - m["sd"]) <= 5 and abs(test_pattern.CABLE[1] - m["lasts_s"]) <= 5
    lines = ["# The twist about the vertical: cable and robot apart", "", "*Written by `scripts/twist.py`; do not edit.*", "",
             "## With the cable: the slow part of the twist", "",
             f"The push about the vertical that each window of 2 s needs (the tyre as `turning.py` adopted it), averaged over 10 s. {len(FIT)} runs give the numbers, one is held out.", "",
             "| Run | | mean, deg/s2 | sd of the 10 s means | smallest to largest | still there 10 s later | 20 s later |", "|---|---|---|---|---|---|---|"]
    for name, p in parts.items():
        lines.append(f"| {name} | {'fit' if name in FIT else 'held out'} | {p.mean():+.0f} | {p.std():.0f} | {p.min():+.0f} to {p.max():+.0f} | {kept([p], 1):.2f} | {kept([p], 2):.2f} |")
    lines += ["", f"**The runs share {m['shared']:+.0f} ± {m['shared_error']:.0f} deg/s2** (the four in the fit; the error counts stretches that do not know of each other). "
              + ("That is no steady twist: " if m["robot"] == 0.0 else "That is the robot's own: ")
              + f"the model's robot gets {m['robot']:+.0f}, where it had {OLD_TWIST[0]:+.0f}. What is left is as large as {m['sd']:.0f} deg/s2 (sd), changes its sign within a run, and "
              f"lasts about {m['lasts_s']:.0f} s ({m['kept'][0]:.2f} of it is there 10 s later, {m['kept'][1]:.2f} after 20 s, {m['kept'][2]:.2f} after 40 s): **the cable's**.", ""]

    import delay_proof
    import monte_carlo
    delay_proof.prepare(str(monte_carlo.fwcore.build()), monte_carlo.SLACK)  # the drive with its belt, the robot as measured: as pattern_steps.py and the campaign
    tasks = [(delay_proof.FIRST + n, model, cable) for model in ("old", "new") for cable in (True, False) for n in range(args.robots)]  # test_pattern.py's robots
    done = [simulated(task) for task in tasks]
    sims = {(model, cable): [r for task, r in zip(tasks, done) if r is not None and task[1:3] == (model, cable)] for model in ("old", "new") for cable in (True, False)}
    whole = {key: f"{len(rows)} of {args.robots}" for key, rows in sims.items()}
    reals = {run: real(session, run) for session, run, _ in HELD}
    old, new = [], []
    lines += ["## Judged on the runs that gave no number", "",
              f"Bench day 7's `{HELD[0][1]}` (with the cable) and `{HELD[1][1]}` (without; over Bluetooth), firmware 2.0.3. Beside each the middle of {args.robots} simulated robots, "
              "as the model was (a steady twist of +20 and a wandering one for every robot, cable or not) and as it is now (neither of its own; with the cable, the wander and the slow twist above). "
              f"Robots that made the whole pattern: old {whole[('old', True)]}, new with the cable {whole[('new', True)]}, new without {whole[('new', False)]}.", "",
              "| | " + " | ".join(f"{run}, real | old model | new model" for _, run, _ in HELD) + " | error old | error new | share |", "|---|" + "---|" * (3 * len(HELD) + 3)]
    for key, unit in zip(MEASURES, UNITS):
        cells, e_old, e_new = [], [], []
        for _, run, cable in HELD:
            x, a, b = reals[run][key], middle(sims[("old", cable)], key), middle(sims[("new", cable)], key)
            cells += [f"{x:.2f}", f"{a:.2f}", f"{b:.2f}"]
            e_old.append(x - a)
            e_new.append(x - b)
        old.append(float(np.sqrt(np.mean(np.square(e_old)))))
        new.append(float(np.sqrt(np.mean(np.square(e_new)))))
        lines.append(f"| {key}, {unit} | " + " | ".join(cells) + f" | {old[-1]:.2f} | {new[-1]:.2f} | {new[-1] / max(old[-1], 1e-9):.2f} |")
    score, verdict = refit.score(old, new), refit.verdict(old, new)
    lines += ["", f"**Combined score {score:.2f}: the new model is {verdict}** (below {1 - refit.BAND:.2f} better, above {1 + refit.BAND:.2f} worse; QUESTIONS.md Q59). "
              "A+B is taken without its sign, since a cable twists either way; a turn's time is the firmware's (the app's step, less 0.6 s).", "",
              "Not in the score, for the eye: the right turn took "
              + "; ".join(f"{reals[run]['right turn']:.1f} s in {run} (old model {middle(sims[('old', cable)], 'right turn'):.1f}, new {middle(sims[('new', cable)], 'right turn'):.1f})" for _, run, cable in HELD)
              + f". A+B in the first stand with its sign: {reals[HELD[1][1]]['signed']:+.0f} without the cable; the old model's robots {middle(sims[('old', False)], 'signed'):+.0f}, the new one's {middle(sims[('new', False)], 'signed'):+.0f}.", "",
              "## What the model takes", "", "```json",
              json.dumps({"robot_twist": [m["robot"], test_pattern.ROBOT_TWIST[1]], "cable": [round(m["sd"], 0), round(m["lasts_s"], 0)], "wander_without_cable": [0.0, 0.0]}), "```", "",
              "`robot_twist`: the steady twist of a simulated robot, deg/s2, and its spread from robot to robot (one robot was measured: the spread is a guess that covers the error above). "
              "`cable`: for a simulated run with the USB cable only, sd in deg/s2 and the seconds it lasts. `wander_without_cable`: the twist that wandered in the model "
              "(5 deg/s2 standing, 15 more for every count a tick the wheel rolls) is the cable's too: without it the run stood with both wheels within 1 of zero for a minute, "
              "and simulated robots come nearest to that with none (F4-LOG, step 4). Runs are made without the cable since bench day 7.", "",
              f"`firmware/scripts/test_pattern.py` (`bench_robot`, `cable_pushes`) {'has these numbers' if fits else '**has other numbers**: ' + repr((test_pattern.ROBOT_TWIST, test_pattern.CABLE))}. "
              "`monte_carlo.py`'s robots keep their wider twist (-35 to +45) and their wander: the acceptance campaign stays as hard as a robot with a cable.", "",
              "**What this does not show**: the twist without a cable while the wheel rolls or the robot turns. A run over Bluetooth had no heading until firmware 2.0.4's "
              "fast data, and one run is one run; bench day 8's three will show it.", ""]
    text = "\n".join(lines)
    print(text)
    args.out.write_text(text, "utf-8", newline="\n")
    args.json.write_text(json.dumps({"model": m, "score": score, "verdict": verdict, "measures": dict(zip(MEASURES, zip(old, new))), "real": reals,
                                     "simulated": {f"{model}, {'cable' if cable else 'no cable'}": {k: middle(rows, k) for k in (*MEASURES, "right turn", "signed")} for (model, cable), rows in sims.items() if rows},
                                     "robots": args.robots}, indent=1) + "\n", "utf-8", newline="\n")
    return 0 if fits else 1


if __name__ == "__main__":
    sys.exit(main())
