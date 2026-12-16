# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The whole way of a recording, with the programs that really do it: the simulated firmware's USB bytes go through the toolkit's recorder
(toolkit/src/stm32bc/recording.py) and the app's export (app/src/BalanceControl.Core/Recording) into a copy of the data pack.

    python firmware/scripts/test_export_chain.py [--must]

R8 makes its exports itself, as protocol/recording-format.md says. This test notices when the app, the toolkit and the importer understand that page
differently. It needs pyserial and the .NET SDK; without them it is skipped, with --must (CI) it fails. No port is opened, no robot is needed.
"""

from __future__ import annotations

import csv
import gzip
import json
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

FW = Path(__file__).resolve().parent.parent
ROOT = FW.parent
PACK = ROOT / "docs" / "research" / "data-pack"
OUT = FW / "build" / "chain"
sys.path[:0] = [str(ROOT / "toolkit" / "src"), str(FW / "tests" / "model"), str(FW / "tests" / "replay"), str(FW / "scripts")]
FAILED: list[str] = []


def ok(condition: bool, what: str) -> None:
    if not condition:
        FAILED.append(what)


def build() -> list[str]:
    """The small program around the app's export. All its output stays in firmware/build/."""
    done = subprocess.run(["dotnet", "build", str(FW / "tests" / "chain" / "RealExport.csproj"), "-c", "Release", "--nologo", "-v", "q",
                           f"-p:ArtifactsPath={OUT}", "-p:UseArtifactsOutput=true"], capture_output=True, text=True, timeout=600)
    if done.returncode:
        raise SystemExit(f"FAIL the app's export does not build:\n{done.stdout[-3000:]}{done.stderr[-1000:]}")
    return ["dotnet", str(next((OUT / "bin").rglob("RealExport.dll")))]


def as_1x(frames: list[bytes]) -> list[bytes]:
    """The same stream as firmware 1.x sends it: the state as twelve floats, and no events."""
    out: list[bytes] = []
    for f in frames:
        if f[2:3] == b"\xf2":
            v = struct.unpack(">HBBHhhhhHHHHIHHHH", f[4:-1])
            f = b"\xaa\xaa\xf2\x30" + struct.pack(">12f", 100, v[1], v[2], 0, v[4] / 100, v[5] / 100, 0, 0, v[9], v[11] / 1000, v[12], 0)
            f += bytes([sum(f) & 0xFF])
        elif f[2:3] == b"\xf3":
            f = out[-1]
        out.append(f)
    return out


def simulated(path: Path) -> str:
    """Says in the recording that its robot is none, so that nothing can take it into the real pack. Returns its start time."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        first, *rest = f.read().splitlines()
    head = json.loads(first)
    with gzip.open(path, "wt", encoding="utf-8", newline="\n") as f:
        f.write("\n".join([json.dumps(head | {"demo": True}), *rest]) + "\n")
    return head["start_utc"]


def recorded(recorder, folder: Path, records: list[list[bytes]]) -> Path:
    """The USB bytes of these sessions, one after the other, as `stm32bc uni record` writes them: read in blocks of six steps."""
    now = [0.0]
    writer, parser = recorder.RecordingWriter(folder, "usb", recorder.UNICYCLE, lambda: now[0]), recorder.UsbParser()
    frames = [f for r in records for f in r]
    for n in range(0, len(frames), 6):
        now[0] = min(n + 6, len(frames)) * 0.005
        for line in parser.feed(b"".join(frames[n:n + 6])):
            writer.write(line)
    ok(parser.bad_checksums == 0 and parser.skipped_bytes == 0, f"the recorder lost something: {parser.bad_checksums}, {parser.skipped_bytes} bytes")
    return writer.close("closed")


def app_recording(path: Path, start: str, version: int, at: float) -> None:
    """The app's recording of the same time, with one more run that nobody recorded over USB."""
    lines = [{"k": "recording", "t": 0, "format": 1, "source": "app", "program": "0.0.0", "robot": "dual-reaction-wheel-unicycle", "demo": True,
              "start_utc": start, "settings": {"experimental_fw2": True}},
             {"k": "fw", "t": 0.5, "version": version, "name": "x", "reason": 0, "flags": 0, "zero_roll": 0.1, "zero_pitch": 0.2},
             *({"k": "page", "t": 0.6, "page": n, "values": [1, 2, 3, 4, 5]} for n in (1, 2, 3)),
             {"k": "tx", "t": at, "n": 1, "hex": "796201" + "0A0D", "name": "start", "why": "start (Enter key)"},
             {"k": "state", "t": at + 0.05, "armed": True, "running": True, "supervised": True, "mode": "run"},
             *({"k": "s", "t": round(at + 0.1 + n // 2 * 0.4, 3), "roll": 2.5, "pitch": 1.0, "fly_a": 4, "fly_b": -5, "drive": 1, "battery": 24.1,
                "page": [1, 2, 3, 4, 5]} for n in range(25)),
             {"k": "tx", "t": at + 5, "n": 2, "hex": "796202" + "0A0D", "name": "stop", "why": "time limit"},
             {"k": "state", "t": at + 5.05, "armed": True, "running": False, "supervised": True, "mode": "ready"}]
    lines.append({"k": "end", "t": at + 9, "why": "disconnected", "lines": len(lines) + 1})
    path.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8", newline="\n")


def main() -> int:
    try:
        from stm32bc import recording as recorder
    except ImportError as error:
        recorder = None
        missing = str(error)
    if recorder is None or not shutil.which("dotnet"):
        print(f"{'FAIL' if '--must' in sys.argv else 'SKIP'} the way of a recording: {missing if recorder is None else 'no .NET SDK'}")
        return int("--must" in sys.argv)
    import fwcore
    import r8

    tool = build()
    fw = fwcore.Firmware(fwcore.build())
    records = [r8.run_of(fw, 6.0, 0), r8.run_of(fw, 9.0, 4), r8.run_of(fw, 9.0, 2, {"at": 9.0, "do": "block", "wheel": "a", "value": True})]
    with tempfile.TemporaryDirectory() as tmp:
        for version, name, change in ((200, "open 2.0.0", list), (100, "rework 1.0.0", as_1x)):
            work = Path(tmp) / str(version)
            (work / "out").mkdir(parents=True)
            shutil.copytree(PACK, work / "pack", ignore=shutil.ignore_patterns("__pycache__", "figures", "results"))
            usb = recorded(recorder, work / "local", [change(r.frames) for r in records])
            app = work / "local" / "x-app.jsonl"
            app_recording(app, simulated(usb), version, 300.0)
            done = subprocess.run([*tool, str(app), str(usb), str(work / "out")], capture_output=True, text=True, timeout=120)
            ok(done.returncode == 0, f"{name}: the app's export: {done.stdout}{done.stderr[-500:]}")
            if done.returncode:
                continue
            folder = next((work / "out").iterdir())
            command = [sys.executable, str(PACK / "prep" / "import_session.py"), str(folder), "--out", str(work / "pack")]
            done = subprocess.run(command, capture_output=True, text=True)
            ok(done.returncode == 1 and "simulated robot" in done.stdout, f"{name}: a simulated robot's recording was not refused: {done.stdout}")
            done = subprocess.run([*command, "--allow-demo"], capture_output=True, text=True)
            ok(done.returncode == 0, f"{name}: the importer: {done.stdout}{done.stderr[-500:]}")
            if done.returncode:
                continue
            with (work / "pack" / "runs" / "index.csv").open(encoding="utf-8", newline="") as f:
                index = [r for r in csv.DictReader(f) if r["session"] == folder.name]
            ok([(r["source"], r["firmware"]) for r in index] == [("usb", name)] * 3 + [("bluetooth", name)], f"{name}: the index: {index}")
            ok((work / "pack" / ("states2" if version >= 200 else "states") / f"{folder.name}.csv").exists(), f"{name}: no states")
            for n, rec in enumerate(records):  # as in R8: every step of the simulation, once
                with gzip.open(work / "pack" / "runs" / f"{folder.name}-{n:02d}.csv.gz", "rt", encoding="utf-8", newline="") as f:
                    on = [r for r in csv.DictReader(f) if float(r["t"]) >= 0]
                first = next(k for k, c in enumerate(rec.cmd) if any(c))
                off = min(sum(tuple(int(r[k]) for k in ("pwm_a", "pwm_b", "pwm_c")) != c for r, c in zip(on, rec.cmd[first + late:])) for late in (0, 1))
                ok(len(on) > 900 and off <= 12 + n * 4, f"{name}, run {n}: {off} of {len(on)} rows are not those of the simulation")
    for line in FAILED:
        print(f"  FAIL {line}")
    print(f"{'FAIL' if FAILED else 'ok  '} the way of a recording: toolkit's recorder, app's export, importer; firmware 2.x and 1.x")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
