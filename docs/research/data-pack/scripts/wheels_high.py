# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""What the reaction wheels' motors still do between 80 and 130 units, at a full and at a low battery: every flown second and every 200 Hz recording. No robot.

    python wheels_high.py            # prints the tables
    python wheels_high.py --write    # and writes results/wheels-high.md and results/wheels-high.json

Why (F16, 2026-12-27): the owner raised the wheels' stops by 20 (110 for 1 s, 120 for 0.5 s, 130 at once), and the turning law is to use that room. The model's
motor is a straight line fitted to speeds mostly below 60 (results/motors.md): push = kw (command - b speed - c) - friction. Is that line right where the
law will now go, and what does a low battery take?

Two sources. **The flights' fast data** (incoming/2026-12-23 to -26: 25 or 50 rows a second, each the mean command and mean speed since the row before, with
the battery as the firmware reads it under load): for every row in which a motor pushes its wheel faster, the speed gained to the next row against what the
model's line says, by the wheel's speed and by the battery. **The recordings at 200 a second** (runs/, incoming/ of 2026-12-19 and -20): half-second windows
that begin at a speed, and the factor on the commands with which the model tells them best (motors.py's own measure).
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pack

sys.path.insert(0, str(pack.ROOT / "model"))
import plant  # noqa: E402

FLIGHTS = ("2026-12-23-", "2026-12-24-", "2026-12-25-", "2026-12-26-", "2026-12-27-")
BANDS = ((20, 40), (40, 60), (60, 80), (80, 100), (100, 130))
FULL_V, LOW_V = 24.4, 23.8               # as read under load: at or above is "full", below the second is "low"
PUSHES = 150.0                           # PWM above what holds the speed: the motor pushes for certain (the dead band's own scatter is 20 to 40)
OUT = pack.ROOT / "results" / "wheels-high"
FULL_CMD = 3500.0
# Written by hand in F16 from the tables below, and printed after them: change it when the tables change.
SAYS = """## What this says (F16)

- **Up to 80 units the model's line is right**: flown pushes gained 0.92 to 1.02 of it at every speed, and the 200 Hz windows that begin at 60 to 80 want the commands
  times 0.98 and 1.02.
- **The battery takes 8 % a volt** (flown, under load): at 22.7 V the wheels gain 0.84 of the line. The campaign's low battery flew with 0.92 until F16; it now flies
  with 0.84.
- **Between 80 and 113 there is next to nothing**: no flown row with a clear push, and 78 ticks at 200 a second (a held spin of the stock program and three hard starts).
  Tick by tick the wheels gained half of what the model says there, where the same measure reads 0.85 at 20 to 40 and 0.73 at 60 to 80. The tick-by-tick measure reads
  low everywhere (the reading is whole units, and the ticks are chosen by the model's own push), so the figure that counts is the fall with the speed: **about 0.6 of the
  line at 80 to 113, on 78 ticks**. That is thin, and it is on the wrong side.
- **Above 113 nothing was ever recorded.** The line says 81 % of the push at rest is left at 130; nobody knows.
- **So the law is planned with a reserve, and judged twice more**: `campaign14.py` has a class with reaction wheel motors that push 15 % less from 100 on, fading in
  from 80 (`MODEL_FLY_FADE=80,0.85`), which the owner ordered, and one with 40 % less, which is what the 78 ticks say.

## Flight 5 (2026-12-27): the wheels flew up there

The section above was written before the flight; the first table now has flight 5's rows.

- **Between 80 and 100 the motors do what the line says**: 21 rows with a clear push, all at 24.8 V, gained 0.95 of it (18 of them at 80 to 90, 0.93). Neither the 15 % less that the owner ordered as a reserve nor the 40 % less of the 78 ticks shows. One second in all: thin, but on the good side.
- **How long**: a reaction wheel ran above 80 for 25 s of the first run's 81 and for 1 to 3 s of the runs 3 to 5; above 90 for 14 s, above 100 for 1.0 s, the fastest 102. No wheel-speed stop. A held speed needs little push, so those seconds hold few rows that can be measured.
- **Still unknown**: a push above 100, and anything above 80 at a low battery (all rows are above 24.4 V)."""


def rows_of(folder: Path) -> tuple[dict, np.ndarray] | None:
    fd, fs = [], []
    with gzip.open(folder / "recording.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            if '"k":"fd"' in line:
                fd.append(json.loads(line))
            elif '"k":"fs"' in line:
                fs.append(json.loads(line))
    if len(fd) < 100 or not fs:
        return None
    cols = {k: np.array([x[k] for x in fd], float) for k in ("tick", "fly_a", "fly_b", "pwm_a", "pwm_b")}
    volts = np.interp(cols["tick"], [x["tick"] for x in fs], [x["battery_v"] for x in fs])
    return cols, volts


def pushes(side: dict) -> list[tuple]:
    """Every flown row in which a wheel is pushed faster: (wheel, speed, battery, gained units/s2, the model's units/s2)."""
    out = []
    for folder in sorted((pack.ROOT / "incoming").iterdir()):
        if not folder.name.startswith(FLIGHTS) or not (folder / "recording.jsonl.gz").exists():
            continue
        got = rows_of(folder)
        if got is None:
            continue
        cols, volts = got
        dt = np.diff(cols["tick"]) * pack.TICK
        for key, speed, command in (("fa", "fly_a", "pwm_a"), ("fb", "fly_b", "pwm_b")):
            kw, b, c, _kb, _cb, f, _f0 = side[key]
            s, u = cols[speed], cols[command]
            way = np.sign(s)
            over = u * way - b * np.abs(s) - c                       # PWM above what holds this speed
            for k in range(1, len(s) - 1):
                if not (0.0 < dt[k] <= 0.045 and 0.0 < dt[k - 1] <= 0.045):
                    continue                                         # a lost row: the means do not join
                if over[k] < PUSHES or over[k + 1] < PUSHES or over[k - 1] < 0.0 or way[k] == 0 or way[k + 1] != way[k]:
                    continue                                         # the driver is up and stays up: no rise to wait for
                mid = 0.5 * (np.abs(s[k]) + np.abs(s[k + 1]))
                gained = (np.abs(s[k + 1]) - np.abs(s[k])) / dt[k]   # the means are half a row apart on each side: the change between them is the row's
                model = kw * (0.5 * (over[k] + over[k + 1])) - f
                out.append((key, mid, float(volts[k]), gained, model))
    return out


def table_flown(found: list[tuple]) -> tuple[list[str], dict]:
    lines = ["| Speed, units | Battery | Rows (seconds) | Mean push asked, units/s2 | Gained, of what the model's line says | Wheel A | Wheel B |", "|---|---|---|---|---|---|---|"]
    numbers = {}
    for lo, hi in BANDS:
        for name, test in (("full, 24.4 V and more", lambda v: v >= FULL_V), ("between", lambda v: LOW_V <= v < FULL_V), ("low, under 23.8 V", lambda v: v < LOW_V)):
            mine = [x for x in found if lo <= x[1] < hi and test(x[2])]
            if len(mine) < 8:
                lines.append(f"| {lo} to {hi} | {name} | {len(mine)} | | too few | | |")
                continue
            share = lambda rows: float(sum(r[3] for r in rows) / sum(r[4] for r in rows)) if len(rows) >= 8 else float("nan")   # noqa: E731
            a, b = share([x for x in mine if x[0] == "fa"]), share([x for x in mine if x[0] == "fb"])
            numbers[f"{lo}-{hi} {name.split(',')[0]}"] = {"rows": len(mine), "share": share(mine), "a": a, "b": b, "volts": float(np.mean([x[2] for x in mine]))}
            lines.append(f"| {lo} to {hi} | {name} ({np.mean([x[2] for x in mine]):.1f} V) | {len(mine)} ({len(mine) * 0.04:.0f}) | {np.mean([x[4] for x in mine]):.0f} | "
                         f"**{share(mine):.2f}** | {a:.2f} | {b:.2f} |")
    return lines, numbers


def by_volt(found: list[tuple], lo: float = 40.0) -> tuple[float, float]:
    """The share gained, as a straight line over the battery: (share at 24.6 V, change a volt), from rows at `lo` units and faster."""
    mine = [x for x in found if x[1] >= lo and x[4] > 100.0]
    v, share = np.array([x[2] for x in mine]), np.array([x[3] / x[4] for x in mine])
    keep = np.abs(share - np.median(share)) < 3 * np.std(share)
    slope, at = np.polyfit(v[keep] - 24.6, share[keep], 1)
    return float(at), float(slope)


def recorded(side: dict) -> list[str]:
    """The 200 Hz recordings: the factor on the commands that tells half a second best, by the speed a window begins at (motors.py's windows)."""
    import motors
    runs = motors.recordings()
    lines = ["| A window begins at, units | Windows, A and B | Commands times, A | B | Error left, units, A | B |", "|---|---|---|---|---|---|"]
    rise = side.get("rise", [0.0, 0.0])
    for lo, hi in ((0, 40), (40, 60), (60, 80), (80, 120)):
        cells, counts = [], []
        for n, (key, command, speed, _letter) in enumerate(motors.WHEELS):
            U, X, on = motors.windows(list(runs.values()), command, speed)
            pick = (np.abs(X[:, 0]) >= lo) & (np.abs(X[:, 0]) < hi) & on & (np.abs(U[:, motors.BEFORE:]).mean(1) > side[key][2] + side[key][1] * lo)
            counts.append(int(pick.sum()))
            if pick.sum() < 4:
                cells.append((float("nan"), float("nan")))
                continue
            q = np.array([*side[key], side["lagf"], rise[n]])
            errs = [(motors.rms(q, (U[pick] * g, X[pick], on[pick])), g) for g in np.arange(0.7, 1.31, 0.02)]
            cells.append((min(errs)[1], min(errs)[0]))
        lines.append(f"| {lo} to {hi} | {counts[0]} and {counts[1]} | {cells[0][0]:.2f} | {cells[1][0]:.2f} | {cells[0][1]:.1f} | {cells[1][1]:.1f} |")
    return lines


def fast_ticks(side: dict) -> tuple[list[str], dict]:
    """The 200 Hz recordings tick by tick: where the model (with the driver's rise and the delay) says a motor pushes its wheel faster by 100 units/s2 or more,
    the speed the wheel gained over all such ticks against the model's, by the wheel's speed."""
    import motors
    rise = side.get("rise", [0.0, 0.0])
    lines = ["| Speed, units | Ticks, A and B | Fastest | Gained, of what the model says: A | B | both |", "|---|---|---|---|---|---|"]
    sums: dict = {}
    for r in motors.recordings().values():
        for n, (key, command, speed, _letter) in enumerate(motors.WHEELS):
            q = np.array([*side[key], side["lagf"], rise[n]])
            way, fast = np.sign(r[speed].astype(float)), np.abs(r[speed].astype(float))
            model = motors.one_step(q, r, command, speed, float(side["lagf"])) * way
            real = np.r_[np.diff(fast), 0.0]
            for lo, hi in ((20, 40), (40, 60), (60, 80), (80, 100), (100, 130)):
                pick = (fast >= lo) & (fast < hi) & (model >= 0.5) & (r["on"] > 0)
                pick[-1] = False
                cell = sums.setdefault((lo, hi), {"fa": [0.0, 0.0, 0, 0.0], "fb": [0.0, 0.0, 0, 0.0]})[key]
                cell[0] += float(real[pick].sum()); cell[1] += float(model[pick].sum()); cell[2] += int(pick.sum()); cell[3] = max(cell[3], float(fast[pick].max()) if pick.any() else 0.0)
    numbers = {}
    for (lo, hi), cell in sums.items():
        a, b = cell["fa"], cell["fb"]
        share = lambda x: x[0] / x[1] if x[2] >= 20 else float("nan")   # noqa: E731
        both = (a[0] + b[0]) / (a[1] + b[1]) if a[2] + b[2] >= 20 else float("nan")
        numbers[f"{lo}-{hi}"] = {"ticks": a[2] + b[2], "share": both}
        lines.append(f"| {lo} to {hi} | {a[2]} and {b[2]} | {max(a[3], b[3]):.0f} | {share(a):.2f} | {share(b):.2f} | **{both:.2f}** |")
    return lines, numbers


def left(side: dict, share: float = 1.0) -> list[str]:
    lines = ["| Speed, units | To hold it, PWM (A / B) | Push left at the full command, units/s2 (A / B) | Of the push at rest | The same with motors that give 0.85 up there |", "|---|---|---|---|---|"]
    rest = [side[k][0] * (FULL_CMD - side[k][2]) - side[k][5] for k in ("fa", "fb")]
    for s in (0, 60, 80, 100, 110, 120, 130):
        hold = [side[k][1] * s + side[k][2] for k in ("fa", "fb")]
        push = [side[k][0] * (FULL_CMD - side[k][1] * s - side[k][2]) - side[k][5] for k in ("fa", "fb")]
        lines.append(f"| {s} | {hold[0]:.0f} / {hold[1]:.0f} | {push[0]:.0f} / {push[1]:.0f} | {100 * push[0] / rest[0]:.0f} % / {100 * push[1] / rest[1]:.0f} % | "
                     f"{0.85 * push[0] if s >= 80 else push[0]:.0f} / {0.85 * push[1] if s >= 80 else push[1]:.0f} |")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--no-200", action="store_true", help="leave the 200 Hz recordings out (they take a minute)")
    args = parser.parse_args()
    side = json.loads((plant.NUMBERS / "params.json").read_text(encoding="utf-8"))["nominal"]["side"]
    found = pushes(side)
    flown, numbers = table_flown(found)
    at, slope = by_volt(found)
    fastest = max(x[1] for x in found)
    lines = ["# The reaction wheels between 80 and 130: what the motors still do, at a full and at a low battery", "",
             "*Session F16 (2026-12-27). Made by `scripts/wheels_high.py --write`; no robot. It continues [motors.md](motors.md).*", "",
             "## Flown: the speed a push gained against the model's line", "",
             f"Every row of the flights' fast data (2026-12-23 to -27) in which a motor pushes its wheel faster, with {PUSHES:.0f} PWM or more above what holds the speed, "
             f"in this row and the next: {len(found)} rows, the fastest at {fastest:.0f} units. 1.00: the wheel gained what the model's line says; less: the motor is weaker there.", "",
             *flown, "",
             f"Over the battery, rows at 40 units and faster: the wheels gain **{at:.2f}** of the model's line at 24.6 V and **{slope * 100:+.0f} % a volt** "
             f"(so {at + slope * (22.7 - 24.6):.2f} at 22.7 V, where the campaign's low battery flies). The voltage is the firmware's own reading under load.", "",
             "## What is left of the push, by the model's line", "",
             "The line is fitted to speeds mostly below 60 and commands below 1,500 PWM; the fastest wheel on record ran at 113. Beyond that it is carried on, not measured.", "",
             *left(side), ""]
    if not args.no_200:
        ticks, per_tick = fast_ticks(side)
        numbers["200 Hz"] = per_tick
        lines += ["## Recorded at 200 a second: tick by tick, by the wheel's speed", "",
                  "Every tick of the 200 Hz recordings (the first 33 runs, 2026-12-19 and -20) in which the model, with the driver's rise and the delay, says a motor "
                  "pushes its wheel faster by 100 units/s2 or more: what the wheels gained over all those ticks, against the model.", "", *ticks, ""]
        lines += ["## The recordings at 200 a second", "", "Half-second windows that begin at a speed, with the motor pushing: the factor on the commands with which the model tells them best.", "",
                  *recorded(side), ""]
    lines += SAYS.split("\n")
    print("\n".join(lines))
    if args.write:
        OUT.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        OUT.with_suffix(".json").write_text(json.dumps({"rows": len(found), "fastest": fastest, "bands": numbers, "at_24_6": at, "per_volt": slope}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
