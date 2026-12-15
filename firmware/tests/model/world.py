# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The robot around the firmware: the data pack's plant (model/plant.py) and the raw sensor made from its motion.

The plant gives angles and gyro counts. The accelerometer is made here: gravity in the body, plus the sensor's own
acceleration (the drive wheel's and the body's swinging). Two numbers for that are not measured yet (open point O5) and
are assumptions: the sensor's height and the distance of one encoder count. The axis convention is the simulation's (the
robot's own is open point O6): sensor x, y, z turn about roll, pitch, yaw and at rest the accelerometer reads 1 g as
(sin p cos r, sin r, cos p cos r).
"""

from __future__ import annotations

import collections
import copy
import math
import sys
from pathlib import Path

import numpy as np

FW = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW.parent / "docs" / "research" / "data-pack" / "model"))
import plant as data_pack_plant  # noqa: E402

DT = 0.005
G = 9.81
ONE_G = 16384                       # counts at +-2 g full scale
SENSOR_HEIGHT_M = 0.15              # assumed (O5)
METRES_PER_DRIVE_COUNT = 0.0002     # assumed (O5): 12 drive units are 0.48 m/s
ACCEL_NOISE_COUNTS = 30.0           # assumed
GYRO_BIAS_COUNTS = (12, -8, 5)      # a fixed offset the filter has to find (CT-4)


def parameters(variant: int = 0, ideal: bool = False, roll_balance: float | None = None, pitch_balance: float | None = None,
               floor: float = 1.0) -> dict:
    """One fitted plant of the data pack (0 nominal, 1 to 14 the spread). ideal: no jolts and no wandering balance point."""
    p = copy.deepcopy(data_pack_plant.load("spread")[variant])
    if ideal:
        p["sense"].update(jolt_roll=0.0, jolt_pitch=0.0, jolt_yaw=0.0)
        p["place"].update(wob_roll=0.0, wob_speed=0.0, arc=0.0)
    if roll_balance is not None:
        p["place"]["roll_balance"] = roll_balance
    if pitch_balance is not None:
        p["place"]["pitch_balance"] = pitch_balance
    p["floor"] = floor
    return p


class World:
    def __init__(self, params: dict, roll: float, pitch: float, delay_ticks: int = 0, seed: int = 0):
        self.plant = data_pack_plant.Plant({k: v for k, v in params.items() if k != "floor"}, seed=seed)
        self.plant.floor = params.get("floor", 1.0)
        self.rng = np.random.default_rng(seed + 1000)
        self.previous = (0.0, 0.0, 0.0)  # drive speed, pitch rate, roll rate
        self.sensed = self.plant.reset(roll=roll, pitch=pitch)
        self.line = collections.deque([self._imu(self.sensed)] * (delay_ticks + 1), maxlen=delay_ticks + 1)

    def _imu(self, s: dict) -> list[int]:
        """gyro x y z, accel x y z, counts."""
        v, om, wr = self.plant.p["v"], self.plant.p["om"], self.plant.s["wr"]
        dv, dom, dwr = ((now - before) / DT for now, before in zip((v, om, wr), self.previous))
        self.previous = (v, om, wr)
        forward = dv / DT * METRES_PER_DRIVE_COUNT + SENSOR_HEIGHT_M * math.radians(dom)  # m/s2 at the sensor
        sideways = SENSOR_HEIGHT_M * math.radians(dwr)
        r, p = math.radians(s["roll"]), math.radians(s["pitch"])
        accel = [math.sin(p) * math.cos(r) - math.cos(p) * forward / G,
                 math.sin(r) - math.cos(r) * sideways / G,
                 math.cos(p) * math.cos(r) + math.sin(p) * forward / G]
        gyro = [s["gyro_roll"], s["gyro_pitch"], s["gyro_yaw"]]
        return [clamp(g + b) for g, b in zip(gyro, GYRO_BIAS_COUNTS)] + [
            clamp(a * ONE_G + self.rng.normal(0, ACCEL_NOISE_COUNTS)) for a in accel]

    def sensors(self) -> tuple[list[int], list[int]]:
        """(the angle sensor's six counts, late by the extra delay; encoder counts of this tick)."""
        s = self.sensed
        return self.line[0], [int(s.get("cnt_a", 0)), int(s.get("cnt_b", 0)), int(s["enc_c"])]

    def step(self, fly_a: int, fly_b: int, drive: int, enable: bool) -> None:
        self.sensed = self.plant.step(fly_a, fly_b, drive, enabled=enable)
        self.line.append(self._imu(self.sensed))


def clamp(x: float) -> int:
    return max(-32768, min(32767, round(x)))
