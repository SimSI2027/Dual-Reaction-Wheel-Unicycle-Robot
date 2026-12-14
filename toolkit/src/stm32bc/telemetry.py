"""Live decoding of the bike's BLE telemetry (notifications on FFF1). Receive only.

Packet shapes
(docs/devices/bike/protocol.md): fast ``dx\\x00`` + roll*100 (5) + gyro (5) + wheel (4),
25 per second; slow 3-letter tag + 5 characters, one burst of seven every 0.84 s.
"""

from __future__ import annotations

import asyncio
import re
import time
from collections import deque
from collections.abc import Callable
from statistics import fmean

from .safety import ListenOnlyPort

SERVICE = "0000fff0-0000-1000-8000-00805f9b34fb"
TELEMETRY_CHAR = "0000fff1-0000-1000-8000-00805f9b34fb"

_FAST = re.compile(rb"dx\x00([-0-9]{5})([-0-9]{5})([-0-9]{4})")
_SLOW = re.compile(rb"(bpx|bix|bdx|spx|six|sdx|bat)([-.0-9]{5})")
TUNING_TAGS = ("bpx", "bix", "bdx", "spx", "six", "sdx")
TAG_NAMES = {
    "bpx": "balance P",
    "bix": "balance I",
    "bdx": "balance D",
    "spx": "speed P",
    "six": "speed I",
    "sdx": "speed D",
    "bat": "battery",
}

# Roll bands from the Phase 1 captures (degrees). Upright gate: the interquartile range of
# the held-upright capture (79.7-97.4) rounded outward; the OLED shows Cen_SET 88.0.
UPRIGHT_BAND = (78.0, 98.0)
# Full range seen while held upright and tilting (52.6-129.8). Outside it = lying down.
HELD_RANGE = (50.0, 130.0)


def decode(packet: bytes) -> dict | None:
    """Decode one notification, or return None for anything unexpected."""
    match = _FAST.fullmatch(packet)
    if match:
        try:
            roll, gyro, wheel = (int(group) for group in match.groups())
        except ValueError:
            return None
        return {"kind": "fast", "roll": roll / 100, "gyro": gyro, "wheel": wheel}
    match = _SLOW.fullmatch(packet)
    if match:
        raw = match.group(2).decode()
        try:
            value = float(raw)
        except ValueError:
            value = None
        return {"kind": "slow", "tag": match.group(1).decode(), "raw": raw, "value": value}
    return None


def posture(roll: float | None) -> str:
    if roll is None:
        return "unknown"
    if UPRIGHT_BAND[0] <= roll <= UPRIGHT_BAND[1]:
        return "upright"
    if HELD_RANGE[0] <= roll <= HELD_RANGE[1]:
        return "tilted"
    return "side"


class Telemetry:
    """Latest values plus a short history, fed one notification at a time."""

    def __init__(self, clock: Callable[[], float], history_s: float = 30.0) -> None:
        self.clock = clock
        self.last_fast: float | None = None
        self.roll: float | None = None
        self.gyro: int | None = None
        self.wheel: int | None = None
        self.tags: dict[str, str] = {}
        self.fast_count = 0
        self.slow_count = 0
        self.unknown: list[tuple[float, str]] = []
        self.history: deque[tuple[float, float, int, int]] = deque(maxlen=int(history_s * 30))

    def feed(self, packet: bytes) -> dict | None:
        now = self.clock()
        decoded = decode(bytes(packet))
        if decoded is None:
            self.unknown.append((now, bytes(packet).hex(" ")))
        elif decoded["kind"] == "fast":
            self.fast_count += 1
            self.last_fast = now
            self.roll, self.gyro, self.wheel = decoded["roll"], decoded["gyro"], decoded["wheel"]
            self.history.append((now, self.roll, self.gyro, self.wheel))
        else:
            self.slow_count += 1
            self.tags[decoded["tag"]] = decoded["raw"]
        return decoded

    def age(self) -> float:
        return float("inf") if self.last_fast is None else self.clock() - self.last_fast

    def live(self, max_age: float) -> bool:
        return self.age() < max_age

    def tuning(self) -> dict[str, str] | None:
        """The six PID values as sent (exact text), or None until all have arrived."""
        if not all(tag in self.tags for tag in TUNING_TAGS):
            return None
        return {tag: self.tags[tag] for tag in TUNING_TAGS}

    @property
    def battery(self) -> float | None:
        try:
            return float(self.tags["bat"])
        except (KeyError, ValueError):
            return None

    def rate(self, window: float = 2.0) -> float:
        now = self.clock()
        return sum(1 for t, *_ in self.history if now - t <= window) / window

    def snapshot(self) -> dict:
        return {
            "posture": posture(self.roll),
            "roll": self.roll,
            "gyro": self.gyro,
            "wheel": self.wheel,
            "age_s": round(self.age(), 3),
            "rate_hz": round(self.rate(), 1),
            "tags": dict(self.tags),
            "unknown": len(self.unknown),
        }

    def window(self, start: float, end: float) -> dict:
        """Min, max and mean of each fast field between two clock times."""
        rows = [row for row in self.history if start <= row[0] <= end]
        summary: dict = {"n": len(rows)}
        for index, name in ((1, "roll"), (2, "gyro"), (3, "wheel")):
            values = [row[index] for row in rows]
            summary[name] = [min(values), max(values), round(fmean(values), 2)] if values else None
        return summary


def watch_port(
    port: str,
    seconds: float | None,
    on_update: Callable[..., None],
    log: Callable[[dict], None] | None = None,
    decoder: Callable[[Callable[[], float]], object] = Telemetry,
    baud: int = 9600,
    opener: Callable = ListenOnlyPort,
):
    """``watch`` for a paired module's COM port, through a port object that cannot write."""
    t0 = time.monotonic()
    telemetry = decoder(time.monotonic)
    log = log or (lambda event: None)
    with opener(port, baud) as handle:
        log({"t": 0.0, "event": "connected", "link": "spp"})
        while seconds is None or time.monotonic() - t0 < seconds:
            packet = handle.read()
            if packet:
                event = {"t": round(time.monotonic() - t0, 3), "dir": "rx", "hex": packet.hex(" ")}
                log({**event, "decoded": telemetry.feed(packet)})
            on_update(telemetry, {"link": "spp"})
    return telemetry


async def watch(
    address: str,
    seconds: float | None,
    on_update: Callable[..., None],
    log: Callable[[dict], None] | None = None,
    client_factory=None,
    interval: float = 0.2,
    char: str = TELEMETRY_CHAR,
    decoder: Callable[[Callable[[], float]], object] = Telemetry,
):
    """Connect and subscribe to one characteristic. Never writes anything (monitor commands).

    ``decoder(clock)`` makes the telemetry object; its ``feed`` returns None for a packet it
    does not know. Returns that object."""

    if client_factory is None:
        from bleak import BleakClient as client_factory
    loop = asyncio.get_running_loop()
    t0 = loop.time()
    telemetry = decoder(loop.time)
    log = log or (lambda event: None)

    def on_data(_sender, data: bytearray) -> None:
        packet = bytes(data)
        decoded = telemetry.feed(packet)
        event = {"t": round(loop.time() - t0, 3), "dir": "rx", "hex": packet.hex(" ")}
        log({**event, "unknown": True} if decoded is None else {**event, "decoded": decoded})

    async with client_factory(address) as client:
        info = {"mtu": getattr(client, "mtu_size", None)}
        log({"t": 0.0, "event": "connected", **info})
        await client.start_notify(char, on_data)
        try:
            while seconds is None or loop.time() - t0 < seconds:
                on_update(telemetry, info)
                await asyncio.sleep(interval)
        finally:
            try:
                await client.stop_notify(char)
            except Exception:  # the link may already be gone
                pass
    return telemetry
