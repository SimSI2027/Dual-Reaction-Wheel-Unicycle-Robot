# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The whole way of a recording, with the programs that really do it: the simulated firmware's USB bytes go through the toolkit's recorder
(toolkit/src/stm32bc/recording.py) and the app's export (app/src/BalanceControl.Core/Recording) into a copy of the data pack.

    python firmware/scripts/test_export_chain.py [--must]

R8 makes its exports itself, as protocol/recording-format.md says. This test notices when the app, the toolkit and the importer understand that page
differently. It needs pyserial and the .NET SDK; without them it is skipped, with --must (CI) it fails. No port is opened, no robot is needed.

And the way of a run without the cable: the simulated firmware's fast data over Bluetooth (firmware-spec PR-19), read by the data pack's reader into the lines
the app's recorder writes of it, through the app's export and the importer: a run of 50 rows a second with its heading, also when frames were lost on the way.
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
VERSION = int(__import__("re").search(r"#define FW_VERSION\s+(\d+)u", (FW / "core" / "fw_defs.h").read_text(encoding="utf-8")).group(1))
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


def fast_recording(path: Path, start: str, rows: list[dict], states: list[dict], at: float, law: tuple = (), version: int = 204) -> None:
    """The app's recording of a run without the cable, as its recorder writes it: a line for every frame of fast data (fd, fs), and the status lines between
    them, which alone would make a run of five rows a second."""
    on = [r for r in rows if r["pwm_a"] or r["pwm_b"] or r["pwm_c"]]
    first, last = on[0]["tick"], on[-1]["tick"]

    def clock(tick: int) -> float:
        return round(at + (tick - first) * 0.005, 3)

    lines = [{"k": "recording", "t": 0, "format": 1, "source": "app", "program": "0.0.0", "robot": "dual-reaction-wheel-unicycle", "demo": True,
              "start_utc": start, "settings": {"experimental_fw2": True, "fast_data": True}},
             {"k": "fw", "t": 0.5, "version": version, "name": "x", "reason": 0, "flags": 0, "zero_roll": 0.1, "zero_pitch": 0.2},
             *({"k": "page", "t": 0.6, "page": n, "values": [1, 2, 3, 4, 5]} for n in (1, 2, 3))]
    body = [{"k": "tx", "t": clock(first) - 0.05, "n": 1, "hex": "796201" + "0A0D", "name": "start", "why": "start (Enter key)"},
            {"k": "state", "t": clock(first), "armed": True, "running": True, "supervised": True, "mode": "run"},
            {"k": "tx", "t": clock(last) - 0.02, "n": 2, "hex": "796202" + "0A0D", "name": "stop", "why": "time limit"},
            {"k": "state", "t": clock(last) + 0.03, "armed": True, "running": False, "supervised": True, "mode": "ready"}]
    body += [{"k": "fd", "t": clock(r["tick"]), "tick": r["tick"], "every": r["every"], "roll": r["roll"], "pitch": r["pitch"], "yaw": r["heading"],
              "fly_a": r["fly_a"], "fly_b": r["fly_b"], "drive": r["drive"], "pwm_a": r["pwm_a"], "pwm_b": r["pwm_b"], "pwm_c": r["pwm_c"],
              **({"lost": r["gap"]} if r["gap"] else {})} for r in rows]
    body += [{"k": "fs", "t": clock(x["tick"]), "tick": x["tick"], "mode": x["mode"], "reason": x["reason"], "battery_v": x["battery_v"], "yaw": x["heading"],
              "est_roll": x["est_roll"], "est_pitch": x["est_pitch"], "late": x["late"]} for x in states]
    body += [{"k": "fl", "t": clock(x["tick"]) + 0.004, **{k: v for k, v in x.items() if k not in ("t", "phase_name")}} for x in law]
    body += [{"k": "s", "t": clock(r["tick"]) + 0.001, "roll": round(r["roll"], 1), "pitch": round(r["pitch"], 1), "fly_a": int(r["fly_a"]), "fly_b": int(r["fly_b"]),
              "drive": int(r["drive"]), "battery": 24.1, "page": [1, 2, 3, 4, 5]} for r in rows[::10]]
    lines += sorted(body, key=lambda x: x["t"])
    lines.append({"k": "end", "t": lines[-1]["t"] + 4, "why": "disconnected", "lines": len(lines) + 1})
    path.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8", newline="\n")


def without_cable(tool: list[str], fw, r8, tmp: Path) -> None:
    """A run of 9 s with the fast data on, whole and with frames lost on the way."""
    sys.path.insert(0, str(PACK / "prep"))
    import fast_frames
    ask = [{"at": at, "do": "command", "code": 0x60, "arg": 0} for at in (3.0, 3.2, 3.4)]   # twice within a second: on, at 25 a second; once more: 50 (2.2.0)
    rec = r8.run_of(fw, 9.0, 1, *ask)
    frames, _, bad = fast_frames.split(bytes(rec.fast), wide=True)  # 3.7.0: the leans in steps of 0.02 deg
    ok(bad == 0 and sum(f["kind"] == "data" for f in frames) > 50 * 14, f"fast data: {len(frames)} frames, {bad} damaged")
    data = [n for n, f in enumerate(frames) if f["kind"] == "data"]
    states = [f for f in frames if f["kind"] == "state"]
    for name, lost in (("whole", ()), ("frames lost", (data[300], data[301], data[450], data[600]))):
        left = [f for n, f in enumerate(frames) if n not in lost]
        rows = fast_frames.rows(left)
        ok(sum(r["gap"] for r in rows) == len(lost), f"fast data, {name}: the reader counts {sum(r['gap'] for r in rows)} lost frames")
        work = tmp / f"fast-{len(lost)}"
        (work / "out").mkdir(parents=True)
        (work / "local").mkdir()
        shutil.copytree(PACK, work / "pack", ignore=shutil.ignore_patterns("__pycache__", "figures", "results"))
        app = work / "local" / "x-app.jsonl"
        told = fast_frames.law(left)
        ok(4 <= len(told) <= 9 and len(states) >= 5, f"fast data, {name}: {len(told)} law frames and {len(states)} state frames in 15 s")
        fast_recording(app, "2026-01-01T10:00:00Z", rows, states, 300.0, told, VERSION)
        done = subprocess.run([*tool, str(app), "-", str(work / "out")], capture_output=True, text=True, timeout=120)
        ok(done.returncode == 0, f"fast data, {name}: the app's export: {done.stdout}{done.stderr[-500:]}")
        if done.returncode:
            continue
        folder = next((work / "out").iterdir())
        done = subprocess.run([sys.executable, str(PACK / "prep" / "import_session.py"), str(folder), "--out", str(work / "pack"), "--allow-demo"], capture_output=True, text=True)
        ok(done.returncode == 0 and "1 from fast data" in done.stdout, f"fast data, {name}: the importer: {done.stdout}{done.stderr[-500:]}")
        if done.returncode:
            continue
        with (work / "pack" / "runs" / "index.csv").open(encoding="utf-8", newline="") as f:
            index = [r for r in csv.DictReader(f) if r["session"] == folder.name]
        ok([(r["source"], r["rate_hz"], r["firmware"]) for r in index] == [("fast", "50", f"open {VERSION // 100}.{VERSION // 10 % 10}.{VERSION % 10}")], f"fast data, {name}: the index: {index}")
        ok(len(index) == 1 and abs(float(index[0]["seconds_on"]) - 9.0) < 0.1 and "Enter key" in index[0]["started_by"] and "time limit" in index[0]["ended_by"],
           f"fast data, {name}: the index: {index}")
        with gzip.open(work / "pack" / "runs" / f"{folder.name}-00.csv.gz", "rt", encoding="utf-8", newline="") as f:
            got = list(csv.DictReader(f))
        on = [r for r in rows if r["pwm_a"] or r["pwm_b"] or r["pwm_c"]]
        want = [r for r in rows if on[0]["tick"] - 400 <= r["tick"] <= on[-1]["tick"] + 400]
        same = len(got) == len(want) and all(
            abs(float(g["t"]) - (w["tick"] - on[0]["tick"]) * 0.005) < 0.0006 and g["gyro_roll"] == "" and all(
                abs(float(g[k]) - w[v]) < 0.006 for k, v in (("roll", "roll"), ("pitch", "pitch"), ("yaw", "heading"), ("fly_a", "fly_a"), ("fly_b", "fly_b"), ("drive", "drive"),
                                                               ("pwm_a", "pwm_a"), ("pwm_b", "pwm_b"), ("pwm_c", "pwm_c")))
            for g, w in zip(got, want))
        ok(same, f"fast data, {name}: {len(got)} rows in the pack, {len(want)} frames of the simulation, or other values")
        with (work / "pack" / "law" / f"{folder.name}.csv").open(encoding="utf-8", newline="") as f:
            law = list(csv.DictReader(f))
        fields = [k for k in law[0] if k not in ("rec_s", "frame", "run", "t")] if law else []
        ok(len(law) == len(told) and len(fields) == 14 and all(int(g["frame"]) == w["tick"] and all(abs(float(g[k]) - w[k]) < 0.0002 for k in fields) for g, w in zip(law, told)),
           f"fast data, {name}: what the law told is in the pack, {len(law)} lines of {len(told)}")
        inside = [g for g, w in zip(law, told) if on[0]["tick"] - 400 <= w["tick"] <= on[-1]["tick"] + 400]
        ok(len(inside) >= 3 and all(g["run"] == "0" and abs(float(g["t"]) - (int(g["frame"]) - on[0]["tick"]) * 0.005) < 0.0006 for g in inside)
           and all(g["run"] == "-1" for g in law if g not in inside), f"fast data, {name}: each line of the law knows its run and its second")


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
        without_cable(tool, fw, r8, Path(tmp))
    for line in FAILED:
        print(f"  FAIL {line}")
    print(f"{'FAIL' if FAILED else 'ok  '} the way of a recording: toolkit's recorder, app's export, importer; firmware 2.x and 1.x; and a run without the cable, of fast data")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
