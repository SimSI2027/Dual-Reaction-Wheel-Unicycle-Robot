# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The power fails during a write, anywhere: the linked bootloader on the emulated chip never starts a program that is not whole, and the write, done again, goes through.

    python firmware/tests/target/test_power.py              # 24 cuts of the whole-chip write, 24 of an update
    python firmware/tests/target/test_power.py --cuts 2000  # the campaign
    python firmware/tests/target/test_power.py --only write # or: update

**One slot since 3.9.0 (F30)**: there is no second program to fall back to, so what is proven here is another thing than before. Two writes:

write   the way every flight day writes: the chip's own loader (in its ROM, reached by a pin, out of reach of anything in flash) puts the whole-chip file
        of fill_and_build.py from the first byte on, 256 bytes at a time, onto an erased chip or over the last flight's file. The power fails after any
        block. Afterwards, switched on: the motors stay off, and nothing is started but a program that is whole (the new one, or the old one to the last
        byte). Then the chip's own loader writes the same file again, and it starts, confirms itself and stays: that loader can always save it.
update  an update by the bootloader's own protocol over the program that ran (no such update can happen until a key is built in). Every erasure, every
        record of the boot state and the edges of the image are cut at least once if there are enough cuts. In half of the cuts the operation under way
        is left half done, bit by bit at random; in a third the power fails a second time while the bootloader recovers. Afterwards: the old program to
        the last byte (the cut came before "begin" was on flash), or the new one whole, or NOTHING: the bootloader waits, motors off, and the same
        update, sent again, goes through.
Needs what test_target.py needs. No robot; the signing key is the published test key.
"""

from __future__ import annotations

import argparse
import multiprocessing
import re
import struct
import sys
import time

import numpy as np
import test_target as t
from rig import Firmware, Host, Reset, crc16

import build_target
import pack_image

REQUEST, SLOT_SIZE = 0x40006C04, t.SLOT_SIZE
BLOCK = 256          # what the chip's own loader writes at a time
GIVEN: list = []


def told(name: str) -> int:
    """A request word, as core/boot_info.h has it."""
    text = (build_target.FW / "core" / "boot_info.h").read_text(encoding="utf-8")
    return int(re.search(rf"#define\s+{name}\s+(0x[0-9A-Fa-f]+)u", text)[1], 16)


def boots(chip) -> str:
    """From a reset to a running firmware: its slot."""
    firmware = Firmware(chip)
    firmware.start(60_000_000)
    base = chip.reg[0xE000ED08]
    return "a" if base == t.SLOT["a"] + 512 else hex(base)


def after(chip) -> str:
    """From a reset: "runs" (a firmware was started), "waits" (the bootloader in update mode answers), "dead" (nothing answers: the bootloader itself is not whole).
    Raises if a motor is on."""
    try:
        kind, _ = t.waits_for_update(chip)
    except RuntimeError:          # the program ran into erased flash and stopped
        kind = -1
    if chip.motors() != (False, 0, 0, 0):
        raise RuntimeError("a motor is on")
    return "runs" if kind == 0 and chip.reg.get(0xE000ED08) == t.SLOT["a"] + 512 else "waits" if kind == 0x81 else "dead"


def whole(chip, images: tuple[bytes, ...]) -> int | None:
    """Which of the packed images lies in the slot to its last byte."""
    return next((k for k, image in enumerate(images) if bytes(chip.read(t.SLOT["a"], len(image))) == image), None)


def update(chip, image: bytes, note: list) -> None:
    """The whole way; note[0] says how far it is."""
    note[0] = "upload"
    chip.reg[REQUEST] = told("BL_REQUEST_UPDATE")
    chip.reset()
    host = Host(chip)
    if host.upload(0, image)[0] != 0x84:
        raise RuntimeError("the upload was not accepted")
    note[0] = "activate"
    if host.ask(5, b"\0")[0] != 0x82:
        raise RuntimeError("not activated")
    try:
        for _ in range(400):
            chip.run(1_000_000)
        raise RuntimeError("no reset after activate")
    except Reset as why:
        if str(why) != "reset":
            raise
    note[0] = "trial"
    chip.reset()
    if boots(chip) != "a":
        raise RuntimeError("the trial did not start")
    note[0] = "confirm"
    chip.reg[REQUEST] = told("BL_REQUEST_CONFIRM")
    chip.reset()
    if boots(chip) != "a":
        raise RuntimeError("the confirmed firmware did not start")
    note[0] = "done"


def prepared(state: bytes):
    images, key_image = GIVEN[0], GIVEN[1]
    chip = t.chip_with_loader(images)
    chip.put(t.LOADER, state)
    chip.power_on()
    boots(chip)
    chip.flash_changes.clear()
    return chip, key_image


def one(job: tuple[int, int]) -> tuple[int, str, str]:
    """An update cut at one flash operation: (cut, how far it was, what is wrong or "")"""
    number, cut = job
    rng = np.random.default_rng(590000 + number)
    state, old = GIVEN[2], GIVEN[3]
    chip, image = prepared(state)
    chip.cut_after, chip.cut_rng = cut, rng if number % 2 else None
    note = ["start"]
    try:
        update(chip, image, note)
        return cut, note[0], "the power did not fail"
    except Reset as why:
        if str(why) != "power":
            return cut, note[0], f"{why} instead of the power cut"
    except RuntimeError as why:
        return cut, note[0], str(why)
    phase = note[0]
    try:
        if number % 3 == 0:  # once more, on the way back
            chip.cut_after = int(rng.integers(0, 12))
            try:
                chip.power_on()
                after(chip)
                phase += ", second cut not reached"
            except Reset as why:
                if str(why) != "power":
                    return cut, phase, f"{why} while it recovered"
                phase += ", and again"
        chip.cut_after = None
        chip.power_on()
        found = after(chip)
        lies = whole(chip, (old, image))
        if found == "dead":
            return cut, phase, "nothing answers: the bootloader is gone"
        if found == "runs" and lies is None:
            return cut, phase, "A PROGRAM THAT IS NOT WHOLE WAS STARTED"
        if found == "runs" and lies == 0 and not phase.startswith("upload"):
            return cut, phase, "the old program ran after the new one was whole"
        phase += {("runs", 0): ": the old program", ("runs", 1): ": the new program"}.get((found, lies), ": it waits")
        if found == "waits" or number % 10 == 0:   # the same update, sent again, goes through; and it lasts
            update(chip, image, note)
            chip.power_on()
            if boots(chip) != "a" or whole(chip, (old, image)) != 1:
                return cut, phase, "the second try did not last"
    except (Reset, RuntimeError) as why:
        return cut, phase, f"{type(why).__name__}: {why}"
    if any(address < t.STATE for _, address in chip.flash_changes):
        return cut, phase, "the bootloader touched itself"
    return cut, phase, f"rules of the chip: {chip.broken[:2]}" if chip.broken else ""


def whole_chip(images: dict, version: str) -> bytes:
    """The file a flight day writes (fill_and_build.whole_chip): bootloader, "the slot is on trial, never started", firmware without a signature."""
    record = struct.pack("<HHBBBBB5x", 0x4A42, 1, 0xFF, 0, 0, 2, 2)
    record += struct.pack("<H", crc16(record))
    slot = pack_image.pack(images["firmware_a"], "A", None, pack_image.parse_version(version), 1)
    return (images["bootloader"].ljust(t.STATE - t.LOADER, b"\xff") + record).ljust(t.SLOT["a"] - t.LOADER, b"\xff") + slot


def written(chip, file: bytes, blocks: int | None = None, erased: bool = True) -> None:
    """As the chip's own loader leaves the flash: erased first (or not: over what was there), then `blocks` blocks of the file from the first byte on."""
    if erased:
        chip.put(t.LOADER, b"\xff" * 0x40000)
    chip.put(t.LOADER, file if blocks is None else file[:blocks * BLOCK])


def write_cut(job: tuple[int, int, bool]) -> tuple[int, str, str]:
    """The whole-chip write cut after so many blocks: (blocks, what it did then, what is wrong or "")"""
    number, blocks, erased = job
    images, new, old = GIVEN[0], GIVEN[4], GIVEN[5]
    slots = (old[t.SLOT["a"] - t.LOADER:], new[t.SLOT["a"] - t.LOADER:])
    chip = t.new_chip()
    try:
        written(chip, old)                      # last flight's file, and it ran
        chip.power_on()
        if boots(chip) != "a":
            return blocks, "", "the old file does not start"
        written(chip, new, blocks, erased)
        chip.power_on()
        found = after(chip)
        lies = whole(chip, slots)
        if found == "runs" and lies is None:
            return blocks, found, "A PROGRAM THAT IS NOT WHOLE WAS STARTED"
        said = found + {0: ", the old program", 1: ", the new program"}.get(lies, "") * (found == "runs")
        chip.power_on()                          # a second switch-on changes nothing about that
        if after(chip) == "runs" and whole(chip, slots) is None:
            return blocks, said, "A PROGRAM THAT IS NOT WHOLE WAS STARTED at the second switch-on"
        if number % 4 == 0:                      # and the chip's own loader saves it: the file again, whole; it starts, confirms itself and stays
            written(chip, new)
            chip.power_on()
            firmware = t.firmware_runs(chip, "a")
            if t.until_reset(lambda: t.beats(firmware, 40), 200) != "reset":
                return blocks, said, "written again, it does not confirm itself"
            chip.reset()
            firmware = t.firmware_runs(chip, "a")
            if t.until_reset(lambda: t.beats(firmware, 40), 40) != "no reset" or whole(chip, slots) != 1:
                return blocks, said, "written again, it does not stay"
    except (Reset, RuntimeError) as why:
        return blocks, "", f"{type(why).__name__}: {why}"
    if t.failed:
        return blocks, said, "written again, the firmware is not where it should be"
    return blocks, said, f"rules of the chip: {chip.broken[:2]}" if chip.broken else ""


def prepare(*given) -> None:
    GIVEN[:] = given
    t.failed = 0


def first_install(images: dict) -> bytes:
    """The slot confirmed, as after the first update: the whole flash."""
    chip = t.chip_with_loader(images)
    host = Host(chip)
    assert host.upload(0, t.packed(images, "a", "2.0.0"))[0] == 0x84 and host.ask(5, b"\0")[0] == 0x82
    assert t.until_reset(lambda: chip.run(1_000_000), 400) == "reset"
    chip.reset()
    assert boots(chip) == "a"
    chip.reg[REQUEST] = told("BL_REQUEST_CONFIRM")
    chip.reset()
    assert boots(chip) == "a"
    return chip.read(t.LOADER, 0x40000)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--cuts", type=int, default=24, help="of each kind")
    parser.add_argument("--first", type=int, default=0, help="number of the first cut: its number decides what is random about it")
    parser.add_argument("--at", type=int, help="cut number --first at this flash operation (update) or after this block (write), and nothing else")
    parser.add_argument("--only", choices=("write", "update"))
    args = parser.parse_args()
    began = time.time()
    images = {name: build_target.image(build_target.link(name)) for name in ("firmware_a", "bootloader")}
    rng = np.random.default_rng(args.first)
    failed = 0

    new, old = whole_chip(images, "3.9.0"), whole_chip({**images, "firmware_a": images["firmware_a"] + bytes(8)}, "3.8.0")
    if args.only != "update":
        all_blocks = -(-len(new) // BLOCK)
        edges = {0, 1, 2, len(images["bootloader"]) // BLOCK, len(images["bootloader"]) // BLOCK + 1, 127, 128, 129, 143, 144, 145, 146, 147, all_blocks - 2, all_blocks - 1}
        chosen = sorted(edges) if args.cuts >= len(edges) else [int(b) for b in rng.permutation(sorted(edges))[:args.cuts]]
        chosen += [int(b) for b in rng.integers(0, all_blocks, max(0, args.cuts - len(chosen)))]
        jobs = [(args.first + k, b, k % 2 == 0) for k, b in enumerate(chosen)] if args.at is None else [(args.first, args.at, True), (args.first, args.at, False)]
        did: dict = {}
        with multiprocessing.Pool(initializer=prepare, initargs=(images, None, None, None, new, old)) as pool:
            for job, (blocks, said, wrong) in zip(jobs, pool.imap(write_cut, jobs)):
                did[said] = did.get(said, 0) + 1
                if wrong:
                    failed += 1
                    print(f"  FAIL the write cut after {blocks} of {all_blocks} blocks ({'erased first' if job[2] else 'over the old file'}): {wrong}", flush=True)
        print(f"     the whole-chip file, {len(new):,} bytes in {all_blocks} blocks of {BLOCK}; after the cut: {dict(sorted(did.items()))}")
        print(f"{'FAIL' if failed else 'ok  '} power cuts in the write by the chip's own loader: {len(jobs)} cut, {failed} went wrong ({time.time() - began:.0f} s)", flush=True)

    wrong_updates = 0
    if args.only != "write":
        state = first_install(images)
        before = t.packed(images, "a", "2.0.0")
        image = t.packed({**images, "firmware_a": images["firmware_a"] + bytes(8)}, "a", "2.0.1")
        GIVEN[:] = [images, image, state, before]
        chip, _ = prepared(state)
        update(chip, image, [""])
        changes = chip.flash_changes
        print(f"     one update: {len(changes)} flash operations, {sum(k == 'erase' for k, _ in changes)} of them erasures ({time.time() - began:.0f} s so far)", flush=True)
        data = [k for k, (kind, at) in enumerate(changes) if kind == "program" and at >= t.SLOT["a"]]
        special = sorted(set(range(len(changes))) - set(data) | {*data[:3], *data[254:258], *data[-3:]})
        cuts = list(rng.permutation(special)[:args.cuts]) if args.cuts < 2 * len(special) else special * 2
        cuts += [int(c) for c in rng.choice(data, max(0, args.cuts - len(cuts)))]
        jobs = [(args.first + k, int(c)) for k, c in enumerate(cuts)] if args.at is None else [(args.first, args.at)]
        phases: dict = {}
        with multiprocessing.Pool(initializer=prepare, initargs=(images, image, state, before)) as pool:
            for job, (cut, phase, wrong) in zip(jobs, pool.imap(one, jobs)):
                phases[phase] = phases.get(phase, 0) + 1
                if wrong:
                    wrong_updates += 1
                    print(f"  FAIL cut {job[0]} at operation {cut} ({changes[cut][0]} {changes[cut][1]:#x}, {phase}): {wrong}", flush=True)
        print(f"     where it was cut, and what the chip did then: {dict(sorted(phases.items()))}")
        print(f"{'FAIL' if wrong_updates else 'ok  '} power cuts in an update: {len(jobs)} updates cut, {wrong_updates} went wrong ({time.time() - began:.0f} s)")
    return 1 if failed or wrong_updates or t.failed else 0


if __name__ == "__main__":
    sys.exit(main())
