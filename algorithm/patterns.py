# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The simulated runs of fly.py: the sets of the law side by side (those 3.7.0 has: 1, 5, 7 and 8), and flight 9's day."""
from __future__ import annotations

import f20

law, turns, arcs, in_a_drive = f20.law, f20.turns, f20.arcs, f20.in_a_drive

SET_NAMES = {1: "1 the old law with the hum", 5: "5 the algorithm that rides (3.4.0)", 7: "7 with room to catch itself (3.6.0)", 8: "8 that leans (3.7.0, after switch-on)"}


def with_set(n: int | None, steps: list[dict]) -> list[dict]:
    """The same run under set n: chosen once it stands, after the law's own choice."""
    if n is None:
        return steps
    out, done = [], False
    for s in steps:
        out.append(s)
        if not done and "law" in s:
            out.append({"hold": n})
            done = True
    return out


STAND = [{"stand": 4}, law(1, 1), {"stand": 30}, *turns(90, 90, 90, 90, -90, -90, -90, -90), {"stand": 6}]
DRIVES = [{"stand": 4}, law(1, 1), {"dist": 12}, {"stand": 2}, {"dist": -12}, {"stand": 2}, {"dist": 12}, {"stand": 2}, {"dist": -12}, {"stand": 4}]
SETS = {**{f"stand and turn, set {name}": with_set(i, STAND) for i, name in SET_NAMES.items()},
        **{f"short drives, set {name}": with_set(i, DRIVES) for i, name in SET_NAMES.items()}}

DAY = {f"{name}, set {n}": with_set(n, steps) for name, steps in f20.DAY.items() if "lab" not in name for n in (1, 7, 8)}
LAB = {"lab: its pushes and its random orders": [{"stand": 4}, law(1, 1), {"lab": 2}, {"stand": 2}, {"home": 1}, {"stand": 3}]}   # (the pairs and the tuning left with 3.7.0)
