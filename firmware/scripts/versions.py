# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Every version of the open firmware that was finished, as its own C code from its own commit, on today's robot model. Nothing here touches a robot.

    python firmware/scripts/versions.py              # builds them all for this PC; prints where they are
    python firmware/scripts/versions.py 2.0.2        # one

A library built here has the version's firmware/core with nothing changed, its own door to the simulation (tests/model/shim.c), and today's plant
(plant_port.c). So two versions can be played on the same robot with the same random numbers, and the demo page (web/build.py) uses the same sources.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FW / "scripts"), str(FW / "tests" / "model")]
import host_tests

BUILD = FW.parent / "build" / "versions"  # not under firmware/: host_tests.py would take the old files for today's
# version: (commit whose firmware/core it is, SHA-256 of its whole-chip build as the logs have it, day it ran on the real robot)
VERSIONS = {
    "2.0.0": ("b3140b8", "2f120c54275cbb043b771f1e3a2ea0005c58e72f970ad09250236e0171ac39e1", "20 December 2026"),
    "2.0.1": ("0bdb788^", "26755abcf1336599588e19d0a29d2b728ddc", None),
    "2.0.2": ("31f689a^", "acf50b4627fda758ed9af9e0807db3a3b2ea430aa4f21303d74ab91c9f6a85b0", "21 December 2026"),
    "2.0.3": ("83d3873", "a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab", "21 December 2026"),
    "2.0.4": ("af1b26f", "c8705674537bc05fbaa31d6115703768aa82c9d1dcd25e37c8c7ee4208853d3e", None),
    "2.1.0": ("82bb1d3", "6d86e3fa4a9a0142c1ee5c659ce54435920c9bf0a23b796e2f839101bccb8d91", None),
    "2.1.1": ("c97b3ec", "9e0630bda84bc7b962d1e4a84d54effd1e354f770b9de22cd7aceb0944c3f98d", "23 December 2026"),
    "2.2.0": ("387732a", "7509a5e586f19d1ae0919c3c0d8fda87e0cbf8c6f750f63ed20ee1a303d21245", None),
    "2.3.0": ("88aee57", "89a607164687ebc41ab2cde475f906e16de280b8a31ba37e677a741a896404ad", "24 December 2026"),
    "2.4.0": ("d1356f7", "3d77bf19032c338fecede21a1c11a64d982ead15b075fc0427764b5b969c7f1d", "24 December 2026"),
    "2.5.0": ("9bfa8b3", "22d92c51a862f836dcba3b595b029f71f039c036a469d34a799088c020df9130", None),
    "2.6.0": ("d53eb91", "90183cd308a4aa0b61169027c392fd958f87dbcfdfcf0e895dc054cb946f72e1", None),
    "2.6.1": ("4cd055b", "b98c12c5ad35464bad7720dceabb804e931efb4f4411501c00fa724bcbab2f9c", "25 December 2026"),
    "2.7.0": ("9d8bedf", "47d4fa6b18339f7d95e3159626f6663fe0f9ea44254c091713f46697ba810a56", None),
    "2.8.0": ("1dab46e", "aeaafd0889298394cfcdd42a1088e446495174f7eed7bdaa1ab267d463a45256", None),   # F12's candidate: never flown; the base of 2.9.0 by the owner's decision (F13)
    "2.9.0": ("13b74c1", "15a4dc75a3ac52a4010382fe7a720332257f9f6c7ad2297becd9b7a1f556fb55", "26 December 2026"),   # F13: chosen for flight 4 by the owner's rule (F13-LOG)
    "2.9.1": ("b79ffe5", "9aedd79cc9a19bd500172f3942d48f946d9220b4faeaba6faa0f2f7180db393d", None),   # F14: the shake's mend and the lost link that holds its place; the plans' "2.10.0"
    "2.9.2": ("b9844ec", "6a15542760d876eb6e22dc84ce53bee31d2c1b7f39af9bbd8c319f53086d5362", "27 December 2026"),   # F16: the wheels' stops 20 higher and the law that uses the room; half turns either way; the catch's trim
    "2.9.3": ("b1c7b9d", "30ddc1e783b81c151347fc6d79431fa9767d7aaff778d61a96650fe34a9e90fb", None),   # F17: the gyro's scale told; wheels ready for the next move; exact turns; a lost link stops a drive firmly
    "2.9.4": ("398a174", "c452a39ddf86faf8f1e9c20a7aa0cb796ca7224b2470c7f715f9a0fa333e6e86", "27 December 2026"),   # F18: soft turns again, judged with the same gyro; a drive sets out with fuller wheels
    "3.0.0": ("4f64b40", "301b24d0e2e4f13663b081061cb83b7d9990177364dbc5007aef582eb01b376f", "28 December 2026"),
    "3.1.0": ("2b44238", "4690a7ee8db80714ce181edfab4ca8e40e0da9d26c088bdfd637d916736170c1", None),   # F20: the quiet stand again, the lab, arcs that lean, the sprint at 0.5 m/s   # F19: it learns its belt and its drive by itself, holds its place, dashes at 0.33 m/s; the tight belt is the robot
    "3.1.1": ("64b5f5d", "add14c33caa8ba1d2a6bedb6e00437fdbf639213c6442255bc4b076328b0021d", "28 December 2026"),   # F21: the simple laws and the hum in the lab, seven sets; an arc of 45 cm at once
    "3.1.2": ("495c0cf", "fde1bc1f8f9aca689b5cf33116753285895089410b69fe3d27f76c74188f4e1a", None),   # F22: quiet in a turn's quiet phases; the pull to the left learned; a balance point up to 4.5 degrees away; curves that begin when it rolls
    "3.2.0": ("b0a0c6a", "5cb6d128593ec4c0a123f0489417f0c265f5bf69b022ca974dbe085acbe1e0de", None),   # F23: the algorithm (one law computed from a model) as the hold's sets 2 and 3; the lab in pairs; a drive sets out wound for its arc
    "3.3.0": ("b81cabd", "c0e70fc658059b62c7007135ef3b213d60735ab6e262c120d02cd40ce5198ab3", "29 December 2026"),   # F24: the hold's set 4: every order is taken in its tick; the black box with the gyro's rates and the asked accelerations
    "3.4.0": ("0bc85df", "0ff6b6cef588dcec1391247e5c0b7e926df75235211f49ac486ca4b18feb9b53", None),   # F25: the hold's set 5, on after switch-on: it brakes hard, reads its own lean, ends an arc on its heading; SF-1 is 20 deg front to back while it brakes
    "3.5.0": ("b69804a", "45cd2f9618a6ebb766afb7b26ab286feca298aa0d7c650f4257cf8e60b6b4e1b", "30 December 2026"),   # F26: the hold's set 6, a choice: an arc of a drive follows a plan under a feedback computed from the model, with the tie taken out of it; sets 0 to 5 are 3.4.0's tick for tick
    "3.6.0": ("fcd2609", "0ac8156190f09a38548df341b8f43361b909b6ec1a47cf3a2d8a09fb004b187a", "30 December 2026"),   # F27: the hold's set 7, on after switch-on: the planned speed follows the room the wheel needs to catch the body (the command up to 7,000 only for a catch), the direction kept through a warming gyro and the hands, an arc waits for the law's speed and a cut one is made up
    "3.7.0": ("67c05b3", "962327c2ab0ccff1ac38410d5aa8b1c3b184251b95ffe77ce4dd1b586c5f8ca8", "31 December 2026"),   # F28: the hold's set 8, on after switch-on: lean as the way to move, a guard that judges the body against the plan; the limit run (69), the true place (6A), the drive at 20 kHz (6B); sets 2, 3, 4 and 6 left for room
    "3.8.0": ("6b0ce4f", "0d71179d7df9953c41ccf21ddcd4190eaac1b3d8711366ac7a9ca6cf0e4b069d", "1 January 2027"),   # F29: the fence (the landing told, it brakes, stands and comes home by itself); the hold's set 9, on after switch-on: no gentle minute, the lean by the speed that is left, circles that lean what they are told, rounds; rules as dials (6C); sets 5 and 7 and the true place (6A) left for room; sets 0, 1 and 8 are 3.7.0's tick for tick
    "3.9.0": ("0ba5152", "c97ec0baeb42af3f91922434dfa1ab5eb379cc082ad0e79e9f9ff5b9a59b4be4", None),   # F30: one slot of 220 KB; the hold's set 10, on after switch-on: the doubt of the heading by what causes it, silk (it stays where it stands calmly), steep circles that end on target, the endless eight
    "3.9.1": ("414e4cf", "ddc547eefbe5704dfdd9ac946dbd03cf49bf1de17f53e41c9af9e76005b214ed", None),   # F32: the hold's set 11, on after switch-on: a knock felt or a thermometer that stands brings it home to ask, the owner's word at home (command 6A) takes the fence's doubt back, the ring (rounds on one circle, a change of direction through its middle)
}
# What the plans call the laws aboard (command 63), by the first version that has them: (turning 0 to 3, driving 0 to 3). CONTROL.md, spec CT-22.
LAWS = {
    230: (("0 wound up", "1 at once", "2 rolling", "3 kept"), ("0 walk", "1 stride", "2 run, holds its line", "3 run, keeps its speed")),
    240: (("0 kept", "1 kept, rolling", "2 kept, soft", "3 kept, soft, rolling"), ("0 walk", "1 dash", "2 run, holds its line", "3 run, keeps its speed")),
    250: (("0 soft", "1 brisk", "2 brisk", "3 brisk"), ("0 walk", "1 dash", "2 run, holds its line", "3 run, keeps its speed")),
    310: (("0 soft", "1 brisk, arcs of 60 cm", "2 brisk, arcs of 30 cm", "3 fast, arcs of 15 cm"), ("0 walk", "1 dash", "2 run, holds its line", "3 sprint")),
}
FLIGHTS = {230: 1, 240: 2, 250: 3, 270: 4, 291: 5, 293: 6, 300: 7, 310: 8, 312: 9, 320: 9}   # which flight a version was made for: docs/firmware/figures/flight-<n>-predictions.json (flight 4 has none: FLIGHT-4.md)


def laws(version: int | None) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The law names of the version a recording was flown with (its number as the status line has it: 240); unknown: today's."""
    known = [v for v in LAWS if version is not None and v <= version]
    return LAWS[max(known) if known else max(LAWS)]


def flight(version: int | None) -> int:
    known = [v for v in FLIGHTS if version is not None and v <= version]
    return FLIGHTS[max(known) if known else max(FLIGHTS)]
PARTS = ("firmware/core", "firmware/boot", "firmware/board", "firmware/hal", "firmware/tests/model/shim.c")
WRAPPED = {"attitude": "attitude_update", "sf_run": "sf_run_step"}
NO_FAST_DATA = "#include <stdint.h>\nint32_t sim_fast_take(uint8_t *dst, int32_t max);\nint32_t sim_fast_take(uint8_t *dst, int32_t max) { (void)dst; (void)max; return 0; }\n"


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=FW.parent, check=True, capture_output=True).stdout


def sources(version: str) -> Path:
    """The version's own files, out of history, in a folder of their own (build/ is not in git). Returns its firmware/ folder."""
    at = BUILD / version
    commit = git("rev-parse", VERSIONS[version][0]).decode().strip()
    stamp = at / "commit.txt"
    if not stamp.exists() or stamp.read_text() != commit:
        for name in git("ls-tree", "-r", "--name-only", commit, *PARTS).decode().splitlines():
            if name.endswith((".c", ".h")):
                (at / name).parent.mkdir(parents=True, exist_ok=True)
                (at / name).write_bytes(git("show", f"{commit}:{name}"))
        stamp.write_text(commit)
    return at / "firmware"


def files(version: str) -> tuple[list[Path], dict[Path, str], list[Path]]:
    """(sources as they are, sources whose one function the shim wraps, include folders)"""
    own = sources(version)
    core, shim = sorted((own / "core").glob("*.c")), (own / "tests/model/shim.c").read_text("utf-8")
    wrapped = {p: WRAPPED[p.stem] for p in core if p.stem in WRAPPED and WRAPPED[p.stem] + "_real" in shim}
    plain = [own / "tests/model/shim.c", *(p for p in core if p not in wrapped)]
    if "sim_fast_take" not in shim:  # older than the fast data: it has none to give
        (own / "no_fast_data.c").write_text(NO_FAST_DATA)
        plain.append(own / "no_fast_data.c")
    return plain, wrapped, [own / d for d in ("core", "boot", "board", "hal")]


def library(version: str) -> Path:
    """The version for this PC, as fwcore.build() makes today's."""
    out = BUILD / version / ("fwsim.dll" if sys.platform == "win32" else "fwsim.so")
    plain, wrapped, includes = files(version)
    newest = max(p.stat().st_mtime for p in [*plain, *wrapped, FW / "tests/model/plant_port.c", Path(__file__)] if p.name != "no_fast_data.c")
    if out.exists() and out.stat().st_mtime > newest:
        return out
    flags = [f for f in host_tests.base_command(host_tests.find_compiler()) if not f.startswith("-I")] + [f"-I{d.as_posix()}" for d in includes]
    if sys.platform != "win32":
        flags.append("-fPIC")
    objects = []
    for source, function in wrapped.items():
        objects.append(out.parent / f"{source.stem}.o")
        subprocess.run([*flags, f"-D{function}={function}_real", "-c", source.as_posix(), "-o", objects[-1].as_posix()], cwd=FW, check=True)
    subprocess.run([*flags, "-shared", *(p.as_posix() for p in plain), "tests/model/plant_port.c", *(o.as_posix() for o in objects), "-o", out.as_posix(), "-lm"], cwd=FW, check=True)
    return out


def main(argv: list[str]) -> int:
    for version in argv or VERSIONS:
        print(version, VERSIONS[version][0], library(version))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
