# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""One line for each run of a recording of the app: what the PC says between two runs of a bench day. Reads a file; nothing here touches a robot.

    python firmware/scripts/run_line.py <recording.jsonl or .jsonl.gz, or the folder they are in: the newest is taken>
    python firmware/scripts/run_line.py <recording> --last        # the last run only
    python firmware/scripts/run_line.py --self-test               # a simulated robot plays the data day's pattern; its recording is read

The recording is the app's own (protocol/recording-format.md), with the open firmware's fast data in it (lines fd, fs and, from 2.1.1, fl). A run is from the
state line that says running to the one that says it no longer is. Told, and nothing judged:
    how long it ran and what ended it (the reason of the last stop frame, and the firmware's own reason if it has one)
    turns     asked for, and how many stood within 5 deg of where they were to go when the next movement was asked for; the seconds they took (middle, most);
              starts a turn: how often the body got going faster than 30 deg/s after 0.2 s of less
    drives    how far the heading swung in them (middle, most), and how fast the wheel got
    wheels    the fastest reaction wheel;   rate: the fastest turning over one frame (question Q64: SF-8 calls a step of 150 deg/s between two readings no sample)
    rocking   in the last 60 s before the stop, sideways and front to back, if the robot stood that long without turning or driving
    lost      frames of fast data that did not arrive
    learned   what the last law frame of the run tells: grip, creep, cost of a stop, the drive motor's strength, steering, tyre
"""

from __future__ import annotations

import argparse
import gzip
import json
import statistics
import sys
from pathlib import Path

TURN = {"turn_left_15": 15, "turn_left_45": 45, "turn_left_90": 90, "turn_right_15": -15, "turn_right_45": -45, "turn_right_90": -90}   # the toolkit's names
DRIVES = ("forward", "back")
NEAR_DEG, QUIET_S = 5.0, 1.0


def read(path: Path) -> list[dict]:
    if path.is_dir():
        files = sorted((p for p in path.iterdir() if p.name.endswith((".jsonl", ".jsonl.gz"))), key=lambda p: p.stat().st_mtime)
        if not files:
            raise SystemExit(f"no recording in {path.name}")
        path = files[-1]
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def at_25(fast: list[dict]) -> list[dict]:
    """Fast rows at 25 a second: as they came, or two of 50 a second joined to one. A row's commands and speeds are means since the row before: at 50 a
    second of 4 of the robot's steps, at 25 of 8. Leaving every second row out keeps the mean of 4, twice the jitter, and such rows "shook" four times as
    often (flight 5: 16 % where it is 4 %). Joined, commands and speeds are the mean of the two and the angles the later row's."""
    out, before = [], None
    for x in fast:
        if x["tick"] % 8 == 0:
            if x.get("every", 8) == 8:
                out.append(x)
            elif before is not None and x["tick"] - before["tick"] == 4:
                out.append({**x, "every": 8, **{k: (x[k] + before[k]) / 2 for k in ("fly_a", "fly_b", "drive", "pwm_a", "pwm_b", "pwm_c") if k in x and k in before}})
        before = x
    return out


def joined(recordings: list[tuple[str, list[dict]]]) -> list[tuple[str, list[dict]]]:
    """Recordings that a lost link cut are one again. From 2.9.1 on a lost link ends no run, but it ends the app's recording: the next one begins with the
    robot still running, and a run lies across several (flight 5's run 2: 2026-12-27-a to -e). A recording whose first state line says "running", and
    whose robot clock (the fast rows' tick) goes on from the one before, is joined to it: its times are moved onto the first one's clock."""
    out: list[tuple[str, list[dict]]] = []
    clock_before = end_before = None
    for name, lines in recordings:
        fast = [x for x in lines if x.get("k") in ("fd", "fs") and "tick" in x]
        clock = statistics.median(x["tick"] * 0.005 - x["t"] for x in fast) if fast else None       # the robot's clock less the recording's
        state = next((x for x in lines if x.get("k") == "state"), {})
        goes_on = (out and clock is not None and clock_before is not None and state.get("running")
                   and 0.0 <= fast[0]["tick"] * 0.005 - end_before < 120.0)
        if goes_on:
            shift = clock - clock_before
            moved = [{**x, "t": x["t"] + shift} if "t" in x else x for x in lines if x.get("k") not in ("recording", "fw")]
            first_name, first = out[-1]
            out[-1] = (first_name + "+" + name, [x for x in first if x.get("k") != "end"] + moved)
        else:
            out.append((name, lines))
            clock_before = clock
        if fast and clock is not None:
            end_before = fast[-1]["tick"] * 0.005
            if not goes_on:
                clock_before = clock
    return out


def turn_of(frame: dict) -> float | None:
    """How far a frame asks the robot to turn, plus to the left; None: it is no turn. The app writes every turn as "turn_by", with the angle in the frame's
    bytes (79 78 10, then tenths of a degree as a signed 16-bit number, high byte first: protocol/recording-format.md); the toolkit names the angle."""
    name = frame.get("name")
    if name in TURN:
        return float(TURN[name])
    if name != "turn_by":
        return None
    try:
        raw = bytes.fromhex(frame.get("hex", "").replace(" ", ""))
    except ValueError:
        return None
    if len(raw) < 5 or raw[:3] != b"\x79\x78\x10":
        return None
    return int.from_bytes(raw[3:5], "big", signed=True) / 10.0


def distance_of(frame: dict) -> int | None:
    """How far a frame asks the robot to drive (2.7.0: 79 78 65, then a signed 16-bit number, high byte first), in quarter turns of the drive wheel, plus
    forward; None: it is no drive by distance."""
    if frame.get("name") not in ("forward_by", "back_by"):
        return None
    try:
        raw = bytes.fromhex(frame.get("hex", "").replace(" ", ""))
    except ValueError:
        return None
    return int.from_bytes(raw[3:5], "big", signed=True) if len(raw) >= 5 and raw[:3] == b"\x79\x78\x65" else None


def runs_of(lines: list[dict]) -> list[tuple[float, float]]:
    out, began = [], None
    for x in lines:
        if x["k"] == "state":
            if x.get("running") and began is None:
                began = x["t"]
            elif not x.get("running") and began is not None:
                out.append((began, x["t"]))
                began = None
    if began is not None:
        out.append((began, lines[-1]["t"]))
    return out


def mid(values: list[float], digits: int = 1) -> str:
    return "-" if not values else f"{statistics.median(values):.{digits}f} (most {max(values):.{digits}f})"


def line_of(lines: list[dict], began: float, ended: float, number: int) -> str:
    inside = [x for x in lines if began - 0.5 <= x["t"] <= ended + 0.5]
    fd = [x for x in inside if x["k"] == "fd" and began <= x["t"] <= ended]
    tx = [x for x in inside if x["k"] == "tx"]
    stop = next((x for x in reversed(tx) if x.get("name") == "stop"), None)
    reason = next((x["reason"] for x in lines if x["k"] == "fs" and ended - 0.5 <= x["t"] <= ended + 3.0 and x.get("reason")), 0)
    said = [f"run {number}: {ended - began:.0f} s, ended by \"{stop.get('why', '?') if stop else 'no stop frame'}\"" + (f", firmware reason {reason}" if reason else "")]
    if len(fd) < 50:
        return said[0] + f"; {len(fd)} frames of fast data: nothing more can be told (was the fast data on?)"
    t = [x["tick"] * 0.005 for x in fd]                       # the robot's own clock
    at = lambda rec_s: min(range(len(fd)), key=lambda i: abs(fd[i]["t"] - rec_s))  # noqa: E731
    yaw = [x["yaw"] for x in fd]

    asked = [(x["t"], turn_of(x)) for x in tx if turn_of(x) is not None and began <= x["t"] <= ended]
    moves = sorted(x["t"] for x in tx if (turn_of(x) is not None or x.get("name") in DRIVES) and began <= x["t"] <= ended)
    took, good, starts = [], 0, []
    for when, deg in asked:
        later = [m for m in moves if m > when + 0.05]
        i, until = at(when), at(min(later[0] if later else ended, when + 60.0))  # until the next movement is asked for
        if abs(yaw[until] - yaw[i] - deg) <= NEAR_DEG:
            good += 1
            there = next((j for j in range(until, i, -1) if abs(yaw[j] - yaw[i] - deg) > NEAR_DEG), i)  # the last frame it was further off
            took.append(t[min(there + 1, until)] - t[i])
        fast, n = False, 0
        for j in range(i, until):                             # starts: the body gets going, after 0.2 s or more in which it turned slower than 30 deg/s
            now = abs(yaw[j + 1] - yaw[j]) > 30.0 * max(t[j + 1] - t[j], 0.005)
            if now and not fast and (j == i or all(abs(yaw[m + 1] - yaw[m]) <= 30.0 * max(t[m + 1] - t[m], 0.005) for m in range(max(i, j - 10), j))):
                n += 1
            fast = now
        starts.append(n)
    if asked:
        said.append(f"turns {good} of {len(asked)} within {NEAR_DEG:.0f} deg, took {mid(took)} s, {statistics.mean(starts):.1f} starts a turn")

    swings, tops, k = [], [], 0
    while k < len(tx):
        if tx[k].get("name") in DRIVES and began <= tx[k]["t"] <= ended:
            name, first = tx[k]["name"], tx[k]["t"]
            while k < len(tx) and tx[k].get("name") == name:
                k += 1
            last = tx[k]["t"] if k < len(tx) else ended
            i, j = at(first), at(min(ended, last + 3.0))
            swings.append(max(abs(y - yaw[i]) for y in yaw[i:j + 1]))
            tops.append(max(abs(x["drive"]) for x in fd[i:j + 1]))
        else:
            k += 1
    if swings:
        said.append(f"drives {len(swings)}: heading swung {mid(swings)} deg, wheel to {max(tops):.0f}")

    rates = [abs(yaw[i + 1] - yaw[i]) / (t[i + 1] - t[i]) for i in range(len(fd) - 1) if 0 < t[i + 1] - t[i] <= 0.045]
    said.append(f"fastest wheel {max(max(abs(x['fly_a']), abs(x['fly_b'])) for x in fd):.0f}, rate {max(rates):.0f} deg/s")
    busy = [when for when, _ in asked] + [x["t"] for x in tx if x.get("name") in DRIVES]
    calm = [x for x in fd if x["t"] >= max([began + 3.0, ended - 60.0, *(b + 8.0 for b in busy if b <= ended)])]
    if len(calm) > 500:
        said.append(f"rocking {statistics.pstdev(x['roll'] for x in calm):.2f} / {statistics.pstdev(x['pitch'] for x in calm):.2f} deg over the last {calm[-1]['t'] - calm[0]['t']:.0f} s")
    said.append(f"lost {sum(x.get('lost', 0) for x in fd)} of {len(fd)} frames")
    law = [x for x in inside if x["k"] == "fl" and began <= x["t"] <= ended]
    if law:
        last = law[-1]
        said.append(f"learned grip {last['grip']:.2f} creep {last['creep']:.2f} stop {last['stop_cost']:.2f} strength {last['strength']:.2f} steering {last['steering']:.1f} tyre {last['tyre']:.1f}")
    else:
        said.append("no law frames (2.1.1 sends them)")
    return "; ".join(said)


def self_test() -> int:
    """A simulated bench robot plays the data day's pattern with the fast data on; what the app's recorder would write of it is read back."""
    root = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(root / "docs" / "research" / "data-pack" / "prep"), str(Path(__file__).resolve().parent)]
    import data_day
    import delay_proof
    import fast_frames
    import monte_carlo
    import numpy as np
    import test_pattern
    from monte_carlo import fwcore, scenario

    delay_proof.prepare(str(fwcore.build()), monte_carlo.SLACK)
    actions, parts, _, end = data_day.plan()
    go = data_day.GO
    p, extra = test_pattern.bench_robot(delay_proof.FIRST)
    ask = [{"at": 3.0, "do": "command", "code": 0x60, "arg": 0}, {"at": 3.2, "do": "command", "code": 0x60, "arg": 0}]
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": "x", "duration_s": end, "robot": {}, "actions": [*ask, {"at": go, "do": "start"}, {"at": go, "do": "hold", "value": False}, *actions]},
                        params=p, roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1], seed=delay_proof.FIRST)
    frames, _, bad = fast_frames.split(bytes(rec.fast), wide=True)  # 3.7.0: the leans in steps of 0.02 deg
    lines = [{"k": "recording", "t": 0, "format": 1, "source": "app"}, {"k": "state", "t": go, "running": True}, {"k": "state", "t": end - 0.01, "running": False},
             {"k": "tx", "t": end - 0.02, "name": "stop", "why": "test pattern done"}]
    lines += [{"k": "fd", "t": r["t"], "tick": r["tick"], "every": r["every"], "roll": r["roll"], "pitch": r["pitch"], "yaw": r["heading"], "fly_a": r["fly_a"], "fly_b": r["fly_b"],
               "drive": r["drive"], "lost": r["gap"]} for r in fast_frames.rows(frames)]
    lines += [{"k": "fl", **{k: v for k, v in x.items() if k != "phase_name"}} for x in fast_frames.law(frames)]
    turning = (np.array(rec.flags) & scenario.FLAG_TURNING) != 0
    turns = 0
    for kind, a, b, what in parts:
        if kind == "drive":
            lines += [{"k": "tx", "t": a + 0.2 * n, "name": "forward" if what > 0 else "back"} for n in range(round((b - a) / 0.2))] + [{"k": "tx", "t": b, "name": "neutral"}]
            continue
        ka, kb = round(a / 0.005), round(b / 0.005)
        begins = np.flatnonzero(np.diff(np.concatenate(([0], turning[ka:kb].astype(int)))) > 0)
        # as the app's recorder writes a turn; every third one by the toolkit's name, which must go on working
        lines += [{"k": "tx", "t": a + i * 0.005, "name": f"turn_{'left' if deg > 0 else 'right'}_{abs(deg)}"} if n % 3 == 2 else
                  {"k": "tx", "t": a + i * 0.005, "name": "turn_by", "hex": (b"\x79\x78\x10" + int(10 * deg).to_bytes(2, "big", signed=True) + b"\x00\x0a\x0d").hex().upper()}
                  for n, (deg, i) in enumerate(zip(what, begins))]
        turns += len(what)
    lines.sort(key=lambda x: x["t"])
    said = line_of(lines, go, end - 0.01, 1)
    print(said)
    wrong = [what for what, bad_ in (("damaged frames", bad), ("the turns", f"turns {turns} of {turns} within" not in said and f"turns {turns - 1} of {turns} within" not in said),
                                     ("the drives", "drives 6:" not in said), ("the law", "learned grip" not in said), ("lost frames", "lost 0 of" not in said)) if bad_]
    print(f"{'FAIL' if wrong else 'ok  '} one line for a run of the data day's pattern{': ' + ', '.join(wrong) if wrong else ''}")
    return 1 if wrong else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("recording", nargs="?", type=Path)
    parser.add_argument("--last", action="store_true", help="the last run only")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if args.recording is None:
        parser.error("a recording, or --self-test")
    lines = read(args.recording)
    runs = runs_of(lines)
    if not runs:
        print("no run in this recording")
    for n, (began, ended) in list(enumerate(runs, 1))[-1 if args.last else 0:]:
        print(line_of(lines, began, ended, n))
    return 0


if __name__ == "__main__":
    sys.exit(main())
