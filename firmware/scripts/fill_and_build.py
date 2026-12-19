# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Bench day 2: takes the last measured values from a file, checks them, builds open firmware 2.0.0 and prints its checksum. It connects to nothing.

    python firmware/scripts/fill_and_build.py                           # build/bench-day-2/values.toml
    python firmware/scripts/fill_and_build.py <values file> [--out <folder>] [--check]

**It writes nothing under firmware/**, so the bench session that leads the day may run it (Q46). The values come from a file outside firmware/: a copy of
docs/firmware/bench-day-2-values.toml, filled in. Everything it makes goes to build/bench-day-2/, which git ignores.

Every value is measured twice, and both go in as they were read (BENCH-DAY-2.md says where each comes from). The delay is worked out here, from the two USB
recordings of the pushes (sensor_delay.py); what the bench program itself says about it does not count. The reaction wheels' directions are measured already:
they go in as read on the day (which way each counted at direction 1 and at 0) and must be the board file's. One that is out of its range, or
differs too much between its two measurements, ends it here: measure again. **Never widen a limit of this file to make it build.**

--check: only judge the values. Without it, and only if all are good, in this order:
1. the 5 values go into a copy of board_config.h, and 2.0.0 is built for the robot from that;
2. one file for the whole chip is made: bootloader, "slot A is on trial", firmware. It holds no signature (there is no key yet), so it can only be
   written over USB, like the bench program. The bootloader checks its hash at every start, and takes no update over Bluetooth until a key is built in;
3. that very file runs on the emulated chip, on a simulated robot wired as bench day 1 found the real one and as big as measured now: it must
   confirm itself lying down, start, take a push, drive forward and stop;
4. the file is written, its checksum beside it, and the checksum is printed.
If any of it fails, no file is left to write to a chip. The filled board_config.h stays beside the output; a clean-room session takes its five lines over into
firmware/board/board_config.h after the day.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import math
import os
import re
import struct
import subprocess
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True  # not even a cache under firmware/
import sensor_delay  # noqa: E402

FW = Path(__file__).resolve().parents[1]
ROOT = FW.parent
BOARD = FW / "board" / "board_config.h"
OUT = ROOT / "build" / "bench-day-2"
NAME = "open-firmware-2.0.0-whole-chip.bin"
# The values file: what it must hold, two of each. int: whole numbers only.
KINDS = {"sign": int, "counts": int, "five_turns_mm": float, "diameter_mm": float, "height_mm": float, "wheel_a": str, "wheel_b": str, "delay_from": str}
LOADER, STATE, SLOT_A = 0x08000000, 0x08008000, 0x08009000

# Ranges. Height and way per count: inside what stood in simulation (S13-LOG, step 3: 50 to 600 mm, 0.05 to 0.8 mm).
COUNTS = (500, 6000)
RADIUS_MM = (30.0, 150.0)
HEIGHT_MM = (50.0, 400.0)
MM_PER_COUNT = (0.05, 0.6)
DELAY_MS = (sensor_delay.LEAST_MS, sensor_delay.GOOD_MS)  # 2 to 10: less is a wrong measurement; 10 is BOARD_IMU_DELAY_US_MOST of board_config.h
# How far the two measurements may be apart
COUNTS_APART, ROLLED_APART, RADII_APART = 0.01, 0.01, 0.03
DIAMETER_APART_MM, HEIGHT_APART_MM, DELAY_APART_MS = 2.0, 5.0, 2.0
PLANT: list = []  # the simulated robot's library, loaded at the first use


def read_values(path: Path) -> tuple[dict[str, list], list[str]]:
    """(the values file as it stands, what is wrong with it). Here only its form; judge() and judge_ways() look at the values."""
    try:
        found = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as why:
        return {}, [f"the values file cannot be read: {type(why).__name__}: {why}"]
    bad = [f"the values file holds {name!r}, which is not asked for" for name in found if name not in KINDS]
    for name, kind in KINDS.items():
        x = found.get(name)
        fits = (int, float) if kind is float else kind
        if not isinstance(x, list) or len(x) != 2 or not all(isinstance(y, fits) and not isinstance(y, bool) for y in x):
            what = {int: "whole numbers", float: "numbers", str: "texts"}[kind]
            bad.append(f"the values file: {name} must be two {what}, [first, second]; it is {'missing' if x is None else x}")
        elif name.startswith("wheel_") and not set(x) <= {"up", "down"}:
            bad.append(f'the values file: {name} must be two of "up" and "down"; it is {x}')
        elif name == "delay_from":
            found[name] = [path.parent / y for y in x]  # seen from the file's own folder; a full path stays one
            bad += [f"the values file: the recording {y} is not there" for y, full in zip(x, found[name]) if not full.is_file()]
    return found, bad


def refused_folder(out: Path) -> str | None:
    """The output must not touch the source, and must not be able to get into a commit."""
    if out.is_relative_to(FW) or not out.is_relative_to(ROOT):
        return f"the output folder must be in the repository and outside firmware/ (built in: {OUT.relative_to(ROOT).as_posix()})"
    if subprocess.run(["git", "check-ignore", "-q", str(out / NAME)], cwd=ROOT, check=False).returncode != 0:
        return "git does not ignore the output folder: nothing of this may be committed"
    return None


def judge(v: dict[str, list[float]]) -> tuple[dict[str, int], list[str]]:
    """(the values for board_config.h, what is wrong with the measurements)"""
    bad: list[str] = []

    def need(ok: bool, what: str) -> None:
        if not ok:  # also for a value that is not a number: every comparison with one is False
            bad.append(what)

    def within(x: list[float], limits: tuple[float, float], what: str) -> None:
        need(all(limits[0] <= y <= limits[1] for y in x), f"{what}: {x} is not within {limits[0]:g} to {limits[1]:g}")

    if any(len(x) != 2 for x in v.values()):
        return {}, ["every value is measured twice"]
    if not all(math.isfinite(y) for x in v.values() for y in x):
        return {}, ["a value is missing or not a number: " + ", ".join(name for name, x in v.items() if not all(map(math.isfinite, x)))]
    need(v["sign"] == [-1, -1], f"drive direction: {v['sign']}, both must be -1. +1 means: bench day 1 had the drive the wrong way round. NO GO; do not turn "
                                "the sign by hand, the motor's direction hangs on it too")
    within(v["counts"], COUNTS, "counts per turn")
    need(abs(v["counts"][0] - v["counts"][1]) <= COUNTS_APART * min(v["counts"]), f"counts per turn: {v['counts']} are more than 1 % apart")
    rolled = [x / (10 * math.pi) for x in v["five_turns_mm"]]
    measured = sum(v["diameter_mm"]) / 4
    within([round(x, 1) for x in rolled], RADIUS_MM, "radius from five turns, mm")
    within([x / 2 for x in v["diameter_mm"]], RADIUS_MM, "radius from the diameter, mm")
    need(abs(rolled[0] - rolled[1]) <= ROLLED_APART * min(rolled), f"five turns: {v['five_turns_mm']} mm are more than 1 % apart")
    need(abs(v["diameter_mm"][0] - v["diameter_mm"][1]) <= DIAMETER_APART_MM, f"diameter: {v['diameter_mm']} mm are more than {DIAMETER_APART_MM:g} mm apart")
    radius = sum(rolled) / 2
    need(abs(radius - measured) <= RADII_APART * measured, f"radius: {radius:.1f} mm from five turns, {measured:.1f} mm from the diameter, more than 3 % apart. Were it five turns?")
    within(v["height_mm"], HEIGHT_MM, "sensor height, mm")
    need(abs(v["height_mm"][0] - v["height_mm"][1]) <= HEIGHT_APART_MM, f"sensor height: {v['height_mm']} mm are more than {HEIGHT_APART_MM:g} mm apart")
    within(v["delay_ms"], DELAY_MS, "sensor delay, ms")
    need(abs(v["delay_ms"][0] - v["delay_ms"][1]) <= DELAY_APART_MS, f"sensor delay: {v['delay_ms']} ms are more than {DELAY_APART_MS:g} ms apart")
    if bad:
        return {}, bad
    values = {"DRIVE_DIRECTION_SEEN": 1, "DRIVE_COUNTS_PER_TURN": round(sum(v["counts"]) / 2), "WHEEL_RADIUS_MM": round(radius), "IMU_HEIGHT_MM": round(sum(v["height_mm"]) / 2),
              "IMU_DELAY_US": round(max(v["delay_ms"]) * 1000)}
    way = 2 * math.pi * values["WHEEL_RADIUS_MM"] / values["DRIVE_COUNTS_PER_TURN"]
    need(MM_PER_COUNT[0] <= way <= MM_PER_COUNT[1], f"way per count: {way:.3f} mm is not within {MM_PER_COUNT[0]} to {MM_PER_COUNT[1]}")
    return values, bad


def ways_of(text: str) -> dict[tuple[str, int], int]:
    """From board_config.h: (reaction wheel, level of its direction pin) -> 1 if the bench program's count goes up, -1 if down."""
    out = {}
    for wheel in "AB":
        level, sign = (int(re.search(rf"^#define BOARD_FLY_{wheel}_{name}\s+\(?(-?\d+)\)?", text, re.MULTILINE)[1]) for name in ("DIR_POSITIVE", "ENCODER_SIGN"))
        if level not in (0, 1) or sign not in (-1, 1):
            raise SystemExit(f"board_config.h: the direction of reaction wheel {wheel} is not measured")
        for pin in (0, 1):
            out[wheel, pin] = sign if pin == level else -sign
    return out


def judge_ways(typed: dict[str, list[str]], recordings: list[str], text: str) -> list[str]:
    """What is wrong with the reaction wheels' directions. typed: wheel -> what it did at direction 1 and at 0, "up" or "down". Nothing is turned round here:
    a start with a direction noted the wrong way runs the wheels to 94 in 0.3 s (BENCH-DAY-2-REVIEW-F1, finding 4)."""
    bad, word = [], {1: "up", -1: "down"}
    for (wheel, pin), way in sorted(ways_of(text).items(), key=lambda x: (x[0][0], -x[0][1])):
        seen = {"as typed": {typed[wheel][1 - pin]}}
        for n, recording in enumerate(recordings, 1):
            seen[f"in recording {n}"] = {word[x] for x in sensor_delay.directions(recording).get((wheel, pin), set())}
        for where, ways in seen.items():
            if ways - {word[way]}:
                bad.append(f"reaction wheel {wheel} counted {' and '.join(sorted(ways))} at direction {pin} ({where}), board_config.h says {word[way]}. "
                           "Do not change the file by hand; find out which of the two is wrong")
    return bad


TRIAL = """Before it has confirmed itself, 2.0.0 is on trial, and there is no other program to fall back to:
  1. every reset is one of three starts, and the first counts too: the one that leaves the ROM loader. A loose USB plug is a reset.
  2. no other port may be open and no recorder may run: opening a serial port can be a reset.
  3. leave it lying and wait for "confirmed" (the app no longer says "on trial") before anything else."""


def filled(text: str, values: dict[str, int], day: str) -> str:
    """board_config.h with the values in it. Nothing else changes."""
    for name, value in values.items():
        text, n = re.subn(rf"^(#define BOARD_{name}\s+)(?:BOARD_OPEN|\d+)\b\s*/\* (.*?)(?:\. Measured [\d-]+)? \*/$",
                          lambda m, v=value: f"{m[1]}{v:<10}  /* {m[2]}. Measured {day} */", text, flags=re.MULTILINE)
        if n != 1:
            raise SystemExit(f"board_config.h: BOARD_{name} is not where it should be")
    return text


def whole_chip(loader: bytes, firmware: bytes) -> bytes:
    """What the flash holds from its first byte on. Boot state: one journal record, slot A on trial and never started (boot/bl_journal.h)."""
    import pack_image
    from rig import crc16

    if len(loader) > STATE - LOADER:
        raise SystemExit("the bootloader does not fit")
    record = struct.pack("<HHBBBBB5x", 0x4A42, 1, 0xFF, 0, 0, 2, 2)
    record += struct.pack("<H", crc16(record))
    slot = pack_image.pack(firmware, "A", None, pack_image.parse_version("2.0.0"), 1)
    return (loader.ljust(STATE - LOADER, b"\xff") + record).ljust(SLOT_A - LOADER, b"\xff") + slot


def build(text: str, out: Path) -> bytes:
    import build_target

    (out / "board").mkdir(parents=True, exist_ok=True)
    (out / "board" / "board_config.h").write_text(text, encoding="utf-8", newline="\n")
    at = Path(os.path.relpath(out / "board", FW)).as_posix()
    parts = [build_target.image(build_target.link(name, robot=True, out=out, board_at=at)) for name in ("bootloader", "firmware_a")]
    return whole_chip(*parts)


def try_out(chip_image: bytes, values: dict[str, int], library: Path, robot_is=None, say=print) -> list[str]:
    """The file itself on the emulated chip, around it a simulated robot wired and as big as the real one. Returns what went wrong.
    library: the simulated robot's, from fwcore.build()."""
    import fwcore
    import rig
    import scenario
    import world as worlds
    from rig import Firmware, MeasuredRobot, Reset

    worlds.SENSOR_HEIGHT_M = values["IMU_HEIGHT_MM"] / 1000
    worlds.METRES_PER_DRIVE_COUNT = 2 * math.pi * values["WHEEL_RADIUS_MM"] / values["DRIVE_COUNTS_PER_TURN"] / 1000
    chip = rig.new_chip()
    chip.put(LOADER, chip_image)
    chip.power_on()

    def lying(ticks: int) -> str:
        """Switched on, lying still, the app's heartbeat: until the program resets the chip, or not."""
        firmware = Firmware(chip)
        firmware.sample(MeasuredRobot.seen(rig.LYING))
        firmware.start()
        if chip.reg[0xE000ED08] != SLOT_A + 512:
            return "the bootloader does not start the firmware"
        try:
            for k in range(ticks):
                if k % 40 == 0:
                    chip.bluetooth(scenario.joystick(None))
                firmware.tick()
                if chip.motors(measured=True)[0]:
                    return "the motors came on while it lay"
        except Reset as why:
            return str(why)
        return "stays"

    said = lying(8000)
    if said != "reset":
        return [f"lying down it must confirm itself within 40 s: {said}"]
    chip.reset()
    if (said := lying(600)) != "stays":
        return [f"confirmed, it must stay: {said}"]
    chip.power_on()
    if not PLANT:
        PLANT.append(fwcore.Firmware(library).lib)  # once
    world = worlds.World(worlds.parameters(0), roll=3.2, pitch=1.2, seed=3, lib=PLANT[0])
    world.set(held=True)
    firmware = Firmware(chip)
    robot = (robot_is or MeasuredRobot)(firmware, world)
    firmware.sample(MeasuredRobot.seen(rig.UPRIGHT))
    firmware.start()
    wrong, way, on, lean = [], 0, 0, 0.0
    for k in range(5200):
        rx = b""
        if k == 1000:
            rx = scenario.key(1)
        elif k == 5000:
            rx = scenario.key(2)
        elif k % 40 == 0:
            rx = scenario.joystick(270 if 3000 <= k < 3400 else None)
        chip.bluetooth(rx)
        if k == 1100:
            world.set(held=False)
        if k == 2400:
            world.push(60.0, 30.0, 0.0, 0.1)
        if k == 5001:
            world.set(held=True)
        robot.step()
        on += robot.motors[0]
        if 1100 <= k < 5000:
            lean = max(lean, abs(world.sensed["roll"] - 3.2), abs(world.sensed["pitch"] - 1.2))
        if lean > 45.0:
            break  # it lies on the floor
        if 3000 <= k < 3600:
            way += world.encoders[2]
        if 1100 < k < 5000 and not robot.motors[0]:
            wrong.append(f"it stopped by itself after {(k - 1000) * 0.005:.1f} s")
            break
    if not wrong and lean <= 8.0 and (abs(on - 4000) > 4 or robot.motors[0]):
        wrong.append(f"motors on for {on * 0.005:.2f} s, 20 expected")
    if lean > 8.0:
        wrong.append(f"it leaned {lean:.1f} degrees")
    if not wrong and way <= 0:
        wrong.append(f"the forward key moved it the other way ({way} counts)")
    if chip.broken:
        wrong.append(f"rules of the chip: {chip.broken[:3]}")
    if not wrong:
        say(f"on the emulated chip: confirmed itself lying down, stood 20 s, took a push (lean {lean:.1f} degrees at most), drove {way * worlds.METRES_PER_DRIVE_COUNT:.2f} m forward, stopped")
    return wrong


def no_go(bad: list[str], then: str) -> int:
    for line in bad:
        print(f"  NO GO  {line}")
    print(then)
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("values", type=Path, nargs="?", default=OUT / "values.toml", help="the filled copy of docs/firmware/bench-day-2-values.toml, outside firmware/")
    parser.add_argument("--out", type=Path, default=OUT, help="folder for everything it makes: in the repository, outside firmware/, ignored by git")
    parser.add_argument("--check", action="store_true", help="only judge the values")
    args = parser.parse_args(argv)
    path, out = args.values.resolve(), args.out.resolve()
    if why := refused_folder(out):
        return no_go([why], "Nothing was done.")
    if path.is_relative_to(FW):
        return no_go(["the values file must lie outside firmware/"], "Nothing was done.")
    chip_file, sum_file = out / NAME, out / f"{NAME}.sha256"
    if not args.check:
        for old in (chip_file, sum_file):
            old.unlink(missing_ok=True)  # an older one must not be taken for this one, also if this one is refused
    given, bad = read_values(path)
    if bad:
        return no_go(bad, "Nothing was built. Correct the values file.")
    for name, x in given.items():
        if name != "delay_from":
            print(f"  read   {name:14} {x[0]}  {x[1]}")
    recordings = [x.read_text(encoding="ascii", errors="replace") for x in given["delay_from"]]
    sets = [sensor_delay.judge(sensor_delay.read(text)) for text in recordings]
    same = recordings[0] == recordings[1]
    values, bad = judge({**{name: given[name] for name in ("sign", "counts", "five_turns_mm", "diameter_mm", "height_mm")}, "delay_ms": [math.nan if x is None or same else x for x in sets]})
    if None in sets or same:
        bad.insert(0, "sensor delay: " + ("the same recording twice" if same else "no result, see above"))
    bad += judge_ways({"A": given["wheel_a"], "B": given["wheel_b"]}, recordings, BOARD.read_text(encoding="utf-8"))
    if bad:
        return no_go(bad, "Nothing was built. Measure again what is named above.")
    for name, value in values.items():
        print(f"  good   BOARD_{name} {value}")
    print("  good   both reaction wheels count as board_config.h has them")
    if args.check:
        print("All values are good. Without --check it builds.")
        return 0
    sys.path[:0] = [str(FW / "scripts"), str(FW / "tests" / "target"), str(FW / "tests" / "model")]
    import fwcore

    text = filled(BOARD.read_text(encoding="utf-8"), values, datetime.date.today().isoformat())
    data = build(text, out)
    if wrong := try_out(data, values, fwcore.build(out / "model")):
        return no_go(wrong, "No file was written.")
    digest = hashlib.sha256(data).hexdigest()
    chip_file.write_bytes(data)
    sum_file.write_text(f"{digest}  {NAME}\n", encoding="ascii", newline="\n")
    print(f"GO as far as the PC can tell. 2.0.0 for the whole chip: {chip_file.relative_to(ROOT).as_posix()}, {len(data):,} bytes\nSHA-256 {digest}")
    print("Writing it to the robot needs the owner's approval in words (BENCH-DAY-2.md, part E).\n" + TRIAL)
    return 0


if __name__ == "__main__":
    sys.exit(main())
