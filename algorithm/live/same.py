# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Are the hold's sets 0, 1, 8, 9 and 10 what they were in 3.9.0, tick for tick? The code of 3.9.0, from its own commit, is built beside today's with the same door to
the simulated robot; the same robots get the same orders under each set, and every value of every tick is compared. Nothing here talks to a robot.

    python algorithm/live/same.py            # 3 robots in each world, sets 0, 1, 8, 9 and 10, two pairs of laws, five lists of orders: about a minute

3.9.1 (F32) adds set 11 (the owner: "New behaviour is set 11; set 10 stays tick for tick"). Today's code is built here with set 10 after switch-on, as 3.9.0 has
it; on the robot `67 01 0A` gives set 10 from the tick it is taken. The fifth list of orders has what 3.9.0 brought: the endless eight and a drive to a mark, with
the landing told. Command 6A, which 3.9.1 takes again under set 11, is sent in it too: the sets before refuse it, as 3.9.0 does. What follows is what was written
for 3.9.0, which was held against 3.8.0 the same way.

3.9.0 (F30) adds set 10 (the owner: "Set 9 stays tick for tick as the way back; set 8 may go. New behaviour is set 10"). Set 8 stayed: it cost nothing to keep. Today's
code is built here with set 9 after switch-on, as 3.8.0 has it; on the robot `67 01 09` gives set 9 from the tick it is taken. The fourth list of orders tells a
landing first, so that 3.8.0's fence is in the comparison, and drives at its edges. What follows is what was written for 3.8.0.

3.8.0 (F29) adds set 9 and takes the sets 5 and 7 out for room (the owner: "Only forward: sets 5 and 7 may go, for room. Set 8 stays tick for tick as the way back.
New behaviour is set 9"); 0 and 1 are the old law the guard hands the robot to. A run that differs is named with its tick and its largest lean. (3.7.0 was held against
3.6.0 the same way, sets 5 and 7; 3.6.0 against 3.5.0, sets 0 to 6.) Set 9 is 3.8.0's set after switch-on, and it may do things its own way from the first tick, before
any set is told. So today's code is built here with set 8 after switch-on, as 3.7.0 has it: what is compared is each set's code from the same start. On the robot
`67 01 08` gives set 8 from the tick it is taken. The second list of orders has what 3.7.0 brought: an arc on a told radius, a limit run, a push in a drive. No landing
is told here: 3.8.0's fence is off until it is (algorithm/live/fence.py tests it).
"""
from __future__ import annotations

import argparse
import io
import subprocess
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench
import workers
from bench import C

import build

BEFORE = ("3.9.0", "0ba5152")          # firmware/scripts/versions.py
SETS = (0, 1, 8, 9, 10)
ORDERS = (((0x65, 16, 900), (0x10, 90, 500), (0x65, 28, 500), (0x10, -90, 400), (0x65, -20, 700), (0x10, 360, 900), (0x64, 0, 1600)),   # (command, argument, ticks)
          ((0x67, 0x021E, 20), (0x65, 40, 500), (0x10, 900, 700), (0x64, 0, 1500), (0x69, 0x0110, 60), (0x65, 24, 800), (0x69, 0, 100), (0x65, 30, 300), (0x67, 2, 500),
           (0x65, -16, 600), (0x69, 0x0308, 400), (0x64, 0, 1400)),
          # (the second attack, F29: an arc inside a limit run, turns ordered against an arc under way, rounds)
          ((0x69, 0x020C, 60), (0x65, 40, 400), (0x10, 900, 800), (0x69, 0, 100), (0x65, 40, 500), (0x10, 450, 100), (0x10, -900, 100), (0x10, 450, 600), (0x64, 0, 1500),
           (0x65, 40, 500), (0x10, 3600, 20), (0x10, 3600, 2400), (0x64, 0, 1500)),
          # 3.9.0 (F30): the landing told (3.15 m ahead, 0.45 behind, 0.60 to either side), so that the fence is in it: a sprint beyond its end, a drive to the side, a circle, home
          ((0x6C, 0x0C3F, 20), (0x6C, 0x0D09, 20), (0x6C, 0x0E0C, 20), (0x6C, 0x0F0C, 20), (0x65, 40, 1300), (0x65, 40, 2400), (0x10, 900, 700), (0x65, 28, 2400),
           (0x67, 0x0214, 20), (0x65, 16, 500), (0x10, 3600, 2400), (0x64, 0, 1500), (0x10, 3600, 1200), (0x10, -3600, 1200), (0x65, -20, 1600)),
          # 3.9.1 (F32): what 3.9.0 brought, with the landing told: the endless eight (three circles in turn), a drive to a mark, three circles the same way (set 11's
          # ring: rounds under the sets before), and command 6A, which only set 11 takes
          ((0x6C, 0x0C3F, 20), (0x6C, 0x0D09, 20), (0x6C, 0x0E0C, 20), (0x6C, 0x0F0C, 20), (0x65, 16, 700), (0x10, -1800, 500), (0x67, 0x020F, 20), (0x65, 40, 20), (0x10, 3600, 20),
           (0x10, -3600, 20), (0x10, 3600, 4000), (0x64, 0, 1600), (0x6A, 0x0000, 10), (0x6A, 0x4000, 10), (0x6A, 0x8000, 100), (0x65, 12, 900), (0x65, -12, 900),
           (0x67, 0x021E, 20), (0x65, 40, 20), (0x10, 3600, 20), (0x10, 3600, 20), (0x10, 3600, 3000), (0x64, 0, 1600)))


def before() -> str:
    """The core of the version before in firmware/build/before/core; returns it as seen from firmware/."""
    folder = build.FW / "build" / "before" / "core"
    folder.mkdir(parents=True, exist_ok=True)
    data = subprocess.run(["git", "archive", BEFORE[1], "firmware/core"], cwd=build.ROOT, check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for member in tar.getmembers():
            if member.isfile():
                (folder / Path(member.name).name).write_bytes(tar.extractfile(member).read())
    return "build/before/core"


def one(job: tuple) -> tuple:
    kind, number, hold, laws, orders = job
    logs = []
    for name in ("before", "same"):
        f = bench.Flight(str(build.library(name)), kind, number)
        parts = [f.up(3.0, hold, *laws)]
        for code, arg, ticks in ORDERS[orders]:
            if f.over:      # (it fell or was stopped: in both alike, or the logs differ)
                break
            f.order(code, arg)
            parts.append(f.run(ticks))
        logs.append(np.concatenate(parts))
    a, b = logs
    n = min(len(a), len(b))
    differ = np.nonzero((a[:n] != b[:n]).any(axis=1))[0]
    first = int(differ[0]) if len(differ) else (n if len(a) != len(b) else -1)
    return kind, number, hold, laws, len(b), first, float(np.abs(b[:, C["pitch"]]).max()), bench.fell(b)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("robots", nargs="?", type=int, default=3)
    args = ap.parse_args(argv)
    build.build("before", core=before())
    build.build("same", "HOLD_FIRST=10u")
    jobs = [(kind, number, hold, laws, orders) for kind in bench.JUDGES for number in range(1, args.robots + 1) for hold in SETS for laws in ((1, 1), (3, 3)) for orders in range(len(ORDERS))]
    with workers.Pool() as pool:
        rows = pool.map(one, jobs)
    bad = [r for r in rows if r[5] >= 0]
    for kind, number, hold, laws, n, first, leans, fell in bad:
        print(f"{kind} robot {number}, set {hold}, laws {laws}: differs from tick {first} of {n} (it leans up to {leans:.1f} deg{', and falls' if fell else ''})")
    print(f"SIMULATED. Sets {', '.join(str(x) for x in SETS)} against {BEFORE[0]}: {len(rows)} runs ({len(bench.JUDGES)} worlds, {args.robots} robots, {len(SETS)} sets, the laws 1 and 3, {len(ORDERS)} lists of orders), {sum(r[4] for r in rows)} ticks, "
          f"{len(bench.COLUMNS)} values each: {'every one the same' if not bad else f'{len(bad)} runs differ'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
