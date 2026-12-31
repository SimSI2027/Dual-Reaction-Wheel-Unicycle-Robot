# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""What does a sine cost on the chip, by table and by polynomial? Counted on the emulated chip; figures for docs/firmware/history/TRIG-STUDY.md.

    python firmware/scripts/trig_cost.py

Needs what budget.py needs. Builds into firmware/build/trig/ only; no robot.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

import numpy as np

FW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FW / "tests" / "target"), str(FW / "tests" / "model")]

import build_target  # noqa: E402
from chip import CYCLES_PER_INSTRUCTION, FLASH  # noqa: E402
from rig import Firmware, new_chip  # noqa: E402

OUT = FW / "build" / "trig"
NAMES = {"sine_one_term": 30, "sine_two_terms": 45, "sine_any_angle": 180, "sine_table": 90, "sine_table_whole": 90, "sine_and_cosine": 45, "angle_of": 180, "angle_of_sine": 90}


def bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


def number(x: int) -> float:
    return struct.unpack("<f", struct.pack("<I", x & 0xFFFFFFFF))[0]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "trig_table.inc").write_text(", ".join(str(round(32768 * np.sin(np.radians(k * 90 / 64)))) for k in range(66)) + "\n", encoding="utf-8")
    elf = build_target.link("firmware_a", defines=("tests/target/trig_cost.c", f"-I{OUT.relative_to(FW).as_posix()}", *(f"-Wl,-u,{n}" for n in NAMES)), out=OUT)
    symbols = build_target.symbols(elf)
    image = build_target.image(elf)
    chip = new_chip()
    chip.put(build_target.PLACES["firmware_a"][0], image)
    chip.put(FLASH, image[:8])
    chip.power_on()
    firmware = Firmware(chip)
    firmware.start()
    room = 0x2000B000  # between the variables and the stack
    print("| Function | Range | Instructions, middle (most) | Time, same estimate as BUDGET.md | Largest error |\n|---|---|---|---|---|")
    for name, most in NAMES.items():
        counts, errors = [], []
        firmware.tick()  # and with it the watchdog has its feed
        for x in np.linspace(-most, most, 721):
            s, c, f = np.sin(np.radians(x)), np.cos(np.radians(x)), symbols[name] & ~1
            before = chip.instructions
            if name == "sine_table_whole":
                y = number(chip.call(f, round(100 * x) & 0xFFFFFFFF))
                s = np.sin(np.radians(round(100 * x) / 100))
            elif name == "sine_and_cosine":
                chip.call(f, bits(x), room)
                both = struct.unpack("<2f", chip.read(room, 8))
                y, s = (both[0], s) if abs(both[0] - s) > abs(both[1] - c) else (both[1], c)
            elif name == "angle_of":
                y, s = number(chip.call(f, bits(s), bits(c))), np.radians(x)
                s = s if abs(y - s) < 1 else -s  # -180 is 180
            elif name == "angle_of_sine":
                y, s = number(chip.call(f, bits(s))), np.radians(x)
            else:
                y = number(chip.call(f, bits(x)))
            counts.append(chip.instructions - before)
            errors.append(abs(y - s))
        middle = np.median(counts)
        print(f"| `{name}` | ±{most}° | {middle:.0f} ({max(counts)}) | {middle * CYCLES_PER_INSTRUCTION / 72:.1f} µs | {max(errors):.1e} |")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
