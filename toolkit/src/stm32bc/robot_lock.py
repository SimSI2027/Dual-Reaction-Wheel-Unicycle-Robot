"""One controlling program per robot on this PC.

Whoever creates the named system object has the robot. The Balance Control app uses the same
name (``RobotLockName`` in app/src/BalanceControl.Core/Link/RobotLock.cs). Windows removes it
with its last handle, also when a program crashes, and nothing is written to the disk."""

from __future__ import annotations

import contextlib
import hashlib
import re
import sys
from collections.abc import Iterator

from .ports import is_com_port, list_com_ports

ALREADY_EXISTS, ACCESS_DENIED = 183, 5


class RobotBusy(OSError):
    """Another program on this PC controls this robot."""


def lock_name(address: str) -> str:
    """Windows shows the names of system objects to every user, so it is a hash."""
    digest = hashlib.sha256(address.upper().replace("-", ":").encode()).hexdigest()
    return f"Global\\BalanceControl-{digest[:16]}"


def robot_address(target: str, ports: list[dict] | None = None) -> str:
    """The Bluetooth address behind an outgoing COM port, so that COM port and BLE share one
    lock. A port without one, or a BLE address, is returned as it is."""
    if not is_com_port(target):
        return target
    for port in list_com_ports() if ports is None else ports:
        match = re.search(r"&([0-9A-F]{12})_", port.get("hwid", "").upper())
        if port["device"].upper() == target.upper() and match:
            return ":".join(re.findall("..", match.group(1)))
    return target


def _create(name: str) -> tuple[int | None, int]:
    """The handle of the named object and Windows' error code."""
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    ctypes.set_last_error(0)
    handle = kernel.CreateMutexW(None, False, name)
    return handle, ctypes.get_last_error()


def _close(handle: int) -> None:
    import ctypes
    from ctypes import wintypes

    ctypes.WinDLL("kernel32").CloseHandle(wintypes.HANDLE(handle))


@contextlib.contextmanager
def robot_lock(target: str) -> Iterator[None]:
    """Hold the robot while the block runs. Raises RobotBusy when another program has it."""
    if sys.platform != "win32":  # the app exists only on Windows
        yield
        return
    handle, error = _create(lock_name(robot_address(target)))
    try:
        if handle and error != ALREADY_EXISTS:
            yield
        elif handle or error == ACCESS_DENIED:  # denied: a program of another Windows user
            raise RobotBusy(
                "another program on this PC is controlling this robot (the app or another "
                "stm32bc). Close it first."
            )
        else:
            raise OSError(error, "Windows could not reserve the robot for this program")
    finally:
        if handle:
            _close(handle)
