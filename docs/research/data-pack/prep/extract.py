"""Build the data pack's CSV files from raw USB recordings of the unicycle.

The raw recordings are not published (they are large and hold nothing more than the CSVs). This script documents
exactly how the CSVs were made, and lets anyone with the raw files make them again:

    python extract.py <folder with the raw .bin/.idx files> [--out <data-pack folder>]

It reads `sources.json` (next to this file): one entry per recording with its session name, firmware and settings.
For each recording it finds every stretch with a motor command other than 0, and writes

    runs/<session>-<nn>.csv.gz     200 Hz telemetry, from 2 s before the motors came on to 2 s after they went off
    states/<session>.csv           the reworked firmware's once-a-second state frame (only firmware 1.x sends it)
    Times are seconds since the recording began (rec_s), or since the motors came on (t); no wall-clock time.
    runs/index.csv                 one line per stretch

Nothing here talks to a robot. Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import struct
from bisect import bisect_right
from pathlib import Path

TICK = 0.005  # the firmware's control period; one telemetry frame per tick
PAD = 400  # frames kept before and after a stretch (2 s)
GAP = 100  # motors at 0 for fewer frames than this do not split a stretch (0.5 s)

TELEMETRY = ("roll", "pitch", "yaw", "gyro_roll", "gyro_pitch", "gyro_yaw", "fly_a", "fly_b", "drive", "pwm_a", "pwm_b", "pwm_c")
STATE = ("version", "mode", "reason", "flags", "zero_roll", "zero_pitch", "features", "deadzone", "tick_us_max",
         "battery_v", "ticks", "imu_missing")


def decode(data: bytes):
    """Frames of the USB stream: 0xAA 0xAA, function byte, 0x30, 12 big-endian floats, checksum (low byte of the sum of
    the 52 bytes before it). Function 0xF1 = telemetry, 0xF2 = state. Returns (telemetry, states); each telemetry item is
    (byte offset, 12 values), each state item (byte offset, index of the next telemetry frame, 12 values)."""
    telemetry, states, i, n = [], [], 0, len(data)
    while True:
        i = data.find(b"\xaa\xaa", i)
        if i < 0 or i + 53 > n:
            return telemetry, states
        frame = data[i:i + 53]
        if frame[2] in (0xF1, 0xF2) and frame[3] == 0x30 and sum(frame[:52]) & 0xFF == frame[52]:
            values = struct.unpack(">12f", frame[4:52])
            if frame[2] == 0xF1:
                telemetry.append((i, values))
            else:
                states.append((i, len(telemetry), values))
            i += 53
        else:
            i += 1


def clock(idx_path: Path):
    """Byte offset -> seconds since the recording began, from the recorder's once-a-second index ("utc-seconds byte-offset"
    per line)."""
    if not idx_path.exists():
        return None
    points = []
    for line in idx_path.read_text().split("\n"):
        parts = line.split()
        if len(parts) == 2:
            points.append((int(parts[1]), float(parts[0])))
    points.sort()
    offsets = [p[0] for p in points]

    def at(offset: int) -> float | None:
        if len(points) < 2:
            return None
        k = min(max(bisect_right(offsets, offset), 1), len(points) - 1)  # outside the index: extend its first or last step
        (o0, t0), (o1, t1) = points[k - 1], points[k]
        t = t0 if o1 == o0 else t0 + (t1 - t0) * (offset - o0) / (o1 - o0)
        return t - points[0][1]  # seconds since the recording began: no wall-clock time leaves the machine

    return at


def stretches(telemetry):
    """(first, last) frame index of every stretch with any motor command other than 0."""
    on = [i for i, (_, v) in enumerate(telemetry) if v[9] or v[10] or v[11]]
    out = []
    for i in on:
        if out and i - out[-1][1] <= GAP:
            out[-1][1] = i
        else:
            out.append([i, i])
    return [tuple(s) for s in out]


def fmt(name: str, value: float) -> str:
    if name in ("roll", "pitch", "yaw"):
        return f"{value:.3f}"
    return str(round(value))


def seconds_text(seconds: float | None) -> str:
    return "" if seconds is None else f"{seconds:.3f}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("raw", type=Path, help="folder with the raw recordings")
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent)
    args = ap.parse_args()
    sources = json.loads((Path(__file__).resolve().parent / "sources.json").read_text(encoding="utf-8"))
    (args.out / "runs").mkdir(parents=True, exist_ok=True)
    (args.out / "states").mkdir(parents=True, exist_ok=True)
    index = []
    for src in sources["recordings"]:
        raw = args.raw / src["file"]
        telemetry, states = decode(raw.read_bytes())
        at = clock(raw.with_suffix(".idx"))
        notes = {int(k): v for k, v in src.get("stretches", {}).items()}
        if states:
            with open(args.out / "states" / f"{src['session']}.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(("rec_s", "frame") + STATE)
                for offset, frame_index, v in states:
                    w.writerow((seconds_text(at(offset) if at else frame_index * TICK), frame_index,
                                *[f"{x:.2f}" if k in ("zero_roll", "zero_pitch", "battery_v") else str(round(x))
                                  for k, x in zip(STATE, v)]))
        for n, (first, last) in enumerate(stretches(telemetry)):
            if n in src.get("skip", []):
                continue
            run_id = f"{src['session']}-{n:02d}"
            a, b = max(0, first - PAD), min(len(telemetry), last + 1 + PAD)
            text = io.StringIO()
            w = csv.writer(text, lineterminator="\n")
            w.writerow(("t",) + TELEMETRY)
            for i in range(a, b):
                v = telemetry[i][1]
                w.writerow((f"{(i - first) * TICK:.3f}",) + tuple(fmt(k, x) for k, x in zip(TELEMETRY, v)))
            # no file name and no time in the gzip header: the same input always gives the same bytes
            with open(args.out / "runs" / f"{run_id}.csv.gz", "wb") as raw_out, \
                    gzip.GzipFile(filename="", mode="wb", fileobj=raw_out, mtime=0) as z:
                z.write(text.getvalue().encode("utf-8"))
            seg = [telemetry[i][1] for i in range(first, last + 1)]
            after = next((v for off, fi, v in states if fi > last), None)
            note = notes.get(n, {})
            index.append({
                "run": run_id, "session": src["session"], "firmware": src["firmware"], "settings": src["settings"],
                "features": note.get("features", src.get("features", "")),
                "start_rec_s": seconds_text(at(telemetry[first][0]) if at else first * TICK),
                "seconds_on": f"{(last - first + 1) * TICK:.2f}",
                "roll_at_start": f"{seg[0][0]:.2f}", "pitch_at_start": f"{seg[0][1]:.2f}",
                "peak_fly": str(int(max(max(abs(v[6]), abs(v[7])) for v in seg))),
                "peak_drive": str(int(max(abs(v[8]) for v in seg))),
                "firmware_reason_after": "" if after is None else str(int(after[2])),
                "started_by": note.get("started_by", src.get("started_by", "")),
                "ended_by": note.get("ended_by", ""),
                "keys": note.get("keys", ""),
                "note": note.get("note", ""),
                "source": "usb", "rate_hz": "200",
            })
    # sessions that import_session.py added stay as they are
    path, own = args.out / "runs" / "index.csv", {src["session"] for src in sources["recordings"]}
    if path.exists():
        with open(path, encoding="utf-8") as f:
            index += [row for row in csv.DictReader(f) if row["session"] not in own]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(index[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(index)
    print(f"{len(index)} stretches listed in {args.out / 'runs'}")


if __name__ == "__main__":
    main()
