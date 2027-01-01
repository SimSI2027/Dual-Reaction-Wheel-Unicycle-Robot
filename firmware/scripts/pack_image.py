# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Makes a signed firmware image for the update bootloader (07-bootloader, "Image header").

    python pack_image.py keygen <key file>                 once; the file stays outside the repository
    python pack_image.py public-key <key file>             the lines for boot/bl_key.h
    python pack_image.py pack --slot A --key <key file> --version 2.0.0 --build 1 firmware-a.bin firmware-a.ubl

The input is the raw binary of a firmware linked for that slot (its vector table first). Needs the
"cryptography" package. It only writes files: nothing is sent to a robot.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import secrets
import struct
import sys
import zlib
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

REPO = Path(__file__).resolve().parents[2]

HEADER_SIZE = 512
SLOT_BASE = {"A": 0x08009000}   # 3.9.0 (F30): one slot of 220 kB
IMAGE_MAX = 0x37000 - HEADER_SIZE
RAM_BASE, RAM_END = 0x20000000, 0x2000C000
SIGNED_BYTES = 56


class PackError(Exception):
    pass


def outside_repository(path: Path) -> Path:
    resolved = path.resolve()
    if resolved == REPO or REPO in resolved.parents:
        raise PackError("the private key must be outside the repository")
    return resolved


def load_key(path: Path) -> Ed25519PrivateKey:
    text = outside_repository(path).read_text(encoding="ascii").strip()
    seed = bytes.fromhex(text)
    if len(seed) != 32:
        raise PackError("a key file holds 64 hex digits")
    return Ed25519PrivateKey.from_private_bytes(seed)


def public_bytes(key: Ed25519PrivateKey) -> bytes:
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def keygen(path: Path) -> None:
    target = outside_repository(path)
    with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="ascii") as f:
        f.write(secrets.token_hex(32) + "\n")  # O_EXCL: an existing key is never overwritten


def parse_version(text: str) -> int:
    parts = text.split(".")
    if len(parts) != 3 or not all(p.isdigit() and int(p) <= 255 for p in parts):
        raise PackError("the version is major.minor.patch, each 0 to 255")
    major, minor, patch = (int(p) for p in parts)
    return major | minor << 8 | patch << 16


def pack(image: bytes, slot: str, key: Ed25519PrivateKey | None, version: int, build: int) -> bytes:
    """key None: no signature. Only for the whole-chip image that is written over USB (fill_and_build.py): the bootloader takes no such image
    over Bluetooth. At a start it checks the hash, not the signature (07-bootloader)."""
    image = image + bytes(-len(image) % 4)
    if not 8 <= len(image) <= IMAGE_MAX:
        raise PackError(f"the image is {len(image)} bytes; a slot takes 8 to {IMAGE_MAX}")
    vectors = SLOT_BASE[slot] + HEADER_SIZE
    stack, reset = struct.unpack_from("<II", image)
    if not (RAM_BASE < stack <= RAM_END and stack % 4 == 0):
        raise PackError("the first word is not a stack pointer in RAM: not a firmware binary")
    if not (reset % 2 == 1 and vectors <= reset < vectors + len(image)):
        raise PackError(f"the reset vector {reset:#010x} is not in slot {slot}: was it linked for this slot?")

    signed = b"UBL2" + struct.pack("<HHIIII", 1, HEADER_SIZE, len(image), vectors, version, build)
    signed += hashlib.sha256(image).digest()
    assert len(signed) == SIGNED_BYTES
    header = signed + (key.sign(signed) + hashlib.sha256(public_bytes(key)).digest()[:4] if key else bytes(68))
    header += bytes(HEADER_SIZE - 4 - len(header))
    header += struct.pack("<I", zlib.crc32(header))
    return header + image


def c_initialiser(data: bytes) -> str:
    rows = [", ".join(f"0x{b:02x}" for b in data[i:i + 8]) for i in range(0, len(data), 8)]
    return "#define BL_PUBLIC_KEY_INIT { \\\n" + ", \\\n".join(f"    {row}" for row in rows) + " }"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("keygen").add_argument("key", type=Path)
    commands.add_parser("public-key").add_argument("key", type=Path)
    p = commands.add_parser("pack")
    p.add_argument("--slot", choices=sorted(SLOT_BASE), required=True)
    p.add_argument("--key", type=Path, required=True)
    p.add_argument("--version", required=True)
    p.add_argument("--build", type=int, required=True)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "keygen":
            keygen(args.key)
            print("key written; keep it safe and never put it in the repository")
        elif args.command == "public-key":
            print(c_initialiser(public_bytes(load_key(args.key))))
        else:
            if not 0 <= args.build <= 0xFFFFFFFF:
                raise PackError("the build number is 0 to 4294967295")
            out = pack(args.input.read_bytes(), args.slot, load_key(args.key), parse_version(args.version), args.build)
            args.output.write_bytes(out)
            print(f"slot {args.slot}: {len(out) - HEADER_SIZE} image bytes packed")
    except (PackError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
