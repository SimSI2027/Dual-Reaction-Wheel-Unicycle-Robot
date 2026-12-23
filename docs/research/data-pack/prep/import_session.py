# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Takes one exported session (protocol/recording-format.md, version 1) into the data pack.

    python import_session.py <session folder> [--check] [--replace] [--out <data-pack folder>]

<session folder> is what the app or the toolkit exported: runs/<session>-<nn>.csv.gz, runs/index.csv, perhaps usb.jsonl.gz and recording.jsonl.gz,
states/, states2/ and law/ (what the open firmware's control law told, from 2.1.1). Everything is checked first; if anything is wrong, every fault is named and nothing is written. --check stops after that.

- A local recording (it holds the start time) and a simulated robot's are refused. So is anything that looks like an address, a device, a
  serial port, a path, a clock time or an e-mail address, anywhere in the folder: the export promises it is gone, this looks again.
- With usb.jsonl.gz the runs are made anew from its control steps and compared with the CSV files, value by value. A step in which the firmware
  sent its state or an event instead of telemetry keeps the row before it, so that a row stays 5 ms.
- The CSV files are written again, not copied: their gzip header carries no name and no time. The .jsonl files do not go into the pack.

Nothing here talks to a robot. Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import math
import re
import sys
import zlib
from pathlib import Path

from extract import GAP, PAD, STATE, TELEMETRY, TICK, fmt

PACK = Path(__file__).resolve().parent.parent
FORMAT = 1
ROBOT = "dual-reaction-wheel-unicycle"
COLUMNS = ("t", *TELEMETRY)
BLUETOOTH = ("t", "roll", "pitch", "fly_a", "fly_b", "drive")  # the columns a status line carries
FAST = ("t", "roll", "pitch", "yaw", "fly_a", "fly_b", "drive", "pwm_a", "pwm_b", "pwm_c")  # and those of the open firmware's fast data (firmware-spec PR-19): all but the gyro's
FAST_RATES = {"50": 0.02, "25": 0.04}  # rows a second, and the seconds between two
INDEX = ("run", "session", "firmware", "settings", "features", "start_rec_s", "seconds_on", "roll_at_start", "pitch_at_start", "peak_fly",
         "peak_drive", "firmware_reason_after", "started_by", "ended_by", "keys", "note", "source", "rate_hz")
STATE2 = ("version", "mode", "reason", "flags", "zero_roll", "zero_pitch", "est_roll", "est_pitch", "features", "tick_us_max", "tick_us_last",
          "battery_v", "ticks", "imu_late", "frames_ok", "link_errors", "watchdog_resets")
LAW = ("run", "t", "phase", "asked", "phase_s", "sweeps", "to_go", "plan_common", "plan_speed", "grip", "creep", "stop_cost", "gentle", "strength", "steering", "tyre")
TABLES = ("states", "states2", "law")  # tables of numbers that go with a session; law: what open firmware 2.1.1 tells of its control law
MOST = dict(roll=180, pitch=180, yaw=36000, gyro_roll=32768, gyro_pitch=32768, gyro_yaw=32768, fly_a=200, fly_b=200, drive=400, pwm_a=3599, pwm_b=3599, pwm_c=7199)
SESSION = re.compile(r"\d{4}-\d\d-\d\d-[a-z][a-z0-9-]{0,15}")
FIRMWARE = re.compile(r"stock|unknown|(rework|open) \d+\.\d+\.\d+")
LARGEST = 400_000_000  # bytes of one unpacked file: an hour at 200 Hz is about 100 MB
PRIVATE = {
    "a device address": r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b",
    "a device id": r"\b[0-9A-Fa-f]{8}-(?:[0-9A-Fa-f]{4}-){3}[0-9A-Fa-f]{12}\b",
    "a serial port": r"\bCOM\d+\b|/dev/\w+",
    "a path": r"\b[A-Za-z]:[\\/]+[A-Za-z]|\\\\\w|/(?:Users|home)/\w|%[A-Z]+%",
    "an e-mail address": r"[\w.+-]+@[\w-]+\.\w+",
    "a clock time": r"\b\d{1,2}[:]\d\d[:]\d\d\b|\d{4}-\d\d-\d\dT\d\d",
    "an IP address": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    "a device name": r"\bJDY\b|\bHC-0\d\b",
}


class Refused(Exception):
    """The export cannot be used; the text says why."""


def unpacked(path: Path) -> str:
    try:
        with gzip.open(path, "rb") as f:
            data = f.read(LARGEST + 1)
    except (OSError, EOFError, zlib.error) as error:
        raise Refused(f"{path.name}: not a whole gzip file ({error})") from None
    if len(data) > LARGEST:
        raise Refused(f"{path.name}: larger than {LARGEST // 1_000_000} MB unpacked")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise Refused(f"{path.name}: not UTF-8 text") from None


def private(name: str, text: str) -> list[str]:
    """What must not be in an export. The match itself is not printed."""
    return [f"{name}: {what}, line {text.count(chr(10), 0, m.start()) + 1}" for what, rx in PRIVATE.items() if (m := re.search(rx, text))]


def recording(text: str, name: str = "recording") -> list[dict]:
    """The lines of a recording. Unknown kinds and fields stay; a last line that is cut short is dropped; a first line that is none is refused."""
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    out = []
    for n, line in enumerate(lines):
        try:
            item = json.loads(line)
            if not isinstance(item, dict):
                raise ValueError
        except ValueError:
            if n == len(lines) - 1 and n:
                break
            raise Refused(f"{name}: line {n + 1} is not a JSON object") from None
        out.append(item)
    first = out[0] if out else {}
    if first.get("k") != "recording" or not isinstance(first.get("format"), int):
        raise Refused(f"{name}: the first line is not that of a recording")
    if first["format"] > FORMAT:
        raise Refused(f"{name}: format {first['format']}, this program knows {FORMAT}")
    return out


def steps(lines: list[dict], name: str) -> list[tuple[float, ...]]:
    """One row of telemetry per control step. A state or an event takes the place of one step's telemetry: the row before it stands in."""
    out: list[tuple[float, ...]] = []
    for n, item in enumerate(lines):
        if item.get("k") == "f1":
            v = item.get("v")
            if not isinstance(v, list) or len(v) != 12 or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in v):
                raise Refused(f"{name}: line {n + 1}: f1 without twelve numbers")
            out.append(tuple(v))
        elif item.get("k") in ("f2", "f3") and out:
            out.append(out[-1])
    return out


def stretches(rows: list[tuple[float, ...]]) -> list[tuple[int, int]]:
    out: list[list[int]] = []
    for i, v in enumerate(rows):
        if any(v[9:12]):
            if out and i - out[-1][1] <= GAP:
                out[-1][1] = i
            else:
                out.append([i, i])
    return [(a, b) for a, b in out]


def cut(rows: list[tuple[float, ...]], first: int, last: int) -> list[list[str]]:
    """The rows of one run as the pack writes them, 2 s before and after included."""
    return [[f"{(i - first) * TICK:.3f}", *(fmt(k, x) for k, x in zip(TELEMETRY, rows[i]))] for i in range(max(0, first - PAD), min(len(rows), last + 1 + PAD))]


def same(made: list[list[str]], given: list[list[str]]) -> bool:
    """Are these the same steps? The export may leave out, or repeat, the steps that carried no telemetry. Times do not matter here."""
    def plain(rows):
        values = [tuple(float(x) for x in r[1:]) for r in rows]
        return [v for n, v in enumerate(values) if n == 0 or v != values[n - 1]]
    a, b = plain(made), plain(given)
    if len(a) != len(b):  # the 2 s around a run may begin or end a few steps apart
        on = lambda rows: [v for v in rows if any(v[9:12])]
        a, b = on(a), on(b)
    return len(a) == len(b) and all(abs(x - y) <= 0.00051 for v, w in zip(a, b) for x, y in zip(v, w))


def check_rows(name: str, rows: list[list[str]], source: str, period: float = TICK) -> list[str]:
    """Faults of one run's CSV file. period: the seconds between two rows of a run from USB (always a control step) or from fast data."""
    if not rows or tuple(rows[0]) != COLUMNS:
        return [f"{name}: the header is not that of the data pack"]
    need = COLUMNS if source == "usb" else FAST if source == "fast" else BLUETOOTH
    exact = source in ("usb", "fast")
    before, faults, on = None, [], 0
    for n, row in enumerate(rows[1:], 2):
        if len(row) != len(COLUMNS):
            return [f"{name}: line {n} has {len(row)} columns"]
        try:
            v = {k: float(x) if x else None for k, x in zip(COLUMNS, row)}
        except ValueError:
            return [f"{name}: line {n} holds something that is not a number"]
        empty = [k for k in need if v[k] is None]
        if empty:
            return [f"{name}: line {n}: {', '.join(empty)} missing"]
        wild = [k for k, x in v.items() if x is not None and not abs(x) <= MOST.get(k, 1e6)]
        if wild:
            return [f"{name}: line {n}: {', '.join(wild)} out of range"]
        if before is not None:
            steps = (v["t"] - before) / period
            # USB: every control step. Fast data: the robot's own count of steps, so a lost frame leaves a gap of whole rows (at most the
            # half second that still is one run). Status lines: two threads write, the format allows 0.1 s.
            wrong = abs(steps - 1) > 1e-6 / period if source == "usb" else v["t"] < before - 0.1
            if source == "fast":
                wrong = steps < 0.5 or abs(steps - round(steps)) > 0.002 / period or steps * period > 0.5 + 1e-6
            if wrong:
                return [f"{name}: line {n}: time goes from {before} to {v['t']}"]
        before = v["t"]
        if exact and any(v[k] for k in TELEMETRY[9:]):
            if not on and abs(v["t"]) > 1e-6:
                faults.append(f"{name}: the first motor command is at {v['t']} s, not at 0")
            on += 1
    if exact and not on:
        faults.append(f"{name}: no motor command in it")
    return faults


def measured(rows: list[list[str]], period: float = TICK) -> dict[str, str]:
    """What the index says about a run, from its rows (header left out). Of fast data: its time by the first and the last row, which a lost frame does not shorten."""
    seg = [[float(x or 0) for x in r] for r in rows]
    on = [i for i, v in enumerate(seg) if any(v[10:13])]
    seg = seg[on[0]:on[-1] + 1]
    seconds = len(seg) * TICK if period == TICK else seg[-1][0] - seg[0][0] + period
    return {"seconds_on": f"{seconds:.2f}", "roll_at_start": f"{seg[0][1]:.2f}", "pitch_at_start": f"{seg[0][2]:.2f}",
            "peak_fly": str(int(max(max(abs(v[7]), abs(v[8])) for v in seg))), "peak_drive": str(int(max(abs(v[9]) for v in seg)))}


def states(folder: Path, kind: str, session: str, fields: tuple[str, ...]) -> tuple[str | None, list[str]]:
    """One table of numbers that belongs to a session (states/, states2/, law/): its text for the pack, or None if the export has none."""
    path, name = folder / kind / f"{session}.csv", f"{kind}/{session}.csv"
    if not path.exists():
        return None, []
    text = path.read_text(encoding="utf-8")
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or tuple(rows[0]) != ("rec_s", "frame", *fields):
        return None, [f"{name}: the header is not the one of the format"]
    try:
        if any(len([float(x) for x in r]) != len(rows[0]) for r in rows[1:]):
            raise ValueError
    except ValueError:
        return None, [f"{name}: a line is not whole"]
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue(), []


def read_export(folder: Path, allow_demo: bool = False) -> dict:
    """Checks the whole export and returns what goes into the pack. Raises Refused with every fault found."""
    session, faults, said = folder.name, [], []
    if not SESSION.fullmatch(session):
        raise Refused(f"the folder must be named like the session, 2026-12-16-a, not {session!r}")
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        name = path.relative_to(folder).as_posix()
        if not re.fullmatch(r"(recording|usb)\.jsonl\.gz|README\.txt|runs/(index\.csv|[\w-]+\.csv\.gz)|(states2?|law)/[\w-]+\.csv", name):
            faults.append("a file that does not belong to an export" + ("" if private("", name) else f": {name}"))
            continue
        faults += private(name, unpacked(path) if path.suffix == ".gz" else path.read_text(encoding="utf-8", errors="replace"))
    recorded: dict[str, list[dict]] = {}
    for source, name in (("app", "recording.jsonl.gz"), ("usb", "usb.jsonl.gz")):
        if not (folder / name).exists():
            continue
        recorded[source] = lines = recording(unpacked(folder / name), name)
        head = lines[0]
        if "start_utc" in head:
            faults.append(f"{name}: a local recording (it holds the start time), not an export")
        if head.get("robot") != ROBOT:
            faults.append(f"{name}: not of the Dual-Reaction-Wheel Unicycle Robot")
        if head.get("demo") is not False and not allow_demo:
            faults.append(f"{name}: of a simulated robot")
    if not recorded:
        faults.append("neither recording.jsonl.gz nor usb.jsonl.gz: nothing says which robot this was, or that it was a real one")
    index_path = folder / "runs" / "index.csv"
    if not index_path.exists():
        raise Refused("\n".join([*faults, "runs/index.csv is missing"]))
    index = list(csv.reader(io.StringIO(index_path.read_text(encoding="utf-8"))))
    if not index or tuple(index[0]) != INDEX or any(len(r) != len(INDEX) for r in index):
        raise Refused("\n".join([*faults, "runs/index.csv: not the columns of the format"]))
    entries = [dict(zip(INDEX, r)) for r in index[1:]]
    names = [e["run"] for e in entries]
    there = {p.name.removesuffix(".csv.gz") for p in (folder / "runs").glob("*.csv.gz")}
    if not entries:
        faults.append("runs/index.csv: no run in it")
    if len(set(names)) != len(names) or set(names) != there:
        faults.append("runs/: the files and the lines of index.csv are not the same runs")
    made = []
    if "usb" in recorded:
        rows = steps(recorded["usb"], "usb.jsonl.gz")
        made = [cut(rows, a, b) for a, b in stretches(rows)]
        instead = sum(x.get("k") in ("f2", "f3") for x in recorded["usb"])
        said.append(f"usb.jsonl.gz: {len(rows)} control steps, {instead} of them carried a state or an event instead of telemetry")
    runs, n_usb = {}, 0
    for e in entries:
        run = e["run"]
        if e["session"] != session or not re.fullmatch(re.escape(session) + r"-\d\d+", run):
            faults.append(f"runs/index.csv: {run[:40]!r} is no run of session {session}")
            continue
        if e["source"] not in ("usb", "bluetooth", "fast") or not FIRMWARE.fullmatch(e["firmware"]):
            faults.append(f"{run}: source {e['source'][:20]!r}, firmware {e['firmware'][:20]!r}")
            continue
        if e["source"] == "fast" and e["rate_hz"] not in FAST_RATES:
            faults.append(f"{run}: {e['rate_hz'][:10]} rows a second of fast data")
            continue
        if run not in there:
            continue
        rows = list(csv.reader(io.StringIO(unpacked(folder / "runs" / f"{run}.csv.gz"))))
        wrong = check_rows(run, rows, e["source"], FAST_RATES.get(e["rate_hz"], TICK) if e["source"] == "fast" else TICK)
        faults += wrong
        if wrong:
            continue
        rows = rows[1:]
        if e["source"] == "fast":
            now = measured(rows, FAST_RATES[e["rate_hz"]])
            for k, x in now.items():
                try:
                    far = abs(float(e[k]) - float(x)) > (0.02 * float(x) + 0.05 if k == "seconds_on" else 1.0 if k.startswith("peak") else 0.011)
                except ValueError:
                    far = True
                if far:
                    faults.append(f"{run}: index.csv says {k} {e[k][:12]!r}, the rows say {x}")
        if e["source"] == "usb":
            if e["rate_hz"] not in ("200", "200.0"):
                faults.append(f"{run}: {e['rate_hz'][:10]} rows a second from USB")
            if "usb" in recorded:
                if n_usb >= len(made) or not same(made[n_usb], rows):
                    faults.append(f"{run}: not what usb.jsonl.gz says")
                    n_usb += 1
                    continue
                rows = made[n_usb]
            n_usb += 1
            now = measured(rows)
            for k, x in now.items():
                try:
                    far = abs(float(e[k]) - float(x)) > (0.02 * float(x) + 0.05 if k == "seconds_on" else 0.011)
                except ValueError:
                    far = True
                if far:
                    faults.append(f"{run}: index.csv says {k} {e[k][:12]!r}, the rows say {x}")
            e = {**e, **now, "rate_hz": "200"}
        runs[run] = (e, rows)
    if made and n_usb != len(made):
        faults.append(f"usb.jsonl.gz holds {len(made)} runs, index.csv {n_usb} from USB")
    old, f1 = states(folder, "states", session, STATE)
    new, f2 = states(folder, "states2", session, STATE2)
    law, f3 = states(folder, "law", session, LAW)
    if law is not None and not f3:
        n_runs = len(runs)
        if any(not -1 <= float(r.split(",")[2]) < max(n_runs, 1) for r in law.splitlines()[1:]):
            f3 = [f"law/{session}.csv: a line names a run the export does not have"]
    faults += f1 + f2 + f3
    if faults:
        raise Refused("\n".join(faults))
    return {"session": session, "runs": runs, "states": old, "states2": new, "law": law, "said": said}


def packed(rows: list[list[str]]) -> bytes:
    text, out = io.StringIO(), io.BytesIO()
    w = csv.writer(text, lineterminator="\n")
    w.writerow(COLUMNS)
    w.writerows(rows)
    with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as z:
        z.write(text.getvalue().encode("utf-8"))
    return out.getvalue()


def write(export: dict, pack: Path, replace: bool = False) -> list[str]:
    """Puts a checked export into the pack. The same export twice changes nothing; another one of the same name needs replace."""
    session, path = export["session"], pack / "runs" / "index.csv"
    with open(path, encoding="utf-8") as f:
        index = list(csv.DictReader(f))
    if tuple(index[0]) != INDEX:
        raise Refused("the data pack's own index.csv has other columns")
    old, new = [r for r in index if r["session"] == session], [e for e, _ in export["runs"].values()]
    files = {f"runs/{run}.csv.gz": packed(rows) for run, (_, rows) in export["runs"].items()}
    files |= {f"{kind}/{session}.csv": export[kind].encode() for kind in TABLES if export.get(kind)}
    if old:
        unchanged = old == new and all((pack / k).exists() and unpacked_same(pack / k, data) for k, data in files.items())
        if unchanged:
            return ["already in the pack, nothing changed"]
        if not replace:
            raise Refused(f"{session} is in the pack with other contents (--replace overwrites it)")
        for r in old:
            (pack / "runs" / f"{r['run']}.csv.gz").unlink(missing_ok=True)
        for kind in TABLES:
            (pack / kind / f"{session}.csv").unlink(missing_ok=True)
    for name, data in files.items():
        (pack / name).parent.mkdir(parents=True, exist_ok=True)
        (pack / name).write_bytes(data)
    rest = [r for r in index if r["session"] != session]
    text = io.StringIO()
    w = csv.DictWriter(text, INDEX, lineterminator="\n")
    w.writeheader()
    w.writerows([*rest, *new])  # last: a run is in the index only once its file is there
    path.write_text(text.getvalue(), encoding="utf-8", newline="\n")
    fast = sum(e["source"] == "fast" for e in new)
    return [f"{len(new)} runs of {session} added, {sum(e['source'] == 'usb' for e in new)} of them at 200 Hz" + (f", {fast} from fast data over Bluetooth" if fast else "")]


def unpacked_same(path: Path, data: bytes) -> bool:
    now = path.read_bytes()
    return now == data or (path.suffix == ".gz" and gzip.decompress(now) == gzip.decompress(data))  # zlib versions pack differently


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("export", type=Path, help="the folder of one exported session")
    ap.add_argument("--check", action="store_true", help="look only, write nothing")
    ap.add_argument("--replace", action="store_true", help="overwrite a session of the same name")
    ap.add_argument("--out", type=Path, default=PACK, help="the data pack (default: this one)")
    ap.add_argument("--allow-demo", action="store_true", help="take a simulated robot's recording; never into this pack")
    args = ap.parse_args()
    if args.allow_demo and args.out.resolve() == PACK:
        print("refused: the data pack holds recordings of the real robot only")
        return 1
    try:
        export = read_export(args.export.resolve(), args.allow_demo)
        print("\n".join([*export["said"], f"{len(export['runs'])} runs, nothing wrong found"]))
        if not args.check:
            print("\n".join(write(export, args.out, args.replace)))
    except Refused as error:
        print("refused, nothing written:\n  " + str(error).replace("\n", "\n  "))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
