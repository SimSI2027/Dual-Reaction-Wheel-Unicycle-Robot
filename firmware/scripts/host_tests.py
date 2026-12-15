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

CORE = ["core/crc.c", "core/sf_run.c", "core/supervisor.c", "core/proto_parser.c", "core/joystick.c"]
BOOT = ["boot/sha256.c", "boot/bl_image.c", "boot/bl_journal.c", "boot/bl_decide.c"]
INCLUDES = ["core", "boot", "board", "tests/host"]

# name -> sources (the firmware's own files, unchanged: AT-1)
TESTS = {
    "crc": ["tests/host/test_crc.c", "core/crc.c"],
    "sf_run": ["tests/host/test_sf_run.c", "core/sf_run.c"],
    "supervisor": ["tests/host/test_supervisor.c", "core/sf_run.c", "core/supervisor.c", "core/joystick.c"],
    "parser": ["tests/host/test_parser.c", "core/crc.c", "core/proto_parser.c"],
    "boot": ["tests/host/test_boot.c", "core/crc.c", *BOOT],
}
REPLAY = ["tests/replay/replay_cli.c", "core/sf_run.c"]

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


def build(cc: list[str], name: str, sources: list[str], sanitize: bool) -> Path:
    BUILD.mkdir(parents=True, exist_ok=True)
    exe = BUILD / (name + (".exe" if os.name == "nt" else ""))
    cmd = [*cc, "-std=c11", "-O1", "-g", "-Wall", "-Wextra", "-Werror", "-Wshadow"]
    if "clang" in subprocess.run([*cc, "--version"], capture_output=True, text=True).stdout:
        cmd.append("-Wconversion")  # clang's is the useful one; gcc's flags every narrowing compound assignment
    if sanitize:
        cmd += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
    cmd += [f"-I{inc}" for inc in INCLUDES]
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
