"""Remove personal identifiers from anything that might be shared."""

from __future__ import annotations

import getpass
import os
import platform
import re
from pathlib import Path

_WIN_PATH = re.compile(r"[A-Za-z]:\\(?:[^\\/:*?\"<>|\r\n\s]+\\)*[^\\/:*?\"<>|\r\n\s]*")
_MAC = re.compile(r"\b([0-9A-Fa-f]{2})([:-])(?:[0-9A-Fa-f]{2}[:-]){4}([0-9A-Fa-f]{2})\b")
# Bluetooth addresses embedded in Windows hardware IDs: ...&001122334455_C00000000
_HWID_MAC = re.compile(r"(?<=[&_\\])(?:DEV_)?[0-9A-F]{12}(?=[_\\]|$)", re.IGNORECASE)


def _identifiers() -> list[str]:
    values = [platform.node(), os.environ.get("COMPUTERNAME", "")]
    try:
        values.append(getpass.getuser())
    except OSError:
        pass
    values.append(Path.home().name)
    return sorted({v for v in values if len(v) >= 3}, key=len, reverse=True)


def mask_address(address: str) -> str:
    """AA:BB:CC:DD:EE:FF -> AA:**:**:**:**:FF"""
    return _MAC.sub(lambda m: m.expand(r"\1\2**\2**\2**\2**\2\3"), address)


def scrub(text: str) -> str:
    text = _WIN_PATH.sub("<path>", text)
    text = mask_address(text)
    text = _HWID_MAC.sub("<bt-addr>", text)
    for value in _identifiers():
        text = re.sub(rf"\b{re.escape(value)}\b", "<redacted>", text, flags=re.IGNORECASE)
    return text
