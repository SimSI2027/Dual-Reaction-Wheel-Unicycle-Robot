# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F29, TEN SPINS: how many circles on end the physics allows, and what would change it. MATHEMATICS on the model fitted to flight 11; nothing here flies.

    python algorithm/spins.py

The tyre's part of the model (algorithm/model.py), in a steady circle to the left at v m/s round r m, leaning as the circle asks, ph = atan(v2 / (g r)):

    z   = (w - v (ph + camber) / R) lr / v      deg the contact patch is twisted: the turning, less what a leaning wheel rolls round by itself (a cone)
    A+B = -(kp z + dz w) / kz                   units a second the two reaction wheels must give: what the tyre does not

To the right the camber counts against the turn. Rolling straight (w = 0, ph = 0) the same equations leave A+B = +kp lr camber / (R kz) a second, at any
speed: THE PULL, which winds the wheels back from what a circle to the left took. So:

 1. a circle ON END costs what the table says, and the wheels' purse carries so many rounds;
 2. a circle that costs nothing is the one whose turning the cone and the pull give by themselves: its radius is printed, and it does not fit the landing;
 3. a PERIODIC round is a half round at speed, then a straight at a crawl until the pull has paid for it: the seconds and the metres of those straights
    are printed. That is what firmware 3.8.0 flies (control_turn.c, round9);
 4. what would change it: the camber (a weight on the right), the tyre, the reaction wheels, the top speed.

The purse: the rules end an arc with a wheel at 84 units, so A + B has 168 either way, 336 from one end to the other (the circle begun wound the other way);
less what must stay free to stand the body up from its lean (7 units of A - B a degree under set 9): |A + B| within 220 - 7 lean.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model

G = 9.81


def lean(v: float, r: float) -> float:
    return math.degrees(math.atan(v * v / (G * r)))


def cost(P: dict, v: float, r: float, left: bool = True) -> float:
    """Units of A + B a second a steady circle takes (positive: it spends them)."""
    w = math.degrees(v / r) * (1.0 if left else -1.0)
    ph = lean(v, r) * (1.0 if left else -1.0)
    z = (w - v * (ph + P["camber"]) / model.R_WHEEL) * P["lr"] / v
    z = max(-P["zmax"], min(P["zmax"], z))
    return (P["kp"] * z + P["dz"] * w) / P["kz"] * (1.0 if left else -1.0)


def pull(P: dict) -> float:
    return P["kp"] * P["lr"] * P["camber"] / (model.R_WHEEL * P["kz"])


def purse(v: float, r: float, wound: bool = True) -> float:
    one_way = min(168.0, 220.0 - 7.0 * lean(v, r))
    return (2.0 if wound else 1.0) * one_way


def rounds(P: dict, v: float, r: float, left: bool = True, wound: bool = True) -> float:
    a_round = cost(P, v, r, left) * 2.0 * math.pi * r / v
    return math.inf if a_round <= 0.0 else purse(v, r, wound) / a_round


def free_radius(P: dict, v: float) -> float:
    lo, hi = 0.05, 20.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if cost(P, v, mid) > 0.0 else (lo, mid)
    return hi


def table(P: dict, say=print) -> None:
    say(f"the pull: {pull(P):.1f} units of A + B a second, rolling straight at any speed (flown: 8.1); on the spot a turn costs {P['kp'] * P['zmax'] / P['kz']:.0f} a second (flown: 74)")
    say("")
    say("1. CIRCLES ON END (rounds the purse carries: begun wound the other way / from wheels at rest), and the lean the circle asks for")
    say("   m/s    " + "".join(f"  r {100 * r:3.0f} cm, left       right     " for r in (0.15, 0.20, 0.30, 0.45)))
    for v in (0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75):
        cells = []
        for r in (0.15, 0.20, 0.30, 0.45):
            cells.append(f"  {lean(v, r):4.1f} deg {rounds(P, v, r):4.1f}/{rounds(P, v, r, wound=False):4.1f}  {rounds(P, v, r, left=False):4.1f}/{rounds(P, v, r, left=False, wound=False):4.1f}")
        say(f"   {v:.2f}   " + "".join(cells))
    say("   (a degree to the left at 15 cm costs " + ", ".join(f"{cost(P, v, 0.15) / math.degrees(v / 0.15):.2f} at {v:.2f} m/s" for v in (0.45, 0.52, 0.59))
        + "; flown, by the Chief of Staff's count: 0.35, 0.23, 0.16)")
    say("")
    say("2. THE CIRCLE THAT COSTS NOTHING, to the left: " + ", ".join(f"{free_radius(P, v):.2f} m round at {v:.2f} m/s" for v in (0.3, 0.45, 0.6, 0.75))
        + ". The landing is 1.2 m wide: none fits. To the right there is none.")
    say("")
    say("3. THE PERIODIC ROUND, to the left: two half rounds at speed, and after each a straight at a crawl of 0.08 m/s until the pull has paid for it")
    say("   m/s   radius   lean    a round costs   straights, each   figure long   ten rounds take")
    for v, r in ((0.40, 0.15), (0.45, 0.15), (0.50, 0.15), (0.55, 0.15), (0.45, 0.20), (0.55, 0.20), (0.62, 0.20)):
        a_round = cost(P, v, r) * 2.0 * math.pi * r / v
        each = 0.5 * a_round / pull(P)
        say(f"   {v:.2f}   {100 * r:3.0f} cm  {lean(v, r):4.1f} deg   {a_round:5.0f} units    {each:4.1f} s, {100 * 0.08 * each:3.0f} cm     {100 * (0.08 * each + 2 * r) + 50:4.0f} cm     {10 * (2 * each + 2 * math.pi * r / v + 3.0):4.0f} s")
    say("   (the figure: the straight, the two ends, and 25 cm at each end to brake and to get fast again; a round: its straights, its circle and 3 s of those)")
    say("   So ten rounds on end, and any number, are possible to the left as ovals within the landing, 3.15 m long, if the pull at a crawl is what it is at speed.")
    say("   That is the model's, and the firmware's own count from flown drives (full from 0.05 m/s on); no flight has measured it at a crawl.")
    say("")
    say("4. WHAT WOULD CHANGE IT (circles on end at 0.50 m/s round 15 cm to the left, begun wound; and the straight a periodic round needs)")
    for name, change in (("as fitted", {}), ("camber 1.5 times (a weight on the right side)", {"camber": 1.5 * P["camber"]}), ("camber half (a weight on the left side)", {"camber": 0.5 * P["camber"]}),
                         ("a tyre that twists half as stiffly (kp half: softer, or less pressed)", {"kp": 0.5 * P["kp"]}),
                         ("reaction wheels with 1.5 times the inertia (kz 1.5 times)", {"kz": 1.5 * P["kz"]}),
                         ("no viscous loss in the patch (dz 0)", {"dz": 0.0})):
        Q = {**P, **change}
        a_round = cost(Q, 0.5, 0.15) * 2.0 * math.pi * 0.15 / 0.5
        say(f"   {name:70s} {rounds(Q, 0.5, 0.15):5.1f} rounds; straights of {0.5 * a_round / pull(Q):4.1f} s")
    say(f"   the same robot at 0.60 m/s (a stronger drive, or a limit run)                 {rounds(P, 0.6, 0.15):5.1f} rounds; at 0.70 m/s {rounds(P, 0.7, 0.15):5.1f}; at 0.75 m/s round 20 cm {rounds(P, 0.75, 0.20):5.1f}")


if __name__ == "__main__":
    table(model.load("params-flight11.json"))
