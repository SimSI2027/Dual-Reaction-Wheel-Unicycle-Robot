# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F30b: half circles in turn against full circles in turn, with no landing told: what they cost the reaction wheels. SIMULATED; nothing here talks to a robot.

    LIVE_BATTERY=1 [LIVE_TYRE=0.55,0.7] python algorithm/live/halves.py [robots]

Set 10, radius 15 cm, a drive by distance of 2.08 m and the arcs ordered at once as it begins (frames the app has: turns by 90 and 360 deg while a drive rolls).
"Half circles in turn": a quarter to the right, then half circles left, right, left, and a quarter out: the track marches along the drive's line, 30 cm a half
circle, 30 cm wide. Counted: figures flown whole, falls, the fastest reaction wheel, how far A + B swung over the figure and that by the degrees turned, the
speed (counts a tick) and the lean. LIVE_TYRE=0.55,0.7 is the tyre as flight 13's 15 cm circles priced it (bench.py).
"""
import math  # noqa: F401
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "algorithm" / "live"), str(ROOT / "algorithm"), str(ROOT / "firmware" / "scripts"), str(ROOT / "firmware" / "tests" / "model")]

import numpy as np  # noqa: E402

FIGURES = {
    "half circles in turn (3, and a quarter in and out)": [-90, 90, 90, -90, -90, 90, 90, -90],
    "full circles in turn (left, right)": [360, -360],
    "one full circle": [360],
}


def one(task) -> dict:
    import bench
    from bench import C, Flight

    library, world, number, name, radius = task
    arcs = FIGURES[name]
    f = Flight(library, world, number)
    f.up(5.0, hold=10, turn=1, drive=3)
    f.order(0x67, 0x0200 | radius)
    rest = f.run(200)
    if f.over or not len(rest):
        return {"world": world, "name": name, "fell": True, "made": False}
    yaw0, common0 = float(rest[-1, C["yaw"]]), float(rest[-1, C["a"]] + rest[-1, C["b"]])
    f.order(0x65, 40)
    logs = [f.run(round(0.6 / bench.DT))]
    goal = yaw0
    for a in arcs:
        if not f.over:
            f.order(0x10, 10 * a & 0xFFFF)
            logs.append(f.run(20))
        goal += a
    turned_all = sum(abs(a) for a in arcs)
    done = None
    for k in range(400):
        if f.over:
            break
        logs.append(f.run(20))
        if len(logs[-1]) and np.abs(logs[-1][:, C["v"]]).mean() < 1.0 and k > 10:
            break
    log = np.concatenate([x for x in logs if len(x)])
    yaw = log[:, C["yaw"]]
    turned = float(np.abs(np.diff(yaw)).sum())
    common = log[:, C["a"]] + log[:, C["b"]]
    rolling = np.abs(log[:, C["v"]]) > 3.0
    lean = np.abs(log[:, C["roll"]] - np.median(rest[:, C["roll"]]))
    return {"world": world, "name": name, "fell": bool(f.over), "made": abs(float(yaw[-1]) - goal) < 25.0 and turned > 0.85 * turned_all, "turned": turned, "asked": turned_all,
            "wheel": float(max(np.abs(log[:, C["a"]]).max(), np.abs(log[:, C["b"]]).max())), "swing": float(common.max() - common.min()),
            "speed": float(np.abs(log[rolling, C["v"]]).mean() * bench.MPS) if rolling.any() and hasattr(bench, "MPS") else float(np.abs(log[rolling, C["v"]]).mean()),
            "lean": float(np.percentile(lean[rolling], 90)) if rolling.any() else 0.0, "seconds": float(rolling.sum() * bench.DT)}


if __name__ == "__main__":
    import build
    from workers import Pool

    robots = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    library = str(build.build("live"))
    tasks = [(library, w, 7000 + i, name, 15) for name in FIGURES for w in ("play11", "play10") for i in range(robots)]
    with Pool() as pool:
        rows = pool.map(one, tasks)
    print(f"tyre {os.environ.get('LIVE_TYRE') or 'as modelled'}; {2 * robots} robots a figure, radius 15 cm, set 10, no landing told")
    for name in FIGURES:
        part = [r for r in rows if r["name"] == name]
        whole = [r for r in part if r.get("made") and not r["fell"]]
        m = lambda k, rows=part: float(np.median([r[k] for r in rows if k in r])) if any(k in r for r in rows) else float("nan")  # noqa: E731
        print(f"  {name}: whole {len(whole)} of {len(part)}, fell {sum(r['fell'] for r in part)}; turned {m('turned'):.0f} of {m('asked'):.0f} deg; "
              f"fastest wheel {m('wheel'):.0f} (most {max((r.get('wheel', 0) for r in part)):.0f}); A + B swings {m('swing'):.0f} = {m('swing') / max(1.0, m('turned')):.2f} a degree turned; "
              f"speed {m('speed'):.1f}; leans {m('lean'):.1f} deg; {m('seconds'):.1f} s")
