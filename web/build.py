# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Builds the demo page into web/dist: the page, three.js, the robot's model, every version of the firmware with the plant as WebAssembly,
and a few real runs.

    python -m pip install -r web/requirements.txt
    npm ci --prefix web --ignore-scripts
    python web/build.py            # then: python -m http.server --directory web/dist

Nothing is fetched when the page is open: every file comes from this folder. Nothing in firmware/ is changed or written to.
The older versions are their own C files out of git's history (firmware/scripts/versions.py), so this needs the whole history, not a shallow clone.
"""

from __future__ import annotations

import csv
import gzip
import itertools
import json
import re
import shutil
import statistics
import struct
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # not even a cache in firmware/
WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
FW = ROOT / "firmware"
sys.path[:0] = [str(FW / "tests" / "model"), str(FW / "scripts")]
import flight_report
import run_line
import versions
import world

PACK = ROOT / "docs" / "research" / "data-pack" / "incoming"
DIST = WEB / "dist"
THREE = WEB / "node_modules" / "three"
MODULES = {"build/three.module.js": "three.module.js", "build/three.core.js": "three.core.js",
           "examples/jsm/loaders/GLTFLoader.js": "addons/loaders/GLTFLoader.js", "examples/jsm/utils/BufferGeometryUtils.js": "addons/utils/BufferGeometryUtils.js",
           "examples/jsm/utils/SkeletonUtils.js": "addons/utils/SkeletonUtils.js",
           "examples/jsm/controls/OrbitControls.js": "addons/controls/OrbitControls.js", "examples/jsm/environments/RoomEnvironment.js": "addons/environments/RoomEnvironment.js",
           "LICENSE": "LICENSE"}
CORE = ["crc", "sample", "supervisor", "proto_parser", "joystick", "settings", "commands", "telemetry", "fast_data", "status_line", "storage", "update", "fw_tick",
        "control", "control_turn", "control_zero", "control_lab", "control_alg", "blackbox"]
WRAPPED = {"attitude": "attitude_update", "sf_run": "sf_run_step"}  # as firmware/tests/model/fwcore.py builds them for shim.c
INCLUDES = ["core", "boot", "board", "hal", "tests"]
STEP = 0.005
RUNS = [
    {"id": "v203", "file": "2026-12-21-e/runs/2026-12-21-e-01.csv.gz", "title": "2.0.3: drives and turns", "firmware": "open firmware 2.0.3", "day": "21 December 2026",
     "text": "The test pattern, played by the app: forward at 10 s, back at 16 s, then six turns by 90 degrees and a full one, from 22 s on. The USB cable was in; it twists the robot and slows its turns."},
    {"id": "v203-free", "file": "2026-12-21-d/runs/2026-12-21-d-00.csv.gz", "title": "2.0.3 without its cable", "firmware": "open firmware 2.0.3", "day": "21 December 2026", "slow": True,
     "text": "The same pattern with nothing attached."},
    {"id": "v202", "file": "2026-12-21-a/runs/2026-12-21-a-01.csv.gz", "title": "2.0.2: drives and turns", "firmware": "open firmware 2.0.2", "day": "21 December 2026",
     "text": "The same pattern with the version before: forward at 10 s, back at 16 s, turns from 22 s on. It ended when the robot was switched off."},
    {"id": "stand-120", "file": "2026-12-20-h/runs/2026-12-20-h-01.csv.gz", "title": "2.0.0: standing for 120 s", "firmware": "open firmware 2.0.0", "day": "20 December 2026",
     "text": "On its own. The app ended it at its time limit."},
    {"id": "fall", "file": "2026-12-20-i/runs/2026-12-20-i-00.csv.gz", "title": "2.0.0: one that fell", "firmware": "open firmware 2.0.0", "day": "20 December 2026",
     "text": "Driven forward for 0.8 s at 5 s, and it did not catch itself: at 7 s the firmware switched the motors off, 15 degrees over. The next version was made stiffer front to back because of it."},
    {"id": "drive-30", "file": "2026-12-16-a/runs/2026-12-16-a-02.csv.gz", "title": "1.0.0: driven by hand", "firmware": "reworked firmware 1.0.0", "day": "16 December 2026",
     "text": "Forward at 10 s, back at 15 s, left at 20 s, right at 25 s, each for a moment. The app ended it at its time limit. Version 1.0.0 is private: there is only this recording, and nothing of it is simulated here."},
]

# The app in the browser (web/site/app) replays these too: flight 5 of 27 December 2026, open firmware 2.9.2, flight 4 of 26 December, 2.9.0, and flight 2 of 24 December, 2.4.0, recorded over
# Bluetooth as the firmware's fast data, 25 or 50 readings a second. What became of each run is the word of docs/firmware/history/FLIGHT-5-LOG.md, FLIGHT-4-LOG.md and FLIGHT-2-LOG.md.
# "parts": a run whose recording was cut where readings were missing; its pieces are laid behind one another by the recording's own clock. "box": the run's number
# in its recording, for the six moments its black box kept. "whole": the recordings that are one, because a lost link cut them (run_line.joined); "pieces": the
# run's own pieces in them, laid behind one another by the robot's clock, which went on while the link was away.
FIVE = "2026-12-27-{0}/runs/2026-12-27-{0}-0{1}.csv.gz"
F5 = {"firmware": "open firmware 2.9.2", "day": "27 December 2026", "whole": [f"2026-12-27-{c}" for c in "abcde"]}
FOUR = "2026-12-26-a/runs/2026-12-26-a-0{}.csv.gz"
F4 = {"firmware": "open firmware 2.9.0", "day": "26 December 2026"}
FLIGHTS = [
    {"id": "f5-turns", "file": FIVE.format("a", 0), "box": 0, "title": "Flight 5, run 1: turns the same way", **F5,
     "text": "Eight quarter turns to the left, then eight to the right. Each turn that goes the same way winds the reaction wheels further, and nothing brought them down: 102 at most, and half of the sixteen were clean. 2.9.4 brings them down before a turn is over."},
    {"id": "f5-link", "file": FIVE.format("a", 1), "pieces": [("a", 1), ("b", 0), ("b", 1), ("c", 0), ("c", 1), ("d", 0), ("d", 1), ("e", 0), ("e", 1)], "box": 1,
     "title": "Flight 5, run 2: the link", **F5,
     "text": "The app closed its own Bluetooth link four times, for 5 to 8 s: standing, in a drive, in a turn, on the way home. The robot balanced on each time and the run went on. Where the line stands still nothing was recorded."},
    {"id": "f5-laps", "file": FIVE.format("e", 2), "box": 2, "title": "Flight 5, run 3: out and back", **F5,
     "text": "Six laps of 83 cm out, a half turn, and back. The half turns are done in 1.8 s, to the right as well as to the left. Before a drive it stands for up to 12 s: its wheels are too full to set out, which is what 2.9.4 changes."},
    {"id": "f5-again", "file": FIVE.format("e", 3), "box": 3, "title": "Flight 5, run 4: turns the same way, again", **F5,
     "text": "The sixteen quarter turns of run 1 once more. The wheels stayed slower, 94 at most, and 13 of the 16 were clean."},
    {"id": "f5-laps-again", "file": FIVE.format("e", 4), "box": 4, "title": "Flight 5, run 5: out and back, again", **F5,
     "text": "Run 3 once more, half a minute faster: 203 s on its wheels, and home within a centimetre by its own count."},
    {"id": "f4-laps", "file": FOUR.format(0), "parts": 5, "box": 0, "title": "Flight 4, run 1: out and back", **F4,
     "text": "Six laps of 83 cm out, a half turn, and back, each drive and each turn ended by the firmware itself; then \"come home\". It was the longest run, and the one that lost readings: 66 of 9,719, "
             "where the line stands still. While it waits for its reaction wheels it shakes: 22 % of its seconds."},
    {"id": "f4-turns", "file": FOUR.format(5), "box": 1, "title": "Flight 4, run 2: turns the same way", **F4,
     "text": "Eight quarter turns to the left, then eight to the right. The calmest run of the flight: it shook in 3 % of its seconds."},
    {"id": "f4-fast", "file": FOUR.format(6), "box": 2, "title": "Flight 4, run 3: out and back, fast", **F4,
     "text": "The same six laps with the drive that holds its line and no rest between the moves."},
    {"id": "f4-half", "file": FOUR.format(7), "box": 3, "title": "Flight 4, run 4: half and full turns", **F4,
     "text": "Half and full turns, left and right in turn. To the left a half turn took 2.3 s in the middle, to the right 4.5 s: there it waits for room in its reaction wheels."},
    {"id": "f4-wall", "file": FOUR.format(8), "box": 4, "title": "Flight 4, run 5: the wall", **F4,
     "text": "Four drives of 166 cm towards a wall, each followed by \"come home\"."},
    {"id": "f4-again", "file": FOUR.format(9), "box": 5, "title": "Flight 4, run 6: run 2 once more", **F4,
     "text": "The same sixteen quarter turns, and it shook in 45 % of its seconds. Why, and what the next version does about it, is what flight 5 is for."},
    {"id": "f2-roam", "file": "2026-12-24-k/runs/2026-12-24-k-00.csv.gz", "title": "Flight 2: the roam", "firmware": "open firmware 2.4.0", "day": "24 December 2026",
     "text": "Seven legs of a roam with the run that holds its line, 9.2 m in 90 s, quarter turns within a degree. It ended at the edge of a carpet: the firmware switched the motors off."},
    {"id": "f2-wall", "file": "2026-12-24-i/runs/2026-12-24-i-00.csv.gz", "title": "Flight 2: turns, then a wall", "firmware": "open firmware 2.4.0", "day": "24 December 2026",
     "text": "24 quarter and eighth turns with each of 2.4.0's four turning laws, then the drives. At 143 s it met a wall at 0.3 m/s in the run that holds its line, was turned by 66 degrees and fell in the stand after it."},
    {"id": "f2-curve", "file": "2026-12-24-j/runs/2026-12-24-j-01.csv.gz", "title": "Flight 2: a curve into a wall", "firmware": "open firmware 2.4.0", "day": "24 December 2026",
     "text": "Two curves with the dash. The second turned by about 90 degrees instead of 35 to 48 and ended at a wall after 18 s: 15 degrees over, and the firmware switched the motors off."},
    {"id": "f2-drives", "file": "2026-12-24-j/runs/2026-12-24-j-00.csv.gz", "title": "Flight 2: long drives", "firmware": "open firmware 2.4.0", "day": "24 December 2026",
     "text": "Twelve legs of 10 and 12 s with the dash and the two runs, 35 m in all, and rounds of two quarter turns. After 255 s it was heading for a wall, and the owner's hand ended it."},
]


def wasm(out: Path, version: str | None = None) -> None:
    """The robot with today's firmware, or with an older one's own files. sim.c, the plant and the compiler's flags are the same for all."""
    if version is None:
        plain = [FW / "tests" / "model" / "shim.c", *(FW / "core" / f"{name}.c" for name in CORE)]
        wrapped, includes = {FW / "core" / f"{name}.c": function for name, function in WRAPPED.items()}, [FW / name for name in INCLUDES]
    else:
        plain, wrapped, includes = versions.files(version)
    zig = [sys.executable, "-m", "ziglang", "cc", "--target=wasm32-wasi", "-mexec-model=reactor", "-std=c11", "-O2", "-ffp-contract=off", "-fno-sanitize=all", "-g0",
           "-Wall", "-Wextra", "-Werror", *(f"-I{folder}" for folder in includes)]
    if version is None or tuple(map(int, version.split("."))) >= (2, 3, 0):
        zig.append("-DWITH_BOX")  # the law's notes for its black box (shim.c, sim_box): from 2.3.0 on
    if version is None or tuple(map(int, version.split("."))) >= (2, 8, 0):
        zig.append("-DWITH_KNOWN")  # F12: the board's file has the sensor's misfit of flights 1 to 3 (shim.c, sim_sensor_known): from 2.8.0 on
    if (version is None or tuple(map(int, version.split("."))) >= (3, 0, 0)) and robot()["pitch"].get("slack", 0.0) >= 3.0:
        zig.append("-DWITH_BELT")  # F19: the page's robot has a slack belt, and 3.0.0 is told so as scenario.play tells it (sim.c, LOOSE_BELT; shim.c, sim_belt)
    if version is None or tuple(map(int, version.split("."))) >= (3, 4, 0):
        zig.append("-DFIRST_HOLD=1")  # F25: the page's robot keeps the old law's set, as until 3.3.0 after switch-on (sim.c, switch_on): its model is no judge of set 5
    parts = WEB / "build" / (version or "today")
    parts.mkdir(parents=True, exist_ok=True)
    objects = []
    for source, function in wrapped.items():
        objects.append(parts / f"{source.stem}.o")
        subprocess.run([*zig, f"-D{function}={function}_real", "-c", str(source), "-o", str(objects[-1])], check=True)
    subprocess.run([*zig, *map(str, (WEB / "sim" / "sim.c", FW / "tests" / "model" / "plant_port.c", *plain, *objects)), "-o", str(out), "-lm", "-Wl,--strip-all"], check=True)


def algorithm() -> None:
    """The algorithm's page: its numbers and its flown prices (algorithm/page.py), its pictures, and the live bench of algorithm/live with today's firmware (web/sim/algorithm.c)."""
    here = DIST / "algorithm"
    subprocess.run([sys.executable, str(ROOT / "algorithm" / "page.py"), str(here / "robot.json")], check=True)
    for picture in sorted((ROOT / "docs" / "assets" / "algorithm").glob("*.svg")):
        shutil.copyfile(picture, here / picture.name)
    zig = [sys.executable, "-m", "ziglang", "cc", "--target=wasm32-wasi", "-mexec-model=reactor", "-std=c11", "-O2", "-ffp-contract=off", "-fno-sanitize=all", "-g0", "-Wall", "-Wextra", "-Werror",
           *(f"-I{FW / name}" for name in INCLUDES)]
    parts = WEB / "build" / "algorithm"
    parts.mkdir(parents=True, exist_ok=True)
    objects = []
    for name, function in WRAPPED.items():
        objects.append(parts / f"{name}.o")
        subprocess.run([*zig, f"-D{function}={function}_real", "-c", str(FW / "core" / f"{name}.c"), "-o", str(objects[-1])], check=True)
    sources = [WEB / "sim" / "algorithm.c", FW / "tests" / "model" / "plant_port.c", FW / "tests" / "model" / "shim.c", *(FW / "core" / f"{name}.c" for name in CORE if name != "control_alg")]
    subprocess.run([*zig, *map(str, (*sources, *objects)), "-o", str(here / "robot.wasm"), "-lm", "-Wl,--strip-all"], check=True)


# Flight 13 (1 January 2027, firmware 3.8.0) for the pages "everyone" and "algorithm": stretches of its recordings, every reading as it came. (file, from s, to s)
CLIPS = {"circle": ("2027-01-01-b/runs/2027-01-01-b-05.csv.gz", 25.4, 45.0), "drive": ("2027-01-01-a/runs/2027-01-01-a-05.csv.gz", 75.0, 88.6),
         "stand": ("2027-01-01-a/runs/2027-01-01-a-00.csv.gz", 103.0, 123.0), "loop": ("2027-01-01-a/runs/2027-01-01-a-00.csv.gz", 108.0, 109.05)}


def clips() -> dict:
    """Leans are counted from where the robot balanced in that run: the middle of its readings while its motors were on and its drive wheel was still."""
    out = {}
    for name, (file, began, ended) in CLIPS.items():
        with gzip.open(PACK / file, "rt", encoding="utf-8") as text:
            rows = [{k: float(v or 0) for k, v in r.items()} for r in csv.DictReader(text)]
        still = [r for r in rows if r["pwm_c"] and abs(r["drive"]) < 2 and abs(r["pitch"]) < 10]
        zero = {k: statistics.median(r[k] for r in still) for k in ("roll", "pitch")}
        part = [r for r in rows if began <= r["t"] <= ended]
        yaw = unwrapped([r["yaw"] for r in part])
        out[name] = {"run": Path(file).name.removesuffix(".csv.gz"), "from": began, "t": [round(r["t"] - began, 3) for r in part], "roll": [round(r["roll"] - zero["roll"], 2) for r in part],
                     "pitch": [round(r["pitch"] - zero["pitch"], 2) for r in part], "yaw": [round(y - yaw[0], 1) for y in yaw],
                     **{k: [r[v] for r in part] for k, v in {"a": "fly_a", "b": "fly_b", "drive": "drive", "pwm": "pwm_c"}.items()}}
    return out


FLOWN: dict = {}                                                     # flown since firmware/scripts/versions.py was last written (only a clean-room session writes there): goes out once it is in there


def firmwares() -> list[dict]:
    """Today's first, then the older ones, newest first. ran: the day it ran on the real robot."""
    number = int(re.search(r"#define FW_VERSION\s+(\d+)", (FW / "core" / "fw_defs.h").read_text(encoding="utf-8"))[1])
    today = f"{number // 100}.{number // 10 % 10}.{number % 10}"
    out = [{"id": today, "file": "robot.wasm", "ran": versions.VERSIONS.get(today, (None, None, None))[2] or FLOWN.get(today)}]
    return out + [{"id": v, "file": f"robot-{v}.wasm", "ran": ran} for v, (_, _, ran) in reversed(versions.VERSIONS.items()) if v != today]


def robot() -> dict:
    """The robot as it runs now: without its cable, with the tyre fitted to flights 1 and 2 of 24 December 2026 (F10: firmware/scripts/fit_flights.py). Until F7 the
    page's robot was the one of the days with the USB cable in, whose twist turned it 40 to 160 degrees in a drive of 8 s; from F7 to F10 its floor was the one of the
    flight of 23 December. The numbers are the middle of firmware/scripts/motion.py's flight_robot (web/check.py holds them to it): what a second of rolling costs the
    reaction wheels, the tyre's hold (FLOOR, REACH, COUNTS, VISCOUS, ROCKS), how hard the wheels turn the body (KZ), no steady twist, no curved path."""
    params = world.parameters(0)
    hold, reach, counts, viscous = params["side"]["patch"][:4]
    # Flight 1 (2026-12-24): rolling costs the reaction wheels 7.4 units a second at any speed, not 147.5 a metre (motion.py: PER_SECOND, TWIST_MOST).
    params["side"].update(kyv=7.75 * 2.6 / 5.0, kyv_most=5.0, kz=3.15, patch_rocks=35.0, patch=[0.83 * hold, 0.30 * reach, 0.25 * counts, 0.32 * viscous, 0.0])
    params["side"]["patch_slides"] = 0.6    # F13 (data pack results/sweep-cost.md): rubber that slides in a sweep holds less than rubber that stands (motion.py: SLIDES)
    params["place"]["arc"] = 0.0
    if "wander" in params["sense"]:
        params["sense"]["wander"] = [0.0, 0.0, params["sense"]["wander"][2]]
    # F12 (data pack results/restless.md): the sensor reads a part of every turn as roll and as pitch, as on flights 1 to 3: the middle of flight_robot's
    # (0.925 and 1 times world.FLOWN). 2.8.0's board file has world.KNOWN; an older firmware is built without it.
    params["sense"]["cross"] = [0.925 * world.FLOWN[0], world.FLOWN[1]]
    params["sense"]["known"] = list(world.KNOWN)
    return params


def plant() -> dict:
    params = robot()
    # F18: where the gyro's scale about the vertical stands in the list, so that the app's page can let its simulated gyro miss (web/site/app/session.js)
    plain, off = world.flatten(params), world.flatten({**params, "sense": {**params["sense"], "scale_yaw": 2.0}})
    return {"gyro": next(i for i, (a, b) in enumerate(zip(plain, off)) if a != b), "params": plain, "roll": params["place"]["roll_balance"], "pitch": params["place"]["pitch_balance"], "known": params["sense"]["known"]}


def run(spec: dict) -> dict:
    """One real run as numbers: 16-bit whole numbers, little-endian, all readings of one column after the other. Every reading as it was recorded: no mean, nothing
    put in between. A slow one (Bluetooth, five a second) brings its times along; what it did not record is left out."""
    with gzip.open(PACK / spec["file"], "rt", encoding="utf-8") as text:
        rows = list(csv.DictReader(text))
    time = [float(r["t"]) for r in rows]
    # The balance zeros of the recording's readings are the factory ones, 3.0 and 1.0 degrees: leans are counted from there, as in the app.
    columns = {"roll": (100, [float(r["roll"]) - 3.0 for r in rows]), "pitch": (100, [float(r["pitch"]) - 1.0 for r in rows])}
    if not spec.get("slow"):
        columns["yaw"] = (20, unwrapped([float(r["yaw"]) for r in rows]))
    columns |= {"a": (20, [float(r["fly_a"]) for r in rows]), "b": (20, [float(r["fly_b"]) for r in rows]), "drive": (20, [float(r["drive"]) for r in rows])}
    if spec.get("slow"):
        count = len(rows)
        columns = {"t": (100, time)} | columns
        on = [0.0, spec_seconds(spec)]
    else:
        count, at, taken = round((time[-1] - time[0]) / STEP) + 1, 0, []
        for k in range(count):  # by the clock, not by the row: where a reading is missing the last one stays
            while at + 1 < len(time) and time[at + 1] < time[0] + (k + 0.5) * STEP:
                at += 1
            taken.append(at)
        columns = {name: (scale, [values[i] for i in taken]) for name, (scale, values) in columns.items()}
        driven = [t for t, r in zip(time, rows) if any(float(r[m] or 0) for m in ("pwm_a", "pwm_b", "pwm_c"))]
        on = [driven[0], driven[-1]]
    data = b"".join(struct.pack(f"<{count}h", *(max(-32768, min(32767, round(scale * v))) for v in values)) for scale, values in columns.values())
    (DIST / "runs" / f"{spec['id']}.bin").write_bytes(data)
    return {k: spec[k] for k in ("id", "title", "firmware", "day", "text")} | {
        "step": STEP, "slow": bool(spec.get("slow")), "start": time[0], "count": count, "columns": [[name, scale] for name, (scale, _) in columns.items()], "on": on}


def flight_run(spec: dict) -> dict:
    """One run of a flight, from the firmware's fast data: every reading with its own time, the heading and the motor commands with it. Nothing is put in between:
    where a recording was cut into parts, the time between them has no reading."""
    first = PACK / spec["file"]
    with (first.parent / "index.csv").open(encoding="utf-8", newline="") as text:
        listed = list(csv.DictReader(text))
    at = next(i for i, r in enumerate(listed) if r["run"] == first.name.removesuffix(".csv.gz"))
    parts, rows, marks, seconds = [(p, first.parent, 0.0) for p in listed[at:at + spec.get("parts", 1)]], [], [], 0.0
    if "pieces" in spec:
        parts = [piece(FIVE.format(*which), first) for which in spec["pieces"]]
    start = float(parts[0][0]["start_rec_s"])
    for part, folder, clock in parts:
        cut = bool(rows)                                           # one order, cut by the end of a part, stays one mark
        later = float(part["start_rec_s"]) + clock - start
        with gzip.open(folder / f"{part['run']}.csv.gz", "rt", encoding="utf-8") as text:
            for r in csv.DictReader(text):
                t = float(r["t"]) + later
                if not rows or t > rows[-1]["t"]:
                    rows.append({**r, "t": t})
        # what the app sent, as its recording's index tells it: "90° left 6.2 to 7.6 (test pattern)"
        for m in re.finditer(r"(?:^|; )(.+?) (-?[0-9.]+) to (-?[0-9.]+) \(test pattern\)", part["keys"]):
            began, ended = round(float(m[2]) + later, 1), round(float(m[3]) + later, 1)
            if cut and marks[-1][0] == m[1].strip():
                marks[-1][2] = max(ended, marks[-1][2])
            else:
                marks.append([m[1].strip(), min(began, ended), max(began, ended)])
            cut = False
        seconds = later + float(part["seconds_on"])
    columns = {"t": (100, [r["t"] for r in rows]), "roll": (100, [float(r["roll"]) - 3.0 for r in rows]), "pitch": (100, [float(r["pitch"]) - 1.0 for r in rows]),
               "yaw": (20, unwrapped([float(r["yaw"]) for r in rows])), "a": (20, [float(r["fly_a"]) for r in rows]), "b": (20, [float(r["fly_b"]) for r in rows]),
               "drive": (20, [float(r["drive"]) for r in rows]), "pa": (1, [float(r["pwm_a"]) for r in rows]), "pb": (1, [float(r["pwm_b"]) for r in rows]),
               "pc": (1, [float(r["pwm_c"]) for r in rows])}
    data = b"".join(struct.pack(f"<{len(rows)}h", *(max(-32768, min(32767, round(scale * v))) for v in values)) for scale, values in columns.values())
    (DIST / "runs" / f"{spec['id']}.bin").write_bytes(data)
    rates = {int(p["rate_hz"]) for p, _, _ in parts}
    return {k: spec[k] for k in ("id", "title", "firmware", "day", "text")} | {
        "step": STEP, "slow": False, "rate": max(rates), "rates": " and ".join(map(str, sorted(rates))), "start": columns["t"][1][0], "count": len(rows),
        "columns": [[name, scale] for name, (scale, _) in columns.items()], "on": [0.0, seconds], "marks": marks} | ({"box": black_box(spec)} if "box" in spec else {})


KINDS = {"link": "A lost link", "start": "The start", "turn": "A turn", "drive": "A drive", "bump": "A touch", "catch": "A catch", "end": "The end"}
RECORDINGS: dict[Path, tuple] = {}


def robot_clock(folder: Path) -> float:
    """The robot's clock less the recording's, as run_line.joined takes it."""
    return statistics.median(x["tick"] * STEP - x["t"] for x in run_line.read(folder / "recording.jsonl.gz") if x.get("k") in ("fd", "fs") and "tick" in x)


def piece(file: str, first: Path) -> tuple[dict, Path, float]:
    """One piece of a run that a lost link cut: its line of its recording's index, its folder, and what brings its recording's time onto the first one's."""
    path = PACK / file
    with (path.parent / "index.csv").open(encoding="utf-8", newline="") as text:
        found = next(r for r in csv.DictReader(text) if r["run"] == path.name.removesuffix(".csv.gz"))
    return found, path.parent, robot_clock(path.parent.parent) - robot_clock(first.parent.parent)


def black_box(spec: dict) -> list[dict]:
    """What the robot's black box kept of a run, 200 readings a second round six moments, as the app fetched it after the run (firmware/scripts/run_line.py reads them): every
    record as it came, in hundredths and tenths; t counts from the moment."""
    whole_one = [PACK / name / "recording.jsonl.gz" for name in spec.get("whole", [])] or [(PACK / spec["file"]).parent.parent / "recording.jsonl.gz"]
    path = whole_one[0]
    if path not in RECORDINGS:
        [(_, lines)] = run_line.joined([(p.parent.name, run_line.read(p)) for p in whole_one])
        whole = [(began, ended) for began, ended in run_line.runs_of(lines) if ended - began > 8]
        RECORDINGS[path] = (lines, whole)
    lines, whole = RECORDINGS[path]
    began, until = whole[spec["box"]][0], whole[spec["box"] + 1][0] if spec["box"] + 1 < len(whole) else lines[-1]["t"]
    out, kept = [], 0
    for slot in flight_report.box_of(lines, began, until):
        if not slot["whole"]:
            raise SystemExit(f"{spec['id']}: slot {slot['slot']} of its black box is not whole")
        kept += 1
        if not slot["rows"]:
            continue                                               # nothing came up in the run for this slot
        rows, at = slot["rows"], min(slot["before"], len(slot["rows"]) - 1)
        out.append({"kind": KINDS.get(slot["kind_name"], slot["kind_name"]), "before": at, "step": STEP,
                    "roll": [round(100 * (r["roll"] - 3.0)) for r in rows], "pitch": [round(100 * (r["pitch"] - 1.0)) for r in rows],
                    "heading": [round(10 * (r["heading"] - rows[at]["heading"])) for r in rows], "a": [round(4 * r["fly_a"]) for r in rows], "b": [round(4 * r["fly_b"]) for r in rows],
                    "drive": [round(4 * r["drive"]) for r in rows]})
    if kept != 6:
        raise SystemExit(f"{spec['id']}: {kept} of 6 slots of its black box are there")
    return out


def spec_seconds(spec: dict) -> float:
    path = PACK / spec["file"]
    with (path.parent / "index.csv").open(encoding="utf-8", newline="") as text:
        return next(float(r["seconds_on"]) for r in csv.DictReader(text) if r["run"] == path.name.removesuffix(".csv.gz"))


def unwrapped(heading: list[float]) -> list[float]:
    out = [0.0]
    for before, now in itertools.pairwise(heading):
        out.append(out[-1] + (now - before + 180) % 360 - 180)
    return out


def main() -> None:
    shutil.rmtree(DIST, ignore_errors=True)
    shutil.copytree(WEB / "site", DIST)
    for source, target in MODULES.items():
        (DIST / "three" / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(THREE / source, DIST / "three" / target)
    for path in (DIST / "three" / "addons").rglob("*.js"):  # the bare name needs an import map, and that a hole in the page's content policy
        text = path.read_text(encoding="utf-8")
        path.write_text(re.sub(r"from 'three'", "from '../../three.module.js'", text), encoding="utf-8")
    shutil.copyfile(ROOT / "model" / "export" / "robot.glb", DIST / "robot.glb")
    (DIST / "flown").mkdir()
    for picture in sorted((ROOT / "docs" / "assets" / "flown").glob("lean-*.webp")):      # the flown curve as a moving picture (web/moving.mjs)
        shutil.copyfile(picture, DIST / "flown" / picture.name)
    (DIST / "runs").mkdir()
    runs = [run(spec) for spec in RUNS]
    (DIST / "runs.json").write_text(json.dumps(runs), encoding="utf-8")
    (DIST / "app" / "runs.json").write_text(json.dumps([flight_run(spec) for spec in FLIGHTS] + runs), encoding="utf-8")
    # The test conductor's scripts and the arming checklist are the Windows app's own files, not copies kept here.
    scripts = sorted((ROOT / "app" / "src" / "BalanceControl.Core" / "Conductor" / "Scripts").glob("*.json"))
    (DIST / "app" / "tests.json").write_text(json.dumps([json.loads(p.read_text(encoding="utf-8")) for p in scripts]), encoding="utf-8")
    shutil.copyfile(ROOT / "protocol" / "flight-patterns.json", DIST / "app" / "flight-patterns.json")
    (DIST / "flight13.json").write_text(json.dumps(clips(), separators=(",", ":")), encoding="utf-8")
    (DIST / "plant.json").write_text(json.dumps(plant()), encoding="utf-8")
    all_of_them = firmwares()
    (DIST / "versions.json").write_text(json.dumps(all_of_them), encoding="utf-8")
    # The app page says which firmware runs in it, and with which sum it is built for the chip: the first of the list, the one that flies next.
    first, said = all_of_them[0]["id"], (WEB / "site" / "app" / "index.html").read_text(encoding="utf-8")
    if said.count(f"<span data-fw>{first}</span>") < 3 or versions.VERSIONS[first][1] not in said:
        raise SystemExit(f"web/site/app/index.html does not name {first} and its sum: its Firmware page and its line of what is real must")
    for n, one in enumerate(all_of_them):
        wasm(DIST / one["file"], one["id"] if n else None)
    algorithm()
    (DIST / ".nojekyll").write_text("", encoding="utf-8")
    files = [p for p in DIST.rglob("*") if p.is_file()]
    print(f"web/dist: {len(files)} files, {sum(p.stat().st_size for p in files) / 1024:.0f} KB; {len(all_of_them)} firmwares of about {(DIST / 'robot.wasm').stat().st_size / 1024:.0f} KB each")


if __name__ == "__main__":
    main()
