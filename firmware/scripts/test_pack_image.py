# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Test images for H7, and the packing tool's own refusals. Run by host_tests.py.

The signing key here is test key 1 of RFC 8032, 7.1: a published test key, never a real one.
"""

from __future__ import annotations

import contextlib
import io
import random
import struct
import sys
import tempfile
from pathlib import Path

import pack_image

RFC_SEED = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"
RFC_PUBLIC = "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"


def fake_firmware(slot: str, size: int = 5001) -> bytes:
    base = {"B": 0x08024800}.get(slot, pack_image.SLOT_BASE["A"]) + pack_image.HEADER_SIZE   # "B": linked for what was the second slot until 3.9.0
    body = random.Random(slot).randbytes(size - 8)
    return struct.pack("<II", pack_image.RAM_END, base + 0x101) + body


def quietly(argv: list[str]) -> int:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return pack_image.main(argv)


def make(out_dir: Path) -> int:
    """Writes packed-a.ubl into out_dir. Returns the number of failed checks."""
    broken = 0

    def check(ok: bool, what: str) -> None:
        nonlocal broken
        if not ok:
            broken += 1
            print(f"  FAIL pack_image: {what}")

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        key = work / "test.key"
        key.write_text(RFC_SEED + "\n", encoding="ascii")
        check(pack_image.public_bytes(pack_image.load_key(key)).hex() == RFC_PUBLIC, "the public key of RFC test 1")
        for slot in "A":
            raw = work / f"{slot}.bin"
            raw.write_bytes(fake_firmware(slot))
            out = out_dir / f"packed-{slot.lower()}.ubl"
            args = ["pack", "--slot", slot, "--key", str(key), "--version", "2.3.4", "--build", "77", str(raw), str(out)]
            check(quietly(args) == 0, f"packing for slot {slot}")
        (work / "B.bin").write_bytes(fake_firmware("B"))

        # refusals: the other slot's binary, no vector table, too large, bad version, a key inside the repository
        other = work / "B.bin"
        ok_args = ["--key", str(key), "--version", "2.0.0", "--build", "1"]
        check(quietly(["pack", "--slot", "A", *ok_args, str(other), str(work / "x")]) == 1, "a binary linked for what was slot B")
        (work / "junk").write_bytes(bytes(64))
        check(quietly(["pack", "--slot", "A", *ok_args, str(work / "junk"), str(work / "x")]) == 1, "no stack pointer")
        (work / "most").write_bytes(fake_firmware("A", pack_image.IMAGE_MAX))
        check(quietly(["pack", "--slot", "A", *ok_args, str(work / "most"), str(work / "most.ubl")]) == 0 and (work / "most.ubl").stat().st_size == 0x37000, "220 kB fit")
        check(sorted(pack_image.SLOT_BASE) == ["A"], "there is one slot")
        (work / "big").write_bytes(fake_firmware("A", pack_image.IMAGE_MAX + 4))
        check(quietly(["pack", "--slot", "A", *ok_args, str(work / "big"), str(work / "x")]) == 1, "too large")
        check(quietly(["pack", "--slot", "A", "--key", str(key), "--version", "2.0", "--build", "1",
                       str(work / "A.bin"), str(work / "x")]) == 1, "a two-part version")
        inside = pack_image.REPO / "firmware" / "build" / "refused.key"
        check(quietly(["keygen", str(inside)]) == 1 and not inside.exists(), "a key inside the repository")
        fresh = work / "fresh.key"
        check(quietly(["keygen", str(fresh)]) == 0 and len(fresh.read_text().strip()) == 64, "keygen")
        before = fresh.read_text()
        check(quietly(["keygen", str(fresh)]) == 1 and fresh.read_text() == before, "a key is never overwritten")
        check(not (work / "x").exists(), "a refused pack writes nothing")
    return broken


if __name__ == "__main__":
    sys.exit(1 if make(Path(sys.argv[1])) else 0)
