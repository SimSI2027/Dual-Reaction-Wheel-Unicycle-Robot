# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How fast the reaction wheels could turn (session F13, point 6): read from the black boxes of flights 1 to 3. Nothing here touches a robot.

    python firmware/scripts/wheel_room.py [--json FILE]

A motor's push falls with its speed: the command first has to hold the speed (back-EMF and friction), and only the rest speeds the wheel up. From
every black-box record with the motors on (200 a second: each wheel's speed and its command) the change of a wheel's speed over 0.1 s is fitted as

    change a second = gain x (command - holds x speed - friction x the speed's sign)

The top speed is where the full command (3500) only holds: (3500 - friction) / holds. The stops are far below it; what matters for them is the share
of the motor's push that is left at a speed, 1 - speed / top speed. The battery is not in the fit: the flights were flown at 23 to 25 V.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "tests" / "model"), str(HERE.parents[1] / "docs" / "research" / "data-pack" / "prep")]
import restless  # noqa: E402

FULL = 3500.0                    # FLY_CMD_MAX
SPAN = 20                        # records: 0.1 s
STOPS = (80, 90, 100, 110, 130, 150)


def stretches() -> dict[str, list[tuple[float, float, float]]]:
    """For each wheel: (mean speed, mean command, change of speed a second) over every 0.1 s of every whole slot, motors on."""
    import flight_report
    import run_line

    out: dict[str, list[tuple[float, float, float]]] = {"a": [], "b": []}
    for folders in (restless.FLIGHTS[name] for name in restless.FITTED):
        for folder in folders:
            if not (restless.INCOMING / folder).is_dir():
                continue
            lines = run_line.read(restless.INCOMING / folder / "recording.jsonl.gz")
            runs = run_line.runs_of(lines)
            for k, (_began, ended) in enumerate(runs):
                for slot in flight_report.box_of(lines, ended, runs[k + 1][0] if k + 1 < len(runs) else float("inf")):
                    rows = [r for r in slot["rows"] if r.get("running", True)] if slot["whole"] else []
                    for wheel in ("a", "b"):
                        speed, cmd = np.array([r[f"fly_{wheel}"] for r in rows], float), np.array([r[f"pwm_{wheel}"] for r in rows], float)
                        for i in range(0, len(rows) - SPAN, SPAN // 2):
                            out[wheel].append((float(speed[i:i + SPAN].mean()), float(cmd[i:i + SPAN - 2].mean()), float((speed[i + SPAN] - speed[i]) / (SPAN / 200.0))))
    return out


def fitted(rows: list[tuple[float, float, float]]) -> dict:
    x = np.array(rows, float)
    speed, cmd, change = x[:, 0], x[:, 1], x[:, 2]
    way = 1.0 if np.corrcoef(cmd, change)[0, 1] > 0 else -1.0       # which sign of the command speeds the wheel up
    moving = np.abs(speed) > 3.0                                      # at rest the friction is not the sliding one
    a = np.column_stack([way * cmd[moving], speed[moving], np.sign(speed[moving])])
    got, *_ = np.linalg.lstsq(a, change[moving], rcond=None)
    left = change[moving] - a @ got
    boots = []
    rng = np.random.default_rng(13)
    for _ in range(200):                                              # how sure: the fit on stretches drawn again
        pick = rng.integers(0, moving.sum(), int(moving.sum()))
        g, *_ = np.linalg.lstsq(a[pick], change[moving][pick], rcond=None)
        boots.append((FULL + g[2] / g[0]) / (-g[1] / g[0]))
    holds, friction = -got[1] / got[0], -got[2] / got[0]
    top = (FULL - friction) / holds
    return {"stretches": int(moving.sum()), "fastest_recorded": float(np.abs(speed).max()), "gain": float(got[0]), "holds_pwm_a_unit": float(holds), "friction_pwm": float(friction),
            "top_speed": float(top), "top_speed_from_to": [float(np.percentile(boots, 5)), float(np.percentile(boots, 95))], "left_over_rms": float(np.sqrt((left ** 2).mean())),
            "from_rest_units_a_second": float(got[0] * (FULL - friction)),
            "push_left_at": {str(s): float(1.0 - s / top) for s in STOPS},
            "above_60": int((np.abs(speed) > 60).sum()), "above_80": int((np.abs(speed) > 80).sum())}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    out = {wheel: fitted(rows) for wheel, rows in stretches().items()}
    for wheel, f in out.items():
        print(f"wheel {wheel.upper()}: {f['stretches']} stretches of 0.1 s ({f['above_60']} above 60, {f['above_80']} above 80; the fastest recorded {f['fastest_recorded']:.0f}) | "
              f"a unit of speed is held by {f['holds_pwm_a_unit']:.2f} PWM, friction {f['friction_pwm']:.0f} PWM | top speed at the full command {f['top_speed']:.0f} units "
              f"({f['top_speed_from_to'][0]:.0f} to {f['top_speed_from_to'][1]:.0f}) | from rest {f['from_rest_units_a_second']:.0f} units a second | push left at "
              + ", ".join(f"{s}: {100 * v:.0f} %" for s, v in f["push_left_at"].items()))
    if args.json:
        args.json.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
