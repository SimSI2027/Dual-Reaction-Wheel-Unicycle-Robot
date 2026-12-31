# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Are the hold's sets 5 and 7 what they were in 3.6.0, tick for tick? The code of 3.6.0, from its own commit, is built beside today's with the same door to the
simulated robot; the same robots get the same orders under each set, and every value of every tick is compared. Nothing here talks to a robot.

    python algorithm/live/same.py            # 3 robots in each world, sets 5 and 7, two pairs of laws: under a minute

3.7.0 (F28) adds set 8, takes the sets 2, 3, 4 and 6 out for room (the owner: "sets 5 and 7 stay tick for tick; every other set may go, but keep the old law the guard
needs") and changes neither 5 nor 7: a run that differs is named with its tick and its largest lean. (3.6.0 was held against 3.5.0 the same way, sets 0 to 6; 3.5.0 against
3.4.0, sets 0 to 5.) Set 8 is 3.7.0's set after switch-on, and it may do things its own way from the first tick, before any set is told. So today's code is built here with
set 7 after switch-on, as 3.6.0 has it: what is compared is each set's code from the same start. On the robot `67 01 07` gives set 7 from the tick it is taken.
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
import bench  # noqa: E402
import build  # noqa: E402
import workers  # noqa: E402
from bench import C  # noqa: E402

BEFORE = ("3.6.0", "fcd2609")          # firmware/scripts/versions.py
SETS = (5, 7)
ORDERS = ((0x65, 16, 900), (0x10, 90, 500), (0x65, 28, 500), (0x10, -90, 400), (0x65, -20, 700), (0x10, 360, 900), (0x64, 0, 1600))   # (command, argument, ticks)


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
    kind, number, hold, laws = job
    logs = []
    for name in ("before", "same"):
        f = bench.Flight(str(build.library(name)), kind, number)
        parts = [f.up(3.0, hold, *laws)]
        for code, arg, ticks in ORDERS:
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
    build.build("same", "HOLD_FIRST=7u")
    jobs = [(kind, number, hold, laws) for kind in bench.JUDGES for number in range(1, args.robots + 1) for hold in SETS for laws in ((1, 1), (3, 3))]
    with workers.Pool() as pool:
        rows = pool.map(one, jobs)
    bad = [r for r in rows if r[5] >= 0]
    for kind, number, hold, laws, n, first, leans, fell in bad:
        print(f"{kind} robot {number}, set {hold}, laws {laws}: differs from tick {first} of {n} (it leans up to {leans:.1f} deg{', and falls' if fell else ''})")
    print(f"SIMULATED. Sets 5 and 7 against {BEFORE[0]}: {len(rows)} runs ({len(bench.JUDGES)} worlds, {args.robots} robots, {len(SETS)} sets, the laws 1 and 3), {sum(r[4] for r in rows)} ticks, "
          f"{len(bench.COLUMNS)} values each: {'every one the same' if not bad else f'{len(bad)} runs differ'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
