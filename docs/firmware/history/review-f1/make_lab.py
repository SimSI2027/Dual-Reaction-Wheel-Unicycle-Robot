# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Makes the copy the F1 review's studies run on. The repository's firmware/ is read, never changed. No robot.

    python docs/firmware/history/review-f1/make_lab.py <empty folder outside the repository>

The copy holds firmware/ (without build output) and the data pack. In the copy only:
- some constants of the control law can be set from the compiler's command line (-DNAME=value); unset, each has its built-in value;
- the wheels' let-down between bursts has a factor (BLEED_X) and a variant that adapts to the floor (BLEED_ADAPT);
- the simulated accelerometer's noise and the motors' strength can be set from the environment (F1_ACCEL_NOISE, F1_STRENGTH, F1_DRIVE_STRENGTH).
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
SETTABLE = {"core/control.c": ("SENSOR_LATE", "SOFT_OPPOSED", "PROBE_DEG"),
            "core/control_turn.c": ("BURST_COMMON", "CATCH_MOST", "COMMON_READY", "WHEEL_ROOM")}

BLEED_OLD = """    float step = 2.0f * (float)v->gain[12] * DT;
    float body = v->att->turn_rate * (v->common > 0.0f ? 1.0f : -1.0f);
"""
BLEED_NEW = """    float step = BLEED_X * (float)v->gain[12] * DT;
    float body = v->att->turn_rate * (v->common > 0.0f ? 1.0f : -1.0f);
#ifdef BLEED_ADAPT
    /* F1 lab variant: let the wheels down as fast as this floor holds. The rate creeps up while the body stands, and is halved when it starts to slip. */
    static float quick = 1.0f;
    if (body > BLEED_SLIP) { quick = fmaxf(1.0f, quick * 0.5f); }
    else if (fabsf(v->att->turn_rate) < 1.0f) { quick = fminf(BLEED_ADAPT, quick + BLEED_GROW * DT); }
    step *= quick;
#endif
"""
BLEED_DEFAULTS = "#ifndef BLEED_SLIP\n#define BLEED_SLIP 1.5f\n#endif\n#ifndef BLEED_GROW\n#define BLEED_GROW 1.0f\n#endif\n#ifndef BLEED_X\n#define BLEED_X 2.0f\n#endif\n"


def change(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        sys.exit(f"{path.name}: the place to change is not there any more; the firmware has moved on since the review")
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")


def main() -> int:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    lab = Path(sys.argv[1]).resolve()
    if REPO in lab.parents or lab == REPO:
        sys.exit("the copy must be outside the repository")
    lab.mkdir(parents=True, exist_ok=True)
    if any(lab.iterdir()):
        sys.exit("the folder is not empty")
    skip = shutil.ignore_patterns("build", "__pycache__")
    shutil.copytree(REPO / "firmware", lab / "firmware", ignore=skip)
    shutil.copytree(REPO / "docs" / "research" / "data-pack", lab / "docs" / "research" / "data-pack", ignore=skip)
    fw = lab / "firmware"
    for name, constants in SETTABLE.items():
        text = (fw / name).read_text(encoding="utf-8")
        for constant in constants:
            text, n = re.subn(rf"^(#define {constant} .*)$", rf"#ifndef {constant}\n\1\n#endif", text, count=1, flags=re.MULTILINE)
            if n != 1:
                sys.exit(f"{name}: {constant} is not there any more")
        (fw / name).write_text(text, encoding="utf-8", newline="\n")
    change(fw / "core/control_turn.c", BLEED_OLD, BLEED_NEW)
    change(fw / "core/control_turn.c", "enum { HOLDING, BURST, COASTING, BLEEDING };", BLEED_DEFAULTS + "enum { HOLDING, BURST, COASTING, BLEEDING };")
    world = (fw / "tests/model/world.py").read_text(encoding="utf-8")
    world, n = re.subn(r"^ACCEL_NOISE_COUNTS = 30\.0.*$", 'import os as _os\nACCEL_NOISE_COUNTS = float(_os.environ.get("F1_ACCEL_NOISE", "30.0"))', world, count=1, flags=re.MULTILINE)
    if n != 1:
        sys.exit("world.py: the accelerometer's noise is not there any more")
    (fw / "tests/model/world.py").write_text(world, encoding="utf-8", newline="\n")
    change(fw / "scripts/monte_carlo.py", "    p, extra = robot(number, BELT[0])\n",
           "    p, extra = robot(number, BELT[0])\n    import os as _os\n"
           '    if _os.environ.get("F1_STRENGTH"):\n        p["strength"] = float(_os.environ["F1_STRENGTH"])\n'
           '    if _os.environ.get("F1_DRIVE_STRENGTH"):\n        p["drive_strength"] = float(_os.environ["F1_DRIVE_STRENGTH"])\n')
    print(f"made {lab}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
