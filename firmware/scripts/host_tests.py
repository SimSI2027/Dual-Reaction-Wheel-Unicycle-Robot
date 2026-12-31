# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Build and run the firmware's host tests (H) and the replay test R1 on this PC. Nothing here touches a robot.

    python firmware/scripts/host_tests.py            # all tests
    python firmware/scripts/host_tests.py --sanitize # with the address and undefined-behaviour sanitizers (gcc or clang)
    python firmware/scripts/host_tests.py --only parser

The compiler is $CC, else gcc, clang or cc, else `python -m ziglang cc` (pip install ziglang).
Output goes to firmware/build/ (ignored by git).
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

FW = Path(__file__).resolve().parent.parent
ROOT = FW.parent
BUILD = FW / "build" / "host"
PACK = ROOT / "docs" / "research" / "data-pack"

ED25519 = ["boot/bl_verify.c", "boot/ed25519/monocypher.c", "boot/ed25519/monocypher-ed25519.c"]
CORE = ["core/crc.c", "core/sample.c", "core/sf_run.c", "core/supervisor.c", "core/proto_parser.c", "core/joystick.c", "core/settings.c", "core/commands.c",
        "core/telemetry.c", "core/fast_data.c", "core/blackbox.c", "core/status_line.c", "core/storage.c", "core/update.c"]
ATTITUDE = "core/attitude.c"  # apart from CORE: the simulation builds it under another name (tests/model/shim.c)
CONTROL = ["core/control.c", "core/control_turn.c", "core/control_zero.c", "core/control_lab.c", "core/control_alg.c"]
# The tick and update tests set the motor commands themselves, through a stand-in for the control law: tests only, never firmware.
STUBS = ["tests/stub/stub_control.c"]
BOOT = ["boot/sha256.c", "boot/bl_image.c", "boot/bl_journal.c", "boot/bl_decide.c"]
# The bench program's chip side: the firmware's own files, with the board values open as they are.
BENCH_CHIP = ["bench/bench.c", "bench/bench_delay.c", "hal/stm32f1/chip.c", "hal/stm32f1/serial.c", "hal/stm32f1/wiring.c", "hal/stm32f1/ticker.c",
              "hal/stm32f1/i2c_soft.c", "hal/stm32f1/imu.c"]
INCLUDES = ["core", "boot", "board", "hal", "bench", "tests/host", "tests"]

# name -> sources (the firmware's own files, unchanged: AT-1)
TESTS = {
    "crc": ["tests/host/test_crc.c", "core/crc.c"],
    "sample": ["tests/host/test_sample.c", "core/sample.c"],
    "sf_run": ["tests/host/test_sf_run.c", "core/sf_run.c"],
    "supervisor": ["tests/host/test_supervisor.c", "core/sf_run.c", "core/supervisor.c", "core/joystick.c"],
    "parser": ["tests/host/test_parser.c", "core/crc.c", "core/proto_parser.c"],
    "boot": ["tests/host/test_boot.c", "core/crc.c", *BOOT],
    "bl_proto": ["tests/host/test_bl_proto.c", "boot/bl_proto.c", "core/crc.c", *BOOT],
    "board": ["tests/host/test_board.c"],
    "settings": ["tests/host/test_settings.c", "core/settings.c"],
    "commands": ["tests/host/test_commands.c", "core/commands.c", "core/settings.c", "core/proto_parser.c", "core/crc.c",
                 "core/supervisor.c", "core/sf_run.c", "core/joystick.c"],
    "telemetry": ["tests/host/test_telemetry.c", "core/telemetry.c"],
    "fast": ["tests/host/test_fast.c", "core/fast_data.c", "core/crc.c"],
    "blackbox": ["tests/host/test_blackbox.c", "core/blackbox.c", "core/crc.c"],
    "storage": ["tests/host/test_storage.c", "core/storage.c", "core/settings.c", "core/crc.c"],
    "status": ["tests/host/test_status.c", "core/status_line.c"],
    "verify": ["tests/host/test_verify.c", "boot/bl_image.c", "boot/sha256.c", "core/crc.c", *ED25519],
    "drivers": ["tests/host/test_drivers.c", "hal/stm32f1/i2c_soft.c", "hal/stm32f1/imu.c", "hal/stm32f1/eeprom.c",
                "core/storage.c", "core/settings.c", "core/crc.c"],
    "update": ["tests/host/test_update.c", "core/fw_tick.c", *CORE, ATTITUDE, *STUBS, "boot/bl_decide.c", "boot/bl_journal.c"],
    "attitude": ["tests/host/test_attitude.c", ATTITUDE],
    "control": ["tests/host/test_control.c", *CONTROL, "core/settings.c", "core/joystick.c"],
    "windup": ["tests/host/test_windup.c", *[f for f in CONTROL if f != "core/control.c"], "core/settings.c", "core/joystick.c"],
    "hal": ["tests/host/test_hal.c", "hal/stm32f1/chip.c", "hal/stm32f1/serial.c", "hal/stm32f1/hal_f103.c", "hal/stm32f1/wiring.c", "hal/stm32f1/ticker.c",
            "hal/stm32f1/i2c_soft.c",
            "hal/stm32f1/imu.c", "hal/stm32f1/eeprom.c", "core/fw_tick.c", *CORE, ATTITUDE, *CONTROL],
    "soft_float": ["tests/host/test_soft_float.c", "hal/stm32f1/soft_float.c"],
    "mem": ["tests/host/test_mem.c", "hal/stm32f1/mem.c"],
    "bench": ["tests/host/test_bench.c", "bench/bench.c", "bench/bench_delay.c"],
    "bench_look": ["tests/host/test_bench_chip.c", *BENCH_CHIP],
    "bench_push": ["tests/host/test_bench_chip.c", "bench/bench_motor.c", *BENCH_CHIP],
    "tick": ["tests/host/test_tick.c", "core/fw_tick.c", *CORE, ATTITUDE, *STUBS],
}
# The hardware layer on a simulated register map, with invented board values (tests/board/invented_values.h).
DEFINES = {"test_hal": ["-DFW_SIM_REGS", "-DFW_INVENTED_BOARD"], "test_bench_look": ["-DFW_SIM_REGS", "-DFW_BENCH"],
           "test_bench_push": ["-DFW_SIM_REGS", "-DFW_BENCH", "-DBENCH_MOTORS"], "test_mem": ["-DMEM_HOST_TEST"]}
REPLAY = ["tests/replay/replay_cli.c", "core/sf_run.c"]
# PR-13: the pattern the app uses, anything before "A:" only spaces, "\r\n" may follow the ";".
STATUS_PATTERN = re.compile(
    r" *A:(-?\d+\.\d)B:(-?\d+\.\d)C:(-?\d+\.\d{1,2})VD:(-?\d{1,5})E:(-?\d{1,5})F:(-?\d{1,5})"
    r"G(-?\d{1,6})H(-?\d{1,6})I(-?\d{1,6})J(-?\d{1,6})K(-?\d{1,6});\r?\n?")
# The two programs as they are on the robot today, with open board values: type-checked only. build_target.py links them.
PROGRAMS = ["app/main.c", "boot/boot_main.c"]  # bench/main.c is run with open values by test_bench_look

# R1, 08-acceptance: run -> (reason, seconds); every other run must not trip. Tolerance 0.02 s.
R1_EXPECTED = {
    "2026-12-13-u9b-00": (1, 0.345),    # tipping when the motors came on: it lay at 15 deg after 0.345 s. 2.0.0 called it held at 0.145 s, by a wheel at
                                        # 60; 2.0.1 asks whether the body's motion accounts for the wheels' speed, and here it does: a fall, not hands (CD-22)
}
# Until 2.9.1 "2026-12-13-u10-4-00" was in this list with reason 3 at 15.00 s: the held spin of the stock program, both wheels up to 112, which 2.0.1's
# limits ended at 110. 2.9.2 (the owner's decision, F16: 110 for 1 s, 120 for 0.5 s, 130 at once) does not end it: its wheels were at 110 or more for
# under a second. test_sf_run.c holds the three stops by their numbers.
# Until 2.1.1 four held starts were in this list with reason 11 (2026-12-14-s4-00, -01 and -07 after 0.2 to 0.5 s, 2026-12-16-a-00 after 0.57 s): hands
# on the robot ended the start. 2.2.0 ends no start for hands (SF-14, F6): the replay takes a recorded run as one past its start, and these four
# run through. Their wheels reached 60 to 65 before the app or the old program ended them; SF-3's limits are above that.
R1_TOLERANCE = 0.02
R1_VISIBLE = ("1", "3", "4", "5", "6")  # 11 no longer: a run that an older firmware ended for hands at the start runs through these rules
TICK = 0.005


def find_compiler() -> list[str]:
    if os.environ.get("CC"):
        return shlex.split(os.environ["CC"])
    for name in ("gcc", "clang", "cc"):
        if shutil.which(name):
            return [name]
    try:
        import ziglang  # noqa: F401
    except ImportError:
        sys.exit("No C compiler found. Set CC, install gcc or clang, or: python -m pip install ziglang")
    return [sys.executable, "-m", "ziglang", "cc"]


def base_command(cc: list[str]) -> list[str]:
    # No fused multiply-add: the robot has none, and results must not depend on the PC.
    cmd = [*cc, "-std=c11", "-O1", "-g", "-ffp-contract=off", "-Wall", "-Wextra", "-Werror", "-Wshadow"]
    if "clang" in subprocess.run([*cc, "--version"], capture_output=True, text=True).stdout:
        cmd.append("-Wconversion")  # clang's is the useful one; gcc's flags every narrowing compound assignment
    return cmd + [f"-I{inc}" for inc in INCLUDES]


# Third-party files, kept exactly as released (THIRD-PARTY.md).
VENDORED = {
    "boot/ed25519/monocypher.c": "afe2b098c8569577a84488e0b98d276d1fba6506adea68bb9241a52111734c59",
    "boot/ed25519/monocypher.h": "f78bb31255cfb7beba66afd2137f5194c8a025cf40488b6cc1e295234d43f374",
    "boot/ed25519/monocypher-ed25519.c": "7c9b16056cbd27521919e8a6f56a228808b9e718afc42e3d33f28c08e5abdee2",
    "boot/ed25519/monocypher-ed25519.h": "bd546edcd468d64e28caa3dbf4b1d6bfad7435c0ce994723fd81aae26405121b",
}


def source_rules() -> int:
    """Rules that are properties of the source text. Returns the number broken."""
    broken = 0
    for path in sorted(FW.rglob("*.[ch]")):
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(FW).as_posix()
        if rel in VENDORED:
            if hashlib.sha256(path.read_bytes()).hexdigest() != VENDORED[rel]:
                broken += 1
                print(f"  FAIL {rel}: third-party file changed (THIRD-PARTY.md records it unchanged)")
        elif "SPDX-License-Identifier: MIT" not in text.splitlines()[1]:
            broken += 1
            print(f"  FAIL {rel}: no SPDX line (CLEANROOM, how to work, 4)")
        # BL-2, SF-19: the bootloader holds no code that can switch a motor on.
        if rel.startswith("boot/") and any(w in text for w in ('"hal.h"', '"supervisor.h"', "hal_write_motors", "sup_gate_outputs")):
            broken += 1
            print(f"  FAIL {rel}: the bootloader must not reach the motor path (BL-2, SF-19)")
        # SF-16, HW-10: outside the bootloader nothing can erase or program the MCU's flash or option bytes.
        if not rel.startswith(("boot/", "tests/")) and any(w in text for w in ("erase_page", "program16", "FLASH_CR", "FLASH->", "OPTKEY")):
            broken += 1
            print(f"  FAIL {rel}: flash writing outside the bootloader (SF-16, HW-10)")
        # REVIEW-S6 G1: the bench program is no firmware. It must not even know the parts that balance, start or save.
        if rel.startswith("bench/"):
            own = {"bench.h", "bench_delay.h", "bench_motor.h", "board_config.h", "string.h", "stdbool.h", "stdint.h"}
            strange = [h for h in re.findall(r'#include ["<]([^">]+)[">]', text) if h not in own and not h.startswith("stm32f1/")]
            if strange or "eeprom.h" in text or "eeprom_write" in text:
                broken += 1
                print(f"  FAIL {rel}: the bench program includes {strange or 'the EEPROM driver'}")
            if rel != "bench/bench_motor.c" and re.search(r"TIM1_BASE|TIM8_BASE|_ENABLE_PIN|_PWM\w*_PIN|_DIR_PIN", text):
                broken += 1
                print(f"  FAIL {rel}: only bench_motor.c may touch a motor pin")
        # SF-11: one function drives the motor pins, and only the tick calls it.
        if "hal_write_motors(" in text and rel not in ("hal/hal.h", "app/main.c") and not rel.startswith("hal/"):
            broken += 1
            print(f"  FAIL {rel}: motor outputs are written by the tick only (SF-11)")
    print(f"{'FAIL' if broken else 'ok  '} source rules: SPDX line, no motor path in the bootloader, no flash writing in the firmware")
    return broken


def type_check(cc: list[str]) -> int:
    broken = 0
    BUILD.mkdir(parents=True, exist_ok=True)
    for src in PROGRAMS:
        obj = (BUILD / (Path(src).stem + ".o")).relative_to(FW)
        if subprocess.run([*base_command(cc), "-c", src, "-o", str(obj)], cwd=FW).returncode != 0:
            broken += 1
    print(f"{'FAIL' if broken else 'ok  '} the programs type-check with open board values: {', '.join(PROGRAMS)}")
    return broken


def robot_build_refused(cc: list[str]) -> int:
    """A robot build must not compile while one board value is open, nor with a sensor that is too late or a drive direction nobody saw (ARCHITECTURE 8)."""
    board = BUILD / "board"
    board.mkdir(parents=True, exist_ok=True)
    filled = (FW / "board" / "board_config.h").read_text(encoding="utf-8")
    good = {"DRIVE_DIRECTION_SEEN": "1", "DRIVE_COUNTS_PER_TURN": "2356", "WHEEL_RADIUS_MM": "75", "IMU_HEIGHT_MM": "200", "IMU_DELAY_US": "10000"}

    def builds(changed: dict[str, str]) -> tuple[bool, str]:
        text = filled
        for name, value in {**good, **changed}.items():
            text, n = re.subn(rf"(#define BOARD_{name}\s+)\S+", rf"\g<1>{value}", text, count=1)
            assert n == 1, name
        (board / "board_config.h").write_text(text, encoding="utf-8")
        result = subprocess.run([*cc, f"-I{board.relative_to(FW).as_posix()}", *base_command(cc)[len(cc):], "-DFW_ROBOT_BUILD", "-c",
                                 "tests/host/test_board.c", "-o", str((BUILD / "robot_guard.o").relative_to(FW))], cwd=FW, capture_output=True, text=True)
        return result.returncode == 0, result.stderr

    names = re.findall(r"BOARD_(\w+) == BOARD_OPEN\)", filled)
    wrong = [] if builds({})[0] else ["a full board must build"]
    for changed, why in [({name: "BOARD_OPEN"}, "open points") for name in names] + [({"DRIVE_DIRECTION_SEEN": "0"}, "NO GO"), ({"IMU_DELAY_US": "10001"}, "NO GO"),
                                                                                    ({"IMU_DELAY_US": "(-1)"}, "NO GO")]:
        done, said = builds(changed)
        if done or why not in said:
            wrong.append(changed)
    if len(names) != 16:
        wrong.append(f"{len(names)} values are guarded")
    print(f"{'FAIL' if wrong else 'ok  '} a robot build compiles only with all 16 board values, the direction seen and the sensor in time {wrong or ''}")
    return 1 if wrong else 0


def build(cc: list[str], name: str, sources: list[str], sanitize: bool) -> Path:
    BUILD.mkdir(parents=True, exist_ok=True)
    exe = BUILD / (name + (".exe" if os.name == "nt" else ""))
    cmd = base_command(cc) + DEFINES.get(name, [])
    if sanitize:
        cmd += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
    linked = []
    for src in sources:
        if src not in VENDORED:
            linked.append(src)
            continue
        # Third-party code is compiled as released, without this project's warning rules.
        obj = str((BUILD / (Path(src).stem + ".o")).relative_to(FW))
        extra = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"] if sanitize else []
        if subprocess.run([*cc, "-std=c11", "-O2", "-g", "-w", *extra, "-c", src, "-o", obj], cwd=FW).returncode != 0:
            sys.exit(f"build of {name} failed")
        linked.append(obj)
    cmd += [*linked, "-o", str(exe.relative_to(FW)), "-lm"]  # relative paths: no local folder names in any output
    if subprocess.run(cmd, cwd=FW).returncode != 0:
        sys.exit(f"build of {name} failed")
    return exe


def make_packed_images() -> int:
    """H7: the packing tool makes the images test_verify reads (needs the "cryptography" package)."""
    import test_pack_image  # beside this file

    broken = test_pack_image.make(BUILD)
    print(f"{'FAIL' if broken else 'ok  '} pack_image: images for both slots, and its refusals")
    return broken


def compare_images() -> int:
    """same_image.py, which BENCH-GUIDE trusts with the backup: one wrong, missing or extra byte is seen."""
    from same_image import differences  # beside this file

    image = bytes(range(256)) * 4
    broken = bytearray(image)
    broken[700] ^= 1
    erased = b"\xff" * 100
    ok = [differences(image, image, True) == 0, differences(image, image + erased, False) == 0, differences(image, image + erased, True) == 100,
          differences(image, bytes(broken), False) == 1, differences(image, bytes(broken), True) == 1, differences(image, image[:-1], False) == 1,
          differences(image, image[:-3], True) == 3, differences(image, erased + image, False) > 900]
    chip = bytes(range(251)) * 160  # 40,160 bytes: beyond the boot state
    for at, seen in ((0x800F, 1), (0x8010, 0), (0x8FFF, 0), (0x9000, 1)):  # --started leaves out the bootloader's own notes and nothing else
        noted = bytearray(chip)
        noted[at] ^= 1
        ok += [differences(chip, bytes(noted), False, True) == seen, differences(chip, bytes(noted), False) == 1]
    print(f"{'ok  ' if all(ok) else 'FAIL'} same_image: {sum(ok)} of {len(ok)} comparisons right")
    return 0 if all(ok) else 1


def check_status_lines(output: str) -> int:
    """H8: every status line the test made matches the app's pattern."""
    lines = [ln[5:] for ln in output.split("\n") if ln.startswith("LINE ")]
    bad = [ln for ln in lines if not STATUS_PATTERN.fullmatch(ln.rstrip("\r"))]
    for ln in bad:
        print(f"  FAIL the app would not read: {ln!r}")
    print(f"{'FAIL' if bad or not lines else 'ok  '} H8: {len(lines)} status lines against the app's pattern")
    return 1 if bad or not lines else 0


def check_fast_frames(output: str) -> int:
    """PR-19: the data pack's prep/fast_frames.py reads every frame of fast data that the test made, and the first data frame's values."""
    spec = importlib.util.spec_from_file_location("pack_fast", PACK / "prep" / "fast_frames.py")
    fast = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fast)
    made = [bytes.fromhex(ln[5:]) for ln in output.split("\n") if ln.startswith("FAST ")]
    frames, text, bad = fast.split(b"A:1.0B:2.0;\r\n".join(made), wide=True)  # 3.7.0: roll and pitch in steps of 0.02 deg
    first = next((f for f in frames if f["kind"] == "data"), {})
    want = dict(every=4, count=28, roll=3.12, pitch=-0.96, heading_part=43.21, fly_a=12.0, fly_b=-13.0, drive=3.0, pwm_a=1008, pwm_b=-1176, pwm_c=384)
    ok = len(made) > 500 and len(frames) == len(made) and not bad and text == b"A:1.0B:2.0;\r\n" * (len(made) - 1) and all(first.get(k) == v for k, v in want.items())
    series = fast.rows(frames[:2])
    ok = ok and len(series) == 1 and series[0]["tick"] == 1008 and series[0]["heading"] == 43.21
    # The frames that the app's tests share (protocol/test-vectors.json): still what this firmware makes, and read with the same values.
    shared = json.loads((FW.parent / "protocol" / "test-vectors.json").read_text(encoding="utf-8"))["unicycle"]["fast_data"]
    for vector in shared["frames"]:
        frame = bytes.fromhex(vector["hex"])
        ok = ok and frame in made and fast.decode(frame, shared["wide"]) == {k: v for k, v in vector.items() if k != "hex"}
    ok = ok and len(shared["frames"]) >= 8 and all(fast.decode(bytes.fromhex(x)) is None for x in shared["damaged"])
    told = fast.notes([fast.decode(bytes.fromhex(ln[5:])) for ln in output.split("\n") if ln.startswith("NOTE ")])  # 2.3.0: what the law tells the app
    ok = ok and told == [{"tick": 0x123456, "t": round(0x123456 * 0.005, 3), "what": "wall felt", "turn_law": 1, "drive_law": 2, "a": -123, "b": 4567}]
    print(f"{'ok  ' if ok else 'FAIL'} PR-19: the data pack's decoder reads {len(frames)} of {len(made)} frames of fast data, and the {len(shared['frames'])} shared with the app's tests")
    return 0 if ok else 1


def check_box_frames(output: str) -> int:
    """PR-22: the data pack's prep/fast_frames.py puts every fetch of the black box that the test made together again, record by record."""
    spec = importlib.util.spec_from_file_location("pack_fast", PACK / "prep" / "fast_frames.py")
    fast = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fast)
    made = [bytes.fromhex(ln[5:]) for ln in output.split("\n") if ln.startswith("BBOX ")]
    frames, text, bad = fast.split(b"A:1.0B:2.0;\r\n".join(made))
    slots = fast.box(frames)
    ok = len(made) > 2000 and len(frames) == len(made) and not bad and len(slots) > 20 and all(s["whole"] for s in slots[:-1])
    # the test's values are told from the tick (test_blackbox.c, tick_of): the end of its first run, the last 216 ticks and the 100 after
    end = next((s for s in slots if s["box_kind"] == 1 and s["records"] == 316), None)
    ok = ok and end is not None and end["kind_name"] == "end" and end["reason"] == 7 and end["turn_law"] == 2 and end["drive_law"] == 3
    for r in end["rows"] if ok else []:
        t = r["tick"]
        ok = ok and r["roll"] == (t % 2000 - 1000) / 100 and r["pitch"] == -(t % 700) / 100 and r["heading_part"] == (t * 7 % 65536) / 100
        ok = ok and r["enc_a"] == max(-2047, min(2047, t % 4001 - 2000)) and r["drive"] == t % 61 - 30 and r["phase"] == t % 11 and r["running"] == (t < 3000)
        ok = ok and r["pwm_a"] == 28 * max(-127, min(127, round_half_away((t % 7001 - 3500) / 28))) and (r["plan_speed"] is None) == bool(t & 1)
        ok = ok and r["roll_rate"] == max(-4095, min(4095, t % 9003 - 4501)) / 10 and r["turn_rate"] == max(-4095, min(4095, t % 9007 - 4503)) / 10  # 3.3.0
        ok = ok and r["want_a"] == max(-4095, min(4095, t % 9001 - 4500)) and r["want_b"] == max(-4095, min(4095, 4500 - t % 9001)) and r["pwm_c"] == t % 12001 - 6000
    ok = ok and bool(end) and [r["tick"] for r in end["rows"]] == list(range(2784, 3100))
    turn = next((s for s in slots if s["box_kind"] == 3), None)
    ok = ok and turn is not None and turn["variant"] == 1 and turn["before"] == 59 and turn["rows"][59]["tick"] == 1700
    cut = fast.box(frames[:40])  # a fetch that broke off: nothing is given as whole
    ok = ok and all(s["whole"] for s in cut) and len(cut) <= 6
    # The frames that the app's tests share (protocol/test-vectors.json): still what this firmware makes, and read with the same values.
    shared = json.loads((FW.parent / "protocol" / "test-vectors.json").read_text(encoding="utf-8"))["unicycle"]["fast_data"]
    kinds = {1: "box_slot", 2: "box_data", 3: "box_end"}
    for vector in shared["box"]:
        frame = bytes.fromhex(vector["hex"])
        want = {"kind": kinds[vector["part"]], **{k: v for k, v in vector.items() if k not in ("hex", "part")}}
        if vector["part"] == 2:
            want["bytes"] = frame[2:12]
        ok = ok and frame in made and fast.decode(frame) == want
    for vector in shared["note_frames"]:
        ok = ok and fast.decode(bytes.fromhex(vector["hex"])) == {"kind": "note", **{k: v for k, v in vector.items() if k != "hex"}}
    ok = ok and len(shared["box"]) == 3 and all(fast.decode(bytes.fromhex(x)) is None for x in shared["unknown"])
    print(f"{'ok  ' if ok else 'FAIL'} PR-22: the data pack's reader puts {len(slots)} slots of the black box together from {len(made)} frames")
    return 0 if ok else 1


def round_half_away(x: float) -> int:
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)


def check_f1_with_data_pack(path: Path) -> int:
    """H9: the data pack's prep/extract.py decodes the F1 frames unchanged."""
    spec = importlib.util.spec_from_file_location("pack_extract", PACK / "prep" / "extract.py")
    extract = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(extract)
    telemetry, states = extract.decode(path.read_bytes())
    ok = len(telemetry) == 100 and not states
    for i, (_, v) in enumerate(telemetry):
        ok = ok and abs(v[0] - (100 + i) / 100) < 1e-5 and v[6] == i and v[9] == -3500 and v[11] == -6000
    print(f"{'ok  ' if ok else 'FAIL'} H9: the data pack's decoder reads {len(telemetry)} of 100 F1 frames")
    return 0 if ok else 1


def run_rows(run_id: str, pack: Path = PACK) -> list[str]:
    """The rows of one run from the first tick with a motor command to the first tick after the last one."""
    with gzip.open(pack / "runs" / f"{run_id}.csv.gz", "rt", encoding="utf-8") as f:
        rows = list(csv.reader(f))[1:]
    on = [i for i, r in enumerate(rows) if any(float(x) != 0 for x in r[10:13])]
    return [" ".join(r[1:3] + r[4:13]) for r in rows[on[0]: on[-1] + 2]]


def usb_runs(pack: Path = PACK) -> dict[str, dict]:
    """The data pack's runs at 200 Hz, run -> its line of the index. Those that Bluetooth carried have neither rates nor motor commands."""
    with open(pack / "runs" / "index.csv", encoding="utf-8") as f:
        return {row["run"]: row for row in csv.DictReader(f) if row["source"] == "usb"}


def r1_expected(row: dict) -> tuple[int, float] | None:
    """What R1 must find in a run: the list above for the first 30, the robot's own word for one that ran on this firmware. Reasons that the
    recording cannot show (battery, link, sensor, lateness) are not expected."""
    if row["firmware"].startswith("open") and row["firmware_reason_after"] in R1_VISIBLE:
        return int(row["firmware_reason_after"]), float(row["seconds_on"])
    return R1_EXPECTED.get(row["run"])


def replay(exe: Path, pack: Path = PACK, only: str = "") -> int:
    """R1. only: the runs of one session, for runs that were just imported."""
    rows = usb_runs(pack)
    runs = [run for run in rows if run.startswith(only)]
    failures = 0
    print(f"R1: {len(runs)} runs through the running rules")
    for run_id in runs:
        out = subprocess.run([str(exe)], input="\n".join(run_rows(run_id, pack)) + "\n", capture_output=True, text=True,
                             check=True).stdout.split()
        reason, tick = int(out[0]), int(out[1])
        want = r1_expected(rows[run_id])
        if want is None:
            ok = reason == 0
            text = "no trip" if ok else f"UNEXPECTED trip, reason {reason} at {tick * TICK:.3f} s"
        else:
            near = R1_TOLERANCE if run_id in R1_EXPECTED else 0.05  # the robot's own stop: the recording has gaps, and shows it a step or two later
            ok = reason == want[0] and abs(tick * TICK - want[1]) <= near + 1e-9
            text = f"reason {reason} at {tick * TICK:.3f} s (expected {want[0]} at {want[1]:.3f} s)"
        failures += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {run_id}: {text}")
    return failures


def model_tests() -> int:
    """The tests in closed loop with the data pack's plant (tests/model/), R7 and R8, in processes of their own."""
    if importlib.util.find_spec("numpy") is None:
        print("SKIP model tests, R7 and R8: need numpy (requirements-test.txt)")
        return 0
    failures = 0
    for script in ("tests/model/acceptance.py", "tests/replay/r7.py", "tests/replay/r8.py"):
        result = subprocess.run([sys.executable, script], cwd=FW, capture_output=True, text=True, encoding="utf-8")
        print(result.stdout.rstrip())
        if result.returncode != 0:
            print(result.stderr.rstrip())
            print(f"FAIL {script} (exit {result.returncode})")
            failures += 1
    return failures


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sanitize", action="store_true")
    ap.add_argument("--only", help="one test name, 'replay' or 'model'")
    args = ap.parse_args()
    if args.only and args.only not in (*TESTS, "replay", "model"):
        ap.error(f"no test is named {args.only!r}; there are {', '.join(TESTS)}, replay and model")     # it ran nothing and said ALL PASSED until F18
    cc = find_compiler()
    print("compiler:", " ".join(Path(c).name if os.sep in c else c for c in cc), "(sanitizers on)" if args.sanitize else "")
    failures = 0
    if not args.only:
        failures += source_rules() + type_check(cc) + robot_build_refused(cc)
    for name, sources in TESTS.items():
        if args.only and args.only != name:
            continue
        exe = build(cc, "test_" + name, sources, args.sanitize)
        f1 = BUILD / "f1.bin"
        args_extra = [str(f1.relative_to(FW))] if name == "telemetry" else []
        if name == "verify":
            failures += make_packed_images()
            failures += compare_images()
            args_extra = ["build/host/packed-a.ubl", "build/host/packed-b.ubl"]
        result = subprocess.run([str(exe), *args_extra], capture_output=True, text=True, cwd=FW)
        print("\n".join(ln for ln in result.stdout.splitlines() if ln.strip() and not ln.startswith(("LINE ", "FAST ", "BBOX ", "NOTE "))))
        if name == "fast":
            failures += check_fast_frames(result.stdout)
        if name == "blackbox":
            failures += check_box_frames(result.stdout)
        if name == "status":
            failures += check_status_lines(result.stdout)
        if name == "telemetry":
            failures += check_f1_with_data_pack(f1)
        if result.returncode != 0:
            failures += 1
            print(result.stderr.rstrip())
            print(f"FAIL test_{name} (exit {result.returncode})")
    if not args.only or args.only == "replay":
        failures += replay(build(cc, "replay_cli", REPLAY, args.sanitize))
    if not args.only or args.only == "model":
        failures += model_tests()
    print("ALL PASSED" if failures == 0 else f"{failures} FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
