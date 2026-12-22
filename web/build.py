# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Builds the demo page into web/dist: the page, three.js, the robot's model, the firmware and the plant as WebAssembly, and a few real runs.

    python -m pip install -r web/requirements.txt
    npm ci --prefix web --ignore-scripts
    python web/build.py            # then: python -m http.server --directory web/dist

Nothing is fetched when the page is open: every file comes from this folder. Nothing in firmware/ is changed or written to.
"""

from __future__ import annotations

import csv
import gzip
import itertools
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # not even a cache in firmware/
WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
FW = ROOT / "firmware"
PACK = ROOT / "docs" / "research" / "data-pack" / "incoming"
DIST = WEB / "dist"
THREE = WEB / "node_modules" / "three"
MODULES = {"build/three.module.js": "three.module.js", "build/three.core.js": "three.core.js",
           "examples/jsm/loaders/GLTFLoader.js": "addons/loaders/GLTFLoader.js", "examples/jsm/utils/BufferGeometryUtils.js": "addons/utils/BufferGeometryUtils.js",
           "examples/jsm/utils/SkeletonUtils.js": "addons/utils/SkeletonUtils.js",
           "examples/jsm/controls/OrbitControls.js": "addons/controls/OrbitControls.js", "examples/jsm/environments/RoomEnvironment.js": "addons/environments/RoomEnvironment.js",
           "LICENSE": "LICENSE"}
CORE = ["crc", "sample", "supervisor", "proto_parser", "joystick", "settings", "commands", "telemetry", "fast_data", "status_line", "storage", "update", "fw_tick",
        "control", "control_turn", "control_zero"]
WRAPPED = {"attitude": "attitude_update", "sf_run": "sf_run_step"}  # as firmware/tests/model/fwcore.py builds them for shim.c
INCLUDES = ["core", "boot", "board", "hal", "tests"]
STEP = 0.005
EVERY = 2          # of the 200 readings a second the page keeps the mean of two
RUNS = [
    {"id": "stand-120", "file": "2026-12-20-h/runs/2026-12-20-h-01.csv.gz", "title": "Standing for 120 s", "firmware": "open firmware 2.0.0", "day": "20 December 2026",
     "text": "The longest stand so far, on its own. The app ended it at its time limit."},
    {"id": "drive-30", "file": "2026-12-16-a/runs/2026-12-16-a-02.csv.gz", "title": "Driven by hand, 30 s", "firmware": "reworked firmware 1.0.0", "day": "16 December 2026",
     "text": "Forward at 10 s, back at 15 s, left at 20 s, right at 25 s, each for a moment. The app ended it at its time limit."},
    {"id": "fall", "file": "2026-12-20-i/runs/2026-12-20-i-00.csv.gz", "title": "One that fell", "firmware": "open firmware 2.0.0", "day": "20 December 2026",
     "text": "Driven forward for 0.8 s at 5 s, and it did not catch itself: at 7 s the firmware switched the motors off, 15 degrees over. The next version was made stiffer front to back because of it."},
]


def wasm() -> Path:
    zig = [sys.executable, "-m", "ziglang", "cc", "--target=wasm32-wasi", "-mexec-model=reactor", "-std=c11", "-O2", "-ffp-contract=off", "-fno-sanitize=all", "-g0",
           "-Wall", "-Wextra", "-Werror", *(f"-I{FW / name}" for name in INCLUDES)]
    parts = WEB / "build"
    parts.mkdir(exist_ok=True)
    objects = []
    for name, function in WRAPPED.items():
        objects.append(parts / f"{name}.o")
        subprocess.run([*zig, f"-D{function}={function}_real", "-c", str(FW / "core" / f"{name}.c"), "-o", str(objects[-1])], check=True)
    out = DIST / "robot.wasm"
    sources = [WEB / "sim" / "sim.c", FW / "tests" / "model" / "shim.c", FW / "tests" / "model" / "plant_port.c", *(FW / "core" / f"{name}.c" for name in CORE), *objects]
    subprocess.run([*zig, *map(str, sources), "-o", str(out), "-lm", "-Wl,--strip-all"], check=True)
    return out


def plant() -> dict:
    sys.path[:0] = [str(FW / "tests" / "model"), str(FW / "scripts")]
    import world
    params = world.parameters(0)
    number = int(re.search(r"#define FW_VERSION\s+(\d+)", (FW / "core" / "fw_defs.h").read_text(encoding="utf-8"))[1])
    return {"firmware": f"{number // 100}.{number // 10 % 10}.{number % 10}", "params": world.flatten(params), "roll": params["place"]["roll_balance"], "pitch": params["place"]["pitch_balance"]}


def run(spec: dict) -> dict:
    """One real run as numbers: 16-bit whole numbers, little-endian, all readings of one column after the other."""
    with gzip.open(PACK / spec["file"], "rt", encoding="utf-8") as text:
        rows = list(csv.DictReader(text))
    time = [float(r["t"]) for r in rows]
    # The balance zeros of the recording's readings are the factory ones, 3.0 and 1.0 degrees: leans are counted from there, as in the app.
    columns = {"roll": (100, [float(r["roll"]) - 3.0 for r in rows]), "pitch": (100, [float(r["pitch"]) - 1.0 for r in rows]), "yaw": (50, unwrapped([float(r["yaw"]) for r in rows])),
               "a": (100, [float(r["fly_a"]) for r in rows]), "b": (100, [float(r["fly_b"]) for r in rows]), "drive": (100, [float(r["drive"]) for r in rows])}
    seconds = STEP * EVERY
    count = int((time[-1] - time[0]) / seconds)
    data, at, places = bytearray(), 0, []
    for k in range(count):  # by the clock, not by the row: a reading that is missing leaves no hole in the time
        end = time[0] + (k + 1) * seconds
        first = at
        while at < len(time) and time[at] < end - 1e-9:
            at += 1
        places.append((first, at) if at > first else (max(0, first - 1), max(1, first)))
    for scale, values in columns.values():
        means = [round(scale * sum(values[a:b]) / (b - a)) for a, b in places]
        data += struct.pack(f"<{count}h", *(max(-32768, min(32767, v)) for v in means))
    (DIST / "runs" / f"{spec['id']}.bin").write_bytes(data)
    on = [t for t, r in zip(time, rows) if any(float(r[m] or 0) for m in ("pwm_a", "pwm_b", "pwm_c"))]
    return {k: spec[k] for k in ("id", "title", "firmware", "day", "text")} | {
        "step": seconds, "start": time[0], "count": count, "columns": [[name, scale] for name, (scale, _) in columns.items()], "on": [on[0], on[-1]]}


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
    (DIST / "runs").mkdir()
    (DIST / "runs.json").write_text(json.dumps([run(spec) for spec in RUNS]), encoding="utf-8")
    (DIST / "plant.json").write_text(json.dumps(plant()), encoding="utf-8")
    wasm()
    (DIST / ".nojekyll").write_text("", encoding="utf-8")
    files = [p for p in DIST.rglob("*") if p.is_file()]
    print(f"web/dist: {len(files)} files, {sum(p.stat().st_size for p in files) / 1024:.0f} KB; robot.wasm {(DIST / 'robot.wasm').stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
