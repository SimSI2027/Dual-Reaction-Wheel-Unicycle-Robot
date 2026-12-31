# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How jagged a flown robot balances front to back while it stands, and how far its drive wheel goes in each turn (flight 7). No robot.

    python jagged.py <group>=<session folder in incoming/>:<run,run...>[+<folder>:<run>...] <group>=...      # default: flights 6, 7 and 8

A run is counted from 1 in its folder, as run_line.py counts. Fast data at 25 rows a second for all, from 6 s into the run.
standing    whole seconds in which the wheel goes less than 1.5 counts a tick in the mean. A **flip**: the drive's command changes by more than 300 PWM from one
            row to the next, the other way than the last such change; a jagged second has 4 or more. The body's rate: the mean change of pitch, deg/s
the way     from a turn's order to the next order: how far the drive wheel goes to and fro (its whole width, not where it ends), cm
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "prep"), str(HERE.parents[3] / "firmware" / "scripts")]
import exact  # noqa: E402
import flight_report  # noqa: E402
import run_line  # noqa: E402

INCOMING = HERE.parent / "incoming"
DEFAULT = ["flight6=2026-12-27-g:1,2,3,4,5,7,8", "flight7=2026-12-28-a:1+2026-12-28-b:1,2,3,5,6,7,8,9,10,11", "flight8=2026-12-28-c:1,2,3,4,5,6,7,8,9,10", "flight9=2026-12-29-a:1,2,3,4,5,6,7,8", "flight10=2026-12-30-a:1,2,3,4,5,6,7", "flight11=2026-12-30-b:1,2,3,4,5,6,7", "turns6=2026-12-27-g:1,5", "turns7=2026-12-28-b:2", "flight12=2026-12-31-a:1,3,4,5,6,7,8,9,10,11"]
FLIP_PWM, JAGGED, STANDS = 300.0, 4, 1.5


def said(values: list[float], digits: int = 1) -> str:
    return f"{np.median(values):.{digits}f} ({np.percentile(values, 90):.{digits}f})" if values else "-"


def standing(lines: list[dict], began: float, ended: float) -> list[tuple[int, float]]:
    """(flips, the body's rate in deg/s) of each second in which it stands."""
    rows = run_line.at_25([x for x in lines if x.get("k") == "fd" and began + 6.0 <= x["t"] <= ended])
    out = []
    for i in range(0, len(rows) - 25, 25):
        second = rows[i:i + 25]
        if abs(np.mean([x["drive"] for x in second])) > STANDS:
            continue
        step = np.diff([float(x["pwm_c"]) for x in second])
        ways = np.sign(step[np.abs(step) > FLIP_PWM])
        out.append((int(np.sum(ways[1:] != ways[:-1])), float(np.abs(np.diff([x["pitch"] for x in second])).mean() * 25)))
    return out


def ways(lines: list[dict], began: float, ended: float) -> dict[int, list[float]]:
    """{degrees asked: the wheel's way in each such turn, cm}"""
    rows = [x for x in lines if x.get("k") == "fd" and began <= x["t"] <= ended]
    t = np.array([x["t"] for x in rows])
    place = np.cumsum(np.array([x["drive"] for x in rows], float) * np.clip(np.diff(t, prepend=t[0]), 0, 0.2) / 0.005) * flight_report.M * 100
    orders, out = [*exact.orders_of(lines, began, ended), (ended, "end", 0.0)], {}
    for (at, what, deg), (until, _, _) in zip(orders, orders[1:]):
        here = (t >= at) & (t <= until)
        if what == "turn" and here.sum() >= 5:
            out.setdefault(abs(round(deg)), []).append(float(np.ptp(place[here])))
    return out


def main() -> int:
    print("| | Seconds it stands | Jagged (4 flips or more) | Flips a second | The body's rate, deg/s | The wheel's way in a turn, cm |\n|---|---|---|---|---|---|")
    for group in sys.argv[1:] or DEFAULT:
        name, _, parts = group.partition("=")
        seconds, way = [], {}
        for part in parts.split("+"):
            folder, _, numbers = part.partition(":")
            lines = run_line.read(INCOMING / folder / "recording.jsonl.gz")
            runs = run_line.runs_of(lines)
            for n in map(int, numbers.split(",")):
                seconds += standing(lines, *runs[n - 1])
                for deg, more in ways(lines, *runs[n - 1]).items():
                    way.setdefault(deg, []).extend(more)
        flips = [f for f, _ in seconds]
        bad = sum(f >= JAGGED for f in flips)
        print(f"| {name} | {len(seconds)} | {bad} ({100 * bad / max(1, len(flips)):.0f} %) | {said(flips, 0)} | {said([r for _, r in seconds])} | "
              + "; ".join(f"{deg} deg: {said(way[deg])}, {len(way[deg])} turns" for deg in sorted(way)) + " |")
    print("\nMiddle, and in brackets nine in ten under.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
