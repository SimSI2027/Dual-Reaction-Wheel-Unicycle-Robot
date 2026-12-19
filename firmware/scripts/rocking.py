# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Does a standing robot rock front to back, does it grow in two minutes, and how hard does a start throw it? By the sensor's delay. Simulated robots only.

    python firmware/scripts/rocking.py                # robots 5000 to 5159 on each drive, about a quarter of a minute
    python firmware/scripts/rocking.py --delay 1      # every robot with that many ticks of 5 ms more delay, instead of 0 to 2 by chance

PLAN-F1 tasks 11 and 18 (proposals 4 and 6). Rocking: the front-to-back rate between 2 and 7 Hz, rms, in stretches of 10 s of a run of 120 s. Asked: the last stretch no more
than twice the first, and under 6 deg/s in 19 of 20 robots. The throw: the largest rate in the first half second of a free start 1.25 deg off; asked: under 25 deg/s
in 19 of 20. The robots are monte_carlo.py's. A report, not a test; it writes nothing. Nothing here touches a robot.
"""

from __future__ import annotations

import argparse
import multiprocessing
import sys

import monte_carlo
import numpy as np
from monte_carlo import fwcore, scenario


def band(rate: np.ndarray) -> float:
    """rms between 2 and 7 Hz"""
    x, window = rate - rate.mean(), np.hanning(len(rate))
    spectrum, f = np.fft.rfft(x * window), np.fft.rfftfreq(len(x), scenario.DT)
    return float(np.sqrt(2 * (np.abs(spectrum[(f >= 2) & (f < 7)]) ** 2).sum() / (window ** 2).sum() / len(x)))


def one(job: tuple) -> tuple | None:
    """(ticks of delay, rocking in the first 10 s, in the last, the start's throw), or None if it did not stand."""
    number, belt, delay = job
    p, extra = monte_carlo.robot(number, belt)
    place, ticks = p["place"], extra["delay_ticks"] if delay is None else delay
    pitch = []
    for off, let_go, seconds in ((0.0, 6.2, 130.0), (1.25 if number % 2 else -1.25, 6.0, 8.0)):
        scn = {"title": "rocking", "duration_s": seconds, "robot": {}, "actions": [{"at": 6.0, "do": "start"}, {"at": let_go, "do": "hold", "value": False}]}
        rec = scenario.play(monte_carlo.FIRMWARE[0], scn, params=p, roll=place["roll_balance"], pitch=place["pitch_balance"] + off, delay_ticks=ticks, seed=number)
        runs = rec.runs()
        if not runs or runs[0][1] is not None:
            return None
        pitch.append(np.array(rec.truth)[:, 1])
    rate, start = np.diff(pitch[0]) / scenario.DT, pitch[1][1200:1304]
    return ticks, band(rate[2000:4000]), band(rate[24000:26000]), float(np.abs(start[4:] - start[:-4]).max() / (4 * scenario.DT))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=160)
    parser.add_argument("--first", type=int, default=5000)
    parser.add_argument("--delay", type=int, help="ticks of 5 ms")
    args = parser.parse_args()
    library = str(fwcore.build())
    for drive, belt in (("belt", monte_carlo.SLACK), ("older drive", None)):
        with multiprocessing.Pool(initializer=monte_carlo.prepare, initargs=(library, belt, None)) as pool:
            results = pool.map(one, [(n, belt, args.delay) for n in range(args.first, args.first + args.runs)], chunksize=2)
        stood = np.array([r for r in results if r])
        print(f"{drive}: {len(stood)} of {len(results)} stood; rocking more than doubled, to over 2 deg/s, in {int(((stood[:, 2] > 2 * stood[:, 1]) & (stood[:, 2] > 2)).sum())}")
        for ticks in sorted(set(stood[:, 0])):
            s = stood[stood[:, 0] == ticks]
            said = [f"{what} {np.percentile(s[:, k], 50):4.1f} / {np.percentile(s[:, k], 95):4.1f}" for k, what in ((1, "first 10 s"), (2, "last 10 s"), (3, "throw at the start"))]
            print(f"  sensor {5 * ticks:2.0f} ms later, {len(s):3} robots, deg/s (middle / 19 of 20): {', '.join(said)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
