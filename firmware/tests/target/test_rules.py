# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Every safety rule of 04-safety provoked on the linked program itself, on the emulated chip, while it balances a simulated robot.

    python firmware/tests/target/test_rules.py               # every fault once; CI does this
    python firmware/tests/target/test_rules.py --each 20     # every fault on 20 robots, each with its own plant, noise and moment
    python firmware/tests/target/test_rules.py --only SF-8 --first 7 --each 1   # one case again, by its number

A fault is something that happens to the robot, its wires or its power; what must follow is written beside it: motors off at the pins,
in time, with the right reason told over USB. After every case: no rule of the chip broken, no flash and no EEPROM written.
Needs what test_target.py needs. No robot.
"""

from __future__ import annotations

import argparse
import multiprocessing
import struct
import sys
import time

import numpy as np
from elftools.elf.elffile import ELFFile
from rig import LYING, Firmware, Reset, Robot, new_chip

import build_target
import fwcore
import scenario
import world as worlds
from chip import FLASH

SLOT_A = build_target.PLACES["firmware_a"][0]
SAVE, UPDATE = scenario.command(0x30, 0x5356), scenario.command(0x50, 0x5550)
IMAGE: list = []


class Failed(Exception):
    pass


def need(ok: bool, what: str) -> None:
    if not ok:
        raise Failed(what)


class Run:
    """One robot with the program on its chip."""

    def __init__(self, seed: int, lying: bool = False):
        self.rng = np.random.default_rng(490000 + seed)
        self.chip = new_chip()
        self.chip.put(SLOT_A, IMAGE[0])
        self.chip.put(FLASH, IMAGE[0][:8])
        self.chip.power_on()
        self.firmware = Firmware(self.chip)
        self.lying = lying
        p = worlds.parameters(int(self.rng.integers(15)), belt=bool(self.rng.integers(2)))
        place, self.drive = p["place"], p["pitch"]
        self.params, self.seed = p, seed
        self.world = worlds.World(p, place["roll_balance"] + self.rng.uniform(-0.5, 0.5), place["pitch_balance"] + self.rng.uniform(-0.5, 0.5),
                                  seed=seed, lib=IMAGE[1].lib)
        self.world.set(held=True)
        self.robot = Robot(self.firmware, self.world)
        self.k, self.link, self.silent = 0, True, False

    def start(self) -> None:
        self.firmware.start()
        self.steps(5)

    def step(self, rx: bytes = b"") -> bool:
        """One tick; True if the motors are on after it."""
        if self.link and self.k % 40 == 0 and not rx:
            rx = scenario.joystick(None)
        self.k += 1
        self.chip.bluetooth(rx)
        if self.lying:
            self.firmware.sample(LYING)
            self.firmware.tick(data_ready=not self.silent)
            self.robot.motors = self.chip.motors()
        elif self.silent:
            self.firmware.tick(data_ready=False)
            self.robot.motors = self.chip.motors()
            self.world.sensors()
            on, a, b, drive = self.robot.motors
            self.world.step(a, b, drive, on)
        else:
            self.robot.step()
        return self.robot.motors[0]

    def steps(self, n: int) -> None:
        for _ in range(n):
            self.step()

    def stand(self, seconds: float = 2.0) -> None:
        """From power-on to standing freely."""
        self.start()
        self.steps(1195 + int(self.rng.integers(40)))
        need(self.step(scenario.key(1)), f"it starts: {self.events()[-1:]}")
        self.world.set(held=False)
        self.steps(round(200 * seconds) + int(self.rng.integers(200)))
        need(self.robot.motors[0], f"it stands: {self.events()[-1:]}")

    def events(self) -> list[tuple]:
        """(event, tick, three arguments) of every F3 frame so far"""
        out, at, data = [], 0, bytes(self.chip.usb_out)
        while (at := data.find(b"\xaa\xaa\xf3\x0b", at)) >= 0:
            if len(data) >= at + 16 and sum(data[at:at + 15]) & 0xFF == data[at + 15]:
                out.append(struct.unpack(">BI3h", data[at + 4:at + 15]))
                at += 15
            at += 1
        return out

    def modes(self) -> list[int]:
        """The mode in every F2 frame so far, repeats left out."""
        out, at, data = [], 0, bytes(self.chip.usb_out)
        while (at := data.find(b"\xaa\xaa\xf2\x22", at)) >= 0:
            if len(data) >= at + 39 and sum(data[at:at + 38]) & 0xFF == data[at + 38]:
                out += [data[at + 6]] * (out[-1:] != [data[at + 6]])
                at += 38
            at += 1
        return out

    def off_within(self, ticks: int, reasons: tuple[int, ...], rx: bytes = b"") -> int:
        """The ticks until the motors are off."""
        for n in range(1, ticks + 1):
            if not self.step(rx):
                break
            rx = b""
        else:
            raise Failed(f"still on after {ticks} ticks")
        need(self.robot.motors == (False, 0, 0, 0), f"off, but {self.robot.motors}")
        for _ in range(60):
            need(not self.step(), "on again")
        ended = [e for e in self.events() if e[0] == 3]
        need(len(ended) == 1 and ended[0][2] in reasons, f"reason {reasons} expected: {ended}")
        return n

    def refused(self, reason: int, rx: bytes = scenario.key(1), ticks: int = 60) -> None:
        for _ in range(ticks):
            need(not self.step(rx), "it started")
            rx = b""
        told = [e for e in self.events() if e[0] == 2]
        need(bool(told) and told[-1][2] == reason, f"refused with {reason} expected: {told[-1:]}")


# ---- while it balances ----
def tilt(r: Run) -> str:
    r.stand()
    r.world.push(float(r.rng.choice([-1, 1])) * 700, 0, 0, 0.5)
    return f"{r.off_within(200, (1,))} ticks after a push past recovery"


def battery(r: Run) -> str:
    r.stand()
    r.chip.battery(21500)
    r.steps(900)
    r.chip.battery(24000)
    r.steps(100)
    need(r.robot.motors[0], "a dip of 4.5 s is no reason to stop")
    r.chip.battery(22000)
    n = r.off_within(1010, (2,))
    need(n >= 999, f"after {n} ticks already")
    return f"{n} ticks after the voltage fell"


def grabbed(r: Run) -> str:
    r.stand()
    r.world.set(held=True)
    return f"{r.off_within(800, (3, 4, 5, 11))} ticks after it was grabbed"


def blocked(r: Run) -> str:
    r.stand()
    wheel = r.rng.choice(["a", "b"])
    r.world.set(**{f"block_{wheel}": True})
    return f"{r.off_within(200, (3, 4))} ticks after wheel {wheel} was blocked"


def lifted(r: Run) -> str:
    r.stand()
    r.world.set(held="air")
    return f"{r.off_within(600, (3, 5))} ticks after it was lifted"


def in_vain(r: Run) -> str:
    """Question Q29: lifted, and the drive motor can just reach 24.4 counts a tick, below the 25 that SF-5's speed clause looks for."""
    r.stand()
    r.world.drive_strength = min(1.0, (24.4 / r.drive["kv"] + r.drive["uc"]) / 6000)
    r.world.set(held="air")
    # 800 ticks since 3.9.0 (F30; 600 before). Under set 10 the standing wheel no longer drives back to a mark it left (CT-68), so a lifted wheel that can
    # just not reach SF-5's speed runs in vain less hard: 24 robots are off after 0.9 to 3.6 s, two of them after more than 3 (set 9: 0.9 to 2.6, none);
    # with a whole drive after 0.1 to 2.5 s under either set. Every one is switched off; no stop was changed.
    return f"{r.off_within(800, (3, 5, 6))} ticks after it was lifted"


def drive_blocked(r: Run) -> str:
    r.stand()
    r.world.set(block_c=True)
    return f"{r.off_within(2000, (1, 5, 6))} ticks after the drive wheel was blocked"


def link_lost(r: Run) -> str:
    r.stand()
    while r.k % 40 != 1:
        r.step()
    r.link = False
    r.steps(400)                           # 2.9.1 on (SF-6): after 1.0 s it holds its place and balances on ...
    need(r.robot.motors[0], "off within 2 s of the last frame")
    n = 400 + r.off_within(12201, (7,))    # ... and its motors go off 63 s after the last frame
    need(n >= 12598, f"after {n} ticks already")
    return f"{n} ticks after the last frame"


def held_direction(r: Run) -> str:
    r.stand()
    angle = int(r.rng.choice([270, 90, 180, 0, 225]))
    r.step(scenario.joystick(angle))
    r.link = False
    r.steps(140)
    told = [e for e in r.events() if e[0] == 9]
    need(len(told) == 1 and told[0][2] == angle, f"the direction is released by itself: {told}")
    r.link = True
    r.steps(400)
    need(r.robot.motors[0], "and it stands on")
    return "released by itself after 0.6 s"


def frozen_sensor(r: Run) -> str:
    r.stand()
    imu = r.world.sensors()[0]
    r.world.sensors = lambda: (imu, r.world.encoders)
    return f"{r.off_within(25, (8,))} ticks after the readings froze"


def sensor_unplugged(r: Run) -> str:
    r.stand()
    r.chip.sensor.absent = True
    return f"{r.off_within(6, (8,))} ticks after the sensor stopped answering"


def no_data_ready(r: Run) -> str:
    r.stand()
    r.silent = True
    return f"{r.off_within(8, (8,))} ticks after the ready line fell silent"


def false_readings(r: Run) -> str:
    """One reading no body can have made; then one in every third tick."""
    r.stand()
    sensors, axis, size = r.world.sensors, int(r.rng.integers(3)), int(r.rng.choice([-1, 1]) * r.rng.uniform(170, 1900) * 16.4)
    bad = [1]

    def wrong() -> tuple:
        imu, encoders = sensors()
        if bad[0] and r.k % 3 == 0:
            bad[0] -= 1
            imu = list(imu)
            imu[axis] = max(-32768, min(32767, imu[axis] + size))
        return imu, encoders

    r.world.sensors = wrong
    r.steps(200)
    need(r.robot.motors[0], "one false reading is no reason to stop")
    bad[0] = 100000
    return f"{r.off_within(100, (8,))} ticks of one false reading in three"


def false_edges(r: Run) -> str:
    r.stand()
    tick = r.firmware.tick

    def twice(data_ready: bool = True) -> int:
        n = tick(data_ready)
        r.chip.interrupt(40)
        return n

    r.firmware.tick = twice
    return f"{r.off_within(100, (8,))} ticks with a false edge in each"


def slow_wires(r: Run) -> str:
    """The sensor holds its clock line down: the step takes longer than 4 ms."""
    r.stand()
    sensor, tick, armed = r.chip.sensor, r.firmware.tick, [False]
    seen = sensor.set

    def stretched(*args) -> None:
        if armed[0]:
            armed[0] = False
            r.chip._pass(int(0.0042 * r.chip.core_hz))
        seen(*args)

    def slow(data_ready: bool = True) -> int:
        armed[0] = True
        return tick(data_ready)

    sensor.set, r.firmware.tick = stretched, slow
    return f"{r.off_within(6, (10, 8))} ticks of 4.2 ms and more"


def hangs(r: Run) -> str:
    """The program stands still: the watchdog, and after it no start until the power was off."""
    r.stand()
    before = r.chip.seconds
    try:
        for _ in range(100):
            r.chip.wait(0.001)
            r.chip.run(1)
    except Reset as why:
        need(str(why) == "watchdog", str(why))
    else:
        raise Failed("no watchdog reset")
    late = r.chip.seconds - before
    need(late < 0.1, f"only after {late:.3f} s")
    r.lying, r.world.conditions["held"] = False, True
    r.world.set(held=True)
    for flags in (1 << 29, 1 << 26):  # the watchdog's reset, then the reset button
        r.chip.reset(flags)
        need(not r.chip.motors()[0], "motors on out of a reset")
        r.chip.usb_out.clear()
        r.k = 0
        r.start()
        r.steps(1200)
        r.refused(9)
    r.chip.power_on()
    r.chip.usb_out.clear()
    r.start()
    r.steps(1400)
    need(r.step(scenario.key(1)), f"after the power was off it starts again: {r.events()[-1:]}")
    return f"reset after {late * 1000:.0f} ms; no start before the power was off"


def no_number(r: Run) -> str:
    """The attitude's or the control law's memory holds no number any more (SF-22)."""
    r.stand()
    name, words = [("attitude", IMAGE[2]["a"]), ("control", IMAGE[2]["c"])][int(r.rng.integers(2))]
    address, size = words
    value = int(r.rng.choice([0x7FC00000, 0x7F800000, 0xFF800000]))
    if name == "attitude":
        r.chip.uc.mem_write(address + 4 + 4 * int(r.rng.integers(3)), struct.pack("<I", value))  # "up"
        return f"{r.off_within(1, (8,))} tick after it, in the attitude"
    place = 4 * int(r.rng.integers(size // 4))
    r.chip.uc.mem_write(address + place, struct.pack("<I", value))
    for n in range(1, 401):  # some places are whole numbers, or written anew before they are read: then nothing follows
        on, a, b, drive = r.step(), *r.robot.motors[1:]
        need(abs(a) <= 3500 and abs(b) <= 3500 and abs(drive) <= 6000, f"a command past its limit: {r.robot.motors}")
        if not on:
            break
    r.world.set(held=True)
    r.steps(60)
    ended = [e[2] for e in r.events() if e[0] == 3]
    return f"in the control law at +{place}: {'stopped after ' + str(n) + ' ticks, reason ' + str(ended) if ended else 'stands on'}"


def stop_key(r: Run) -> str:
    r.stand()
    way = int(r.rng.integers(3))
    if way == 0:
        need(not r.step(scenario.key(2)), "key 2")
    elif way == 1:
        rubbish = bytes(r.rng.integers(0, 256, 20, dtype=np.uint8)) + b"\x79\x64\x10"
        r.step(rubbish)
        need(not r.step(scenario.key(2)), "key 2 after rubbish")
    else:
        r.chip.button = True
        r.off_within(6, (0,))
        return "by the button"
    r.steps(60)
    need([e[2] for e in r.events() if e[0] == 3] == [0], f"reason 0: {r.events()[-2:]}")
    return "in the tick of its last byte" + (", after rubbish" if way else "")


def not_while_running(r: Run) -> str:
    """SF-16, SF-19: no save, no update, no zeros while it balances."""
    r.stand()
    for rx in (SAVE, UPDATE, scenario.command(0x22, 320), scenario.command(0x32, 0x4446), scenario.command(0x40, 0)):
        r.step(rx)
        r.steps(50)
        told = [e for e in r.events() if e[0] == 8]
        need(bool(told) and told[-1][4] == 1, f"{rx.hex()} refused: {told[-1:]}")
    need(r.robot.motors[0], "and it stands on")
    return "five commands refused"


def fault_hold(r: Run) -> str:
    r.stand()
    r.world.push(700, 0, 0, 0.5)
    r.off_within(200, (1,))
    r.refused(1)
    return "a start right after a fall is refused with the fall's reason"


# ---- before it balances ----
def held_start(r: Run) -> str:
    """From 2.2.0 hands end no start (F6): held 2 degrees off its zeros the motors stay on, gently, and SF-14 ends the start after 10 s. (Until 2.1.1: within 2 s.)"""
    way = [float(r.rng.choice([-2.0, 2.0])) for _ in range(2)]
    r.world = worlds.World(r.params, 3.0 + way[0], 1.0 + way[1], seed=r.seed, lib=IMAGE[1].lib)
    r.world.set(held=True)
    r.robot = Robot(r.firmware, r.world)
    r.start()
    r.steps(1200)
    need(r.step(scenario.key(1)), f"it starts: {r.events()[-1:]}")
    for n in range(1990):
        need(r.step(), f"off after {n} ticks in the hands: {r.events()[-1:]}")
    ticks = 1991 + r.off_within(20, (11,))
    need(r.modes() == [0, 1, 3], f"F2 says off, starting, fault hold: {r.modes()}")  # never 2: it was never running
    return f"{ticks} ticks after a start in the hands, 2 degrees off its zeros; F2: off, starting, fault hold"


def free_start(r: Run) -> str:
    r.stand()
    need(r.modes() == [0, 1, 2], f"F2 says off, starting, running: {r.modes()}")
    r.off_within(2, (0,), scenario.key(2))
    need(r.modes() == [0, 1, 2, 0], f"and off again: {r.modes()}")
    return "F2: off, starting, running, off"


def start_checks(r: Run) -> str:
    r.start()
    r.refused(24)
    r.steps(1200)
    r.chip.battery(22500)
    r.refused(23)
    r.chip.battery(24000)
    r.link = False
    r.steps(210)
    r.chip.button = True
    r.refused(26, b"")
    r.chip.button = False
    r.link = True
    r.steps(50)
    r.robot.world.encoders[0] = 0
    r.lying = True
    r.steps(400)
    r.refused(20, ticks=2200)              # 2.4.0 on: a start that is asked waits up to 10 s for its moment before it is refused
    return "24, 23, 26, 20"


def sensor_missing(r: Run) -> str:
    r.chip.sensor.absent = True
    r.start()
    r.steps(1200)
    r.refused(27)
    return "no start without the angle sensor"


def crystal_dead(r: Run) -> str:
    r.chip.crystal_hz = 8e6
    write = r.chip._mmio_write

    def dead(uc, offset, size, value, base) -> None:
        write(uc, offset, size, value & ~(1 << 16) if base + offset == 0x40021000 else value, base)

    r.chip._mmio_write = dead
    r.chip.power_on()
    r.firmware.sample([0, 0, 0, 286, 857, 16359])
    r.start()
    need(r.chip.core_hz == 64e6, f"it runs on the chip's own clock: {r.chip.core_hz}")
    r.steps(1200)
    r.refused(27)
    return "64 MHz, no start"


CASES = {
    "SF-1 tilt": tilt, "SF-2 battery": battery, "SF-3 grabbed": grabbed, "SF-4 wheel blocked": blocked, "SF-5 drive wheel blocked": drive_blocked,
    "SF-5 motor in vain": in_vain,
    "SF-21 lifted": lifted, "SF-6 link lost": link_lost, "SF-7 held direction": held_direction, "SF-8 frozen": frozen_sensor,
    "SF-8 unplugged": sensor_unplugged, "SF-8 no ready signal": no_data_ready, "SF-8 false readings": false_readings, "SF-8 false edges": false_edges,
    "SF-9 slow step": slow_wires, "SF-10 watchdog": hangs, "SF-22 no number": no_number, "SF-17 stop": stop_key, "SF-16 SF-19 refused": not_while_running,
    "SF-12 fault hold": fault_hold, "SF-14 held start": held_start, "CT-13 free start told": free_start, "SF-13 SF-18 start checks": start_checks, "SF-20 no sensor": sensor_missing,
    "SF-20 no crystal": crystal_dead,
}


def one(job: tuple[str, int]) -> tuple[str, int, bool, str]:
    name, seed = job
    r = None
    try:
        r = Run(seed)
        said = CASES[name](r)
        need(not r.chip.broken, f"rules of the chip: {r.chip.broken[:3]}")
        need(not r.chip.flash_changes and r.chip.eeprom.mem == b"\xff" * len(r.chip.eeprom.mem), "flash or EEPROM written")
        return name, seed, True, said
    except (Failed, Reset, RuntimeError) as why:
        return name, seed, False, f"{type(why).__name__}: {why}"


def prepare(image: bytes, library, places: dict) -> None:
    twin = fwcore.Firmware(library)
    IMAGE[:] = [image, twin, places]


def variables(elf, names: dict[str, str]) -> dict[str, tuple[int, int]]:
    """Where each named variable lies, and its size. names: the variable and the file it is in: control_alg.c has an `a` of its own since 3.2.0, and with two of a
    name this test stopped before its first case (seen in F30; the nightly campaign had shown it since then)."""
    found, file = [], ""
    with elf.open("rb") as f:
        for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols():
            if s["st_info"]["type"] == "STT_FILE":
                file = s.name
            elif s["st_info"]["type"] == "STT_OBJECT":
                found.append((s.name, file.replace("\\", "/").rsplit("/", 1)[-1], s["st_value"], s["st_size"]))
    out = {n: (a, size) for n, where, a, size in found if names.get(n) == where}
    assert len(out) == len(names) and len([1 for n, where, _, _ in found if names.get(n) == where]) == len(names), found
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--each", type=int, default=1)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--only", default="", help="only the cases with this in their name")
    args = parser.parse_args()
    began = time.time()
    elf = build_target.link("firmware_a")
    given = (build_target.image(elf), fwcore.build(), variables(elf, {"a": "attitude.c", "c": "control.c"}))
    jobs = [(name, seed) for seed in range(args.first, args.first + args.each) for name in CASES if args.only in name]
    failed, said = 0, {}
    with multiprocessing.Pool(initializer=prepare, initargs=given) as pool:
        for name, seed, ok, what in pool.imap_unordered(one, jobs):
            said.setdefault(name, []).append((seed, what))
            if not ok:
                failed += 1
                print(f"  FAIL {name}, robot {seed}: {what}", flush=True)
    for name in CASES:
        if name in said:
            first = sorted(said[name])
            print(f"     {name}: {len(first)} times; robot {first[0][0]}: {first[0][1]}")
    print(f"{'FAIL' if failed else 'ok  '} rules on the chip: {len(jobs)} faults, {failed} failed ({time.time() - began:.0f} s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
