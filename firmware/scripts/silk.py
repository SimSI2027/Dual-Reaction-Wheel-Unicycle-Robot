# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Smooth as silk, as numbers (the owner's order F9, 2026-12-24): how rough a run was, from what the robot itself recorded.

    python firmware/scripts/silk.py <recording folder> [...]       the black boxes (200 a second) and the fast data of each run in them
    python firmware/scripts/silk.py --self-test

Four figures, each the smaller the smoother. Nothing is smoothed here beyond what the definition says: the picture is the robot's.

  jolt      deg/s2: how hard the body is shaken. The body's angular acceleration front to back, sideways and about the vertical, each over 40 ms
            (angles are stored to 0.01 deg: shorter spans measure the rounding), all three together; its root mean square over the moment, and its peak.
            Standing still on the floor reads 15 to 25 (the rounding's floor is 15); a wall in flight 2 read 5,000 and more.
  steps     PWM: the largest change of a motor's command from one tick to the next (5 ms), reaction wheels (A, B) and drive wheel (C) apart,
            and how many a second were larger than STEP_A (reaction wheels) or STEP_C (drive).
  sway      while it stands, nothing asked for at least 2 s: root mean square of the lean front to back and sideways about their own mean (deg),
            how far the heading wanders (deg, peak to peak in each 4 s), and how fast the drive wheel rocks (counts a tick, root mean square).
  waits     s from the app's command to the body moving (a turn: 3 deg the way asked; a drive: 4 counts a tick). A join that flows has none.

Sweeps for each turn are counted by flight_report.py (its "sweeps"), from the same data.
A moment is one black-box slot: the 1.5 s round a turn, a drive's beginning or a touch, the 2 s of the start, the 3 s before the end.
For a simulated run the same figures are taken from windows of the same lengths round the same events (room.py), with the angles rounded as the box rounds them.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

DT = 0.005
SPAN = 8            # ticks: 40 ms
STEP_A = 300.0      # PWM in one tick
STEP_C = 600.0
STILL = 2.0         # s without a move before and after
ROUND = 0.01        # deg: what the black box keeps of an angle


def jolt(pitch, roll, heading) -> tuple[float, float]:
    """Root mean square and peak of the body's angular acceleration over SPAN ticks, deg/s2."""
    total = None
    for angle in (pitch, roll, heading):
        a = np.round(np.asarray(angle, float) / ROUND) * ROUND
        if len(a) < 2 * SPAN + 1:
            return 0.0, 0.0
        acc = (a[2 * SPAN:] - 2 * a[SPAN:-SPAN] + a[:-2 * SPAN]) / (SPAN * DT) ** 2
        total = acc ** 2 if total is None else total + acc ** 2
    size = np.sqrt(total)
    return float(np.sqrt(np.mean(size ** 2))), float(size.max())


def steps(pwm_a, pwm_b, pwm_c) -> dict:
    """The largest tick-to-tick change of the commands, and how many a second were large."""
    a, b, c = (np.abs(np.diff(np.asarray(x, float))) for x in (pwm_a, pwm_b, pwm_c))
    seconds = max(DT, len(a) * DT)
    return {"step_ab": float(max(a.max(initial=0), b.max(initial=0))), "step_c": float(c.max(initial=0)),
            "steps_ab_s": float(((a > STEP_A).sum() + (b > STEP_A).sum()) / seconds), "steps_c_s": float((c > STEP_C).sum() / seconds)}


def moment(rows: list[dict]) -> dict:
    """The figures of one stretch of 200 rows a second: dicts with roll, pitch, heading, pwm_a, pwm_b, pwm_c. Only the rows with the motors on count."""
    on = [r for r in rows if r.get("running", True)]
    if len(on) < 2 * SPAN + 2:
        return {"jolt": 0.0, "jolt_peak": 0.0, "step_ab": 0.0, "step_c": 0.0, "steps_ab_s": 0.0, "steps_c_s": 0.0, "seconds": 0.0}
    rms, peak = jolt([r["pitch"] for r in on], [r["roll"] for r in on], [r["heading"] for r in on])
    return {"jolt": rms, "jolt_peak": peak, **steps([r["pwm_a"] for r in on], [r["pwm_b"] for r in on], [r["pwm_c"] for r in on]), "seconds": len(on) * DT}


def sway(t, pitch, roll, yaw, drive, moves: list[tuple[float, float]], began: float, ended: float) -> dict:
    """Standing: every stretch of the run at least STILL s from any move (moves: (from, until) of each), in pieces of 4 s."""
    t, pitch, roll, yaw, drive = (np.asarray(x, float) for x in (t, pitch, roll, yaw, drive))
    busy = np.zeros(len(t), bool)
    for a, b in moves:
        busy |= (t > a - STILL) & (t < b + STILL)
    busy |= (t < began + STILL) | (t > ended - STILL)
    lean, wander, rocks, seconds = [], [], [], 0.0
    i = 0
    while i < len(t):
        if busy[i]:
            i += 1
            continue
        j = i
        while j < len(t) and not busy[j] and t[j] - t[i] < 4.0:
            j += 1
        if t[j - 1] - t[i] >= 2.0:
            lean.append(math.hypot(float(np.std(pitch[i:j])), float(np.std(roll[i:j]))))
            wander.append(float(np.ptp(yaw[i:j])))
            rocks.append(float(np.sqrt(np.mean(drive[i:j] ** 2))))
            seconds += t[j - 1] - t[i]
        i = j
    if not lean:
        return {"sway": None, "wander": None, "rocks": None, "stood_s": 0.0}
    return {"sway": float(np.median(lean)), "wander": float(np.median(wander)), "rocks": float(np.median(rocks)), "stood_s": seconds}


def waits(moves: list[dict], t, yaw, drive) -> dict:
    """moves: {"t": when it was asked, "kind": "turn" or "drive", "deg": asked (turn), "way": +1 or -1 (drive)}. The seconds until the body answered, each kind's median."""
    t, yaw, drive = (np.asarray(x, float) for x in (t, yaw, drive))
    out: dict = {"turn": [], "drive": []}
    for m in moves:
        i = int(np.searchsorted(t, m["t"]))
        if i >= len(t):
            continue
        j = min(len(t), int(np.searchsorted(t, m["t"] + 12.0)))
        if m["kind"] == "turn":
            way = 1.0 if m["deg"] > 0 else -1.0
            moved = np.nonzero(way * (yaw[i:j] - yaw[i]) > 3.0)[0]
        else:
            moved = np.nonzero(m["way"] * drive[i:j] >= 4.0)[0]
        if len(moved):
            out[m["kind"]].append(float(t[i + moved[0]] - m["t"]))
    return {"wait_turn": float(np.median(out["turn"])) if out["turn"] else None, "wait_drive": float(np.median(out["drive"])) if out["drive"] else None,
            "turns": len(out["turn"]), "drives": len(out["drive"])}


def gather(figures: list[dict]) -> dict:
    """Many moments or runs as one line: the median of each figure, and the worst jolt."""
    out = {}
    for key in ("jolt", "jolt_peak", "step_ab", "step_c", "steps_ab_s", "steps_c_s", "sway", "wander", "rocks", "wait_turn", "wait_drive"):
        values = [f[key] for f in figures if f.get(key) is not None]
        if values:
            out[key] = float(np.median(values))
    peaks = [f["jolt_peak"] for f in figures if f.get("jolt_peak") is not None]
    if peaks:
        out["jolt_worst"] = float(max(peaks))
    out["n"] = len(figures)
    return out


def line(name: str, f: dict) -> str:
    def v(key, digits=0):
        return "-" if f.get(key) is None else f"{f[key]:.{digits}f}"
    return (f"{name:34s} jolt {v('jolt'):>5s} (peak {v('jolt_peak'):>6s})  steps A/B {v('step_ab'):>5s} ({v('steps_ab_s', 1)}/s)  C {v('step_c'):>5s} ({v('steps_c_s', 1)}/s)"
            + (f"  sway {v('sway', 2)} deg, heading {v('wander', 1)} deg, wheel {v('rocks', 1)}" if "sway" in f else "")
            + (f"  waits: turn {v('wait_turn', 1)} s, drive {v('wait_drive', 1)} s" if "wait_turn" in f or "wait_drive" in f else ""))


def recording(folder: Path) -> list[dict]:
    """Every run of one recording: its black-box moments, its standing, its waits."""
    import flight_report
    import run_line

    with gzip.open(folder / "recording.jsonl.gz", "rt", encoding="utf-8") as f:
        return of_lines(folder.name, [json.loads(x) for x in f if x.strip()])


def spans_of(lines: list[dict], began: float, ended: float) -> list[tuple[float, float]]:
    """When a run is busy with a move: (from, until) of each. F11: until flight 3 a move was busy until the next one was asked, so the only standing
    that counted was the first seconds after the hands, before the first move (FLIGHT-3-LOG: 0.58 deg where the middle of a run has 0.34). Now a turn is
    busy until it stood within 5 deg of its aim for good (flight_report.measure, at least a second; one that never arrived: until the next order), a
    drive until 2 s after its last frame, and "Come home" from its order until the robot said it was there (note 8), or the run ended. sway() keeps
    STILL s away from each."""
    import flight_report

    fd, fn = [x for x in lines if x["k"] == "fd" and began <= x["t"] <= ended], [x for x in lines if x["k"] == "fn"]
    out = []
    for move in flight_report.moves_of(lines, began, ended):
        if move["kind"] == "turn":
            m = flight_report.measure(move, fd, fn)
            until = move["t"] + max(1.0, m["took"] + 0.5) if m and m.get("took") is not None else move["until"]
        elif move["kind"] == "distance":                         # flight 4 on: until the robot said it was there (note 9), or that a wall was
            until = move["held"] + 0.5
        else:
            until = move["held"] + 2.0
        out.append((move["t"], min(until, move["until"])))
    for x in lines:
        if x["k"] == "tx" and began <= x["t"] <= ended and x.get("name") == "come_home":
            out.append((x["t"], next((y["t"] for y in fn if y["t"] > x["t"] and y["what"] == 8), ended)))
    return out


def of_lines(name: str, lines: list[dict]) -> list[dict]:
    """The same of a recording that is already read (flight_report.py)."""
    import flight_report
    import run_line

    runs, out = run_line.runs_of(lines), []
    for k, (began, ended) in enumerate(runs):
        until = runs[k + 1][0] if k + 1 < len(runs) else 1e18
        fd = [x for x in lines if x["k"] == "fd" and began <= x["t"] <= ended]
        if len(fd) < 50:
            continue
        moves = flight_report.moves_of(lines, began, ended)
        spans = spans_of(lines, began, ended)
        t, yaw = [x["t"] for x in fd], np.degrees(np.unwrap(np.radians([x["yaw"] for x in fd])))
        asked = [{"t": m["t"], "kind": "turn", "deg": m["deg"]} if m["kind"] == "turn" else {"t": m["t"], "kind": "drive", "way": 1 if "forward" in m.get("name", "forward") else -1}
                 for m in moves if m["kind"] in ("turn", "drive", "curve", "distance")]
        run = {"name": f"{name} run {k + 1}", "seconds": ended - began, "moments": [],
               **sway(t, [x["pitch"] for x in fd], [x["roll"] for x in fd], yaw, [x["drive"] for x in fd], spans, began, ended),
               **waits(asked, t, yaw, [x["drive"] for x in fd])}
        for slot in flight_report.box_of(lines, ended, until):
            if slot.get("whole") and slot.get("rows"):
                run["moments"].append({"kind": slot["kind_name"], "slot": slot["slot"], "laws": (slot["turn_law"], slot["drive_law"]), "reason": slot["reason"],
                                       "at": slot["last_tick"] * DT, **moment(slot["rows"])})
        out.append(run)
    return out


def self_test() -> int:
    t = np.arange(0, 3, DT)
    still = jolt(0.02 * np.sin(2 * math.pi * 0.5 * t), np.zeros(len(t)), np.zeros(len(t)))
    kicked = jolt(np.where(t > 1.5, 200.0 * (t - 1.5), 0.0), np.zeros(len(t)), np.zeros(len(t)))   # 200 deg/s from one tick to the next
    s = steps([0, 0, 400, 400], [0, 0, 0, 0], [0, 700, 0, 0])
    w = waits([{"t": 1.0, "kind": "turn", "deg": 90}, {"t": 1.0, "kind": "drive", "way": 1}], t, np.where(t > 1.4, 10.0, 0.0), np.where(t > 2.0, 5.0, 0.0))
    stood = sway(np.arange(0, 20, 0.04), 0.1 * np.sin(np.arange(0, 20, 0.04)), np.zeros(500), np.zeros(500), np.zeros(500), [(8.0, 9.0)], 0.0, 20.0)
    ok = (still[1] < 40.0 and 4000.0 < kicked[1] < 6000.0 and s["step_ab"] == 400.0 and s["step_c"] == 700.0 and abs(w["wait_turn"] - 0.405) < 0.01
          and abs(w["wait_drive"] - 1.005) < 0.01 and stood["sway"] is not None and 0.02 < stood["sway"] < 0.1 and stood["stood_s"] > 6.0)
    print("silk.py self-test:", "passed" if ok else "FAILED", still, kicked, s, w, stood)
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folders", nargs="*", type=Path)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--json", type=Path, help="write the figures there")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    runs = [r for folder in args.folders for r in recording(folder)]
    moments = []
    for r in runs:
        print(line(r["name"] + f" ({r['seconds']:.0f} s)", {**gather(r["moments"]), **{k: r[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")}}))
        for m in r["moments"]:
            moments.append({**m, "run": r["name"]})
            print(line(f"    {m['kind']} at {m['at']:.1f} s, laws {m['laws'][0]}{m['laws'][1]}", m))
    by_kind: dict = {}
    for m in moments:
        by_kind.setdefault(m["kind"], []).append(m)
    print()
    for kind, ms in sorted(by_kind.items()):
        print(line(f"all {len(ms)} moments: {kind}", gather(ms)))
    print(line(f"all {len(runs)} runs", gather([{**{k: r[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")}} for r in runs])))
    rough = sorted((m for m in moments if m["kind"] not in ("end", "bump")), key=lambda m: -m["jolt_peak"])[:5]
    print("\nthe roughest moments that were no crash and no wall:")
    for m in rough:
        print(line(f"  {m['run']}, {m['kind']} at {m['at']:.1f} s", m))
    if args.json:
        args.json.write_text(json.dumps({"runs": runs, "by_kind": {k: gather(v) for k, v in by_kind.items()},
                                         "all": gather([{k: r[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")} for r in runs])}, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
