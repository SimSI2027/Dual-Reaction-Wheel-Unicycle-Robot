# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The catch, taken apart: what the drive wheel, the pitch and the owner's hands do in the first seconds of every flown start that has a black box. No robot.

    python catch_apart.py            # prints the tables
    python catch_apart.py --write    # and writes results/catch-apart.md and results/catch-apart.json

Why (F16, 2026-12-27): flown, the drive wheel rolls 8 cm in the first 3 s after the hands; the model said 2.4. The model lacks something.

Two sources, both in incoming/ (flights 2 to 5, 2026-12-24 to -27). **The black box's start slot**: 400 records at 200 a second round the tick the motors came
on (angles, the three wheels, the three commands, whether the law is the firm one, whether the run counts as running). **The fast data** (25 or 50 rows a
second) for the twelve seconds after it, and for where the robot stands later: the middle of the pitch between 6 and 60 s into the run with the drive wheel
at rest. Every angle below counts from that one.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys

import numpy as np
import pack

sys.path.insert(0, str(pack.ROOT.parents[2] / "firmware" / "scripts"))
import flight_report  # noqa: E402
import run_line  # noqa: E402

FIRST = "2026-12-24"                     # the first day whose runs have a black box
CM = 0.0066                              # cm a count of the drive wheel
GRID = np.arange(-1.0, 12.01, 0.25)      # s from the tick the run began
OUT = pack.ROOT / "results" / "catch-apart"
# Written by hand in F16 from the tables below, and printed after them: change it when the tables change.
SAYS = """## What this says (F16)

- **The wheel rolls forward, and comes back.** In 22 of 23 start slots the drive wheel rolls forward (in 21 by more than 0.5 cm): 5.5 to 6 cm in the
  middle by 2 to 2.5 s after the motors came on, up to 22 cm, and never back by more than 1.6 cm. Then it comes back: it is where it began at 5 s. That is the flown "8 cm in the first 3 s",
  and it is one slow swing, not a shake.
- **His hands** stay on for 0.06 to 1.7 s after the motors come on (middle 0.5 s), and hold the body within a degree of where it stands later in half the
  starts (quartiles -0.1 and +0.8, extremes -1.7 and +2.2). The way grows with that angle (4 cm a degree), but a start held exactly where the robot
  stands later still rolls 4 to 5 cm.
- **The pitch is what the model lacked.** From 2 to 3.5 s after the motors came on the robot balances with its pitch reading 0.7 to 0.9 deg behind where it reads
  a minute later (21 of 23 starts behind; quartiles 0.5 and 1.2). The wheel rolls on at an even pace meanwhile: the body is not falling, so this is where
  it balances then. It is at 0.45 at 5 s and gone at 7 s. The faster the body was raised, the more (r = -0.61; 0.024 deg for every deg/s, and 0.13 at
  none); the two starts that were held still read 0.15 and 0.5 behind, and the one start raised from its front reads 1.0 in front. So the reading is
  behind after a raise, by 0.027 s of the raise's speed, and takes about 5 s to come right.
- **Why is not known.** The attitude filter after a quick raise (a gyro that reads 4 % short would do it, or the sensor's own acceleration as the hands stop
  the body), or a body that truly balances elsewhere for those seconds: the black box has the filter's angle and no raw sensor, so it cannot say. A start
  recorded over USB at 200 a second with the raw sensor would.
- **What it does to the law.** The law's trim begins at the hand's angle (if held still) or at none, so its aim is 0.7 to 0.9 deg in front of where the robot
  balances. The body tips forward, the wheel follows, and the trim learns from the wheel's roll at 0.09 deg per count a tick: 5 cm of rolling teach it
  0.9 deg. The belt and the drive wheel do nothing odd: the wheel follows its command, and the body never leaves the law (firm for 0.4 to 0.55 s, then
  calm).
- **In the model** (`firmware/scripts/room.py`, `LAGS`): the robot balances behind after the raise, by an amount fitted so that the model's starts read and
  roll as the flown ones, in full for one second and gone at three: 1.0 deg behind at 2 to 3.5 s (flown 0.9), right again at 7 s as flown, 4.8 cm forward
  at 2 to 2.5 s (flown 5.5), forward in 46 of 47 (22 of 23). 2.9.1's catch is then 5.2 cm in the model's measure, where it was 2.6.
- **The mend (2.9.2)**: the trim begins behind by 0.027 deg for every deg/s at which the body comes up (1.2 deg at most), and for the first 3 s of the run
  it learns three times as fast from the wheel's roll. In the model the catch goes from 5.2 to 3.4 cm (`campaign14.py`, 2,640 flights of each version on
  robots no choice was made on: F16-LOG, part 6). The targets (under 3 cm, quiet after 3 s) are not reached: the first 2 cm are the body's own swing as it is let go.
- **Not proven**: the 0.027 is fitted to these 23 starts and has not flown. Were the cause another, the trim would begin up to 1.2 deg wrong the other
  way, and the wheel would roll back as far as it now rolls forward.

## Flight 5: the mend flew, and the catch is not smaller (2026-12-27)

The section above was written before the flight, on 23 starts; the tables now hold flight 5's four long starts too (`2026-12-27-a:1`, `-e:2`, `-e:3`, `-e:4`; the fifth, of "The link", lasted 10 s before
its recording ended).

- **The way at 2 to 2.5 s: 7.8, 12.5, 15.7 and 11.0 cm**, 11.8 in the middle. Flight 4's six (2.9.0) were 3.8 to 22.1, 6.5 in the middle; 2.9.2 was foretold 3.4.
- The pitch then reads 1.2 to 1.5 deg behind, which is more than in most starts before (23 of them: 0.7 to 0.9). These robots were raised at 34 to 42 deg/s, among the fastest, and three of the
  four were held 1.6 to 1.9 deg in front, among the furthest: the starts with the longest ways of the earlier flights were held so, too. So the four are hard starts, and four are few.
- What can be said: the trim that begins behind does not hold the wheel when the body is let go leaning forward. What cannot: whether it would have been worse without it.
"""


def starts() -> list[dict]:
    """One dict for every flown start with a whole start slot whose run lasted 14 s or more."""
    found = []
    for folder in sorted((pack.ROOT / "incoming").iterdir()):
        file = folder / "recording.jsonl.gz"
        if not file.exists() or folder.name < FIRST:
            continue
        with gzip.open(file, "rt", encoding="utf-8") as f:
            lines = [json.loads(x) for x in f]
        fast = [x for x in lines if x["k"] == "fd"]
        runs = run_line.runs_of(lines)
        cut = next((x for x in lines if x["k"] == "state"), {}).get("running", False)   # the recording begins in the middle of a run that a lost link cut
        for n, (began, ended) in enumerate(runs):
            if cut and n == 0:
                continue                                  # its start is in the recording before
            until = runs[n + 1][0] if n + 1 < len(runs) else 1e12
            slots = [s for s in flight_report.box_of(lines, ended, until) if s["kind_name"] == "start" and s["whole"] and s["rows"]]
            mine = [x for x in fast if began - 3 <= x["t"] <= began + 14]
            later = [x["pitch"] for x in fast if began + 6 <= x["t"] <= min(ended, began + 60) and abs(x["drive"]) < 2]
            if not slots or ended - began < 14 or len(later) <= 20 or len(mine) < 100:
                continue
            stands = float(np.median(later))
            # the slot, 200 a second: the tick the motors came on, the tick the hands are gone (the first full push of a reaction wheel), the tick it counts as running
            rows = slots[0]["rows"]
            pitch, drive = np.array([r["pitch"] for r in rows]), np.array([r["drive"] for r in rows], float)
            pushed, drives, running = np.array([r["pwm_a"] for r in rows], float), np.array([r["pwm_c"] for r in rows], float), np.array([r["running"] for r in rows])
            on = int(np.argmax((pushed != 0) | (drives != 0)))
            run = int(np.argmax(running)) if running.any() else len(rows) - 1
            hard = np.where((np.abs(pushed) >= 900) & (np.arange(len(rows)) > on + 10))[0]
            free = int(hard[0]) if len(hard) else run
            # the fast data: the reading and the way, on one grid for all
            t, hz = np.array([x["t"] for x in mine]) - began, len(mine) / 17.0
            way = np.cumsum(np.array([x["drive"] for x in mine], float)) / hz / pack.TICK   # a row has the counts of one tick: so many ticks to the next row
            reads = np.interp(GRID, t, np.array([x["pitch"] for x in mine]) - stands)
            rolled = np.interp(GRID, t, way - way[int(np.argmin(np.abs(t)))]) * CM
            at = lambda a, b: [i for i, g in enumerate(GRID) if a <= g <= b]   # noqa: E731
            found.append({"name": f"{folder.name}:{n + 1}", "hands_s": (free - on) * pack.TICK, "in_hand_deg": float(np.median(pitch[max(on, free - 40):free + 1])) - stands,
                          "raised_deg_s": float(reads[at(-0.5, 0.0)[-1]] - reads[at(-0.5, 0.0)[0]]) / 0.5, "behind_deg": float(np.mean(reads[at(2.0, 3.5)])),
                          "way_cm": float(np.max(rolled[at(2.0, 2.5)])), "slot_cm": float(np.sum(drive[free:])) * CM, "wheel_as_running": float(np.mean(drive[max(0, run - 4):run + 1])),
                          "firm_s": float(np.sum([r["firm"] for r in rows[free:]])) * pack.TICK, "reads": reads.tolist(), "rolled": rolled.tolist()})
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    found = starts()
    reads, rolled = np.array([s["reads"] for s in found]), np.array([s["rolled"] for s in found])
    behind, way, raised = (np.array([s[k] for s in found]) for k in ("behind_deg", "way_cm", "raised_deg_s"))
    slope, none = np.polyfit(raised, behind, 1)
    through = float(raised @ behind / (raised @ raised))
    numbers = {"starts": len(found), "forward": int((way > 0.5).sum()), "way_cm": [float(np.median(way)), float(way.max())],
               "behind_deg": [float(np.median(behind)), *(float(x) for x in np.percentile(behind, [25, 75]))], "behind_in": int((behind < 0).sum()),
               "way_by_behind": [float(np.corrcoef(behind, way)[0, 1]), *(float(x) for x in np.polyfit(behind, way, 1))],
               "behind_by_raise": [float(np.corrcoef(raised, behind)[0, 1]), float(slope), float(none), through, float((behind - through * raised).std())],
               "hands_s": [float(np.median([s["hands_s"] for s in found])), float(min(s["hands_s"] for s in found)), float(max(s["hands_s"] for s in found))],
               "in_hand_deg": [float(x) for x in np.percentile([s["in_hand_deg"] for s in found], [0, 25, 50, 75, 100])]}
    lines = ["# The catch, taken apart", "",
             "*Session F16 (2026-12-27). Written by `scripts/catch_apart.py --write` from the black boxes and the fast data of flights 2 to 5; no robot. The last "
             "section is written by hand. It continues [hands.md](hands.md) and [starts.md](starts.md).*", "",
             f"{len(found)} starts with a whole start slot and a run of 14 s or more. Every angle counts from where the robot stands later (the middle of its pitch "
             "between 6 and 60 s into the run, the drive wheel at rest); the way is the drive wheel's, forward counted up, from the tick the run began.", "",
             "## The first seconds, all starts", "",
             "| s after the motors came on | pitch, deg: middle (quartiles) | way, cm: middle (quartiles; least, most) |", "|---|---|---|"]
    for i, g in enumerate(GRID):
        if g >= 0.0 and i % 2 == 0 and g <= 8.0:
            lines.append(f"| {g:.1f} | {np.median(reads[:, i]):+.2f} ({np.percentile(reads[:, i], 25):+.2f}, {np.percentile(reads[:, i], 75):+.2f}) | "
                         f"{np.median(rolled[:, i]):+.1f} ({np.percentile(rolled[:, i], 25):+.1f}, {np.percentile(rolled[:, i], 75):+.1f}; {rolled[:, i].min():+.1f}, {rolled[:, i].max():+.1f}) |")
    lines += ["", "From 8.5 s on the runs' patterns begin to drive.", "", "## Start by start", "",
              "| start | hands on, s | in his hands, deg | raised at, deg/s | pitch at 2 to 3.5 s, deg | way at 2 to 2.5 s, cm | way in the slot, cm | wheel as it counts as running, counts a tick |",
              "|---|---|---|---|---|---|---|---|"]
    for s in sorted(found, key=lambda s: s["behind_deg"]):
        lines.append(f"| {s['name']} | {s['hands_s']:.2f} | {s['in_hand_deg']:+.2f} | {s['raised_deg_s']:+.0f} | {s['behind_deg']:+.2f} | {s['way_cm']:+.1f} | {s['slot_cm']:+.1f} | {s['wheel_as_running']:+.1f} |")
    n = numbers
    lines += ["", "\"Hands on\": from the tick the motors come on to the first full push of a reaction wheel. \"In his hands\": the pitch in the 0.2 s before that. "
              "\"Raised at\": how fast the pitch came up in the last 0.5 s before the run began.", "", "## In numbers", "",
              f"- The wheel rolls forward in {n['forward']} of {n['starts']} starts: {n['way_cm'][0]:.1f} cm in the middle at 2 to 2.5 s, {n['way_cm'][1]:.1f} at most.",
              f"- His hands stay on for {n['hands_s'][0]:.2f} s in the middle ({n['hands_s'][1]:.2f} to {n['hands_s'][2]:.2f}); in them the pitch is {n['in_hand_deg'][2]:+.2f} deg in the middle "
              f"(quartiles {n['in_hand_deg'][1]:+.2f} and {n['in_hand_deg'][3]:+.2f}, extremes {n['in_hand_deg'][0]:+.2f} and {n['in_hand_deg'][4]:+.2f}).",
              f"- At 2 to 3.5 s the pitch reads {n['behind_deg'][0]:+.2f} deg in the middle (quartiles {n['behind_deg'][1]:+.2f} and {n['behind_deg'][2]:+.2f}); behind in {n['behind_in']} of {n['starts']}.",
              f"- The way against that reading: r = {n['way_by_behind'][0]:.2f}, {n['way_by_behind'][1]:.1f} cm a degree, {n['way_by_behind'][2]:.1f} cm at none.",
              f"- That reading against the raise's speed: r = {n['behind_by_raise'][0]:.2f}; {n['behind_by_raise'][1]:+.4f} deg for every deg/s and {n['behind_by_raise'][2]:+.2f} at none; "
              f"through nought {n['behind_by_raise'][3]:+.4f} s, and {n['behind_by_raise'][4]:.2f} deg of scatter are left.", ""]
    lines += SAYS.split("\n")
    print("\n".join(lines))
    if args.write:
        OUT.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        OUT.with_suffix(".json").write_text(json.dumps({**numbers, "grid_s": GRID.tolist(), "starts_each": found}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
