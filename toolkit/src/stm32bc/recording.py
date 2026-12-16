"""Recordings in the project's format (protocol/recording-format.md): reading any of them, and
writing the unicycle's 200 Hz USB stream. Listen only: the port comes from ``ListenOnlyPort``,
and nothing here builds or sends a command."""

from __future__ import annotations

import contextlib
import gzip
import json
import os
import shutil
import struct
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path

from . import __version__
from .ports import list_com_ports
from .safety import ListenOnlyPort

FORMAT = 1
USB_BAUD = 115200
UNICYCLE = "dual-reaction-wheel-unicycle"
FOLDER = Path(os.environ.get("LOCALAPPDATA", ".local")) / "BalanceControl" / "recordings"

# F2 as firmware 1.x sends it: twelve floats, like F1 (docs/research/data-pack/prep/extract.py).
STATE_1 = (
    "version", "mode", "reason", "flags", "zero_roll", "zero_pitch", "features", "deadzone",
    "tick_us_max", "battery_v", "ticks", "imu_missing",
)  # fmt: skip
_REAL_1 = {"zero_roll", "zero_pitch", "battery_v"}
# F2 as firmware 2.x sends it (docs/firmware-spec/02-protocol.md): name and divisor, in order.
_LAYOUT_2 = struct.Struct(">HBBHhhhhHHHHIHHHH")
STATE_2 = (
    ("version", 0), ("mode", 0), ("reason", 0), ("flags", 0), ("zero_roll", 100),
    ("zero_pitch", 100), ("est_roll", 100), ("est_pitch", 100), ("features", 0),
    ("tick_us_max", 0), ("tick_us_last", 0), ("battery_v", 1000), ("ticks", 0), ("imu_late", 0),
    ("frames_ok", 0), ("link_errors", 0), ("watchdog_resets", 0),
)  # fmt: skip
_EVENT = struct.Struct(">BIhhh")
_LENGTHS = {(0xF1, 0x30): "f1", (0xF2, 0x30): "f2", (0xF2, 0x22): "f2", (0xF3, 0x0B): "f3"}


class RecordingError(ValueError):
    """Not a recording, or one that this version cannot read."""


def _tidy(value: float) -> float | int:
    """The shortest number that is the same 32-bit float: 2.9, not 2.9000000953674316."""
    short = float(f"{value:.7g}")
    return int(short) if short.is_integer() and abs(short) < 1e9 else short


class UsbParser:
    """Bytes of the USB stream in, lines of a recording out (without their time)."""

    def __init__(self) -> None:
        self._buffer = bytearray()
        self.frames = 0
        self.bad_checksums = 0
        self.skipped_bytes = 0

    def _drop(self, count: int) -> None:
        del self._buffer[:count]
        self.skipped_bytes += count

    def feed(self, data: bytes) -> list[dict]:
        self._buffer += data
        lines = []
        while True:
            start = self._buffer.find(b"\xaa\xaa")
            if start < 0:
                self._drop(max(0, len(self._buffer) - 1))  # may be half a header
                return lines
            self._drop(start)
            if len(self._buffer) < 4:
                return lines
            kind = _LENGTHS.get((self._buffer[2], self._buffer[3]))
            if kind is None:
                self._drop(1)
                continue
            length = self._buffer[3] + 5
            if len(self._buffer) < length:
                return lines
            raw = bytes(self._buffer[:length])
            if sum(raw[:-1]) & 0xFF != raw[-1]:
                self.bad_checksums += 1
                self._drop(1)
                continue
            line = decode(kind, raw[4:-1])
            if line is None:  # a float that is no number: JSON has no word for it
                self.bad_checksums += 1
            else:
                self.frames += kind == "f1"
                lines.append(line)
            del self._buffer[:length]


def decode(kind: str, payload: bytes) -> dict | None:
    if kind == "f3":
        event, tick, *args = _EVENT.unpack(payload)
        return {"k": "f3", "event": event, "tick": tick, "args": args}
    if kind == "f2" and len(payload) == _LAYOUT_2.size:
        values = zip(STATE_2, _LAYOUT_2.unpack(payload), strict=True)
        return {"k": "f2", "layout": 2} | {
            name: value / divisor if divisor else value for (name, divisor), value in values
        }
    values = struct.unpack(">12f", payload)
    if not all(abs(v) < 1e30 for v in values):  # also false for NaN
        return None
    if kind == "f1":
        return {"k": "f1", "v": [_tidy(v) for v in values]}
    return {"k": "f2", "layout": 1} | {
        name: _tidy(v) if name in _REAL_1 else round(v)
        for name, v in zip(STATE_1, values, strict=True)
    }


class RecordingWriter:
    """One recording: plain while it is written, packed when it is closed."""

    def __init__(self, folder: Path, source: str, robot: str, clock: Callable[[], float]) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        now = datetime.now(UTC)
        stamp = now.astimezone().strftime("%Y%m%d-%H%M%S")
        self.path = folder / f"{stamp}-{source}.jsonl"
        self._file = self.path.open("x", encoding="utf-8", newline="\n")
        self._clock, self._start = clock, clock()
        self._flushed = 0.0
        self.lines = 0
        began = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        self._put(
            {"k": "recording", "t": 0, "format": FORMAT, "source": source, "program": __version__,
             "robot": robot, "demo": False, "start_utc": began}
        )  # fmt: skip

    def _put(self, line: dict) -> None:
        self._file.write(json.dumps(line, separators=(",", ":"), allow_nan=False) + "\n")
        self.lines += 1

    @property
    def elapsed(self) -> float:
        return self._clock() - self._start

    def write(self, line: dict) -> None:
        t = round(self.elapsed, 4)
        self._put({"k": line["k"], "t": t} | line)
        if t - self._flushed >= 1.0:
            self._file.flush()
            self._flushed = t

    def close(self, why: str) -> Path:
        if not self._file.closed:
            self.write({"k": "end", "why": why, "lines": self.lines + 1})
            self._file.close()
            self.path = pack(self.path)
        return self.path


def pack(path: Path) -> Path:
    """``x.jsonl`` becomes ``x.jsonl.gz``, with the time of the last line as its time."""
    packed, part = path.with_name(path.name + ".gz"), path.with_name(path.name + ".part")
    stat = path.stat()
    with path.open("rb") as source, gzip.open(part, "wb") as target:
        shutil.copyfileobj(source, target)
    os.utime(part, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    part.rename(packed)  # on Windows this never replaces another file
    path.unlink()
    return packed


def pack_leftovers(folder: Path, older_than: float = 60.0) -> list[Path]:
    """What a killed ``uni record`` left. One that is still being written is younger."""
    done = []
    for path in sorted(folder.glob("*-usb.jsonl")):
        with contextlib.suppress(OSError):
            if time.time() - path.stat().st_mtime > older_than:
                done.append(pack(path))
    return done


def require_usb_port(port: str, ports: list[dict] | None = None) -> None:
    """Opening a Bluetooth port would connect to the robot and take the link from the app."""
    known = {p["device"].upper(): p["kind"] for p in (list_com_ports() if ports is None else ports)}
    kind = known.get(port.upper(), "missing")
    if kind not in ("ch340", "usb"):
        raise ValueError(f"{port} is {kind}, not a USB serial port")


def record_usb(
    port: str,
    folder: Path = FOLDER,
    seconds: float | None = None,
    on_progress: Callable[[float, int, dict | None], None] = lambda *_: None,
    clock: Callable[[], float] = time.monotonic,
    serial_factory: Callable | None = None,
) -> dict:
    """Records until Ctrl+C, the end of ``seconds`` or the port's. Never sends anything."""
    parser = UsbParser()
    state = None
    why = "closed"
    with ListenOnlyPort(port, USB_BAUD, serial_factory=serial_factory) as serial_port:
        writer = RecordingWriter(folder, "usb", UNICYCLE, clock)
        shown = 0.0
        try:
            while seconds is None or writer.elapsed < seconds:
                for line in parser.feed(serial_port.read()):
                    writer.write(line)
                    state = line if line["k"] == "f2" else state
                if writer.elapsed - shown >= 0.5:
                    shown = writer.elapsed
                    on_progress(shown, parser.frames, state)
        except KeyboardInterrupt:
            pass
        except OSError:  # serial.SerialException too: unplugged, or the robot was switched off
            why = "lost"
        finally:
            length = writer.elapsed
            path = writer.close(why)
    return {
        "path": path,
        "seconds": round(length, 1),
        "frames": parser.frames,
        "bad_checksums": parser.bad_checksums,
        "why": why,
    }


def _open(path: Path):
    with path.open("rb") as f:
        packed = f.read(2) == b"\x1f\x8b"
    return gzip.open(path, "rt", encoding="utf-8") if packed else path.open(encoding="utf-8")


def read_recording(path: Path) -> Iterator[dict]:
    """The lines, the header first. Unknown kinds come through; a last line cut short does not."""
    with _open(path) as f:
        try:
            header = json.loads(f.readline())
            known = header["k"] == "recording" and 1 <= header["format"] <= FORMAT
        except (ValueError, KeyError, TypeError) as error:
            raise RecordingError("not a recording") from error
        if not known:
            raise RecordingError("not a recording, or a newer format than this version reads")
        yield header
        with contextlib.suppress(EOFError):  # a packed file that was cut
            for text in f:
                try:
                    line = json.loads(text)
                except ValueError:
                    continue
                if isinstance(line, dict) and isinstance(line.get("k"), str) and "t" in line:
                    yield line
