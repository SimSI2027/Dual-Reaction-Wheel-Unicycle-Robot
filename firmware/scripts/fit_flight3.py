# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The model's tyre against flight 3, and fitted to flights 1 to 3 with a run held out (F11). No robot.

    python firmware/scripts/fit_flight3.py              # about two minutes
    python firmware/scripts/fit_flight3.py --write      # and docs/research/data-pack/results/flights-1-3-fit.md, docs/firmware/figures/flights-1-3-fit.json

fit_flights.py's first part (the tyre, with no firmware in the loop: the heading foretold 2 s ahead from the reaction wheels' speeds and the drive
wheel's alone), with flight 3's eight runs (data pack, incoming/2026-12-25-a and -b: 2.6.1, 25 rows a second, eight whole black boxes) beside the
fourteen of flights 1 and 2. Three questions, in this order:

1. HOW WELL DID F10'S TYRE FORETELL FLIGHT 3? The seven numbers of flights-1-2-fit.md, as motion.py has them, on runs they never saw, with no twist
   of a run's own. Beside them the numbers from before F10.
2. THE SAME SEVEN NUMBERS FITTED TO FLIGHTS 1 TO 3, two runs held out: flight 2's run 1, third try (as in F10), and **flight 3's last start**
   (`2026-12-25-b`, run 3: brisk after drives, whole, 105 s), named before any single run of it was looked at.
3. IS THE NEW FIT BETTER ON WHAT IT NEVER SAW? If not by more than chance moves it, motion.py keeps F10's numbers, and this page says so.

The closed loop, the firmware that flew on the simulated robots against the flown turns by the wheels' room, is turn_room.py --against.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent), str(ROOT / "docs" / "research" / "data-pack" / "prep")]
import fit_flights as F
import run_line

OUT = ROOT / "docs" / "research" / "data-pack" / "results" / "flights-1-3-fit.md"
FIGURES = ROOT / "docs" / "firmware" / "figures" / "flights-1-3-fit.json"
FLIGHT_3 = {"25a": "2026-12-25-a", "25b": "2026-12-25-b"}
HELD_OUT = (("k", 1), ("25b", 2))
KINDS = (*F.KINDS, "box turns", "box drives")


def errors(p, runs: list[dict]) -> dict:
    fast, _, box, _ = F.stretches(runs)
    return F.errors_by_kind(p, 0.0, 0.0, fast, box)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    began = time.time()
    recs = {**F.recordings(), **{name: run_line.read(F.INCOMING / folder / "recording.jsonl.gz") for name, folder in FLIGHT_3.items()}}
    runs = F.flown_runs(recs)
    third = [r for r in runs if r["run"][0] in FLIGHT_3]
    fitted = [r for r in runs if r["run"] not in HELD_OUT]
    held = {"flight 2, run 1, third try": [r for r in runs if r["run"] == HELD_OUT[0]], "flight 3, the last start": [r for r in runs if r["run"] == HELD_OUT[1]]}
    f10 = json.loads((ROOT / "docs" / "firmware" / "figures" / "flights-1-2-fit.json").read_text(encoding="utf-8"))["tyre"]["fitted"]
    before, tenth = [F.BEFORE[k] for k in F.FREE], [f10[k] for k in F.FREE]

    fast, at_fast, box, at_box = F.stretches(fitted)
    with multiprocessing.Pool(len(F.STARTS) + 1) as pool:
        found = pool.map(F.fit_from, [(start, fast, at_fast, box, at_box, len(fitted)) for start in (*F.STARTS, tuple(tenth))], 1)
    _, x = min(found, key=lambda f: f[0])
    new = x[:F.N]
    out = {"runs": {"all": len(runs), "flight 3": len(third), "fitted": len(fitted), "seconds, flight 3": float(sum(r["seconds"] for r in third))},
           "numbers": {"before F10": dict(F.BEFORE), "F10 (flights 1 and 2)": f10, "F11 (flights 1 to 3)": dict(zip(F.FREE, (float(v) for v in new)))},
           "starts": [{"cost": c, **dict(zip(F.FREE, (float(v) for v in q[:F.N])))} for c, q in found],
           "flight 3, all eight runs": {"before F10": errors(before, third), "F10": errors(tenth, third)},
           "held out": {name: {"before F10": errors(before, rs), "F10": errors(tenth, rs), "F11": errors(new, rs)} for name, rs in held.items()}}
    print(json.dumps(out["numbers"], indent=1))
    lines = page(out)
    print("\n".join(lines))
    print(f"{time.time() - began:.0f} s")
    if args.write:
        FIGURES.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
        OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 0


def row(name: str, parts: list[dict], kind: str) -> str:
    cells = ["-" if kind not in p or p[kind].get("rms") is None else f"{p[kind]['rms']:.1f}" for p in parts]
    first = next((p[kind] for p in parts if kind in p and p[kind].get("rms") is not None), None)
    return f"| {name} | {'-' if first is None else first['n']} | {'-' if first is None else format(first['moved'], '.1f')} | " + " | ".join(cells) + " |"


def page(out: dict) -> list[str]:
    n = out["numbers"]
    said = ["# The model's tyre against flight 3, and fitted to flights 1 to 3", "",
            "Made by `python firmware/scripts/fit_flight3.py --write` (F11, 2026-12-25). The heading is foretold 2 s ahead from the reaction wheels' speeds and the drive wheel's alone,"
            " with no firmware in the loop and no twist of a run's own ([how](flights-1-2-fit.md), `fit_flights.py`, part 1). Figures: degrees off, root mean square;"
            " \"moved\" is how far the heading really moved in those 2 s. The black boxes' turns are foretold 1.2 s ahead, at 200 a second.", "",
            f"Flight 3: {out['runs']['flight 3']} runs, {out['runs']['seconds, flight 3'] / 60:.1f} minutes, open firmware 2.6.1, 25 rows a second.", "",
            "## 1. How well F10's tyre foretold flight 3", "",
            "All eight runs of flight 3; F10's numbers were fitted to flights 1 and 2 and never saw them.", "",
            "| Kind of moment | Stretches | Moved | Before F10 | F10's fit |", "|---|---|---|---|---|"]
    third = out["flight 3, all eight runs"]
    said += [row(kind, [third["before F10"], third["F10"]], kind) for kind in KINDS if kind in third["F10"]]
    said += ["", "## 2. The seven numbers", "", "| | Before F10 | F10 (flights 1 and 2) | F11 (flights 1 to 3) |", "|---|---|---|---|"]
    words = {"kz": "deg/s2 the body gets for a unit/s2 of A + B", "most": "deg/s2 the tyre holds while the wheel stands", "viscous": "1/s: what it takes for each deg/s",
             "kyv": "deg/s2 a rolling wheel twists the body by, for a count a tick", "reach": "deg the tyre twists before it lets go", "counts": "drive counts of rolling within which it lets go",
             "rocks": "drive counts within which a wheel that only rocks keeps its hold"}
    said += [f"| {words[k]} | {n['before F10'][k]:.2f} | {n['F10 (flights 1 and 2)'][k]:.2f} | {n['F11 (flights 1 to 3)'][k]:.2f} |" for k in F.FREE]
    said += ["", "## 3. The runs held out", ""]
    for name, parts in out["held out"].items():
        said += [f"**{name}**", "", "| Kind of moment | Stretches | Moved | Before F10 | F10's fit | F11's fit |", "|---|---|---|---|---|---|"]
        said += [row(kind, [parts["before F10"], parts["F10"], parts["F11"]], kind) for kind in KINDS if kind in parts["F10"]]
        said.append("")
    return said


if __name__ == "__main__":
    sys.exit(main())
