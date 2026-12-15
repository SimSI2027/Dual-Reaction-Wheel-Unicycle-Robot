# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The model tests M1 to M12 and the replay tests R5 and R6 of 08-acceptance.

    python firmware/tests/model/acceptance.py             # all
    python firmware/tests/model/acceptance.py M7 M8

A test that needs the control law (or the attitude filter) still runs against the stand-in and is reported as
"pending", with what happened. Only a test that needs neither, or one whose part exists, can pass or fail. Exit status
1 = something failed.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fwcore  # noqa: E402
import scenario  # noqa: E402
import world as worlds  # noqa: E402

PACK = fwcore.FW.parent / "docs" / "research" / "data-pack"
REASON_TILT, REASON_FLY_SPEED, REASON_FLY_CMD, REASON_LINK, REASON_SENSOR, REASON_HELD = 1, 3, 4, 7, 8, 11


class Check:
    """Collects what a test found: criteria that did not hold, and figures worth saying."""

    def __init__(self):
        self.failed: list[str] = []
        self.said: list[str] = []

    def ok(self, condition: bool, what: str) -> None:
        if not condition:
            self.failed.append(what)

    def say(self, what: str) -> None:
        self.said.append(what)


def first_run(rec: scenario.Record):
    runs = rec.runs()
    return runs[0] if runs else (None, None, None)


def at_time(rec: scenario.Record, t: float) -> int:
    """The tick index of a time, within what was recorded."""
    return min(len(rec.t) - 1, max(0, round(t / worlds.DT)))


def describe(rec: scenario.Record) -> str:
    start, end, reason = first_run(rec)
    if start is None:
        return f"no start (reason {rec.reason[-1]})"
    return f"ran {rec.t[-1] - start:.1f} s without a stop" if end is None else f"stopped after {end - start:.2f} s, reason {reason}"


def peak_fly(rec: scenario.Record) -> int:
    return max((max(abs(a), abs(b)) for (a, b, _), on in zip(rec.wheels, rec.enable) if on), default=0)


def stood(check: Check, rec: scenario.Record, seconds: float, label: str) -> None:
    start, end, _ = first_run(rec)
    ran = start is not None and end is None and rec.t[-1] - start >= seconds - 0.1
    ran = ran or (start is not None and end is not None and end - start >= seconds)
    check.ok(ran, f"{label}: {describe(rec)}")


def m1(fw, check):
    scn = scenario.load("m1-stand")
    ran = []
    for variant in range(15):
        for delay in (0, 1, 2) if variant <= 8 else (0,):
            rec = scenario.play(fw, scn, variant=variant, delay_ticks=delay)
            ran.append(describe(rec))
            if variant <= 8:
                stood(check, rec, 30.0, f"plant {variant}, delay {delay}")
            else:
                check.say(f"plant {variant} (reported only): {describe(rec)}")
    check.said.insert(0, f"plant 0, no extra delay: {ran[0]}")


def m2(fw, check):
    """The push is sized until the body leans as far as the test asks; then it must have been caught."""
    for axis, lean in (("roll", 1.5), ("pitch", 3.0)):
        reached = False
        for strength in (20, 30, 45, 65, 90, 130, 180, 260):
            scn = scenario.load("m2-push")
            next(a for a in scn["actions"] if a["do"] == "push")[axis] = strength
            rec = scenario.play(fw, scn)
            at = rec.notes.get("push")
            if at is None or not rec.enable[at_time(rec, at)]:
                check.say(f"{axis}: not running when the push came, {describe(rec)}")
                break
            i = 0 if axis == "roll" else 1
            before = rec.truth[at_time(rec, at)][i]
            worst = max(abs(rec.truth[k][i] - before) for k in rec.window(at, at + 2.0))
            if worst >= lean:
                reached = True
                stood(check, rec, at - first_run(rec)[0] + 5.0, f"{axis} push leaning {worst:.1f} deg")
                check.say(f"{axis}: {strength} deg/s2 leaned it {worst:.1f} deg, {describe(rec)}")
                break
        check.ok(reached, f"{axis}: no push leaned it {lean} deg while running")


def m3(fw, check):
    for held in (0.0, 0.5, 1.0):
        scn = scenario.load("m3-held")
        next(a for a in scn["actions"] if a["do"] == "hold")["at"] = 6.0 + held
        rec = scenario.play(fw, scn)
        stood(check, rec, held + 5.0, f"held {held} s")
        check.ok(peak_fly(rec) <= 40, f"held {held} s: a reaction wheel reached {peak_fly(rec)}")
    scn = scenario.load("m3-held")
    next(a for a in scn["actions"] if a["do"] == "hold")["at"] = 9.0
    rec = scenario.play(fw, scn)
    start, end, reason = first_run(rec)
    check.ok(start is not None and end is not None and reason == REASON_HELD and end - start <= 2.02, f"held 3 s: {describe(rec)}")
    check.ok(peak_fly(rec) <= 40, f"held 3 s: a reaction wheel reached {peak_fly(rec)}")
    check.say(f"held 3 s: {describe(rec)}")


def m4(fw, check):
    rec = scenario.play(fw, scenario.load("m4-blocked"))
    _, end, reason = first_run(rec)
    at = rec.notes.get("block")
    check.ok(at is not None and end is not None and end >= at and end - at <= 1.0 and reason in (REASON_FLY_SPEED, REASON_FLY_CMD),
             f"blocked reaction wheel: {describe(rec)}")
    check.say(describe(rec))


def m5(fw, check):
    rec = scenario.play(fw, scenario.load("m5-fall"))
    _, end, reason = first_run(rec)
    at = rec.notes.get("push")
    check.ok(at is not None and end is not None and end >= at and reason == REASON_TILT, f"pushed over: {describe(rec)}")
    check.say(describe(rec))


def m6(fw, check):
    rec = scenario.play(fw, scenario.load("m6-drive"))
    at = rec.notes.get("drive")
    start, end, _ = first_run(rec)
    check.say(describe(rec))
    if at is None or start is None or end is not None:
        check.ok(False, f"drive: {describe(rec)}")
        return
    balance = statistics.mean(rec.truth[k][1] for k in rec.window(at - 2.0, at))
    check.ok(max(rec.wheels[k][2] for k in rec.window(at, at + 3.0)) >= 10, "the wheel did not reach 10")
    check.ok(max(abs(rec.truth[k][1] - balance) for k in rec.window(at, at + 3.0)) <= 5.0, "pitch left 5 deg of its balance")
    release = at + 3.0
    moving = [rec.t[k] for k in rec.window(release, rec.t[-1]) if abs(rec.wheels[k][2]) > 1]
    check.ok(not moving or moving[-1] - release <= 3.0, "the wheel was not at rest 3 s after the release")
    swings, above = 0, False
    for k in rec.window(release, rec.t[-1]):
        now = abs(rec.truth[k][1] - balance) > 2.0
        swings, above = swings + (now and not above), now
    check.ok(swings <= 2, f"{swings} swings of pitch above 2 deg after the release")


def m7(fw, check):
    rec = scenario.play(fw, scenario.load("m7-no-frames"))
    _, end, reason = first_run(rec)
    sent = rec.notes["start"]
    check.ok(end is not None and reason == REASON_LINK and abs(end - sent - 3.0) <= 0.02, f"no frames: {describe(rec)}")
    check.say(f"last frame at {sent:.2f} s, motors off at {end if end is None else round(end, 3)} s, reason {reason}")


def m8(fw, check):
    for fault, within in (("freeze", 21), ("missing", 5), ("jump", 2)):
        scn = scenario.load("m8-sensor")
        next(a for a in scn["actions"] if a["do"] == "sensor")["fault"] = fault
        rec = scenario.play(fw, scn)
        fw.jump(0.0)
        _, end, reason = first_run(rec)
        at = rec.notes["sensor"]
        ticks = None if end is None else round((end - at) / worlds.DT) + 1
        check.ok(ticks is not None and reason == REASON_SENSOR and ticks <= within, f"{fault}: {describe(rec)}")
        check.say(f"{fault}: stopped in {ticks} ticks, reason {reason}")


def m9(fw, check):
    for floor in (1.0, 2.0):
        for degrees, within in ((15, 2.5), (90, 37.0), (-90, 37.0), (360, 118.0)):
            scn = scenario.load("m9-turn")
            next(a for a in scn["actions"] if a["do"] == "turn")["deg"] = degrees
            scn["duration_s"] = 12.0 + within + 5.0
            rec = scenario.play(fw, scn, floor=floor)
            label = f"floor {floor:g}, {degrees} deg"
            start, end, _ = first_run(rec)
            at = rec.notes.get("turn")
            if start is None or end is not None or at is None:
                check.ok(False, f"{label}: {describe(rec)}")
                continue
            origin = rec.truth[at_time(rec, at)][2]
            if degrees == 15:
                kept = rec.truth[at_time(rec, at + 2.5)][2] - origin
                check.ok(kept >= 12.0, f"{label}: kept {kept:.1f} deg after 2.5 s")
            else:
                errors = [(rec.t[k], rec.truth[k][2] - origin - degrees) for k in rec.window(at, at + within + 5.0)]
                outside = [t for t, e in errors if abs(e) > 2.0]
                seconds = outside[-1] - at if outside else 0.0
                check.ok(seconds <= within and abs(errors[-1][1]) <= 2.0, f"{label}: {seconds:.0f} s, error {errors[-1][1]:.1f} deg")
            check.ok(peak_fly(rec) <= 60, f"{label}: a reaction wheel reached {peak_fly(rec)}")


def m10(fw, check):
    for balance in (2.5, 3.6):
        rec = scenario.play(fw, scenario.load("m10-calibrate"), roll_balance=balance, roll=balance)
        zero = rec.zeros[-1][0]
        check.ok(abs(zero - balance) <= 0.1, f"balance {balance}: zero {zero:.2f} after C1 ({describe(rec)})")
        check.say(f"balance {balance}: zero {zero:.2f}, {describe(rec)}")


def m11(fw, check):
    for balance in (2.5, 3.6):
        rec = scenario.play(fw, scenario.load("m11-estimate"), roll_balance=balance, roll=balance)
        start, end, _ = first_run(rec)
        if start is None or end is not None or not rec.balance_roll:
            check.ok(False, f"balance {balance}: {describe(rec)}")
            continue
        estimate = rec.balance_roll[-1][1]
        opposed = statistics.mean((rec.wheels[k][0] - rec.wheels[k][1]) / 2 for k in rec.window(start + 20.0, start + 30.0))
        check.ok(abs(estimate - balance) <= 0.1, f"balance {balance}: estimate {estimate:.2f}")
        check.ok(abs(opposed) <= 10, f"balance {balance}: mean opposed speed {opposed:.0f}")


def m12(fw, check):
    """Scripted sensor, no plant: at rest, then the drive wheel to 12 and back (CT-3)."""
    roll, pitch = 3.0, 1.0
    fw.power_on()
    speed, worst_rest, worst_drive = 0.0, 0.0, 0.0
    for k in range(2000):
        t = k * worlds.DT
        target = 12.0 if 5.0 <= t < 8.0 else 0.0
        step = max(-24 * worlds.DT, min(24 * worlds.DT, target - speed))  # CT-9's ramp
        speed += step
        forward = step / worlds.DT / worlds.DT * worlds.METRES_PER_DRIVE_COUNT
        r, p = math.radians(roll), math.radians(pitch)
        accel = [math.sin(p) * math.cos(r) - math.cos(p) * forward / worlds.G, math.sin(r),
                 math.cos(p) * math.cos(r) + math.sin(p) * forward / worlds.G]
        imu = [k % 3, 0, 0] + [round(a * worlds.ONE_G) for a in accel]
        out, _ = fw.tick([*imu, 0, 0, 0, 24000, 1, 400, 0, 0], b"")
        error = max(abs(out[9] / 100 - roll), abs(out[10] / 100 - pitch))
        if 2.0 <= t < 5.0:
            worst_rest = max(worst_rest, error)
        elif t >= 5.0:
            worst_drive = max(worst_drive, error)
    check.ok(worst_rest <= 0.1, f"at rest: {worst_rest:.2f} deg")
    check.ok(worst_drive <= 0.3, f"while driving: {worst_drive:.2f} deg")
    check.say(f"largest error at rest {worst_rest:.2f} deg, while the wheel changes speed {worst_drive:.2f} deg")


def recorded(run_id: str) -> list[dict]:
    with gzip.open(PACK / "runs" / f"{run_id}.csv.gz", "rt", encoding="utf-8") as f:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]


def replay_control(fw, run_id: str, until: float, at_tick=None) -> list[int]:
    """Feeds a recorded run (motors on) to the control law; its commands are not used. Returns its last outputs."""
    fw.control_reset()
    out = [0] * 5
    for n, r in enumerate(r for r in recorded(run_id) if 0.0 <= r["t"] <= until):
        if at_tick:
            at_tick(r["t"])
        counts = [int(r["fly_a"] * 20), int(r["fly_b"] * 20), int(r["drive"])]
        inputs = [round(r["roll"] * 100), round(r["pitch"] * 100), round(r["yaw"] * 100), *counts, int(n == 0)]
        out = fw.control_step(inputs, [r["gyro_roll"], r["gyro_pitch"], r["gyro_yaw"]])
    return out


def r5(fw, check):
    for run_id, lean in (("2026-12-14-s4-03", 3.48), ("2026-12-14-s4-09", 3.58), ("2026-12-14-s5-00", 3.11),
                         ("2026-12-13-u10-7-00", 3.05)):
        estimate = replay_control(fw, run_id, 12.0)[3] / 100
        check.ok(abs(estimate - lean) <= 0.1, f"{run_id}: estimate {estimate:.2f}, mean lean {lean}")


def r6(fw, check):
    for run_id, roll, by in (("2026-12-14-s5-00", 3.07, 8.0), ("2026-12-14-s4-03", 3.49, 12.0)):
        state = {"asked": False, "taken": None}

        def at_tick(t, state=state):
            if not state["asked"] and t >= 1.7:
                state["asked"] = bool(fw.lib.sim_control_calibrate())
            elif state["asked"] and state["taken"] is None and not fw.lib.sim_control_calibrating():
                state["taken"] = t

        replay_control(fw, run_id, by, at_tick)
        zero = fw.lib.sim_zero_roll_cd() / 100
        check.ok(state["taken"] is not None and abs(zero - roll) <= 0.05, f"{run_id}: zero {zero:.2f}, taken at {state['taken']}")


def smoke(fw, check):
    """Not one of 08-acceptance's: nothing moves without a start, and every scenario file plays with every action."""
    scn = scenario.load("m1-stand")
    scn["actions"] = [a for a in scn["actions"] if a["do"] != "start"]
    scn["duration_s"] = 9
    rec = scenario.play(fw, scn)
    check.ok(not rec.runs() and all(c == (0, 0, 0) for c in rec.cmd), "something moved without a start")
    for path in sorted(scenario.SCENARIOS.glob("*.json")):
        scn = scenario.load(path.stem)
        rec = scenario.play(fw, scn, stop_after_run=None)
        check.ok(len(rec.t) == round(scn["duration_s"] / worlds.DT), f"{path.stem}: {len(rec.t)} ticks")
        check.ok(rec.runs() != [], f"{path.stem}: it never started (reason {rec.reason[-1]})")
    check.say(f"{len(list(scenario.SCENARIOS.glob('*.json')))} scenario files played")


# id -> (function, what it needs beyond the firmware of today, title)
TESTS = {
    "SMOKE": (smoke, "", "nothing moves without a start; every scenario file plays"),
    "M1": (m1, "control", "stands 30 s: nominal and spread plants, extra sensor delay"),
    "M2": (m2, "control", "pushes leaning 1.5 deg sideways and 3 deg front are caught"),
    "M3": (m3, "control", "held start: balances; held 3 s: stops with reason 11"),
    "M4": (m4, "control", "a blocked reaction wheel stops the run within 1 s"),
    "M5": (m5, "", "a push past recovery stops with reason 1"),
    "M6": (m6, "control", "forward 12 for 3 s, then released (CT-9)"),
    "M7": (m7, "", "no frames after the start: stop at 3.0 s, reason 7"),
    "M8": (m8, "", "sensor frozen, samples missing, a 12 deg jump: reason 8"),
    "M9": (m9, "control", "turns: one burst, 90 and 360 deg, two floors"),
    "M10": (m10, "control", "calibration C1 finds the balance point"),
    "M11": (m11, "control", "wrong zeros: the estimate finds the balance point"),
    "M12": (m12, "attitude", "angles hold while the drive wheel accelerates (CT-3)"),
    "R5": (r5, "control", "balance-point estimate on recorded runs"),
    "R6": (r6, "control", "calibration waiting for calm, on recorded runs"),
}


def main(argv: list[str]) -> int:
    names = argv or list(TESTS)
    fw = fwcore.Firmware(fwcore.build())
    have = {"": True, "control": fwcore.HAS_CONTROL, "attitude": fwcore.HAS_ATTITUDE}
    results = {}
    for name in names:
        function, needs, title = TESTS[name]
        check = Check()
        try:
            function(fw, check)
        except Exception as error:  # a test that cannot run is an error, pending or not
            results[name] = {"status": "ERROR", "title": title, "detail": [f"{type(error).__name__}: {error}"]}
        else:
            if not have[needs]:
                status = "PENDING"
                missing = "control law" if needs == "control" else "attitude filter"
                detail = [f"pending {missing} (stand-in linked)", *check.said[:2], *check.failed[:2]]
            else:
                status = "FAIL" if check.failed else "PASS"
                detail = check.failed[:6] or check.said[:4]
            results[name] = {"status": status, "title": title, "detail": detail}
        r = results[name]
        print(f"{r['status']:7} {name:4} {r['title']}")
        for line in r["detail"]:
            print(f"             {line}")
    counts = {s: sum(r["status"] == s for r in results.values()) for s in ("PASS", "FAIL", "PENDING", "ERROR")}
    print("model tests:", ", ".join(f"{n} {s.lower()}" for s, n in counts.items() if n))
    (fwcore.BUILD / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 1 if counts["FAIL"] or counts["ERROR"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
