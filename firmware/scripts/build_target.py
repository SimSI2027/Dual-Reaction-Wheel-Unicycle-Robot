# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Builds the firmware (for slot A and for slot B) and the bootloader for the STM32F103RC.

    python firmware/scripts/build_target.py            # with INVENTED board values: for the emulator and for sizes only
    python firmware/scripts/build_target.py --robot    # refuses while board_config.h has open points

Output: firmware/build/target/ (never committed, never published). Nothing here connects to or writes to a robot.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from elftools.elf.elffile import ELFFile

FW = Path(__file__).resolve().parents[1]
OUT = FW / "build" / "target"

CORE = [f"core/{n}.c" for n in ("fw_tick", "supervisor", "sf_run", "proto_parser", "joystick", "crc", "settings", "commands", "telemetry",
                                "status_line", "storage", "update", "attitude", "control", "control_turn", "control_zero")]
CHIP = ["hal/stm32f1/startup.c", "hal/stm32f1/chip.c", "hal/stm32f1/serial.c"]
FIRMWARE = ["app/main.c", "app/vectors.c", *CORE, *CHIP, "hal/stm32f1/hal_f103.c", "hal/stm32f1/wiring.c", "hal/stm32f1/i2c_soft.c", "hal/stm32f1/imu.c",
            "hal/stm32f1/eeprom.c"]
BOOT = ["boot/boot_main.c", "boot/boot_update.c", "boot/vectors.c", "boot/boot_hal_f103.c", "boot/boot_flash.c", "boot/bl_proto.c",
        "boot/bl_decide.c", "boot/bl_journal.c", "boot/bl_image.c", "boot/sha256.c", "boot/bl_verify.c", "boot/ed25519/monocypher.c",
        "boot/ed25519/monocypher-ed25519.c", "core/crc.c", *CHIP]

HEADER = 512
SLOT_SIZE = 0x1B800
PLACES = {"firmware_a": (0x08009000 + HEADER, SLOT_SIZE - HEADER), "firmware_b": (0x08024800 + HEADER, SLOT_SIZE - HEADER),
          "bootloader": (0x08000000, 0x8000)}
FLAGS = ["-target", "thumb-freestanding-eabi", "-mcpu=cortex_m3", "-std=c11", "-Os", "-g", "-ffreestanding", "-fno-builtin-printf",
         "-ffp-contract=off", "-ffunction-sections", "-fdata-sections", "-fno-stack-protector", "-fno-sanitize=all", "-fno-unwind-tables",
         "-fno-asynchronous-unwind-tables", "-Wall", "-Wextra", "-Wno-unused-command-line-argument"]


def link(name: str, robot: bool = False, defines: tuple[str, ...] = (), out: Path = OUT) -> Path:
    """No C library: only the compiler's own helpers (memory, soft float)."""
    out.mkdir(parents=True, exist_ok=True)
    base, size = PLACES[name]
    elf = out / f"{name}.elf"
    script = out / f"{name}.ld"
    script.write_text(f"link_flash_base = {base:#x};\nlink_flash_size = {size:#x};\n" + (FW / "link" / "stm32f103rc.ld").read_text(encoding="utf-8"),
                      encoding="utf-8", newline="\n")
    sources = BOOT if name == "bootloader" else FIRMWARE
    cmd = [sys.executable, "-m", "ziglang", "cc", *FLAGS, "-DFW_ROBOT_BUILD" if robot else "-DFW_INVENTED_BOARD", *defines,
           *[f"-I{d}" for d in ("core", "boot", "board", "hal", "hal/stm32f1/include", "tests")], *sources, "-static", "-nostartfiles", "-Wl,-e,start_up", "-Wl,--gc-sections",
           "-T", str(script.relative_to(FW)), "-o", str(elf.relative_to(FW))]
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


def main(argv: list[str]) -> int:
    for name, (_, size) in PLACES.items():
        elf = link(name, robot="--robot" in argv)
        data = image(elf)
        elf.with_suffix(".bin").write_bytes(data)
        print(f"{name}: {len(data)} bytes of {size}, {ram(elf)} bytes of RAM and the stack")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
