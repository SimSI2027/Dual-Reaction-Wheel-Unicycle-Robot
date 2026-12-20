# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""fill_and_build.py with made-up values: what it must refuse, that its file runs on the emulated chip, that a wrong wiring shows there, and that a run
changes nothing under firmware/.

    python firmware/scripts/test_fill_and_build.py

No file for a chip is left behind: the values here are not the robot's. Needs what test_target.py needs. Run nothing else that builds under firmware/
at the same time: it would be taken for this one's doing."""

from __future__ import annotations

import hashlib
import json
import multiprocessing
import re
import shutil
import subprocess
import sys
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(FW / "scripts"), str(FW / "tests" / "target"), str(FW / "tests" / "model")]
import fill_and_build as fab  # noqa: E402
import fwcore  # noqa: E402
import numpy as np  # noqa: E402
import sensitivity  # noqa: E402
import test_sensor_delay  # noqa: E402
from rig import LYING, Firmware, MeasuredRobot, new_chip  # noqa: E402

GOOD = {"sign": [-1, -1], "counts": [2356], "diameter_mm": [150.0], "height_mm": [149.0], "tape_mm": [1000.0], "tape_counts": [5000], "delay_ms": [5.5]}
nan = float("nan")
REFUSED = [("sign", [1, 1]), ("sign", [-1, 1]), ("sign", [-1, -1, 1]), ("sign", [-1]), ("counts", [2356, 2700]), ("counts", [300]), ("counts", [9000]), ("counts", []),
           ("counts", [1178]), ("counts", [4712]), ("counts", [2945]), ("counts", [1963]), ("diameter_mm", [15.0]), ("diameter_mm", [75.0]), ("diameter_mm", [300.0]), ("diameter_mm", [120.0]),
           ("diameter_mm", [150.0, 170.0]), ("height_mm", [148.0, 190.0]), ("height_mm", [14.9]), ("height_mm", [1490.0]), ("height_mm", [nan]), ("tape_mm", [100.0]),
           ("tape_mm", [1000.0, 1000.0]), ("tape_counts", [4000]), ("tape_counts", [6100]), ("tape_counts", [-5000]), ("tape_counts", [0]), ("delay_ms", [10.5]), ("delay_ms", [2.5, 5.0]),
           ("delay_ms", [1.9]), ("delay_ms", [-0.5]), ("delay_ms", [nan]), ("delay_ms", [])]
TAKEN = [("counts", [2200]), ("counts", [2356, 2349, 2400]), ("diameter_mm", [141.0]), ("height_mm", [165.0, 145.0]), ("tape_counts", [5400]), ("delay_ms", [5.5, 4.0])]
OUT = fab.ROOT / "build" / "fill-test"


class DriveTheOtherWay(MeasuredRobot):
    """The one roll of bench day 1 that contradicted the others was right after all."""
    drive_raw = 1


def everything_in(folder: Path) -> dict[str, tuple]:
    return {p.relative_to(folder).as_posix(): (p.stat().st_mtime_ns, p.stat().st_size) for p in folder.rglob("*") if p.is_file()}


def tracked() -> dict[str, str]:
    """The files of firmware/ that git knows, with the sum of what is in them."""
    names = subprocess.run(["git", "ls-files", "-z", "--", "firmware"], cwd=fab.ROOT, capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    return {n: hashlib.sha256((fab.ROOT / n).read_bytes()).hexdigest() for n in names if n and (fab.ROOT / n).is_file()}


def values_file(name: str, **changed) -> Path:
    """The made-up values, as the owner's file would hold them. A change to None leaves a line out."""
    v = {**{k: x for k, x in GOOD.items() if k != "delay_ms"}, **changed}
    path = OUT / f"{name}.toml"
    path.write_text("".join(f"{k} = {json.dumps(x).replace('NaN', 'nan')}\n" for k, x in v.items() if x is not None), encoding="utf-8")
    return path


def resets(data: bytes) -> list[str]:
    """The very file on the emulated chip, with nobody confirming it: what each reset starts. PLAN-F1 task 4, Q42."""
    chip = new_chip()
    chip.put(fab.LOADER, data)
    out = []
    for flags in (None, 1 << 26, 1 << 28, 1 << 26):  # switched on; the reset pin, as a serial port or a loose plug does it; a program's own reset; the pin again
        chip.power_on() if flags is None else chip.reset(flags)
        firmware = Firmware(chip)
        firmware.sample(LYING)
        try:
            firmware.start(6_000_000)  # instructions: the firmware's first tick comes after about 2.5 million
            out.append("firmware" if chip.reg[0xE000ED08] == fab.SLOT_A + 512 else "?")
        except RuntimeError:
            out.append("nothing")
    return out


def on_the_chip(job: tuple) -> tuple[str, list[str]]:
    name, data, values, library, robot = job
    if name == "resets":
        return name, resets(data)
    return name, fab.try_out(data, values, Path(library), robot)


def remember(one):
    """sensor_delay.one() with a memory: the same few pushes are judged some thirty times here."""
    seen: dict[bytes, object] = {}

    def again(push):
        key = push.tobytes()
        if key not in seen:
            seen[key] = one(push)
        return seen[key]
    return again


def main() -> int:
    fab.sensor_delay.one = remember(fab.sensor_delay.one)
    failed = 0

    def check(ok: bool, what: str) -> None:
        nonlocal failed
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {what}", flush=True)

    before, all_before = tracked(), everything_in(FW)
    values, bad = fab.judge(GOOD)
    check(not bad and values == {"DRIVE_DIRECTION_SEEN": 1, "DRIVE_COUNTS_PER_TURN": 2356, "WHEEL_RADIUS_MM": 75, "IMU_HEIGHT_MM": 149, "IMU_DELAY_US": 5500}, f"good values: {values} {bad}")
    taken = [(name, x) for name, x in REFUSED if not fab.judge({**GOOD, name: x})[1]]
    check(not taken, f"{len(REFUSED)} bad ones are refused: {taken}")
    refused = [(name, x, why) for name, x in TAKEN if (why := fab.judge({**GOOD, name: x})[1])]
    check(not refused, f"{len(TAKEN)} that are a little off are taken: {refused}")
    low, high = sensitivity.PROVEN["way"]
    check(low <= (1 - fab.WAYS_APART) * (1 - fab.READINGS_APART) and (1 + fab.WAYS_APART) * (1 + fab.READINGS_APART) <= high,
          "what it lets through stays inside the proven tolerance, with both differences the same way")

    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    rng = np.random.default_rng(5)
    for name, late in (("one", 5.0), ("two", 6.0), ("late", 13.0), ("early", 0.5)):
        (OUT / f"{name}.bin").write_text(test_sensor_delay.pushes(rng, late, (0.6, 1.5), 0.1, count=20), encoding="ascii")

    # the whole command, as the day runs it: in a process of its own, building
    good = values_file("good")
    day = subprocess.Popen([sys.executable, str(FW / "scripts" / "fill_and_build.py"), str(good), "--pushes", str(OUT / "one.bin"), "--out", str(OUT / "day")],
                           stdout=subprocess.PIPE, text=True, encoding="utf-8")

    def command(path: Path, *recordings: str) -> int:
        return fab.main([str(path), "--out", str(OUT / "check"), "--check", "--pushes", *(str(OUT / f"{x}.bin") for x in recordings or ("one",))])

    check(command(good) == 0 and command(good, "one", "two") == 0, "the values from the file, with one recording of pushes and with two: good")
    check(command(good, "late") == 0 and command(good, "one", "early") == 0, "what a set of pushes says about the delay no longer counts: only the wheels' directions are read from it")
    for recordings in (("not there",), ("one", "one"), ("one", "not there")):
        check(command(good, *recordings) == 1, f"recordings {recordings}: NO GO")
    check(fab.main([str(good), "--out", str(OUT / "check"), "--check"]) == 0 and len(fab.PUSHES) == 5, "without --pushes: the five sets of bench day 3 in the data pack, and they agree with the board file")
    delay, bad = fab.computed_delay()
    check(not bad and delay == [fab.delay_budget.budget()["gate_us"] / 1000] and fab.DELAY_MS[0] <= delay[0] <= fab.DELAY_MS[1], f"the computed delay, at its worst and with margin: {delay} ms, inside the gate")
    proof, real_settings = fab.delay_proof.OUT, fab.delay_budget.settings
    other = json.loads(proof.read_text(encoding="utf-8"))
    for what, change in (("of other sources", {"sources": "0" * 64}), ("with a fall in it", {"verdict": "does not stand"}), ("that ends at 6 ms", {"delays_ms": [0.0, 6.0]}), ("with 5 seeds", {"seeds": 5})):
        fab.delay_proof.OUT = OUT / "proof.json"
        fab.delay_proof.OUT.write_text(json.dumps({**other, **change}), encoding="utf-8")
        check(fab.computed_delay()[1] != [] and command(good) == 1, f"a proof {what}: NO GO")
    fab.delay_proof.OUT = OUT / "none.json"
    check(command(good) == 1, "no proof at all: NO GO")
    fab.delay_proof.OUT = proof
    for name, value in (("REG_CONFIG", 0x03), ("REG_CONFIG", 0x00), ("REG_SMPLRT_DIV", 9), ("REG_INT_ENABLE", 0)):
        fab.delay_budget.settings = lambda name=name, value=value: {**real_settings(), name: value}
        check(command(good) == 1, f"a firmware that sets the sensor's {name} to {value}: NO GO until the delay is computed and proven again")
    fab.delay_budget.settings = real_settings
    check(command(good) == 0, "with the proof and the settings as they are: good again")
    for name, x in REFUSED:
        if name != "delay_ms":
            check(command(values_file("bad", **{name: x})) == 1, f"{name} {x} in the file: NO GO")
    for changed in ({"counts": None}, {"counts": [2356.5]}, {"counts": ["2356"]}, {"sign": [True, True]}, {"height_mm": 148.0}, {"tape_mm": None, "tape_counts": None},
                    {"delay_ms": [5.0]}, {"wheel_a": ["up", "down"]}):
        check(command(values_file("bad", **changed)) == 1, f"a file with {changed}: NO GO")
    (OUT / "bad.toml").write_text("counts = [2356,", encoding="utf-8")
    check(command(OUT / "bad.toml") == 1 and command(OUT / "none.toml") == 1, "a broken file, and none: NO GO")
    real, bad = fab.read_values(fab.VALUES)
    sizes, worse = fab.judge({**real, "delay_ms": [5.0]})
    check(not bad and not worse and command(fab.VALUES) == 0
          and sizes == {"DRIVE_DIRECTION_SEEN": 1, "DRIVE_COUNTS_PER_TURN": 3117, "WHEEL_RADIUS_MM": 33, "IMU_HEIGHT_MM": 165, "IMU_DELAY_US": 5000},
          f"the robot's own file lacks only the delay: {sizes} {bad} {worse}")
    check(command(fab.VALUES.with_name("bench-day-2-values.toml")) == 1, "bench day 2's empty file: NO GO")
    inside = FW / "board" / "board_config.h"
    check(command(inside) == 1, "a values file inside firmware/: NO GO")
    for place in (FW / "build" / "robot", FW, fab.ROOT.parent, fab.ROOT / "docs"):
        check(fab.main([str(good), "--pushes", str(OUT / "one.bin"), "--out", str(place)]) == 1, f"output into {'firmware/' if place.is_relative_to(FW) else 'a place git does not ignore, or outside'}: refused")

    text = fab.BOARD.read_text(encoding="utf-8")
    one, two = ((OUT / f"{name}.bin").read_text(encoding="ascii") for name in ("one", "two"))
    check(fab.ways_of(text) == {("A", 1): 1, ("A", 0): -1, ("B", 1): 1, ("B", 0): -1} and not fab.judge_ways([one, two], text), "the reaction wheels' directions as bench day 1 found them")
    for wheel in "AB":
        swapped = re.sub(rf"(wheel {wheel}, direction pin )([01])", lambda m: f"{m[1]}{1 - int(m[2])}", two)
        bad = fab.judge_ways([one, swapped], text)
        check(len(bad) == 2 and all(f"wheel {wheel} " in x and "in recording 2" in x for x in bad), f"wheel {wheel} the other way round only in the second recording: refused")
        (OUT / "swapped.bin").write_text(swapped, encoding="ascii")
        check(command(good, "swapped") == 1, "the whole command with it: NO GO")
        unseen = re.sub(rf"READY: wheel {wheel}, direction pin 0", "lost", one)
        check(fab.judge_ways([unseen], text) == [f"reaction wheel {wheel} was not seen at direction 0 in recording 1"], f"wheel {wheel} never seen at direction 0: refused")
        for name in (f"FLY_{wheel}_DIR_POSITIVE", f"FLY_{wheel}_ENCODER_SIGN"):
            other = re.sub(rf"(#define BOARD_{name}\s+)(\S+)", lambda m: m[1] + {"0": "1", "(-1)": "1"}[m[2]], text)
            check(other != text and len(fab.judge_ways([one, two], other)) == 4, f"a board file with another {name} is refused")
    check([x.strip()[:2] for x in fab.TRIAL.splitlines()[1:]] == ["1.", "2.", "3."] and all(x in fab.TRIAL for x in ("the first counts", "no other port", '"confirmed"')), "three lines about the trial")

    full = fab.filled(text, values, "2031-01-02")
    changed = [b for a, b in zip(text.splitlines(), full.splitlines(), strict=True) if a != b]
    check(len(changed) == 5 and sum("Measured 2031-01-02" in line for line in changed) == 4 and sum("BOARD_IMU_DELAY_US" in line and "Computed 2031-01-02" in line for line in changed) == 1,
          f"{len(changed)} lines of the copy of board_config.h differ: four measured, the delay computed")
    check(fab.filled(full, values, "2031-01-02") == full, "filling in twice changes nothing more")

    data = fab.build(full, OUT / "a")
    check(hashlib.sha256(fab.build(full, OUT / "b")).digest() == hashlib.sha256(data).digest(), f"built twice, in two folders, the same {len(data):,} bytes")
    library = str(fwcore.build(OUT / "model"))
    jobs = [("as measured", data, values, library, None), ("the drive's direction the other way round", data, values, library, DriveTheOtherWay), ("resets", data, values, library, None)]
    for name, old, other in (("FLY_A_DIR_POSITIVE", "0", "1"), ("IMU_PITCH_SIGN", "(-1)", "1")):
        line = next(x for x in full.splitlines() if x.startswith(f"#define BOARD_{name} "))
        swapped = full.replace(line, line.replace(f" {old} ", f" {other} ", 1))
        assert swapped != full
        jobs.append((f"a wrong {name}", fab.build(swapped, OUT / "c"), values, library, None))
    with multiprocessing.Pool(min(len(jobs), multiprocessing.cpu_count())) as pool:
        for name, found in pool.imap(on_the_chip, jobs):
            if name == "as measured":
                check(not found, f"it runs on the robot as bench day 1 found it: {found}")
            elif name == "resets":
                check(found == ["firmware"] * 3 + ["nothing"], f"nobody confirms it: switched on, reset pin, own reset, reset pin: {found}")
            else:
                check(bool(found), f"{name} is found out: {found}")

    said = day.communicate()[0]
    built = OUT / "day" / fab.NAME
    digest = hashlib.sha256(built.read_bytes()).hexdigest() if built.exists() else "no file"
    check(day.returncode == 0 and "GO as far as the PC can tell" in said and f"SHA-256 {digest}\n" in said and said.rstrip().endswith(fab.TRIAL.splitlines()[-1].strip()), f"the whole command builds: SHA-256 {digest[:12]}...")
    check((OUT / "day" / f"{fab.NAME}.sha256").read_text(encoding="ascii") == f"{digest}  {fab.NAME}\n", "the checksum lies beside it")
    line = (OUT / "day" / "board" / "board_config.h").read_text(encoding="utf-8").split("BOARD_IMU_DELAY_US ")[1].split("\n")[0]
    check("Computed" in line and line.split()[0] == str(fab.delay_budget.budget()["gate_us"]), "the filled board file lies beside it too, with the computed delay")
    check("sensor 8.1 ms late" in said, "the day's file ran on the emulated chip with the sensor as late as computed")
    check(fab.main([str(values_file("bad", counts=[300])), "--pushes", str(OUT / "one.bin"), "--out", str(OUT / "day")]) == 1 and not built.exists() and not built.with_name(f"{fab.NAME}.sha256").exists(),
          "refused values leave no older file that could be taken for a new one")

    shutil.rmtree(OUT)
    check(tracked() == before, f"none of the {len(before)} files of firmware/ that git knows has changed")
    all_after = everything_in(FW)
    check(all_after == all_before, f"nor anything else there: {sorted(n for n in {*all_before, *all_after} if all_before.get(n) != all_after.get(n))[:5]}")
    print("ALL PASSED" if not failed else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
