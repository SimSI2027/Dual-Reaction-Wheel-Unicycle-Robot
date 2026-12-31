# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""One page after a flight: what the robot did against the prediction, which law won, what to change next. Reads files; nothing here touches a robot.

    python firmware/scripts/flight_report.py <the app's recordings folder, or recordings>     # a folder: every recording of its newest day
    python firmware/scripts/flight_report.py <...> --out <a file for the page>
    python firmware/scripts/flight_report.py --self-test      # a simulated robot flies a short flight; its recording is read

The recordings are the app's own (protocol/recording-format.md) of open firmware 2.3.0 or later: the frames sent (`tx`: which law was chosen, each turn, each
drive), the fast data at 50 a second (`fd`), what the law told (`fn`: a wall felt, wheels used up), and the black box fetched after each run (`bb`: every
control step of the catch, of one turn and one drive of each law, of a wall, and of the last seconds before the motors went off).
The predictions are the same figures, made by the same code, of simulated robots that play the flight's patterns as the app does
(motion.py --flight; docs/firmware/figures/flight-<n>-predictions.json, the flight the recording's firmware was made for: 2.3.0 flight 1, 2.4.0 flight 2,
2.5.0 flight 3). The laws are called what that version calls them (versions.LAWS). From 2.5.0 on the page also has **home** (where the robot counts
itself from the place it was let go in, and what "Come home" left: notes 6 to 8) and **silk** (silk.py's smoothness figures of each run, beside what
room.py predicts in the owner's room and what flight 2 measured). From flight 4 on: **the seconds that shake** (as docs/research/data-pack/scripts/shake.py
counts them), **half and full turns, left and right apart**, **drives by distance** (command 65: asked, driven, waited for), and, for 2.9.1, flight 5's forecast
(FLIGHT-5.md; docs/firmware/figures/flight-5-predictions.json).

A turn is judged from the frame that asks for it to the next movement asked for; a drive from its first frame to the next movement.
    turns    seconds until it stood within 5 deg for good; how far it first went the wrong way; how far beyond; sweeps; the fastest reaction wheel
    drives   metres, top speed (the mean of half a second), how far the heading moved, what ended it (the stick, a wall, wheels used up)
    curves   metres and degrees turned
    the box  at 200 a second: when a turn's body first moved the right way and how far it went the wrong way before; a wall: the speed it was met with,
             how long until the drive let go; a stop: where the robot was 2.5 s, 1 s and 0 s before the motors went off
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "docs" / "research" / "data-pack" / "prep"), str(Path(__file__).resolve().parent)]
import fast_frames  # noqa: E402
import gyro  # noqa: E402
import run_line  # noqa: E402

import versions  # noqa: E402

FIGURES = ROOT / "docs" / "firmware" / "figures"
M = 6.652e-5
QUARTER = 780 * M                # m: one quarter turn of the drive wheel, the unit of a drive by distance (PR-25)
TURN_NAMES, DRIVE_NAMES = versions.laws(None)        # page() takes those of the version that flew
STRAIGHT = {"forward": 1, "back": -1}
CURVES = {"forward_left": (1, 1), "forward_right": (1, -1), "back_left": (-1, 1), "back_right": (-1, -1)}
NEAR_DEG = 5.0
CLEAN_S, CLEAN_WRONG = 2.0, 4.0   # a clean turn (FLIGHT-3-LOG): it stood within NEAR_DEG of its aim in so many seconds, in one movement, with less than so many degrees the wrong way
ROOMS = ((None, -10.0, "room: spent -10 or less"), (-10.0, 10.0, "near rest: -10 to 10"), (10.0, 25.0, "spent 10 to 25"), (25.0, None, "spent more than 25"))
REASONS = {0: "a stop that was asked for", 1: "it fell (15 deg)", 2: "the battery", 3: "a reaction wheel too fast", 4: "a reaction wheel's command at its limit",
           5: "the drive wheel too fast", 6: "the drive's command at its limit", 7: "the link was lost", 8: "the sensor", 9: "the watchdog", 10: "a control step late",
           11: "held too long, or a wheel lost in the hand", 20: "start not taken: too far from upright", 21: "start not taken: moving too fast",
           22: "start not taken: a wheel turns", 23: "start not taken: the battery", 26: "start not taken: no link"}       # fw_defs.h


def med(values, digits: int = 1) -> str:
    values = [v for v in values if v is not None]
    return "-" if not values else f"{statistics.median(values):.{digits}f}"


def moves_of(lines: list[dict], began: float, ended: float) -> list[dict]:
    """The movements asked for in a run, in order, each with the laws in use and the seconds it has until the next one."""
    out, laws, last_name = [], (0, 0), None
    for x in (x for x in lines if x["k"] == "tx" and began <= x["t"] <= ended):
        name = x.get("name", "")
        if name.startswith("law_") and len(name) == 6 and name[4:].isdigit():
            laws = (int(name[4]), int(name[5]))
        deg = run_line.turn_of(x)
        if deg is not None:
            out.append({"kind": "turn", "deg": deg, "t": x["t"], "laws": laws})
        elif (name in STRAIGHT or name in CURVES) and name != last_name:
            out.append({"kind": "drive" if name in STRAIGHT else "curve", "name": name, "t": x["t"], "held": x["t"], "laws": laws})
        quarters = run_line.distance_of(x)
        if quarters is not None:
            before = out[-1] if out else None
            if before and before["kind"] == "distance" and before["quarters"] == quarters and x["t"] - before["t"] < 6.0 and not over_at(lines, before["t"], x["t"]):
                before["t"] = x["t"]                          # not taken the first time (it still rolled): asked again
            else:
                out.append({"kind": "distance", "name": name, "quarters": quarters, "t": x["t"], "held": x["t"], "laws": laws})
        if out and out[-1]["kind"] not in ("turn", "distance") and last_name == out[-1]["name"]:
            out[-1]["held"] = x["t"]                          # held until the first frame that is another, or its own last
        last_name = name
    homes = [x["t"] for x in lines if x["k"] == "tx" and began <= x["t"] <= ended and x.get("name") == "come_home"]
    for a, b in zip(out, [*out[1:], {"t": ended}]):
        a["until"] = b["t"]
        if a["kind"] == "distance":
            a["held"] = over_at(lines, a["t"], b["t"]) or b["t"]    # when the robot said that it was there
        a["home_next"] = any(a["t"] <= h < b["t"] for h in homes)   # "Come home" begins in this move's time: by_room() leaves such a turn out
    return out


THERE, WALLED = 9, (2, 10)       # the robot's notes: a drive by distance went as ordered; a wall ended it


def over_at(lines: list[dict], asked: float, until: float) -> float | None:
    """When the robot told the end of a drive by distance: there, at a wall, or with its reaction wheels used up. None: it did not."""
    return next((x["t"] for x in lines if x["k"] == "fn" and asked < x["t"] <= until and x["what"] in (THERE, *WALLED, 5)), None)


def measure(move: dict, fd: list[dict], fn: list[dict]) -> dict | None:
    rows = [x for x in fd if move["t"] - 0.05 <= x["t"] <= move["until"]]
    if len(rows) < 10:
        return None
    t0 = rows[0]["tick"]
    t = [(x["tick"] - t0) * 0.005 for x in rows]
    yaw = [x["yaw"] - rows[0]["yaw"] for x in rows]
    wheel = max(max(abs(x["fly_a"]), abs(x["fly_b"])) for x in rows)
    out = {**move, "wheel": wheel, "n": len(rows)}
    if move["kind"] == "turn":
        way = 1 if move["deg"] > 0 else -1
        # From 2.9.2 on a half turn may go the other way round (the way its wheels can pay for): it ends facing the same way, and is measured the way it went.
        other = abs(move["deg"]) == 180 and yaw[-1] * way < -90.0
        way = -way if other else way
        path = [y * way for y in yaw]
        off = [abs(p - abs(move["deg"])) for p in path]
        arrived = off[-1] <= NEAR_DEG
        there = next((j for j in range(len(off) - 1, -1, -1) if off[j] > NEAR_DEG), -1)
        rate = [(path[j + 1] - path[j]) / max(t[j + 1] - t[j], 0.005) for j in range(len(path) - 1)]
        fast = [abs(r) > 30.0 for r in rate]
        sweeps = sum(1 for j, f in enumerate(fast) if f and not any(fast[max(0, j - 10):j]))
        out.update(arrived=arrived, took=t[min(there + 1, len(t) - 1)] if arrived else None, wrong_way=max(0.0, -min(path)), over=max(path) - abs(move["deg"]),
                   off=path[-1] - abs(move["deg"]), sweeps=sweeps)
        # F11 (flight 3): what decides a turn is the room its reaction wheels have. A sweep to the left takes A + B down, one to the right up: "spent" is the
        # mean of A and B, when the turn was asked, on the side this sweep takes them to (+: they already run that way; -: they run the other way and have room).
        out.update(spent=-way * (rows[0]["fly_a"] + rows[0]["fly_b"]) / 2.0, wait=next((t[j] for j, p in enumerate(path) if p > 3.0), None))
        out["other_way"] = bool(other)
        out["clean"] = bool(arrived and out["took"] <= CLEAN_S and sweeps == 1 and out["wrong_way"] < CLEAN_WRONG)
        return out
    metres = [0.0]
    for x in rows[1:]:
        metres.append(metres[-1] + x["drive"] * x["every"] * M)
    if move["kind"] == "distance":
        told = [x for x in fn if move["t"] < x["t"] <= move["until"]]
        way, asked = 1 if move["quarters"] > 0 else -1, abs(move["quarters"]) * QUARTER
        k = next((j for j, x in enumerate(rows) if x["t"] >= move["held"]), len(rows) - 1)
        sets_out = next((j for j, m in enumerate(metres) if way * m > 0.03), None)
        speed = [abs(metres[min(j + 25, k)] - metres[j]) / max(t[min(j + 25, k)] - t[j], 0.1) for j in range(max(1, k - 25))]
        inside = yaw[sets_out or 0:k + 1] or [0.0]
        said = next((x["a"] for x in told if x["what"] == THERE), None)       # mm from where it set out, by the robot's own count: the wait before it is not in it
        out.update(asked_m=asked, m=way * metres[k], off_cm=100.0 * (way * metres[k] - asked) if said is None else abs(said) / 10.0 - 100.0 * asked, took=move["held"] - move["t"], wait=None if sets_out is None else t[sets_out],
                   top=max(speed, default=0.0), heading=max(inside) - min(inside), said_mm=said,
                   ended="there" if any(x["what"] == THERE for x in told) else "a wall" if any(x["what"] in WALLED for x in told) else "wheels used up" if any(x["what"] == 5 for x in told) else "not told")
        return out
    speed = [abs(metres[min(j + 25, len(metres) - 1)] - metres[j]) / max(t[min(j + 25, len(t) - 1)] - t[j], 0.1) for j in range(max(1, len(metres) - 25))]
    told = sorted({x["what"] for x in fn if move["t"] <= x["t"] <= move["until"]})
    out.update(m=abs(metres[-1]), top=max(speed), heading=max(yaw) - min(yaw), turned=yaw[-1], held=move["held"] - move["t"], told=told,
               ended="a wall" if 2 in told else "wheels used up" if 5 in told else "the stick")
    return out


def by_room(turns: list[dict]) -> list[dict]:
    """Quarter turns by the room their reaction wheels had (flight 3's log, its first table). A turn in whose time "Come home" begins is left out."""
    middle = lambda values: statistics.median(values) if values else None  # noqa: E731
    quarter = [m for m in turns if abs(m["deg"]) == 90 and not m.get("home_next") and "spent" in m]
    out = []
    for low, high, name in ROOMS:
        mine = [m for m in quarter if (low is None or m["spent"] > low) and (high is None or m["spent"] <= high)]
        out.append({"room": name, "turns": len(mine), "clean": sum(m["clean"] for m in mine), "took": middle([m["took"] for m in mine if m["took"] is not None]),
                    "arrived": sum(m["arrived"] for m in mine), "wait": middle([m["wait"] for m in mine if m["wait"] is not None]),
                    "wrong_way": middle([m["wrong_way"] for m in mine]), "wrong_way_worst": max((m["wrong_way"] for m in mine), default=None),
                    "over": middle([m["over"] for m in mine]), "sweeps": statistics.mean([m["sweeps"] for m in mine]) if mine else None})
    return out


def room_table(rows: list[dict], head: str = "Wheels when the turn was asked") -> list[str]:
    show = lambda v, digits=1: "-" if v is None else f"{v:.{digits}f}"  # noqa: E731
    out = [f"| {head} | Turns | Clean | Seconds | Wait | Wrong way first, middle (worst) | Beyond | Sweeps |", "|---|---|---|---|---|---|---|---|"]
    out += [f"| {r['room']} | {r['turns']} | {r['clean']} | {show(r['took'])} | {show(r['wait'], 2)} | {show(r['wrong_way'])} ({show(r['wrong_way_worst'], 0)}) | {show(r['over'])} | {show(r['sweeps'], 2)} |"
            for r in rows]
    total, clean = sum(r["turns"] for r in rows), sum(r["clean"] for r in rows)
    return out + [f"| all | {total} | {clean}{f' ({100 * clean / total:.0f} %)' if total else ''} | | | | | |"]


def by_distance(moves: list[dict]) -> list[dict]:
    """Drives by distance, by their driving law and how far was asked: what flight 4 flew in its laps and against its wall."""
    middle = lambda values: statistics.median(values) if values else None  # noqa: E731
    out = []
    for law, quarters in sorted({(m["laws"][1], m["quarters"]) for m in moves}):
        mine = [m for m in moves if (m["laws"][1], m["quarters"]) == (law, quarters)]
        there = [m for m in mine if m["ended"] == "there"]
        ends: dict = defaultdict(int)
        for m in mine:
            ends[m["ended"]] += 1
        out.append({"law": law, "quarters": quarters, "asked_m": quarters * QUARTER, "n": len(mine), "ended": dict(ends), "off_cm": middle([m["off_cm"] for m in there]),
                    "off_worst_cm": max((abs(m["off_cm"]) for m in there), default=None), "took": middle([m["took"] for m in there]), "wait": middle([m["wait"] for m in mine if m["wait"] is not None]),
                    "wait_worst": max((m["wait"] for m in mine if m["wait"] is not None), default=None), "top": middle([m["top"] for m in mine]), "heading": middle([m["heading"] for m in mine])})
    return out


def by_side(turns: list[dict]) -> list[dict]:
    """Half and full turns, left and right apart: the room that a drive forward leaves the wheels lies on one side (flight 4)."""
    middle = lambda values: statistics.median(values) if values else None  # noqa: E731
    out = []
    for deg in sorted({m["deg"] for m in turns if abs(m["deg"]) >= 180}, key=lambda d: (abs(d), -d)):
        mine = [m for m in turns if m["deg"] == deg]
        took = [m["took"] for m in mine if m["took"] is not None]
        out.append({"deg": deg, "n": len(mine), "arrived": sum(m["arrived"] for m in mine), "in_2_5": sum(x <= 2.5 for x in took), "in_3": sum(x <= 3.0 for x in took), "took": middle(took), "worst": max(took, default=None),
                    "spent": middle([m["spent"] for m in mine]), "wheel": max(m["wheel"] for m in mine), "sweeps": statistics.mean([m["sweeps"] for m in mine])})
    return out


def shaking(fd: list[dict], began: float) -> dict:
    """The seconds of a run in which it shakes, as docs/research/data-pack/scripts/shake.py counts them: {where: [shook, of]}."""
    sys.path.insert(0, str(ROOT / "docs" / "research" / "data-pack" / "scripts"))
    import shake
    out: dict = {}
    shake.seconds_that_shake(run_line.at_25(fd), began, out)        # at 50 a second two rows are joined: every second one left out shook four times as often
    return {where: [int(a), int(b)] for where, (a, b) in out.items()}


def box_of(lines: list[dict], began: float, until: float) -> list[dict]:
    frames = []
    for x in lines:
        if x["k"] == "bb" and began <= x["t"] <= until:
            try:
                f = fast_frames.decode(bytes.fromhex(x["hex"].replace(" ", "")))
            except ValueError:
                f = None
            if f:
                frames.append(f)
    best: dict = {}
    for slot in fast_frames.box(frames):                    # a second fetch brings the same slots again: keep a whole one
        if slot["whole"] or slot["slot"] not in best:
            best[slot["slot"]] = slot
    return [best[k] for k in sorted(best)]


def box_lines(slots: list[dict]) -> tuple[list[str], dict]:
    """What the slots tell at 200 a second, as lines for the page, and figures by (kind, law)."""
    said, figures = [], defaultdict(list)
    for s in slots:
        if not s["whole"]:
            said.append(f"slot {s['slot']} ({s['kind_name']}): did not arrive whole")
            continue
        rows, at = s["rows"], min(s["before"], max(0, len(s["rows"]) - 1))
        if not rows:
            continue
        if s["kind_name"] == "turn":
            to_go = next((r["to_go"] for r in rows[at:] if r["to_go"]), 0)
            way = 1 if to_go > 0 else -1
            path = [(r["heading"] - rows[at]["heading"]) * way for r in rows[at:]]
            first = next((k for k in range(len(path) - 10) if path[k + 10] - path[k] > 1.5), None)          # 30 deg/s over 50 ms, the right way
            wrong = max(0.0, -min(path[:(first or len(path)) + 1]))
            rate = max((path[k + 10] - path[k]) / 0.05 for k in range(max(1, len(path) - 10)))
            figures["turn", s["variant"]].append({"first_s": None if first is None else first * 0.005, "wrong_way": wrong, "rate": rate})
            said.append(f"turn, law {s['variant']}: the body goes the right way {'never in this second' if first is None else f'{first * 0.005:.2f} s'} after the sweep begins,"
                        f" {wrong:.1f} deg the wrong way before, fastest {rate:.0f} deg/s")
        elif s["kind_name"] == "bump":
            way = 1 if sum(r["drive"] for r in rows[:at + 1]) >= 0 else -1
            met = max((sum(r["drive"] for r in rows[k:k + 20]) * way / 20 for k in range(max(1, at - 20))), default=0.0) * 200 * M   # the fastest fifth of a second before
            back = next((k for k in range(len(rows) - at - 10) if sum(r["drive"] for r in rows[at + k:at + k + 10]) * way < 0), None)
            tip = max(abs(r["pitch"] - rows[0]["pitch"]) for r in rows[at:])
            figures["bump", s["variant"]].append({"speed": met, "tip": tip})
            said.append(f"wall, driving law {s['variant']}: came at {met:.2f} m/s, pitched {tip:.1f} deg,"
                        f" the wheel {'did not turn back in this second' if back is None else f'turned back {back * 0.005:.2f} s after the wall was felt'}")
        elif s["kind_name"] == "drive":
            top = max(abs(r["drive"]) for r in rows)
            sway = max(r["pitch"] for r in rows) - min(r["pitch"] for r in rows)
            said.append(f"drive begins, law {s['variant']}: front to back {sway:.1f} deg in its first second, wheel to {top * 200 * M:.2f} m/s")
        elif s["kind_name"] == "link":
            lean = max(abs(r["roll"] - rows[at]["roll"]) for r in rows[at:]), max(abs(r["pitch"] - rows[at]["pitch"]) for r in rows[at:])
            stood = next((k for k in range(len(rows) - at - 20) if all(abs(r["drive"]) <= 1 for r in rows[at + k:at + k + 20])), None)
            said.append(f"link lost while it moved: {lean[0]:.1f} deg sideways and {lean[1]:.1f} deg front to back in the second after its order was ended, the drive wheel "
                        f"{'still turning at its end' if stood is None else f'still after {stood * 0.005:.2f} s'}, wheels {rows[at]['fly_a']:.0f}/{rows[at]['fly_b']:.0f} to {rows[-1]['fly_a']:.0f}/{rows[-1]['fly_b']:.0f}")
        elif s["kind_name"] == "catch":
            lean = max(abs(r["roll"] - rows[-1]["roll"]) for r in rows), max(abs(r["pitch"] - rows[-1]["pitch"]) for r in rows)
            said.append(f"catch: {lean[0]:.1f} deg sideways and {lean[1]:.1f} deg front to back from where it then stood, wheels to "
                        f"{max(max(abs(r['fly_a']), abs(r['fly_b'])) for r in rows):.0f}")
        elif s["kind_name"] == "end":
            off = max(0, len(rows) - 101)                    # the motors went off 100 records before the last
            at_ = lambda k: rows[max(0, off - k)]            # noqa: E731
            said.append(f"end (reason {s['reason']}: {REASONS.get(s['reason'], 'see fw_defs.h')}): "
                        + "; ".join(f"{k * 0.005:.1f} s before: roll {at_(k)['roll']:.1f} pitch {at_(k)['pitch']:.1f} wheels {at_(k)['fly_a']:.0f}/{at_(k)['fly_b']:.0f} drive {at_(k)['drive']}"
                                    for k in (500, 200, 0)))
    return said, figures


def judge(what: str, got: float | None, said: float | None, smaller_is_better: bool, floor: float) -> str:
    if said is None and got is not None:
        return f"| {what} | - | {got:.1f} | not foretold |"
    if got is None or said is None:
        return f"| {what} | {'-' if said is None else f'{said:.1f}'} | {'-' if got is None else f'{got:.1f}'} | no data |"
    room = max(floor, 0.3 * abs(said))
    verdict = "as predicted" if abs(got - said) <= room else "better" if (got < said) == smaller_is_better else "worse"
    return f"| {what} | {said:.1f} | {got:.1f} | {verdict} |"


def summary(turns: dict, drives: dict, curves: dict) -> dict:
    """The figures of a flight, by law: what the page tells, and what motion.py predicts with the same code on simulated robots."""
    out: dict = {"turns": {}, "drives": {}, "curves": {}}
    middle = lambda values: statistics.median(values) if values else None  # noqa: E731
    for law, every in turns.items():
        quarter = [m for m in every if abs(m["deg"]) == 90]
        out["turns"][str(law)] = {"took": middle([m["took"] for m in quarter if m["took"] is not None]), "wrong_way": middle([m["wrong_way"] for m in quarter]),
                                  "over": middle([m["over"] for m in quarter]), "sweeps": statistics.mean([m["sweeps"] for m in quarter]) if quarter else None,
                                  "arrived": sum(m["arrived"] for m in every), "asked": len(every), "wheel": max(m["wheel"] for m in every)}
    for law, every in drives.items():
        long = [m for m in every if m["held"] >= 6.0] or every
        ends: dict = defaultdict(int)
        for m in long:
            ends[m["ended"]] += 1
        out["drives"][str(law)] = {"m": middle([m["m"] for m in long]), "top": middle([m["top"] for m in long]), "heading": middle([m["heading"] for m in long]),
                                   "wheel": max(m["wheel"] for m in long), "n": len(long), "ended": dict(ends)}
    for law, every in curves.items():
        out["curves"][str(law)] = {name: {"m": middle([m["m"] for m in ms]), "turned": middle([m["turned"] for m in ms]), "top": middle([m["top"] for m in ms]), "n": len(ms)}
                                   for name in sorted({m["name"] for m in every}) for ms in [[m for m in every if m["name"] == name]]}
    return out


def share(counts: dict | None) -> str:
    total = sum(counts.values()) if counts else 0
    return "-" if not total else ", ".join(f"{k} {100 * v / total:.0f} %" for k, v in sorted(counts.items()))


APP_ENDS = {"test pattern done": "the pattern, played to its end", "e-stop": "Space (the owner's stop)", "time limit": "the run's time", "disarm": "disarmed by hand",
            "dead-man": "the app: no input for 300 ms", "input lost": "the app: the window or the page was left", "link lost": "the link", "start refused": "the robot refused the start",
            "test pattern stuck": "the app: a turn of the pattern was not made", "closing": "the app was closed", "supervised verification off": "supervised verification was switched off"}


def shake_lines(shook: list[tuple[int, dict]]) -> list[str]:
    where = sorted({w for _, s in shook for w in s})
    if not where:
        return []
    cell = lambda q: "-" if not q or not q[1] else f"{q[0]} of {q[1]}"  # noqa: E731
    both = lambda rows: [sum(q[0] for q in rows), sum(q[1] for q in rows)]  # noqa: E731
    out = ["## Seconds that shake", "", "A second shakes if the drive's command changes its way by 700 or more at least six times in it (25 readings a second).", "",
           "| Run | " + " | ".join(where) + " | all |", "|---" * (len(where) + 2) + "|"]
    for name, rows in [*((str(n), [s]) for n, s in shook), ("all", [s for _, s in shook])]:
        total = both([q for s in rows for q in s.values()])
        out.append(f"| {name} | " + " | ".join(cell(both([s[w] for s in rows if w in s])) for w in where) + f" | {cell(total)}{f' ({100 * total[0] / total[1]:.0f} %)' if total[1] else ''} |")
    return [*out, ""]


def exact_flown(exact: list[tuple[int, dict]], turns: list[dict], seconds: list[float]) -> dict:
    """Flight 6's rows (FLIGHT-6.md): the waits, the turns within 1 deg by the gyro's own count, the laps, the half turns."""
    per = lambda good: "-" if not good else f"{sum(good)} of {len(good)} ({100 * sum(good) / len(good):.0f} %)"  # noqa: E731
    every, drives = [x for _, r in exact for x in r["turns"]], [x for _, r in exact for x in r["drives"]]
    laps = [seconds[k] for k, (_, r) in enumerate(exact) if len(r["drives"]) >= 12 and sum(abs(x["deg"]) == 180 for x in r["turns"]) >= 10]
    half = [m for m in turns if abs(m["deg"]) == 180 and not m.get("home_next")]
    took = [m["took"] for m in half if m["took"] is not None]
    scaled = [r["scale"] for _, r in exact if r["scale"]]
    out = {"wait": per([x["wait"] > 1.0 for x in drives]), "laps": " and ".join(f"{s:.0f} s" for s in laps) or "-", "half_clean": per([bool(m["clean"]) for m in half]),
           "half_s": f"{statistics.median(took):.1f} s" if took else "-", "scale": f"told in {len(scaled)} of {len(exact)} runs" + (f": {scaled[0][0] / 40:+.2f} %, {scaled[0][1] / 40:+.2f} %" if scaled else "")}
    out |= {f"within_{size}": per([abs(x["error"]) <= 1.0 for x in every if abs(x["deg"]) == size]) for size in (45, 90, 180, 360)}
    return out


def forecast_lines(said: dict | None, shook: list[tuple[int, dict]], turns: list[dict], more: dict | None = None) -> list[str]:
    """A flight's forecast beside what was flown (FLIGHT-5.md, FLIGHT-6.md). None: this flight has none in that form."""
    if not said:
        return []
    per = lambda got, of: "-" if not of else f"{got} of {of} ({100 * got / of:.0f} %)"  # noqa: E731
    seconds = [q for _, s in shook for q in s.values()]
    quarter = [m for m in turns if abs(m["deg"]) == 90 and not m.get("home_next")]
    half = {side: [m["took"] is not None and m["took"] <= 3.0 for m in turns if m["deg"] == deg] for side, deg in (("left", 180), ("right", -180))}
    flown = {"shake": per(sum(q[0] for q in seconds), sum(q[1] for q in seconds)), "quarter": per(sum(m["clean"] for m in quarter), len(quarter)),
             "half_left": per(sum(half["left"]), len(half["left"])), "half_right": per(sum(half["right"]), len(half["right"])), "link": "read the log: each loss, and whether it stood"} | (more or {})
    out = ["## Against the forecast", "", said["note"], "", "| | " + " | ".join(said["columns"]) + " | This flight |", "|---" * (len(said["columns"]) + 2) + "|"]
    out += [f"| {row['what']} | " + " | ".join(row["said"]) + f" | {flown.get(row['key'], 'read the log')} |" for row in said["rows"]]
    return [*out, "", said["point"], ""]


def ended_by(lines: list[dict], began: float, ended: float) -> str:
    """Who ended a run. Flight 1's page took the firmware's reason, and the firmware goes on telling its last one after a stop that was asked for
    (FLIGHT-1-LOG.md): so the app's own record comes first (why it sent the stop, and the rule it names), and the firmware's reason counts only
    if it is new in this run."""
    stop = next((x for x in lines if x["k"] == "tx" and x.get("name") == "stop" and ended - 1.5 <= x["t"] <= ended + 1.5), None)
    why = stop.get("why") if stop else None
    said = APP_ENDS.get(why) if why else None
    if why == "safety" or (why and said is None):
        rule = next((x["msg"].split(": ", 1)[1] for x in reversed(lines) if x["k"] == "event" and str(x.get("msg", "")).startswith("Stop and disarm: ")
                     and ended - 2.0 <= x["t"] <= ended + 1.5), None)
        said = f"the app: {rule.lower()}" if rule else f"the app ({why})"
    before = next((x.get("reason", 0) for x in reversed(lines) if x["k"] == "fs" and x["t"] < began), 0)
    after = next((x["reason"] for x in lines if x["k"] == "fs" and ended - 0.5 <= x["t"] <= ended + 3.0 and x.get("reason")), 0)
    robot = REASONS.get(after, f"reason {after}") if after and (after != before or said is None) else None
    return f"{said}; the robot: {robot}" if said and robot else said or robot or "not recorded (no stop of the app, no reason of the robot)"


def version_of(recordings: list[tuple[str, list[dict]]]) -> int | None:
    """The firmware that flew, as the robot said it (the recording's `fw` lines): the newest one named."""
    said = [x.get("version") for _, lines in recordings for x in lines if x.get("k") == "fw" and isinstance(x.get("version"), int) and x["version"] >= 200]
    return max(said) if said else None


def predictions_for(version: int | None) -> dict:
    path = FIGURES / f"flight-{versions.flight(version)}-predictions.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def home_lines(lines: list[dict], began: float, ended: float) -> dict | None:
    """Where the robot counted itself at the end of a run (notes 6 and 7), and what "Come home" left (note 8). None: a firmware that keeps no home."""
    told = [x for x in lines if x["k"] == "fn" and began <= x["t"] <= ended + 1.0 and x["what"] in (6, 7, 8)]
    if not told:
        return None
    last = {what: next((x for x in reversed(told) if x["what"] == what), None) for what in (6, 7, 8)}
    asked = [x["t"] for x in lines if x["k"] == "tx" and began <= x["t"] <= ended and x.get("name") == "come_home"]
    out = {"asked": len(asked), "came": last[8] is not None}
    if last[6]:
        out["away_m"] = (last[6]["a"] ** 2 + last[6]["b"] ** 2) ** 0.5 / 100.0
    if last[7]:
        out["faces"] = last[7]["a"] / 10.0
    if last[8]:
        out.update(home_mm=last[8]["a"], home_deg=last[8]["b"] / 10.0, took=last[8]["t"] - asked[-1] if asked else None)
    return out


def page(recordings: list[tuple[str, list[dict]]], predictions: dict | None = None) -> str:
    global TURN_NAMES, DRIVE_NAMES
    version = version_of(recordings)
    TURN_NAMES, DRIVE_NAMES = versions.laws(version)
    predictions = predictions_for(version) if predictions is None else predictions
    homes, silks, distances, shook, exacts, lasted, walled = [], [], [], [], [], [], []
    turns, drives, curves, runs_said, box_said, walls = defaultdict(list), defaultdict(list), defaultdict(list), [], [], 0
    box_figures: dict = defaultdict(list)
    n = 0
    for _, lines in recordings:
        fd_all = [x for x in lines if x["k"] == "fd"]
        fn_all = [x for x in lines if x["k"] == "fn"]
        runs = run_line.runs_of(lines)
        for k, (began, ended) in enumerate(runs):
            n += 1
            fd = [x for x in fd_all if began <= x["t"] <= ended]
            moves = [m for m in (measure(mv, fd, fn_all) for mv in moves_of(lines, began, ended)) if m]
            distances += [m for m in moves if m["kind"] == "distance"]
            shook.append((n, shaking(fd, began)))
            lasted.append(ended - began)
            try:
                import exact
                exacts.append((n, exact.of_run(lines, began, ended)))
            except ImportError:                               # numpy is not there: the page has no exact turns
                pass
            for m in (m for m in moves if m["kind"] != "distance"):
                (turns if m["kind"] == "turn" else drives if m["kind"] == "drive" else curves)[m["laws"][0] if m["kind"] == "turn" else m["laws"][1]].append(m)
            walls += sum(1 for x in fn_all if began <= x["t"] <= ended and x["what"] == 2)
            slots = box_of(lines, ended, runs[k + 1][0] if k + 1 < len(runs) else float("inf"))
            said, figures = box_lines(slots)
            for key, values in figures.items():
                box_figures[key] += values
            lost = sum(x.get("lost", 0) for x in fd)
            runs_said.append(f"| {n} | {ended - began:.0f} | {ended_by(lines, began, ended)} | "
                             f"{sum(m['kind'] == 'turn' for m in moves)} / {sum(m['kind'] != 'turn' for m in moves)} | {lost} of {len(fd)} | "
                             f"{sum(s['whole'] for s in slots)} of {len(slots)} slots |")
            box_said += [f"- run {n}: {line}" for line in said]
            home = home_lines(lines, began, ended)
            if home:
                homes.append((n, home))
        walled += gyro.calibrations(lines)
        try:
            import silk
            silks += silk.of_lines("", lines)
        except ImportError:                                   # numpy is not there: the page has no silk
            pass

    flown = summary(turns, drives, curves)
    out = ["# Flight: what the robot did against the prediction", "",
           f"{len(recordings)} recording(s), {n} run(s)" + (f", open firmware {version // 100}.{version // 10 % 10}.{version % 10}" if version else "") + ". Made by `firmware/scripts/flight_report.py`."
           + (" Predicted: the same figures of simulated robots that play the flight's patterns (`motion.py --flight`). \"As predicted\": within 30 % of it, or within the small amount that"
              " chance alone moves it." if predictions.get("runs") else " Nothing was foretold for this flight in the tables' own figures."), "",
           "| Run | Seconds | Ended by | Turns / drives | Fast data lost | Black box |", "|---|---|---|---|---|---|", *runs_said, ""]
    if predictions.get("runs"):
        out += ["Predicted for the patterns, of the simulated robots: " + "; ".join(f"**{name}** whole {r['whole']} of {r['robots']}" + (f" (ended early: {share(r['ended'])})" if r["ended"] else "")
                                                                                    for name, r in predictions["runs"].items()) + ".", ""]

    every_turn = [m for ms in turns.values() for m in ms]
    out += shake_lines(shook) + forecast_lines(predictions.get("forecast"), shook, every_turn, exact_flown(exacts, every_turn, lasted) if exacts else None)
    if walled:
        out += ["## The gyro at the wall", "", "The sums of each calibration, made again from the recording (`firmware/scripts/gyro.py`).", "", *gyro.told(walled), ""]
    if exacts:
        out += exact.tables(exacts)
    out += ["## Turns (quarter turns; all turns for \"arrived\")", "", "| Law | | Predicted | Flown | |", "|---|---|---|---|---|"]
    score: dict = {}
    for key in sorted(flown["turns"]):
        law, got, said = int(key), flown["turns"][key], predictions.get("turns", {}).get(key, {})
        first = [f["first_s"] for f in box_figures.get(("turn", law), []) if f["first_s"] is not None]
        out += [judge(f"**{TURN_NAMES[law]}**: seconds", got["took"], said.get("took"), True, 1.0), judge("went the wrong way first, deg", got["wrong_way"], said.get("wrong_way"), True, 2.0),
                judge("beyond, deg", got["over"], said.get("over"), True, 3.0), judge("separate sweeps", got["sweeps"], said.get("sweeps"), True, 0.5),
                f"| arrived within {NEAR_DEG:.0f} deg | {format(said['arrived'], '.0f') if 'arrived' in said else '-'} of {said.get('asked', '-')} | {got['arrived']} of {got['asked']} | |",
                f"| fastest reaction wheel; the box: right way after | {format(said['wheel'], '.0f') if 'wheel' in said else '-'} | {got['wheel']:.0f}; {med(first, 2)} s | |"]
        if got["took"] is not None and got["arrived"] >= 0.75 * got["asked"]:
            score[law] = got["took"] + got["wrong_way"] / 2 + 2 * max(0.0, got["sweeps"] - 1)
    out.append("")

    every = [m for ms in turns.values() for m in ms]
    if any("spent" in m for m in every):
        out += ["## Quarter turns by the wheels' room", "",
                f"Clean: it stood within {NEAR_DEG:.0f} deg of its aim in {CLEAN_S:.1f} s, in one movement, with less than {CLEAN_WRONG:.0f} deg the wrong way. Spent: the mean of A and B on the side"
                " the sweep takes them to, when the turn was asked. A turn in whose time \"Come home\" begins is left out.", "", *room_table(by_room(every))]
        said = predictions.get("by_room")
        if said:
            out += ["", "Predicted (the same patterns, simulated):", "", *room_table(said)]
        out.append("")

    half = by_side(every)
    if half:
        seconds = lambda v: "-" if v is None else f"{v:.1f}"  # noqa: E731
        out += ["## Half and full turns, left and right apart", "", "| Turn | Asked | Within 5 deg at the end | In 2.5 s | In 3 s | Seconds, middle (longest) | Wheels when asked, on the side of the sweep | Fastest wheel | Sweeps |",
                "|---|---|---|---|---|---|---|---|---|"]
        out += [f"| {abs(h['deg']):.0f} deg {'left' if h['deg'] > 0 else 'right'} | {h['n']} | {h['arrived']} | {h['in_2_5']} | {h['in_3']} | {seconds(h['took'])} ({seconds(h['worst'])}) | {h['spent']:+.0f} | {h['wheel']:.0f} | {h['sweeps']:.1f} |" for h in half]
        out.append("")

    if distances:
        number = lambda v, digits=1: "-" if v is None else f"{v:.{digits}f}"  # noqa: E731
        out += ["## Drives by distance (command 65)", "", "| Law | Asked | Drives | Ended by | Off by, cm, middle (most), by its own count | Seconds until there | Waits before it sets out, s, middle (longest) | Top m/s | Heading moved, deg |",
                "|---|---|---|---|---|---|---|---|---|"]
        out += [f"| {DRIVE_NAMES[d['law']]} | {d['asked_m']:+.2f} m | {d['n']} | {share(d['ended'])} | {'-' if d['off_cm'] is None else format(d['off_cm'], '+.1f')} ({number(d['off_worst_cm'])}) | {number(d['took'])} | "
                f"{number(d['wait'])} ({number(d['wait_worst'])}) | {number(d['top'], 2)} | {number(d['heading'])} |" for d in by_distance(distances)]
        out.append("")

    if flown["drives"] or not distances:                      # a flight of laps has no drive held by the stick
        out += ["## Drives (straight, held 6 s or longer)", "", "| Law | | Predicted | Flown | |", "|---|---|---|---|---|"]
    reach: dict = {}
    for key in sorted(flown["drives"]):
        law, got, said = int(key), flown["drives"][key], predictions.get("drives", {}).get(key, {})
        out += [judge(f"**{DRIVE_NAMES[law]}**: metres", got["m"], said.get("m"), False, 0.2),
                judge("top speed, m/s x 10", 10 * got["top"], None if said.get("top") is None else 10 * said["top"], False, 0.3),
                judge("heading moved, deg", got["heading"], said.get("heading"), True, 3.0),
                f"| ended by | {share(said.get('ended'))} | {share(got['ended'])} | |"]
        reach[law] = (got["m"], got["heading"], got["top"])
    if out[-1]:
        out.append("")

    if flown["curves"]:
        out += ["## Curves", "", "| Law | Metres (predicted) | Turned, deg (predicted) | Top m/s |", "|---|---|---|---|"]
        for key in sorted(flown["curves"]):
            for name, got in flown["curves"][key].items():
                said = predictions.get("curves", {}).get(key, {}).get(name, {})
                out.append(f"| {DRIVE_NAMES[int(key)]}, {name.replace('_', ' ')} | {got['m']:.2f} ({'-' if said.get('m') is None else format(said['m'], '.2f')}) | "
                           f"{got['turned']:.0f} ({'-' if said.get('turned') is None else format(said['turned'], '.0f')}) | {got['top']:.2f} |")
        out.append("")

    out += ["## Which law won", ""]
    if score:
        best = min(score, key=score.get)
        out.append(f"- **Turns: {TURN_NAMES[best]}** (seconds + half the degrees the wrong way + 2 for each sweep beyond the first: "
                   + ", ".join(f"{TURN_NAMES[k]} {v:.1f}" for k, v in sorted(score.items())) + "). A law of which fewer than 3 in 4 turns arrived is not ranked.")
    else:
        out.append("- Turns: no law has quarter turns that arrived; nothing to rank.")
    if reach:
        held = {k: v for k, v in reach.items() if v[1] <= 20.0}
        best = max(held or reach, key=lambda k: (held or reach)[k][0])
        out.append(f"- **Drives: {DRIVE_NAMES[best]}**: {reach[best][0]:.2f} m at up to {reach[best][2]:.2f} m/s with the heading moving {reach[best][1]:.0f} deg"
                   + ("" if held else " (no law kept its heading within 20 deg: the one that got furthest)") + ".")
    out += [f"- Walls felt: {walls}.", ""]
    room = predictions.get("room", {})
    if homes:
        out += ["## Home (what the robot counts; it sees no floor)", "",
                "| Run | At its end, m from home | Faces, deg off home's direction | Come home | It then said: mm, deg off | Seconds |", "|---|---|---|---|---|---|"]
        for number, h in homes:
            out.append(f"| {number} | {h.get('away_m', float('nan')):.2f} | {h.get('faces', float('nan')):+.1f} | {'asked' if h['asked'] else 'not asked'}{', arrived or gave up' if h['came'] else ''} | "
                       + (f"{h['home_mm']:.0f}, {h['home_deg']:+.1f} | {'-' if h.get('took') is None else format(h['took'], '.0f')} |" if h["came"] else "- | - |"))
        if room.get("runs"):
            out += ["", "Predicted in the owner's room (`room.py`, the simulation's truth, not the robot's count): " + "; ".join(
                f"**{name}** whole {r['whole']} of {r['robots']}" + (f", {r['from_home_m'][0]:.2f} m from home (worst {r['from_home_m'][1]:.2f}), {abs(r['faces_deg'][0]):.1f} deg off (worst {r['faces_deg'][1]:.1f})"
                                                                     if r.get("from_home_m") else "") for name, r in room["runs"].items()) + "."]
        out.append("")
    if silks:
        import silk
        show = lambda f, key, digits=0: "-" if not f or f.get(key) is None else f"{f[key]:.{digits}f}"  # noqa: E731
        kinds: dict = defaultdict(list)
        for r in silks:
            for m in r["moments"]:
                kinds[m["kind"]].append(m)
        stood = silk.gather([{k: r[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")} for r in silks])
        said = {kind: silk.gather([r["silk"][kind] for r in room.get("runs", {}).values() if r.get("silk", {}).get(kind, {}).get("n")]) for kind in ("turn", "drive", "end")}
        said_stood = silk.gather([r["standing"] for r in room.get("runs", {}).values() if r.get("standing")])
        before = predictions.get("flight_2_silk", {})
        beside = bool(room.get("runs") or before)   # a flight with nothing predicted for its smoothness has the one column
        out += ["## Smooth as silk (`silk.py`; each figure the smaller the smoother)", "", "| | Flown | Predicted in the room | Flight 2 |" if beside else "| | Flown |", "|---|---|---|---|" if beside else "|---|---|"]
        cut = (lambda row: row) if beside else (lambda row: " | ".join(row.split(" | ")[:2]) + " |")  # noqa: E731
        for kind, name in (("turn", "a turn"), ("drive", "a drive's beginning"), ("end", "the last 3 s")):
            got = silk.gather(kinds.get(kind, []))
            out += [cut(f"| {name}: jolt, deg/s2 (peak) | {show(got, 'jolt')} ({show(got, 'jolt_peak')}) | {show(said.get(kind), 'jolt')} ({show(said.get(kind), 'jolt_peak')}) | "
                        f"{show(before.get(kind), 'jolt')} ({show(before.get(kind), 'jolt_peak')}) |"),
                    cut(f"| {name}: largest step of a command, PWM, A or B / C | {show(got, 'step_ab')} / {show(got, 'step_c')} | {show(said.get(kind), 'step_ab')} / {show(said.get(kind), 'step_c')} | "
                        f"{show(before.get(kind), 'step_ab')} / {show(before.get(kind), 'step_c')} |")]
        out += [cut(f"| standing: sway, deg | {show(stood, 'sway', 2)} | {show(said_stood, 'sway', 2)} | {show(before.get('standing'), 'sway', 2)} |"),
                cut(f"| standing: the heading wanders, deg in 4 s | {show(stood, 'wander', 1)} | {show(said_stood, 'wander', 1)} | {show(before.get('standing'), 'wander', 1)} |"),
                cut(f"| wait before a turn moves / a drive moves, s | {show(stood, 'wait_turn', 1)} / {show(stood, 'wait_drive', 1)} | {show(said_stood, 'wait_turn', 1)} / {show(said_stood, 'wait_drive', 1)} | "
                    f"{show(before.get('standing'), 'wait_turn', 1)} / {show(before.get('standing'), 'wait_drive', 1)} |"), ""]
        rough = sorted((m for r in silks for m in r["moments"] if m["kind"] not in ("end", "bump")), key=lambda m: -m["jolt_peak"])[:3]
        if rough:
            out += ["The roughest moments that were no crash and no wall: " + "; ".join(f"a {m['kind']} at {m['at']:.1f} s (jolt peak {m['jolt_peak']:.0f}, steps {m['step_ab']:.0f} / {m['step_c']:.0f})" for m in rough) + ".", ""]
    out += ["## What to change next", ""]
    out += advice(turns, drives, score, reach, box_figures, runs_said, version)
    if box_said:
        out += ["", "## The black box, at 200 a second", "", *box_said]
    return "\n".join(out) + "\n"


def advice(turns, drives, score, reach, box_figures, runs_said, version: int | None = None) -> list[str]:
    """What stands out. The lines that name a law's nature were written for flight 1's laws (2.3.0) and are said only of a recording of that version."""
    said, first = [], version is None or version < 240
    if score and not first:
        best = min(score, key=score.get)
        quarter = [m for m in turns[best] if abs(m["deg"]) == 90]
        if quarter:
            wrong, over = statistics.median([m["wrong_way"] for m in quarter]), statistics.median([m["over"] for m in quarter])
            if wrong > 3.0:
                said.append(f"- Turns: {TURN_NAMES[best]} still goes {wrong:.0f} deg the wrong way first: the tyre lets go while the wheels wind. Wind slower.")
            if over > 6.0:
                said.append(f"- Turns: {TURN_NAMES[best]} goes {over:.0f} deg beyond and comes back: its sweep ends too late for this floor.")
    if score and first:
        best = min(score, key=score.get)
        quarter = [m for m in turns[best] if abs(m["deg"]) == 90]
        wrong, over = statistics.median([m["wrong_way"] for m in quarter]), statistics.median([m["over"] for m in quarter])
        if best == 0:
            said.append("- Turns: the old law won. The new ones begin with the grip and creep of 2026-12-23; read what this floor taught them (the `fl` lines) and begin there.")
        if wrong > 3.0:
            said.append(f"- Turns: {TURN_NAMES[best]} still goes {wrong:.0f} deg the wrong way first: the tyre lets go while the wheels wind. Wind slower (less than the grip learned), or roll while winding (law 2).")
        if over > 6.0 and best == 3:
            said.append(f"- Turns: the kept turn goes {over:.0f} deg beyond: its sweep ends too late for this floor (the cost of a stop it learned is too small), or its trim is too slow.")
        elif over > 6.0:
            said.append(f"- Turns: it goes {over:.0f} deg beyond and comes back. Letting the wheels down takes the body back, however slowly (F7): that is laws 0 to 2's nature. "
                        "If the kept turn (3) arrived, take it; else the sweep ends too late for this floor.")
        if 3 in score and best != 3:
            said.append("- Turns: the kept turn (3) was predicted to win by far (0.9 s) and did not: read its turns in the box first. Does the heading stay once it has arrived, with the wheels turning on?")
        if 2 in score and 1 in score and score[2] < score[1] - 0.5:
            said.append("- Turns: rolling frees the tyre on this floor: make law 2 the one after power-on, and try a longer roll.")
        if 3 in turns and 3 not in score:
            said.append("- Turns: the kept turn did not arrive often enough to rank: its trim has too little to work with on this floor, or the wheels were wound the wrong way too often.")
    if reach:
        for law, (metres, heading, top) in sorted(reach.items()) if first else ():
            spent = sum(m["ended"] == "wheels used up" for m in drives[law])
            if law == 2 and spent:
                said.append(f"- Drives: the run that holds its line ended {spent} time(s) with its wheels used up, after {metres:.1f} m in the middle. More needs less twist from the rolling wheel: question Q74 (is the wheel upright where the robot balances?), not a law.")
            if law == 3 and heading > 45.0:
                said.append(f"- Drives: the run that keeps its speed turned {heading:.0f} deg. Its natural path is a curve: plan the floor in arcs, or mend the twist (Q74).")
            if law >= 2 and top < 0.25:
                said.append(f"- Drives: law {law} reached {top:.2f} m/s, under the 0.3 planned: look at the drive command in the box (is it at its limit?) and at what the motor's strength was learned as.")
    if any("drive wheel too fast" in line for line in runs_said) and not first:
        said.append("- A run was ended by SF-5 or SF-21 (the drive wheel): the end of the box shows whether a wall, a hand or a carpet's edge was there, and how fast it was met.")
    if any("drive wheel too fast" in line for line in runs_said) and first:
        said.append("- A run was ended by SF-5 or SF-21 (the drive wheel). At a wall: the bounce off it, predicted for 6 roams in 96 at 0.3 m/s; feel the wall earlier (BUMP_BEHIND, 4 cm), or meet it "
                    "slower. In a free drive: lower the runs' plan from 21.5, or decide Q72.")
    if any("reaction wheel too fast" in line for line in runs_said):
        said.append("- A run was ended by SF-3 (a reaction wheel too fast): see the end of the box for which move wound it up; that law's wheel limit comes down.")
    if any("it fell" in line for line in runs_said):
        said.append("- A run fell: the end of the box shows the 2.5 s before; fit the model to that stretch first (`refit.py`), then mend the law.")
    bumps = [f for key, values in box_figures.items() if key[0] == "bump" for f in values]
    if bumps and statistics.median([f["tip"] for f in bumps]) > 6.0:
        said.append("- Walls: it pitched more than 6 deg at a wall: feel it earlier (lower the jolt's bound), or meet walls slower.")
    return said or ["- Nothing stands out against the predictions: fly the bolder plan (longer legs, the roam without a cushion)."]


def recordings_of(paths: list[Path]) -> list[tuple[str, list[dict]]]:
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            found = sorted((p for p in path.iterdir() if p.name.endswith((".jsonl", ".jsonl.gz"))), key=lambda p: p.name)
            day = found[-1].name[:8] if found else ""
            files += [p for p in found if p.name[:8] == day]
        else:
            files.append(path)
    return run_line.joined([(p.name, run_line.read(p)) for p in files])   # a lost link cuts the recording, not the run (2.9.1 on)


def self_test() -> int:
    """A simulated robot flies: turns with two laws, a drive, a wall; the black box is fetched; what the app would record of it is read back."""
    import delay_proof
    import monte_carlo
    import motion
    from monte_carlo import fwcore, scenario

    delay_proof.prepare(str(fwcore.build()), monte_carlo.SLACK)
    go, number = motion.GO, delay_proof.FIRST
    p, extra = motion.flight_robot(number)
    law = lambda at, t, d: {"at": go + at, "do": "command", "code": 0x63, "arg": t << 4 | d}  # noqa: E731
    turn = lambda at, deg: {"at": go + at, "do": "turn", "deg": deg}  # noqa: E731
    plan = [(4, "law_11", None), (6, "forward", 8.0), (28, "law_01", None), (29, "turn_by", 90), (44, "law_11", None), (45, "turn_by", 90), (56, "turn_by", -90)]
    actions = [{"at": 3.0, "do": "command", "code": 0x60, "arg": 0}, {"at": 3.2, "do": "command", "code": 0x60, "arg": 0}, {"at": go, "do": "start"}, {"at": go, "do": "hold", "value": False},
               law(4, 1, 1), {"at": go + 5, "do": "wall", "ahead": 0.3, "soft": motion.CUSHION}, {"at": go + 6, "do": "drive", "angle": 270, "for": 8.0},
               law(28, 0, 1), turn(29, 90), law(44, 1, 1), turn(45, 90), turn(56, -90), {"at": go + 70, "do": "stop"}, {"at": go + 72, "do": "command", "code": 0x62, "arg": 0xFF}]
    end = go + 72 + 75
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": "x", "duration_s": end, "robot": {}, "actions": sorted(actions, key=lambda a: a["at"])},
                        stop_after_run=None, params=p, roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1], seed=number)
    frames, _, bad = fast_frames.split(bytes(rec.fast), wide=True)  # 3.7.0: the leans in steps of 0.02 deg
    lines = [{"k": "recording", "t": 0, "format": 1, "source": "app"}, {"k": "state", "t": go, "running": True}, {"k": "state", "t": go + 70, "running": False},
             {"k": "tx", "t": go + 70, "name": "stop", "why": "test"}, {"k": "fs", "t": go + 70.2, "reason": 0}]
    lines += [{"k": "fd", "t": r["t"], "tick": r["tick"], "every": r["every"], "roll": r["roll"], "pitch": r["pitch"], "yaw": r["heading"], "fly_a": r["fly_a"], "fly_b": r["fly_b"],
               "drive": r["drive"], "pwm_a": r["pwm_a"], "pwm_b": r["pwm_b"], "pwm_c": r["pwm_c"], "lost": r["gap"]} for r in fast_frames.rows(frames)]
    numbers = {name: number for number, name in fast_frames.NOTES.items()}   # a note it has no name for keeps its number (2.9.0's 11, 2.9.1's 12)
    lines += [{"k": "fn", "t": x["t"], "tick": x["tick"], "what": numbers.get(x["what"]) or int(x["what"]), "turn_law": x["turn_law"], "drive_law": x["drive_law"],
               "a": x["a"], "b": x["b"]} for x in fast_frames.notes(frames)]
    at = 0
    stream = bytes(rec.fast)
    while at + fast_frames.SIZE <= len(stream):              # the black box's frames as the app records them: the 13 bytes, as they came
        if stream[at] in (0xC1, 0xC2, 0xC3) and fast_frames.decode(stream[at:at + fast_frames.SIZE]):
            lines.append({"k": "bb", "t": go + 73, "hex": stream[at:at + fast_frames.SIZE].hex().upper()})
            at += fast_frames.SIZE
        else:
            at += 1
    for when, name, value in plan:
        if name == "turn_by":
            lines.append({"k": "tx", "t": go + when, "name": name, "hex": (b"\x79\x78\x10" + int(10 * value).to_bytes(2, "big", signed=True) + b"\x00\x0a\x0d").hex().upper()})
        elif name == "forward":
            lines += [{"k": "tx", "t": go + when + 0.4 * k, "name": name} for k in range(round(value / 0.4))] + [{"k": "tx", "t": go + when + value, "name": "neutral"}]
        else:
            lines.append({"k": "tx", "t": go + when, "name": name})
    lines.sort(key=lambda x: x["t"])
    lines.append({"k": "fw", "t": 1.0, "version": 250, "name": "open"})
    text = page([("simulated", lines)])
    print(text)
    old = page([("simulated", [x if x["k"] != "fw" else {**x, "version": 230} for x in lines])])
    wrong = [what for what, is_bad in (("damaged frames", bad), ("the soft turn", "**0 soft**" not in text), ("the brisk turns", "**1 brisk**" not in text),
                                      ("the drives", "**1 dash**" not in text), ("the version", "open firmware 2.5.0" not in text), ("home", "## Home" not in text),
                                      ("silk", "## Smooth as silk" not in text), ("the names of the version flown", "**1 at once**" not in old or "**1 stride**" not in old), ("the wall", "Walls felt: 1" not in text), ("a winner", "**Turns: " not in text),
                                      ("the shake", "that shake" not in text), ("the box's turn", "turn, law" not in text), ("the box's wall", "wall, driving law 1" not in text), ("the box's end", "end (reason 0" not in text), ("the turns' errors", "## Turns by the gyro's own count" not in text), ("how the drive ended", "a wall 1" not in text),
                                      ("whole slots", "did not arrive whole" in text)) if is_bad]
    print(f"{'FAIL' if wrong else 'ok  '} one page for a simulated flight{': ' + ', '.join(wrong) if wrong else ''}")
    return 1 if wrong else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("recordings", nargs="*", type=Path)
    parser.add_argument("--predictions", type=Path, help="default: those of the flight the recording's firmware was made for")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.recordings:
        parser.error("a recordings folder or recordings, or --self-test")
    text = page(recordings_of(args.recordings), json.loads(args.predictions.read_text(encoding="utf-8")) if args.predictions else None)
    if args.out:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
