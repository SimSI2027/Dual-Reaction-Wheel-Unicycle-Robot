"""Listen-only support for the dual-reaction-wheel unicycle: parsers for what its firmware sends.

Both layouts were derived from the vendor source (docs/devices/unicycle/protocol.md). This
module only reads bytes it is given; it opens no port and builds no command.

USB (USART1, 115200): ANO ground-station frame ``AA AA F1 30``, 12 big-endian floats,
one checksum byte (sum of the 52 bytes before it, low 8 bits).

Bluetooth (USART2, 9600): text ``  A:roll B:pitch C:volts V D:a E:b F:c G..K gains; ``
without the spaces. The robot's firmware prints volts with two decimals and a different
gain list from the vendor source; both are accepted.
"""

from __future__ import annotations

import re
import struct
from collections import deque
from collections.abc import Callable
from dataclasses import asdict, astuple, dataclass, fields

ANO_HEADER = b"\xaa\xaa\xf1\x30"
ANO_FRAME_LENGTH = 53
CUTOFF_VOLTS = 22.2
WARNING_VOLTS = 22.9
STATUS_CHAR = "0000ffe1-0000-1000-8000-00805f9b34fb"  # BLE notifications with the status text
ZEROS = (3.0, 1.0)  # roll and pitch zero read off the robot's screen, 2026-12-12
TILT_CUTOFF = 15.0  # the firmware cuts the motors beyond this angle from either zero
GAIN_PAGES = (  # what key 8 steps through; the robot's program, 2026-12-12
    (700, 3, 33, 5, 25),  # roll P, I, D; turn-rate P, I
    (40, 8, 3, 1550, 3),  # turn-rate D; reaction wheel speed P, I; pitch P, I
    (50, 390, 100, 25, 30),  # pitch D; drive speed P, I; heading P, I
    (300, 100, 0, 0, 0),  # roll and pitch zero, times 100
)
LYING = 45.0  # well past the cut-off: the robot is certainly not balancing

_BLUE_LINE = re.compile(
    rb"A:(-?\d+\.\d)B:(-?\d+\.\d)C:(-?\d+\.\d{1,2})VD:(-?\d+)E:(-?\d+)F:(-?\d+)"
    rb"G(-?\d+)H(-?\d+)I(-?\d+)J(-?\d+)K(-?\d+); "
)
_BLUE_LIMIT = 256  # longer than any line; older bytes without a terminator are dropped


@dataclass(frozen=True)
class AnoFrame:
    roll: float
    pitch: float
    yaw: float
    gyro_roll: float  # raw MPU6050 counts, 16.4 per deg/s
    gyro_pitch: float
    gyro_yaw: float
    encoder_a: float  # reaction wheel A, encoder counts per 5 ms / 20
    encoder_b: float  # reaction wheel B
    encoder_c: float  # drive wheel, counts per 5 ms
    motor_a: float  # PWM, +-3500 of 3599; 0 while stopped
    motor_b: float
    motor_c: float  # PWM, +-6000 of 7199


ANO_FIELDS = tuple(f.name for f in fields(AnoFrame))


class AnoParser:
    """Feed received bytes, get complete frames. Damaged input is counted, not raised."""

    def __init__(self) -> None:
        self._buffer = bytearray()
        self.bad_checksums = 0
        self.skipped_bytes = 0

    def _drop(self, count: int) -> None:
        del self._buffer[:count]
        self.skipped_bytes += count

    def feed(self, data: bytes) -> list[AnoFrame]:
        self._buffer += data
        frames = []
        while True:
            start = self._buffer.find(ANO_HEADER)
            if start < 0:
                # keep a possible partial header at the end
                self._drop(max(0, len(self._buffer) - len(ANO_HEADER) + 1))
                return frames
            self._drop(start)
            if len(self._buffer) < ANO_FRAME_LENGTH:
                return frames
            raw = bytes(self._buffer[:ANO_FRAME_LENGTH])
            if sum(raw[:-1]) & 0xFF != raw[-1]:
                self.bad_checksums += 1
                self._drop(1)
                continue
            frames.append(AnoFrame(*struct.unpack(">12f", raw[4:-1])))
            del self._buffer[:ANO_FRAME_LENGTH]


@dataclass(frozen=True)
class BlueReading:
    roll: float
    pitch: float
    volts: float
    encoder_a: int
    encoder_b: int
    encoder_c: int
    gains: tuple[int, int, int, int, int]

    @property
    def gain_set(self) -> str | None:
        """Which known gain list this is: the robot's own, or one of the source's two."""
        if self.gains in GAIN_PAGES:
            page = GAIN_PAGES.index(self.gains)
            return f"robot page {page + 1}" if page else "robot"
        if self.gains == (700, 33, 25, 30, 0):
            return "angle"
        g, h, i, j, k = self.gains
        if (g, h, i, k) == (8, 3, 5, 40) and 20 <= j <= 90:  # J ramps while turning
            return "velocity-yaw"
        return None


class BlueParser:
    def __init__(self) -> None:
        self._buffer = bytearray()
        self._synced = False
        self.bad_lines = 0  # unreadable text between two good lines

    def feed(self, data: bytes) -> list[BlueReading]:
        self._buffer += data
        readings = []
        end = 0
        for match in _BLUE_LINE.finditer(self._buffer):
            junk = bytes(self._buffer[end : match.start()]).strip()
            if junk and self._synced:  # the first line after connecting is usually cut: no fault
                self.bad_lines += max(1, junk.count(b";"))
            self._synced = True
            v = match.groups()
            readings.append(
                BlueReading(
                    float(v[0]),
                    float(v[1]),
                    float(v[2]),
                    int(v[3]),
                    int(v[4]),
                    int(v[5]),
                    (int(v[6]), int(v[7]), int(v[8]), int(v[9]), int(v[10])),
                )
            )
            end = match.end()
        del self._buffer[:end]
        del self._buffer[:-_BLUE_LIMIT]
        return readings


def angle_change(new: float, old: float) -> float:
    """Signed difference in degrees; the pitch angle wraps at +-180."""
    return (new - old + 180.0) % 360.0 - 180.0


class UniTelemetry:
    """Live view of the Bluetooth status line, fed one notification at a time.

    The line has no start flag, so "balancing off" can only be inferred (``state``); the last
    digit on row 6 of the robot's screen is the flag itself.
    """

    def __init__(self, clock: Callable[[], float], history: int = 600) -> None:
        self.clock = clock
        self.latest: BlueReading | None = None
        self.last_time: float | None = None
        self.count = 0
        self.history: deque[tuple[float, BlueReading]] = deque(maxlen=history)
        self._parser = BlueParser()

    def feed(self, packet: bytes) -> list[dict]:
        """Status lines completed by this notification (a line spans about four of them)."""
        readings = self._parser.feed(bytes(packet))
        for reading in readings:
            self.latest, self.last_time = reading, self.clock()
            self.history.append((self.last_time, reading))
            self.count += 1
        return [asdict(reading) for reading in readings]

    @property
    def bad_lines(self) -> int:
        return self._parser.bad_lines

    def age(self) -> float:
        return float("inf") if self.last_time is None else self.clock() - self.last_time

    def live(self, max_age: float) -> bool:
        return self.age() < max_age

    def rate(self, window: float = 2.0) -> float:
        now = self.clock()
        return sum(1 for t, _ in self.history if now - t <= window) / window

    @property
    def still(self) -> bool:
        """No wheel turns. The drive wheel's raw count may flicker by one."""
        r = self.latest
        return r is not None and r.encoder_a == r.encoder_b == 0 and abs(r.encoder_c) <= 1

    @property
    def tilt(self) -> float | None:
        """The larger of the two angles away from the robot's balance zeros."""
        if self.latest is None:
            return None
        angles = (self.latest.roll, self.latest.pitch)
        return max(abs(angle_change(a, z)) for a, z in zip(angles, ZEROS, strict=True))

    @property
    def lying(self) -> bool:
        return self.tilt is not None and self.tilt >= LYING

    @property
    def state(self) -> str:
        if self.latest is None:
            return "unknown"
        if not self.still:
            return "WHEELS TURNING"
        if self.tilt > TILT_CUTOFF:
            return "off (inferred: wheels still, tilted past the 15 degree cut-off)"
        return "unknown: wheels still, but close to upright"

    def window(self, start: float, end: float) -> dict:
        """Number of lines between two clock times, and the range of each field."""
        names = ("roll", "pitch", "volts", "encoder_a", "encoder_b", "encoder_c")
        rows = [astuple(r)[:6] for t, r in self.history if start <= t <= end]
        summary: dict = {"n": len(rows)}
        for name, column in zip(names, zip(*rows, strict=True), strict=False):
            summary[name] = [min(column), max(column)]
        return summary


def _ranges(names: tuple[str, ...], rows: list[tuple]) -> dict:
    return {
        name: {"first": column[0], "last": column[-1], "min": min(column), "max": max(column)}
        for name, column in zip(names, zip(*rows, strict=True), strict=True)
    }


def summarize(link: str, data: bytes, duration: float | None, chunks: list | None = None) -> dict:
    """What arrived in a capture. ``chunks`` is the capture's [elapsed, length] list."""
    if link not in ("usb", "bt"):
        raise ValueError("link must be usb or bt")
    result: dict = {"link": link, "bytes": len(data)}
    if link == "usb":
        parser = AnoParser()
        rows = [astuple(frame) for frame in parser.feed(data)]
        names = ANO_FIELDS
        result["bad_checksums"] = parser.bad_checksums
        result["skipped_bytes"] = parser.skipped_bytes
    else:
        readings = BlueParser().feed(data)
        names = ("roll", "pitch", "volts", "encoder_a", "encoder_b", "encoder_c")
        rows = [astuple(r)[:6] for r in readings]
        result["gain_sets"] = sorted({r.gain_set or f"unknown {r.gains}" for r in readings})
    result["frames"] = len(rows)
    result["rate_hz"] = round(len(rows) / duration, 1) if duration else None
    if chunks:
        times = [0.0] + [at for at, _ in chunks] + ([duration] if duration else [])
        result["longest_gap_s"] = round(
            max(b - a for a, b in zip(times, times[1:], strict=False)), 3
        )
    result["fields"] = _ranges(names, rows) if rows else {}
    return result
