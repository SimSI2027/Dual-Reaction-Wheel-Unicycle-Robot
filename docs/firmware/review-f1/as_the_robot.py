# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F1 proposals: firmware 2.0.0 in simulation, measured the way robot_runs.py measures the robot's recorded runs. Simulated robots only.

    python as_the_robot.py          environment: F1_LAB (the copy make_lab.py made)

1. Standing 30 s (40 robots): sway, wheels, rocking by band, how far the wheel wanders, heading.
2. The recorded first run's situation (300 robots): held like a clamp 1.4 deg under the balance point sideways and 1.25 deg under it front to
   back, the hands open 0.5 s after the start; and the quiet starts' situation, 0.3 deg off, free or held 0.5 s.
3. The jolt front to back at a free start 1.25 deg off (100 robots).
4. Does the rocking grow over 120 s (40 robots)?
"""
import json
import multiprocessing
from pathlib import Path

import numpy as np

import start_window as sw
from robot_runs import band


def robot(number):
    import monte_carlo
    return monte_carlo.robot(number, (6.0, 14.0))


def play(number, seconds, late=0.0, d_roll=0.0, d_pitch=0.0):
    import scenario
    p, extra = robot(number)
    scn = {"title": "as the robot", "duration_s": 6 + seconds, "robot": {}, "actions": [{"at": 6.0, "do": "start"}, {"at": 6.0 + late, "do": "hold", "value": False}]}
    rec = scenario.play(sw.FWS[0], scn, params=p, roll=p["place"]["roll_balance"] + d_roll, pitch=p["place"]["pitch_balance"] + d_pitch,
                        delay_ticks=extra["delay_ticks"], seed=number, stop_after_run=None)
    runs = rec.runs()
    return rec, p, bool(runs) and runs[0][1] is None


def stand(number):
    rec, _, good = play(number, 30)
    if not good:
        return None
    truth, wheels, cmd = np.array(rec.truth)[1600:], np.array(rec.wheels)[1200:], np.array(rec.cmd)[1600:]
    rate = np.diff(truth, axis=0) * 200
    return {"lean_sd": float(truth[:, 0].std()), "pitch_sd": float(truth[:, 1].std()), "wheel_peak": int(np.abs(wheels[:, :2]).max()),
            "wheels_apart_mean": float(np.mean(wheels[400:, 0] - wheels[400:, 1])), "place_range_counts": float(np.ptp(np.cumsum(wheels[:, 2])[400:])),
            "heading_range": float(np.ptp(truth[:, 2])), "pitch_rate_2_7_hz": band(rate[:, 1], 2, 7), "drive_command_2_7_hz": band(cmd[:, 2].astype(float), 2, 7)}


def start(job):
    number, d_roll, d_pitch, late = job
    rec, _, good = play(number, 12, late, d_roll, d_pitch)
    return {"wheel": int(np.abs(np.array(rec.wheels)[1200:, :2]).max())} if good else None


def jolt(number):
    rec, _, good = play(number, 4, 0.0, 0.0, -1.25)
    if not good:
        return None
    pitch = np.array(rec.truth)[1200:1301, 1]
    rate = np.convolve(np.diff(pitch) * 200, np.ones(4) / 4, mode="valid")  # 20 ms: the body's rate, not the model's jolts
    return {"pitch_rate_peak": float(np.abs(rate).max()), "drive_command_peak": int(np.abs(np.array(rec.cmd)[1200:1300, 2]).max())}


def grow(number):
    rec, _, good = play(number, 120)
    if not good:
        return None
    rate = np.diff(np.array(rec.truth)[1200:, 1]) * 200
    w = [band(rate[k:k + 2000], 2, 7) for k in range(400, len(rate) - 2000, 2000)]
    return {"first_10_s": w[0], "last_10_s": w[-1], "last_over_first": w[-1] / max(w[0], 0.2)}


def told(rows):
    rows = [r for r in rows if r]
    return {"robots": len(rows), **{k: {"middle": round(float(np.median([r[k] for r in rows])), 2), "19_of_20": round(float(np.percentile([r[k] for r in rows], 95)), 2),
                                        "most": round(float(max(r[k] for r in rows)), 2)} for k in rows[0]}}


def main() -> int:
    out = {}
    sw.common.firmware(sw.BUILD, sw.DEFS)
    with multiprocessing.Pool(initializer=sw.prepare) as pool:
        out["standing 30 s"] = told(pool.map(stand, range(5000, 5040)))
        for name, d_roll, d_pitch, late in (("held 1.4 and 1.25 deg off, let go after 0.5 s", -1.4, -1.25, 0.5), ("1.4 and 1.25 deg off, let go with the start", -1.4, -1.25, 0.0),
                                            ("0.3 deg off, let go with the start", -0.3, -0.1, 0.0), ("held 0.3 deg off, let go after 0.5 s", -0.3, -0.1, 0.5),
                                            ("held at the balance point, let go after 0.5 s", 0.0, 0.0, 0.5)):
            rows = pool.map(start, [(k, d_roll, d_pitch, late) for k in range(5000, 5300)], chunksize=4)
            t = told(rows)
            t["wheel"]["at_60_or_more"] = sum(1 for r in rows if r and r["wheel"] >= 60)
            t["wheel"]["over_30"] = sum(1 for r in rows if r and r["wheel"] > 30)
            out[name] = t
        out["free start 1.25 deg off front to back"] = told(pool.map(jolt, range(5000, 5100)))
        out["rocking at 2 to 7 Hz over 120 s"] = told(pool.map(grow, range(5000, 5040)))
    for k, v in out.items():
        print(k, json.dumps(v), flush=True)
    (Path(__file__).parent / "results" / "as-the-robot.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
