# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The firmware core as a shared library on the PC, called tick by tick (AT-2). Nothing here touches a robot.

The control law (core/control*.c) and the attitude filter (core/attitude.c) are linked when they exist, the stand-ins
of tests/stub/ until then: HAS_CONTROL and HAS_ATTITUDE say which.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path

FW = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW / "scripts"))
import host_tests  # noqa: E402  the compiler search, the source lists and the warning flags

BUILD = FW / "build" / "model"
CONTROL = sorted(p.relative_to(FW).as_posix() for p in (FW / "core").glob("control*.c"))
HAS_CONTROL = bool(CONTROL)
HAS_ATTITUDE = (FW / "core" / "attitude.c").exists()


def build() -> Path:
    BUILD.mkdir(parents=True, exist_ok=True)
    cc = host_tests.find_compiler()
    flags = host_tests.base_command(cc)
    if os.name != "nt":
        flags.append("-fPIC")
    attitude = "core/attitude.c" if HAS_ATTITUDE else "tests/stub/stub_attitude.c"
    obj = "build/model/attitude.o"
    subprocess.run([*flags, "-Dattitude_update=attitude_update_real", "-c", attitude, "-o", obj], cwd=FW, check=True)
    library = BUILD / ("fwsim.dll" if os.name == "nt" else "fwsim.so")
    control = CONTROL or ["tests/stub/stub_control.c"]
    sources = ["tests/model/shim.c", "core/fw_tick.c", *host_tests.CORE, *control, obj]
    subprocess.run([*flags, "-shared", *sources, "-o", str(library.relative_to(FW)), "-lm"], cwd=FW, check=True)
    return library


class Firmware:
    def __init__(self, library: Path):
        self.lib = ctypes.CDLL(str(library))
        self.lib.sim_zero_roll_cd.restype = ctypes.c_int32
        self.lib.sim_control_calibrate.restype = ctypes.c_bool
        self.lib.sim_control_calibrating.restype = ctypes.c_bool
        self._in = (ctypes.c_int32 * 14)()
        self._out = (ctypes.c_int32 * 11)()
        self._usb = (ctypes.c_uint8 * 64)()

    def power_on(self) -> None:
        self.lib.sim_power_on()

    def stub(self, fly_a: int, fly_b: int, drive: int) -> None:
        """Fixed commands of the control stand-in; with a control law there is nothing to set."""
        if not HAS_CONTROL:
            for name, value in (("stub_fly_a", fly_a), ("stub_fly_b", fly_b), ("stub_drive", drive)):
                ctypes.c_int32.in_dll(self.lib, name).value = value

    def jump(self, roll_deg: float) -> None:
        self.lib.sim_jump(ctypes.c_int32(round(roll_deg * 100)))

    def tick(self, inputs: list[int], rx: bytes) -> tuple[list[int], bytes]:
        self._in[:] = inputs
        self.lib.sim_tick(self._in, rx, len(rx), self._out, self._usb)
        return list(self._out), bytes(self._usb[: self._out[4]])

    def control_reset(self) -> None:
        self.lib.sim_control_reset()

    def control_step(self, inputs: list[int], rates: list[float]) -> list[int]:
        out = (ctypes.c_int32 * 5)()
        self.lib.sim_control_step((ctypes.c_int32 * 7)(*inputs), (ctypes.c_float * 3)(*rates), out)
        return list(out)
