# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The slack of the drive belt, and the drive's friction, from the black boxes of flown runs. No robot.

    python slack.py <session folder[:run,run...]> ...      # default: flight 5's runs 3, 4 and 5
    python slack.py --check                                                  # the same sums on every third 200 Hz recording belt.py uses

A black box has 200 rows a second as the recordings over USB have, about 8 s a run, but no gyro rates: the rate front to back is the change of the
filter's pitch over two rows (0.01 deg steps, so 1 deg/s). The rest is belt.py's, unchanged:

1. Reversals: the counts from the motor turning round to the body being pushed (a fifth of the push has arrived), at every turning point with at least
   `TRAVEL` counts on both sides. A box has few of them, so belt.py's 14 counts are tried first, then 8.
2. Width: which gap between encoder and wheel explains the body's acceleration best (belt.py's scan).
3. Friction: the command at which a standing wheel starts (the largest while it still stands, before it rolls 3 counts in 25 ms), and the command that
   keeps it rolling at 1 to 4 and 4 to 8 counts a tick without speeding up.
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np

import belt
import pack

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "firmware" / "scripts"), str(ROOT / "firmware" / "tests")]
FLIGHT5 = ["2026-12-27-e:2,3,4"]
INCOMING = pack.ROOT / "incoming"
FAR = 20                                 # counts: the push of a slack belt comes before this


def rate_of(pitch: np.ndarray) -> np.ndarray:
    return np.gradient(pitch) / pack.TICK


def as_belt(pitch, drive, pwm_c) -> dict:
    p = np.asarray(pitch, float)
    return dict(u=-np.asarray(pwm_c, float), v=np.asarray(drive, float), pitch=p, rate=rate_of(p), t=np.arange(len(p)) * pack.TICK)


def boxes(folder: str, only: set[int] | None = None) -> dict[str, dict]:
    """{run / slot: rows as belt.py wants them}. Runs count from 1 in a folder, as run_line.py counts them (a piece of a run that a lost link cut is one
    too). The rows after the motors went off are left out."""
    import flight_report
    import run_line
    path = Path(folder) if Path(folder).exists() else INCOMING / folder
    with gzip.open(path / "recording.jsonl.gz", "rt", encoding="utf-8") as f:
        lines = sorted((json.loads(x) for x in f), key=lambda x: x.get("t", 0.0))
    runs, out = run_line.runs_of(lines), {}
    for n, (_, a) in enumerate(runs, 1):
        z = runs[n][0] if n < len(runs) else 1e9                 # a box is fetched after its run
        if only and n not in only:
            continue
        for s in flight_report.box_of(lines, a, z):
            rows = [r for r in s["rows"] if r.get("running", True)]
            if s["whole"] and len(rows) >= 120:
                out[f"{path.name} run {n} {s['kind_name']}"] = as_belt(*(([r[k] for r in rows]) for k in ("pitch", "drive", "pwm_c")))
    return out


def by_reversals(runs: dict[str, dict]) -> dict:
    keep, out = belt.TRAVEL, {}
    for travel in (14, 8):
        belt.TRAVEL = travel
        e = belt.reversals(runs)
        out[travel] = np.array([(x["felt_counts"], x["encoder_to_body"]) for x in e], float).reshape(-1, 2)
    belt.TRAVEL = keep
    return out


def by_width(runs: dict[str, dict]) -> tuple[float, tuple[float, float], np.ndarray]:
    total, _, again = belt.width_scan(runs)
    return float(belt.WIDTHS[int(np.argmax(total))]), tuple(np.percentile(again, [5, 95])), total


def friction(runs: dict[str, dict]) -> tuple[np.ndarray, dict]:
    """(commands at which a standing wheel broke away, {speed band: commands that kept it rolling}); PWM, by size."""
    broke, keeps = [], {(1, 4): [], (4, 8): []}
    for r in runs.values():
        v, u = r["v"], r["u"]
        k = 6
        while k < len(v) - 6:
            if np.abs(v[k - 6:k]).sum() == 0 and v[k] != 0 and abs(v[k:k + 5].sum()) >= 3:       # 30 ms still, then it rolls
                s = np.sign(v[k:k + 5].sum())
                broke.append((s * u[k - 3:k + 1]).max())
                k += 6
            k += 1
        for k in range(0, len(v) - 20, 10):
            w = v[k:k + 20]
            m = w.mean()
            for (lo, hi), got in keeps.items():
                if lo <= abs(m) < hi and w.min() * w.max() > 0 and abs(w[10:].mean() - w[:10].mean()) < 0.5:   # one way, neither faster nor slower
                    got.append(np.sign(m) * u[k:k + 20].mean())
    return np.array(broke), {b: np.array(x) for b, x in keeps.items()}


def mid(x: np.ndarray, digits: int = 0) -> str:
    return f"{np.median(x):.{digits}f} ({np.percentile(x, 25):.{digits}f} to {np.percentile(x, 75):.{digits}f}; {len(x)})" if len(x) else "none"


def report(name: str, runs: dict[str, dict]) -> None:
    print(f"\n{name}: {len(runs)} stretches, {sum(len(r['v']) for r in runs.values()) * pack.TICK:.0f} s")
    for travel, counts in by_reversals(runs).items():
        near = counts[counts[:, 0] <= FAR]                            # further: another push than the one after the turning point
        rng = np.random.default_rng(1)
        again = [np.median(rng.choice(near[:, 0], len(near))) for _ in range(1000)] if len(near) > 4 else [np.nan]
        print(f"  reversals of {travel} counts or more: counts until the body is pushed {mid(near[:, 0])}; the middle, drawn again: {np.percentile(again, 5):.0f} to {np.percentile(again, 95):.0f}; "
              f"ms from the first count to the push {mid(near[:, 1])}; {len(counts) - len(near)} left out (over {FAR} counts)")
    width, (lo, hi), total = by_width(runs)
    print(f"  width that explains the body best: {width:.0f} counts (runs drawn again: {lo:.0f} to {hi:.0f}); explains {100 * total.max():.0f} %, no slack {100 * total[0]:.0f} %; "
          + "by width 0, 2, 4 ... 12: " + " ".join(f"{100 * x:.1f}" for x in total[0:13:2]))
    broke, keeps = friction(runs)
    print(f"  PWM to start a standing wheel: {mid(broke)}; to keep it rolling at " + "; at ".join(f"{a} to {b} counts a tick: {mid(x)}" for (a, b), x in keeps.items()))


def main() -> None:
    if "--check" in sys.argv:
        with_gyro = dict(list(belt.load().items())[::3])
        report("the 200 Hz recordings, with their gyro (belt.py)", with_gyro)
        report("the same, with the rate from the pitch, as in a box", {k: as_belt(r["pitch"], r["v"], -r["u"]) for k, r in with_gyro.items()})
        return
    groups = [a for a in sys.argv[1:] if not a.startswith("--")] or FLIGHT5
    every: dict[str, dict] = {}
    for g in groups:
        folder, _, only = g.rpartition(":") if ":" in g and g.rpartition(":")[2].replace(",", "").isdigit() else (g, "", "")
        every |= boxes(folder, {int(x) for x in only.split(",")} if only else None)
    report(" + ".join(groups), every)


if __name__ == "__main__":
    main()
