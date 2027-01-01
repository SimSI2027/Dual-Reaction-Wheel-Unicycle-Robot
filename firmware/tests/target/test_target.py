# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The linked programs themselves, instruction by instruction on an emulated chip (chip.py): the bootloader and the firmware of both
slots as build_target.py makes them, with invented board values. Needs ziglang, unicorn, pyelftools, cryptography, numpy.

    python firmware/tests/target/test_target.py

The update's signing key is test key 1 of RFC 8032, a published test key; its public half is put into the emulated flash only.
"""

from __future__ import annotations

import ctypes
import json
import multiprocessing
import os
import re
import struct
import sys
import time

import numpy
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from elftools.elf.elffile import ELFFile
from rig import IRQ_MS, IRQ_TICK, LYING, UPRIGHT, Firmware, Host, Reset, Robot, new_chip
from unicorn.arm_const import UC_ARM_REG_R1, UC_ARM_REG_XPSR

import build_target
import fwcore
import pack_image
import scenario
import test_pack_image
import world as worlds

LOADER, STATE, SLOT = 0x08000000, 0x08008000, {"a": 0x08009000}   # 3.9.0 (F30): one slot, 220 kB, to the end of the flash
SLOT_SIZE = 0x37000
KEY = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(test_pack_image.RFC_SEED))
STATUS = re.compile(rb"A:(-?\d+\.\d)B:(-?\d+\.\d)C:(-?\d+\.\d\d)VD:")
checks = failed = 0


def check(ok: bool, what: str) -> None:
    global checks, failed
    checks += 1
    if not ok:
        failed += 1
        print(f"  FAIL {what}")


def packed(images: dict[str, bytes], slot: str, version: str) -> bytes:
    return pack_image.pack(images[f"firmware_{slot}"], slot.upper(), KEY, pack_image.parse_version(version), 1)


def chip_with_loader(images: dict, key: bool = True):
    chip = new_chip()
    loader = bytearray(images["bootloader"])
    if key:
        at = build_target.symbols(build_target.OUT / "bootloader.elf")["bl_public_key"] - LOADER
        assert loader[at:at + 32] == bytes(32), "the repository's bootloader holds no key"
        loader[at:at + 32] = pack_image.public_bytes(KEY)
    chip.put(LOADER, loader)
    chip.power_on()
    return chip


def until_reset(step, limit: int) -> str:
    try:
        for _ in range(limit):
            step()
    except Reset as reset:
        return str(reset)
    return "no reset"


def firmware_runs(chip, slot: str) -> Firmware:
    firmware = Firmware(chip)
    firmware.sample(LYING)  # only a robot that lies still may leave the program (SF-16)
    firmware.start()
    base = chip.reg[0xE000ED08]
    check(base == SLOT[slot] + 512, f"the firmware of slot {slot} runs, not the one at {base:#x}")
    return firmware


def beats(firmware: Firmware, n: int) -> None:
    """n ticks with the app's heartbeat"""
    for i in range(n):
        if i % 40 == 0:
            firmware.chip.bluetooth(scenario.joystick(None))
        firmware.tick()


def waits_for_update(chip) -> tuple[int, bytes]:
    """From a reset: the bootloader in update mode, nothing started: its answer to "hello" (kind 0x81 and the info). (0, b"") if it starts a firmware.
    A start is decided within 20 million instructions (the hash of a full slot takes 12 million); then it is asked."""
    for _ in range(100):
        chip.run(200_000)
        if chip.reg.get(0xE000ED08) == SLOT["a"] + 512:
            return 0, b""
    return Host(chip).ask(1)


def update(images: dict) -> None:
    """07-bootloader from an empty chip to the second update, with a broken image, a trial that fails and power cuts. One slot since 3.9.0."""
    chip = chip_with_loader(images, key=False)
    host = Host(chip)
    kind, info = host.ask(1)
    check(kind == 0x81 and info[21:25] == bytes(4) and chip.core_hz == 64e6, "an empty chip waits for an update; no key built in")
    check(info[:3] == bytes([1, 1, 0]) and info[14:19] == bytes(5), f"the bootloader says it is 1.1, with one slot ({info.hex()})")
    before = packed(images, "a", "2.0.0")
    chip.put(SLOT["a"], before)
    kind, code = host.upload(0, packed(images, "a", "2.0.1"))
    check(kind == 0x83 and code[1] == 10 and bytes(chip.read(SLOT["a"], len(before))) == before and host.ask(5, b"\0")[0] == 0x83,
          f"without a key an update is refused before anything is erased ({kind:#x} {code.hex()})")

    chip = chip_with_loader(images)
    host = Host(chip)
    kind, code = host.upload(0, packed(images, "a", "2.0.0"))
    check(kind == 0x84, f"upload into the slot, with the real signature check ({kind:#x} {code.hex()})")
    check(host.ask(5, b"\0")[0] == 0x82, "activate")
    check(until_reset(lambda: chip.run(1_000_000), 400) == "reset", "the bootloader restarts the chip")
    chip.reset()
    firmware = firmware_runs(chip, "a")
    check(chip.driven("BOARD_FLY_ENABLE_PIN") == 1 and chip.driven("BOARD_DRIVE_ENABLE_PIN") == 0, "the motors are off")
    check(until_reset(lambda: beats(firmware, 40), 200) == "reset", "the trial firmware confirms itself by a reset (BL-4)")
    check(chip.reg.get(0x40006C04) not in (None, 0), "a request word is left for the bootloader")
    chip.reset()
    firmware = firmware_runs(chip, "a")
    check(until_reset(lambda: beats(firmware, 40), 100) == "no reset", "confirmed: it stays")
    chip.power_on()
    firmware = firmware_runs(chip, "a")
    beats(firmware, 600)  # it must have been still for 2 s

    # command 50: back into the bootloader
    chip.bluetooth(scenario.command(0x50, 0x5550))
    check(until_reset(lambda: beats(firmware, 40), 20) == "reset", "command 50 leaves the firmware")
    asked = chip.reg[0x40006C04]
    chip.reset()
    host = Host(chip)
    kind, info = host.ask(1)
    check(kind == 0x81 and info[9] & 3 == 3 and info[25 - 4:25] != bytes(4), "update mode; the slot valid and confirmed")
    confirmed_state = chip.read(LOADER, 0x40000)
    image = packed(images, "a", "2.0.1")
    kind, code = host.upload(1, image)
    check(kind == 0x83 and code[1] == 2 and chip.read(LOADER, 0x40000) == confirmed_state, f"what was slot B is refused, nothing erased ({kind:#x} {code.hex()})")
    kind, code = host.upload(0, image + bytes(SLOT_SIZE + 4 - len(image)))
    check(kind == 0x83 and code[1] == 3 and chip.read(LOADER, 0x40000) == confirmed_state, f"more than the slot holds is refused, nothing erased ({kind:#x} {code.hex()})")

    # a broken image over the program that ran: refused, never started; the bootloader waits, and takes the whole one
    broken = bytearray(image)
    broken[5000] ^= 1
    kind, code = host.upload(0, bytes(broken))
    check(kind == 0x85 and code == b"\x06" and host.ask(5, b"\0")[0] == 0x83, "one wrong bit: hash refused, not activated")
    for how in ("reset", "power"):
        chip.reset() if how == "reset" else chip.power_on()
        kind, info = waits_for_update(chip)
        check(kind == 0x81 and info[9] & 3 == 0 and chip.motors() == (False, 0, 0, 0), f"after a {how} the broken image is not started: update mode, motors off ({kind:#x})")
    host = Host(chip)
    kind, code = host.upload(0, image)
    check(kind == 0x84 and host.ask(5, b"\0")[0] == 0x82, "the whole image is taken after it, and activated")
    check(until_reset(lambda: chip.run(1_000_000), 400) == "reset", "restart")

    # the trial never confirms itself (no app talks to it): after three starts it is given up, and there is no other program: update mode
    chip.reset()
    starts = []
    for _ in range(3):
        firmware = Firmware(chip)
        firmware.sample(LYING)
        firmware.start()
        starts.append("a" if chip.reg[0xE000ED08] == SLOT["a"] + 512 else "?")
        for _ in range(300):
            firmware.tick()
        chip.reset(1 << 26)  # the reset button
    kind, info = waits_for_update(chip)
    check(starts == ["a"] * 3 and kind == 0x81 and info[9] & 4 and info[20] == 1 and chip.motors() == (False, 0, 0, 0),
          f"a trial nobody confirms is given up after three starts: update mode, nothing started ({starts}, {kind:#x})")
    host = Host(chip)
    check(host.upload(0, image)[0] == 0x84 and host.ask(5, b"\0")[0] == 0x82, "and the update, sent again, is taken")
    check(until_reset(lambda: chip.run(1_000_000), 400) == "reset", "restart")
    chip.reset()
    firmware = firmware_runs(chip, "a")
    check(until_reset(lambda: beats(firmware, 40), 200) == "reset", "this time the trial confirms itself")
    chip.reset()
    firmware_runs(chip, "a")

    # power cuts, each during an upload from the confirmed state: the old program (cut inside the first record), or nothing; never half a program
    state = chip.read(LOADER, 0x40000)
    image = packed(images, "a", "2.0.2")
    ran = []
    for cut in (0, 7, 8, 58, 200, 9000):
        chip.put(LOADER, state)
        chip.power_on()
        chip.reg[0x40006C04] = asked  # as command 50 left it
        chip.reset()
        chip.run(3_000_000)
        chip.cut_after = cut
        try:
            Host(chip).upload(0, image)
            check(False, f"the power fails at flash operation {cut}")
        except Reset:
            pass
        chip.cut_after = None
        chip.power_on()
        kind, info = waits_for_update(chip)
        if kind == 0x81:
            ran.append("-")
            check(info[9] & 2 == 0 and chip.motors() == (False, 0, 0, 0), f"cut {cut}: update mode, nothing confirmed, motors off")
            if ran.count("-") > 1 and cut != 9000:
                continue   # the upload again takes half a minute here: after the first such cut and after the last (test_power.py: after every one)
            host = Host(chip)
            check(host.upload(0, image)[0] == 0x84 and host.ask(5, b"\0")[0] == 0x82, f"cut {cut}: the same update, sent again, goes through")
            check(until_reset(lambda: chip.run(1_000_000), 400) == "reset", "restart")
            chip.reset()
            firmware_runs(chip, "a")
        else:
            ran.append("old")
            check(chip.read(SLOT["a"], SLOT_SIZE) == state[SLOT["a"] - LOADER:], f"cut {cut}: the old program runs, and not a byte of it has changed")
    check(ran[0] == "old" and ran[-1] == "-" and ran == sorted(ran, reverse=True), f"power cuts in an upload: the old program only before \"begin\" is on flash: {ran}")
    touched = {("state" if a < SLOT["a"] else "slot") if a >= STATE else "loader" for _, a in chip.flash_changes}
    check("loader" not in touched, "the bootloader never touches itself")
    check(not chip.broken, f"rules of the chip: {chip.broken[:3]}")


def flash_guard(images: dict) -> None:
    """BL-6 in the flash driver itself, past the protocol: every page of the chip, with each slot open, in the linked bootloader."""
    chip = chip_with_loader(images)
    chip.run(3_000_000)  # it waits for an update
    symbols = build_target.symbols(build_target.OUT / "bootloader.elf")
    _, program, erase, _ = struct.unpack("<4I", chip.read(symbols["BOOT_FLASH"], 16))
    wrong = []
    for opened, base in ((0xFF, None), (0, SLOT["a"]), (1, None), (2, None)):   # 1: what was slot B
        chip.call(symbols["boot_flash_open_slot"], 0, opened)
        for page in range(LOADER, LOADER + 0x40000 + 0x1000, 0x800):
            chip.run(5000)  # its own loop feeds the watchdog
            allowed = STATE <= page < SLOT["a"] or (base is not None and base <= page < base + SLOT_SIZE)
            before = len(chip.flash_changes)
            if (chip.call(erase, 0, page) == 0) != allowed or (len(chip.flash_changes) > before) != allowed:
                wrong.append(("erase", opened, hex(page)))
            before = len(chip.flash_changes)
            if (chip.call(program, 0, page + 0x7FE, 0x1234) == 0) != allowed or (len(chip.flash_changes) > before) != allowed:
                wrong.append(("program", opened, hex(page)))
            if allowed and chip.call(program, 0, page + 0x7FE, 0x1200) == 0:
                wrong.append(("program twice", opened, hex(page)))
            if chip.call(erase, 0, page + 2) == 0 or chip.call(program, 0, page + 1, 0) == 0:
                wrong.append(("odd address", opened, hex(page)))
    check(not wrong, f"the flash driver refuses every page but the boot state's and the open slot's (one slot, to the end of the flash): {wrong[:3]}")
    check(not chip.broken and chip.reg[0x40022010] & 0x80, f"and locks the flash again: {chip.broken[:3]}")


def interrupted_condition() -> None:
    """The chip model itself (FABLE-S8): an interrupt between IT and the instruction it governs. Ten instructions by hand, with that
    instruction on a 1 KB page, where Unicorn ends a block: whether the firmware has such a place changes with every build."""
    program = (0x2100, 0x2601, 0x0776, 0x275A, 0xBF00, 0x2800, 0xBF08, 0x2101, 0xE7FE)  # r1 = 0; r6 = RAM; r7 = 0x5A; if (r0 == 0) r1 = 1
    for r0 in (0, 1):
        for way in ("interrupt", "call"):
            chip = new_chip()
            chip.put(LOADER, struct.pack("<II", 0x2000C000, LOADER + 0x7F1))
            chip.put(LOADER + 4 * (16 + 54), struct.pack("<I", LOADER + 0x901))
            chip.put(LOADER + 0x7F0, struct.pack("<10H", 0x2000 | r0, *program))
            chip.put(LOADER + 0x900, struct.pack("<2H", 0x6037, 0x4770))  # the handler: *r6 = r7, and back
            chip.power_on()
            chip.reg[0xE000E104] = 1 << (54 - 32)
            for _ in range(20):
                chip.run(1)
                if chip.pc == LOADER + 0x801:
                    break
            inside = chip.uc.reg_read(UC_ARM_REG_XPSR) & 0x0600FC00
            chip.interrupt(54) if way == "interrupt" else chip.call(LOADER + 0x900)
            stored = chip.read(0x20000000, 4)
            chip.run(20)
            check(inside != 0 and stored == b"\x5a\0\0\0" and chip.uc.reg_read(UC_ARM_REG_R1) == (r0 == 0),
                  f"{way} inside an IT block, r0 = {r0}: the handler runs from its first instruction, the condition still holds after it "
                  f"({inside:#x}, {stored.hex()})")


def ready(images: dict, slot: str = "a"):
    """A chip with the firmware alone: its vectors stand in for the bootloader's."""
    chip = new_chip()
    chip.put(SLOT[slot] + 512, images[f"firmware_{slot}"])
    chip.put(LOADER, images[f"firmware_{slot}"][:8])
    chip.power_on()
    return chip


def driven(chip) -> tuple | None:
    """What drives a motor right now; None = nothing: both bridges off (or left to the board) and no duty on any of the four outputs."""
    fly, drive = chip.driven("BOARD_FLY_ENABLE_PIN"), chip.driven("BOARD_DRIVE_ENABLE_PIN")
    return (fly, drive, chip.motors()) if fly not in (None, 1) or drive not in (None, 0) or any(chip.motors()[1:]) else None


def switched_on(images: dict) -> None:
    """2.0.0 in a robot that lies on its side (bench day 3, step 4): switched on five times, the pins looked at every 5000 instructions from the
    first one on, through the bootloader into the firmware, then 3 s of ticks with the app linked and one press of the robot's button. No motor."""
    chip, loud = chip_with_loader(images), []
    host = Host(chip)
    check(host.upload(0, packed(images, "a", "2.0.0"))[0] == 0x84 and host.ask(5, b"\0")[0] == 0x82, "upload into slot A, and activate")
    until_reset(lambda: chip.run(1_000_000), 400)
    chip.reset()
    firmware = firmware_runs(chip, "a")
    check(until_reset(lambda: beats(firmware, 40), 200) == "reset", "it confirms itself")
    chip.reset()  # the bootloader writes it down; without this the third switching on would end the trial
    firmware_runs(chip, "a")

    def look() -> None:
        if driven(chip):
            loud.append(driven(chip))

    for start in range(5):
        chip.power_on()
        firmware = Firmware(chip)
        firmware.sample(LYING)
        looks = 0
        while not chip.reg.get(0xE000E104, 0) >> 22 & 1 and looks < 40_000:
            look()
            chip.run(5000)
            looks += 1
        check(chip.reg[0xE000ED08] == SLOT["a"] + 512, f"switched on {start + 1}: no firmware after {looks} looks")
        for k in range(600):
            if k % 40 == 0:
                chip.bluetooth(scenario.joystick(None))
            chip.button = 400 <= k < 430
            firmware.tick()
            look()
        check(not loud, f"switched on {start + 1}, lying, linked, button pressed: nothing is ever driven: {loud[:2]}")


def arithmetic(images: dict) -> None:
    """The float helpers as compiled for the chip, and that these are the ones the program calls. test_soft_float tries millions on the PC."""
    chip = ready(images)
    Firmware(chip).start()
    symbols = build_target.symbols(build_target.OUT / "firmware_a.elf")
    rng = numpy.random.default_rng(7)
    a = rng.integers(0, 1 << 32, 4000, dtype=numpy.uint32)
    b = rng.integers(0, 1 << 32, 4000, dtype=numpy.uint32)
    b[:3000] = (a[:3000] + rng.integers(-(1 << 27), 1 << 27, 3000)).astype(numpy.uint32) ^ (rng.integers(0, 2, 3000) << 31).astype(numpy.uint32)
    awkward = numpy.array([0, 1 << 31, 1, 0x7FFFFF, 0x800000, 0x3F800000, 0xBF800000, 0x7F7FFFFF, 0x7F800000, 0xFF800000, 0x7FC00000], numpy.uint32)
    a = numpy.concatenate([a, numpy.repeat(awkward, len(awkward))])
    b = numpy.concatenate([b, numpy.tile(awkward, len(awkward))])
    x, y = a.view(numpy.float32), b.view(numpy.float32)
    with numpy.errstate(all="ignore"):
        right = {"fadd": x + y, "fsub": x - y, "fmul": x * y, "fcmplt": x < y, "fcmple": x <= y, "fcmpgt": x > y, "fcmpge": x >= y, "fcmpeq": x == y}
    for name, expected in right.items():
        if expected.dtype == numpy.float32:
            expected = numpy.where(numpy.isnan(expected), numpy.uint32(0x7FC00000), expected.view(numpy.uint32))
        got = [chip.call(symbols[f"__aeabi_{name}"] & ~1, int(p), int(q)) & 0xFFFFFFFF for p, q in zip(a, b)]
        bad = [(hex(p), hex(q)) for p, q, g, e in zip(a, b, got, expected) if g != int(e)]
        check(not bad, f"{name} on the chip gives what the PC's floating-point unit gives, {len(a)} pairs: {bad[:3]}")
    foreign = [s for s in symbols if s.startswith(("compiler_rt.addf3", "compiler_rt.mulf3", "compiler_rt.comparef"))]
    check({"float_add", "float_mul"} <= set(symbols) and not foreign, f"the program has its own float helpers in it, not the compiler's: {foreign}")


def wires(images: dict) -> None:
    """The sensor's clock, the watchdog, a silent sensor, a broken crystal."""
    chip = ready(images)
    with (build_target.OUT / "firmware_a.elf").open("rb") as f:  # its edges to the instruction: by whole blocks they move with every byte added elsewhere (S12)
        transfer = ELFFile(f).get_section_by_name(".symtab").get_symbol_by_name("sensor_xfer")[0]
    chip.time_each(transfer["st_value"] & ~1, transfer["st_size"])
    chip.power_on()
    firmware = Firmware(chip)
    firmware.start()
    check(chip.core_hz == 72e6, "72 MHz from the crystal")
    beats(firmware, 600)
    low, high = min(chip.sensor.low), min(chip.sensor.high)
    check(low >= 1.3e-6 and high >= 0.6e-6, f"I2C at 400 kHz: clock low at least 1.3 us and high 0.6 us ({low * 1e6:.2f}, {high * 1e6:.2f})")
    middle = numpy.median(chip.sensor.low) + numpy.median(chip.sensor.high)
    check(2.5e-6 <= middle <= 2.8e-6, f"and about that fast, never faster: {middle * 1e6:.2f} us a bit")
    shortest = min(chip.sensor.bit_times)
    check(len(chip.sensor.bit_times) > 10000 and shortest >= 2.5e-6, f"nor is any single bit shorter than 2.5 us: {shortest * 1e6:.2f}")
    line = STATUS.findall(bytes(chip.bt_out))
    check(len(line) >= 10 and line[-1] == (b"3.0", b"1.0", b"23.99"), f"status lines with the angles of the sensor: {line[-1:]}")
    check(chip.usb_out.count(b"\xaa\xaa\xf1") + chip.usb_out.count(b"\xaa\xaa\xf2") >= 500, "a USB frame in every tick")
    for _ in range(20):
        firmware.tick(data_ready=False)
    check(chip.stopped != "watchdog" and firmware.took.count(0) <= 25, "without data-ready the millisecond timer takes over")
    flash = chip.flash_changes[:]
    check(not flash and not chip.broken, f"the firmware writes no flash and breaks no rule: {chip.broken[:3]}")
    stuck = until_reset(lambda: chip.wait(0.01), 10)
    if stuck == "no reset":
        stuck = until_reset(lambda: chip.run(1000), 1)
    check(stuck == "watchdog", "a program that stands still is ended by the watchdog within 0.1 s")

    chip = ready(images, "a")
    chip.crystal_hz = 12e6
    firmware = Firmware(chip)
    firmware.start()
    beats(firmware, 600)
    chip.bluetooth(scenario.key(1))
    beats(firmware, 100)
    check(chip.core_hz == 64e6 and not chip.motors()[0] and not chip.broken, "a 12 MHz crystal: 64 MHz, and no start")


def board_number(name: str) -> int:
    """A whole number of board/board_config.h, read from the file so that this test cannot keep an old one (F16: it had 2.7.0's misfit until then)."""
    text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "board", "board_config.h"), encoding="utf-8").read()
    return int(re.search(rf"^#define\s+{name}\s+\(?(-?\d+)\)?", text, re.M).group(1))


MISFIT = tuple(float(numpy.float32(board_number(name)) * numpy.float32(1.7453293e-4))   # main.c multiplies in single precision
               for name in ("BOARD_IMU_MISFIT_ROLL_CD", "BOARD_IMU_MISFIT_PITCH_CD"))


class SensorPlace(ctypes.Structure):
    """attitude_config_t of core/modules.h"""
    _fields_ = [("roll_axis", ctypes.c_uint8), ("pitch_axis", ctypes.c_uint8), ("roll_sign", ctypes.c_int8),
                ("pitch_sign", ctypes.c_int8), ("metres_per_count", ctypes.c_float),
                ("height", ctypes.c_float), ("misfit_roll", ctypes.c_float), ("misfit_pitch", ctypes.c_float)]


def balance(images: dict) -> dict:
    """The binary itself balances the simulated robot: started in the hand, let go, pushed, turned.

    The same core compiled for the PC gets the same inputs alongside: the motor commands must be the same, to the last digit."""
    twin = fwcore.Firmware(fwcore.build())
    f32 = numpy.float32
    twin.lib.attitude_configure(ctypes.byref(SensorPlace(0, 1, 1, -1, float(f32(75) * f32(0.001) * f32(6.2831853) / f32(2356)),
                                                        float(f32(200) * f32(0.001)), *MISFIT)))
    twin.power_on()
    differ = []
    world = worlds.World(worlds.parameters(0), roll=3.2, pitch=1.2, seed=3, lib=twin.lib)
    world.set(held=True)
    chip = ready(images)
    firmware = Firmware(chip)
    firmware.start()
    robot = Robot(firmware, world)
    roll, pitch, on_ticks, seen_on = [], [], 0, 0
    stop = 7000  # 20 s after the turn was asked for: with the tyre's patch of S23 a quarter turn takes 16 s in the middle, and 15 s was too early
    for k in range(stop + 100):
        rx = b""
        if k == 1000:
            rx = scenario.key(1)
        elif k == 600:
            rx = scenario.command(0x6B, 10)   # 3.8.0 (HW-5): at 20 kHz the pins get half as much again of a small command; at 10 kHz they get what the core says, and that is compared here
        elif k == 3000:
            rx = scenario.command(0x10, 900)
        elif k == stop:
            rx = scenario.key(2)
        elif k % 40 == 0:
            rx = scenario.joystick(None)
        chip.bluetooth(rx)
        if k == 1100:
            world.set(held=False)
        if k == 2600:
            world.push(60.0, 30.0, 0.0, 0.1)
        if k == stop - 1:
            heading, idle = world.sensed["yaw"], firmware.took[200:1000]
        if k == stop + 50:
            world.set(held=True)
        imu, encoders = world.sensors()
        out, _ = twin.tick([*imu, *encoders, 23991, 1, 0, 0, 0], rx)
        robot.step()
        if (bool(out[3]), *out[:3]) != robot.motors:
            differ.append((k, out[:4], robot.motors))
        on_ticks += robot.motors[0]
        seen_on += driven(chip) is not None
        if 2000 <= k < 2600:
            roll.append(world.sensed["roll"])
            pitch.append(world.sensed["pitch"])
    check(abs(on_ticks - (stop - 1000)) <= 2, f"motors on from the start key to the stop key ({on_ticks} ticks)")
    check(seen_on >= on_ticks, f"and the look at the pins that switched_on() takes notices every one of them ({seen_on})")
    check(not differ, f"chip and PC give the same motor commands in {stop + 100} ticks; different in {len(differ)}, first {differ[:1]}")
    sway = max(max(roll) - min(roll), max(pitch) - min(pitch))
    check(sway < 3.0, f"it stands: sway {sway:.2f} deg peak to peak")
    check(abs(abs(heading) - 90) < 6, f"a turn of 90 deg: {heading:.1f}")
    check(not chip.broken, f"rules of the chip: {chip.broken[:3]}")
    print(f"     the linked firmware balanced the simulated robot for {on_ticks * 0.005:.0f} s with a push and a turn of {heading:.0f} deg; "
          f"sway {sway:.2f} deg ({(stop + 100) * 0.005:.0f} s simulated)")
    return {"tick_idle": max(idle), "tick_running": max(firmware.took[1101:stop]),
            "tick_running_median": sorted(firmware.took[1101:stop])[(stop - 1101) // 2], "longest_lock": chip.longest_lock}


LINE = rb"A:-?\d+\.\dB:-?\d+\.\dC:\d+\.\d\dVD:-?\d+E:-?\d+F:-?\d+G-?\d+H-?\d+I-?\d+J-?\d+K-?\d+;\r\n"
SLICES = 20


def spread_tick(firmware: Firmware) -> None:
    """One tick in which the main loop comes round every quarter of a millisecond, as on the robot it does all the time: what the Bluetooth
    link carries depends on how soon the next transfer follows the last (Firmware.tick() runs the main loop only just after the step)."""
    c = firmware.chip
    begin = c.seconds
    firmware.took.append(c.interrupt(IRQ_TICK))
    for i in range(SLICES):
        c.run(150)
        if i % 4 == 3:
            c.interrupt(IRQ_MS)
        c.wait(max(0.0, begin + (i + 1) * firmware.period / SLICES - c.seconds))


def fast_data(images: dict) -> dict:
    """PR-19 on the linked firmware, with the Bluetooth link's 9600 baud as the chip sends them: the frames come at their rate and none is lost,
    the status lines stay whole and five a second, an app that never asks sees not one byte of it, and it ends by itself."""
    fast = fwcore.host_tests.importlib.util.spec_from_file_location("pack_fast", fwcore.host_tests.PACK / "prep" / "fast_frames.py")
    reader = fwcore.host_tests.importlib.util.module_from_spec(fast)
    fast.loader.exec_module(reader)
    chip = ready(images)
    firmware = Firmware(chip)
    firmware.start()
    told: dict = {}

    def stretch(ticks: int, send: dict | None = None, linked: bool = True, speeds: tuple = (0, 0, 0)) -> tuple[list, bytes, int, float]:
        """So many ticks; send: tick -> bytes that arrive then. Returns (frames, the rest of what the link carried, bad start bytes, bytes a second)."""
        at = len(chip.bt_out)
        for k in range(ticks):
            if send and k in send:
                chip.bluetooth(send[k])
            elif linked and k % 40 == 0:
                chip.bluetooth(scenario.joystick(None))
            chip.encoders(*speeds)
            spread_tick(firmware)
        out = bytes(chip.bt_out[at:])
        return (*reader.split(out), len(out) / (ticks * 0.005))

    def lines(text: bytes) -> int:
        return len(re.findall(LINE, text)) if re.fullmatch(rb"(?:" + LINE + rb")*", text) else -1

    for sample in (UPRIGHT, [0, 0, 0, -1400, -900, 16300]):    # the second leans the other way: both angles negative, the longest lines of a run
        firmware.sample(sample)
        frames, text, bad, rate = stretch(400)
        check(not frames and not bad and lines(text) in (9, 10), f"never asked for: status lines and nothing else ({lines(text)} in 2 s, {rate:.0f} bytes a second)")
    page5 = scenario.command(0x60, 0)
    frames, text, bad, rate = stretch(400, {0: page5})
    check(not frames and lines(text) == 10 and b"G5H" in text, "command 60 once: page 5, and nothing else")
    frames, text, bad, rate = stretch(400, {0: page5, 250: page5})
    check(not frames and lines(text) == 10, "60 again more than a second later: still nothing else")
    stretch(250)

    # on, and the busiest the link can get in a run: both wheels at -110, the drive wheel at -20, both angles negative. Every change is two commands 60
    # within a second: on at 25 a second, then 50 a second, then off (from 2.2.0; before it 50 came first)
    pair, loud = {0: page5, 40: page5}, (-2200, 2200, -20)
    for name, level, send, speeds in (("25 a second", 1, pair, loud), ("50 a second", 0, pair, loud), ("off again", None, pair, (0, 0, 0))):
        stretch(100, send, speeds=speeds)
        frames, text, bad, rate = stretch(2000, speeds=speeds)
        data = [f for f in frames if f["kind"] == "data"]
        rows = reader.rows(frames)
        if level is None:
            check(not frames and not bad and lines(text) == 50, f"{name}: lines only ({lines(text)} in 10 s)")
            continue
        per_second = len(data) / 10
        gaps = sum(r["gap"] or 0 for r in rows)
        check(abs(len(data) - (500, 250)[level]) <= 2 and all(f["every"] == (4, 8)[level] for f in data), f"{name}: {len(data)} data frames in 10 s")
        check(gaps == 0 and bad == 0, f"{name}: none lost and none damaged ({gaps} missing, {bad} bad)")
        check(lines(text) in (49, 50, 51), f"{name}: the status lines are whole and five a second ({lines(text)} in 10 s)")
        slow = [sum(f["kind"] == kind for f in frames) for kind in ("state", "law")]
        check(4 <= slow[0] <= 6 and 4 <= slow[1] <= 6 and 9 <= sum(slow) <= 11, f"{name}: one slow frame a second, the state and the law in turn ({slow[0]} and {slow[1]} in 10 s)")
        ticks = [r["tick"] for r in rows]
        check(all(b - a == (4, 8)[level] for a, b in zip(ticks, ticks[1:])), f"{name}: one frame every {(4, 8)[level]} ticks, by its own count")
        check(all(r["fly_a"] == -110.0 and r["fly_b"] == -110.0 and r["drive"] == -20.0 for r in rows[5:]), f"{name}: the wheels' speeds as the encoders gave them: {rows[-1]}")
        told[name] = {"frames_a_second": per_second, "bytes_a_second": round(rate), "share_of_link": round(rate / 960, 3), "longest_line": max(map(len, re.findall(LINE, text)))}
        print(f"     fast data {name}: {per_second:.1f} frames and {rate:.0f} bytes a second, {rate / 9.6:.0f} % of what 9600 baud carries; longest status line {told[name]['longest_line']} bytes")

    # it ends by itself: key 8 leaves page 5; and an app that falls silent is gone after 3 s
    stretch(100, pair)
    frames, _, _, _ = stretch(200)
    check(24 <= len(frames) <= 27, f"on again, at 25 a second ({len(frames)} frames in a second)")
    stretch(20, {0: scenario.key(8)})
    frames, text, bad, _ = stretch(400)
    check(not frames and lines(text) == 10, "key 8: page 1, and the fast data is over")
    stretch(100, pair)
    frames, _, _, _ = stretch(590, linked=False, send={0: scenario.joystick(None)})
    check(72 <= len(frames) <= 80, f"no frame from the app: it goes on for 3 s ({len(frames)} frames)")
    stretch(30, linked=False)
    frames, text, bad, _ = stretch(400, linked=False)
    check(not frames and lines(text) == 10, f"and then it is over; the status lines go on ({lines(text)} in 2 s)")
    frames, text, _, _ = stretch(400, {0: page5})
    check(not frames and lines(text) == 10, "an app that comes then and asks for page 5 gets page 5")
    check(not chip.broken and chip.stopped != "watchdog", f"rules of the chip: {chip.broken[:3]}")
    return {"fast_data": told, "fast_lock": chip.longest_lock, "fast_tick": max(firmware.took[2000:])}


MOTOR_PINS = ("BOARD_FLY_ENABLE_PIN", "BOARD_DRIVE_ENABLE_PIN", "BOARD_FLY_A_PWM_PIN", "BOARD_FLY_B_PWM_PIN", "BOARD_DRIVE_PWM_FWD_PIN",
              "BOARD_DRIVE_PWM_REV_PIN")
AT_REST = (None, 0, 0, 0, 0, 0)      # the reaction wheels' enable is not driven at all


def bench(images: dict) -> None:
    """The bench programs (REVIEW-S6 G1), alone in the chip and with open board values: quiet from the first instruction on, the
    live line, and in "push" one push per confirmed command."""
    for name in build_target.BENCHES:
        chip = new_chip()
        chip.put(LOADER, images[name])
        chip.power_on()
        firmware = Firmware(chip)
        firmware.start()
        seen, loud = {}, 0

        def pins() -> tuple:
            return tuple(chip.driven(pin) for pin in MOTOR_PINS)

        def run(n: int) -> None:
            nonlocal loud
            for _ in range(n):
                firmware.tick()
                chip.run(20_000)  # the main loop has words to write
                seen[pins()] = seen.get(pins(), 0) + 1
                loud += pins() != AT_REST

        def said(text: str, ticks: int = 400) -> bytes:
            """Types a line and waits for the answer to it."""
            at = len(chip.bt_out)
            chip.bluetooth(text.encode() + b"\r\n")
            run(ticks)
            return bytes(chip.bt_out[at:])

        check(pins() == AT_REST, f"{name}: the motor pins are at rest after the start: {pins()}")
        run(700)
        check(b"cannot balance" in chip.usb_out if name == "bench_push" else b"no motor code" in chip.usb_out, f"{name} says what it is")
        check(re.search(rb"A 0 B 0 drive 0 \| deg/s 0.0 0.0 0.0 \| mg 17 52 998 \| 36.5 C \| 24.0 V\r\n", chip.usb_out) is not None,
              f"{name}: the live line over USB: {bytes(chip.usb_out[-80:])}")
        said("zero", 100)
        chip.encoders(3000, 0, 0)
        check(b"FLY_A_ENCODER_SIGN 1" in said("turn a"), f"{name}: a hand turn gives a sign")
        check(b"answers at 80 " in said("eeprom", 600), f"{name}: the EEPROM answers")
        check(b"false edges 0" in said("stats"), f"{name}: statistics")
        firmware.sample([0, 0, 0, 0, 0, 16384])
        said("enable 0", 100)
        answer = said("pulse b 1 300 100")
        if name == "bench_look":
            check(loud == 0 and b"no motor code" in answer, f"{name} never moves a motor pin")
        else:
            check(loud == 0, f"{name}: nothing moves before the confirmation")
            code = re.search(rb": go (\d+)", answer)
            said(f"go {int(code[1]) % 90 + 10}")
            check(loud == 0, f"{name}: nor after a wrong one")
            answer = said("pulse b 1 300 100")
            said(f"go {int(re.search(rb': go (\d+)', answer)[1])}", 800)
            check({k: v for k, v in seen.items() if k != AT_REST} == {(0, 0, 0, 2, 0, 0): 20} and chip.driven("BOARD_FLY_B_DIR_PIN") == 1
                  and chip.driven("BOARD_FLY_A_DIR_PIN") == 0, f"{name}: one push of 100 ms on wheel B, and nothing else: {seen}")
            check(b"Push over" in chip.bt_out and b"did not turn" in chip.bt_out, f"{name}: and it tells what came of it")
        check(not chip.flash_changes and chip.eeprom.mem == b"\xff" * len(chip.eeprom.mem) and not chip.broken,
              f"{name} writes no flash, no EEPROM and breaks no rule: {chip.broken[:3]}")
        stuck = until_reset(lambda: chip.wait(0.01), 10)
        if stuck == "no reset":
            stuck = until_reset(lambda: chip.run(1000), 1)
        check(stuck == "watchdog", f"{name}: the watchdog ends it when it stands still")


def part(job: tuple) -> tuple[str, int, int, float, dict | None]:
    """One of the parts in a process of its own: (name, checks, failed, seconds, what it returned)."""
    name, images = job
    begin = time.time()
    result = PARTS[name](images)
    return name, checks, failed, time.time() - begin, result


PARTS = {"update": update, "switched_on": switched_on, "balance": balance, "bench": bench, "flash_guard": flash_guard, "wires": wires, "arithmetic": arithmetic,
         "fast_data": fast_data}


def main() -> int:
    global checks, failed
    started = time.time()
    interrupted_condition()
    images, counts = {}, {}
    for name in build_target.PLACES:
        elf = build_target.link(name)
        images[name] = build_target.image(elf)
        check(len(images[name]) <= build_target.PLACES[name][1], f"{name} fits")
    fwcore.build()  # before the parts ask for it at the same time
    took = []
    with multiprocessing.Pool(min(4, os.cpu_count() or 1), maxtasksperchild=1) as pool:  # each part has a chip of its own
        for name, n, bad, seconds, result in pool.imap_unordered(part, [(name, images) for name in PARTS], chunksize=1):
            checks, failed, counts = checks + n, failed + bad, {**counts, **(result or {})}
            took.append(f"{name} {seconds:.0f}")
    (build_target.OUT / "counts.json").write_text(json.dumps(counts), encoding="utf-8")
    print(f"{'FAIL' if failed else 'ok  '} target: {checks} checks on the linked programs, {failed} failed ({time.time() - started:.0f} s: {', '.join(took)}); {counts}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
