# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""What helps against the drive belt's slack? The same simulated robots with five control laws. Nothing here touches a robot.

    python firmware/scripts/belt_variants.py            # about 3 min; writes docs/firmware/figures/belt-variants.json
    python firmware/scripts/belt_variants.py --check    # only: is the variant "both" what the firmware has built in?

Before: the control law of S4, from git. The other four are today's: no compensation, only the gentle push that closes the gap, only a limit on
the drive command's change, both. A search of equal length chose the constants of each (docs/firmware/CONTROL.md); those of the two with the gentle push
were then checked and adjusted by hand and differ in the limit only.
The table in CONTROL.md is S5's (commit 6f9e3a2). Since then the law itself changed (S7) and the gains of "both" with it; the other variants were not tuned again.
The constants are in belt-constants.json beside this file. Robots 0 to 999 and 1000 to 1999 of monte_carlo.py; the tuning used 3000 to 9000.
"""

from __future__ import annotations

import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
ROOT = FW.parent
MODEL = "docs/research/data-pack/model"
CONSTANTS = json.loads((Path(__file__).with_name("belt-constants.json")).read_text(encoding="utf-8"))
OUT = ROOT / "docs" / "firmware" / "figures" / "belt-variants.json"
BEFORE = "e942693"  # S4's control law, with the Monte Carlo that knows the belt
BUILT_IN = "both"
PLANTS = {"slack as measured, 6 to 14": ["--slack", "6", "14"], "slack 0 to 6, a tightened belt": ["--slack", "0", "6"], "older drive model": None}


def with_constants(control: str, settings: str, values: dict) -> tuple[str, str]:
    """The two sources with a variant's #defines, gains of page 2 and belt settings."""
    for name, text in values["defines"].items():
        control, found = re.subn(rf"(#define {name}\s+)\(?-?[\d.]+f\)?", lambda m, text=text: m.group(1) + text, control)
        assert found == 1, name
    page_2 = re.search(r"(/\* page 2.*?\*/\n\s*)(.*?)(,\n)", settings)
    settings = settings.replace(page_2.group(0), page_2.group(1) + values["page 2"] + page_2.group(3))
    belt = re.search(r"BELT\[SETTINGS_BELT\] = \{(.*)\};", settings)
    return control, settings.replace(belt.group(1), values["belt"])


def run(tree: Path, arguments: list[str]) -> dict:
    out = subprocess.run([sys.executable, str(tree / "firmware" / "scripts" / "monte_carlo.py"), *arguments], capture_output=True, text=True)
    if not out.stdout.startswith("{"):
        sys.exit(out.stderr)
    s = json.loads(out.stdout)
    return {"stood": s["good"], "by_delay": s["by_delay"], "turned": s["turned_within_5_deg"], "sway_pitch": s["sway_pitch"],
            "lean_after_push": s["lean_after_push"], "stopped_by": {str(r): sum(f["reason"] == r for f in s["failed"]) for r in
                                                                    sorted({f["reason"] for f in s["failed"]})}}


def main(argv: list[str]) -> int:
    names = ("control.c", "settings.c")
    source = [(FW / "core" / n).read_text(encoding="utf-8") for n in names]
    if list(with_constants(*source, CONSTANTS[BUILT_IN])) != source:
        print(f"the firmware's constants are not those of the variant {BUILT_IN!r}")
        return 1
    print(f"the firmware has the variant {BUILT_IN!r} built in")
    if "--check" in argv:
        return 0
    results: dict = {}
    with tempfile.TemporaryDirectory() as folder:
        for variant in ("before", *CONSTANTS):
            tree = Path(folder) / variant
            if variant == "before":
                archive = subprocess.run(["git", "archive", BEFORE, "firmware", MODEL], cwd=ROOT, capture_output=True, check=True).stdout
                with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
                    tar.extractall(tree, filter="data")
            else:
                shutil.copytree(FW, tree / "firmware", ignore=shutil.ignore_patterns("build", "__pycache__"))
                shutil.copytree(ROOT / MODEL, tree / MODEL)
                for n, text in zip(names, with_constants(*source, CONSTANTS[variant])):
                    (tree / "firmware" / "core" / n).write_text(text, encoding="utf-8", newline="\n")
            (tree / "docs" / "firmware" / "figures").mkdir(parents=True, exist_ok=True)
            results[variant] = {}
            for plant, arguments in PLANTS.items():
                older = [] if variant == "before" else ["--older-drive"]  # then the default was the older drive
                halves = [run(tree, ["--first", first, *(older if arguments is None else arguments)]) for first in ("0", "1000")]
                results[variant][plant] = {"robots 0 to 999": halves[0], "robots 1000 to 1999": halves[1]}
                print(f"{variant:8} {plant:32} {halves[0]['stood']:5} {halves[1]['stood']:5}", flush=True)
    OUT.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
