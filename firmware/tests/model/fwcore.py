# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The firmware core as a shared library on the PC, called tick by tick (AT-2). Nothing here touches a robot.

The control law (core/control*.c) is linked when it exists, the stand-in of tests/stub/ until then (HAS_CONTROL).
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

BUILD = FW / "build" / os.environ.get("FW_MODEL_BUILD", "model")  # another folder: two programs can run side by side
CONTROL = sorted(p.relative_to(FW).as_posix() for p in (FW / "core").glob("control*.c"))
HAS_CONTROL = bool(CONTROL)


def build(folder: Path = BUILD, *defines: str) -> Path:
    """folder: somewhere else on the same drive, also outside firmware/ (fill_and_build.py). defines: more -D flags."""
    folder.mkdir(parents=True, exist_ok=True)
    at = Path(os.path.relpath(folder, FW)).as_posix()
    cc = host_tests.find_compiler()
    flags = [*host_tests.base_command(cc), *defines, *(f"-D{d}" for d in os.environ.get("FW_MODEL_DEFINES", "").split(",") if d)]   # a study's numbers, for any script
    if os.name != "nt":
        flags.append("-fPIC")
    objects = []
    for source, function in (("core/attitude.c", "attitude_update"), ("core/sf_run.c", "sf_run_step")):  # wrapped by shim.c
        objects.append(f"{at}/{Path(source).stem}.o")
        subprocess.run([*flags, f"-D{function}={function}_real", "-c", source, "-o", objects[-1]], cwd=FW, check=True)
    library = folder / ("fwsim.dll" if os.name == "nt" else "fwsim.so")
    control = CONTROL or ["tests/stub/stub_control.c"]
    sources = ["tests/model/shim.c", "tests/model/plant_port.c", "core/fw_tick.c", *(c for c in host_tests.CORE if c != "core/sf_run.c"), *control, *objects]
    subprocess.run([*flags, "-shared", *sources, "-o", f"{at}/{library.name}", "-lm"], cwd=FW, check=True)
    return library


class Firmware:
    def __init__(self, library: Path):
        self.lib = ctypes.CDLL(str(library))
        self.lib.sim_zero_roll_cd.restype = ctypes.c_int32
        self.lib.sim_control_calibrate.restype = ctypes.c_bool
        self.lib.sim_control_calibrating.restype = ctypes.c_bool
        self._in = (ctypes.c_int32 * 15)()
        self._out = (ctypes.c_int32 * 11)()
        self._usb = (ctypes.c_uint8 * 64)()
        self._fast = (ctypes.c_uint8 * 156)()
        self._told = (ctypes.c_int32 * 14)()
        cone = os.environ.get("MODEL_CONE", "")              # F20: "23": a leaning wheel rolls round by itself, so many deg/s a count a tick at a sine of 1 (plant_port.c)
        if cone and hasattr(self.lib, "plant_tyre_cone"):
            self.lib.plant_tyre_cone(ctypes.c_double(float(cone)))
        fade = os.environ.get("MODEL_FLY_FADE", "")          # F16: "80,0.85": reaction wheel motors that give 0.85 of the fitted push from 100 units on (plant_port.c)
        if fade and hasattr(self.lib, "plant_fly_fade"):
            self.lib.plant_fly_fade(ctypes.c_double(float(fade.split(",")[0])), ctypes.c_double(float(fade.split(",")[1])))

    def power_on(self) -> None:
        self.lib.sim_power_on()
        # 3.4.0 (F25): set 5 is the hold's set after switch-on. A test that was written for another set says so with FW_FIRST_HOLD (acceptance.py: the M tests
        # are of set 1 on the model before F23, which is no judge of the algorithm); every other flight begins as the robot does.
        if os.environ.get("FW_FIRST_HOLD"):
            assert self.lib.control_hold_choose(int(os.environ["FW_FIRST_HOLD"]))

    def stub(self, fly_a: int, fly_b: int, drive: int) -> None:
        """Fixed commands of the control stand-in; with a control law there is nothing to set."""
        if not HAS_CONTROL:
            for name, value in (("stub_fly_a", fly_a), ("stub_fly_b", fly_b), ("stub_drive", drive)):
                ctypes.c_int32.in_dll(self.lib, name).value = value

    def jump(self, roll_deg: float) -> None:
        self.lib.sim_jump(ctypes.c_int32(round(roll_deg * 100)))

    def tick(self, inputs: list[int], rx: bytes, temperature: int = 0) -> tuple[list[int], bytes]:
        """temperature: the angle sensor's own, raw: 340 a degree, 0 at 36.53 degrees."""
        self._in[:] = [*inputs, temperature]
        self.lib.sim_tick(self._in, rx, len(rx), self._out, self._usb)
        return list(self._out), bytes(self._usb[: self._out[4]])

    def fast(self) -> bytes:
        """The fast-data frames that wait for the Bluetooth link (PR-20), taken as the main loop takes them."""
        return bytes(self._fast[: self.lib.sim_fast_take(self._fast, len(self._fast))])

    def told(self) -> tuple[int, ...] | None:
        """What the control law learned and is about in this tick, as the fast data's law frame codes it (from 2.1.1; None: a library without it)."""
        if not hasattr(self.lib, "sim_told"):
            return None
        self.lib.sim_told(self._told)
        return tuple(self._told)

    def box(self) -> tuple[int, ...] | None:
        """What the law told the black box in the last tick (from 2.3.0; None: a library without it): phase, bumped, retreats, note, its two values, turn variant, drive variant, moment,
        100 x what it learned of how rolling turns the body, counts the drive wheel is behind its plan"""
        if not hasattr(self.lib, "sim_box"):
            return None
        out = (ctypes.c_int32 * 11)()
        self.lib.sim_box(out)
        return tuple(out)

    def geometry(self, metres_per_count: float, height: float) -> None:
        """What board_config.h would tell the firmware; stays until told otherwise. Without it: the built-in sizes, as measured on bench day 2."""
        self.lib.sim_geometry(ctypes.c_double(metres_per_count), ctypes.c_double(height))

    def sensor_known(self, roll: float, pitch: float) -> None:
        """F12: what board_config.h knows of this robot's sensor beyond the bench's tilt (world.FLOWN for a flight robot, nothing for the others).
        A firmware older than 2.8.0 is told nothing, whatever is given: its board file did not have it."""
        if hasattr(self.lib, "sim_sensor_known"):
            self.lib.sim_sensor_known(ctypes.c_double(roll), ctypes.c_double(pitch))

    def belt(self, tenths: int) -> None:
        """F19: page 6's slack, in 0.1 counts, as if the app had written it (shim.c, sim_belt; a firmware before 3.0.0 keeps its built-in 8.5)."""
        if hasattr(self.lib, "sim_belt"):
            self.lib.sim_belt(int(tenths))

    def effort(self, off: bool = False) -> None:
        """Before a run: forget the longest stretch of SF-5's third clause. off: the clause never stops that run."""
        self.lib.sim_effort(int(off))

    def effort_longest(self) -> int:
        return self.lib.sim_effort_longest()

    def control_reset(self) -> None:
        self.lib.sim_control_reset()

    def control_step(self, inputs: list[int], rates: list[float]) -> list[int]:
        out = (ctypes.c_int32 * 5)()
        self.lib.sim_control_step((ctypes.c_int32 * 7)(*inputs), (ctypes.c_float * 3)(*rates), out)
        return list(out)
