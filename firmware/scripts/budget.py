# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Sizes and instruction counts on an emulated Cortex-M3 (work plan T14). Writes docs/firmware/BUDGET.md.

Needs: ziglang, unicorn, pyelftools (requirements-tools.txt). Builds only into firmware/build/; no robot.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_SP, UC_CPU_ARM_CORTEX_M3

FW = Path(__file__).resolve().parents[1]
OUT = FW / "build" / "budget"
DOCS = FW.parent / "docs" / "firmware"

CORE = [f"core/{n}.c" for n in ("fw_tick", "supervisor", "sf_run", "proto_parser", "joystick", "crc", "settings", "commands",
                                "telemetry", "status_line", "storage", "update")]
STAND_INS = ["tests/stub/stub_attitude.c", "tests/stub/stub_control.c"]
DRIVERS = ["hal/stm32f1/i2c_soft.c", "hal/stm32f1/imu.c", "hal/stm32f1/eeprom.c"]
BOOT = ["boot/boot_main.c", "boot/bl_decide.c", "boot/bl_journal.c", "boot/bl_image.c", "boot/sha256.c", "boot/bl_verify.c",
        "boot/ed25519/monocypher.c", "boot/ed25519/monocypher-ed25519.c", "core/crc.c", "tests/budget/boot_stub.c"]

# Cycles an instruction takes on average at 72 MHz from flash with 2 wait states and the prefetch buffer: an assumption,
# deliberately high (a Cortex-M3 from zero-wait memory is near 1.3). Bench test B7 measures the real figure.
CYCLES_PER_INSTRUCTION = 2.0
CLOCK_HZ = 72_000_000
BOOT_LIMIT, IMAGE_LIMIT = 32 * 1024, 110 * 1024 - 512

RAM_BASE, STACK_TOP, RETURN = 0x20000000, 0x2000C000, 0x0FFF0000


def build(name: str, sources: list[str], unused_out: bool = True) -> Path:
    """Links for Cortex-M3. unused_out: drop what nothing calls, as a real build does (not for the bench)."""
    OUT.mkdir(parents=True, exist_ok=True)
    elf = OUT / name
    cmd = [sys.executable, "-m", "ziglang", "cc", "-target", "thumb-linux-musleabi", "-mcpu=cortex_m3", "-std=c11", "-Os", "-g",
           *(("-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections") if unused_out else ()), "-static", "-w",
           *[f"-I{d}" for d in ("core", "boot", "board", "hal", "tests")], *sources, "-lm",
           "-o", str(elf.relative_to(FW))]
    subprocess.run(cmd, cwd=FW, check=True)
    return elf


def sizes(elf: Path) -> dict:
    """Flash and RAM of the linked program: allocated sections."""
    flash = ram = 0
    with elf.open("rb") as f:
        for s in ELFFile(f).iter_sections():
            if not s["sh_flags"] & 2 or s.name.startswith((".tbss", ".tdata")):  # SHF_ALLOC
                continue
            if s["sh_type"] != "SHT_NOBITS":
                flash += s["sh_size"]
            if s["sh_flags"] & 1:  # SHF_WRITE
                ram += s["sh_size"]
    return {"flash": flash, "ram": ram}


class Machine:
    """A Cortex-M3 with the program loaded; calls a function and counts its instructions."""

    def __init__(self, elf: Path):
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        self.uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M3)
        with elf.open("rb") as f:
            image = ELFFile(f)
            segments = [(s["p_vaddr"], s.data(), s["p_memsz"]) for s in image.iter_segments() if s["p_type"] == "PT_LOAD"]
            self.symbols = {s.name: s["st_value"] for s in image.get_section_by_name(".symtab").iter_symbols() if s.name}
        pages = set()
        for address, data, size in segments:
            pages.update(range(address // 4096, (address + max(size, len(data))) // 4096 + 1))
        for page in sorted(pages):
            self.uc.mem_map(page * 4096, 4096)
        for address, data, _ in segments:
            self.uc.mem_write(address, data)
        self.uc.mem_map(RAM_BASE, STACK_TOP - RAM_BASE)
        self.uc.mem_map(RETURN, 4096)
        self.count = 0

    def call(self, name: str, counted: bool = False) -> int:
        self.uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 16)
        self.uc.reg_write(UC_ARM_REG_LR, RETURN | 1)
        hook = None
        if counted:
            self.count = 0

            def tally(*_):
                self.count += 1

            hook = self.uc.hook_add(UC_HOOK_CODE, tally)
            self.uc.ctl_flush_tb()  # code already translated would run without the hook
        self.uc.emu_start(self.symbols[name] | 1, RETURN)
        if hook is not None:
            self.uc.hook_del(hook)
            self.uc.ctl_flush_tb()
        return self.count

    def word(self, name: str) -> int:
        return int.from_bytes(self.uc.mem_read(self.symbols[name], 4), "little")


def measure() -> dict:
    bench = build("bench.elf", ["tests/budget/bench.c", *CORE, *STAND_INS, "boot/sha256.c", "boot/bl_verify.c",
                               "boot/ed25519/monocypher.c", "boot/ed25519/monocypher-ed25519.c"], unused_out=False)
    counts = {}
    for key, setup, function in (
        ("idle", "idle_setup", "idle_tick"),
        ("running", "running_setup", "running_tick"),
        ("worst", "worst_setup", "worst_tick"),
        ("filter", "filter_setup", "filter"),
        ("status", "status_setup", "status_line"),
        ("sha_kb", "sha_setup", "sha_1k"),
        ("verify", "verify_setup", "verify"),
    ):
        machine = Machine(bench)
        machine.call(setup)
        counts[key] = machine.call(function, counted=True)
        if key == "verify" and machine.word("verified") != 1:
            raise SystemExit("the signature did not verify on the emulated core: the counts mean nothing")

    firmware = build("firmware.elf", ["app/main.c", "hal/stub/hal_stub.c", *CORE, *STAND_INS, *DRIVERS])
    linked = Machine(firmware).symbols
    if not all(name in linked for name in ("app_tick", "fw_tick", "commands_handle", "telemetry_tick")):
        raise SystemExit("the linked firmware lost its tick: its size would mean nothing")
    boot = build("boot.elf", BOOT)
    return {"instructions": counts, "firmware": sizes(firmware), "boot": sizes(boot)}


def milliseconds(instructions: int) -> float:
    return instructions * CYCLES_PER_INSTRUCTION / CLOCK_HZ * 1000


def report(r: dict) -> str:
    n = r["instructions"]
    rows = [
        ("Tick, motors off", n["idle"]),
        ("Tick, motors on, one command frame", n["running"]),
        ("Tick, worst found (motors on, F2 frame, 32 received bytes of commands)", n["worst"]),
        ("— of which the stand-in attitude filter", n["filter"]),
        ("Status line (main loop, five a second)", n["status"]),
    ]
    lines = [
        "# Time and size budget",
        "",
        "Made by `python firmware/scripts/budget.py`; do not edit by hand. **Partial** (work plan T14): the attitude filter",
        "(T5) and the control law (T6) are stand-ins, and there is no hardware layer (T10) yet.",
        "",
        "## Time",
        "",
        "The firmware compiled for Cortex-M3 (`-Os`, soft float) and run on an emulated core, counting instructions. Time =",
        f"instructions × {CYCLES_PER_INSTRUCTION:g} cycles / 72 MHz. The factor is an assumption (flash wait states), chosen high;",
        "bench test B7 measures the real time.",
        "",
        "| Piece | Instructions | Estimate |",
        "|---|---|---|",
        *[f"| {name} | {count:,} | {milliseconds(count):.3f} ms |" for name, count in rows],
        "",
        f"The tick's budget is 2.0 ms of its 5 ms (05-timing). The worst tick above uses {milliseconds(n['worst']):.3f} ms,",
        f"which leaves about {2.0 - milliseconds(n['worst']):.1f} ms for the sensor read (0.5 ms bit-banged, less with the I2C",
        "peripheral), the real filter and the control law.",
        "",
        "Bootloader, at every start: SHA-256 of the image, "
        f"{n['sha_kb']:,} instructions a KB ({milliseconds(n['sha_kb']) * 64:.0f} ms for a 64 KB image at 72 MHz). One signature",
        f"check at the end of an update: {n['verify']:,} instructions ({milliseconds(n['verify']):.0f} ms).",
        "",
        "## Size",
        "",
        "Linked with empty hardware calls. The C library's start-up code is included, the hardware layer is not.",
        "",
        "| Program | Flash | RAM (static) | Limit (flash) |",
        "|---|---|---|---|",
        f"| Firmware | {r['firmware']['flash']:,} B | {r['firmware']['ram']:,} B | {IMAGE_LIMIT:,} B (one slot) |",
        f"| Bootloader, without the update protocol (T8) | {r['boot']['flash']:,} B | {r['boot']['ram']:,} B | {BOOT_LIMIT:,} B |",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    result = measure()
    (DOCS / "figures").mkdir(parents=True, exist_ok=True)
    (DOCS / "figures" / "budget.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    (DOCS / "BUDGET.md").write_text(report(result), encoding="utf-8", newline="\n")
    print(json.dumps(result))
    over = result["boot"]["flash"] > BOOT_LIMIT or result["firmware"]["flash"] > IMAGE_LIMIT
    return 1 if over or milliseconds(result["instructions"]["worst"]) > 2.0 else 0


if __name__ == "__main__":
    sys.exit(main())
