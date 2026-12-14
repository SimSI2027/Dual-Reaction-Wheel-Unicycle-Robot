"""The only place in this package that is allowed to open a serial port.

Phase 1 rule: our tools never send a byte to the STM32. ``ListenOnlyPort`` exposes
receive operations only, and toolkit/tests/test_no_transmit.py scans the whole package to
make sure no transmit call exists anywhere.

The board downloads firmware through its CH340, so DTR/RTS very likely drive
NRST/BOOT0. The port object is therefore created *without* a port name, all control
lines are set to their inactive state, and only then is it opened.
"""

from __future__ import annotations

from collections.abc import Callable

import serial


class ListenOnlyPort:
    """Receive-only serial port that never asserts DTR or RTS."""

    def __init__(
        self,
        port: str,
        baud: int,
        timeout: float = 0.1,
        serial_factory: Callable | None = None,
    ) -> None:
        handle = (serial_factory or serial.Serial)()  # no port yet: nothing is opened
        handle.dtr = False
        handle.rts = False
        handle.rtscts = False
        handle.dsrdtr = False
        handle.xonxoff = False  # software flow control would transmit XON/XOFF bytes
        handle.baudrate = baud
        handle.timeout = timeout
        handle.port = port
        handle.open()
        self._handle = handle

    def read(self) -> bytes:
        """Return whatever has arrived, waiting at most one timeout period."""
        return self._handle.read(self._handle.in_waiting or 1)

    def set_baud(self, baud: int) -> None:
        """Change speed without closing the port (avoids repeated open events)."""
        self._handle.baudrate = baud
        self._handle.reset_input_buffer()

    @property
    def line_state(self) -> dict[str, bool]:
        return {"dtr": bool(self._handle.dtr), "rts": bool(self._handle.rts)}

    def close(self) -> None:
        self._handle.close()

    def __enter__(self) -> ListenOnlyPort:
        return self

    def __exit__(self, *exc) -> None:
        self.close()
