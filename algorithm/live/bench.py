# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""One simulated flight on the live bench (live.c), driven from Python: the firmware's C code on a robot of one of the four models. Nothing here talks to a robot.

    f = Flight(library, "play", 7001)      # on the four models: new (as fitted), play (with play in the drive: the one to believe), quick, old (the model before F23); play9: play with flight 9's numbers
    f.up(); f.choose(2)                    # stood up, let go, standing; the hold's set
    f.stick(270); log = f.run(200)         # forward held for a second: a numpy array, one row a tick, columns C[...]
    s = f.keep(); ...; f.back(s)           # the whole flight, firmware and robot, kept and taken up again from there
"""
from __future__ import annotations

import ctypes
import mmap
import os
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
os.environ.setdefault("MODEL_BELT", "tight")
os.environ.setdefault("MODEL_CONE", "23")
import build  # noqa: E402
import robot_world  # noqa: E402  (brings the paths of firmware/tests/model and firmware/scripts)

model = robot_world.model
WORLDS = ("new", "play", "quick", "old")
JUDGES = ("play", "play9")     # F25: the two that judge 3.4.0: the model with play, with the numbers fitted to flights 6 to 8 and with those fitted again with flight 9 (its drive at 125 ms)
FORWARD, BACK, LEFT, RIGHT, RELEASED = 270, 90, 180, 0, 510
COLUMNS = ("roll", "pitch", "yaw", "roll_rate", "pitch_rate", "yaw_rate", "a", "b", "v", "way", "x", "y", "pwm_a", "pwm_b", "pwm_c", "on", "reason", "flags", "phase", "bumped", "note", "na", "nb",
           "est_roll", "est_pitch", "count", "moment", "behind")
C = {name: i for i, name in enumerate(COLUMNS)}
DT, M = 0.005, 6.652e-5
UP_S = 5.4                 # s in the hand after power-on, before the start is asked for
LATE_TICKS = 4.30 / 5      # delay_budget.py's expected delay
GYRO = (8.0, 3.0, 5.0)     # the gyro's noise a reading, in its counts: roll, pitch, round (the bench as it was)
FLOWN_GYRO = (15.0, 27.0, 12.0)   # ... as rough as flight 11's black boxes show it from tick to tick (F28)
# 3.8.0 (F29): the battery, and the drive near its end. FLOWN, flight 12: 24 V standing, 21 to 23.4 V at full load, and the wheel held 51 to 53 counts a tick at
# 6,000 and 55 to 59 at 7,000 (0.68 to 0.79 m/s), where the model without a battery holds 64 and 75 (play10 and play11, the robot in the middle: kv 0.0107, fitted
# at light load). (V at rest, V it reads lower at the drive's full command, the share of its speed the drive loses there beside that): with (24.1, 2.5, 0.16) the
# robot in the middle holds 51 and 57, and the others 46 to 66 at 7,000. The world has it when the environment says so (LIVE_BATTERY=1, or "23.4,2.5,0.16" for
# another one: the workers of a pool inherit it); without, it is the world of 3.7.0's numbers: 24 V whatever is asked.
FLOWN_BATTERY = (24.1, 2.5, 0.16)
TYRE: tuple | None = tuple(float(x) for x in (os.environ["LIVE_TYRE"] + ",1").split(",")[:2]) if os.environ.get("LIVE_TYRE") else None
BATTERY: tuple | None = (FLOWN_BATTERY if os.environ["LIVE_BATTERY"] == "1" else tuple(float(x) for x in os.environ["LIVE_BATTERY"].split(","))) if os.environ.get("LIVE_BATTERY") else None
ROUGH: tuple | None = None   # set to FLOWN_GYRO to fly with it


def crc8(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def command(code: int, arg: int) -> bytes:
    body = bytes([code, (arg >> 8) & 0xFF, arg & 0xFF])
    return bytes([0x79, 0x78]) + body + bytes([crc8(body), 0x0A, 0x0D])


def writable(lib) -> list[tuple[int, int]]:
    """Where the library keeps what can change: its .data and .bss. Copying them out and back in is what keeps a flight."""
    if os.name == "nt":
        base = lib._handle
        read = lambda at, kind: kind.from_address(base + at).value  # noqa: E731
        pe = read(0x3C, ctypes.c_uint32)
        first = pe + 24 + read(pe + 20, ctypes.c_uint16)
        out = []
        for i in range(read(pe + 6, ctypes.c_uint16)):
            at = first + 40 * i
            name = ctypes.string_at(base + at, 8).rstrip(b"\0")
            if name in (b".data", b".bss"):
                out.append((base + read(at + 12, ctypes.c_uint32), read(at + 8, ctypes.c_uint32)))
        return out
    path = os.path.realpath(lib._name)
    lowest, parts = variables(Path(path).read_bytes())
    rows = [row.split() for row in Path("/proc/self/maps").read_text(encoding="utf-8").splitlines()]
    base = min(int(r[0].split("-")[0], 16) for r in rows if len(r) > 5 and r[5] == path) - lowest
    return [(base + at, size) for at, size in parts]


def variables(elf: bytes) -> tuple[int, list[tuple[int, int]]]:
    """A Linux library's own account of its variables: (its lowest page, [where a part that can change begins, how many bytes it has]), as addresses in the library.
    Not from /proc/self/maps: there the memory behind .bss may be Python's own, joined to it by the system, and to put a flight back wrote over Python (CI, 2026-12-29)."""
    assert elf[:6] == b"\x7fELF\x02\x01", "a 64-bit little-endian library is needed"
    at, (each, many) = struct.unpack_from("<Q", elf, 32)[0], struct.unpack_from("<HH", elf, 54)
    parts = [struct.unpack_from("<IIQQQQQQ", elf, at + i * each) for i in range(many)]          # type, flags, offset, address, -, in the file, in memory, align
    loads = [p for p in parts if p[0] == 1]
    fixed = max((p[3] + p[6] for p in parts if p[0] == 0x6474E552), default=0) // mmap.PAGESIZE * mmap.PAGESIZE      # PT_GNU_RELRO: whole pages, closed once the library is loaded
    out = [(max(p[3], fixed), p[3] + p[6]) for p in loads if p[1] & 2]
    return min(p[3] for p in loads) // mmap.PAGESIZE * mmap.PAGESIZE, [(lo, hi - lo) for lo, hi in out if hi > lo]


_LIBRARIES: dict[str, ctypes.CDLL] = {}


def load(library: str) -> ctypes.CDLL:
    if library not in _LIBRARIES:
        lib = ctypes.CDLL(library)
        d, p = ctypes.c_double, ctypes.c_void_p
        lib.live_reset.argtypes = [ctypes.c_int32, p, p, d, d, d, ctypes.c_uint32, ctypes.c_int32, p]
        lib.live_push.argtypes = [d, d, d, ctypes.c_int32]
        lib.live_put.argtypes = [d] * 7
        lib.live_sticks.argtypes = [d] * 3
        lib.live_gyro.argtypes = [d] * 3
        lib.live_strength.argtypes = [d] * 2
        if hasattr(lib, "live_battery"):
            lib.live_battery.argtypes = [d] * 3
        lib.live_run.argtypes = [ctypes.c_int32, p]
        lib.live_world_step.argtypes = [ctypes.c_int32] * 4 + [p]
        lib.live_state.argtypes = [p]
        lib.live_sensors.argtypes = [p]
        lib.sim_geometry.argtypes = lib.sim_sensor_known.argtypes = [d, d]
        lib.plant_tyre_cone.argtypes = [d]
        lib.control_hold.restype = ctypes.c_uint8
        lib.memory = writable(lib)
        lib.new = [ctypes.string_at(at, n) for at, n in lib.memory]      # as it is loaded: what a chip's memory is at power-on
        assert lib.live_columns() == len(COLUMNS) and lib.live_params() == len(build.NAMES) + 16
        _LIBRARIES[library] = lib
    return _LIBRARIES[library]


def robot(kind: str, number: int, off: float = 0.2) -> tuple[dict, tuple[float, float]]:
    """(its parameters, how far off balance it is let go, deg)"""
    if kind == "old":
        import motion
        p, extra = motion.flight_robot(number)
        return p, extra["start"]
    P = {"new": None, "play": model.with_play, "quick": model.quick, "play9": lambda: model.with_play(model.load("params-flight9.json")),
         "play10": lambda: model.with_play(model.load("params-flight10.json")), "play11": lambda: model.with_play(model.load("params-flight11.json"))}[kind]
    p = robot_world.robot(number, off, P() if P else None)
    if TYRE is not None:      # F30b: the tyre about the vertical as flight 13's 15 cm circles priced it (0.20 units of A + B a degree to the left and 0.28 to the
        p["algo"]["dz"] *= TYRE[0]      # right at 0.4 m/s, where the model has 0.32 to 0.37 and 0.43 to 0.49): LIVE_TYRE=0.55,0.7 scales its damping and its
        p["algo"]["kp"] *= TYRE[1]      # stiffness against twist to that (the pull on a straight falls with the second, from 8.6 to 6.0 units a second)
    return p, p["start"]


class Flight:
    def __init__(self, library: str, kind: str, number: int, off: float = 0.2, seed: int | None = None, quiet: bool = False, shift: float = 0.0, given: dict | None = None):
        self.lib, self.kind = load(library), kind
        # F32: every flight begins with the library's memory as it was loaded. The firmware counts on a chip's zeroed memory at power-on and does not clear all
        # it keeps (the fence's tightness, a ring's disc, what the gyro's zero learnt): a worker that flew one robot after another handed such things on, and
        # the same robot gave another result alone than in a pool (whole runs: outside by 6 cm in a pool, 8 cm inside alone).
        for (at, n), data in zip(self.lib.memory, self.lib.new):
            ctypes.memmove(at, data, n)
        p, start = robot(kind, number, off)
        p["place"]["roll_balance"] += shift
        if given:
            p["algo"].update(given)
        bal = (p["place"]["roll_balance"], p["place"]["pitch_balance"])
        if kind == "old":
            flat = np.array(robot_world.old.flatten(p), float)
            assert len(flat) == self.lib.port_params() and self.lib.port_size() <= 8192
            world = np.array(bal, float)
        else:
            P = p["algo"]
            flat = np.array([P.get(k, 0.0) for k in build.NAMES] + P["_fa"] + P["_fb"], float)
            axle = robot_world.old.body.constants(P["w2r"], P["w2"], robot_world.old.body.BODY)[2]
            world = np.array([*bal, *p["sense"]["tilt"], *p["sense"]["cross"], axle], float)
        self.p, self.balance = p, bal
        self.lib.plant_tyre_cone(23.0)
        self.lib.live_gyro(*(ROUGH or GYRO))
        self.lib.live_reset(int(kind == "old"), flat.ctypes.data, world.ctypes.data, bal[0] + start[0], bal[1] + start[1], LATE_TICKS, number if seed is None else seed, int(quiet), None)
        if BATTERY and kind != "old":
            self.lib.live_battery(*BATTERY)
        if kind == "old":
            if p["pitch"].get("sticks"):
                self.lib.live_sticks(*(float(x) for x in p["pitch"]["sticks"]))
            self.lib.live_strength(p.get("strength", 1.0), p.get("drive_strength", 1.0))
        self.lib.sim_geometry(np.pi * 0.066 / 3117, 0.165)
        self.lib.sim_sensor_known(*(float(x) for x in p["sense"].get("known", (0.0, 0.0))))
        self.lib.live_power_on()
        self.over = False
        self.took_back = 0

    def send(self, frame: bytes) -> None:
        assert self.lib.live_send(frame, len(frame))

    def order(self, code: int, arg: int) -> None:
        self.send(command(code, arg))

    def stick(self, angle: int) -> None:
        self.lib.live_stick(angle)

    def push(self, roll: float = 0.0, pitch: float = 0.0, yaw: float = 0.0, seconds: float = 0.1) -> None:
        """A shove from outside: deg/s of tipping rate that it gives a free body, over so many seconds."""
        n = max(1, round(seconds / DT))
        self.lib.live_push(roll / (n * DT), pitch / (n * DT), yaw / (n * DT), n)

    def run(self, ticks: int) -> np.ndarray:
        log = np.empty((ticks, len(COLUMNS)))
        if self.over:
            return log[:0]
        made = self.lib.live_run(ticks, log.ctypes.data)
        if made < ticks:
            self.over = True
        self.took_back += int((log[:made, C["note"]] == 25).sum())      # (note 25: the guard gave the robot to the old law)
        return log[:made]

    def up(self, seconds: float = 3.0, hold: int | None = None, turn: int = 1, drive: int = 1) -> np.ndarray:
        """Held upright, started, let go, standing for so many seconds. With a set, it and the laws are told before the start, with the motors off, where nothing refuses them."""
        self.run(round(UP_S / DT))
        if hold is not None:
            self.order(0x63, turn << 4 | drive)
            self.run(20)
            self.order(0x67, 0x0100 | hold)
            self.run(20)
            assert self.laws() == (turn, drive) and self.lib.control_hold() == hold
        self.send(bytes([0x79, 0x62, 1, 0x0A, 0x0D]))
        self.lib.live_hold(0)
        return self.run(round(seconds / DT))

    def choose(self, hold: int | None = None, turn: int = 1, drive: int = 1) -> np.ndarray:
        """The laws (command 63) and the hold's set (command 67 01), half a second each."""
        logs = []
        for code, arg, taken in ((0x63, turn << 4 | drive, lambda: self.laws() == (turn, drive)), (0x67, 0x0100 | (hold or 0), lambda: hold is None or self.lib.control_hold() == hold)):
            for _ in range(20):            # refused while the robot puts its own heading right: asked again, as the app does
                if taken() or self.over:
                    break
                self.order(code, arg)
                logs.append(self.run(60))
            assert taken() or self.over, f"{code:#x} {arg:#x} was never taken"
        return np.concatenate(logs) if logs else self.run(1)

    def laws(self) -> tuple[int, int]:
        t, d = ctypes.c_uint8(), ctypes.c_uint8()
        self.lib.control_variants(ctypes.byref(t), ctypes.byref(d))
        return t.value, d.value

    def keep(self) -> list[bytes]:
        return [bytes([self.over]), *(ctypes.string_at(at, n) for at, n in self.lib.memory)]

    def back(self, kept: list[bytes]) -> None:
        self.over = bool(kept[0][0])
        for (at, n), data in zip(self.lib.memory, kept[1:]):
            ctypes.memmove(at, data, n)


def fell(log: np.ndarray) -> bool:
    return bool(len(log)) and bool(np.abs(log[:, :2]).max() > 30.0 or (log[-1, C["on"]] == 0 and log[-1, C["reason"]] == 1))
