# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Random and damaged bytes over Bluetooth into the linked programs on the emulated chip (SF-15, PR-3 to PR-12, BL-5, BL-6).

    python firmware/tests/target/fuzz.py                 # a few minutes
    python firmware/tests/target/fuzz.py --jobs 400      # the campaign
    python firmware/tests/target/fuzz.py --mode wild --first 17 --jobs 1   # one job again, by its number

Three kinds of job:
- twin: the robot stands in the hands. The same core compiled for the PC gets the same bytes: the motor commands in every tick and all
  events must be the same, and the motors may only go on in a tick in which a whole start frame came in.
- wild: the robot lies. Up to 600 bytes at once (more than the receive ring holds), saves, restarts into the update mode, the button.
  The motors must never go on; after a power cycle the settings are within their bounds, whatever was saved.
- loader: the bootloader in update mode gets damaged and wrong frames. Afterwards nothing is started but a whole program, and a bootloader that waits takes the update (3.9.0: one slot).
After each: no rule of the chip broken, no hang, and a good frame is still understood.
Needs what test_target.py needs. No robot; the signing key is the published test key.
"""

from __future__ import annotations

import argparse
import ctypes
import multiprocessing
import re
import struct
import sys
import time

import numpy as np
import test_power
import test_target as t
from rig import LYING, UPRIGHT, Firmware, Reset, crc16, new_chip

import build_target
import fwcore
import scenario

f32 = np.float32
START = (scenario.key(1),)
NO_TWIN = (scenario.command(0x30, 0x5356), scenario.command(0x50, 0x5550))   # what the main loop acts on: the twin has none
GIVEN: list = []


def frame(rng, wild: bool) -> bytes:
    """One frame as the app could send it."""
    kind = rng.integers(8)
    if kind == 0:
        return scenario.key(int(rng.integers(1, 10)))
    if kind == 1:
        return scenario.joystick(None if rng.random() < 0.3 else int(rng.integers(0, 511)))
    if kind == 2:
        code = int(rng.choice([0x10, 0x11, 0x20, 0x22, 0x23, 0x24, 0x30, 0x32, 0x40, 0x50, 0x60, 0x61, int(rng.integers(256))]))
        arg = {0x30: 0x5356, 0x32: 0x4446, 0x50: 0x5550}.get(code, int(rng.integers(0, 65536))) if rng.random() < 0.7 else int(rng.integers(0, 65536))
        arg = int(rng.integers(0, 700)) if code in (0x22, 0x23, 0x10) and rng.random() < 0.7 else arg
        out = scenario.command(code, arg)
        return out if wild or out not in NO_TWIN else scenario.command(0x60, 0)
    if kind == 3:
        return scenario.settings([None if rng.random() < 0.3 else int(rng.integers(0, 10 ** int(rng.integers(1, 8)))) for _ in range(5)])
    if kind == 4:
        return bytes([0x79, 0x76, int(rng.choice([0xC1, 0xC2, 0xC3, 0x00])), 0x0A, 0x0D])
    if kind == 5:
        return scenario.key(1)
    if kind == 6:
        return scenario.key(8)
    return scenario.joystick(270)


def damaged(rng, data: bytes) -> bytes:
    out = bytearray(data)
    how = rng.integers(7)
    if how == 0:
        out[int(rng.integers(len(out)))] ^= 1 << int(rng.integers(8))
    elif how == 1:
        del out[int(rng.integers(len(out))):]
    elif how == 2:
        del out[int(rng.integers(len(out)))]
    elif how == 3:
        out.insert(int(rng.integers(len(out) + 1)), int(rng.choice([0x79, 0xAA, 0x0A, 0x0D, int(rng.integers(256))])))
    elif how == 4:
        out = bytearray(rng.bytes(int(rng.integers(1, 40))))
    elif how == 5:
        out[2:2] = bytes(rng.choice(np.frombuffer(b"0123456789\x00\xff\x09", np.uint8), int(rng.integers(1, 30))))
    else:
        out = bytearray(b"\x79\x79\xaa\xaa\xaf\x79\x62"[: int(rng.integers(1, 8))]) + out
    return bytes(out)


def stream(rng, wild: bool) -> bytes:
    out = b""
    for _ in range(int(rng.integers(1, 4))):
        data = frame(rng, wild)
        out += damaged(rng, data) if rng.random() < 0.6 else data
    return out


def f3_events(data: bytes) -> list[tuple]:
    out, at = [], 0
    while (at := data.find(b"\xaa\xaa\xf3\x0b", at)) >= 0:
        if len(data) >= at + 16 and sum(data[at:at + 15]) & 0xFF == data[at + 15]:
            e = struct.unpack(">BI3h", data[at + 4:at + 15])
            out.append((e[0], *e[2:]))
            at += 15
        at += 1
    return out


def firmware_chip():
    chip = new_chip()
    chip.put(t.SLOT["a"] + 512, GIVEN[0]["firmware_a"])
    chip.put(t.LOADER, GIVEN[0]["firmware_a"][:8])
    chip.power_on()
    firmware = Firmware(chip)
    firmware.start()
    return chip, firmware


def understood(chip, firmware) -> None:
    """Quiet for a moment, then page 5 is asked for and shown."""
    for _ in range(60):
        firmware.tick()
    chip.bluetooth(scenario.command(0x60, 0))
    at = len(chip.bt_out)
    for _ in range(100):
        firmware.tick()
        chip.run(6000)
    if b"G5H" not in bytes(chip.bt_out[at:]).replace(b" ", b""):
        raise RuntimeError(f"page 5 was asked for; shown: {bytes(chip.bt_out[at:])[-150:]}")


def twin(rng, ticks: int) -> tuple[int, int]:
    chip, firmware = firmware_chip()
    pc = GIVEN[1]
    pc.lib.attitude_configure(ctypes.byref(t.SensorPlace(0, 1, 1, -1, float(f32(75) * f32(0.001) * f32(6.2831853) / f32(2356)), float(f32(200) * f32(0.001)), *t.MISFIT)))
    pc.power_on()
    sent, usb, on, starts, recent = 0, b"", False, 0, b""
    skipped = len(chip.usb_out)
    for k in range(ticks):
        rx = scenario.joystick(None) if k % 100 == 0 else b""
        if k == 60:
            rx = scenario.command(0x6B, 10)   # 3.8.0 (HW-5): at 20 kHz the pins get half as much again of a small command; at 10 kHz what the core says, and that is compared (F30: as test_target.py does)
        if k > 1000:
            rx = (stream(rng, False) if rng.random() < 0.25 else rx)[:32]
        sent += len(rx)
        imu = [u + int(n) for u, n in zip(UPRIGHT, rng.integers(-2, 3, 6))]
        firmware.sample(imu)
        chip.bluetooth(rx)
        firmware.tick()
        out, frame_out = pc.tick([*imu, 0, 0, 0, 23991, 1, 0, 0, 0], rx)
        usb += frame_out
        motors = chip.motors()
        if (bool(out[3]), *out[:3]) != motors:
            raise RuntimeError(f"tick {k}: the chip {motors}, the PC {out[:4]}, after {rx.hex()}")
        recent = (recent + rx)[-80:]
        if motors[0] and not on:
            starts += 1
            if not any(s in recent for s in START):
                raise RuntimeError(f"tick {k}: the motors went on after {recent.hex()}")
        on = motors[0]
    mine, its = f3_events(bytes(chip.usb_out[skipped:])), f3_events(usb)
    if mine[:len(its)] != its[:len(mine)] or abs(len(mine) - len(its)) > 2:
        wrong = next((i for i, (x, y) in enumerate(zip(mine, its)) if x != y), min(len(mine), len(its)))
        raise RuntimeError(f"events differ from number {wrong} on: {mine[wrong:wrong + 3]} and {its[wrong:wrong + 3]}; {len(mine)}, {len(its)}")
    understood(chip, firmware)
    if chip.broken or chip.flash_changes:
        raise RuntimeError(f"rules of the chip: {chip.broken[:3]}")
    return sent, starts


def wild(rng, ticks: int) -> tuple[int, int]:
    chip, firmware = firmware_chip()
    firmware.sample(LYING)
    sent = resets = 0
    for k in range(ticks):
        rx = scenario.joystick(None) if k % 100 == 0 else b""
        if rng.random() < 0.2:
            rx = stream(rng, True) * (int(rng.integers(1, 30)) if rng.random() < 0.05 else 1)
        chip.button = rng.random() < 0.5 if k % 40 < 8 else False
        sent += len(rx)
        firmware.sample([int(n) for n in LYING[:3] + rng.integers(-2, 3, 3)] + LYING[3:])
        try:
            chip.bluetooth(rx[:600])
            firmware.tick()
            chip.run(3000)  # the main loop: saves, the status line
        except Reset as why:
            if str(why) != "reset" or chip.reg.get(test_power.REQUEST) != test_power.told("BL_REQUEST_UPDATE"):
                raise
            resets += 1
            chip.reset()
            firmware = Firmware(chip)
            firmware.sample(LYING)
            firmware.start()
        if chip.motors() != (False, 0, 0, 0):
            raise RuntimeError(f"tick {k}: lying down, and {chip.motors()} after {rx.hex()}")
    chip.button = False
    understood(chip, firmware)
    chip.power_on()
    chip.bt_out.clear()
    firmware = Firmware(chip)
    firmware.sample(LYING)
    firmware.start()
    for page in range(4):
        for _ in range(130):
            firmware.tick()
            chip.run(6000)
        chip.bluetooth(scenario.key(8))
    shown = {m[0]: [int(x) for x in m[1:]] for m in re.findall(rb"G(-?\d+)H(-?\d+)I(-?\d+)J(-?\d+)K(-?\d+);", bytes(chip.bt_out).replace(b" ", b""))}
    if not shown:
        raise RuntimeError("no status line after the power cycle")
    for values in {tuple(int(x) for x in m) for m in re.findall(rb"G(-?\d+)H(-?\d+)I(-?\d+)J(-?\d+)K(-?\d+);", bytes(chip.bt_out).replace(b" ", b""))}:
        if not any(all(lo <= v <= hi for v, (lo, hi) in zip(values, page)) for page in GIVEN[4]):
            raise RuntimeError(f"settings out of their bounds after a power cycle: {values}")
    if chip.broken or chip.flash_changes:
        raise RuntimeError(f"rules of the chip: {chip.broken[:3]}")
    return sent, resets


def loader_frame(rng, image: bytes) -> bytes:
    kind = int(rng.choice([1, 2, 2, 3, 3, 3, 4, 5, 6, 7, int(rng.integers(256))]))
    slot = int(rng.choice([0, 0, 1, 2, 255]))
    body = {2: lambda: struct.pack("<BI", slot, int(rng.choice([len(image), 0, 1, 512, 1 << 17, 0xFFFFFFFF]))) + image[508:512],
            3: lambda: struct.pack("<I", int(rng.choice([0, 0, 248, 247, 496, 1 << 16, 0xFFFFFF00]))) + (image[:248] if rng.random() < 0.5 else rng.bytes(int(rng.integers(0, 252)))),
            5: lambda: bytes([slot])}.get(kind, lambda: rng.bytes(int(rng.integers(0, 12))) if rng.random() < 0.3 else b"")()
    head = bytes([kind, int(rng.integers(256))]) + struct.pack("<H", len(body) if rng.random() < 0.9 else int(rng.integers(65536))) + body
    out = bytearray(b"\xa5\x5a" + head + struct.pack("<H", crc16(head)))
    return damaged(rng, bytes(out)) if rng.random() < 0.4 else bytes(out)


def loader(rng, frames: int) -> tuple[int, int]:
    chip, image = test_power.prepared(GIVEN[3])
    old = test_power.GIVEN[3]
    sent = resets = 0

    def enter() -> None:
        chip.reg[test_power.REQUEST] = test_power.told("BL_REQUEST_UPDATE")
        chip.reset()
        chip.run(3_000_000)

    enter()
    for _ in range(frames):
        data = loader_frame(rng, image)
        sent += len(data)
        try:
            chip.bluetooth(data[:400])
            chip.run(int(rng.integers(20_000, 200_000)))
        except Reset as why:
            if str(why) != "reset":
                raise
            resets += 1
            enter()
        if chip.motors() != (False, 0, 0, 0):
            raise RuntimeError("motors in the bootloader")
    if chip.broken or any(at < t.STATE for _, at in chip.flash_changes):
        raise RuntimeError(f"rules of the chip: {chip.broken[:3]}")
    chip.run(2_000_000)
    chip.power_on()
    # 3.9.0, one slot: a "begin" that a random frame gets right takes the program away, and that is the rule now. What must hold: nothing is started that
    # is not a whole program, the motors stay off, and a bootloader that waits takes the update.
    found, lies = test_power.after(chip), test_power.whole(chip, (old, image))
    if found == "dead" or (found == "runs" and lies is None):
        raise RuntimeError(f"afterwards: {found}, and the slot holds no whole program" if found == "runs" else "afterwards nothing answers")
    if found == "waits":
        test_power.update(chip, image, [""])
        chip.power_on()
        if test_power.boots(chip) != "a":
            raise RuntimeError("the bootloader waited, and the update after it did not last")
    return sent, resets


MODES = {"twin": (twin, 4000), "wild": (wild, 4000), "loader": (loader, 400)}


def one(job: tuple[str, int]) -> tuple[str, int, int, int, str]:
    mode, number = job
    work, size = MODES[mode]
    try:
        sent, extra = work(np.random.default_rng([690000 + number, list(MODES).index(mode)]), size)
        return mode, number, sent, extra, ""
    except (RuntimeError, Reset) as why:
        return mode, number, 0, 0, f"{type(why).__name__}: {why}"


def prepare(images: dict, library, image: bytes, state: bytes, bounds: list) -> None:
    GIVEN[:] = [images, fwcore.Firmware(library), image, state, bounds]
    test_power.GIVEN[:] = [images, image, state, t.packed(images, "a", "2.0.0")]


def page_bounds() -> list:
    """What each page of the status line may show: five pairs each."""
    text = (build_target.FW / "core" / "settings.c").read_text(encoding="utf-8")
    found = [(int(lo), int(hi)) for lo, hi in re.findall(r"\{(\d+), (\d+), \d+\}", text)]
    assert len(found) == 17
    pages = [found[k:k + 5] for k in (0, 5, 10)]
    return [*pages, [(0, 600), (-200, 400), (200, 399), (0, 30), (0, 31)]]   # (the third is the version: 2.0.0 to 3.9.9; it said 299 until F30, and every 3.x failed here)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--jobs", type=int, default=4, help="of each kind")
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--mode", choices=list(MODES))
    args = parser.parse_args()
    began = time.time()
    images = {name: build_target.image(build_target.link(name)) for name in ("firmware_a", "bootloader")}
    state, image = test_power.first_install(images), t.packed({**images, "firmware_a": images["firmware_a"] + bytes(8)}, "a", "2.0.1")
    jobs = [(m, n) for n in range(args.first, args.first + args.jobs) for m in MODES if args.mode in (None, m)]
    failed, total = 0, {m: [0, 0, 0] for m in MODES}
    with multiprocessing.Pool(initializer=prepare, initargs=(images, fwcore.build(), image, state, page_bounds())) as pool:
        for mode, number, sent, extra, wrong in pool.imap_unordered(one, jobs):
            total[mode] = [x + y for x, y in zip(total[mode], (1, sent, extra))]
            if wrong:
                failed += 1
                print(f"  FAIL {mode} {number}: {wrong}", flush=True)
    for mode, (n, sent, extra) in total.items():
        if n:
            print(f"     {mode}: {n} jobs, {sent:,} bytes, {extra} {'starts' if mode == 'twin' else 'restarts'}")
    print(f"{'FAIL' if failed else 'ok  '} fuzzing on the chip: {len(jobs)} jobs, {failed} failed ({time.time() - began:.0f} s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
