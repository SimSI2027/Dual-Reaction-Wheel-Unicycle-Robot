# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The robot around the firmware: the data pack's plant (model/plant.py) and the raw sensor made from its motion.

The plant gives angles and gyro counts. The raw sensor is made here. Two numbers for that are not measured yet (open
point O5) and are assumptions: the sensor's height and the distance of one encoder count. The sensor's axes are the
simulation's (the robot's own are open point O6): x backward, y right, z up, right-handed as a real chip is. At rest
the accelerometer reads 1 g as (sin p cos r, sin r, cos p cos r).

The gyro sits on the body, so a turn about the vertical shows in all three axes while the body leans. The recordings
say so too: the robot's front-to-back gyro carries -0.0465 of its turn rate, the sine of the 2.7 deg it reads sideways.

Two versions that must agree (test PORT): Reference calls the data pack's Python plant, World its port in C
(plant_port.c), which is fast enough for thousands of runs. Both draw the same random numbers.
"""

from __future__ import annotations

import collections
import copy
import ctypes
import math
import os
import sys
from pathlib import Path

import numpy as np

FW = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW.parent / "docs" / "research" / "data-pack" / "model"))
import body  # noqa: E402
import plant as data_pack_plant  # noqa: E402

DT = 0.005
G = 9.81
ONE_G = 16384                       # counts at +-2 g full scale
SENSOR_HEIGHT_M = 0.165             # measured on bench day 2; until S25 the tests still had what was assumed before it, 0.15 ...
METRES_PER_DRIVE_COUNT = math.pi * 0.066 / 3117  # ... and 0.0002, three times as much: 12 drive units are 0.16 m/s
ACCEL_NOISE_COUNTS = 30.0           # assumed
GYRO_BIAS_COUNTS = (12, -8, 5)      # a fixed offset the filter has to find (CT-4)

PITCH = ("w2", "c", "cv", "kv", "tau", "us", "uc", "vs", "lag", "ta", "cu", "ng", "play")
BELT = ("slack", "coast", "stretch", "free")   # only in plants with a slack belt, which have no cu and no play
# The floor under a turn. Since S23 the model holds the heading with the tyre's patch (dyn.patch), fitted to 2.0.0's 200 Hz runs, in which nobody turned.
# The recorded spins and turns (stock, 1.0.0) are told as well or better by the friction before it (results/tyre.md): with these two, and no patch.
SPINS = {"kz": 2.07, "kyv": -2.03}
SIDE = ("lagf", "w2r", "tk", "tr", "kr", "dr", "kz", "cz", "dz", "czv", "kyr", "kyv")
SENSE = ("scale_roll", "scale_pitch", "scale_yaw", "gyro_roll", "gyro_yaw", "angle", "jolt_roll", "jolt_pitch", "jolt_yaw")
PLACE = ("roll_balance", "pitch_balance", "wob_roll", "wob_counts", "wob_phase", "wob_speed", "arc")

BODY = ("yaw", "lever", "share")               # only in plants with the body's full motion

WITH_BELT = [True]  # the plant of every run that does not choose one
FULL = [True]       # the body without small-angle shortcuts (body.py) in every run; False: as dyn.py had it, for comparisons


def parameters(variant: int = 0, ideal: bool = False, roll_balance: float | None = None, pitch_balance: float | None = None,
               floor: float = 1.0, belt: bool | None = None, slack: float | None = None, full: bool | None = None) -> dict:
    """One fitted plant of the data pack (0 nominal, 1 to 14 the spread). ideal: no jolts and no wandering balance point.
    belt: with the drive belt's slack, as measured, or `slack` counts of it; False: the older model, where the motor turns
    the wheel directly but answers later; None: what WITH_BELT says. full: the body's full motion; None: what FULL says."""
    belt = WITH_BELT[0] if belt is None else belt
    p = copy.deepcopy(data_pack_plant.load("spread", belt=belt, full=FULL[0] if full is None else full)[variant])
    if slack is not None:
        p["pitch"]["slack"] = slack
    if ideal:
        p["sense"].update(jolt_roll=0.0, jolt_pitch=0.0, jolt_yaw=0.0)
        p["place"].update(wob_roll=0.0, wob_speed=0.0, arc=0.0)
    if roll_balance is not None:
        p["place"]["roll_balance"] = roll_balance
    if pitch_balance is not None:
        p["place"]["pitch_balance"] = pitch_balance
    p["floor"] = floor
    return p


# F12 (data pack results/restless.md): the robot's sensor as flights 1 to 3 show it. Of every turn about its z axis the gyro reads 1.2 per cent about x (roll) as well and
# -0.7 per cent about y (pitch), on top of the tilt that bench day 6 found (sense.tilt): after a quarter turn the firmware up to 2.7.0 believed 1.1 deg of roll and 0.6 deg
# of pitch that were not there, and they faded with the accelerometer's pull. A flight robot has it (sense.cross: motion.flight_robot, another size for each), and
# sense.known says what its board file knows of it (scenario.play tells the firmware; 2.8.0's has FLOWN, an older one's nothing). The fitted plants of the data
# pack, on which the acceptance tests run, have a sensor that fits its board file: no cross, nothing known.
FLOWN = tuple(float(x) for x in os.environ.get("MODEL_CROSS", "0.012,-0.007").split(","))   # MODEL_CROSS="0,0": the model as it was until F12
KNOWN = (FLOWN[0], FLOWN[1] * 5.0 / 7.0)   # what 2.8.0's board_config.h has: flight 3's size of the roll's part (the rest is learnt), the three days' mean of the pitch's (not learnt)
CROSS = (0.0, 0.0)


def raw_sensor(s: dict, v: float, om: float, wr: float, wy: float, previous: tuple[float, float, float, float], noise, axle: float | None, tilt=(0.0, 0.0),
               cross=CROSS) -> list[int]:
    """gyro x y z, accel x y z in counts, from plant.py's angles and rates, the speeds now and one tick ago. axle: its height, for the
    body's full motion; None: small angles."""
    dv, dom, dwr, dwy = ((now - before) / DT for now, before in zip((v, om, wr, wy), previous))
    forward = dv / DT * METRES_PER_DRIVE_COUNT + SENSOR_HEIGHT_M * math.radians(dom)  # m/s2 at the sensor
    sideways = SENSOR_HEIGHT_M * math.radians(dwr)
    r, p = math.radians(s["roll"]), math.radians(s["pitch"])
    sr, cr, sp, cp = math.sin(r), math.cos(r), math.sin(p), math.cos(p)
    accel = [sp * cr - cp * forward / G, sr - cr * sideways / G, cp * cr + sp * forward / G]
    if axle is not None:
        metres = METRES_PER_DRIVE_COUNT / DT
        accel = list(body.felt(r, p, *(math.radians(x) for x in (wr, om, wy, dwr, dom, dwy)), metres * v, metres * dv, axle, SENSOR_HEIGHT_M - axle))
    gr, gp, gy = s["gyro_roll"], s["gyro_pitch"], s["gyro_yaw"]
    r, p = r - math.radians(tilt[0]), p - math.radians(tilt[1])  # what the gyro's own axes lean by: the accelerometer's zero is off (S25, sense.tilt)
    sr, cr, sp, cp = math.sin(r), math.cos(r), math.sin(p), math.cos(p)
    about_z = -gr * sp + gy * cp * cr
    about_x, about_y = gr * cp + gy * sp * cr, -gp + gy * sr
    # F12 (sense.cross): the gyro's axes are turned a little against the accelerometer's: a part of every turn is read as roll and as pitch
    gyro = [about_x + cross[0] * about_z, about_y + cross[1] * about_z, about_z - cross[0] * about_x - cross[1] * about_y]
    return [clamp(g + b) for g, b in zip(gyro, GYRO_BIAS_COUNTS)] + [
        clamp(a * ONE_G + ACCEL_NOISE_COUNTS * n) for a, n in zip(accel, noise)]


class Reference:
    """The Python plant, unchanged."""

    def __init__(self, params: dict, roll: float, pitch: float, delay_ticks: int = 0, seed: int = 0, lib=None):
        self.plant = data_pack_plant.Plant({k: v for k, v in params.items() if k not in ("floor", "resist", "slope")}, seed=seed)
        self.plant.floor = params.get("floor", 1.0)
        self.plant.resist, self.plant.slope = params.get("resist", 0.0), params.get("slope", 0.0)
        self.rng = np.random.default_rng(seed + 1000)
        self.previous = (0.0, 0.0, 0.0, 0.0)  # drive speed, pitch rate, roll rate, turn rate
        self.axle = body.constants(params["side"]["w2r"], params["pitch"]["w2"], params["body"])[2] if "body" in params else None
        self.sensed = self.plant.reset(roll=roll, pitch=pitch)
        self.line = collections.deque([self._imu(self.sensed)] * (delay_ticks + 1), maxlen=delay_ticks + 1)

    def _imu(self, s: dict) -> list[int]:
        now = (self.plant.rolling(), self.plant.p["om"], self.plant.s["wr"], self.plant.s["wy"])
        in_air = self.plant.held == "air"  # the wheel turns without moving the body, so the accelerometer feels nothing of it
        seen, before = ((0.0, *x[1:]) if in_air else x for x in (now, self.previous))
        out = raw_sensor(s, *seen, before, self.rng.standard_normal(3), self.axle, self.plant.sen.get("tilt", (0.0, 0.0)), self.plant.sen.get("cross", CROSS))
        self.previous = now
        return out

    def set(self, **what) -> None:
        for name, value in what.items():
            setattr(self.plant, name, value)

    def push(self, roll: float, pitch: float, yaw: float, seconds: float) -> None:
        self.plant.push(roll, pitch, yaw, seconds)

    def sensors(self) -> tuple[list[int], list[int]]:
        """(the angle sensor's six counts, late by the extra delay; encoder counts of this tick)."""
        s = self.sensed
        return self.line[0], [int(s.get("cnt_a", 0)), int(s.get("cnt_b", 0)), int(s["enc_c"])]

    def step(self, fly_a: int, fly_b: int, drive: int, enable: bool) -> None:
        self.sensed = self.plant.step(fly_a, fly_b, drive, enabled=enable)
        self.line.append(self._imu(self.sensed))


NOISE_CHUNK = 2000


class World:
    """The same through plant_port.c. delay_ticks: here also a part of a tick (1.4: 7 ms), drawn in a straight line between two samples."""

    def __init__(self, params: dict, roll: float, pitch: float, delay_ticks: float = 0, seed: int = 0, lib=None):
        self.lib, self.full = lib, "body" in params
        flat = flatten(params)
        assert len(flat) == lib.port_params()
        self.state = ctypes.create_string_buffer(lib.port_size())
        self._out = (ctypes.c_double * 20)()
        self._step = lib.port_step
        lib.port_balance_roll.restype = ctypes.c_double
        self._step.argtypes = [ctypes.c_char_p, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_int32,
                               ctypes.c_void_p, ctypes.c_void_p]
        self.rng, self.rng_accel = np.random.default_rng(seed), np.random.default_rng(seed + 1000)
        self.rng.standard_normal(6)  # plant.Plant() senses once before reset() does
        first = np.concatenate([self.rng.standard_normal(6), self.rng_accel.standard_normal(3)])
        self.conditions = {"held": False, "block_a": False, "block_b": False, "block_c": False, "floor": params.get("floor", 1.0),
                           "resist": params.get("resist", 0.0), "slope": params.get("slope", 0.0),  # dyn.ground()
                           "hands": None}                                                             # dyn.hand()
        self.strength = params.get("strength", 1.0)     # of the reaction wheels' motors: what part of the command they answer to
        self.drive_strength = params.get("drive_strength", 1.0)  # the drive motor's, the same way
        lib.port_reset(self.state, (ctypes.c_double * len(flat))(*flat), ctypes.c_double(self.conditions["floor"]), ctypes.c_double(roll),
                       ctypes.c_double(pitch), first.ctypes.data_as(ctypes.c_void_p), self._out)
        lib.port_ground(self.state, ctypes.c_double(self.conditions["resist"]), ctypes.c_double(self.conditions["slope"]))
        self._refill()
        o = self._read()
        whole = math.ceil(delay_ticks)
        self.newer = whole - delay_ticks                # the share of the sample after the oldest one
        self.line = collections.deque([[int(x) for x in o[9:15]]] * (whole + 1), maxlen=whole + 1)

    def _refill(self) -> None:
        self._noise = np.concatenate([self.rng.standard_normal((NOISE_CHUNK, 9)), self.rng_accel.standard_normal((NOISE_CHUNK, 3))], axis=1)
        self._noise_at, self._noise_ptr = 0, self._noise.ctypes.data

    def _read(self) -> list[float]:
        o = self._out[:]
        self.sensed = {"roll": o[0], "pitch": o[1], "yaw": o[2]}
        self.raw = o
        self.encoders = [int(o[6]), int(o[7]), int(o[8])]
        return o

    def set(self, **what) -> None:
        self.conditions.update(what)
        c = self.conditions
        held = 2 if c["held"] == "air" else int(bool(c["held"]))
        self.lib.port_set(self.state, held, int(c["block_a"]), int(c["block_b"]), int(c["block_c"]), ctypes.c_double(c["floor"]))
        self.lib.port_ground(self.state, ctypes.c_double(c["resist"]), ctypes.c_double(c["slope"]))
        assert c["hands"] is None or self.full, "hands that give way need the body's full motion"
        self.lib.port_hands(self.state, *(ctypes.c_double(x) for x in (c["hands"] or (0.0, 0.0, 0.0))[:3]))
        self.lib.port_hands_roll(self.state, ctypes.c_int32(1 if c["hands"] and len(c["hands"]) > 3 and c["hands"][3] else 0))   # F13: a fourth number, 1: the wheel rolls under them

    def push(self, roll: float, pitch: float, yaw: float, seconds: float) -> None:
        self.lib.port_push(self.state, ctypes.c_double(roll), ctypes.c_double(pitch), ctypes.c_double(yaw), int(round(seconds / DT)))

    def sticks(self, more: float, period: float, phase: float) -> None:
        """F19: the drive's static friction is larger in places (plant_port.c, port_sticks)."""
        self.lib.port_sticks(self.state, ctypes.c_double(more), ctypes.c_double(period), ctypes.c_double(phase))

    def belt(self, slack: float, us: float, uc: float) -> None:
        """F19: another belt from now on (plant_port.c, port_belt)."""
        self.lib.port_belt(self.state, ctypes.c_double(slack), ctypes.c_double(us), ctypes.c_double(uc))

    def walls(self, ahead: float, behind: float, kick: float) -> int:
        """A hard wall (plant_port.c): counts the tyre may still roll ahead and behind (negative: none there). Returns +1 or -1 if the tyre was at one since the last call."""
        return self.lib.port_walls(self.state, ctypes.c_double(ahead), ctypes.c_double(behind), ctypes.c_double(kick))

    def sensors(self) -> tuple[list[int], list[int]]:
        if self.newer:
            return [round(a + self.newer * (b - a)) for a, b in zip(self.line[0], self.line[1])], self.encoders
        return self.line[0], self.encoders

    def step(self, fly_a: int, fly_b: int, drive: int, enable: bool) -> None:
        if self._noise_at == NOISE_CHUNK:
            self._refill()
        if self.strength != 1.0:
            fly_a, fly_b = round(fly_a * self.strength), round(fly_b * self.strength)
        if self.drive_strength != 1.0:
            drive = round(drive * self.drive_strength)
        self.balance_roll = self.lib.port_balance_roll(self.state)
        self._step(self.state, fly_a, fly_b, drive, int(enable), self._noise_ptr + self._noise_at * 96, ctypes.addressof(self._out))
        self._noise_at += 1
        o = self._read()
        self.line.append([int(x) for x in o[9:15]])


def flatten(params: dict) -> list[float]:
    """In the order of params_t in plant_port.c."""
    side, pitch, sense, place = params["side"], params["pitch"], params["sense"], params["place"]
    return [*side["fa"], *side["fb"], *(side[k] for k in SIDE), *(pitch.get(k, 0.0) for k in PITCH), *(pitch.get(k, -1.0) for k in BELT), *(sense[k] for k in SENSE),
            *(place[k] for k in PLACE), SENSOR_HEIGHT_M, METRES_PER_DRIVE_COUNT, ACCEL_NOISE_COUNTS, *GYRO_BIAS_COUNTS,
            *(params.get("body", {}).get(k, -1.0) for k in BODY), *side.get("rise", (0.0, 0.0)), *side.get("vib", (0.0, 0.0, 0.0)), *pitch.get("sway", (0.0, 0.0)), *(*pitch.get("tyre", (0.0, 1.0)), 0.0)[:3], *side.get("patch", (0.0,) * 5), *sense.get("unrest", (0.0, 0.0, 0.0)), *sense.get("wander", (0.0, 0.0, 0.0)),
            *sense.get("tilt", (0.0, 0.0)), side.get("kyv_most", 0.0), side.get("patch_rocks", 0.0), *sense.get("cross", CROSS), side.get("patch_slides", 1.0)]


def clamp(x: float) -> int:
    return max(-32768, min(32767, round(x)))
