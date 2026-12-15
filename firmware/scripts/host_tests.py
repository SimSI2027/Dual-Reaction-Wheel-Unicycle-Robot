# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Build and run the firmware's host tests (H) and the replay test R1 on this PC. Nothing here touches a robot.

    python firmware/scripts/host_tests.py            # all tests
    python firmware/scripts/host_tests.py --sanitize # with the address and undefined-behaviour sanitizers (gcc or clang)
    python firmware/scripts/host_tests.py --only parser

The compiler is $CC, else gcc, clang or cc, else `python -m ziglang cc` (pip install ziglang).
Output goes to firmware/build/ (ignored by git).
"""
from __future__ import annotations

import argparse
import csv
import gzip
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

FW = Path(__file__).resolve().parent.parent
ROOT = FW.parent
BUILD = FW / "build" / "host"
PACK = ROOT / "docs" / "research" / "data-pack"

CORE = ["core/crc.c", "core/sf_run.c", "core/supervisor.c", "core/proto_parser.c", "core/joystick.c", "core/settings.c", "core/commands.c"]
BOOT = ["boot/sha256.c", "boot/bl_image.c", "boot/bl_journal.c", "boot/bl_decide.c"]
INCLUDES = ["core", "boot", "board", "hal", "tests/host"]

# name -> sources (the firmware's own files, unchanged: AT-1)
TESTS = {
    "crc": ["tests/host/test_crc.c", "core/crc.c"],
    "sf_run": ["tests/host/test_sf_run.c", "core/sf_run.c"],
    "supervisor": ["tests/host/test_supervisor.c", "core/sf_run.c", "core/supervisor.c", "core/joystick.c"],
    "parser": ["tests/host/test_parser.c", "core/crc.c", "core/proto_parser.c"],
    "boot": ["tests/host/test_boot.c", "core/crc.c", *BOOT],
    "board": ["tests/host/test_board.c"],
    "settings": ["tests/host/test_settings.c", "core/settings.c"],
    "commands": ["tests/host/test_commands.c", "core/commands.c", "core/settings.c", "core/proto_parser.c", "core/crc.c",
                 "core/supervisor.c", "core/sf_run.c", "core/joystick.c"],
}
REPLAY = ["tests/replay/replay_cli.c", "core/sf_run.c"]
# Skeleton files: their modules are not written yet, so they are type-checked only, not linked.
SKELETON = ["core/fw_tick.c", "app/main.c", "boot/boot_main.c"]

# R1, 08-acceptance: run -> (reason, seconds); every other run must not trip. Tolerance 0.02 s.
R1_EXPECTED = {
    "2026-12-13-u9b-00": (1, 0.345),
    "2026-12-13-u10-4-00": (3, 14.60),
    "2026-12-14-s4-00": (11, 0.21),
    "2026-12-14-s4-01": (11, 0.48),
    "2026-12-14-s4-07": (11, 0.20),
}
R1_TOLERANCE = 0.02
TICK = 0.005


def find_compiler() -> list[str]:
    if os.environ.get("CC"):
        return shlex.split(os.environ["CC"])
    for name in ("gcc", "clang", "cc"):
        if shutil.which(name):
            return [name]
    try:
        import ziglang  # noqa: F401
    except ImportError:
        sys.exit("No C compiler found. Set CC, install gcc or clang, or: python -m pip install ziglang")
    return [sys.executable, "-m", "ziglang", "cc"]


def base_command(cc: list[str]) -> list[str]:
    cmd = [*cc, "-std=c11", "-O1", "-g", "-Wall", "-Wextra", "-Werror", "-Wshadow"]
    if "clang" in subprocess.run([*cc, "--version"], capture_output=True, text=True).stdout:
        cmd.append("-Wconversion")  # clang's is the useful one; gcc's flags every narrowing compound assignment
    return cmd + [f"-I{inc}" for inc in INCLUDES]


def source_rules() -> int:
    """Rules that are properties of the source text. Returns the number broken."""
    broken = 0
    for path in sorted(FW.rglob("*.[ch]")):
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(FW).as_posix()
        if "SPDX-License-Identifier: MIT" not in text.splitlines()[1]:
            broken += 1
            print(f"  FAIL {rel}: no SPDX line (CLEANROOM, how to work, 4)")
        # BL-2, SF-19: the bootloader holds no code that can switch a motor on.
        if rel.startswith("boot/") and any(w in text for w in ('"hal.h"', '"supervisor.h"', "hal_write_motors", "sup_gate_outputs")):
            broken += 1
            print(f"  FAIL {rel}: the bootloader must not reach the motor path (BL-2, SF-19)")
        # SF-16, HW-10: outside the bootloader nothing can erase or program the MCU's flash or option bytes.
        if not rel.startswith(("boot/", "tests/")) and any(w in text for w in ("erase_page", "program16", "FLASH_CR", "FLASH->", "OPTKEY")):
            broken += 1
            print(f"  FAIL {rel}: flash writing outside the bootloader (SF-16, HW-10)")
        # SF-11: one function drives the motor pins, and only the tick calls it.
        if "hal_write_motors(" in text and rel not in ("hal/hal.h", "app/main.c") and not rel.startswith("hal/"):
            broken += 1
            print(f"  FAIL {rel}: motor outputs are written by the tick only (SF-11)")
    print(f"{'FAIL' if broken else 'ok  '} source rules: SPDX line, no motor path in the bootloader, no flash writing in the firmware")
    return broken


def type_check(cc: list[str]) -> int:
    broken = 0
    BUILD.mkdir(parents=True, exist_ok=True)
    for src in SKELETON:
        obj = (BUILD / (Path(src).stem + ".o")).relative_to(FW)
        if subprocess.run([*base_command(cc), "-c", src, "-o", str(obj)], cwd=FW).returncode != 0:
            broken += 1
    print(f"{'FAIL' if broken else 'ok  '} skeleton type-checks: {', '.join(SKELETON)}")
    return broken


def robot_build_refused(cc: list[str]) -> int:
    """A robot build must not compile while a board value is open (ARCHITECTURE 8)."""
    BUILD.mkdir(parents=True, exist_ok=True)
    obj = (BUILD / "robot_guard.o").relative_to(FW)
    result = subprocess.run([*base_command(cc), "-DFW_ROBOT_BUILD", "-c", "tests/host/test_board.c", "-o", str(obj)],
                            cwd=FW, capture_output=True, text=True)
    refused = result.returncode != 0 and "open points" in result.stderr
    print(f"{'ok  ' if refused else 'FAIL'} a robot build does not compile while a board value is open")
    return 0 if refused else 1


def build(cc: list[str], name: str, sources: list[str], sanitize: bool) -> Path:
    BUILD.mkdir(parents=True, exist_ok=True)
    exe = BUILD / (name + (".exe" if os.name == "nt" else ""))
    cmd = base_command(cc)
    if sanitize:
        cmd += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
    cmd += [*sources, "-o", str(exe.relative_to(FW)), "-lm"]  # relative paths: no local folder names in any output
    if subprocess.run(cmd, cwd=FW).returncode != 0:
        sys.exit(f"build of {name} failed")
    return exe


def run_rows(run_id: str) -> list[str]:
    """The rows of one run from the first tick with a motor command to the first tick after the last one."""
    with gzip.open(PACK / "runs" / f"{run_id}.csv.gz", "rt", encoding="utf-8") as f:
        rows = list(csv.reader(f))[1:]
    on = [i for i, r in enumerate(rows) if any(float(x) != 0 for x in r[10:13])]
    return [" ".join(r[1:3] + r[4:13]) for r in rows[on[0]: on[-1] + 2]]


def replay(exe: Path) -> int:
    with open(PACK / "runs" / "index.csv", encoding="utf-8") as f:
        runs = [row["run"] for row in csv.DictReader(f)]
    failures = 0
    print(f"R1: {len(runs)} runs through the running rules")
    for run_id in runs:
        out = subprocess.run([str(exe)], input="\n".join(run_rows(run_id)) + "\n", capture_output=True, text=True,
                             check=True).stdout.split()
        reason, tick = int(out[0]), int(out[1])
        want = R1_EXPECTED.get(run_id)
        if want is None:
            ok = reason == 0
            text = "no trip" if ok else f"UNEXPECTED trip, reason {reason} at {tick * TICK:.3f} s"
        else:
            ok = reason == want[0] and abs(tick * TICK - want[1]) <= R1_TOLERANCE + 1e-9
            text = f"reason {reason} at {tick * TICK:.3f} s (expected {want[0]} at {want[1]:.3f} s)"
        failures += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {run_id}: {text}")
    return failures


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sanitize", action="store_true")
    ap.add_argument("--only", help="one test name, or 'replay'")
    args = ap.parse_args()
    cc = find_compiler()
    print("compiler:", " ".join(Path(c).name if os.sep in c else c for c in cc), "(sanitizers on)" if args.sanitize else "")
    failures = 0
    if not args.only:
        failures += source_rules() + type_check(cc) + robot_build_refused(cc)
    for name, sources in TESTS.items():
        if args.only and args.only != name:
            continue
        exe = build(cc, "test_" + name, sources, args.sanitize)
        result = subprocess.run([str(exe)], capture_output=True, text=True)
        print(result.stdout.rstrip())
        if result.returncode != 0:
            failures += 1
            print(result.stderr.rstrip())
            print(f"FAIL test_{name} (exit {result.returncode})")
    if not args.only or args.only == "replay":
        failures += replay(build(cc, "replay_cli", REPLAY, args.sanitize))
    print("ALL PASSED" if failures == 0 else f"{failures} FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
