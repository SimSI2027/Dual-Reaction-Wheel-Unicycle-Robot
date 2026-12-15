# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""R7: the data pack's scripts/tables.py, unchanged, on new recordings in the data pack's format.

The recordings are made here: the firmware runs in the simulation, its F1 frames are decoded by the data pack's own
prep/extract.py and written as the pack's CSV files. A copy of the pack's scripts then makes its tables from them. Until
there is a control law the runs are of a held robot with the reaction wheels turning at a fixed command: they show that the
format carries through, and nothing about how it stands.
"""

from __future__ import annotations

import csv
import gzip
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FW = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW / "tests" / "model"))
import fwcore  # noqa: E402
import scenario  # noqa: E402

PACK = FW.parent / "docs" / "research" / "data-pack"
COLUMNS = ("t", "roll", "pitch", "yaw", "gyro_roll", "gyro_pitch", "gyro_yaw", "fly_a", "fly_b", "drive", "pwm_a", "pwm_b",
           "pwm_c")
INDEX = ("run", "session", "firmware", "settings", "features", "start_rec_s", "seconds_on", "roll_at_start", "pitch_at_start",
         "peak_fly", "peak_drive", "firmware_reason_after", "started_by", "ended_by", "keys", "note")


def extractor():
    spec = importlib.util.spec_from_file_location("pack_extract", PACK / "prep" / "extract.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def record(fw, decode, seconds: float, command: int) -> tuple[list[list], float]:
    """One run: rows of the pack's columns, t = 0 at the first tick with the motors on."""
    scn = scenario.load("m7-no-frames")
    scn["duration_s"] = 8.0 + seconds
    scn["actions"] = [{"at": 0.0, "do": "stub", "fly_a": command, "fly_b": command}, {"at": 6.0, "do": "start"},
                      {"at": 6.0 + seconds, "do": "stop"}]
    rec = scenario.play(fw, scn, stop_after_run=None)
    ((on, off, _),) = rec.runs()
    rows, values = [], None
    for t, frame in zip(rec.t, rec.frames):
        telemetry, _ = decode(frame)
        if telemetry:
            values = telemetry[0][1]
        # a tick that sent an F2 or F3 frame instead keeps the row before it, as the pack's own preparation does
        if values is not None and t >= on - 2.0:
            rows.append([f"{t - on:.3f}", *[f"{v:g}" for v in values]])
    return rows, off - on


def main() -> int:
    fw = fwcore.Firmware(fwcore.build())
    decode = extractor().decode
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copytree(PACK / "scripts", work / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        (work / "runs").mkdir()
        index = []
        for n, (seconds, command) in enumerate(((30.0, 300), (12.0, 350))):
            run_id = f"sim-{n}"
            rows, on = record(fw, decode, seconds, command)
            with gzip.open(work / "runs" / f"{run_id}.csv.gz", "wt", encoding="utf-8", newline="") as f:
                out = csv.writer(f, lineterminator="\n")
                out.writerow(COLUMNS)
                out.writerows(rows)
            entry = dict.fromkeys(INDEX, "")
            entry.update(run=run_id, firmware="simulation", features="7", seconds_on=f"{on:.2f}", ended_by="stop key")
            index.append(entry)
        with (work / "runs" / "index.csv").open("w", encoding="utf-8", newline="") as f:
            out = csv.DictWriter(f, INDEX, lineterminator="\n")
            out.writeheader()
            out.writerows(index)

        done = subprocess.run([sys.executable, "tables.py"], cwd=work / "scripts", capture_output=True, text=True)
        ok = done.returncode == 0
        for table in ("standing", "limits", "starts"):
            path = work / "results" / f"{table}.md"
            text = path.read_text(encoding="utf-8") if path.exists() else ""
            found = sum(line.startswith(("| sim-0 ", "| sim-1 ")) for line in text.splitlines())
            ok = ok and found >= 2
            print(f"  {table}.md: {found} rows of the new runs")
        if not ok:
            print(done.stderr)
    print(f"{'ok  ' if ok else 'FAIL'} R7: the data pack's tables.py, unchanged, on {len(index)} new recordings")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
