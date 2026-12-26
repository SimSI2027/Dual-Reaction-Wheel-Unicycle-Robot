# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F14: the drive wheel's shake at 11 to 16 Hz in simulated flights, measured as the data pack's shake.py measures the flown ones.

    python firmware/scripts/shake_sim.py [--entry now|2.9.0|now:NAME=VALUE,..] [--robots 8] [--from 93000] [--pattern "Flight 4: turns the same way"]

Seconds that shake: the drive command, as the fast data has it at 25 rows a second (the mean since the row before), changes its way by 700 PWM or
more at least 6 times in the second. Environment: ROBOT_* and MODEL_* as motion.py and room.py read them.
"""

from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / p) for p in ("firmware/scripts", "firmware/tests/model", "firmware/tests")]


def shake_of(rec, go: float) -> dict:
    """The shaking seconds of one record, by what the wheel does in each: first 6 s, stands, creeps, drives."""
    runs = rec.runs()
    if not runs:
        return {}
    i0 = round(runs[0][0] / 0.005)
    i1 = min(len(rec.t), round((runs[0][1] if runs[0][1] is not None else len(rec.t) * 0.005) / 0.005))
    cmd, counts = np.array(rec.cmd, float)[i0:i1], np.array(rec.counts, float)[i0:i1]
    n = (len(cmd) // 8) * 8
    if n < 400:
        return {}
    c = -cmd[:n, 2].reshape(-1, 8).mean(axis=1)         # as the fast data: the mean of the 8 ticks before the row; the pin's sign is the recordings'
    d = counts[:n, 2].reshape(-1, 8).mean(axis=1)
    turned = np.r_[0, (np.sign(c[1:]) * np.sign(c[:-1]) < 0) & (np.abs(np.diff(c)) >= 700)]
    out: dict = {}
    for s in range(1, len(c) // 25):
        m = slice(25 * s, 25 * s + 25)
        v = abs(d[m].mean())
        q = out.setdefault("first 6 s" if s < 6 else "stands" if v < 1.5 else "creeps" if v < 6 else "drives", [0, 0])
        q[0] += int(turned[m].sum() >= 6)
        q[1] += 1
    est = np.array(rec.estimate, float)[i0:i1, 1]
    sizes = []
    x, f = np.arange(60), np.fft.rfftfreq(60, 0.005)
    for i in range(1200, len(est) - 60, 60):
        p = est[i:i + 60]
        size = np.abs(np.fft.rfft((p - np.polyval(np.polyfit(x, p, 3), x)) * np.hanning(60))) * 4 / 60
        sizes.append(float(np.sqrt((size[(f > 9) & (f < 17)] ** 2).sum())))
    out["pitch"] = sizes
    return out


def one(job: tuple) -> dict:
    entry, library, name, number, where = job
    import delay_proof  # noqa: F401
    import room

    room.prepare(library)
    rec, _, _ = room.played((name, number, "now" if entry.startswith("now") else entry, where))
    state = rec.notes.get("pattern_state", {})
    return {"robot": number, "how": state.get("ended", ("time",))[0], **shake_of(rec, room.GO)}


def gathered(rows: list[dict]) -> dict:
    tot: dict = {}
    for r in rows:
        for k, v in r.items():
            if isinstance(v, list) and len(v) == 2 and k != "pitch":
                q = tot.setdefault(k, [0, 0])
                q[0] += v[0]
                q[1] += v[1]
    every = [sum(q[0] for q in tot.values()), sum(q[1] for q in tot.values())]
    late = [sum(q[0] for k, q in tot.items() if k != "first 6 s"), sum(q[1] for k, q in tot.items() if k != "first 6 s")]
    pitch = [x for r in rows for x in r.get("pitch", [])]
    return {"by": tot, "all": every, "after 6 s": late, "pitch_mid": float(np.median(pitch)) if pitch else None, "pitch_90": float(np.percentile(pitch, 90)) if pitch else None,
            "whole": sum(1 for r in rows if r["how"] == "whole"), "runs": len(rows), "by_robot": {r["robot"]: round(100 * sum(v[0] for k, v in r.items() if isinstance(v, list) and len(v) == 2 and k != "pitch") / max(1, sum(v[1] for k, v in r.items() if isinstance(v, list) and len(v) == 2 and k != "pitch"))) for r in rows}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--entry", action="append")
    ap.add_argument("--robots", type=int, default=8)
    ap.add_argument("--from", dest="first", type=int, default=93000)
    ap.add_argument("--pattern", action="append")
    ap.add_argument("--room", default="flight4")
    args = ap.parse_args()
    import rule13

    for entry in args.entry or ["now"]:
        library = rule13.library_of(entry)
        jobs = [(entry, library, name, args.first + i, args.room) for name in (args.pattern or ["Flight 4: turns the same way"]) for i in range(args.robots)]
        with ProcessPoolExecutor(max_workers=min(os.cpu_count() or 2, len(jobs))) as pool:
            rows = list(pool.map(one, jobs))
        g = gathered(rows)
        print(f"{entry}: whole {g['whole']} of {g['runs']}; seconds that shake: all {100 * g['all'][0] / max(1, g['all'][1]):.1f} % of {g['all'][1]}, after 6 s {100 * g['after 6 s'][0] / max(1, g['after 6 s'][1]):.1f} %; "
              + "; ".join(f"{k} {q[0]} of {q[1]} ({100 * q[0] / max(1, q[1]):.0f} %)" for k, q in sorted(g["by"].items()))
              + f"; pitch at 9 to 17 Hz {g['pitch_mid']:.3f} deg, 9 in 10 under {g['pitch_90']:.3f}; by robot {g['by_robot']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
