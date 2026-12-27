# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How long the radio from the robot falls silent, and what that costs at 50 and at 25 readings a second. Every recording with fast data; no robot.

    python docs/research/data-pack/scripts/link_silence.py [more recording folders]        about 10 s

A silence is the time between two notifications while the fast data is on. The robot goes on writing 870 bytes a second at 50 (550 at 25) into its Bluetooth
module meanwhile; when the module's buffer is full the oldest bytes are lost, a piece of the stream jumps ahead, and what lies behind it is sent twice. The
place and the direction are the robot's own (notes 6 and 7, firmware 2.5.0 on).
"""

import gzip
import json
import math
import sys
from pathlib import Path

INCOMING = Path(__file__).resolve().parents[1] / "incoming"
LONG = 0.24  # s: at 50 a second the module's buffer is about full


def look(path):
    """(seconds at 50, seconds at 25, the long silences, seconds in a run at the far end facing back, seconds in a run with a place)."""
    seconds, silences, last, every, seen, place, yaw, run, far, placed = {4: 0.0, 8: 0.0}, [], None, 0, 0.0, None, None, False, 0.0, 0.0
    for line in gzip.open(path, "rt", encoding="utf-8"):  # noqa: SIM115
        row = json.loads(line)
        kind = row.get("k")
        if kind == "state":
            run = row.get("running", False)
        elif kind == "fn" and row["what"] == 6:
            place = (row["a"], row["b"])
        elif kind == "fd":
            every, seen, yaw = row["every"], row["t"], row["yaw"]
        elif kind == "rx":
            every = every if row["t"] - seen < 3 else 0
            if last is not None and every and row["t"] - last < 2:
                gap = row["t"] - last
                seconds[every] += gap
                back = run and place is not None and place[0] > 60 and math.cos(math.radians(yaw)) < -0.8
                far += gap * back
                placed += gap * (run and place is not None)
                if gap > LONG:
                    silences.append((last, gap, 200 // every, run, place, yaw, back))
            last = row["t"]
    return seconds, silences, far, placed


def main():
    folders = [Path(a) for a in sys.argv[1:]] or sorted(INCOMING.glob("2026-12-2[3-9]-*"))
    total, found, far, placed = {4: 0.0, 8: 0.0}, [], 0.0, 0.0
    for folder in folders:
        seconds, silences, back, known = look(folder / "recording.jsonl.gz")
        if sum(seconds.values()) < 20:
            continue
        print(f"{folder.name}: {seconds[4] / 60:.1f} min at 50, {seconds[8] / 60:.1f} at 25; {len(silences)} silences over {LONG} s")
        for at, gap, rate, run, place, yaw, _ in silences:
            print(f"    {at:7.1f} s: {gap * 1000:.0f} ms at {rate} a second, {'in a run' if run else 'lying'}" + (f", {place[0]} cm ahead of home, facing {yaw:.0f} deg" if run and place else ""))
        for key in total:
            total[key] += seconds[key]
        found, far, placed = found + silences, far + back, placed + known
    print(f"\nin all {total[4] / 60:.1f} min at 50 and {total[8] / 60:.1f} at 25; {len(found)} silences over {LONG} s, the longest {1000 * max((s[1] for s in found), default=0):.0f} ms")
    if placed:
        runs = [s for s in found if s[3] and s[4]]
        print(f"in runs with a known place: {sum(s[6] for s in runs)} of {len(runs)} at the far end (over 60 cm ahead) facing back, where the robot spent {100 * far / placed:.0f} % of that time")


if __name__ == "__main__":
    main()
