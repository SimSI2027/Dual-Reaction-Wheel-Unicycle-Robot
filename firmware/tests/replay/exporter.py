# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Makes a session as the app or the toolkit exports it (protocol/recording-format.md) from simulated runs, for the tests of what reads one.

The firmware's own USB frames are taken apart here, by the layouts of 02-protocol.md. `demo` is true in every recording made here: the importer
must never let one into the real data pack.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import struct
import sys
from pathlib import Path

PACK = Path(__file__).resolve().parents[3] / "docs" / "research" / "data-pack"
sys.path.insert(0, str(PACK / "prep"))
import import_session as imp  # noqa: E402


def line_of(frame: bytes, t: float) -> dict | None:
    """One USB frame as a line of the recording."""
    if len(frame) < 5 or frame[:2] != b"\xaa\xaa" or sum(frame[:-1]) & 0xFF != frame[-1]:
        return None
    kind, body = frame[2], frame[4:-1]
    if kind == 0xF1:
        return {"k": "f1", "t": t, "v": [round(x, 4) for x in struct.unpack(">12f", body)]}
    if kind == 0xF2:
        v = struct.unpack(">HBBHhhhhHHHHIHHHH", body)
        item = dict(zip(imp.STATE2, v))
        for k in ("zero_roll", "zero_pitch", "est_roll", "est_pitch"):
            item[k] /= 100
        item["battery_v"] /= 1000
        return {"k": "f2", "t": t, "layout": 2, **item}
    if kind == 0xF3:
        event, tick, *args = struct.unpack(">BI3h", body)
        return {"k": "f3", "t": t, "event": event, "tick": tick, "args": args}
    return None


def zipped(text: str) -> bytes:
    out = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as z:
        z.write(text.encode())
    return out.getvalue()


def table(rows) -> str:
    text = io.StringIO()
    csv.writer(text, lineterminator="\n").writerows(rows)
    return text.getvalue()


def lines_of(records: list) -> list[dict]:
    """The records of some simulated sessions, one after the other, as one USB recording."""
    lines = [{"k": "recording", "t": 0, "format": 1, "source": "usb", "program": "0.0.0", "robot": imp.ROBOT, "demo": True, "settings": {}}]
    t = 0.0
    for rec in records:
        for frame in rec.frames:
            t += 0.005
            item = line_of(frame, round(t, 4))
            if item:
                lines.append(item)
    return [*lines, {"k": "end", "t": round(t, 4), "why": "closed", "lines": len(lines) + 1}]


def export(folder: Path, records: list, firmware: str = "open 2.0.0", bluetooth: bool = True, fill: bool = False) -> Path:
    """Writes the export. fill: the CSV repeats a row where the firmware sent a state instead of telemetry; if not, the row is simply missing.
    Whoever writes exports may do either."""
    session, lines = folder.name, lines_of(records)
    (folder / "runs").mkdir(parents=True)
    (folder / "states2").mkdir()
    (folder / "usb.jsonl.gz").write_bytes(zipped("".join(json.dumps(x) + "\n" for x in lines)))
    (folder / "README.txt").write_text("A session, sanitised.\n", encoding="utf-8")
    rows = imp.steps(lines, "usb") if fill else [tuple(x["v"]) for x in lines if x["k"] == "f1"]
    index, times = [imp.INDEX], [x["t"] for x in lines if x["k"] == "f1" or (fill and x["k"] in ("f2", "f3"))]
    for n, (a, b) in enumerate(imp.stretches(rows)):
        run, cut = f"{session}-{n:02d}", imp.cut(rows, a, b)
        (folder / "runs" / f"{run}.csv.gz").write_bytes(zipped(table([imp.COLUMNS, *cut])))
        e = {**dict.fromkeys(imp.INDEX, ""), "run": run, "session": session, "firmware": firmware, "start_rec_s": f"{times[a]:.3f}", **imp.measured(cut),
             "firmware_reason_after": str(next((x["reason"] for x in lines if x["k"] == "f2" and x["t"] > times[b]), "")), "started_by": "app", "ended_by": "time limit", "source": "usb", "rate_hz": "200"}
        index.append([e[k] for k in imp.INDEX])
    if bluetooth:
        run, cut = f"{session}-{len(index) - 1:02d}", [[f"{n // 2 * 0.4:.3f}", "3.0", "1.0", "", "", "", "", "4", "-5", "1", "", "", ""] for n in range(25)]
        (folder / "runs" / f"{run}.csv.gz").write_bytes(zipped(table([imp.COLUMNS, *cut])))
        e = {**dict.fromkeys(imp.INDEX, ""), "run": run, "session": session, "firmware": firmware, "start_rec_s": "900.000", "seconds_on": "4.80",
             "roll_at_start": "3.00", "pitch_at_start": "1.00", "peak_fly": "5", "peak_drive": "1", "source": "bluetooth", "rate_hz": "5"}
        index.append([e[k] for k in imp.INDEX])
    (folder / "runs" / "index.csv").write_text(table(index), encoding="utf-8", newline="\n")
    out, frame = [("rec_s", "frame", *imp.STATE2)], 0
    for x in lines:
        frame += x["k"] == "f1"
        if x["k"] == "f2":
            out.append((x["t"], frame, *(x[k] for k in imp.STATE2)))
    (folder / "states2" / f"{session}.csv").write_text(table(out), encoding="utf-8", newline="\n")
    return folder
