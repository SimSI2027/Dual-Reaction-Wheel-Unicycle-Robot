# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Is the bench's robot in C (live.c) the robot in Python (algorithm/model.py, robot_world.py)? Both get the same commands and the same noise, tick by tick. Must say 0.

    python algorithm/live/compare.py
Told for the new model as fitted, with play and with a quick drive: the largest difference of any state after 4,000 ticks of lively commands, a shove, hands and
motors off among them, and how many of the raw sensor counts the firmware reads differ. For the model before F23 (plant_port.c, called by both): the same counts.
And a kept flight that is taken up again is the same flight, bit for bit.
"""
from __future__ import annotations

import sys

import numpy as np

import bench
import build


def one(library: str, kind: str, number: int) -> tuple[float, int]:
    f = bench.Flight(library, kind, number)
    p, start = bench.robot(kind, number)
    roll, pitch = f.balance[0] + start[0], f.balance[1] + start[1]
    old = kind == "old"
    if old:
        from monte_carlo import fwcore, worlds  # noqa: F401
        w = worlds.World(p, roll, pitch, bench.LATE_TICKS, number, f.lib)
        first = None
        import ctypes
        flat = np.array(worlds.flatten(p), float)
        rng, acc = np.random.default_rng(number), np.random.default_rng(number + 1000)
        rng.standard_normal(6)
        first = np.concatenate([rng.standard_normal(6), acc.standard_normal(3)])
        world = np.array(f.balance, float)
        f.lib.live_reset(1, flat.ctypes.data, world.ctypes.data, roll, pitch, bench.LATE_TICKS, number, 0, first.ctypes.data)
    else:
        w = bench.robot_world.World(p, roll, pitch, bench.LATE_TICKS, number)
        rng = np.random.default_rng(number)
        noise = rng.standard_normal((4096, 11))
        P = p["algo"]
        flat = np.array([P.get(k, 0.0) for k in build.NAMES] + P["_fa"] + P["_fb"], float)
        axle = bench.robot_world.old.body.constants(P["w2r"], P["w2"], bench.robot_world.old.body.BODY)[2]
        world = np.array([*f.balance, *p["sense"]["tilt"], *p["sense"]["cross"], axle], float)
        f.lib.live_reset(0, flat.ctypes.data, world.ctypes.data, roll, pitch, bench.LATE_TICKS, number, 0, noise[0].ctypes.data)
    w.set(held=True)
    at, worst, counts = 1, 0.0, 0
    lively = np.random.default_rng(5000 + number)
    a = b = c = 0.0
    got, state = np.zeros(9, np.int32), np.zeros(20)
    for k in range(4000):
        if k == 200:
            w.set(held=False)
            f.lib.live_hold(0)
        if k == 700:
            w.push(120.0, -90.0, 40.0, 0.05)
            f.lib.live_push(120.0, -90.0, 40.0, 10)
        if not old and k % 500 == 499:            # (nobody balances it: it is set upright again, both ways)
            for name in ("ph", "wph", "th", "om"):
                w.s[name] = 0.0
            f.lib.live_put(0.0, 0.0, 0.0, 0.0, w.s["sa"], w.s["sb"], w.s["v"])
            if kind == "play":
                w.s["vw"] = w.s["v"]
        a, b, c = (0.98 * x + lively.normal(0, s) for x, s in ((a, 250), (b, 250), (c, 500)))
        cmd = [int(np.clip(x, -m, m)) for x, m in ((a, 3500), (b, 3500), (c, 6000))]
        on = k % 900 < 800
        w.step(*cmd, on)
        if old:
            row = w._noise[w._noise_at - 1].copy()
        else:
            row = np.concatenate([noise[at], noise[at + 1]])
            at += 2
            if at >= 4095:                        # World draws the next block when this one is used up
                noise = np.concatenate([noise[at:], rng.standard_normal((4096, 11))])
                at = 0
        f.lib.live_world_step(*cmd, int(on), row.ctypes.data)
        f.lib.live_sensors(got.ctypes.data)
        imu, encoders = w.sensors()
        counts += int(np.sum(got != np.array([*imu, *encoders])))
        if not old:
            f.lib.live_state(state.ctypes.data)
            mine = [w.s[n] for n in bench.model.STATE if n not in ("x",)]
            theirs = [state[i] for i, n in enumerate(("th", "om", "v", "ua", "x", "ph", "wph", "ps", "wps", "sa", "sb", "qa", "qb", "la", "lb", "z", "zr")) if n != "x"]
            worst = max(worst, float(np.abs(np.array(mine) - np.array(theirs)).max()))
    return worst, counts


def main() -> int:
    library = str(build.library())
    bad = 0
    for kind in bench.WORLDS:
        rows = [one(library, kind, 7000 + i) for i in range(4)]
        worst, counts = max(r[0] for r in rows), sum(r[1] for r in rows)
        bad += counts + (worst > 1e-6)
        print(f"{kind:5}: {counts} of {4 * 4000 * 9} sensor counts differ; largest difference of a state {worst:.1e}")
    f = bench.Flight(library, "play", 7001)
    f.up()
    f.choose(2)
    kept = f.keep()
    f.stick(bench.FORWARD)
    first = f.run(600)
    f.back(kept)
    f.stick(bench.FORWARD)
    same = np.array_equal(first, f.run(600))
    bad += not same
    print(f"a kept flight taken up again: {'the same, bit for bit' if same else 'DIFFERENT'}")
    print(bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
