# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The power fails during an update, anywhere: the linked bootloader on the emulated chip must always come back with a firmware that runs.

    python firmware/tests/target/test_power.py              # 40 cuts
    python firmware/tests/target/test_power.py --cuts 2000  # the campaign

One update of slot B from a chip with slot A confirmed: upload, check, activate, trial start, confirmation. Every erasure, every record of
the boot state and the edges of the image are cut at least once if there are enough cuts; the rest is spread over the image. In half of the cuts the operation that was under way
is left half done, bit by bit at random. In a third the power fails a second time while the bootloader recovers. Afterwards:
- slot A is what it was, and it runs, unless slot B was confirmed: then B runs;
- for one cut in ten: the same update, sent again, goes through.
Needs what test_target.py needs. No robot; the signing key is the published test key.
"""

from __future__ import annotations

import argparse
import multiprocessing
import re
import sys
import time

import numpy as np
import test_target as t
from rig import Firmware, Host, Reset

import build_target

REQUEST, SLOT_SIZE = 0x40006C04, 0x1B800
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
    return next((s for s in "ab" if base == t.SLOT[s] + 512), hex(base))


def update(chip, image: bytes, note: list) -> None:
    """The whole way; note[0] says how far it is."""
    note[0] = "upload"
    chip.reg[REQUEST] = told("BL_REQUEST_UPDATE")
    chip.reset()
    host = Host(chip)
    if host.upload(1, image)[0] != 0x84:
        raise RuntimeError("the upload was not accepted")
    note[0] = "activate"
    if host.ask(5, b"\1")[0] != 0x82:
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
    if boots(chip) != "b":
        raise RuntimeError("the trial did not start")
    note[0] = "confirm"
    chip.reg[REQUEST] = told("BL_REQUEST_CONFIRM")
    chip.reset()
    if boots(chip) != "b":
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
    """(cut, how far it was, what is wrong or "")"""
    number, cut = job
    rng = np.random.default_rng(590000 + number)
    state = GIVEN[2]
    chip, image = prepared(state)
    a = chip.read(t.SLOT["a"], SLOT_SIZE)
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
                boots(chip)
                phase += ", second cut not reached"
            except Reset as why:
                if str(why) != "power":
                    return cut, phase, f"{why} while it recovered"
                phase += ", and again"
        chip.cut_after = None
        ran = []
        for _ in range(5):
            chip.power_on()
            ran.append(boots(chip))
        if phase.startswith("confirm") and ran[0] == "b" and ran[-1] == "b":
            pass  # the record was there already
        elif ran[-1] != "a" or not set(ran) <= {"a", "b"}:
            return cut, phase, f"ran {ran}"
        if chip.read(t.SLOT["a"], SLOT_SIZE) != a:
            return cut, phase, "slot A changed"
        if number % 10 == 0 and ran[-1] == "a":
            update(chip, image, note)
            chip.power_on()
            if boots(chip) != "b":
                return cut, phase, "the second try did not last"
            phase += ", updated after all"
    except (Reset, RuntimeError) as why:
        return cut, phase, f"{type(why).__name__}: {why}"
    if any(address < t.STATE for _, address in chip.flash_changes):
        return cut, phase, "the bootloader touched itself"
    return cut, phase, f"rules of the chip: {chip.broken[:2]}" if chip.broken else ""


def prepare(images: dict, image: bytes, state: bytes) -> None:
    GIVEN[:] = [images, image, state]


def first_install(images: dict) -> bytes:
    """Slot A confirmed, as after the first update: the whole flash."""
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
    parser.add_argument("--cuts", type=int, default=40)
    parser.add_argument("--first", type=int, default=0, help="number of the first cut: its number decides what is random about it")
    parser.add_argument("--at", type=int, help="cut number --first at this flash operation, and nothing else")
    args = parser.parse_args()
    began = time.time()
    images = {name: build_target.image(build_target.link(name)) for name in ("firmware_a", "firmware_b", "bootloader")}
    state = first_install(images)
    image = t.packed(images, "b", "2.0.1")
    GIVEN[:] = [images, image, state]
    chip, _ = prepared(state)
    update(chip, image, [""])
    changes = chip.flash_changes
    print(f"     one update: {len(changes)} flash operations, {sum(k == 'erase' for k, _ in changes)} of them erasures ({time.time() - began:.0f} s so far)", flush=True)
    data = [k for k, (kind, at) in enumerate(changes) if kind == "program" and at >= t.SLOT["b"]]
    special = sorted(set(range(len(changes))) - set(data) | {*data[:3], *data[254:258], *data[-3:]})
    rng = np.random.default_rng(args.first)
    cuts = list(rng.permutation(special)[:args.cuts]) if args.cuts < 2 * len(special) else special * 2
    cuts += [int(c) for c in rng.choice(data, max(0, args.cuts - len(cuts)))]
    jobs = [(args.first + k, int(c)) for k, c in enumerate(cuts)] if args.at is None else [(args.first, args.at)]
    failed, phases = 0, {}
    with multiprocessing.Pool(initializer=prepare, initargs=(images, image, state)) as pool:
        for job, (cut, phase, wrong) in zip(jobs, pool.imap(one, jobs)):
            phases[phase] = phases.get(phase, 0) + 1
            if wrong:
                failed += 1
                print(f"  FAIL cut {job[0]} at operation {cut} ({changes[cut][0]} {changes[cut][1]:#x}, {phase}): {wrong}", flush=True)
    print(f"     where it was cut: {dict(sorted(phases.items()))}")
    print(f"{'FAIL' if failed or t.failed else 'ok  '} power cuts: {len(jobs)} updates cut, {failed} went wrong ({time.time() - began:.0f} s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
