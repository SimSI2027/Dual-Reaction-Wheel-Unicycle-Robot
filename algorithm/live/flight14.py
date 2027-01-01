# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Flight 14's blocks (docs/firmware/FLIGHT-14.md), as whole.py flies them: `python algorithm/live/whole.py --day 14`.

One start a run, twelve minutes a run, every run from the rear centre. A block is (turning law, driving law, steps); whole.py ends every block with
"come home" and five seconds of standing. ASKS says for each block what it asks, what is measured and how many repeats make the answer sure.
No block is a limit run: the tests that fall on purpose are a day of their own.
"""
from __future__ import annotations


def eight(first: int, seconds: float = 45.0) -> list[tuple]:
    """The endless eight near home: 31 cm ahead, half round on the spot against the first circle (that winds the wheels the way the circle unwinds them), the
    radius, then the figure; `first` +1: its first circle goes to the left."""
    return [("way", 6), ("turn", -180 * first), ("stand", 2), ("radius", 15), ("eight", first, seconds), ("stand", 20)]


def marks(sets: int) -> list[tuple]:
    """Drives to a mark and standing on it, under one set: the calm after a drive is where 3.8.0 pushed."""
    return [("set", sets), ("roll", 12, 1.0), ("rolled", 12), ("stand", 15), ("roll", -6, 0.8), ("rolled", 12), ("stand", 15),
            ("roll", 10, 0.9), ("rolled", 12), ("stand", 15), ("roll", -16, 1.2), ("rolled", 12), ("stand", 15), ("set", 10)]


# (arcs of 30 and 60 deg: since the attack of F30 the fence judges where an arc would roll on to also while another waits, and arcs of 45 and 90 at 0.45 m/s face the side for it)
SLALOM = [("radius", 20), ("roll", 22, 0.6), ("arc", 30, 0.2), ("arc", -60, 0.2), ("arc", 60, 0.2), ("arc", -30), ("rolled", 20), ("stand", 10)]
CIRCLES = [("way", 8), ("radius", 15), ("roll", 6, 0.3), ("arc", 360), ("rolled", 20), ("stand", 10), ("roll", -6, 0.3), ("rolled", 10),
           ("roll", 6, 0.3), ("arc", -360), ("rolled", 20), ("stand", 10)]

BLOCKS = {
    "the calm": (1, 3, [("stand", 40)]),
    "the eight, left first": (2, 3, eight(1)),
    "the eight, right first": (2, 3, eight(-1)),
    "to a mark and stand, set 10": (1, 3, marks(10)),
    "to a mark and stand, set 9": (1, 3, marks(9)),
    "a tight circle each way": (2, 3, CIRCLES),
    "the slalom": (2, 3, SLALOM),
    "the long leg": (1, 3, [("roll", 40, 2.6), ("rolled", 10), ("stand", 10), ("roll", -40, 2.6), ("rolled", 10), ("stand", 10)]),
    "spins on the spot": (2, 1, [("turn", 360), ("stand", 5), ("turn", -360), ("stand", 5)]),
}

# What each block asks, what is measured, and how many repeats make the answer sure.
ASKS = {
    "the calm": ("Does it stand without a push out of the calm, and how far does the gyro's zero move in a cold run?",
                 "pushes past 2,500 with no order; jagged seconds; the share of time a wheel is above 50; the heading's drift at the next start",
                 "once at the beginning of each run: 40 s; all calm of the day is counted with it"),
    "the eight, left first": ("How many laps does the endless eight fly, what does a lap cost the purse, how far does the lean get?",
                              "laps (note 36), the lean told and whether the body said no, the middle of A + B each lap (note 37), how it ended",
                              "2 in run A, 3 in run B, 2 in run C, and as many to the right: 14 on the day, more if a run has time left; the median is sure within a lap from 8 on"),
    "the eight, right first": ("The same, its first circle to the right: which way round is the cheaper one?",
                               "as the eight, left first; the two are compared lap for lap",
                               "as many as left first, in turn with them"),
    "to a mark and stand, set 10": ("Silk: does it stay where a drive ended, within 6 cm, without a push?",
                                    "pushes out of the calm per 800 s; how far from the mark it stands, 5 s after the drive; jagged seconds",
                                    "2 blocks in each of runs A and B, 1 in run C: 20 drives and 300 s of calm; 3 in 800 s against 33 shows after 200 s"),
    "to a mark and stand, set 9": ("The same drives as they were on flight 13: the pushes again, on the same day and floor?",
                                   "as under set 10, in pairs 10, 9, 9, 10 so that the battery and the warmth are the same for both",
                                   "as many as under set 10"),
    "a tight circle each way": ("Does a circle of 15 cm end on its target, and is the fence silent near home?",
                                "the heading after each circle against 360 deg; the fence's words; A + B a degree, left against right",
                                "2 circles a block, 1 to 2 blocks a run: 4 or more each way on the day"),
    "the slalom": ("Four arcs as one path under the fence that now judges the roll-on point: does it flow, is it ended falsely?",
                   "arcs flown of 4; the fence's words; how far to the side it gets",
                   "1 to 2 a run"),
    "the long leg": ("Two metres out and back late in a run: is the doubt of the heading right by then?",
                     "the fence's words with the place it names; where it stands against the mark; the pull after each drive",
                     "1 to 2 a run, the later the better"),
    "spins on the spot": ("A full turn each way on the spot: what does the purse get back, how far off is the heading after 720 deg?",
                          "A + B before and after; the heading against the start",
                          "1 a run"),
}

# Run A is the cold one: the gyro's zero still moves and the doubt of the heading grows all run, so its eights come first, while the fence still has room for them.
A = ["the calm", "the eight, left first", "the eight, right first", "the eight, left first", "the eight, right first", "a tight circle each way", "the slalom",
     "to a mark and stand, set 10", "to a mark and stand, set 9", "to a mark and stand, set 9", "to a mark and stand, set 10", "the long leg", "spins on the spot"]
B = ["the calm", "the eight, left first", "the eight, right first", "the slalom", "the eight, left first", "the eight, right first", "a tight circle each way",
     "the eight, left first", "the eight, right first", "to a mark and stand, set 10", "to a mark and stand, set 9", "to a mark and stand, set 9",
     "to a mark and stand, set 10", "the long leg", "spins on the spot"]
C = ["the calm", "the eight, left first", "the eight, right first", "the long leg", "a tight circle each way", "the slalom", "the eight, left first",
     "the eight, right first", "spins on the spot", "to a mark and stand, set 10", "the long leg", "a tight circle each way"]
RUNS = [A, B, C]
