"""Enumerate COM ports and classify them. Enumeration never opens a port."""

from __future__ import annotations

import re
from collections.abc import Iterable

from serial.tools import list_ports

CH340_VID = 0x1A86


def is_com_port(address: str) -> bool:
    """True for a COM port name, False for a Bluetooth address."""
    return re.fullmatch(r"COM\d+", address, re.IGNORECASE) is not None


def classify_port(vid: int | None, hwid: str, description: str) -> str:
    """Return 'ch340', 'bluetooth-outgoing', 'bluetooth-incoming', 'usb' or 'other'."""
    hwid_up = (hwid or "").upper()
    if vid == CH340_VID or "VID_1A86" in hwid_up or "VID:PID=1A86" in hwid_up:
        return "ch340"
    if "BTHENUM" in hwid_up:
        # Incoming (server) ports carry an all-zero remote address.
        match = re.search(r"&([0-9A-F]{12})_", hwid_up)
        if match and set(match.group(1)) == {"0"}:
            return "bluetooth-incoming"
        return "bluetooth-outgoing"
    if vid is not None:
        return "usb"
    return "other"


def list_com_ports(comports: Iterable | None = None) -> list[dict]:
    found = []
    for info in comports if comports is not None else list_ports.comports():
        vid_pid = f"{info.vid:04X}:{info.pid:04X}" if info.vid is not None else None
        found.append(
            {
                "device": info.device,
                "vid_pid": vid_pid,
                "description": info.description,
                "hwid": info.hwid,
                "kind": classify_port(info.vid, info.hwid, info.description),
            }
        )
    return sorted(found, key=lambda p: (len(p["device"]), p["device"]))
