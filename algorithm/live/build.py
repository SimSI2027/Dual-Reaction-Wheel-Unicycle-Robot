# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Builds the live bench: the firmware's C code and the simulated robot (live.c) in one library. Windows or Linux; the compiler is the one the
firmware's own tests use (firmware/scripts/host_tests.py). Nothing here talks to a robot.

    python algorithm/live/build.py                          # -> firmware/build/live/live.dll (or .so)
    FW_MODEL_DEFINES=NAME=value python ... --name study     # the firmware with other numbers, for a study: every number of the law that stands under #ifndef
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / "firmware"
sys.path.insert(0, str(FW / "scripts"))
import host_tests  # noqa: E402

NAMES = ("w2", "c", "rr", "rr_reach", "kv", "tau", "ta", "fc", "fs", "u0", "kq", "coast", "deg_per_count", "w2r", "kr", "kz", "kp", "dz", "zmax", "lr", "camber", "lagf",
         "rise_a", "rise_b", "play", "share")      # live.c, robot_t; then the eight numbers of each reaction wheel's motor


def library(name: str = "live") -> Path:
    return FW / "build" / name / ("live.dll" if os.name == "nt" else "live.so")


def build(name: str = "live", *defines: str, core: str = "core") -> Path:
    """core: the folder of the firmware's core, as seen from firmware/ (same.py builds an earlier version's beside today's door to the simulation)."""
    folder = FW / "build" / name
    folder.mkdir(parents=True, exist_ok=True)
    at = f"build/{name}"
    cc = host_tests.find_compiler()
    flags = [*host_tests.base_command(cc), "-O2", *(f"-D{d}" for d in [*defines, *os.environ.get("FW_MODEL_DEFINES", "").split(",")] if d)]
    flags = [f"-I{core}" if f == "-Icore" else f for f in flags]
    if os.name != "nt":
        flags.append("-fPIC")
    objects = []
    for source, function in (("core/attitude.c", "attitude_update"), ("core/sf_run.c", "sf_run_step")):   # shim.c wraps these two
        objects.append(f"{at}/{Path(source).stem}.o")
        subprocess.run([*flags, f"-D{function}={function}_real", "-c", core + source[4:], "-o", objects[-1]], cwd=FW, check=True)
    objects.append(f"{at}/live.o")
    loose = [f for f in flags if f not in ("-Wconversion", "-Werror")]
    subprocess.run([*loose, "-c", "../algorithm/live/live.c", "-o", objects[-1]], cwd=FW, check=True)
    control = sorted(p.relative_to(FW).as_posix() for p in (FW / core).glob("control*.c"))
    sources = ["tests/model/shim.c", "tests/model/plant_port.c", f"{core}/fw_tick.c", *(core + c[4:] for c in host_tests.CORE if c != "core/sf_run.c"), *control, *objects]
    subprocess.run([*flags, "-shared", *sources, "-o", f"{at}/{library(name).name}", "-lm"], cwd=FW, check=True)
    return library(name)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--name", default="live")
    print(build(ap.parse_args().name).relative_to(ROOT).as_posix())
