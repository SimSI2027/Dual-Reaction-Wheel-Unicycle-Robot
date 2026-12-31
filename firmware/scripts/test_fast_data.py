# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Does the Bluetooth link's fast data (PR-19) carry what the analysis took from the USB cable? One simulated test pattern, read both ways. No robot.

    python firmware/scripts/test_fast_data.py            # robots 0 to 2 at 50 a second, robot 0 again at 25
    python firmware/scripts/test_fast_data.py --runs 6

Each robot plays bench day 7's pattern (test_pattern.py) with the fast data asked for before the start, as the app does: command 60 twice within
a second. The same run is then read twice: from the frames the USB link sends every tick (F1, F2), and from the fast data alone, with the data pack's
reader (prep/fast_frames.py). Compared is what the bench days are judged by:

    the heading at every frame, through all six quarter turns        (it is sent modulo 163.84 deg and put together again)
    the fastest reaction wheel, at five readings a second            (compare_firmware.py's wheel peak)
    rocking sideways and front to back in the last 60 s, RMS
    both reaction wheels together (A + B), in every 10 s             (what holding the heading against a twist costs: bench day 7's cable measure).
                                                                     Against the encoders themselves: the USB link sends each wheel's speed cut
                                                                     towards 0 to a whole unit, the fast data the mean in quarter units, so the
                                                                     fast data is the finer of the two here, by up to 1 for both wheels together
    the way driven in the two drives, and the motor commands, in every 10 s
    how long each quarter turn took
    the state: mode, reason, battery and the balance point, once a second

Exit status 1 if one of them differs by more than its tolerance, if a frame is missing or damaged, or if the status lines are no longer whole.
"""

from __future__ import annotations

import argparse
import struct
import sys
import time
from pathlib import Path

import numpy as np
import test_pattern
from monte_carlo import fwcore, scenario

FW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FW.parent / "docs" / "research" / "data-pack" / "prep"))
import fast_frames  # noqa: E402

GO = test_pattern.GO
ASK_25 = (GO - 3.0, GO - 2.8)            # the pair of commands 60: fast data at 25 a second (from 2.2.0; before it the pair gave 50)
ASK = (GO - 3.0, GO - 2.8, GO - 2.6)     # one more within the second: 50 a second


def usb_rows(rec) -> tuple[np.ndarray, list[dict]]:
    """The run as the USB cable gives it: one row per tick (tick, roll, pitch, yaw, fly_a, fly_b, drive, pwm a, b, c, whether the tick had a frame of data);
    a tick whose frame is the state or an event gets the row before. And the states"""
    rows, states, last = [], [], [0.0] * 9
    for tick, usb in enumerate(rec.frames, 1):
        data = len(usb) == 53 and usb[2] == 0xF1
        if data:
            v = struct.unpack(">12f", usb[4:52])
            last = [v[0], v[1], v[2], *v[6:12]]
        elif len(usb) == 39 and usb[2] == 0xF2:
            states.append({"tick": tick, "mode": usb[6], "reason": usb[7]})
        rows.append([tick, *last, data])
    return np.array(rows), states


def pattern(number: int, asked: tuple[float, ...]):
    """test_pattern.play, with the fast data asked for"""
    p, extra = test_pattern.bench_robot(number)
    script = {"title": "the test pattern with fast data", "duration_s": GO + test_pattern.RUN_LENGTH_S, "robot": {},
              "actions": [*({"at": at, "do": "command", "code": 0x60, "arg": 0} for at in asked), {"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False}, *test_pattern.actions()]}
    return scenario.play(FIRMWARE[0], script, params=p, roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1], seed=number)


FIRMWARE: list = []


def check(number: int, every: int) -> list[str]:
    """What differs between the two readings of one run; empty when nothing does"""
    rec = pattern(number, ASK if every == 4 else ASK_25)
    name, wrong = f"robot {number} at {200 // every} a second", []
    runs = rec.runs()
    if not runs or runs[0][1] is not None or len([x for x in rec.notes.get("turn_times", []) if x[1] is not None]) != len(test_pattern.TURNS):
        return [f"{name}: the pattern was not played to its end"]
    usb, states = usb_rows(rec)
    frames, text, bad = fast_frames.split(bytes(rec.fast), wide=True)  # 3.7.0: the leans in steps of 0.02 deg
    fast = [r for r in fast_frames.rows(frames) if r["tick"] > round(GO / 0.005) - 400]     # from when the asking was over
    if bad or text:
        wrong.append(f"{name}: {bad} damaged frames, {len(text)} bytes that belong to none")
    if not fast or any(r["every"] != every for r in fast):
        return [*wrong, f"{name}: no fast data at that rate"]
    gaps = sum(r["gap"] or 0 for r in fast)
    ticks = np.array([r["tick"] for r in fast])
    if gaps or np.any(np.diff(ticks) != every):
        wrong.append(f"{name}: {gaps} frames missing, steps of {sorted(set(np.diff(ticks).tolist()))} ticks")
    go = round(GO / 0.005)
    f = {k: np.array([r[k] for r in fast], float) for k in ("heading", "roll", "pitch", "fly_a", "fly_b", "drive", "pwm_a", "pwm_b", "pwm_c")}
    u = {k: usb[:, n] for n, k in enumerate(("tick", "roll", "pitch", "heading", "fly_a", "fly_b", "drive", "pwm_a", "pwm_b", "pwm_c", "data"))}
    at = ticks - 1                                           # row of the tick each frame was made in
    counts = np.array(rec.counts, float)
    both = (counts[:, 0] + counts[:, 1]) / 20                # A + B in units, not cut: the USB link sends each wheel cut towards 0

    def differs(what: str, a: float, b: float, most: float, unit: str = "") -> None:
        if not abs(a - b) <= most:
            wrong.append(f"{name}: {what}: {a:.3f}{unit} over USB, {b:.3f}{unit} from the fast data (may differ by {most:g})")

    # 1. The heading, frame by frame (USB sends it as a float, the fast data in 0.01 deg): everywhere but in a tick whose USB frame was the state.
    fair = (u["data"][at] > 0) & (ticks > go)
    off = np.abs(f["heading"] - u["heading"][at])[fair]
    if off.max() > 0.011:
        wrong.append(f"{name}: the heading differs by up to {off.max():.3f} deg in {int((off > 0.011).sum())} of {len(off)} frames")
    for axis in ("roll", "pitch"):
        off = np.abs(f[axis] - u[axis][at])[fair]
        if off.max() > 0.011:
            wrong.append(f"{name}: {axis} differs by up to {off.max():.3f} deg")
    turned = float(f["heading"][-1] - f["heading"][np.searchsorted(ticks, go)])

    # 2. What the bench days are judged by.
    end = len(usb)
    on_u, on_f = slice(go, end), ticks > go
    line = 40 // every
    wheel_u = np.maximum(np.abs(u["fly_a"]), np.abs(u["fly_b"]))[on_u]
    wheel_f = np.maximum(np.abs(f["fly_a"]), np.abs(f["fly_b"]))[on_f]
    differs("fastest reaction wheel, five readings a second", wheel_u[::40].max(), wheel_f[::line].max(), 2.0)
    differs("fastest reaction wheel, every reading", wheel_u.max(), wheel_f.max(), 2.5)
    last_u, last_f = slice(end - 12000, end), ticks > end - 12000
    for axis, word in (("roll", "sideways"), ("pitch", "front to back")):
        differs(f"rocking {word} in the last 60 s", float(u[axis][last_u].std()), float(f[axis][last_f].std()), 0.005, " deg")
    for first in range(go, end - 2000, 2000):
        part_u, part_f = slice(first, first + 2000), (ticks > first) & (ticks <= first + 2000)
        differs(f"A + B from {(first - go) / 200:.0f} s", float(both[part_u].mean()), float((f["fly_a"] + f["fly_b"])[part_f].mean()), 0.05)
        differs(f"A + B from {(first - go) / 200:.0f} s, against the USB link's cut speeds", float((u["fly_a"] + u["fly_b"])[part_u].mean()), float((f["fly_a"] + f["fly_b"])[part_f].mean()), 1.0)
        for motor, most in (("pwm_a", 30.0), ("pwm_b", 30.0), ("pwm_c", 50.0)):
            differs(f"{motor} from {(first - go) / 200:.0f} s", float(u[motor][part_u].mean()), float(f[motor][part_f].mean()), most)
    for begins, word in ((test_pattern.FORWARD_AT, "forward"), (test_pattern.BACK_AT, "back")):
        first = (go + round(begins * 200)) // 8 * 8          # 8 s from a tick that both rates end a frame in: the drive and its braking
        way_u = float(counts[first:first + 1600, 2].sum())
        way_f = float(f["drive"][(ticks > first) & (ticks <= first + 1600)].sum() * every)
        differs(f"the way driven {word} and back to rest, counts", way_u, way_f, max(4.0, 0.02 * abs(way_u)))
        top_u, top_f = float(np.abs(counts[first:first + 1600, 2]).max()), float(np.abs(f["drive"][(ticks > first) & (ticks <= first + 1600)]).max())
        differs(f"the drive wheel's top speed {word}, counts a tick", top_u, top_f, 1.5)

    # 3. The turns: over when the heading stays within 2 deg of where the turn ended up, read from each. Since 2.1.0 the body comes back slowly at the end, and may
    # stop just there: then a hundredth of a degree is most of a second. It comes back at up to 12 deg/s, so between two frames by 12 times their distance: the time
    # from the fast data has to lie between those that USB gives for so much less and so much more than 2 deg.
    def took(heading: np.ndarray, t: np.ndarray, a: float, b: float, near: float = 2.0) -> float:
        part = (t >= a) & (t <= b)
        ended = heading[part & (t > b - 0.2)].mean()  # not the last reading alone: the two links' last ones are up to 40 ms apart, half a degree
        away = np.flatnonzero(np.abs(heading[part] - ended) > near)
        return float(t[part][away[-1]] - a) if len(away) else 0.0

    for n, (a, b) in enumerate(rec.notes["turn_times"]):
        seen, late, early = took(f["heading"], ticks * 0.005, a, b), *(took(u["heading"], u["tick"] * 0.005, a, b, near) for near in (2.0 - 0.06 * every, 2.0 + 0.06 * every))
        differs(f"turn {n + 1} took", min(late, max(early, seen)), seen, 0.03 + every * 0.005, " s")

    # 4. The state, once in two seconds (until 2.1.1 once a second: the law's frame has every other place now).
    told = [x for x in frames if x["kind"] == "state"]
    by_tick = {s["tick"]: s for s in states}
    seen = [x for x in told if x["tick"] in by_tick]
    if len(seen) < len(told) - 6 or len(told) < (end - go) // 400:  # a change of mode is told at once here, 50 ms later over USB
        wrong.append(f"{name}: {len(told)} state frames, {len(seen)} of them in a tick that has a state over USB")
    for x in seen:
        if (x["mode"], x["reason"]) != (by_tick[x["tick"]]["mode"], by_tick[x["tick"]]["reason"]):
            wrong.append(f"{name}: tick {x['tick']}: mode and reason {x['mode']}, {x['reason']}, over USB {by_tick[x['tick']]['mode']}, {by_tick[x['tick']]['reason']}")
            break
    balance = dict(rec.balance_roll)
    for x in seen[-5:]:
        t = round((x["tick"] - 1) * 0.005, 3)
        near = min(balance, key=lambda k: abs(k - t))
        differs("the balance point sideways", balance[near], x["est_roll"], 0.011, " deg")
    if not 23.0 <= told[-1]["battery_v"] <= 25.0:
        wrong.append(f"{name}: battery {told[-1]['battery_v']} V")
    # 5. What the law tells (2.1.1), in the other seconds: 400 ticks apart, a sweep seen in a turn by angle, and what it learned within its bounds.
    law = [x for x in fast_frames.law(frames) if x["tick"] > round(GO / 0.005)]
    if len(law) < (end - go) // 400 - 1 or any(not 392 <= b["tick"] - a["tick"] <= 408 for a, b in zip(law, law[1:])):
        wrong.append(f"{name}: {len(law)} law frames in {(end - go) / 200:.0f} s, {sorted({b['tick'] - a['tick'] for a, b in zip(law, law[1:])})} ticks apart")
    if any(x["phase"] > 9 or not 0.2 <= x["grip"] <= 3.2 or not 0.5 <= x["strength"] <= 1.13 or x["gentle"] > 1.0 for x in law):
        wrong.append(f"{name}: a law frame tells what the law cannot hold: {[x for x in law if x['phase'] > 9 or not 0.2 <= x['grip'] <= 3.2][:1]}")
    if not any(x["asked"] & 8 and x["phase_name"] in ("winding up", "sweeping", "easing", "letting down", "the last degrees", "planning") for x in law):
        wrong.append(f"{name}: no law frame shows a turn by angle under way: {sorted({(x['asked'], x['phase_name']) for x in law})}")
    print(f"     {name}: {len(fast)} data and {len(told)} state frames in {(end - go) / 200:.0f} s, none missing; turned {turned:.1f} deg in all, the heading within "
          f"{np.abs(f['heading'] - u['heading'][at])[fair].max():.3f} deg of the USB link's; wheel peak {wheel_u[::40].max():.1f} and {wheel_f[::line].max():.1f}; "
          f"rocking {u['roll'][last_u].std():.3f} and {f['roll'][last_f].std():.3f} deg sideways, {u['pitch'][last_u].std():.3f} and {f['pitch'][last_f].std():.3f} front to back")
    return wrong


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--first", type=int, default=0)
    args = parser.parse_args(argv)
    began = time.time()
    FIRMWARE.append(fwcore.Firmware(fwcore.build()))
    wrong = []
    for number in range(args.first, args.first + args.runs):
        wrong += check(number, 4)
    wrong += check(args.first, 8)
    for line in wrong[:40]:
        print(line)
    print(f"{'FAIL' if wrong else 'ok  '} the fast data carries what the analysis took from the USB link ({time.time() - began:.0f} s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
