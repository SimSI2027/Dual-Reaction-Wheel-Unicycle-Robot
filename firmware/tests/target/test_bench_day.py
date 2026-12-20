# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The bench session of BENCH-GUIDE.md from the first greeting to the last value, with both linked bench programs on the emulated chip and a
simulated robot whose wiring nobody has told them.

    python firmware/tests/target/test_bench_day.py              # two robots
    python firmware/tests/target/test_bench_day.py --robots 200 # the campaign

Each robot is wired at random: the enable's level, the direction pins, the drive's channels, the signs of the encoders, how the sensor sits,
how much force each motor needs to turn at all, how late the gyro is. The session types what the guide says, over Bluetooth. Checked:
- every value the program prints for board_config.h is the robot's real one, and its verdict on the sensor's delay is right;
- "look" never moves a motor pin. "push" moves one motor at a time, only after its confirmation, never longer than 0.5 s by the clock, also on a
  sensor that runs 15 % slow, and gives the time asked for;
- a wrong number, a key during the push, a drive push skipped ahead and a push after a watchdog reset do what they must.
Needs what test_target.py needs. No robot.
"""

from __future__ import annotations

import argparse
import multiprocessing
import re
import sys
import time

import numpy as np
from rig import Firmware, Reset, new_chip
from test_target import AT_REST, LOADER, MOTOR_PINS

import build_target
import sensor_delay

IMAGES: dict = {}
BUSY = 120000        # instructions of the main loop in a tick: what the chip has time for beside the interrupt, and a little less


class Failed(Exception):
    pass


def need(ok: bool, what: str) -> None:
    if not ok:
        raise Failed(what)


class Robot:
    """Wiring and the little physics a push needs. Body axes: x backward, y right, z up."""

    def __init__(self, rng):
        self.rng = rng
        bit = lambda: int(rng.integers(2))  # noqa: E731
        sign = lambda: int(rng.choice([-1, 1]))  # noqa: E731
        roll, pitch, _ = (int(x) for x in rng.permutation(3))
        self.truth = {"FLY_ENABLE_ACTIVE": bit(), "FLY_A_DIR_POSITIVE": bit(), "FLY_B_DIR_POSITIVE": bit(), "DRIVE_FWD_IS_CH1": bit(),
                      "FLY_A_ENCODER_SIGN": sign(), "FLY_B_ENCODER_SIGN": sign(), "DRIVE_ENCODER_SIGN": sign(), "DRIVE_COUNTS_PER_TURN": int(rng.integers(400, 6000)),
                      "IMU_ROLL_AXIS": roll, "IMU_ROLL_SIGN": sign(), "IMU_PITCH_AXIS": pitch, "IMU_PITCH_SIGN": sign()}
        w = self.truth
        third = -w["IMU_ROLL_SIGN"] * w["IMU_PITCH_SIGN"] * (1 if (roll + 1) % 3 == pitch else -1)
        self.mount = np.zeros((3, 3))                   # sensor = mount x body
        self.mount[roll, 0], self.mount[pitch, 1], self.mount[3 - roll - pitch, 2] = w["IMU_ROLL_SIGN"], -w["IMU_PITCH_SIGN"], third
        self.fly_friction, self.drive_friction = rng.uniform(60, 220), rng.uniform(420, 690)
        self.late = rng.uniform(3.0, 17.0)              # ms
        self.up = np.array([0.0, -1.0, 0.0])            # lying on its left side: what the accelerometer feels, in g
        self.hands = np.zeros(3)                        # counts a tick by hand: A, B, drive, in the direction of the arrows
        self.speed = np.zeros(3)
        self.rock = 0.0
        self.past = [np.zeros(3)] * 8
        self.battery = False
        self.part = np.zeros(3)

    def step(self, pins: tuple, dirs: tuple, duty: tuple) -> tuple[list[int], list[int]]:
        """One tick: pins as AT_REST, the direction levels, the duties -> the sensor's counts, the timers' counts"""
        fly_on = self.battery and pins[0] == self.truth["FLY_ENABLE_ACTIVE"]
        drive_on = self.battery and pins[1] == 1
        for i in (0, 1):
            way = 1 if dirs[i] == self.truth[f"FLY_{'AB'[i]}_DIR_POSITIVE"] else -1
            push = way * max(0.0, duty[i] - self.fly_friction) if fly_on else 0.0
            # as recorded on bench day 1: 26,600 to 35,200 counts in 0.4 s at 300, a time constant of about 0.12 s; it runs out far more slowly
            self.speed[i] += 0.042 * (2.6 * push - self.speed[i]) if push else -0.01 * self.speed[i]
        push = (duty[2] - duty[3]) * (1 if self.truth["DRIVE_FWD_IS_CH1"] else -1) if drive_on else 0.0
        self.speed[2] += 0.2 * (np.sign(push) * max(0.0, abs(push) - self.drive_friction) * 0.03 - self.speed[2])
        before = self.past[-1]
        self.past = [*self.past[1:], self.speed.copy()]
        # the gyro feels the body rock against wheel A and B, late by `late` ms; its own sample is the rate at that moment
        at = self.late / 5.0
        whole, share = int(at), at - int(at)
        then = self.past[-1 - whole] * (1 - share) + self.past[-2 - whole] * share
        rate = np.array([-0.4 * (then[0] - then[1]), 0.1 * (then[0] + then[1]), 0.0]) + self.rng.normal(0, 1.5, 3)
        gyro = self.mount @ rate
        accel = self.mount @ self.up * 16384 + self.rng.normal(0, 30, 3)
        # what the encoders count is the way: the mean of the speeds at both ends of the tick
        moved = 0.5 * (before + self.past[-1]) + self.hands + self.part
        counts = np.floor(moved)
        self.part = moved - counts
        signs = [self.truth[k] for k in ("FLY_A_ENCODER_SIGN", "FLY_B_ENCODER_SIGN", "DRIVE_ENCODER_SIGN")]
        return [int(round(x)) for x in (*gyro, *accel)], [int(c) * s for c, s in zip(counts, signs)]


class Session:
    def __init__(self, name: str, robot: Robot):
        self.name, self.robot = name, robot
        self.chip = new_chip()
        self.chip.put(LOADER, IMAGES[name])
        self.chip.battery_mv = 4500                     # only USB
        self.chip.power_on()
        self.begin()

    def begin(self) -> None:
        self.firmware = Firmware(self.chip)
        self.firmware.start()
        self.pushes: list[tuple[str, float, int]] = []  # what was on, seconds, ticks
        self.on = None
        self.duty_seen = 0
        self.busy = 0                                   # ticks in which the main loop has much to work out

    def tick(self) -> None:
        c = self.chip
        pins = tuple(c.driven(p) for p in MOTOR_PINS)
        reg = c.reg
        timer = [reg.get(0x40012C34, 0), reg.get(0x40012C40, 0), reg.get(0x40013434, 0), reg.get(0x40013438, 0)]
        duty = [d if p == 2 else 0 for d, p in zip(timer, pins[2:])]
        live = [n for n, d in zip(("a", "b", "d", "d"), duty) if d]
        what = None if pins == AT_REST else "+".join(sorted(set(live))) or "enable"
        if what != (self.on[0] if self.on else None):
            if self.on:
                self.pushes.append((self.on[0], c.seconds - self.on[1], self.on[2]))
            self.on = (what, c.seconds, 0) if what else None
        if self.on:
            self.on = (self.on[0], self.on[1], self.on[2] + 1)
            self.duty_seen = max(self.duty_seen, *duty)
        imu, counts = self.robot.step(pins, (c.driven("BOARD_FLY_A_DIR_PIN"), c.driven("BOARD_FLY_B_DIR_PIN")), duty)
        self.firmware.sample(imu)
        c.encoders(*counts)
        self.busy = 90 if self.on else max(0, self.busy - 1)
        self.firmware.idle = BUSY if self.busy else 4000
        self.firmware.tick()

    def ticks(self, n: int) -> None:
        for _ in range(n):
            self.tick()

    def type(self, line: str, n: int = 60) -> str:
        at = len(self.chip.bt_out)
        self.busy = 10
        self.chip.bluetooth(line.encode() + b"\r\n")
        self.ticks(n)
        for _ in range(400):                            # 9600 baud: until it has said all of it
            size = len(self.chip.bt_out)
            self.ticks(20)
            if len(self.chip.bt_out) == size:
                break
        return bytes(self.chip.bt_out[at:]).decode("ascii")

    def settle(self) -> None:
        for _ in range(60):
            self.ticks(20)
            if np.abs(self.robot.speed).max() < 1 and not self.robot.hands.any():
                break
        self.ticks(220)

    def look(self) -> None:
        """Part E of the guide."""
        robot, t = self.robot, self.robot.truth
        need("build LOOK" in self.greeting() if self.name == "bench_look" else "build PUSH" in self.greeting(), "it says what it is")
        a = np.radians(robot.rng.uniform(35, 55))
        for word, up in (("up", (0, 0, 1)), ("forward", (np.sin(a), 0, np.cos(a))), ("left", (0, np.sin(a), np.cos(a)))):
            robot.up = np.array(up, float)
            answer = self.type(word, 280)
        self.compare(answer, ("IMU_ROLL_AXIS", "IMU_ROLL_SIGN", "IMU_PITCH_AXIS", "IMU_PITCH_SIGN"))
        robot.up = np.array([0.0, -1.0, 0.0])
        for i, wheel in enumerate("ab"):
            self.type("zero")
            robot.hands[i] = 25
            self.ticks(170)
            robot.hands[i] = 0
            self.compare(self.type(f"turn {wheel}"), (f"FLY_{wheel.upper()}_ENCODER_SIGN",))
        self.type("zero")
        turns = 5
        whole = t["DRIVE_COUNTS_PER_TURN"] * turns
        for _ in range(whole // 100):
            robot.hands[2] = 100
            self.tick()
        robot.hands[2] = whole % 100
        self.tick()
        robot.hands[2] = 0
        self.ticks(2)
        self.compare(self.type(f"roll {turns}"), ("DRIVE_ENCODER_SIGN", "DRIVE_COUNTS_PER_TURN"))

    def greeting(self) -> str:
        self.ticks(100)
        return bytes(self.chip.bt_out).decode("ascii")

    def compare(self, answer: str, names) -> None:
        told = {n: int(v) for n, v in re.findall(r"#define BOARD_(\w+) \(?(-?\d+)\)?\r", answer)}
        for name in names:
            right = self.robot.truth[name]
            need(name in told and abs(told[name] - right) <= (right // 100 if name == "DRIVE_COUNTS_PER_TURN" else 0), f"{name} is {right}; told {told}: {answer!r}")

    def push(self, what: str, n: int = 260, code: int = 0) -> str:
        """The line, the number it names (plus `code`), and what it says when it is over."""
        self.settle()
        answer = self.type(what, 30)
        found = re.search(r": go (\d+)", answer)
        need(found is not None, f"{what}: READY expected: {answer!r}")
        number = (int(found[1]) - 10 + code) % 90 + 10
        return self.type(f"go {number}", n)

    def only(self, before: int, what: str, ms: int) -> None:
        """Since then exactly one push, of this motor, for this long."""
        pushes = self.pushes[before:]
        need(len(pushes) == 1 and pushes[0][0] == what and abs(pushes[0][1] - ms / 1000) <= 0.006, f"one push of {what} for {ms} ms expected: {pushes}")


def day(number: int) -> str:
    rng = np.random.default_rng(790000 + number)
    robot = Robot(rng)
    # E: look
    s = Session("bench_look", robot)
    s.look()
    need("answers at 80 " in s.type("eeprom", 200), "the EEPROM")
    need("missed samples 0, false edges 0" in s.type("stats"), "statistics")
    robot.battery = True
    s.chip.battery(24300)
    s.ticks(200)
    need("no motor code" in s.type("pulse a 1 150") and "no motor code" in s.type("enable 1"), "look has no pushes")
    board = s.type("board", 150)
    need(board.count("BOARD_OPEN") == 4, f"four values stay open: {board!r}")
    need(not s.pushes and s.on is None, f"look never moves a motor pin: {s.pushes}")
    need(not s.chip.broken and not s.chip.flash_changes, f"rules of the chip: {s.chip.broken[:2]}")

    # F: push
    robot.battery = False
    s = Session("bench_push", robot)
    s.look()
    need(not s.pushes, "nothing moved before the first push")
    s.type("enable 1")
    need("dry run" in s.push("pulse a 1 150"), "F2: a dry run")
    s.only(0, "a", 200)
    s.settle()
    answer = s.type("pulse a 1 150 500", 30)
    s.type(f"go {re.search(r': go (\d+)', answer)[1]}", 60)
    answer = s.type("x", 60)
    need("stopped by a received key" in answer and s.pushes[-1][1] < 0.45, f"F3: a key ends it: {answer!r}, {s.pushes}")
    n = len(s.pushes)
    need("Refused" in s.push("pulse a 1 150", code=1) and len(s.pushes) == n, "a wrong number moves nothing")
    robot.battery = True
    s.chip.battery(24300)
    s.ticks(200)
    level = 1
    answer = s.push("pulse a 1 300")
    if "did not turn" in answer:
        need(robot.truth["FLY_ENABLE_ACTIVE"] == 0, f"the right level must turn it: {answer!r}")
        level = 0
        s.type("enable 0")
        answer = s.push("pulse a 1 300")
    need(level == robot.truth["FLY_ENABLE_ACTIVE"], "the level")
    s.compare(answer, ("FLY_ENABLE_ACTIVE", "FLY_A_DIR_POSITIVE"))
    for what, name in (("pulse a 0 300", "A"), ("pulse b 1 300", "B"), ("pulse b 0 300", "B")):
        n = len(s.pushes)
        s.compare(s.push(what), ("FLY_ENABLE_ACTIVE", f"FLY_{name}_DIR_POSITIVE"))
        s.only(n, name.lower(), 200)
    s.settle()
    need("at most 100 more" in s.type("pulse d 1 700"), "the drive is not pushed hard at once")
    for side in (1, 0):
        for power in range(400 if side else power, 801, 100):  # the program asks for 100 more if it did not turn
            n = len(s.pushes)
            answer = s.push(f"pulse d {side} {power}")
            s.only(n, "d", 200)
            if "did not turn" not in answer:
                break
        s.compare(answer, ("DRIVE_FWD_IS_CH1",))
    need(s.duty_seen <= 800, f"never more than 800: {s.duty_seen}")
    s.type("delay clear")
    usb_at = len(s.chip.usb_out)
    for _ in range(2):
        for what in ("a 1", "a 0", "b 1", "b 0"):
            s.push(f"pulse {what} 300 400", 320)
    answer = s.type("delay")
    told = re.search(r"The gyro is (\d+\.\d) ms behind the wheel \(8 pushes, fit (\d+) %\)", answer)
    need(told is not None and abs(float(told[1]) - robot.late) <= 1.5, f"{robot.late:.1f} ms late: {answer!r}")
    each = [sensor_delay.one(p) for p in sensor_delay.read(bytes(s.chip.usb_out[usb_at:]).decode("ascii"))]
    good = [x[1] for x in each if sensor_delay.counts(x)]  # sixteen pushes and its whole verdict: scripts/test_push_runner.py
    need(len(each) == 8 and len(good) >= 4 and abs(np.median(good) - robot.late) <= 1.5, f"{robot.late:.1f} ms late, from the USB lines: {each}")
    # it reads up to 1.5 ms off (as in tests/host/test_bench.c), hardly ever too early: a late sensor must not be called good
    need("GOOD" not in answer if robot.late > 11.25 else "GOOD" in answer or robot.late > 8.75, f"the verdict at {robot.late:.1f} ms: {answer!r}")
    s.compare(s.type("board", 250), robot.truth)
    # a sensor that runs slow: the push is measured by the clock as well
    s.firmware.period = 0.00575
    n = len(s.pushes)
    s.push("pulse b 1 100 500", 320)
    need(len(s.pushes) == n + 1 and s.pushes[-1][1] <= 0.508, f"half a second at most on a slow sensor: {s.pushes[n:]}")
    s.firmware.period = 0.005
    need(all(p[1] <= 0.508 and p[0] in ("a", "b", "d") for p in s.pushes), f"one motor at a time, at most 0.5 s: {s.pushes}")
    # it hangs in the middle of a push: the watchdog, pins at rest, and no more pushes
    s.settle()
    answer = s.type("pulse a 1 200 500", 30)
    s.type(f"go {re.search(r': go (\d+)', answer)[1]}", 0)
    s.ticks(20) if s.on is None else None
    try:
        for _ in range(100):
            s.chip.wait(0.001)
            s.chip.run(1)
        raise Failed("no watchdog reset")
    except Reset as why:
        need(str(why) == "watchdog", str(why))
    for flags in (1 << 29, 1 << 26):                    # and then the reset button: it still knows
        s.chip.reset(flags)
        s.begin()
        need("watchdog" in s.type("pulse a 1 200", 60) and not s.pushes, "no push after a watchdog reset")
    need(not s.chip.broken and not s.chip.flash_changes and s.chip.eeprom.mem == b"\xff" * len(s.chip.eeprom.mem), f"rules of the chip: {s.chip.broken[:2]}")
    return f"gyro {robot.late:.1f} ms late, told {told[1]} (fit {told[2]} %)"


def one(number: int) -> tuple[int, bool, str]:
    try:
        return number, True, day(number)
    except (Failed, Reset, RuntimeError) as why:
        return number, False, f"{type(why).__name__}: {why}"


def prepare(images: dict) -> None:
    IMAGES.update(images)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--robots", type=int, default=2)
    parser.add_argument("--first", type=int, default=0)
    args = parser.parse_args()
    began = time.time()
    images = {name: build_target.image(build_target.link(name)) for name in build_target.BENCHES}
    failed = 0
    with multiprocessing.Pool(initializer=prepare, initargs=(images,)) as pool:
        for number, ok, what in pool.imap_unordered(one, range(args.first, args.first + args.robots)):
            failed += not ok
            if not ok or number < args.first + 3:
                print(f"  {'   ' if ok else 'FAIL'} robot {number}: {what}", flush=True)
    print(f"{'FAIL' if failed else 'ok  '} bench days: {args.robots} robots wired at random, {failed} failed ({time.time() - began:.0f} s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
