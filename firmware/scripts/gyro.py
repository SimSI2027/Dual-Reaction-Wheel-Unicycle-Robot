# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The gyro's calibration at a wall, worked out again from a recording: the sums the app made (flight 6), so that the day's two results can be checked.

    python firmware/scripts/gyro.py <recording.jsonl or .jsonl.gz, or a folder: every recording of its newest day>
    python firmware/scripts/gyro.py --self-test

Motors off, the robot held upright with one side flat against a wall, three full turns to the left and back to the wall, three to the right. The wall says
that is 1080 deg each time; the robot's own heading, less what it creeps while it stands, says what its gyro made of it. The rules are the app's
(app/src/BalanceControl.Core/Devices/Unicycle/GyroCalibration.cs; docs/firmware/APP-CHANGES.md, row 21); the scale is in steps of 1/4000, to the left and to
the right (firmware-spec PR-26). A calibration begins at the app's own "Calibration of the gyro begun"; the scale in force is the last one the app sent in
that recording (79 78 66 LL RR), else none. Reads files; nothing here touches a robot.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

STEPS_PER_ONE, TRUTH = 4000, 1080.0
STILL_WITHIN, STILL_FOR, WRONG_FOR, TURNS_WITHIN, UPRIGHT, HALF_MOST = 0.2, 1.5, 4.0, 0.05, 10.0, 60.0
SIDES_APART, RESULT_MOST, AGREES, REFUSALS_MOST = 0.3, 3.0, 0.2, 3


def percent(steps: float) -> float:
    return steps * 100.0 / STEPS_PER_ONE


def scale_of(frame: dict) -> tuple[int, int] | None:
    """The scale a sent frame tells (79 78 66 LL RR, two signed bytes), or None."""
    try:
        raw = bytes.fromhex(frame.get("hex", "").replace(" ", ""))
    except ValueError:
        return None
    return tuple(int.from_bytes(raw[i:i + 1], "big", signed=True) for i in (3, 4)) if len(raw) >= 5 and raw[:3] == b"\x79\x78\x66" else None


class Calibration:
    """Fed the fast data row by row, as the app's own class is."""

    def __init__(self, in_force: tuple[int, int] = (0, 0)):
        self.in_force, self.stage, self.next = in_force, "wall", "left"
        self.still: list[tuple[float, float]] = []
        self.creeps: list[float] = []
        self.origin: tuple[float, float, float] | None = None       # a stand: seconds, heading, creep
        self.moved = self.tilted = False
        self.refusals, self.refused_for = 0, []
        self.left = self.left_s = None
        self.result: dict | None = None
        self.failed: str | None = None

    @property
    def over(self) -> bool:
        return self.stage == "over"

    def _stands(self, at: float, heading: float) -> bool:
        self.still.append((at, heading))
        while max(h for _, h in self.still) - min(h for _, h in self.still) > STILL_WITHIN:
            self.still.pop(0)
        return self.still[-1][0] - self.still[0][0] >= STILL_FOR

    def _stand(self) -> tuple[float, float, float]:
        at, heading = statistics.fmean(t for t, _ in self.still), statistics.fmean(h for _, h in self.still)
        spread = sum((t - at) ** 2 for t, _ in self.still)
        return at, heading, sum((t - at) * (h - heading) for t, h in self.still) / spread if spread > 0 else 0.0

    def _refuse(self, why: str) -> None:
        self.still, self.refusals = [], self.refusals + 1
        self.refused_for.append(why)
        if self.refusals >= REFUSALS_MOST:
            self.stage, self.failed = "over", why
        else:
            self.next, self.stage, self.origin = self.stage, "wall", None

    def take(self, at: float, heading: float, upright: bool) -> None:
        if self.over:
            return
        if self.stage == "wall":
            if not upright:
                self.still = []
            elif self._stands(at, heading):
                self.stage, self.origin, self.moved, self.tilted = self.next, self._stand(), False, False
            return
        if not self.moved:
            if abs(heading - self.origin[1]) <= STILL_WITHIN and upright:
                self.still.append((at, heading))
                self.origin = self._stand()
                if at - self.origin[0] > HALF_MOST:
                    self._refuse("nothing moved")
                return
            self.moved, self.still = True, []
            self.creeps.append(self.origin[2])
        self.tilted |= not upright
        if at - self.origin[0] > HALF_MOST:
            self._refuse("it took longer than a minute")
            return
        if not self._stands(at, heading):
            return
        turned, right = heading - self.origin[1], self.stage == "right"
        if abs(turned) < 90:
            return
        if abs(turned - (-TRUTH if right else TRUTH)) > TRUTH * TURNS_WITHIN:
            if self.still[-1][0] - self.still[0][0] >= WRONG_FOR:
                self._refuse(f"{turned / 360:+.1f} turns")
            return
        if self.tilted:
            self._refuse("it leaned more than 10 deg")
            return
        to = self._stand()
        if not right:
            self.left, self.left_s = turned, to[0] - self.origin[0]
            self.stage, self.origin, self.moved, self.refusals = "right", to, False, 0
            return
        self.creeps.append(to[2])
        creep = statistics.fmean(self.creeps)
        left, right_ = self.left - creep * self.left_s, turned - creep * (to[0] - self.origin[0])
        new = [(1 + steps / STEPS_PER_ONE) * TRUTH / abs(t) - 1 for steps, t in zip(self.in_force, (left, right_))]
        mean = abs(new[0] - new[1]) * 100 <= SIDES_APART
        if mean:
            new = [sum(new) / 2] * 2
        self.stage = "over"
        if max(map(abs, new)) * 100 > RESULT_MOST:
            self.failed = f"{new[0] * 100:+.1f} and {new[1] * 100:+.1f} per cent is not believed"
            return
        self.result = {"scale": tuple(int(abs(v) * STEPS_PER_ONE + 0.5) * (1 if v >= 0 else -1) for v in new), "left": left, "right": right_, "creep": creep, "mean": mean}


def calibrations(lines: list[dict]) -> list[dict]:
    """Every calibration of a recording: when it began, the scale it was measured with, and what these sums make of it."""
    fw = next((x for x in lines if x.get("k") == "fw" and "zero_roll" in x), {})
    zero = fw.get("zero_roll", 3.0), fw.get("zero_pitch", 1.0)
    begins = [x["t"] for x in lines if x.get("k") == "event" and str(x.get("msg", "")).startswith("Calibration of the gyro begun")]
    out = []
    for k, began in enumerate(begins):
        until = begins[k + 1] if k + 1 < len(begins) else float("inf")
        told = [s for x in lines if x.get("k") == "tx" and x["t"] < began and (s := scale_of(x))]
        one = Calibration(told[-1] if told else (0, 0))
        for x in lines:
            if x.get("k") == "fd" and began <= x["t"] < until and not one.over:
                one.take(x["tick"] * 0.005, x["yaw"], abs(x["roll"] - zero[0]) <= UPRIGHT and abs(x["pitch"] - zero[1]) <= UPRIGHT)
        sent = next((s for x in lines if x.get("k") == "tx" and began < x["t"] < until and (s := scale_of(x))), None)
        out.append({"t": began, "in_force": one.in_force, "result": one.result, "failed": one.failed, "refused": one.refused_for, "app": sent})
    return out


def told(found: list[dict]) -> list[str]:
    """The lines a report says."""
    out = []
    for n, c in enumerate(found, 1):
        with_ = f"measured with {c['in_force'][0]} {c['in_force'][1]}" if any(c["in_force"]) else "measured with no scale told"
        again = f"; asked again: {', '.join(c['refused'])}" if c["refused"] else ""
        if c["result"] is None:
            out.append(f"- Calibration {n}: **none** ({c['failed'] or 'not finished'}; {with_}{again}).")
            continue
        r = c["result"]
        same = "the app sent the same" if c["app"] == r["scale"] else "**the app sent " + ("none" if c["app"] is None else f"{c['app'][0]} {c['app'][1]}") + "**"
        out.append(f"- Calibration {n}: the gyro's scale is **{percent(r['scale'][0]):+.2f} % to the left, {percent(r['scale'][1]):+.2f} % to the right** ({r['scale'][0]} {r['scale'][1]} of 4000; "
                   f"{'the mean of both' if r['mean'] else 'each side its own'}; {same}). Left {r['left']:.2f} deg, right {r['right']:.2f} deg, creep {r['creep']:+.4f} deg/s; {with_}{again}.")
    good = [c["result"]["scale"] for c in found if c["result"]]
    if len(good) >= 2:
        apart = percent(max(abs(a - b) for a, b in zip(good[0], good[-1])))
        out.append(f"- The first and the last are {apart:.2f} % apart: {'they agree' if apart <= AGREES else '**they do not agree**'} ({AGREES} allowed).")
    return out


def pretended(scale: float, creep: float, turns: tuple[float, ...] = (3, -3), in_force: tuple[int, int] = (0, 0)) -> list[dict]:
    """A recording of hands at a wall: a gyro that reads 1/scale of a turn and creeps."""
    lines = [{"k": "fw", "t": 0, "zero_roll": 3, "zero_pitch": 1}, *([{"k": "tx", "t": 0.5, "name": "gyro_scale", "hex": "797866" + bytes(v & 255 for v in in_force).hex() + "000A0D"}] if any(in_force) else []),
             {"k": "event", "t": 1.0, "msg": "Calibration of the gyro begun"}]
    tick, truth, read = 400, 0.0, 0.0
    def row() -> None:
        lines.append({"k": "fd", "t": tick * 0.005, "tick": tick, "roll": 3.4, "pitch": 0.2, "yaw": round(read + creep * tick * 0.005, 2)})
    for by in (0.0, *turns):
        for _ in range(0 if by == 0 else 300):
            step = by * 360 / 300
            truth, tick = truth + step, tick + 8
            read += step / scale * (1 + in_force[0 if step > 0 else 1] / STEPS_PER_ONE)
            row()
        for _ in range(150):
            tick += 8
            row()
    return lines


def self_test() -> int:
    bad = []
    for name, lines, want in (("1.4 % too little", pretended(1.014, 0.004), (56, 56)), ("0.8 % too much, creeping", pretended(0.992, -0.01), (-32, -32)),
                              ("told right already", pretended(1.014, 0.004, in_force=(56, 56)), (56, 56)), ("two turns, then three", pretended(1.01, 0.0, (2, 3, -3)), (40, 40)),
                              ("beyond 3 %", pretended(1.04, 0.0), None)):
        got = calibrations(lines)[0]
        have = got["result"] and got["result"]["scale"]
        if (want is None) != (have is None) or (want and max(abs(a - b) for a, b in zip(want, have)) > 1):
            bad.append(f"{name}: {have} for {want}")
    print(f"{'FAIL' if bad else 'ok  '} the gyro's scale from a recording{': ' + '; '.join(bad) if bad else ''}")
    return 1 if bad else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("recordings", nargs="*", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.recordings:
        parser.error("a recording or a folder of them, or --self-test")
    import flight_report

    found = [c for _, lines in flight_report.recordings_of(args.recordings) for c in calibrations(lines)]
    print("\n".join(told(found)) or "No calibration in these recordings.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
