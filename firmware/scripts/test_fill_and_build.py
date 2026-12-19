# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""fill_and_build.py with made-up values: what it must refuse, that its file runs on the emulated chip, and that a wrong wiring shows there.

    python firmware/scripts/test_fill_and_build.py

board_config.h is not touched, and no file for a chip is left behind: the values here are not the robot's. Needs what test_target.py needs."""

from __future__ import annotations

import hashlib
import re
import shutil
import sys
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FW / "scripts"), str(FW / "tests" / "target"), str(FW / "tests" / "model")]
import fill_and_build as fab  # noqa: E402
import numpy as np  # noqa: E402
import test_sensor_delay  # noqa: E402
from rig import MeasuredRobot  # noqa: E402

GOOD = {"sign": [-1, -1], "counts": [2356, 2349], "five_turns_mm": [2360.0, 2355.0], "diameter_mm": [151.0, 150.0], "height_mm": [148.0, 150.0],
        "delay_ms": [5.5, 5.0]}
nan = float("nan")
REFUSED = [("sign", [1, 1]), ("sign", [-1, 1]), ("counts", [2356, 2400]), ("counts", [300, 300]), ("counts", [9000, 9000]), ("five_turns_mm", [2360.0, 2300.0]),
           ("five_turns_mm", [1888.0, 1884.0]), ("five_turns_mm", [236.0, 235.0]), ("diameter_mm", [151.0, 148.0]), ("diameter_mm", [75.0, 75.0]), ("height_mm", [148.0, 154.0]),
           ("height_mm", [14.8, 15.0]), ("height_mm", [nan, 150.0]), ("delay_ms", [10.5, 9.5]), ("delay_ms", [2.5, 5.0]), ("delay_ms", [1.9, 2.1]), ("delay_ms", [-0.5, 0.5]), ("delay_ms", [nan, nan]),
           ("counts", [2356])]


class DriveTheOtherWay(MeasuredRobot):
    """The one roll of bench day 1 that contradicted the others was right after all."""
    drive_raw = 1


def main() -> int:
    failed = 0

    def check(ok: bool, what: str) -> None:
        nonlocal failed
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {what}")

    values, bad = fab.judge(GOOD)
    check(not bad and values == {"DRIVE_DIRECTION_SEEN": 1, "DRIVE_COUNTS_PER_TURN": 2352, "WHEEL_RADIUS_MM": 75, "IMU_HEIGHT_MM": 149, "IMU_DELAY_US": 5500}, f"good values: {values} {bad}")
    taken = [(name, x) for name, x in REFUSED if not fab.judge({**GOOD, name: x})[1]]
    check(not taken, f"{len(REFUSED)} bad ones are refused: {taken}")

    before = fab.BOARD.read_bytes()
    out = FW / "build" / "fill-test"
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(5)
    for name, late in (("one", 5.0), ("two", 6.0), ("late", 13.0)):
        (out / f"{name}.bin").write_text(test_sensor_delay.pushes(rng, late, (0.6, 1.5), 0.1), encoding="ascii")
    ways = ["--wheel-a", "up", "down", "--wheel-b", "up", "down"]
    line = ["--check", *(str(x) for name in ("sign", "counts", "five_turns_mm", "diameter_mm", "height_mm") for x in ("--" + name.replace("_", "-"), *GOOD[name]))]
    for recordings, code in ((("one", "two"), 0), (("one", "one"), 1), (("one", "late"), 1), (("late", "late"), 1)):
        check(fab.main([*line, *ways, "--delay-from", *(str(out / f"{name}.bin") for name in recordings)]) == code, f"the whole command with recordings {recordings}: {'GO' if code == 0 else 'NO GO'}")
    text = before.decode("utf-8").replace("\r\n", "\n")
    one, two = ((out / f"{name}.bin").read_text(encoding="ascii") for name in ("one", "two"))
    right = {"A": ["up", "down"], "B": ["up", "down"]}
    check(fab.ways_of(text) == {("A", 1): 1, ("A", 0): -1, ("B", 1): 1, ("B", 0): -1} and not fab.judge_ways(right, [one, two], text), "the reaction wheels' directions as bench day 1 found them")
    for wheel in "AB":
        for typed in (["down", "up"], ["up", "up"], ["down", "down"]):
            bad = fab.judge_ways({**right, wheel: typed}, [one, two], text)
            check(len(bad) == sum(a != b for a, b in zip(typed, right[wheel])) and all(x.startswith(f"reaction wheel {wheel} counted ") and "as typed" in x for x in bad),
                  f"wheel {wheel} typed {typed}: {len(bad)} refused, {bad[0]}")
        swapped = re.sub(rf"(wheel {wheel}, direction pin )([01])", lambda m: f"{m[1]}{1 - int(m[2])}", two)
        bad = fab.judge_ways(right, [one, swapped], text)
        check(len(bad) == 2 and all(f"wheel {wheel} " in x and "in recording 2" in x for x in bad), f"wheel {wheel} the other way round only in the second recording: refused")
        for name in (f"FLY_{wheel}_DIR_POSITIVE", f"FLY_{wheel}_ENCODER_SIGN"):
            other = re.sub(rf"(#define BOARD_{name}\s+)(\S+)", lambda m: m[1] + {"0": "1", "(-1)": "1"}[m[2]], text)
            check(other != text and len(fab.judge_ways(right, [one, two], other)) == 6, f"a board file with another {name} is refused")
    for k in (1, 2, 4, 5):
        other = list(ways)
        other[k] = "down" if ways[k] == "up" else "up"
        check(fab.main([*line, *other, "--delay-from", str(out / "one.bin"), str(out / "two.bin")]) == 1, f"the whole command with {' '.join(other)}: NO GO")
    check([x.strip()[:2] for x in fab.TRIAL.splitlines()[1:]] == ["1.", "2.", "3."] and all(x in fab.TRIAL for x in ("the first counts", "no other port", '"confirmed"')), "three lines about the trial")
    full = fab.filled(text, values, "2031-01-02")
    changed = [b for a, b in zip(text.splitlines(), full.splitlines(), strict=True) if a != b]
    check(len(changed) == 5 and all("Measured 2031-01-02" in line for line in changed), f"{len(changed)} lines of board_config.h change")
    check(fab.filled(full, values, "2031-01-02") == full, "filling in twice changes nothing more")

    data = fab.build(full, out)
    check(hashlib.sha256(fab.build(full, out)).digest() == hashlib.sha256(data).digest(), f"built twice, the same {len(data):,} bytes")
    wrong = fab.try_out(data, values)
    check(not wrong, f"it runs on the robot as bench day 1 found it: {wrong}")
    wrong = fab.try_out(data, values, DriveTheOtherWay)
    check(bool(wrong), f"with the drive's direction the other way round it is found out: {wrong}")
    for name, good, other in (("FLY_A_DIR_POSITIVE", "0", "1"), ("IMU_PITCH_SIGN", "(-1)", "1")):
        line = next(x for x in full.splitlines() if x.startswith(f"#define BOARD_{name} "))
        swapped = full.replace(line, line.replace(f" {good} ", f" {other} ", 1))
        assert swapped != full
        wrong = fab.try_out(fab.build(swapped, out), values)
        check(bool(wrong), f"a wrong {name} is found out: {wrong}")
    shutil.rmtree(out)
    check(fab.BOARD.read_bytes() == before, "board_config.h is as it was")
    print("ALL PASSED" if not failed else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
