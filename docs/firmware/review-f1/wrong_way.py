# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F1, bench day 2: what does the first start do if a direction was noted the wrong way round? Simulated robots only.

    python wrong_way.py          environment: F1_LAB

Three mistakes, each alone, 100 robots, let go with the start: the reaction wheels' motors turn the other way; the reaction wheels' encoders count the
other way; the drive motor turns the other way. Told: what ended the run, after how long, the fastest reaction wheel and the largest lean until then.
"""
import json
import multiprocessing
from pathlib import Path

import numpy as np

import start_window as sw

WORLDS = {}


def worlds_of():
    import world as worlds
    if not WORLDS:
        class MotorsFlipped(worlds.World):
            def step(self, a, b, d, enable):
                super().step(-a, -b, d, enable)

        class EncodersFlipped(worlds.World):
            def sensors(self):
                imu, enc = super().sensors()
                return imu, [-enc[0], -enc[1], enc[2]]

        class DriveFlipped(worlds.World):
            def step(self, a, b, d, enable):
                super().step(a, b, -d, enable)

        WORLDS.update({"reaction wheel motors the other way": MotorsFlipped, "reaction wheel encoders the other way": EncodersFlipped, "drive motor the other way": DriveFlipped,
                       "all as measured": worlds.World})
    return WORLDS


def one(job):
    import monte_carlo
    import scenario
    name, number = job
    p, extra = monte_carlo.robot(number, (6.0, 14.0))
    scn = {"title": name, "duration_s": 6 + 10, "robot": {}, "actions": [{"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False}]}
    rec = scenario.play(sw.FWS[0], scn, params=p, delay_ticks=extra["delay_ticks"], seed=number, stop_after_run=0.05, world=worlds_of()[name])
    runs = rec.runs()
    if not runs:
        return {"started": False}
    on, off, reason = runs[0]
    truth, wheels, t = np.array(rec.truth), np.array(rec.wheels), np.array(rec.t)
    m = (t >= on) & (t <= (off if off is not None else t[-1]))
    lean = max(float(np.abs(truth[m, 0] - p["place"]["roll_balance"]).max()), float(np.abs(truth[m, 1] - p["place"]["pitch_balance"]).max()))
    return {"started": True, "stood": off is None, "seconds": None if off is None else round(off - on, 2), "reason": reason, "wheel": int(np.abs(wheels[m, :2]).max()), "lean": round(lean, 1)}


def main() -> int:
    out = {}
    sw.common.firmware(sw.BUILD, sw.DEFS)
    names = list(worlds_of())
    with multiprocessing.Pool(initializer=sw.prepare) as pool:
        for name in names:
            rows = [r for r in pool.map(one, [(name, k) for k in range(5000, 5100)], chunksize=4) if r["started"]]
            ended = [r for r in rows if not r["stood"]]
            reasons = {}
            for r in ended:
                reasons[str(r["reason"])] = reasons.get(str(r["reason"]), 0) + 1
            row = {"started": len(rows), "stood_10_s": len(rows) - len(ended), "ended_by_reason": reasons}
            if ended:
                row.update(seconds_middle=float(np.median([r["seconds"] for r in ended])), seconds_most=max(r["seconds"] for r in ended),
                           wheel_middle=int(np.median([r["wheel"] for r in ended])), wheel_most=max(r["wheel"] for r in ended),
                           lean_middle=float(np.median([r["lean"] for r in ended])), lean_most=max(r["lean"] for r in ended))
            out[name] = row
            print(name, json.dumps(row), flush=True)
    (Path(__file__).parent / "results" / "wrong-way.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
