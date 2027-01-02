# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Flight 14's blocks as F30 planned them (docs/firmware/history/FLIGHT-14-F30.md; not flown: F32's are flight14m.py), as whole.py flies them: `python algorithm/live/whole.py --day 14`.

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


# An S of two arcs of 45 deg: it ends a hand's width to the left, heading as before. (Flight 13's slalom of four arcs, 45, 90, 90 and 45 deg, is not in the day:
# simulated, the fence ended it every time, 29 of 32 falsely, and three robots fell in it. It turns its side to the landing's edge at 0.45 m/s, and since the
# attack of F30 the fence judges where an arc would roll on to also while another waits. The S is ended as often: it is flown once, to see that on the floor.)
S_CURVE = [("radius", 20), ("roll", 16, 0.6), ("arc", 45, 0.2), ("arc", -45), ("rolled", 20), ("stand", 10)]
CIRCLES = [("way", 8), ("radius", 15), ("roll", 6, 0.3), ("arc", 360), ("rolled", 20), ("stand", 10), ("roll", -6, 0.3), ("rolled", 10),
           ("roll", 6, 0.3), ("arc", -360), ("rolled", 20), ("stand", 10)]

BLOCKS = {
    "the calm": (1, 3, [("stand", 40)]),
    "the eight, left first": (2, 3, eight(1)),
    "the eight, right first": (2, 3, eight(-1)),
    "to a mark and stand, set 10": (1, 3, marks(10)),
    "to a mark and stand, set 9": (1, 3, marks(9)),
    "a tight circle each way": (2, 3, CIRCLES),
    "an S of two arcs": (2, 3, S_CURVE),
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
                              "2 in run A, 1 in run B, 2 in run C, and as many to the right: 10 on the day, 4 more with each run C flown again; the median is sure within a lap from 8 on"),
    "the eight, right first": ("The same, its first circle to the right: which way round is the cheaper one?",
                               "as the eight, left first; the two are compared lap for lap",
                               "as many as left first, in turn with them"),
    "to a mark and stand, set 10": ("Silk: does it stay where a drive ended, within 6 cm, without a push?",
                                    "pushes out of the calm per 800 s; how far from the mark it stands, 5 s after the drive; jagged seconds",
                                    "1 block in run A, 2 in run B, 1 in run C: 16 drives and 240 s of calm after a drive; 3 in 800 s against 33 shows after 200 s"),
    "to a mark and stand, set 9": ("The same drives as they were on flight 13: the pushes again, on the same day and floor?",
                                   "as under set 10, in pairs 10, 9, 9, 10 so that the battery and the warmth are the same for both",
                                   "1 block in run A, 2 in run B: 12 drives"),
    "a tight circle each way": ("Does a circle of 15 cm end on its target, and is the fence silent near home?",
                                "the heading after each circle against 360 deg; the fence's words; A + B a degree, left against right",
                                "2 circles a block, a block a run: 3 each way, and 1 more with each run C flown again"),
    "an S of two arcs": ("Two arcs as one path under the fence that now judges where an arc rolls on to: is it ended, and rightly?",
                         "arcs flown of 2; the fence's words and the place it names; how far to the side it gets",
                         "once, in run C: simulated, the fence ends it every time, two times in three falsely; one flight says whether the floor agrees"),
    "the long leg": ("Two metres out and back late in a run: is the doubt of the heading right by then?",
                     "the fence's words with the place it names; where it stands against the mark; the pull after each drive",
                     "1 to 2 a run, the later the better"),
    "spins on the spot": ("A full turn each way on the spot: what does the purse get back, how far off is the heading after 720 deg?",
                          "A + B before and after; the heading against the start",
                          "1 in run A, 1 in run C"),
}

# Run A is the cold one: the gyro's zero still moves and the doubt of the heading grows all run, so its eights come first, while the fence still has room for them.
# (The same lists as the app's TestPattern.Flight14Eights, Flight14Silk and Flight14Ride: about 570 s each with eights of one lap.)
A = ["the calm", "the eight, left first", "the eight, right first", "the eight, left first", "the eight, right first", "a tight circle each way", "spins on the spot",
     "to a mark and stand, set 10", "to a mark and stand, set 9", "the long leg"]
B = ["the calm", "the eight, left first", "the eight, right first", "to a mark and stand, set 10", "to a mark and stand, set 9", "to a mark and stand, set 9",
     "to a mark and stand, set 10", "a tight circle each way", "the long leg"]
C = ["the calm", "the eight, left first", "the eight, right first", "the long leg", "a tight circle each way", "an S of two arcs", "the eight, left first",
     "the eight, right first", "spins on the spot", "to a mark and stand, set 10", "the long leg"]
RUNS = [A, B, C]
