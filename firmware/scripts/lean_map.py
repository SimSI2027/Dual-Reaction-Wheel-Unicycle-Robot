# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The map after a limit run (flight 12): the largest lean by speed and by trick. Reads the app's recordings; nothing here touches a robot.

    python firmware/scripts/lean_map.py <the app's recordings folder, or recordings> [--out <a file for the page>]
    python firmware/scripts/lean_map.py --self-test      # a simulated robot flies one rung of the hard stop; what the app would record of it is read

Two tables, from the fast data (`fd`: roll, pitch and the drive wheel 25 or 50 times a second; from 3.7.0 the leans go to 40.9 deg), the firmware's state (`fs`:
the balance point in use, and the reason of a stop), what the robot told (`fn`, note 30: a limit run was told or ended) and the frames sent (`tx`).

    by trick   every stretch in which a limit was told (a rung of run B, a ride of run C): what was told, the largest lean front to back and sideways, the
               top speed (the mean of half a second), and how it ended: whole, or the stop's reason
    by speed   the whole day: for each band of speed the largest lean from which the robot stood on (no stop of its own in the two seconds after), and the
               largest seen in the two seconds before a stop of its own (a stop that was asked for is none)

A lean is counted from the balance point in use, as the robot's own stop counts it (SF-1). The fast data hold the drive wheel up to 63.75 counts a tick
(0.85 m/s) and no more; the black box has it in full around every stop (flight_report.py).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "docs" / "research" / "data-pack" / "prep"), str(Path(__file__).resolve().parent)]
import flight_report  # noqa: E402

M_S = 200 * 6.652e-5              # m/s for one count a tick of the drive wheel
BANDS = ((0.0, 0.1, "standing (below 0.1 m/s)"), (0.1, 0.3, "0.1 to 0.3 m/s"), (0.3, 0.5, "0.3 to 0.5 m/s"), (0.5, 9.9, "0.5 m/s and more"))
BEFORE_S = 2.0                    # a lean within so long before a stop did not hold
LIMIT_NOTE = (30, "30", "limit")  # as the app writes it (the number) and as fast_frames names it
WHAT = {1: "lean front to back", 2: "lean into an arc", 3: "a tip on the spot"}


def flown(lines: list[dict]) -> tuple[list[tuple], list[tuple]]:
    """(rows of the fast data while the motors were on: t, lean front to back, lean sideways, m/s; the stops: t, reason)."""
    rows, stops, zero, mode = [], [], (0.0, 0.0), 0
    for x in lines:
        if x["k"] == "fw" and "zero_roll" in x and not rows:
            zero = (x["zero_roll"], x["zero_pitch"])
        elif x["k"] == "fs":
            zero = (x.get("est_roll", zero[0]), x.get("est_pitch", zero[1]))
            if mode in (1, 2) and x.get("mode") not in (1, 2):
                stops.append((x["t"], x.get("reason", 0)))
            mode = x.get("mode", mode)
        elif x["k"] == "fd" and mode in (1, 2):
            rows.append((x["t"], x["pitch"] - zero[1], x["roll"] - zero[0], x["drive"] * M_S))
    return rows, stops


def stretches(lines: list[dict], stops: list[tuple]) -> list[dict]:
    """Every stretch in which a limit was told: from the first frame or note that tells one to its end (69 00 00, "come home", a stop)."""
    out, now, said = [], None, ""

    def end(t: float, how: str) -> None:
        nonlocal now
        if now is not None:
            out.append({**now, "until": t, "ended": how})
            now = None

    events = [(x["t"], 0, x) for x in lines if x["k"] in ("tx", "fn", "voice")] + [(t, 1, {"k": "stop", "reason": reason}) for t, reason in stops]
    for t, _, x in sorted(events, key=lambda e: (e[0], e[1])):
        if x["k"] == "voice":
            said = x.get("text", said) if x.get("dir", "said") == "said" else said
            continue
        if x["k"] == "stop":
            end(t, flight_report.REASONS.get(x["reason"], f"reason {x['reason']}"))
            continue
        frame = str(x.get("hex", "")).upper()
        if x["k"] == "tx" and frame.startswith("797869"):
            what, value = int(frame[6:8], 16), int(frame[8:10], 16)
        elif x["k"] == "fn" and x.get("what") in LIMIT_NOTE:
            what, value = int(x["a"]), abs(int(x["b"]))
        elif x["k"] == "tx" and (frame.startswith("797864") or x.get("name") in ("come home", "come_home", "home")):
            end(t, "whole")
            continue
        else:
            continue
        if what == 0:
            end(t, "whole")
        elif now is None:
            now = {"from": t, "said": said.strip().rstrip("."), "told": {what: value}}
        else:
            now["told"][what] = value
    end(float("inf"), "the recording ends")
    return out


def top_speed(rows: list[tuple]) -> float:
    """The mean of half a second, at its largest."""
    best, k = 0.0, 0
    for i, r in enumerate(rows):
        while rows[i][0] - rows[k][0] > 0.5:
            k += 1
        if r[0] - rows[k][0] >= 0.4:
            best = max(best, abs(sum(x[3] for x in rows[k:i + 1]) / (i + 1 - k)))
    return best


def page(recordings: list[tuple[str, list[dict]]]) -> str:
    out = ["# The lean map", "", "FLOWN, from the app's recordings: " + ", ".join(name for name, _ in recordings) + ". A lean is counted from the balance point in use.", ""]
    tricks, bands = [], {b: {"held": [0.0, 0.0], "before": [0.0, 0.0], "s": 0.0} for b in BANDS}
    for _, lines in recordings:
        rows, stops = flown(lines)
        for s in stretches(lines, stops):
            mine = [r for r in rows if s["from"] <= r[0] <= s["until"]]
            if mine:
                tricks.append((s, max(abs(r[1]) for r in mine), max(abs(r[2]) for r in mine), top_speed(mine)))
        step = sorted(b[0] - a[0] for a, b in zip(rows, rows[1:]))[len(rows) // 2] if len(rows) > 2 else 0.04
        for t, front, side, v in rows:
            band = next(b for b in BANDS if b[0] <= abs(v) < b[1])
            kind = "before" if any(reason and 0.0 <= at - t <= BEFORE_S for at, reason in stops) else "held"   # (reason 0: a stop that was asked for)
            bands[band][kind] = [max(bands[band][kind][0], abs(front)), max(bands[band][kind][1], abs(side))]
            bands[band]["s"] += step
    out += ["## By trick: every stretch in which a limit was told", "", "| What the app said | Told | Largest lean front to back | sideways | Top speed | Ended |", "|---|---|---|---|---|---|"]
    for s, front, side, v in tricks:
        told = ", ".join(f"{WHAT.get(k, k)} {value / 10:.1f}°" if k == 3 else f"{WHAT.get(k, k)} {value}°" for k, value in sorted(s["told"].items()))
        out.append(f"| {s['said'] or '-'} | {told} | {front:.1f}° | {side:.1f}° | {v:.2f} m/s | {s['ended']} |")
    if not tricks:
        out.append("| no limit was told in these recordings | | | | | |")
    out += ["", "## By speed: the whole day", "", "| The drive wheel | Seconds | Largest lean it stood on from, front to back | sideways | Largest in the 2 s before a stop, front to back | sideways |", "|---|---|---|---|---|---|"]
    for b in BANDS:
        x = bands[b]
        out.append(f"| {b[2]} | {x['s']:.0f} | {x['held'][0]:.1f}° | {x['held'][1]:.1f}° | {x['before'][0]:.1f}° | {x['before'][1]:.1f}° |")
    out += ["", "The fast data hold the drive wheel up to 0.85 m/s; a lean of a robot that already lies counts in the last two columns only."]
    return "\n".join(out) + "\n"


def self_test() -> int:
    """One rung of the hard stop at 14 degrees, simulated with the fast data on: the stretch is found, with its lean, its speed and its end."""
    import os

    os.environ.setdefault("MODEL_BELT", "tight")
    os.environ.setdefault("MODEL_CONE", "23")
    sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(ROOT / "algorithm")]
    import delay_budget
    import delay_proof
    import fast_frames
    import monte_carlo
    import motion
    import robot_world
    from monte_carlo import fwcore, scenario

    delay_proof.prepare(str(fwcore.build(fwcore.FW / "build" / "model-map")), monte_carlo.SLACK)
    go, number = motion.GO, 7000
    m = robot_world.model
    p = robot_world.robot(number, 0.2, m.with_play(m.load("params-flight11.json")))
    roll = lambda quarters, s: {"roll": quarters, "for": s}  # noqa: E731
    steps = [{"stand": 3}, {"law": 0x13}, {"hold": 8}, {"dist": 16}, {"dist": -16}, {"dist": 12}, {"limit": (1, 14)}, roll(32, 1.6), roll(-10, 1.0), {"rolled": 1}, {"limit": (0, 0)},
             {"home": 1}, {"stand": 1}]
    actions = [{"at": 3.0, "do": "command", "code": 0x60, "arg": 0}, {"at": 3.2, "do": "command", "code": 0x60, "arg": 0}, {"at": go, "do": "start"}, {"at": go, "do": "hold", "value": False},
               {"at": go + 1.0, "do": "pattern", "steps": steps}]
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": "x", "duration_s": go + 60.0, "robot": {}, "actions": actions}, stop_after_run=1.0, params=p, world=robot_world.World,
                        roll=p["place"]["roll_balance"] + p["start"][0], pitch=p["place"]["pitch_balance"] + p["start"][1], delay_ticks=delay_budget.budget()["expected_us"] / 5000, seed=number)
    frames, _, bad = fast_frames.split(bytes(rec.fast), wide=True)
    lines = [{"k": "recording", "t": 0, "format": 1, "source": "app"}, {"k": "voice", "t": go + 1.0, "dir": "said", "text": "the hard stop, 14 degrees."}]
    lines += [{"k": "fd", "t": r["t"], "roll": r["roll"], "pitch": r["pitch"], "drive": r["drive"]} for r in fast_frames.rows(frames)]
    tick = 0.005
    lines += [{"k": "fs", "t": f["tick"] * tick, "mode": f["mode"], "reason": f["reason"], "est_roll": f["est_roll"], "est_pitch": f["est_pitch"]} for f in frames if f["kind"] == "state"]
    lines += [{"k": "fn", "t": x["t"], "what": x["what"], "a": x["a"], "b": x["b"]} for x in fast_frames.notes(frames)]
    lines += [{"k": "tx", "t": t, "name": "come home", "hex": "7978640000"} for t, name, _ in rec.notes.get("sent", []) if "home" in str(name)]
    lines.sort(key=lambda x: x["t"])
    text = page([("simulated", lines)])
    print(text)
    rows, stops = flown(lines)
    found = stretches(lines, stops)
    mine = [r for r in rows if found and found[0]["from"] <= r[0] <= found[0]["until"]]
    wrong = [what for what, is_bad in (("damaged frames", bad), ("one stretch", len(found) != 1), ("what was told", not found or found[0]["told"] != {1: 14}),
                                      ("its name", not found or found[0]["said"] != "the hard stop, 14 degrees"), ("its end", not found or found[0]["ended"] != "whole"),
                                      ("its lean", not mine or not 8.0 < max(abs(r[1]) for r in mine) < 22.0), ("its speed", not mine or not 0.4 < top_speed(mine) < 0.8),
                                      ("the band at speed", "| 0.5 m/s and more | 0 |" in text)) if is_bad]
    print(f"{'FAIL' if wrong else 'ok  '} the lean map of one simulated rung{': ' + ', '.join(wrong) if wrong else ''}")
    return 1 if wrong else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("recordings", nargs="*", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.recordings:
        parser.error("a recordings folder or recordings, or --self-test")
    text = page(flight_report.recordings_of(args.recordings))
    if args.out:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
