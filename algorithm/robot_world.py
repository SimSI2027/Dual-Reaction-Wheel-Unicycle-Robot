# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The new model as a robot around the firmware's C code: a stand-in for firmware/tests/model/world.py's World, so that scenario.play() and every
pattern of f20.py run on it unchanged. Nothing here touches a robot.

    robot(number, off=0.2)     one simulated robot: the fitted numbers, each moved by up to `off` (uniform, its own for each number and robot)
    World                      give it to scenario.play(..., world=World)

What this world has that the fit does not give, and where it is from (assumed, the data pack's): the sensor's noise, the small jolts and slow pushes of
floor and bearings, the gyro's bias, tilt and cross-talk. What it lacks beside the data pack's world: hands that give way (they clamp), walls, carpet and slope.
"""
from __future__ import annotations

import collections
import os
import math
import sys
from pathlib import Path

import numpy as np

import model

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(ROOT / "firmware" / "scripts")]
import world as old  # noqa: E402  the raw sensor (gyro and accelerometer counts from a motion) is the data pack world's: one sensor for both models

DT = model.DT
JOLT = (6.0, 10.0, 10.0)        # deg/s2, white, a tick: roll, pitch, heading (the data pack's sense.jolt_*)
UNREST = (8.0, 5.0, 2.5)        # deg/s2 sideways and front to back, Hz: slow pushes (the data pack's sense.unrest, chosen on calm stretches of real runs)
GYRO_NOISE = (8.0, 3.0, 5.0)    # counts: roll (with the frame's ringing), pitch, heading
ZERO = (3.0, 1.0)               # deg: the zeros stored in the robot


def robot(number: int, off: float = 0.2, P: dict | None = None, camber: float | None = None) -> dict:
    """A robot as scenario.play() wants it. number 0 (or off 0): the fitted numbers as they are."""
    P = dict(P or model.load())
    rng = np.random.default_rng(770000 + number)
    if number and off:
        for k in sorted(P):
            if k in ("deg_per_count", "u0", "kq", "coast", "lagf", "delay", "acc_gain", "rr_reach", "a_f1", "b_f1"):
                continue
            P[k] *= float(rng.uniform(1.0 - off, 1.0 + off))
        P["fs"] = max(P["fs"], P["fc"])
    if camber is not None:
        P["camber"] = camber
    for item in filter(None, os.environ.get("ALGO_TRY", "").split(",")):      # exploring only: ALGO_TRY=fs*1.3,tau*0.5
        k, x = item.split("*")
        P[k] *= float(x)
    P["_fa"] = [P[k] for k in ("a_kw", "a_b", "a_c0", "a_kb", "a_cb", "a_f", "a_f0", "a_f1")]
    P["_fb"] = [P[k] for k in ("b_kw", "b_b", "b_c0", "b_kb", "b_cb", "b_f", "b_f0", "b_f1")]
    start = (float(rng.uniform(-0.5, 0.5)), float(rng.uniform(-0.8, 0.8))) if number else (0.0, 0.0)
    return {"algo": P, "pitch": {}, "side": {}, "place": {"roll_balance": 2.4 + (float(rng.uniform(-0.4, 0.4)) if number else 0.0), "pitch_balance": 0.65},
            "sense": {"tilt": (2.2, -0.5), "cross": tuple(c * float(rng.uniform(0.35, 1.5)) for c in old.FLOWN) if number else old.FLOWN, "known": list(old.KNOWN)},
            "start": start, "quiet": False}


class World:
    def __init__(self, params: dict, roll: float, pitch: float, delay_ticks: float = 0, seed: int = 0, lib=None):
        self.P, self.lib, self.state = params["algo"], lib, None
        self.balance = (params["place"]["roll_balance"], params["place"]["pitch_balance"])
        self.balance_roll = self.balance[0]
        self.tilt, self.cross = params["sense"].get("tilt", (0.0, 0.0)), params["sense"].get("cross", (0.0, 0.0))
        self.quiet = params.get("quiet", False)
        self.s = {k: 0.0 for k in model.STATE}
        self.s["ph"], self.s["th"] = roll - self.balance[0], pitch - self.balance[1]
        self.rng = np.random.default_rng(seed)
        self.held, self.block = False, False
        self.pushes: list[list[float]] = []
        self.unrest = [0.0, 0.0]
        self.frac = [0.0, 0.0, 0.0]
        self.previous = (0.0, 0.0, 0.0, 0.0)
        self.axle = old.body.constants(self.P["w2r"], self.P["w2"], old.body.BODY)[2]
        self.encoders = [0, 0, 0]
        self._noise = self.rng.standard_normal((4096, 11))
        self._at = 0
        whole = math.ceil(delay_ticks)
        self.newer = whole - delay_ticks
        self.sensed = {"roll": roll, "pitch": pitch, "yaw": 0.0}
        self.line = collections.deque([self._imu()] * (whole + 1), maxlen=whole + 1)

    def _draw(self):
        if self._at == len(self._noise):
            self._noise = self.rng.standard_normal((4096, 11))
            self._at = 0
        self._at += 1
        return self._noise[self._at - 1]

    def _imu(self) -> list[int]:
        s, n = self.s, self._draw()
        now = (s.get("vw", s["v"]) + s["om"] / self.P["deg_per_count"], s["om"], s["wph"], s["wps"])       # the wheel over the floor, and the body's rates
        seen = {"roll": s["ph"] + self.balance[0], "pitch": s["th"] + self.balance[1],
                "gyro_roll": s["wph"] * 16.4 + GYRO_NOISE[0] * n[0], "gyro_pitch": s["om"] * 16.4 + GYRO_NOISE[1] * n[1], "gyro_yaw": s["wps"] * 16.4 + GYRO_NOISE[2] * n[2]}
        out = old.raw_sensor(seen, *now, self.previous, n[3:6], self.axle, self.tilt, self.cross)
        self.previous = now
        return out

    def set(self, **what) -> None:
        if "held" in what:
            self.held = what["held"]
        if "block_c" in what:
            self.block = bool(what["block_c"])

    def push(self, roll: float, pitch: float, yaw: float, seconds: float) -> None:
        self.pushes.append([roll, pitch, yaw, int(round(seconds / DT))])

    def sticks(self, *args) -> None: ...
    def belt(self, *args) -> None: ...
    def walls(self, *args) -> int: return 0

    def sensors(self) -> tuple[list[int], list[int]]:
        if self.newer:
            return [round(a + self.newer * (b - a)) for a, b in zip(self.line[0], self.line[1])], self.encoders
        return self.line[0], self.encoders

    def step(self, fly_a: int, fly_b: int, drive: int, enable: bool) -> None:
        s, n = self.s, self._draw()
        push = [0.0, 0.0, 0.0]
        if not self.quiet:
            keep = math.exp(-2 * math.pi * UNREST[2] * DT)
            new = math.sqrt(1 - keep * keep)
            self.unrest = [keep * self.unrest[0] + new * n[6], keep * self.unrest[1] + new * n[7]]
            push = [JOLT[0] * n[6] + UNREST[0] * self.unrest[0], JOLT[1] * n[7] + UNREST[1] * self.unrest[1], JOLT[2] * n[8]]
        for q in self.pushes:
            push[0] += q[0]
            push[1] += q[1]
            push[2] += q[2]
            q[3] -= 1
        self.pushes = [q for q in self.pushes if q[3] > 0]
        before = (s["th"], s["ph"], s["ps"])
        model.step1(self.P, s, -float(drive), float(fly_a), float(fly_b), bool(enable), push, block=self.block or self.held is True)
        if self.held:                                    # hands hold it: the angles do not answer (a clamp)
            s["th"], s["ph"], s["ps"] = before
            s["om"] = s["wph"] = s["wps"] = 0.0
            s["z"] = 0.0
        out = []
        for k, v in enumerate((s["sa"] * 20, s["sb"] * 20, s["v"])):
            self.frac[k] += v
            c = round(self.frac[k])
            self.frac[k] -= c
            out.append(c)
        self.encoders = out
        self.sensed = {"roll": s["ph"] + self.balance[0], "pitch": s["th"] + self.balance[1], "yaw": s["ps"]}
        self.line.append(self._imu())
