# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F14: everything in the flown runs that is not silk, second by second, in one list.

    python firmware/scripts/not_silk.py [--write]          flights 1 to 5 of the data pack; --write: docs/research/data-pack/results/not-silk.md
    python firmware/scripts/not_silk.py <recording folder> [...]

Every second a robot was on its wheels gets the marks that fit it; a second may have several. The marks:

  shakes        the drive command changes its way by 700 PWM or more at least 6 times in the second (the data pack's shake.py)
  off course    it stands or creeps more than 3 deg off its course, later than a turn's fair time after the course last moved
                (2 s for up to a quarter turn, 3 s for a half, 6 s for a full one); from note 7, so only from 2.5.0 on
  catch         the first seconds: until the drive wheel has rolled its last centimetre to and fro and the heading is within 3 deg of where it then stays
  creeps        nothing is asked, no turn is under way, and the wheel rolls on at 1.5 counts a tick or more (2 cm/s)
  drive waits   a drive by distance was ordered and the wheel does not roll yet, later than 1 s after the order; or it stands in the middle of one
  wheel high    a reaction wheel above 80 (the stop counts from 90)
  turn's wait   a turn that has arrived still holds the next move back: the seconds between its arrival and the app's "the turn is over"

Not seconds but counted: runs that ended early and why, starts that were not taken, frames lost.
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / p) for p in ("firmware/scripts", "docs/research/data-pack/prep", "firmware/tests/model", "firmware/tests")]
import run_line  # noqa: E402

INCOMING = ROOT / "docs/research/data-pack/incoming"
FLIGHTS = {"flight 1 (2.3.0)": [f"2026-12-24-{c}" for c in "abcdefg"], "flight 2 (2.4.0)": [f"2026-12-24-{c}" for c in "hijk"],
           "flight 3 (2.6.1)": ["2026-12-25-a", "2026-12-25-b"], "flight 4 (2.9.0)": ["2026-12-26-a"], "flight 5 (2.9.2)": [f"2026-12-27-{c}" for c in "abcde"],
           "flight 6 (2.9.4)": []}          # the bench session names its recordings here; until then the page has no flight 6
MARKS = ("shakes", "off course", "catch", "creeps", "drive waits", "wheel high", "turn's wait")
OFF_DEG, FAIR = 3.0, ((95.0, 2.0), (185.0, 3.0), (1e9, 6.0))
STICK = ("forward", "back", "forward_left", "forward_right", "back_left", "back_right", "left", "right")
REASONS = {0: "asked", 1: "fell (15 deg)", 2: "battery", 3: "wheel too fast", 4: "wheel's command at its limit", 5: "drive wheel too fast", 7: "link lost", 21: "drive wheel without hold"}


def wrapped(deg: float) -> float:
    return (deg + 180.0) % 360.0 - 180.0


def fair_for(deg: float) -> float:
    return next(s for most, s in FAIR if abs(deg) <= most)


def run_marks(lines: list[dict], began: float, until: float) -> dict | None:
    """One run: its seconds and the marks of each."""
    fast = run_line.at_25([x for x in lines if x["k"] == "fd" and began <= x["t"] < until])   # rows of one rate: two of 50 a second joined to one
    on = [x["t"] for x in fast if x["pwm_a"] or x["pwm_b"] or x["pwm_c"]]
    rows = [x for x in fast if on and on[0] <= x["t"] <= on[-1]]
    if len(rows) < 75:
        return None
    t0, t1 = on[0], on[-1]
    t = np.array([x["t"] - t0 for x in rows])
    col = {k: np.array([x[k] for x in rows], float) for k in ("pwm_c", "drive", "fly_a", "fly_b", "yaw")}
    turned = np.r_[0, (np.sign(col["pwm_c"][1:]) * np.sign(col["pwm_c"][:-1]) < 0) & (np.abs(np.diff(col["pwm_c"])) >= 700)]
    n = int(t[-1])
    marks = {m: np.zeros(n, bool) for m in MARKS}
    speed = np.zeros(n)
    for s in range(n):
        m = (t >= s) & (t < s + 1)
        if m.sum() <= 12:
            continue
        speed[s] = abs(col["drive"][m].mean())
        marks["shakes"][s] = turned[m].sum() >= 6
        marks["wheel high"][s] = max(np.abs(col["fly_a"][m]).max(), np.abs(col["fly_b"][m]).max()) > 80.0
    # what was asked, and when
    tx = [x for x in lines if x["k"] == "tx" and t0 <= x["t"] <= t1]
    notes = [x for x in lines if x["k"] == "fn" and t0 <= x["t"] <= t1]
    events = [x for x in lines if x["k"] == "event" and t0 <= x["t"] <= t1]
    faces = [(x["t"] - t0, x["a"] / 10.0, x["b"] / 10.0) for x in notes if x["what"] == 7]
    busy = np.zeros(n, bool)                                   # a drive by distance or the way home is under way
    for x in tx:
        if x.get("name") in ("forward_by", "back_by", "come_home"):
            done = next((y["t"] for y in notes if y["t"] > x["t"] and y["what"] == (8 if x["name"] == "come_home" else 9)), None)
            nxt = next((y["t"] for y in tx if y["t"] > x["t"] and y.get("name") in ("forward_by", "back_by", "come_home", "turn_by", "stop")), t1)
            a, b = x["t"] - t0, (done if done is not None else nxt) - t0
            busy[int(a):min(n, int(b) + 1)] = True
            if x["name"] != "come_home":                       # the drive's waits: before it rolls, and standing in its middle
                for s in range(int(a) + 1, min(n, int(b))):
                    marks["drive waits"][s] = speed[s] < 2.0
    for x in tx:                                               # a drive by the stick: its frames come every 0.2 to 0.4 s
        if x.get("name") in STICK:
            a = x["t"] - t0
            busy[max(0, int(a - 0.6)):min(n, int(a + 1.6) + 1)] = True
    # the course, from note 7: off it, beyond a turn's fair time
    asked = []                                                 # (t, deg) every time the course moved
    for (ta, _, ca), (tb, _, cb) in zip(faces, faces[1:]):
        if abs(wrapped(cb - ca)) > 1.0:
            asked.append((ta, wrapped(cb - ca)))
    for x in tx:                                               # a full turn moves the course by nothing: the order itself tells
        deg = run_line.turn_of(x)
        if deg is not None and abs(deg) > 185.0:
            asked.append((x["t"] - t0, deg))
    for tf, heading, course in faces:
        s = int(tf)
        if s >= n or speed[s] >= 6.0:
            continue
        last = max(((ta, deg) for ta, deg in asked if ta <= tf), default=None)
        if last is not None and tf - last[0] <= fair_for(last[1]) + 1.0:   # (the note that shows the course's move comes up to a second after the order)
            continue
        if abs(wrapped(heading - course)) > OFF_DEG:
            marks["off course"][s] = True
    # the catch: how long until the wheel has stopped rolling to and fro
    first = t < 8.0
    place = np.cumsum(col["drive"][first]) * 8
    still = next((i for i in range(len(place)) if np.ptp(place[i:i + 38]) < 150.0), len(place))     # 1 cm in 1.5 s
    quiet = float(t[first][min(still, first.sum() - 1)])
    marks["catch"][:min(n, int(np.ceil(quiet)))] = True
    rolled = float(np.abs(np.diff(place[:max(2, still)])).sum()) if still > 1 else 0.0
    marks["catch"][0] = marks["catch"][0] and quiet > 1.0
    # creeping with nothing asked
    turning = np.zeros(n, bool)
    for ta, deg in asked:
        turning[int(ta):min(n, int(ta + fair_for(deg)) + 1)] = True
    for s in range(n):
        marks["creeps"][s] = speed[s] >= 1.5 and not busy[s] and not turning[s] and not marks["catch"][s]
    # the turn's wait: from its arrival to "The turn is over"
    wait_s = 0.0
    for x in tx:
        deg = run_line.turn_of(x)
        if deg is None:
            continue
        over = next((e["t"] for e in events if e["t"] > x["t"] and e.get("msg") == "Turn by angle" and "over" in e.get("detail", "")), None)
        if over is None:
            continue
        m = (t >= x["t"] - t0) & (t <= over - t0)
        if m.sum() < 5:
            continue
        path = (col["yaw"][m] - col["yaw"][m][0]) * (1 if deg > 0 else -1)
        there = next((j for j in range(len(path) - 1, -1, -1) if abs(path[j] - abs(deg)) > OFF_DEG), -1)
        if there + 1 < len(path):
            arrived = t[m][there + 1]
            wait_s += max(0.0, (over - t0) - arrived)
            marks["turn's wait"][int(np.ceil(arrived)):min(n, int(over - t0))] = True
    any_mark = np.zeros(n, bool)
    for k in MARKS:
        if k != "turn's wait":
            any_mark |= marks[k]
    reason = next((x["reason"] for x in lines if x["k"] == "fs" and t1 < x["t"] < t1 + 3.0 and x.get("mode", 1) == 0), 0)
    return {"seconds": n, "marks": {k: int(v.sum()) for k, v in marks.items()}, "any": int(any_mark.sum()), "quiet_after": quiet, "catch_counts": rolled, "turn_wait_s": wait_s,
            "reason": int(reason), "wheel_most": float(max(np.abs(col["fly_a"]).max(), np.abs(col["fly_b"]).max())),
            "off_longest": longest(marks["off course"]), "shake_longest": longest(marks["shakes"])}


def longest(flags) -> int:
    best = now = 0
    for f in flags:
        now = now + 1 if f else 0
        best = max(best, now)
    return best


def flight(folders: list[str]) -> list[dict]:
    out, read = [], []
    for folder in folders:
        path = Path(folder) if Path(folder).exists() else INCOMING / folder
        read.append((Path(folder).name, [json.loads(x) for x in gzip.open(path / "recording.jsonl.gz", "rt", encoding="utf-8")]))
    for name, lines in run_line.joined(read):               # a run that a lost link cut lies across several recordings (flight 5's run 2)
        lines = sorted(lines, key=lambda x: x.get("t", 0.0))
        starts = [x["t"] for x in lines if x["k"] == "tx" and x["name"] == "start"]
        for a, z in zip(starts, [*starts[1:], 1e9]):
            r = run_marks(lines, a, z)
            if r:
                out.append({"folder": name, **r})
    return out


def table(flights: dict) -> list[str]:
    lines = ["| | Runs | Seconds on its wheels | " + " | ".join(MARKS) + " | Any mark but the turn's wait |", "|---|---|---|" + "---|" * (len(MARKS) + 1)]
    for name, runs in flights.items():
        total = sum(r["seconds"] for r in runs)
        cells = [f"{sum(r['marks'][k] for r in runs)} ({100 * sum(r['marks'][k] for r in runs) / max(1, total):.0f} %)" for k in MARKS]
        lines.append(f"| {name} | {len(runs)} | {total} | " + " | ".join(cells) + f" | {sum(r['any'] for r in runs)} ({100 * sum(r['any'] for r in runs) / max(1, total):.0f} %) |")
    return lines


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flights = {"the folders given": flight(args)} if args else {name: flight(folders) for name, folders in FLIGHTS.items() if folders}
    out = ["# What is not silk in the flown runs, second by second", "", "*Written by `firmware/scripts/not_silk.py --write`; do not edit. The marks are defined at the top of that file.*", "",
           "*Rows of 50 a second are joined two to one of 25 (`run_line.at_25`), and recordings that a lost link cut are one run again (`run_line.joined`): flight 5's five are."
           " 18 of the 109 s of flight 5's drive waits are run 2's, whose links were dropped on purpose.*", "",
           *table(flights), ""]
    for name, runs in flights.items():
        out += [f"## {name}, run by run", "", "| Run | Seconds | " + " | ".join(MARKS) + " | Quiet after, s | The catch rolled, cm | Longest off course, s | Longest shake, s | Fastest wheel | Ended |", "|---|---|" + "---|" * (len(MARKS) + 6)]
        for i, r in enumerate(runs, 1):
            out.append(f"| {i} | {r['seconds']} | " + " | ".join(str(r["marks"][k]) for k in MARKS)
                       + f" | {r['quiet_after']:.1f} | {r['catch_counts'] * 0.006652:.1f} | {r['off_longest']} | {r['shake_longest']} | {r['wheel_most']:.0f} | {REASONS.get(r['reason'], r['reason'])} |")
        out.append("")
    text = "\n".join(out)
    print(text)
    if "--write" in sys.argv:
        (ROOT / "docs/research/data-pack/results/not-silk.md").write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
