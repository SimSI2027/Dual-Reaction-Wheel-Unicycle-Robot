"""The few lines a PC may type to the open firmware's bench program (firmware/bench) over Bluetooth,
for the automatic delay test (firmware/scripts/push_runner.py). The owner's order of 2026-12-19: the
owner only lays the robot on the cushions, the PC runs the pushes.

The bench program moves one reaction wheel at a time, at most 0.5 s by its own clock, and only after
the number it names was sent back. Enforced here:

- five kinds of line, nothing else: ``enable 0``; ``pulse a|b 0|1 300 400``; ``go`` with the number
  the bench program named; ``stop``. No other power, no other length, never the drive wheel;
- only to an outgoing Bluetooth port, never USB;
- ``PushPort.transmit`` is the only place that writes. It takes a ``BenchLine`` and checks it again.

The firmwares that balance do not know these lines. Adding one needs the owner's approval.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass

from .ports import list_com_ports
from .safety import ListenOnlyPort

BAUD = 9600  # the module's UART side
USB_BAUD = 115200
WRITE_TIMEOUT = 2.0
ALLOWED = re.compile(rb"(?:enable 0|pulse [ab] [01] 300 400|go [1-9][0-9]|stop)\r")


class Refused(Exception):
    """Not a line that may be sent. Nothing was sent."""


@dataclass(frozen=True)
class BenchLine:
    data: bytes


def bench_line(text: str) -> BenchLine:
    """The line as bytes, or Refused."""
    data = text.encode("ascii", "replace") + b"\r"
    if not ALLOWED.fullmatch(data):
        raise Refused(f"{text!r} is not a line of the delay test")
    return BenchLine(data)


def require_kind(port: str, kind: str, ports: list[dict] | None = None) -> None:
    """The port must be of this kind ('bluetooth-outgoing' to type, 'ch340' to listen)."""
    known = {p["device"].upper(): p["kind"] for p in (list_com_ports() if ports is None else ports)}
    found = known.get(port.upper(), "missing")
    if found != kind:
        raise ValueError(f"{port} is {found}, not {kind}")


class PushPort(ListenOnlyPort):
    """The robot's outgoing Bluetooth port. ListenOnlyPort opens it, with DTR/RTS off first."""

    def __init__(self, *args, **options) -> None:
        super().__init__(*args, **options)
        self._whole_line = threading.Lock()

    def transmit(self, line: BenchLine) -> None:
        if not isinstance(line, BenchLine) or not ALLOWED.fullmatch(line.data):
            raise Refused("not a line of the delay test")
        with self._whole_line:
            self._handle.write_timeout = WRITE_TIMEOUT
            self._handle.write(line.data)
