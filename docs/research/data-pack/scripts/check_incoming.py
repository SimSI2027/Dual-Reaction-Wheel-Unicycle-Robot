# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How well the plant model describes a session that is not taken into the pack, because something from outside pulled at the robot.

    python check_incoming.py 2026-12-19-a

Nothing is fitted and nothing is written: the session stays in incoming/. The same errors as refit.py --check, from the recorded motor commands alone, and for front to back two comparisons:
what one gets by saying "it goes on as it was", and how far the earlier runs, one by one, are from the model. The reaction wheels' own speeds hang on their motors, not on what pulls at
the body; the turn rate can be pulled, so it only stands there. The sideways angle is not looked at.
"""

from __future__ import annotations

import sys
from pathlib import Path

import belt
import numpy as np
import pack
import refit


def stays(ids) -> list[float]:
    """The errors of "drive wheel and body go on as they were", 0.15 s ahead."""
    runs = belt.load()
    _, V, R, _ = belt.windows({i: runs[i] for i in ids})
    counts = V[:, belt.BEFORE - 3:belt.BEFORE].mean(1) * belt.AHEAD - V[:, belt.BEFORE:].sum(1)
    return [float(np.sqrt((counts ** 2).mean())), float(np.sqrt(((R[:, belt.BEFORE - 1] - R[:, -1]) ** 2).mean()))]


def main(argv: list[str]) -> int:
    folder = pack.ROOT / "incoming" / argv[0]
    p = refit.plant.load(belt=True)
    side, drive = refit.as_floats(p["side"]), {k: p["pitch"][k] for k in belt.NAMES}
    known = {i: refit.errors(side, drive, [i]) for i in refit.long_runs()}
    still = stays(list(known))
    pack.ROOT = Path(folder)                                      # from here on pack reads the session's own runs/
    ids = refit.long_runs()
    print(refit.HEAD)
    for i in ids:
        print(refit.row(i, refit.errors(side, drive, [i])))
    here = refit.errors(side, drive, ids)
    print(refit.row(f"{argv[0]}, together", here))
    low, middle, high = np.nanpercentile(list(known.values()), (10, 50, 90), axis=0)
    for name, x in ((f"the {len(known)} known runs one by one: best tenth", low), ("middle", middle), ("worst tenth", high)):
        print(refit.row(name, x))
    now = stays(ids)
    print(f"\n\"It goes on as it was\", 0.15 s ahead: drive {now[0]:.1f} counts, body {now[1]:.1f} deg/s here; {still[0]:.1f} and {still[1]:.1f} on the known runs. "
          f"The model leaves {100 * (here[3] / now[0]) ** 2:.0f} and {100 * (here[4] / now[1]) ** 2:.0f} % of that (squared) here.")
    runs = belt.load()
    for i in ids:
        r = runs[i]
        print(f"{i}: front to back {r['pitch'].mean():.2f} degrees in the middle, sways {r['pitch'].std():.2f}; drive wheel {np.abs(np.cumsum(r['v'])).max():.0f} counts from its place at most")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
