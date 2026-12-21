# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""What the tests of the linked programs share: the firmware's 5 ms rhythm on the emulated chip, the simulated robot around it,
and the host's side of the update protocol."""

from __future__ import annotations

import struct
import sys
from pathlib import Path

FW = Path(__file__).resolve().parents[2]
for folder in ("scripts", "tests/model"):
    sys.path.insert(0, str(FW / folder))

from chip import Chip, Reset  # noqa: E402
import world as worlds  # noqa: E402

IRQ_TICK, IRQ_MS = 40, 54
UPRIGHT, LYING = [0, 0, 0, 286, 857, 16359], [0, 0, 0, 0, 16300, 1600]   # the sensor's counts at rest
IDLE = 1500   # instructions of the main loop run between two ticks; the rest of the time is skipped

# The programs tested here are built for an invented board (tests/board/invented_values.h: wheel radius 75 mm, 2356 counts a turn, sensor at 200 mm), so the simulated
# robot around them has that board's sizes and not the real ones world.py has since S25.
worlds.METRES_PER_DRIVE_COUNT, worlds.SENSOR_HEIGHT_M = 2 * 3.14159265 * 0.075 / 2356, 0.2


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = (crc << 1 ^ 0x1021) & 0xFFFF if crc & 0x8000 else crc << 1
    return crc


def new_chip() -> Chip:
    return Chip(FW / "board" / "board_config.h")


class Firmware:
    """The running firmware: 5 ms after 5 ms."""

    def __init__(self, chip: Chip):
        self.chip = chip
        self.sample(UPRIGHT)
        self.took: list[int] = []
        self.period = 0.005          # s from one sample to the next; the sensor's own clock decides
        self.idle = IDLE             # more where the main loop has real work; the chip has time for some 130,000 (bench)

    def start(self, limit: int = 30_000_000) -> None:
        """From the reset to the first tick."""
        begin = self.chip.instructions
        while not self.chip.reg.get(0xE000E104, 0) >> 22 & 1:
            self.chip.run(200_000)
            if self.chip.instructions - begin > limit:
                raise RuntimeError("no tick after the start")

    def sample(self, counts: list[int]) -> None:
        """gyro x y z, accel x y z"""
        self.chip.sensor.mem[0x3B:0x49] = struct.pack(">3hh3h", *counts[3:], 0, *counts[:3])

    def tick(self, data_ready: bool = True) -> int:
        c = self.chip
        end = c.seconds + self.period
        if not data_ready:
            return self._silent_tick()
        n = c.interrupt(IRQ_TICK)
        self.took.append(n)
        for _ in range(5):
            c.run(self.idle // 5)
            c.interrupt(IRQ_MS)
        c.run(1)
        c.wait(max(0.0, end - c.seconds))
        return n

    def _silent_tick(self) -> int:
        """Nothing on the ready line: millisecond by millisecond, and the program's own timer may ask for a step in any of them."""
        c, n = self.chip, 0
        for _ in range(5):
            until = c.seconds + 0.001
            c.run(self.idle // 5)
            c.wait(max(0.0, until - c.seconds))
            c.interrupt(IRQ_MS)
            if c.reg.get(0x40010410, 0) >> 12 & 1:
                n = c.interrupt(IRQ_TICK)
        self.took.append(n)
        return n


class Robot:
    """The simulated robot of tests/model on the emulated chip's pins and wires (signs: tests/board/invented_values.h)."""

    def __init__(self, firmware: Firmware, world):
        self.firmware, self.world, self.motors = firmware, world, (False, 0, 0, 0)

    def step(self) -> None:
        imu, (a, b, drive) = self.world.sensors()
        self.firmware.sample(imu)
        self.firmware.chip.encoders(a, -b, drive)
        self.firmware.tick()
        self.motors = self.firmware.chip.motors()
        on, fly_a, fly_b, drive_cmd = self.motors
        self.world.step(fly_a, fly_b, drive_cmd, on)


class MeasuredRobot(Robot):
    """The same robot, wired as bench day 1 found the real one. Written from the raw facts of 09-open-points ("Measured on the robot"), not from
    board_config.h, so that a wrong value there shows: low enables the reaction wheels; their counters run against the data pack's sign; the
    drive's counter goes down forward, and channel 1 makes it go down; on the body the sensor's +z is up, +y forward, -x left."""

    drive_raw = -1

    @staticmethod
    def seen(imu: list[int]) -> list[int]:
        """The simulation's axes (x backward, y right, z up) as this sensor has them."""
        return [min(v, 32767) for x, y, z in (imu[:3], imu[3:]) for v in (y, -x, z)]

    def step(self) -> None:
        imu, (a, b, drive) = self.world.sensors()
        self.firmware.sample(self.seen(imu))
        self.firmware.chip.encoders(-a, -b, self.drive_raw * drive)
        self.firmware.tick()
        self.motors = self.firmware.chip.motors(measured=True)
        on, fly_a, fly_b, drive_cmd = self.motors
        self.world.step(fly_a, fly_b, drive_cmd, on)


class Host:
    """The PC's side of BL-5: one frame, one answer."""

    def __init__(self, chip: Chip):
        self.chip, self.seq, self.at = chip, 0, len(chip.bt_out)

    def ask(self, kind: int, payload: bytes = b"") -> tuple[int, bytes]:
        """Sends the frame again after a second of silence, five times (BL-5)."""
        self.seq = (self.seq + 1) & 0xFF
        body = bytes([kind, self.seq]) + struct.pack("<H", len(payload)) + payload
        for _ in range(6):
            self.chip.bluetooth(b"\xa5\x5a" + body + struct.pack("<H", crc16(body)))
            answer = self._answer()
            if answer:
                return answer
        return 0, b""

    def _answer(self) -> tuple[int, bytes] | None:
        until = self.chip.seconds + 1.0
        while self.chip.seconds < until:
            self.chip.run(3000)
            out = self.chip.bt_out
            while (start := out.find(b"\xa5\x5a", self.at)) >= 0 and len(out) >= start + 8:
                size = out[start + 4] | out[start + 5] << 8
                if len(out) < start + 8 + size:
                    break
                self.at = start + 8 + size
                frame = bytes(out[start + 2:start + 6 + size])
                if crc16(frame) != out[self.at - 2] | out[self.at - 1] << 8:
                    raise RuntimeError("an answer with a wrong check sum")
                if frame[0] == 0x86:  # busy
                    until = self.chip.seconds + 1.0
                elif frame[1] == self.seq:
                    return frame[0], frame[4:]
        return None

    def upload(self, slot: int, image: bytes) -> tuple[int, bytes]:
        """begin, data, end"""
        answer = self.ask(2, struct.pack("<BI", slot, len(image)) + image[508:512])
        for offset in range(0, len(image), 248):
            if answer[0] != 0x82:
                return answer
            answer = self.ask(3, struct.pack("<I", offset) + image[offset:offset + 248])
        return self.ask(4) if answer[0] == 0x82 else answer


__all__ = ["FW", "LYING", "Chip", "Firmware", "Host", "Reset", "Robot", "crc16", "new_chip"]
