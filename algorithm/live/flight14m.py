# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Flight 14 as F32 made it (docs/firmware/FLIGHT-14.md: the map and the ring), as whole.py flies it: `python algorithm/live/whole.py --day 14m --sets 11 --runs 1`.

One start, up to 45 minutes, from the rear centre. A block is (turning law, driving law, steps); whole.py ends every block with "come home", five seconds of
standing and the question "Am I home and straight?" (answered only with LIVE_WORD=1). The same list as the app's TestPattern.Flight14Map, without what the app
decides in flight: a block whose answer is sure is flown again here, and one that broke off is not begun again.
"""
from __future__ import annotations

AS_BUILT = ("dial", 255, 255)


def ring(cm: int, way: int, dial: int = 38) -> list[tuple]:
    """rounds on a circle of so many cm, the first to the left (way +1) or to the right; 100 s of it (76 for a ring with no room for an S), then home"""
    return [("ring", cm, way, dial, 76.0 if cm < 30 else 100.0)]


MARKS = [AS_BUILT, ("roll", 12, 1.0), ("rolled", 12), ("stand", 15), ("roll", -6, 0.8), ("rolled", 12), ("stand", 15), ("roll", 10, 0.9), ("rolled", 12), ("stand", 15),
         ("roll", -16, 1.2), ("rolled", 12), ("stand", 15)]
LEG = [AS_BUILT, ("roll", 40, 2.6), ("rolled", 10), ("stand", 10), ("roll", -40, 2.6), ("rolled", 10), ("stand", 10)]

BLOCKS = {
    "the safe zone run": (1, 3, [("walk", False)]),
    "the calm": (1, 3, [AS_BUILT, ("stand", 40)]),
    "to a mark and stand": (1, 3, MARKS),
    "the long leg": (1, 3, LEG),
}
for _cm in (45, 40, 35, 30):
    for _way, _side in ((1, "left"), (-1, "right")):
        BLOCKS[f"the ring, {_cm} cm, {_side} first"] = (2, 3, ring(_cm, _way))
for _cm in (40, 30):
    for _way, _side in ((1, "left"), (-1, "right")):
        BLOCKS[f"the ring, {_cm} cm, faster, {_side} first"] = (2, 3, ring(_cm, _way, 45))
for _cm in (25, 20, 15):
    for _way, _side in ((1, "left"), (-1, "right")):
        BLOCKS[f"the tight ring, {_cm} cm, to the {_side}"] = (2, 3, ring(_cm, _way))


def rings(side: str) -> list[str]:
    other = "right" if side == "left" else "left"
    return [f"the ring, {cm} cm, {side} first" for cm in (45, 40, 35, 30)] + [f"the tight ring, {cm} cm, to the {s}" for cm in (25, 20, 15) for s in (side, other)]


def best(side: str) -> list[str]:
    other = "right" if side == "left" else "left"
    return [f"the ring, 40 cm, {side} first", f"the tight ring, 20 cm, to the {side}", f"the tight ring, 20 cm, to the {other}", "the long leg"]


RUN = (["the safe zone run", "the calm", *rings("left"), "to a mark and stand", "the ring, 40 cm, faster, left first", "the ring, 30 cm, faster, left first", "the long leg",
        *rings("right"), "to a mark and stand", "the ring, 40 cm, faster, right first", "the ring, 30 cm, faster, right first", "the long leg", *best("left"),
        *rings("left"), "the ring, 40 cm, faster, left first", *best("right"), *best("left"), *best("right")])
RUNS = [RUN]
