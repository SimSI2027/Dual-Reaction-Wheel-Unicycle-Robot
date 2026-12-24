# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Half an hour of balancing at a stretch, while robot and sensor get warm. Simulated; nothing here touches a robot.

    python firmware/scripts/soak.py                    # robots 0 to 299, 30 min each; writes docs/firmware/figures/soak.json
    python firmware/scripts/soak.py --runs 8 --minutes 5   # writes nothing

The robots are monte_carlo.py's (plant, noise, sensor delay, balance point). While one balances, and more slowly towards the end:
- each gyro axis drifts by up to 1.5 deg/s, as the sensor's datasheet allows for some 10 degrees of warming; its own thermometer shows
  those 10 degrees, with noise (--no-thermometer: it shows nothing, as if the sensor's were broken);
- all three motors answer a command up to 30 % more weakly: windings and magnets warm, the battery runs down from 25 to 23 V;
- the balance point creeps by up to 0.3 deg on each axis.
Every minute it gets something to do: a push sideways, one front to back, a drive, a turn. The rest of the minute it stands.
A run is good if nothing stops it. --stops N allows that many to be ended by the drive wheel's speed rule (SF-5), and none by any other: since S23's
plant (tyre, slow pushes) 3 robots of 48 run over that limit when they brake from a two-second drive, late and warm, with 2.0.1 as with 2.0.2.
S25: on the model of bench day 6 (a tyre that resists less as it rolls faster) 2.0.2 is stopped in 28 runs of 48 within 8 minutes, 2.0.3 in about 1 of 25, nearly all
as it brakes from a drive of 2 s: past what any recording covers (QUESTIONS.md, Q58). Also told: does it sway more at the end than at the start, how far off is the estimate of the
balance point, how fast does the heading creep, how fast do the reaction wheels spin.
"""

from __future__ import annotations

import argparse
import json
import math
import multiprocessing
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import monte_carlo  # noqa: E402
from monte_carlo import FW, fwcore, scenario, worlds  # noqa: E402

OUT = FW.parent / "docs" / "firmware" / "figures" / "soak.json"
TICKS_A_MINUTE = 12000
QUIET = (40, 60)      # seconds of each minute in which nothing is asked
HELD = (50, 60)       # the same for the heading: the turn of 45 deg begun at second 25 may take until 48.5 (control_turn.c)
FIRMWARE: list = []


class Warming(worlds.World):
    """The simulated robot, with a drift on top of its gyro and motors that answer ever more weakly."""

    def __init__(self, params, roll, pitch, delay_ticks, seed, lib):
        super().__init__(params, roll, pitch, delay_ticks, seed, lib)
        self.more, self.warm_strength, self.dither = [0.0, 0.0, 0.0], 1.0, np.random.default_rng(seed + 2000)
        self._random = iter(())

    def sensors(self):
        imu, encoders = super().sensors()
        out = list(imu)
        for i in range(3):
            r = next(self._random, None)
            if r is None:
                self._random = iter(self.dither.random(6000).tolist())
                r = next(self._random)
            out[i] = max(-32768, min(32767, out[i] + math.floor(self.more[i] + r)))  # parts of a count, on average
        return out, encoders

    def step(self, fly_a, fly_b, drive, enable):
        assert self.strength == 1.0  # world.py weakens the reaction wheels by it, and once is enough
        super().step(*(round(c * self.warm_strength) for c in (fly_a, fly_b, drive)), enable)


def soak(job: tuple) -> dict:
    number, minutes, belt, thermometer = job
    params, extra = monte_carlo.robot(number, belt)
    rng = np.random.default_rng(390000 + number)
    drift = rng.uniform(-1.5, 1.5, 3) * 16.4                   # counts in the end
    warm = rng.uniform(300.0, 900.0, 2)                        # s: time constants of the sensor and of the motors
    weaker = rng.uniform(0.10, 0.30)
    creep = rng.uniform(-0.3, 0.3, 2)
    shown = np.random.default_rng(590000 + number)              # its own numbers, so that the robots stay what they were
    temperature = 0
    place = params["place"]
    firmware = FIRMWARE[0]
    world = Warming(params, place["roll_balance"] + extra["start"][0], place["pitch_balance"] + extra["start"][1], extra["delay_ticks"], number, firmware.lib)
    world.set(held=True)
    firmware.power_on()
    begin, ticks = 6 * 200, 6 * 200 + minutes * TICKS_A_MINUTE
    todo, angle, until, on, result = bytearray(), None, 0, False, {"number": number, "delay": extra["delay_ticks"], "noise": round(extra["noise"], 2)}
    truth = np.zeros((ticks, 3), np.float32)
    wheels = np.zeros((ticks, 3), np.int16)
    estimate = []
    for k in range(ticks):
        since = k - begin
        if thermometer and k % 20 == 0:
            x = 1 - math.exp(-max(0, since) * 0.005 / warm[0])
            temperature = round(-3900 + 3400 * x + 20 * shown.standard_normal())
        if since == 0:
            todo += scenario.key(1)
            world.set(held=False)
        if since > 0 and since % TICKS_A_MINUTE in (2000, 2800, 3600, 5000):
            size = rng.uniform(0.5, 1.0) * rng.choice([-1, 1])
            at = since % TICKS_A_MINUTE
            if at == 2000:
                world.push(200 * size, 0, 0, 0.1)
            elif at == 2800:
                world.push(0, 500 * size, 0, 0.1)
            elif at == 3600:
                angle, until = (270 if size > 0 else 90), k + 400
                todo += scenario.joystick(angle)
            else:
                todo += scenario.command(0x10, 450 if size > 0 else -450)
        if angle is not None and k >= until:
            angle = None
            todo += scenario.joystick(None)
        if k % 40 == 0 and not todo:
            todo += scenario.joystick(angle)
        if since % 200 == 0 and since >= 0:
            s = since * 0.005
            world.more = list(drift * (1 - math.exp(-s / warm[0])))
            world.warm_strength = 1.0 - weaker * (1 - math.exp(-s / warm[1]))
            if since % 2000 == 0:
                x = 1 - math.exp(-s / warm[0])
                firmware.lib.port_place(world.state, *(worlds.ctypes.c_double(b + c * x) for b, c in zip((place["roll_balance"], place["pitch_balance"]), creep)))
        imu, encoders = world.sensors()
        rx, todo = bytes(todo[:32]), todo[32:]
        battery = round(25000 - 2000 * max(0, since) / (ticks - begin))
        out, usb = firmware.tick([*imu, *encoders, battery, 1, 1400, 0, 0], rx, temperature)
        if on and not out[3]:
            return {**result, "good": False, "ended_s": round(since * 0.005, 2), "reason": out[5]}
        if since > 400 and not out[3]:
            return {**result, "good": False, "ended_s": 0.0, "reason": out[5]}
        on = bool(out[3])
        if len(usb) == 39 and usb[2] == 0xF2:
            estimate.append((k, int.from_bytes(usb[14:16], "big", signed=True) / 100))
        world.step(out[0], out[1], out[2], on)
        truth[k] = [world.sensed[a] for a in ("roll", "pitch", "yaw")]
        wheels[k] = (encoders[0] / 20, encoders[1] / 20, encoders[2])
    quiet = [slice(begin + m * TICKS_A_MINUTE + 200 * QUIET[0], begin + m * TICKS_A_MINUTE + 200 * QUIET[1]) for m in range(minutes)]
    sway = np.array([truth[q, :2].std(axis=0) for q in quiet])
    held = [slice(begin + m * TICKS_A_MINUTE + 200 * HELD[0], begin + m * TICKS_A_MINUTE + 200 * HELD[1]) for m in range(minutes)]
    creeping = [abs(float(truth[q.stop - 1, 2] - truth[q.start, 2])) * 60 / (HELD[1] - HELD[0]) for q in held]
    part = max(1, minutes // 6)
    late = {k: v for k, v in estimate}
    off = [abs(next(late[k] for k in range(q.stop - 1, 0, -1) if k in late) - float(truth[q, 0].mean())) for q in quiet]
    return {**result, "good": True,
            "sway_roll": [float(sway[:part, 0].mean()), float(sway[-part:, 0].mean())], "sway_pitch": [float(sway[:part, 1].mean()), float(sway[-part:, 1].mean())],
            "heading_creep": max(creeping), "estimate_off": max(off), "fastest_reaction_wheel": int(np.abs(wheels[begin:, :2]).max()),
            "fastest_drive_wheel": int(np.abs(wheels[begin:, 2]).max()), "largest_lean": float(np.abs(truth[begin + 400:, :2] - np.median(truth[begin:, :2], axis=0)).max())}


def prepare(library: str) -> None:
    FIRMWARE.append(fwcore.Firmware(Path(library)))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=300)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--minutes", type=int, default=30)
    parser.add_argument("--older-drive", action="store_true")
    parser.add_argument("--no-thermometer", action="store_true")
    parser.add_argument("--stops", type=int, default=0, help="so many runs may be ended by the drive wheel's speed rule")
    parser.add_argument("--library", type=Path, help="another build of the firmware core (versions.py), to compare; writes nothing")
    args = parser.parse_args()
    library = str(args.library.resolve() if args.library else fwcore.build())
    jobs = [(n, args.minutes, None if args.older_drive else monte_carlo.SLACK, not args.no_thermometer) for n in range(args.first, args.first + args.runs)]
    with multiprocessing.Pool(initializer=prepare, initargs=(library,)) as pool:
        results = pool.map(soak, jobs, chunksize=1)
    good = [r for r in results if r["good"]]
    started = [r for r in results if r["good"] or r["ended_s"] > 0]
    s = {"robots": len(results), "minutes": args.minutes, "never started": len(results) - len(started), "good": len(good),
         "failed": [r for r in results if not r["good"]]}
    for key in ("heading_creep", "estimate_off", "fastest_reaction_wheel", "fastest_drive_wheel", "largest_lean"):
        values = [r[key] for r in good]
        s[key] = {name: round(float(np.percentile(values, q)), 2) for name, q in (("median", 50), ("p95", 95), ("worst", 100)) if values}
    for key in ("sway_roll", "sway_pitch"):
        pairs = np.array([r[key] for r in good])
        s[key] = {"first minutes": round(float(np.median(pairs[:, 0])), 3), "last minutes": round(float(np.median(pairs[:, 1])), 3),
                  "worst last": round(float(pairs[:, 1].max()), 3), "most more": round(float((pairs[:, 1] / pairs[:, 0]).max()), 2)} if good else {}
    print(json.dumps(s, indent=1))
    if args.runs >= 300 and args.minutes >= 30 and not args.no_thermometer and not args.library:
        (OUT.with_name("soak-older-drive.json") if args.older_drive else OUT).write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8", newline="\n")
    ended = [r for r in started if not r["good"]]
    return 0 if len(ended) <= args.stops and all(r["reason"] == 5 for r in ended) else 1


if __name__ == "__main__":
    sys.exit(main())
