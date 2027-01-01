# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Builds the firmware (for its one slot, 220 kB since 3.9.0), the bootloader and the two bench programs for the STM32F103RC.

    python firmware/scripts/build_target.py            # with INVENTED board values: for the emulator and for sizes only
    python firmware/scripts/build_target.py --robot    # refuses while board_config.h has open points
    python firmware/scripts/build_target.py --bench    # only the bench programs: the only ones that may have open points (BENCH-GUIDE.md)

    python firmware/scripts/build_target.py --bench --out build/bench-day-2   # into another folder: on a bench day nothing is written under firmware/

Output: firmware/build/target/, or the folder named (never committed, never published). Nothing here connects to or writes to a robot.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from elftools.elf.elffile import ELFFile

FW = Path(__file__).resolve().parents[1]
OUT = FW / "build" / "target"

CORE = [f"core/{n}.c" for n in ("fw_tick", "sample", "supervisor", "sf_run", "proto_parser", "joystick", "crc", "settings", "commands", "telemetry", "fast_data", "blackbox",
                                "status_line", "storage", "update", "attitude", "control", "control_turn", "control_zero", "control_lab", "control_alg")]
CHIP = ["hal/stm32f1/startup.c", "hal/stm32f1/chip.c", "hal/stm32f1/serial.c", "hal/stm32f1/soft_float.c"]
FIRMWARE = ["app/main.c", "app/vectors.c", *CORE, *CHIP, "hal/stm32f1/mem.c", "hal/stm32f1/hal_f103.c", "hal/stm32f1/wiring.c", "hal/stm32f1/ticker.c", "hal/stm32f1/i2c_soft.c", "hal/stm32f1/imu.c",
            "hal/stm32f1/eeprom.c"]
BOOT = ["boot/boot_main.c", "boot/boot_update.c", "boot/vectors.c", "boot/boot_hal_f103.c", "boot/boot_flash.c", "boot/bl_proto.c",
        "boot/bl_decide.c", "boot/bl_journal.c", "boot/bl_image.c", "boot/sha256.c", "boot/bl_verify.c", "boot/ed25519/monocypher.c",
        "boot/ed25519/monocypher-ed25519.c", "core/crc.c", *CHIP]

# REVIEW-S6 G1. Alone in the chip, from its first byte on, without the bootloader. "look" has no motor code in it.
BENCH = ["bench/main.c", "bench/vectors.c", "bench/bench.c", "bench/bench_delay.c", *CHIP, "hal/stm32f1/wiring.c", "hal/stm32f1/ticker.c",
         "hal/stm32f1/i2c_soft.c", "hal/stm32f1/imu.c"]
SOURCES = {"firmware_a": FIRMWARE, "bootloader": BOOT, "bench_look": BENCH, "bench_push": [*BENCH, "bench/bench_motor.c"]}
BENCHES = ("bench_look", "bench_push")

HEADER = 512
# 3.9.0 (F30): ONE slot over what were two of 0x1B800 (boot/bl_layout.h says what is lost). "firmware_a" keeps its name: the robot's program always lay there.
SLOT_SIZE = 0x37000
PLACES = {"firmware_a": (0x08009000 + HEADER, SLOT_SIZE - HEADER),
          "bootloader": (0x08000000, 0x8000), "bench_look": (0x08000000, 0x8000), "bench_push": (0x08000000, 0x8000)}
# 3.5.0 (F26): the firmware's parts that are not named in QUICK are built with -fno-inline-functions, each by itself. The compiler copied functions that are not
# marked `inline` into their callers, and the firmware was larger for it than its slot (114,460 bytes with set 6, where a slot holds 112,128); the small helpers that
# are marked `static inline` are still inlined. QUICK is what a balancing tick spends its time in: built as before, since budget.py found the longest tick 0.5 ms
# longer with everything built small. The bootloader and the bench programs are built as they were: their sums stay.
SMALL = ["-fno-inline-functions"]
# 3.6.0 (F27): attitude.c is built small too: with set 7 the firmware was 92 bytes larger than its slot, and built small this file is 232 bytes shorter (budget.py has the tick).
# 3.7.0 (F28): two switches for trials only (what BUDGET.md says was tried): FW_BUILD_QUICK names the files built for speed, FW_BUILD_TRY gives one of them flags of its own.
# Unset, as in every build that is flown or summed, nothing changes.
# 3.8.0 (F29): control.c is built small too. With the fence, the dials and the first of set 9 the firmware had 96 bytes left of its slot; built small this file is
# 3,228 bytes shorter, and the longest tick 0.08 ms longer (budget.py: 2.89 ms under set 9 in the tick in which an arc is ordered at speed, 2.40 ms standing).
# 3.9.0 (F30): with one slot of 220 KB there is room, and everything a balancing tick runs through is built for speed again: the files of TICK with the compiler's
# own inlining, the four largest of them with -O2 as well. Measured by budget.py under set 9, the tick in which an arc is ordered at speed: 2.81 ms as 3.8.0 was
# built (111,884 bytes), 2.74 with the inlining (119,504), 2.70 with -O2 for the four (134,468); -O2 or -O3 for every file: 2.71 (153,444), so no more of it.
# The sums are the same either way (-ffp-contract=off, and the arithmetic is soft_float.c's): algorithm/live/same.py holds set 9 against 3.8.0 tick for tick.
TICK = ("core/control.c", "core/control_turn.c", "core/control_alg.c", "core/attitude.c", "hal/stm32f1/soft_float.c", "core/control_lab.c", "core/control_zero.c",
        "core/sf_run.c", "core/fw_tick.c", "core/sample.c", "core/supervisor.c")
QUICK = tuple(os.environ["FW_BUILD_QUICK"].split(",")) if os.environ.get("FW_BUILD_QUICK") else TICK
FASTER: dict = json.loads(os.environ.get("FW_BUILD_TRY", "{}")) or {n: ["-O2"] for n in ("core/control.c", "core/control_turn.c", "core/control_alg.c", "core/attitude.c")}
FLAGS = ["-target", "thumb-freestanding-eabi", "-mcpu=cortex_m3", "-std=c11", "-Os", "-g", "-ffreestanding", "-fno-builtin-printf",
         "-ffp-contract=off", "-ffunction-sections", "-fdata-sections", "-fno-stack-protector", "-fno-sanitize=all", "-fno-unwind-tables",
         "-fno-asynchronous-unwind-tables", "-Wall", "-Wextra", "-Wno-unused-command-line-argument"]


def link(name: str, robot: bool = False, defines: tuple[str, ...] = (), out: Path = OUT, board_at: str = "board") -> Path:
    """No C library: only the compiler's own helpers (memory, soft float). board_at: the folder with board_config.h, seen from firmware/."""
    out.mkdir(parents=True, exist_ok=True)
    base, size = PLACES[name]
    elf = out / f"{name}.elf"
    script = out / f"{name}.ld"
    script.write_text(f"link_flash_base = {base:#x};\nlink_flash_size = {size:#x};\n" + (FW / "link" / "stm32f103rc.ld").read_text(encoding="utf-8"),
                      encoding="utf-8", newline="\n")
    if name in BENCHES:  # they use none of the measured values, so their sums stay when one is entered; never with invented ones: these two do go onto the robot
        board = ["-DFW_BENCH", *(["-DBENCH_MOTORS"] if name == "bench_push" else [])]
    else:
        board = ["-DFW_ROBOT_BUILD" if robot else "-DFW_INVENTED_BOARD"]
    common = [sys.executable, "-m", "ziglang", "cc", *FLAGS, *board, *defines, *[f"-I{d}" for d in ("core", "boot", board_at, "hal", "bench", "hal/stm32f1/include", "tests")]]
    sources = list(SOURCES[name])
    if name.startswith("firmware"):
        small = [n for n in sources if n not in QUICK]
        made = [os.path.relpath(out / "small" / name / (n.replace("/", "_")[:-2] + ".o"), FW) for n in small]
        (out / "small" / name).mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            for done in pool.map(lambda pair: subprocess.run([*common, *SMALL, "-c", pair[0], "-o", pair[1]], cwd=FW), zip(small, made)):
                done.check_returncode()
        quick = [os.path.relpath(out / "small" / name / ("quick_" + n.replace("/", "_")[:-2] + ".o"), FW) for n in sources if n in QUICK]
        for n, o in zip([n for n in sources if n in QUICK], quick):   # each by itself too, so that one of them can be given flags of its own (FASTER)
            subprocess.run([*common, *FASTER.get(n, []), "-c", n, "-o", o], cwd=FW, check=True)
        sources = [*quick, *made]
    cmd = [*common, *sources, "-static", "-nostartfiles", "-Wl,-e,start_up", "-Wl,--gc-sections", "-T", os.path.relpath(script, FW), "-o", os.path.relpath(elf, FW)]
    subprocess.run(cmd, cwd=FW, check=True)
    return elf


def image(elf: Path) -> bytes:
    """The bytes as they lie in flash."""
    with elf.open("rb") as f:
        segments = [(s["p_paddr"], s.data()) for s in ELFFile(f).iter_segments() if s["p_type"] == "PT_LOAD" and s["p_filesz"]]
    base = PLACES[elf.stem][0]
    segments = [(a, d) for a, d in segments if a >= base]  # a segment below it holds only the ELF file's own headers
    out = bytearray(b"\xff" * (max(a + len(d) for a, d in segments) - base))
    for address, data in segments:
        out[address - base:address - base + len(data)] = data
    return bytes(out + b"\xff" * (-len(out) % 4))


def symbols(elf: Path) -> dict[str, int]:
    with elf.open("rb") as f:
        return {s.name: s["st_value"] for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols() if s.name}


def ram(elf: Path) -> int:
    s = symbols(elf)
    return s["link_bss_end"] - 0x20000000


def foreign_parts(elf: Path) -> list[str]:
    """What must not be in a bench program: anything that balances, starts, saves or writes flash; in "look" anything that moves."""
    never = re.compile(r"^(fw_|sup_|sf_run|control_|attitude_|cmd_|pp_|settings_|storage_|hal_write_motors|eeprom_(read|write|busy)|flash_|boot_|bl_)")
    return sorted(n for n in symbols(elf) if never.match(n) or (elf.stem == "bench_look" and n.startswith("bench_motor")))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--robot", action="store_true", help="with the measured board values; refused while one is open")
    parser.add_argument("--bench", action="store_true", help="only the two bench programs")
    parser.add_argument("--out", type=Path, default=OUT, help="another folder for the output, on the same drive")
    args = parser.parse_args(argv)
    for name, (_, size) in PLACES.items():
        if args.bench and name not in BENCHES:
            continue
        elf = link(name, robot=args.robot, out=args.out.resolve())
        if name in BENCHES and (found := foreign_parts(elf)):
            sys.exit(f"{name} holds parts it must not have: {found}")
        data = image(elf)
        elf.with_suffix(".bin").write_bytes(data)
        print(f"{name}: {len(data)} bytes of {size}, {ram(elf)} bytes of RAM and the stack"
              + (f", SHA-256 {hashlib.sha256(data).hexdigest()}" if name in BENCHES else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
