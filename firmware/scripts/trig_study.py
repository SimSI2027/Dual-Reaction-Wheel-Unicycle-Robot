# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""What does the firmware gain from exact sines and cosines, and from knowing the couplings between leaning, pitching and turning?
The same simulated robots, with the body's full motion, under several versions of the control law and the attitude filter.

    python firmware/scripts/trig_study.py                      # every variant; writes docs/firmware/figures/trig-study.json
    python firmware/scripts/trig_study.py --runs 500 gyro sine  # fewer robots, only these; writes nothing

Each variant is today's source with a few lines exchanged (VARIANTS), so a line that has changed since stops this script instead of
measuring something else. Verdict and tables: docs/firmware/TRIG-STUDY.md. Nothing here touches a robot.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
ROOT = FW.parent
MODEL = "docs/research/data-pack/model"
OUT = ROOT / "docs" / "firmware" / "figures" / "trig-study.json"
CONTROL, ATTITUDE, ZERO, PARTS = "control.c", "attitude.c", "control_zero.c", "control_parts.h"

SINE = (PARTS, "static inline float clampf(", "/* 57.3 sin(x / 57.3): of a lean in degrees, what gravity pulls at. */\n"
        "static inline float sined(float x) { return x * (1.0f - 5.0769e-5f * x * x); }\nstatic inline float clampf(")
SINES = [SINE, (ZERO, "float now = a->roll_deg -", "float now = z.target + sined(a->roll_deg - z.target) -"),
         (CONTROL, "const float more = 0.01f * (float)v->gain[3] * (DT * (lean - c.trim)", "const float more = 0.01f * (float)v->gain[3] * (DT * sined(lean - c.trim)"),
         (CONTROL, "(DT * off - gained / PITCH_FALL)", "(DT * sined(off) - gained / PITCH_FALL)"),
         (CONTROL, "(PITCH_FALL * DT * standing_lean", "(PITCH_FALL * DT * sined(standing_lean)")]
# Gyroscopic torques of the reaction wheels, for the nominal plant (body.py): deg/s2 per deg/s and unit of wheel speed.
GYRO_ROLL = [(PARTS, "#define DT ", "#define SPIN_ROLL  {roll}f /* of pitch rate x (A + B) */\n#define SPIN_PITCH {pitch}f /* of turn rate x (A - B) */\n"
                                    "#define SPIN_OVER  {over}f /* of roll rate x (A + B) */\n#define CURVE      {curve}f /* of turn rate x drive speed */\n#define DT ")]
KNOWN = [(CONTROL, "const float more = 0.01f * (float)v->gain[3] * (DT * (lean - c.trim) - gained / FALL);",
          "const float spin = SPIN_ROLL * v->att->pitch_rate * v->common + CURVE * v->att->turn_rate * c.wheel;\n"
          "        const float more = 0.01f * (float)v->gain[3] * (DT * (lean - c.trim) - (gained - DT * spin) / FALL);"),
         (CONTROL, "                - recall(ROLL_PAST, c.roll_past, 5);",
          "                - recall(ROLL_PAST, c.roll_past, 5);\n"
          "    if (!bounded) { acc -= AHEAD * (SPIN_ROLL * v->att->pitch_rate * v->common + CURVE * v->att->turn_rate * c.wheel) / REACTION; }"),
         (CONTROL, "#define SENSOR_LATE ", "#define AHEAD 1.0f\n#define SENSOR_LATE "),
         (CONTROL, "const float lean = standing_lean + SENSOR_LATE * DT * v->att->pitch_rate;",
          "const float lean = standing_lean + SENSOR_LATE * DT * v->att->pitch_rate"
          " - AHEAD * (SPIN_PITCH * v->att->turn_rate * v->opposed + SPIN_OVER * v->att->roll_rate * v->common) / PITCH_FALL;")]


def spins(share: float, curve: float = 1.0) -> list:
    """share: of the body's inertia about the vertical / about roll, see body.py"""
    at = GYRO_ROLL[0]
    text = at[2].format(roll=f"{share * 2.07 * 0.0174533:.5f}", pitch=f"{0.75 * 0.0174533:.5f}", over=f"{share * 2.07 * 0.0174533:.5f}", curve=f"{curve * -0.1336:.4f}")
    return [(at[0], at[1], text)]


HEADING = [(ATTITUDE, "    float turn = a.rate[0] * u[0] + a.rate[1] * u[1] + a.rate[2] * u[2];\n    float yy = y * y;",
            "    float yy = y * y;\n    float turn = (a.rate[0] * u[0] + a.rate[2] * u[2]) * (1.0f + yy);"),
           (ATTITUDE, "out->pitch_rate = (turn * y - a.rate[1]) * (1.0f + yy)", "out->pitch_rate = (turn * y - a.rate[1])"),
           (ATTITUDE, "a.heading += (a.rate[0] * u[0] + a.rate[1] * u[1] + a.rate[2] * u[2]) * (DT_S",
            "a.heading += (a.rate[0] * u[0] + a.rate[2] * u[2]) * (1.0f + u[1] * u[1]) * (DT_S")]
ROTATION = [(ATTITUDE, "a.up[i] += d[i] + 0.5f * dd[i];", "a.up[i] += (1.0f - ww / 6.0f) * d[i] + (0.5f - ww / 24.0f) * dd[i];"),
            (ATTITUDE, "    for (int i = 0; i < 3; i++) { a.up[i] += (1", "    const float ww = w[0] * w[0] + w[1] * w[1] + w[2] * w[2];\n    for (int i = 0; i < 3; i++) { a.up[i] += (1"),
            (ATTITUDE, "const float push = (float)(enc_drive", "const float level = 1.0f / sqrtf(1.0f - a.up[1] * a.up[1] + 1e-6f);\n        const float push = level * (float)(enc_drive")]

VARIANTS: dict[str, list] = {
    "today": [],
    "sine": SINES,                                     # gravity with the sine wherever the law and the estimates compute with it
    "rotation": ROTATION,                              # the attitude's turn to fourth order, the wheel's push exactly along the heading
    "heading": HEADING,                                # the heading's own rate instead of the turn about the vertical
    "gyro": [*spins(0.6, 0.0), *KNOWN],                # the reaction wheels' gyroscopic pushes, known beforehand
    "gyro half": [*spins(0.3, 0.0), *KNOWN],           # the same with the size the recordings show
    "curve": [*spins(0.0, 1.0), *KNOWN],               # the push to the outside in a curve (and the part of the pitch that is certain)
    "all": [*SINES[:2], *SINES[3:], *HEADING, *ROTATION, *spins(0.4), *KNOWN],
}
SETS = {"normal": [], "mixed": ["--script", "mixed"], "hard": ["--script", "hard"]}
DRIVES = {"belt": [], "older drive": ["--older-drive"]}


def tree_of(folder: Path, name: str, changes: list) -> Path:
    tree = folder / name.replace(" ", "-")
    shutil.copytree(FW, tree / "firmware", ignore=shutil.ignore_patterns("build", "__pycache__"))
    shutil.copytree(ROOT / MODEL, tree / MODEL, ignore=shutil.ignore_patterns("__pycache__"))
    (tree / "docs" / "firmware" / "figures").mkdir(parents=True)
    for file, old, new in changes:
        path = tree / "firmware" / "core" / file
        text = path.read_text(encoding="utf-8")
        if text.count(old) != 1:
            sys.exit(f"{name}: {file} no longer has the line this variant exchanges: {old[:60]!r}")
        path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
    return tree


def run(tree: Path, arguments: list[str]) -> dict:
    out = subprocess.run([sys.executable, str(tree / "firmware" / "scripts" / "monte_carlo.py"), *arguments], capture_output=True, text=True)
    if not out.stdout.startswith("{"):
        sys.exit(out.stderr)
    s = json.loads(out.stdout)
    reasons = [f["reason"] for f in s["failed"]]
    return {"robots": s["robots"], "never started": reasons.count(24), "stopped or fell": sum(r != 24 for r in reasons), "turned": s["turned_within_5_deg"],
            **{k: s[k] for k in ("sway_roll", "sway_pitch", "lean_after_push", "fastest_wheel", "turn_error", "estimate_error")}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=10000)
    parser.add_argument("--first", type=int, default=10000, help="the first robot: by default none that anything was tuned or judged with before")
    parser.add_argument("variant", nargs="*")
    args = parser.parse_args()
    results: dict = {}
    with tempfile.TemporaryDirectory() as folder:
        trees = {name: tree_of(Path(folder), name, VARIANTS[name]) for name in args.variant or VARIANTS}  # all at once: the source may change meanwhile
        for name, tree in trees.items():
            results[name] = {}
            for what, script in SETS.items():
                for drive, kind in DRIVES.items():
                    r = run(tree, ["--runs", str(args.runs), "--first", str(args.first), *script, *kind])
                    results[name][f"{what}, {drive}"] = r
                    print(f"{name:10} {what:7} {drive:12} fell {r['stopped or fell']:4} turned {r['turned']:5} "
                          + " ".join(f"{k} {list(r[k].values())}" for k in ("sway_roll", "sway_pitch", "lean_after_push", "turn_error", "estimate_error")), flush=True)
    if not args.variant:
        OUT.write_text(json.dumps({"first": args.first, "runs": args.runs, "variants": results}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
