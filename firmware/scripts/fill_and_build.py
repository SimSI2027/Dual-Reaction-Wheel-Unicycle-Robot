# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Bench day: takes the measured sizes and the computed sensor delay, checks them, builds the open firmware as it is (2.0.1 since F3) and prints its checksum. It connects to nothing.

    python firmware/scripts/fill_and_build.py
    python firmware/scripts/fill_and_build.py [<values file>] [--pushes <recording> ...] [--out <folder>] [--check]

**It writes nothing under firmware/**, so the bench session that leads the day may run it (Q46). The sizes come from a file outside firmware/:
docs/firmware/bench-day-3-values.toml holds what is measured already; a copy of it can hold another reading. What it makes goes to build/bench-day-6/, which git ignores.

**One reading of each size is enough** (S21-LOG, steps 1 and 2): the robot stands, stops and falls no differently with a way per count 0.7 to 1.5 times the right one
and a sensor height half to twice the right one. One reading can hide a gross mistake, so two independent ways to the same number must agree: wheel diameter and counts
per turn against a roll along a tape.

**The sensor's delay is computed, not measured** (F2-LOG, step 1, decision CD-11): delay_budget.py works it out from the sensor settings this firmware writes, the maker's
table, the bus and the step's time, at its worst and with a margin; delay_proof.py is the proof that it stands with the sensor up to 10 ms later, and it must be
a proof of the sources as they are now. Both are checked here; neither can be skipped. The measurement that two bench days could not make by pushes is no longer a
condition; sensor_filter.py checks the one part the firmware cannot time itself, on the day, from the firmware's own recording at rest.

The reaction wheels' directions are read from recordings of pushes, both levels of both wheels, and must be the board file's: the sets of bench day 3 in the data pack,
unless --pushes names others. Whatever does not fit ends it here. **Never widen a limit of this file to make it build.**

--check: only judge the values. Without it, and only if all are good, in this order:
1. the 5 values go into a copy of board_config.h, and the firmware is built for the robot from that;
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
import delay_budget  # noqa: E402
import delay_proof  # noqa: E402
import sensor_delay  # noqa: E402

FW = Path(__file__).resolve().parents[1]
ROOT = FW.parent
BOARD = FW / "board" / "board_config.h"
OUT = ROOT / "build" / "bench-day-6"
VALUES = ROOT / "docs" / "firmware" / "bench-day-3-values.toml"
PUSHES = sorted((ROOT / "docs" / "research" / "data-pack" / "delay").glob("2026-12-20-*.txt"))  # bench day 3: five sets, the same wiring
_NUMBER = int(re.search(r"#define FW_VERSION\s+(\d+)u", (FW / "core" / "fw_defs.h").read_text(encoding="utf-8")).group(1))
VERSION = f"{_NUMBER // 100}.{_NUMBER // 10 % 10}.{_NUMBER % 10}"  # the one the firmware itself reports on settings page 4
NAME = f"open-firmware-{VERSION}-whole-chip.bin"
# The values file: what it must hold, and how many readings of each at least. int: whole numbers only.
KINDS = {"sign": (int, 2), "counts": (int, 1), "diameter_mm": (float, 1), "height_mm": (float, 1), "tape_mm": (float, 1), "tape_counts": (int, 1)}
LOADER, STATE, SLOT_A = 0x08000000, 0x08008000, 0x08009000

# Ranges. Height and way per count: inside what stood in simulation (S13-LOG, step 3: 50 to 600 mm, 0.05 to 0.8 mm).
COUNTS = (500, 6000)
RADIUS_MM = (30.0, 150.0)
HEIGHT_MM = (50.0, 400.0)
MM_PER_COUNT = (0.05, 0.6)
DELAY_MS = (sensor_delay.LEAST_MS, sensor_delay.GOOD_MS)  # 2 to 10: less than the sensor's own filter cannot be; 10 is BOARD_IMU_DELAY_US_MOST of board_config.h
TAPE_LEAST_MM = 300.0
# How far several readings of one value may be apart, and the two ways to the way per count. Proven harmless is far more (scripts/sensitivity.py, PROVEN; the test
# holds these inside it): way 0.7 to 1.5 times, height 0.5 to 2 times. These only catch gross mistakes.
READINGS_APART, WAYS_APART, HEIGHT_APART_MM, DELAY_APART_MS = 0.10, 0.15, 30.0, 2.0
PLANT: list = []  # the simulated robot's library, loaded at the first use


def read_values(path: Path) -> tuple[dict[str, list], list[str]]:
    """(the values file as it stands, what is wrong with it). Here only its form; judge() looks at the values."""
    try:
        found = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as why:
        return {}, [f"the values file cannot be read: {type(why).__name__}: {why}"]
    bad = [f"the values file holds {name!r}, which is not asked for" for name in found if name not in KINDS]
    for name, (kind, least) in KINDS.items():
        x = found.get(name)
        fits = (int, float) if kind is float else kind
        if not isinstance(x, list) or len(x) < least or not all(isinstance(y, fits) and not isinstance(y, bool) for y in x):
            what = "whole numbers" if kind is int else "numbers"
            bad.append(f"the values file: {name} must be a list of {what}, at least {least}; it is {'missing' if x is None else x}")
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

    def alike(x: list[float], what: str) -> None:
        need(max(x) - min(x) <= READINGS_APART * min(x), f"{what}: {x} are more than {100 * READINGS_APART:.0f} % apart")

    if short := [name for name, x in v.items() if len(x) < (KINDS[name][1] if name in KINDS else 1)]:
        return {}, ["too few readings of: " + ", ".join(short)]
    if not all(math.isfinite(y) for x in v.values() for y in x):
        return {}, ["a value is missing or not a number: " + ", ".join(name for name, x in v.items() if not all(map(math.isfinite, x)))]
    need(set(v["sign"]) == {-1}, f"drive direction: {v['sign']}, all must be -1. +1 means: bench day 1 had the drive the wrong way round. NO GO; do not turn "
                                 "the sign by hand, the motor's direction hangs on it too")
    within(v["counts"], COUNTS, "counts per turn")
    within([x / 2 for x in v["diameter_mm"]], RADIUS_MM, "radius from the diameter, mm")
    within(v["height_mm"], HEIGHT_MM, "sensor height, mm")
    within(v["delay_ms"], DELAY_MS, "sensor delay, ms")
    need(len(v["tape_mm"]) == len(v["tape_counts"]), f"rolls along the tape: {len(v['tape_mm'])} ways, but {len(v['tape_counts'])} counts")
    need(min(v["tape_mm"]) >= TAPE_LEAST_MM and min(v["tape_counts"]) > 0, f"rolls along the tape: {v['tape_mm']} mm, {v['tape_counts']} counts; at least {TAPE_LEAST_MM:g} mm, counts above 0")
    if bad:
        return {}, bad
    rolled = [mm / n for mm, n in zip(v["tape_mm"], v["tape_counts"])]
    alike(v["counts"], "counts per turn")
    alike(v["diameter_mm"], "diameter, mm")
    alike([round(x, 4) for x in rolled], "way per count along the tape, mm")
    need(max(v["height_mm"]) - min(v["height_mm"]) <= HEIGHT_APART_MM, f"sensor height: {v['height_mm']} mm are more than {HEIGHT_APART_MM:g} mm apart")
    need(max(v["delay_ms"]) - min(v["delay_ms"]) <= DELAY_APART_MS, f"sensor delay: {v['delay_ms']} ms are more than {DELAY_APART_MS:g} ms apart")
    mean = {name: sum(x) / len(x) for name, x in v.items()}
    values = {"DRIVE_DIRECTION_SEEN": 1, "DRIVE_COUNTS_PER_TURN": round(mean["counts"]), "WHEEL_RADIUS_MM": round(mean["diameter_mm"] / 2), "IMU_HEIGHT_MM": round(mean["height_mm"]),
              "IMU_DELAY_US": round(max(v["delay_ms"]) * 1000)}
    way, along = 2 * math.pi * values["WHEEL_RADIUS_MM"] / values["DRIVE_COUNTS_PER_TURN"], sum(rolled) / len(rolled)
    need(MM_PER_COUNT[0] <= way <= MM_PER_COUNT[1], f"way per count: {way:.3f} mm is not within {MM_PER_COUNT[0]} to {MM_PER_COUNT[1]}")
    need(abs(way - along) <= WAYS_APART * along, f"way per count: {way:.4f} mm from the diameter and the counts per turn, {along:.4f} mm along the tape, more than "
                                                 f"{100 * WAYS_APART:.0f} % apart. One of the three is wrong. Were it whole turns, and millimetres?")
    return ({} if bad else values), bad


def computed_delay() -> tuple[list[float], list[str]]:
    """(the delay for the gate, ms: at its worst, with margin; what is wrong with it or with its proof)."""
    bad = []
    found = delay_budget.settings()
    if changed := {name: found.get(name) for name, value in delay_budget.MADE_FOR.items() if found.get(name) != value}:
        return [], [f"sensor delay: the firmware sets the sensor otherwise than the delay was computed for ({changed}); delay_budget.py and delay_proof.py first"]
    try:
        b = delay_budget.budget(found)
    except ValueError as why:
        return [], [f"sensor delay: {why}"]
    said: list[str] = []
    if delay_proof.check(say=said.append):
        bad += [f"sensor delay: {x}" for x in said]
    return [b["gate_us"] / 1000], bad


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


def judge_ways(recordings: list[str], text: str) -> list[str]:
    """What is wrong with the reaction wheels' directions. Every recording must show both wheels at both levels of their direction pins. Nothing is turned round here:
    a start with a direction noted the wrong way runs the wheels to 94 in 0.3 s (BENCH-DAY-2-REVIEW-F1, finding 4)."""
    bad, word = [], {1: "up", -1: "down"}
    for (wheel, pin), way in sorted(ways_of(text).items(), key=lambda x: (x[0][0], -x[0][1])):
        for n, recording in enumerate(recordings, 1):
            ways = {word[x] for x in sensor_delay.directions(recording).get((wheel, pin), set())}
            if not ways:
                bad.append(f"reaction wheel {wheel} was not seen at direction {pin} in recording {n}")
            elif ways != {word[way]}:
                bad.append(f"reaction wheel {wheel} counted {' and '.join(sorted(ways))} at direction {pin} in recording {n}, board_config.h says {word[way]}. "
                           "Do not change the file by hand; find out which of the two is wrong")
    return bad


TRIAL = """Before it has confirmed itself, the new firmware is on trial, and there is no other program to fall back to:
  1. every reset is one of three starts, and the first counts too: the one that leaves the ROM loader. A loose USB plug is a reset.
  2. no other port may be open and no recorder may run: opening a serial port can be a reset.
  3. leave it lying and wait for "confirmed" (the app no longer says "on trial") before anything else."""


def filled(text: str, values: dict[str, int], day: str) -> str:
    """board_config.h with the values in it. Nothing else changes."""
    for name, value in values.items():
        how = "Computed" if name == "IMU_DELAY_US" else "Measured"
        text, n = re.subn(rf"^(#define BOARD_{name}\s+)(?:BOARD_OPEN|\d+)\b\s*/\* (.*?)(?:\. (?:Measured|Computed) [\d-]+)? \*/$",
                          lambda m, v=value, how=how: f"{m[1]}{v:<10}  /* {m[2]}. {how} {day} */", text, flags=re.MULTILINE)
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
    slot = pack_image.pack(firmware, "A", None, pack_image.parse_version(VERSION), 1)
    return (loader.ljust(STATE - LOADER, b"\xff") + record).ljust(SLOT_A - LOADER, b"\xff") + slot


def build(text: str, out: Path) -> bytes:
    import build_target

    (out / "board").mkdir(parents=True, exist_ok=True)
    (out / "board" / "board_config.h").write_text(text, encoding="utf-8", newline="\n")
    at = Path(os.path.relpath(out / "board", FW)).as_posix()
    parts = [build_target.image(build_target.link(name, robot=True, out=out, board_at=at)) for name in ("bootloader", "firmware_a")]
    return whole_chip(*parts)


def try_out(chip_image: bytes, values: dict[str, int], library: Path, robot_is=None, say=print) -> list[str]:
    """The file itself on the emulated chip, around it a simulated robot wired and as big as the real one, its sensor as late as the gate was told
    (IMU_DELAY_US: the computed delay at its worst). Returns what went wrong. library: the simulated robot's, from fwcore.build()."""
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
    import motion  # 3.0.0: the robot's belt has a tension wheel (flight 6), the firmware is made for it and told nothing: the check's robot has that belt too
    plant = worlds.parameters(0)
    motion.tight(plant, 3, "tight")
    world = worlds.World(plant, roll=3.2, pitch=1.2, delay_ticks=values["IMU_DELAY_US"] / 5000, seed=3, lib=PLANT[0])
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
        say(f"on the emulated chip, sensor {values['IMU_DELAY_US'] / 1000:g} ms late: confirmed itself lying down, stood 20 s, took a push (lean {lean:.1f} degrees at most), drove {way * worlds.METRES_PER_DRIVE_COUNT:.2f} m forward, stopped")
    return wrong


def no_go(bad: list[str], then: str) -> int:
    for line in bad:
        print(f"  NO GO  {line}")
    print(then)
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("values", type=Path, nargs="?", default=VALUES, help="the measured sizes; default: docs/firmware/bench-day-3-values.toml. Never inside firmware/")
    parser.add_argument("--pushes", type=Path, nargs="+", default=PUSHES, help="recordings of pushes, for the reaction wheels' directions; default: the five sets of bench day 3 in the data pack")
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
    if missing := [x for x in args.pushes if not x.is_file()] or not args.pushes:
        return no_go([f"the recording {x.name} is not there" for x in missing] or ["no recording of pushes: the reaction wheels' directions cannot be checked"], "Nothing was built.")
    for name, x in given.items():
        print(f"  read   {name:14} {'  '.join(map(str, x))}")
    recordings = [x.read_text(encoding="ascii", errors="replace") for x in args.pushes]
    delay, no_delay = computed_delay()
    values, bad = judge({**given, "delay_ms": delay or [math.nan]})
    bad = no_delay + [x for x in bad if no_delay == [] or "delay" not in x]
    if len(set(recordings)) < len(recordings):
        bad.append("reaction wheels: the same recording twice")
    bad += judge_ways(recordings, BOARD.read_text(encoding="utf-8"))
    if bad:
        return no_go(bad, "Nothing was built. Put right what is named above.")
    print(f"  good   sensor delay computed: {delay[0]:g} ms at its worst, with margin; proven in simulation up to {delay_budget.PROVEN_MS:g} ms, for these sources")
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
    print(f"GO as far as the PC can tell. {VERSION} for the whole chip: {chip_file.relative_to(ROOT).as_posix()}, {len(data):,} bytes\nSHA-256 {digest}")
    print("Writing it to the robot needs the owner's approval in words (the bench day's page: BENCH-DAY-9.md).\n" + TRIAL)
    return 0


if __name__ == "__main__":
    sys.exit(main())
